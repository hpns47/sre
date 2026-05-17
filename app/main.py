import time
import random
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
)

app = FastAPI(title="SRE Demo Store API", version="1.0.0")

# --------------- Prometheus metrics ---------------
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)
REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Number of HTTP requests currently being processed",
)

# --------------- In-memory product catalog ---------------
PRODUCTS = [
    {"id": 1, "name": "Laptop", "price": 999.99, "stock": 50},
    {"id": 2, "name": "Keyboard", "price": 79.99, "stock": 200},
    {"id": 3, "name": "Mouse", "price": 49.99, "stock": 300},
    {"id": 4, "name": "Monitor", "price": 399.99, "stock": 75},
    {"id": 5, "name": "Headphones", "price": 149.99, "stock": 150},
]

ORDERS: list[dict] = []


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    REQUESTS_IN_PROGRESS.inc()
    start = time.time()
    response: Response = await call_next(request)
    duration = time.time() - start

    endpoint = request.url.path
    REQUEST_COUNT.labels(request.method, endpoint, response.status_code).inc()
    REQUEST_LATENCY.labels(request.method, endpoint).observe(duration)
    REQUESTS_IN_PROGRESS.dec()
    return response


@app.get("/healthz")
async def health():
    return {"status": "ok"}


@app.get("/readyz")
async def ready():
    return {"status": "ready"}


@app.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/products")
async def list_products():
    return {"products": PRODUCTS}


@app.get("/api/products/{product_id}")
async def get_product(product_id: int):
    for p in PRODUCTS:
        if p["id"] == product_id:
            return p
    raise HTTPException(status_code=404, detail="Product not found")


@app.post("/api/orders")
async def create_order(product_id: int, quantity: int = 1):
    for p in PRODUCTS:
        if p["id"] == product_id:
            if p["stock"] < quantity:
                raise HTTPException(status_code=400, detail="Insufficient stock")
            p["stock"] -= quantity
            order = {
                "id": len(ORDERS) + 1,
                "product_id": product_id,
                "quantity": quantity,
                "total": p["price"] * quantity,
            }
            ORDERS.append(order)
            return order
    raise HTTPException(status_code=404, detail="Product not found")


@app.get("/api/orders")
async def list_orders():
    return {"orders": ORDERS}


@app.get("/api/simulate/latency")
async def simulate_latency():
    """Endpoint that simulates variable latency for SLO testing."""
    delay = random.uniform(0.01, 0.5)
    time.sleep(delay)
    return {"delay_seconds": round(delay, 3)}


@app.get("/api/simulate/error")
async def simulate_error():
    """Endpoint that randomly returns errors for SLO testing."""
    if random.random() < 0.3:
        raise HTTPException(status_code=500, detail="Simulated error")
    return {"status": "success"}
