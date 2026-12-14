"""Optional local console traces for actual FastAPI HTTP requests."""
def enable_tracing(app):
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    provider=TracerProvider(resource=Resource.create({'service.name':'metaguard-lab'}))
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    FastAPIInstrumentor.instrument_app(app,tracer_provider=provider,excluded_urls='healthz,metrics')
