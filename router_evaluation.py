"""Évaluation du routeur seul : route choisie contre route attendue, sans outil ni recherche documentaire."""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from agent import MAX_TURNS, AgentError, create_assistant
from multi_agent import FALLBACK_ROUTE, ROUTES
from run_logging import RunRecord

ROOT = Path(__file__).resolve().parent
EVAL_DIR = "evaluation"  # données et résultats d'évaluation, relatifs à root
QUESTIONS_FILE = "router_questions.json"
REPORT_FILE = "ROUTER_EVALUATION.md"
DEFAULT_SLEEP_SECONDS = 5  # Un appel court par question ; pause pour la limite de débit Groq.


class RouterEvaluationError(ValueError):
    """Jeu de questions invalide."""


def load_questions(path: Path) -> list:
    questions = json.loads(path.read_text(encoding="utf-8")).get("questions") or []
    for item in questions:
        previous = item.get("previous_exchange")
        if (not isinstance(item.get("id"), str) or not isinstance(item.get("question"), str)
                or item.get("expected_route") not in ROUTES
                or previous is not None and not (isinstance(previous, dict) and {"question", "answer"} <= set(previous))):
            raise RouterEvaluationError(f"Question invalide : {item.get('id')}.")
    if not questions:
        raise RouterEvaluationError("Jeu de questions vide.")
    return questions


def route_question(assistant, item: dict) -> dict:
    """Seul le routeur est appelé ; l'échange précédent est remis dans l'historique pour les questions de suivi."""
    previous = item.get("previous_exchange")
    assistant.history = ([{"role": "user", "content": previous["question"]},
                          {"role": "assistant", "content": previous["answer"]}] if previous else [])
    run = RunRecord(item["question"], assistant.provider, assistant.model, MAX_TURNS)
    assistant.route(item["question"], run)
    return {"id": item["id"], "question": item["question"], "expected": item["expected_route"],
            "follow_up": previous is not None, **run.routing}


def evaluate(questions: list, factory, sleep_seconds: float, sleep=time.sleep) -> tuple[list, str]:
    """Un seul assistant multiagent, son routeur seulement ; renvoie les lignes et « fournisseur / modèle »."""
    assistant = factory()
    rows = []
    for position, item in enumerate(questions):
        if position:
            sleep(sleep_seconds)
        rows.append(route_question(assistant, item))
        print(f"{item['id']} : attendu {item['expected_route']}, choisi {rows[-1]['route']} ({rows[-1]['status']})")
    return rows, f"{assistant.provider} / {assistant.model}"


def _mean_max(values: list) -> tuple:
    known = [value for value in values if value is not None]
    return (sum(known) / len(known), max(known)) if known else (None, None)


def _fmt(value, pattern="{:.0f}") -> str:
    return "N/A" if value is None else pattern.format(value)


def build_report(rows: list, engine_label: str) -> str:
    correct = [row for row in rows if row["route"] == row["expected"]]
    failures = [row for row in rows if row["status"] != "ok"]
    lines = ["# Évaluation du routeur", "",
             f"Généré le {datetime.now(timezone.utc).isoformat(timespec='seconds')} ; modèle : {engine_label}.",
             "Seul le routeur est appelé : aucun outil, aucune recherche documentaire.", "",
             f"**Précision globale : {len(correct)} / {len(rows)} ({len(correct) / len(rows) * 100:.0f} %).**",
             f"Échecs techniques ou JSON invalide (route de secours `{FALLBACK_ROUTE}`, comptée comme choisie) : "
             f"{len(failures)}" + (f" : {', '.join(row['id'] + ' (' + (row['error'] or row['status']) + ')' for row in failures)}"
                                   if failures else "") + ".", "",
             "## Précision par route attendue", "", "| Route attendue | Questions | Bien routées | Précision |",
             "| --- | ---: | ---: | ---: |"]
    for route in ROUTES:
        expected = [row for row in rows if row["expected"] == route]
        good = sum(row["route"] == route for row in expected)
        lines.append(f"| {route} | {len(expected)} | {good} | "
                     f"{_fmt(good / len(expected) * 100 if expected else None, '{:.0f} %')} |")
    follow_ups = [row for row in rows if row["follow_up"]]
    lines += ["", f"Questions de suivi bien routées : {sum(row['route'] == row['expected'] for row in follow_ups)} / {len(follow_ups)}.",
              "", "## Matrice de confusion", "", "Lignes : route attendue ; colonnes : route choisie.", "",
              "| Attendu \\ Choisi | " + " | ".join(ROUTES) + " |", "| --- |" + " ---: |" * len(ROUTES)]
    for expected in ROUTES:
        counts = [sum(row["expected"] == expected and row["route"] == chosen for row in rows) for chosen in ROUTES]
        lines.append(f"| {expected} | " + " | ".join(str(count) for count in counts) + " |")
    lines += ["", "## Questions mal routées", ""]
    for row in rows:
        if row["route"] != row["expected"]:
            why = f"raison : « {row['reason']} »" if row["status"] == "ok" else f"échec : {row['error'] or row['status']}"
            lines.append(f"- {row['id']}{' (suivi)' if row['follow_up'] else ''} — attendu {row['expected']}, "
                         f"choisi {row['route']} ; {why}. Question : {row['question']}")
    if len(correct) == len(rows):
        lines.append("Aucune.")
    tokens_in, tokens_out = _mean_max([row["input_tokens"] for row in rows]), _mean_max([row["output_tokens"] for row in rows])
    latency = _mean_max([row["latency_ms"] / 1000 if row["latency_ms"] is not None else None for row in rows])
    lines += ["", "## Coût du routeur", "", "| Mesure | Moyenne | Maximum |", "| --- | ---: | ---: |",
              f"| Tokens d'entrée | {_fmt(tokens_in[0])} | {_fmt(tokens_in[1])} |",
              f"| Tokens de sortie (raisonnement compris) | {_fmt(tokens_out[0])} | {_fmt(tokens_out[1])} |",
              f"| Latence (s) | {_fmt(latency[0], '{:.2f}')} | {_fmt(latency[1], '{:.2f}')} |"]
    return "\n".join(lines) + "\n"


def main(argv=None, root: Path = ROOT, factory=None, sleep=time.sleep) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["groq", "openai"], help="Prioritaire sur LLM_PROVIDER")
    parser.add_argument("--sleep", type=float, default=DEFAULT_SLEEP_SECONDS, metavar="N",
                        help=f"Pause en secondes entre deux questions ({DEFAULT_SLEEP_SECONDS} par défaut)")
    args = parser.parse_args(argv)
    if args.sleep < 0:
        parser.error("--sleep doit être positif ou nul.")
    try:
        questions = load_questions(root / EVAL_DIR / QUESTIONS_FILE)
        factory = factory or (lambda: create_assistant(args.provider, log_path=None, engine="multiagent"))
        rows, label = evaluate(questions, factory, args.sleep, sleep)
    except (AgentError, RouterEvaluationError, OSError, ValueError) as error:
        parser.exit(1, f"Erreur : {error}\n")
    (root / EVAL_DIR / REPORT_FILE).write_text(build_report(rows, label), encoding="utf-8")
    print(f"{REPORT_FILE} écrit.")


if __name__ == "__main__":
    main()
