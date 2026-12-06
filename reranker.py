"""Reranking cross-encoder : retrie les candidats FAISS en lisant chaque paire (question, passage)."""

import argparse
import sys
from pathlib import Path

from rag_index import RetrievalError, search

ROOT = Path(__file__).resolve().parent
# Multilingue : questions en français, passages en anglais.
RERANK_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
RERANK_CANDIDATES = 20  # Le reranker ne peut retrouver qu'un passage présent dans ces candidats FAISS.
_RERANKERS = {}


def get_reranker(root: Path = ROOT, allow_download: bool = False):
    """Un chargement par processus ; cache projet, aucun réseau par défaut (comme get_encoder pour E5)."""
    cache = (root / ".cache" / "reranker").resolve()
    if str(cache) not in _RERANKERS:
        from sentence_transformers import CrossEncoder
        kwargs = {"device": "cpu", "cache_folder": str(cache), "trust_remote_code": False,
                  "model_kwargs": {"use_safetensors": True}}
        try:
            try:
                model = CrossEncoder(RERANK_MODEL, local_files_only=True, **kwargs)
            except (OSError, ValueError, RuntimeError):
                if not allow_download:
                    raise
                model = CrossEncoder(RERANK_MODEL, local_files_only=False, **kwargs)
        except (OSError, ValueError, RuntimeError) as error:
            raise RetrievalError("Reranker indisponible dans le cache. Après accord réseau, lancer "
                                 "reranker.py --allow-model-download ; aucun téléchargement automatique.") from error
        _RERANKERS[str(cache)] = model
    return _RERANKERS[str(cache)]


def rerank(query: str, results: list[dict], top_k: int, model=None) -> list[dict]:
    """Trie par score cross-encoder décroissant ; garde les champs, ajoute rerank_score et initial_rank."""
    if type(top_k) is not int or top_k <= 0:
        raise RetrievalError("top-k strictement positif requis.")
    if not results:
        return []
    model = model if model is not None else get_reranker()
    # Même contexte qu'E5 (titre du document, section, texte) ; seul ce texte lu change, pas les champs renvoyés.
    passages = [f"{result['title']} — {result['section']} — {result['text']}" for result in results]
    scores = model.predict([(query, passage) for passage in passages], show_progress_bar=False)
    # initial_rank : position FAISS d'origine, à partir de 1. Tri stable : à égalité, l'ordre FAISS est gardé.
    scored = [(float(score), rank, result) for rank, (score, result) in enumerate(zip(scores, results), 1)]
    scored.sort(key=lambda item: item[0], reverse=True)
    return [{**result, "rerank_score": score, "initial_rank": rank} for score, rank, result in scored[:top_k]]


def search_reranked(query: str, top_k: int = 5, *, root: Path = ROOT, encoder=None, model=None) -> list[dict]:
    """RERANK_CANDIDATES passages FAISS, puis reranking ; le cross-encoder lit la question sans préfixe E5."""
    candidates = search(root, query, top_k=RERANK_CANDIDATES, encoder=encoder)  # search ajoute « query: » pour E5.
    return rerank(query.strip(), candidates, top_k, model if model is not None else get_reranker(root))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Télécharge une fois le reranker dans .cache/reranker/")
    parser.add_argument("--allow-model-download", action="store_true",
                        help="Autorise explicitement le téléchargement initial depuis Hugging Face")
    args = parser.parse_args()
    if not args.allow_model_download:
        parser.exit(1, "Rien à faire : ajoutez --allow-model-download pour télécharger le modèle.\n")
    try:
        get_reranker(ROOT, allow_download=True)
    except RetrievalError as error:
        parser.exit(1, f"Erreur : {error}\n")
    print(f"Reranker disponible dans .cache/reranker/ : {RERANK_MODEL}.")


if __name__ == "__main__":
    main()
