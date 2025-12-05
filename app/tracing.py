
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

from .config import settings

_initialized = False

def init_tracing(service_name: str = "museum-curator"):
    global _initialized
    if _initialized:
        return trace.get_tracer(service_name)
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    if settings.OTLP_ENDPOINT:
        exporter = OTLPSpanExporter(endpoint=settings.OTLP_ENDPOINT)
        provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    _initialized = True
    return trace.get_tracer(service_name)

tracer = init_tracing()
