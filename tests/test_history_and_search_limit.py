"""Limite de recherches et historique réduit : LLM et outils simulés, sans réseau."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import httpx
from groq import Groq
from openai import OpenAI

from agent import (DOCUMENT_SEARCH_LIMIT_ERROR, FootballAssistant, INSTRUCTIONS, MAX_DOCUMENT_SEARCHES,
                   NO_DATA, NO_DOCUMENT_DATA)
from football_api import FootballAPIError
from groq_backend import GroqBackend

PASSAGE_TEXT = "TEXTE-DU-PASSAGE-FICTIF"
PASSAGES = {"passages": [{"chunk_id": "c1", "document": "Doc", "source": "UEFA", "section": "S",
                          "pages": None, "text": PASSAGE_TEXT}]}
STANDINGS = {"competition": "PL", "standings": [{"group": None, "teams": [
    {"name": "FC Fictif", "position": 1, "points": 12}]}]}
MATCHES = {"team_id": 101, "matches": [{"date": "fictive", "score": "SCORE-FICTIF"}]}


def tool_call(name, arguments, call_id):
    return NS(type="function_call", name=name, arguments=json.dumps(arguments), call_id=call_id)


def search_call(call_id, query="Vitinha pressing"):
    return tool_call("search_documents", {"query": query}, call_id)


def resolve_call(call_id="res_1"):
    return tool_call("resolve_team_id", {"team_name": "FC Fictif", "competition_code": "FL1"}, call_id)


def matches_call(team_id=101, call_id="match_1"):
    return tool_call("get_team_matches", {"team_id": team_id, "limit": 5, "competition_code": None}, call_id)


def llm(*items, text="Réponse simulée"):
    return NS(output=list(items), output_text=text, status="completed")


class AssistantTestCase(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "agent_runs.jsonl"
        self.client = Mock()
        self.standings = Mock(return_value=STANDINGS)
        self.assistant = self.prepare(FootballAssistant(self.client, standings_tool=self.standings,
                                                        log_path=self.log))

    def prepare(self, assistant):
        self.documents = Mock(return_value=PASSAGES)
        self.resolve = Mock(return_value={"status": "resolved", "team_id": 101, "name": "FC Fictif"})
        self.matches = Mock(return_value=MATCHES)
        assistant.allowed_tools.update(search_documents=self.documents, resolve_team_id=self.resolve,
                                       get_team_matches=self.matches)
        return assistant

    def script(self, *responses):
        self.client.responses.create.side_effect = list(responses)

    def outputs(self):
        sent = self.client.responses.create.call_args.kwargs["input"]
        return {item["call_id"]: json.loads(item["output"]) for item in sent
                if isinstance(item, dict) and item.get("type") == "function_call_output"}

    def runs(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]


class SearchLimitTests(AssistantTestCase):
    def test_limit_value(self):
        self.assertEqual(MAX_DOCUMENT_SEARCHES, 2)

    def test_third_search_refused_without_calling_search(self):
        self.script(llm(search_call("d1")), llm(search_call("d2")), llm(search_call("d3")), llm(text="Synthèse"))
        self.assertEqual(self.assistant.ask("Question ?"), "Synthèse")
        self.assertEqual(self.documents.call_count, 2)
        outputs = self.outputs()
        self.assertTrue(outputs["d1"]["ok"] and outputs["d2"]["ok"])
        self.assertEqual(outputs["d3"], {"ok": False, "error": DOCUMENT_SEARCH_LIMIT_ERROR})

    def test_message_tells_the_model_what_to_do(self):
        for fragment in ("limite de recherches documentaires atteinte pour cette question",
                         "réponds avec les passages déjà obtenus",
                         "les documents ne permettent pas de répondre"):
            self.assertIn(fragment, DOCUMENT_SEARCH_LIMIT_ERROR.lower())

    def test_limit_applies_within_a_single_turn(self):
        self.script(llm(search_call("d1"), search_call("d2"), search_call("d3")), llm(text="Synthèse"))
        self.assistant.ask("Question ?")
        self.assertEqual(self.documents.call_count, 2)
        self.assertFalse(self.outputs()["d3"]["ok"])

    def test_refusal_visible_in_log_with_reason(self):
        self.script(llm(search_call("d1")), llm(search_call("d2")), llm(search_call("d3")), llm(text="Synthèse"))
        self.assistant.ask("Question ?")
        calls = self.runs()[-1]["tool_calls"]
        self.assertEqual([call["ok"] for call in calls], [True, True, False])
        self.assertEqual(calls[2]["name"], "search_documents")
        self.assertEqual(calls[2]["reason"], DOCUMENT_SEARCH_LIMIT_ERROR)
        self.assertEqual(calls[2]["chunk_ids"], [])
        self.assertNotIn("reason", calls[0])

    def test_counter_reset_on_next_question(self):
        self.script(llm(search_call("d1")), llm(search_call("d2")), llm(search_call("d3")), llm(text="Première"),
                    llm(search_call("d4")), llm(search_call("d5")), llm(text="Seconde"))
        self.assistant.ask("Question 1 ?")
        self.assertEqual(self.documents.call_count, 2)
        self.assertEqual(self.assistant.ask("Question 2 ?"), "Seconde")
        self.assertEqual(self.documents.call_count, 4)
        self.assertTrue(all(result["ok"] for result in self.outputs().values()))

    def test_invalid_query_not_counted(self):
        """Aucune recherche lancée : elle ne doit pas consommer la limite."""
        self.script(llm(search_call("bad", query="")), llm(search_call("d1")), llm(search_call("d2")),
                    llm(text="Synthèse"))
        self.assistant.ask("Question ?")
        self.assertEqual(self.documents.call_count, 2)
        self.assertTrue(self.outputs()["d2"]["ok"])

    def test_other_tools_not_limited(self):
        self.script(llm(search_call("d1"), search_call("d2"), search_call("d3"),
                        tool_call("get_league_standings", {"competition_code": "PL"}, "std")),
                    llm(text="Synthèse"))
        self.assistant.ask("Question ?")
        self.standings.assert_called_once_with(competition_code="PL")
        self.assertTrue(self.outputs()["std"]["ok"])

    def test_instructions_state_the_rules(self):
        text = " ".join(INSTRUCTIONS.split())
        for fragment in ("une seule reformulation au maximum, et seulement si la première recherche ne contient rien d'utile",
                         "réponds avec les passages obtenus ou abstiens-toi",
                         "si le club figure dans « Clubs déjà identifiés », réutilise directement son ID ; sinon, déduis le club de la conversation et appelle resolve_team_id"):
            self.assertIn(fragment, text)


class GuardrailsUnchangedTests(AssistantTestCase):
    def test_refused_search_without_any_passage_keeps_no_document_data(self):
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call("d1")), llm(search_call("d2")), llm(search_call("d3")), llm(text="Inventé"))
        self.assertEqual(self.assistant.ask("Question ?"), NO_DOCUMENT_DATA)
        self.assertEqual(self.documents.call_count, 2)
        self.assertEqual(self.runs()[-1]["outcome"], "no_document_data")

    def test_no_document_data_history_is_question_and_fixed_answer(self):
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call("d1")), llm(text="Inventé"))
        self.assistant.ask("Question ?")
        self.assertEqual(self.assistant.history, [{"role": "user", "content": "Question ?"},
                                                  {"role": "assistant", "content": NO_DOCUMENT_DATA}])

    def test_no_data_history_is_question_and_fixed_answer(self):
        self.standings.side_effect = FootballAPIError("secret-never-display")
        self.script(llm(tool_call("get_league_standings", {"competition_code": "PL"}, "std")), llm(text="Inventé"))
        self.assertEqual(self.assistant.ask("Classement ?"), NO_DATA)
        self.assertEqual(self.assistant.history, [{"role": "user", "content": "Classement ?"},
                                                  {"role": "assistant", "content": NO_DATA}])
        self.assertEqual(self.runs()[-1]["outcome"], "no_data")


class ReducedHistoryTests(AssistantTestCase):
    def test_only_question_and_answer_after_documentary_question(self):
        reasoning = NS(type="reasoning", encrypted_content="RAISONNEMENT-FICTIF")
        self.script(llm(reasoning, search_call("d1")), llm(NS(type="message"), text="Réponse finale"))
        self.assistant.ask("Le jeu de Vitinha ?")
        self.assertEqual(self.assistant.history, [{"role": "user", "content": "Le jeu de Vitinha ?"},
                                                  {"role": "assistant", "content": "Réponse finale"}])
        self.assertNotIn(PASSAGE_TEXT, str(self.assistant.history))

    def test_next_request_contains_no_tool_item(self):
        self.script(llm(search_call("d1")), llm(text="Réponse 1"), llm(text="Réponse 2"))
        self.assistant.ask("Question 1 ?")
        self.assistant.ask("Question 2 ?")
        self.assertEqual(self.client.responses.create.call_args.kwargs["input"], [
            {"role": "user", "content": "Question 1 ?"}, {"role": "assistant", "content": "Réponse 1"},
            {"role": "user", "content": "Question 2 ?"}])

    def test_model_sees_all_results_during_current_question(self):
        reasoning = NS(type="reasoning")
        self.script(llm(reasoning, search_call("d1")), llm(search_call("d2")), llm(text="Synthèse"))
        self.assistant.ask("Question ?")
        sent = self.client.responses.create.call_args.kwargs["input"]
        self.assertIn(reasoning, sent)
        self.assertEqual(len([item for item in sent if getattr(item, "type", None) == "function_call"]), 2)
        self.assertEqual(set(self.outputs()), {"d1", "d2"})
        self.assertIn(PASSAGE_TEXT, str(sent))

    def test_history_accumulates_over_questions(self):
        self.script(llm(search_call("d1")), llm(text="R1"), llm(search_call("d2")), llm(text="R2"))
        self.assistant.ask("Q1")
        self.assistant.ask("Q2")
        self.assertEqual([item["content"] for item in self.assistant.history], ["Q1", "R1", "Q2", "R2"])

    def test_step_limit_also_reduces_history(self):
        self.script(*(llm(search_call(f"d{i}")) for i in range(5)))
        answer = self.assistant.ask("Question ?")
        self.assertIn("Limite de 5 étapes atteinte", answer)
        self.assertEqual(self.assistant.history, [{"role": "user", "content": "Question ?"},
                                                  {"role": "assistant", "content": answer}])

    def test_empty_answer_stored_as_fallback_text(self):
        self.script(llm(text=""))
        answer = self.assistant.ask("Question ?")
        self.assertEqual(self.assistant.history[-1], {"role": "assistant", "content": answer})
        self.assertTrue(answer)


class FollowUpTests(AssistantTestCase):
    def first_question(self):
        self.assistant.ask("Résous FC Fictif")

    def test_follow_up_by_resolving_again(self):
        """Comportement attendu : l'ID n'est plus visible, le modèle le redemande."""
        self.script(llm(resolve_call()), llm(text="FC Fictif est identifié."),
                    llm(resolve_call("res_2")), llm(matches_call()), llm(text="Ses 5 derniers matchs."))
        self.first_question()
        self.assertNotIn("101", str(self.assistant.history))
        self.assertEqual(self.assistant.ask("et ses 5 derniers matchs ?"), "Ses 5 derniers matchs.")
        self.assertEqual(self.resolve.call_count, 2)
        self.matches.assert_called_once_with(team_id=101, limit=5, competition_code=None)

    def test_verified_id_stays_accepted_without_history(self):
        """known_team_ids survit à l'historique réduit : la garantie ne dépend pas de lui."""
        self.script(llm(resolve_call()), llm(text="Identifié."), llm(matches_call()), llm(text="Matchs."))
        self.first_question()
        self.assertEqual(self.assistant.known_team_ids, {101})
        self.assertEqual(self.assistant.ask("et ses 5 derniers matchs ?"), "Matchs.")
        self.matches.assert_called_once_with(team_id=101, limit=5, competition_code=None)
        self.resolve.assert_called_once()

    def test_unverified_id_still_refused(self):
        self.script(llm(resolve_call()), llm(text="Identifié."), llm(matches_call(team_id=999)), llm(text="Fin"))
        self.first_question()
        self.assistant.ask("et les matchs de l'autre club ?")
        self.matches.assert_not_called()
        self.assertIn("ID non vérifié", self.outputs()["match_1"]["error"])


class RealSdkTests(AssistantTestCase):
    """Corps HTTP produits par les vrais SDK ; le serveur reste simulé."""

    def test_groq_adapter_sends_reduced_history(self):
        bodies = []
        tool_message = {"role": "assistant", "content": None, "tool_calls": [
            {"id": "d1", "type": "function",
             "function": {"name": "search_documents", "arguments": '{"query":"Vitinha pressing"}'}}]}
        replies = [("tool_calls", tool_message), ("stop", {"role": "assistant", "content": "Réponse 1"}),
                   ("stop", {"role": "assistant", "content": "Réponse 2"})]

        def handler(request):
            bodies.append(json.loads(request.content))
            reason, message = replies[len(bodies) - 1]
            return httpx.Response(200, json={"id": "chat", "object": "chat.completion", "created": 0, "model": "m",
                                             "choices": [{"index": 0, "finish_reason": reason, "message": message}]})

        with Groq(api_key="fake-test-key", max_retries=0,
                  http_client=httpx.Client(transport=httpx.MockTransport(handler))) as sdk:
            assistant = self.prepare(FootballAssistant(GroqBackend("unused", client=sdk)))
            assistant.ask("Question 1 ?")
            self.assertEqual(assistant.ask("Question 2 ?"), "Réponse 2")
        self.assertEqual([message["role"] for message in bodies[1]["messages"]],
                         ["system", "user", "assistant", "tool"])
        self.assertEqual(bodies[2]["messages"][1:], [
            {"role": "user", "content": "Question 1 ?"}, {"role": "assistant", "content": "Réponse 1"},
            {"role": "user", "content": "Question 2 ?"}])

    def test_openai_path_sends_reduced_history(self):
        bodies = []
        call_item = {"type": "function_call", "id": "fc", "call_id": "d1", "name": "search_documents",
                     "arguments": '{"query":"Vitinha pressing"}', "status": "completed"}

        def message(text):
            return {"type": "message", "id": "msg", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": text, "annotations": []}]}

        outputs = [[{"type": "reasoning", "id": "rs", "summary": [], "encrypted_content": "CHIFFRE"}, call_item],
                   [message("Réponse 1")], [message("Réponse 2")]]

        def handler(request):
            bodies.append(json.loads(request.content))
            return httpx.Response(200, json={"id": "resp", "object": "response", "created_at": 0,
                                             "status": "completed", "model": "m", "parallel_tool_calls": True,
                                             "tool_choice": "auto", "tools": [],
                                             "output": outputs[len(bodies) - 1]})

        with OpenAI(api_key="fake-test-key", max_retries=0,
                    http_client=httpx.Client(transport=httpx.MockTransport(handler))) as sdk:
            assistant = self.prepare(FootballAssistant(sdk))
            assistant.ask("Question 1 ?")
            self.assertEqual(assistant.ask("Question 2 ?"), "Réponse 2")
        self.assertIn("reasoning", [item.get("type") for item in bodies[1]["input"]])
        self.assertEqual(bodies[2]["input"], [
            {"role": "user", "content": "Question 1 ?"}, {"role": "assistant", "content": "Réponse 1"},
            {"role": "user", "content": "Question 2 ?"}])


if __name__ == "__main__":
    unittest.main()
