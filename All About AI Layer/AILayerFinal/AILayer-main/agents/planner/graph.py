"""
Standalone StateGraph for the Planner Agent.
Used for isolated testing and local execution of the planner step.

Production usage: import planner_agent node into the master graph at project root.
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from agents.planner.planner_agent import planner_agent
from state.agent_state import AgentState

# ---------------------------------------------------------------------------
# Error node — reached when planner sets status="failed"
# ---------------------------------------------------------------------------


def error_node(state: AgentState) -> AgentState:
    """Terminal node for failed planner executions. Passes state through unchanged."""
    return {**state}


# ---------------------------------------------------------------------------
# Routing function
# ---------------------------------------------------------------------------


def _route_after_planner(state: AgentState) -> str:
    if state.get("status") == "failed":
        return "error_node"
    return END


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------


def build_planner_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("planner_agent", planner_agent)
    graph.add_node("error_node", error_node)

    graph.add_edge(START, "planner_agent")

    graph.add_conditional_edges(
        "planner_agent",
        _route_after_planner,
        {
            "error_node": "error_node",
            END: END,
        },
    )

    graph.add_edge("error_node", END)

    return graph


# Compiled graph with in-memory checkpointer — ready for isolated testing
checkpointer = MemorySaver()
planner_graph = build_planner_graph().compile(checkpointer=checkpointer)
