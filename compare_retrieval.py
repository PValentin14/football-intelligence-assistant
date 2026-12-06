"""Reconstruit localement l'index et consigne les trois recherches avant/après."""

import json
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

from rag_index import (build_index, chunk_diagnostics, get_encoder, load_index,
                       read_json, search)

QUESTIONS = [
    "Pourquoi Vitinha résiste-t-il au pressing ?",
    "Comment le PSG défend-il les coups de pied arrêtés ?",
    "Quels principes de progression du ballon ressortent du rapport technique UEFA ?",
]


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    root = Path(__file__).resolve().parent
    report_path = root / 'evaluation' / 'retrieval_comparison.json'
    backup = root / 'rag_store_before_7_2_1'
    # Aucun téléchargement possible, même si une bibliothèque tente le réseau.
    with patch('socket.socket.connect', side_effect=RuntimeError('Réseau désactivé pour la comparaison')):
        encoder = get_encoder(root)
        if report_path.exists():
            report = read_json(report_path)
        else:
            _, old_chunks, old_config = load_index(root)
            report = {'before_config': old_config, 'before_diagnostics': chunk_diagnostics(old_chunks),
                      'results': [{'question': question, 'before': search(root, question, encoder=encoder)}
                                  for question in QUESTIONS]}
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        if not backup.exists():
            backup.mkdir()
            for filename in ('config.json', 'chunks.json', 'index.faiss'):
                shutil.copy2(root / 'rag_store' / filename, backup / filename)
        _, old_chunks, _ = load_index(root, store_name=backup.name)
        report['before_diagnostics'] = chunk_diagnostics(old_chunks)
        config = build_index(root, encoder=encoder)
        report['after_config'] = config
        for item in report['results']:
            item['after'] = search(root, item['question'], encoder=encoder)
            print('\n' + item['question'])
            for key in ('before', 'after'):
                print(key.upper())
                for rank, hit in enumerate(item[key], 1):
                    print(f"{rank}. {hit['score']:.4f} | {hit['document_id']} | {hit['section']} | pages {hit['pages']}")
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('\nComparaison complète : evaluation/retrieval_comparison.json ; ancien index conservé dans rag_store_before_7_2_1/.')


if __name__ == '__main__':
    main()
