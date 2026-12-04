"""OpenTelemetry for loadgen: every synthetic request starts a trace (root span here).

httpx instrumentation adds a CLIENT span and the traceparent header, so the trace continues
in web (nginx) and orders-api. OTLP export only when OTEL_EXPORTER_OTLP_ENDPOINT is set.
"""

import contextlib
import logging
import os

log = logging.getLogger("loadgen.telemetry")

_tracer = None


def setup_tracing() -> None:
    global _tracer
    if not os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except Exception as exc:  # pragma: no cover - otel optional
        log.warning("OpenTelemetry not available, tracing disabled", extra={"error": str(exc)})
        return

    provider = TracerProvider(resource=Resource.create({
        "service.name": os.getenv("OTEL_SERVICE_NAME", "loadgen"),
        "service.version": os.getenv("APP_VERSION", "0.0.0-dev"),
    }))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(), max_queue_size=8192))
    trace.set_tracer_provider(provider)
    HTTPXClientInstrumentor().instrument()
    _tracer = trace.get_tracer("kantyna.loadgen")


def request_span(endpoint: str, method: str, path: str):
    if _tracer is None:
        return contextlib.nullcontext()
    return _tracer.start_as_current_span(
        f"klient {endpoint}",
        attributes={"kantyna.loadgen.endpoint": endpoint, "http.request.method": method, "url.path": path},
    )


def record_status(span, status_code: int) -> None:
    """Kod odpowiedzi na spanie klienta; 5xx = błąd (czerwony trace w Tempo)."""
    if span is None or not hasattr(span, "set_attribute"):
        return
    span.set_attribute("http.response.status_code", status_code)
    if status_code >= 500:
        from opentelemetry.trace import Status, StatusCode

        span.set_status(Status(StatusCode.ERROR, f"HTTP {status_code}"))
