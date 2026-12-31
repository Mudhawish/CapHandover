"""
Reviewer & Synthesis Agent — final quality check and response generation.
Performs hallucination detection, conflict resolution, and confidence scoring.
If confidence < threshold, triggers a re-plan back to the Planner Agent.
"""
CONFIDENCE_THRESHOLD = 0.90

from state.agent_state import AgentState


def reviewer_synthesis_agent(state: AgentState) -> AgentState:
    """
    Validate aggregated results and compose the final user-facing response.

    Input:  state["aggregated_result"]
    Output: state["final_response"], state["confidence_score"],
            state["quality_report"], state["replan_requested"]
    """
    # TODO: hallucination detection via LLM (GPT-4o)
    # TODO: cross-source validation and conflict resolution
    # TODO: confidence scoring
    # TODO: set replan_requested = True if confidence < CONFIDENCE_THRESHOLD
    # TODO: compose final response (Markdown / JSON / SSE stream)
    raise NotImplementedError
