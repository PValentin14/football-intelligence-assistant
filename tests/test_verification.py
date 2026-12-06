"""Relecture de la réponse finale : LLM, outils et SDK simulés, sans réseau."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import httpx
from groq import APIStatusError as GroqAPIStatusError
from groq import RateLimitError as GroqRateLimitError

import agent
import e2e_evaluation
from agent import (FootballAssistant, MAX_TURNS, NO_DOCUMENT_DATA, USE_VERIFICATION, VERIFICATION_INSTRUCTIONS,
                   parse_verification)
from groq_backend import GroqBackend

PASSAGES = {"passages": [{"chunk_id": "c1", "document": "Scouting PSG", "source": "Billy", "section": "Kvara",
                          "pages": None, "text": "Deny the cutback onto his right foot."}]}
STANDINGS = {"competition": "PL", "standings": [{"group": None, "teams": [
    {"name": "FC Fictif", "position": 1, "points": 12}]}]}
DRAFT = "Selon Billy Carpenter, il faut fermer son crochet. Il faut aussi le provoquer verbalement."
VERIFIED = "Selon Billy Carpenter, il faut fermer son crochet."
LOG_FIELDS = {"run_id", "timestamp", "provider", "model", "question", "turns_used", "max_turns",
              "llm_calls", "tool_calls", "totals", "outcome", "error_code", "answer"}


def search_call(call_id="d1", query="Kvaratskhelia defending"):
    return NS(type="function_call", name="search_documents", arguments=json.dumps({"query": query}), call_id=call_id)


def llm(*items, text="", status="completed", usage=None):
    return NS(output=list(items), output_text=text, status=status,
              usage=usage or NS(input_tokens=100, output_tokens=10))


def verdict(answer=VERIFIED, removed=("Il faut aussi le provoquer verbalement.",), usage=None):
    return llm(text=json.dumps({"answer": answer, "removed": list(removed)}, ensure_ascii=False),
               usage=usage or NS(input_tokens=900, output_tokens=60))


def rate_limit():
    request = httpx.Request("POST", "https://api.groq.test")
    return GroqRateLimitError("secret-never-display", response=httpx.Response(429, request=request), body=None)


class VerificationTestCase(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "agent_runs.jsonl"
        self.client = Mock()
        self.documents = Mock(return_value=PASSAGES)

    def assistant(self, verify):
        assistant = FootballAssistant(self.client, model="m", provider="groq", log_path=self.log, verify=verify,
                                      standings_tool=Mock(return_value=STANDINGS))
        assistant.allowed_tools["search_documents"] = self.documents
        return assistant

    def script(self, *responses):
        self.client.responses.create.side_effect = list(responses)

    def calls(self):
        return [call.kwargs for call in self.client.responses.create.call_args_list]

    def last_log(self):
        return json.loads(self.log.read_text(encoding="utf-8").splitlines()[-1])

    def verifier_payload(self):
        return json.loads(self.calls()[-1]["input"][0]["content"])


class DisabledTests(VerificationTestCase):
    def test_disabled_by_default(self):
        self.assertFalse(USE_VERIFICATION)
        self.assertFalse(FootballAssistant(Mock()).verify)

    def test_without_verify_strictly_identical(self):
        self.script(llm(search_call()), llm(text=DRAFT))
        assistant = self.assistant(verify=False)
        self.assertEqual(assistant.ask("Comment défendre contre Kvaratskhelia ?"), DRAFT)
        self.assertEqual(self.client.responses.create.call_count, 2)
        self.assertTrue(all(call["instructions"] == agent.INSTRUCTIONS for call in self.calls()))
        self.assertEqual(assistant.history[-1], {"role": "assistant", "content": DRAFT})
        run = self.last_log()
        self.assertEqual(set(run), LOG_FIELDS)
        self.assertTrue(all(set(call) == {"turn", "latency_ms", "input_tokens", "output_tokens"} for call in run["llm_calls"]))
        self.assertIsNone(assistant.last_run.verification)

    def test_cli_flag_enables_verification(self):
        with patch("agent.create_assistant") as create, patch("builtins.input", side_effect=EOFError), \
             patch("sys.argv", ["agent.py", "--verify", "--no-log"]), contextlib.redirect_stdout(io.StringIO()):
            agent.main()
        self.assertIs(create.call_args.kwargs["verify"], True)

    def test_cli_without_flag_uses_constant(self):
        with patch("agent.create_assistant") as create, patch("builtins.input", side_effect=EOFError), \
             patch("sys.argv", ["agent.py", "--no-log"]), contextlib.redirect_stdout(io.StringIO()):
            agent.main()
        self.assertNotIn("verify", create.call_args.kwargs)

    def test_create_assistant_passes_flag(self):
        with patch("agent.load_dotenv"), patch.dict("os.environ", {"GROQ_API_KEY": "fake-test-key"}), \
             patch("agent.GroqBackend"):
            self.assertTrue(agent.create_assistant("groq", verify=True).verify)
            self.assertFalse(agent.create_assistant("groq").verify)

    def test_demo_never_verifies(self):
        with patch("agent.USE_VERIFICATION", True):
            self.assertIn("DÉMONSTRATION FICTIVE", agent.demo())


class EnabledTests(VerificationTestCase):
    def test_one_extra_call_without_tools(self):
        self.script(llm(search_call()), llm(text=DRAFT), verdict())
        self.assistant(verify=True).ask("Comment défendre contre Kvaratskhelia ?")
        calls = self.calls()
        self.assertEqual(len(calls), 3)
        verification = calls[-1]
        self.assertEqual((verification["tools"], verification["tool_choice"]), ([], "none"))
        self.assertEqual(verification["instructions"], VERIFICATION_INSTRUCTIONS)
        self.assertEqual(len(verification["input"]), 1)

    def test_payload_has_question_draft_and_tool_results(self):
        self.script(llm(search_call()), llm(text=DRAFT), verdict())
        self.assistant(verify=True).ask("Comment défendre contre Kvaratskhelia ?")
        payload = self.verifier_payload()
        self.assertEqual(payload["question"], "Comment défendre contre Kvaratskhelia ?")
        self.assertEqual(payload["reponse_provisoire"], DRAFT)
        self.assertEqual(payload["resultats_outils"], [{"outil": "search_documents", "ok": True, "data": PASSAGES}])

    def test_api_data_and_failures_sent_too(self):
        standings = NS(type="function_call", name="get_league_standings", arguments='{"competition_code":"PL"}', call_id="s1")
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call(), standings), llm(text="FC Fictif est 1er ; documents indisponibles."), verdict())
        self.assistant(verify=True).ask("Classement et analyse ?")
        results = self.verifier_payload()["resultats_outils"]
        self.assertEqual([(item["outil"], item["ok"]) for item in results],
                         [("search_documents", False), ("get_league_standings", True)])
        self.assertEqual(results[1]["data"], STANDINGS)

    def test_only_results_of_current_question(self):
        other = {"passages": [{"chunk_id": "c9", "text": "PASSAGE-QUESTION-1"}]}
        self.documents.side_effect = [other, PASSAGES]
        self.script(llm(search_call("d1")), llm(text="R1"), verdict(answer="R1", removed=()),
                    llm(search_call("d2")), llm(text=DRAFT), verdict())
        assistant = self.assistant(verify=True)
        assistant.ask("Question 1 ?")
        assistant.ask("Question 2 ?")
        payload = self.verifier_payload()
        self.assertNotIn("PASSAGE-QUESTION-1", json.dumps(payload))
        self.assertEqual(payload["resultats_outils"][0]["data"], PASSAGES)

    def test_unsupported_claim_removed(self):
        self.script(llm(search_call()), llm(text=DRAFT), verdict())
        assistant = self.assistant(verify=True)
        self.assertEqual(assistant.ask("Comment défendre contre Kvaratskhelia ?"), VERIFIED)
        self.assertEqual(assistant.history[-1], {"role": "assistant", "content": VERIFIED})
        verification = assistant.last_run.verification
        self.assertEqual((verification["status"], verification["draft_answer"]), ("modified", DRAFT))
        self.assertEqual(verification["removed"], ["Il faut aussi le provoquer verbalement."])

    def test_unchanged_answer(self):
        self.script(llm(search_call()), llm(text=VERIFIED), verdict(removed=()))
        assistant = self.assistant(verify=True)
        self.assertEqual(assistant.ask("Question ?"), VERIFIED)
        self.assertEqual(assistant.last_run.verification["status"], "unchanged")

    def test_verification_outside_max_turns(self):
        self.script(*(llm(search_call(f"d{i}", f"query {i}")) for i in range(MAX_TURNS - 1)),
                    llm(text=DRAFT), verdict())
        assistant = self.assistant(verify=True)
        self.assertEqual(assistant.ask("Question ?"), VERIFIED)
        self.assertEqual(self.client.responses.create.call_count, MAX_TURNS + 1)
        self.assertEqual(self.last_log()["turns_used"], MAX_TURNS)


class FailureTests(VerificationTestCase):
    def assert_draft_kept(self, status, error):
        assistant = self.assistant(verify=True)
        self.assertEqual(assistant.ask("Question ?"), DRAFT)
        self.assertEqual(assistant.history[-1]["content"], DRAFT)
        run = self.last_log()
        self.assertEqual(run["outcome"], "answer")
        self.assertEqual((run["verification"]["status"], run["verification"]["error"]), (status, error))
        self.assertEqual(run["llm_calls"][-1]["role"], "verification")
        return run

    def test_invalid_json(self):
        self.script(llm(search_call()), llm(text=DRAFT), llm(text="Voici ma relecture : tout va bien."))
        self.assert_draft_kept("invalid_json", "invalid_json")

    def test_json_without_answer(self):
        self.script(llm(search_call()), llm(text=DRAFT), llm(text='{"removed": []}'))
        self.assert_draft_kept("invalid_json", "invalid_json")

    def test_incomplete_verification(self):
        self.script(llm(search_call()), llm(text=DRAFT), llm(text='{"answer": "Coupé', status="incomplete"))
        self.assert_draft_kept("invalid_json", "invalid_json")

    def test_quota_error(self):
        self.script(llm(search_call()), llm(text=DRAFT), rate_limit())
        run = self.assert_draft_kept("failed", "groq_rate_limit")
        self.assertIsNone(run["llm_calls"][-1]["input_tokens"])
        self.assertNotIn("secret-never-display", self.log.read_text(encoding="utf-8"))

    def test_groq_tool_use_failed(self):
        request = httpx.Request("POST", "https://api.groq.test")
        error = GroqAPIStatusError("secret-never-display", response=httpx.Response(400, request=request),
                                   body={"error": {"code": "tool_use_failed", "failed_generation": "x"}})
        self.script(llm(search_call()), llm(text=DRAFT), error)
        self.assert_draft_kept("failed", "tool_use_failed")

    def test_unexpected_exception(self):
        self.script(llm(search_call()), llm(text=DRAFT), RuntimeError("secret-never-display"))
        self.assert_draft_kept("failed", "RuntimeError")
        self.assertNotIn("secret-never-display", self.log.read_text(encoding="utf-8"))


class SkippedTests(VerificationTestCase):
    def test_no_tool_succeeded(self):
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call()), llm(text="Réponse inventée"))
        assistant = self.assistant(verify=True)
        self.assertEqual(assistant.ask("Question ?"), NO_DOCUMENT_DATA)
        self.assertEqual(self.client.responses.create.call_count, 2)
        self.assertNotIn("verification", self.last_log())

    def test_no_tool_called(self):
        self.script(llm(text="Bonjour."))
        self.assistant(verify=True).ask("Bonjour ?")
        self.assertEqual(self.client.responses.create.call_count, 1)

    def test_empty_answer_not_verified(self):
        self.script(llm(search_call()), llm(text=""))
        self.assistant(verify=True).ask("Question ?")
        self.assertEqual(self.client.responses.create.call_count, 2)

    def test_step_limit_not_verified(self):
        self.script(*(llm(search_call(f"d{i}", f"query {i}")) for i in range(MAX_TURNS)))
        self.assertIn("Limite", self.assistant(verify=True).ask("Question ?"))
        self.assertEqual(self.client.responses.create.call_count, MAX_TURNS)


class LogTests(VerificationTestCase):
    def test_verification_call_logged_with_tokens_and_removed(self):
        self.script(llm(search_call()), llm(text=DRAFT), verdict())
        self.assistant(verify=True).ask("Question ?")
        run = self.last_log()
        call = run["llm_calls"][-1]
        self.assertEqual((call["role"], call["turn"], call["input_tokens"], call["output_tokens"]),
                         ("verification", None, 900, 60))
        self.assertGreaterEqual(call["latency_ms"], 0)
        self.assertEqual(run["verification"]["removed"], ["Il faut aussi le provoquer verbalement."])
        self.assertEqual(run["turns_used"], 2)
        self.assertEqual((run["totals"]["input_tokens"], run["totals"]["output_tokens"]), (1100, 80))
        self.assertNotIn("role", run["llm_calls"][0])

    def test_debug_summary_mentions_verification(self):
        self.script(llm(search_call()), llm(text=DRAFT), verdict())
        assistant = self.assistant(verify=True)
        assistant.debug = True
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            assistant.ask("Question ?")
        self.assertIn("Relecture : modified", errors.getvalue())
        self.assertIn("2 tours, 1 outil, relecture modified", errors.getvalue())


class ParseTests(unittest.TestCase):
    def test_valid_and_fenced(self):
        self.assertEqual(parse_verification('{"answer": " Oui. ", "removed": ["x"]}'), {"answer": "Oui.", "removed": ["x"]})
        self.assertEqual(parse_verification('```json\n{"answer": "Oui"}\n```'), {"answer": "Oui", "removed": []})

    def test_invalid(self):
        for text in ("", None, "pas du JSON", "[]", '{"answer": ""}', '{"answer": 3}', '{"answer": "a", "removed": "x"}',
                     '{"answer": "a", "removed": [1]}'):
            with self.subTest(text=text):
                self.assertIsNone(parse_verification(text))

    def test_removed_list_kept_short(self):
        parsed = parse_verification(json.dumps({"answer": "a", "removed": [str(i) for i in range(30)]}))
        self.assertEqual(len(parsed["removed"]), agent.VERIFICATION_MAX_REMOVED)


class GroqAdapterTests(unittest.TestCase):
    def test_no_tools_means_no_tool_choice(self):
        sdk = Mock()
        sdk.chat.completions.create.return_value = NS(choices=[NS(finish_reason="stop",
                                                                  message=NS(content="{}", tool_calls=None))])
        GroqBackend("unused", client=sdk).create(model="m", instructions="i", input=[{"role": "user", "content": "q"}],
                                                 tools=[], tool_choice="none")
        sent = sdk.chat.completions.create.call_args.kwargs
        self.assertNotIn("tools", sent)
        self.assertNotIn("tool_choice", sent)

    def test_tools_still_sent_for_agent_turns(self):
        sdk = Mock()
        sdk.chat.completions.create.return_value = NS(choices=[NS(finish_reason="stop",
                                                                  message=NS(content="ok", tool_calls=None))])
        GroqBackend("unused", client=sdk).create(model="m", instructions="i", input=[], tools=agent.TOOLS, tool_choice="auto")
        sent = sdk.chat.completions.create.call_args.kwargs
        self.assertEqual((len(sent["tools"]), sent["tool_choice"]), (len(agent.TOOLS), "auto"))


class EvaluationTests(unittest.TestCase):
    QUESTIONS = [{"question_id": f"Q0{i}", "question": f"Question {i} ?", "category": "cat",
                  "annotation": {"answerability": "answerable", "relevant_chunk_ids": ["c1"], "notes": "Réponse : x"}}
                 for i in (1, 2, 3)]

    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.eval_dir = self.root / "evaluation"
        self.eval_dir.mkdir()
        (self.eval_dir / "retrieval_questions.json").write_text(json.dumps({"questions": self.QUESTIONS}), encoding="utf-8")

    def factory(self, verify, verdicts):
        """Vrai FootballAssistant ; Q01 modifiée, Q02 inchangée, Q03 en échec de relecture."""
        def make():
            client = Mock()
            reply = verdicts.pop(0)
            client.responses.create.side_effect = [llm(search_call()), llm(text=DRAFT), *([reply] if verify else [])]
            assistant = FootballAssistant(client, model="m", provider="groq", verify=verify)
            assistant.allowed_tools["search_documents"] = Mock(return_value=PASSAGES)
            return assistant
        return make

    def run_main(self, *argv, verify=False):
        verdicts = [verdict(), verdict(answer=DRAFT, removed=()), llm(text="pas du JSON")]
        with contextlib.redirect_stdout(io.StringIO()):
            e2e_evaluation.main(["--sleep", "0", *argv], root=self.root, factory=self.factory(verify, verdicts))

    def test_variant_files_kept_apart(self):
        self.run_main()
        self.run_main("--verify", verify=True)
        for name in ("e2e_results.jsonl", "e2e_results_verify.jsonl", "E2E_EVALUATION.md", "E2E_EVALUATION_verify.md",
                     "e2e_grading.md", "e2e_grading_verify.md", "e2e_grades.csv", "e2e_grades_verify.csv"):
            self.assertTrue((self.eval_dir / name).exists(), name)
        baseline = [json.loads(line) for line in (self.eval_dir / "e2e_results.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(all(row["agent_answer"] == DRAFT and row["verification"] is None for row in baseline))

    def test_verify_report_counts_and_cost(self):
        self.run_main("--verify", verify=True)
        text = (self.eval_dir / "E2E_EVALUATION_verify.md").read_text(encoding="utf-8")
        self.assertIn("Modèles : groq / m + relecture.", text)
        self.assertIn("Relecture lancée : 3 / 3 questions sans erreur", text)
        self.assertIn("- Réponses modifiées : 1", text)
        self.assertIn("- Inchangées : 1", text)
        self.assertIn("- Échecs, réponse provisoire gardée : 1 : Q03 (invalid_json)", text)
        # Relectures : 960 + 960 + 110 (JSON invalide, tokens payés quand même) ; total 1 180 + 1 180 + 330.
        self.assertIn("| Tokens (entrée + sortie) | 677 | 960 |", text)
        self.assertIn("Part des tokens consommés par la relecture : 75 %.", text)
        self.assertIn("Q01 (1 élément(s) retiré(s) ou corrigé(s))", text)

    def test_baseline_report_says_disabled(self):
        self.run_main()
        text = (self.eval_dir / "E2E_EVALUATION.md").read_text(encoding="utf-8")
        self.assertIn("Relecture désactivée pour cette variante", text)

    def test_grading_shows_draft_and_removed(self):
        self.run_main("--verify", verify=True)
        text = (self.eval_dir / "e2e_grading_verify.md").read_text(encoding="utf-8")
        self.assertIn("**Relecture :** modified.", text)
        self.assertIn(f"> {DRAFT}", text)
        self.assertIn("- Il faut aussi le provoquer verbalement.", text)
        self.assertIn("**Relecture :** invalid_json (invalid_json).", text)

    def test_report_option_reads_verify_variant(self):
        self.run_main("--verify", verify=True)
        (self.eval_dir / "E2E_EVALUATION_verify.md").unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            e2e_evaluation.main(["--report", "--verify"], root=self.root, factory=Mock(side_effect=AssertionError))
        self.assertTrue((self.eval_dir / "E2E_EVALUATION_verify.md").exists())
        self.assertFalse((self.eval_dir / "E2E_EVALUATION.md").exists())

    def test_default_factory_passes_verify(self):
        with patch("e2e_evaluation.create_assistant", side_effect=agent.AgentError("stop")) as create, \
             contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            e2e_evaluation.main(["--verify", "--only", "Q01"], root=self.root)
        self.assertEqual(create.call_args.kwargs, {"verify": True})


if __name__ == "__main__":
    unittest.main()
