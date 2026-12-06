# Évaluation quantitative du retrieval FAISS

Questions : 15 ; en attente : 0 ; validées avec réponse : 13 ; validées sans réponse : 2.

Les suggestions automatiques ne sont jamais utilisées comme vérité terrain.
Moyennes macro sur les seules questions avec réponse et annotations humaines complètes validées. Les métriques des questions en attente ou sans réponse sont N/A.

| Catégorie | Questions notées | P@1 | P@5 | R@5 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Global | 13 | 0.6154 | 0.2000 | 0.5769 | 0.7692 | 0.6795 |
| multi_documents | 1 | 1.0000 | 0.2000 | 0.2500 | 1.0000 | 1.0000 |
| rapport_uefa | 3 | 0.3333 | 0.0667 | 0.3333 | 0.3333 | 0.3333 |
| sans_reponse_connue | 0 | N/A | N/A | N/A | N/A | N/A |
| scouting_joueurs | 3 | 0.3333 | 0.1333 | 0.5000 | 0.6667 | 0.5000 |
| scouting_statistiques | 2 | 0.5000 | 0.2000 | 0.7500 | 1.0000 | 0.6667 |
| vitinha | 4 | 1.0000 | 0.3500 | 0.8125 | 1.0000 | 1.0000 |

## Conventions

- P@1 : le premier passage est-il pertinent ? P@5 : nombre de passages pertinents du top-5 divisé par 5, même si moins de cinq sont retournés.
- R@5 : passages pertinents retrouvés divisés par tous les passages pertinents annotés dans le corpus. Les chevauchements sont jugés séparément ; ne pas annoter seulement les cinq suggestions.
- Hit@5 : au moins un passage pertinent dans les cinq premiers. MRR@5 : inverse du rang du premier passage pertinent, ou zéro.
- Sans réponse connue : ne pas confondre absence de connaissance et absence de réponse prouvée dans le corpus. Seule une revue humaine peut valider « unanswerable ». Aucun score de réussite d’abstention n’est calculé : FAISS retourne des voisins sans seuil.
- Les scores cosinus ne sont pas des labels de pertinence. Le jeu est exploratoire, créé à partir du corpus, sans séparation développement/test indépendante.

## Analyse des questions échouées

### Q01 — Pourquoi Vitinha résiste-t-il au pressing selon l’analyse UEFA ?
Diagnostic : partial_recall. Passages pertinents manquants : 65664485b61d17484140c5a7.
### Q03 — Pourquoi Vitinha décroche-t-il près des défenseurs centraux dans la construction ?
Diagnostic : partial_recall. Passages pertinents manquants : 9eb8a4b5164d4a844e050d77, d5dcc3d343dcec5e98d3d93f.
### Q05 — Comment Billy Carpenter compare-t-il la vitesse de jeu du PSG et d’Arsenal ?
Diagnostic : first_result_irrelevant. Passages pertinents manquants : aucun.
### Q06 — Quel taux de conversion des récupérations hautes en buts est attribué au PSG ?
Diagnostic : partial_recall. Passages pertinents manquants : 9b2053adbe150d2d354284fc.
### Q07 — Quels conseils sont proposés pour défendre contre Kvaratskhelia ?
Diagnostic : no_relevant_in_top5. Passages pertinents manquants : f7f4e55ce75a9dba29ec7a8a.
### Q08 — Quelles forces et limites le scouting attribue-t-il aux passes de Vitinha ?
Diagnostic : partial_recall. Passages pertinents manquants : 9eb8a4b5164d4a844e050d77.
### Q09 — Quelles différences le scouting fait-il entre les passes et les conduites de Fabián Ruiz sous pression ?
Diagnostic : first_result_irrelevant. Passages pertinents manquants : aucun.
### Q10 — Quels sont les points forts et les points faibles de Willian Pacho selon les documents ?
Diagnostic : partial_recall. Passages pertinents manquants : 94616c73da7a4bdcb4f4a26f, c7d6a9cadb15c4ce1bf925b7, ebd0d066ef74127fff9ed8e7.
### Q11 — Quelle alternative aux passes courtes les gardiens utilisent-ils face au pressing haut ?
Diagnostic : no_relevant_in_top5. Passages pertinents manquants : 0b9cc8ce7faadd748c31489c, 101c4eb2db18b4dbc493d0e0, 7523edf704eb73ab2adb47f5, a44f7fa06e2409f84aada919, c82c98690770c975c60fdc99, c864fe763fad30e070575b42, d839d3bb080f89a166fc3268, f86bf9423777daa34fd0ea5f.
### Q12 — Quel joueur inscrit le but de plus longue distance et à quelle distance selon le rapport ?
Diagnostic : no_relevant_in_top5. Passages pertinents manquants : 047c461f93508c6c43692100.

## Détail des recherches — les lignes pending ne sont pas évaluées

### Q01 [scored] — Pourquoi Vitinha résiste-t-il au pressing selon l’analyse UEFA ?
- Rang 1 ; 0.8508 ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 2 ; 0.8403 ; `b5d6ef1de9c8efb4a10c12c1` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article body ; pages [].
- Rang 3 ; 0.8278 ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 4 ; 0.8249 ; `4405717d7c75f0c0bc89393a` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Coaching reflection: Solskjær on 'seeing pictures' like Vitinha ; pages [].
- Rang 5 ; 0.8221 ; `d6c0c77df2a5c0d1f0c5b175` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article summary ; pages [].
### Q02 [scored] — Combien de touches et de passes réussies Vitinha compte-t-il après les cinq premières journées ?
- Rang 1 ; 0.8574 ; `b5d6ef1de9c8efb4a10c12c1` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article body ; pages [].
- Rang 2 ; 0.8474 ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; 0.8434 ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 4 ; 0.8426 ; `d6c0c77df2a5c0d1f0c5b175` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article summary ; pages [].
- Rang 5 ; 0.8357 ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
### Q03 [scored] — Pourquoi Vitinha décroche-t-il près des défenseurs centraux dans la construction ?
- Rang 1 ; 0.8472 ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 2 ; 0.8397 ; `77c1960acd318f4a19c7294f` ; Scouting PSG ; 👉 Rest shape, defensive transition and counterpress ; pages [].
- Rang 3 ; 0.8380 ; `e8cb1f02dee822afde1d3322` ; Scouting PSG ; 👉 First phase ; pages [].
- Rang 4 ; 0.8308 ; `e3cc959d7e6a312e004421c0` ; Scouting PSG ; 👉 Consolidation phase ; pages [].
- Rang 5 ; 0.8302 ; `4405717d7c75f0c0bc89393a` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Coaching reflection: Solskjær on 'seeing pictures' like Vitinha ; pages [].
### Q04 [scored] — Quel exercice Solskjær conseille-t-il aux jeunes pour apprendre à scanner avant de recevoir ?
- Rang 1 ; 0.8520 ; `4405717d7c75f0c0bc89393a` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Coaching reflection: Solskjær on 'seeing pictures' like Vitinha ; pages [].
- Rang 2 ; 0.8224 ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; 0.8170 ; `53c1a25fd9bb745d1f927491` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [74, 75].
- Rang 4 ; 0.8156 ; `3d4a415eca57a8f23b607c9c` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [46, 47].
- Rang 5 ; 0.8155 ; `e8cb1f02dee822afde1d3322` ; Scouting PSG ; 👉 First phase ; pages [].
### Q05 [scored] — Comment Billy Carpenter compare-t-il la vitesse de jeu du PSG et d’Arsenal ?
- Rang 1 ; 0.8378 ; `13fef45095f1b8d9f3f4ceca` ; Scouting PSG ; I called in reinforcements to help me write a massive opposition report. Here are tactics, analytics, set pieces, selections, and how Arsenal can win the Champions League ; pages [].
- Rang 2 ; 0.8231 ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
- Rang 3 ; 0.8217 ; `9b2053adbe150d2d354284fc` ; Scouting PSG ; 🔵 Matchup overview ; pages [].
- Rang 4 ; 0.8212 ; `e8cb1f02dee822afde1d3322` ; Scouting PSG ; 👉 First phase ; pages [].
- Rang 5 ; 0.8197 ; `dadfbc6c6a5690abe3bb9d2e` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [58, 59].
### Q06 [scored] — Quel taux de conversion des récupérations hautes en buts est attribué au PSG ?
- Rang 1 ; 0.8422 ; `041a2117d8805a32ed8c7ccc` ; Scouting PSG ; 🔵 Matchup overview ; pages [].
- Rang 2 ; 0.8191 ; `08608e4ec15110a3936dd027` ; Scouting PSG ; 👉 Referee ; pages [].
- Rang 3 ; 0.8189 ; `c13d625359a435c8af36d7ff` ; Scouting PSG ; 👉 Shot profile ; pages [].
- Rang 4 ; 0.8153 ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
- Rang 5 ; 0.8116 ; `9405bd65c91caf5b970f88f8` ; Scouting PSG ; 🔵 Out-of-possession vulnerabilities ; pages [].
### Q07 [scored] — Quels conseils sont proposés pour défendre contre Kvaratskhelia ?
- Rang 1 ; 0.8126 ; `ed97368ef8cbdd0fef5e30c2` ; Technical Report 2025/26 ; THE FINAL ; pages [14].
- Rang 2 ; 0.8091 ; `62b1e182033e88e2d20f99e4` ; Technical Report 2025/26 ; THE FINAL ; pages [14].
- Rang 3 ; 0.8008 ; `4826b3a0568214668ec7483a` ; Technical Report 2025/26 ; AWARD WINNERS ; pages [65, 66].
- Rang 4 ; 0.7986 ; `dadfbc6c6a5690abe3bb9d2e` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [58, 59].
- Rang 5 ; 0.7979 ; `c7d6a9cadb15c4ce1bf925b7` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [57, 58].
### Q08 [scored] — Quelles forces et limites le scouting attribue-t-il aux passes de Vitinha ?
- Rang 1 ; 0.8372 ; `dd306cd446c99428da0a91c9` ; Scouting PSG ; 👉 Vitinha, central midfielder ; pages [].
- Rang 2 ; 0.8324 ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; 0.8316 ; `e8cb1f02dee822afde1d3322` ; Scouting PSG ; 👉 First phase ; pages [].
- Rang 4 ; 0.8295 ; `77c1960acd318f4a19c7294f` ; Scouting PSG ; 👉 Rest shape, defensive transition and counterpress ; pages [].
- Rang 5 ; 0.8290 ; `d5dcc3d343dcec5e98d3d93f` ; Scouting PSG ; 👉 Nuno Mendes, left-back ; pages [].
### Q09 [scored] — Quelles différences le scouting fait-il entre les passes et les conduites de Fabián Ruiz sous pression ?
- Rang 1 ; 0.8320 ; `e8cb1f02dee822afde1d3322` ; Scouting PSG ; 👉 First phase ; pages [].
- Rang 2 ; 0.8301 ; `5f7133703937a31ef3c6c12e` ; Scouting PSG ; 👉 Fabián Ruiz, central midfielder ; pages [].
- Rang 3 ; 0.8292 ; `77c1960acd318f4a19c7294f` ; Scouting PSG ; 👉 Rest shape, defensive transition and counterpress ; pages [].
- Rang 4 ; 0.8250 ; `7523edf704eb73ab2adb47f5` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [55].
- Rang 5 ; 0.8220 ; `51908ff0b540c3e98a8b59a6` ; Scouting PSG ; 👉 Defending in the middle and defensive thirds ; pages [].
### Q10 [scored] — Quels sont les points forts et les points faibles de Willian Pacho selon les documents ?
- Rang 1 ; 0.8294 ; `075f5dd51a8761772ee6d4fb` ; Scouting PSG ; 👉 Willian Pacho, left CB ; pages [].
- Rang 2 ; 0.8149 ; `1a60f5191402d140184d4d2e` ; Scouting PSG ; 👉 Marquinhos, right CB ; pages [].
- Rang 3 ; 0.8129 ; `dd306cd446c99428da0a91c9` ; Scouting PSG ; 👉 Vitinha, central midfielder ; pages [].
- Rang 4 ; 0.8091 ; `d5dcc3d343dcec5e98d3d93f` ; Scouting PSG ; 👉 Nuno Mendes, left-back ; pages [].
- Rang 5 ; 0.8080 ; `5654784f7291d1d9352b7c00` ; Scouting PSG ; 👉 Achraf Hakimi, right-back ; pages [].
### Q11 [scored] — Quelle alternative aux passes courtes les gardiens utilisent-ils face au pressing haut ?
- Rang 1 ; 0.8114 ; `77c1960acd318f4a19c7294f` ; Scouting PSG ; 👉 Rest shape, defensive transition and counterpress ; pages [].
- Rang 2 ; 0.8112 ; `dd306cd446c99428da0a91c9` ; Scouting PSG ; 👉 Vitinha, central midfielder ; pages [].
- Rang 3 ; 0.8084 ; `a2463c2ccec74f83a374cecc` ; Scouting PSG ; **👉 Throw-ins** ; pages [].
- Rang 4 ; 0.8072 ; `9f3cbbef0004b440bdd169d5` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [53, 54].
- Rang 5 ; 0.8065 ; `e8cb1f02dee822afde1d3322` ; Scouting PSG ; 👉 First phase ; pages [].
### Q12 [scored] — Quel joueur inscrit le but de plus longue distance et à quelle distance selon le rapport ?
- Rang 1 ; 0.8222 ; `58e763fb76212b669981a66e` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [96, 97].
- Rang 2 ; 0.8220 ; `7523edf704eb73ab2adb47f5` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [55].
- Rang 3 ; 0.8210 ; `101c4eb2db18b4dbc493d0e0` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [86].
- Rang 4 ; 0.8185 ; `20395b52017d5b1ff44096f5` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [55, 56].
- Rang 5 ; 0.8184 ; `a44f7fa06e2409f84aada919` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [42, 43].
### Q13 [scored] — Pourquoi Chris Carling insiste-t-il sur l’intensité des courses sans ballon ?
- Rang 1 ; 0.7940 ; `65506df7ed638db452e06b06` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [97, 98].
- Rang 2 ; 0.7890 ; `2711b4f6e9f8b11983fe827d` ; Scouting PSG ; 🔵 Set pieces ; pages [].
- Rang 3 ; 0.7890 ; `59c4f1b175fcfda1cf9de330` ; Scouting PSG ; 👉 Trailers ; pages [].
- Rang 4 ; 0.7886 ; `c86fbfa22423617da3b999bc` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [51, 52].
- Rang 5 ; 0.7875 ; `dd306cd446c99428da0a91c9` ; Scouting PSG ; 👉 Vitinha, central midfielder ; pages [].
### Q14 [known_unanswerable] — Quel est le salaire mensuel net exact de Vitinha selon ces trois documents ?
- Rang 1 ; 0.8194 ; `b5d6ef1de9c8efb4a10c12c1` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article body ; pages [].
- Rang 2 ; 0.8176 ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
- Rang 3 ; 0.8140 ; `4405717d7c75f0c0bc89393a` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Coaching reflection: Solskjær on 'seeing pictures' like Vitinha ; pages [].
- Rang 4 ; 0.8106 ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 5 ; 0.8101 ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
### Q15 [known_unanswerable] — Quel est le menu alimentaire quotidien détaillé de João Neves selon ces documents ?
- Rang 1 ; 0.7958 ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
- Rang 2 ; 0.7857 ; `50669ebb7eab110b025bcae0` ; Scouting PSG ; 👉 João Neves, central midfielder ; pages [].
- Rang 3 ; 0.7725 ; `94616c73da7a4bdcb4f4a26f` ; Scouting PSG ; **👉 Attacking levers (how we score):** ; pages [].
- Rang 4 ; 0.7721 ; `0ba6f7246edf877c4c297646` ; Technical Report 2025/26 ; WINNING COACH ; pages [20, 21].
- Rang 5 ; 0.7707 ; `51908ff0b540c3e98a8b59a6` ; Scouting PSG ; 👉 Defending in the middle and defensive thirds ; pages [].

## Décision sur une recherche hybride

Décision non justifiée tant que les annotations ne sont pas validées. Après revue : analyser les questions manquées, la couverture par catégorie et les erreurs lexicales/sémantiques avant de comparer une autre méthode sur le même jeu figé.
