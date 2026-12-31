"""
Pydantic models for the Capability Catalog.
Each executor registrar produces CatalogEntry objects; the service stores/retrieves them.
"""
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

SourceType = Literal[
    "sql_table",
    "sql_view",
    "lake_table",
    "document_collection",
    "api_endpoint",
    "camera_feed",
]

ExecutorType = Literal[
    "text_to_sql",
    "rag_retrieval",
    "data_lake",
    "vision",
    "api_tool",
]


class CatalogEntry(BaseModel):
    executor_type: ExecutorType
    domain: str = Field(description="e.g. surveillance, utilities, environmental, general")
    pg_schema: str | None = Field(
        default=None,
        description="PostgreSQL schema name — populated for sql_table/sql_view only",
    )
    source_name: str = Field(description="Table, collection, dataset, endpoint, or feed name")
    source_type: SourceType
    schema_json: dict[str, Any] = Field(
        description="Column/field definitions: {col_name: {type, description?, nullable?}}"
    )
    capabilities: list[str] = Field(
        default_factory=list,
        description="Natural-language descriptions of supported query patterns",
    )
    health_status: str = "active"
    registered_by: str = Field(description="Registrar module that wrote this entry")


class CatalogEntryRow(CatalogEntry):
    """CatalogEntry as returned from the DB (includes DB-generated fields)."""
    id: UUID
    last_registered: datetime


class CatalogSnapshot(BaseModel):
    """Structured view of the full catalog, grouped by executor type — fed to the Planner."""
    text_to_sql: list[CatalogEntryRow] = Field(default_factory=list)
    rag_retrieval: list[CatalogEntryRow] = Field(default_factory=list)
    data_lake: list[CatalogEntryRow] = Field(default_factory=list)
    vision: list[CatalogEntryRow] = Field(default_factory=list)
    api_tool: list[CatalogEntryRow] = Field(default_factory=list)

    def is_empty(self) -> bool:
        return not any([
            self.text_to_sql, self.rag_retrieval, self.data_lake,
            self.vision, self.api_tool,
        ])

    def as_prompt_section(self) -> str:
        """Render the snapshot as a concise text block for injection into the planner prompt."""
        if self.is_empty():
            return ""

        lines: list[str] = [
            "=== LIVE DATA CATALOG (fetched at plan time) ===",
        ]

        if self.text_to_sql:
            lines.append("\nSQL sources  [text_to_sql]:")
            for e in self.text_to_sql:
                cols = ", ".join(
                    f"{c} {v.get('type', '')}" if isinstance(v, dict) else f"{c} {v}"
                    for c, v in e.schema_json.items()
                )
                schema_prefix = f"schema={e.pg_schema}  " if e.pg_schema else ""
                lines.append(f"  {schema_prefix}table={e.source_name}   domain={e.domain}")
                lines.append(f"    cols: {cols}")
                if e.capabilities:
                    lines.append(f"    supports: {'; '.join(e.capabilities)}")
                lines.append(
                    f"    → input_params: {{schema: \"{e.pg_schema or ''}\", "
                    f"table: \"{e.source_name}\", query: \"<NL query>\"}}"
                )

        if self.data_lake:
            lines.append("\nData Lake sources  [data_lake]:")
            for e in self.data_lake:
                cols = ", ".join(e.schema_json.keys())
                lines.append(
                    f"  domain={e.domain}  dataset={e.source_name}   cols: {cols}  [Parquet/Delta]"
                )
                if e.capabilities:
                    lines.append(f"    supports: {'; '.join(e.capabilities)}")
                lines.append(
                    f"    → input_params: {{dataset_name: \"{e.source_name}\", query: \"<NL query>\"}}"
                )

        if self.rag_retrieval:
            lines.append("\nDocument collections  [rag_retrieval]:")
            for e in self.rag_retrieval:
                size = e.schema_json.get("chunk_count", "?")
                lines.append(
                    f"  domain={e.domain}  collection={e.source_name}   ~{size} chunks"
                )
                if e.capabilities:
                    lines.append(f"    supports: {'; '.join(e.capabilities)}")
                lines.append(
                    f"    → input_params: {{collection_name: \"{e.source_name}\", query: \"<NL query>\"}}"
                )

        if self.api_tool:
            lines.append("\nAPIs / Tools  [api_tool]:")
            for e in self.api_tool:
                methods = e.schema_json.get("methods", [])
                params = e.schema_json.get("params", [])
                lines.append(
                    f"  domain={e.domain}  endpoint={e.source_name}"
                    f"   methods: {', '.join(methods)}"
                    f"   params: {', '.join(params)}"
                )
                if e.capabilities:
                    lines.append(f"    supports: {'; '.join(e.capabilities)}")
                lines.append(
                    f"    → input_params: {{endpoint_name: \"{e.source_name}\", "
                    f"method: \"<one of: {', '.join(methods)}>\", params: {{...}}}}"
                )

        if self.vision:
            lines.append("\nCamera feeds  [vision]:")
            for e in self.vision:
                stream_url = e.schema_json.get("stream_url", "")
                feed_type = e.schema_json.get("type", "")
                lines.append(
                    f"  domain={e.domain}  feed={e.source_name}"
                    f"   type={feed_type}   url={stream_url}"
                )
                if e.capabilities:
                    lines.append(f"    supports: {'; '.join(e.capabilities)}")
                lines.append(
                    f"    → input_params: {{feed_id: \"{e.source_name}\", "
                    f"stream_url: \"{stream_url}\", task: \"<detection/analysis task>\"}}"
                )

        lines.append("\n=================================================")
        return "\n".join(lines)
