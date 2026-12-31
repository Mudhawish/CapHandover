"""
Vision registrar — reads camera feed configuration from CAMERA_CONFIG_PATH
(a JSON file) and pushes one CatalogEntry per feed.

Camera config format (CAMERA_CONFIG_PATH):
[
  {
    "feed_id":    "building_a_entrance",
    "domain":     "surveillance",
    "stream_url": "rtsp://192.168.1.10:554/stream1",
    "type":       "RTSP",
    "location":   "Building A — Main Entrance",
    "capabilities": ["motion detection", "object counting", "face detection"]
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
    """Read the camera config file and return CatalogEntry objects."""
    config_path = settings.CAMERA_CONFIG_PATH

    if not config_path or not os.path.exists(config_path):
        logger.warning(
            "vision registrar: CAMERA_CONFIG_PATH not set or file missing — skipping"
        )
        return []

    try:
        with open(config_path, encoding="utf-8") as f:
            cameras: list[dict] = json.load(f)
    except Exception as exc:
        logger.error("vision registrar: failed to read camera config: %s", exc)
        return []

    entries: list[CatalogEntry] = []
    for cam in cameras:
        feed_id = cam.get("feed_id", "unknown_feed")
        domain = cam.get("domain", "surveillance")
        capabilities = cam.get("capabilities", [
            "Video analysis",
            "Object detection",
            "Scene understanding",
        ])
        entries.append(
            CatalogEntry(
                executor_type="vision",
                domain=domain,
                pg_schema=None,
                source_name=feed_id,
                source_type="camera_feed",
                schema_json={
                    "stream_url": cam.get("stream_url", ""),
                    "type": cam.get("type", ""),
                    "location": cam.get("location", ""),
                },
                capabilities=capabilities,
                registered_by="agents.executors.vision.registrar",
            )
        )

    logger.info("vision registrar: collected %d camera feed entries", len(entries))
    return entries
