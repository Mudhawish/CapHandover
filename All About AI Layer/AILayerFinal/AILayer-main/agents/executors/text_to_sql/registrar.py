"""
Text-to-SQL registrar — introspects PostgreSQL information_schema and pushes
one CatalogEntry per table across all configured domain schemas.

Schemas are read from POSTGRES_SCHEMAS env var (comma-separated).
Each schema is treated as one domain (e.g. "smart_utilities", "surveillance").
"""
import logging

import psycopg

import config.settings as settings
from catalog.models import CatalogEntry

logger = logging.getLogger(__name__)

# Column query against information_schema — returns one row per column
_COLUMNS_SQL = """
SELECT
    c.table_schema,
    c.table_name,
    c.column_name,
    c.data_type,
    c.is_nullable,
    t.table_type
FROM information_schema.columns c
JOIN information_schema.tables  t
  ON t.table_schema = c.table_schema AND t.table_name = c.table_name
WHERE c.table_schema = ANY(%s)
  AND t.table_type   IN ('BASE TABLE', 'VIEW')
ORDER BY c.table_schema, c.table_name, c.ordinal_position;
"""


def collect() -> list[CatalogEntry]:
    """
    Introspect every table/view in the configured schemas and return
    one CatalogEntry per source.
    """
    schemas = [s.strip() for s in settings.POSTGRES_SCHEMAS.split(",") if s.strip()]
    if not schemas:
        logger.warning("text_to_sql registrar: POSTGRES_SCHEMAS is empty — nothing to register")
        return []

    try:
        conn = psycopg.connect(settings.POSTGRES_URL)
        rows = conn.execute(_COLUMNS_SQL, (schemas,)).fetchall()
        conn.close()
    except Exception as exc:
        logger.error("text_to_sql registrar: DB introspection failed: %s", exc)
        return []

    # Group columns by (schema, table)
    tables: dict[tuple[str, str], dict] = {}
    table_types: dict[tuple[str, str], str] = {}
    for schema, table, col, dtype, nullable, ttype in rows:
        key = (schema, table)
        if key not in tables:
            tables[key] = {}
            table_types[key] = ttype
        tables[key][col] = {"type": dtype, "nullable": nullable == "YES"}

    entries: list[CatalogEntry] = []
    for (schema, table), columns in tables.items():
        source_type = "sql_view" if table_types[(schema, table)] == "VIEW" else "sql_table"
        entries.append(
            CatalogEntry(
                executor_type="text_to_sql",
                domain=schema,
                pg_schema=schema,
                source_name=table,
                source_type=source_type,
                schema_json=columns,
                capabilities=[
                    f"Filter and aggregate {table} data",
                    f"Time-series queries on {table} (if timestamp column present)",
                    f"Join {table} with other tables in schema {schema}",
                ],
                registered_by="agents.executors.text_to_sql.registrar",
            )
        )

    logger.info("text_to_sql registrar: collected %d table entries", len(entries))
    return entries
