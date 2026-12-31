"""
Text-to-SQL Executor Agent — translates NL queries to SQL and executes them.
Connects directly to PostgreSQL / TimescaleDB.
"""
from state.agent_state import AgentState


def text_to_sql_agent(state: AgentState, task: dict) -> dict:
    """
    Generate and execute a SQL query for the given task.

    Returns a raw result dict to be stored in state["executor_results"][task_id].
    """
    # TODO: introspect DB schema
    # TODO: generate SQL via LLM
    # TODO: validate SQL (syntax + explain plan)
    # TODO: execute query and return results
    # TODO: auto-retry on syntax errors
    raise NotImplementedError
