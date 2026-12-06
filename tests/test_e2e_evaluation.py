"""Évaluation de bout en bout : assistants simulés, dossiers temporaires, sans réseau."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import httpx
from groq import RateLimitError as GroqRateLimitError

from agent import AgentError, DOCUMENT_SEARCH_LIMIT_ERROR, FootballAssistant, NO_DATA, NO_DOCUMENT_DATA
from e2e_evaluation import (GRADE_COLUMNS, build_report, citation_hint, detect_abstention, extract_expected_answer,
                            load_questions, main, read_results, retrieval_scores, select_questions)
from run_logging import RunRecord

FAKE_KEY = "fake-e2e-secret-key-123456"
PROJECT = Path(__file__).resolve().parent.parent
EXPECTED_FIELDS = {"question_id", "question", "answerability", "expected_answer", "agent_answer", "outcome",
                   "error_code", "tool_calls", "search_queries", "received_chunk_ids", "input_tokens",
                   "output_tokens", "latency_ms", "provider", "model", "run_id", "date"}


def question(question_id, relevant=(), answerability="answerable", notes="Réponse : Attendue.", category="cat_a"):
    return {"question_id": question_id, "question": f"Question {question_id} ?", "category": category,
            "annotation": {"answerability": answerability, "relevant_chunk_ids": list(relevant), "notes": notes}}


QUESTIONS = [question("Q01", ["c1", "c2"]), question("Q02", ["c3"], category="cat_b"),
             question("Q03", answerability="unanswerable", notes="Réponse : Rien.", category="sans_reponse")]
CHUNKS = [{"chunk_id": "c1", "title": "Technical Report", "source": "UEFA", "section": "Press", "page_start": 4,
           "page_end": 5, "text": "TEXTE-C1"},
          {"chunk_id": "c2", "title": "Scouting PSG", "source": "Billy’s BBQ / Substack", "section": "Mid",
           "page_start": None, "page_end": None, "text": "TEXTE-C2"},
          {"chunk_id": "c3", "title": "Scouting PSG", "source": "Billy’s BBQ / Substack", "section": "Def",
           "page_start": None, "page_end": None, "text": "TEXTE-C3"}]
RAW = {"questions": [
    {"question_id": "Q01", "question": "Question Q01 ?", "metrics": {"hit_rate_at_5": 1.0, "recall_at_5": 0.5}},
    {"question_id": "Q02", "question": "Question Q02 ?", "metrics": {"hit_rate_at_5": 0.0, "recall_at_5": 0.0}},
    {"question_id": "Q03", "question": "Question Q03 ?", "metrics": {"hit_rate_at_5": None, "recall_at_5": None}}]}


class FakeAssistant:
    """Rejoue un scénario par question et produit un vrai RunRecord."""

    def __init__(self, scenarios):
        self.scenarios = scenarios
        self.last_run = None

    def ask(self, text):
        scenario = self.scenarios[text]
        run = RunRecord(text, "fake", "modele-test", 5)
        self.last_run = run
        started = 0.0
        usage = NS(input_tokens=100, output_tokens=20)
        run.add_llm_call(1, started, NS(usage=usage))
        for query, chunk_ids in scenario.get("searches", []):
            run.add_tool_call(1, "search_documents", {"query": query}, started,
                              {"ok": True, "data": {"passages": [{"chunk_id": chunk_id} for chunk_id in chunk_ids]}})
        for _ in range(scenario.get("refused", 0)):
            run.add_tool_call(1, "search_documents", {"query": "de trop"}, started,
                              {"ok": False, "error": DOCUMENT_SEARCH_LIMIT_ERROR})
        run.stop()
        if "error" in scenario:
            run.error_code = scenario["error"]
            raise AgentError("Échec simulé.", scenario["error"])
        if "crash" in scenario:
            raise scenario["crash"]
        run.answer = scenario["answer"]
        run.set_outcome(scenario.get("outcome", "answer"))
        return run.answer


def scenarios(**changes):
    base = {"Question Q01 ?": {"answer": "Selon l'UEFA, oui.", "searches": [("query one", ["c1", "autre"])]},
            "Question Q02 ?": {"answer": "Selon Billy Carpenter, oui.", "searches": [("query two", ["c3"])]},
            "Question Q03 ?": {"answer": "Les documents ne permettent pas de répondre.", "searches": [("query three", ["autre"])]}}
    base.update(changes)
    return base


class E2ETestCase(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.eval_dir = self.root / "evaluation"
        self.eval_dir.mkdir()
        (self.eval_dir / "retrieval_questions.json").write_text(json.dumps({"questions": QUESTIONS}), encoding="utf-8")
        (self.eval_dir / "evaluation_results.json").write_text(json.dumps(RAW), encoding="utf-8")
        (self.root / "rag_store").mkdir()
        (self.root / "rag_store" / "chunks.json").write_text(json.dumps(CHUNKS), encoding="utf-8")
        self.results = self.eval_dir / "e2e_results.jsonl"
        self.report = self.eval_dir / "E2E_EVALUATION.md"
        self.grading = self.eval_dir / "e2e_grading.md"
        self.grades = self.eval_dir / "e2e_grades.csv"
        self.sleep = Mock()
        self.created = []

    def factory_for(self, scripted):
        def factory():
            self.created.append(FakeAssistant(scripted))
            return self.created[-1]
        return factory

    def run_main(self, *argv, scripted=None):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            main(list(argv), root=self.root, factory=self.factory_for(scripted or scenarios()), sleep=self.sleep)
        return output.getvalue()

    def lines(self):
        return [json.loads(line) for line in self.results.read_text(encoding="utf-8").splitlines()]

    def played(self):
        return [line["question_id"] for line in self.lines()]


class ExpectedAnswerTests(unittest.TestCase):
    def test_text_after_marker(self):
        self.assertEqual(extract_expected_answer("Périmètre : UEFA. Réponse : Il scanne.\nDeux lignes."),
                         "Il scanne.\nDeux lignes.")

    def test_marker_without_space(self):
        self.assertEqual(extract_expected_answer("Réponse:Oui."), "Oui.")

    def test_without_marker_or_empty(self):
        for notes in ("Périmètre seul.", "", None, "Réponse :   "):
            with self.subTest(notes=notes):
                self.assertIsNone(extract_expected_answer(notes))

    def test_real_questions_file(self):
        questions = load_questions(PROJECT / "evaluation" / "retrieval_questions.json")
        self.assertEqual(len(questions), 15)
        self.assertTrue(all(extract_expected_answer(item["annotation"]["notes"]) for item in questions))
        answerable = [item for item in questions if item["annotation"]["answerability"] == "answerable"]
        self.assertEqual(len(answerable), 13)


class AbstentionTests(unittest.TestCase):
    def test_outcome_counts_even_without_pattern(self):
        self.assertTrue(detect_abstention("no_document_data", "Texte quelconque")[0])

    def test_fixed_answers_detected(self):
        self.assertTrue(detect_abstention("answer", NO_DOCUMENT_DATA)[0])
        self.assertTrue(detect_abstention("no_data", NO_DATA)[0])

    def test_positive_wordings(self):
        for answer in ("Les documents ne permettent pas de répondre.",
                       "Les trois documents n’indiquent pas le salaire de Vitinha.",
                       "Les documents ne décrivent pas le menu de João Neves.",
                       "Cette information ne figure pas dans les documents.",
                       "Le salaire n'est pas mentionné.",
                       "Aucune information sur son salaire.",
                       "Je ne peux pas répondre à partir de ces passages.",
                       "LES DOCUMENTS NE PRÉCISENT PAS CE POINT."):
            with self.subTest(answer=answer):
                found, reason = detect_abstention("answer", answer)
                self.assertTrue(found)
                self.assertTrue(reason)

    def test_negative_wordings(self):
        for answer in ("Vitinha compte 563 touches, un total qu'aucun autre joueur n'atteint.",
                       "Selon l'UEFA, son placement ne permet pas à l'adversaire de presser.",
                       "Selon les documents, Vitinha ne donne pas le ballon facilement.",
                       "Il gagne 500 000 € par mois.",
                       "Aucune passe n'a été manquée.",
                       "Limite de 5 étapes atteinte : je ne peux pas fournir de réponse finale fiable.",
                       "", None):
            with self.subTest(answer=answer):
                self.assertFalse(detect_abstention("answer", answer)[0])


class RetrievalScoreTests(unittest.TestCase):
    def test_hit_and_recall(self):
        self.assertEqual(retrieval_scores(["a", "x", "b"], ["a", "b", "c", "d"]), (1.0, 0.5))

    def test_no_relevant_received(self):
        self.assertEqual(retrieval_scores(["x"], ["a"]), (0.0, 0.0))

    def test_nothing_received(self):
        self.assertEqual(retrieval_scores([], ["a"]), (0.0, 0.0))

    def test_no_annotation_gives_none(self):
        self.assertEqual(retrieval_scores(["x"], []), (None, None))


class CitationHintTests(unittest.TestCase):
    INDEX = {chunk["chunk_id"]: chunk for chunk in CHUNKS}

    def test_all_named(self):
        self.assertEqual(citation_hint("Selon l'UEFA et Billy Carpenter.", ["c1", "c2"], self.INDEX)["status"], "oui")

    def test_partial(self):
        hint = citation_hint("Selon l'UEFA.", ["c1", "c2"], self.INDEX)
        self.assertEqual((hint["status"], hint["named"]), ("partiel", ["UEFA"]))

    def test_none_named(self):
        self.assertEqual(citation_hint("Il scanne.", ["c1"], self.INDEX)["status"], "non")

    def test_title_alone_is_not_a_name(self):
        self.assertEqual(citation_hint("Selon Scouting PSG.", ["c2"], self.INDEX)["status"], "non")

    def test_unknown_chunk_gives_none(self):
        self.assertIsNone(citation_hint("Texte", ["inconnu"], self.INDEX)["status"])


class RunTests(E2ETestCase):
    def test_three_questions_give_complete_lines(self):
        self.run_main()
        lines = self.lines()
        self.assertEqual([line["question_id"] for line in lines], ["Q01", "Q02", "Q03"])
        for line in lines:
            self.assertLessEqual(EXPECTED_FIELDS, set(line))
        first = lines[0]
        self.assertEqual(first["question"], "Question Q01 ?")
        self.assertEqual(first["answerability"], "answerable")
        self.assertEqual(first["expected_answer"], "Attendue.")
        self.assertEqual(first["agent_answer"], "Selon l'UEFA, oui.")
        self.assertEqual(first["search_queries"], ["query one"])
        self.assertEqual(first["received_chunk_ids"], ["c1", "autre"])
        self.assertEqual((first["input_tokens"], first["output_tokens"]), (100, 20))
        self.assertEqual((first["provider"], first["model"]), ("fake", "modele-test"))
        self.assertEqual(first["tool_calls"][0]["arguments"], {"query": "query one"})

    def test_new_assistant_for_each_question(self):
        self.run_main()
        self.assertEqual(len({id(assistant) for assistant in self.created}), 3)

    def test_sleep_between_questions_only(self):
        self.run_main("--sleep", "7")
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [7, 7])

    def test_default_sleep_is_twenty(self):
        self.run_main()
        self.sleep.assert_called_with(20)

    def test_only_limits_questions(self):
        self.run_main("--only", "q01, Q03")
        self.assertEqual(self.played(), ["Q01", "Q03"])

    def test_unknown_only_stops_before_any_call(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            self.run_main("--only", "Q99")
        self.assertEqual(caught.exception.code, 1)
        self.assertEqual(self.created, [])

    def test_quota_error_does_not_stop_next_questions(self):
        self.run_main(scripted=scenarios(**{"Question Q02 ?": {"error": "groq_rate_limit"}}))
        lines = self.lines()
        self.assertEqual([line["question_id"] for line in lines], ["Q01", "Q02", "Q03"])
        self.assertEqual((lines[1]["outcome"], lines[1]["error_code"]), ("error", "groq_rate_limit"))
        self.assertIsNone(lines[1]["agent_answer"])
        self.assertEqual(lines[2]["outcome"], "answer")

    def test_unexpected_exception_recorded_without_message(self):
        self.run_main(scripted=scenarios(**{"Question Q02 ?": {"crash": ValueError("secret-never-display")}}))
        line = self.lines()[1]
        self.assertEqual((line["outcome"], line["error_code"], line["exception_type"]),
                         ("error", "unexpected", "ValueError"))
        self.assertNotIn("secret-never-display", self.results.read_text(encoding="utf-8"))
        self.assertEqual(self.played()[-1], "Q03")

    def test_missing_configuration_stops_without_line(self):
        def failing():
            raise AgentError("Configurez GROQ_API_KEY dans .env pour le mode Groq.")
        with contextlib.redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit) as caught:
            main([], root=self.root, factory=failing, sleep=self.sleep)
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("Configurez GROQ_API_KEY", errors.getvalue())
        self.assertFalse(self.results.exists())

    def test_real_assistant_with_groq_rate_limit(self):
        """Contrat réel de last_run : l'agent est le vrai, seuls le LLM et la recherche sont simulés."""
        request = httpx.Request("POST", "https://api.groq.test")
        rate_limit = GroqRateLimitError("secret-never-display", response=httpx.Response(429, request=request), body=None)
        call = NS(type="function_call", name="search_documents", arguments='{"query":"Vitinha pressing"}', call_id="d1")
        passages = {"passages": [{"chunk_id": "c1", "text": "t"}]}

        def factory():
            client = Mock()
            client.responses.create.side_effect = [
                NS(output=[call], output_text="", status="completed", usage=NS(input_tokens=10, output_tokens=2)),
                rate_limit]
            assistant = FootballAssistant(client, model="m", provider="groq")
            assistant.allowed_tools["search_documents"] = Mock(return_value=passages)
            return assistant

        with contextlib.redirect_stdout(io.StringIO()):
            main(["--only", "Q01"], root=self.root, factory=factory, sleep=self.sleep)
        line = self.lines()[0]
        self.assertEqual((line["outcome"], line["error_code"]), ("error", "groq_rate_limit"))
        self.assertEqual(line["search_queries"], ["Vitinha pressing"])
        self.assertEqual(line["received_chunk_ids"], ["c1"])
        self.assertEqual((line["input_tokens"], line["output_tokens"]), (10, 2))
        self.assertNotIn("secret-never-display", self.results.read_text(encoding="utf-8"))

    def test_refused_search_counted_apart(self):
        self.run_main(scripted=scenarios(**{"Question Q01 ?": {"answer": "Oui", "searches": [("q1", ["c1"]), ("q2", ["c2"])], "refused": 1}}))
        line = self.lines()[0]
        self.assertEqual(line["search_queries"], ["q1", "q2"])
        self.assertEqual(line["refused_searches"], 1)

    def test_llm_judge_is_disabled(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            self.run_main("--llm-judge")
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.created, [])


class ResumeTests(E2ETestCase):
    def first_run(self):
        """Q01 réussie, Q02 en erreur, Q03 jamais jouée."""
        self.run_main("--only", "Q01,Q02", scripted=scenarios(**{"Question Q02 ?": {"error": "groq_rate_limit"}}))

    def test_resume_skips_successes_only(self):
        self.first_run()
        self.run_main("--resume")
        self.assertEqual(self.played(), ["Q01", "Q02", "Q02", "Q03"])

    def test_retry_errors_replays_errors_only(self):
        self.first_run()
        self.run_main("--retry-errors")
        self.assertEqual(self.played(), ["Q01", "Q02", "Q02"])
        self.assertEqual(read_results(self.results)[0]["Q02"]["outcome"], "answer")

    def test_error_then_success_is_not_retried(self):
        self.first_run()
        self.run_main("--retry-errors")
        self.run_main("--retry-errors")
        self.assertEqual(self.played(), ["Q01", "Q02", "Q02"])

    def test_resume_respects_only(self):
        self.first_run()
        self.run_main("--resume", "--only", "Q03")
        self.assertEqual(self.played(), ["Q01", "Q02", "Q03"])

    def test_turn_limit_is_a_result_and_quota_an_error(self):
        rows = {"Q01": {"outcome": "turn_limit", "error_code": None},
                "Q02": {"outcome": "no_data", "error_code": "quota"}}
        selected = select_questions(QUESTIONS[:2], rows, resume=True)
        self.assertEqual([item["question_id"] for item in selected], ["Q02"])

    def test_resume_and_retry_are_exclusive(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_main("--resume", "--retry-errors")

    def test_unreadable_line_skipped(self):
        self.first_run()
        with self.results.open("a", encoding="utf-8") as results:
            results.write('{"question_id": "Q03", coupée\n')
        rows, skipped = read_results(self.results)
        self.assertEqual((set(rows), skipped), ({"Q01", "Q02"}, 1))


class ReportTests(E2ETestCase):
    def report_text(self, *argv):
        self.run_main("--report", *argv)
        return self.report.read_text(encoding="utf-8")

    def test_report_without_results_stops(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            self.run_main("--report")
        self.assertEqual(caught.exception.code, 1)

    def test_report_does_not_call_the_agent(self):
        self.run_main()
        self.created.clear()
        before = self.results.read_bytes()
        self.report.unlink()
        self.run_main("--report")
        self.assertEqual(self.created, [])
        self.assertEqual(self.results.read_bytes(), before)
        self.assertTrue(self.report.exists())

    def test_abstention_measures(self):
        self.run_main(scripted=scenarios(**{"Question Q01 ?": {"answer": "Aucune information.", "searches": []}}))
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("| Q03 | answer | oui |", text)
        self.assertIn("Abstentions à tort : 1 / 2 (50 %).", text)

    def test_abstention_missing_on_unanswerable_flagged(self):
        self.run_main(scripted=scenarios(**{"Question Q03 ?": {"answer": "Il gagne 500 000 €."}}))
        self.assertIn("| Q03 | answer | **non** |", self.report.read_text(encoding="utf-8"))

    def test_retrieval_table_and_weak_questions(self):
        self.run_main()
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("| Q01 | 1.00 | 0.50 | 1.00 | 0.50 | 1 |", text)
        self.assertIn("| Q02 ⚠ | 1.00 | 1.00 | 0.00 | 0.00 | 1 |", text)
        self.assertIn("Q02 : l'agent a trouvé un bon passage (rappel 1.00). Requêtes : query two.", text)

    def test_errors_excluded_from_measures(self):
        self.run_main(scripted=scenarios(**{"Question Q02 ?": {"error": "groq_rate_limit"}}))
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("En erreur, exclues des mesures :** Q02 (groq_rate_limit)", text)
        self.assertIn("Abstentions à tort : 0 / 1", text)
        self.assertIn("Q02 : non mesurée.", text)

    def test_cost_average_and_maximum(self):
        self.run_main()
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("| **Moyenne** | 1.0 | 0.0 | 1.0 | 100.0 | 20.0 |", text)
        self.assertIn("| **Maximum** | 1.0 | 0.0 | 1.0 | 100.0 | 20.0 |", text)

    def test_citation_section(self):
        self.run_main()
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("heuristique", text)
        self.assertIn("| Q01 | Billy Carpenter, UEFA | UEFA | partiel |", text)
        self.assertIn("| Q02 | Billy Carpenter | Billy Carpenter | oui |", text)

    def test_mixed_models_flagged(self):
        rows = {"Q01": {"provider": "a", "model": "m", "outcome": "answer", "error_code": None, "agent_answer": "x",
                        "received_chunk_ids": [], "search_queries": [], "refused_searches": 0, "turns_used": 1,
                        "input_tokens": None, "output_tokens": None, "latency_ms": None},
                "Q02": {"provider": "b", "model": "n", "outcome": "answer", "error_code": None, "agent_answer": "x",
                        "received_chunk_ids": [], "search_queries": [], "refused_searches": 0, "turns_used": 1,
                        "input_tokens": None, "output_tokens": None, "latency_ms": None}}
        self.assertIn("plusieurs modèles sont mélangés", build_report(QUESTIONS, rows, 0, {}, {}, {}))


class GradingTests(E2ETestCase):
    def test_grading_file_content(self):
        self.run_main()
        text = self.grading.read_text(encoding="utf-8")
        self.assertIn("Réponse complète et juste", text)
        self.assertIn("Pour Q14 et Q15, `exactitude` vaut 2 si l'abstention est claire", text)
        self.assertIn("**Question :** Question Q01 ?", text)
        self.assertIn("**Réponse attendue :** Attendue.", text)
        self.assertIn("> Selon l'UEFA, oui.", text)
        self.assertIn("- Technical Report, Press, p. 4-5 (`c1`)", text)
        self.assertIn("TEXTE-C1", text)
        self.assertIn("`autre` (métadonnées indisponibles)", text)

    def test_unplayed_question_listed(self):
        self.run_main("--only", "Q01")
        self.assertIn("(question non jouée)", self.grading.read_text(encoding="utf-8"))

    def test_grades_template_columns_and_all_questions(self):
        self.run_main("--only", "Q01")
        rows = self.grades.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(rows[0].split(","), GRADE_COLUMNS)
        self.assertEqual([row.split(",")[0] for row in rows[1:]], ["Q01", "Q02", "Q03"])

    def test_existing_grades_never_overwritten(self):
        self.run_main()
        filled = "question_id,exactitude,fidelite,source_correcte,commentaire\nQ01,2,1,oui,À garder\n"
        self.grades.write_text(filled, encoding="utf-8")
        self.run_main("--report")
        self.run_main("--retry-errors")
        self.run_main("--only", "Q02")
        self.assertEqual(self.grades.read_text(encoding="utf-8"), filled)

    def test_report_with_partial_grades(self):
        self.run_main()
        self.grades.write_text("question_id,exactitude,fidelite,source_correcte,commentaire\n"
                               "Q01,2,1,oui,bien\nQ02,1,,,\nQ03,,,,\n", encoding="utf-8")
        self.run_main("--report")
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("| Global | 2 | 1.50 | 1.00 | 100 % |", text)
        self.assertIn("| cat_a | 1 | 2.00 | 1.00 | 100 % |", text)
        self.assertIn("| cat_b | 1 | 1.00 | N/A | N/A |", text)
        self.assertIn("Non notées : Q03.", text)
        self.assertIn("Notes incomplètes : Q02.", text)

    def test_unanswerable_needs_no_source(self):
        self.run_main()
        self.grades.write_text("question_id,exactitude,fidelite,source_correcte,commentaire\nQ03,2,2,,\n", encoding="utf-8")
        self.run_main("--report")
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("Non notées : Q01, Q02.", text)
        self.assertIn("Notes incomplètes : aucune.", text)

    def test_invalid_values_ignored_and_flagged(self):
        self.run_main()
        self.grades.write_text("question_id,exactitude,fidelite,source_correcte,commentaire\nQ01,3,1,peut-être,\n", encoding="utf-8")
        self.run_main("--report")
        text = self.report.read_text(encoding="utf-8")
        self.assertIn("Valeurs invalides, ignorées : Q01.", text)
        self.assertIn("| Global | 1 | N/A | 1.00 | N/A |", text)

    def test_french_excel_file_accepted(self):
        self.run_main()
        content = "question_id;exactitude;fidelite;source_correcte;commentaire\r\nQ01;2;2;Oui;très bien\r\n"
        self.grades.write_bytes(content.encode("cp1252"))
        self.run_main("--report")
        self.assertIn("| Global | 1 | 2.00 | 2.00 | 100 % |", self.report.read_text(encoding="utf-8"))


class SecretTests(E2ETestCase):
    @patch.dict("os.environ", {"GROQ_API_KEY": FAKE_KEY})
    def test_no_api_key_in_any_produced_file(self):
        self.run_main(scripted=scenarios(**{"Question Q01 ?": {"answer": f"La clé est {FAKE_KEY}.",
                                                               "searches": [(f"query {FAKE_KEY}", ["c1"])]}}))
        for path in (self.results, self.report, self.grading, self.grades):
            with self.subTest(path=path.name):
                self.assertNotIn(FAKE_KEY, path.read_text(encoding="utf-8"))
        self.assertIn("[masqué]", self.results.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
