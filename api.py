"""API HTTP de l'assistant : GET /health et POST /ask, sans changer la boucle de l'agent."""

import functools
import json
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agent import AgentError, _readable_pages, create_assistant, search_documents
from run_logging import LOG_PATH

ROOT = Path(__file__).resolve().parent
CHUNKS_PATH = ROOT / "rag_store" / "chunks.json"
MAX_SESSIONS = 100  # Sessions gardées en mémoire du processus ; la plus ancienne utilisée part en premier.

app = FastAPI(title="Football Intelligence Assistant")
_sessions: OrderedDict = OrderedDict()  # session_id -> (assistant, verrou de la session)
_sessions_lock = threading.Lock()
_chunks: dict = {}  # chunk_id -> chunk, lu une fois dans rag_store/chunks.json


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # Longueurs mesurées sans les espaces de bord.

    question: str = Field(min_length=3, max_length=500)
    session_id: str | None = Field(default=None, min_length=1, max_length=100)
    rerank: bool = False
    verify: bool = False
    engine: Literal["loop", "langgraph", "multiagent"] = "loop"


class Source(BaseModel):
    document: str | None
    section: str | None
    pages: str | None


class AskResponse(BaseModel):
    answer: str
    outcome: str
    sources: list[Source]
    tools_called: list[str]
    latency_ms: float | None


def _apply_options(assistant, rerank: bool, verify: bool) -> None:
    """Options de la requête, même sur une session existante ; même outil que FootballAssistant(rerank=...)."""
    assistant.verify, assistant.rerank = verify, rerank
    assistant.allowed_tools["search_documents"] = (functools.partial(search_documents, rerank=True)
                                                   if rerank else search_documents)


def _create(rerank: bool, verify: bool, engine: str):
    # engine transmis seulement s'il diffère de la boucle par défaut : appel inchangé sinon.
    options = {"engine": engine} if engine != "loop" else {}
    return create_assistant(log_path=LOG_PATH, rerank=rerank, verify=verify, **options)


def _assistant_for(session_id: str | None, rerank: bool, verify: bool, engine: str = "loop"):
    """Sans session_id : un assistant neuf. Sinon celui de la session, créé au premier appel."""
    if session_id is None:
        return _create(rerank, verify, engine), threading.Lock()
    with _sessions_lock:
        if session_id in _sessions:
            _sessions.move_to_end(session_id)
            previous, lock = _sessions[session_id]
            if getattr(previous, "engine", "loop") != engine:
                # Changement de moteur : la conversation continue avec le même historique et les mêmes clubs.
                assistant = _create(rerank, verify, engine)
                assistant.history, assistant.known_team_ids, assistant.known_teams = (
                    previous.history, previous.known_team_ids, previous.known_teams)
                _sessions[session_id] = (assistant, lock)
        else:
            # create_assistant ne fait aucun appel réseau : il lit la configuration et crée le client.
            _sessions[session_id] = (_create(rerank, verify, engine), threading.Lock())
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        assistant, lock = _sessions[session_id]
    return assistant, lock


def _chunk_index() -> dict:
    """Métadonnées des passages, sans modèle ; vide si l'index manque (les sources restent alors à None)."""
    if not _chunks:
        try:
            _chunks.update({chunk["chunk_id"]: chunk for chunk in json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))})
        except (OSError, ValueError, TypeError, KeyError):
            return {}
    return _chunks


def _sources(run: dict) -> list[dict]:
    """Document, section et pages des passages reçus, à partir des chunk_ids déjà journalisés."""
    chunk_ids = dict.fromkeys(chunk_id for call in run["tool_calls"] if call["name"] == "search_documents"
                              for chunk_id in call.get("chunk_ids", []))
    chunks, sources = _chunk_index(), []
    for chunk_id in chunk_ids:
        chunk = chunks.get(chunk_id, {})
        source = {"document": chunk.get("title"), "section": chunk.get("section"), "pages": _readable_pages(chunk)}
        if source not in sources:  # Deux passages voisins d'une même section ne font qu'une source.
            sources.append(source)
    return sources


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}  # Ni modèle, ni index, ni appel au LLM.


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    try:
        assistant, lock = _assistant_for(request.session_id, request.rerank, request.verify, request.engine)
        with lock:  # Deux requêtes d'une même session ne mélangent pas leur historique.
            _apply_options(assistant, request.rerank, request.verify)
            answer = assistant.ask(request.question)
            run = assistant.last_run.to_dict()
    except AgentError as error:
        # Groq, OpenAI, limite de débit ou clé absente : message fixe de l'agent, jamais le texte du fournisseur.
        raise HTTPException(status_code=503, detail={"message": str(error), "code": error.code}) from None
    return AskResponse(answer=answer, outcome=run["outcome"], sources=_sources(run),
                       tools_called=list(dict.fromkeys(call["name"] for call in run["tool_calls"])),
                       latency_ms=run["totals"]["latency_ms"])
