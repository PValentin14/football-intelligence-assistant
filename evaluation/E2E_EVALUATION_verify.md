# Évaluation de bout en bout

Généré le 2026-11-08T14:11:58+00:00, sans rejouer l'agent.

Questions jouées : 15 / 15 ; sans erreur : 14.
Modèles : groq / openai/gpt-oss-120b + relecture.
**En erreur, exclues des mesures :** Q12 (groq_rate_limit).

## Abstention (détection heuristique)

### Questions sans réponse

| Question | Issue | Abstention | Détectée par |
| --- | --- | --- | --- |
| Q14 | answer | oui | « documents ne permettent » |
| Q15 | answer | oui | « passages fournis ne contiennent » |

### Questions avec réponse

Abstentions à tort : 0 / 12 (0 %).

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
| Q11 ⚠ | 1.00 | 0.25 | 0.00 | 0.00 | 1 |
| Q13 | 1.00 | 1.00 | 1.00 | 1.00 | 1 |
| **Moyenne** | 0.92 | 0.67 | 0.83 | 0.62 | |

### ⚠ Questions où la recherche brute n'avait trouvé aucun bon passage

- Q07 : l'agent n'a toujours aucun bon passage (rappel 0.00). Requêtes : defending against Kvaratskhelia tactics.
- Q11 : l'agent a trouvé un bon passage (rappel 0.25). Requêtes : goalkeeper alternative to short passes high press.
- Q12 : non mesurée.

## Coût par question

| Question | Recherches | Refusées | Tours | Tokens entrée | Tokens sortie | Latence (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q01 | 1 | 0 | 2 | 6613 | 1996 | 94.4 |
| Q02 | 1 | 0 | 2 | 6722 | 582 | 35.3 |
| Q03 | 1 | 0 | 2 | 4861 | 736 | 3.2 |
| Q04 | 1 | 0 | 2 | 4919 | 355 | 2.2 |
| Q05 | 1 | 0 | 2 | 5149 | 410 | 2.4 |
| Q06 | 1 | 0 | 2 | 6714 | 1016 | 5.8 |
| Q07 | 1 | 0 | 2 | 4974 | 970 | 3.6 |
| Q08 | 1 | 0 | 2 | 4778 | 733 | 3.6 |
| Q09 | 1 | 0 | 2 | 7049 | 1924 | 6.2 |
| Q10 | 1 | 0 | 2 | 6458 | 1137 | 4.5 |
| Q11 | 1 | 0 | 2 | 4977 | 707 | 2.7 |
| Q12 (erreur) | 2 | 0 | 3 | 5576 | 320 | 30.2 |
| Q13 | 1 | 0 | 2 | 7345 | 1353 | 4.7 |
| Q14 | 1 | 0 | 2 | 6908 | 539 | 3.5 |
| Q15 | 1 | 0 | 2 | 7358 | 420 | 2.6 |
| **Moyenne** | 1.0 | 0.0 | 2.0 | 6058.9 | 919.9 | 12.5 |
| **Maximum** | 1.0 | 0.0 | 2.0 | 7358.0 | 1996.0 | 94.4 |

Moyenne et maximum : questions sans erreur. Un processus charge E5 à sa première recherche : sa latence inclut ce chargement, ce qui peut gonfler le maximum.

## Relecture

Relecture lancée : 14 / 14 questions sans erreur (jamais sans résultat d'outil réussi, ni après une abstention fixe).
- Réponses modifiées : 4
- Inchangées : 4
- Échecs, réponse provisoire gardée : 6 : Q03 (groq_rate_limit), Q04 (groq_rate_limit), Q05 (groq_rate_limit), Q07 (groq_rate_limit), Q08 (groq_rate_limit), Q11 (groq_rate_limit)

| Coût de la relecture | Moyenne | Maximum |
| --- | ---: | ---: |
| Tokens (entrée + sortie) | 2673 | 3457 |
| Latence (s) | 1.1 | 3.3 |

Part des tokens consommés par la relecture : 33 %.

Questions modifiées (détail dans la notation) : Q01 (0 élément(s) retiré(s) ou corrigé(s)), Q02 (0 élément(s) retiré(s) ou corrigé(s)), Q06 (1 élément(s) retiré(s) ou corrigé(s)), Q10 (0 élément(s) retiré(s) ou corrigé(s)).

## Indice de citation (heuristique)

Cherche seulement « UEFA » et « Billy » ou « Carpenter » dans la réponse, pour les sources des passages annotés. Il ne vérifie ni la justesse de la citation, ni la section, ni la page ; une réponse citant « Scouting PSG » sans nommer Billy Carpenter compte comme non nommée.

| Question | Sources attendues | Nommées | Résultat |
| --- | --- | --- | --- |
| Q01 | UEFA | UEFA | oui |
| Q02 | UEFA | UEFA | oui |
| Q03 | Billy Carpenter, UEFA | UEFA | partiel |
| Q04 | UEFA | UEFA | oui |
| Q05 | Billy Carpenter | Billy Carpenter | oui |
| Q06 | Billy Carpenter | - | non |
| Q07 | Billy Carpenter | - | non |
| Q08 | Billy Carpenter | Billy Carpenter | oui |
| Q09 | Billy Carpenter | Billy Carpenter | oui |
| Q10 | Billy Carpenter, UEFA | Billy Carpenter | partiel |
| Q11 | UEFA | UEFA | oui |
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
