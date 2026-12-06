"""Journal JSONL de chaque question : latence, tokens et outils, sans secret."""

import json
import os
import time
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

LOG_PATH = Path(__file__).resolve().parent / "logs" / "agent_runs.jsonl"
SECRET_MARKERS = ("KEY", "TOKEN", "SECRET")
MASK = "[masqué]"
MIN_SECRET_LENGTH = 6  # Une valeur plus courte n'est pas une clé et abîmerait tout le texte.


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)


def mask_secrets(text: str) -> str:
    """Remplace les valeurs des variables d'environnement KEY, TOKEN ou SECRET."""
    secrets = {value.strip() for name, value in os.environ.items()
               if any(marker in name.upper() for marker in SECRET_MARKERS)}
    # La plus longue d'abord : une clé incluse dans une autre ne laisse pas de reste.
    for secret in sorted(secrets, key=len, reverse=True):
        if len(secret) >= MIN_SECRET_LENGTH:
            text = text.replace(secret, MASK)
    return text


def _mask_value(value):
    if isinstance(value, str):
        return mask_secrets(value)
    if isinstance(value, list):
        return [_mask_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _mask_value(item) for key, item in value.items()}
    return value


def _token_count(usage, *names) -> int | None:
    """Premier compteur entier trouvé ; 0 est une vraie valeur, l'absence donne None."""
    for name in names:
        count = getattr(usage, name, None)
        if type(count) is int and count >= 0:
            return count
    return None


def usage_tokens(response) -> tuple[int | None, int | None]:
    """OpenAI Responses : input/output_tokens ; Groq Chat : prompt/completion_tokens."""
    usage = getattr(response, "usage", None)
    return (_token_count(usage, "input_tokens", "prompt_tokens"),
            _token_count(usage, "output_tokens", "completion_tokens"))


def _never_raises(method):
    """La mesure ne doit jamais casser la réponse ; l'échec reste visible en --debug."""
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            method(self, *args, **kwargs)
        except Exception as error:
            self.internal_error = type(error).__name__
    return wrapper


def _format_int(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def _sum_known(values: list) -> int | None:
    known = [value for value in values if value is not None]
    return sum(known) if known else None


class RunRecord:
    """Mesures d'un appel à ask(). Sans issue enregistrée, l'appel compte comme une erreur."""

    def __init__(self, question, provider, model, max_turns):
        self.run_id = str(uuid.uuid4())
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.question, self.provider, self.model, self.max_turns = question, provider, model, max_turns
        self.llm_calls, self.tool_calls = [], []
        self.outcome, self.error_code = "error", "unexpected"
        self.answer = None
        self.verification = None  # Dictionnaire de la relecture, seulement si elle a été lancée.
        self.engine = None  # « langgraph » pour graph_agent.py ; None pour la boucle par défaut.
        self.routing = None  # Route, raison, statut, tokens et latence du routeur de multi_agent.py.
        self.internal_error = None
        self.started = time.perf_counter()
        self.total_ms = None

    def set_outcome(self, outcome: str, error_code: str | None = None) -> None:
        self.outcome, self.error_code = outcome, error_code

    def stop(self) -> None:
        self.total_ms = _elapsed_ms(self.started)

    @_never_raises
    def add_llm_call(self, turn: int | None, started: float, response, role: str | None = None) -> None:
        """response vaut None si l'appel a échoué : latence connue, tokens inconnus."""
        latency_ms = _elapsed_ms(started)
        input_tokens, output_tokens = usage_tokens(response)
        entry = {"turn": turn, "latency_ms": latency_ms,
                 "input_tokens": input_tokens, "output_tokens": output_tokens}
        if role:
            entry["role"] = role  # Seulement « verification » : les tours de l'agent restent inchangés.
        self.llm_calls.append(entry)

    def agent_turns(self) -> int:
        """Tours comptés dans MAX_TURNS : ni la relecture ni le routeur n'en font partie."""
        return sum(call.get("role") not in {"verification", "router"} for call in self.llm_calls)

    @_never_raises
    def add_tool_call(self, turn: int, name: str, arguments: dict | None, started: float, result: dict) -> None:
        latency_ms = _elapsed_ms(started)
        entry = {"turn": turn, "name": name, "arguments": arguments,
                 "latency_ms": latency_ms, "ok": result["ok"]}
        if not result["ok"]:
            entry["reason"] = result.get("error")  # Message fixe, sans texte d'exception.
        if name == "search_documents":
            # Les identifiants seulement : le texte des passages reste hors du journal.
            passages = result.get("data", {}).get("passages", []) if result["ok"] else []
            entry["chunk_ids"] = [passage.get("chunk_id") for passage in passages
                                  if isinstance(passage.get("chunk_id"), str)]
        self.tool_calls.append(entry)

    def to_dict(self) -> dict:
        data = {
            "run_id": self.run_id, "timestamp": self.timestamp, "provider": self.provider,
            "model": self.model, "question": self.question,
            "turns_used": self.agent_turns(), "max_turns": self.max_turns,
            "llm_calls": self.llm_calls, "tool_calls": self.tool_calls,
            "totals": {"latency_ms": self.total_ms,
                       "input_tokens": _sum_known([call["input_tokens"] for call in self.llm_calls]),
                       "output_tokens": _sum_known([call["output_tokens"] for call in self.llm_calls])},
            "outcome": self.outcome, "error_code": self.error_code, "answer": self.answer,
        }
        if self.verification is not None:  # Sans relecture, la ligne reste identique.
            data["verification"] = self.verification
        if self.engine is not None:  # Boucle par défaut : ligne identique à avant.
            data["engine"] = self.engine
        if self.routing is not None:  # Seulement pour multiagent.
            data["routing"] = self.routing
        return data

    def write(self, path: Path) -> None:
        """Ajoute une seule ligne ; construite d'abord, pour ne jamais en laisser une partielle."""
        line = json.dumps(_mask_value(self.to_dict()), ensure_ascii=False) + "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", errors="backslashreplace", newline="\n") as log:
            log.write(line)

    def summary(self) -> str:
        """Ex. : 4 tours, 3 outils, 2 150 tokens (1 900 entrée / 250 sortie), 3,4 s."""
        turns, tools = self.agent_turns(), len(self.tool_calls)
        totals = self.to_dict()["totals"]
        known_tokens = totals["input_tokens"] is not None or totals["output_tokens"] is not None
        tokens = "tokens inconnus"
        if known_tokens:
            entry, output = totals["input_tokens"] or 0, totals["output_tokens"] or 0
            tokens = (f"{_format_int(entry + output)} tokens "
                      f"({_format_int(entry)} entrée / {_format_int(output)} sortie)")
        seconds = f"{(self.total_ms or 0) / 1000:.1f}".replace(".", ",")
        verification = f", relecture {self.verification['status']}" if self.verification else ""
        return (f"{turns} tour{'s' if turns > 1 else ''}, "
                f"{tools} outil{'s' if tools > 1 else ''}{verification}, {tokens}, {seconds} s")
