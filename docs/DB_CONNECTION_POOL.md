# PostgreSQL connection pool lab

This lab teaches bounded database connection management, pool observability and controlled saturation using the OrderFlow API.

## Why use a connection pool?

Opening a new TCP/database connection for every request has overhead. A connection pool keeps a bounded set of reusable PostgreSQL connections. Each API operation borrows a connection for the duration of its transaction and returns it when its context exits.

OrderFlow now uses Psycopg 3's synchronous ConnectionPool because its FastAPI route handlers are synchronous functions. The pool is opened during FastAPI startup and closed during shutdown.

## Initial local settings

| Setting | Default | Meaning |
|---|---:|---|
| DB_POOL_MIN_SIZE | 2 | Minimum warm connections |
| DB_POOL_MAX_SIZE | 5 | Maximum connections per API process |
| DB_POOL_TIMEOUT_SECONDS | 1.0 | Maximum time a request waits to borrow a connection |
| DB_POOL_MAX_WAITING | 20 | Maximum number of requests queued for a connection |
| DB_POOL_STARTUP_TIMEOUT_SECONDS | 10 | How long startup waits for the minimum pool to connect |

These are intentionally small learning values, not production recommendations.

### Important capacity-planning rule

Each API process has its own pool. Calculate the aggregate maximum, not just the pool size in one process.

For example:

- 3 Kubernetes replicas
- 2 Uvicorn worker processes per replica
- Maximum pool size of 5 per process

Potential API connection maximum = 3 × 2 × 5 = 30 connections.

PostgreSQL must also reserve capacity for migrations, admin sessions, background workers and other applications. Never set each pool independently without considering the shared database connection budget.

## New Prometheus metrics

| Metric | Type | Meaning |
|---|---|---|
| db_pool_size | Gauge | Connections currently managed by the pool |
| db_pool_max_size | Gauge | Configured pool maximum |
| db_pool_available_connections | Gauge | Idle connections available for borrowing |
| db_pool_in_use_connections | Gauge | Estimated connections currently borrowed |
| db_pool_waiting_requests | Gauge | Requests waiting for a pool connection at scrape time |
| db_pool_acquire_duration_seconds | Histogram | Time spent waiting to borrow a connection |
| db_pool_acquire_errors_total | Counter | Acquisition timeouts or queue-full errors, by reason |

Pool state gauges are refreshed when Prometheus scrapes /metrics. A short-lived queue spike can occur between scrapes; the acquisition-duration histogram and error counter preserve additional evidence.

## Start the updated API

From the repository root:

~~~powershell
git pull --ff-only origin main
docker compose config
docker compose up -d --build api prometheus grafana
docker compose ps
~~~

The PostgreSQL named volume is reused. Do not run docker compose down -v.

Verify readiness:

~~~powershell
Invoke-RestMethod http://localhost:8000/health/ready
~~~

Inspect the new metrics:

~~~powershell
curl.exe -s http://localhost:8000/metrics | Select-String "db_pool_"
~~~

The first scrape should show pool size, maximum, available and in-use connection gauges. With no traffic, the pool should settle near its minimum size after startup.

## Controlled saturation exercise (local only)

The API includes a deliberately slow lab endpoint that holds a database connection using PostgreSQL pg_sleep(). It is disabled by default.

1. Add this line to the local .env file in the repository root:

~~~dotenv
ENABLE_LAB_ENDPOINTS=true
~~~

The .env file is ignored by Git. Never commit it. Never enable this endpoint in shared, staging or production environments.

2. Recreate only the API container so it reads the setting:

~~~powershell
docker compose up -d --build --force-recreate api
~~~

3. Confirm the lab route is enabled by sending one short request:

~~~powershell
curl.exe -X POST "http://localhost:8000/_lab/db/hold?seconds=0.2"
~~~

4. Start the test from another PowerShell window:

~~~powershell
python .\tests\load\saturate_db_pool.py --requests 15 --concurrency 15 --hold-seconds 8
~~~

With a pool maximum of 5 and a 1-second acquisition timeout, a likely outcome is that some requests acquire a connection and complete while excess requests wait and receive HTTP 503. Exact counts depend on connection startup, request scheduling and machine performance. A controlled 503 in this exercise proves overload protection is working; it is not a target for normal traffic.

5. While the test is running, open the OrderFlow Grafana dashboard at http://localhost:3001 and observe:

- DB pool utilization
- DB pool connections in use
- DB pool waiting requests
- DB pool available connections
- DB pool acquisition P95
- DB pool acquisition errors / sec

Prometheus scrapes the API every 5 seconds to make this short exercise easier to observe.

6. After the exercise, disable the lab route:

~~~powershell
(Get-Content .env) -replace '^ENABLE_LAB_ENDPOINTS=true$', 'ENABLE_LAB_ENDPOINTS=false' | Set-Content .env
docker compose up -d --force-recreate api
~~~

If your .env contains other entries, the command above preserves them. Alternatively edit only the ENABLE_LAB_ENDPOINTS line manually. If the variable is absent, add it with false.

Confirm the endpoint is disabled:

~~~powershell
curl.exe -i -X POST "http://localhost:8000/_lab/db/hold?seconds=0.2"
~~~

Expected: HTTP 404.

## How to interpret saturation

- In-use reaches the maximum: every connection is currently checked out.
- Available reaches zero: no idle connection is immediately available.
- Waiting requests increase: API operations are queued for a connection.
- Acquisition P95 increases: requests are spending more time waiting for a connection.
- Acquisition timeout counter increases: some requests could not obtain a connection within the configured timeout and receive HTTP 503.

## Recovery and permanent prevention

Immediate mitigation depends on the cause and customer impact. Reduce or shed excess load, stop a faulty workload, or roll back a release if evidence points to a regression. Do not blindly restart every API replica; that can create a connection storm.

Investigate:
- PostgreSQL max_connections and active sessions
- Application pool size across every replica and worker
- Long-running transactions and queries
- Connection leaks and slow query patterns
- Database CPU, memory and I/O
- Whether the pool queue and timeout settings match the service's latency objective

A permanent fix may include query optimization, transaction shortening, bounded pooling, sensible timeouts, admission control and alerts. Raising max_size alone can overload PostgreSQL.

## Useful PromQL

Pool utilization:

~~~promql
100 * db_pool_in_use_connections / db_pool_max_size
~~~

Pool waiting requests:

~~~promql
db_pool_waiting_requests
~~~

P95 connection-acquisition wait:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(db_pool_acquire_duration_seconds_bucket[5m])
  )
)
~~~

Acquisition timeout rate:

~~~promql
sum by (reason) (
  rate(db_pool_acquire_errors_total[5m])
)
~~~

## Interview explanation

"I configured a bounded PostgreSQL connection pool per API process, instrumented pool size, utilization, waiters and acquisition latency, and built a local-only saturation test. I validated the behaviour under concurrent load and documented the relationship between replica count, worker count, pool maximum and the database's global connection budget."

## References

- Psycopg connection pools: https://www.psycopg.org/psycopg3/docs/advanced/pool.html
- Psycopg pool API and statistics: https://www.psycopg.org/psycopg3/docs/api/pool.html


## Kubernetes example configuration

The current base Deployment has two API replicas and one Uvicorn process per container. Its example environment settings use:
- Pool minimum: 2 per API process
- Pool maximum: 5 per API process
- Connection acquisition timeout: 250 ms
- Maximum queued requests: 20 per API process
- Lab endpoint: explicitly false

At the current two-replica, one-process-per-container setup, the API can use up to 10 PostgreSQL connections. If you scale to four replicas, the potential maximum becomes 20. If you add multiple Uvicorn workers, multiply again by the number of workers in each pod.

The 250 ms Kubernetes acquisition timeout is an example chosen to avoid allowing pool queueing to consume most of the proposed 300 ms request-latency objective. It still needs load-test validation and should be tuned against the actual database and customer SLO.
