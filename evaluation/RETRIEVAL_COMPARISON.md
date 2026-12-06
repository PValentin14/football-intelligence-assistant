# Comparaison locale du retrieval — 7.2.1

Comparaison des mêmes trois questions, top-5, avec le modèle E5 du cache local.
Réseau bloqué, aucun LLM, aucun téléchargement, documents inchangés.
Les résultats complets (scores, texte et provenance) sont dans
`retrieval_comparison.json`. L'ancien index est conservé séparément.

## Diagnostics

| Mesure | Avant | Après |
| --- | ---: | ---: |
| Chunks totaux | 219 | 172 |
| Chunks PDF | 156 | 110 |
| Chunks PDF <80 mots | 40 | 2 |
| Minimum de mots PDF | 3 | 67 |
| Médiane de mots PDF | 187 | 300 |

Maximum réel de tokens des embeddings, titres/préfixe/tokens spéciaux inclus :
491 pour Scouting PSG, 505 pour le PDF et 477 pour Vitinha. Aucun dépassement
de 512. Les petites sections Markdown sont conservées ; leur suppression aurait
fait perdre des analyses. Le regroupement PDF ne répare pas l'ordre des colonnes
du texte extrait, qui reste une limitation du corpus.

## Questions et examen qualitatif

| Question | Avant | Après et limite |
| --- | --- | --- |
| Pourquoi Vitinha résiste-t-il au pressing ? | « Creativity and composure » premier (0,8504), puis « First phase » et Nuno Mendes | « Creativity and composure » reste premier (0,8489), la réflexion de Solskjær sur le scanning devient deuxième (0,8358), puis le corps de l'article UEFA. Contexte plus centré sur Vitinha. |
| Comment le PSG défend-il les coups de pied arrêtés ? | Une introduction aux coups de pied arrêtés **offensifs** première (0,8422) | « Restarts » premier (0,8310), puis « Free kicks » offensif. Le résultat reste imparfait : ces passages parlent surtout de remises en jeu/transition et de jeu offensif, pas d'une description complète de l'organisation défensive sur coups de pied arrêtés. |
| Quels principes de progression du ballon ressortent du rapport technique UEFA ? | Premier résultat p.71 avec un pied de page utilisé comme section (0,8346) | Sections plus propres ; « THE FINAL » p.14 premier (0,8508), puis analyses p.52–53, 46–47, 40–41 et 56–57. Le premier passage traite toutefois de principes **défensifs** : le hors-sujet n'est pas entièrement résolu. |

Les scores ne sont pas des probabilités et une hausse ne prouve pas une meilleure
pertinence. Trois questions non annotées ne constituent pas une évaluation
quantitative. Cette étape corrige la représentation et le découpage ; elle ne
garantit pas la pertinence du top-5 sur toutes les formulations. Aucun BM25,
fusion, reranking ou génération de réponse n'a été ajouté.
