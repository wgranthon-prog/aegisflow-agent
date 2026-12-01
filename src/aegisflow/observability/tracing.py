"""OpenTelemetry distributed tracing setup for end-to-end agent span linking."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

_INITIALIZED = False


def init_tracer(service_name: str = "aegisflow-agent") -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider once and return a named tracer."""
    global _INITIALIZED
    if not _INITIALIZED:
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        _INITIALIZED = True
    return trace.get_tracer(service_name)


@contextmanager
def trace_agent_step(step_name: str, attributes: dict[str, str | int | float] | None = None) -> Iterator[trace.Span]:
    """Context manager creating a linked OTel span for an agent or tool step."""
    tracer = init_tracer()
    with tracer.start_as_current_span(step_name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, v)
        yield span
