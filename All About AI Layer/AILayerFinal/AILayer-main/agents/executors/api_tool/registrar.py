"""
API & Tool registrar — reads tool definitions from TOOL_DEFINITIONS_PATH
(a JSON file) and pushes one CatalogEntry per tool/endpoint.

Tool definitions format (TOOL_DEFINITIONS_PATH):
[
  {
    "name":       "weather_api",
    "domain":     "utilities",
    "methods":    ["GET /current", "GET /forecast"],
    "params":     ["location", "date_range", "units"],
    "base_url":   "https://api.weather.example.com/v2",
    "protocol":   "REST",
    "capabilities": ["current weather lookup", "multi-day forecast", "historical weather data"]
  },
  {
    "name":       "iot_hub",
    "domain":     "utilities",
    "methods":    ["GET /devices", "POST /command"],
    "params":     ["device_id", "metric", "time_range"],
    "base_url":   "",
    "protocol":   "MQTT",
    "capabilities": ["real-time device status", "send control commands", "telemetry history"]
  }
]
"""
import json
import logging
import os

import config.settings as settings
from catalog.models import CatalogEntry

logger = logging.getLogger(__name__)


def collect() -> list[CatalogEntry]:
    """Read tool definitions and return CatalogEntry objects."""
    config_path = settings.TOOL_DEFINITIONS_PATH

    if not config_path or not os.path.exists(config_path):
        logger.warning(
            "api_tool registrar: TOOL_DEFINITIONS_PATH not set or file missing — skipping"
        )
        return []

    try:
        with open(config_path, encoding="utf-8") as f:
            tools: list[dict] = json.load(f)
    except Exception as exc:
        logger.error("api_tool registrar: failed to read tool definitions: %s", exc)
        return []

    entries: list[CatalogEntry] = []
    for tool in tools:
        name = tool.get("name", "unknown_tool")
        domain = tool.get("domain", "general")
        capabilities = tool.get("capabilities", [f"Call {name} API"])
        entries.append(
            CatalogEntry(
                executor_type="api_tool",
                domain=domain,
                pg_schema=None,
                source_name=name,
                source_type="api_endpoint",
                schema_json={
                    "methods": tool.get("methods", []),
                    "params": tool.get("params", []),
                    "base_url": tool.get("base_url", ""),
                    "protocol": tool.get("protocol", "REST"),
                },
                capabilities=capabilities,
                registered_by="agents.executors.api_tool.registrar",
            )
        )

    logger.info("api_tool registrar: collected %d tool entries", len(entries))
    return entries
