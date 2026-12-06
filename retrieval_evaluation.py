"""Évaluation locale : suggestions automatiques séparées des jugements humains."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from rag_index import (RetrievalError, encode_normalized, file_hash, get_encoder,
                       load_index, read_json)
from reranker import RERANK_CANDIDATES, RERANK_MODEL, get_reranker, search_reranked

RERANK_SUFFIX = '_rerank'  # Variante reranker : fichiers séparés, la baseline reste intacte.

METRICS = ('precision_at_1', 'precision_at_5', 'recall_at_5', 'hit_rate_at_5', 'mrr_at_5')
# Indices de lecture, PAS des annotations : ils servent seulement à proposer des passages.
QUESTION_SPECS = [
    ('vitinha', 'Pourquoi Vitinha résiste-t-il au pressing selon l’analyse UEFA ?', 'vitinha_uefa', 'invites pressure'),
    ('vitinha', 'Combien de touches et de passes réussies Vitinha compte-t-il après les cinq premières journées ?', 'vitinha_uefa', '563'),
    ('vitinha', 'Quels sont les chiffres de Vitinha pour les passes cassant les lignes et les ballons en profondeur ?', 'vitinha_uefa', 'line-breaking passes (80)'),
    ('vitinha', 'Pourquoi Vitinha décroche-t-il près des défenseurs centraux dans la construction ?', 'vitinha_uefa', '3v2'),
    ('vitinha', 'Que dit Solskjær de la manière dont Vitinha échappe au marquage individuel ?', 'vitinha_uefa', 'tight man-marking'),
    ('vitinha', 'Quel exercice Solskjær conseille-t-il aux jeunes pour apprendre à scanner avant de recevoir ?', 'vitinha_uefa', 'warm-up'),
    ('vitinha', 'Combien de récupérations Vitinha réalise-t-il après cinq journées et quels joueurs le dépassent ?', 'vitinha_uefa', 'recoveries'),
    ('vitinha', 'Comment Vitinha a-t-il participé à la victoire contre Tottenham analysée par UEFA ?', 'vitinha_uefa', 'hat-trick'),
    ('scouting_statistiques', 'Comment Billy Carpenter compare-t-il la vitesse de jeu du PSG et d’Arsenal ?', 'scouting_psg', '1.42'),
    ('scouting_statistiques', 'Quelle possession et combien de séquences de plus de dix passes le PSG affiche-t-il ?', 'scouting_psg', '63%'),
    ('scouting_statistiques', 'Quels xG concédés par match l’article compare-t-il pour Arsenal et le PSG ?', 'scouting_psg', '0.84'),
    ('scouting_statistiques', 'Quel taux de conversion des récupérations hautes en buts est attribué au PSG ?', 'scouting_psg', '0.44'),
    ('scouting_joueurs', 'Quels conseils sont proposés pour défendre contre Kvaratskhelia ?', 'scouting_psg', 'deny the cutback'),
    ('scouting_joueurs', 'Quelles forces et vulnérabilités de Désiré Doué Billy Carpenter identifie-t-il ?', 'scouting_psg', 'For a tekky wingfielder'),
    ('scouting_joueurs', 'Quelles forces et limites le scouting attribue-t-il aux passes de Vitinha ?', 'scouting_psg', 'Not as dynamic a passer'),
    ('scouting_joueurs', 'Comment l’adversaire peut-il exploiter les déplacements et l’agressivité de João Neves ?', 'scouting_psg', 'overhelpful'),
    ('scouting_joueurs', 'Quelles différences le scouting fait-il entre les passes et les conduites de Fabián Ruiz sous pression ?', 'scouting_psg', 'carrier/dribbler'),
    ('scouting_joueurs', 'Quel espace l’article recommande-t-il d’attaquer quand Hakimi monte ?', 'scouting_psg', 'attack the space in behind'),
    ('rapport_uefa', 'Quels conseils de posture défensive sont tirés de l’exemple de Conor Bradley ?', 'uefa_ldc', 'low centre of gravity'),
    ('rapport_uefa', 'Quelle alternative aux passes courtes les gardiens utilisent-ils face au pressing haut ?', 'uefa_ldc', 'GOING LONGER'),
    ('rapport_uefa', 'Quel joueur inscrit le but de plus longue distance et à quelle distance selon le rapport ?', 'uefa_ldc', '35.8'),
    ('rapport_uefa', 'Quelle part des buts provient des coups de pied arrêtés, avec et sans penalties ?', 'uefa_ldc', '20% of all goals'),
    ('rapport_uefa', 'Quelle équipe est la plus productive sur coups de pied arrêtés et combien de buts marque-t-elle ?', 'uefa_ldc', 'Atleti were the most productive'),
    ('rapport_uefa', 'Pourquoi Chris Carling insiste-t-il sur l’intensité des courses sans ballon ?', 'uefa_ldc', 'out-of-possession intensity'),
    ('sans_reponse_connue', 'Quel est le salaire mensuel net exact de Vitinha selon ces trois documents ?', None, None),
    ('sans_reponse_connue', 'Quel est le menu alimentaire quotidien détaillé de João Neves selon ces documents ?', None, None),
]


class EvaluationError(ValueError):
    pass


def index_signature(config: dict) -> dict:
    """Lie les annotations à un index et à un découpage exacts."""
    return {key: config[key] for key in ('model', 'dimension', 'chunk_count', 'file_hashes', 'document_fingerprints')}


def create_question_set(root: Path) -> dict:
    """Génère des questions et indices de lecture ; tous les jugements restent pending."""
    _, chunks, config = load_index(root)
    questions = []
    for number, (category, question, document, cue) in enumerate(QUESTION_SPECS, 1):
        candidates = [chunk['chunk_id'] for chunk in chunks
                      if document and document in chunk['document_id'] and cue.casefold() in chunk['text'].casefold()]
        if document and not candidates:
            raise EvaluationError(f'Indice source introuvable pour Q{number:02d} ; vérifier le corpus, sans inventer de question.')
        questions.append({'question_id': f'Q{number:02d}', 'question': question, 'category': category,
            'suggested_answerability': 'answerable' if document else 'unknown',
            'reading_candidates': candidates, 'reading_hint': cue,
            'candidate_warning': 'Suggestions automatiques de lecture, jamais une vérité terrain.',
            'annotation': {'status': 'pending', 'answerability': 'unknown',
                           'relevant_chunk_ids': [], 'judgments_complete': False,
                           'annotator': None, 'notes': '', 'validated_at': None}})
    return {'schema_version': 1, 'index_signature': index_signature(config), 'questions': questions}


def validate_dataset(dataset: dict, chunks: list, config: dict) -> None:
    """Refuse IDs périmés, annotations contradictoires ou validation incomplète."""
    if dataset.get('schema_version') != 1 or dataset.get('index_signature') != index_signature(config):
        raise EvaluationError('Index différent du jeu annoté : réviser les annotations avant évaluation.')
    questions = dataset.get('questions')
    if not isinstance(questions, list) or not questions:
        raise EvaluationError('Jeu de questions vide.')
    known = {chunk['chunk_id'] for chunk in chunks}
    seen = set()
    for item in questions:
        if not isinstance(item.get('question_id'), str) or item['question_id'] in seen:
            raise EvaluationError('Identifiant de question absent ou dupliqué.')
        seen.add(item['question_id'])
        if not isinstance(item.get('question'), str) or not item['question'].strip() or not item.get('category'):
            raise EvaluationError('Question ou catégorie absente.')
        ann = item.get('annotation', {})
        if ann.get('status') not in {'pending', 'validated'} or ann.get('answerability') not in {'answerable', 'unanswerable', 'unknown'}:
            raise EvaluationError('Statut d’annotation invalide.')
        ids = ann.get('relevant_chunk_ids')
        if not isinstance(ids, list) or any(not isinstance(value, str) for value in ids) or len(ids) != len(set(ids)) or not set(ids) <= known:
            raise EvaluationError('Chunks pertinents inconnus ou dupliqués.')
        if ann['status'] == 'validated':
            if (not isinstance(ann.get('annotator'), str) or not ann['annotator'].strip()
                    or ann.get('judgments_complete') is not True or not ann.get('validated_at')):
                raise EvaluationError('Une validation humaine identifiée et complète est requise.')
            if ann['answerability'] == 'unknown' or (ann['answerability'] == 'answerable') != bool(ids):
                raise EvaluationError('Une question validée avec réponse doit avoir des passages pertinents ; sans réponse, aucun.')


def annotate_question(dataset: dict, question_id: str, relevant_ids: list, annotator: str,
                      answerability: str, complete: bool = False, notes: str = '') -> None:
    """Enregistre un jugement explicitement fourni par une personne, pas par la recherche."""
    item = next((item for item in dataset['questions'] if item['question_id'] == question_id), None)
    if item is None:
        raise EvaluationError('Question inconnue.')
    if not annotator.strip():
        raise EvaluationError('Nom ou identifiant de l’annotateur requis.')
    item['annotation'] = {'status': 'validated' if complete else 'pending',
        'answerability': answerability, 'relevant_chunk_ids': relevant_ids,
        'judgments_complete': complete, 'annotator': annotator, 'notes': notes,
        'validated_at': datetime.now(timezone.utc).isoformat() if complete else None}


def question_metrics(ranked_ids: list[str], relevant_ids: list[str]) -> dict:
    """Métriques binaires @5 ; P@5 a toujours pour dénominateur 5."""
    if len(ranked_ids) != len(set(ranked_ids)):
        raise EvaluationError('Classement dupliqué : mesure ambiguë.')
    relevant = set(relevant_ids)
    if not relevant:
        return {metric: None for metric in METRICS}
    ranked = ranked_ids[:5]
    hits = len(set(ranked) & relevant)
    first = next((rank for rank, chunk_id in enumerate(ranked, 1) if chunk_id in relevant), None)
    return {'precision_at_1': float(bool(ranked) and ranked[0] in relevant),
            'precision_at_5': hits / 5, 'recall_at_5': hits / len(relevant),
            'hit_rate_at_5': float(hits > 0), 'mrr_at_5': 1 / first if first else 0.0}


def aggregate_metrics(rows: list) -> dict:
    eligible = [row for row in rows if row['evaluation_status'] == 'scored']
    return {'scored_questions': len(eligible), **{
        metric: sum(row['metrics'][metric] for row in eligible) / len(eligible) if eligible else None
        for metric in METRICS}}


def evaluate_rankings(dataset: dict, rankings: dict) -> dict:
    """Mesure uniquement les références humaines validées, sans utiliser les candidats."""
    rows = []
    for item in dataset['questions']:
        ann = item['annotation']
        if item['question_id'] not in rankings:
            raise EvaluationError('Classement manquant : ne pas transformer une recherche non exécutée en score nul.')
        hits = rankings[item['question_id']][:5]
        if ann['status'] == 'validated' and (not ann.get('judgments_complete') or ann['answerability'] == 'unknown'):
            raise EvaluationError('Annotation validée incomplète.')
        status = ('pending' if ann['status'] != 'validated' else
                  'known_unanswerable' if ann['answerability'] == 'unanswerable' else 'scored')
        metrics = (question_metrics([hit['chunk_id'] for hit in hits], ann['relevant_chunk_ids'])
                   if status == 'scored' else {metric: None for metric in METRICS})
        failure = None
        if status == 'scored':
            failure = ('no_relevant_in_top5' if metrics['hit_rate_at_5'] == 0 else
                       'first_result_irrelevant' if metrics['precision_at_1'] == 0 else
                       'partial_recall' if metrics['recall_at_5'] < 1 else None)
        rows.append({'question_id': item['question_id'], 'question': item['question'],
                     'category': item['category'], 'evaluation_status': status,
                     'annotation': ann, 'metrics': metrics, 'failure': failure,
                     'retrieved_chunks': hits, 'returned_any_at5': bool(hits)})
    categories = sorted({row['category'] for row in rows})
    return {'global_metrics': aggregate_metrics(rows),
            'by_category': {category: aggregate_metrics([row for row in rows if row['category'] == category]) for category in categories},
            'coverage': {'total': len(rows), 'pending': sum(row['evaluation_status'] == 'pending' for row in rows),
                         'validated_answerable': sum(row['evaluation_status'] == 'scored' for row in rows),
                         'validated_unanswerable': sum(row['evaluation_status'] == 'known_unanswerable' for row in rows)},
            'questions': rows}


def retrieve_questions(root: Path, dataset: dict, encoder=None) -> dict:
    """Encode les questions en lot, avec le même FAISS et les mêmes préfixes que la CLI."""
    index, chunks, config = load_index(root)
    validate_dataset(dataset, chunks, config)
    encoder = encoder if encoder is not None else get_encoder(root)
    if encoder.model_name != config['model']:
        raise EvaluationError('Encodeur différent de la baseline.')
    vectors = encode_normalized(encoder, [item['question'] for item in dataset['questions']], 'query: ', index.d)
    scores, ids = index.search(vectors, min(5, index.ntotal))
    return {item['question_id']: [
        {'rank': rank, 'score': float(score), **chunks[int(row)]}
        for rank, (score, row) in enumerate(zip(score_row, id_row), 1)]
        for item, score_row, id_row in zip(dataset['questions'], scores, ids)}


def retrieve_questions_reranked(root: Path, dataset: dict, encoder=None, model=None) -> dict:
    """Même index vérifié et mêmes annotations ; les 20 candidats FAISS retriés, tous gardés pour le diagnostic."""
    _, chunks, config = load_index(root)
    validate_dataset(dataset, chunks, config)
    encoder = encoder if encoder is not None else get_encoder(root)
    if encoder.model_name != config['model']:
        raise EvaluationError('Encodeur différent de la baseline.')
    model = model if model is not None else get_reranker(root)
    return {item['question_id']: [
        {'rank': rank, **hit}
        for rank, hit in enumerate(search_reranked(item['question'], RERANK_CANDIDATES, root=root,
                                                   encoder=encoder, model=model), 1)]
        for item in dataset['questions']}


def add_initial_ranks(results: dict, rankings: dict) -> None:
    """Rang FAISS initial (1 à 20) de chaque passage pertinent ; None s'il n'était pas candidat."""
    for row in results['questions']:
        initial = {hit['chunk_id']: hit['initial_rank'] for hit in rankings[row['question_id']]}
        row['relevant_initial_ranks'] = {chunk_id: initial.get(chunk_id)
                                         for chunk_id in row['annotation']['relevant_chunk_ids']}


def initial_rank_lines(results: dict) -> list:
    """Section du rapport _rerank : où étaient les passages pertinents avant le reranking."""
    rows = [row for row in results['questions'] if row['evaluation_status'] == 'scored']
    ranks = [rank for row in rows for rank in row['relevant_initial_ranks'].values()]
    lines = ['', f'## Rang FAISS initial des passages pertinents (sur {RERANK_CANDIDATES} candidats)', '',
             f'Le reranker ne trie que les {RERANK_CANDIDATES} premiers candidats FAISS : un passage pertinent absent '
             'de cette liste ne peut pas être récupéré.', '',
             f"Passages pertinents hors des {RERANK_CANDIDATES} candidats : {ranks.count(None)} / {len(ranks)}.", '']
    for row in rows:
        labels = [f"`{chunk_id}` rang {rank}" if rank else f"`{chunk_id}` **hors des {RERANK_CANDIDATES} candidats**"
                  for chunk_id, rank in row['relevant_initial_ranks'].items()]
        lines.append(f"- {row['question_id']} : {' ; '.join(labels)}.")
    if not rows:
        lines.append('Aucune question notée.')
    return lines


def write_reports(root: Path, results: dict, rerank: bool = False) -> None:
    """Rapports explicitant les dénominateurs et l’absence éventuelle de vérité terrain."""
    suffix = RERANK_SUFFIX if rerank else ''
    (root / f'evaluation_results{suffix}.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    def value(number):
        return 'N/A' if number is None else f'{number:.4f}'
    coverage = results['coverage']
    title = ('# Évaluation quantitative du retrieval FAISS'
             + (f' + reranker ({RERANK_MODEL}, {RERANK_CANDIDATES} candidats)' if rerank else ''))
    lines = [title, '',
        f"Questions : {coverage['total']} ; en attente : {coverage['pending']} ; validées avec réponse : {coverage['validated_answerable']} ; validées sans réponse : {coverage['validated_unanswerable']}.", '',
        'Les suggestions automatiques ne sont jamais utilisées comme vérité terrain.',
        'Moyennes macro sur les seules questions avec réponse et annotations humaines complètes validées. Les métriques des questions en attente ou sans réponse sont N/A.', '',
        '| Catégorie | Questions notées | P@1 | P@5 | R@5 | Hit@5 | MRR@5 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for category, metrics in [('Global', results['global_metrics']), *results['by_category'].items()]:
        lines.append(f"| {category} | {metrics['scored_questions']} | " + ' | '.join(value(metrics[key]) for key in METRICS) + ' |')
    lines += ['', '## Conventions', '',
        '- P@1 : le premier passage est-il pertinent ? P@5 : nombre de passages pertinents du top-5 divisé par 5, même si moins de cinq sont retournés.',
        '- R@5 : passages pertinents retrouvés divisés par tous les passages pertinents annotés dans le corpus. Les chevauchements sont jugés séparément ; ne pas annoter seulement les cinq suggestions.',
        '- Hit@5 : au moins un passage pertinent dans les cinq premiers. MRR@5 : inverse du rang du premier passage pertinent, ou zéro.',
        '- Sans réponse connue : ne pas confondre absence de connaissance et absence de réponse prouvée dans le corpus. Seule une revue humaine peut valider « unanswerable ». Aucun score de réussite d’abstention n’est calculé : FAISS retourne des voisins sans seuil.',
        '- Les scores cosinus ne sont pas des labels de pertinence. Le jeu est exploratoire, créé à partir du corpus, sans séparation développement/test indépendante.', '',
        '## Analyse des questions échouées', '']
    failures = [row for row in results['questions'] if row['failure']]
    if not failures:
        lines.append('Aucun échec mesurable.' if coverage['validated_answerable'] else
                     'Analyse indisponible : aucune question avec réponse ne dispose encore d’une annotation humaine validée. Cela ne signifie pas que le retrieval est correct.')
    for row in failures:
        expected = set(row['annotation']['relevant_chunk_ids'])
        retrieved = {hit['chunk_id'] for hit in row['retrieved_chunks']}
        lines += [f"### {row['question_id']} — {row['question']}",
                  f"Diagnostic : {row['failure']}. Passages pertinents manquants : {', '.join(sorted(expected - retrieved)) or 'aucun'}."]
    if rerank:
        lines += initial_rank_lines(results)
    lines += ['', '## Détail des recherches — les lignes pending ne sont pas évaluées', '']
    for row in results['questions']:
        lines += [f"### {row['question_id']} [{row['evaluation_status']}] — {row['question']}"]
        for hit in row['retrieved_chunks']:
            # Variante reranker : score cross-encoder, puis rang et cosinus FAISS d'origine.
            scores = (f"cross-encoder {hit['rerank_score']:.4f} ; FAISS rang {hit['initial_rank']} ({hit['score']:.4f})"
                      if rerank else f"{hit['score']:.4f}")
            lines.append(f"- Rang {hit['rank']} ; {scores} ; `{hit['chunk_id']}` ; {hit['title']} ; {hit['section']} ; pages {hit['pages']}.")
    lines += ['', '## Décision sur une recherche hybride', '',
              'Décision non justifiée tant que les annotations ne sont pas validées. Après revue : analyser les questions manquées, la couverture par catégorie et les erreurs lexicales/sémantiques avant de comparer une autre méthode sur le même jeu figé.']
    (root / f'EVALUATION_RETRIEVAL{suffix}.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--init', action='store_true', help='Crée les questions pending sans écraser les annotations')
    actions.add_argument('--review', metavar='QUESTION_ID', help='Affiche les candidats de lecture et le jugement courant')
    actions.add_argument('--find', metavar='TEXTE', help='Recherche littérale dans tous les chunks, hors top-5')
    actions.add_argument('--annotate', metavar='QUESTION_ID')
    parser.add_argument('--relevant', nargs='*', default=[])
    parser.add_argument('--annotator', default='')
    parser.add_argument('--answerability', choices=['answerable', 'unanswerable', 'unknown'], default='unknown')
    parser.add_argument('--complete-judgments', action='store_true', help='Attestation humaine : tous les passages pertinents du corpus ont été examinés')
    parser.add_argument('--notes', default='')
    parser.add_argument('--rerank', action='store_true',
                        help=f'Évalue FAISS + reranker ({RERANK_CANDIDATES} candidats) ; fichiers suffixés {RERANK_SUFFIX}')
    args = parser.parse_args()
    if args.rerank and (args.init or args.review or args.find or args.annotate):
        parser.error('--rerank concerne seulement l’évaluation, pas --init, --review, --find ni --annotate.')
    root = Path(__file__).resolve().parent
    eval_dir = root / 'evaluation'  # données et rapports d'évaluation ; l'index reste sous root
    path = eval_dir / 'retrieval_questions.json'
    try:
        if args.init:
            if path.exists():
                raise EvaluationError('Jeu déjà présent ; aucune annotation écrasée.')
            path.write_text(json.dumps(create_question_set(root), ensure_ascii=False, indent=2), encoding='utf-8')
            print('26 questions créées, toutes pending. Aucun label de pertinence validé automatiquement.')
            return
        _, chunks, config = load_index(root)
        if args.find:
            for chunk in chunks:
                if args.find.casefold() in (chunk['text'] + ' ' + chunk['section']).casefold():
                    print(json.dumps(chunk, ensure_ascii=False, indent=2))
            return
        dataset = read_json(path)
        validate_dataset(dataset, chunks, config)
        if args.annotate:
            annotate_question(dataset, args.annotate, args.relevant, args.annotator,
                              args.answerability, args.complete_judgments, args.notes)
            validate_dataset(dataset, chunks, config)
            path.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding='utf-8')
            print('Jugement enregistré ; relancez l’évaluation pour actualiser les rapports.')
        elif args.review:
            item = next((item for item in dataset['questions'] if item['question_id'] == args.review), None)
            if item is None:
                raise EvaluationError('Question inconnue.')
            print(json.dumps(item, ensure_ascii=False, indent=2))
            candidates = set(item['reading_candidates'])
            # Ajouter les résultats sémantiques déjà proposés sans les convertir en labels.
            results_path = eval_dir / 'evaluation_results.json'
            if results_path.exists():
                previous = read_json(results_path)
                row = next((row for row in previous['questions'] if row['question_id'] == args.review), None)
                if row:
                    candidates.update(hit['chunk_id'] for hit in row['retrieved_chunks'])
            for chunk in chunks:
                if chunk['chunk_id'] in candidates:
                    print(json.dumps(chunk, ensure_ascii=False, indent=2))
        else:
            from unittest.mock import patch
            with patch('socket.socket.connect', side_effect=RuntimeError('Réseau interdit pendant cette évaluation')):
                rankings = (retrieve_questions_reranked(root, dataset) if args.rerank
                            else retrieve_questions(root, dataset))
            results = evaluate_rankings(dataset, rankings)
            if args.rerank:
                add_initial_ranks(results, rankings)
                results.update(reranker={'model': RERANK_MODEL, 'candidates': RERANK_CANDIDATES})
            results.update(schema_version=1, generated_at=datetime.now(timezone.utc).isoformat(),
                           index_signature=index_signature(config), dataset_sha256=file_hash(path))
            write_reports(eval_dir, results, args.rerank)
            print(json.dumps({'coverage': results['coverage'], 'global_metrics': results['global_metrics']}, ensure_ascii=False, indent=2))
    except (EvaluationError, RetrievalError, OSError) as error:
        parser.exit(1, f'Erreur : {error}\n')


if __name__ == '__main__':
    main()
