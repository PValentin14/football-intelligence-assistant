# ⚽ Football Intelligence Assistant

[![Tests](https://github.com/PValentin14/football-intelligence-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/PValentin14/football-intelligence-assistant/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-green)

Un assistant qui répond en français à des questions de football **sans inventer de chiffres** : il interroge une API de données en direct pour les faits (classements, matchs) et une base documentaire d'analyses tactiques pour le reste (RAG), cite ses passages, et **s'abstient** quand l'information n'existe pas.

**Démonstration** : lancer l'interface en local en quelques minutes (voir [Démarrage rapide](#démarrage-rapide)).

[Guide technique détaillé](docs/GUIDE_TECHNIQUE.md)

<!-- ![Démonstration](docs/demo.gif) -->

---

## Ce que fait l'assistant

| Question | Ce qui se passe |
|---|---|
| « Quels sont les 3 derniers matchs du PSG ? » | L'agent résout le nom du club, vérifie son identifiant, puis appelle l'API football-data.org |
| « Et ses 5 derniers matchs ? » | La conversation garde le contexte : « ses » désigne le club déjà identifié |
| « Pourquoi Vitinha résiste-t-il au pressing ? » | L'agent cherche dans les documents d'analyse et répond en citant document, section et page |
| « Quel est le salaire de Vitinha ? » | Aucun passage ne contient l'information : l'assistant le dit au lieu d'inventer |

## Architecture

```mermaid
flowchart LR
    U[Question] --> R{Routeur LLM}
    R -->|analyse| D[Agent documents]
    R -->|données live| L[Agent live]
    R -->|les deux| M[Agent mixte]
    D --> S[search_documents]
    M --> S
    L --> A[resolve_team_id<br/>get_team_matches<br/>get_league_standings]
    M --> A
    S --> I[(Index FAISS<br/>E5 + reranker)]
    A --> F[(football-data.org)]
    D & L & M --> G[LLM Groq<br/>gpt-oss-120b]
    G --> Rep[Réponse + passages consultés]
```

Trois points d'entrée utilisent le même agent : l'**interface Streamlit** (`app.py`), l'**API FastAPI** (`api.py`) et la **ligne de commande** (`agent.py`).

## Points techniques

**Agent et tool calling**
- Boucle de *tool calling* écrite à la main (`agent.py`), puis réécrite en graphe **LangGraph** avec un test qui prouve que les deux se comportent à l'identique.
- **Multi-agent** : un routeur LLM choisit un agent spécialisé qui ne reçoit que ses outils. Si le routeur échoue, la question part vers l'agent complet : le routage ne fait jamais échouer une question.
- **Garde-fous** : liste blanche d'outils, validation stricte des arguments, identifiants d'équipe vérifiés avant tout appel, limites de tours, d'appels et de recherches, journaux sans secrets.
- Adaptateur **Groq** (par défaut) ou **OpenAI**, derrière la même interface.

**RAG**
- Extraction PDF (PyMuPDF) et nettoyage web, découpage en passages d'environ 300 mots qui respectent les sections.
- Embeddings **multilingual-e5-small** (préfixes `query:`/`passage:`, normalisation L2), recherche exacte **FAISS** `IndexFlatIP`.
- **Reranker cross-encoder** (mMiniLM) sur 20 candidats, 5 retenus.
- Les passages affichés par l'interface et l'API sont reconstruits **par le code** à partir des identifiants journalisés, pas par le LLM.

**Industrialisation**
- API **FastAPI** (`/health`, `/ask`) avec sessions de conversation et validation pydantic.
- Image **Docker** (torch CPU, utilisateur non-root, healthcheck, modèles hors ligne).
- **CI GitHub Actions** : lint et plus de 390 tests unitaires à chaque push, sans réseau ni clé API (le LLM et l'API sont simulés).

## Résultats

Évaluation sur 15 questions annotées à la main (13 avec réponse, 2 sans réponse pour tester l'abstention).

**Recherche de passages** (moyennes sur les 13 questions avec réponse)

| Variante | P@1 | R@5 | Hit@5 | MRR@5 |
|---|---|---|---|---|
| FAISS seul | 0,62 | 0,58 | 0,77 | 0,68 |
| FAISS + reranker | **0,92** | **0,75** | **0,92** | **0,92** |

**Réponses de bout en bout** (notation humaine de 0 à 2)

| Variante | Exactitude | Fidélité aux passages | Bonne source | Latence moyenne |
|---|---|---|---|---|
| Agent de base | 1,53 | 1,67 | 10/13 | 12,8 s |
| + reranker | 1,60 | 1,47 | 11/13 | 9,2 s |
| LangGraph + reranker | 1,67 | 1,53 | 11/13 | 9,1 s |

**Routeur multi-agent** : 20 routages corrects sur 20, questions de suivi comprises, avec environ 30 % de tokens d'entrée en moins par question.

Ce que ces résultats montrent : une meilleure recherche n'améliore pas automatiquement la fidélité de la réponse. Les deux niveaux sont mesurés séparément, et la requête reformulée par le LLM est un point de défaillance à part entière (détails dans `evaluation/`).

## Démarrage rapide

Prérequis : Python 3.12, une clé [Groq](https://console.groq.com) et une clé [football-data.org](https://www.football-data.org) (offres gratuites).

```powershell
git clone https://github.com/PValentin14/football-intelligence-assistant.git
cd football-intelligence-assistant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env   # puis renseigner GROQ_API_KEY et FOOTBALL_DATA_API_KEY
```

Le corpus n'est pas redistribué (voir plus bas) : pour reconstruire l'index, suivre [documents/README.md](documents/README.md).

| Pour… | Commande |
|---|---|
| Lancer l'interface | `.\.venv\Scripts\python.exe -m streamlit run app.py` |
| Discuter en ligne de commande | `.\.venv\Scripts\python.exe agent.py --engine multiagent --rerank` |
| Tester sans clé ni réseau | `.\.venv\Scripts\python.exe agent.py --demo` |
| Lancer l'API | `.\.venv\Scripts\python.exe -m uvicorn api:app --port 8000` |
| Lancer les tests | `.\.venv\Scripts\python.exe -m unittest discover -s tests` |
| Construire l'image Docker (index à reconstruire d'abord, voir [documents/README.md](documents/README.md)) | `docker build -t football-assistant .` |

## Structure du dépôt

```
agent.py, groq_backend.py, football_api.py, competitions.py    Agent, fournisseurs LLM, API football
graph_agent.py, multi_agent.py                                  Moteurs LangGraph et multi-agent
document_ingestion.py, rag_index.py, reranker.py                RAG : extraction, index, reranking
app.py, api.py                                                  Interface Streamlit et API FastAPI
run_logging.py                                                  Journal des questions (sans secrets)
*_evaluation.py                                                 Scripts d'évaluation
search_documents.py, inspect_documents.py, compare_retrieval.py,
summarize_logs.py, manual_test_standings.py                     Utilitaires : recherche, inspection, journaux, test manuel
tests/                                                          Tests unitaires
evaluation/                                                     Questions annotées, rapports, notes
docs/                                                           Guide technique, schémas des graphes
documents/                                                      Métadonnées du corpus (sans les textes)
```

## Limites connues

- Évaluation à petite échelle : 15 questions, un seul annotateur ; comparaisons indicatives.
- Extraction PDF basique (PyMuPDF, texte brut) : tableaux et infographies du rapport UEFA mal restitués ; Docling, Marker ou une recherche visuelle (ColPali) feraient mieux.
- Premier chargement des modèles d'environ 1 minute, fait au démarrage de l'interface.

## Corpus et droits

Le corpus n'est pas inclus dans le dépôt (documents protégés par le droit d'auteur). Pour reconstruire l'index, télécharger les trois documents puis suivre [documents/README.md](documents/README.md) :

- [Rapport technique UEFA Champions League 2025/26](https://www.uefa.com/uefachampionsleague/news/02a6-20d7f1dee946-a9e92820d7fc-1000--read-the-official-2025-26-technical-reports/)
- [Article UEFA sur Vitinha](https://www.uefa.com/uefachampionsleague/news/02a0-1f65c82bbbf8-d1b7b89aaf71-1000--champions-league-performance-insights-vitinha-s-magic-under/)
- [Scouting du PSG, Billy Carpenter](https://billycarpenter.substack.com/p/scouting-psg)

## Auteur

Valentin Phou
