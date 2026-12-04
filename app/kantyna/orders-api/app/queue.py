"""SQS publishing. No-op when QUEUE_URL is not configured."""
from __future__ import annotations

import contextlib
import json
import logging
from functools import lru_cache

from .config import settings

log = logging.getLogger("orders-api.queue")


@lru_cache(maxsize=1)
def _client():
    import boto3

    return boto3.client("sqs", region_name=settings.aws_region)


@contextlib.contextmanager
def _producer_span():
    carrier: dict[str, str] = {}
    try:
        from opentelemetry import trace
        from opentelemetry.propagate import inject
        from opentelemetry.trace import SpanKind
    except Exception:  # pragma: no cover - otel optional
        yield carrier
        return
    name = settings.queue_url.rsplit("/", 1)[-1]
    with trace.get_tracer("kantyna.orders-api.queue").start_as_current_span(
        f"{name} publish",
        kind=SpanKind.PRODUCER,
        attributes={
            "messaging.system": "aws_sqs",
            "messaging.operation": "publish",
            "messaging.destination.name": name,
        },
    ):
        inject(carrier)
        yield carrier


def publish_order(order: dict) -> None:
    if not settings.queue_url:
        return
    try:
        body = json.dumps(
            {
                "order_id": order["id"],
                "employee_id": order["employee_id"],
                "total_pln": order["total_pln"],
            },
            default=str,
        )
        # span PRODUCER + traceparent w atrybutach wiadomości: worker (CONSUMER) kontynuuje ten sam
        # trace, a Tempo rysuje krawędź orders-api → worker na mapie usług
        with _producer_span() as carrier:
            attributes = {k: {"DataType": "String", "StringValue": v} for k, v in carrier.items()}
            _client().send_message(
                QueueUrl=settings.queue_url, MessageBody=body, MessageAttributes=attributes
            )
    except Exception as exc:
        log.error(
            "Failed to publish order to queue",
            extra={"order_id": order.get("id"), "error": str(exc)},
            exc_info=True,
        )
