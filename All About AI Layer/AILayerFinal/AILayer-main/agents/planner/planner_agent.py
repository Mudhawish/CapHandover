"""
Planner Agent — converts intent + entities into a structured Execution DAG.
Uses GPT-4o with Chain-of-Thought reasoning and structured output (json_schema).
"""
import json
from typing import cast

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

import config.settings as settings
from agents.planner.models import ExecutionDAG
from catalog.catalog_service import CatalogService
from state.agent_state import AgentState

_MAX_REPLAN_ATTEMPTS = settings.MAX_REPLAN_ATTEMPTS

# ---------------------------------------------------------------------------
# Module-level LLM instances — created once on import, reused on every call
# ---------------------------------------------------------------------------

_llm = ChatOpenAI(
    model=settings.LLM_MODEL,
    api_key=settings.OPENAI_API_KEY,
    temperature=0,
)
_structured_llm = _llm.with_structured_output(ExecutionDAG, method="json_schema")

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are an expert task planner for an AI multi-agent system that processes \
IoT, energy, and building-management queries.

Your job: decompose a user's intent into a minimal set of independent sub-tasks \
and return a structured Execution DAG.

Available executor agents — choose the most specific fit:
  • text_to_sql    — SQL queries on PostgreSQL / TimescaleDB (structured IoT metrics, \
time-series sensor data, relational records)
  • rag_retrieval  — Semantic search over document / knowledge-base stores \
(manuals, policies, historical reports)
  • data_lake      — Large-scale Parquet / Delta Lake queries via Spark SQL / Presto \
(raw bulk IoT logs, historical batch data)
  • vision         — Image or video analysis via a Vision Language Model \
(camera footage, RTSP streams, OCR)
  • api_tool       — External REST / MQTT / gRPC service calls \
(IoT Hub, SCADA, Weather API, real-time device status)

Required input_params keys per executor type:
  • text_to_sql  : {query: str, schema: str, table: str, filters?: dict}
  • rag_retrieval: {collection_name: str, query: str, top_k?: int}
  • data_lake    : {dataset_name: str, query: str, filters?: dict}
  • vision       : {feed_id: str, stream_url: str, task: str}
  • api_tool     : {endpoint_name: str, method: str, params?: dict}

CATALOG USAGE RULES (apply when the LIVE DATA CATALOG section is present below):
  C1. Always prefer catalog entries whose domain matches the detected domain.
  C2. Copy the exact source name into the relevant input_params key
      (table/collection_name/dataset_name/feed_id/endpoint_name) — never invent names.
  C3. For text_to_sql tasks copy both schema and table from the catalog entry.
  C4. For vision tasks copy both feed_id and stream_url from the catalog entry.
  C5. For api_tool tasks the method value must be one of the listed catalog methods.
  C6. If no catalog entry matches a required data source, still produce the task but
      leave the source-name key empty and note it in the task description.

DAG rules:
1. Create one task per logical sub-goal; avoid unnecessary granularity.
2. Populate `dependencies` with the IDs of tasks that must finish first.
3. Set `execution_order` to a topologically sorted list of all task IDs \
   (tasks with no dependencies first).
4. Use priority "high" only for the task the user will perceive as primary.
5. Keep `timeout_seconds` realistic: sql/rag 60, data_lake 300, vision 120, api_tool 30.
"""

_USER_PROMPT_TEMPLATE = """\
Decompose the following request into an Execution DAG.

Intent:    {intent}
Entities:  {entities}
Domain:    {domain}

Think step by step:
1. What distinct sub-tasks are needed?
2. Which tasks can run in parallel (no data dependency between them)?
3. Which tasks need results from another task before they can start?
4. What executor agent fits each task best?
5. For each task: find the matching entry in the LIVE DATA CATALOG (if present) and \
copy the exact source name (table/collection_name/dataset_name/feed_id/endpoint_name) \
and any other required fields into input_params.

Return a valid ExecutionDAG JSON.\
"""

_FALLBACK_USER_PROMPT_TEMPLATE = """\
Create a minimal Execution DAG for this request.

Intent:    {intent}
Entities:  {entities}
Domain:    {domain}

Return a valid ExecutionDAG JSON with at least one task.\
"""

_REPLAN_SUFFIX = """\

IMPORTANT — this is a re-plan request. The previous plan was rejected.
Reason: {reason}
Produce a revised DAG that addresses the issue.\
"""

# ---------------------------------------------------------------------------
# Agent function
# ---------------------------------------------------------------------------


def planner_agent(state: AgentState) -> AgentState:
    """
    Build an Execution DAG from the Gateway's output.

    Input:  state["intent"], state["entities"], state["domain"]
    Output: state["execution_dag"], state["catalog_context"]
    """
    # Hard stop: never loop more than MAX_REPLAN_ATTEMPTS times
    replan_count: int = state.get("replan_count", 0)
    if replan_count >= _MAX_REPLAN_ATTEMPTS:
        return {
            **state,
            "status": "failed",
            "error": (
                f"Maximum replan attempts ({_MAX_REPLAN_ATTEMPTS}) exceeded. "
                "Aborting to prevent infinite loop."
            ),
        }

    # Fetch live catalog snapshot and render it for the LLM
    snapshot = CatalogService.get_snapshot()
    catalog_section = snapshot.as_prompt_section()
    system_content = (
        _SYSTEM_PROMPT + "\n\n" + catalog_section if catalog_section else _SYSTEM_PROMPT
    )

    intent_str = json.dumps(state["intent"])
    entities_str = json.dumps(state["entities"])
    domain_str = state["domain"]

    # Build primary user prompt — append replan feedback if applicable
    user_content = _USER_PROMPT_TEMPLATE.format(
        intent=intent_str,
        entities=entities_str,
        domain=domain_str,
    )
    if state.get("replan_requested") and state.get("error"):
        user_content += _REPLAN_SUFFIX.format(reason=state["error"])

    primary_messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=user_content),
    ]

    # First attempt
    try:
        dag: ExecutionDAG = cast(ExecutionDAG, _structured_llm.invoke(primary_messages))
    except Exception as primary_exc:
        # Fallback with a simpler prompt; wrap in its own try/except
        fallback_content = _FALLBACK_USER_PROMPT_TEMPLATE.format(
            intent=intent_str,
            entities=entities_str,
            domain=domain_str,
        )
        fallback_messages = [
            SystemMessage(content=system_content),
            HumanMessage(content=fallback_content),
        ]
        try:
            dag = cast(ExecutionDAG, _structured_llm.invoke(fallback_messages))
        except Exception as fallback_exc:
            return {
                **state,
                "status": "failed",
                "error": (
                    f"Planner failed on both LLM attempts. "
                    f"Primary: {primary_exc!r} | Fallback: {fallback_exc!r}"
                ),
            }

    # Success — reset control-flow keys and increment the attempt counter
    return {
        **state,
        "execution_dag": dag.model_dump(),
        "catalog_context": snapshot.model_dump(mode="json"),
        "status": "running",
        "replan_requested": False,
        "replan_count": replan_count + 1,
        "error": None,
    }
