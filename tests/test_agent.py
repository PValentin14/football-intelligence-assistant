"""Tests sans réseau : SDK et outil football remplacés par des mocks."""

import json
import io
import unittest
from contextlib import redirect_stderr
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import httpx
from openai import APIConnectionError, AuthenticationError, OpenAI, RateLimitError

from agent import (AgentError, FootballAssistant, NO_DATA, TOOLS,
                   create_assistant, demo, execute_tool)
from football_api import FootballAPIError

DATA = {"competition": "PL", "standings": [{"group": None, "teams": [
    {"name": "FC Fictif", "position": 1, "points": 12}]}]}


def call(call_id="call_1", name="get_league_standings", arguments='{"competition_code":"PL"}'):
    return NS(type="function_call", name=name, arguments=arguments, call_id=call_id)


def response(*calls, text="Classement reçu.", status="completed"):
    return NS(output=list(calls), output_text=text, status=status)


class AgentTests(unittest.TestCase):
    def setUp(self):
        # Défense supplémentaire : un test ne peut pas ouvrir une connexion.
        self.network = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        self.network.start()
        self.addCleanup(self.network.stop)
        self.client = Mock()
        self.tool = Mock(return_value=DATA)
        self.assistant = FootballAssistant(self.client, standings_tool=self.tool)

    def test_strict_schema(self):
        schema = TOOLS[0]
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["parameters"]["required"], ["competition_code"])
        self.assertFalse(schema["parameters"]["additionalProperties"])

    def test_complete_loop_multiple_calls_and_history(self):
        reasoning = NS(type="reasoning")
        self.client.responses.create.side_effect = [
            response(reasoning, call(), call("call_2", arguments='{"competition_code":"FL1"}')),
            response(text="Réponse finale"), response(text="Suite")]
        self.assertEqual(self.assistant.ask("Compare les classements"), "Réponse finale")
        self.assertEqual(self.tool.call_count, 2)
        self.tool.assert_any_call(competition_code="PL")
        self.tool.assert_any_call(competition_code="FL1")
        sent = self.client.responses.create.call_args_list[1].kwargs["input"]
        self.assertIn(reasoning, sent)
        outputs = [x for x in sent if isinstance(x, dict) and x.get("type") == "function_call_output"]
        self.assertEqual([x["call_id"] for x in outputs], ["call_1", "call_2"])
        self.assertEqual(json.loads(outputs[0]["output"]), {"ok": True, "data": DATA})
        self.assistant.ask("Et ensuite ?")
        self.assertIn({"role": "user", "content": "Compare les classements"},
                      self.client.responses.create.call_args.kwargs["input"])

    def test_invalid_arguments_never_execute(self):
        for args in ('invalid', '[]', '{}', '{"competition_code":3}',
                     '{"competition_code":"PL","extra":true}', '{"competition_code":"../PL"}'):
            with self.subTest(args=args):
                self.assertFalse(execute_tool("get_league_standings", args, self.assistant.allowed_tools)["ok"])
        self.tool.assert_not_called()

    def test_unknown_tool(self):
        self.assertFalse(execute_tool("run_shell", '{}', self.assistant.allowed_tools)["ok"])
        self.tool.assert_not_called()

    def test_football_error_and_no_invented_fallback(self):
        self.tool.side_effect = FootballAPIError("secret-never-display")
        self.client.responses.create.side_effect = [response(call()), response(text="Un classement inventé")]
        self.assertEqual(self.assistant.ask("Classement ?"), NO_DATA)
        sent = self.client.responses.create.call_args.kwargs["input"]
        self.assertNotIn("secret-never-display", str(sent))

    def test_empty_data(self):
        self.tool.return_value = {"standings": []}
        self.assertFalse(execute_tool("get_league_standings", '{"competition_code":"PL"}', self.assistant.allowed_tools)["ok"])

    def test_openai_errors_sanitized_and_history_unchanged(self):
        req = httpx.Request("POST", "https://api.openai.com/v1/responses")
        for error in (APIConnectionError(request=req),
                      AuthenticationError("secret-never-display", response=httpx.Response(401, request=req), body=None),
                      RateLimitError("secret-never-display", response=httpx.Response(429, request=req), body=None)):
            with self.subTest(error=type(error).__name__):
                self.client.responses.create.side_effect = error
                with self.assertRaises(AgentError) as caught:
                    self.assistant.ask("Classement ?")
                self.assertNotIn("secret-never-display", str(caught.exception))
                self.assertEqual(self.assistant.history, [])

    def test_five_requests_max_and_final_tools_disabled(self):
        self.client.responses.create.side_effect = [*(response(call(f"call_{i}")) for i in range(4)), response(text="Synthèse")]
        self.assertEqual(self.assistant.ask("Classement ?"), "Synthèse")
        calls = self.client.responses.create.call_args_list
        self.assertEqual(len(calls), 5)
        self.assertEqual([item.kwargs["tool_choice"] for item in calls], ["auto"] * 4 + ["none"])

    def test_model_ignoring_last_turn_limit_gets_clear_answer(self):
        self.client.responses.create.side_effect = [response(call(f"call_{i}")) for i in range(5)]
        answer = self.assistant.ask("Classement ?")
        self.assertIn("Limite de 5 étapes atteinte", answer)
        self.assertIn("Manque : synthèse finale.", answer)
        self.assertIn("Étapes réussies : classement.", answer)
        self.assertEqual(self.tool.call_count, 4)
        self.assertEqual(self.assistant.history[-1], {"role": "assistant", "content": answer})

    def test_last_turn_unauthorized_tool_gets_clear_answer(self):
        forbidden = call("call_4", name="run_shell", arguments='{"cmd":"secret-never-display"}')
        self.client.responses.create.side_effect = [*(response(call(f"call_{i}")) for i in range(4)), response(forbidden)]
        answer = self.assistant.ask("Classement ?")
        self.assertIn("Limite de 5 étapes atteinte", answer)
        self.assertNotIn("run_shell", answer)
        self.assertNotIn("secret-never-display", answer)
        self.assertNotIn(forbidden, self.assistant.history)
        self.assertEqual(self.tool.call_count, 4)

    def test_step_limit_lists_tools_not_obtained(self):
        self.tool.side_effect = FootballAPIError("secret-never-display")
        documents = Mock(return_value={"passages": [{"text": "Texte fictif."}]})
        self.assistant.allowed_tools["search_documents"] = documents
        self.client.responses.create.side_effect = [
            response(call("std"), call("doc", name="search_documents", arguments='{"query":"Vitinha"}')),
            *(response(call(f"call_{i}")) for i in range(4))]
        answer = self.assistant.ask("Classement et Vitinha ?")
        self.assertIn("Manque : synthèse finale, classement.", answer)
        self.assertIn("Étapes réussies : recherche documentaire.", answer)
        self.assertNotIn("secret-never-display", answer)

    def test_history_usable_after_step_limit(self):
        self.client.responses.create.side_effect = [*(response(call(f"call_{i}")) for i in range(5)), response(text="Suite")]
        self.assistant.ask("Classement ?")
        self.assertEqual(self.assistant.ask("Et ensuite ?"), "Suite")
        sent = self.client.responses.create.call_args.kwargs["input"]
        requested = {item.call_id for item in sent if getattr(item, "type", None) == "function_call"}
        answered = {item["call_id"] for item in sent if isinstance(item, dict) and "call_id" in item}
        self.assertEqual(requested, answered)

    def test_call_volume_limit(self):
        self.client.responses.create.side_effect = [response(*(call(str(i)) for i in range(7))), response()]
        self.assistant.ask("Classements ?")
        self.assertEqual(self.tool.call_count, 5)
        outputs = self.client.responses.create.call_args.kwargs["input"][-7:]
        self.assertEqual(len(outputs), 7)
        self.assertFalse(json.loads(outputs[-1]["output"])["ok"])

    def test_incomplete_response_and_empty_question(self):
        self.client.responses.create.return_value = response(status="incomplete")
        with self.assertRaises(AgentError):
            self.assistant.ask("Classement ?")
        with self.assertRaises(AgentError):
            self.assistant.ask(" ")

    @patch("agent.load_dotenv")
    @patch.dict("os.environ", {"OPENAI_API_KEY": ""})
    def test_missing_key(self, _load):
        with patch("agent.OpenAI") as client:
            with self.assertRaises(AgentError):
                create_assistant("openai")
            client.assert_not_called()

    @patch("agent.load_dotenv")
    @patch.dict("os.environ", {"OPENAI_API_KEY": "fake-key", "OPENAI_MODEL": "configured-model"})
    def test_model_configuration(self, _load):
        with patch("agent.OpenAI"):
            self.assertEqual(create_assistant("openai").model, "configured-model")

    def test_demo_no_real_clients(self):
        with patch("agent.OpenAI", side_effect=AssertionError("Client réel interdit")), \
             patch("agent.get_league_standings", side_effect=AssertionError("API réelle interdite")):
            self.assertIn("DÉMONSTRATION FICTIVE", demo())

    def test_installed_sdk_with_mock_http_transport(self):
        """Vérifie aussi la sérialisation réelle du SDK, sans serveur externe."""
        requests_seen = []

        def handler(request):
            body = json.loads(request.content)
            requests_seen.append(body)
            output = ([{"type": "function_call", "id": "fc_1", "call_id": "call_1",
                        "name": "get_league_standings", "arguments": '{"competition_code":"PL"}'}]
                      if len(requests_seen) == 1 else
                      [{"type": "message", "id": "msg_1", "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": "Réponse simulée", "annotations": []}]}])
            return httpx.Response(200, json={
                "id": f"resp_{len(requests_seen)}", "object": "response", "created_at": 0,
                "status": "completed", "model": "gpt-5-mini", "output": output})

        with OpenAI(api_key="fake-test-key", max_retries=0,
                    http_client=httpx.Client(transport=httpx.MockTransport(handler))) as client:
            assistant = FootballAssistant(client, standings_tool=self.tool)
            self.assertEqual(assistant.ask("Classement ?"), "Réponse simulée")
        self.assertEqual(len(requests_seen), 2)
        self.assertEqual(requests_seen[1]["input"][-1]["call_id"], "call_1")

    def test_debug_traces_and_count_without_changing_result(self):
        self.assistant.debug = True
        self.client.responses.create.side_effect = [response(call()), response(text="Finale")]
        output = io.StringIO()
        with redirect_stderr(output):
            self.assertEqual(self.assistant.ask("Classement ?"), "Finale")
        trace = output.getvalue()
        self.assertIn("get_league_standings", trace)
        self.assertIn('"competition_code": "PL"', trace)
        self.assertIn("succès", trace)
        self.assertIn("2/5", trace)
        self.tool.assert_called_once_with(competition_code="PL")

    def test_debug_disabled_by_default(self):
        self.client.responses.create.side_effect = [response(call()), response()]
        output = io.StringIO()
        with redirect_stderr(output):
            self.assistant.ask("Classement ?")
        self.assertEqual(output.getvalue(), "")

    @patch.dict("os.environ", {"OPENAI_API_KEY": "shortkey", "GROQ_API_KEY": "fake-groq-secret"})
    def test_debug_masks_secrets_and_arbitrary_arguments(self):
        self.assistant.debug = True
        self.client.responses.create.side_effect = [response(
            call(arguments='{"competition_code":"shortkey","api_key":"fake-groq-secret"}'),
            call("call_2", name="fake-groq-secret", arguments="fake-groq-secret"),
            call("call_3", arguments='{"competition_code":"fake-groq-secret"}'),
        ), response()]
        output = io.StringIO()
        with redirect_stderr(output):
            self.assistant.ask("Classement ?")
        trace = output.getvalue()
        self.assertNotIn("shortkey", trace)
        self.assertNotIn("fake-groq-secret", trace)
        self.assertNotIn("api_key", trace)
        self.assertIn("échec", trace)
        self.tool.assert_not_called()

    def test_demo_debug_without_network(self):
        output = io.StringIO()
        with redirect_stderr(output):
            self.assertIn("DÉMONSTRATION FICTIVE", demo(debug=True))
        self.assertIn("2/5", output.getvalue())


if __name__ == "__main__":
    unittest.main()
