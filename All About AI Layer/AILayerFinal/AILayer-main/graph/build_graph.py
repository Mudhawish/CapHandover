"""
LangGraph StateGraph assembly — wires all agents and edges into the full pipeline.

Flow:
  gateway → planner → orchestrator → executor_reviewer
  → results_aggregation_bus → reviewer_synthesis
  reviewer_synthesis → END  (confidence OK)
  reviewer_synthesis → planner  (replan requested)
"""
from langgraph.graph import StateGraph, END

from state.agent_state import AgentState
from agents.gateway.gateway_agent import gateway_agent
from agents.planner.planner_agent import planner_agent
from agents.orchestrator.orchestrator_agent import orchestrator_agent
from agents.executor_reviewer.executor_reviewer import executor_reviewer
from aggregation.results_bus import results_aggregation_bus
from agents.reviewer_synthesis.reviewer_synthesis_agent import reviewer_synthesis_agent


def should_replan(state: AgentState) -> str:
    """Conditional edge: route back to planner if synthesis requests a replan."""
    return "planner" if state.get("replan_requested") else END


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    # Register nodes
    graph.add_node("gateway", gateway_agent)
    graph.add_node("planner", planner_agent)
    graph.add_node("orchestrator", orchestrator_agent)
    graph.add_node("executor_reviewer", executor_reviewer)
    graph.add_node("results_aggregation_bus", results_aggregation_bus)
    graph.add_node("reviewer_synthesis", reviewer_synthesis_agent)

    # Linear edges
    graph.set_entry_point("gateway")
    graph.add_edge("gateway", "planner")
    graph.add_edge("planner", "orchestrator")
    graph.add_edge("orchestrator", "executor_reviewer")
    graph.add_edge("executor_reviewer", "results_aggregation_bus")

    # Conditional edge: replan or finish
    graph.add_conditional_edges("reviewer_synthesis", should_replan)
    graph.add_edge("results_aggregation_bus", "reviewer_synthesis")

    return graph.compile()


# Convenience: compiled graph instance
pipeline = build_graph()
