"""Résume logs/agent_runs.jsonl, en lecture seule."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from run_logging import LOG_PATH


def read_runs(path: Path) -> tuple[list[dict], int]:
    """Retourne les questions lisibles et le nombre de lignes ignorées."""
    runs, skipped = [], 0
    with path.open(encoding="utf-8") as log:
        for line in log:
            if not line.strip():
                continue
            try:
                run = json.loads(line)
            except ValueError:
                skipped += 1
                continue
            if isinstance(run, dict):
                runs.append(run)
            else:
                skipped += 1
    return runs, skipped


def _run_tokens(run: dict) -> int | None:
    totals = run.get("totals") or {}
    known = [totals.get(key) for key in ("input_tokens", "output_tokens")
             if type(totals.get(key)) is int]
    return sum(known) if known else None


def _mean_and_max(values: list) -> dict | None:
    return {"mean": sum(values) / len(values), "max": max(values), "count": len(values)} if values else None


def summarize(runs: list[dict]) -> dict:
    latencies = [(run.get("totals") or {}).get("latency_ms") for run in runs]
    tokens = [_run_tokens(run) for run in runs]
    return {
        "questions": len(runs),
        "latency_ms": _mean_and_max([value for value in latencies if isinstance(value, (int, float))]),
        "tokens": _mean_and_max([value for value in tokens if value is not None]),
        "outcomes": Counter(str(run.get("outcome")) for run in runs).most_common(),
        "tools": Counter(call.get("name") for run in runs for call in run.get("tool_calls") or []
                         if isinstance(call, dict)).most_common(),
    }


def format_summary(summary: dict, skipped: int = 0) -> str:
    latency, tokens = summary["latency_ms"], summary["tokens"]
    lines = [f"Questions : {summary['questions']}"]
    if skipped:
        lines.append(f"Lignes illisibles ignorées : {skipped}")
    lines.append(f"Latence : moyenne {latency['mean']:.0f} ms, maximum {latency['max']:.0f} ms"
                 if latency else "Latence : indisponible")
    # Une question sans tokens connus (--demo, erreur) n'est pas comptée comme 0 token.
    lines.append(f"Tokens : moyenne {tokens['mean']:.0f}, maximum {tokens['max']} "
                 f"(sur {tokens['count']} question(s) avec tokens connus)"
                 if tokens else "Tokens : indisponibles")
    lines.append("Issues : " + (", ".join(f"{name} {count}" for name, count in summary["outcomes"]) or "aucune"))
    lines.append("Outils : " + (", ".join(f"{name} {count}" for name, count in summary["tools"]) or "aucun"))
    return "\n".join(lines)


def main(argv=None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=LOG_PATH, help="Fichier JSONL à résumer")
    args = parser.parse_args(argv)
    try:
        runs, skipped = read_runs(args.path)
    except (OSError, UnicodeDecodeError):
        parser.exit(1, f"Journal illisible ou absent : {args.path}\n")
    print(format_summary(summarize(runs), skipped))


if __name__ == "__main__":
    main()
