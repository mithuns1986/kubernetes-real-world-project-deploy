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


## Grafana dashboard

The Compose stack also runs a dedicated Grafana instance with a provisioned Prometheus data source and a prebuilt OrderFlow SRE dashboard.

- Grafana UI: http://localhost:3001
- Local username: admin
- Local default password: orderflow-local-change-me
- Prometheus data source URL from inside the Compose network: http://prometheus:9090
- Dashboard: OrderFlow folder → OrderFlow — SRE Overview

The host port is 3001 and the Prometheus host port is 9091 so this project does not collide with the separate StreamStore stack. Do not change the separate StreamStore containers to complete this lesson.

For a local-only lab, the default password is convenient. Before exposing Grafana beyond localhost, set GRAFANA_ADMIN_USER and GRAFANA_ADMIN_PASSWORD in a local .env file, do not commit that file, and configure authentication, TLS and network access controls.

## Dashboard panels: what to look for

1. **API request rate** — how much HTTP traffic the service is receiving.
2. **HTTP 5xx rate** — server-side errors per second. This is not an error percentage.
3. **Orders created / sec** — successful business operations.
4. **Order-create failures / sec** — valid order attempts that failed on the server.
5. **API P95 / P99 latency** — tail latency for successful order creation requests.
6. **Successful requests within 300 ms** — latency objective indicator among HTTP 201 responses, not availability.
7. **Database P95 latency** — helps separate database delay from total API request delay.
8. **Database operation errors** — database failure signal.

### How to read it during a load test

Run a controlled load test and watch the graphs:

- If request rate rises while P95 and P99 remain stable, the API is handling the additional load at the observed latency.
- If request rate rises and latency rises sharply, investigate API CPU, database time, connection handling and resource contention.
- If 5xx rate or database errors rise, inspect API and PostgreSQL logs before increasing concurrency.
- If no data appears, check that the Prometheus target is UP and that traffic has been sent since instrumentation was deployed.

The initial dashboard covers traffic, errors and latency. Saturation is a separate signal and is not inferred from request metrics. We will add container CPU/memory and host metrics in a later lesson using a dedicated exporter.



## Availability SLI panel

The dashboard includes an initial five-minute order API availability view. It treats HTTP 201 as a successful valid order creation and 5xx responses as server-side failures; 4xx client errors are excluded. This is a teaching SLI and should be reviewed against the API's real business contract before it is used as a production objective.

~~~promql
100 *
sum(rate(http_requests_total{
  route="/api/orders",
  method="POST",
  status_code="201"
}[5m]))
/
(
  sum(rate(http_requests_total{
    route="/api/orders",
    method="POST",
    status_code="201"
  }[5m]))
  +
  sum(rate(http_requests_total{
    route="/api/orders",
    method="POST",
    status_code=~"5.."
  }[5m]))
)
~~~

The API request-rate panel excludes /health routes so container liveness/readiness probes do not inflate user traffic. The availability panel is a short five-minute operational view; a 30-day SLO should be evaluated using an appropriate long-window recording rule or durable query, not by reading this five-minute panel.


## PostgreSQL connection-pool observability

The API now uses a bounded Psycopg ConnectionPool. See [DB_CONNECTION_POOL.md](DB_CONNECTION_POOL.md) for configuration, capacity planning and a controlled local saturation exercise.

Pool metrics:
- db_pool_size, db_pool_max_size
- db_pool_available_connections, db_pool_in_use_connections
- db_pool_waiting_requests
- db_pool_acquire_duration_seconds
- db_pool_acquire_errors_total

The Grafana dashboard includes pool utilization, in-use connections, waiters, available connections, acquisition P95 and acquisition errors.

The local lab defaults are 2 minimum and 5 maximum connections per API process, a one-second acquisition timeout and a queue limit of 20. These are controlled exercise settings, not production sizing advice. Multiply max pool size by every API process across replicas and workers before comparing it with the database's global connection capacity.

The deliberately slow POST /_lab/db/hold endpoint is disabled unless ENABLE_LAB_ENDPOINTS=true is explicitly set. Use it only on the local machine and turn it off immediately after the test. Never enable it in staging or production.
