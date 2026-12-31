"""
CatalogRegistry — orchestrates all executor registrars.

Trigger points:
  1. Startup:  call CatalogRegistry.startup()  from your app lifespan hook.
  2. Manual:   POST /catalog/refresh  (via catalog/router.py).
  3. Failure:  executor_reviewer calls CatalogRegistry.refresh(executor_type="text_to_sql")
               after exhausting retries, so the catalog reflects the current source state.
"""
import importlib
import logging
from typing import Protocol, runtime_checkable

from catalog.catalog_service import CatalogService
from catalog.models import CatalogEntry

logger = logging.getLogger(__name__)

# Mapping from executor_type → registrar module path
_REGISTRAR_MODULES: dict[str, str] = {
    "text_to_sql":   "agents.executors.text_to_sql.registrar",
    "rag_retrieval": "agents.executors.rag_retrieval.registrar",
    "data_lake":     "agents.executors.data_lake.registrar",
    "vision":        "agents.executors.vision.registrar",
    "api_tool":      "agents.executors.api_tool.registrar",
}


@runtime_checkable
class Registrar(Protocol):
    """Every registrar module must expose a top-level `collect()` function."""

    def collect(self) -> list[CatalogEntry]:
        ...


def _load_registrar(executor_type: str) -> Registrar | None:
    module_path = _REGISTRAR_MODULES.get(executor_type)
    if not module_path:
        logger.warning("No registrar registered for executor_type=%s", executor_type)
        return None
    try:
        module = importlib.import_module(module_path)
        if not hasattr(module, "collect"):
            logger.warning("%s has no collect() function — skipping", module_path)
            return None
        return module  # type: ignore[return-value]
    except Exception as exc:
        logger.warning("Failed to import registrar %s: %s", module_path, exc)
        return None


class CatalogRegistry:
    """Static-method class — no instance state needed."""

    @staticmethod
    def startup() -> None:
        """
        Called once at application startup.
        Ensures the DB table exists, then refreshes all executors.
        """
        try:
            CatalogService.ensure_table()
        except Exception as exc:
            logger.error("Could not ensure capability_catalog table: %s", exc)
            return
        CatalogRegistry.refresh()

    @staticmethod
    def refresh(executor_type: str | None = None) -> dict[str, int]:
        """
        Re-register catalog entries.

        Args:
            executor_type: If given, refresh only that executor.
                           If None, refresh all executors.

        Returns:
            Dict of {executor_type: entry_count} for each refreshed executor.
        """
        targets = (
            [executor_type]
            if executor_type
            else list(_REGISTRAR_MODULES.keys())
        )
        results: dict[str, int] = {}

        for et in targets:
            registrar = _load_registrar(et)
            if registrar is None:
                results[et] = 0
                continue
            try:
                entries: list[CatalogEntry] = registrar.collect()
                CatalogService.replace_executor(et, entries)
                results[et] = len(entries)
                logger.info("Catalog refresh: %s → %d entries", et, len(entries))
            except Exception as exc:
                logger.error("Registrar %s failed during refresh: %s", et, exc)
                results[et] = -1  # -1 signals failure for that executor

        return results
