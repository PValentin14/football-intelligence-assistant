# Revue manuelle avant la suite du RAG

`raw/` contient les originaux ; ne pas les éditer. `manifest.json` décrit seulement
les fichiers présents. `access_level: public` indique le niveau prévu dans
l'application et n'accorde aucun droit de copie ou de redistribution.
Les droits restent à vérifier séparément. Aucun RBAC n'est implémenté.

## Commandes depuis la racine du projet

```powershell
# Inspection en lecture seule
.\.venv\Scripts\python.exe inspect_documents.py
# Extraction et nettoyage ; régénère les fichiers dérivés et le manifest
.\.venv\Scripts\python.exe inspect_documents.py --process
# Tests fictifs sans réseau, puis tous les tests
.\.venv\Scripts\python.exe -m unittest -v tests.test_document_ingestion
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Points à contrôler

1. Comparer les titres dans `processed/inspection_report.json` :
   `original_sections` et `sections`. Vérifier le début et la fin de chaque article
   dans les fichiers `.md` produits et dans l'original.
2. UEFA / Vitinha : conserver « Creativity and composure », la réflexion de
   Solskjær, les chiffres 563 touches, 476 passes, 80 passes cassant les lignes,
   sept ballons en profondeur et 34 récupérations. Les supprimer de l'analyse
   seulement s'ils sont absents de la source, pas parce qu'ils sont numériques.
3. Scouting PSG : vérifier toutes les analyses de joueurs et de phases de jeu,
   les sections coups de pied arrêtés, les contributions de Jake et Bastian,
   les statistiques et liens sources. Vérifier l'absence des commentaires,
   compteurs sociaux, recommandations et demandes d'abonnement.
4. PDF : vérifier visuellement le sommaire et quelques pages de tableaux,
   de schémas et de colonnes. `.pages.json` contient le texte et le numéro physique
   de chaque page (base 1), même vide. Les repères `## Page N` du `.md`
   correspondent à ces numéros physiques, qui peuvent différer des folios imprimés.
   Les entrées récupérées dans le sommaire imprimé portent `printed_page` ;
   elles ne sont pas présentées comme une localisation physique vérifiée.
5. Les pages sans texte sont listées dans le rapport. Une page vide peut être
   une page blanche ou une image : aucun OCR ni interprétation automatique
   d'images n'a été effectué. Les tableaux multicolonnes peuvent être désordonnés.
6. Les images et liens Markdown utiles restent référencés, sans téléchargement.
   Les chiffres présents seulement dans un graphique ou une vidéo ne deviennent
   pas du texte interrogeable à cette étape.
7. Vérifier les champs inconnus (`null`) du manifest. La date du PDF est une
   date de publication inconnue, pas sa date technique de création. La date de
   l'article Vitinha n'est pas déduite des articles recommandés. La saison de
   Scouting PSG est une inférence signalée dans `metadata_notes`.

Le statut `manual_review_status` reste `pending` tant que cette revue n'a pas
été effectuée. Noter les corrections nécessaires avant chunking. Une nouvelle
exécution de `--process` régénère le manifest et remet ce statut à `pending` :
les annotations de revue doivent donc être gardées dans un compte rendu séparé.
