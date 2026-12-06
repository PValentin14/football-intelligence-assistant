"""Seconde implémentation de l'agent avec LangGraph : mêmes règles qu'agent.py, orchestration en graphe.

Les nœuds appellent les méthodes de FootballAssistant (appel LLM via le client existant, outils,
finalisation, relecture) : seul l'enchaînement change entre les deux moteurs.
"""

import argparse
import sys
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agent import MAX_TURNS, AgentError, FootballAssistant, RunRecord

ROOT = Path(__file__).resolve().parent
ENGINE = "langgraph"
GRAPH_FILE = "docs/GRAPH_AGENT.md"


class GraphState(TypedDict):
    """État d'une question ; mêmes clés que FootballAssistant._new_question_state, plus le routage."""
    question: str
    instructions: str
    messages: list  # Historique de session, question, puis sorties du modèle et des outils.
    turn: int  # 0 à MAX_TURNS - 1.
    document_searches: int
    known_team_ids: set  # Ensemble de la session : le même objet que assistant.known_team_ids.
    tool_results: list  # Résultats de cette question, pour la relecture.
    run: RunRecord
    tool_attempted: bool
    has_data: bool
    football_attempted: bool
    quota_reached: bool
    obtained_tools: set
    failed_tools: set
    calls: list  # Appels d'outils demandés au tour courant.
    answer: str | None  # Réponse finale, ou provisoire si needs_verification.
    needs_verification: bool


def build_graph(assistant: FootballAssistant | None, state_schema=GraphState):
    """Graphe compilé ; assistant=None suffit pour le dessiner. state_schema étendu : sous-graphe de multi_agent.py."""

    def llm(state: GraphState) -> dict:
        # Les méthodes partagées modifient l'état reçu ; le nœud renvoie toutes les clés pour LangGraph.
        response = assistant._call_model(state)
        if response is None:  # tool_use_failed de Groq au dernier tour.
            state["answer"] = assistant._finish_at_step_limit(
                state["question"], state["obtained_tools"], state["failed_tools"], state["run"], "tool_use_failed")
            return dict(state)
        # Conserver aussi les éléments de raisonnement renvoyés par Responses.
        state["messages"].extend(response.output)
        state["calls"] = [item for item in response.output if item.type == "function_call"]
        for call in state["calls"]:
            assistant._debug_tool_request(call)
        if not state["calls"]:
            state["answer"] = assistant._draft_answer(response, state)
            state["needs_verification"] = assistant._needs_verification(state)
            if not state["needs_verification"]:
                assistant._remember(state["question"], state["answer"])
        elif state["turn"] == MAX_TURNS - 1:
            assistant._debug(f"Échec : outils non exécutés, limite de {MAX_TURNS} tours atteinte.")
            state["answer"] = assistant._finish_at_step_limit(
                state["question"], state["obtained_tools"],
                state["failed_tools"] | {call.name for call in state["calls"]}, state["run"])
        return dict(state)

    def route_after_llm(state: GraphState) -> str:
        if state["answer"] is None:
            return "tools"  # Outils demandés, limite de tours non atteinte.
        return "verify" if state["needs_verification"] else END

    def tools(state: GraphState) -> dict:
        assistant._run_tool_calls(state["calls"], state)
        state["turn"] += 1
        return dict(state)

    def verify(state: GraphState) -> dict:
        answer = assistant._verify_answer(state["question"], state["answer"], state["tool_results"], state["run"])
        assistant._remember(state["question"], answer)
        return {"answer": answer}

    graph = StateGraph(state_schema)
    # input_schema explicite : sinon LangGraph lit l'annotation GraphState et retire les clés d'un état étendu.
    graph.add_node("llm", llm, input_schema=state_schema)
    graph.add_node("tools", tools, input_schema=state_schema)
    graph.add_node("verify", verify, input_schema=state_schema)
    graph.add_edge(START, "llm")
    graph.add_conditional_edges("llm", route_after_llm, {"tools": "tools", "verify": "verify", END: END})
    graph.add_edge("tools", "llm")
    graph.add_edge("verify", END)
    return graph.compile()


class GraphAssistant(FootballAssistant):
    """Même interface que FootballAssistant (ask, history, verify, rerank, last_run) ; boucle remplacée par le graphe."""

    engine = ENGINE
    # Au plus MAX_TURNS passages par llm, MAX_TURNS - 1 par tools et un par verify.
    recursion_limit = 2 * MAX_TURNS + 1

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.graph = self._build_graph()

    def _build_graph(self):
        return build_graph(self)  # Redéfini par multi_agent.py (routeur devant ce graphe).

    def _answer_question(self, question: str, run: RunRecord) -> str:
        run.engine = self.engine
        state = self._new_question_state(question, run)
        state.update(known_team_ids=self.known_team_ids, calls=[], answer=None, needs_verification=False)
        final = self.graph.invoke(state, {"recursion_limit": self.recursion_limit})
        if final["answer"] is None:
            raise AgentError(f"Limite de {MAX_TURNS} tours atteinte.", "turn_limit")
        return final["answer"]


def export_mermaid(path: Path = ROOT / GRAPH_FILE) -> str:
    """Écrit le graphe en Mermaid (draw_mermaid) pour le README et la présentation."""
    mermaid = build_graph(None).get_graph().draw_mermaid()
    path.write_text("# Graphe de l'agent LangGraph\n\n"
                    "Généré par `python graph_agent.py --mermaid` ; mêmes règles que la boucle d'agent.py.\n\n"
                    f"```mermaid\n{mermaid.rstrip()}\n```\n", encoding="utf-8")
    return mermaid


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Graphe LangGraph de l'agent")
    parser.add_argument("--mermaid", action="store_true", help=f"Écrit le graphe dans {GRAPH_FILE}")
    args = parser.parse_args()
    if not args.mermaid:
        parser.exit(1, "Rien à faire : --mermaid écrit le graphe. Pour poser une question : agent.py --engine langgraph.\n")
    print(export_mermaid())
    print(f"{GRAPH_FILE} écrit.")


if __name__ == "__main__":
    main()
