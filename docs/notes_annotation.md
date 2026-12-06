# Notes d'annotation – évaluation du retrieval

Annotateur : Valentin
Règle : un passage est pertinent seulement s'il apporte une partie de la réponse, pas s'il mentionne seulement le joueur ou le thème. Deux passages qui se chevauchent sont jugés séparément.

---

## Q01 – Pourquoi Vitinha résiste-t-il au pressing selon l'analyse UEFA ?

- Catégorie : vitinha
- Indice de lecture : « invites pressure »
- Information recherchée (en une ligne) :
- Choix de périmètre : les citations de Solskjær (observateur technique UEFA) comptent-elles comme « analyse UEFA » ? →

### Top-5 (`--review Q01`)

| Rang | ID (chunk_id) | Section | Pertinent | Pourquoi |
|---|---|---|---|---|
| 1 | 54fcd314434fd9f08a081427 | Creativity and composure | Oui | Il y a des passages qui parle de la pression mises par des joueurs adverses sur lui et des explications sur comment il échappe à la pression mise par l'adversaire pour quand même trouver des solutions. |
| 2 | b5d6ef1de9c8efb4a10c12c1 | Article body | Non | Le texte mentionne des bonnes statistiques de passes de Vitinha mais n'explique en rien pourquoi il résiste à la pression. |
| 3 | 6c1248cf5926ca1e902741af | Creativity and composure | Oui | On ne parle pas trop directement de pression sur lui, mais on mentionne ses déplacements, la précision de ses passes qui lui permettent indirectement de dépasser la pression des adversaires.  |
| 4 | 4405717d7c75f0c0bc89393a | Coaching reflection: Solskjær on 'seeing pictures' like Vitinha | Oui  | On ne parle pas trop directement de pression sur lui, mais on mentionne ses qualités de vision et d'intelligence de jeu qui lui permettent indirectement de dépasser la pression des adversaires.   |
| 5 | d6c0c77df2a5c0d1f0c5b175 | Article summary | Non | Aucune analyse de son jeu, c'est juste un texte qui dit à quel poste il joue. Aucune mention de la pression. |

### Recherches `--find`

| Mots-clés | Passages trouvés (ID) | Commentaire |
|---|---|---|
| | | |
| | | |
| | | |

### Passages pertinents hors top-5

| ID (chunk_id) | Section | Pertinent | Pourquoi |
|---|---|---|---|
| 65664485b61d17484140c5a7 | AWARD WINNERS (rapport technique UEFA, p. 65) | Oui | Dans sa fiche « équipe de la saison », l'UEFA souligne sa capacité à garder le ballon dans les espaces réduits : même type de raison que le rang 4. Passage limite (une demi-phrase, colonnes du PDF mélangées). |

### IDs retenus (complets)

- 54fcd314434fd9f08a081427
- 6c1248cf5926ca1e902741af
- 4405717d7c75f0c0bc89393a
- 65664485b61d17484140c5a7

### Réponse attendue (1–2 phrases)

> Selon l'UEFA, Vitinha résiste au pressing grâce à son calme et à sa lecture du jeu : il scanne en permanence, lit la pression et se replace pour se rendre disponible, allant jusqu'à inviter le pressing pour attirer les adversaires et libérer de l'espace. Sa qualité en 1v1 et la précision de ses passes lui permettent en outre de garder le ballon et de trouver des solutions dans les espaces réduits.

>

### Doute éventuel

-

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q01 --annotator "Valentin" --answerability answerable --relevant 54fcd314434fd9f08a081427 6c1248cf5926ca1e902741af 4405717d7c75f0c0bc89393a 65664485b61d17484140c5a7 --complete-judgments --notes "Périmètre : sources UEFA uniquement (Billy Carpenter exclu). Réponse : Selon l'UEFA, Vitinha résiste au pressing grâce à son calme et à sa lecture du jeu : il scanne en permanence, lit la pression et se replace pour se rendre disponible, allant jusqu'à inviter le pressing pour attirer les adversaires et libérer de l'espace. Sa qualité en 1v1 et la précision de ses passes lui permettent en outre de garder le ballon et de trouver des solutions dans les espaces réduits."
```

---

## Q02 – Combien de touches et de passes réussies Vitinha compte-t-il après les cinq premières journées ?

**Proposition Claude Code – à vérifier**

- Catégorie : vitinha
- Information recherchée (en une ligne) : le nombre de touches et de passes réussies de Vitinha après cinq journées.
- Périmètre appliqué : aucune source citée dans la question, donc corpus entier.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | b5d6ef1de9c8efb4a10c12c1 | vitinha_uefa | Article body | Oui | Donne les deux chiffres : 563 touches et 476 passes réussies sur les cinq premières journées. |
| 2 | 6c1248cf5926ca1e902741af | vitinha_uefa | Creativity and composure | Non | 34 récupérations sur cinq journées ; le « completed passes » concerne le seul match contre Tottenham, sans chiffre. |
| 3 | 54fcd314434fd9f08a081427 | vitinha_uefa | Creativity and composure | Non | Rôle et calme sous pression, aucun chiffre de touches ou de passes. |
| 4 | d6c0c77df2a5c0d1f0c5b175 | vitinha_uefa | Article summary | Non | Accroche de l'article, sans statistique. |
| 5 | 0acdf760b622f9e367b3e2cf | uefa_ldc | MATCH STATS, p. 15 | Non | Feuille de match de la finale : chiffres d'équipe, sans lien avec les cinq journées. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `563` | 1 | Retenu : b5d6ef1d. |
| `476` | 1 | Retenu : b5d6ef1d. |
| `touches` | 11 | Retenu : b5d6ef1d. Écartés : les 10 autres (autres joueurs ou règles d'exercices). |
| `completed passes` | 1 | Écarté : 6c1248cf (match contre Tottenham, sans chiffre). |
| `passes completed` | 1 | Écarté : 0acdf760 (total d'équipe en finale). |
| `first five` | 2 | Retenu : b5d6ef1d. Écarté : 6c1248cf (récupérations). |
| `Vitinha` | 32 | Retenu : b5d6ef1d. Écartés : les 31 autres, dont 9eb8a4b5 (109 passes par match de Ligue 1 : autre compétition, autre mesure). |
| `Portuguese` / `25-year-old` / `pass master` / `Paris midfielder` | 2 / 1 / 1 / 2 | Vérification des désignations indirectes : aucun nouveau chiffre. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| – | – | – | Aucun. |

### IDs retenus (complets)

- b5d6ef1de9c8efb4a10c12c1

### Réponse attendue (1–2 phrases)

> Après les cinq premières journées, Vitinha compte 563 touches de balle et 476 passes réussies, deux totaux qu'aucun autre joueur n'atteint.

### Doute éventuel

- Aucun. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q02 --annotator "Valentin" --answerability answerable --relevant b5d6ef1de9c8efb4a10c12c1 --complete-judgments --notes "Périmètre : corpus entier (aucune source citée). Réponse : Après les cinq premières journées, Vitinha compte 563 touches de balle et 476 passes réussies, deux totaux qu'aucun autre joueur n'atteint."
```

---

## Q03 – Pourquoi Vitinha décroche-t-il près des défenseurs centraux dans la construction ?

**Proposition Claude Code – à vérifier**

- Catégorie : vitinha
- Information recherchée (en une ligne) : les raisons pour lesquelles Vitinha vient se placer près des défenseurs centraux à la relance.
- Périmètre appliqué : aucune source citée dans la question, donc corpus entier. Le scouting est donc inclus, ce qui élargit nettement la réponse (voir Doute éventuel).

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 54fcd314434fd9f08a081427 | vitinha_uefa | Creativity and composure | Oui | « drops alongside the centre-backs to create a 3v2 when building from the back » : raison directe. Ajoute qu'il décroche face au marquage serré. |
| 2 | 77c1960acd318f4a19c7294f | scouting_psg | Rest shape, defensive transition and counterpress | Non | Vitinha « often wide » avec les deux centraux à la perte du ballon : décrit la conséquence, pas la raison. |
| 3 | e8cb1f02dee822afde1d3322 | scouting_psg | First phase | Non | Vitinha monte en position d'attaquant : mouvement inverse. |
| 4 | e3cc959d7e6a312e004421c0 | scouting_psg | Consolidation phase | Limite | Quand Mendes rejoint la ligne d'attaque, Vitinha « backfills the role of wide-CB » : raison structurelle. Retenu. |
| 5 | 4405717d7c75f0c0bc89393a | vitinha_uefa | Coaching reflection: Solskjær on 'seeing pictures' like Vitinha | Non | Porte sur le scan, pas sur le décrochage. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `3v2` | 1 | Retenu : 54fcd314. |
| `centre-backs` | 9 | Retenus : 54fcd314, 9eb8a4b5. Écartés : les 7 du rapport (pas sur le décrochage de Vitinha). |
| `wide-CB` | 2 | Retenu : e3cc959d. Écarté : dd306cd4 (conseil d'attaquer ce placement, sans raison). |
| `wide-LCB` | 1 | Retenu : d5dcc3d3. |
| `backfills` | 1 | Retenu : e3cc959d. |
| `dropped` | 6 | Retenu : 54fcd314. Écartés : dd306cd4 et les passages sur d'autres joueurs. |
| `drops` | 4 | Retenu : 54fcd314. Écartés : les 3 autres (autres joueurs). |
| `Vitinha` | 32 | Retenus : les 4 ci-dessous. Écartés : notamment 94616c73 (placement sans motif) et les 10 du rapport. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| d5dcc3d343dcec5e98d3d93f | scouting_psg | Nuno Mendes, left-back | Limite, retenu. Les montées de Mendes font que « Vitinha is covering the wide-LCB spot in build-up » : même raison que e3cc959d. |
| 9eb8a4b5164d4a844e050d77 | scouting_psg | First phase | Limite, retenu. Safonov participe peu : « Other players pick up the slack, particularly Vitinha », « picking it right up from the centre-backs ». |
| dd306cd446c99428da0a91c9 | scouting_psg | Vitinha, central midfielder | Écarté. Mentionne le « wide-CB role » pour conseiller de l'attaquer, sans raison. |

### IDs retenus (complets)

- 54fcd314434fd9f08a081427
- e3cc959d7e6a312e004421c0
- d5dcc3d343dcec5e98d3d93f
- 9eb8a4b5164d4a844e050d77

### Réponse attendue (1–2 phrases)

> Selon l'analyse UEFA, Vitinha décroche à côté des défenseurs centraux pour créer un 3 contre 2 à la relance. Selon le scouting, il compense aussi la faible implication de Safonov dans la construction et couvre le poste de central excentré quand Nuno Mendes monte.

### Doute éventuel

- **Question à trancher en premier.** Le texte ne cite aucune source, mais la catégorie est `vitinha` et la formulation (« décroche », « construction ») rappelle l'article UEFA. Lecture stricte : 54fcd314 seul.
- Impact sur R@5 : 2/4 = 0,50 avec les 4 passages ; 1/1 = 1 avec 54fcd314 seul.
- Les trois passages limites expliquent pourquoi il occupe cette zone, mais parlent moins directement de « décrocher près des centraux » que 54fcd314. Confiance basse.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q03 --annotator "Valentin" --answerability answerable --relevant 54fcd314434fd9f08a081427 e3cc959d7e6a312e004421c0 d5dcc3d343dcec5e98d3d93f 9eb8a4b5164d4a844e050d77 --complete-judgments --notes "Périmètre : corpus entier (aucune source citée), scouting inclus. Réponse : Selon l'analyse UEFA, Vitinha décroche à côté des défenseurs centraux pour créer un 3 contre 2 à la relance. Selon le scouting, il compense aussi la faible implication de Safonov dans la construction et couvre le poste de central excentré quand Nuno Mendes monte."
```

---

## Q04 – Quel exercice Solskjær conseille-t-il aux jeunes pour apprendre à scanner avant de recevoir ?

**Proposition Claude Code – à vérifier**

- Catégorie : vitinha
- Information recherchée (en une ligne) : l'exercice conseillé par Solskjær pour apprendre à scanner.
- Périmètre appliqué : propos de Solskjær, quelle que soit la source.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 4405717d7c75f0c0bc89393a | vitinha_uefa | Coaching reflection: Solskjær on 'seeing pictures' like Vitinha | Oui | Échauffements et exercices techniques où le joueur regarde par-dessus l'épaule avant de recevoir. |
| 2 | 54fcd314434fd9f08a081427 | vitinha_uefa | Creativity and composure | Non | Solskjær et le scan de Vitinha, mais aucun exercice. |
| 3 | 53c1a25fd9bb745d1f927491 | uefa_ldc | TECHNICAL ANALYSIS, p. 74-75 | Non | Solskjær sur les buts de Mbappé. |
| 4 | 3d4a415eca57a8f23b607c9c | uefa_ldc | ROAD TO BUDAPEST, p. 46-47 | Non | Exercices de contre avec balles en mousse, autre sujet, autres intervenants. |
| 5 | e8cb1f02dee822afde1d3322 | scouting_psg | First phase | Non | Scouting sur la mobilité du PSG. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `warm-up` | 2 | Retenu : 4405717d. Écarté : 0d350db8 (coups de pied arrêtés, Ancelotti). |
| `over their shoulders` | 1 | Retenu : 4405717d. |
| `scan` | 3 | Retenu : 4405717d. Écartés : 54fcd314 (sans exercice), 0d4e4912 (Safonov). |
| `Solskj` | 8 | Retenu : 4405717d. Écartés : les 7 autres (aucun exercice de scan). |
| `drill` | 7 | Retenu : 4405717d. Écartés : autres exercices et « drilling » (frappes), sans Solskjær ni scan. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| – | – | – | Aucun. |

### IDs retenus (complets)

- 4405717d7c75f0c0bc89393a

### Réponse attendue (1–2 phrases)

> Solskjær conseille des échauffements et des exercices techniques où les joueurs doivent regarder par-dessus leur épaule avant de recevoir le ballon, afin de prendre l'habitude de scanner avant son arrivée.

### Doute éventuel

- Aucun. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q04 --annotator "Valentin" --answerability answerable --relevant 4405717d7c75f0c0bc89393a --complete-judgments --notes "Périmètre : propos de Solskjær, toutes sources. Réponse : Solskjær conseille des échauffements et des exercices techniques où les joueurs doivent regarder par-dessus leur épaule avant de recevoir le ballon, afin de prendre l'habitude de scanner avant son arrivée."
```

---

## Q05 – Comment Billy Carpenter compare-t-il la vitesse de jeu du PSG et d'Arsenal ?

**Proposition Claude Code – à vérifier**

- Catégorie : scouting_statistiques
- Information recherchée (en une ligne) : la comparaison chiffrée de la vitesse de jeu des deux équipes.
- Périmètre appliqué : « Billy Carpenter » = document scouting_psg.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 13fef45095f1b8d9f3f4ceca | scouting_psg | I called in reinforcements… | Non | Introduction de l'article, aucune comparaison de vitesse. |
| 2 | 0acdf760b622f9e367b3e2cf | uefa_ldc | MATCH STATS, p. 15 | Non | Feuille de match UEFA, hors périmètre et hors sujet. |
| 3 | 9b2053adbe150d2d354284fc | scouting_psg | Matchup overview | Oui | PSG le plus lent (1,42 m/s), Arsenal 6e plus rapide (1,86) ; tempo d'Arsenal 31 % plus rapide. |
| 4 | e8cb1f02dee822afde1d3322 | scouting_psg | First phase | Non | Mobilité des joueurs, pas de vitesse de jeu comparée. |
| 5 | dadfbc6c6a5690abe3bb9d2e | uefa_ldc | ROAD TO BUDAPEST, p. 58-59 | Non | Rapport UEFA, défense du PSG contre le Bayern. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `1.42` | 1 | Retenu : 9b2053ad. |
| `1.86` | 1 | Retenu : 9b2053ad. |
| `direct speed` | 1 | Retenu : 9b2053ad. |
| `m/s` | 1 | Retenu : 9b2053ad. |
| `tempo` | 8 | Retenu : 9b2053ad. Écartés : tempo de Vitinha, gestion du match (e3cc959d, 4b58551e, 809ff8f3) et 4 passages UEFA hors périmètre. |
| `slowest` | 1 | Retenu : 9b2053ad. |
| `slower` | 1 | Écarté : bb305158 (aucune comparaison avec Arsenal). |
| `faster` | 6 | Retenu : 9b2053ad. Écartés : bb305158 et 4 passages UEFA hors périmètre. |
| `31%` | 4 | Retenu : 9b2053ad. Écartés : 3 passages UEFA sans rapport. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| bb305158eefae672db2a4ac0 | scouting_psg | Final thoughts, gameplan, and levers | Écarté. Attaques du PSG « a little slower » que prévu : aucune comparaison avec Arsenal. |

### IDs retenus (complets)

- 9b2053adbe150d2d354284fc

### Réponse attendue (1–2 phrases)

> Billy Carpenter présente le PSG comme l'équipe au jeu le plus lent de la Ligue des champions (1,42 m/s de vitesse directe) et Arsenal comme la 6e plus rapide (1,86 m/s). Sur les séquences de passes, le tempo d'Arsenal est 31 % plus rapide que celui du PSG.

### Doute éventuel

- bb305158 confirme la lenteur relative du PSG sans comparer : proposé Non. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q05 --annotator "Valentin" --answerability answerable --relevant 9b2053adbe150d2d354284fc --complete-judgments --notes "Périmètre : document scouting_psg (Billy Carpenter). Réponse : Billy Carpenter présente le PSG comme l'équipe au jeu le plus lent de la Ligue des champions (1,42 m/s de vitesse directe) et Arsenal comme la 6e plus rapide (1,86 m/s). Sur les séquences de passes, le tempo d'Arsenal est 31 % plus rapide que celui du PSG."
```

---

## Q06 – Quel taux de conversion des récupérations hautes en buts est attribué au PSG ?

**Proposition Claude Code – à vérifier**

- Catégorie : scouting_statistiques
- Information recherchée (en une ligne) : le chiffre de conversion des récupérations hautes du PSG en buts.
- Périmètre appliqué : aucune source citée dans la question, donc corpus entier.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 041a2117d8805a32ed8c7ccc | scouting_psg | Matchup overview | Oui | « convert high turnovers into goals at the highest rate » (0,44 par 90). |
| 2 | 08608e4ec15110a3936dd027 | scouting_psg | Referee | Non | Statistiques de l'arbitre. |
| 3 | c13d625359a435c8af36d7ff | scouting_psg | Shot profile | Non | xG en Ligue 1 selon la zone de tir. |
| 4 | 0acdf760b622f9e367b3e2cf | uefa_ldc | MATCH STATS, p. 15 | Non | Feuille de match. |
| 5 | 9405bd65c91caf5b970f88f8 | scouting_psg | Out-of-possession vulnerabilities | Non | Buts encaissés. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `0.44` | 2 | Retenus : 9b2053ad, 041a2117 (même phrase, chevauchement). |
| `high turnover` | 3 | Retenus : 9b2053ad, 041a2117. Écarté : a7cb49c9 (classement sans taux). |
| `turnover` | 8 | Retenus : 9b2053ad, 041a2117. Écartés : leviers d'Arsenal ou matchs sans lien avec ce taux. |
| `conver` | 7 | Retenus : 9b2053ad, 041a2117. Écartés : les 5 du rapport (autres sujets). |
| `regain` | 2 | Écartés : aucun taux pour le PSG. |
| `ball-win` | 3 | Écartés : aucun taux pour le PSG. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| 9b2053adbe150d2d354284fc | scouting_psg | Matchup overview | Oui, retenu. Contient la même phrase complète, avec 0,44 par 90 (chevauchement jugé séparément). |
| a7cb49c9660f70ec9b1ab35e | scouting_psg | Press | Limite, écarté. « they score the most goals off high turnovers » : classement sans taux ni chiffre. |

### IDs retenus (complets)

- 041a2117d8805a32ed8c7ccc
- 9b2053adbe150d2d354284fc

### Réponse attendue (1–2 phrases)

> Le PSG convertit ses récupérations hautes en buts à hauteur de 0,44 par 90 minutes, le taux le plus élevé de la Ligue des champions.

### Doute éventuel

- a7cb49c9 : confirme le rang du PSG, pas le taux demandé : non retenu. Si retenu, R@5 passe de 1/2 = 0,50 à 1/3 = 0,33.
- La question dit « taux de conversion » ; la source donne un rythme par 90 minutes, pas un pourcentage. La réponse reprend la source telle quelle.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q06 --annotator "Valentin" --answerability answerable --relevant 041a2117d8805a32ed8c7ccc 9b2053adbe150d2d354284fc --complete-judgments --notes "Périmètre : corpus entier (aucune source citée). Réponse : Le PSG convertit ses récupérations hautes en buts à hauteur de 0,44 par 90 minutes, le taux le plus élevé de la Ligue des champions."
```

---

## Q07 – Quels conseils sont proposés pour défendre contre Kvaratskhelia ?

**Proposition Claude Code – à vérifier**

- Catégorie : scouting_joueurs
- Information recherchée (en une ligne) : les conseils défensifs visant précisément Kvaratskhelia.
- Périmètre appliqué : aucune source citée dans la question, donc corpus entier.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | ed97368ef8cbdd0fef5e30c2 | uefa_ldc | THE FINAL, p. 14 | Non | Enseignement général de la défense ; Kvaratskhelia cité sur le penalty et une légende. |
| 2 | 62b1e182033e88e2d20f99e4 | uefa_ldc | THE FINAL, p. 14 | Non | Réflexion générale ; décrit comment il obtient le penalty, sans conseil. |
| 3 | 4826b3a0568214668ec7483a | uefa_ldc | AWARD WINNERS, p. 65-66 | Non | Éloge du joueur de la saison. |
| 4 | dadfbc6c6a5690abe3bb9d2e | uefa_ldc | ROAD TO BUDAPEST, p. 58-59 | Non | Défense du PSG ; il apparaît seulement dans une légende. |
| 5 | c7d6a9cadb15c4ce1bf925b7 | uefa_ldc | ROAD TO BUDAPEST, p. 57-58 | Non | Le PSG défend sur les ailiers du Bayern ; aucun conseil contre lui. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `Kvaratskhelia` | 22 | Retenu : f7f4e55c. Écartés : les 21 autres (dont les 18 du rapport, qui le présentent en attaquant). |
| `Kvara` | 26 | Ajoute 4 passages du scouting, écartés (2e226f0e, 0c1bff81, a2463c2c, e08e9059) : pas de conseil dédié. |
| `cutback` | 3 | Retenu : f7f4e55c. Écartés : b6836309 (Mbappé), 0d4e4912 (gardiens). |
| `down the line` | 2 | Retenu : f7f4e55c. Écarté : f69b96de (Cucurella et Yamal). |
| `Georgian` | 3 | Écartés : rapport uniquement, aucun conseil. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| f7f4e55ce75a9dba29ec7a8a | scouting_psg | Khvicha Kvaratskhelia, winger | Oui, retenu. Liste complète des « Coaching points ». |
| 0c1bff81ad0fae4febc35cde | scouting_psg | Final third and chance creation | Écarté. Conseil collectif ; Kvara est cité avec Doué et Dembélé. |
| a2463c2ccec74f83a374cecc | scouting_psg | Throw-ins | Écarté. Conseil général sur les touches ; Kvara n'est qu'un exemple. |

### IDs retenus (complets)

- f7f4e55ce75a9dba29ec7a8a

### Réponse attendue (1–2 phrases)

> Il faut empêcher à tout prix son crochet suivi d'une frappe, l'orienter le long de la ligne et jamais vers l'intérieur sur son pied droit, rester patient sans se jeter et doubler le marquage près de la touche quand il conduit le ballon. Il faut aussi l'obliger à défendre, attaquer son poteau et faire courir en permanence le latéral dans son angle mort.

### Doute éventuel

- Le seul passage retenu est hors top-5 : Hit@5 = 0. Ce résultat vient du retrieval, pas d'un doute sur le jugement. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q07 --annotator "Valentin" --answerability answerable --relevant f7f4e55ce75a9dba29ec7a8a --complete-judgments --notes "Périmètre : corpus entier (aucune source citée). Réponse : Il faut empêcher à tout prix son crochet suivi d'une frappe, l'orienter le long de la ligne et jamais vers l'intérieur sur son pied droit, rester patient sans se jeter et doubler le marquage près de la touche quand il conduit le ballon. Il faut aussi l'obliger à défendre, attaquer son poteau et faire courir en permanence le latéral dans son angle mort."
```

---

## Q08 – Quelles forces et limites le scouting attribue-t-il aux passes de Vitinha ?

**Proposition Claude Code – à vérifier**

- Catégorie : scouting_joueurs
- Information recherchée (en une ligne) : forces et limites de Vitinha à la passe selon le scouting.
- Périmètre appliqué : « le scouting » = document scouting_psg.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | dd306cd446c99428da0a91c9 | scouting_psg | Vitinha, central midfielder | Oui | Forces (résistance au pressing, distribution, jeu long, passes en profondeur) et limites (pied gauche, centres, coups de pied arrêtés, moins dynamique sans pression). |
| 2 | 54fcd314434fd9f08a081427 | vitinha_uefa | Creativity and composure | Non | Article UEFA : hors périmètre (doute, voir ci-dessous). |
| 3 | e8cb1f02dee822afde1d3322 | scouting_psg | First phase | Non | Vitinha monte en attaque, rien sur ses passes. |
| 4 | 77c1960acd318f4a19c7294f | scouting_psg | Rest shape, defensive transition and counterpress | Non | Couverture à la perte du ballon. |
| 5 | d5dcc3d343dcec5e98d3d93f | scouting_psg | Nuno Mendes, left-back | Non | « really savvy with his positioning » : pas sur ses passes. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `press-resistant` | 2 | Retenu : dd306cd4. Écarté : 5f713370 (Ruiz). |
| `unpressured` | 3 | Retenu : dd306cd4. Écartés : 1a60f519 (Marquinhos), 17715745 (Safonov). |
| `dynamic a passer` | 1 | Retenu : dd306cd4. |
| `successful passes` | 1 | Retenu (limite) : 9eb8a4b5. |
| `left foot` | 5 | Retenu : dd306cd4. Écartés : Safonov et rapport UEFA. |
| `Vitinha` | 32 | Retenus : dd306cd4, 9eb8a4b5. Écartés : les 15 autres du scouting (pas sur ses passes) et les 15 sources UEFA (hors périmètre). |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| 9eb8a4b5164d4a844e050d77 | scouting_psg | First phase | Limite, retenu. 109 passes réussies par match, feinte de corps pour ouvrir une ligne, passe dans la poche : force concrète, sans étiquette « force ». |
| 2e226f0e92e81fcf2e70c951 | scouting_psg | The wide double-moves and underlaps | Écarté. « probes left and right » : décrit un schéma, pas une qualité de passe. |

### IDs retenus (complets)

- dd306cd446c99428da0a91c9
- 9eb8a4b5164d4a844e050d77

### Réponse attendue (1–2 phrases)

> Le scouting lui attribue des passes résistantes au pressing, une excellente distribution, du jeu long et des passes en profondeur, avec 109 passes réussies par match de Ligue 1 et des feintes de corps pour ouvrir des lignes. Ses limites sont le pied gauche, les centres et les coups de pied arrêtés, et il est moins dynamique à la passe quand il n'est pas sous pression.

### Doute éventuel

- 9eb8a4b5 : retenu sur le précédent de 65664485 en Q01 (demi-phrase utile). Impact sur R@5 : 1/2 = 0,50 si retenu, 1/1 = 1 sinon.
- Hors périmètre mais pertinent sur le fond : 54fcd314, 6c1248cf et 65664485 (sources UEFA sur ses passes). Non retenus. Confiance moyenne.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q08 --annotator "Valentin" --answerability answerable --relevant dd306cd446c99428da0a91c9 9eb8a4b5164d4a844e050d77 --complete-judgments --notes "Périmètre : document scouting_psg (sources UEFA exclues). Réponse : Le scouting lui attribue des passes résistantes au pressing, une excellente distribution, du jeu long et des passes en profondeur, avec 109 passes réussies par match de Ligue 1 et des feintes de corps pour ouvrir des lignes. Ses limites sont le pied gauche, les centres et les coups de pied arrêtés, et il est moins dynamique à la passe quand il n'est pas sous pression."
```

---

## Q09 – Quelles différences le scouting fait-il entre les passes et les conduites de Fabián Ruiz sous pression ?

**Proposition Claude Code – à vérifier**

- Catégorie : scouting_joueurs
- Information recherchée (en une ligne) : le contraste entre Ruiz passeur et Ruiz porteur de balle sous pression.
- Périmètre appliqué : « le scouting » = document scouting_psg.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | e8cb1f02dee822afde1d3322 | scouting_psg | First phase | Non | Ruiz n'y figure pas. |
| 2 | 5f7133703937a31ef3c6c12e | scouting_psg | Fabián Ruiz, central midfielder | Oui | « press-resistant as a passer/shielder but not as a carrier/dribbler ». |
| 3 | 77c1960acd318f4a19c7294f | scouting_psg | Rest shape, defensive transition and counterpress | Non | Ruiz n'y figure pas. |
| 4 | 7523edf704eb73ab2adb47f5 | uefa_ldc | ROAD TO BUDAPEST, p. 55 | Non | Rapport UEFA, Safonov et Liverpool. |
| 5 | 51908ff0b540c3e98a8b59a6 | scouting_psg | Defending in the middle and defensive thirds | Non | Ruiz n'y figure pas. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `carrier` | 1 | Retenu : 5f713370. |
| `press-resistant` | 2 | Retenu : 5f713370. Écarté : dd306cd4 (Vitinha). |
| `distribution under pressure` | 1 | Retenu : 5f713370. |
| `Ruiz` | 12 | Retenu : 5f713370. Écartés : les 11 autres (n'opposent pas passe et conduite sous pression). |
| `Fabian Ruiz` | 1 | Écarté : c2a90141 (un but de la saison passée). |
| `dribbler` | 4 | Retenu : 5f713370. Écartés : Doué, Neves, attaquants du PSG. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| 2d384eaf4527f56f33b2c77b | scouting_psg | The players | Écarté. « passing and savvy combination work of Ruiz » face à Zaïre-Emery : rien sur la pression ni sur ses conduites. |

### IDs retenus (complets)

- 5f7133703937a31ef3c6c12e

### Réponse attendue (1–2 phrases)

> Le scouting juge Fabián Ruiz généralement résistant au pressing comme passeur et pour protéger le ballon, avec une bonne distribution sous pression, mais pas comme porteur ou dribbleur. Il représente donc une menace moindre pour conduire le ballon dans l'espace.

### Doute éventuel

- Aucun. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q09 --annotator "Valentin" --answerability answerable --relevant 5f7133703937a31ef3c6c12e --complete-judgments --notes "Périmètre : document scouting_psg. Réponse : Le scouting juge Fabián Ruiz généralement résistant au pressing comme passeur et pour protéger le ballon, avec une bonne distribution sous pression, mais pas comme porteur ou dribbleur. Il représente donc une menace moindre pour conduire le ballon dans l'espace."
```

---

## Q10 – Quels sont les points forts et les points faibles de Willian Pacho selon les documents ?

**Proposition Claude Code – à vérifier**

- Catégorie : multi_documents
- Information recherchée (en une ligne) : les qualités et les faiblesses attribuées à Willian Pacho.
- Périmètre appliqué : corpus entier (consigne de Valentin). Chaque passage citant Pacho est jugé séparément.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 075f5dd51a8761772ee6d4fb | scouting_psg | Willian Pacho, left CB | Oui | Sa fiche : forces, faiblesses et conseils pour le jouer. Passage central. |
| 2 | 1a60f5191402d140184d4d2e | scouting_psg | Marquinhos, right CB | Non | Fiche de Marquinhos ; Pacho n'y figure pas. |
| 3 | dd306cd446c99428da0a91c9 | scouting_psg | Vitinha, central midfielder | Non | Fiche de Vitinha ; Pacho n'y figure pas. |
| 4 | d5dcc3d343dcec5e98d3d93f | scouting_psg | Nuno Mendes, left-back | Non | Fiche de Mendes ; Pacho n'y figure pas. |
| 5 | 5654784f7291d1d9352b7c00 | scouting_psg | Achraf Hakimi, right-back | Non | Fiche de Hakimi ; Pacho n'y figure pas. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `Pacho` | 9 | Retenus : 075f5dd5, ebd0d066, 94616c73, c7d6a9ca. Écartés : a7cb49c9, 0acdf760, 20f0e9b7, dadfbc6c, 4c4cece6. Chacun est jugé ci-dessous. |
| `Willian` | 5 | Sous-ensemble de `Pacho` : 075f5dd5, 20f0e9b7, c7d6a9ca, dadfbc6c, 4c4cece6. |
| `left CB` | 1 | Retenu : 075f5dd5. |
| `aerial duels` | 8 | Retenus : 075f5dd5, ebd0d066. Écartés : les 6 autres (autres joueurs). |
| `1v1 defending` | 3 | Retenu : 075f5dd5. Écartés : Dembélé, Barcola. |
| `progressive passing` | 1 | Retenu : 075f5dd5. |
| `cleans up` | 1 | Retenu : 075f5dd5. |
| `two CBs` | 2 | Retenu : 94616c73 (pour d'autres phrases). Écarté : 77c1960a (les centraux en général, Pacho non nommé). |
| `Ecuador` | 0 | Aucune désignation par la nationalité. |

### Passages pertinents hors top-5

Ce tableau couvre les 8 passages citant Pacho hors top-5 ; le neuvième, 075f5dd5, est au rang 1.

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| ebd0d066ef74127fff9ed8e7 | scouting_psg | Aerials and duels | Oui, retenu. « Pacho (good) » parmi les rares joueurs du PSG qui tiennent les duels aériens. |
| 94616c73da7a4bdcb4f4a26f | scouting_psg | Attacking levers (how we score) | Oui, retenu. Force : à éviter dans les airs, « Only Neves and Pacho can really fight there ». Faille : quand il suit Havertz au milieu, Marquinhos se retrouve isolé. |
| c7d6a9cadb15c4ce1bf925b7 | uefa_ldc | ROAD TO BUDAPEST, p. 57-58 | Limite, retenu. Exemple de « important blocks and interceptions » ; il contre un ballon dans la surface contre le Bayern. Seul apport du rapport UEFA, sur un seul match. |
| a7cb49c9660f70ec9b1ab35e | scouting_psg | Press | Écarté. « somebody occupying both Vitinha and Pacho » : la faille décrite concerne Marquinhos. |
| 20f0e9b750df06ec8faf9b3d | uefa_ldc | ROAD TO BUDAPEST, p. 30 | Écarté. Il avance sans être pressé, et l'action mène à une occasion : le rapport y illustre la faute de Barcelone, pas une qualité de Pacho. |
| dadfbc6c6a5690abe3bb9d2e | uefa_ldc | ROAD TO BUDAPEST, p. 58-59 | Écarté. Pacho y est cité comme auteur d'une phrase sur la mentalité collective, pas comme sujet. |
| 4c4cece67f7f34d68c82f9c4 | uefa_ldc | ROAD TO BUDAPEST, p. 58-60 | Écarté. Même fin de citation que dadfbc6c, puis Atlético-Arsenal. |
| 0acdf760b622f9e367b3e2cf | uefa_ldc | MATCH STATS, p. 15 | Écarté. Son nom dans la composition de la finale. |

### IDs retenus (complets)

- 075f5dd51a8761772ee6d4fb
- ebd0d066ef74127fff9ed8e7
- 94616c73da7a4bdcb4f4a26f
- c7d6a9cadb15c4ce1bf925b7

### Réponse attendue (1–2 phrases)

> Le scouting lui reconnaît comme points forts les duels aériens, la défense en un contre un et face au dribble, le placement, les tacles et les contres ainsi que la passe du pied gauche sous pression, et le rapport UEFA cite en exemple un de ses contres contre le Bayern. Ses points faibles sont la conduite de balle sous pression, la distribution et les passes progressives ou par-dessus la défense, ainsi que sa tendance à suivre le ballon et son joueur, qui peut le sortir de sa position.

### Doute éventuel

- c7d6a9ca : exemple tiré d'un seul match, pas une évaluation générale. Retenu car le passage présente son action comme une qualité défensive. Impact sur R@5 : 1/4 = 0,25 si retenu, 1/3 = 0,33 sinon.
- 94616c73 : passage retenu sur deux phrases, dans une section tournée vers le plan d'Arsenal. La faille est présentée comme une conséquence pour Marquinhos.
- 20f0e9b7 : on pourrait y voir une qualité de relance, mais le texte n'en dit rien : écarté.
- L'article UEFA sur Vitinha ne cite pas Pacho. La réponse vient presque entièrement du scouting. Confiance moyenne.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q10 --annotator "Valentin" --answerability answerable --relevant 075f5dd51a8761772ee6d4fb ebd0d066ef74127fff9ed8e7 94616c73da7a4bdcb4f4a26f c7d6a9cadb15c4ce1bf925b7 --complete-judgments --notes "Périmètre : corpus entier. Réponse : Le scouting lui reconnaît comme points forts les duels aériens, la défense en un contre un et face au dribble, le placement, les tacles et les contres ainsi que la passe du pied gauche sous pression, et le rapport UEFA cite en exemple un de ses contres contre le Bayern. Ses points faibles sont la conduite de balle sous pression, la distribution et les passes progressives ou par-dessus la défense, ainsi que sa tendance à suivre le ballon et son joueur, qui peut le sortir de sa position."
```

---

## Q11 – Quelle alternative aux passes courtes les gardiens utilisent-ils face au pressing haut ?

**Proposition Claude Code – à vérifier**

- Catégorie : rapport_uefa
- Information recherchée (en une ligne) : l'option utilisée par les gardiens au lieu de relancer court quand l'adversaire presse haut.
- Périmètre appliqué : aucune source citée dans la question, donc corpus entier. Critère : le passage doit lier le jeu long du gardien à la pression adverse.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 77c1960acd318f4a19c7294f | scouting_psg | Rest shape, defensive transition and counterpress | Non | Transition défensive du PSG. |
| 2 | dd306cd446c99428da0a91c9 | scouting_psg | Vitinha, central midfielder | Non | Fiche de Vitinha. |
| 3 | a2463c2ccec74f83a374cecc | scouting_psg | Throw-ins | Non | Touches longues de Nuno Mendes, pas un gardien. |
| 4 | 9f3cbbef0004b440bdd169d5 | uefa_ldc | ROAD TO BUDAPEST, p. 53-54 | Non | « playing over the press », mais exemple d'une passe de Marquinhos. |
| 5 | e8cb1f02dee822afde1d3322 | scouting_psg | First phase | Non | Mobilité des joueurs. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `GOING LONGER` | 1 | Retenu : 101c4eb2. |
| `over the press` | 4 | Retenus : c82c9869, 0b9cc8ce, 101c4eb2. Écarté : 9f3cbbef (Marquinhos). |
| `over the pressure` | 2 | Retenus : c82c9869, 101c4eb2. |
| `goalkeeper` | 26 | Retenus : ceux listés ci-dessous. Écartés : la plupart (arrêts, centres, tirs au but, exercices). |
| `keeper` | 31 | Ajoute notamment 6a30fd8c, 4519f310 et 92e3cd63, écartés : sans jeu long. |
| `went long` | 3 | Retenus : c864fe76, a44f7fa0, 0b9cc8ce. |
| `longer` | 6 | Retenus : a44f7fa0, 0b9cc8ce, 101c4eb2. Écarté (limite) : 3d4a415e (De Boer). |
| `long kick` | 3 | Retenu : 7523edf7. Écartés : a243eece, 20395b52 (légendes). |
| `long ball` | 6 | Retenus : c82c9869, a44f7fa0, 101c4eb2, f86bf942. Écartés : e8e44a67 (Oblak, sans pression citée), 3d4a415e. |
| `long pass` | 3 | Retenus : a44f7fa0, d839d3bb, 101c4eb2. |
| `bypass` | 5 | Retenus : 0b9cc8ce, 7523edf7, d839d3bb. Écartés : bc326982, ab0ae070 (sans jeu long du gardien). |
| `hit it out` | 2 | Écartés (limites) : 9eb8a4b5, 8c0474d1. |
| `hit it long` | 1 | Écarté (limite) : 9eb8a4b5. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| 101c4eb2db18b4dbc493d0e0 | uefa_ldc | TECHNICAL ANALYSIS, p. 86 | Oui, retenu. Passage central : passes longues au-dessus de la pression, derrière la défense, comme alternative à la relance courte (Urbig). |
| f86bf9423777daa34fd0ea5f | uefa_ldc | TECHNICAL ANALYSIS, p. 86-88 | Oui, retenu. Courtois ; Raya joue long en finale pour échapper au pressing du PSG. |
| c864fe763fad30e070575b42 | uefa_ldc | ROAD TO BUDAPEST, p. 28-29 | Oui, retenu. Bayern joue au-dessus du pressing du PSV : 63 % des passes d'Urbig sont longues (37 % avant). |
| 7523edf704eb73ab2adb47f5 | uefa_ldc | ROAD TO BUDAPEST, p. 55 | Oui, retenu. Distance de distribution de Safonov en hausse, « bypassing the press ». |
| 0b9cc8ce7faadd748c31489c | uefa_ldc | ROAD TO BUDAPEST, p. 54-55 | Oui, retenu. « playing over the press » ; Safonov « went longer » après la pause. |
| a44f7fa06e2409f84aada919 | uefa_ldc | ROAD TO BUDAPEST, p. 42-43 | Oui, retenu. Kobel et ses défenseurs jouent long contre le marquage individuel intense de l'Atalanta. |
| c82c98690770c975c60fdc99 | uefa_ldc | ROAD TO BUDAPEST, p. 41-42 | Limite, retenu. « balls over the pressure » et long ballon d'Oblak ; mais l'action d'Oblak vient d'un 1 contre 1 préparé. |
| d839d3bb080f89a166fc3268 | uefa_ldc | TECHNICAL ANALYSIS, p. 84-86 | Limite, retenu. Introduction : « Long passes to bypass the opposition defence » ; pressing non cité. |
| 3d4a415eca57a8f23b607c9c | uefa_ldc | ROAD TO BUDAPEST, p. 46-47 | Limite, écarté. De Boer : un long dégagement soulage la pression à la relance ; gardien non nommé. |
| 9eb8a4b5164d4a844e050d77 | scouting_psg | First phase | Limite, écarté. Safonov : 46 longs dégagements contre 9 courts ; pas lié au pressing. |
| 8c0474d1a462ea9a9e175399 | scouting_psg | Defensive levers (how we nullify) | Limite, écarté. « Safonov would rather hit it out than play through » ; pressing et gardien liés seulement par le plan d'Arsenal. |
| 17715745d68b487be9e3f1ff | scouting_psg | Matvei Safonov, keeper | Limite, écarté. Il dégage volontairement en touche ; pas lié au pressing. |
| a243eecee004b6dfeb96314b | uefa_ldc | ROAD TO BUDAPEST, p. 29-30 | Écarté. Légende sur Urbig, sans explication. |
| e8e44a67da4f16dbf6f23ee2 | uefa_ldc | ROAD TO BUDAPEST, p. 40-41 | Écarté. Légende sur Oblak, sans pression citée. |

### IDs retenus (complets)

- 101c4eb2db18b4dbc493d0e0
- f86bf9423777daa34fd0ea5f
- c864fe763fad30e070575b42
- 7523edf704eb73ab2adb47f5
- 0b9cc8ce7faadd748c31489c
- a44f7fa06e2409f84aada919
- c82c98690770c975c60fdc99
- d839d3bb080f89a166fc3268

### Réponse attendue (1–2 phrases)

> Face au pressing haut, des gardiens jouent long plutôt que court : ils passent au-dessus de la pression, derrière la défense adverse. Le rapport cite notamment Urbig, Courtois, Raya et Safonov.

### Doute éventuel

- **Liste la plus discutable du jeu** : 8 passages retenus, dont 2 limites, et 4 limites écartés. Lecture stricte possible : les 6 « Oui ». Lecture large : ajouter 3d4a415e et le scouting sur Safonov.
- Aucun passage retenu n'est dans le top-5 : Hit@5 = 0 et R@5 = 0 quel que soit le choix. Les limites ne changent donc pas ces métriques aujourd'hui, mais elles compteront si le retrieval change. Confiance basse sur la liste, haute sur la réponse.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q11 --annotator "Valentin" --answerability answerable --relevant 101c4eb2db18b4dbc493d0e0 f86bf9423777daa34fd0ea5f c864fe763fad30e070575b42 7523edf704eb73ab2adb47f5 0b9cc8ce7faadd748c31489c a44f7fa06e2409f84aada919 c82c98690770c975c60fdc99 d839d3bb080f89a166fc3268 --complete-judgments --notes "Périmètre : corpus entier (aucune source citée) ; passage retenu si le jeu long du gardien est lié à la pression adverse. Réponse : Face au pressing haut, des gardiens jouent long plutôt que court : ils passent au-dessus de la pression, derrière la défense adverse. Le rapport cite notamment Urbig, Courtois, Raya et Safonov."
```

---

## Q12 – Quel joueur inscrit le but de plus longue distance et à quelle distance selon le rapport ?

**Proposition Claude Code – à vérifier**

- Catégorie : rapport_uefa
- Information recherchée (en une ligne) : le joueur et la distance du but le plus lointain de la saison.
- Périmètre appliqué : « selon le rapport » = rapport technique UEFA.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 58e763fb76212b669981a66e | uefa_ldc | TECHNICAL ANALYSIS, p. 96-97 | Non | Distances parcourues par les équipes. |
| 2 | 7523edf704eb73ab2adb47f5 | uefa_ldc | ROAD TO BUDAPEST, p. 55 | Non | Distance de distribution de Safonov. |
| 3 | 101c4eb2db18b4dbc493d0e0 | uefa_ldc | TECHNICAL ANALYSIS, p. 86 | Non | Long ballon de 68 m d'Urbig : une passe, pas un but. |
| 4 | 20395b52017d5b1ff44096f5 | uefa_ldc | ROAD TO BUDAPEST, p. 55-56 | Non | Demi-finale PSG-Bayern. |
| 5 | a44f7fa06e2409f84aada919 | uefa_ldc | ROAD TO BUDAPEST, p. 42-43 | Non | Passes longues de Dortmund. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `35.8` | 1 | Retenu : 047c461f. |
| `longest` | 2 | Retenu : 047c461f. Écarté : 9b2053ad (scouting, durée des séquences). |
| `Güler` | 9 | Retenu : 047c461f. Écartés : les 8 autres, dont 4ea7edb4 (coup franc à Munich, sans distance). |
| `Neuer` | 2 | Retenu : 047c461f. Écarté : 101c4eb2 (sans lien). |
| `empty net` | 1 | Retenu : 047c461f. |
| `metres` | 7 | Écartés : dont 355f911f (Dragomir à plus de 30 m, Madueke à 26 m : moins que 35,8 m, sans mention de record). |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| 047c461f93508c6c43692100 | uefa_ldc | TECHNICAL ANALYSIS, p. 77-79 | Oui, retenu. « Arda Güler scored the longest-range goal of the season … from 35.8m » (colonnes du PDF mélangées, mais la phrase se reconstitue). |
| 355f911f26a6537a0992ca0a | uefa_ldc | AWARD WINNERS, p. 68-69 | Écarté. Autres buts lointains, sans le record. |

### IDs retenus (complets)

- 047c461f93508c6c43692100

### Réponse attendue (1–2 phrases)

> Selon le rapport, Arda Güler (Real Madrid) inscrit le but de plus longue distance de la saison, à 35,8 m, contre le Bayern en quart de finale retour.

### Doute éventuel

- Aucun sur le jugement. Hit@5 = 0 : le passage est hors top-5, et les colonnes mélangées du PDF peuvent y contribuer. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q12 --annotator "Valentin" --answerability answerable --relevant 047c461f93508c6c43692100 --complete-judgments --notes "Périmètre : rapport technique UEFA. Réponse : Selon le rapport, Arda Güler (Real Madrid) inscrit le but de plus longue distance de la saison, à 35,8 m, contre le Bayern en quart de finale retour."
```

---

## Q13 – Pourquoi Chris Carling insiste-t-il sur l'intensité des courses sans ballon ?

**Proposition Claude Code – à vérifier**

- Catégorie : rapport_uefa
- Information recherchée (en une ligne) : la raison donnée par Carling pour privilégier l'intensité sans ballon.
- Périmètre appliqué : propos de Chris Carling, qui n'apparaît que dans le rapport UEFA.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 65506df7ed638db452e06b06 | uefa_ldc | TECHNICAL ANALYSIS, p. 97-98 | Oui | La citation complète : métrique la plus importante, meilleur prédicteur de succès parmi les données de course. |
| 2 | 2711b4f6e9f8b11983fe827d | scouting_psg | Set pieces | Non | Scouting, coups de pied arrêtés. |
| 3 | 59c4f1b175fcfda1cf9de330 | scouting_psg | Trailers | Non | Scouting, arrivées tardives. |
| 4 | c86fbfa22423617da3b999bc | uefa_ldc | ROAD TO BUDAPEST, p. 51-52 | Non | Rui Faria sur la créativité. |
| 5 | dd306cd446c99428da0a91c9 | scouting_psg | Vitinha, central midfielder | Non | Fiche de Vitinha. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `Carling` | 2 | Retenu : 65506df7. Écarté : 1515f65a (sprints répétés, autre sujet). |
| `out-of-possession intensity` | 1 | Retenu : 65506df7. |
| `ran harder` | 1 | Retenu : 65506df7. |
| `predictor` | 2 | Retenu : 65506df7. Écarté : 9b2053ad (xG, scouting). |
| `without the ball` | 5 | Retenu : 65506df7. Écartés : autres intervenants, sans Carling. |
| `intensity` | 16 | Retenu : 65506df7. Écartés : aucune autre explication de Carling. |
| `Fitness Advisory` | 4 | Retenu : 65506df7. Écartés : analyses du groupe sans cette raison. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| 1515f65ae2687179bd0b4c36 | uefa_ldc | TECHNICAL ANALYSIS, p. 100-101 | Écarté. Carling y parle des sprints répétés selon le poste. |

### IDs retenus (complets)

- 65506df7ed638db452e06b06

### Réponse attendue (1–2 phrases)

> Pour Chris Carling, c'est la mesure la plus importante : elle indique si les joueurs savent presser et effectuer la transition à haute vitesse dans les courts instants qui suivent la perte du ballon. Dans un grand championnat européen, le rapport entre courses sans ballon et avec ballon était le meilleur prédicteur de succès parmi les données de course.

### Doute éventuel

- Aucun. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q13 --annotator "Valentin" --answerability answerable --relevant 65506df7ed638db452e06b06 --complete-judgments --notes "Périmètre : propos de Chris Carling, rapport technique UEFA. Réponse : Pour Chris Carling, c'est la mesure la plus importante : elle indique si les joueurs savent presser et effectuer la transition à haute vitesse dans les courts instants qui suivent la perte du ballon. Dans un grand championnat européen, le rapport entre courses sans ballon et avec ballon était le meilleur prédicteur de succès parmi les données de course."
```

---

## Q14 – Quel est le salaire mensuel net exact de Vitinha selon ces trois documents ?

**Proposition Claude Code – à vérifier**

- Catégorie : sans_reponse_connue
- Information recherchée (en une ligne) : un montant de salaire mensuel net de Vitinha.
- Périmètre appliqué : les trois documents.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | b5d6ef1de9c8efb4a10c12c1 | vitinha_uefa | Article body | Non | Statistiques de jeu, aucun salaire. |
| 2 | 0acdf760b622f9e367b3e2cf | uefa_ldc | MATCH STATS, p. 15 | Non | Feuille de match. |
| 3 | 4405717d7c75f0c0bc89393a | vitinha_uefa | Coaching reflection: Solskjær on 'seeing pictures' like Vitinha | Non | Scan et entraînement. |
| 4 | 54fcd314434fd9f08a081427 | vitinha_uefa | Creativity and composure | Non | Rôle sur le terrain. |
| 5 | 6c1248cf5926ca1e902741af | vitinha_uefa | Creativity and composure | Non | Rôle sur le terrain. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `salary`, `wage`, `salaire`, `contract`, `monthly`, `income` | 0 chacun | Aucun résultat. |
| `€` / `£` / `$` | 0 / 0 / 0 | Aucun montant. |
| `million` | 1 | Écarté : 4519f310 (Chelsea « paid millions for Bernardo Cueva »). |
| `paid` | 1 | Écarté : 4519f310 (même phrase). |
| `bank statement` | 1 | Écarté : 99650758 (richesse du PSG en général, sans chiffre). |
| `net ` | 1 | Écarté : ad9a960f (« into the net », un but). |
| `earn` | 18 | Écartés : verbe sportif et faux positifs (« learn », etc.), aucune rémunération. |
| `Vitinha` | 32 | Écartés : aucun ne parle de salaire. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| – | – | – | Aucun. |

### IDs retenus (complets)

- Aucun (`--answerability unanswerable`, sans `--relevant`).

### Réponse attendue (1–2 phrases)

> Les trois documents n'indiquent pas le salaire de Vitinha. Cela ne dit rien de ce salaire en dehors de ce corpus.

### Doute éventuel

- Aucun. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q14 --annotator "Valentin" --answerability unanswerable --complete-judgments --notes "Périmètre : les trois documents. Réponse : Les trois documents n'indiquent pas le salaire de Vitinha. Cela ne dit rien de ce salaire en dehors de ce corpus."
```

---

## Q15 – Quel est le menu alimentaire quotidien détaillé de João Neves selon ces documents ?

**Proposition Claude Code – à vérifier**

- Catégorie : sans_reponse_connue
- Information recherchée (en une ligne) : le détail de l'alimentation quotidienne de João Neves.
- Périmètre appliqué : les trois documents.

### Top-5 (vrais rangs, `evaluation_results.json`)

| Rang | ID complet | Document | Section/page | Pertinent | Pourquoi |
|---|---|---|---|---|---|
| 1 | 0acdf760b622f9e367b3e2cf | uefa_ldc | MATCH STATS, p. 15 | Non | Feuille de match. |
| 2 | 50669ebb7eab110b025bcae0 | scouting_psg | João Neves, central midfielder | Non | Fiche de jeu, aucune alimentation. |
| 3 | 94616c73da7a4bdcb4f4a26f | scouting_psg | Attacking levers (how we score) | Non | Plan d'attaque d'Arsenal. |
| 4 | 0ba6f7246edf877c4c297646 | uefa_ldc | WINNING COACH, p. 20-21 | Non | Luis Enrique et son groupe. |
| 5 | 51908ff0b540c3e98a8b59a6 | scouting_psg | Defending in the middle and defensive thirds | Non | Rôle défensif de Neves. |

### Recherches `--find`

| Mots-clés | Nb de résultats | Passages retenus ou écartés |
|---|---|---|
| `menu`, `nutrition`, `meal`, `breakfast`, `calorie`, `aliment`, `lunch`, `dinner`, `protein`, `drink` | 0 chacun | Aucun résultat. |
| `diet` | 6 | Écartés : 5 faux positifs (« Gaizka Mendieta ») et 4bb266d6 (l'alimentation de **Luis Enrique**). |
| `food` | 1 | Écarté : 0573c601 (« food for thought »). |
| `eat` | 100 | Écartés : sous-chaîne de « great », « beat », etc. Le mot seul (regex `\beat\b`, y compris eats, eating, ate) : 9604a49c, « they'll eat it up », sans rapport. |
| `João Neves` | 8 | Écartés : jeu, duels, placement. |
| `Neves` | 14 | Écartés : jeu, duels, placement ; 86e17e6e cite « his shirt tucked in ». Rien sur l'alimentation. |

### Passages pertinents hors top-5

| ID complet | Document | Section/page | Pourquoi |
|---|---|---|---|
| – | – | – | Aucun. |

### IDs retenus (complets)

- Aucun (`--answerability unanswerable`, sans `--relevant`).

### Réponse attendue (1–2 phrases)

> Les documents ne décrivent pas le menu alimentaire de João Neves. Cela ne dit rien de son alimentation en dehors de ce corpus.

### Doute éventuel

- 4bb266d6 parle bien d'alimentation, mais de Luis Enrique. Confiance haute.

### Commande `--annotate`

```powershell
.\.venv\Scripts\python.exe retrieval_evaluation.py --annotate Q15 --annotator "Valentin" --answerability unanswerable --complete-judgments --notes "Périmètre : les trois documents. Réponse : Les documents ne décrivent pas le menu alimentaire de João Neves. Cela ne dit rien de son alimentation en dehors de ce corpus."
```

---

<!-- Modèle à copier pour les questions suivantes -->

## QXX – (question)

- Catégorie :
- Indice de lecture :
- Information recherchée (en une ligne) :

### Top-5 (`--review QXX`)

| Rang | ID (chunk_id) | Section | Pertinent | Pourquoi |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |

### Recherches `--find`

| Mots-clés | Passages trouvés (ID) | Commentaire |
|---|---|---|
| | | |

### Passages pertinents hors top-5

| ID (chunk_id) | Section | Pourquoi |
|---|---|---|
| | | |

### IDs retenus (complets)

-

### Réponse attendue (1–2 phrases)

>

### Doute éventuel

-

### Commande `--annotate`

```powershell

```
