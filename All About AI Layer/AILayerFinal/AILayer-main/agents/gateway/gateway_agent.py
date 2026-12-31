"""
Gateway Agent — entry point for all user requests.
Responsibilities: NLU, intent classification, entity extraction, domain routing.
"""
from state.agent_state import AgentState


def gateway_agent(state: AgentState) -> AgentState:
    """
    Process the raw user query and extract intent, entities, and domain.

    Input:  state["user_query"], state["session_id"]
    Output: state["intent"], state["entities"], state["domain"]
    """
    # TODO: implement NLU pipeline (LLM call for intent + entity extraction)
    # TODO: implement multi-turn session context management
    # TODO: implement domain routing decision
    raise NotImplementedError
