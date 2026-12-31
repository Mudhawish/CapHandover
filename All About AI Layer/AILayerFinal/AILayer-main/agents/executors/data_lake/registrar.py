"""
Data Lake registrar — reads a catalog manifest JSON file that describes the
Delta Lake / Parquet datasets and pushes one CatalogEntry per dataset.

Manifest format (DELTA_LAKE_PATH/catalog_manifest.json):
[
  {
    "domain":       "environmental",
    "dataset":      "air_quality_hourly",
    "path":         "/data/delta/environmental/air_quality_hourly",
    "format":       "delta",
    "columns": {
      "station_id": "STRING",
      "pm25":       "FLOAT",
      "co2":        "FLOAT",
      "temperature":"FLOAT",
      "ts":         "TIMESTAMP"
    },
    "capabilities": ["hourly air quality aggregation", "station-level trend analysis"]
  }
]

If the manifest does not exist, registration is skipped (not an error).
"""
import json
import logging
import os

import config.settings as settings
from catalog.models import CatalogEntry

logger = logging.getLogger(__name__)

_MANIFEST_FILENAME = "catalog_manifest.json"


def collect() -> list[CatalogEntry]:
    """Read the Delta Lake catalog manifest and return CatalogEntry objects."""
    manifest_path = os.path.join(settings.DELTA_LAKE_PATH, _MANIFEST_FILENAME)

    if not os.path.exists(manifest_path):
        logger.warning(
            "data_lake registrar: manifest not found at %s — skipping", manifest_path
        )
        return []

    try:
        with open(manifest_path, encoding="utf-8") as f:
            datasets: list[dict] = json.load(f)
    except Exception as exc:
        logger.error("data_lake registrar: failed to read manifest: %s", exc)
        return []

    entries: list[CatalogEntry] = []
    for ds in datasets:
        domain = ds.get("domain", "general")
        dataset = ds.get("dataset", "unknown")
        columns = ds.get("columns", {})
        capabilities = ds.get("capabilities", [
            f"Large-scale batch queries on {dataset}",
            f"Historical trend analysis in {domain} domain",
        ])
        entries.append(
            CatalogEntry(
                executor_type="data_lake",
                domain=domain,
                pg_schema=None,
                source_name=dataset,
                source_type="lake_table",
                schema_json=columns,
                capabilities=capabilities,
                registered_by="agents.executors.data_lake.registrar",
            )
        )

    logger.info("data_lake registrar: collected %d dataset entries", len(entries))
    return entries
