---
title: Prometheus and Grafana
summary: Monitoring fundamentals — metrics, logs and traces, the golden signals, SLIs and SLOs, how Prometheus scrapes and queries metrics, Grafana dashboards and alerts that people trust.
minutes: 60
match: Prometheus and Grafana | Monitoring
---

## Why it matters

You can't operate what you can't see. Monitoring tells you *that* something is wrong (ideally before users notice) and helps you find *why*. Prometheus and Grafana are the most common open-source monitoring stack, and the concepts carry over to CloudWatch, Datadog and others.

## Three kinds of telemetry

| Type | What it is | Good for | Examples |
| --- | --- | --- | --- |
| **Metrics** | Numbers over time | Dashboards, alerts, trends | request rate, error %, CPU, latency |
| **Logs** | Timestamped event records | Investigating specific events | nginx access log, app errors |
| **Traces** | One request's path across services | Finding which hop is slow | OpenTelemetry, Jaeger |

## What to measure: the golden signals

For any service, start with Google SRE's four golden signals:

1. **Latency** — how long requests take (look at p95/p99, not just the average).
2. **Traffic** — requests per second.
3. **Errors** — rate of failed requests (5xx, timeouts).
4. **Saturation** — how full the system is (CPU, memory, disk, connection pools, queue length).

For a CDN you'd add **cache hit ratio** and **origin error rate**; for servers, the **USE** method (Utilisation, Saturation, Errors) per resource.

## SLIs, SLOs and error budgets

- **SLI** (indicator): a measured value, for example "the share of requests answered successfully in under 300 ms".
- **SLO** (objective): the target for it, such as 99.9% over 30 days.
- **Error budget**: what the SLO allows to fail — 0.1% of 30 days is about 43 minutes. If the budget is being burned fast, slow down risky releases.

## How Prometheus works

```text
 Targets expose /metrics (text)          Prometheus server                     Grafana
 node_exporter :9100  ──┐   scrape     ┌──────────────────────┐   PromQL   ┌──────────────┐
 app /metrics   :8000 ──┼─ every 15s ─>│ time-series database │ <───────── │  dashboards  │
 blackbox (probes) ─────┘              │ + alerting rules     │            └──────────────┘
                                       └──────────┬───────────┘
                                                  │ firing alerts
                                                  v
                                           Alertmanager ──> email / Slack / PagerDuty
```

- Prometheus **pulls** (scrapes) metrics over HTTP from targets.
- **Exporters** translate systems into metrics: `node_exporter` (Linux host), `blackbox_exporter` (HTTP/DNS/TLS probes from outside), database exporters.
- Each series has a name and **labels**: `http_requests_total{method="GET",status="500",route="/api"}`.
- Metric types: **counter** (only goes up — use `rate()`), **gauge** (goes up and down), **histogram** (buckets, for percentiles).

### PromQL you'll actually use

```text
rate(http_requests_total[5m])                                         # requests per second
sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))   # error ratio
histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))     # p95 latency
100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)          # CPU %
(node_filesystem_avail_bytes / node_filesystem_size_bytes) * 100 < 10                     # disks under 10% free
probe_ssl_earliest_cert_expiry - time() < 86400 * 14                                      # certs expiring in 14 days
```

## Alerts people trust

- Alert on **symptoms users feel** (error rate, latency, availability) rather than every cause (one high-CPU blip).
- Use a duration (`for: 5m`) to avoid flapping.
- Every alert needs an owner and a **runbook link**: what it means and the first steps.
- Too many noisy alerts cause **alert fatigue**, and real incidents get ignored. Delete or fix alerts nobody acts on.

```yaml
groups:
  - name: web
    rules:
      - alert: HighErrorRate
        expr: sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.05
        for: 5m
        labels: { severity: page }
        annotations:
          summary: "More than 5% of requests failing"
          runbook: "https://wiki.example.com/runbooks/high-error-rate"
```

## Commands to try

A local stack with Docker Compose: Prometheus scraping itself and a node exporter, plus Grafana.

```bash
mkdir -p ~/mon-lab && cd ~/mon-lab
cat > prometheus.yml <<'EOF'
global:
  scrape_interval: 15s
scrape_configs:
  - job_name: prometheus
    static_configs: [{ targets: ["localhost:9090"] }]
  - job_name: node
    static_configs: [{ targets: ["node:9100"] }]
EOF
cat > compose.yml <<'EOF'
services:
  prometheus:
    image: prom/prometheus
    volumes: ["./prometheus.yml:/etc/prometheus/prometheus.yml:ro"]
    ports: ["127.0.0.1:9090:9090"]
  node:
    image: prom/node-exporter
  grafana:
    image: grafana/grafana
    ports: ["127.0.0.1:3000:3000"]
EOF
docker compose up -d
curl -s localhost:9090/api/v1/targets | grep -o '"health":"[a-z]*"'    # both targets should be "up"
# Open http://localhost:9090 and run: rate(node_cpu_seconds_total{mode!="idle"}[1m])
# Open http://localhost:3000 (admin/admin), add Prometheus data source http://prometheus:9090, import dashboard ID 1860 (Node Exporter Full)
docker compose down
```

## Common mistakes

- Averages hiding slow requests — use percentiles.
- Using `rate()` on a gauge or forgetting it on a counter.
- High-cardinality labels (user IDs, full URLs) that explode the number of series.
- Alerts without runbooks, or alerts that fire constantly and get muted.
- Monitoring only from inside: also probe from outside (blackbox), the way users connect.

## Self-check quiz

**Q1. Name the four golden signals.**

> **Answer:** Latency, traffic, errors and saturation.

**Q2. Why look at p95/p99 latency instead of the average?**

> **Answer:** Averages hide the slow tail; a small share of very slow requests can ruin experience for many users while the average looks fine.

**Q3. How much downtime does a 99.9% monthly availability SLO allow?**

> **Answer:** About 43 minutes in a 30-day month (0.1% of 43,200 minutes).

**Q4. Why wrap a counter in `rate()`?**

> **Answer:** A counter only increases, so its raw value isn't meaningful; `rate()` converts it to a per-second rate over a window and handles counter resets.

**Q5. What makes an alert good?**

> **Answer:** It reflects a real user-facing problem, is actionable, has a sensible threshold and duration, names an owner and links to a runbook.

## Interview questions

**How would you monitor a web application?**

> **Answer:** Collect the golden signals per service (request rate, error rate, p95/p99 latency, saturation), host metrics with node_exporter, and external probes for availability, DNS and certificate expiry. Centralise logs with request IDs, add tracing if there are multiple services, define SLOs, build a dashboard per service, and alert on SLO burn and user-facing symptoms with runbooks.

**What's the difference between monitoring and observability?**

> **Answer:** Monitoring checks known failure modes with predefined metrics and alerts. Observability is the ability to understand new, unexpected problems from the system's outputs — rich metrics, structured logs and traces you can slice by any dimension.

**What are SLOs and error budgets used for?**

> **Answer:** An SLO sets the reliability target users need, measured by an SLI. The error budget is the allowed unreliability; while there's budget left, teams can ship quickly, and if it's being exhausted they prioritise reliability work and slow risky changes.

**An alert fires every night at 2 a.m. and resolves itself. What do you do?**

> **Answer:** Investigate the pattern — often a scheduled job, backup or batch causing load. Either fix the cause (reschedule, add capacity), adjust the alert if it doesn't reflect user impact (threshold, duration, time-based silence for a known window), and document it. An alert that's routinely ignored should be fixed or removed.
