"""Moteur LangGraph : mêmes scénarios que la boucle, LLM et outils simulés, sans réseau ni modèle."""

import contextlib
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import groq
import httpx
from fastapi.testclient import TestClient

import agent
import api
import e2e_evaluation
import graph_agent
from agent import (DOCUMENT_SEARCH_LIMIT_ERROR, MAX_TURNS, NO_DATA, AgentError, FootballAssistant)
from graph_agent import GraphAssistant

PASSAGES = {"passages": [{"chunk_id": "c1", "document": "Scouting PSG", "source": "Billy", "section": "Kvara",
                          "pages": None, "text": "Deny the cutback."}]}
RESOLVED = {"status": "resolved", "team_id": 524, "name": "Paris Saint-Germain FC"}
MATCHES = {"matches": [{"home": "PSG", "away": "OM", "score": "2-0"}]}
_REAL_CONNECT = socket.socket.connect


def local_connect_only(sock, address):
    """La boucle asyncio de Windows (TestClient) ouvre une paire de sockets locale ; tout autre hôte est refusé."""
    if not (isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}):
        raise AssertionError("Réseau interdit")
    return _REAL_CONNECT(sock, address)


def call(name, arguments, call_id="c"):
    text = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return NS(type="function_call", name=name, arguments=text, call_id=call_id)


def llm(*items, text="", status="completed"):
    return NS(output=list(items), output_text=text, status=status, usage=NS(input_tokens=100, output_tokens=10))


def final(text):
    return llm(NS(type="message"), text=text)


def groq_error(cls, status, code=None):
    response = httpx.Response(status, request=httpx.Request("POST", "https://api.groq.test"))
    return cls("secret-never-display", response=response, body={"error": {"code": code}} if code else None)


# Chaque scénario : (question, réponses du LLM dans l'ordre, options de l'assistant).
SCENARIOS = {
    "sans_outil": ("Bonjour ?", lambda: [final("Bonjour.")], {}),
    "un_outil": ("Défendre contre Kvaratskhelia ?", lambda: [
        llm(call("search_documents", {"query": "Kvaratskhelia"})), final("Fermer le crochet.")], {}),
    "plusieurs_tours": ("Derniers matchs du PSG ?", lambda: [
        llm(call("resolve_team_id", {"team_name": "PSG", "competition_code": "FL1"}, "r1")),
        llm(call("get_team_matches", {"team_id": 524, "limit": 5, "competition_code": None}, "m1")),
        final("PSG 2-0 OM.")], {}),
    "limite_de_tours": ("Kvaratskhelia ?", lambda: [
        llm(call("search_documents", {"query": f"query {turn}"}, f"s{turn}")) for turn in range(MAX_TURNS)], {}),
    "outils_refuses": ("Classement ?", lambda: [
        llm(call("delete_database", {}, "x1"), call("get_league_standings", "{pas du json", "x2"),
            call("get_team_matches", {"team_id": 999, "limit": 5, "competition_code": None}, "x3")),
        final("Voici le classement.")], {}),
    "limite_recherches": ("Kvaratskhelia ?", lambda: [
        llm(*[call("search_documents", {"query": f"query {index}"}, f"s{index}") for index in range(3)]),
        final("Fermer le crochet.")], {}),
    "relecture": ("Défendre contre Kvaratskhelia ?", lambda: [
        llm(call("search_documents", {"query": "Kvaratskhelia"})), final("Fermer le crochet. Et le provoquer."),
        llm(text=json.dumps({"answer": "Fermer le crochet.", "removed": ["Et le provoquer."]}))], {"verify": True}),
    "relecture_sans_donnees": ("Bonjour ?", lambda: [final("Bonjour.")], {"verify": True}),
    "groq_limite_de_debit": ("Bonjour ?", lambda: [groq_error(groq.RateLimitError, 429)], {}),
    "groq_tool_use_failed_dernier_tour": ("Kvaratskhelia ?", lambda: [
        *[llm(call("search_documents", {"query": f"query {turn}"}, f"s{turn}")) for turn in range(MAX_TURNS - 1)],
        groq_error(groq.BadRequestError, 400, "tool_use_failed")], {}),
    "reponse_incomplete": ("Bonjour ?", lambda: [llm(NS(type="message"), text="Bon", status="incomplete")], {}),
}


class EngineTestCase(unittest.TestCase):
    def setUp(self):
        for patcher in (patch("socket.socket.connect", local_connect_only),
                        patch("rag_index.get_encoder", side_effect=AssertionError("E5 chargé"))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def make(self, engine_class, replies, **options):
        """Assistant d'un moteur ; client LLM et outils simulés, mêmes objets pour les deux moteurs."""
        client = Mock()
        client.responses.create.side_effect = replies
        assistant = engine_class(client, model="m", provider="groq", **{"verify": False, **options})
        tools = {"search_documents": Mock(return_value=PASSAGES), "resolve_team_id": Mock(return_value=RESOLVED),
                 "get_team_matches": Mock(return_value=MATCHES),
                 "get_league_standings": Mock(return_value={"standings": [{"teams": [{"name": "FC"}]}]})}
        assistant.allowed_tools.update(tools)
        return assistant, client, tools

    def play(self, engine_class, name):
        """Joue un scénario ; renvoie ce qui doit être identique entre les moteurs."""
        question, replies, options = SCENARIOS[name]
        assistant, client, tools = self.make(engine_class, replies(), **options)
        try:
            answer, error = assistant.ask(question), None
        except AgentError as raised:
            answer, error = None, (str(raised), raised.code)
        run = assistant.last_run.to_dict()
        return {"answer": answer, "error": error, "outcome": run["outcome"], "error_code": run["error_code"],
                "tools": [(call["name"], call["arguments"], call["ok"], call.get("reason")) for call in run["tool_calls"]],
                "tool_turns": [call["turn"] for call in run["tool_calls"]],
                "llm_turns": [(call["turn"], call.get("role")) for call in run["llm_calls"]],
                "llm_requests": [request.kwargs for request in client.responses.create.call_args_list],
                "executed": {name: [entry.kwargs for entry in tool.call_args_list] for name, tool in tools.items()},
                "history": assistant.history, "known_teams": assistant.known_teams,
                "verification": run.get("verification")}


class GraphScenarioTests(EngineTestCase):
    def test_no_tool(self):
        result = self.play(GraphAssistant, "sans_outil")
        self.assertEqual((result["answer"], result["outcome"], result["tools"]), ("Bonjour.", "answer", []))

    def test_one_tool_then_answer(self):
        result = self.play(GraphAssistant, "un_outil")
        self.assertEqual(result["answer"], "Fermer le crochet.")
        self.assertEqual(result["tools"], [("search_documents", {"query": "Kvaratskhelia"}, True, None)])

    def test_several_turns_and_known_team(self):
        result = self.play(GraphAssistant, "plusieurs_tours")
        self.assertEqual([tool[0] for tool in result["tools"]], ["resolve_team_id", "get_team_matches"])
        self.assertEqual(result["tool_turns"], [1, 2])
        self.assertEqual(result["known_teams"], {524: "Paris Saint-Germain FC"})
        self.assertEqual(result["answer"], "PSG 2-0 OM.")

    def test_turn_limit(self):
        result = self.play(GraphAssistant, "limite_de_tours")
        self.assertEqual(result["outcome"], "turn_limit")
        self.assertIn(f"Limite de {MAX_TURNS} étapes atteinte", result["answer"])
        self.assertEqual(len(result["llm_turns"]), MAX_TURNS)
        self.assertEqual(result["llm_requests"][-1]["tool_choice"], "none")  # Dernier tour sans outil.
        # Recherches 1 et 2 exécutées, 3 et 4 refusées ; la cinquième demande n'est pas exécutée.
        self.assertEqual([tool[2] for tool in result["tools"]], [True, True, False, False])

    def test_refused_tools_and_invalid_arguments(self):
        result = self.play(GraphAssistant, "outils_refuses")
        self.assertEqual([tool[2] for tool in result["tools"]], [False, False, False])
        self.assertIn("ID non vérifié", result["tools"][2][3])
        self.assertEqual(result["executed"]["get_team_matches"], [])
        self.assertEqual((result["answer"], result["outcome"]), (NO_DATA, "no_data"))

    def test_document_search_limit(self):
        result = self.play(GraphAssistant, "limite_recherches")
        self.assertEqual([tool[3] for tool in result["tools"]], [None, None, DOCUMENT_SEARCH_LIMIT_ERROR])
        self.assertEqual(len(result["executed"]["search_documents"]), 2)

    def test_verification_on_and_off(self):
        result = self.play(GraphAssistant, "relecture")
        self.assertEqual(result["answer"], "Fermer le crochet.")
        self.assertEqual(result["verification"]["status"], "modified")
        self.assertEqual(result["llm_turns"][-1], (None, "verification"))
        self.assertEqual(result["history"][-1], {"role": "assistant", "content": "Fermer le crochet."})
        self.assertIsNone(self.play(GraphAssistant, "un_outil")["verification"])
        # Relecture active mais aucune donnée d'outil : pas d'appel de relecture.
        self.assertIsNone(self.play(GraphAssistant, "relecture_sans_donnees")["verification"])

    def test_groq_errors(self):
        result = self.play(GraphAssistant, "groq_limite_de_debit")
        self.assertEqual(result["error"][1], "groq_rate_limit")
        self.assertNotIn("secret-never-display", result["error"][0])
        self.assertEqual(result["history"], [])  # Rien n'est mémorisé après une erreur.
        result = self.play(GraphAssistant, "groq_tool_use_failed_dernier_tour")
        self.assertEqual((result["outcome"], result["error_code"]), ("turn_limit", "tool_use_failed"))

    def test_empty_question(self):
        assistant, _, _ = self.make(GraphAssistant, [])
        with self.assertRaises(AgentError) as raised:
            assistant.ask("   ")
        self.assertEqual(raised.exception.code, "empty_question")
        self.assertEqual(assistant.last_run.to_dict()["engine"], "langgraph")

    def test_session_history_used_in_next_question(self):
        assistant, client, _ = self.make(GraphAssistant, [final("Réponse 1."), final("Réponse 2.")])
        assistant.ask("Question 1 ?")
        assistant.ask("Question 2 ?")
        sent = client.responses.create.call_args.kwargs["input"]
        self.assertEqual(sent, [{"role": "user", "content": "Question 1 ?"},
                                {"role": "assistant", "content": "Réponse 1."},
                                {"role": "user", "content": "Question 2 ?"}])

    def test_engine_logged_only_for_langgraph(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "agent_runs.jsonl"
            for engine_class in (FootballAssistant, GraphAssistant):
                assistant, _, _ = self.make(engine_class, [final("Bonjour.")])
                assistant.log_path = log
                assistant.ask("Bonjour ?")
            loop_row, graph_row = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertNotIn("engine", loop_row)  # Lignes de la boucle identiques à avant.
        self.assertEqual(graph_row["engine"], "langgraph")


class EquivalenceTests(EngineTestCase):
    def test_same_tools_order_and_answer_for_every_scenario(self):
        """Mêmes réponses simulées : mêmes requêtes au LLM, mêmes outils, même réponse, même journal."""
        for name in SCENARIOS:
            with self.subTest(scenario=name):
                self.assertEqual(self.play(FootballAssistant, name), self.play(GraphAssistant, name))


class GraphExportAndWiringTests(EngineTestCase):
    def test_mermaid_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "GRAPH_AGENT.md"
            mermaid = graph_agent.export_mermaid(path)
            text = path.read_text(encoding="utf-8")
        self.assertIn("```mermaid", text)
        for edge in ("__start__ --> llm", "tools --> llm", "verify --> __end__"):
            self.assertIn(edge, mermaid)
        for target in ("tools", "verify", "__end__"):
            self.assertIn(f"llm -.-> {target}", mermaid)

    def test_create_assistant_engine(self):
        with patch("agent.load_dotenv"), patch.dict("os.environ", {"GROQ_API_KEY": "fake-test-key"}), \
                patch("agent.GroqBackend"):
            self.assertIsInstance(agent.create_assistant("groq", engine="langgraph"), GraphAssistant)
            self.assertNotIsInstance(agent.create_assistant("groq"), GraphAssistant)
            with self.assertRaises(AgentError):
                agent.create_assistant("groq", engine="autre")

    def test_cli_engine_option(self):
        for argv, expected in ((["--engine", "langgraph"], {"engine": "langgraph"}), ([], {})):
            with self.subTest(argv=argv), patch("agent.create_assistant") as create, \
                    patch("builtins.input", side_effect=EOFError), \
                    patch("sys.argv", ["agent.py", "--no-log", *argv]), contextlib.redirect_stdout(io.StringIO()):
                agent.main()
            self.assertEqual(create.call_args.kwargs, {"debug": False, "log_path": None, **expected})


class E2EEngineTests(EngineTestCase):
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
        cases = ((False, False, "loop", "e2e_results.jsonl"), (True, True, "loop", "e2e_results_rerank_verify.jsonl"),
                 (False, False, "langgraph", "e2e_results_langgraph.jsonl"),
                 (False, True, "langgraph", "e2e_results_langgraph_rerank.jsonl"),
                 (True, True, "langgraph", "e2e_results_langgraph_rerank_verify.jsonl"))
        for verify, rerank, engine, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(e2e_evaluation.variant_file("e2e_results.jsonl", verify, rerank, engine), expected)

    def test_langgraph_run_written_apart(self):
        def factory():
            return self.make(GraphAssistant, [llm(call("search_documents", {"query": "q"})), final("Réponse.")])[0]
        with contextlib.redirect_stdout(io.StringIO()):
            e2e_evaluation.main(["--sleep", "0", "--engine", "langgraph", "--rerank"], root=self.root, factory=factory)
        names = sorted(path.name for path in self.eval_dir.iterdir() if path.name != "retrieval_questions.json")
        self.assertEqual(names, ["E2E_EVALUATION_langgraph_rerank.md", "e2e_grades_langgraph_rerank.csv",
                                 "e2e_grading_langgraph_rerank.md", "e2e_results_langgraph_rerank.jsonl"])
        row = json.loads((self.eval_dir / "e2e_results_langgraph_rerank.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(row["engine"], "langgraph")
        report = (self.eval_dir / "E2E_EVALUATION_langgraph_rerank.md").read_text(encoding="utf-8")
        self.assertIn("Modèles : groq / m + LangGraph.", report)

    def test_default_factory_passes_engine_only_when_asked(self):
        for argv, expected in ((["--engine", "langgraph", "--rerank"],
                                {"verify": False, "rerank": True, "engine": "langgraph"}), ([], {"verify": False})):
            with self.subTest(argv=argv), \
                    patch("e2e_evaluation.create_assistant", side_effect=AgentError("stop")) as create, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                e2e_evaluation.main([*argv, "--only", "Q01", "--sleep", "0"], root=self.root)
            self.assertEqual(create.call_args.kwargs, expected)


class ApiEngineTests(EngineTestCase):
    def setUp(self):
        super().setUp()
        patcher = patch.dict(api._sessions, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.clients = []

        def create(**options):
            engine_class = GraphAssistant if options.get("engine") == "langgraph" else FootballAssistant
            assistant, client, _ = self.make(engine_class, [final(f"R{len(self.clients) + 1}.")],
                                             rerank=options["rerank"], verify=options["verify"])
            self.clients.append(client)
            return assistant
        patcher = patch("api.create_assistant", side_effect=create)
        self.create = patcher.start()
        self.addCleanup(patcher.stop)
        self.http = TestClient(api.app)

    def test_engine_field(self):
        response = self.http.post("/ask", json={"question": "Bonjour ?", "engine": "langgraph"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.create.call_args.kwargs["engine"], "langgraph")
        self.assertEqual(self.http.post("/ask", json={"question": "Bonjour ?", "engine": "autre"}).status_code, 422)
        self.http.post("/ask", json={"question": "Bonjour ?"})
        self.assertNotIn("engine", self.create.call_args.kwargs)  # Défaut : boucle, appel inchangé.

    def test_switching_engine_keeps_session_history(self):
        self.http.post("/ask", json={"question": "Question 1 ?", "session_id": "s"})
        response = self.http.post("/ask", json={"question": "Question 2 ?", "session_id": "s", "engine": "langgraph"})
        self.assertEqual(response.json()["answer"], "R2.")
        assistant = api._sessions["s"][0]
        self.assertIsInstance(assistant, GraphAssistant)
        sent = self.clients[1].responses.create.call_args.kwargs["input"]
        self.assertEqual(sent[:2], [{"role": "user", "content": "Question 1 ?"},
                                    {"role": "assistant", "content": "R1."}])


if __name__ == "__main__":
    unittest.main()
