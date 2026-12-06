"""CLI d'inspection et préparation locale des documents du projet."""

import argparse
import sys
from pathlib import Path

from document_ingestion import prepare_documents


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--process", action="store_true", help="Écrit manifest et textes nettoyés dans documents/processed")
    args = parser.parse_args()
    report = prepare_documents(Path(__file__).resolve().parent, write=args.process)
    if not report["documents"]:
        print("Aucun document pris en charge présent dans documents/raw/.")
    for doc in report["documents"]:
        info = report["inspections"][doc["document_id"]]
        print(f"\n{doc['document_id']} — {doc['title']}")
        print(f"  Type : {doc['format']} ; taille : {info['size_bytes']} octets ; pages PDF : {info['page_count']}")
        print(f"  Caractères : {info['original_characters']} → {info['processed_characters']}")
        print(f"  Date : {doc['date']} ; saison : {doc['season']} ; accès application : {doc['access_level']}")
        print("  Principales sections :")
        for section in info["sections"][:30]:
            print(f"    - {section}")
        if len(info["sections"]) > 30:
            print("    … liste complète dans le rapport d'inspection avec --process.")
        if info["empty_pages"]:
            print(f"  Pages sans texte extractible : {info['empty_pages']} (contrôle visuel requis).")
    for error in report["errors"]:
        print(f"ERREUR : {error['path']} — {error['error']}")
    for path in report["ignored_files"]:
        print(f"Format ignoré : {path}")
    if args.process:
        print("\nManifest et textes écrits. Revue manuelle requise ; originaux inchangés.")
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
