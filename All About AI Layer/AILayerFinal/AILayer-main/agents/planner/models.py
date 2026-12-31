"""
Pydantic models for the Planner Agent's Execution DAG output.
Imported by the Orchestrator to parse and dispatch tasks.
"""
from typing import Literal

from pydantic import BaseModel, Field

AgentType = Literal["text_to_sql", "rag_retrieval", "data_lake", "vision", "api_tool"]


class Task(BaseModel):
    id: str = Field(description="Unique task identifier, e.g. 'task_1'")
    name: str = Field(description="Short human-readable task name")
    description: str = Field(description="What this task must accomplish")
    agent_assignment: AgentType = Field(
        description=(
            "Executor agent to handle this task. "
            "text_to_sql: SQL queries on PostgreSQL/TimescaleDB; "
            "rag_retrieval: document/knowledge-base lookups; "
            "data_lake: large-scale Parquet/Delta Lake queries via Spark; "
            "vision: image or video analysis via VLM; "
            "api_tool: external REST/MQTT/gRPC service calls (IoT Hub, SCADA, Weather)."
        )
    )
    input_params: dict = Field(
        default_factory=dict,
        description=(
            "Key-value parameters forwarded to the executor agent. "
            "Required keys per executor type — use exact names from the catalog: "
            "text_to_sql: {query: str, schema: str, table: str, filters?: dict}; "
            "rag_retrieval: {collection_name: str, query: str, top_k?: int}; "
            "data_lake: {dataset_name: str, query: str, filters?: dict}; "
            "vision: {feed_id: str, stream_url: str, task: str}; "
            "api_tool: {endpoint_name: str, method: str, params?: dict}. "
            "Always populate 'schema'/'table'/'collection_name'/'dataset_name'/'feed_id'/"
            "'endpoint_name' directly from the LIVE DATA CATALOG entries above."
        ),
    )
    dependencies: list[str] = Field(
        default_factory=list,
        description="IDs of tasks that must complete successfully before this task runs",
    )
    priority: Literal["high", "medium", "low"] = Field(
        default="medium",
        description="Execution priority hint for the Orchestrator",
    )
    timeout_seconds: int = Field(
        default=300,
        description="Maximum wall-clock time budget for this task in seconds",
    )


class ExecutionDAG(BaseModel):
    tasks: list[Task] = Field(description="All decomposed sub-tasks")
    execution_order: list[str] = Field(
        description=(
            "Topologically sorted list of task IDs. "
            "Tasks with no dependencies come first; "
            "tasks that depend on others come after their dependencies."
        )
    )
