# Corpus documentaire

Les trois documents utilisés par l'outil `search_documents` ne sont **pas redistribués**
dans ce dépôt, pour des raisons de droits d'auteur : ils appartiennent à l'UEFA et à
Billy Carpenter. Seules les métadonnées sont versionnées : `manifest.json`, `REVIEW.md`
et `processed/inspection_report.json`. Les dossiers `raw/` et `processed/`, ainsi que
l'index `rag_store/`, restent locaux (voir `.gitignore`).

## Sources

| Fichier à placer | Titre | Auteur / source | URL d'origine |
| --- | --- | --- | --- |
| `documents/raw/scouting_psg.md` | Scouting PSG | Billy Carpenter, Billy’s BBQ / Substack | <https://billycarpenter.substack.com/p/scouting-psg> |
| `documents/raw/uefa_ldc_2025_2026.pdf` | Technical Report 2025/26 | UEFA | https://uefatechnicalreports.com/pdf-ucl-2026-technical-report dans `manifest.json` |
| `documents/raw/vitinha_uefa.md` | Champions League Performance Insights: Vitinha's magic under the microscope | UEFA's game insights unit, UEFA.com | <https://www.uefa.com/uefachampionsleague/news/02a0-1f65c82bbbf8-d1b7b89aaf71-1000--champions-league-performance-insights-vitinha-s-magic-under/> |

Les deux articles sont des exports Markdown de la page web. Chaque fichier doit avoir
exactement l'empreinte `sha256` indiquée dans `manifest.json`. Avec une autre version,
le texte, les identifiants de passages et donc les annotations de `evaluation/` ne
correspondent plus.

## Reconstruire les fichiers dérivés et l'index

Depuis la racine du projet, une fois les trois fichiers placés dans `documents/raw/` :

```powershell
# Inspection en lecture seule
.\.venv\Scripts\python.exe inspect_documents.py
# Extraction et nettoyage : régénère documents/processed/ et le manifest
.\.venv\Scripts\python.exe inspect_documents.py --process
# Contrôle du découpage, puis construction de l'index dans rag_store/
.\.venv\Scripts\python.exe rag_index.py --inspect-only
.\.venv\Scripts\python.exe rag_index.py
# Premier lancement seulement, si le modèle E5 n'est pas en cache :
.\.venv\Scripts\python.exe rag_index.py --allow-model-download
# Vérification
.\.venv\Scripts\python.exe search_documents.py "Vitinha pressing"
```

Détails : `documents/REVIEW.md` (revue des documents) et `docs/RAG_RETRIEVAL.md`
(découpage, index et recherche).
