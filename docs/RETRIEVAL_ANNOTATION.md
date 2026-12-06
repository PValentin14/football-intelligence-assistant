# Protocole d'annotation humaine — évaluation 7.3

Le jeu contient 26 questions en français : 24 fondées sur des passages retrouvés
dans le corpus, plus deux contrôles sans réponse connue à confirmer par revue.
Les textes sont des affirmations des sources, pas une vérification de faits
sportifs externes. Les catégories sont Vitinha, statistiques de scouting,
scouting de joueurs, rapport UEFA et contrôles sans réponse connue.

Toutes les annotations commencent `pending`. Ni l'auteur du script ni le modèle
d'embeddings ne valident les références. Les `reading_candidates` sont des indices
lexicaux et le top-5 est une proposition du moteur : aucun n'entre automatiquement
dans les métriques. Le benchmark est exploratoire et construit sur le corpus,
pas un jeu indépendant permettant d'affirmer une performance générale.

## Procédure

```powershell
# Une seule fois : refuse d'écraser un fichier existant
.\.venv\Scripts\python.exe retrieval_evaluation.py --init
# Recherche locale des 26 questions et génération des deux rapports
.\.venv\Scripts\python.exe retrieval_evaluation.py
# Lire question, annotation courante et passages proposés en texte intégral
.\.venv\Scripts\python.exe retrieval_evaluation.py --review Q01
# Explorer au-delà du top-5, par texte ou section, sans modèle ni réseau
.\.venv\Scripts\python.exe retrieval_evaluation.py --find "Vitinha"
```

Pour chaque question :

1. Lire les candidats, puis toutes les sections susceptibles de répondre dans
   les trois documents et dans `rag_store/chunks.json`. Ne pas se limiter au
   top-5 : le dénominateur du rappel doit inclure les passages pertinents manqués.
2. Juger pertinent un chunk qui apporte effectivement une partie de la réponse,
   pas simplement le nom du joueur ou un mot voisin. Plusieurs chunks peuvent
   être pertinents. Les chunks en chevauchement sont jugés séparément s'ils
   contiennent chacun une preuve utile ; l'unité mesurée reste le chunk.
3. Renseigner tous leurs IDs dans `annotation.relevant_chunk_ids`. Conserver
   `pending` et `judgments_complete=false` si l'examen n'est pas terminé.
4. Valider seulement après revue humaine, avec identifiant d'annotateur,
   `answerability=answerable`, IDs pertinents et attestation de complétude.
   L'outil ne peut pas vérifier que cette attestation est honnête ; elle relève
   de la personne qui annote. La date de validation est enregistrée.
5. Une question sans réponse **connue** reste `unknown/pending`. Après revue
   du corpus confirmant l'absence : `unanswerable/validated`, liste d'IDs vide.
   Il ne s'agit pas de prouver l'absence d'une réponse hors corpus.

Les annotations peuvent être éditées directement dans `evaluation/retrieval_questions.json`,
ou enregistrées en CLI (remplacer les IDs d'exemple par ceux réellement jugés) :

```powershell
# Brouillon : pas encore comptabilisé
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q01 --annotator "Valentin" --answerability answerable --relevant ID_CHUNK_1 ID_CHUNK_2
# Validation : attestation de revue de tous les passages pertinents
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q01 --annotator "Valentin" --answerability answerable --relevant ID_CHUNK_1 ID_CHUNK_2 --complete-judgments --notes "Revue des trois sources effectuée."
# Contrôle sans réponse, uniquement APRÈS revue humaine
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q25 --annotator "Valentin" --answerability unanswerable --complete-judgments --notes "Aucune réponse dans les trois documents examinés."
# Régénérer après toute modification des annotations
.\.venv\Scripts\python.exe retrieval_evaluation.py
.\.venv\Scripts\python.exe -m unittest -v tests.test_retrieval_evaluation
```

## Interprétation

Moyennes macro globales et par catégorie sur les questions validées avec réponse :
P@1, P@5, R@5, Hit Rate@5 et MRR@5. Sans annotations validées, les valeurs sont
`null` dans le JSON et `N/A` dans le rapport : jamais un faux zéro ni un faux 100 %.
Les questions sans réponse sont décrites séparément ; FAISS n'ayant pas de
mécanisme d'abstention, aucun taux de bonne abstention n'est inventé.
Le rapport signale rang 1 non pertinent, aucun hit dans le top-5, ou rappel partiel,
avec les IDs pertinents manqués pour guider la revue des erreurs.

L'empreinte de l'index, des chunks et du corpus est liée au jeu d'annotations.
Un changement impose une revue des IDs, pas un transfert silencieux des labels.
Les documents, l'index, `rag_index.py`, l'agent et Groq restent inchangés.
Le modèle E5 doit déjà être en cache ; aucun téléchargement n'est autorisé par
ce script. Aucune dépendance supplémentaire n'est nécessaire.

Après annotation, figer le jeu avant de comparer une éventuelle recherche
hybride. Examiner les erreurs par catégorie ; ne pas décider à partir des
scores cosinus seuls ou d'une catégorie où toutes les questions restent pending.

## Fonctions de retrieval_evaluation.py

- `index_signature()` : identité précise de la baseline.
- `create_question_set()` : questions et pistes de lecture non validées.
- `validate_dataset()` : cohérence du jeu, IDs, validation humaine et index.
- `annotate_question()` : enregistrement explicite du jugement fourni par l'utilisateur.
- `question_metrics()` : cinq métriques binaires pour une question.
- `aggregate_metrics()` : moyennes macro des seules questions éligibles.
- `evaluate_rankings()` : résultats par question, couverture, catégories et échecs.
- `retrieve_questions()` : encodage CPU en lot et top-5 du FAISS existant.
- `write_reports()` : génération JSON et Markdown avec limites explicites.
- `main()` : commandes d'initialisation, revue, annotation et évaluation.
