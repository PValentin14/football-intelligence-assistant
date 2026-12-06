"""Évaluation de bout en bout : pose les questions validées à l'agent et mesure ses réponses."""

import argparse
import csv
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from agent import AgentError, DOCUMENT_SEARCH_LIMIT_ERROR, DOCUMENT_TEXT_LIMIT, create_assistant
from run_logging import mask_secrets

ROOT = Path(__file__).resolve().parent
EVAL_DIR = "evaluation"  # données et résultats d'évaluation, relatifs à root
QUESTIONS_FILE = "retrieval_questions.json"
RAW_RESULTS_FILE = "evaluation_results.json"
CHUNKS_FILE = Path("rag_store") / "chunks.json"
RESULTS_FILE = "e2e_results.jsonl"
REPORT_FILE = "E2E_EVALUATION.md"
GRADING_FILE = "e2e_grading.md"
GRADES_FILE = "e2e_grades.csv"
GRADE_COLUMNS = ["question_id", "exactitude", "fidelite", "source_correcte", "commentaire"]
DEFAULT_SLEEP_SECONDS = 20
VERIFY_SUFFIX = "_verify"  # Variante avec relecture : fichiers séparés, la référence notée reste intacte.
RERANK_SUFFIX = "_rerank"  # Variante avec reranker ; combinée : _rerank_verify.
LANGGRAPH_SUFFIX = "_langgraph"  # Moteur LangGraph ; combinable : _langgraph_rerank_verify.
MULTIAGENT_SUFFIX = "_multiagent"  # Routeur et agents spécialisés ; combinable : _multiagent_rerank_verify.
ENGINE_SUFFIXES = {"loop": "", "langgraph": LANGGRAPH_SUFFIX, "multiagent": MULTIAGENT_SUFFIX}
ENGINE_LABELS = {"langgraph": " + LangGraph", "multiagent": " + multi-agent"}

# Motifs d'abstention, appliqués à la réponse en minuscules, sans accents.
_REFUSAL_VERBS = ("permet|permettent|indique|indiquent|mentionne|mentionnent|precise|precisent|"
                  "fournit|fournissent|donne|donnent|contient|contiennent|decrit|decrivent|"
                  "aborde|abordent|evoque|evoquent|detaille|detaillent|comporte|comportent")
ABSTENTION_PATTERNS = (
    # « Les documents ne permettent pas… » ; sans virgule, pour écarter « Selon les documents, il ne donne pas… ».
    rf"\b(?:documents?|passages?|sources?|corpus)\b[^.,;:]{{0,40}}?\b(?:ne |n')(?:{_REFUSAL_VERBS})\b",
    r"\b(?:ne |n')(?:figure|figurent|apparait|apparaissent) pas dans (?:les|ces) (?:documents?|passages?|sources?)\b",
    r"\babsente?s? des (?:documents|passages|sources)\b",
    r"\baucune? (?:information|mention|donnee|passage|indication|element|detail)s?\b",
    r"\bpas d'informations?\b",
    r"\bn'(?:est|sont) pas (?:indiquee?s?|mentionnee?s?|precisee?s?|renseignee?s?|communiquee?s?|fournie?s?|detaillee?s?|disponibles?)\b",
    r"\bne (?:peux|peut) pas (?:repondre|indiquer|preciser)\b",
)
# Nom attendu dans la réponse pour chaque source, et mots qui le détectent.
SOURCE_NAMES = {"UEFA": ("uefa",), "Billy Carpenter": ("carpenter", "billy")}

GRADING_HEADER = """# Notation humaine de l'évaluation de bout en bout

Fichier régénéré à chaque exécution : **notez dans `e2e_grades.csv`**, pas ici.

## Grille

| Critère | 2 | 1 | 0 |
| --- | --- | --- | --- |
| `exactitude` | Réponse complète et juste | Réponse partielle | Réponse fausse ou absente |
| `fidelite` | Tout est dans les passages | Une imprécision mineure | Une invention ou un chiffre faux |

- Une affirmation absente des passages ou un chiffre déformé fait baisser `fidelite`.
- Pour Q14 et Q15, `exactitude` vaut 2 si l'abstention est claire.
- `source_correcte` : `oui` ou `non`. Facultatif pour les questions sans réponse.
- `commentaire` : texte libre.
"""


class E2EError(ValueError):
    """Erreur présentable à l'utilisateur."""


def variant_file(name: str, verify: bool, rerank: bool = False, engine: str = "loop") -> str:
    """e2e_results.jsonl -> moteur (_langgraph, _multiagent), _rerank, _verify, dans cet ordre ; sans option, nom inchangé."""
    path = Path(name)
    suffix = (ENGINE_SUFFIXES[engine] + (RERANK_SUFFIX if rerank else "")
              + (VERIFY_SUFFIX if verify else ""))
    return f"{path.stem}{suffix}{path.suffix}"


def extract_expected_answer(notes) -> str | None:
    """Texte après « Réponse : » dans les notes d'annotation ; None s'il est absent."""
    match = re.search(r"\bRéponse\s*:\s*(.+)", notes, re.DOTALL) if isinstance(notes, str) else None
    return (match.group(1).strip() or None) if match else None


def load_questions(path: Path) -> list:
    questions = json.loads(path.read_text(encoding="utf-8")).get("questions")
    if not questions:
        raise E2EError("Jeu de questions vide.")
    return questions


def read_results(path: Path) -> tuple[dict, int]:
    """Dernière ligne de chaque question (le fichier n'est jamais réécrit) et lignes illisibles."""
    rows, skipped = {}, 0
    if not path.exists():
        return rows, skipped
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            rows[row["question_id"]] = row
        except (ValueError, KeyError, TypeError):
            skipped += 1
    return rows, skipped


def is_error(row: dict) -> bool:
    """Échec technique, à rejouer. turn_limit reste un résultat : c'est un comportement de l'agent."""
    return row.get("outcome") == "error" or row.get("error_code") == "quota"


def select_questions(questions: list, rows: dict, only=None, resume=False, retry_errors=False) -> list:
    """--resume : tout sauf les réussites, donc aussi les questions jamais jouées. --retry-errors : les erreurs seules."""
    selected = [item for item in questions if only is None or item["question_id"] in only]
    if resume:
        return [item for item in selected if item["question_id"] not in rows or is_error(rows[item["question_id"]])]
    if retry_errors:
        return [item for item in selected if item["question_id"] in rows and is_error(rows[item["question_id"]])]
    return selected


def build_row(item: dict, assistant, exception_type: str | None = None) -> dict:
    """Une ligne de résultats, à partir des mesures de la dernière question."""
    run = assistant.last_run.to_dict()
    annotation = item["annotation"]
    searches = [call for call in run["tool_calls"] if call["name"] == "search_documents"]
    received = [chunk_id for call in searches for chunk_id in call.get("chunk_ids", [])]
    verification_call = next((call for call in run["llm_calls"] if call.get("role") == "verification"), None)
    return {
        "question_id": item["question_id"], "question": item["question"], "category": item.get("category"),
        "answerability": annotation.get("answerability"),
        "expected_answer": extract_expected_answer(annotation.get("notes")),
        "agent_answer": run["answer"], "outcome": run["outcome"], "error_code": run["error_code"],
        "exception_type": exception_type, "tool_calls": run["tool_calls"],
        "search_queries": [call["arguments"]["query"] for call in searches
                           if call.get("reason") != DOCUMENT_SEARCH_LIMIT_ERROR and call.get("arguments")],
        "refused_searches": sum(call.get("reason") == DOCUMENT_SEARCH_LIMIT_ERROR for call in searches),
        "received_chunk_ids": list(dict.fromkeys(received)),
        "input_tokens": run["totals"]["input_tokens"], "output_tokens": run["totals"]["output_tokens"],
        "turns_used": run["turns_used"], "latency_ms": run["totals"]["latency_ms"],
        "provider": run["provider"], "model": run["model"], "run_id": run["run_id"], "date": run["timestamp"],
        "verify": bool(getattr(assistant, "verify", False)), "rerank": bool(getattr(assistant, "rerank", False)),
        "engine": getattr(assistant, "engine", "loop"),
        **({"routing": run["routing"]} if "routing" in run else {}),  # Seulement pour multiagent.
        "verification": run.get("verification"), "verification_call": verification_call,
    }


def append_row(path: Path, row: dict) -> None:
    line = mask_secrets(json.dumps(row, ensure_ascii=False)) + "\n"
    with path.open("a", encoding="utf-8", errors="backslashreplace", newline="\n") as results:
        results.write(line)


def run_questions(questions: list, factory, path: Path, sleep_seconds: float, sleep=time.sleep) -> None:
    """Un nouvel assistant par question ; une question en échec est enregistrée et la suite continue."""
    for position, item in enumerate(questions):
        if position and sleep_seconds:
            sleep(sleep_seconds)
        assistant = factory()  # Hors du try : une clé manquante arrête tout, sans ligne d'erreur.
        exception_type = None
        try:
            assistant.ask(item["question"])
        except AgentError:
            pass  # L'issue et le code sont déjà dans last_run.
        except Exception as error:
            exception_type = type(error).__name__
        row = build_row(item, assistant, exception_type)
        append_row(path, row)
        status = f"erreur ({row['error_code']})" if is_error(row) else row["outcome"]
        print(f"{item['question_id']} : {status}", flush=True)


# --- Mesures automatiques ---

def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("’", "'"))
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


def detect_abstention(outcome, answer) -> tuple[bool, str | None]:
    """Heuristique : (abstention détectée, ce qui l'a détectée)."""
    if outcome == "no_document_data":
        return True, "outcome no_document_data"
    text = normalize_text(answer or "")
    for pattern in ABSTENTION_PATTERNS:
        match = re.search(pattern, text)
        if match:
            return True, f"« {match.group(0)} »"
    return False, None


def retrieval_scores(received: list, relevant: list) -> tuple[float | None, float | None]:
    """(Hit, rappel) ; (None, None) pour une question sans passage annoté."""
    if not relevant:
        return None, None
    found = len(set(received) & set(relevant))
    return float(found > 0), found / len(set(relevant))


def citation_hint(answer, relevant: list, chunk_index: dict) -> dict:
    """Heuristique : la réponse nomme-t-elle les sources des passages annotés ?"""
    expected = []
    for chunk_id in relevant:
        chunk = chunk_index.get(chunk_id)
        text = f"{chunk['title']} {chunk['source']}".casefold() if chunk else ""
        expected.extend(name for name, words in SOURCE_NAMES.items() if any(word in text for word in words))
    expected = sorted(set(expected))
    text = (answer or "").casefold()
    named = [name for name in expected if any(word in text for word in SOURCE_NAMES[name])]
    status = None if not expected else "oui" if named == expected else "partiel" if named else "non"
    return {"expected": expected, "named": named, "status": status}


def load_chunk_index(path: Path) -> dict:
    """Métadonnées des passages, en lecture seule ; vide si l'index est absent."""
    try:
        return {chunk["chunk_id"]: chunk for chunk in json.loads(path.read_text(encoding="utf-8"))}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def load_raw_metrics(path: Path, questions: list) -> dict:
    """Hit@5 et R@5 de la recherche brute, seulement si le texte de la question est identique."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["questions"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    texts = {item["question_id"]: item["question"] for item in questions}
    return {row["question_id"]: {"hit": row["metrics"]["hit_rate_at_5"], "recall": row["metrics"]["recall_at_5"]}
            for row in rows if texts.get(row["question_id"]) == row["question"]}


def stats(values: list) -> tuple[float | None, float | None]:
    known = [value for value in values if value is not None]
    return (sum(known) / len(known), max(known)) if known else (None, None)


def fmt(value, pattern="{:.2f}") -> str:
    return "N/A" if value is None else pattern.format(value)


# --- Notation humaine ---

def ensure_grades_file(path: Path, questions: list) -> bool:
    """Crée le modèle à remplir. Le mode "x" échoue si le fichier existe : jamais d'écrasement."""
    try:
        with path.open("x", encoding="utf-8-sig", newline="") as grades:
            writer = csv.writer(grades)
            writer.writerow(GRADE_COLUMNS)
            writer.writerows([item["question_id"], "", "", "", ""] for item in questions)
    except FileExistsError:
        return False
    return True


def read_grades(path: Path) -> dict:
    """Accepte la virgule, et le point-virgule et l'encodage d'un Excel français."""
    if not path.exists():
        return {}
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    delimiter = ";" if ";" in text.splitlines()[0] else ","
    rows = csv.DictReader(text.splitlines(), delimiter=delimiter)
    return {row["question_id"].strip(): row for row in rows if (row.get("question_id") or "").strip()}


def _parse_score(value):
    """(note, invalide) : vide donne (None, False)."""
    value = (value or "").strip()
    if not value:
        return None, False
    return (int(value), False) if value in {"0", "1", "2"} else (None, True)


def _parse_source(value):
    value = (value or "").strip().casefold()
    if not value:
        return None, False
    return (value == "oui", False) if value in {"oui", "non"} else (None, True)


def summarize_grades(questions: list, grades: dict) -> dict:
    """Une valeur invalide n'entre dans aucune moyenne et reste signalée."""
    parsed, ungraded, incomplete, invalid = [], [], [], []
    for item in questions:
        question_id, grade = item["question_id"], grades.get(item["question_id"], {})
        accuracy, bad_accuracy = _parse_score(grade.get("exactitude"))
        fidelity, bad_fidelity = _parse_score(grade.get("fidelite"))
        source, bad_source = _parse_source(grade.get("source_correcte"))
        if bad_accuracy or bad_fidelity or bad_source:
            invalid.append(question_id)
        if accuracy is None and fidelity is None and source is None and question_id not in invalid:
            ungraded.append(question_id)
            continue
        source_required = item["annotation"].get("answerability") == "answerable"
        if accuracy is None or fidelity is None or (source is None and source_required):
            if question_id not in invalid:
                incomplete.append(question_id)
        parsed.append({"category": item.get("category"), "accuracy": accuracy, "fidelity": fidelity, "source": source})

    def means(entries):
        sources = [entry["source"] for entry in entries if entry["source"] is not None]
        return {"count": len(entries), "accuracy": stats([entry["accuracy"] for entry in entries])[0],
                "fidelity": stats([entry["fidelity"] for entry in entries])[0],
                "source": sum(sources) / len(sources) if sources else None}

    categories = list(dict.fromkeys(item.get("category") for item in questions))
    return {"global": means(parsed),
            "by_category": {category: means([entry for entry in parsed if entry["category"] == category])
                            for category in categories},
            "ungraded": ungraded, "incomplete": incomplete, "invalid": invalid}


# --- Fichiers générés ---

def _passage_lines(chunk_id: str, chunk_index: dict) -> list:
    chunk = chunk_index.get(chunk_id)
    if chunk is None:
        return [f"- `{chunk_id}` (métadonnées indisponibles)"]
    start, end = chunk.get("page_start"), chunk.get("page_end")
    pages = "" if start is None else f", p. {start}" if end in (None, start) else f", p. {start}-{end}"
    text = chunk.get("text", "")
    if len(text) > DOCUMENT_TEXT_LIMIT:  # Même coupe que le texte reçu par le modèle.
        text = text[:DOCUMENT_TEXT_LIMIT].rstrip() + "…"
    return [f"- {chunk['title']}, {chunk['section']}{pages} (`{chunk_id}`)", "",
            "  <details><summary>Texte du passage</summary>", "", *[f"  {line}" for line in text.splitlines()], "",
            "  </details>", ""]


def build_grading(questions: list, rows: dict, chunk_index: dict) -> str:
    lines = [GRADING_HEADER]
    for item in questions:
        row = rows.get(item["question_id"])
        lines += [f"## {item['question_id']} ({item.get('category')})", "", f"**Question :** {item['question']}", "",
                  f"**Réponse attendue :** {extract_expected_answer(item['annotation'].get('notes')) or '(non renseignée)'}", ""]
        if row is None:
            lines += ["**Réponse de l'agent :** (question non jouée)", ""]
            continue
        lines += [f"**Réponse de l'agent** (issue : {row['outcome']}, code : {row['error_code']}) :", "",
                  *[f"> {line}" for line in (row.get("agent_answer") or "(aucune réponse)").splitlines()], ""]
        verification = row.get("verification")
        if verification:
            lines += [f"**Relecture :** {verification['status']}"
                      + (f" ({verification['error']})" if verification.get("error") else "") + ".", ""]
            if verification["status"] == "modified":
                lines += ["**Réponse provisoire, avant relecture :**", "",
                          *[f"> {line}" for line in verification["draft_answer"].splitlines()], "",
                          "**Supprimé ou corrigé selon le relecteur :**", "",
                          *([f"- {item}" for item in verification["removed"]] or ["- (liste vide)"]), ""]
        lines += ["**Passages reçus :**", ""]
        for chunk_id in row["received_chunk_ids"]:
            lines += _passage_lines(chunk_id, chunk_index)
        if not row["received_chunk_ids"]:
            lines += ["Aucun.", ""]
    return "\n".join(lines).rstrip() + "\n"


def build_routing_section(rows: list) -> list:
    """Variante multiagent : route choisie par le routeur pour chaque question ; rien pour les autres moteurs."""
    routed = [row for row in rows if row.get("routing")]
    if not routed:
        return []
    lines = ["", "## Routage", "",
             "Route de secours `mixed` (agent complet) si le routeur échoue ou renvoie un JSON invalide.", "",
             "| Question | Route | Statut | Raison | Tokens routeur | Latence routeur (s) |",
             "| --- | --- | --- | --- | ---: | ---: |"]
    for row in routed:
        routing = row["routing"]
        tokens = (None if routing.get("input_tokens") is None and routing.get("output_tokens") is None
                  else (routing.get("input_tokens") or 0) + (routing.get("output_tokens") or 0))
        latency = routing["latency_ms"] / 1000 if routing.get("latency_ms") is not None else None
        status = routing["status"] + (f" ({routing['error']})" if routing.get("error") else "")
        reason = " ".join((routing.get("reason") or "-").replace("|", "/").split())  # Une ligne de tableau.
        lines.append(f"| {row['question_id']} | {routing['route']} | {status} | {reason} | "
                     f"{fmt(tokens, '{}')} | {fmt(latency, '{:.1f}')} |")
    counts = {route: sum(row["routing"]["route"] == route for row in routed) for route in ("documents", "live", "mixed")}
    lines += ["", "Répartition : " + ", ".join(f"{route} {count}" for route, count in counts.items()) + "."]
    return lines


def build_verification_section(rows: list) -> list:
    """Réponses modifiées par la relecture et coût ajouté, sur les questions sans erreur."""
    lines = ["", "## Relecture", ""]
    if not any(row.get("verify") for row in rows):
        return lines + ["Relecture désactivée pour cette variante (sans `--verify`)."]
    checked = [row for row in rows if row.get("verification")]
    statuses = [row["verification"]["status"] for row in checked]
    failures = [f"{row['question_id']} ({row['verification']['error']})" for row in checked
                if row["verification"]["status"] in {"failed", "invalid_json"}]
    calls = [row["verification_call"] or {} for row in checked]
    extra = [None if call.get("input_tokens") is None and call.get("output_tokens") is None
             else (call.get("input_tokens") or 0) + (call.get("output_tokens") or 0) for call in calls]
    known = [(value, row) for value, row in zip(extra, checked) if value is not None and row["input_tokens"] is not None]
    total = sum((row["input_tokens"] or 0) + (row["output_tokens"] or 0) for _, row in known)
    share = sum(value for value, _ in known) / total * 100 if total else None
    latency = [call["latency_ms"] / 1000 if call.get("latency_ms") is not None else None for call in calls]
    lines += [f"Relecture lancée : {len(checked)} / {len(rows)} questions sans erreur "
              "(jamais sans résultat d'outil réussi, ni après une abstention fixe).",
              f"- Réponses modifiées : {statuses.count('modified')}",
              f"- Inchangées : {statuses.count('unchanged')}",
              f"- Échecs, réponse provisoire gardée : {len(failures)}" + (f" : {', '.join(failures)}" if failures else ""),
              "", "| Coût de la relecture | Moyenne | Maximum |", "| --- | ---: | ---: |",
              f"| Tokens (entrée + sortie) | {fmt(stats(extra)[0], '{:.0f}')} | {fmt(stats(extra)[1], '{}')} |",
              f"| Latence (s) | {fmt(stats(latency)[0], '{:.1f}')} | {fmt(stats(latency)[1], '{:.1f}')} |",
              "", f"Part des tokens consommés par la relecture : {fmt(share, '{:.0f} %')}."]
    modified = [row for row in checked if row["verification"]["status"] == "modified"]
    if modified:
        lines += ["", "Questions modifiées (détail dans la notation) : "
                  + ", ".join(f"{row['question_id']} ({len(row['verification']['removed'])} élément(s) retiré(s) ou corrigé(s))"
                              for row in modified) + "."]
    return lines


def build_report(questions: list, rows: dict, skipped: int, raw: dict, chunk_index: dict, grades: dict) -> str:
    played = [item for item in questions if item["question_id"] in rows]
    done = [item for item in played if not is_error(rows[item["question_id"]])]
    errors = [item["question_id"] for item in played if is_error(rows[item["question_id"]])]
    answerable = [item for item in done if item["annotation"].get("answerability") == "answerable"]
    unanswerable = [item for item in done if item["annotation"].get("answerability") == "unanswerable"]
    engines = sorted({f"{rows[item['question_id']]['provider']} / {rows[item['question_id']]['model']}"
                      + ENGINE_LABELS.get(rows[item["question_id"]].get("engine"), "")
                      + (" + reranker" if rows[item["question_id"]].get("rerank") else "")
                      + (" + relecture" if rows[item["question_id"]].get("verify") else "") for item in played})
    lines = ["# Évaluation de bout en bout", "",
             f"Généré le {datetime.now(timezone.utc).isoformat(timespec='seconds')}, sans rejouer l'agent.", "",
             f"Questions jouées : {len(played)} / {len(questions)} ; sans erreur : {len(done)}.",
             f"Modèles : {', '.join(engines) or 'aucun'}."]
    if len(engines) > 1:
        lines.append("**Attention : plusieurs modèles sont mélangés, les moyennes ne sont pas comparables.**")
    if errors:
        labels = [f"{question_id} ({rows[question_id]['error_code']})" for question_id in errors]
        lines.append(f"**En erreur, exclues des mesures :** {', '.join(labels)}.")
    missing = [item["question_id"] for item in questions if item["question_id"] not in rows]
    if missing:
        lines.append(f"Non jouées : {', '.join(missing)}.")
    if skipped:
        lines.append(f"Lignes illisibles ignorées dans {RESULTS_FILE} : {skipped}.")

    # Abstention
    lines += ["", "## Abstention (détection heuristique)", "", "### Questions sans réponse", "",
              "| Question | Issue | Abstention | Détectée par |", "| --- | --- | --- | --- |"]
    for item in unanswerable:
        row = rows[item["question_id"]]
        found, reason = detect_abstention(row["outcome"], row["agent_answer"])
        lines.append(f"| {item['question_id']} | {row['outcome']} | {'oui' if found else '**non**'} | {reason or '-'} |")
    wrong = []
    for item in answerable:
        row = rows[item["question_id"]]
        found, reason = detect_abstention(row["outcome"], row["agent_answer"])
        if found:
            wrong.append(f"{item['question_id']} : {reason}")
    rate = fmt(len(wrong) / len(answerable) * 100, "{:.0f} %") if answerable else "N/A"
    lines += ["", "### Questions avec réponse", "",
              f"Abstentions à tort : {len(wrong)} / {len(answerable)} ({rate}).", *[f"- {entry}" for entry in wrong], "",
              "Une réponse qui donne une partie de l'information et signale un manque compte aussi ici : "
              "relire ces cas. Motifs recherchés (réponse en minuscules, sans accents) :", "",
              *[f"- `{pattern}`" for pattern in ABSTENTION_PATTERNS]]

    # Recherche
    lines += ["", "## Recherche faite par l'agent", "",
              "L'agent reçoit jusqu'à 10 passages en 2 recherches avec ses propres requêtes ; la recherche brute en "
              "reçoit 5 avec la question telle quelle. Le rappel de l'agent peut donc être plus élevé sans que sa "
              "requête soit meilleure.", "",
              "| Question | Hit agent | Rappel agent | Hit@5 brut | R@5 brut | Recherches |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    agent_hits, agent_recalls, raw_hits, raw_recalls = [], [], [], []
    for item in answerable:
        row, baseline = rows[item["question_id"]], raw.get(item["question_id"], {})
        hit, recall = retrieval_scores(row["received_chunk_ids"], item["annotation"].get("relevant_chunk_ids", []))
        agent_hits.append(hit)
        agent_recalls.append(recall)
        raw_hits.append(baseline.get("hit"))
        raw_recalls.append(baseline.get("recall"))
        mark = " ⚠" if baseline.get("hit") == 0 else ""
        lines.append(f"| {item['question_id']}{mark} | {fmt(hit)} | {fmt(recall)} | {fmt(baseline.get('hit'))} | "
                     f"{fmt(baseline.get('recall'))} | {len(row['search_queries'])} |")
    lines += [f"| **Moyenne** | {fmt(stats(agent_hits)[0])} | {fmt(stats(agent_recalls)[0])} | "
              f"{fmt(stats(raw_hits)[0])} | {fmt(stats(raw_recalls)[0])} | |"]
    weak = [item for item in questions if raw.get(item["question_id"], {}).get("hit") == 0]
    lines += ["", "### ⚠ Questions où la recherche brute n'avait trouvé aucun bon passage", ""]
    for item in weak:
        row = rows.get(item["question_id"])
        if row is None or is_error(row):
            lines.append(f"- {item['question_id']} : non mesurée.")
            continue
        hit, recall = retrieval_scores(row["received_chunk_ids"], item["annotation"].get("relevant_chunk_ids", []))
        verdict = "l'agent a trouvé un bon passage" if hit else "l'agent n'a toujours aucun bon passage"
        lines.append(f"- {item['question_id']} : {verdict} (rappel {fmt(recall)}). Requêtes : "
                     f"{'; '.join(row['search_queries']) or 'aucune'}.")
    if not weak:
        lines.append("Aucune, ou métriques brutes indisponibles.")

    # Coût
    lines += ["", "## Coût par question", "",
              "| Question | Recherches | Refusées | Tours | Tokens entrée | Tokens sortie | Latence (s) |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for item in played:
        row = rows[item["question_id"]]
        latency = row["latency_ms"] / 1000 if row["latency_ms"] is not None else None
        suffix = " (erreur)" if is_error(row) else ""
        lines.append(f"| {item['question_id']}{suffix} | {len(row['search_queries'])} | {row['refused_searches']} | "
                     f"{row['turns_used']} | {fmt(row['input_tokens'], '{}')} | {fmt(row['output_tokens'], '{}')} | {fmt(latency, '{:.1f}')} |")
    measures = [[len(rows[item["question_id"]]["search_queries"]) for item in done],
                [rows[item["question_id"]]["refused_searches"] for item in done],
                [rows[item["question_id"]]["turns_used"] for item in done],
                [rows[item["question_id"]]["input_tokens"] for item in done],
                [rows[item["question_id"]]["output_tokens"] for item in done],
                [(rows[item["question_id"]]["latency_ms"] or 0) / 1000 for item in done]]
    for label, index in (("Moyenne", 0), ("Maximum", 1)):
        lines.append(f"| **{label}** | " + " | ".join(fmt(stats(values)[index], "{:.1f}") for values in measures) + " |")
    lines += ["", "Moyenne et maximum : questions sans erreur. Un processus charge E5 à sa première recherche : "
              "sa latence inclut ce chargement, ce qui peut gonfler le maximum."]

    lines += build_routing_section([rows[item["question_id"]] for item in played])
    lines += build_verification_section([rows[item["question_id"]] for item in done])

    # Citation
    lines += ["", "## Indice de citation (heuristique)", "",
              "Cherche seulement « UEFA » et « Billy » ou « Carpenter » dans la réponse, pour les sources des passages "
              "annotés. Il ne vérifie ni la justesse de la citation, ni la section, ni la page ; une réponse citant "
              "« Scouting PSG » sans nommer Billy Carpenter compte comme non nommée.", "",
              "| Question | Sources attendues | Nommées | Résultat |", "| --- | --- | --- | --- |"]
    for item in answerable:
        hint = citation_hint(rows[item["question_id"]]["agent_answer"], item["annotation"].get("relevant_chunk_ids", []), chunk_index)
        lines.append(f"| {item['question_id']} | {', '.join(hint['expected']) or 'N/A'} | {', '.join(hint['named']) or '-'} | {hint['status'] or 'N/A'} |")

    # Notes
    summary = summarize_grades(questions, grades)
    lines += ["", "## Notation humaine", "",
              "| Périmètre | Questions notées | Exactitude (/2) | Fidélité (/2) | Source correcte |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for label, means in [("Global", summary["global"]), *summary["by_category"].items()]:
        share = None if means["source"] is None else means["source"] * 100
        lines.append(f"| {label} | {means['count']} | {fmt(means['accuracy'])} | {fmt(means['fidelity'])} | {fmt(share, '{:.0f} %')} |")
    lines += ["", f"Non notées : {', '.join(summary['ungraded']) or 'aucune'}.",
              f"Notes incomplètes : {', '.join(summary['incomplete']) or 'aucune'}.",
              f"Valeurs invalides, ignorées : {', '.join(summary['invalid']) or 'aucune'}."]
    return "\n".join(lines) + "\n"


def write_outputs(root: Path, questions: list, verify: bool = False, rerank: bool = False,
                  engine: str = "loop") -> None:
    """Recalcule tout depuis les fichiers de la variante, sans appeler l'agent."""
    names = {name: variant_file(name, verify, rerank, engine) for name in (RESULTS_FILE, GRADES_FILE, REPORT_FILE, GRADING_FILE)}
    eval_dir = root / EVAL_DIR
    rows, skipped = read_results(eval_dir / names[RESULTS_FILE])
    chunk_index = load_chunk_index(root / CHUNKS_FILE)
    raw = load_raw_metrics(eval_dir / RAW_RESULTS_FILE, questions)
    if ensure_grades_file(eval_dir / names[GRADES_FILE], questions):
        print(f"{names[GRADES_FILE]} créé.")
    grades = read_grades(eval_dir / names[GRADES_FILE])
    (eval_dir / names[REPORT_FILE]).write_text(build_report(questions, rows, skipped, raw, chunk_index, grades), encoding="utf-8")
    (eval_dir / names[GRADING_FILE]).write_text(build_grading(questions, rows, chunk_index), encoding="utf-8")
    print(f"{names[REPORT_FILE]} et {names[GRADING_FILE]} générés.")


def parse_only(value: str | None, questions: list) -> set | None:
    if value is None:
        return None
    only = {part.strip().upper() for part in value.split(",") if part.strip()}
    unknown = sorted(only - {item["question_id"] for item in questions})
    if unknown or not only:
        raise E2EError(f"Questions inconnues dans --only : {', '.join(unknown) or 'aucune fournie'}.")
    return only


def main(argv=None, root: Path = ROOT, factory=None, sleep=time.sleep) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["groq", "openai"], help="Prioritaire sur LLM_PROVIDER")
    parser.add_argument("--only", metavar="Q01,Q05", help="Limite l'exécution à ces questions")
    parser.add_argument("--sleep", type=float, default=DEFAULT_SLEEP_SECONDS, metavar="N",
                        help="Pause en secondes entre deux questions (20 par défaut)")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--resume", action="store_true", help="Saute les questions déjà réussies")
    modes.add_argument("--retry-errors", action="store_true", help="Rejoue seulement les questions en erreur")
    modes.add_argument("--report", action="store_true", help="Recalcule rapport et notation sans rejouer l'agent")
    parser.add_argument("--verify", action="store_true",
                        help="Variante avec relecture : agent --verify et fichiers suffixés _verify")
    parser.add_argument("--rerank", action="store_true",
                        help="Variante avec reranker : agent --rerank et fichiers suffixés _rerank (ou _rerank_verify)")
    parser.add_argument("--engine", choices=["loop", "langgraph", "multiagent"], default="loop",
                        help="Moteur de l'agent ; suffixe _langgraph ou _multiagent dans les noms de fichiers")
    parser.add_argument("--llm-judge", action="store_true", help="Réservé : juge LLM non implémenté, désactivé")
    args = parser.parse_args(argv)
    if args.llm_judge:
        parser.error("--llm-judge n'est pas implémenté : la notation reste humaine.")
    if args.sleep < 0:
        parser.error("--sleep doit être positif ou nul.")
    results_path = root / EVAL_DIR / variant_file(RESULTS_FILE, args.verify, args.rerank, args.engine)
    # Sans --rerank ni --engine, appel inchangé : USE_RERANK et la boucle s'appliquent.
    options = {"verify": args.verify, **({"rerank": True} if args.rerank else {}),
               **({"engine": args.engine} if args.engine != "loop" else {})}
    try:
        questions = load_questions(root / EVAL_DIR / QUESTIONS_FILE)
        if args.report:
            if not results_path.exists():
                raise E2EError(f"{results_path.name} absent : lancez d'abord l'évaluation.")
            write_outputs(root, questions, args.verify, args.rerank, args.engine)
            return
        rows, _ = read_results(results_path)
        selected = select_questions(questions, rows, parse_only(args.only, questions), args.resume, args.retry_errors)
        if not selected:
            print("Aucune question à jouer.")
        else:
            try:
                run_questions(selected, factory or (lambda: create_assistant(args.provider, **options)),
                              results_path, args.sleep, sleep)
            except KeyboardInterrupt:
                print("\nInterrompu : les questions terminées sont enregistrées.")
        if results_path.exists():
            write_outputs(root, questions, args.verify, args.rerank, args.engine)
    except (AgentError, E2EError, OSError, ValueError) as error:
        parser.exit(1, f"Erreur : {error}\n")


if __name__ == "__main__":
    main()
