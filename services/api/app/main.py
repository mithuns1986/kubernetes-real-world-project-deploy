import os
import time
from contextlib import asynccontextmanager, contextmanager
from decimal import Decimal
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://orderflow:local-only-change-me@localhost:5432/orderflow",
)

# Use route templates instead of raw URLs to avoid unbounded label cardinality.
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


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    item_name: str = Field(min_length=2, max_length=120)
    quantity: int = Field(gt=0, le=1000)
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class OrderStatusUpdate(BaseModel):
    status: Literal["PENDING", "PROCESSING", "SHIPPED", "CANCELLED"]


def get_connection():
    return psycopg.connect(DATABASE_URL, connect_timeout=3)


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


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(
    title="OrderFlow API",
    version="1.1.0",
    description="Cloud-native order management API with Prometheus instrumentation.",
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
    except Exception:
        raise HTTPException(status_code=503, detail="Could not update order")


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Expose Prometheus metrics in the Prometheus text exposition format."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
