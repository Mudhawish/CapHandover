"""
Unit tests for the Planner Agent.
All tests mock _structured_llm directly — no live OpenAI key or DB required.
"""
from unittest.mock import MagicMock, patch

import pytest

import config.settings as settings
from agents.planner.models import ExecutionDAG, Task
from agents.planner.planner_agent import planner_agent
from catalog.models import CatalogSnapshot

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

VALID_TASK = Task(
    id="task_1",
    name="Query energy data",
    description="Retrieve energy consumption metrics for Building A this month",
    agent_assignment="text_to_sql",
    input_params={"building": "Building A", "metric": "energy_consumption", "period": "this month"},
    dependencies=[],
    priority="high",
    timeout_seconds=60,
)

VALID_DAG = ExecutionDAG(
    tasks=[VALID_TASK],
    execution_order=["task_1"],
)


def _base_state(**overrides) -> dict:
    state = {
        "user_query": "Show energy consumption for Building A this month",
        "session_id": "test-session",
        "intent": ["query_energy_data"],
        "entities": {"buildings": ["Building A"], "dates": ["this month"], "metrics": ["energy_consumption"]},
        "domain": "building_iot",
        "status": "running",
        "replan_requested": False,
        "replan_count": 0,
        "error": None,
        # downstream fields (not used by planner)
        "executor_results": {},
        "retry_counts": {},
        "aggregated_result": {},
        "final_response": "",
        "confidence_score": 0.0,
        "quality_report": {},
    }
    state.update(overrides)
    return state


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@patch("agents.planner.planner_agent.CatalogService")
@patch("agents.planner.planner_agent._structured_llm")
def test_basic_dag_output(mock_llm, mock_catalog):
    """Happy path: LLM returns a valid ExecutionDAG on the first attempt."""
    mock_llm.invoke.return_value = VALID_DAG
    mock_catalog.get_snapshot.return_value = CatalogSnapshot()

    result = planner_agent(_base_state())

    dag = result["execution_dag"]

    # Top-level structure
    assert "tasks" in dag
    assert "execution_order" in dag

    # Task content
    assert len(dag["tasks"]) == 1
    task = dag["tasks"][0]
    assert task["id"] == "task_1"
    assert task["agent_assignment"] in {
        "text_to_sql", "rag_retrieval", "data_lake", "vision", "api_tool"
    }

    # Execution order consistency: every ID in order must appear in tasks
    task_ids = {t["id"] for t in dag["tasks"]}
    for eid in dag["execution_order"]:
        assert eid in task_ids

    # Control-flow keys must be correctly set on success
    assert result["status"] == "running"
    assert result["replan_requested"] is False
    assert result["replan_count"] == 1
    assert result["error"] is None

    # LLM was invoked exactly once
    assert mock_llm.invoke.call_count == 1


@patch("agents.planner.planner_agent.CatalogService")
@patch("agents.planner.planner_agent._structured_llm")
def test_retry_on_parse_failure(mock_llm, mock_catalog):
    """On first LLM failure, agent retries with fallback prompt and succeeds."""
    mock_llm.invoke.side_effect = [
        Exception("Simulated parse error"),  # first attempt fails
        VALID_DAG,                            # retry succeeds
    ]
    mock_catalog.get_snapshot.return_value = CatalogSnapshot()

    result = planner_agent(_base_state())

    # Should have retried exactly once (two total calls)
    assert mock_llm.invoke.call_count == 2

    # Result should still be valid
    dag = result["execution_dag"]
    assert "tasks" in dag
    assert "execution_order" in dag

    # Control-flow keys must reflect success even after a retry
    assert result["status"] == "running"
    assert result["replan_requested"] is False
    assert result["replan_count"] == 1
    assert result["error"] is None


@patch("agents.planner.planner_agent.CatalogService")
@patch("agents.planner.planner_agent._structured_llm")
def test_replan_includes_feedback(mock_llm, mock_catalog):
    """When replan_requested=True, the user prompt must contain the rejection reason."""
    mock_llm.invoke.return_value = VALID_DAG
    mock_catalog.get_snapshot.return_value = CatalogSnapshot()

    state = _base_state(
        replan_requested=True,
        error="confidence score below threshold: 0.72",
    )
    planner_agent(state)

    # Grab the messages list passed to the first invoke call
    invocation_args = mock_llm.invoke.call_args
    messages = invocation_args[0][0]  # positional arg: list of messages

    # Find the HumanMessage content
    from langchain_core.messages import HumanMessage
    human_messages = [m for m in messages if isinstance(m, HumanMessage)]
    assert human_messages, "Expected at least one HumanMessage"
    human_content = human_messages[0].content

    # Rejection reason must appear in the prompt so the LLM can address it
    assert "confidence score below threshold: 0.72" in human_content


@patch("agents.planner.planner_agent.CatalogService")
@patch("agents.planner.planner_agent._structured_llm")
def test_double_failure_returns_failed_state(mock_llm, mock_catalog):
    """When both LLM attempts raise, the node must return status=failed — never crash."""
    mock_llm.invoke.side_effect = [
        Exception("first attempt error"),
        Exception("fallback attempt error"),
    ]
    mock_catalog.get_snapshot.return_value = CatalogSnapshot()

    result = planner_agent(_base_state())

    # Must not raise; must signal failure via state
    assert result["status"] == "failed"
    assert result["error"] is not None
    assert "fallback attempt error" in result["error"]
    # Graph key check: no exception was propagated
    assert mock_llm.invoke.call_count == 2


@patch("agents.planner.planner_agent.CatalogService")
@patch("agents.planner.planner_agent._structured_llm")
def test_replan_hard_stop(mock_llm, mock_catalog):
    """When replan_count >= MAX_REPLAN_ATTEMPTS the planner must fail immediately."""
    mock_catalog.get_snapshot.return_value = CatalogSnapshot()

    exhausted_state = _base_state(replan_count=settings.MAX_REPLAN_ATTEMPTS)
    result = planner_agent(exhausted_state)

    assert result["status"] == "failed"
    assert result["error"] is not None
    assert str(settings.MAX_REPLAN_ATTEMPTS) in result["error"]
    # LLM must never be called when the hard stop triggers
    mock_llm.invoke.assert_not_called()
