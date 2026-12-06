# Recherche sémantique locale — étape 7.2

## Améliorations 7.2.1

`prepare_embedding_text(chunk)` ajoute `Document: <titre>` et `Section: <section>`
devant le texte envoyé à E5, sans modifier le champ `text` du chunk. Le préfixe
`passage: ` est ajouté ensuite, et `query: ` reste utilisé pour les questions.
Le contrôle de longueur porte sur cet ensemble et les tokens spéciaux, avec
une limite de `min(512, model.max_seq_length)`. Les chunks sont réduits avant
encodage, sans troncature silencieuse.

Les titres PDF ne sont plus détectés dans chaque bloc en majuscules : seules
les lignes de tête plausibles sont considérées, et le sommaire contraint les
titres lorsqu'il est présent. Les pieds de page chiffrés, colonnes espacées et
répétitions de noms d'équipes restent du contenu, pas des sections. Les titres
coupés sur plusieurs lignes peuvent être réunis. Couverture et sommaire sont
exclus du retrieval, mais restent intacts dans les documents sources.
Les petits fragments d'une même section sur pages voisines sont regroupés ;
les vrais changements de section et les coupures de pagination sont préservés.
Une petite fin est incluse dans le chunk précédent seulement si la taille cible
et la limite de tokens le permettent. Les courtes sections utiles sont conservées.

`chunk_diagnostics()` donne les tailles par document, les chunks de moins de
80 mots et leurs pages, ainsi que le maximum de tokens d'embedding lors d'un
build réel. Ces diagnostics sont affichés et sauvegardés dans `config.json`.
La configuration est maintenant en version 2 (`embedding_text_version=2`,
`chunking_version=2`). Les index v1 restent lisibles pour comparaison ; obtenir
les nouveaux embeddings exige une reconstruction complète, jamais un mélange
de vecteurs des deux versions. Le format des chunks et FAISS IndexFlatIP restent
compatibles, avec les mêmes contrôles de dimensions et d'intégrité.

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_rag_index
.\.venv\Scripts\python.exe rag_index.py --inspect-only
.\.venv\Scripts\python.exe rag_index.py
# Comparaison avec baseline figée et sauvegarde locale, réseau interdit
.\.venv\Scripts\python.exe compare_retrieval.py
```

La comparaison détaillée est dans `evaluation/retrieval_comparison.json` et le bilan humain
dans `evaluation/RETRIEVAL_COMPARISON.md`. L'index antérieur est conservé dans
`rag_store_before_7_2_1/`, ignoré par Git. `compare_retrieval.py` réutilise la
baseline enregistrée ; ce n'est pas un benchmark annoté de pertinence.

Cette étape ne génère pas de réponse : elle retourne des passages avec leur
score cosinus et leur provenance. Aucun accès à Groq ou football-data.org.
`access_level` est une métadonnée affichée, pas une autorisation effective.

## Préparation et inspection

Les trois documents sont présents. Leur statut de revue est `pending` dans le
manifest. Le PDF contient des pages sans texte (2, 111, 112). Ses tableaux,
colonnes et titres extraits nécessitent une revue ; les images et vidéos ne
sont pas transcrites. Voir `documents/REVIEW.md`. La construction reste possible
pour une expérimentation locale et affiche ces avertissements sans approuver
les documents. Le résultat ne constitue pas une validation du corpus.

```powershell
.\.venv\Scripts\python.exe rag_index.py --inspect-only
.\.venv\Scripts\python.exe -m unittest -v tests.test_rag_index
```

Les tests utilisent le vrai FAISS et un faux encodeur déterministe ; ils ne
mesurent pas la pertinence sémantique du vrai modèle.

## Construction réelle, après accord pour le modèle

Sans option, seul le cache local est autorisé :

```powershell
.\.venv\Scripts\python.exe rag_index.py
```

Si le modèle est absent, cette commande échoue explicitement. Pour autoriser
le téléchargement initial depuis Hugging Face, lancer volontairement :

```powershell
.\.venv\Scripts\python.exe rag_index.py --allow-model-download
```

Cette option est l'accord explicite d'accès réseau pour le modèle. Aucun document
n'est envoyé au serveur : seules les ressources du modèle sont téléchargées.
Le cache `.cache/embeddings/` reste dans le projet. Le cache est essayé d'abord,
même avec cette option. Les lancements suivants n'ont pas besoin de l'option.
Le modèle est conservé une seule fois en mémoire par processus.
Les poids sont chargés au format safetensors et `trust_remote_code=False`.
Il n'y a aucune désérialisation pickle de l'index ou de ses métadonnées.

```powershell
.\.venv\Scripts\python.exe search_documents.py "Pourquoi Vitinha résiste-t-il au pressing ?" --top-k 5
.\.venv\Scripts\python.exe search_documents.py "Comment le PSG défend-il les coups de pied arrêtés ?" --top-k 5
.\.venv\Scripts\python.exe search_documents.py "Quels principes de progression du ballon ressortent du rapport technique UEFA ?" --top-k 5
```

Les scores ne sont pas des probabilités. Aucun seuil de pertinence ni reranking
n'est ajouté. La qualité réelle des trois recherches reste à vérifier après
le téléchargement autorisé et la construction avec E5.

## Organisation du code

- `load_corpus()` lit seulement les documents du manifest, vérifie les fichiers,
  conserve leurs empreintes et les numéros physiques du PDF via `.pages.json`.
- `readable_markdown()` retire les URL et syntaxes d'images du texte à vectoriser
  en conservant les libellés. Les originaux processed restent inchangés.
- `chunk_document()` regroupe sections et paragraphes, vise 300 mots (souvent
  250–350), avec 40 mots de chevauchement au sein de la même section. Les petites
  sections et fins restent courtes. Les sections PDF sont détectées par une
  heuristique de titres en majuscules, à vérifier manuellement. Aucune conversion
  des folios imprimés en pages physiques n'est inventée.
- `get_encoder()` charge `intfloat/multilingual-e5-small` sur CPU ; `E5Encoder`
  vérifie le nombre de tokens. Les chunks trop longs sont réduits avant encodage,
  même s'ils passent sous 250 mots. Une question trop longue est refusée.
- `encode_normalized()` préfixe passages et questions par `passage: ` et
  `query: `, vérifie forme et valeurs, convertit en `np.float32` et normalise L2.
- `build_index()` crée un `faiss.IndexFlatIP` et sauvegarde `index.faiss`,
  `chunks.json` et `config.json` dans `rag_store/`.
- `load_index()` vérifie empreintes, documents courants, type d'index, nombre
  de lignes, dimension, identifiants et normalisation des vecteurs. Tout changement
  du corpus exige une reconstruction. Ne charger que son propre store local :
  les empreintes détectent la corruption accidentelle, pas la substitution
  malveillante simultanée de l'index et de sa configuration.
- `search()` encode la question et retourne le top-k exact, trié par score.
- `search_documents.py` affiche texte, score, titre, source, section, pages,
  URL disponible et identifiant du chunk, sans synthèse LLM.

Les empreintes incluent le manifest, les processed, les pages JSON et les raw
référencés. `rag_store/` et le cache du modèle sont ignorés par Git.

Documentation : [modèle E5](https://huggingface.co/intfloat/multilingual-e5-small),
[SentenceTransformer](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html),
[cosinus et produit scalaire FAISS](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances).
