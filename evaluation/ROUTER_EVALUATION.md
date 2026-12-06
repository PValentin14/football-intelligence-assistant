# Évaluation du routeur

Généré le 2026-11-09T16:07:39+00:00 ; modèle : groq / openai/gpt-oss-120b.
Seul le routeur est appelé : aucun outil, aucune recherche documentaire.

**Précision globale : 20 / 20 (100 %).**
Échecs techniques ou JSON invalide (route de secours `mixed`, comptée comme choisie) : 0.

## Précision par route attendue

| Route attendue | Questions | Bien routées | Précision |
| --- | ---: | ---: | ---: |
| documents | 7 | 7 | 100 % |
| live | 7 | 7 | 100 % |
| mixed | 6 | 6 | 100 % |

Questions de suivi bien routées : 2 / 2.

## Matrice de confusion

Lignes : route attendue ; colonnes : route choisie.

| Attendu \ Choisi | documents | live | mixed |
| --- | ---: | ---: | ---: |
| documents | 7 | 0 | 0 |
| live | 0 | 7 | 0 |
| mixed | 0 | 0 | 6 |

## Questions mal routées

Aucune.

## Coût du routeur

| Mesure | Moyenne | Maximum |
| --- | ---: | ---: |
| Tokens d'entrée | 754 | 804 |
| Tokens de sortie (raisonnement compris) | 105 | 225 |
| Latence (s) | 0.84 | 2.07 |
