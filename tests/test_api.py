"""API FastAPI : LLM et recherche simulés, sans réseau ni modèle."""

import json
import socket
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import httpx
from fastapi.testclient import TestClient
from groq import APIStatusError as GroqAPIStatusError
from groq import RateLimitError as GroqRateLimitError

import api
from agent import AgentError, FootballAssistant

SECRET = "secret-never-display"
PASSAGES = {"passages": [
    {"chunk_id": "c1", "document": "Scouting PSG", "source": "Billy", "section": "Kvara", "pages": None, "text": "t1"},
    {"chunk_id": "c2", "document": "Scouting PSG", "source": "Billy", "section": "Kvara", "pages": None, "text": "t2"},
    {"chunk_id": "c3", "document": "Rapport UEFA", "source": "UEFA", "section": "Set plays", "pages": "p. 3", "text": "t3"},
]}
CHUNKS = [{"chunk_id": "c1", "title": "Scouting PSG", "section": "Kvara", "page_start": None, "page_end": None},
          {"chunk_id": "c2", "title": "Scouting PSG", "section": "Kvara", "page_start": None, "page_end": None},
          {"chunk_id": "c3", "title": "Rapport UEFA", "section": "Set plays", "page_start": 3, "page_end": 4}]


def search_call():
    return NS(type="function_call", name="search_documents", arguments=json.dumps({"query": "Kvaratskhelia"}),
              call_id="d1")


def llm(*items, text=""):
    return NS(output=list(items), output_text=text, status="completed", usage=NS(input_tokens=10, output_tokens=2))


_REAL_CONNECT = socket.socket.connect


def local_connect_only(sock, address):
    """La boucle asyncio de Windows ouvre une paire de sockets locale ; tout autre hôte est refusé."""
    if not (isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}):
        raise AssertionError("Réseau interdit")
    return _REAL_CONNECT(sock, address)


def groq_error(status):
    response = httpx.Response(status, request=httpx.Request("POST", "https://api.groq.test"))
    cls = GroqRateLimitError if status == 429 else GroqAPIStatusError
    return cls(SECRET, response=response, body={"error": {"message": SECRET}})


class ApiTests(unittest.TestCase):
    def setUp(self):
        for blocker in (patch("socket.socket.connect", local_connect_only),
                        patch("rag_index.get_encoder", side_effect=AssertionError("E5 chargé")),
                        patch("reranker.get_reranker", side_effect=AssertionError("reranker chargé"))):
            blocker.start()
            self.addCleanup(blocker.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        chunks_path = Path(folder.name) / "chunks.json"
        chunks_path.write_text(json.dumps(CHUNKS), encoding="utf-8")
        for patcher in (patch.dict(api._sessions, clear=True), patch.dict(api._chunks, clear=True),
                        patch("api.CHUNKS_PATH", chunks_path)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.search = Mock(return_value=PASSAGES)
        patcher = patch("api.search_documents", self.search)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.clients = []
        patcher = patch("api.create_assistant", side_effect=self.make_assistant)
        self.create = patcher.start()
        self.addCleanup(patcher.stop)
        self.http = TestClient(api.app)
        self.replies = []

    def make_assistant(self, **options):
        """Vrai FootballAssistant ; seul le client LLM est simulé, avec les réponses de self.replies."""
        client = Mock()
        client.responses.create.side_effect = lambda **kwargs: self.replies.pop(0)
        self.clients.append(client)
        return FootballAssistant(client, model="m", provider="groq", log_path=None,
                                 rerank=options["rerank"], verify=options["verify"])

    def ask(self, **body):
        return self.http.post("/ask", json={"question": "Comment défendre contre Kvaratskhelia ?", **body})

    def test_health_loads_nothing(self):
        response = self.http.get("/health")
        self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))
        self.create.assert_not_called()

    def test_answer_with_sources_tools_and_latency(self):
        self.replies = [llm(search_call()), llm(NS(type="message"), text="Fermer le crochet.")]
        response = self.ask()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["answer"], "Fermer le crochet.")
        self.assertEqual(data["outcome"], "answer")
        self.assertEqual(data["tools_called"], ["search_documents"])
        # c1 et c2 : même document et même section, une seule source. Pages de c3 lues dans chunks.json.
        self.assertEqual(data["sources"], [{"document": "Scouting PSG", "section": "Kvara", "pages": None},
                                           {"document": "Rapport UEFA", "section": "Set plays", "pages": "p. 3-4"}])
        self.assertIsInstance(data["latency_ms"], float)
        self.assertEqual(set(data), {"answer", "outcome", "sources", "tools_called", "latency_ms"})
        self.assertEqual(self.create.call_args.kwargs, {"log_path": api.LOG_PATH, "rerank": False, "verify": False})
        self.assertEqual(self.search.call_args.kwargs, {"query": "Kvaratskhelia"})

    def test_answer_without_tools(self):
        self.replies = [llm(NS(type="message"), text="Bonjour.")]
        data = self.ask().json()
        self.assertEqual((data["answer"], data["sources"], data["tools_called"]), ("Bonjour.", [], []))

    def test_question_validation_gives_422(self):
        for body in ({"question": "ab"}, {"question": "   ab   "}, {"question": "x" * 501}, {},
                     {"question": "Question valide ?", "session_id": ""}, {"question": 12}):
            with self.subTest(body=body):
                self.assertEqual(self.http.post("/ask", json=body).status_code, 422)
        self.create.assert_not_called()

    def test_session_reused_and_history_kept(self):
        self.replies = [llm(NS(type="message"), text="Réponse 1."), llm(NS(type="message"), text="Réponse 2.")]
        self.assertEqual(self.ask(session_id="s1").status_code, 200)
        self.assertEqual(self.ask(question="Et ensuite ?", session_id="s1").status_code, 200)
        self.create.assert_called_once()
        second = self.clients[0].responses.create.call_args.kwargs["input"]
        self.assertEqual(second[:2], [{"role": "user", "content": "Comment défendre contre Kvaratskhelia ?"},
                                      {"role": "assistant", "content": "Réponse 1."}])

    def test_without_session_new_assistant_each_time(self):
        self.replies = [llm(NS(type="message"), text="R1."), llm(NS(type="message"), text="R2.")]
        self.ask()
        self.ask()
        self.assertEqual(self.create.call_count, 2)
        self.assertEqual(len(self.clients[1].responses.create.call_args.kwargs["input"]), 1)  # Aucun historique.

    def test_oldest_session_evicted(self):
        self.replies = [llm(NS(type="message"), text=f"R{i}.") for i in range(4)]
        with patch("api.MAX_SESSIONS", 2):
            for session in ("a", "b", "a", "c"):  # « a » réutilisée : c'est « b » la plus ancienne.
                self.ask(session_id=session)
        self.assertEqual(list(api._sessions), ["a", "c"])

    def test_options_rerank_and_verify_applied_per_request(self):
        self.replies = [llm(search_call()), llm(NS(type="message"), text="R1."),
                        llm(search_call()), llm(NS(type="message"), text="R2.")]
        self.ask(session_id="s", rerank=True)
        self.assertEqual(self.search.call_args.kwargs, {"query": "Kvaratskhelia", "rerank": True})
        self.assertEqual(self.create.call_args.kwargs["rerank"], True)
        self.ask(session_id="s")  # Même session, sans reranker cette fois.
        self.assertEqual(self.search.call_args.kwargs, {"query": "Kvaratskhelia"})
        assistant = api._sessions["s"][0]
        self.assertFalse(assistant.rerank or assistant.verify)

    def test_groq_errors_become_503_without_details(self):
        for status, code in ((429, "groq_rate_limit"), (500, "groq_api")):
            with self.subTest(status=status):
                response = self.ask_raising(groq_error(status))
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["detail"]["code"], code)
                self.assertIn("Groq", response.json()["detail"]["message"])
                self.assertNotIn(SECRET, response.text)

    def ask_raising(self, error, **body):
        def make(**options):
            assistant = self.make_assistant(**options)
            assistant.client.responses.create.side_effect = error
            return assistant
        self.create.side_effect = make
        return self.ask(**body)

    def test_session_history_unchanged_after_503(self):
        self.replies = [llm(NS(type="message"), text="Réponse 1.")]
        self.ask(session_id="s")
        api._sessions["s"][0].client.responses.create.side_effect = groq_error(429)
        self.assertEqual(self.ask(question="Et ensuite ?", session_id="s").status_code, 503)
        self.assertEqual(len(api._sessions["s"][0].history), 2)  # Seul le premier échange est gardé.

    def test_missing_configuration_becomes_503(self):
        self.create.side_effect = AgentError("Configurez GROQ_API_KEY dans .env pour le mode Groq.")
        response = self.ask(session_id="s")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "agent_error")
        self.assertNotIn("s", api._sessions)  # Une session en échec n'est pas gardée.


if __name__ == "__main__":
    unittest.main()
