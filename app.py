"""Interface Streamlit de démonstration : mêmes assistants et mêmes passages que POST /ask.

Lancement : .\\.venv\\Scripts\\python.exe -m streamlit run app.py
Les conversations restent en mémoire de la session du navigateur : rien n'est écrit sur disque.
"""

import re
import unicodedata
from pathlib import Path

import streamlit as st

import rag_index
import reranker
from agent import AgentError, create_assistant
from api import _apply_options, _sources
from rag_index import RetrievalError
from run_logging import LOG_PATH

ROOT = Path(__file__).resolve().parent
GITHUB_URL = "https://github.com/PValentin14/football-intelligence-assistant"
ENGINES = ["loop", "langgraph", "multiagent"]
EXAMPLE_GROUPS = [
    ("📄 Analyse", ["Pourquoi Vitinha résiste-t-il au pressing ?", "Quels sont les points forts de Hakimi ?"]),
    ("📡 Données live", ["Quels sont les 3 derniers matchs du PSG ?", "Quel est le classement de la Ligue 1 ?"]),
    ("🚫 Hors corpus", ["Quel est le salaire de Vitinha ?"]),
]
DOCUMENTS_BADGE, API_BADGE = "📄 Documents", "📡 API football"
TITLE_LENGTH = 40
KEY_MISSING = ("Clé GROQ_API_KEY manquante : ajoute-la dans .env (en local) "
               "ou dans les secrets de l'hébergeur.")
PRELOAD_FAILED = ("Modèles ou index des documents indisponibles : les questions sur les documents "
                  "ne marcheront pas. Les questions sur les données live restent possibles.")


# --- Préchargement ---

@st.cache_resource(show_spinner=False)
def preload_models() -> str | None:
    """Remplit une fois par processus les caches de rag_index (_ENCODERS) et reranker (_RERANKERS).

    load_index() n'a pas de cache : il vérifie seulement que l'index est présent et valide.
    Renvoie None si tout est chargé, sinon le message d'avertissement (mis en cache aussi : pas de
    nouvelle tentative à chaque interaction ; relancer l'app après avoir reconstruit l'index).
    """
    try:
        rag_index.get_encoder(ROOT)
        reranker.get_reranker(ROOT)
        rag_index.load_index(ROOT)
    except RetrievalError:
        return PRELOAD_FAILED
    return None


# --- Conversations (en mémoire de la session) ---

def new_conversation(state) -> dict:
    """Ajoute une conversation vide et la rend active ; réutilise l'active si elle est encore vide."""
    conversations = state.setdefault("conversations", [])
    if conversations and not active_conversation(state)["messages"]:
        return active_conversation(state)
    state["next_id"] = state.get("next_id", 0) + 1
    conversation = {"id": state["next_id"], "title": "Nouvelle conversation", "messages": [], "assistant": None}
    conversations.append(conversation)
    state["active_id"] = conversation["id"]
    return conversation


def active_conversation(state) -> dict:
    return next(item for item in state["conversations"] if item["id"] == state["active_id"])


def select_conversation(state, conversation_id: int) -> None:
    state["active_id"] = conversation_id


def title_for(question: str) -> str:
    question = question.strip()
    return question if len(question) <= TITLE_LENGTH else question[:TITLE_LENGTH].rstrip() + "…"


# --- Agent ---

def assistant_for(conversation: dict, engine: str, rerank: bool):
    """Assistant de la conversation ; nouveau moteur = nouvel assistant, même historique (comme _assistant_for)."""
    previous = conversation["assistant"]
    if previous is not None and getattr(previous, "engine", "loop") == engine:
        return previous
    assistant = create_assistant(log_path=LOG_PATH, rerank=rerank, verify=False, engine=engine)
    if previous is not None:
        assistant.history, assistant.known_team_ids, assistant.known_teams = (
            previous.history, previous.known_team_ids, previous.known_teams)
    conversation["assistant"] = assistant
    return assistant


def error_text(error: AgentError) -> str:
    """Message propre de l'agent ; pour la clé absente, la consigne demandée."""
    if error.code == "agent_error" and "GROQ_API_KEY" in str(error):
        return KEY_MISSING
    return str(error)


def answer(conversation: dict, question: str, engine: str, rerank: bool) -> dict:
    """Pose la question et renvoie le message à afficher, avec passages consultés, outils et latence."""
    try:
        assistant = assistant_for(conversation, engine, rerank)
        _apply_options(assistant, rerank, False)
        text = assistant.ask(question)
        run = assistant.last_run.to_dict()
    except AgentError as error:
        return {"role": "assistant", "error": error_text(error)}
    latency_ms = run["totals"]["latency_ms"]
    # _sources() liste les passages REÇUS par l'agent, pas ceux qu'il a réellement utilisés.
    return {"role": "assistant", "content": text, "passages": _sources(run),
            "tools": list(dict.fromkeys(call["name"] for call in run["tool_calls"])),
            "latency_s": None if latency_ms is None else latency_ms / 1000}


# --- Mise en forme ---

def clean_section(section: str | None) -> str | None:
    """Retire emojis et symboles en tête (« 👉 Achraf Hakimi » -> « Achraf Hakimi »), pour l'affichage seulement."""
    if not section:
        return section
    start = 0
    while start < len(section) and (section[start].isspace()
                                    or unicodedata.category(section[start]) in ("So", "Sk", "Sm", "Mn", "Cf")):
        start += 1
    return section[start:] or section


def passage_label(passage: dict) -> str:
    parts = (passage["document"] or "Document", clean_section(passage["section"]), passage["pages"])
    return " · ".join(part for part in parts if part)


def tool_badges(tools: list[str]) -> list[str]:
    return list(dict.fromkeys(DOCUMENTS_BADGE if name == "search_documents" else API_BADGE for name in tools))


def conversation_markdown(conversation: dict) -> str:
    """Export Markdown de la conversation : questions, réponses et passages consultés."""
    lines = [f"# {conversation['title']}", ""]
    number = 0
    for message in conversation["messages"]:
        if message["role"] == "user":
            number += 1
            lines += [f"## Question {number}", "", message["content"], ""]
        elif "error" in message:
            lines += [f"**Erreur :** {message['error']}", ""]
        else:
            lines += ["**Réponse :**", "", message["content"], ""]
            if message["passages"]:
                lines += ["**Passages consultés :**", ""]
                lines += [f"- {passage_label(passage)}" for passage in message["passages"]] + [""]
    lines.append("_Réponses générées par un LLM : vérifiez les sources._")
    return "\n".join(lines) + "\n"


def show_reply(message: dict) -> None:
    """Réponse, badges des outils et latence, passages repliés ; utilisé aussi pour l'historique."""
    if "error" in message:
        st.error(message["error"])
        return
    st.markdown(message["content"])
    badges = [f":green-badge[{badge}]" for badge in tool_badges(message["tools"])]
    if message["latency_s"] is not None:
        badges.append(f":gray-badge[⏱ {message['latency_s']:.1f} s]")
    if badges:
        st.markdown(" ".join(badges))
    if message["passages"]:
        with st.expander(f"Passages consultés ({len(message['passages'])})"):
            for passage in message["passages"]:
                # Le libellé d'un badge passe par le Markdown : crochets, * et _ échappés.
                st.badge(re.sub(r"([\\`*_\[\]])", r"\\\1", passage_label(passage)), color="gray")


# --- Page ---

def main() -> None:
    st.set_page_config(page_title="Football Intelligence Assistant", page_icon="⚽", layout="wide")
    with st.spinner("Chargement des modèles (une seule fois, ~1 min)…"):
        preload_warning = preload_models()
    if preload_warning:
        st.warning(preload_warning)
    state = st.session_state
    if not state.get("conversations"):
        new_conversation(state)

    with st.sidebar:
        engine = st.selectbox("Moteur", ENGINES, index=ENGINES.index("multiagent"))
        rerank = st.checkbox("Reranker", value=True)
        st.button("Nouvelle conversation", icon=":material/add:", width="stretch",
                  on_click=new_conversation, args=(state,))
        for item in reversed(state["conversations"]):  # La plus récente en haut.
            st.button(item["title"], key=f"conversation-{item['id']}", width="stretch",
                      type="primary" if item["id"] == state["active_id"] else "tertiary",
                      on_click=select_conversation, args=(state, item["id"]))
        conversation = active_conversation(state)
        st.download_button("Télécharger la conversation", conversation_markdown(conversation),
                           file_name=f"conversation-{conversation['id']}.md", mime="text/markdown",
                           on_click="ignore", disabled=not conversation["messages"],
                           icon=":material/download:", width="stretch")
        st.subheader("Comment ça marche")
        st.markdown("- **Agent** : le LLM choisit ses outils (*tool calling*) : classements, matchs, documents.\n"
                    "- **RAG** : passages trouvés avec E5 + FAISS, puis retriés par un reranker.\n"
                    "- **Garde-fous** : réponses tirées des seules sources, abstention sinon, "
                    "nombre de recherches limité.")
        st.markdown(f"[Code source sur GitHub]({GITHUB_URL})")

    st.title("⚽ Football Intelligence Assistant")
    st.write("Posez une question en français : l'assistant combine les données live de football-data.org "
             "et 3 documents d'analyse (rapport technique UEFA, article UEFA sur Vitinha, scouting du PSG), "
             "et s'abstient plutôt que d'inventer quand les sources ne suffisent pas.")

    for message in conversation["messages"]:
        if message["role"] == "user":
            with st.chat_message("user"):
                st.markdown(message["content"])
        else:
            with st.chat_message("assistant", avatar="⚽"):
                show_reply(message)

    question = None
    if not conversation["messages"]:
        for column, (group, examples) in zip(st.columns(len(EXAMPLE_GROUPS)), EXAMPLE_GROUPS):
            with column.container(border=True):
                st.markdown(f"**{group}**")
                for example in examples:
                    if st.button(example, key=f"example-{example}", width="stretch"):
                        question = example
    question = st.chat_input("Posez une question sur le football…") or question

    if question:
        first_question = not conversation["messages"]
        if first_question:
            conversation["title"] = title_for(question)
        conversation["messages"].append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant", avatar="⚽"):
            with st.spinner("Réflexion en cours… La première question sur les documents peut prendre "
                            "~20 s (chargement du modèle d'embeddings)."):
                reply = answer(conversation, question, engine, rerank)
            show_reply(reply)
        conversation["messages"].append(reply)
        if first_question:
            st.rerun()  # Retire les exemples et affiche le titre dans la barre latérale.

    st.divider()
    st.caption("Projet de démonstration : les réponses sont générées par un LLM et peuvent contenir des erreurs. "
               "Vérifiez les passages consultés.")


if __name__ == "__main__":
    main()
