# SRE Capstone Project — Production Readiness Review

A production-ready **e-commerce microservice** infrastructure demonstrating Infrastructure as Code, CI/CD, observability, and SRE best practices.

## Architecture Overview

```
┌──────────────┐     ┌──────────────────────────────────────────────┐
│  GitHub      │     │  GKE Cluster (Terraform-provisioned)         │
│  Actions     │────▶│                                              │
│  CI/CD       │     │  ┌────────────┐   ┌──────────────────────┐   │
└──────────────┘     │  │ sre-demo   │   │ monitoring namespace │   │
                     │  │ namespace  │   │                      │   │
                     │  │            │   │  Prometheus  ──────┐ │   │
                     │  │  FastAPI ──┼──▶│  Grafana     ◀─────┘ │   │
                     │  │  (2-10     │   │  Alertmanager        │   │
                     │  │   pods,    │   │                      │   │
                     │  │   HPA)     │   └──────────────────────┘   │
                     │  └────────────┘                              │
                     └──────────────────────────────────────────────┘
```

## Repository Structure

```
.
├── app/                          # FastAPI microservice
│   ├── main.py                   # Application with Prometheus metrics
│   ├── requirements.txt
│   └── Dockerfile
├── terraform/                    # Infrastructure as Code
│   ├── providers.tf              # GCP + Kubernetes providers
│   ├── main.tf                   # GKE cluster, VPC, Artifact Registry
│   ├── variables.tf              # All configurable parameters
│   ├── outputs.tf                # Cluster endpoint, registry URL, etc.
│   └── terraform.tfvars.example  # Example variable values
├── k8s/                          # Kubernetes manifests
│   ├── namespace.yaml
│   ├── deployment.yaml           # App deployment with probes
│   ├── service.yaml              # LoadBalancer service
│   └── hpa.yaml                  # Horizontal Pod Autoscaler
├── monitoring/                   # Observability stack
│   ├── namespace.yaml
│   ├── prometheus/               # Prometheus config, deployment, alert rules
│   ├── grafana/                  # Grafana deployment, datasources, dashboards
│   └── alertmanager/             # Alertmanager config and deployment
├── locust/                       # Load testing
│   ├── locustfile.py             # Load test scenarios
│   ├── requirements.txt
│   └── Dockerfile
├── .github/workflows/ci-cd.yaml  # CI/CD pipeline
├── docker-compose.yaml           # Local development stack
├── docs/
│   └── slo.md                    # SLI / SLO definitions
└── README.md
```

---

## Step 1: Infrastructure as Code (Terraform)

### What is provisioned

| Resource | Description |
|---|---|
| **GKE Cluster** | Regional cluster with auto-upgrading node pool |
| **Node Pool** | Autoscaling 1–5 `e2-medium` nodes |
| **VPC + Subnet** | Custom network with Pod/Service secondary ranges |
| **Firewall** | Internal traffic between all CIDR ranges |
| **Artifact Registry** | Docker image repository |

### Usage

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # edit with your values
terraform init
terraform plan
terraform apply
```

### State Management

Remote state can be stored in a GCS bucket. Initialize with:

```bash
terraform init -backend-config="bucket=YOUR_STATE_BUCKET"
```

---

## Step 2: CI/CD Pipeline (GitHub Actions)

The pipeline (`.github/workflows/ci-cd.yaml`) runs on every push to `main`:

| Stage | Description |
|---|---|
| **Test** | Installs dependencies, runs smoke tests against the live app |
| **Build & Push** | Builds Docker image, tags with git SHA, pushes to Artifact Registry |
| **Deploy** | Updates K8s deployment, applies manifests, verifies rollout |

### Required GitHub Secrets

| Secret | Description |
|---|---|
| `GCP_PROJECT_ID` | Your Google Cloud project ID |
| `GCP_SA_KEY` | Service account JSON key with GKE + AR permissions |

---

## Step 3: Observability & Alerting

### Components

| Tool | Purpose |
|---|---|
| **Prometheus** | Metrics collection and alerting rules engine |
| **Grafana** | Visualization dashboards for SLIs |
| **Alertmanager** | Alert routing and deduplication |

### Grafana Dashboard Panels

- Request Rate (req/s) by endpoint
- Error Rate (%) with thresholds
- Latency Percentiles (P50 / P95 / P99)
- Requests In Progress (gauge)
- Active Pods count
- Availability SLO gauge (target: 99.5%)
- Latency SLO gauge (target: 99% < 500ms)
- CPU Usage by Pod

### Alert Rules

| Alert | Condition | Severity |
|---|---|---|
| `HighErrorRate` | 5xx rate > 0.5% for 2 min | Critical |
| `HighLatencyP99` | P99 > 500ms for 2 min | Warning |
| `PodNotReady` | Pod not ready for 5 min | Warning |
| `HighCPUUsage` | CPU > 85% for 3 min | Warning |
| `HighMemoryUsage` | Memory > 85% for 3 min | Warning |

---

## Step 4: SRE Operations

### SLOs

| SLI | SLO | Error Budget (30d) |
|---|---|---|
| Availability | ≥ 99.5% | 3h 36min downtime |
| Latency (P99) | ≤ 500ms | 1% of requests |
| Latency (P95) | ≤ 250ms | — |

Full SLO definitions: [`docs/slo.md`](docs/slo.md)

### Auto-Scaling (HPA)

- **Min replicas:** 2, **Max replicas:** 10
- Scale up at **60% CPU** or **75% memory** utilization
- Conservative scale-down (120s stabilization) to prevent flapping

### Load Testing (Locust)

```bash
# Local — opens web UI at http://localhost:8089
docker compose up locust

# Headless (CI-friendly)
locust -f locust/locustfile.py --host http://localhost:8000 \
       --headless -u 200 -r 20 --run-time 5m
```

Test scenarios include product browsing, order creation, latency simulation, and error simulation.

---

## Local Development

Start the full stack locally with Docker Compose:

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Application | http://localhost:8000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (admin / admin) |
| Alertmanager | http://localhost:9093 |
| Locust | http://localhost:8089 |

### API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/healthz` | Liveness probe |
| GET | `/readyz` | Readiness probe |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/products` | List all products |
| GET | `/api/products/{id}` | Get product by ID |
| POST | `/api/orders?product_id=&quantity=` | Create order |
| GET | `/api/orders` | List all orders |
| GET | `/api/simulate/latency` | Simulate variable latency |
| GET | `/api/simulate/error` | Simulate random 5xx errors |

---

## Team

| Role | Responsibility |
|---|---|
| SRE Lead | Terraform, GKE provisioning, networking |
| CI/CD Engineer | GitHub Actions pipeline, Docker builds |
| Observability Engineer | Prometheus, Grafana dashboards, alert rules |
| Load Test / SLO Lead | SLO definitions, HPA tuning, Locust tests |
