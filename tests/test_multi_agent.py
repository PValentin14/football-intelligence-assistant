"""Moteur multiagent : routeur, agents spécialisés et évaluation du routeur, LLM simulé, sans réseau ni modèle."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import groq
from fastapi.testclient import TestClient

import agent
import api
import e2e_evaluation
import multi_agent
import router_evaluation
from agent import (DOCUMENT_SEARCH_LIMIT_ERROR, INSTRUCTIONS, LIVE_INSTRUCTIONS, MAX_TURNS, NO_DOCUMENT_DATA, TOOLS,
                   FootballAssistant)
from graph_agent import GraphAssistant
from multi_agent import CAUSALITY_RULE, DOCUMENTS_INSTRUCTIONS, ROUTER_INSTRUCTIONS, MultiAgentAssistant
from test_graph_agent import SCENARIOS, EngineTestCase, call, final, groq_error, llm


def routed(route, reason="raison"):
    return llm(text=json.dumps({"route": route, "reason": reason}))


def tool_names(request):
    return [tool["name"] for tool in request.kwargs["tools"]]


class MultiAgentTestCase(EngineTestCase):
    def ask(self, replies, question="Question ?", **options):
        assistant, client, tools = self.make(MultiAgentAssistant, replies, **options)
        answer = assistant.ask(question)
        return answer, assistant, client.responses.create.call_args_list, tools


class RoutingTests(MultiAgentTestCase):
    def test_router_call_has_no_tools(self):
        _, _, requests, _ = self.ask([routed("live"), final("R.")])
        router = requests[0].kwargs
        self.assertEqual((router["instructions"], router["tools"], router["tool_choice"]), (ROUTER_INSTRUCTIONS, [], "none"))
        self.assertEqual(json.loads(router["input"][0]["content"]), {"question": "Question ?"})

    def test_router_instructions_list_each_agent_tools_and_fixed_rules(self):
        self.assertEqual(ROUTER_INSTRUCTIONS, multi_agent.build_router_instructions())
        for tool in TOOLS:  # Chaque description de TOOLS figure une fois, sous le premier agent qui a l'outil.
            self.assertEqual(ROUTER_INSTRUCTIONS.count(tool["description"]), 1)
        live = ROUTER_INSTRUCTIONS.split('- "live"')[1].split('- "mixed"')[0]
        self.assertNotIn("search_documents", live)
        self.assertIn(multi_agent.ROUTER_RULES, ROUTER_INSTRUCTIONS)
        self.assertIn('relève de "documents", sauf si un outil de "live"', ROUTER_INSTRUCTIONS)

    def test_tool_added_to_an_agent_appears_in_router_instructions(self):
        new_tool = {"type": "function", "name": "get_player_stats", "description": "Statistiques d'un joueur (outil fictif)."}
        agents = dict(multi_agent.AGENTS)
        base, names = agents["live"]
        agents["live"] = (base, names + ("get_player_stats",))
        instructions = multi_agent.build_router_instructions(agents, TOOLS + [new_tool])
        live = instructions.split('- "live"')[1].split('- "mixed"')[0]
        self.assertIn("  - get_player_stats : Statistiques d'un joueur (outil fictif).", live)
        self.assertNotIn("get_player_stats", ROUTER_INSTRUCTIONS)

    def test_each_route_gets_its_tools_and_instructions(self):
        expected = {"documents": ["search_documents"],
                    "live": ["get_team_matches", "resolve_team_id", "get_league_standings"],
                    "mixed": [tool["name"] for tool in TOOLS]}
        for route, names in expected.items():
            with self.subTest(route=route):
                _, _, requests, _ = self.ask([routed(route), final("R.")])
                agent_request = requests[1].kwargs
                self.assertEqual(sorted(tool_names(requests[1])), sorted(names))
                instructions = agent_request["instructions"]
                if route == "documents":
                    self.assertEqual(instructions, DOCUMENTS_INSTRUCTIONS)
                    self.assertIn(agent.DOCUMENT_RULES, instructions)
                elif route == "live":
                    self.assertTrue(instructions.startswith(LIVE_INSTRUCTIONS))
                    self.assertIn(CAUSALITY_RULE, instructions)
                    self.assertNotIn("search_documents", instructions)
                else:
                    self.assertEqual(instructions, INSTRUCTIONS + CAUSALITY_RULE)  # Agent complet, plus une règle.

    def test_tool_outside_agent_is_refused(self):
        _, assistant, _, tools = self.ask([
            routed("documents"),
            llm(call("get_league_standings", {"competition_code": "PL"}, "x"),
                call("search_documents", {"query": "Kvaratskhelia"}, "s")),
            final("Fermer le crochet.")])
        calls = assistant.last_run.to_dict()["tool_calls"]
        self.assertEqual([(entry["name"], entry["ok"], entry.get("reason")) for entry in calls],
                         [("get_league_standings", False, "Outil non autorisé."), ("search_documents", True, None)])
        tools["get_league_standings"].assert_not_called()
        answer, assistant, _, tools = self.ask([
            routed("live"), llm(call("search_documents", {"query": "Kvaratskhelia"})), final("Rien.")])
        tools["search_documents"].assert_not_called()
        self.assertEqual(answer, NO_DOCUMENT_DATA)  # Seul outil demandé, refusé : abstention fixe habituelle.

    def test_invalid_router_output_or_error_falls_back_to_mixed(self):
        cases = [(llm(text="pas du JSON"), "invalid_json", "invalid_json"),
                 (llm(text='{"route": "autre", "reason": "x"}'), "invalid_json", "invalid_json"),
                 (llm(text='{"route": "documents"}', status="incomplete"), "invalid_json", "invalid_json"),
                 (groq_error(groq.RateLimitError, 429), "failed", "RateLimitError"),
                 (groq_error(groq.InternalServerError, 500), "failed", "InternalServerError")]
        for reply, status, error in cases:
            with self.subTest(status=status, error=error):
                answer, assistant, requests, _ = self.ask([reply, final("Réponse complète.")])
                routing = assistant.last_run.to_dict()["routing"]
                self.assertEqual((routing["route"], routing["status"], routing["error"]), ("mixed", status, error))
                self.assertEqual(answer, "Réponse complète.")  # La question n'échoue jamais à cause du routeur.
                self.assertEqual(len(tool_names(requests[1])), len(TOOLS))
                self.assertNotIn("secret-never-display", json.dumps(routing))

    def test_fenced_json_and_reason_kept(self):
        _, assistant, _, _ = self.ask([llm(text='```json\n{"route": "documents", "reason": "Analyse de scouting."}\n```'),
                                       final("R.")])
        routing = assistant.last_run.to_dict()["routing"]
        self.assertEqual((routing["route"], routing["reason"], routing["status"]), ("documents", "Analyse de scouting.", "ok"))

    def test_follow_up_sends_last_exchange(self):
        assistant, client, _ = self.make(MultiAgentAssistant, [
            routed("documents"), final("x" * 900), routed("documents"), final("Ses points faibles.")])
        assistant.ask("Comment défendre contre Kvaratskhelia ?")
        assistant.ask("Et ses points faibles ?")
        payload = json.loads(client.responses.create.call_args_list[2].kwargs["input"][0]["content"])
        self.assertEqual(payload["question"], "Et ses points faibles ?")
        self.assertEqual(payload["echange_precedent"]["question"], "Comment défendre contre Kvaratskhelia ?")
        self.assertEqual(payload["echange_precedent"]["reponse"], "x" * multi_agent.PREVIOUS_EXCHANGE_LIMIT)
        # L'agent reçoit tout l'historique de session, comme les autres moteurs.
        agent_input = client.responses.create.call_args_list[3].kwargs["input"]
        self.assertEqual(agent_input[0], {"role": "user", "content": "Comment défendre contre Kvaratskhelia ?"})


class LoggingAndLimitsTests(MultiAgentTestCase):
    def test_routing_logged_counted_apart_and_in_totals(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "agent_runs.jsonl"
            assistant, _, _ = self.make(MultiAgentAssistant, [routed("live", "Classement."), final("R.")])
            assistant.log_path = log
            assistant.ask("Classement ?")
            loop, _, _ = self.make(FootballAssistant, [final("R.")])
            loop.log_path = log
            loop.ask("Classement ?")
            multi_row, loop_row = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(multi_row["engine"], "multiagent")
        routing = multi_row["routing"]
        self.assertEqual({key: routing[key] for key in ("route", "reason", "status", "error", "input_tokens", "output_tokens")},
                         {"route": "live", "reason": "Classement.", "status": "ok", "error": None,
                          "input_tokens": 100, "output_tokens": 10})
        self.assertIsInstance(routing["latency_ms"], float)
        self.assertEqual(multi_row["llm_calls"][0], {**multi_row["llm_calls"][0], "turn": None, "role": "router"})
        self.assertEqual(multi_row["turns_used"], 1)  # Le routeur n'est pas un tour de l'agent.
        self.assertEqual(multi_row["totals"]["input_tokens"], 200)  # Routeur compris dans le total.
        self.assertNotIn("routing", loop_row)

    def test_document_search_limit_unchanged(self):
        _, assistant, _, tools = self.ask([
            routed("documents"),
            llm(*[call("search_documents", {"query": f"query {index}"}, f"s{index}") for index in range(3)]),
            final("R.")])
        reasons = [entry.get("reason") for entry in assistant.last_run.to_dict()["tool_calls"]]
        self.assertEqual(reasons, [None, None, DOCUMENT_SEARCH_LIMIT_ERROR])
        self.assertEqual(tools["search_documents"].call_count, 2)

    def test_turn_limit_unchanged(self):
        replies = [routed("live")] + [llm(call("get_league_standings", {"competition_code": "PL"}, f"c{turn}"))
                                      for turn in range(MAX_TURNS)]
        answer, assistant, requests, _ = self.ask(replies)
        run = assistant.last_run.to_dict()
        self.assertEqual((run["outcome"], run["turns_used"]), ("turn_limit", MAX_TURNS))
        self.assertIn(f"Limite de {MAX_TURNS} étapes atteinte", answer)
        self.assertEqual(requests[-1].kwargs["tool_choice"], "none")

    def test_verification_unchanged(self):
        replies = [routed("documents"), llm(call("search_documents", {"query": "Kvaratskhelia"})),
                   final("Fermer le crochet. Et le provoquer."),
                   llm(text=json.dumps({"answer": "Fermer le crochet.", "removed": ["Et le provoquer."]}))]
        answer, assistant, requests, _ = self.ask(replies, verify=True)
        self.assertEqual(answer, "Fermer le crochet.")
        run = assistant.last_run.to_dict()
        self.assertEqual(run["verification"]["status"], "modified")
        self.assertEqual([entry.get("role") for entry in run["llm_calls"]], ["router", None, None, "verification"])
        self.assertEqual(requests[-1].kwargs["instructions"], agent.VERIFICATION_INSTRUCTIONS)
        self.assertEqual(assistant.history[-1]["content"], "Fermer le crochet.")
        answer, _, requests, _ = self.ask([routed("documents"), final("Bonjour.")], verify=True)
        self.assertEqual(len(requests), 2)  # Sans donnée d'outil : pas de relecture, comme les autres moteurs.

    def test_known_teams_shared_across_agents(self):
        assistant, client, _ = self.make(MultiAgentAssistant, [
            routed("live"), llm(call("resolve_team_id", {"team_name": "PSG", "competition_code": "FL1"})),
            final("PSG résolu."), routed("documents"), final("R.")])
        assistant.ask("Le PSG ?")
        assistant.ask("Et son style de jeu ?")
        self.assertEqual(assistant.known_teams, {524: "Paris Saint-Germain FC"})
        documents_instructions = client.responses.create.call_args_list[4].kwargs["instructions"]
        self.assertTrue(documents_instructions.startswith(DOCUMENTS_INSTRUCTIONS))
        self.assertIn("Paris Saint-Germain FC = 524", documents_instructions)

    def test_mixed_route_runs_like_langgraph(self):
        """Route mixed : mêmes outils, refus, réponse et issue que le moteur langgraph, routeur en plus."""
        for name, (question, replies, options) in SCENARIOS.items():
            with self.subTest(scenario=name):
                results = []
                for engine_class, prefix in ((GraphAssistant, []), (MultiAgentAssistant, [routed("mixed")])):
                    assistant, _, tools = self.make(engine_class, prefix + replies(), **options)
                    try:
                        answer = assistant.ask(question)
                    except agent.AgentError as error:
                        answer = error.code
                    run = assistant.last_run.to_dict()
                    results.append({"answer": answer, "outcome": run["outcome"], "error_code": run["error_code"],
                                    "turns": run["turns_used"],
                                    "tools": [(entry["name"], entry["arguments"], entry["ok"], entry.get("reason"))
                                              for entry in run["tool_calls"]],
                                    "executed": {key: tool.call_args_list for key, tool in tools.items()}})
                self.assertEqual(results[0], results[1])


class WiringTests(MultiAgentTestCase):
    def test_mermaid_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "GRAPH_MULTI_AGENT.md"
            mermaid = multi_agent.export_mermaid(path)
            self.assertIn("```mermaid", path.read_text(encoding="utf-8"))
        self.assertIn("__start__ --> router;", mermaid)
        for route in ("documents", "live", "mixed"):
            self.assertIn(f"router -.-> {route}\\3a__start__;", mermaid)
            self.assertIn(f"subgraph {route}", mermaid)
            self.assertIn(f"{route}\\3atools --> {route}\\3allm;", mermaid)

    def test_create_assistant_and_cli(self):
        with patch("agent.load_dotenv"), patch.dict("os.environ", {"GROQ_API_KEY": "fake-test-key"}), \
                patch("agent.GroqBackend"):
            self.assertIsInstance(agent.create_assistant("groq", engine="multiagent"), MultiAgentAssistant)
        with patch("agent.create_assistant") as create, patch("builtins.input", side_effect=EOFError), \
                patch("sys.argv", ["agent.py", "--no-log", "--engine", "multiagent"]), \
                contextlib.redirect_stdout(io.StringIO()):
            agent.main()
        self.assertEqual(create.call_args.kwargs, {"debug": False, "log_path": None, "engine": "multiagent"})

    def test_e2e_files_and_routing_section(self):
        self.assertEqual(e2e_evaluation.variant_file("e2e_results.jsonl", True, True, "multiagent"),
                         "e2e_results_multiagent_rerank_verify.jsonl")
        self.assertEqual(e2e_evaluation.variant_file("E2E_EVALUATION.md", False, False, "multiagent"),
                         "E2E_EVALUATION_multiagent.md")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "evaluation").mkdir()
            (root / "evaluation" / "retrieval_questions.json").write_text(json.dumps({"questions": [{
                "question_id": "Q01", "question": "Question ?", "category": "cat",
                "annotation": {"answerability": "answerable", "relevant_chunk_ids": ["c1"], "notes": "Réponse : x"}}]}),
                encoding="utf-8")
            factory = lambda: self.make(MultiAgentAssistant, [routed("documents", "Analyse | scouting"), final("R.")])[0]
            with contextlib.redirect_stdout(io.StringIO()):
                e2e_evaluation.main(["--sleep", "0", "--engine", "multiagent", "--rerank"], root=root, factory=factory)
            row = json.loads((root / "evaluation" / "e2e_results_multiagent_rerank.jsonl").read_text(encoding="utf-8"))
            report = (root / "evaluation" / "E2E_EVALUATION_multiagent_rerank.md").read_text(encoding="utf-8")
        self.assertEqual((row["engine"], row["routing"]["route"]), ("multiagent", "documents"))
        self.assertIn("Modèles : groq / m + multi-agent.", report)
        self.assertIn("## Routage", report)
        self.assertIn("| Q01 | documents | ok | Analyse / scouting | 110 |", report)
        self.assertIn("Répartition : documents 1, live 0, mixed 0.", report)

    def test_e2e_report_without_routing_unchanged(self):
        self.assertEqual(e2e_evaluation.build_routing_section([{"question_id": "Q01"}]), [])

    def test_api_accepts_multiagent(self):
        clients = []

        def create(**options):
            assistant, client, _ = self.make(MultiAgentAssistant, [routed("live"), final("R.")],
                                             rerank=options["rerank"], verify=options["verify"])
            clients.append(client)
            return assistant
        with patch.dict(api._sessions, clear=True), patch("api.create_assistant", side_effect=create) as factory:
            response = TestClient(api.app).post("/ask", json={"question": "Classement ?", "engine": "multiagent"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(factory.call_args.kwargs["engine"], "multiagent")
        self.assertEqual(response.json()["answer"], "R.")


class RouterEvaluationTests(MultiAgentTestCase):
    def test_question_set(self):
        questions = router_evaluation.load_questions(Path(router_evaluation.ROOT) / "evaluation" / "router_questions.json")
        routes = [item["expected_route"] for item in questions]
        self.assertEqual((len(questions), routes.count("documents"), routes.count("live"), routes.count("mixed")),
                         (20, 7, 7, 6))
        self.assertEqual([item["id"] for item in questions if item["previous_exchange"]], ["R07", "R20"])

    def test_report_accuracy_confusion_and_misrouted(self):
        questions = [
            {"id": "R01", "question": "Analyse ?", "expected_route": "documents", "previous_exchange": None},
            {"id": "R02", "question": "Classement ?", "expected_route": "live", "previous_exchange": None},
            {"id": "R03", "question": "Et ses points faibles ?", "expected_route": "documents",
             "previous_exchange": {"question": "Kvaratskhelia ?", "answer": "Fermer le crochet."}},
            {"id": "R04", "question": "Les deux ?", "expected_route": "mixed", "previous_exchange": None}]
        made = []

        def factory():
            assistant, client, tools = self.make(MultiAgentAssistant, [
                routed("documents"), routed("documents", "Analyse demandée."), routed("documents"), llm(text="???")])
            made.append((client, tools))
            return assistant
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "evaluation").mkdir()
            (root / "evaluation" / "router_questions.json").write_text(json.dumps({"questions": questions}), encoding="utf-8")
            sleep = Mock()
            with contextlib.redirect_stdout(io.StringIO()):
                router_evaluation.main(["--sleep", "3"], root=root, factory=factory, sleep=sleep)
            report = (root / "evaluation" / "ROUTER_EVALUATION.md").read_text(encoding="utf-8")
        client, tools = made[0]
        self.assertEqual(client.responses.create.call_count, 4)  # Seulement le routeur.
        self.assertTrue(all(request.kwargs["tools"] == [] for request in client.responses.create.call_args_list))
        self.assertTrue(all(not tool.called for tool in tools.values()))
        follow_up = json.loads(client.responses.create.call_args_list[2].kwargs["input"][0]["content"])
        self.assertEqual(follow_up["echange_precedent"]["reponse"], "Fermer le crochet.")
        self.assertEqual(sleep.call_count, 3)
        self.assertIn("**Précision globale : 3 / 4 (75 %).**", report)
        self.assertIn("route de secours `mixed`, comptée comme choisie) : 1 : R04 (invalid_json).", report)
        self.assertIn("| documents | 2 | 0 | 0 |", report)
        self.assertIn("| live | 1 | 0 | 0 |", report)
        self.assertIn("- R02 — attendu live, choisi documents ; raison : « Analyse demandée. ».", report)
        self.assertIn("Questions de suivi bien routées : 1 / 1.", report)
        self.assertIn("| Tokens d'entrée | 100 | 100 |", report)


if __name__ == "__main__":
    unittest.main()
