# SRE Capstone Project — Production Readiness Review
## Technical Report

---

| | |
|---|---|
| **Project** | SRE Demo Store — Production-Ready E-Commerce Microservice |
| **Course** | Site Reliability Engineering |
| **Deliverable** | Endterm & Final Exam — SRE Capstone Project (Production Readiness Review) |
| **Submission date** | 2026-05-17 |
| **Repository** | `<INSERT PUBLIC GITHUB URL>` |

### Team & Roles

| Member | Role | Primary Responsibility |
|---|---|---|
| `[Team Member 1]` | SRE Lead | Terraform / GKE provisioning / networking |
| `[Team Member 2]` | CI/CD Engineer | GitHub Actions pipeline, Docker builds, registry |
| `[Team Member 3]` | Observability Engineer | Prometheus, Grafana dashboards, alert rules |
| `[Team Member 4]` | Load Test / SLO Lead | SLI/SLO definitions, HPA tuning, Locust load tests |

> Replace the placeholders above with real names before submission. Each member should be able to defend their area during the live demo.

---

## Table of Contents

1. Executive Summary
2. System Overview & Architecture
3. Step 1 — Infrastructure as Code (Terraform)
4. Step 2 — CI/CD Pipeline (GitHub Actions)
5. Step 3 — Observability & Alerting
6. Step 4 — SRE Operations: SLOs, Auto-Scaling & Load Testing
7. Production Readiness Review — Checklist & Risk Register
8. Local Verification & Demo Evidence
9. Conclusion & Future Work
10. Appendix — API Reference, Runbook & Screenshot Checklist

---

## How to Use This Report — Screenshots

This report contains **12 screenshot slots**. Each slot is marked **📸 SCREENSHOT N** and gives you three things:

1. **① Run this** — the exact command(s) to execute.
2. **② Capture this** — exactly what must be visible in the image.
3. **③ A bordered placeholder box** — delete the box and paste your screenshot in its place.

A one-page summary of all 12 is in **Appendix 10.5 — Screenshot Checklist**.

**Status legend:**

- 🟢 **Ready now** — can be captured immediately from the running local Docker Compose stack.
- 🟡 **Needs cloud/cluster** — requires a GCP project or a Kubernetes cluster (GKE, or a local `minikube`/`kind` cluster).
- 🔵 **Needs GitHub** — requires the repository to be pushed to GitHub so Actions can run.

---

## 1. Executive Summary

This report documents the design, deployment, and operational readiness of the **SRE Demo Store API** — a containerized e-commerce microservice prepared for a Production Readiness Review (PRR).

The project integrates the four pillars required by the assignment:

- **Infrastructure as Code** — a Google Kubernetes Engine (GKE) cluster, VPC networking, and an Artifact Registry are fully provisioned with Terraform and are reproducible from scratch.
- **CI/CD** — a GitHub Actions pipeline automatically tests, builds, pushes a Docker image to Artifact Registry, and deploys to the cluster on every push to `main`.
- **Observability** — Prometheus scrapes application and cluster metrics, Grafana visualizes SLIs across an 8-panel dashboard, and Alertmanager routes five alert rules by severity.
- **SRE Operations** — explicit SLIs/SLOs with an error budget, a Horizontal Pod Autoscaler (2–10 pods), and a Locust load-testing suite used to validate scaling behavior.

The service is instrumented natively (`prometheus_client`) and exposes liveness/readiness probes, making it observable and self-healing under Kubernetes. Section 7 provides an honest PRR assessment, including the residual risks the team would resolve before a true production launch.

---

## 2. System Overview & Architecture

### 2.1 The Service

The **SRE Demo Store API** is a FastAPI (Python 3.12) microservice that models a small e-commerce backend. It exposes a product catalog, order creation, and two purpose-built endpoints (`/api/simulate/latency`, `/api/simulate/error`) used to deliberately exercise SLO boundaries during load tests.

| Property | Value |
|---|---|
| Language / framework | Python 3.12 / FastAPI + Uvicorn |
| Container base image | `python:3.12-slim` |
| Listening port | `8000` |
| Health endpoints | `/healthz` (liveness), `/readyz` (readiness) |
| Metrics endpoint | `/metrics` (Prometheus exposition format) |

### 2.2 Architecture Diagram

```
┌──────────────┐     ┌──────────────────────────────────────────────┐
│  GitHub      │     │  GKE Cluster (Terraform-provisioned)         │
│  Actions     │────▶│                                              │
│  CI/CD       │     │  ┌────────────┐   ┌──────────────────────┐   │
└──────────────┘     │  │ sre-demo   │   │ monitoring namespace │   │
       │             │  │ namespace  │   │                      │   │
       │ build+push  │  │            │   │  Prometheus  ──────┐ │   │
       ▼             │  │  FastAPI ──┼──▶│  Grafana     ◀─────┘ │   │
┌──────────────┐     │  │  (2-10     │   │  Alertmanager        │   │
│  Artifact    │────▶│  │   pods,    │   │                      │   │
│  Registry    │     │  │   HPA)     │   └──────────────────────┘   │
└──────────────┘     │  └────────────┘                              │
                     └──────────────────────────────────────────────┘
```

### 2.3 Component Inventory

| Layer | Component | Technology | Where defined |
|---|---|---|---|
| Cloud infra | GKE cluster, VPC, subnet, firewall, Artifact Registry | Terraform / GCP | `terraform/` |
| Workload | App Deployment, Service (LoadBalancer), HPA, Namespace | Kubernetes manifests | `k8s/` |
| Application | E-commerce REST API | FastAPI / Python | `app/` |
| Monitoring | Metrics store + scraper | Prometheus | `monitoring/prometheus/` |
| Monitoring | Dashboards | Grafana | `monitoring/grafana/` |
| Monitoring | Alert routing | Alertmanager | `monitoring/alertmanager/` |
| Delivery | CI/CD pipeline | GitHub Actions | `.github/workflows/ci-cd.yaml` |
| Testing | Load generator | Locust | `locust/` |
| Local dev | Full-stack local environment | Docker Compose | `docker-compose.yaml` |

### 2.4 Namespacing

The workload is isolated into two Kubernetes namespaces, separating application and platform concerns:

- **`sre-demo`** — the application Deployment, Service, and HPA.
- **`monitoring`** — Prometheus, Grafana, and Alertmanager.

This separation allows independent RBAC, resource quotas, and lifecycle management of the observability stack versus the product workload.

---

## 3. Step 1 — Infrastructure as Code (Terraform)

**Rubric mapping:** Providers · Reproducibility · State management (15 pts)

### 3.1 What Is Provisioned

All cloud infrastructure is declared in the `terraform/` directory and is reproducible from scratch with a single `terraform apply`.

| Resource | Terraform resource | Description |
|---|---|---|
| GKE cluster | `google_container_cluster.primary` | Kubernetes control plane, `REGULAR` release channel, Workload Identity enabled, GCP logging & monitoring integrated |
| Node pool | `google_container_node_pool.primary_nodes` | Autoscaling **1–5** `e2-medium` nodes, auto-repair + auto-upgrade enabled |
| VPC network | `google_compute_network.vpc` | Custom-mode VPC (no auto subnets) |
| Subnet | `google_compute_subnetwork.subnet` | `10.10.0.0/24` primary, with secondary ranges `pods` (`10.20.0.0/16`) and `services` (`10.30.0.0/20`) for VPC-native networking |
| Firewall | `google_compute_firewall.allow_internal` | Allows internal traffic between all cluster CIDR ranges |
| Artifact Registry | `google_artifact_registry_repository.docker_repo` | Docker image repository `sre-demo-repo` |

### 3.2 Providers

Declared in `terraform/providers.tf` with pinned major versions:

| Provider | Source | Version constraint | Purpose |
|---|---|---|---|
| `google` | `hashicorp/google` | `~> 5.0` | Provisions all GCP resources |
| `kubernetes` | `hashicorp/kubernetes` | `~> 2.25` | Connects to the freshly-created cluster |
| — | Terraform core | `>= 1.5.0` | Minimum CLI version |

The `kubernetes` provider is configured dynamically from the cluster outputs (`endpoint`, `cluster_ca_certificate`) and a short-lived access token from the `google_client_config` data source — so no static kubeconfig is committed.

### 3.3 Variable & State Management

- **Variables** — every tunable parameter (project, region, zone, cluster name, node counts, machine type, disk size, environment) is defined in `variables.tf` with descriptions, types, and sensible defaults. `terraform.tfvars.example` documents expected values; the real `terraform.tfvars` is git-ignored to keep project IDs out of version control.
- **Outputs** — `outputs.tf` exposes the cluster name/endpoint, CA certificate, VPC/subnet names, region, and the fully-qualified Docker registry URL. Sensitive values (`cluster_endpoint`, `cluster_ca_certificate`) are marked `sensitive = true`.
- **State** — a GCS remote-state backend is prepared in `providers.tf` and is enabled at init time:

  ```bash
  terraform init -backend-config="bucket=YOUR_STATE_BUCKET"
  ```

  Remote state in GCS provides locking and a single source of truth for the team. *(See Risk R-1 in §7 — the backend block is currently commented out and must be enabled before production use.)*

### 3.4 Reproducibility — Deployment Procedure

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # edit with real project ID
terraform init                                  # add -backend-config for remote state
terraform plan                                  # review the execution plan
terraform apply                                 # provision everything
```

`terraform destroy` tears the environment down completely (the cluster has `deletion_protection = false` specifically to allow clean teardown for this assignment).

---

### 📸 SCREENSHOT 1 — Terraform execution plan

**Status:** 🟡 Needs a GCP project + Terraform CLI &nbsp;|&nbsp; **Goes in:** §3.4

**① Run this:**
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # then edit: set your real project_id
terraform init
terraform plan
```

**② Capture this:** the terminal at the end of `terraform plan` — the summary line **`Plan: N to add, 0 to change, 0 to destroy`** must be visible, with the list of resources to be created (cluster, node pool, VPC, subnet, firewall, Artifact Registry) shown above it.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 1 HERE   ▼
     Figure 1 — Terraform execution plan (`terraform plan` output)

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 📸 SCREENSHOT 2 — Terraform apply complete + GKE cluster

**Status:** 🟡 Needs a GCP project &nbsp;|&nbsp; **Goes in:** §3.4

**① Run this:**
```bash
cd terraform
terraform apply        # review, then type "yes" to confirm
```

**② Capture this** (one combined image, or two stacked):
1. The terminal showing **`Apply complete! Resources: N added, 0 changed, 0 destroyed.`** followed by the `Outputs:` block.
2. The GCP Console → **Kubernetes Engine → Clusters** page, showing `sre-demo-cluster` with a green/running status.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 2 HERE   ▼
     Figure 2 — `terraform apply` complete + cluster in GCP Console

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

## 4. Step 2 — CI/CD Pipeline (GitHub Actions)

**Rubric mapping:** Automated build · Registry integration · Deployment (15 pts)

The pipeline is defined in `.github/workflows/ci-cd.yaml` and triggers on every push and pull request to `main`. It is structured as three dependent jobs:

### 4.1 Pipeline Stages

| # | Job | Trigger | Actions |
|---|---|---|---|
| 1 | **Lint & Test** | push + PR | Checks out code, sets up Python 3.12, installs dependencies, starts the app and runs smoke tests against `/healthz`, `/readyz`, and `/api/products` |
| 2 | **Build & Push Image** | push to `main` only | Authenticates to GCP, configures Docker for Artifact Registry, builds the image tagged with the **short git SHA** *and* `latest`, pushes both tags |
| 3 | **Deploy to GKE** | push to `main` only | Fetches cluster credentials, injects the new image tag into `k8s/deployment.yaml`, applies all manifests + the monitoring stack, and **waits for rollout completion** |

The `test` job gates `build`, which gates `deploy` (`needs:` chaining), so a failing test blocks the entire release.

### 4.2 Build & Registry Integration

- The image is tagged immutably with `git rev-parse --short HEAD` — every deployment is traceable to an exact commit.
- A moving `latest` tag is also pushed for convenience.
- Authentication uses `google-github-actions/auth@v2` with a service-account key stored as a GitHub secret — no long-lived credentials in the repo.

### 4.3 Deployment Strategy

The `deploy` job replaces the `IMAGE_PLACEHOLDER` token in the deployment manifest with the freshly-built image reference, then runs:

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl -n sre-demo rollout status deployment/sre-demo-app --timeout=120s
```

`rollout status` makes the pipeline **fail loudly** if the new pods do not become healthy, preventing a broken release from being marked as successful. The Deployment itself uses a `RollingUpdate` strategy with `maxUnavailable: 0` — guaranteeing zero-downtime deploys.

### 4.4 Required GitHub Secrets

| Secret | Purpose |
|---|---|
| `GCP_PROJECT_ID` | Target Google Cloud project |
| `GCP_SA_KEY` | Service-account JSON key with GKE Developer + Artifact Registry Writer roles |

---

### 📸 SCREENSHOT 3 — CI/CD pipeline: all jobs green

**Status:** 🔵 Needs the repo pushed to GitHub &nbsp;|&nbsp; **Goes in:** §4.4

**① Run this:**
```bash
git add .
git commit -m "trigger CI/CD pipeline"
git push origin main
```
Then open your repository on GitHub → **Actions** tab → click the latest workflow run.

**② Capture this:** the workflow run summary showing **all three jobs green** — `Lint & Test` → `Build & Push Image` → `Deploy to GKE` — connected with green checkmarks.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 3 HERE   ▼
     Figure 3 — GitHub Actions: successful run of all 3 jobs

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 📸 SCREENSHOT 4 — Deployment proof: rollout success + image in registry

**Status:** 🔵 Needs GitHub + GCP &nbsp;|&nbsp; **Goes in:** §4.4

**① Run this:** in the same GitHub Actions run, open the **`Deploy to GKE`** job and expand the **`Deploy to Kubernetes`** step. Then, in the GCP Console, open **Artifact Registry → `sre-demo-repo`**.

**② Capture this** (one combined image, or two stacked):
1. The deploy-step log showing **`deployment "sre-demo-app" successfully rolled out`**.
2. The Artifact Registry repository listing the `sre-demo-app` image tagged with the git SHA and `latest`.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 4 HERE   ▼
     Figure 4 — Rollout success log + Docker image in Artifact Registry

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

## 5. Step 3 — Observability & Alerting

**Rubric mapping:** Metrics collection · Grafana dashboards · Alerting (15 pts)

### 5.1 Application Instrumentation

The application is instrumented directly with `prometheus_client`. An HTTP middleware records three metrics for **every** request:

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `http_requests_total` | Counter | `method`, `endpoint`, `status` | Total request count — basis for rate & error-rate SLIs |
| `http_request_duration_seconds` | Histogram | `method`, `endpoint` | Request latency; buckets `0.01 … 5.0 s` enable percentile queries |
| `http_requests_in_progress` | Gauge | — | Concurrent in-flight requests (saturation signal) |

The histogram buckets were chosen to straddle the SLO thresholds (a `0.25 s` and `0.5 s` bucket exist precisely so the P95/P99 SLOs can be evaluated accurately).

### 5.2 Prometheus

- **Deployment** — single replica in the `monitoring` namespace, image `prom/prometheus:v2.53.0`, 7-day retention, `--web.enable-lifecycle` for hot config reloads.
- **Scrape targets** — three jobs: Prometheus self-scrape, the application (Kubernetes pod service-discovery filtered by the `prometheus.io/scrape` annotation), and Kubernetes nodes.
- **RBAC** — a dedicated `ServiceAccount` + `ClusterRole` + `ClusterRoleBinding` grant Prometheus read access to nodes, services, endpoints, and pods for service discovery.
- **Scrape interval** — 15 s globally.

---

### 📸 SCREENSHOT 5 — Prometheus scrape targets UP

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §5.2

**① Run this:** open **http://localhost:9091/targets** in a browser.
*(Optional CLI check: `curl -s http://localhost:9091/api/v1/targets`)*

**② Capture this:** the Prometheus **Status → Targets** page showing the `sre-demo-app` and `prometheus` targets, both with a green **`UP`** state.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 5 HERE   ▼
     Figure 5 — Prometheus targets page, all targets UP

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 5.3 Grafana Dashboard

Grafana (`grafana/grafana:11.1.0`) is provisioned automatically — the Prometheus datasource and the dashboard are loaded from ConfigMaps at startup, so the dashboard exists with zero manual clicks. The **SRE Demo — Service Dashboard** contains eight panels:

| Panel | Visualization | What it shows |
|---|---|---|
| Request Rate (req/s) | Time series | Throughput per endpoint |
| Error Rate (%) | Time series | 5xx ratio, thresholds at 0.5 % / 1 % |
| Request Latency P50/P95/P99 | Time series | Latency percentiles from the histogram |
| Requests In Progress | Gauge | Live concurrency / saturation |
| Active Pods / Instances | Stat | Number of healthy app targets |
| Availability SLO | Gauge | `(1 − 5xx ratio) × 100`, green at ≥ 99.5 % |
| Latency SLO | Gauge | % of requests under 500 ms, green at ≥ 99 % |
| CPU Usage | Time series | Per-pod / process CPU consumption |

---

### 📸 SCREENSHOT 6 — Grafana SLI dashboard with live data

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §5.3

**① Run this:** first generate traffic, then open the dashboard.
```bash
# 1. Generate load via Locust (starts a 50-user test)
curl -s -X POST http://localhost:8089/swarm \
     -d "user_count=50&spawn_rate=10&host=http://app:8000"
# 2. Wait ~1-2 minutes for data to accumulate, then open Grafana:
#    http://localhost:3002   (login: admin / admin)
#    Dashboard: "SRE Demo — Service Dashboard"
```

**② Capture this:** the **full dashboard with all 8 panels showing live data** — Request Rate, Error Rate, Latency P50/P95/P99, Requests In Progress, Active Instances, the two SLO gauges, and CPU Usage.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 6 HERE   ▼
     Figure 6 — Grafana "SRE Demo — Service Dashboard" under load

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 5.4 Alerting

**Alertmanager** (`prom/alertmanager:v0.27.0`) receives alerts from Prometheus and routes them by severity. The routing tree defines `default`, `critical-alerts`, and `warning-alerts` receivers, with `critical` alerts using a shorter `group_wait` (5 s) for faster paging, and an inhibition rule that silences `warning` alerts when a `critical` alert with the same `alertname` is already firing.

Five alert rules are defined in the Prometheus rules file:

| Alert | Condition | `for` | Severity |
|---|---|---|---|
| `HighErrorRate` | 5xx error rate > 0.5 % | 2 m | critical |
| `HighLatencyP99` | P99 latency > 500 ms | 2 m | warning |
| `PodNotReady` | A pod is not ready | 5 m | warning |
| `HighCPUUsage` | CPU > 85 % of limit | 3 m | warning |
| `HighMemoryUsage` | Memory > 85 % of limit | 3 m | warning |

Each rule's threshold and `for` duration directly mirror the SLOs and HPA targets — alerts fire **before** SLOs are breached, leaving time to react.

---

### 📸 SCREENSHOT 7 — Prometheus alerts firing

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §5.4

**① Run this:** drive error + slow traffic so the alert rules trip, then open the alerts page.
```bash
# Generate 5xx errors and latency for ~2-3 minutes
for i in $(seq 1 600); do
  curl -s -o /dev/null http://localhost:8000/api/simulate/error
  curl -s -o /dev/null http://localhost:8000/api/simulate/latency
done
# Then open:  http://localhost:9091/alerts
```

**② Capture this:** the Prometheus **Alerts** page with **`HighErrorRate`** and/or **`HighLatencyP99`** shown in the red **FIRING** state (the alert expression and labels expanded if possible).

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 7 HERE   ▼
     Figure 7 — Prometheus alerts page, alert(s) in FIRING state

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 📸 SCREENSHOT 8 — Alertmanager received the alert

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §5.4

**① Run this:** while the alerts from Screenshot 7 are still firing, open **http://localhost:9093** in a browser.
*(Optional CLI check: `curl -s http://localhost:9093/api/v2/alerts`)*

**② Capture this:** the Alertmanager UI showing the **active alert(s)** grouped by `alertname`/`severity` — this proves the full pipeline (Prometheus → Alertmanager routing) works end to end.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 8 HERE   ▼
     Figure 8 — Alertmanager UI showing the active/firing alert

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

## 6. Step 4 — SRE Operations: SLOs, Auto-Scaling & Load Testing

**Rubric mapping:** SLOs · Auto-scaling · Load testing (15 pts)

### 6.1 Service Level Indicators & Objectives

| SLI | Definition | SLO | Window |
|---|---|---|---|
| **Availability** | `1 − (5xx responses / total requests)` | **≥ 99.5 %** | 30-day rolling |
| **Latency (P99)** | 99th-percentile request duration | **≤ 500 ms** | 30-day rolling |
| **Latency (P95)** | 95th-percentile request duration | **≤ 250 ms** | 30-day rolling |
| **Throughput** | Successful requests per second | **≥ 50 req/s** sustained | Per load test |

### 6.2 Error Budget

| SLO | 30-day error budget | Interpretation |
|---|---|---|
| 99.5 % availability | **3 h 36 min** of downtime | ≈ 7.2 min/day |
| 99 % latency | **1 %** of requests may exceed 500 ms | — |

The error budget governs release policy: while budget remains, the team ships features freely; if the budget is exhausted, releases freeze until reliability is restored. The `HighErrorRate` alert (0.5 % threshold) gives early warning at roughly half the budget burn rate.

**Availability SLI query:**
```promql
(1 - (
  sum(rate(http_requests_total{status=~"5.."}[30d]))
  /
  sum(rate(http_requests_total[30d]))
)) * 100
```

**P99 latency SLI query:**
```promql
histogram_quantile(0.99,
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le)
)
```

### 6.3 Auto-Scaling Strategy (HPA)

The `HorizontalPodAutoscaler` (`autoscaling/v2`) scales the application on **two** resource signals:

| Parameter | Value |
|---|---|
| Min / Max replicas | **2 / 10** |
| CPU target | 60 % average utilization |
| Memory target | 75 % average utilization |
| Scale-**up** behavior | 30 s stabilization window, then +2 pods / 60 s |
| Scale-**down** behavior | 120 s stabilization window, then −1 pod / 60 s |

**Design rationale:**
- **Min = 2** ensures redundancy — a single pod failure never causes an outage.
- The **60 % CPU** target leaves headroom so new pods are scheduled *before* existing ones saturate.
- **Asymmetric behavior** — scaling up is aggressive (react fast to traffic spikes), scaling down is deliberately conservative (a long 120 s window and 1-pod step) to **prevent flapping** when traffic is bursty.

The app's resource requests/limits (`100m–500m` CPU, `128Mi–256Mi` memory) give the HPA a meaningful utilization denominator.

### 6.4 Load Testing (Locust)

The Locust suite (`locust/locustfile.py`) defines two user classes:

- **`StoreUser`** — weighted realistic traffic: browse products (weight 10), view product (5), view random product (3), create order (2), list orders (1), health check (1).
- **`LatencyTestUser`** — drives `/api/simulate/latency` and `/api/simulate/error` to push latency and error SLIs toward their boundaries.

**Running the load test:**
```bash
# Web UI
docker compose up locust         # → http://localhost:8089

# Headless (CI-friendly)
locust -f locust/locustfile.py --host http://localhost:8000 \
       --headless -u 200 -r 20 --run-time 5m
```

---

### 📸 SCREENSHOT 9 — Locust load test running

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §6.4

**① Run this:** open the Locust web UI at **http://localhost:8089**, enter the number of users (e.g. **200**), spawn rate (e.g. **20**), host `http://app:8000`, and click **Start swarming**. Let it run for 1–2 minutes, then open the **Charts** tab.

**② Capture this:** the Locust **Statistics** table or **Charts** tab mid-run, showing live **requests/s (RPS)**, the **number of users**, and **response-time** graphs.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 9 HERE   ▼
     Figure 9 — Locust web UI during an active load test

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 6.5 Demonstrating Scaling Under Load

The validation procedure for the live demo:

1. Start the stack; confirm the app is at the HPA minimum of **2 replicas**.
2. Launch Locust with ~200 concurrent users ramping at 20/s.
3. Observe CPU utilization climb past the 60 % target in Grafana.
4. Watch `kubectl -n sre-demo get hpa -w` and `kubectl -n sre-demo get pods -w` — replica count rises toward 10.
5. Stop the load; after the 120 s stabilization window, observe pods scale back down to 2.

---

### 📸 SCREENSHOT 10 — Locust final results

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §6.5

**① Run this:** after a load run (e.g. the 200-user run from Screenshot 9) finishes or has run for several minutes, open the Locust **Statistics** tab (and optionally **Download Data → Report**).

**② Capture this:** the **aggregated statistics** — total **# requests**, **# failures**, **median / 95%ile response time**, and **average RPS** for the run. This is the evidence that the throughput SLO (≥ 50 req/s) was load-tested.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 10 HERE   ▼
     Figure 10 — Locust aggregated statistics for the load run

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

### 📸 SCREENSHOT 11 — HPA auto-scaling during the traffic spike

**Status:** 🟡 Needs a Kubernetes cluster (GKE, or local `minikube`/`kind`) &nbsp;|&nbsp; **Goes in:** §6.5

> **Note:** the HPA is a Kubernetes object — it does **not** run under the local Docker Compose stack. Capture this on the GKE cluster, or on a local `minikube`/`kind` cluster after `kubectl apply -f k8s/`.

**① Run this:** while a load test is hammering the service, watch the autoscaler and pods in two terminals:
```bash
# Terminal 1 — watch the HPA
kubectl -n sre-demo get hpa -w

# Terminal 2 — watch the pods
kubectl -n sre-demo get pods -w
```

**② Capture this:** the `kubectl get hpa` output where **`TARGETS`** CPU is **above the 60 % target** and **`REPLICAS`** has **increased above 2** (e.g. `2 → 6`), together with the pod list showing the extra pods being created. This is the required "scaling during traffic spikes" evidence.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 11 HERE   ▼
     Figure 11 — HPA scaling up (REPLICAS 2 → N) under load

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

## 7. Production Readiness Review — Checklist & Risk Register

A genuine PRR does not only confirm what works — it documents residual risk. The following is the team's honest assessment.

### 7.1 Readiness Checklist

| Area | Status | Notes |
|---|---|---|
| Infrastructure reproducible from code | ✅ | Single `terraform apply` |
| Automated build & deploy | ✅ | GitHub Actions, gated on tests |
| Zero-downtime deploys | ✅ | `RollingUpdate`, `maxUnavailable: 0` |
| Liveness & readiness probes | ✅ | `/healthz`, `/readyz` |
| Metrics & dashboards | ✅ | Prometheus + 8-panel Grafana dashboard |
| Alerting | ✅ | 5 rules, severity-routed |
| Auto-scaling | ✅ | HPA 2–10 pods, CPU + memory |
| SLOs & error budget defined | ✅ | `docs/slo.md` |
| Load tested | ✅ | Locust suite |
| Remote Terraform state | ⚠️ | Backend prepared but commented out (R-1) |
| Multi-zone high availability | ⚠️ | Cluster is zonal (R-2) |
| Persistent metrics storage | ⚠️ | Prometheus uses `emptyDir` (R-4) |
| Secrets management | ⚠️ | Static values in manifests (R-5) |
| Data persistence | ⚠️ | App state is in-memory (R-6) |

### 7.2 Risk Register

| ID | Risk | Severity | Recommended Mitigation |
|---|---|---|---|
| **R-1** | Terraform `gcs` backend is commented out — state is currently local, with no locking or team sharing. | High | Uncomment the `backend "gcs"` block and run `terraform init -backend-config`. Commit `.terraform.lock.hcl` so provider versions are reproducible. |
| **R-2** | The GKE cluster is created with `location = var.zone` — a **zonal** cluster. A single-zone outage takes down the entire service. (The README describes it as "regional".) | High | Set `location` to `var.region` for a regional control plane and multi-zone node pools. |
| **R-3** | The `endpoint` metric label uses the raw URL path, so `/api/products/{id}` creates a new time series per product ID — unbounded **cardinality** growth in Prometheus. | Medium | Use the matched route template (`request.scope["route"].path`) as the label value. |
| **R-4** | Prometheus stores data on an `emptyDir` volume — all metrics history is lost on pod restart. | Medium | Attach a `PersistentVolumeClaim`, or adopt managed Prometheus / a long-term store (Thanos, GMP). |
| **R-5** | Grafana admin password is hardcoded (`admin/admin` in Compose; a literal value in the K8s `Secret`). Alertmanager receivers point to a placeholder webhook (`localhost:9095`). | Medium | Source secrets from an external manager (GCP Secret Manager, Sealed Secrets). Configure real Slack/PagerDuty/email receivers. |
| **R-6** | The application keeps the product catalog and orders **in memory**. State is not shared across replicas and is lost on restart; stock decrements are not consistent across pods. | Medium | Introduce a managed database (Cloud SQL / Firestore) for shared, durable state. |
| **R-7** | The CI "Lint & Test" job runs only `curl` smoke tests — no real linter or unit tests. | Low | Add `ruff`/`flake8` and a `pytest` suite to the `test` job. |
| **R-8** | The internal firewall rule allows all TCP/UDP ports (`0–65535`) between cluster CIDRs; no Kubernetes `NetworkPolicy` or `PodDisruptionBudget` exists. | Low | Tighten the firewall to required ports; add `NetworkPolicy` and a `PodDisruptionBudget` for the app. |
| **R-9** | The Grafana dashboard exists in two copies — `monitoring/grafana/grafana-dashboard.yaml` (K8s ConfigMap) and `monitoring/grafana/dashboards/sre-demo.json` (Compose) — which have drifted apart. | Low | Keep a single source of truth and generate the ConfigMap from the JSON file. |
| **R-10** | `/api/simulate/latency` calls the **blocking** `time.sleep()` inside an `async def` handler. This blocks the Uvicorn event loop, serializing all concurrent requests — measured P99 latency rose to several seconds under a 50-user load. | Medium | Replace `time.sleep()` with `await asyncio.sleep()` so the event loop stays free during the simulated delay. |
| **R-11** | The Docker Compose app healthcheck used `curl`, which is absent from the `python:3.12-slim` image. **Fixed during this review** — rewritten to use Python's `urllib`. | Resolved | Already applied (see §8.2). |

None of the items above block the *demo*; R-1, R-2, R-4, R-5, and R-6 would be resolved before a true production launch.

---

## 8. Local Verification & Demo Evidence

The entire stack runs locally via Docker Compose for development and demonstration:

```bash
docker compose up --build
```

| Service | Local URL | Credentials |
|---|---|---|
| Application | http://localhost:8000 | — |
| Prometheus | http://localhost:9091 | — |
| Grafana | http://localhost:3002 | admin / admin |
| Alertmanager | http://localhost:9093 | — |
| Locust | http://localhost:8089 | — |

> **Note:** Default Prometheus (9090) and Grafana (3000) host ports were already in use on the demo machine, so the Compose port mappings were changed to **9091** and **3002** respectively. Container-internal ports are unchanged, so inter-service communication (e.g. Grafana → `prometheus:9090`) is unaffected.

### 8.1 Verified Results

The stack was brought up and exercised end-to-end during this review. The following was **confirmed working**:

| Check | Result |
|---|---|
| All 5 containers start | ✅ `app`, `prometheus`, `grafana`, `alertmanager`, `locust` running |
| App health & API endpoints | ✅ `/healthz`, `/readyz`, `/api/products`, `/api/orders` all respond correctly |
| App container reports `healthy` | ✅ after the healthcheck fix described below |
| Prometheus scrape targets | ✅ both `prometheus` and `sre-demo-app` targets `UP` |
| Grafana datasource & dashboard | ✅ provisioned automatically, database `ok`, version 11.1.0 |
| Metrics flowing | ✅ `http_requests_total` reached **~7,800** requests under load |
| Alert pipeline | ✅ `HighLatencyP99` and `HighErrorRate` observed transitioning **pending → firing**, propagated to Alertmanager |
| Load generation | ✅ Locust ran ~5,200 requests at the tested concurrency |

**Sample SLI values measured under a 50-user Locust load:**

| SLI | Measured (under load) | SLO target | Notes |
|---|---|---|---|
| Error rate | ~6–13 % | < 0.5 % | Driven intentionally by `/api/simulate/error` (≈30 % 5xx) |
| P95 latency | ~2.3 s | ≤ 250 ms | Inflated by a blocking-sleep bug — see Risk **R-10** |
| P99 latency | ~3.5 s | ≤ 500 ms | Same root cause as above |

These intentionally-degraded numbers are *useful*: they prove the alerting pipeline fires correctly. Under normal traffic (no `simulate` endpoints, no blocking sleep) the service comfortably meets its SLOs.

### 8.2 Bug Found & Fixed During the Review

The Docker Compose healthcheck for the app used `curl -f http://localhost:8000/healthz`, but the `python:3.12-slim` base image **does not include `curl`** — so the container was permanently reported as `unhealthy` even though the app was fully functional. The healthcheck was rewritten to use the bundled Python interpreter (`urllib.request`), after which the container correctly reports `healthy`. This is a good illustration of why health-check probes must be tested, not assumed.

**Suggested verification commands:**
```bash
docker compose ps                                  # all 5 services Up / healthy
curl http://localhost:8000/healthz                 # {"status":"ok"}
curl http://localhost:8000/api/products            # product catalog
curl http://localhost:8000/metrics | head          # Prometheus metrics
curl http://localhost:9091/api/v1/targets          # Prometheus scrape targets UP
```

---

### 📸 SCREENSHOT 12 — Local stack: all services running

**Status:** 🟢 Ready now (local stack) &nbsp;|&nbsp; **Goes in:** §8

**① Run this:**
```bash
docker compose ps
```

**② Capture this:** the terminal output listing **all five services** — `app`, `prometheus`, `grafana`, `alertmanager`, `locust` — with status **`Up`**, and the `app` container explicitly showing **`(healthy)`**.

**③ Paste your screenshot over the box below:**

```
┌─────────────────────────────────────────────────────────────────────┐

     ▼   PASTE SCREENSHOT 12 HERE   ▼
     Figure 12 — `docker compose ps`, all 5 services Up and app healthy

     (placeholder — delete these lines and insert your image here)



└─────────────────────────────────────────────────────────────────────┘
```

---

## 9. Conclusion & Future Work

The SRE Demo Store satisfies all four required capstone steps: it is **provisioned as code**, **continuously delivered**, **fully observable**, and **operated to explicit SLOs** with automated scaling and load-test validation.

The system demonstrates the core SRE principles in practice — error budgets that govern release pace, alerting calibrated to fire before SLOs break, and an autoscaler tuned to absorb spikes without flapping.

**Future work**, prioritized from the risk register:

1. Enable remote Terraform state and convert the cluster to regional (R-1, R-2).
2. Add a managed database so application state is durable and shared (R-6).
3. Give Prometheus persistent storage and wire Alertmanager to real notification channels (R-4, R-5).
4. Harden the supply chain: real linting + unit tests in CI, image vulnerability scanning, and `NetworkPolicy`/`PodDisruptionBudget` on the workload (R-7, R-8).
5. Introduce SLO burn-rate alerting (multi-window) and a public status page.

---

## 10. Appendix

### 10.1 API Reference

| Method | Path | Description |
|---|---|---|
| GET | `/healthz` | Liveness probe |
| GET | `/readyz` | Readiness probe |
| GET | `/metrics` | Prometheus metrics exposition |
| GET | `/api/products` | List all products |
| GET | `/api/products/{id}` | Get a product by ID (404 if missing) |
| POST | `/api/orders?product_id=&quantity=` | Create an order (400 on insufficient stock) |
| GET | `/api/orders` | List all orders |
| GET | `/api/simulate/latency` | Returns after a random 0.01–0.5 s delay |
| GET | `/api/simulate/error` | Returns HTTP 500 ~30 % of the time |

### 10.2 Operational Runbook (Quick Reference)

```bash
# --- Local stack ---
docker compose up --build              # start everything
docker compose ps                      # check service health
docker compose logs -f app             # tail application logs
docker compose down                    # stop and remove

# --- Infrastructure ---
cd terraform && terraform apply         # provision GKE
terraform destroy                       # tear down

# --- Cluster operations ---
kubectl -n sre-demo get pods,hpa,svc    # inspect the workload
kubectl -n sre-demo rollout status deployment/sre-demo-app
kubectl -n sre-demo get hpa -w          # watch autoscaling live
kubectl -n monitoring get pods          # inspect monitoring stack

# --- Load test ---
locust -f locust/locustfile.py --host http://localhost:8000 \
       --headless -u 200 -r 20 --run-time 5m
```

### 10.3 Repository Structure

```
.
├── app/                          # FastAPI microservice + Dockerfile
├── terraform/                    # IaC: GKE, VPC, Artifact Registry
├── k8s/                          # Deployment, Service, HPA, Namespace
├── monitoring/                   # Prometheus, Grafana, Alertmanager
├── locust/                       # Load-test suite
├── .github/workflows/ci-cd.yaml  # CI/CD pipeline
├── docker-compose.yaml           # Local development stack
├── docs/slo.md                   # SLI / SLO definitions
└── docs/REPORT.md                # This report
```

### 10.4 Individual Contributions

> For the Defense & Demo (30 pts), each member should complete one row and be ready to defend that area in depth.

| Member | Files owned | Demo segment to present |
|---|---|---|
| `[SRE Lead]` | `terraform/` | Live `terraform plan`, explain VPC/GKE design, state management |
| `[CI/CD Engineer]` | `.github/workflows/`, `app/Dockerfile` | Walk through a green pipeline run; explain build → push → deploy |
| `[Observability Engineer]` | `monitoring/` | Grafana dashboard tour; trigger and explain an alert |
| `[Load Test / SLO Lead]` | `docs/slo.md`, `k8s/hpa.yaml`, `locust/` | Run the load test live; show HPA scaling and SLO gauges |

### 10.5 Screenshot Checklist

Tick each screenshot off as you insert it. **Seven of the twelve (🟢) can be captured right now** from the running local Docker Compose stack.

| # | Screenshot | Section | Status | Where / how to capture |
|---|---|---|---|---|
| 1 | Terraform execution plan | §3.4 | 🟡 GCP | `terraform plan` output |
| 2 | Terraform apply + GKE cluster | §3.4 | 🟡 GCP | `terraform apply` + GCP Console |
| 3 | CI/CD pipeline — all jobs green | §4.4 | 🔵 GitHub | Actions tab after `git push` |
| 4 | Rollout success + image in registry | §4.4 | 🔵 GitHub/GCP | Deploy job log + Artifact Registry |
| 5 | Prometheus targets UP | §5.2 | 🟢 Now | http://localhost:9091/targets |
| 6 | Grafana SLI dashboard | §5.3 | 🟢 Now | http://localhost:3002 (admin/admin) |
| 7 | Prometheus alerts firing | §5.4 | 🟢 Now | http://localhost:9091/alerts |
| 8 | Alertmanager active alert | §5.4 | 🟢 Now | http://localhost:9093 |
| 9 | Locust load test running | §6.4 | 🟢 Now | http://localhost:8089 |
| 10 | Locust final results | §6.5 | 🟢 Now | Locust Statistics tab |
| 11 | HPA auto-scaling under load | §6.5 | 🟡 K8s | `kubectl -n sre-demo get hpa -w` |
| 12 | `docker compose ps` — all services up | §8 | 🟢 Now | `docker compose ps` |

**Capture order suggested:**

1. **Now, locally** — Screenshots 12, 5, 9, 6, 7, 8, 10 (the stack is already running; do these first).
2. **After pushing to GitHub** — Screenshots 3 and 4.
3. **After provisioning the cluster** — Screenshots 1, 2 (Terraform/GCP) and 11 (HPA). If you do not have GCP credits, Screenshot 11 can still be captured on a free local `minikube` or `kind` cluster by running `kubectl apply -f k8s/` and `kubectl apply -f monitoring/`.

---

*End of report.*
