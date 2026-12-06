# Évaluation de bout en bout

Généré le 2026-11-07T12:46:42+00:00, sans rejouer l'agent.

Questions jouées : 15 / 15 ; sans erreur : 15.
Modèles : groq / openai/gpt-oss-120b.

## Abstention (détection heuristique)

### Questions sans réponse

| Question | Issue | Abstention | Détectée par |
| --- | --- | --- | --- |
| Q14 | answer | oui | « passages renvoyes par la recherche ne contiennent » |
| Q15 | answer | oui | « passages disponibles ne permettent » |

### Questions avec réponse

Abstentions à tort : 1 / 13 (8 %).
- Q12 : « documents consultes ne contiennent »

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
| Q01 | 1.00 | 0.75 | 1.00 | 0.75 | 1 |
| Q02 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q03 | 1.00 | 0.25 | 1.00 | 0.50 | 1 |
| Q04 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q05 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q06 | 1.00 | 1.00 | 1.00 | 0.50 | 1 |
| Q07 ⚠ | 0.00 | 0.00 | 0.00 | 0.00 | 1 |
| Q08 | 1.00 | 0.50 | 1.00 | 0.50 | 1 |
| Q09 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| Q10 | 1.00 | 0.25 | 1.00 | 0.25 | 1 |
| Q11 ⚠ | 1.00 | 0.38 | 0.00 | 0.00 | 1 |
| Q12 ⚠ | 0.00 | 0.00 | 0.00 | 0.00 | 1 |
| Q13 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| **Moyenne** | 0.85 | 0.62 | 0.77 | 0.58 | |

### ⚠ Questions où la recherche brute n'avait trouvé aucun bon passage

- Q07 : l'agent n'a toujours aucun bon passage (rappel 0.00). Requêtes : defending against Kvaratskhelia advice.
- Q11 : l'agent a trouvé un bon passage (rappel 0.38). Requêtes : goalkeeper alternatives to short passes against high press tactics.
- Q12 : l'agent n'a toujours aucun bon passage (rappel 0.00). Requêtes : longest distance goal player distance UEFA technical report 2025/26.

## Coût par question

| Question | Recherches | Refusées | Tours | Tokens entrée | Tokens sortie | Latence (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1 | 0 | 2 | 4794 | 746 | 88.3 |
| Q02 | 1 | 0 | 2 | 4823 | 364 | 30.1 |
| Q03 | 1 | 0 | 2 | 4894 | 854 | 3.0 |
| Q04 | 1 | 0 | 2 | 4945 | 485 | 2.3 |
| Q05 | 1 | 0 | 2 | 5149 | 481 | 39.4 |
| Q06 | 1 | 0 | 2 | 4564 | 376 | 3.1 |
| Q07 | 1 | 0 | 2 | 4953 | 1004 | 3.7 |
| Q08 | 1 | 0 | 2 | 4778 | 1037 | 4.3 |
| Q09 | 1 | 0 | 2 | 4834 | 693 | 3.1 |
| Q10 | 1 | 0 | 2 | 4585 | 315 | 1.7 |
| Q11 | 1 | 0 | 2 | 4975 | 751 | 3.3 |
| Q12 | 1 | 0 | 2 | 5576 | 390 | 2.1 |
| Q13 | 1 | 0 | 2 | 5014 | 459 | 3.1 |
| Q14 | 1 | 0 | 2 | 4920 | 363 | 2.1 |
| Q15 | 1 | 0 | 2 | 5159 | 355 | 2.2 |
| **Moyenne** | 1.0 | 0.0 | 2.0 | 4930.9 | 578.2 | 12.8 |
| **Maximum** | 1.0 | 0.0 | 2.0 | 5576.0 | 1037.0 | 88.3 |

Moyenne et maximum : questions sans erreur. Un processus charge E5 à sa première recherche : sa latence inclut ce chargement, ce qui peut gonfler le maximum.

## Indice de citation (heuristique)

Cherche seulement « UEFA » et « Billy » ou « Carpenter » dans la réponse, pour les sources des passages annotés. Il ne vérifie ni la justesse de la citation, ni la section, ni la page ; une réponse citant « Scouting PSG » sans nommer Billy Carpenter compte comme non nommée.

| Question | Sources attendues | Nommées | Résultat |
| --- | --- | --- | --- |
| Q01 | UEFA | UEFA | oui |
| Q02 | UEFA | UEFA | oui |
| Q03 | Billy Carpenter, UEFA | Billy Carpenter, UEFA | oui |
| Q04 | UEFA | UEFA | oui |
| Q05 | Billy Carpenter | Billy Carpenter | oui |
| Q06 | Billy Carpenter | - | non |
| Q07 | Billy Carpenter | - | non |
| Q08 | Billy Carpenter | - | non |
| Q09 | Billy Carpenter | - | non |
| Q10 | Billy Carpenter, UEFA | Billy Carpenter | partiel |
| Q11 | UEFA | UEFA | oui |
| Q12 | UEFA | - | non |
| Q13 | UEFA | UEFA | oui |

## Notation humaine

| Périmètre | Questions notées | Exactitude (/2) | Fidélité (/2) | Source correcte |
| --- | ---: | ---: | ---: | ---: |
| Global | 15 | 1.53 | 1.67 | 77 % |
| vitinha | 4 | 1.50 | 1.50 | 100 % |
| scouting_statistiques | 2 | 2.00 | 2.00 | 100 % |
| scouting_joueurs | 3 | 1.33 | 1.00 | 33 % |
| multi_documents | 1 | 1.00 | 2.00 | 100 % |
| rapport_uefa | 3 | 1.33 | 2.00 | 67 % |
| sans_reponse_connue | 2 | 2.00 | 2.00 | N/A |

Non notées : aucune.
Notes incomplètes : aucune.
Valeurs invalides, ignorées : aucune.

## Extraits retirés

Deux réponses (Q04, Q13) citaient mot pour mot plus de 40 mots du corpus ; ces extraits ont été remplacés par un marqueur dans les fichiers publiés. Les notes ont été attribuées sur les réponses complètes.
