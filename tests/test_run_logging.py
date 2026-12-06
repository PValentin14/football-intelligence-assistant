"""Journalisation : LLM et outils simulés, fichiers temporaires, sans réseau."""

import io
import json
import sys
import tempfile
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import httpx
from groq import Groq
from openai import AuthenticationError, OpenAI

import agent
from agent import AgentError, FootballAssistant, NO_DATA, NO_DOCUMENT_DATA
from football_api import FootballAPIError, FootballQuotaError
from groq_backend import GroqBackend
from run_logging import LOG_PATH, RunRecord, usage_tokens
from summarize_logs import format_summary, main as summarize_main, read_runs, summarize

STANDINGS = {"competition": "PL", "standings": [{"group": None, "teams": [
    {"name": "FC Fictif", "position": 1, "points": 12}]}]}
PASSAGE_TEXT = "TEXTE-DU-PASSAGE-A-NE-PAS-JOURNALISER"
PASSAGES = {"passages": [{"chunk_id": "chunk_a", "document": "Doc", "source": "UEFA", "section": "S",
                          "pages": None, "text": PASSAGE_TEXT},
                         {"chunk_id": "chunk_b", "document": "Doc", "source": "UEFA", "section": "S",
                          "pages": "p. 2", "text": PASSAGE_TEXT}]}
EXPECTED_FIELDS = {"run_id", "timestamp", "provider", "model", "question", "turns_used", "max_turns",
                   "llm_calls", "tool_calls", "totals", "outcome", "error_code", "answer"}


def tool_call(name, arguments, call_id="call_1"):
    return NS(type="function_call", name=name, arguments=json.dumps(arguments), call_id=call_id)


def standings_call(call_id="call_1"):
    return tool_call("get_league_standings", {"competition_code": "PL"}, call_id)


def search_call(call_id="doc_1"):
    return tool_call("search_documents", {"query": "Vitinha pressing"}, call_id)


def llm(*calls, text="Réponse simulée", usage=None, status="completed"):
    return NS(output=list(calls), output_text=text, status=status, usage=usage)


class LoggingTestCase(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.log = self.folder / "logs" / "agent_runs.jsonl"
        self.client = Mock()
        self.assistant = self.make_assistant(self.client)

    def make_assistant(self, client):
        assistant = FootballAssistant(client, model="modele-test", provider="test",
                                      standings_tool=Mock(return_value=STANDINGS), log_path=self.log)
        self.documents = Mock(return_value=PASSAGES)
        self.resolve = Mock(return_value={"status": "resolved", "team_id": 101, "name": "FC Fictif"})
        self.matches = Mock(return_value={"team_id": 101, "matches": [{"date": "fictive"}]})
        assistant.allowed_tools.update(search_documents=self.documents, resolve_team_id=self.resolve,
                                       get_team_matches=self.matches)
        return assistant

    def script(self, *responses):
        self.client.responses.create.side_effect = list(responses)

    def lines(self):
        return self.log.read_text(encoding="utf-8").splitlines()

    def last_run(self):
        return json.loads(self.lines()[-1])


class RecordContentTests(LoggingTestCase):
    def test_simple_question_writes_one_complete_line(self):
        self.script(llm(text="Réponse été", usage=NS(input_tokens=10, output_tokens=4)))
        self.assertEqual(self.assistant.ask("Qui est été ?"), "Réponse été")
        self.assertEqual(len(self.lines()), 1)
        run = self.last_run()
        self.assertEqual(set(run), EXPECTED_FIELDS)
        self.assertEqual(str(uuid.UUID(run["run_id"])), run["run_id"])
        self.assertEqual(datetime.fromisoformat(run["timestamp"]).utcoffset(), timedelta(0))
        self.assertEqual((run["provider"], run["model"]), ("test", "modele-test"))
        self.assertEqual((run["question"], run["answer"]), ("Qui est été ?", "Réponse été"))
        self.assertEqual((run["turns_used"], run["max_turns"]), (1, 5))
        self.assertEqual(set(run["llm_calls"][0]), {"turn", "latency_ms", "input_tokens", "output_tokens"})
        self.assertEqual(run["llm_calls"][0]["turn"], 1)
        self.assertGreaterEqual(run["llm_calls"][0]["latency_ms"], 0)
        self.assertEqual(run["tool_calls"], [])
        self.assertEqual((run["totals"]["input_tokens"], run["totals"]["output_tokens"]), (10, 4))
        self.assertGreaterEqual(run["totals"]["latency_ms"], run["llm_calls"][0]["latency_ms"])
        self.assertEqual((run["outcome"], run["error_code"]), ("answer", None))

    def test_each_question_adds_one_line_even_with_newlines(self):
        self.script(llm(), llm())
        self.assistant.ask("Ligne 1\nLigne 2")
        self.assistant.ask("Suite")
        self.assertEqual(len(self.lines()), 2)
        self.assertEqual(json.loads(self.lines()[0])["question"], "Ligne 1\nLigne 2")

    def test_mixed_question_records_tools_and_chunk_ids_without_text(self):
        self.script(
            llm(search_call(), tool_call("resolve_team_id", {"team_name": "PSG", "competition_code": "FL1"}, "res")),
            llm(tool_call("get_team_matches", {"team_id": 101, "limit": 3, "competition_code": None}, "match")),
            llm(text="Synthèse"))
        self.assistant.ask("Jeu de Vitinha et matchs du PSG")
        run = self.last_run()
        self.assertEqual(run["turns_used"], 3)
        self.assertEqual([(call["turn"], call["name"], call["ok"]) for call in run["tool_calls"]],
                         [(1, "search_documents", True), (1, "resolve_team_id", True), (2, "get_team_matches", True)])
        documents, resolve, matches = run["tool_calls"]
        self.assertEqual(documents["arguments"], {"query": "Vitinha pressing"})
        self.assertEqual(documents["chunk_ids"], ["chunk_a", "chunk_b"])
        self.assertEqual(resolve["arguments"], {"competition_code": "FL1", "team_name": "[masqué]"})
        self.assertNotIn("chunk_ids", resolve)
        self.assertEqual(matches["arguments"], {"team_id": 101, "limit": 3, "competition_code": None})
        self.assertGreaterEqual(documents["latency_ms"], 0)
        self.assertNotIn(PASSAGE_TEXT, self.log.read_text(encoding="utf-8"))

    def test_failed_tools_recorded_with_masked_arguments(self):
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call(), tool_call("run_shell", {"cmd": "secret-brut"}, "bad"),
                        tool_call("search_documents", {"query": ["secret-brut"]}, "invalid")), llm())
        self.assistant.ask("Question")
        run = self.last_run()
        self.assertEqual([(call["name"], call["ok"]) for call in run["tool_calls"]],
                         [("search_documents", False), ("[outil non autorisé masqué]", False), ("search_documents", False)])
        self.assertEqual(run["tool_calls"][0]["chunk_ids"], [])
        self.assertIsNone(run["tool_calls"][1]["arguments"])
        self.assertIsNone(run["tool_calls"][2]["arguments"])
        self.assertNotIn("secret-brut", self.log.read_text(encoding="utf-8"))


class TokenTests(LoggingTestCase):
    def test_usage_names_for_openai_and_groq(self):
        self.assertEqual(usage_tokens(NS(usage=NS(input_tokens=7, output_tokens=2))), (7, 2))
        self.assertEqual(usage_tokens(NS(usage=NS(prompt_tokens=8, completion_tokens=3))), (8, 3))

    def test_usage_absent_or_invalid_gives_null(self):
        for response in (None, NS(), NS(usage=None), NS(usage=NS()), NS(usage=Mock()),
                         NS(usage=NS(input_tokens=True, output_tokens="5"))):
            with self.subTest(response=str(response)[:40]):
                self.assertEqual(usage_tokens(response), (None, None))

    def test_zero_is_a_real_count(self):
        self.assertEqual(usage_tokens(NS(usage=NS(input_tokens=0, output_tokens=0))), (0, 0))

    def test_totals_add_up_across_turns(self):
        self.script(llm(standings_call(), usage=NS(input_tokens=100, output_tokens=20)),
                    llm(usage=NS(input_tokens=150, output_tokens=30)))
        self.assistant.ask("Classement ?")
        run = self.last_run()
        self.assertEqual(run["totals"]["input_tokens"], 250)
        self.assertEqual(run["totals"]["output_tokens"], 50)
        self.assertEqual([call["input_tokens"] for call in run["llm_calls"]], [100, 150])

    def test_unknown_tokens_stay_null_not_zero(self):
        self.script(llm())
        self.assistant.ask("Question")
        run = self.last_run()
        self.assertIsNone(run["llm_calls"][0]["input_tokens"])
        self.assertIsNone(run["totals"]["input_tokens"])
        self.assertIsNone(run["totals"]["output_tokens"])

    def test_groq_adapter_transmits_usage_of_fake_completion(self):
        sdk = Mock()
        sdk.chat.completions.create.return_value = NS(
            usage=NS(prompt_tokens=30, completion_tokens=6),
            choices=[NS(finish_reason="stop", message=NS(content="Oui", tool_calls=None))])
        FootballAssistant(GroqBackend("unused", client=sdk), log_path=self.log).ask("Question")
        self.assertEqual(self.last_run()["totals"]["input_tokens"], 30)
        self.assertEqual(self.last_run()["totals"]["output_tokens"], 6)

    def test_groq_adapter_without_usage_gives_null(self):
        sdk = Mock()
        sdk.chat.completions.create.return_value = NS(
            choices=[NS(finish_reason="stop", message=NS(content="Oui", tool_calls=None))])
        FootballAssistant(GroqBackend("unused", client=sdk), log_path=self.log).ask("Question")
        self.assertIsNone(self.last_run()["totals"]["input_tokens"])

    def test_real_groq_sdk_objects(self):
        def handler(_request):
            return httpx.Response(200, json={
                "id": "chat", "object": "chat.completion", "created": 0, "model": "m",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "Oui"}}],
                "usage": {"prompt_tokens": 41, "completion_tokens": 9, "total_tokens": 50}})
        with Groq(api_key="fake-test-key", max_retries=0,
                  http_client=httpx.Client(transport=httpx.MockTransport(handler))) as client:
            FootballAssistant(GroqBackend("unused", client=client), log_path=self.log).ask("Question")
        run = self.last_run()
        self.assertEqual((run["totals"]["input_tokens"], run["totals"]["output_tokens"]), (41, 9))

    def test_real_openai_sdk_objects(self):
        def handler(_request):
            return httpx.Response(200, json={
                "id": "resp", "object": "response", "created_at": 0, "status": "completed", "model": "m",
                "output": [{"type": "message", "id": "msg", "role": "assistant", "status": "completed",
                            "content": [{"type": "output_text", "text": "Oui", "annotations": []}]}],
                "usage": {"input_tokens": 52, "output_tokens": 11, "total_tokens": 63,
                          "input_tokens_details": {"cached_tokens": 0},
                          "output_tokens_details": {"reasoning_tokens": 0}}})
        with OpenAI(api_key="fake-test-key", max_retries=0,
                    http_client=httpx.Client(transport=httpx.MockTransport(handler))) as client:
            FootballAssistant(client, log_path=self.log).ask("Question")
        run = self.last_run()
        self.assertEqual((run["totals"]["input_tokens"], run["totals"]["output_tokens"]), (52, 11))


class OutcomeTests(LoggingTestCase):
    def assert_outcome(self, outcome, error_code=None):
        run = self.last_run()
        self.assertEqual((run["outcome"], run["error_code"]), (outcome, error_code))
        return run

    def test_no_document_data(self):
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call()), llm(text="Inventé"))
        self.assertEqual(self.assistant.ask("Question"), NO_DOCUMENT_DATA)
        self.assertEqual(self.assert_outcome("no_document_data")["answer"], NO_DOCUMENT_DATA)

    def test_no_data(self):
        self.assistant.allowed_tools["get_league_standings"] = Mock(side_effect=FootballAPIError("secret"))
        self.script(llm(standings_call()), llm(text="Inventé"))
        self.assertEqual(self.assistant.ask("Classement"), NO_DATA)
        self.assert_outcome("no_data")

    def test_no_data_with_quota_code(self):
        self.assistant.allowed_tools["get_league_standings"] = Mock(side_effect=FootballQuotaError("secret"))
        self.script(llm(standings_call()), llm(text="Inventé"))
        self.assistant.ask("Classement")
        self.assert_outcome("no_data", "quota")

    def test_turn_limit_when_model_keeps_calling_tools(self):
        self.script(*(llm(standings_call(f"call_{i}")) for i in range(5)))
        answer = self.assistant.ask("Classement")
        run = self.assert_outcome("turn_limit")
        self.assertEqual(run["answer"], answer)
        self.assertEqual(run["turns_used"], 5)
        self.assertEqual(len(run["tool_calls"]), 4)  # L'appel du dernier tour n'est pas exécuté.

    def groq_refusing(self, refuse_at, status, body):
        seen = []

        def handler(_request):
            seen.append(1)
            if len(seen) == refuse_at:
                return httpx.Response(status, json=body)
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": f"call_{len(seen)}", "type": "function", "function": {
                    "name": "get_league_standings", "arguments": '{"competition_code": "PL"}'}}]}
            return httpx.Response(200, json={"id": "c", "object": "chat.completion", "created": 0, "model": "m",
                "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}]})

        client = Groq(api_key="fake-test-key", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(handler)))
        self.addCleanup(client.close)
        return FootballAssistant(GroqBackend("unused", client=client), standings_tool=Mock(return_value=STANDINGS),
                                 log_path=self.log, provider="groq")

    def test_turn_limit_with_groq_refusal_keeps_code(self):
        body = {"error": {"code": "tool_use_failed", "message": "secret-message", "failed_generation": "secret-generation"}}
        self.groq_refusing(5, 400, body).ask("Classement")
        self.assert_outcome("turn_limit", "tool_use_failed")
        self.assertNotIn("secret-", self.log.read_text(encoding="utf-8"))

    def test_error_groq_code_without_detail(self):
        body = {"error": {"code": "context_length_exceeded", "message": "secret-message"}}
        with self.assertRaises(AgentError):
            self.groq_refusing(2, 400, body).ask("Classement")
        run = self.assert_outcome("error", "context_length_exceeded")
        self.assertIsNone(run["answer"])
        self.assertEqual(run["turns_used"], 2)
        self.assertIsNone(run["llm_calls"][-1]["input_tokens"])  # Appel échoué, mais compté.
        self.assertEqual(len(run["tool_calls"]), 1)
        self.assertNotIn("secret-message", self.log.read_text(encoding="utf-8"))

    def test_error_groq_without_code(self):
        with self.assertRaises(AgentError):
            self.groq_refusing(1, 500, {"error": {"message": "secret-message"}}).ask("Classement")
        self.assert_outcome("error", "groq_api")

    def test_error_groq_auth_and_rate_limit(self):
        for status, code in ((401, "groq_auth"), (429, "groq_rate_limit")):
            with self.subTest(status=status), self.assertRaises(AgentError):
                self.groq_refusing(1, status, {"error": {"message": "secret-message"}}).ask("Classement")
            self.assert_outcome("error", code)

    def test_error_openai_auth(self):
        request = httpx.Request("POST", "https://api.openai.com/v1/responses")
        self.client.responses.create.side_effect = AuthenticationError(
            "secret-message", response=httpx.Response(401, request=request), body=None)
        with self.assertRaises(AgentError):
            self.assistant.ask("Question")
        self.assert_outcome("error", "openai_auth")
        self.assertNotIn("secret-message", self.log.read_text(encoding="utf-8"))

    def test_error_incomplete_response(self):
        self.script(llm(status="incomplete"))
        with self.assertRaises(AgentError):
            self.assistant.ask("Question")
        self.assert_outcome("error", "incomplete_response")

    def test_error_empty_question(self):
        with self.assertRaises(AgentError):
            self.assistant.ask("   ")
        self.assertEqual(self.assert_outcome("error", "empty_question")["turns_used"], 0)

    def test_empty_model_answer_is_not_counted_as_answer(self):
        self.script(llm(text="  "))
        answer = self.assistant.ask("Question")
        self.assertEqual(self.assert_outcome("error", "empty_answer")["answer"], answer)

    def test_unexpected_exception_logged_then_propagated(self):
        self.client.responses.create.side_effect = ValueError("secret-message")
        with self.assertRaises(ValueError):
            self.assistant.ask("Question")
        self.assert_outcome("error", "unexpected")
        self.assertNotIn("secret-message", self.log.read_text(encoding="utf-8"))


class SecretTests(LoggingTestCase):
    def test_api_key_never_written(self):
        key = "fake-groq-secret-123456"
        with patch.dict("os.environ", {"GROQ_API_KEY": key, "FOOTBALL_DATA_API_KEY": f" fake-football-999999 "}):
            self.script(llm(tool_call("search_documents", {"query": f"pressing {key}"}), usage=NS(input_tokens=1, output_tokens=1)),
                        llm(text=f"Réponse {key} fake-football-999999"))
            self.assistant.ask(f"Ma clé est {key}")
        content = self.log.read_text(encoding="utf-8")
        self.assertNotIn(key, content)
        self.assertNotIn("fake-football-999999", content)
        run = self.last_run()
        self.assertEqual(run["question"], "Ma clé est [masqué]")
        self.assertEqual(run["answer"], "Réponse [masqué] [masqué]")
        self.assertEqual(run["tool_calls"][0]["arguments"], {"query": "pressing [masqué]"})

    def test_key_included_in_longer_key_leaves_no_remainder(self):
        with patch.dict("os.environ", {"A_KEY": "abcdefgh", "B_KEY": "abcdefgh-suite"}):
            self.script(llm(text="abcdefgh-suite"))
            self.assistant.ask("Question")
        self.assertEqual(self.last_run()["answer"], "[masqué]")

    def test_short_value_does_not_damage_log(self):
        with patch.dict("os.environ", {"KEYBOARD_KEY": "fr"}):
            self.script(llm(text="fraction"))
            self.assistant.ask("Question")
        self.assertEqual(self.last_run()["answer"], "fraction")


class WriteFailureTests(LoggingTestCase):
    def blocked_path(self):
        """Le parent est un fichier : mkdir échoue réellement, sur tout système."""
        blocker = self.folder / "fichier"
        blocker.write_text("x", encoding="utf-8")
        return blocker / "logs" / "agent_runs.jsonl"

    def test_write_failure_still_answers_silently(self):
        self.assistant.log_path = self.blocked_path()
        self.script(llm(text="Réponse"))
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assertEqual(self.assistant.ask("Question"), "Réponse")
        self.assertEqual(trace.getvalue(), "")

    def test_write_failure_reported_in_debug_without_path_or_detail(self):
        self.assistant.log_path = self.blocked_path()
        self.assistant.debug = True
        self.script(llm(text="Réponse"))
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assertEqual(self.assistant.ask("Question"), "Réponse")
        self.assertIn("Journalisation impossible : ", trace.getvalue())
        self.assertNotIn("fichier", trace.getvalue())
        self.assertIn("1 tour, 0 outil", trace.getvalue())

    def test_write_failure_does_not_hide_agent_error(self):
        self.assistant.log_path = self.blocked_path()
        self.script(llm(status="incomplete"))
        with self.assertRaises(AgentError):
            self.assistant.ask("Question")

    def test_measure_failure_still_answers_and_shows_in_debug(self):
        class BrokenUsage:
            @property
            def input_tokens(self):
                raise RuntimeError("secret-message")

        self.assistant.debug = True
        self.script(llm(text="Réponse", usage=BrokenUsage()))
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assertEqual(self.assistant.ask("Question"), "Réponse")
        self.assertIn("Mesure incomplète : RuntimeError", trace.getvalue())
        self.assertNotIn("secret-message", trace.getvalue())
        self.assertEqual(self.last_run()["outcome"], "answer")


class ActivationTests(LoggingTestCase):
    def run_main(self, *arguments):
        output = io.StringIO()
        with patch.object(sys, "argv", ["agent.py", *arguments]), patch("agent.LOG_PATH", self.log), redirect_stdout(output):
            agent.main()
        return output.getvalue()

    def test_default_cli_path_is_project_logs_folder(self):
        self.assertEqual(LOG_PATH, Path(agent.__file__).resolve().parent / "logs" / "agent_runs.jsonl")

    def test_demo_logs_by_default_with_demo_provider(self):
        self.assertIn("DÉMONSTRATION FICTIVE", self.run_main("--demo"))
        run = self.last_run()
        self.assertEqual((run["provider"], run["model"], run["outcome"]), ("demo", "demo", "answer"))
        self.assertEqual(run["tool_calls"][0]["name"], "get_league_standings")

    def test_no_log_writes_nothing(self):
        self.assertIn("DÉMONSTRATION FICTIVE", self.run_main("--demo", "--no-log"))
        self.assertFalse(self.log.exists())
        self.assertFalse(self.log.parent.exists())

    def test_interactive_cli_logs_or_not(self):
        for arguments, expected in ((("--provider", "groq"), self.log), (("--provider", "groq", "--no-log"), None)):
            with self.subTest(arguments=arguments), patch("agent.create_assistant") as create, \
                 patch("builtins.input", side_effect=["/quit"]):
                self.run_main(*arguments)
                create.assert_called_once_with("groq", debug=False, log_path=expected)

    @patch("agent.load_dotenv")
    @patch.dict("os.environ", {"GROQ_API_KEY": "fake-key", "OPENAI_API_KEY": "fake-key"})
    def test_create_assistant_sets_provider_and_path(self, _load):
        for provider, target in (("groq", "agent.GroqBackend"), ("openai", "agent.OpenAI")):
            with self.subTest(provider=provider), patch(target):
                assistant = agent.create_assistant(provider, log_path=self.log)
                self.assertEqual((assistant.provider, assistant.log_path), (provider, self.log))

    def test_library_use_writes_nothing_by_default(self):
        with patch("run_logging.LOG_PATH", self.log), patch("agent.LOG_PATH", self.log):
            client = Mock()
            client.responses.create.return_value = llm()
            FootballAssistant(client).ask("Question")
        self.assertFalse(self.log.exists())


class DebugSummaryTests(LoggingTestCase):
    def test_summary_format(self):
        run = RunRecord("Question", "test", "m", 5)
        run.llm_calls = [{"turn": 1, "latency_ms": 1, "input_tokens": 1900, "output_tokens": 250},
                         *({"turn": i, "latency_ms": 1, "input_tokens": 0, "output_tokens": 0} for i in (2, 3, 4))]
        run.tool_calls = [{}, {}, {}]
        run.total_ms = 3400
        self.assertEqual(run.summary(), "4 tours, 3 outils, 2 150 tokens (1 900 entrée / 250 sortie), 3,4 s")

    def test_summary_singular_and_unknown_tokens(self):
        run = RunRecord("Question", "test", "m", 5)
        run.llm_calls = [{"turn": 1, "latency_ms": 1, "input_tokens": None, "output_tokens": None}]
        run.tool_calls = [{}]
        run.total_ms = 50
        self.assertEqual(run.summary(), "1 tour, 1 outil, tokens inconnus, 0,1 s")

    def test_debug_prints_summary_at_end_of_question(self):
        self.assistant.debug = True
        self.script(llm(standings_call(), usage=NS(input_tokens=1000, output_tokens=100)),
                    llm(usage=NS(input_tokens=1200, output_tokens=50)))
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assistant.ask("Classement ?")
        last_line = trace.getvalue().strip().splitlines()[-1]
        self.assertRegex(last_line, r"^\[DEBUG\] 2 tours, 1 outil, 2 350 tokens \(2 200 entrée / 150 sortie\), \d+,\d s$")

    def test_summary_also_printed_after_error_and_with_no_log(self):
        self.assistant.debug = True
        self.assistant.log_path = None
        self.script(llm(status="incomplete"))
        trace = io.StringIO()
        with redirect_stderr(trace), self.assertRaises(AgentError):
            self.assistant.ask("Question")
        self.assertIn("1 tour, 0 outil, tokens inconnus", trace.getvalue())

    def test_no_summary_without_debug(self):
        self.script(llm())
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assistant.ask("Question")
        self.assertEqual(trace.getvalue(), "")


class SummarizeLogsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "runs.jsonl"
        runs = [
            {"totals": {"latency_ms": 1000, "input_tokens": 100, "output_tokens": 20}, "outcome": "answer",
             "tool_calls": [{"name": "search_documents"}, {"name": "resolve_team_id"}]},
            {"totals": {"latency_ms": 3000, "input_tokens": 300, "output_tokens": 80}, "outcome": "answer",
             "tool_calls": [{"name": "search_documents"}]},
            {"totals": {"latency_ms": 2000, "input_tokens": None, "output_tokens": None}, "outcome": "error",
             "tool_calls": []},
        ]
        self.path.write_text("\n".join(json.dumps(run) for run in runs) + "\n", encoding="utf-8")

    def test_statistics(self):
        summary = summarize(read_runs(self.path)[0])
        self.assertEqual(summary["questions"], 3)
        self.assertEqual(summary["latency_ms"], {"mean": 2000, "max": 3000, "count": 3})
        # La question sans tokens connus n'abaisse pas la moyenne.
        self.assertEqual(summary["tokens"], {"mean": 250, "max": 380, "count": 2})
        self.assertEqual(summary["outcomes"], [("answer", 2), ("error", 1)])
        self.assertEqual(summary["tools"], [("search_documents", 2), ("resolve_team_id", 1)])

    def test_printed_output(self):
        text = format_summary(summarize(read_runs(self.path)[0]))
        for expected in ("Questions : 3", "moyenne 2000 ms, maximum 3000 ms", "Tokens : moyenne 250, maximum 380",
                         "answer 2, error 1", "search_documents 2, resolve_team_id 1"):
            self.assertIn(expected, text)

    def test_main_is_read_only(self):
        before = self.path.read_bytes()
        output = io.StringIO()
        with redirect_stdout(output):
            summarize_main([str(self.path)])
        self.assertIn("Questions : 3", output.getvalue())
        self.assertEqual(self.path.read_bytes(), before)

    def test_invalid_lines_skipped_and_counted(self):
        with self.path.open("a", encoding="utf-8") as log:
            log.write('pas du json\n[1, 2]\n\n')
        runs, skipped = read_runs(self.path)
        self.assertEqual((len(runs), skipped), (3, 2))
        self.assertIn("Lignes illisibles ignorées : 2", format_summary(summarize(runs), skipped))

    def test_empty_file(self):
        self.path.write_text("", encoding="utf-8")
        text = format_summary(summarize(read_runs(self.path)[0]))
        self.assertIn("Questions : 0", text)
        self.assertIn("Latence : indisponible", text)
        self.assertIn("Tokens : indisponibles", text)

    def test_missing_file_gives_clean_exit(self):
        errors = io.StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit) as caught:
            summarize_main([str(self.path.with_name("absent.jsonl"))])
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("Journal illisible ou absent", errors.getvalue())

    def test_end_to_end_with_real_log(self):
        log = self.path.with_name("real.jsonl")
        client = Mock()
        client.responses.create.side_effect = [llm(standings_call(), usage=NS(input_tokens=10, output_tokens=1)),
                                               llm(usage=NS(input_tokens=20, output_tokens=2))]
        FootballAssistant(client, standings_tool=Mock(return_value=STANDINGS), log_path=log).ask("Classement")
        summary = summarize(read_runs(log)[0])
        self.assertEqual(summary["tokens"]["max"], 33)
        self.assertEqual(summary["tools"], [("get_league_standings", 1)])


if __name__ == "__main__":
    unittest.main()
