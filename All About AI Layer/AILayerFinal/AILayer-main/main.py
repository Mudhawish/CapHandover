"""
FastAPI application entrypoint.

Startup sequence:
  1. CatalogRegistry.startup() — ensures DB table + refreshes all executor registrars
     (skipped when CATALOG_REFRESH_ON_STARTUP=false)
  2. catalog_router mounted at /catalog
  3. /run endpoint exposes the full LangGraph pipeline

Run with:
    uvicorn main:app --reload
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

import config.settings as settings
from catalog.registry import CatalogRegistry
from catalog.router import catalog_router
from graph.build_graph import pipeline
from state.agent_state import AgentState

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.CATALOG_REFRESH_ON_STARTUP:
        logger.info("Running catalog startup registration…")
        CatalogRegistry.startup()
        logger.info("Catalog startup complete.")
    else:
        logger.info("CATALOG_REFRESH_ON_STARTUP=false — skipping catalog refresh.")
    yield


app = FastAPI(
    title="AI Multi-Agent System",
    description="End-to-end intelligent query processing pipeline",
    lifespan=lifespan,
)

app.include_router(catalog_router)


@app.post("/run", summary="Run the full agent pipeline")
def run_pipeline(request: dict) -> dict:
    """
    Execute the full gateway → planner → orchestrator → … → synthesis pipeline.

    Minimal request body:
        { "user_query": "...", "session_id": "..." }
    """
    initial_state: AgentState = {
        "user_query": request.get("user_query", ""),
        "session_id": request.get("session_id", "default"),
        "intent": [],
        "entities": {},
        "domain": "",
        "execution_dag": {},
        "catalog_context": {},
        "executor_results": {},
        "retry_counts": {},
        "aggregated_result": {},
        "final_response": "",
        "confidence_score": 0.0,
        "quality_report": {},
        "status": "running",
        "replan_requested": False,
        "replan_count": 0,
        "error": None,
    }
    result = pipeline.invoke(initial_state)
    return {
        "final_response": result.get("final_response"),
        "confidence_score": result.get("confidence_score"),
        "status": result.get("status"),
        "error": result.get("error"),
    }
