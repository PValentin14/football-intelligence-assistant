"""Retrieval local pédagogique : textes -> chunks -> E5 CPU -> FAISS cosinus."""

import argparse
import hashlib
import json
import re
import sys
import warnings
from pathlib import Path

import faiss
import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"
EMBEDDING_TEXT_VERSION = 2
_ENCODERS = {}


class RetrievalError(ValueError):
    """Corpus, index ou embeddings absents, périmés ou incohérents."""


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def local_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise RetrievalError("Fichier local absent ou chemin hors projet.")
    return path


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RetrievalError(f"JSON absent ou invalide : {path.name}") from error


def readable_markdown(text: str) -> str:
    """Conserve le texte et les légendes ; écarte les longues URL des vecteurs."""
    text = re.sub(r"!\[([^\]]*)\]\([^\n]*?\)", r"\1", text)
    return re.sub(r"\[([^\]]*)\]\([^\n]*?\)", r"\1", text)


def prepare_embedding_text(chunk: dict) -> str:
    """Ajoute le contexte pour E5, sans modifier chunk['text'] ni ses métadonnées."""
    return f"Document: {chunk['title']}\nSection: {chunk['section']}\n\n{chunk['text']}"


def pdf_heading(line: str) -> bool:
    """Titre isolé plausible, jamais un folio ou des colonnes de tableau."""
    value = line.strip()
    words = value.split()
    return (value.isupper() and 2 <= len(words) <= 10 and 6 <= len(value) <= 90
            and not re.search(r"\d|\S\s{3,}\S", value)
            and words[-1] not in {"OF", "FOR", "AND", "TO", "THE"}
            and len(set(words)) > 1
            and value not in {"UEFA CHAMPIONS LEAGUE", "CHAMPIONS LEAGUE", "TECHNICAL REPORT"})


def pdf_page_section(text: str, previous: str, known_sections=None) -> str:
    """Titres seulement en tête de page ; aucune promotion des lignes de tableaux."""
    lines = text.splitlines()
    candidates = []
    for index, line in enumerate(lines[:12]):
        if not line.strip():
            continue
        if pdf_heading(line):
            # Le dernier titre de tête est souvent le sous-thème (SET PLAYS).
            candidates.append(line.strip())
            continue
        if line.strip().isupper() and len(line.split()) <= 3 and not re.search(r"\d", line):
            continue  # Un titre peut être coupé : HEAD OF / THE FAMILY.
        break  # Ne pas chercher un titre dans le corps de l'analyse.
    if candidates:
        if known_sections:
            candidates = [value for value in candidates if any(
                value == title or title.startswith(value + ":") or title.endswith(": " + value)
                for title in known_sections)]
        if candidates:
            return candidates[-1]
    # Regroupe uniquement les toutes premières lignes en majuscules coupées.
    leading = []
    for line in lines[:5]:
        if not line.strip() or not line.strip().isupper() or re.search(r"\d|\S\s{3,}\S", line.strip()):
            break
        leading.append(line.strip())
    combined = " ".join(leading)
    if pdf_heading(combined) and (not known_sections or combined in known_sections):
        return combined
    return previous


def load_corpus(root: Path) -> tuple[list, dict, list]:
    """Charge seulement les documents déclarés et leurs pages, avec empreintes."""
    manifest_path = root / "documents/manifest.json"
    manifest = read_json(manifest_path)
    docs = manifest.get("documents") if isinstance(manifest, dict) else None
    if not isinstance(docs, list) or not docs:
        raise RetrievalError("Manifest vide : aucun document à indexer.")
    fingerprints = {"documents/manifest.json": file_hash(manifest_path)}
    corpus, notes, seen = [], [], set()
    for doc in docs:
        if not isinstance(doc, dict) or not all(key in doc for key in ("document_id", "title", "source", "access_level", "processed_path")):
            raise RetrievalError("Métadonnées de document incomplètes.")
        if doc["document_id"] in seen:
            raise RetrievalError("document_id dupliqué.")
        seen.add(doc["document_id"])
        path = local_path(root, doc["processed_path"])
        fingerprints[doc["processed_path"]] = file_hash(path)
        if doc.get("original_path"):
            original = local_path(root, doc["original_path"])
            digest = file_hash(original)
            if doc.get("sha256") and digest != doc["sha256"]:
                raise RetrievalError("Original modifié depuis l'ingestion : régénérez les documents.")
            fingerprints[doc["original_path"]] = digest
        if doc.get("manual_review_status") != "approved":
            notes.append(f"{doc['document_id']} : revue manuelle non approuvée ({doc.get('manual_review_status', 'absent')}).")
        if doc.get("format") == "pdf":
            if not doc.get("pages_path"):
                raise RetrievalError("PDF sans pages.json : traçabilité impossible, réextraire le PDF.")
            pages_path = local_path(root, doc["pages_path"])
            fingerprints[doc["pages_path"]] = file_hash(pages_path)
            data = read_json(pages_path)
            if data.get("document_id") != doc["document_id"]:
                raise RetrievalError("pages.json associé à un autre document.")
            pages = data.get("pages")
            if not isinstance(pages, list) or not pages:
                raise RetrievalError("Aucune page PDF extraite.")
            for number, page in enumerate(pages, 1):
                if page.get("page_number") != number or not isinstance(page.get("text"), str):
                    raise RetrievalError("Numérotation ou texte des pages PDF invalide.")
            empty = [page["page_number"] for page in pages if not page["text"].strip()]
            if empty:
                notes.append(f"{doc['document_id']} : pages sans texte {empty} ; pas d'OCR, images non indexées.")
            units = [(page["text"], page["page_number"]) for page in pages]
        else:
            units = [(path.read_text(encoding="utf-8-sig"), None)]
        if not any(text.strip() for text, _ in units):
            raise RetrievalError("Document sans texte exploitable.")
        notes.append(f"{doc['document_id']} : images/vidéos non transcrites ; tableaux et sections PDF à contrôler manuellement.")
        corpus.append({"metadata": doc, "units": units})
    return corpus, fingerprints, notes


def chunk_document(document: dict, target_words: int = 300, overlap_words: int = 40, fits=None) -> list:
    """Respecte sections/paragraphes ; overlap limité à la même section.

    Les sections courtes restent courtes. fits permet de réduire les chunks qui
    dépasseraient la fenêtre du tokenizer E5, sans troncature silencieuse.
    """
    if target_words < 10 or not 0 <= overlap_words < target_words:
        raise RetrievalError("Paramètres de chunking invalides.")
    doc = document["metadata"]
    groups, words, boundaries = [], [], []
    section = doc["title"]
    known_sections = set()
    for text, page in document["units"]:
        if page is not None and re.match(r"^\s*CONTENTS\b", text):
            for line in text.splitlines():
                match = re.fullmatch(r"\s*([A-Z][A-Z :’'\-]+?)\s{2,}\d{1,3}\s*", line)
                if match:
                    known_sections.add(match[1].strip())

    def flush_section():
        nonlocal words, boundaries
        if words:
            groups.append((section, words, set(boundaries)))
        words, boundaries = [], []

    for text, page in document["units"]:
        if page is None:
            # Sépare les titres même lorsqu'ils ne sont pas précédés d'une ligne vide.
            marked = re.sub(r"^(#{1,6}\s+.+)$", r"\n\n\1\n\n", readable_markdown(text), flags=re.M)
            blocks = re.split(r"\n\s*\n", marked)
        else:
            compact = " ".join(text.split())
            # Couverture et sommaire ne sont pas des passages d'analyse.
            if (re.match(r"^\s*CONTENTS\b", text)
                    or re.fullmatch(r"TECHNICAL REPORT \d{4}/\d{2}", compact)):
                continue
            candidate = pdf_page_section(text, section, known_sections)
            # Le sommaire contraint les titres lorsque disponible : les légendes
            # et sous-titres graphiques ne créent pas de petits groupes isolés.
            if candidate != section:
                flush_section()
                section = candidate
            elif words and page - max(p for _, p in words if p is not None) > 1:
                flush_section()  # pas de fusion à travers des pages absentes
            blocks = re.split(r"\n\s*\n", text)
        for block in blocks:
            block = block.strip()
            heading = re.fullmatch(r"#{1,6}\s+(.+)", block) if page is None else None
            if heading:
                flush_section()
                section = heading[1].strip()
                continue
            if block:
                words.extend((word, page) for word in block.split())
                boundaries.append(len(words))
    flush_section()
    # Fusion de petites queues uniquement dans la même section et sur pages
    # voisines. Les vrais changements de section ne sont jamais supprimés.
    merged = []
    for label, tokens, ends in groups:
        if (merged and all(page is not None for _, page in tokens)
                and merged[-1][0] == label
                and tokens[0][1] <= merged[-1][1][-1][1] + 1
                and (len(tokens) < 80 or len(merged[-1][1]) < 80)):
            old_label, old_tokens, old_ends = merged[-1]
            offset = len(old_tokens)
            merged[-1] = (old_label, old_tokens + tokens, old_ends | {offset + end for end in ends})
        else:
            merged.append((label, tokens, ends))
    groups = merged
    chunks = []
    for group_index, (label, tokens, paragraph_ends) in enumerate(groups):
        start = 0
        while start < len(tokens):
            upper = min(len(tokens), start + target_words + 50)
            candidates = [end for end in paragraph_ends if start + target_words - 50 <= end <= upper]
            end = min(candidates, key=lambda value: abs(value - start - target_words)) if candidates else min(len(tokens), start + target_words)
            if 0 < len(tokens) - end < 80 and len(tokens) - start <= target_words + 50:
                end = len(tokens)  # évite une queue minuscule si tout tient
            if fits:
                while end > start and not fits(prepare_embedding_text({
                    "title": doc["title"], "section": label,
                    "text": " ".join(word for word, _ in tokens[start:end])})):
                    end -= max(1, (end - start) // 10)
                if end <= start:
                    raise RetrievalError("Les titres ou un mot dépassent la fenêtre du modèle ; extraction à revoir.")
            selected = tokens[start:end]
            pages = sorted({page for _, page in selected if page is not None})
            chunk = {key: doc.get(key) for key in ("document_id", "title", "source", "url", "access_level")}
            chunk.update(section=label, page_start=pages[0] if pages else None,
                         page_end=pages[-1] if pages else None, pages=pages,
                         text=" ".join(word for word, _ in selected))
            identity = json.dumps([chunk, group_index, start, end], ensure_ascii=False, sort_keys=True)
            chunk["chunk_id"] = hashlib.sha256(identity.encode()).hexdigest()[:24]
            chunks.append(chunk)
            if end == len(tokens):
                break
            start = end - min(overlap_words, (end - start) // 4)
    return chunks


class E5Encoder:
    def __init__(self, model):
        self.model = model
        self.model_name = MODEL_NAME

    def fits(self, text: str) -> bool:
        return self.token_count("passage: " + text) <= min(512, self.model.max_seq_length)

    def token_count(self, text: str) -> int:
        return len(self.model.tokenizer(text, truncation=False)["input_ids"])

    def encode(self, texts):
        if any(self.token_count(text) > min(512, self.model.max_seq_length) for text in texts):
            raise RetrievalError("Texte trop long pour E5 ; réduisez la question ou reconstruisez les chunks.")
        return self.model.encode(texts, device="cpu", convert_to_numpy=True,
                                 normalize_embeddings=True, show_progress_bar=False)


def get_encoder(root: Path, allow_download: bool = False):
    """Un chargement par processus ; cache projet, aucun réseau par défaut."""
    cache = (root / ".cache" / "embeddings").resolve()
    if str(cache) not in _ENCODERS:
        from sentence_transformers import SentenceTransformer
        try:
            kwargs = {"device": "cpu", "cache_folder": str(cache),
                      "trust_remote_code": False, "model_kwargs": {"use_safetensors": True}}
            try:
                model = SentenceTransformer(MODEL_NAME, local_files_only=True, **kwargs)
            except (OSError, ValueError, RuntimeError):
                if not allow_download:
                    raise
                model = SentenceTransformer(MODEL_NAME, local_files_only=False, **kwargs)
        except (OSError, ValueError, RuntimeError) as error:
            raise RetrievalError("Modèle E5 indisponible dans le cache. Après accord réseau, lancer rag_index.py --allow-model-download ; aucun téléchargement automatique sans cette option.") from error
        _ENCODERS[str(cache)] = E5Encoder(model)
    return _ENCODERS[str(cache)]


def encode_normalized(encoder, texts: list[str], prefix: str, dimension=None) -> np.ndarray:
    matrix = np.asarray(encoder.encode([prefix + text for text in texts]), dtype=np.float32)
    if matrix.ndim != 2 or matrix.shape[0] != len(texts) or matrix.shape[1] == 0:
        raise RetrievalError("Dimensions des embeddings invalides.")
    if dimension is not None and matrix.shape[1] != dimension:
        raise RetrievalError("Dimension de l'encodeur incompatible avec l'index.")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.isfinite(matrix).all() or not np.isfinite(norms).all() or (norms <= 0).any():
        raise RetrievalError("Embeddings nuls ou non finis.")
    return np.ascontiguousarray(matrix / norms, dtype=np.float32)


def chunk_diagnostics(chunks: list, encoder=None) -> dict:
    """Tailles réelles par document ; petits chunks signalés, pas effacés au hasard."""
    result = {}
    for document_id in sorted({chunk['document_id'] for chunk in chunks}):
        selected = [chunk for chunk in chunks if chunk['document_id'] == document_id]
        sizes = [len(chunk['text'].split()) for chunk in selected]
        counts = ([encoder.token_count('passage: ' + prepare_embedding_text(chunk)) for chunk in selected]
                  if encoder is not None and hasattr(encoder, 'token_count') else [])
        result[document_id] = {'count': len(sizes), 'min_words': min(sizes),
            'median_words': float(np.median(sizes)), 'max_words': max(sizes),
            'under_80_words': sum(size < 80 for size in sizes),
            'max_embedding_tokens': max(counts) if counts else None,
            'short_chunks': [{'chunk_id': chunk['chunk_id'], 'section': chunk['section'],
                              'pages': chunk['pages'], 'words': len(chunk['text'].split())}
                             for chunk in selected if len(chunk['text'].split()) < 80]}
    return result


def build_index(root: Path, encoder=None, allow_download=False, store_name="rag_store") -> dict:
    corpus, fingerprints, notes = load_corpus(root)
    for note in notes:
        warnings.warn(note, UserWarning)
    encoder = encoder if encoder is not None else get_encoder(root, allow_download)
    chunks = [chunk for doc in corpus for chunk in chunk_document(doc, fits=getattr(encoder, "fits", None))]
    if not chunks:
        raise RetrievalError("Aucun chunk exploitable.")
    vectors = encode_normalized(encoder, [prepare_embedding_text(chunk) for chunk in chunks], "passage: ")
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    store = root / store_name
    if not store.resolve().is_relative_to(root.resolve()):
        raise RetrievalError("Le stockage doit rester dans le projet.")
    store.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(store / "index.faiss"))
    (store / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    config = {"schema_version": 2, "embedding_text_version": EMBEDDING_TEXT_VERSION,
              "chunking_version": 2, "model": encoder.model_name, "dimension": vectors.shape[1],
              "index_type": "IndexFlatIP", "normalized": True, "dtype": "float32",
              "passage_prefix": "passage: ", "query_prefix": "query: ",
              "chunk_count": len(chunks), "chunking": {"target_words": 300, "overlap_words": 40},
              "document_fingerprints": fingerprints, "warnings": notes,
              "file_hashes": {name: file_hash(store / name) for name in ("index.faiss", "chunks.json")},
              "chunk_diagnostics": chunk_diagnostics(chunks, encoder)}
    # Écrit en dernier : un build interrompu est détecté par les empreintes.
    (store / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return config


def load_index(root: Path, store_name="rag_store"):
    store = root / store_name
    config = read_json(local_path(root, str(Path(store_name) / "config.json")))
    if (not isinstance(config, dict) or config.get("schema_version") not in {1, 2} or config.get("index_type") != "IndexFlatIP"
            or config.get("schema_version") == 2 and config.get("embedding_text_version") != EMBEDDING_TEXT_VERSION
            or config.get("normalized") is not True or config.get("dtype") != "float32"
            or not isinstance(config.get("model"), str)
            or type(config.get("dimension")) is not int or config["dimension"] <= 0
            or not isinstance(config.get("file_hashes"), dict)
            or not isinstance(config.get("document_fingerprints"), dict)
            or config.get("passage_prefix") != "passage: " or config.get("query_prefix") != "query: "):
        raise RetrievalError("Configuration d'index incompatible.")
    for name in ("index.faiss", "chunks.json"):
        path = local_path(root, str(Path(store_name) / name))
        if file_hash(path) != config.get("file_hashes", {}).get(name):
            raise RetrievalError("Index ou métadonnées altérés : reconstruisez l'index.")
    if not config.get("document_fingerprints"):
        raise RetrievalError("Empreintes des documents absentes.")
    for relative, digest in config["document_fingerprints"].items():
        if file_hash(local_path(root, relative)) != digest:
            raise RetrievalError("Corpus modifié : reconstruisez l'index.")
    chunks = read_json(store / "chunks.json")
    if (not isinstance(chunks, list) or not chunks or any(not isinstance(chunk, dict) for chunk in chunks)
            or any(not isinstance(chunk.get("chunk_id"), str) for chunk in chunks)
            or len({chunk.get("chunk_id") for chunk in chunks}) != len(chunks)):
        raise RetrievalError("Chunks absents ou identifiants dupliqués.")
    if any(not all(key in chunk for key in ("chunk_id", "document_id", "title", "source", "url", "section", "page_start", "page_end", "pages", "text", "access_level")) for chunk in chunks):
        raise RetrievalError("Métadonnées des chunks incomplètes.")
    # Uniquement un index FAISS créé localement ; aucun pickle. Les empreintes
    # détectent les altérations accidentelles, pas une substitution malveillante de tout le store.
    try:
        index = faiss.read_index(str(store / "index.faiss"))
    except RuntimeError as error:
        raise RetrievalError("Fichier FAISS illisible.") from error
    if (not isinstance(index, faiss.IndexFlatIP) or index.metric_type != faiss.METRIC_INNER_PRODUCT
            or index.ntotal != len(chunks) or index.ntotal != config.get("chunk_count")
            or index.d != config.get("dimension")):
        raise RetrievalError("Correspondance index / dimension / métadonnées invalide.")
    norms = np.linalg.norm(index.reconstruct_n(0, index.ntotal), axis=1)
    if not np.isfinite(norms).all() or not np.allclose(norms, 1, atol=1e-4):
        raise RetrievalError("L'index ne contient pas des vecteurs normalisés valides.")
    return index, chunks, config


def search(root: Path, question: str, top_k: int = 5, encoder=None) -> list[dict]:
    if not isinstance(question, str) or not question.strip() or type(top_k) is not int or top_k <= 0:
        raise RetrievalError("Question non vide et top-k strictement positif requis.")
    index, chunks, config = load_index(root)
    encoder = encoder if encoder is not None else get_encoder(root)
    if encoder.model_name != config["model"]:
        raise RetrievalError("Modèle incompatible avec l'index.")
    vector = encode_normalized(encoder, [question], "query: ", index.d)
    scores, ids = index.search(vector, min(top_k, index.ntotal))
    return [{"score": float(score), **chunks[int(row)]} for score, row in zip(scores[0], ids[0])]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Construit un index sémantique local, sans génération LLM")
    parser.add_argument("--allow-model-download", action="store_true", help="Autorise explicitement le téléchargement initial E5 depuis Hugging Face")
    parser.add_argument("--inspect-only", action="store_true", help="Inspecte le corpus et le chunking sans modèle ni téléchargement")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        if args.inspect_only:
            corpus, _, notes = load_corpus(root)
            chunks = [chunk for doc in corpus for chunk in chunk_document(doc)]
            print(f"{len(corpus)} documents ; {len(chunks)} chunks préliminaires (avant contrôle du tokenizer E5).")
            print(json.dumps(chunk_diagnostics(chunks), ensure_ascii=False, indent=2))
            for note in notes:
                print("ATTENTION : " + note)
        else:
            config = build_index(root, allow_download=args.allow_model_download)
            print(f"Index créé : {config['chunk_count']} chunks, dimension {config['dimension']}, modèle {config['model']}.")
            for doc_id, stats in config['chunk_diagnostics'].items():
                print(f"{doc_id} : {stats['count']} chunks ; mots min/médiane/max : {stats['min_words']}/{stats['median_words']}/{stats['max_words']} ; <80 mots : {stats['under_80_words']} ; tokens E5 max : {stats['max_embedding_tokens']}")
    except (RetrievalError, OSError) as error:
        parser.exit(1, f"Erreur : {error}\n")


if __name__ == "__main__":
    main()
