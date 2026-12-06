"""Recherche sémantique locale : affiche les passages, sans réponse générée."""

import argparse
import sys
from pathlib import Path

from rag_index import RetrievalError, search


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    try:
        results = search(Path(__file__).resolve().parent, args.question, args.top_k)
    except (RetrievalError, OSError) as error:
        parser.exit(1, f"Erreur : {error}\n")
    for rank, chunk in enumerate(results, 1):
        pages = f"{chunk['page_start']}-{chunk['page_end']}" if chunk['pages'] else "sans pagination"
        print(f"\n{rank}. score cosinus={chunk['score']:.4f} | {chunk['title']} | {chunk['document_id']}")
        print(f"Section : {chunk['section']} | pages : {pages} | source : {chunk['source']} | accès : {chunk['access_level']}")
        print(f"URL : {chunk['url'] or 'non renseignée'} | chunk : {chunk['chunk_id']}")
        print(chunk["text"])


if __name__ == "__main__":
    main()
