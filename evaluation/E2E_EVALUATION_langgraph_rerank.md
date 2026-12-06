# Évaluation de bout en bout

Généré le 2026-11-09T14:17:29+00:00, sans rejouer l'agent.

Questions jouées : 15 / 15 ; sans erreur : 15.
Modèles : groq / openai/gpt-oss-120b + LangGraph + reranker.

## Abstention (détection heuristique)

### Questions sans réponse

| Question | Issue | Abstention | Détectée par |
| --- | --- | --- | --- |
| Q14 | answer | oui | « passages obtenus ne contiennent » |
| Q15 | answer | oui | « aucune information » |

### Questions avec réponse

Abstentions à tort : 1 / 13 (8 %).
- Q12 : « documents consultes ne permettent »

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
| Q02 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q03 | 1.00 | 0.50 | 1.00 | 0.50 | 1 |
| Q04 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q05 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q06 | 1.00 | 1.00 | 1.00 | 0.50 | 1 |
| Q07 ⚠ | 0.00 | 0.00 | 0.00 | 0.00 | 1 |
| Q08 | 1.00 | 0.50 | 1.00 | 0.50 | 1 |
| Q09 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q10 | 1.00 | 0.75 | 1.00 | 0.25 | 1 |
| Q11 ⚠ | 1.00 | 0.50 | 0.00 | 0.00 | 1 |
| Q12 ⚠ | 0.00 | 0.00 | 0.00 | 0.00 | 1 |
| Q13 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| **Moyenne** | 0.85 | 0.67 | 0.77 | 0.58 | |

### ⚠ Questions où la recherche brute n'avait trouvé aucun bon passage

- Q07 : l'agent n'a toujours aucun bon passage (rappel 0.00). Requêtes : defending against Kvaratskhelia advice.
- Q11 : l'agent a trouvé un bon passage (rappel 0.50). Requêtes : goalkeeper alternative to short passes against high press.
- Q12 : l'agent n'a toujours aucun bon passage (rappel 0.00). Requêtes : longest distance goal player distance report UEFA 2025/26.

## Coût par question

| Question | Recherches | Refusées | Tours | Tokens entrée | Tokens sortie | Latence (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1 | 0 | 2 | 4674 | 739 | 28.0 |
| Q02 | 1 | 0 | 2 | 4748 | 301 | 6.2 |
| Q03 | 1 | 0 | 2 | 4994 | 898 | 8.6 |
| Q04 | 1 | 0 | 2 | 4941 | 401 | 6.5 |
| Q05 | 1 | 0 | 2 | 5189 | 431 | 6.2 |
| Q06 | 1 | 0 | 2 | 4794 | 476 | 6.9 |
| Q07 | 1 | 0 | 2 | 4929 | 1020 | 7.7 |
| Q08 | 1 | 0 | 2 | 4880 | 556 | 8.7 |
| Q09 | 1 | 0 | 2 | 4749 | 787 | 8.1 |
| Q10 | 1 | 0 | 2 | 4765 | 868 | 6.9 |
| Q11 | 1 | 0 | 2 | 4939 | 599 | 10.4 |
| Q12 | 1 | 0 | 2 | 5036 | 724 | 11.4 |
| Q13 | 1 | 0 | 2 | 5063 | 610 | 7.1 |
| Q14 | 1 | 0 | 2 | 5097 | 379 | 6.5 |
| Q15 | 1 | 0 | 2 | 5189 | 392 | 6.8 |
| **Moyenne** | 1.0 | 0.0 | 2.0 | 4932.5 | 612.1 | 9.1 |
| **Maximum** | 1.0 | 0.0 | 2.0 | 5189.0 | 1020.0 | 28.0 |

Moyenne et maximum : questions sans erreur. Un processus charge E5 à sa première recherche : sa latence inclut ce chargement, ce qui peut gonfler le maximum.

## Relecture

Relecture désactivée pour cette variante (sans `--verify`).

## Indice de citation (heuristique)

Cherche seulement « UEFA » et « Billy » ou « Carpenter » dans la réponse, pour les sources des passages annotés. Il ne vérifie ni la justesse de la citation, ni la section, ni la page ; une réponse citant « Scouting PSG » sans nommer Billy Carpenter compte comme non nommée.

| Question | Sources attendues | Nommées | Résultat |
| --- | --- | --- | --- |
| Q01 | UEFA | UEFA | oui |
| Q02 | UEFA | UEFA | oui |
| Q03 | Billy Carpenter, UEFA | Billy Carpenter, UEFA | oui |
| Q04 | UEFA | UEFA | oui |
| Q05 | Billy Carpenter | Billy Carpenter | oui |
| Q06 | Billy Carpenter | Billy Carpenter | oui |
| Q07 | Billy Carpenter | - | non |
| Q08 | Billy Carpenter | Billy Carpenter | oui |
| Q09 | Billy Carpenter | Billy Carpenter | oui |
| Q10 | Billy Carpenter, UEFA | UEFA | partiel |
| Q11 | UEFA | UEFA | oui |
| Q12 | UEFA | UEFA | oui |
| Q13 | UEFA | UEFA | oui |

## Notation humaine

| Périmètre | Questions notées | Exactitude (/2) | Fidélité (/2) | Source correcte |
| --- | ---: | ---: | ---: | ---: |
| Global | 15 | 1.67 | 1.53 | 85 % |
| vitinha | 4 | 1.75 | 1.50 | 100 % |
| scouting_statistiques | 2 | 2.00 | 2.00 | 100 % |
| scouting_joueurs | 3 | 1.33 | 1.33 | 67 % |
| multi_documents | 1 | 2.00 | 1.00 | 100 % |
| rapport_uefa | 3 | 1.33 | 1.33 | 67 % |
| sans_reponse_connue | 2 | 2.00 | 2.00 | N/A |

Non notées : aucune.
Notes incomplètes : aucune.
Valeurs invalides, ignorées : aucune.
