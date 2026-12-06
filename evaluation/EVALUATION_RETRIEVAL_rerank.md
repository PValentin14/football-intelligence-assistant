# Évaluation quantitative du retrieval FAISS + reranker (cross-encoder/mmarco-mMiniLMv2-L12-H384-v1, 20 candidats)

Questions : 15 ; en attente : 0 ; validées avec réponse : 13 ; validées sans réponse : 2.

Les suggestions automatiques ne sont jamais utilisées comme vérité terrain.
Moyennes macro sur les seules questions avec réponse et annotations humaines complètes validées. Les métriques des questions en attente ou sans réponse sont N/A.

| Catégorie | Questions notées | P@1 | P@5 | R@5 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Global | 13 | 0.9231 | 0.2923 | 0.7500 | 0.9231 | 0.9231 |
| multi_documents | 1 | 1.0000 | 0.8000 | 1.0000 | 1.0000 | 1.0000 |
| rapport_uefa | 3 | 0.6667 | 0.2000 | 0.4167 | 0.6667 | 0.6667 |
| sans_reponse_connue | 0 | N/A | N/A | N/A | N/A | N/A |
| scouting_joueurs | 3 | 1.0000 | 0.2000 | 0.8333 | 1.0000 | 1.0000 |
| scouting_statistiques | 2 | 1.0000 | 0.3000 | 1.0000 | 1.0000 | 1.0000 |
| vitinha | 4 | 1.0000 | 0.3000 | 0.7500 | 1.0000 | 1.0000 |

## Conventions

- P@1 : le premier passage est-il pertinent ? P@5 : nombre de passages pertinents du top-5 divisé par 5, même si moins de cinq sont retournés.
- R@5 : passages pertinents retrouvés divisés par tous les passages pertinents annotés dans le corpus. Les chevauchements sont jugés séparément ; ne pas annoter seulement les cinq suggestions.
- Hit@5 : au moins un passage pertinent dans les cinq premiers. MRR@5 : inverse du rang du premier passage pertinent, ou zéro.
- Sans réponse connue : ne pas confondre absence de connaissance et absence de réponse prouvée dans le corpus. Seule une revue humaine peut valider « unanswerable ». Aucun score de réussite d’abstention n’est calculé : FAISS retourne des voisins sans seuil.
- Les scores cosinus ne sont pas des labels de pertinence. Le jeu est exploratoire, créé à partir du corpus, sans séparation développement/test indépendante.

## Analyse des questions échouées

### Q01 — Pourquoi Vitinha résiste-t-il au pressing selon l’analyse UEFA ?
Diagnostic : partial_recall. Passages pertinents manquants : 4405717d7c75f0c0bc89393a, 65664485b61d17484140c5a7.
### Q03 — Pourquoi Vitinha décroche-t-il près des défenseurs centraux dans la construction ?
Diagnostic : partial_recall. Passages pertinents manquants : 9eb8a4b5164d4a844e050d77, d5dcc3d343dcec5e98d3d93f.
### Q08 — Quelles forces et limites le scouting attribue-t-il aux passes de Vitinha ?
Diagnostic : partial_recall. Passages pertinents manquants : 9eb8a4b5164d4a844e050d77.
### Q11 — Quelle alternative aux passes courtes les gardiens utilisent-ils face au pressing haut ?
Diagnostic : partial_recall. Passages pertinents manquants : 0b9cc8ce7faadd748c31489c, 7523edf704eb73ab2adb47f5, a44f7fa06e2409f84aada919, c82c98690770c975c60fdc99, d839d3bb080f89a166fc3268, f86bf9423777daa34fd0ea5f.
### Q12 — Quel joueur inscrit le but de plus longue distance et à quelle distance selon le rapport ?
Diagnostic : no_relevant_in_top5. Passages pertinents manquants : 047c461f93508c6c43692100.

## Rang FAISS initial des passages pertinents (sur 20 candidats)

Le reranker ne trie que les 20 premiers candidats FAISS : un passage pertinent absent de cette liste ne peut pas être récupéré.

Passages pertinents hors des 20 candidats : 9 / 31.

- Q01 : `54fcd314434fd9f08a081427` rang 1 ; `6c1248cf5926ca1e902741af` rang 3 ; `4405717d7c75f0c0bc89393a` rang 4 ; `65664485b61d17484140c5a7` **hors des 20 candidats**.
- Q02 : `b5d6ef1de9c8efb4a10c12c1` rang 1.
- Q03 : `54fcd314434fd9f08a081427` rang 1 ; `e3cc959d7e6a312e004421c0` rang 4 ; `d5dcc3d343dcec5e98d3d93f` **hors des 20 candidats** ; `9eb8a4b5164d4a844e050d77` rang 19.
- Q04 : `4405717d7c75f0c0bc89393a` rang 1.
- Q05 : `9b2053adbe150d2d354284fc` rang 3.
- Q06 : `041a2117d8805a32ed8c7ccc` rang 1 ; `9b2053adbe150d2d354284fc` rang 12.
- Q07 : `f7f4e55ce75a9dba29ec7a8a` rang 8.
- Q08 : `dd306cd446c99428da0a91c9` rang 1 ; `9eb8a4b5164d4a844e050d77` rang 7.
- Q09 : `5f7133703937a31ef3c6c12e` rang 2.
- Q10 : `075f5dd51a8761772ee6d4fb` rang 1 ; `ebd0d066ef74127fff9ed8e7` rang 14 ; `94616c73da7a4bdcb4f4a26f` rang 11 ; `c7d6a9cadb15c4ce1bf925b7` rang 16.
- Q11 : `101c4eb2db18b4dbc493d0e0` rang 9 ; `f86bf9423777daa34fd0ea5f` **hors des 20 candidats** ; `c864fe763fad30e070575b42` rang 13 ; `7523edf704eb73ab2adb47f5` **hors des 20 candidats** ; `0b9cc8ce7faadd748c31489c` **hors des 20 candidats** ; `a44f7fa06e2409f84aada919` **hors des 20 candidats** ; `c82c98690770c975c60fdc99` **hors des 20 candidats** ; `d839d3bb080f89a166fc3268` **hors des 20 candidats**.
- Q12 : `047c461f93508c6c43692100` **hors des 20 candidats**.
- Q13 : `65506df7ed638db452e06b06` rang 1.

## Détail des recherches — les lignes pending ne sont pas évaluées

### Q01 [scored] — Pourquoi Vitinha résiste-t-il au pressing selon l’analyse UEFA ?
- Rang 1 ; cross-encoder 4.4447 ; FAISS rang 1 (0.8508) ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 2 ; cross-encoder 3.9302 ; FAISS rang 3 (0.8278) ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; cross-encoder 2.1079 ; FAISS rang 11 (0.8141) ; `9e96c61a7a7cc2a052f6496b` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [32].
- Rang 4 ; cross-encoder 1.7116 ; FAISS rang 2 (0.8403) ; `b5d6ef1de9c8efb4a10c12c1` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article body ; pages [].
- Rang 5 ; cross-encoder 1.1122 ; FAISS rang 5 (0.8221) ; `d6c0c77df2a5c0d1f0c5b175` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article summary ; pages [].
### Q02 [scored] — Combien de touches et de passes réussies Vitinha compte-t-il après les cinq premières journées ?
- Rang 1 ; cross-encoder 6.8631 ; FAISS rang 1 (0.8574) ; `b5d6ef1de9c8efb4a10c12c1` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article body ; pages [].
- Rang 2 ; cross-encoder 4.4177 ; FAISS rang 2 (0.8474) ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; cross-encoder 2.8466 ; FAISS rang 6 (0.8332) ; `9eb8a4b5164d4a844e050d77` ; Scouting PSG ; 👉 First phase ; pages [].
- Rang 4 ; cross-encoder 1.1192 ; FAISS rang 8 (0.8300) ; `d5dcc3d343dcec5e98d3d93f` ; Scouting PSG ; 👉 Nuno Mendes, left-back ; pages [].
- Rang 5 ; cross-encoder -0.2889 ; FAISS rang 14 (0.8196) ; `c19a699b46032452f538cd05` ; Technical Report 2025/26 ; AWARD WINNERS ; pages [68, 69].
### Q03 [scored] — Pourquoi Vitinha décroche-t-il près des défenseurs centraux dans la construction ?
- Rang 1 ; cross-encoder 5.4097 ; FAISS rang 1 (0.8472) ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 2 ; cross-encoder 3.2607 ; FAISS rang 4 (0.8308) ; `e3cc959d7e6a312e004421c0` ; Scouting PSG ; 👉 Consolidation phase ; pages [].
- Rang 3 ; cross-encoder 2.5701 ; FAISS rang 9 (0.8270) ; `51908ff0b540c3e98a8b59a6` ; Scouting PSG ; 👉 Defending in the middle and defensive thirds ; pages [].
- Rang 4 ; cross-encoder 2.3480 ; FAISS rang 6 (0.8277) ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 5 ; cross-encoder 2.1735 ; FAISS rang 12 (0.8260) ; `2e226f0e92e81fcf2e70c951` ; Scouting PSG ; 👉 The wide double-moves and underlaps ; pages [].
### Q04 [scored] — Quel exercice Solskjær conseille-t-il aux jeunes pour apprendre à scanner avant de recevoir ?
- Rang 1 ; cross-encoder 5.9501 ; FAISS rang 1 (0.8520) ; `4405717d7c75f0c0bc89393a` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Coaching reflection: Solskjær on 'seeing pictures' like Vitinha ; pages [].
- Rang 2 ; cross-encoder -3.3159 ; FAISS rang 19 (0.8048) ; `b5d6ef1de9c8efb4a10c12c1` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Article body ; pages [].
- Rang 3 ; cross-encoder -3.8842 ; FAISS rang 2 (0.8224) ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 4 ; cross-encoder -4.5576 ; FAISS rang 6 (0.8144) ; `b6836309cacb6660f19f810c` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [75].
- Rang 5 ; cross-encoder -4.7656 ; FAISS rang 3 (0.8170) ; `53c1a25fd9bb745d1f927491` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [74, 75].
### Q05 [scored] — Comment Billy Carpenter compare-t-il la vitesse de jeu du PSG et d’Arsenal ?
- Rang 1 ; cross-encoder 5.8846 ; FAISS rang 3 (0.8217) ; `9b2053adbe150d2d354284fc` ; Scouting PSG ; 🔵 Matchup overview ; pages [].
- Rang 2 ; cross-encoder 0.6462 ; FAISS rang 1 (0.8378) ; `13fef45095f1b8d9f3f4ceca` ; Scouting PSG ; I called in reinforcements to help me write a massive opposition report. Here are tactics, analytics, set pieces, selections, and how Arsenal can win the Champions League ; pages [].
- Rang 3 ; cross-encoder -0.0977 ; FAISS rang 8 (0.8183) ; `86e17e6e8ea873a459cd7c48` ; Scouting PSG ; **👉 Corners** ; pages [].
- Rang 4 ; cross-encoder -0.7053 ; FAISS rang 6 (0.8195) ; `e31a99628d62a9789ce4de35` ; Technical Report 2025/26 ; THE FINAL ; pages [12, 13].
- Rang 5 ; cross-encoder -0.9229 ; FAISS rang 16 (0.8145) ; `c2a9014174efb23440d34cfe` ; Scouting PSG ; **👉 Free kicks** ; pages [].
### Q06 [scored] — Quel taux de conversion des récupérations hautes en buts est attribué au PSG ?
- Rang 1 ; cross-encoder 6.2597 ; FAISS rang 1 (0.8422) ; `041a2117d8805a32ed8c7ccc` ; Scouting PSG ; 🔵 Matchup overview ; pages [].
- Rang 2 ; cross-encoder 2.0409 ; FAISS rang 12 (0.8031) ; `9b2053adbe150d2d354284fc` ; Scouting PSG ; 🔵 Matchup overview ; pages [].
- Rang 3 ; cross-encoder -0.9513 ; FAISS rang 7 (0.8086) ; `d5dcc3d343dcec5e98d3d93f` ; Scouting PSG ; 👉 Nuno Mendes, left-back ; pages [].
- Rang 4 ; cross-encoder -1.2659 ; FAISS rang 3 (0.8189) ; `c13d625359a435c8af36d7ff` ; Scouting PSG ; 👉 Shot profile ; pages [].
- Rang 5 ; cross-encoder -2.7976 ; FAISS rang 14 (0.8017) ; `5654784f7291d1d9352b7c00` ; Scouting PSG ; 👉 Achraf Hakimi, right-back ; pages [].
### Q07 [scored] — Quels conseils sont proposés pour défendre contre Kvaratskhelia ?
- Rang 1 ; cross-encoder 0.5779 ; FAISS rang 8 (0.7919) ; `f7f4e55ce75a9dba29ec7a8a` ; Scouting PSG ; 👉 Khvicha Kvaratskhelia, winger ; pages [].
- Rang 2 ; cross-encoder 0.3267 ; FAISS rang 2 (0.8091) ; `62b1e182033e88e2d20f99e4` ; Technical Report 2025/26 ; THE FINAL ; pages [14].
- Rang 3 ; cross-encoder 0.1371 ; FAISS rang 1 (0.8126) ; `ed97368ef8cbdd0fef5e30c2` ; Technical Report 2025/26 ; THE FINAL ; pages [14].
- Rang 4 ; cross-encoder -0.5483 ; FAISS rang 4 (0.7986) ; `dadfbc6c6a5690abe3bb9d2e` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [58, 59].
- Rang 5 ; cross-encoder -0.7004 ; FAISS rang 3 (0.8008) ; `4826b3a0568214668ec7483a` ; Technical Report 2025/26 ; AWARD WINNERS ; pages [65, 66].
### Q08 [scored] — Quelles forces et limites le scouting attribue-t-il aux passes de Vitinha ?
- Rang 1 ; cross-encoder 3.4765 ; FAISS rang 1 (0.8372) ; `dd306cd446c99428da0a91c9` ; Scouting PSG ; 👉 Vitinha, central midfielder ; pages [].
- Rang 2 ; cross-encoder 2.4334 ; FAISS rang 11 (0.8177) ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; cross-encoder 1.7112 ; FAISS rang 17 (0.8109) ; `50669ebb7eab110b025bcae0` ; Scouting PSG ; 👉 João Neves, central midfielder ; pages [].
- Rang 4 ; cross-encoder 1.4615 ; FAISS rang 2 (0.8324) ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 5 ; cross-encoder 0.8935 ; FAISS rang 5 (0.8290) ; `d5dcc3d343dcec5e98d3d93f` ; Scouting PSG ; 👉 Nuno Mendes, left-back ; pages [].
### Q09 [scored] — Quelles différences le scouting fait-il entre les passes et les conduites de Fabián Ruiz sous pression ?
- Rang 1 ; cross-encoder 5.6319 ; FAISS rang 2 (0.8301) ; `5f7133703937a31ef3c6c12e` ; Scouting PSG ; 👉 Fabián Ruiz, central midfielder ; pages [].
- Rang 2 ; cross-encoder 1.0564 ; FAISS rang 15 (0.8177) ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 3 ; cross-encoder 0.7966 ; FAISS rang 7 (0.8210) ; `17715745d68b487be9e3f1ff` ; Scouting PSG ; 👉 Matvei Safonov, keeper ; pages [].
- Rang 4 ; cross-encoder 0.6231 ; FAISS rang 9 (0.8204) ; `2d384eaf4527f56f33b2c77b` ; Scouting PSG ; 🔵 The players ; pages [].
- Rang 5 ; cross-encoder 0.0460 ; FAISS rang 6 (0.8212) ; `f57cede60d1d13689e802abf` ; Scouting PSG ; 👉 Warren Zaïre-Emery, central midfielder / right-back ; pages [].
### Q10 [scored] — Quels sont les points forts et les points faibles de Willian Pacho selon les documents ?
- Rang 1 ; cross-encoder 3.2755 ; FAISS rang 1 (0.8294) ; `075f5dd51a8761772ee6d4fb` ; Scouting PSG ; 👉 Willian Pacho, left CB ; pages [].
- Rang 2 ; cross-encoder -1.5722 ; FAISS rang 11 (0.8024) ; `94616c73da7a4bdcb4f4a26f` ; Scouting PSG ; **👉 Attacking levers (how we score):** ; pages [].
- Rang 3 ; cross-encoder -1.5991 ; FAISS rang 16 (0.7986) ; `c7d6a9cadb15c4ce1bf925b7` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [57, 58].
- Rang 4 ; cross-encoder -2.3402 ; FAISS rang 14 (0.7991) ; `ebd0d066ef74127fff9ed8e7` ; Scouting PSG ; 👉 Aerials and duels ; pages [].
- Rang 5 ; cross-encoder -2.4894 ; FAISS rang 12 (0.8023) ; `f7f4e55ce75a9dba29ec7a8a` ; Scouting PSG ; 👉 Khvicha Kvaratskhelia, winger ; pages [].
### Q11 [scored] — Quelle alternative aux passes courtes les gardiens utilisent-ils face au pressing haut ?
- Rang 1 ; cross-encoder 2.5983 ; FAISS rang 9 (0.8016) ; `101c4eb2db18b4dbc493d0e0` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [86].
- Rang 2 ; cross-encoder -1.0156 ; FAISS rang 18 (0.7955) ; `20f0e9b750df06ec8faf9b3d` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [30].
- Rang 3 ; cross-encoder -1.0790 ; FAISS rang 16 (0.7964) ; `9e96c61a7a7cc2a052f6496b` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [32].
- Rang 4 ; cross-encoder -1.8110 ; FAISS rang 17 (0.7961) ; `99650758183969f0a4ffdef6` ; Scouting PSG ; **👉 Corners** ; pages [].
- Rang 5 ; cross-encoder -2.2760 ; FAISS rang 13 (0.7985) ; `c864fe763fad30e070575b42` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [28, 29].
### Q12 [scored] — Quel joueur inscrit le but de plus longue distance et à quelle distance selon le rapport ?
- Rang 1 ; cross-encoder 1.1339 ; FAISS rang 1 (0.8222) ; `58e763fb76212b669981a66e` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [96, 97].
- Rang 2 ; cross-encoder 0.0792 ; FAISS rang 5 (0.8184) ; `a44f7fa06e2409f84aada919` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [42, 43].
- Rang 3 ; cross-encoder -0.2670 ; FAISS rang 7 (0.8169) ; `f86bf9423777daa34fd0ea5f` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [86, 87, 88].
- Rang 4 ; cross-encoder -0.5330 ; FAISS rang 3 (0.8210) ; `101c4eb2db18b4dbc493d0e0` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [86].
- Rang 5 ; cross-encoder -0.6871 ; FAISS rang 17 (0.8137) ; `7fb91293d81b6c5a65f91a13` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [99, 100].
### Q13 [scored] — Pourquoi Chris Carling insiste-t-il sur l’intensité des courses sans ballon ?
- Rang 1 ; cross-encoder 0.8779 ; FAISS rang 1 (0.7940) ; `65506df7ed638db452e06b06` ; Technical Report 2025/26 ; TECHNICAL ANALYSIS ; pages [97, 98].
- Rang 2 ; cross-encoder -4.9589 ; FAISS rang 20 (0.7812) ; `ed97368ef8cbdd0fef5e30c2` ; Technical Report 2025/26 ; THE FINAL ; pages [14].
- Rang 3 ; cross-encoder -5.1853 ; FAISS rang 11 (0.7846) ; `20a65c9e6a9aab23cbbe3080` ; Scouting PSG ; 👉 Ousmane Dembélé, forward ; pages [].
- Rang 4 ; cross-encoder -5.2426 ; FAISS rang 15 (0.7826) ; `e31a99628d62a9789ce4de35` ; Technical Report 2025/26 ; THE FINAL ; pages [12, 13].
- Rang 5 ; cross-encoder -5.3921 ; FAISS rang 18 (0.7818) ; `6a30fd8cfd64fb33e2703596` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [30, 31, 32].
### Q14 [known_unanswerable] — Quel est le salaire mensuel net exact de Vitinha selon ces trois documents ?
- Rang 1 ; cross-encoder -1.1730 ; FAISS rang 5 (0.8101) ; `6c1248cf5926ca1e902741af` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 2 ; cross-encoder -2.7180 ; FAISS rang 14 (0.7908) ; `dd306cd446c99428da0a91c9` ; Scouting PSG ; 👉 Vitinha, central midfielder ; pages [].
- Rang 3 ; cross-encoder -3.1547 ; FAISS rang 2 (0.8176) ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
- Rang 4 ; cross-encoder -3.7467 ; FAISS rang 4 (0.8106) ; `54fcd314434fd9f08a081427` ; Champions League Performance Insights: Vitinha's magic under the microscope ; Creativity and composure ; pages [].
- Rang 5 ; cross-encoder -4.3066 ; FAISS rang 7 (0.8042) ; `d5dcc3d343dcec5e98d3d93f` ; Scouting PSG ; 👉 Nuno Mendes, left-back ; pages [].
### Q15 [known_unanswerable] — Quel est le menu alimentaire quotidien détaillé de João Neves selon ces documents ?
- Rang 1 ; cross-encoder -2.1974 ; FAISS rang 1 (0.7958) ; `0acdf760b622f9e367b3e2cf` ; Technical Report 2025/26 ; MATCH STATS ; pages [15].
- Rang 2 ; cross-encoder -3.2941 ; FAISS rang 2 (0.7857) ; `50669ebb7eab110b025bcae0` ; Scouting PSG ; 👉 João Neves, central midfielder ; pages [].
- Rang 3 ; cross-encoder -4.5705 ; FAISS rang 9 (0.7662) ; `4bb266d6aeffd6ca331bcff8` ; Technical Report 2025/26 ; WINNING COACH ; pages [20].
- Rang 4 ; cross-encoder -5.1672 ; FAISS rang 15 (0.7639) ; `0a783d439eebc395c6de28fd` ; Technical Report 2025/26 ; WINNING COACH ; pages [18, 19].
- Rang 5 ; cross-encoder -6.4658 ; FAISS rang 8 (0.7675) ; `bd944ece1f78215df8cb2fe1` ; Technical Report 2025/26 ; ROAD TO BUDAPEST ; pages [34, 35, 36].

## Décision sur une recherche hybride

Décision non justifiée tant que les annotations ne sont pas validées. Après revue : analyser les questions manquées, la couverture par catégorie et les erreurs lexicales/sémantiques avant de comparer une autre méthode sur le même jeu figé.
