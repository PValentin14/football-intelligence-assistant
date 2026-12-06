# Propositions d'annotation Q02–Q15 – à vérifier par Valentin

Préparé par Claude Code. Rien n'est validé : aucune commande `--annotate` n'a été lancée et `retrieval_questions.json` n'a pas changé. Le détail de chaque jugement se trouve dans `notes_annotation.md`.

Les rangs viennent de `evaluation_results.json`, car `--review` affiche les passages dans l'ordre de l'index et non par rang.

Questions à relire en priorité, car les plus discutables : Q03, Q11, Q08, Q10, puis Q06.

## Récapitulatif

| Question | Passages retenus | Rangs dans le top-5 | Confiance | Cas limites |
|---|---|---|---|---|
| Q02 – Touches et passes de Vitinha | 1 | 1 | Haute | Aucun. |
| Q03 – Décrochage de Vitinha | 4 | 1, 4 (2 hors top-5) | Basse | Périmètre à trancher. Lecture stricte : 54fcd314 seul. Limites retenus : e3cc959d, d5dcc3d3, 9eb8a4b5. |
| Q04 – Exercice de Solskjær | 1 | 1 | Haute | Aucun. |
| Q05 – Vitesse de jeu PSG / Arsenal | 1 | 3 | Haute | bb305158 écarté (aucune comparaison). |
| Q06 – Conversion des récupérations hautes | 2 | 1 (1 hors top-5) | Haute | Limite écarté : a7cb49c9 (classement sans taux). La source donne un rythme par 90 minutes, pas un pourcentage. |
| Q07 – Défendre contre Kvaratskhelia | 1 | Aucun (hors top-5) | Haute | Aucun. |
| Q08 – Passes de Vitinha (scouting) | 2 | 1 (1 hors top-5) | Moyenne | Limite retenu : 9eb8a4b5. Hors périmètre mais pertinents sur le fond : 54fcd314, 6c1248cf, 65664485. |
| Q09 – Passes et conduites de Ruiz | 1 | 2 | Haute | Aucun. |
| Q10 – Points forts et faibles de Willian Pacho | 4 | 1 (3 hors top-5) | Moyenne | Limite retenu : c7d6a9ca (exemple d'un seul match, seul apport du rapport UEFA). 94616c73 retenu sur deux phrases. Écarté : 20f0e9b7. |
| Q11 – Alternative des gardiens | 8 | Aucun (8 hors top-5) | Basse sur la liste, haute sur la réponse | Limites retenus : c82c9869, d839d3bb. Limites écartés : 3d4a415e, 9eb8a4b5, 8c0474d1, 17715745. |
| Q12 – But le plus lointain | 1 | Aucun (hors top-5) | Haute | Aucun. Colonnes du PDF mélangées dans le passage. |
| Q13 – Chris Carling | 1 | 1 | Haute | Aucun. |
| Q14 – Salaire de Vitinha (sans réponse) | 0 | Sans objet | Haute | Aucun. |
| Q15 – Menu de João Neves (sans réponse) | 0 | Sans objet | Haute | 4bb266d6 parle de l'alimentation de Luis Enrique, pas de Neves. |

## Décisions à prendre

1. **Q03 et Q11 : que faire quand la question ne cite aucune source ?** J'ai appliqué la règle à la lettre (corpus entier). Pour Q03, cela ajoute trois passages du scouting ; une lecture limitée à l'article UEFA n'en garde qu'un.
2. **Niveau d'exigence pour les passages limites.** J'ai suivi le précédent de 65664485 en Q01 : un passage court est retenu s'il énonce explicitement un élément de réponse pour la bonne entité. Si tu préfères être plus strict, retire 9eb8a4b5 de Q08, c7d6a9ca de Q10, et c82c9869 et d839d3bb de Q11.

## Commandes `--annotate`

Ne les lance qu'après relecture, en ajustant les IDs selon tes décisions.

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q02 --annotator "Valentin" --answerability answerable --relevant b5d6ef1de9c8efb4a10c12c1 --complete-judgments --notes "Périmètre : corpus entier (aucune source citée). Réponse : Après les cinq premières journées, Vitinha compte 563 touches de balle et 476 passes réussies, deux totaux qu'aucun autre joueur n'atteint."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q03 --annotator "Valentin" --answerability answerable --relevant 54fcd314434fd9f08a081427 e3cc959d7e6a312e004421c0 d5dcc3d343dcec5e98d3d93f 9eb8a4b5164d4a844e050d77 --complete-judgments --notes "Périmètre : corpus entier (aucune source citée), scouting inclus. Réponse : Selon l'analyse UEFA, Vitinha décroche à côté des défenseurs centraux pour créer un 3 contre 2 à la relance. Selon le scouting, il compense aussi la faible implication de Safonov dans la construction et couvre le poste de central excentré quand Nuno Mendes monte."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q04 --annotator "Valentin" --answerability answerable --relevant 4405717d7c75f0c0bc89393a --complete-judgments --notes "Périmètre : propos de Solskjær, toutes sources. Réponse : Solskjær conseille des échauffements et des exercices techniques où les joueurs doivent regarder par-dessus leur épaule avant de recevoir le ballon, afin de prendre l'habitude de scanner avant son arrivée."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q05 --annotator "Valentin" --answerability answerable --relevant 9b2053adbe150d2d354284fc --complete-judgments --notes "Périmètre : document scouting_psg (Billy Carpenter). Réponse : Billy Carpenter présente le PSG comme l'équipe au jeu le plus lent de la Ligue des champions (1,42 m/s de vitesse directe) et Arsenal comme la 6e plus rapide (1,86 m/s). Sur les séquences de passes, le tempo d'Arsenal est 31 % plus rapide que celui du PSG."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q06 --annotator "Valentin" --answerability answerable --relevant 041a2117d8805a32ed8c7ccc 9b2053adbe150d2d354284fc --complete-judgments --notes "Périmètre : corpus entier (aucune source citée). Réponse : Le PSG convertit ses récupérations hautes en buts à hauteur de 0,44 par 90 minutes, le taux le plus élevé de la Ligue des champions."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q07 --annotator "Valentin" --answerability answerable --relevant f7f4e55ce75a9dba29ec7a8a --complete-judgments --notes "Périmètre : corpus entier (aucune source citée). Réponse : Il faut empêcher à tout prix son crochet suivi d'une frappe, l'orienter le long de la ligne et jamais vers l'intérieur sur son pied droit, rester patient sans se jeter et doubler le marquage près de la touche quand il conduit le ballon. Il faut aussi l'obliger à défendre, attaquer son poteau et faire courir en permanence le latéral dans son angle mort."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q08 --annotator "Valentin" --answerability answerable --relevant dd306cd446c99428da0a91c9 9eb8a4b5164d4a844e050d77 --complete-judgments --notes "Périmètre : document scouting_psg (sources UEFA exclues). Réponse : Le scouting lui attribue des passes résistantes au pressing, une excellente distribution, du jeu long et des passes en profondeur, avec 109 passes réussies par match de Ligue 1 et des feintes de corps pour ouvrir des lignes. Ses limites sont le pied gauche, les centres et les coups de pied arrêtés, et il est moins dynamique à la passe quand il n'est pas sous pression."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q09 --annotator "Valentin" --answerability answerable --relevant 5f7133703937a31ef3c6c12e --complete-judgments --notes "Périmètre : document scouting_psg. Réponse : Le scouting juge Fabián Ruiz généralement résistant au pressing comme passeur et pour protéger le ballon, avec une bonne distribution sous pression, mais pas comme porteur ou dribbleur. Il représente donc une menace moindre pour conduire le ballon dans l'espace."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q10 --annotator "Valentin" --answerability answerable --relevant 075f5dd51a8761772ee6d4fb ebd0d066ef74127fff9ed8e7 94616c73da7a4bdcb4f4a26f c7d6a9cadb15c4ce1bf925b7 --complete-judgments --notes "Périmètre : corpus entier. Réponse : Le scouting lui reconnaît comme points forts les duels aériens, la défense en un contre un et face au dribble, le placement, les tacles et les contres ainsi que la passe du pied gauche sous pression, et le rapport UEFA cite en exemple un de ses contres contre le Bayern. Ses points faibles sont la conduite de balle sous pression, la distribution et les passes progressives ou par-dessus la défense, ainsi que sa tendance à suivre le ballon et son joueur, qui peut le sortir de sa position."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q11 --annotator "Valentin" --answerability answerable --relevant 101c4eb2db18b4dbc493d0e0 f86bf9423777daa34fd0ea5f c864fe763fad30e070575b42 7523edf704eb73ab2adb47f5 0b9cc8ce7faadd748c31489c a44f7fa06e2409f84aada919 c82c98690770c975c60fdc99 d839d3bb080f89a166fc3268 --complete-judgments --notes "Périmètre : corpus entier (aucune source citée) ; passage retenu si le jeu long du gardien est lié à la pression adverse. Réponse : Face au pressing haut, des gardiens jouent long plutôt que court : ils passent au-dessus de la pression, derrière la défense adverse. Le rapport cite notamment Urbig, Courtois, Raya et Safonov."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q12 --annotator "Valentin" --answerability answerable --relevant 047c461f93508c6c43692100 --complete-judgments --notes "Périmètre : rapport technique UEFA. Réponse : Selon le rapport, Arda Güler (Real Madrid) inscrit le but de plus longue distance de la saison, à 35,8 m, contre le Bayern en quart de finale retour."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q13 --annotator "Valentin" --answerability answerable --relevant 65506df7ed638db452e06b06 --complete-judgments --notes "Périmètre : propos de Chris Carling, rapport technique UEFA. Réponse : Pour Chris Carling, c'est la mesure la plus importante : elle indique si les joueurs savent presser et effectuer la transition à haute vitesse dans les courts instants qui suivent la perte du ballon. Dans un grand championnat européen, le rapport entre courses sans ballon et avec ballon était le meilleur prédicteur de succès parmi les données de course."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q14 --annotator "Valentin" --answerability unanswerable --complete-judgments --notes "Périmètre : les trois documents. Réponse : Les trois documents n'indiquent pas le salaire de Vitinha. Cela ne dit rien de ce salaire en dehors de ce corpus."
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q15 --annotator "Valentin" --answerability unanswerable --complete-judgments --notes "Périmètre : les trois documents. Réponse : Les documents ne décrivent pas le menu alimentaire de João Neves. Cela ne dit rien de son alimentation en dehors de ce corpus."
```
