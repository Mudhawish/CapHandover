"""
RAG Retrieval registrar — introspects Qdrant vector collections and pushes
one CatalogEntry per collection.

Collection metadata (domain, capabilities) is stored in Qdrant collection metadata
under the key "catalog_meta" or derived from the collection name convention:
  <domain>__<name>  →  domain=<domain>, source_name=<name>
  <name>            →  domain="general", source_name=<name>
"""
import logging

import config.settings as settings
from catalog.models import CatalogEntry

logger = logging.getLogger(__name__)


def _parse_collection_name(name: str) -> tuple[str, str]:
    """Split 'domain__collection_name' → (domain, collection_name)."""
    if "__" in name:
        domain, col = name.split("__", 1)
        return domain.strip(), col.strip()
    return "general", name


def collect() -> list[CatalogEntry]:
    """
    Connect to Qdrant and register each collection as a document_collection entry.
    """
    if not settings.VECTOR_DB_URL:
        logger.warning("rag_retrieval registrar: VECTOR_DB_URL not set — skipping")
        return []

    try:
        from qdrant_client import QdrantClient

        client = QdrantClient(url=settings.VECTOR_DB_URL)
        collections = client.get_collections().collections
    except Exception as exc:
        logger.error("rag_retrieval registrar: Qdrant connection failed: %s", exc)
        return []

    entries: list[CatalogEntry] = []
    for col in collections:
        try:
            info = client.get_collection(col.name)
            point_count: int = info.points_count or 0
            vector_size: int = (
                info.config.params.vectors.size
                if hasattr(info.config.params.vectors, "size")
                else 0
            )
            # Pull optional metadata stored on the collection
            meta: dict = {}
            if hasattr(info, "payload_schema") and info.payload_schema:
                meta = {k: str(v) for k, v in info.payload_schema.items()}

            domain, source_name = _parse_collection_name(col.name)

            entries.append(
                CatalogEntry(
                    executor_type="rag_retrieval",
                    domain=domain,
                    pg_schema=None,
                    source_name=source_name,
                    source_type="document_collection",
                    schema_json={
                        "chunk_count": point_count,
                        "vector_size": vector_size,
                        "payload_fields": meta,
                    },
                    capabilities=[
                        f"Semantic search over {source_name} documents",
                        f"Retrieve policy, manual, or report content from {domain} domain",
                        "Answer questions grounded in indexed documents",
                    ],
                    registered_by="agents.executors.rag_retrieval.registrar",
                )
            )
        except Exception as exc:
            logger.warning("rag_retrieval registrar: failed for collection %s: %s", col.name, exc)

    logger.info("rag_retrieval registrar: collected %d collection entries", len(entries))
    return entries
