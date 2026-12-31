"""
Guardrails & Validation — input validation, schema enforcement, confidence thresholds.
Applied at every agent boundary.
"""
from typing import Any


def validate_input(data: Any, schema: dict) -> None:
    """Validate data against a JSON Schema; raise ValueError on failure."""
    # TODO: implement JSON Schema validation (e.g. jsonschema library)
    raise NotImplementedError


def enforce_confidence(score: float, threshold: float = 0.90) -> bool:
    """Return True if score meets threshold; caller decides whether to replan."""
    return score >= threshold


def sanitize_query(query: str) -> str:
    """Basic input sanitization for natural language queries."""
    # TODO: strip dangerous patterns, enforce length limits
    raise NotImplementedError
