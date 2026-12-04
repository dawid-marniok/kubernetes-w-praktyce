"""OpenTelemetry for the worker: OTLP export only when an endpoint is set.

Trace context (traceparent) arrives in SQS message attributes from orders-api,
so one order is a single trace: HTTP request -> payments / Postgres / SQS -> worker -> S3.
"""

import contextlib
import logging
import os

log = logging.getLogger("worker.telemetry")

_tracer = None


def setup_tracing() -> None:
    global _tracer
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
    except Exception as exc:  # pragma: no cover - otel optional
        log.warning("OpenTelemetry not available, tracing disabled", extra={"error": str(exc)})
        return

    resource = Resource.create({
        "service.name": os.getenv("OTEL_SERVICE_NAME", "worker"),
        "service.version": os.getenv("APP_VERSION", "0.0.0-dev"),
    })
    provider = TracerProvider(resource=resource)
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.trace.export import BatchSpanProcessor

            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        except Exception as exc:  # pragma: no cover
            log.warning("Failed to enable OTLP export", extra={"error": str(exc)})
    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer("kantyna.worker")

    try:
        # S3 PutObject i SQS DeleteMessage jako spany klienta
        from opentelemetry.instrumentation.botocore import BotocoreInstrumentor

        BotocoreInstrumentor().instrument()
    except Exception as exc:  # pragma: no cover
        log.warning("botocore instrumentation failed", extra={"error": str(exc)})


def quiet():
    """Bez spanów: long polling i odczyt głębokości kolejki (co 20-30 s) zaśmieciłyby Tempo."""
    try:
        from opentelemetry.instrumentation.utils import suppress_instrumentation

        return suppress_instrumentation()
    except Exception:  # pragma: no cover
        return contextlib.nullcontext()


def consume_span(message: dict, queue_url: str):
    """Span CONSUMER przetwarzania wiadomości, dziecko spana z orders-api (traceparent w atrybutach)."""
    if _tracer is None:
        return contextlib.nullcontext()
    from opentelemetry.propagate import extract
    from opentelemetry.trace import SpanKind

    carrier = {
        k: v.get("StringValue", "")
        for k, v in (message.get("MessageAttributes") or {}).items()
        if v.get("DataType") == "String"
    }
    return _tracer.start_as_current_span(
        "orders process",
        context=extract(carrier),
        kind=SpanKind.CONSUMER,
        attributes={
            "messaging.system": "aws_sqs",
            "messaging.operation": "process",
            "messaging.destination.name": queue_url.rsplit("/", 1)[-1],
            "messaging.message.id": message.get("MessageId", ""),
        },
    )


def span(name: str, **attributes):
    if _tracer is None:
        return contextlib.nullcontext()
    return _tracer.start_as_current_span(name, attributes=attributes)


def set_attributes(**attributes) -> None:
    try:
        from opentelemetry import trace

        trace.get_current_span().set_attributes({k: v for k, v in attributes.items() if v is not None})
    except Exception:  # pragma: no cover
        pass


def mark_error(exc: Exception) -> None:
    try:
        from opentelemetry import trace
        from opentelemetry.trace import Status, StatusCode

        current = trace.get_current_span()
        current.record_exception(exc)
        current.set_status(Status(StatusCode.ERROR, str(exc)))
    except Exception:  # pragma: no cover
        pass


def current_ids() -> tuple:
    try:
        from opentelemetry import trace

        ctx = trace.get_current_span().get_span_context()
        if ctx.is_valid:
            return format(ctx.trace_id, "032x"), format(ctx.span_id, "016x")
    except Exception:  # pragma: no cover
        pass
    return None, None
