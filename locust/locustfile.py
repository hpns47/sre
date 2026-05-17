"""
Load-test suite for SRE Demo Store API.

Run locally:
    locust -f locustfile.py --host http://localhost:8000

Run headless (for CI):
    locust -f locustfile.py --host http://localhost:8000 \
           --headless -u 200 -r 20 --run-time 5m
"""

from locust import HttpUser, task, between, tag


class StoreUser(HttpUser):
    """Simulates a typical user browsing and ordering products."""

    wait_time = between(0.5, 2.0)

    @tag("health")
    @task(1)
    def health_check(self):
        self.client.get("/healthz")

    @tag("browse")
    @task(10)
    def list_products(self):
        self.client.get("/api/products")

    @tag("browse")
    @task(5)
    def view_product(self):
        self.client.get("/api/products/1")

    @tag("browse")
    @task(3)
    def view_random_product(self):
        import random
        pid = random.randint(1, 5)
        self.client.get(f"/api/products/{pid}")

    @tag("order")
    @task(2)
    def create_order(self):
        import random
        pid = random.randint(1, 5)
        self.client.post(f"/api/orders?product_id={pid}&quantity=1")

    @tag("order")
    @task(1)
    def list_orders(self):
        self.client.get("/api/orders")


class LatencyTestUser(HttpUser):
    """Hits the latency simulation endpoint to exercise SLO boundaries."""

    wait_time = between(1, 3)

    @tag("slo")
    @task
    def test_latency(self):
        self.client.get("/api/simulate/latency")

    @tag("slo")
    @task
    def test_errors(self):
        self.client.get("/api/simulate/error")
