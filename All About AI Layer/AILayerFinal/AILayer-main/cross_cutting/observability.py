"""
Observability & Tracing — distributed trace IDs, audit logs, latency monitoring.
Planned backend: OpenTelemetry.
"""


def init_tracer(service_name: str):
    """Initialise the OpenTelemetry tracer for the given service."""
    # TODO: configure OTLP exporter
    raise NotImplementedError


def start_span(trace_id: str, agent_name: str, task_id: str | None = None):
    """Start a new span for an agent invocation."""
    # TODO: create and return an OTel span
    raise NotImplementedError


def record_latency(agent_name: str, duration_ms: float) -> None:
    """Record per-agent latency metric."""
    # TODO: emit metric to OTel metrics pipeline
    raise NotImplementedError


def audit_log(trace_id: str, event: str, payload: dict) -> None:
    """Append an immutable audit log entry."""
    # TODO: write to audit log store
    raise NotImplementedError
