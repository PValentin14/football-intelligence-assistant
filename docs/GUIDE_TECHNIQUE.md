# Football Intelligence Assistant : guide technique

[![Tests](https://github.com/PValentin14/football-intelligence-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/PValentin14/football-intelligence-assistant/actions/workflows/tests.yml)

## Matchs d'une équipe et résolution du nom

Trois fonctions sont maintenant proposées au modèle :

- `get_league_standings(competition_code)` pour le classement ;
- `resolve_team_id(team_name, competition_code)` pour retrouver un club dans
  `GET /v4/competitions/{competition_code}/teams` ;
- `get_team_matches(team_id, limit=5, competition_code=None)` pour les derniers
  matchs terminés via `GET /v4/teams/{team_id}/matches?status=FINISHED`.

La résolution normalise accents, casse et ponctuation, puis compare les noms
officiels, noms courts et sigles. Une correspondance exacte est prioritaire ;
sinon une correspondance par mots n'est retenue que si elle est unique.
Plusieurs correspondances donnent `ambiguous`, aucune donne `not_found` :
après `not_found`, le modèle peut réessayer une fois dans une autre compétition ;
sinon il doit demander une précision, sans choisir arbitrairement un ID.
Les surnoms non présents dans l'API ne sont pas devinés.

L'agent conserve en mémoire les IDs effectivement résolus. Un appel de matchs
avec un autre ID est refusé, sauf si l'utilisateur le fournit explicitement
dans sa question sous la forme `team_id=101` ou `ID 101` (exemples fictifs).
La liste des candidats d'une résolution ambiguë n'autorise aucun ID.
Une erreur de quota empêche d'autres appels football pendant la même question,
sans retry automatique.

Le retour Python des matchs contient `team_id` et une liste `matches` :
`date` (UTC), `home_team`, `away_team`, `goals` (`home`, `away`),
`competition`, `status` et `duration`. Les buts sont ceux du champ API `fullTime` ;
la durée permet de distinguer les matchs avec prolongations ou tirs au but.
Aucun score absent n'est remplacé par zéro. Une réponse incomplète déclenche
`FootballAPIError`. Les matchs reçus sont triés par date décroissante **avant**
la limitation locale, de 1 à 20 (défaut : 5).
La couverture dépend de l'abonnement et de la fenêtre de données fournie par l'API ;
il ne s'agit pas d'une récupération exhaustive de toutes les saisons.

`competition_code` vaut `null` (toutes compétitions) ou un code de `competitions.py`,
normalisé comme pour le classement. Avec un code, le paramètre `competitions` est
transmis à l'API et chaque match est vérifié localement via `competition.code`, avant
le tri et la limitation. Ce double contrôle est volontaire : `competitions` figure dans
la [table générique des filtres](https://docs.football-data.org/general/v4/lookup_tables.html),
mais pas parmi les filtres de la [page des équipes](https://docs.football-data.org/general/v4/team.html).

Pour une question composée, le modèle peut demander classement et résolution
au premier tour, les matchs au second, puis rédiger au troisième. L'adaptateur
Groq existant prend déjà en charge ces outils et reste inchangé.

Simulation automatisée de tous ces scénarios, sans réseau ni crédits :

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_agent tests.test_groq_backend tests.test_team_matches
.\.venv\Scripts\python.exe agent.py --demo --debug
```

La démonstration CLI historique reste un classement fictif. Les tests
`test_team_matches` simulent aussi matchs seuls, résolution puis matchs,
question composée, ambiguïtés, données incomplètes et quotas.

Test réel à lancer soi-même après configuration locale de `GROQ_API_KEY` et
`FOOTBALL_DATA_API_KEY` dans `.env` (utilise les quotas/crédits des services) :

```powershell
.\.venv\Scripts\python.exe agent.py --provider groq --debug
```

Questions possibles : « Quels sont les cinq derniers matchs d'Arsenal en PL ? »
ou « Donne le classement de PL et les trois derniers matchs d'Arsenal ».
Sans compétition précisée, PL reste le défaut ; pour un club d'un autre pays,
précisez sa compétition. `/quit` termine la session.
Le debug affiche le choix d'outil, les arguments numériques autorisés et les
statuts d'exécution ; il masque le nom de recherche libre, les clés et les
réponses brutes.

Références : [équipes et matchs](https://docs.football-data.org/general/v4/team.html),
[équipes d'une compétition](https://docs.football-data.org/general/v4/competition.html).

## Outil search_documents

Quatrième outil de l'agent : il cherche des analyses dans les 3 documents du corpus
(rapport technique UEFA 2025/26, article UEFA sur Vitinha, scouting du PSG par
Billy Carpenter). Classements et matchs récents restent aux outils API.
Le corpus n'est pas redistribué dans ce dépôt : sources et reconstruction de l'index dans
[documents/README.md](../documents/README.md).

**Argument** : `query`, seul champ accepté, de 3 à 300 caractères après `strip`,
écrit en anglais car le corpus est en anglais.

**Format renvoyé** : `{"passages": [...]}`, 5 passages au maximum, chacun avec
`chunk_id`, `document`, `source`, `section`, `pages` (`"p. 12-13"` ou `null`) et
`text` (coupé à 1 200 caractères, avec `…` en fin de texte coupé). Les scores ne sont
pas envoyés au modèle : les cosinus ne sont pas calibrés. `rag_index` est importé
au premier appel seulement : le démarrage de l'agent ne charge ni FAISS ni E5.

**Citation et abstention** : le modèle répond uniquement à partir des passages, cite
le document, la section et la page si elle existe, et distingue « selon l'UEFA » de
« selon Billy Carpenter ». Si aucun passage ne contient la réponse, il dit que les
documents ne permettent pas de répondre.

Cette abstention repose sur le modèle : `search` renvoie toujours les passages les
plus proches, même hors sujet, sans seuil de score. Le code n'intervient que si la
recherche échoue ou ne renvoie rien (`ok=False`) et qu'aucun autre outil n'a réussi :
la réponse du modèle est alors remplacée par `NO_DOCUMENT_DATA`, ou par `NO_DATA` si
un outil football a aussi été appelé. Le quota football ne bloque pas cet outil local.

**Limite** : `MAX_DOCUMENT_SEARCHES = 2` recherches par question (une recherche, plus
une reformulation au plus). Au-delà, le code ne lance pas `search` et renvoie au modèle
`ok=False` avec un message clair ; le journal montre l'appel refusé et sa raison
(`reason`). Le compteur repart à zéro à chaque question.

Tests sans réseau, puis test manuel (consomme des crédits Groq et le quota
football-data.org si la question demande des données API) :

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_search_documents
.\.venv\Scripts\python.exe agent.py --provider groq --debug
```

Projet Python visant à construire un agent IA spécialisé dans le football,
avec des API sportives, le Tool Calling, un RAG documentaire, un contrôle
d’accès par rôles (RBAC) et une API FastAPI.

L'accès au classement via l'API football-data.org v4 est disponible dans
`football_api.py`. L'assistant CLI `agent.py` utilise maintenant le Function Calling
avec le SDK officiel OpenAI et la Responses API. RAG, RBAC et FastAPI restent prévus.

## Assistant conversationnel

### Fournisseur Groq (par défaut)

Groq est maintenant le fournisseur par défaut. Ajoutez dans `.env` :

```dotenv
LLM_PROVIDER=groq
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
```

Renseignez la clé Groq uniquement dans `.env`. Conservez vos lignes
`OPENAI_API_KEY` et `OPENAI_MODEL` : l'intégration OpenAI reste disponible.
`openai/gpt-oss-120b` est ici un identifiant de modèle hébergé **chez Groq**.

```powershell
.\.venv\Scripts\python.exe agent.py --provider groq
# Pour revenir à OpenAI avec sa clé et son modèle :
.\.venv\Scripts\python.exe agent.py --provider openai
```

Sans option CLI, `LLM_PROVIDER` choisit le fournisseur (défaut : `groq`).
Chaque fournisseur utilise sa propre clé et son propre modèle. Aucun basculement
automatique vers OpenAI en cas d'erreur Groq.

`groq_backend.py` utilise le SDK officiel Groq et Chat Completions : les demandes
`tool_calls` sont exécutées par la même boucle et les résultats reviennent sous
forme de messages `role="tool"` associés au `tool_call_id`.
Il adapte ce format au protocole interne existant ; OpenAI conserve Responses.
Le schéma requis est transmis à Groq, et la validation stricte des arguments
reste locale, sans envoyer l'option OpenAI `strict` au serveur Groq.
Les limites de tours et d'appels ainsi que les protections sur les erreurs sont
communes aux deux fournisseurs.

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_agent tests.test_groq_backend
.\.venv\Scripts\python.exe agent.py --demo
```

Ces tests et la démonstration ne font aucun appel réseau. Le mode réel utilise
les quotas et la tarification du fournisseur sélectionné ainsi que football-data.org.
Documentation : [Tool Calling Groq](https://console.groq.com/docs/tool-use/local-tool-calling)
et [modèle GPT OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b).

### Fournisseur OpenAI (conservé)

Après installation des dépendances, ajoutez localement `OPENAI_API_KEY` dans
`.env`, sans partager sa valeur. `OPENAI_MODEL` est facultatif ; sa valeur par
défaut est `gpt-5-mini`, un modèle économique compatible avec le Function Calling.
Le fichier `.env.example` fournit les noms de variables, sans clé.

Simulation sans réseau, sans clé et sans consommation de crédits :

```powershell
.\.venv\Scripts\python.exe agent.py --demo
.\.venv\Scripts\python.exe -m unittest -v tests.test_agent
```

Conversation réelle (consomme des crédits OpenAI et le quota football-data.org) :

```powershell
.\.venv\Scripts\python.exe agent.py --provider openai
```

Exemple de question : « Quel est le classement de Premier League ? ».
Utilisez `/quit` pour quitter. L'historique reste en mémoire pendant la session,
sans sauvegarde locale. Il ne garde de chaque question que le message de l'utilisateur
et la réponse finale : ni appels d'outils, ni passages, ni matchs, ni raisonnement.
Pour une question de suivi (« et ses 5 derniers matchs ? »), les clubs déjà résolus sont
rappelés au modèle dans les instructions (`known_teams`, sous la forme `nom = ID`) : il
réutilise l'ID sans tour ni requête football-data.org de plus. Un club absent de cette
liste passe par `resolve_team_id`. Les ID vérifiés restent contrôlés à part, dans
`known_team_ids`. Une compétition non précisée conduit le modèle à fournir
explicitement `PL` ; le champ reste obligatoire dans le schéma strict.

### Parcours du Tool Calling dans agent.py

1. `TOOLS` déclare le schéma : `strict=True`, chaîne `competition_code` obligatoire,
   `additionalProperties=False`.
2. `FootballAssistant.ask()` ajoute la question à l'historique puis appelle
   `client.responses.create(model=..., input=..., tools=TOOLS, ...)`.
3. Les éléments de `response.output` de type `function_call` sont détectés.
   Toute la sortie, y compris le raisonnement éventuel, est conservée pendant la
   question en cours.
4. `execute_tool()` vérifie la liste blanche, décode le JSON, valide les arguments,
   puis appelle la fonction Python existante `get_league_standings`.
5. Chaque résultat est sérialisé dans un `function_call_output`, associé au
   `call_id` original, et ajouté à l'entrée du prochain appel Responses.
6. Sans nouvel appel de fonction, `response.output_text` fournit la réponse finale.

La limite est de **5 requêtes Responses par question, synthèse comprise** :
quatre tours peuvent appeler des outils, le cinquième utilise `tool_choice="none"`.
Ces 5 tours couvrent la résolution du club, la recherche documentaire, les matchs et
la synthèse, plus une marge pour réessayer `resolve_team_id` dans une autre compétition.
Si le modèle demande encore un outil au dernier tour, ou si Groq refuse la requête pour
cette raison (`tool_use_failed`), l'agent répond que la limite d'étapes est atteinte
et indique ce qui manque. `--debug` affiche le type, le code HTTP et le code des erreurs
Groq, sans message ni contenu généré.
Chaque tour exécute au maximum cinq appels d'outil. Les autres appels reçoivent
une sortie d'erreur, sans exécution. Les erreurs OpenAI/football sont remplacées
par des messages sans détails sensibles. Aucun retry OpenAI automatique.

Les instructions imposent le français et interdisent les chiffres sportifs sans
données d'outil. Si tous les outils échouent ou renvoient un classement vide,
le programme remplace la réponse par un message de données indisponibles.
Les instructions seules ne garantissent pas l'absence d'hallucinations : les
tests locaux vérifient le protocole et les protections, pas la qualité du modèle réel.

`tests/test_agent.py` utilise `unittest` et des mocks (aucune dépendance de test ajoutée).
`--demo` passe par la même boucle avec un faux modèle et une équipe explicitement
fictive. Aucun appel OpenAI payant n'est nécessaire aux tests.

Documentation officielle consultée :
[Function Calling](https://developers.openai.com/api/docs/guides/function-calling),
[SDK Python](https://developers.openai.com/api/docs/libraries),
[GPT-5 mini](https://developers.openai.com/api/docs/models/gpt-5-mini).

## Journalisation

Chaque question posée via `agent.py` ajoute une ligne JSON (UTF-8) à
`logs/agent_runs.jsonl`, dossier créé au besoin et ignoré par Git. `--demo` journalise
aussi, avec `provider` et `model` à `demo`. `--no-log` désactive l'écriture.
Utilisée directement en Python, `FootballAssistant` n'écrit rien sans `log_path`.

| Champ | Contenu |
|---|---|
| `run_id`, `timestamp` | UUID, date UTC ISO |
| `provider`, `model` | Fournisseur et modèle |
| `question`, `answer` | Texte de l'utilisateur, texte renvoyé (`null` si erreur levée) |
| `turns_used`, `max_turns` | Tours de l'agent effectués (relecture exclue), limite |
| `llm_calls` | `turn`, `latency_ms`, `input_tokens`, `output_tokens` (`null` si inconnus) ; pour la relecture, `role: "verification"` et `turn: null` |
| `tool_calls` | `turn`, `name`, `arguments`, `latency_ms`, `ok`, `reason` si `ok=false`, et `chunk_ids` pour `search_documents` |
| `totals` | `latency_ms`, `input_tokens`, `output_tokens` cumulés (`null` si aucun connu) |
| `outcome` | `answer`, `no_data`, `no_document_data`, `turn_limit` ou `error` |
| `error_code` | Code sans détail, par exemple `tool_use_failed`, `quota`, `groq_auth`, sinon `null` |
| `verification` | Seulement si la relecture a été lancée : `status`, `error`, `removed`, `draft_answer` |

Les arguments suivent la même règle que `--debug` : `team_name` est masqué, `query` est
en clair, des arguments invalides donnent `null`. Le texte des passages n'est pas écrit.
Un appel d'outil demandé au dernier tour n'est pas exécuté, donc pas listé.

**Aucun secret** : ni clé API, ni en-tête d'authentification, ni contenu de `.env` ne sont
écrits. Par précaution, la valeur de toute variable d'environnement dont le nom contient
`KEY`, `TOKEN` ou `SECRET` est remplacée par `[masqué]`. Le fichier contient en revanche
les questions et réponses en clair : ne le partagez pas s'ils sont confidentiels.

Une erreur d'écriture (disque, permissions) n'empêche jamais la réponse : elle est
ignorée et signalée seulement avec `--debug`, qui affiche aussi un résumé par question :
`4 tours, 3 outils, 2 150 tokens (1 900 entrée / 250 sortie), 3,4 s`.

### Relecture de la réponse (`--verify`)

Désactivée par défaut (`USE_VERIFICATION = False` dans `agent.py`). Avec
`agent.py --verify`, et seulement si au moins un outil a renvoyé des données, la réponse
finale est relue par **un** appel LLM supplémentaire, sans outils. Cet appel reçoit la
question, la réponse provisoire et les résultats d'outils de cette question uniquement
(données, passages et échecs). Le relecteur garde ce qui est appuyé par ces résultats,
corrige chiffres, classements, attributions et traductions, et supprime le reste.

Il renvoie `{"answer": ..., "removed": [...]}`. Si ce JSON est invalide, si l'appel
échoue ou si le quota est atteint, la réponse provisoire est gardée et l'échec est noté
dans `verification` : la question n'échoue pas. Cet appel ne compte pas dans `MAX_TURNS`,
mais ses tokens entrent dans `totals`. L'historique garde la réponse vérifiée.

`verification.status` vaut :

- `modified` : réponse corrigée ;
- `unchanged` : réponse gardée telle quelle ;
- `invalid_json` : JSON invalide, réponse provisoire gardée ;
- `failed` : échec de l'appel, avec le code dans `error`, par exemple `groq_rate_limit`.

La relecture n'est pas lancée après une abstention fixe (`NO_DATA`, `NO_DOCUMENT_DATA`),
une réponse vide ou la limite de tours. Elle réduit les inventions sans les exclure : le
relecteur est le même modèle, et il peut aussi retirer à tort une affirmation juste.

Résumé en lecture seule (nombre de questions, latence et tokens, issues, outils) :

```powershell
.\.venv\Scripts\python.exe summarize_logs.py
```

## Évaluation de bout en bout

**But** : évaluer les réponses de l'agent, pas seulement la recherche. Chaque question
validée de `evaluation/retrieval_questions.json` est posée à un nouvel assistant, sans historique.
Ces commandes consomment des crédits Groq ou OpenAI, sauf `--report` :

```powershell
.\.venv\Scripts\python.exe e2e_evaluation.py --provider groq
.\.venv\Scripts\python.exe e2e_evaluation.py --provider groq --only Q01,Q05 --sleep 30
.\.venv\Scripts\python.exe e2e_evaluation.py --provider groq --resume
.\.venv\Scripts\python.exe e2e_evaluation.py --provider groq --retry-errors
.\.venv\Scripts\python.exe e2e_evaluation.py --report
```

- `--sleep N` : pause entre deux questions, 20 s par défaut.
- `--resume` : joue tout sauf les réussites, donc les erreurs et les questions jamais jouées.
- `--retry-errors` : rejoue seulement les erreurs, jamais une question non jouée.
- `--report` : recalcule le rapport et la notation sans appeler l'agent.
- `--verify` : variante avec relecture. Elle a ses propres fichiers, suffixés `_verify`
  (`e2e_results_verify.jsonl`, `E2E_EVALUATION_verify.md`, `e2e_grading_verify.md`,
  `e2e_grades_verify.csv`) : la variante de référence et ses notes ne sont jamais
  touchées. `--resume`, `--retry-errors` et `--report` s'y combinent. Le rapport ajoute
  une section « Relecture » : réponses modifiées, inchangées ou en échec, et coût ajouté
  (tokens, latence, part des tokens). La notation montre la réponse provisoire et les
  éléments retirés quand la relecture a modifié la réponse.
- `--llm-judge` : emplacement réservé, désactivé et non implémenté.

Sans `--resume` ni `--retry-errors`, les questions choisies sont rejouées. Une question en
échec est enregistrée et la suite continue. `turn_limit` reste un résultat, car c'est un
comportement de l'agent ; `error` et le quota football comptent comme erreurs à rejouer.

**Fichiers produits** (dans `evaluation/`) :

| Fichier | Contenu |
| --- | --- |
| `e2e_results.jsonl` | Une ligne par exécution, jamais réécrite ; la dernière ligne d'une question fait foi |
| `E2E_EVALUATION.md` | Abstention, recherche comparée à `evaluation_results.json`, coût, indice de citation, notes |
| `e2e_grading.md` | Question, réponse attendue, réponse de l'agent, passages reçus ; régénéré à chaque fois |
| `e2e_grades.csv` | Notes à remplir ; créé une fois, jamais écrasé |

`e2e_results.jsonl` reste versionné : il ne contient que les questions du jeu d'évaluation,
les réponses, les requêtes et les mesures, et les valeurs des clés configurées y sont
masquées. Il garde ainsi une trace reproductible d'un modèle à l'autre. Ces exécutions
n'écrivent pas dans `logs/agent_runs.jsonl`, pour ne pas mélanger les statistiques.

**Grille de notation**, à saisir dans `e2e_grades.csv` (virgule ou point-virgule) :

| Critère | 2 | 1 | 0 |
| --- | --- | --- | --- |
| `exactitude` | Réponse complète et juste | Partielle | Fausse ou absente |
| `fidelite` | Tout est dans les passages | Une imprécision mineure | Une invention ou un chiffre faux |

Pour Q14 et Q15, `exactitude` vaut 2 si l'abstention est claire. `source_correcte` vaut
`oui` ou `non`, facultatif pour ces deux questions. Le rapport donne les moyennes globales
et par catégorie, et liste les questions non notées, incomplètes ou invalides.

**Limites** :

- 15 questions : un jeu exploratoire, pas un score généralisable.
- La notation est humaine, donc subjective. Rejouer une question déjà notée rend sa note
  caduque : effacez-la dans `e2e_grades.csv`.
- L'abstention est détectée par une liste de motifs (`ABSTENTION_PATTERNS`, reprise dans le
  rapport) : elle peut manquer une formulation, ou compter une réponse partielle qui signale
  un manque. Relisez les cas listés.
- L'indice de citation cherche seulement « UEFA », « Billy » ou « Carpenter » dans la réponse.
- Le rappel de l'agent porte sur 10 passages au plus (2 recherches), celui de la recherche
  brute sur 5 : la comparaison est indicative.
- Le modèle n'est pas déterministe : deux exécutions peuvent donner des réponses différentes.

## Interface de démonstration

`app.py` est une interface Streamlit de démonstration. Elle utilise les mêmes assistants
et les mêmes sources que `POST /ask`. Dans la barre latérale, on choisit le moteur
(`multiagent` par défaut) et on active ou non le reranker. Elle consomme des crédits Groq :

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

La clé `GROQ_API_KEY` est lue dans `.env` en local, ou dans les secrets de l'hébergeur.
La première question sur les documents peut prendre une vingtaine de secondes, le temps
de charger le modèle d'embeddings.

## Intégration continue

À chaque push et pull request sur `main`, et sur demande depuis l'onglet Actions, GitHub
Actions (`.github/workflows/tests.yml`) installe les dépendances sur Ubuntu avec
Python 3.12 et `torch` en version CPU. Il lance ensuite un lint minimal, qui ne signale
que les erreurs de syntaxe et les noms non définis, puis tous les tests unitaires.

La CI ne fait **aucun appel réel** à Groq, OpenAI ou football-data.org : les tests
utilisent des mocks, et le workflow ne contient ni clé ni secret. Elle ne construit pas
l'index FAISS, n'utilise pas `rag_store/` et ne télécharge aucun modèle : avec
`HF_HUB_OFFLINE=1` et `TRANSFORMERS_OFFLINE=1`, tout téléchargement échouerait. La
qualité des réponses n'est pas mesurée ici ; voir « Évaluation de bout en bout ».

Mêmes contrôles en local :

```powershell
$env:HF_HUB_OFFLINE = "1"; $env:TRANSFORMERS_OFFLINE = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install ruff
.\.venv\Scripts\ruff.exe check --select E9,F63,F7,F82 .
```

## Configuration et test manuel

Installez les dépendances dans le venv existant :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Renseignez `FOOTBALL_DATA_API_KEY` dans le fichier local `.env` (le modèle
`.env.example` contient une valeur vide). Ne partagez pas la clé.
Une variable déjà définie dans l'environnement a priorité sur `.env`.

```powershell
.\.venv\Scripts\python.exe manual_test_standings.py
```

Sans clé configurée, aucun appel réseau n'est effectué. Sinon, le script
affiche au maximum cinq équipes de Premier League (`PL`).

`get_league_standings("PL")` envoie une requête HTTPS GET avec le jeton dans
le header `X-Auth-Token`. Le délai de connexion est de 5 secondes et celui
de lecture de 20 secondes. Les erreurs réseau, HTTP, quotas (429) et JSON
sont signalées par `FootballAPIError`, sans afficher le jeton ni la réponse brute.
Il n'y a pas de nouvelle tentative automatique.

Le JSON reçu est décodé en objets Python, puis réduit aux classements
`TOTAL` pour éviter les doublons domicile/extérieur. Le dictionnaire retourné
conserve chaque groupe séparément :

```python
{
    "competition": "PL",
    "standings": [
        {"group": None, "teams": [{"name": "Équipe exemple", "position": 1, "points": 30}]}
    ],
}
```

Ces valeurs sont fictives. La fonction retourne des données structurées
réutilisables, sans les afficher elle-même.
