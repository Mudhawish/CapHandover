"""
CatalogService — PostgreSQL CRUD for the capability_catalog table.
Uses psycopg3 (sync) to stay consistent with the rest of the project.
"""
import json
import logging
from uuid import UUID

import psycopg
import psycopg.rows

import config.settings as settings
from catalog.models import CatalogEntry, CatalogEntryRow, CatalogSnapshot

logger = logging.getLogger(__name__)

_DDL_TABLE = """
CREATE TABLE IF NOT EXISTS capability_catalog (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    executor_type   TEXT NOT NULL,
    domain          TEXT NOT NULL,
    pg_schema       TEXT,
    source_name     TEXT NOT NULL,
    source_type     TEXT NOT NULL,
    schema_json     JSONB NOT NULL,
    capabilities    TEXT[]  DEFAULT '{}',
    health_status   TEXT    DEFAULT 'active',
    last_registered TIMESTAMPTZ DEFAULT now(),
    registered_by   TEXT NOT NULL
);
"""

# Drop the old inline UNIQUE constraint (pg_schema NULL-equality bug) and replace
# it with a functional unique index that treats NULL pg_schema as empty string.
_DDL_DROP_OLD_CONSTRAINT = """
ALTER TABLE capability_catalog
    DROP CONSTRAINT IF EXISTS capability_catalog_executor_type_pg_schema_source_name_key;
"""

_DDL_UNIQUE_INDEX = """
CREATE UNIQUE INDEX IF NOT EXISTS capability_catalog_unique_idx
ON capability_catalog (executor_type, COALESCE(pg_schema, ''), source_name);
"""

# ON CONFLICT target must match the unique index expression exactly.
_CONFLICT_TARGET = "(executor_type, COALESCE(pg_schema, ''), source_name)"

_UPSERT_SQL = f"""
INSERT INTO capability_catalog
    (executor_type, domain, pg_schema, source_name, source_type,
     schema_json, capabilities, health_status, last_registered, registered_by)
VALUES
    (%(executor_type)s, %(domain)s, %(pg_schema)s, %(source_name)s, %(source_type)s,
     %(schema_json)s, %(capabilities)s, %(health_status)s, now(), %(registered_by)s)
ON CONFLICT {_CONFLICT_TARGET}
DO UPDATE SET
    domain          = EXCLUDED.domain,
    source_type     = EXCLUDED.source_type,
    schema_json     = EXCLUDED.schema_json,
    capabilities    = EXCLUDED.capabilities,
    health_status   = EXCLUDED.health_status,
    last_registered = now(),
    registered_by   = EXCLUDED.registered_by;
"""


def _connect() -> psycopg.Connection:
    return psycopg.connect(settings.POSTGRES_URL)


def _entry_to_row(e: CatalogEntry) -> dict:
    return {
        "executor_type": e.executor_type,
        "domain": e.domain,
        "pg_schema": e.pg_schema,
        "source_name": e.source_name,
        "source_type": e.source_type,
        "schema_json": json.dumps(e.schema_json),
        "capabilities": e.capabilities,
        "health_status": e.health_status,
        "registered_by": e.registered_by,
    }


class CatalogService:
    """All catalog DB operations. Instantiate once; methods open/close connections."""

    # ------------------------------------------------------------------
    # Schema bootstrap
    # ------------------------------------------------------------------

    @staticmethod
    def ensure_table() -> None:
        """
        Create the capability_catalog table if it does not exist, then ensure
        the correct unique index is in place (migrating away from the old
        inline UNIQUE constraint that mishandles NULL pg_schema values).
        """
        with _connect() as conn:
            conn.execute(_DDL_TABLE)
            conn.execute(_DDL_DROP_OLD_CONSTRAINT)
            conn.execute(_DDL_UNIQUE_INDEX)
            conn.commit()
        logger.debug("capability_catalog table and unique index ensured")

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    @staticmethod
    def upsert(entry: CatalogEntry) -> None:
        """
        Insert or update a catalog entry.
        Uniqueness key: (executor_type, COALESCE(pg_schema, ''), source_name).
        On conflict the row is fully replaced and last_registered is refreshed.
        """
        with _connect() as conn:
            conn.execute(_UPSERT_SQL, _entry_to_row(entry))
            conn.commit()

    @staticmethod
    def upsert_many(entries: list[CatalogEntry]) -> None:
        """Bulk upsert — opens one connection for all entries."""
        if not entries:
            return
        with _connect() as conn:
            conn.executemany(_UPSERT_SQL, [_entry_to_row(e) for e in entries])
            conn.commit()
        logger.info("Upserted %d catalog entries", len(entries))

    @staticmethod
    def replace_executor(executor_type: str, entries: list[CatalogEntry]) -> None:
        """
        Atomically replace all catalog entries for one executor type.
        Deletes existing rows and inserts the new batch in a single transaction,
        so stale entries (e.g. dropped tables, removed cameras) are always removed.

        If entries is empty the existing rows are left untouched — this preserves
        catalog state when a registrar temporarily returns nothing due to a transient
        upstream error.
        """
        if not entries:
            logger.warning(
                "replace_executor called with empty entries for %s — skipping to preserve existing catalog",
                executor_type,
            )
            return
        with _connect() as conn:
            conn.execute(
                "DELETE FROM capability_catalog WHERE executor_type = %s;",
                (executor_type,),
            )
            conn.executemany(_UPSERT_SQL, [_entry_to_row(e) for e in entries])
            conn.commit()
        logger.info("Replaced catalog: %s → %d entries", executor_type, len(entries))

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    @staticmethod
    def get_snapshot(active_only: bool = True) -> CatalogSnapshot:
        """
        Return the full catalog grouped by executor type.
        Raises nothing — returns an empty snapshot on DB error (graceful degradation).
        """
        try:
            where = "WHERE health_status = 'active'" if active_only else ""
            sql = f"""
            SELECT id, executor_type, domain, pg_schema, source_name, source_type,
                   schema_json, capabilities, health_status, last_registered, registered_by
            FROM capability_catalog
            {where}
            ORDER BY executor_type, domain, source_name;
            """
            with _connect() as conn:
                conn.row_factory = psycopg.rows.dict_row
                rows = conn.execute(sql).fetchall()
        except Exception as exc:
            logger.warning("CatalogService.get_snapshot failed: %s", exc)
            return CatalogSnapshot()

        grouped: dict[str, list[CatalogEntryRow]] = {
            "text_to_sql": [],
            "rag_retrieval": [],
            "data_lake": [],
            "vision": [],
            "api_tool": [],
        }
        for row in rows:
            entry = CatalogEntryRow(
                id=UUID(str(row["id"])),
                executor_type=row["executor_type"],
                domain=row["domain"],
                pg_schema=row["pg_schema"],
                source_name=row["source_name"],
                source_type=row["source_type"],
                schema_json=row["schema_json"] if isinstance(row["schema_json"], dict) else json.loads(row["schema_json"]),
                capabilities=list(row["capabilities"] or []),
                health_status=row["health_status"],
                last_registered=row["last_registered"],
                registered_by=row["registered_by"],
            )
            if entry.executor_type in grouped:
                grouped[entry.executor_type].append(entry)

        return CatalogSnapshot(**grouped)

    @staticmethod
    def get_status() -> dict:
        """Return row counts and last_registered per executor_type (for /catalog/status)."""
        try:
            sql = """
            SELECT executor_type,
                   COUNT(*)              AS total,
                   COUNT(*) FILTER (WHERE health_status = 'active') AS active,
                   MAX(last_registered)  AS last_registered
            FROM capability_catalog
            GROUP BY executor_type
            ORDER BY executor_type;
            """
            with _connect() as conn:
                conn.row_factory = psycopg.rows.dict_row
                rows = conn.execute(sql).fetchall()
            return {
                row["executor_type"]: {
                    "total": row["total"],
                    "active": row["active"],
                    "last_registered": row["last_registered"].isoformat() if row["last_registered"] else None,
                }
                for row in rows
            }
        except Exception as exc:
            logger.warning("CatalogService.get_status failed: %s", exc)
            return {"error": str(exc)}

    @staticmethod
    def delete_by_executor(executor_type: str) -> int:
        """Remove all entries for a given executor (used before a full re-registration)."""
        sql = "DELETE FROM capability_catalog WHERE executor_type = %s;"
        with _connect() as conn:
            cur = conn.execute(sql, (executor_type,))
            conn.commit()
            return cur.rowcount
