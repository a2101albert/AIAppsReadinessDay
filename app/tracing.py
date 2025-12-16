from __future__ import annotations

import logging
import os

from opentelemetry import trace
from opentelemetry.trace import Tracer



from .config import settings

_initialized: bool = False
logger = logging.getLogger(__name__)


def init_tracing(service_name: str = "museum-curator") -> Tracer:
    """Initialize tracing with Azure Monitor (Application Insights) or OTLP exporter.
    
    Uses configure_azure_monitor() for Application Insights integration as recommended
    by the Azure AI Foundry documentation.
    
    IMPORTANT: This must be called BEFORE creating the FastAPI app for auto-instrumentation.
    """
    global _initialized
    if _initialized:
        return trace.get_tracer(service_name)

    # Semantic Kernel does not emit GenAI connector spans by default because `gen_ai.*`
    # attributes are considered experimental (and prompts/completions may be sensitive).
    # If you want to see those spans/events in your telemetry backend, enable them here.
    if settings.ENABLE_SENSITIVE_DATA:
        os.environ.setdefault(
            "SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS_SENSITIVE", "true"
        )
    else:
        os.environ.setdefault(
            "SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS", "true"
        )

    # Ensure a stable service name for whichever exporter path is used.
    os.environ.setdefault("OTEL_SERVICE_NAME", service_name)
    
    # Prefer Application Insights if connection string is available
    if settings.APPLICATIONINSIGHTS_CONNECTION_STRING:
        from azure.monitor.opentelemetry import configure_azure_monitor
        configure_azure_monitor(
            connection_string=settings.APPLICATIONINSIGHTS_CONNECTION_STRING,
        )
        logger.info("Tracing initialized with Azure Monitor (Application Insights)")
        print("✓ Tracing initialized with Azure Monitor (Application Insights)")
    elif settings.OTLP_ENDPOINT:
        # Fallback to generic OTLP endpoint if configured (e.g., for Aspire Dashboard)
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        exporter = OTLPSpanExporter(endpoint=settings.OTLP_ENDPOINT)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        logger.info(f"Tracing initialized with OTLP exporter: {settings.OTLP_ENDPOINT}")
        print(f"✓ Tracing initialized with OTLP exporter: {settings.OTLP_ENDPOINT}")
    else:
        logger.warning(
            "Tracing NOT initialized: Set APPLICATIONINSIGHTS_CONNECTION_STRING or OTLP_ENDPOINT"
        )
        print("⚠ Tracing NOT initialized: Set APPLICATIONINSIGHTS_CONNECTION_STRING or OTLP_ENDPOINT")
    
    _initialized = True
    return trace.get_tracer(service_name)


# Initialize tracing immediately on module import (before FastAPI app is created)
tracer = init_tracing()
