# Évaluation de bout en bout

Généré le 2026-11-09T15:31:58+00:00, sans rejouer l'agent.

Questions jouées : 15 / 15 ; sans erreur : 15.
Modèles : groq / openai/gpt-oss-120b + multi-agent + reranker.

## Abstention (détection heuristique)

### Questions sans réponse

| Question | Issue | Abstention | Détectée par |
| --- | --- | --- | --- |
| Q14 | answer | oui | « documents fournis ne contiennent » |
| Q15 | answer | oui | « documents fournis ne contiennent » |

### Questions avec réponse

Abstentions à tort : 0 / 13 (0 %).

Une réponse qui donne une partie de l'information et signale un manque compte aussi ici : relire ces cas. Motifs recherchés (réponse en minuscules, sans accents) :

- `\b(?:documents?|passages?|sources?|corpus)\b[^.,;:]{0,40}?\b(?:ne |n')(?:permet|permettent|indique|indiquent|mentionne|mentionnent|precise|precisent|fournit|fournissent|donne|donnent|contient|contiennent|decrit|decrivent|aborde|abordent|evoque|evoquent|detaille|detaillent|comporte|comportent)\b`
- `\b(?:ne |n')(?:figure|figurent|apparait|apparaissent) pas dans (?:les|ces) (?:documents?|passages?|sources?)\b`
- `\babsente?s? des (?:documents|passages|sources)\b`
- `\baucune? (?:information|mention|donnee|passage|indication|element|detail)s?\b`
- `\bpas d'informations?\b`
- `\bn'(?:est|sont) pas (?:indiquee?s?|mentionnee?s?|precisee?s?|renseignee?s?|communiquee?s?|fournie?s?|detaillee?s?|disponibles?)\b`
- `\bne (?:peux|peut) pas (?:repondre|indiquer|preciser)\b`

## Recherche faite par l'agent

L'agent reçoit jusqu'à 10 passages en 2 recherches avec ses propres requêtes ; la recherche brute en reçoit 5 avec la question telle quelle. Le rappel de l'agent peut donc être plus élevé sans que sa requête soit meilleure.

| Question | Hit agent | Rappel agent | Hit@5 brut | R@5 brut | Recherches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1.00 | 0.50 | 1.00 | 0.75 | 1 |
| Q02 | 0.00 | 0.00 | 1.00 | 1.00 | 0 |
| Q03 | 1.00 | 0.75 | 1.00 | 0.50 | 1 |
| Q04 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q05 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q06 | 1.00 | 1.00 | 1.00 | 0.50 | 1 |
| Q07 ⚠ | 0.00 | 0.00 | 0.00 | 0.00 | 1 |
| Q08 | 1.00 | 0.50 | 1.00 | 0.50 | 1 |
| Q09 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q10 | 1.00 | 0.75 | 1.00 | 0.25 | 1 |
| Q11 ⚠ | 1.00 | 0.38 | 0.00 | 0.00 | 1 |
| Q12 ⚠ | 1.00 | 1.00 | 0.00 | 0.00 | 2 |
| Q13 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| **Moyenne** | 0.85 | 0.68 | 0.77 | 0.58 | |

### ⚠ Questions où la recherche brute n'avait trouvé aucun bon passage

- Q07 : l'agent n'a toujours aucun bon passage (rappel 0.00). Requêtes : defending against Kvaratskhelia advice.
- Q11 : l'agent a trouvé un bon passage (rappel 0.38). Requêtes : goalkeeper alternative to short passes high press.
- Q12 : l'agent a trouvé un bon passage (rappel 1.00). Requêtes : longest distance goal player distance UEFA technical report 2025/26; longest distance goal 2025/26 Champions League longest range shot.

## Coût par question

| Question | Recherches | Refusées | Tours | Tokens entrée | Tokens sortie | Latence (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1 | 0 | 2 | 2992 | 579 | 45.6 |
| Q02 | 0 | 0 | 1 | 1565 | 271 | 1.6 |
| Q03 | 1 | 0 | 2 | 3205 | 555 | 13.3 |
| Q04 | 1 | 0 | 2 | 3260 | 441 | 13.5 |
| Q05 | 1 | 0 | 2 | 3504 | 474 | 11.1 |
| Q06 | 1 | 0 | 2 | 3116 | 526 | 11.0 |
| Q07 | 1 | 0 | 2 | 3248 | 664 | 13.6 |
| Q08 | 1 | 0 | 2 | 3202 | 604 | 11.5 |
| Q09 | 1 | 0 | 2 | 3048 | 827 | 12.4 |
| Q10 | 1 | 0 | 2 | 3088 | 634 | 11.2 |
| Q11 | 1 | 0 | 2 | 3278 | 411 | 12.2 |
| Q12 | 2 | 0 | 3 | 7518 | 819 | 69.6 |
| Q13 | 1 | 0 | 2 | 3384 | 476 | 8.0 |
| Q14 | 1 | 0 | 2 | 3418 | 325 | 7.4 |
| Q15 | 1 | 0 | 2 | 3465 | 366 | 10.4 |
| **Moyenne** | 1.0 | 0.0 | 2.0 | 3419.4 | 531.5 | 16.8 |
| **Maximum** | 2.0 | 0.0 | 3.0 | 7518.0 | 827.0 | 69.6 |

Moyenne et maximum : questions sans erreur. Un processus charge E5 à sa première recherche : sa latence inclut ce chargement, ce qui peut gonfler le maximum.

## Routage

Route de secours `mixed` (agent complet) si le routeur échoue ou renvoie un JSON invalide.

| Question | Route | Statut | Raison | Tokens routeur | Latence routeur (s) |
| --- | --- | --- | --- | ---: | ---: |
| Q01 | documents | ok | question porte sur analyse UEFA de Vitinha | 355 | 0.9 |
| Q02 | live | ok | demande de statistiques de match récentes | 413 | 1.1 |
| Q03 | documents | ok | demande d'analyse tactique sur le comportement de Vitinha | 401 | 1.3 |
| Q04 | documents | ok | question porte sur un exercice d'entraînement décrit dans des sources documentaires | 430 | 0.6 |
| Q05 | documents | ok | question porte sur le comparatif de vitesse de jeu dans le rapport de scouting de Billy Carpenter | 402 | 0.7 |
| Q06 | documents | ok | demande de statistique spécifique tirée d'une analyse ou rapport | 511 | 0.9 |
| Q07 | documents | ok | demande d'analyse tactique contre un joueur | 378 | 0.5 |
| Q08 | documents | ok | question porte sur l'évaluation scouting des passes de Vitinha, donc analyse documentaire | 392 | 0.4 |
| Q09 | documents | ok | question sur analyse de scouting de joueur | 400 | 0.7 |
| Q10 | documents | ok | Demande d'analyse à partir de documents | 360 | 0.8 |
| Q11 | documents | ok | question porte sur une analyse tactique/technique du gardien | 384 | 1.5 |
| Q12 | documents | ok | question porte sur un détail d'un rapport/document | 411 | 1.0 |
| Q13 | documents | ok | question sur analyse tactique et raisonnement d'un expert | 414 | 1.7 |
| Q14 | documents | ok | demande d'information tirée de documents | 375 | 0.6 |
| Q15 | documents | ok | demande d'information tirée de documents | 389 | 0.6 |

Répartition : documents 14, live 1, mixed 0.

## Relecture

Relecture désactivée pour cette variante (sans `--verify`).

## Indice de citation (heuristique)

Cherche seulement « UEFA » et « Billy » ou « Carpenter » dans la réponse, pour les sources des passages annotés. Il ne vérifie ni la justesse de la citation, ni la section, ni la page ; une réponse citant « Scouting PSG » sans nommer Billy Carpenter compte comme non nommée.

| Question | Sources attendues | Nommées | Résultat |
| --- | --- | --- | --- |
| Q01 | UEFA | UEFA | oui |
| Q02 | UEFA | - | non |
| Q03 | Billy Carpenter, UEFA | UEFA | partiel |
| Q04 | UEFA | - | non |
| Q05 | Billy Carpenter | Billy Carpenter | oui |
| Q06 | Billy Carpenter | Billy Carpenter | oui |
| Q07 | Billy Carpenter | - | non |
| Q08 | Billy Carpenter | Billy Carpenter | oui |
| Q09 | Billy Carpenter | Billy Carpenter | oui |
| Q10 | Billy Carpenter, UEFA | Billy Carpenter | partiel |
| Q11 | UEFA | UEFA | oui |
| Q12 | UEFA | UEFA | oui |
| Q13 | UEFA | UEFA | oui |

## Notation humaine

| Périmètre | Questions notées | Exactitude (/2) | Fidélité (/2) | Source correcte |
| --- | ---: | ---: | ---: | ---: |
| Global | 0 | N/A | N/A | N/A |
| vitinha | 0 | N/A | N/A | N/A |
| scouting_statistiques | 0 | N/A | N/A | N/A |
| scouting_joueurs | 0 | N/A | N/A | N/A |
| multi_documents | 0 | N/A | N/A | N/A |
| rapport_uefa | 0 | N/A | N/A | N/A |
| sans_reponse_connue | 0 | N/A | N/A | N/A |

Non notées : Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q08, Q09, Q10, Q11, Q12, Q13, Q14, Q15.
Notes incomplètes : aucune.
Valeurs invalides, ignorées : aucune.
