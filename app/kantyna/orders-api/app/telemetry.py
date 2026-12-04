"""OpenTelemetry setup. OTLP export is enabled only when an endpoint is set."""
from __future__ import annotations

import contextlib
import logging
import re

from .config import settings

log = logging.getLogger("orders-api.telemetry")


def setup_tracing(app) -> None:
    """Instrument FastAPI, httpx, botocore and psycopg. Export OTLP only if configured."""
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    except Exception as exc:  # pragma: no cover - otel optional
        log.warning("OpenTelemetry not available, tracing disabled", extra={"error": str(exc)})
        return

    resource = Resource.create({"service.name": settings.service_name, "service.version": settings.version})
    provider = TracerProvider(resource=resource)

    if settings.otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.trace.export import BatchSpanProcessor

            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
            log.info("OTLP trace export enabled", extra={"endpoint": settings.otlp_endpoint})
        except Exception as exc:  # pragma: no cover
            log.warning("Failed to enable OTLP export", extra={"error": str(exc)})

    trace.set_tracer_provider(provider)

    try:
        FastAPIInstrumentor.instrument_app(app, excluded_urls="healthz,readyz,metrics")
        HTTPXClientInstrumentor().instrument()
    except Exception as exc:  # pragma: no cover
        log.warning("HTTP instrumentation failed", extra={"error": str(exc)})

    try:
        # wywołania AWS (SQS SendMessage) jako spany klienta
        from opentelemetry.instrumentation.botocore import BotocoreInstrumentor

        BotocoreInstrumentor().instrument()
    except Exception as exc:  # pragma: no cover
        log.warning("botocore instrumentation failed", extra={"error": str(exc)})

    # Postgres: własny kursor (traced_cursor_class), bo PsycopgInstrumentor przy kursorze async
    # zamyka span przed wykonaniem zapytania (czas ok. 30 us zamiast realnego).


_SQL_TABLE = re.compile(r"\b(?:FROM|INTO|UPDATE|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", re.IGNORECASE)


def _db_span_name(statement: str) -> str:
    words = statement.split(None, 1)
    op = words[0].upper() if words else "SQL"
    table = _SQL_TABLE.search(statement)
    return f"{op} {table.group(1)}" if table else op


def traced_cursor_class():
    """AsyncCursor ze spanem CLIENT na każde execute/executemany (atrybuty db.* dla service graph)."""
    import psycopg
    from opentelemetry import trace
    from opentelemetry.trace import SpanKind, Status, StatusCode

    tracer = trace.get_tracer("kantyna.orders-api.db")

    class TracedAsyncCursor(psycopg.AsyncCursor):
        async def _traced(self, method, query, *args, **kwargs):
            if not trace.get_current_span().get_span_context().is_valid:
                # poza żądaniem (sonda /readyz, start aplikacji): bez osobnych trace'ów
                return await method(query, *args, **kwargs)
            statement = query if isinstance(query, str) else query.as_string(self.connection)
            info = self.connection.info
            attrs = {
                "db.system": "postgresql",
                "db.name": info.dbname,
                "db.user": info.user,
                "db.statement": statement[:2000],
                "server.address": info.host,
                "server.port": info.port,
                "peer.service": "postgres",
            }
            with tracer.start_as_current_span(_db_span_name(statement), kind=SpanKind.CLIENT,
                                              attributes=attrs, record_exception=True) as span:
                try:
                    return await method(query, *args, **kwargs)
                except Exception as exc:
                    span.set_status(Status(StatusCode.ERROR, type(exc).__name__))
                    raise

        async def execute(self, query, params=None, **kwargs):
            return await self._traced(super().execute, query, params, **kwargs)

        async def executemany(self, query, params_seq, **kwargs):
            return await self._traced(super().executemany, query, params_seq, **kwargs)

    return TracedAsyncCursor


@contextlib.contextmanager
def span(name: str, **attributes):
    """Span wewnętrzny w bieżącym trace; bez OpenTelemetry (testy) nic nie robi."""
    try:
        from opentelemetry import trace
    except Exception:  # pragma: no cover
        yield None
        return
    if not trace.get_current_span().get_span_context().is_valid:
        yield None  # poza żądaniem: bez osobnych trace'ów
        return
    with trace.get_tracer("kantyna.orders-api").start_as_current_span(name, attributes=attributes) as s:
        yield s
