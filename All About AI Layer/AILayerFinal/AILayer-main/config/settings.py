"""
Central configuration — loaded from environment variables.
All secrets must be provided via environment; no hardcoded values.
"""
import os


# --- LLM ---
OPENAI_API_KEY: str = os.environ["OPENAI_API_KEY"]
LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o")
EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")

# --- Databases ---
POSTGRES_URL: str = os.environ["POSTGRES_URL"]
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")

# --- Vector Store ---
VECTOR_DB_URL: str = os.getenv("VECTOR_DB_URL", "")          # e.g. Qdrant endpoint

# --- Reranker ---
COHERE_API_KEY: str = os.getenv("COHERE_API_KEY", "")

# --- Data Lake ---
SPARK_MASTER: str = os.getenv("SPARK_MASTER", "local[*]")
DELTA_LAKE_PATH: str = os.getenv("DELTA_LAKE_PATH", "/data/delta")

# --- External Services ---
IOT_HUB_URL: str = os.getenv("IOT_HUB_URL", "")
MQTT_BROKER_URL: str = os.getenv("MQTT_BROKER_URL", "")

# --- Quality Thresholds ---
CONFIDENCE_THRESHOLD: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.90"))
MAX_EXECUTOR_RETRIES: int = int(os.getenv("MAX_EXECUTOR_RETRIES", "5"))
MAX_REPLAN_ATTEMPTS: int = int(os.getenv("MAX_REPLAN_ATTEMPTS", "3"))

# --- Capability Catalog ---
# Comma-separated PostgreSQL schemas the text_to_sql registrar will introspect.
# e.g. "smart_utilities,surveillance,environmental_monitoring"
POSTGRES_SCHEMAS: str = os.getenv("POSTGRES_SCHEMAS", "")
# Set to "false" to skip automatic catalog refresh on startup.
CATALOG_REFRESH_ON_STARTUP: bool = os.getenv("CATALOG_REFRESH_ON_STARTUP", "true").lower() == "true"
# Absolute path to the tool-definitions JSON file (api_tool registrar).
TOOL_DEFINITIONS_PATH: str = os.getenv("TOOL_DEFINITIONS_PATH", "")
# Absolute path to the camera-config JSON file (vision registrar).
CAMERA_CONFIG_PATH: str = os.getenv("CAMERA_CONFIG_PATH", "")

# --- Observability ---
OTLP_ENDPOINT: str = os.getenv("OTLP_ENDPOINT", "http://localhost:4317")
