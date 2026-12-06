"""Tests Groq sans réseau, avec le SDK réel et un transport HTTP simulé."""

import io
import json
import unittest
from contextlib import redirect_stderr
from unittest.mock import Mock, patch

import httpx
from groq import Groq

from agent import AgentError, FootballAssistant, NO_DATA, create_assistant
from football_api import FootballAPIError
from groq_backend import DEFAULT_GROQ_MODEL, GroqBackend

DATA = {"competition": "PL", "standings": [{"teams": [
    {"name": "FC Fictif", "position": 1, "points": 12}]}]}


class GroqTests(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)

    def run_conversation(self, tool=None, status=200, endless=False):
        seen = []

        def handler(request):
            body = json.loads(request.content)
            seen.append(body)
            if status != 200:
                return httpx.Response(status, json={"error": {
                    "message": "secret-never-display", "type": "api_error"}})
            if len(seen) == 1 or endless:
                message = {"role": "assistant", "content": None, "tool_calls": [
                    {"id": f"call_{len(seen)}_{i}", "type": "function", "function": {
                        "name": "get_league_standings", "arguments": json.dumps({"competition_code": code})}}
                    for i, code in enumerate(["PL", "FL1"])]}
                reason = "tool_calls"
            else:
                message = {"role": "assistant", "content": "Synthèse simulée en français."}
                reason = "stop"
            return httpx.Response(200, json={"id": "chat_test", "object": "chat.completion",
                "created": 0, "model": DEFAULT_GROQ_MODEL,
                "choices": [{"index": 0, "message": message, "finish_reason": reason}]})

        client = Groq(api_key="fake-test-key", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(handler)))
        self.addCleanup(client.close)
        function = tool if tool is not None else Mock(return_value=DATA)
        assistant = FootballAssistant(GroqBackend("unused", client=client),
                                      DEFAULT_GROQ_MODEL, standings_tool=function)
        return assistant, function, seen

    def test_tool_loop_with_groq_sdk(self):
        assistant, tool, seen = self.run_conversation()
        self.assertEqual(assistant.ask("Classements ?"), "Synthèse simulée en français.")
        self.assertEqual(tool.call_count, 2)
        self.assertEqual(seen[0]["model"], DEFAULT_GROQ_MODEL)
        self.assertEqual(seen[0]["messages"][0]["role"], "system")
        function_schema = seen[0]["tools"][0]["function"]
        self.assertEqual(function_schema["parameters"]["required"], ["competition_code"])
        self.assertNotIn("strict", function_schema)
        messages = seen[1]["messages"]
        assistant_message = next(x for x in messages if x["role"] == "assistant")
        outputs = [x for x in messages if x["role"] == "tool"]
        self.assertEqual([x["tool_call_id"] for x in outputs],
                         [x["id"] for x in assistant_message["tool_calls"]])
        self.assertTrue(json.loads(outputs[0]["content"])["ok"])
        assistant.ask("Merci")
        self.assertIn({"role": "user", "content": "Classements ?"}, seen[-1]["messages"])

    def test_errors_sanitized_no_fallback_to_openai(self):
        for status in (401, 429, 500):
            with self.subTest(status=status), patch("agent.OpenAI") as openai:
                assistant, tool, _ = self.run_conversation(status=status)
                with self.assertRaises(AgentError) as caught:
                    assistant.ask("Classement ?")
                self.assertIn("Groq", str(caught.exception))
                self.assertNotIn("secret-never-display", str(caught.exception))
                self.assertEqual(assistant.history, [])
                tool.assert_not_called()
                openai.assert_not_called()

    def test_football_error(self):
        assistant, _, _ = self.run_conversation(tool=Mock(side_effect=FootballAPIError("secret")))
        self.assertEqual(assistant.ask("Classement ?"), NO_DATA)

    def test_five_turn_limit(self):
        assistant, tool, seen = self.run_conversation(endless=True)
        self.assertIn("Limite de 5 étapes atteinte", assistant.ask("Classement ?"))
        self.assertEqual(len(seen), 5)
        self.assertEqual(seen[-1]["tool_choice"], "none")
        self.assertEqual(tool.call_count, 8)

    def refusing_assistant(self, refuse_at, code="tool_use_failed"):
        """Groq simulé : appels d'outil, puis HTTP 400 à la requête refuse_at."""
        seen = []

        def handler(request):
            seen.append(json.loads(request.content))
            if len(seen) == refuse_at:
                return httpx.Response(400, json={"error": {
                    "message": "secret-message", "type": "invalid_request_error",
                    "code": code, "failed_generation": "secret-generation"}})
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": f"call_{len(seen)}", "type": "function", "function": {
                    "name": "get_league_standings", "arguments": '{"competition_code": "PL"}'}}]}
            return httpx.Response(200, json={"id": "chat_test", "object": "chat.completion",
                "created": 0, "model": DEFAULT_GROQ_MODEL,
                "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}]})

        client = Groq(api_key="fake-test-key", max_retries=0,
                      http_client=httpx.Client(transport=httpx.MockTransport(handler)))
        self.addCleanup(client.close)
        return FootballAssistant(GroqBackend("unused", client=client), DEFAULT_GROQ_MODEL,
                                 standings_tool=Mock(return_value=DATA)), seen

    def test_tool_use_failed_on_last_turn_gives_clear_answer(self):
        assistant, seen = self.refusing_assistant(refuse_at=5)
        answer = assistant.ask("Classement ?")
        self.assertIn("Limite de 5 étapes atteinte", answer)
        self.assertIn("Étapes réussies : classement.", answer)
        self.assertEqual(seen[-1]["tool_choice"], "none")
        self.assertNotIn("secret", answer)

    def test_tool_use_failed_before_last_turn_stays_an_error(self):
        assistant, _ = self.refusing_assistant(refuse_at=2)
        with self.assertRaises(AgentError) as caught:
            assistant.ask("Classement ?")
        self.assertIn("Service Groq", str(caught.exception))
        self.assertEqual(assistant.history, [])

    def test_other_refusal_on_last_turn_stays_an_error(self):
        assistant, _ = self.refusing_assistant(refuse_at=5, code="context_length_exceeded")
        with self.assertRaises(AgentError):
            assistant.ask("Classement ?")

    def test_debug_shows_error_type_http_and_code_only(self):
        assistant, _ = self.refusing_assistant(refuse_at=1)
        assistant.debug = True
        trace = io.StringIO()
        with redirect_stderr(trace), self.assertRaises(AgentError):
            assistant.ask("Classement ?")
        self.assertIn("Erreur Groq : type=BadRequestError ; HTTP=400 ; code=tool_use_failed", trace.getvalue())
        self.assertNotIn("secret", trace.getvalue())

    def test_debug_never_shows_unexpected_error_code_text(self):
        assistant, _ = self.refusing_assistant(refuse_at=1, code="Secret Text: value")
        assistant.debug = True
        trace = io.StringIO()
        with redirect_stderr(trace), self.assertRaises(AgentError):
            assistant.ask("Classement ?")
        self.assertIn("code=n/a", trace.getvalue())
        self.assertNotIn("Secret Text", trace.getvalue())

    def test_groq_error_silent_without_debug(self):
        assistant, _ = self.refusing_assistant(refuse_at=1)
        trace = io.StringIO()
        with redirect_stderr(trace), self.assertRaises(AgentError):
            assistant.ask("Classement ?")
        self.assertEqual(trace.getvalue(), "")

    @patch("agent.load_dotenv")
    @patch.dict("os.environ", {"GROQ_API_KEY": "", "LLM_PROVIDER": "groq"})
    def test_missing_groq_key(self, _load):
        with patch("agent.GroqBackend") as backend:
            with self.assertRaises(AgentError):
                create_assistant()
            backend.assert_not_called()

    @patch("agent.load_dotenv")
    @patch.dict("os.environ", {"GROQ_API_KEY": "fake-key", "GROQ_MODEL": "test-model", "LLM_PROVIDER": "groq"})
    def test_provider_configuration_and_cli_override(self, _load):
        with patch("agent.GroqBackend") as backend:
            self.assertEqual(create_assistant().model, "test-model")
            backend.assert_called_once_with(api_key="fake-key")
        with self.assertRaises(AgentError):
            create_assistant("unknown")
        with patch.dict("os.environ", {"OPENAI_API_KEY": "fake-openai", "OPENAI_MODEL": "openai-model"}), patch("agent.OpenAI"):
            self.assertEqual(create_assistant("openai").model, "openai-model")


if __name__ == "__main__":
    unittest.main()
