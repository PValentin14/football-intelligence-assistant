"""Interface Streamlit : faux assistant et faux index, aucun appel réseau ni LLM."""

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

from agent import AgentError

PROJECT = Path(__file__).resolve().parent.parent
HAS_STREAMLIT = importlib.util.find_spec("streamlit") is not None
QUESTION = "Pourquoi Vitinha résiste-t-il au pressing ?"
CHUNKS = {"c1": {"chunk_id": "c1", "title": "Technical Report 2025/26", "section": "INTRODUCTION",
                 "page_start": 6, "page_end": 7},
          "c2": {"chunk_id": "c2", "title": "Scouting PSG", "section": "👉 Achraf Hakimi", "page_start": None}}


class FakeRun:
    def __init__(self, data):
        self.data = data

    def to_dict(self):
        return self.data


class FakeAssistant:
    """Mêmes attributs que ceux lus par app.py et _apply_options."""

    def __init__(self, engine="multiagent", error=None):
        self.engine, self.error = engine, error
        self.history, self.known_team_ids, self.known_teams = [], set(), {}
        self.allowed_tools, self.verify, self.rerank, self.last_run = {}, False, False, None
        self.questions = []

    def ask(self, question):
        self.questions.append(question)
        if self.error:
            raise self.error
        self.history.append({"role": "user", "content": question})
        self.last_run = FakeRun({"tool_calls": [{"name": "search_documents", "chunk_ids": ["c1", "c2"]},
                                                {"name": "get_team_matches"}, {"name": "resolve_team_id"}],
                                 "totals": {"latency_ms": 1500.0}, "outcome": "answer"})
        return "Réponse simulée."


@unittest.skipUnless(HAS_STREAMLIT, "streamlit non installé")
class AppTests(unittest.TestCase):
    def setUp(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        self.assistants = []

        def create(**options):
            assistant = FakeAssistant(engine=options.get("engine", "loop"), error=getattr(self, "error", None))
            self.assistants.append(assistant)
            return assistant
        # Préchargement simulé : aucun modèle ni index chargé. Le cache de st.cache_resource
        # vit dans le processus : vidé avant chaque test pour que preload_models() soit rappelée.
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        self.loaders = {}
        for target, kwargs in (("agent.create_assistant", {"side_effect": create}),
                               ("api._chunk_index", {"return_value": CHUNKS}),
                               ("rag_index.get_encoder", {}), ("reranker.get_reranker", {}),
                               ("rag_index.load_index", {})):
            patcher = patch(target, **kwargs)
            self.loaders[target] = patcher.start()
            self.addCleanup(patcher.stop)
        self.app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=60)

    def ask(self, question=QUESTION):
        self.app.chat_input[0].set_value(question).run()
        self.assertFalse(self.app.exception)

    def markdown(self):
        return [block.value for block in self.app.markdown]

    def conversations(self):
        return self.app.session_state["conversations"]

    def test_starts_without_error_and_shows_grouped_examples(self):
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.title[0].value, "⚽ Football Intelligence Assistant")
        for group in ("**📄 Analyse**", "**📡 Données live**", "**🚫 Hors corpus**"):
            self.assertIn(group, self.markdown())
        labels = [button.label for button in self.app.button]
        self.assertIn("Quels sont les points forts de Hakimi ?", labels)
        self.assertIn("Quel est le salaire de Vitinha ?", labels)
        self.assertEqual(self.assistants, [])  # Aucun assistant créé avant la première question.
        # Préchargement appelé une fois, avec la racine du projet, sans avertissement.
        for target in ("rag_index.get_encoder", "reranker.get_reranker", "rag_index.load_index"):
            self.loaders[target].assert_called_once_with(PROJECT)
        self.assertEqual(len(self.app.warning), 0)
        self.app.run()
        self.loaders["rag_index.get_encoder"].assert_called_once()  # Pas rechargé au rerun.

    def test_preload_failure_shows_warning_and_live_questions_still_work(self):
        from rag_index import RetrievalError
        self.loaders["rag_index.get_encoder"].side_effect = RetrievalError("Modèle E5 indisponible.")
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.app.warning), 1)
        self.assertIn("questions sur les documents ne marcheront pas", self.app.warning[0].value)
        self.assertNotIn("E5", self.app.warning[0].value)  # Texte brut de l'erreur jamais affiché.
        self.ask("Quel est le classement de la Ligue 1 ?")
        self.assertIn("Réponse simulée.", self.markdown())

    def test_example_button_asks_question(self):
        self.app.run()
        self.app.button(key="example-Quel est le salaire de Vitinha ?").click().run()
        self.assertEqual(self.assistants[0].questions, ["Quel est le salaire de Vitinha ?"])
        self.assertNotIn("**📄 Analyse**", self.markdown())  # Exemples retirés après la première question.

    def test_answer_shows_tool_badges_and_folded_passages(self):
        self.app.run()
        self.ask()
        texts = self.markdown()
        self.assertIn("Réponse simulée.", texts)
        self.assertIn(":green-badge[📄 Documents] :green-badge[📡 API football] :gray-badge[⏱ 1.5 s]", texts)
        self.assertEqual([expander.label for expander in self.app.expander], ["Passages consultés (2)"])
        # Emoji retiré à l'affichage seulement ; « Document · section · pages ».
        self.assertIn(":gray-badge[Technical Report 2025/26 · INTRODUCTION · p. 6-7]", texts)
        self.assertIn(":gray-badge[Scouting PSG · Achraf Hakimi]", texts)
        self.assertNotIn("Détails", [expander.label for expander in self.app.expander])
        self.assertEqual(CHUNKS["c2"]["section"], "👉 Achraf Hakimi")
        assistant = self.assistants[0]
        self.assertEqual((assistant.engine, assistant.rerank, assistant.verify), ("multiagent", True, False))

    def test_agent_error_shown_without_crash(self):
        self.error = AgentError("Limite de débit Groq atteinte. Réessayez plus tard.", "groq_rate_limit")
        self.app.run()
        self.ask()
        self.assertEqual([error.value for error in self.app.error],
                         ["Limite de débit Groq atteinte. Réessayez plus tard."])

    def test_missing_key_message(self):
        self.error = AgentError("Configurez GROQ_API_KEY dans .env pour le mode Groq.")
        self.app.run()
        self.ask()
        self.assertIn("Clé GROQ_API_KEY manquante", self.app.error[0].value)

    def test_engine_change_keeps_history_of_active_conversation(self):
        self.app.run()
        self.ask()
        self.app.sidebar.selectbox[0].set_value("loop").run()
        self.ask("Et ses points faibles ?")
        first, second = self.assistants
        self.assertEqual(second.engine, "loop")
        self.assertIs(second.history, first.history)  # Transmis comme dans _assistant_for().
        self.assertEqual(len(self.conversations()), 1)
        self.assertEqual(len(self.conversations()[0]["messages"]), 4)

    def test_new_conversation_has_its_own_assistant(self):
        self.app.run()
        self.ask()
        self.app.sidebar.button[0].click().run()  # « Nouvelle conversation »
        self.assertEqual(len(self.conversations()), 2)
        self.assertEqual(self.conversations()[0]["title"], "Pourquoi Vitinha résiste-t-il au pressin…")
        self.assertIn("**📄 Analyse**", self.markdown())  # Écran d'accueil de la nouvelle conversation.
        self.ask("Quel est le classement de la Ligue 1 ?")
        first, second = self.assistants
        self.assertIsNot(first, second)
        self.assertEqual(second.questions, ["Quel est le classement de la Ligue 1 ?"])
        self.assertEqual(self.conversations()[1]["title"], "Quel est le classement de la Ligue 1 ?")
        # Liste : la plus récente en haut, l'active mise en évidence.
        listed = [(button.key, button.proto.type) for button in self.app.sidebar.button][1:3]
        self.assertEqual(listed, [("conversation-2", "primary"), ("conversation-1", "tertiary")])

    def test_new_conversation_not_duplicated_while_empty(self):
        self.app.run()
        self.app.sidebar.button[0].click().run()
        self.assertEqual(len(self.conversations()), 1)

    def test_back_to_previous_conversation_keeps_its_history(self):
        self.app.run()
        self.ask()
        self.app.sidebar.button[0].click().run()
        self.ask("Quel est le classement de la Ligue 1 ?")
        self.app.button(key="conversation-1").click().run()
        self.assertEqual(self.app.session_state["active_id"], 1)
        self.assertIn(QUESTION, self.markdown())
        self.assertNotIn("Quel est le classement de la Ligue 1 ?", self.markdown())
        self.ask("Et ses points faibles ?")
        first, second = self.assistants  # Aucun nouvel assistant : celui de la conversation 1 est repris.
        self.assertEqual(first.questions, [QUESTION, "Et ses points faibles ?"])
        self.assertEqual(second.questions, ["Quel est le classement de la Ligue 1 ?"])

    def test_markdown_export(self):
        import app
        self.app.run()
        self.ask()
        exported = app.conversation_markdown(self.conversations()[0])
        self.assertTrue(exported.startswith("# Pourquoi Vitinha résiste-t-il au pressin…\n"))
        for line in ("## Question 1", QUESTION, "**Réponse :**", "Réponse simulée.", "**Passages consultés :**",
                     "- Technical Report 2025/26 · INTRODUCTION · p. 6-7", "- Scouting PSG · Achraf Hakimi"):
            self.assertIn(line + "\n", exported)
        download = self.app.sidebar.get("download_button")
        self.assertEqual(len(download), 1)


@unittest.skipUnless(HAS_STREAMLIT, "streamlit non installé")
class HelperTests(unittest.TestCase):
    def test_clean_section_and_labels(self):
        import app
        self.assertEqual(app.clean_section("👉 Achraf Hakimi"), "Achraf Hakimi")
        self.assertEqual(app.clean_section("⚽️ Vitinha, central midfielder"), "Vitinha, central midfielder")
        self.assertEqual(app.clean_section("INTRODUCTION"), "INTRODUCTION")
        self.assertIsNone(app.clean_section(None))
        self.assertEqual(app.passage_label({"document": None, "section": None, "pages": None}), "Document")
        self.assertEqual(app.title_for("x" * 60), "x" * 40 + "…")
        self.assertEqual(app.tool_badges(["get_league_standings", "search_documents", "get_team_matches"]),
                         ["📡 API football", "📄 Documents"])

    def test_export_includes_errors(self):
        import app
        conversation = {"title": "T", "messages": [{"role": "user", "content": "Q ?"},
                                                   {"role": "assistant", "error": "Quota atteint."}]}
        self.assertIn("**Erreur :** Quota atteint.\n", app.conversation_markdown(conversation))


if __name__ == "__main__":
    unittest.main()
