"""Reranker cross-encoder : modèle, index et LLM simulés, sans téléchargement ni réseau."""

import contextlib
import copy
import functools
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import agent
import e2e_evaluation
import reranker
import retrieval_evaluation as evaluation
from rag_index import RetrievalError
from test_retrieval_evaluation import question


def candidates(count=4):
    """Candidats FAISS fictifs, dans l'ordre FAISS : c1 premier."""
    return [{"score": 0.9 - rank / 100, "chunk_id": f"c{rank}", "text": f"Passage {rank}", "title": "Doc",
             "section": "S", "pages": [rank], "page_start": rank, "page_end": rank, "source": "UEFA"}
            for rank in range(1, count + 1)]


def cross_encoder(scores):
    """Faux cross-encoder : predict renvoie les scores donnés, dans l'ordre des paires."""
    model = Mock()
    model.predict.return_value = list(scores)
    return model


class NetworkBlocked(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)


class RerankTests(NetworkBlocked):
    def test_sorted_by_score_with_fields_and_initial_rank(self):
        results = reranker.rerank("Question ?", candidates(), 4, cross_encoder([0.1, 0.7, -2.0, 3.5]))
        self.assertEqual([hit["chunk_id"] for hit in results], ["c4", "c2", "c1", "c3"])
        self.assertEqual([hit["initial_rank"] for hit in results], [4, 2, 1, 3])
        self.assertEqual([hit["rerank_score"] for hit in results], [3.5, 0.7, 0.1, -2.0])
        original = candidates()[3]
        self.assertEqual({key: results[0][key] for key in original}, original)  # Tous les champs d'origine gardés.

    def test_top_k_limits_results(self):
        model = cross_encoder([0.1, 0.7, -2.0, 3.5])
        self.assertEqual([hit["chunk_id"] for hit in reranker.rerank("q", candidates(), 2, model)], ["c4", "c2"])
        self.assertEqual(len(reranker.rerank("q", candidates(), 10, cross_encoder([0, 0, 0, 0]))), 4)

    def test_ties_keep_faiss_order(self):
        results = reranker.rerank("q", candidates(3), 3, cross_encoder([1.0, 1.0, 1.0]))
        self.assertEqual([hit["initial_rank"] for hit in results], [1, 2, 3])

    def test_pairs_use_raw_question_and_title_section_text(self):
        model = cross_encoder([0.0, 0.0])
        hits = candidates(2)
        hits[1].update(title="Scouting PSG", section="Vitinha")
        results = reranker.rerank("Pourquoi Vitinha ?", hits, 2, model)
        self.assertEqual(model.predict.call_args.args[0], [("Pourquoi Vitinha ?", "Doc — S — Passage 1"),
                                                            ("Pourquoi Vitinha ?", "Scouting PSG — Vitinha — Passage 2")])
        # Le texte renvoyé reste le texte seul, sans titre ni section.
        self.assertEqual(sorted(hit["text"] for hit in results), ["Passage 1", "Passage 2"])

    def test_input_not_mutated_and_empty_or_invalid(self):
        original = candidates(2)
        reranker.rerank("q", original, 2, cross_encoder([0.0, 1.0]))
        self.assertEqual(original, candidates(2))
        with patch("reranker.get_reranker", side_effect=AssertionError("modèle chargé")):
            self.assertEqual(reranker.rerank("q", [], 5), [])
        for top_k in (0, -1, 2.0, True):
            with self.subTest(top_k=top_k), self.assertRaises(RetrievalError):
                reranker.rerank("q", candidates(1), top_k, cross_encoder([0.0]))

    def test_search_reranked_asks_20_candidates_without_e5_prefix(self):
        model = cross_encoder([float(rank) for rank in range(20)])
        encoder = object()
        with patch("reranker.search", return_value=candidates(20)) as search:
            results = reranker.search_reranked("  Question brute ?  ", 5, root=Path("racine"),
                                               encoder=encoder, model=model)
        search.assert_called_once_with(Path("racine"), "  Question brute ?  ", top_k=reranker.RERANK_CANDIDATES,
                                       encoder=encoder)
        self.assertEqual(reranker.RERANK_CANDIDATES, 20)
        queries = {pair[0] for pair in model.predict.call_args.args[0]}
        self.assertEqual(queries, {"Question brute ?"})  # Ni « query: », ni espaces de bord.
        self.assertEqual([hit["initial_rank"] for hit in results], [20, 19, 18, 17, 16])


class LoadingTests(NetworkBlocked):
    def setUp(self):
        super().setUp()
        cache = patch.dict(reranker._RERANKERS, clear=True)
        cache.start()
        self.addCleanup(cache.stop)

    def fake_library(self, constructor):
        return patch.dict(sys.modules, {"sentence_transformers": NS(CrossEncoder=constructor)})

    def test_loaded_once_from_local_cache_only(self):
        constructor = Mock(return_value="modèle")
        with tempfile.TemporaryDirectory() as folder, self.fake_library(constructor):
            root = Path(folder)
            self.assertEqual(reranker.get_reranker(root), "modèle")
            self.assertEqual(reranker.get_reranker(root), "modèle")
        constructor.assert_called_once()
        args, kwargs = constructor.call_args
        self.assertEqual(args, (reranker.RERANK_MODEL,))
        self.assertTrue(kwargs["local_files_only"])
        self.assertEqual(kwargs["device"], "cpu")
        self.assertTrue(kwargs["cache_folder"].endswith(str(Path(".cache") / "reranker")))
        self.assertEqual(kwargs["model_kwargs"], {"use_safetensors": True})

    def test_missing_model_never_downloads_by_default(self):
        constructor = Mock(side_effect=OSError("absent du cache"))
        with tempfile.TemporaryDirectory() as folder, self.fake_library(constructor), \
                self.assertRaises(RetrievalError):
            reranker.get_reranker(Path(folder))
        constructor.assert_called_once()
        self.assertTrue(constructor.call_args.kwargs["local_files_only"])

    def test_download_only_when_allowed(self):
        constructor = Mock(side_effect=[OSError("absent du cache"), "modèle"])
        with tempfile.TemporaryDirectory() as folder, self.fake_library(constructor):
            self.assertEqual(reranker.get_reranker(Path(folder), allow_download=True), "modèle")
        self.assertFalse(constructor.call_args.kwargs["local_files_only"])


class RetrievalEvaluationRerankTests(NetworkBlocked):
    def setUp(self):
        super().setUp()
        self.config = {"model": "fake", "dimension": 2, "chunk_count": 4,
                       "file_hashes": {"chunks.json": "h"}, "document_fingerprints": {"doc.md": "h"}}
        self.chunks = [{"chunk_id": f"c{rank}"} for rank in range(1, 5)]
        self.dataset = {"schema_version": 1, "index_signature": evaluation.index_signature(self.config),
                        "questions": [question("Q01", relevant=["c3", "c9"])]}
        self.chunks.append({"chunk_id": "c9"})

    def rankings(self):
        """c3 (FAISS 3) remonte en tête ; c9 n'était pas parmi les candidats."""
        order = [3, 1, 2, 4]
        return {"Q01": [{"rank": rank, "chunk_id": f"c{initial}", "initial_rank": initial, "score": 0.5,
                         "rerank_score": 5.0 - rank, "title": "Doc", "section": "S", "pages": []}
                        for rank, initial in enumerate(order, 1)]}

    def test_retrieve_reranked_checks_index_and_uses_20_candidates(self):
        encoder = NS(model_name="fake")
        hits = [{"chunk_id": "c3", "initial_rank": 3}, {"chunk_id": "c1", "initial_rank": 1}]
        with patch("retrieval_evaluation.load_index", return_value=(None, self.chunks, self.config)), \
                patch("retrieval_evaluation.search_reranked", return_value=hits) as search:
            result = evaluation.retrieve_questions_reranked(Path("."), self.dataset, encoder, model="ce")
        self.assertEqual(search.call_args.args, ("Question fictive ?", 20))
        self.assertEqual(search.call_args.kwargs["model"], "ce")
        self.assertEqual([(hit["rank"], hit["chunk_id"]) for hit in result["Q01"]], [(1, "c3"), (2, "c1")])

    def test_retrieve_reranked_refuses_stale_annotations(self):
        dataset = copy.deepcopy(self.dataset)
        dataset["index_signature"]["dimension"] = 999
        with patch("retrieval_evaluation.load_index", return_value=(None, self.chunks, self.config)), \
                patch("retrieval_evaluation.search_reranked") as search, self.assertRaises(evaluation.EvaluationError):
            evaluation.retrieve_questions_reranked(Path("."), dataset, NS(model_name="fake"), model="ce")
        search.assert_not_called()

    def test_rerank_reports_in_separate_files_with_initial_ranks(self):
        rankings = self.rankings()
        results = evaluation.evaluate_rankings(self.dataset, rankings)
        evaluation.add_initial_ranks(results, rankings)
        self.assertEqual(results["questions"][0]["relevant_initial_ranks"], {"c3": 3, "c9": None})
        self.assertEqual(results["global_metrics"]["precision_at_1"], 1)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evaluation.write_reports(root, results, rerank=True)
            self.assertEqual(sorted(path.name for path in root.iterdir()),
                             ["EVALUATION_RETRIEVAL_rerank.md", "evaluation_results_rerank.json"])
            report = (root / "EVALUATION_RETRIEVAL_rerank.md").read_text(encoding="utf-8")
            data = json.loads((root / "evaluation_results_rerank.json").read_text(encoding="utf-8"))
        self.assertIn("Passages pertinents hors des 20 candidats : 1 / 2.", report)
        self.assertIn("- Q01 : `c3` rang 3 ; `c9` **hors des 20 candidats**.", report)
        self.assertIn("cross-encoder 4.0000 ; FAISS rang 3 (0.5000)", report)
        self.assertEqual(data["questions"][0]["relevant_initial_ranks"]["c9"], None)

    def test_base_report_unchanged_without_rerank(self):
        rankings = self.rankings()
        results = evaluation.evaluate_rankings(self.dataset, rankings)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evaluation.write_reports(root, results)
            self.assertEqual(sorted(path.name for path in root.iterdir()),
                             ["EVALUATION_RETRIEVAL.md", "evaluation_results.json"])
            report = (root / "EVALUATION_RETRIEVAL.md").read_text(encoding="utf-8")
        self.assertTrue(report.startswith("# Évaluation quantitative du retrieval FAISS\n"))
        self.assertNotIn("cross-encoder", report)
        self.assertNotIn("Rang FAISS initial", report)
        self.assertIn("- Rang 1 ; 0.5000 ; `c3` ;", report)

    def test_rerank_rejected_outside_evaluation(self):
        with patch("sys.argv", ["retrieval_evaluation.py", "--rerank", "--find", "x"]), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit), \
                patch("retrieval_evaluation.load_index", side_effect=AssertionError("index chargé")):
            evaluation.main()


class AgentRerankTests(NetworkBlocked):
    def fake_modules(self, search, search_reranked):
        return patch.dict(sys.modules, {"rag_index": NS(search=search, RetrievalError=RetrievalError),
                                        "reranker": NS(search_reranked=search_reranked)})

    def test_default_tool_unchanged(self):
        self.assertFalse(agent.USE_RERANK)
        assistant = agent.FootballAssistant(Mock())
        self.assertFalse(assistant.rerank)
        self.assertIs(assistant.allowed_tools["search_documents"], agent.search_documents)

    def test_rerank_tool_and_top_k(self):
        assistant = agent.FootballAssistant(Mock(), rerank=True)
        tool = assistant.allowed_tools["search_documents"]
        self.assertIsInstance(tool, functools.partial)
        self.assertEqual(tool.keywords, {"rerank": True})
        search, reranked = Mock(side_effect=AssertionError("FAISS direct")), Mock(return_value=candidates(2))
        with self.fake_modules(search, reranked):
            data = tool(query="Vitinha pressing")
        reranked.assert_called_once_with("Vitinha pressing", agent.DOCUMENT_TOP_K)
        self.assertEqual([passage["chunk_id"] for passage in data["passages"]], ["c1", "c2"])
        self.assertNotIn("rerank_score", data["passages"][0])  # Le modèle ne voit toujours aucun score.

    def test_without_rerank_uses_faiss_search(self):
        search, reranked = Mock(return_value=candidates(1)), Mock(side_effect=AssertionError("reranker"))
        with self.fake_modules(search, reranked):
            agent.search_documents("Vitinha pressing")
        self.assertEqual(search.call_args.kwargs, {"top_k": agent.DOCUMENT_TOP_K})

    def test_reranker_error_hidden_from_model(self):
        reranked = Mock(side_effect=RetrievalError("Reranker indisponible dans le cache"))
        with self.fake_modules(Mock(), reranked), self.assertRaises(agent.DocumentIndexError):
            agent.search_documents("Vitinha pressing", rerank=True)

    def test_cli_flag_and_default(self):
        for argv, expected in ((["--rerank"], {"rerank": True}), ([], {})):
            with self.subTest(argv=argv), patch("agent.create_assistant") as create, \
                    patch("builtins.input", side_effect=EOFError), \
                    patch("sys.argv", ["agent.py", "--no-log", *argv]), contextlib.redirect_stdout(io.StringIO()):
                agent.main()
            self.assertEqual(create.call_args.kwargs, {"debug": False, "log_path": None, **expected})

    def test_create_assistant_passes_flag(self):
        with patch("agent.load_dotenv"), patch.dict("os.environ", {"GROQ_API_KEY": "fake-test-key"}), \
                patch("agent.GroqBackend"):
            self.assertTrue(agent.create_assistant("groq", rerank=True).rerank)
            self.assertFalse(agent.create_assistant("groq").rerank)


class E2ERerankTests(NetworkBlocked):
    QUESTIONS = [{"question_id": "Q01", "question": "Question ?", "category": "cat",
                  "annotation": {"answerability": "answerable", "relevant_chunk_ids": ["c1"], "notes": "Réponse : x"}}]

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.eval_dir = self.root / "evaluation"
        self.eval_dir.mkdir()
        (self.eval_dir / "retrieval_questions.json").write_text(json.dumps({"questions": self.QUESTIONS}), encoding="utf-8")

    def test_variant_file_names(self):
        for verify, rerank, expected in ((False, False, "e2e_results.jsonl"), (True, False, "e2e_results_verify.jsonl"),
                                         (False, True, "e2e_results_rerank.jsonl"),
                                         (True, True, "e2e_results_rerank_verify.jsonl")):
            with self.subTest(verify=verify, rerank=rerank):
                self.assertEqual(e2e_evaluation.variant_file("e2e_results.jsonl", verify, rerank), expected)
        self.assertEqual(e2e_evaluation.variant_file("E2E_EVALUATION.md", True), "E2E_EVALUATION_verify.md")

    def factory(self, rerank):
        def make():
            client = Mock()
            client.responses.create.side_effect = [
                NS(output=[NS(type="function_call", name="search_documents",
                              arguments=json.dumps({"query": "Vitinha"}), call_id="d1")],
                   output_text="", status="completed", usage=NS(input_tokens=10, output_tokens=1)),
                NS(output=[NS(type="message")], output_text="Réponse.", status="completed",
                   usage=NS(input_tokens=10, output_tokens=1))]
            assistant = agent.FootballAssistant(client, model="m", provider="groq", verify=False, rerank=rerank)
            assistant.allowed_tools["search_documents"] = Mock(return_value={"passages": [
                {"chunk_id": "c1", "document": "Doc", "source": "UEFA", "section": "S", "pages": None, "text": "t"}]})
            return assistant
        return make

    def run_main(self, *argv, rerank=False):
        with contextlib.redirect_stdout(io.StringIO()):
            e2e_evaluation.main(["--sleep", "0", *argv], root=self.root, factory=self.factory(rerank))

    def test_rerank_variant_written_apart(self):
        self.run_main("--rerank", rerank=True)
        names = sorted(path.name for path in self.eval_dir.iterdir() if path.name != "retrieval_questions.json")
        self.assertEqual(names, ["E2E_EVALUATION_rerank.md", "e2e_grades_rerank.csv", "e2e_grading_rerank.md",
                                 "e2e_results_rerank.jsonl"])
        row = json.loads((self.eval_dir / "e2e_results_rerank.jsonl").read_text(encoding="utf-8"))
        self.assertTrue(row["rerank"])
        self.assertIn("Modèles : groq / m + reranker.", (self.eval_dir / "E2E_EVALUATION_rerank.md").read_text(encoding="utf-8"))

    def test_baseline_names_unchanged_without_rerank(self):
        self.run_main()
        names = sorted(path.name for path in self.eval_dir.iterdir() if path.name != "retrieval_questions.json")
        self.assertEqual(names, ["E2E_EVALUATION.md", "e2e_grades.csv", "e2e_grading.md", "e2e_results.jsonl"])
        row = json.loads((self.eval_dir / "e2e_results.jsonl").read_text(encoding="utf-8"))
        self.assertFalse(row["rerank"])

    def test_combined_variant_and_report_option(self):
        with contextlib.redirect_stdout(io.StringIO()):
            e2e_evaluation.main(["--sleep", "0", "--rerank", "--verify"], root=self.root,
                                factory=self.factory(True))
        self.assertTrue((self.eval_dir / "e2e_results_rerank_verify.jsonl").exists())
        (self.eval_dir / "E2E_EVALUATION_rerank_verify.md").unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            e2e_evaluation.main(["--report", "--rerank", "--verify"], root=self.root,
                                factory=Mock(side_effect=AssertionError))
        self.assertTrue((self.eval_dir / "E2E_EVALUATION_rerank_verify.md").exists())

    def test_default_factory_passes_rerank_only_when_asked(self):
        for argv, expected in ((["--rerank"], {"verify": False, "rerank": True}), ([], {"verify": False})):
            with self.subTest(argv=argv), \
                    patch("e2e_evaluation.create_assistant", side_effect=agent.AgentError("stop")) as create, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                e2e_evaluation.main([*argv, "--only", "Q01", "--sleep", "0"], root=self.root)
            self.assertEqual(create.call_args.kwargs, expected)


if __name__ == "__main__":
    unittest.main()
