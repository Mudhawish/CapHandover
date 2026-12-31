"""
FastAPI router for catalog trigger endpoints.

Mount into your app:
    from catalog.router import catalog_router
    app.include_router(catalog_router)

Endpoints:
    POST /catalog/refresh                  — full refresh (all executors)
    POST /catalog/refresh/{executor_type}  — refresh one executor
    GET  /catalog/status                   — row counts + last_registered per executor
"""
import logging

from fastapi import APIRouter, HTTPException, Path

from catalog.catalog_service import CatalogService
from catalog.registry import CatalogRegistry, _REGISTRAR_MODULES

logger = logging.getLogger(__name__)

catalog_router = APIRouter(prefix="/catalog", tags=["catalog"])


@catalog_router.post("/refresh", summary="Refresh full catalog (all executors)")
def refresh_all() -> dict:
    """
    Triggers re-registration of all executor registrars.
    Safe to call at startup, manually, or from external CI/CD pipelines.
    """
    results = CatalogRegistry.refresh()
    failed = [et for et, count in results.items() if count < 0]
    return {
        "status": "ok" if not failed else "partial",
        "refreshed": results,
        "failed_executors": failed,
    }


@catalog_router.post(
    "/refresh/{executor_type}",
    summary="Refresh catalog for a single executor",
)
def refresh_executor(
    executor_type: str = Path(
        ...,
        description="One of: text_to_sql, rag_retrieval, data_lake, vision, api_tool",
    ),
) -> dict:
    """
    Refreshes catalog entries for the specified executor only.
    Called internally by executor_reviewer on persistent failure.
    """
    if executor_type not in _REGISTRAR_MODULES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown executor_type '{executor_type}'. "
                   f"Valid values: {list(_REGISTRAR_MODULES.keys())}",
        )
    results = CatalogRegistry.refresh(executor_type=executor_type)
    count = results.get(executor_type, 0)
    return {
        "status": "ok" if count >= 0 else "error",
        "executor_type": executor_type,
        "entries_registered": count,
    }


@catalog_router.get("/status", summary="View catalog entry counts per executor")
def catalog_status() -> dict:
    """Returns row counts and last_registered timestamps per executor type."""
    return CatalogService.get_status()
