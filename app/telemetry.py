"""OpenTelemetry setup.

Spans go to any OTLP backend named by the standard OpenTelemetry environment variables.
For Langfuse that is:

    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=<langfuse url>/api/public/otel/v1/traces
    OTEL_EXPORTER_OTLP_TRACES_HEADERS=Authorization=Bearer sk-lf-...,langfuse-project-id=<project id>,x-langfuse-ingestion-version=4

Because only standard variables are used, the same code can send to Jaeger, Tempo,
Honeycomb or an OTel Collector. Java analogy: the OpenTelemetry Java agent, configured
the same way.
"""

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor

from app.config import Settings

_provider: TracerProvider | None = None


def setup_tracing(settings: Settings) -> TracerProvider:
    global _provider
    if _provider is not None:
        return _provider

    resource = Resource.create(
        {
            "service.name": settings.service_name,
            "deployment.environment": settings.environment,
        }
    )
    provider = TracerProvider(resource=resource)

    if os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT") or os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        # The exporter reads endpoint and headers from the environment itself.
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    elif settings.trace_to_console:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    _provider = provider
    return provider


def shutdown_tracing() -> None:
    """Flush buffered spans. Call on shutdown, or the last traces are lost."""
    if _provider is not None:
        _provider.shutdown()
