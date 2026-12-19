import os
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Literal
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://orderflow:local-only-change-me@localhost:5432/orderflow")
class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    item_name: str = Field(min_length=2, max_length=120)
    quantity: int = Field(gt=0, le=1000)
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
class OrderStatusUpdate(BaseModel):
    status: Literal["PENDING", "PROCESSING", "SHIPPED", "CANCELLED"]
def get_connection():
    return psycopg.connect(DATABASE_URL, connect_timeout=3)
@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
app = FastAPI(title="OrderFlow API", version="1.1.0", description="Order management API with Prometheus instrumentation.", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:8080").split(","), allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "OPTIONS"], allow_headers=["Content-Type"])
@app.get("/health/live", tags=["health"])
def liveness():
    return {"status": "alive"}
@app.get("/health/ready", tags=["health"])
def readiness():
    try:
        with get_connection() as conn: conn.execute("SELECT 1")
        return {"status": "ready", "dependencies": {"postgres": "up"}}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
@app.get("/api/orders", tags=["orders"])
def list_orders():
    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT id, customer_name, item_name, quantity, amount, status, created_at FROM orders ORDER BY created_at DESC LIMIT 100").fetchall()
        return [{"id":r[0],"customer_name":r[1],"item_name":r[2],"quantity":r[3],"amount":str(r[4]),"status":r[5],"created_at":r[6].isoformat()} for r in rows]
    except Exception:
        raise HTTPException(status_code=503, detail="Order store unavailable")
@app.post("/api/orders", status_code=201, tags=["orders"])
def create_order(order: OrderCreate):
    try:
        with get_connection() as conn:
            row = conn.execute("INSERT INTO orders (customer_name,item_name,quantity,amount) VALUES (%s,%s,%s,%s) RETURNING id,customer_name,item_name,quantity,amount,status,created_at", (order.customer_name,order.item_name,order.quantity,order.amount)).fetchone()
        return {"id":row[0],"customer_name":row[1],"item_name":row[2],"quantity":row[3],"amount":str(row[4]),"status":row[5],"created_at":row[6].isoformat()}
    except Exception:
        raise HTTPException(status_code=503, detail="Could not create order")
@app.patch("/api/orders/{order_id}", tags=["orders"])
def update_order_status(order_id: int, update: OrderStatusUpdate):
    try:
        with get_connection() as conn:
            row = conn.execute("UPDATE orders SET status=%s WHERE id=%s RETURNING id,status", (update.status,order_id)).fetchone()
        if not row: raise HTTPException(status_code=404, detail="Order not found")
        return {"id":row[0],"status":row[1]}
    except HTTPException: raise
    except Exception: raise HTTPException(status_code=503, detail="Could not update order")

# Exposes request count, latency histogram and in-progress requests.
# Exclude health and metrics endpoints from the business-traffic SLI queries.
Instrumentator(excluded_handlers=["/health/live", "/health/ready", "/metrics"]).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
