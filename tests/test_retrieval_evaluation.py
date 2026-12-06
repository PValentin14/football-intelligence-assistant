"""Métriques sur fixtures fictives, sans modèle ni réseau."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import faiss
import numpy as np

import retrieval_evaluation as evaluation


def question(qid='Q01', category='test', status='validated', answerability='answerable', relevant=None):
    return {'question_id': qid, 'question': 'Question fictive ?', 'category': category,
            'reading_candidates': ['suggestion-not-ground-truth'],
            'annotation': {'status': status, 'answerability': answerability,
                           'relevant_chunk_ids': ['a', 'c'] if relevant is None else relevant,
                           'judgments_complete': status == 'validated', 'annotator': 'fixture-human',
                           'validated_at': '2026-01-01T00:00:00Z' if status == 'validated' else None}}


def hits(*ids):
    return [{'rank': i, 'chunk_id': chunk, 'score': 0.9 - i / 100, 'title': 'Fictif',
             'section': 'Section', 'pages': []} for i, chunk in enumerate(ids, 1)]


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        blocker = patch('socket.socket.connect', side_effect=AssertionError('Réseau interdit'))
        blocker.start()
        self.addCleanup(blocker.stop)
        self.config = {'model': 'fake', 'dimension': 3, 'chunk_count': 3,
                       'file_hashes': {'chunks.json': 'fakehash'}, 'document_fingerprints': {'fake.md': 'hash'}}
        self.chunks = [{'chunk_id': value} for value in ('a', 'b', 'c')]
        self.dataset = {'schema_version': 1, 'index_signature': evaluation.index_signature(self.config),
                        'questions': [question()]}

    def test_metrics_multiple_relevant_and_first_rank(self):
        actual = evaluation.question_metrics(['b', 'a', 'x', 'c', 'z'], ['a', 'c', 'outside'])
        self.assertEqual(actual['precision_at_1'], 0)
        self.assertEqual(actual['precision_at_5'], 2 / 5)
        self.assertEqual(actual['recall_at_5'], 2 / 3)
        self.assertEqual(actual['hit_rate_at_5'], 1)
        self.assertEqual(actual['mrr_at_5'], 1 / 2)

    def test_rank_five_counts_rank_six_does_not(self):
        self.assertEqual(evaluation.question_metrics(['b', 'c', 'd', 'e', 'a'], ['a'])['mrr_at_5'], 1 / 5)
        result = evaluation.question_metrics(['b', 'c', 'd', 'e', 'f', 'a'], ['a'])
        self.assertTrue(all(value == 0 for value in result.values()))

    def test_empty_rankings_short_rankings_and_no_answer(self):
        self.assertTrue(all(value == 0 for value in evaluation.question_metrics([], ['a']).values()))
        self.assertEqual(evaluation.question_metrics(['a'], ['a'])['precision_at_5'], 1 / 5)
        self.assertTrue(all(value is None for value in evaluation.question_metrics(['a'], []).values()))
        with self.assertRaises(evaluation.EvaluationError):
            evaluation.question_metrics(['a', 'a'], ['a'])

    def test_pending_suggestions_never_become_ground_truth(self):
        self.dataset['questions'] = [question(status='pending', answerability='unknown', relevant=[])]
        result = evaluation.evaluate_rankings(self.dataset, {'Q01': hits('suggestion-not-ground-truth')})
        self.assertEqual(result['coverage']['pending'], 1)
        self.assertEqual(result['global_metrics']['scored_questions'], 0)
        self.assertIsNone(result['global_metrics']['precision_at_1'])

    def test_global_categories_and_failures_macro_averages(self):
        self.dataset['questions'] = [question(category='alpha'), question('Q02', 'beta', relevant=['b']),
                                    question('Q03', status='pending'),
                                    question('Q04', 'controls', answerability='unanswerable', relevant=[])]
        result = evaluation.evaluate_rankings(self.dataset, {'Q01': hits('a'), 'Q02': hits('x'), 'Q03': [], 'Q04': hits('a')})
        self.assertEqual(result['global_metrics']['precision_at_1'], 0.5)
        self.assertEqual(result['global_metrics']['recall_at_5'], 0.25)
        self.assertEqual(result['global_metrics']['scored_questions'], 2)
        self.assertEqual(result['by_category']['alpha']['precision_at_1'], 1)
        self.assertIsNone(result['by_category']['controls']['mrr_at_5'])
        self.assertEqual(result['questions'][0]['failure'], 'partial_recall')
        self.assertEqual(result['questions'][1]['failure'], 'no_relevant_in_top5')
        self.assertEqual(result['coverage']['validated_unanswerable'], 1)

    def test_validation_unknown_ids_stale_index_and_incomplete_judgments(self):
        evaluation.validate_dataset(self.dataset, self.chunks, self.config)
        for mutation in ('id', 'signature', 'incomplete', 'empty', 'annotator'):
            dataset = copy.deepcopy(self.dataset)
            ann = dataset['questions'][0]['annotation']
            if mutation == 'id': ann['relevant_chunk_ids'] = ['unknown']
            elif mutation == 'signature': dataset['index_signature']['dimension'] = 999
            elif mutation == 'incomplete': ann['judgments_complete'] = False
            elif mutation == 'empty': ann['relevant_chunk_ids'] = []
            elif mutation == 'annotator': ann['annotator'] = None
            with self.subTest(mutation=mutation), self.assertRaises(evaluation.EvaluationError):
                evaluation.validate_dataset(dataset, self.chunks, self.config)

    def test_manual_annotation_is_pending_until_explicit_attestation(self):
        evaluation.annotate_question(self.dataset, 'Q01', ['a'], 'person', 'answerable')
        self.assertEqual(self.dataset['questions'][0]['annotation']['status'], 'pending')
        evaluation.annotate_question(self.dataset, 'Q01', ['a', 'c'], 'person', 'answerable', complete=True)
        evaluation.validate_dataset(self.dataset, self.chunks, self.config)
        self.assertEqual(self.dataset['questions'][0]['annotation']['status'], 'validated')
        with self.assertRaises(evaluation.EvaluationError):
            evaluation.annotate_question(self.dataset, 'Q99', [], 'person', 'unknown')

    def test_missing_ranking_not_silently_counted_as_failure(self):
        with self.assertRaises(evaluation.EvaluationError):
            evaluation.evaluate_rankings(self.dataset, {})

    def test_reports_without_human_labels_have_null_metrics(self):
        self.dataset['questions'] = [question(status='pending', answerability='unknown', relevant=[])]
        result = evaluation.evaluate_rankings(self.dataset, {'Q01': hits('a')})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evaluation.write_reports(root, result)
            data = json.loads((root / 'evaluation_results.json').read_text(encoding='utf-8'))
            self.assertIsNone(data['global_metrics']['mrr_at_5'])
            report = (root / 'EVALUATION_RETRIEVAL.md').read_text(encoding='utf-8')
            self.assertIn('N/A', report)
            self.assertIn('aucune question', report)

    def test_batch_retrieval_prefixes_and_chunk_mapping_without_model(self):
        config = copy.deepcopy(self.config)
        config['dimension'] = 2
        dataset = copy.deepcopy(self.dataset)
        dataset['index_signature'] = evaluation.index_signature(config)
        dataset['questions'].append(question('Q02'))
        index = faiss.IndexFlatIP(2)
        index.add(np.array([[1, 0], [0, 1], [-1, 0]], dtype=np.float32))

        class FakeEncoder:
            model_name = 'fake'
            def encode(self, texts):
                self.texts = texts
                return np.array([[0, 1], [1, 0]], dtype=np.float32)

        encoder = FakeEncoder()
        with patch('retrieval_evaluation.load_index', return_value=(index, self.chunks, config)):
            result = evaluation.retrieve_questions(Path('.'), dataset, encoder)
        self.assertTrue(all(text.startswith('query: ') for text in encoder.texts))
        self.assertEqual(result['Q01'][0]['chunk_id'], 'b')
        self.assertEqual(result['Q02'][0]['chunk_id'], 'a')


if __name__ == '__main__':
    unittest.main()
