"""Outil search_documents : rag_index, LLM et API remplacés par des mocks, sans réseau."""

import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from agent import (DOCUMENT_INDEX_ERROR, DOCUMENT_SEARCH_LIMIT_ERROR, DOCUMENT_TEXT_LIMIT, FootballAssistant, INSTRUCTIONS, NO_DATA,
                   NO_DOCUMENT_DATA, QUERY_MAX_LENGTH, TOOLS, execute_tool, search_documents)
from football_api import FootballAPIError, FootballQuotaError
from groq_backend import GroqBackend

PROJECT = Path(__file__).resolve().parent.parent
QUERY = '{"query": "Vitinha pressing"}'
PASSAGES = {"passages": [{"chunk_id": "c1", "document": "Doc fictif", "source": "UEFA",
                          "section": "Midfield", "pages": "p. 12", "text": "Texte fictif."}]}
STANDINGS = {"competition": "PL", "standings": [{"group": None, "teams": [
    {"name": "FC Fictif", "position": 1, "points": 12}]}]}
MATCHES = {"team_id": 101, "matches": [{"date": "2026-10-20T18:00:00Z"}]}


class FakeRetrievalError(ValueError):
    pass


def chunk(**changes):
    return {"score": 0.9876, "chunk_id": "c1", "document_id": "doc", "title": "Doc fictif",
            "source": "UEFA", "url": "https://example.test/doc", "access_level": "public",
            "section": "Midfield", "page_start": 12, "page_end": 13, "pages": [12, 13],
            "text": "Texte fictif.", **changes}


def fake_rag(search):
    """Module rag_index simulé : ni FAISS ni E5 ne sont chargés."""
    return patch.dict(sys.modules, {"rag_index": NS(search=search, RetrievalError=FakeRetrievalError)})


def tool_call(name, arguments, call_id):
    return NS(type="function_call", name=name, arguments=json.dumps(arguments), call_id=call_id)


def search_call(call_id="doc_1"):
    return tool_call("search_documents", {"query": "Vitinha pressing"}, call_id)


def llm(*calls, text="Réponse simulée"):
    return NS(output=list(calls), output_text=text, status="completed")


def tool_outputs(client):
    sent = client.responses.create.call_args.kwargs["input"]
    return {item["call_id"]: json.loads(item["output"]) for item in sent
            if isinstance(item, dict) and item.get("type") == "function_call_output"}


class SearchDocumentsToolTests(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        self.search = Mock(return_value=[chunk()])

    def run_tool(self, arguments=QUERY):
        with fake_rag(self.search):
            return execute_tool("search_documents", arguments, {"search_documents": search_documents})

    def test_strict_schema(self):
        schema = next(tool for tool in TOOLS if tool["name"] == "search_documents")
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["parameters"]["properties"], {"query": {"type": "string"}})
        self.assertEqual(schema["parameters"]["required"], ["query"])
        self.assertFalse(schema["parameters"]["additionalProperties"])

    def test_valid_call_metadata_without_score(self):
        result = self.run_tool('{"query": "  Vitinha pressing  "}')
        self.assertEqual(result, {"ok": True, "data": {"passages": [{
            "chunk_id": "c1", "document": "Doc fictif", "source": "UEFA", "section": "Midfield",
            "pages": "p. 12-13", "text": "Texte fictif."}]}})
        self.search.assert_called_once_with(PROJECT, "Vitinha pressing", top_k=5)
        self.assertNotIn("score", json.dumps(result))
        self.assertNotIn("0.9876", json.dumps(result))

    def test_text_truncated(self):
        self.search.return_value = [chunk(text="a" * (DOCUMENT_TEXT_LIMIT + 500))]
        text = self.run_tool()["data"]["passages"][0]["text"]
        self.assertEqual(text, "a" * DOCUMENT_TEXT_LIMIT + "…")

    def test_short_text_not_marked_as_truncated(self):
        self.search.return_value = [chunk(text="a" * DOCUMENT_TEXT_LIMIT)]
        self.assertEqual(self.run_tool()["data"]["passages"][0]["text"], "a" * DOCUMENT_TEXT_LIMIT)

    def test_pages_readable_or_null(self):
        self.search.return_value = [chunk(page_start=7, page_end=7, pages=[7]),
                                    chunk(page_start=None, page_end=None, pages=[])]
        passages = self.run_tool()["data"]["passages"]
        self.assertEqual([passage["pages"] for passage in passages], ["p. 7", None])

    def test_invalid_arguments_never_search(self):
        for arguments in ("invalid", "[]", "{}", '{"query": ""}', '{"query": "   "}', '{"query": "ab"}',
                          '{"query": 42}', '{"query": null}',
                          json.dumps({"query": "a" * (QUERY_MAX_LENGTH + 1)}),
                          '{"query": "Vitinha", "top_k": 50}'):
            with self.subTest(arguments=arguments[:40]):
                self.assertFalse(self.run_tool(arguments)["ok"])
        self.search.assert_not_called()

    def test_length_limits_accepted(self):
        for query in ("PSG", "a" * QUERY_MAX_LENGTH):
            with self.subTest(length=len(query)):
                self.assertTrue(self.run_tool(json.dumps({"query": query}))["ok"])

    def test_index_errors_become_clean_error(self):
        for error in (FakeRetrievalError("D:/secret/rag_store corrompu"), OSError("D:/secret/rag_store")):
            with self.subTest(error=type(error).__name__):
                self.search.side_effect = error
                self.assertEqual(self.run_tool(), {"ok": False, "error": DOCUMENT_INDEX_ERROR})

    def test_missing_dependency_becomes_clean_error(self):
        with patch.dict(sys.modules, {"rag_index": None}):
            result = execute_tool("search_documents", QUERY, {"search_documents": search_documents})
        self.assertEqual(result, {"ok": False, "error": DOCUMENT_INDEX_ERROR})

    def test_unexpected_error_hidden_and_not_labelled_football(self):
        self.search.side_effect = RuntimeError("secret-never-display")
        self.assertEqual(self.run_tool(), {"ok": False, "error": "Échec de l'outil documentaire."})

    def test_tool_not_in_whitelist_refused(self):
        self.assertFalse(execute_tool("search_documents", QUERY, {})["ok"])

    def test_importing_agent_does_not_load_rag_index(self):
        code = ("import sys, agent; "
                "print([m for m in ('rag_index', 'faiss', 'sentence_transformers') if m in sys.modules])")
        done = subprocess.run([sys.executable, "-c", code], cwd=PROJECT, capture_output=True,
                              text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), "[]")


class DocumentInstructionsTests(unittest.TestCase):
    """Vérifie la présence des règles dans le prompt, pas le comportement d'un vrai modèle."""

    def assert_rule(self, *fragments):
        text = " ".join(INSTRUCTIONS.split())  # Insensible aux retours à la ligne du prompt.
        for fragment in fragments:
            self.assertIn(fragment, text)

    def test_search_required_before_declaring_absence(self):
        self.assert_rule("Avant de dire qu'une information est absente des documents, appelle search_documents",
                         "sauf si des passages pertinents pour cette même question ont déjà été obtenus")

    def test_api_scope_excludes_salaries_contracts_and_personal_data(self):
        self.assert_rule("ne fournissent que des classements, des matchs et des identifiants de clubs",
                         "ni salaires, ni contrats, ni données personnelles")

    def test_figures_and_comparisons_kept_exact(self):
        self.assert_rule("Reprends les chiffres, les classements et les comparaisons exactement comme dans les passages",
                         "sans rien ajouter", "en cas de doute, cite la formulation d'origine")

    def test_citation_without_chunk_id(self):
        self.assert_rule("cite le document (titre lisible), la section et la page si elle existe, jamais le chunk_id")

    def test_resolution_uses_country_competition(self):
        self.assert_rule("avec la compétition du pays du club quand elle est évidente",
                         "PSG et clubs français FL1", "clubs espagnols PD",
                         "tu peux réessayer une fois resolve_team_id dans une autre compétition")

    def test_matches_competition_rules(self):
        self.assert_rule("passe competition_code=null et écris « toutes compétitions confondues »",
                         "Pour « en championnat », passe le championnat national du club",
                         "Pour une compétition nommée, passe son code")

    def test_documents_and_resolution_same_turn_rule_kept(self):
        self.assert_rule("dans le même tour si possible : par exemple search_documents et resolve_team_id au premier tour")

    def test_rules_sent_to_model(self):
        client = Mock()
        client.responses.create.return_value = llm()
        FootballAssistant(client).ask("Question ?")
        self.assertIn("jamais le chunk_id", client.responses.create.call_args.kwargs["instructions"])


class SearchDocumentsAgentTests(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        self.client = Mock()
        self.assistant = FootballAssistant(self.client, standings_tool=Mock(return_value=STANDINGS))
        self.documents = Mock(return_value=PASSAGES)
        self.resolve = Mock(return_value={"status": "resolved", "team_id": 101, "team_name": "FC Fictif"})
        self.matches = Mock(return_value=MATCHES)
        self.assistant.allowed_tools.update(search_documents=self.documents, resolve_team_id=self.resolve,
                                            get_team_matches=self.matches)

    def script(self, *responses):
        self.client.responses.create.side_effect = list(responses)

    def test_tool_proposed_to_agent(self):
        self.assertIs(FootballAssistant(Mock()).allowed_tools["search_documents"], search_documents)

    def test_mixed_question_sequential_in_four_turns(self):
        """Le cas réel qui échouait avec 3 tours : un outil par tour, puis la synthèse."""
        self.script(
            llm(tool_call("resolve_team_id", {"team_name": "PSG", "competition_code": "FL1"}, "res_1")),
            llm(search_call()),
            llm(tool_call("get_team_matches", {"team_id": 101, "limit": 3, "competition_code": None}, "match_1")),
            llm(text="Synthèse mixte"))
        self.assertEqual(self.assistant.ask("Décris le jeu de Vitinha et donne les 3 derniers matchs du PSG"), "Synthèse mixte")
        calls = self.client.responses.create.call_args_list
        self.assertEqual([call.kwargs["tool_choice"] for call in calls], ["auto"] * 4)
        self.resolve.assert_called_once_with(team_name="PSG", competition_code="FL1")
        self.documents.assert_called_once_with(query="Vitinha pressing")
        self.matches.assert_called_once_with(team_id=101, limit=3, competition_code=None)
        self.assertTrue(all(result["ok"] for result in tool_outputs(self.client).values()))

    def test_mixed_question_in_three_turns(self):
        self.script(
            llm(search_call(), tool_call("resolve_team_id", {"team_name": "FC Fictif", "competition_code": "FL1"}, "res_1")),
            llm(tool_call("get_team_matches", {"team_id": 101, "limit": 5}, "match_1")),
            llm(text="Synthèse mixte"))
        self.assertEqual(self.assistant.ask("Le jeu de Vitinha et les derniers matchs du PSG ?"), "Synthèse mixte")
        self.assertEqual(self.client.responses.create.call_count, 3)
        self.documents.assert_called_once_with(query="Vitinha pressing")
        self.resolve.assert_called_once_with(team_name="FC Fictif", competition_code="FL1")
        self.matches.assert_called_once_with(team_id=101, limit=5)
        outputs = tool_outputs(self.client)
        self.assertEqual(set(outputs), {"doc_1", "res_1", "match_1"})
        self.assertTrue(all(result["ok"] for result in outputs.values()))

    def test_empty_result_only_documents_forces_abstention(self):
        """{"passages": []} : ok=False, has_data reste faux, la réponse du modèle est remplacée."""
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call()), llm(text="Réponse inventée"))
        self.assertEqual(self.assistant.ask("Question ?"), NO_DOCUMENT_DATA)
        self.assertFalse(tool_outputs(self.client)["doc_1"]["ok"])
        self.assertEqual(self.assistant.history[-1], {"role": "assistant", "content": NO_DOCUMENT_DATA})

    def test_index_error_only_documents_forces_abstention(self):
        with fake_rag(Mock(side_effect=FakeRetrievalError("secret-never-display"))):
            self.assistant.allowed_tools["search_documents"] = search_documents
            self.script(llm(search_call()), llm(text="Réponse inventée"))
            self.assertEqual(self.assistant.ask("Question ?"), NO_DOCUMENT_DATA)
        self.assertEqual(tool_outputs(self.client)["doc_1"], {"ok": False, "error": DOCUMENT_INDEX_ERROR})
        self.assertNotIn("secret-never-display", str(self.client.responses.create.call_args))

    def test_invalid_query_only_documents_forces_abstention(self):
        self.script(llm(tool_call("search_documents", {"query": ""}, "doc_1")), llm(text="Réponse inventée"))
        self.assertEqual(self.assistant.ask("Question ?"), NO_DOCUMENT_DATA)
        self.documents.assert_not_called()

    def test_passages_returned_leave_abstention_to_model(self):
        """Sans seuil de score, un passage hors sujet donne ok=True : pas de filet Python."""
        self.script(llm(search_call()), llm(text="Réponse du modèle, vraie ou non"))
        self.assertEqual(self.assistant.ask("Salaire ?"), "Réponse du modèle, vraie ou non")

    def test_empty_documents_with_football_data_keeps_answer(self):
        self.documents.return_value = {"passages": []}
        self.script(llm(search_call(), tool_call("get_league_standings", {"competition_code": "PL"}, "std_1")),
                    llm(text="Classement seul"))
        self.assertEqual(self.assistant.ask("Question ?"), "Classement seul")

    def test_documents_with_football_error_keeps_answer_and_sends_error(self):
        """Partie documentaire valable : pas de NO_DATA, l'erreur API reste visible du modèle."""
        self.assistant.allowed_tools["get_league_standings"] = Mock(side_effect=FootballAPIError("secret"))
        self.script(llm(search_call(), tool_call("get_league_standings", {"competition_code": "PL"}, "std_1")),
                    llm(text="Partie documentaire ; classement indisponible"))
        self.assertEqual(self.assistant.ask("Question ?"), "Partie documentaire ; classement indisponible")
        self.assertFalse(tool_outputs(self.client)["std_1"]["ok"])

    def test_documents_and_football_all_failing_gives_no_data(self):
        self.documents.return_value = {"passages": []}
        self.assistant.allowed_tools["get_league_standings"] = Mock(side_effect=FootballAPIError("secret"))
        self.script(llm(search_call(), tool_call("get_league_standings", {"competition_code": "PL"}, "std_1")),
                    llm(text="Réponse inventée"))
        self.assertEqual(self.assistant.ask("Question ?"), NO_DATA)

    def test_football_failure_alone_still_gives_no_data(self):
        self.assistant.allowed_tools["get_league_standings"] = Mock(side_effect=FootballAPIError("secret"))
        self.script(llm(tool_call("get_league_standings", {"competition_code": "PL"}, "std_1")),
                    llm(text="Réponse inventée"))
        self.assertEqual(self.assistant.ask("Classement ?"), NO_DATA)

    def test_quota_blocks_football_but_not_documents(self):
        standings = Mock(side_effect=FootballQuotaError("quota"))
        self.assistant.allowed_tools["get_league_standings"] = standings
        self.script(
            llm(tool_call("get_league_standings", {"competition_code": "PL"}, "std_1"),
                tool_call("resolve_team_id", {"team_name": "FC Fictif", "competition_code": "PL"}, "res_1"),
                search_call()),
            llm(text="Partie documentaire seule"))
        self.assertEqual(self.assistant.ask("Question ?"), "Partie documentaire seule")
        self.resolve.assert_not_called()
        self.documents.assert_called_once_with(query="Vitinha pressing")
        self.assertTrue(tool_outputs(self.client)["doc_1"]["ok"])

    def test_call_limit_also_applies_to_documents(self):
        self.script(llm(*(search_call(f"doc_{i}") for i in range(7))), llm())
        self.assistant.ask("Question ?")
        self.assertEqual(self.documents.call_count, 2)  # MAX_DOCUMENT_SEARCHES, plus strict que le plafond par tour.
        outputs = tool_outputs(self.client)
        self.assertEqual(outputs["doc_2"]["error"], DOCUMENT_SEARCH_LIMIT_ERROR)
        self.assertEqual(outputs["doc_6"]["error"], "Limite d'appels d'outils atteinte.")

    def debug_trace(self, arguments):
        self.assistant.debug = True
        self.script(llm(tool_call("search_documents", arguments, "doc_1")), llm())
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assistant.ask("Question ?")
        return trace.getvalue()

    def test_debug_shows_valid_query(self):
        trace = self.debug_trace({"query": "Vitinha pressing été"})
        self.assertIn('Outil demandé : search_documents ; arguments non sensibles : {"query": "Vitinha pressing été"}', trace)

    def test_debug_masks_api_key_inside_query(self):
        with patch.dict("os.environ", {"GROQ_API_KEY": "fake-groq-secret"}):
            trace = self.debug_trace({"query": "pressing fake-groq-secret"})
        self.assertIn("pressing [masqué]", trace)
        self.assertNotIn("fake-groq-secret", trace)

    def test_debug_hides_invalid_arguments(self):
        for arguments in ({"query": "x" * 400}, {"query": ["secret-brut"]}, {"autre": "secret-brut"}):
            with self.subTest(arguments=str(arguments)[:30]):
                trace = self.debug_trace(arguments)
                self.assertIn("[arguments invalides ou masqués]", trace)
                self.assertNotIn("secret-brut", trace)
                self.assertNotIn("xxx", trace)

    def test_e5_model_loaded_once_across_searches(self):
        """Vrai rag_index, faux modèle : plusieurs recherches, une seule construction."""
        import faiss
        import numpy as np
        import rag_index

        index = faiss.IndexFlatIP(2)
        index.add(np.array([[1.0, 0.0]], dtype=np.float32))
        model = Mock(max_seq_length=512)
        model.tokenizer.return_value = {"input_ids": [1, 2]}
        model.encode.return_value = np.array([[1.0, 0.0]], dtype=np.float32)
        constructor = Mock(return_value=model)
        with patch.dict(rag_index._ENCODERS, clear=True), \
             patch.dict(sys.modules, {"sentence_transformers": NS(SentenceTransformer=constructor)}), \
             patch("rag_index.load_index", return_value=(index, [chunk()], {"model": rag_index.MODEL_NAME})):
            for query in ("Vitinha pressing", "PSG midfield", "set plays"):
                self.assertEqual(search_documents(query)["passages"][0]["chunk_id"], "c1")
        constructor.assert_called_once()
        self.assertEqual(model.encode.call_count, 3)

    def test_groq_backend_translates_tool_without_change(self):
        sdk = Mock()
        sdk.chat.completions.create.side_effect = [
            NS(choices=[NS(finish_reason="tool_calls", message=NS(content=None, tool_calls=[NS(
                id="doc_1", function=NS(name="search_documents", arguments=QUERY))]))]),
            NS(choices=[NS(finish_reason="stop", message=NS(content="Selon l'UEFA", tool_calls=None))])]
        assistant = FootballAssistant(GroqBackend("unused", client=sdk), "test-model")
        assistant.allowed_tools["search_documents"] = self.documents
        self.assertEqual(assistant.ask("Vitinha ?"), "Selon l'UEFA")
        self.documents.assert_called_once_with(query="Vitinha pressing")
        requests = sdk.chat.completions.create.call_args_list
        schema = next(tool["function"] for tool in requests[0].kwargs["tools"]
                      if tool["function"]["name"] == "search_documents")
        self.assertEqual(schema["parameters"]["required"], ["query"])
        self.assertNotIn("strict", schema)
        tool_message = requests[1].kwargs["messages"][-1]
        self.assertEqual((tool_message["role"], tool_message["tool_call_id"]), ("tool", "doc_1"))
        self.assertEqual(json.loads(tool_message["content"]), {"ok": True, "data": PASSAGES})


if __name__ == "__main__":
    unittest.main()
