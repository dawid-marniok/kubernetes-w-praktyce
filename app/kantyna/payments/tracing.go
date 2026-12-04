package main

import (
	"context"
	"log/slog"
	"net/http"
	"os"

	"go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracegrpc"
	"go.opentelemetry.io/otel/propagation"
	"go.opentelemetry.io/otel/sdk/resource"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	semconv "go.opentelemetry.io/otel/semconv/v1.26.0"
	"go.opentelemetry.io/otel/trace"
)

var tracer = otel.Tracer("kantyna/payments")

// setupTracing włącza eksport OTLP (gRPC), gdy ustawiono OTEL_EXPORTER_OTLP_ENDPOINT.
// Nazwa serwisu i atrybuty z OTEL_SERVICE_NAME / OTEL_RESOURCE_ATTRIBUTES.
// Propagacja W3C traceparent: span /pay jest dzieckiem spana HTTP z orders-api.
func setupTracing(ctx context.Context, version string, logger *slog.Logger) func(context.Context) error {
	otel.SetTextMapPropagator(propagation.NewCompositeTextMapPropagator(
		propagation.TraceContext{}, propagation.Baggage{}))
	if os.Getenv("OTEL_EXPORTER_OTLP_ENDPOINT") == "" {
		return func(context.Context) error { return nil }
	}
	exp, err := otlptracegrpc.New(ctx)
	if err != nil {
		logger.Warn("OTLP exporter failed, tracing disabled", "error", err.Error())
		return func(context.Context) error { return nil }
	}
	res, _ := resource.Merge(resource.Default(), resource.NewSchemaless(
		semconv.ServiceName(envString("OTEL_SERVICE_NAME", "payments")),
		semconv.ServiceVersion(version),
	))
	if envRes, err := resource.New(ctx, resource.WithFromEnv()); err == nil {
		res, _ = resource.Merge(res, envRes)
	}
	tp := sdktrace.NewTracerProvider(sdktrace.WithBatcher(exp), sdktrace.WithResource(res))
	otel.SetTracerProvider(tp)
	logger.Info("OTLP trace export enabled", "endpoint", os.Getenv("OTEL_EXPORTER_OTLP_ENDPOINT"))
	return tp.Shutdown
}

// traced owija router: span SERVER na każde żądanie poza sondami i /metrics.
func traced(h http.Handler) http.Handler {
	return otelhttp.NewHandler(h, "payments",
		otelhttp.WithFilter(func(r *http.Request) bool {
			return r.URL.Path != "/healthz" && r.URL.Path != "/metrics"
		}),
		otelhttp.WithSpanNameFormatter(func(_ string, r *http.Request) string {
			return r.Method + " " + r.URL.Path
		}),
	)
}

// traceAttrs: trace_id i span_id do logu JSON (Loki → Tempo jednym kliknięciem).
func traceAttrs(ctx context.Context) []any {
	sc := trace.SpanContextFromContext(ctx)
	if !sc.IsValid() {
		return nil
	}
	return []any{"trace_id", sc.TraceID().String(), "span_id", sc.SpanID().String()}
}
