from typing import Optional
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from app.core.config import settings

tracer = trace.get_tracer("nexus_ai")
meter = metrics.get_meter("nexus_ai")

# Core SaaS Metrics counters
conversation_counter = meter.create_counter(
    "nexus.conversations.total",
    description="Total conversations initiated",
    unit="1",
)

escalation_counter = meter.create_counter(
    "nexus.escalations.total",
    description="Total conversations escalated to human agents",
    unit="1",
)

rag_latency_histogram = meter.create_histogram(
    "nexus.rag.latency_ms",
    description="Latency of hybrid RAG retrieval and reranking",
    unit="ms",
)

llm_latency_histogram = meter.create_histogram(
    "nexus.llm.latency_ms",
    description="Latency of LLM response generation",
    unit="ms",
)


def init_telemetry(service_name: str = "nexus_ai"):
    if not settings.ENABLE_TELEMETRY:
        return
    resource = Resource.create({"service.name": service_name, "environment": settings.ENVIRONMENT})
    trace_provider = TracerProvider(resource=resource)
    trace_provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(trace_provider)
    metrics.set_meter_provider(MeterProvider(resource=resource))
