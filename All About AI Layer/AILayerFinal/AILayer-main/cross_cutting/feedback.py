"""
Feedback & Learning — collects user feedback and agent performance metrics
to drive continuous improvement of routing and quality.
"""


def record_user_feedback(session_id: str, rating: int, comments: str = "") -> None:
    """Persist user feedback for a completed session."""
    # TODO: write to feedback store
    raise NotImplementedError


def record_routing_accuracy(intent: str, predicted_agents: list[str], correct: bool) -> None:
    """Track whether the planner routed to the correct executor agents."""
    # TODO: emit metric
    raise NotImplementedError


def record_agent_performance(agent_id: str, task_id: str, quality_score: float) -> None:
    """Track per-agent quality scores for trend analysis."""
    # TODO: emit metric
    raise NotImplementedError
