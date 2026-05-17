# Service Level Objectives (SLOs)

## Service: SRE Demo Store API

### SLI / SLO Definitions

| SLI (Indicator) | Metric | SLO (Objective) | Window |
|---|---|---|---|
| **Availability** | `1 - (rate of 5xx responses / total requests)` | **≥ 99.5 %** | 30-day rolling |
| **Latency (P99)** | 99th percentile request duration | **≤ 500 ms** | 30-day rolling |
| **Latency (P95)** | 95th percentile request duration | **≤ 250 ms** | 30-day rolling |
| **Throughput** | Successful requests per second | **≥ 50 req/s** sustained | Per load test |

### Error Budget

| SLO | Budget (30 days) | Meaning |
|---|---|---|
| 99.5 % availability | **3 h 36 min** downtime allowed | ~7.2 min/day |
| 99 % latency | **1 %** of requests may exceed 500 ms | |

### PromQL Queries Used

**Availability SLI:**

```promql
(1 - (
  sum(rate(http_requests_total{status=~"5.."}[30d]))
  /
  sum(rate(http_requests_total[30d]))
)) * 100
```

**Latency SLI (P99):**

```promql
histogram_quantile(0.99,
  sum(rate(http_request_duration_seconds_bucket[5m])) by (le)
)
```

**Latency SLI (% of requests < 500 ms):**

```promql
sum(rate(http_request_duration_seconds_bucket{le="0.5"}[30d]))
/
sum(rate(http_request_duration_seconds_count[30d]))
* 100
```

### Alert Thresholds

| Alert | Condition | Severity | For |
|---|---|---|---|
| HighErrorRate | Error rate > 0.5% | Critical | 2 min |
| HighLatencyP99 | P99 > 500ms | Warning | 2 min |
| PodNotReady | Pod not ready | Warning | 5 min |
| HighCPUUsage | CPU > 85% of limit | Warning | 3 min |
| HighMemoryUsage | Memory > 85% of limit | Warning | 3 min |

### Auto-Scaling Policy

The Horizontal Pod Autoscaler (HPA) is configured as follows:

| Parameter | Value |
|---|---|
| Min replicas | 2 |
| Max replicas | 10 |
| CPU target | 60% average utilization |
| Memory target | 75% average utilization |
| Scale-up window | 30s stabilization, +2 pods / 60s |
| Scale-down window | 120s stabilization, -1 pod / 60s |

This conservative scale-down policy prevents flapping during variable traffic.
