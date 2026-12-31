"""
Shared AgentState TypedDict — the single state object passed through
the entire LangGraph StateGraph.
"""
from typing import Any, TypedDict


class AgentState(TypedDict):
    # --- Input ---
    user_query: str                        # Raw natural language request
    session_id: str                        # Multi-turn session identifier

    # --- Gateway output ---
    intent: list[str]                      # Detected intents
    entities: dict[str, Any]              # Extracted entities (buildings, dates, metrics, devices)
    domain: str                            # Routed domain

    # --- Planner output ---
    execution_dag: dict[str, Any]         # DAG: tasks, dependencies, agent_assignments

    # --- Orchestrator / Executor outputs ---
    executor_results: dict[str, Any]      # keyed by task_id → raw result
    retry_counts: dict[str, int]          # keyed by task_id → retry count

    # --- Aggregation output ---
    aggregated_result: dict[str, Any]     # Merged, deduplicated, confidence-tagged

    # --- Synthesis output ---
    final_response: str                    # Final validated response for the user
    confidence_score: float               # Overall confidence (target ≥ 0.90)
    quality_report: dict[str, Any]        # Hallucination check, sources, format

    # --- Catalog ---
    catalog_context: dict[str, Any]       # Live data-source snapshot injected by Planner

    # --- Control flow ---
    status: str                           # "running" | "failed"
    replan_requested: bool                # Synthesis → Planner feedback loop trigger
    replan_count: int                     # Number of plan attempts so far (hard-stop guard)
    error: str | None                     # Last error message, if any
