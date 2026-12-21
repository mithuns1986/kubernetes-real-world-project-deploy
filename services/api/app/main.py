import os
import time
from contextlib import asynccontextmanager, contextmanager
from decimal import Decimal
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from psycopg_pool import ConnectionPool, PoolTimeout, TooManyRequests
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://orderflow:local-only-change-me@localhost:5432/orderflow",
)

DB_POOL_MIN_SIZE = int(os.getenv("DB_POOL_MIN_SIZE", "2"))
DB_POOL_MAX_SIZE_LIMIT = int(os.getenv("DB_POOL_MAX_SIZE", "5"))
DB_POOL_TIMEOUT_SECONDS = float(os.getenv("DB_POOL_TIMEOUT_SECONDS", "1.0"))
DB_POOL_MAX_WAITING = int(os.getenv("DB_POOL_MAX_WAITING", "20"))
DB_POOL_STARTUP_TIMEOUT_SECONDS = float(
    os.getenv("DB_POOL_STARTUP_TIMEOUT_SECONDS", "10")
)
ENABLE_LAB_ENDPOINTS = os.getenv("ENABLE_LAB_ENDPOINTS", "false").lower() == "true"

if DB_POOL_MIN_SIZE < 1:
    raise ValueError("DB_POOL_MIN_SIZE must be at least 1")
if DB_POOL_MAX_SIZE_LIMIT < DB_POOL_MIN_SIZE:
    raise ValueError("DB_POOL_MAX_SIZE must be greater than or equal to DB_POOL_MIN_SIZE")
if DB_POOL_TIMEOUT_SECONDS <= 0:
    raise ValueError("DB_POOL_TIMEOUT_SECONDS must be greater than 0")
if DB_POOL_MAX_WAITING < 1:
    raise ValueError("DB_POOL_MAX_WAITING must be at least 1")

# One pool is created per API process. In a multi-worker or multi-replica
# deployment, calculate the aggregate maximum across every process/pod.
DB_POOL = ConnectionPool(
    conninfo=DATABASE_URL,
    min_size=DB_POOL_MIN_SIZE,
    max_size=DB_POOL_MAX_SIZE_LIMIT,
    timeout=DB_POOL_TIMEOUT_SECONDS,
    max_waiting=DB_POOL_MAX_WAITING,
    kwargs={"connect_timeout": 3},
    open=False,
    name="orderflow-api",
)

# HTTP-level metrics. Route templates avoid high-cardinality order ID labels.
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests handled by the OrderFlow API.",
    ("method", "route", "status_code"),
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds.",
    ("method", "route", "status_code"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.3, 0.5, 0.75, 1.0, 2.5, 5.0),
)

ORDERS_CREATED_TOTAL = Counter(
    "orders_created_total",
    "Number of orders successfully inserted into PostgreSQL.",
)

ORDERS_FAILED_TOTAL = Counter(
    "orders_failed_total",
    "Number of valid order-creation attempts that failed due to a server-side error.",
)

DB_OPERATION_DURATION_SECONDS = Histogram(
    "db_operation_duration_seconds",
    "Duration of PostgreSQL operations in seconds.",
    ("operation",),
)

DB_OPERATION_ERRORS_TOTAL = Counter(
    "db_operation_errors_total",
    "Number of PostgreSQL operation errors.",
    ("operation",),
)

DB_POOL_SIZE = Gauge(
    "db_pool_size",
    "Number of connections currently managed by the application pool.",
)
DB_POOL_MAX_SIZE = Gauge(
    "db_pool_max_size",
    "Configured maximum number of connections in the application pool.",
)
DB_POOL_AVAILABLE_CONNECTIONS = Gauge(
    "db_pool_available_connections",
    "Number of idle connections currently available in the application pool.",
)
DB_POOL_IN_USE_CONNECTIONS = Gauge(
    "db_pool_in_use_connections",
    "Estimated connections currently checked out by application operations.",
)
DB_POOL_WAITING_REQUESTS = Gauge(
    "db_pool_waiting_requests",
    "Number of application requests currently waiting for a database connection.",
)
DB_POOL_ACQUIRE_DURATION_SECONDS = Histogram(
    "db_pool_acquire_duration_seconds",
    "Time spent waiting to acquire a PostgreSQL connection from the application pool.",
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0),
)
DB_POOL_ACQUIRE_ERRORS_TOTAL = Counter(
    "db_pool_acquire_errors_total",
    "Failed attempts to acquire a PostgreSQL connection from the application pool.",
    ("reason",),
)


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    item_name: str = Field(min_length=2, max_length=120)
    quantity: int = Field(gt=0, le=1000)
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class OrderStatusUpdate(BaseModel):
    status: Literal["PENDING", "PROCESSING", "SHIPPED", "CANCELLED"]


@contextmanager
def get_connection():
    """Borrow one connection and always return it to the shared process pool."""
    started_at = time.perf_counter()
    try:
        with DB_POOL.connection(timeout=DB_POOL_TIMEOUT_SECONDS) as conn:
            DB_POOL_ACQUIRE_DURATION_SECONDS.observe(
                time.perf_counter() - started_at
            )
            yield conn
    except PoolTimeout:
        DB_POOL_ACQUIRE_DURATION_SECONDS.observe(time.perf_counter() - started_at)
        DB_POOL_ACQUIRE_ERRORS_TOTAL.labels(reason="timeout").inc()
        raise
    except TooManyRequests:
        DB_POOL_ACQUIRE_DURATION_SECONDS.observe(time.perf_counter() - started_at)
        DB_POOL_ACQUIRE_ERRORS_TOTAL.labels(reason="queue_full").inc()
        raise


@contextmanager
def measure_db_operation(operation: str):
    """Measure one database operation and count its failures."""
    started_at = time.perf_counter()
    try:
        yield
    except Exception:
        DB_OPERATION_ERRORS_TOTAL.labels(operation=operation).inc()
        raise
    finally:
        DB_OPERATION_DURATION_SECONDS.labels(operation=operation).observe(
            time.perf_counter() - started_at
        )


def refresh_db_pool_metrics():
    """Copy the pool's point-in-time stats into Prometheus gauges."""
    stats = DB_POOL.get_stats()
    pool_size = stats.get("pool_size", 0)
    pool_available = stats.get("pool_available", 0)

    DB_POOL_SIZE.set(pool_size)
    DB_POOL_MAX_SIZE.set(DB_POOL_MAX_SIZE_LIMIT)
    DB_POOL_AVAILABLE_CONNECTIONS.set(pool_available)
    DB_POOL_IN_USE_CONNECTIONS.set(max(pool_size - pool_available, 0))
    DB_POOL_WAITING_REQUESTS.set(stats.get("requests_waiting", 0))


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Fail startup if the configured minimum pool cannot connect to PostgreSQL.
    DB_POOL.open(wait=True, timeout=DB_POOL_STARTUP_TIMEOUT_SECONDS)
    try:
        yield
    finally:
        DB_POOL.close()


app = FastAPI(
    title="OrderFlow API",
    version="1.2.0",
    description="Cloud-native order management API with Prometheus and database-pool instrumentation.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:8080").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def record_http_metrics(request: Request, call_next):
    """Record request count and latency, using a bounded route label."""
    if request.url.path == "/metrics":
        return await call_next(request)

    started_at = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    except Exception:
        status_code = 500
        raise
    finally:
        route = request.scope.get("route")
        route_template = getattr(route, "path", "unmatched")
        labels = {
            "method": request.method,
            "route": route_template,
            "status_code": str(status_code),
        }
        HTTP_REQUESTS_TOTAL.labels(**labels).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(**labels).observe(
            time.perf_counter() - started_at
        )


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}


@app.get("/health/live", tags=["health"])
def liveness():
    # Liveness deliberately does not depend on PostgreSQL. A DB outage should
    # not cause Kubernetes to restart every API process.
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
def readiness():
    try:
        with measure_db_operation("readiness_check"):
            with get_connection() as conn:
                conn.execute("SELECT 1")
        return {"status": "ready", "dependencies": {"postgres": "up"}}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")


@app.get("/api/orders", tags=["orders"])
def list_orders():
    try:
        with measure_db_operation("list_orders"):
            with get_connection() as conn:
                rows = conn.execute(
                    """
                    SELECT id, customer_name, item_name, quantity, amount, status, created_at
                    FROM orders
                    ORDER BY created_at DESC
                    LIMIT 100
                    """
                ).fetchall()

        return [
            {
                "id": row[0],
                "customer_name": row[1],
                "item_name": row[2],
                "quantity": row[3],
                "amount": str(row[4]),
                "status": row[5],
                "created_at": row[6].isoformat(),
            }
            for row in rows
        ]
    except (PoolTimeout, TooManyRequests):
        raise HTTPException(
            status_code=503,
            detail="Database connection pool is busy; retry shortly.",
        )
    except Exception:
        raise HTTPException(status_code=503, detail="Order store unavailable")


@app.post("/api/orders", status_code=201, tags=["orders"])
def create_order(order: OrderCreate):
    try:
        with measure_db_operation("create_order"):
            with get_connection() as conn:
                row = conn.execute(
                    """
                    INSERT INTO orders (customer_name, item_name, quantity, amount)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, customer_name, item_name, quantity, amount, status, created_at
                    """,
                    (order.customer_name, order.item_name, order.quantity, order.amount),
                ).fetchone()

        ORDERS_CREATED_TOTAL.inc()
        return {
            "id": row[0],
            "customer_name": row[1],
            "item_name": row[2],
            "quantity": row[3],
            "amount": str(row[4]),
            "status": row[5],
            "created_at": row[6].isoformat(),
        }
    except (PoolTimeout, TooManyRequests):
        ORDERS_FAILED_TOTAL.inc()
        raise HTTPException(
            status_code=503,
            detail="Database connection pool is busy; retry shortly.",
        )
    except Exception:
        ORDERS_FAILED_TOTAL.inc()
        raise HTTPException(status_code=503, detail="Could not create order")


@app.patch("/api/orders/{order_id}", tags=["orders"])
def update_order_status(order_id: int, update: OrderStatusUpdate):
    try:
        with measure_db_operation("update_order_status"):
            with get_connection() as conn:
                row = conn.execute(
                    "UPDATE orders SET status=%s WHERE id=%s RETURNING id, status",
                    (update.status, order_id),
                ).fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Order not found")

        return {"id": row[0], "status": row[1]}
    except HTTPException:
        raise
    except (PoolTimeout, TooManyRequests):
        raise HTTPException(
            status_code=503,
            detail="Database connection pool is busy; retry shortly.",
        )
    except Exception:
        raise HTTPException(status_code=503, detail="Could not update order")


@app.post("/_lab/db/hold", include_in_schema=False)
def hold_db_connection_for_lab(
    seconds: float = Query(default=3.0, ge=0.1, le=10.0),
):
    """Local-only lab endpoint that deliberately holds a DB connection.

    Keep ENABLE_LAB_ENDPOINTS=false in staging and production. This endpoint
    exists only to demonstrate pool queueing and acquisition timeouts.
    """
    if not ENABLE_LAB_ENDPOINTS:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        with measure_db_operation("lab_hold"):
            with get_connection() as conn:
                conn.execute("SELECT pg_sleep(%s)", (seconds,))
        return {"status": "released", "held_seconds": seconds}
    except (PoolTimeout, TooManyRequests):
        raise HTTPException(
            status_code=503,
            detail="Database connection pool is saturated; acquisition timed out.",
        )
    except Exception:
        raise HTTPException(status_code=503, detail="Lab database hold failed")


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Expose application and database-pool metrics to Prometheus."""
    refresh_db_pool_metrics()
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
