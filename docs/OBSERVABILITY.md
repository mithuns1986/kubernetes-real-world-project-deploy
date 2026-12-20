# OrderFlow observability — Prometheus

This is the first observability milestone for the local OrderFlow stack. The API exports metrics at /metrics; Prometheus scrapes it every 15 seconds.

## Start and verify

From the repository root:

~~~powershell
docker compose config
docker compose up -d --build api prometheus
docker compose ps
~~~

The API is available at http://localhost:8000; Prometheus is available at http://localhost:9091. The Prometheus service uses the internal Compose target api:8000, not localhost:8000, because containers on the Compose network address each other by service name.

Check raw API metrics:

~~~powershell
curl.exe http://localhost:8000/metrics
~~~

Open Prometheus Targets at http://localhost:9091/targets. The orderflow-api target should become UP.

## Metrics exposed by the API

| Metric | Type | Meaning |
|---|---|---|
| http_requests_total | Counter | Total HTTP requests, labelled by method, route template and status code |
| http_request_duration_seconds | Histogram | HTTP request duration distribution |
| orders_created_total | Counter | Orders successfully inserted into PostgreSQL |
| orders_failed_total | Counter | Valid order-creation attempts that failed due to a server-side error |
| db_operation_duration_seconds | Histogram | Duration of named database operations |
| db_operation_errors_total | Counter | PostgreSQL operation errors by operation |

A Counter only increases and is useful for totals and rates. A Histogram records observations in buckets and also exposes a count and sum. We use histograms for latency because Prometheus can calculate fleet-level percentiles from the bucket series.

The HTTP middleware uses the FastAPI route template (for example /api/orders/{order_id}), not the raw URL. This avoids creating a separate time series for every order ID.

The HTTP metrics endpoint itself is excluded from HTTP request instrumentation to avoid a self-scrape feedback loop.

## Useful PromQL queries

Requests per second across all API routes:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

5xx response rate:

~~~promql
sum(rate(http_requests_total{status_code=~"5.."}[5m]))
~~~

P95 latency for successful order creation requests:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      route="/api/orders",
      method="POST",
      status_code="201"
    }[5m])
  )
)
~~~

P99 latency for successful order creation requests:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      route="/api/orders",
      method="POST",
      status_code="201"
    }[5m])
  )
)
~~~

Percentage of successful order creation requests completing within 300 ms:

~~~promql
100 *
sum(rate(http_request_duration_seconds_bucket{
  route="/api/orders",
  method="POST",
  status_code="201",
  le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  route="/api/orders",
  method="POST",
  status_code="201"
}[5m]))
~~~

Successfully created orders per second:

~~~promql
rate(orders_created_total[5m])
~~~

Database operation P95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(db_operation_duration_seconds_bucket[5m])
  )
)
~~~

## Learning notes and limitations

- Prometheus scrapes every 15 seconds, so new metric values are not necessarily visible immediately.
- Counters reset when the API process restarts. Use rate() or increase() in PromQL rather than treating a counter as a current-period value.
- Histogram buckets are fixed at instrumentation time. The HTTP histogram includes a 0.3-second bucket to support the proposed 300 ms latency objective.
- The 300 ms query above measures latency among successful 201 responses. Availability and latency objectives are separate SLIs.
- These are local learning metrics. Before production, add authentication/network restrictions for the metrics endpoint, alert rules, capacity limits, scrape health monitoring and tests for metric behavior.
- This initial instrumentation measures API request and database operation latency. It does not yet measure Kafka publish/consume latency or consumer lag.
