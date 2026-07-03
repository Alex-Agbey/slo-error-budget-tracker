SRE
# 📊 Real-Time SLO Compliance & Error Budget Tracker

A production-grade, resilient Site Reliability Engineering (SRE) automation service designed to dynamically track Service Level Objectives (SLOs), calculate rolling multi-service error budgets from Prometheus TSDB metrics, and dispatch structured alert snapshots directly to engineering communication channels.

---

## 🏗️ Architecture Design Overview

The system operates as an out-of-band monitoring microservice, querying raw metric dimensions and transforming them into real-time business reliability insights:

* **Telemetry Ingestion Engine:** Prometheus (PromQL query interface).
* **Data Transformation Core:** Python 3 (Type-hinted math pipeline & failure-domain isolator).
* **Notification Routing Sink:** Slack Webhook Engine API (leveraging structural Block Kit payloads).
* **Observability Visualizer:** Grafana Dashboard JSON schema (`/dashboards`).

---

## 📉 Core Engineering Metrics & Formulas

To maintain strict compliance monitoring, the tracking engine computes the service availability ratio over a moving **30-day structural window** using custom operational PromQL formulas:

$$\text{Availability Ratio} = \frac{\sum \text{rate}(\text{http\_requests\_total}\{\text{status\_code} \sim \text{"2..|3.."}\}[30d])}{\sum \text{rate}(\text{http\_requests\_total}[30d])}$$

### 🧮 Error Budget Derivation
Once availability is pulled, the system evaluates the absolute error budget consumption via the following logic:

* **Allowed Downtime (Minutes):**  
  $$\text{Window Minutes} \times (1 - \text{SLO Target})$$
* **Actual Downtime (Minutes):**  
  $$\text{Window Minutes} \times (1 - \text{Current Availability})$$
* **Remaining Budget (%):**  
  $$\left(\frac{\text{Allowed Downtime} - \text{Actual Downtime}}{\text{Allowed Downtime}}\right) \times 100$$

---

## 🛠️ Enterprise-Grade Software Engineering Standards Applied

To ensure this service can run reliably inside production infrastructure environments (such as Kubernetes pods or Docker containers), the following core engineering practices were built directly into the codebase:

* **🛡️ Zero-Division Guarding (Defensive Coding):** Implements structural control checks that completely eliminate risk of runtime application panics or `ZeroDivisionError` crashes when processing metrics for brand-new microservices with zero incoming data packets or theoretical 100% SLO boundaries.
* **⚡ Graceful Network Degradation & Retries:** Wrapped with native connection timeout guards and automated HTTP status verification (`response.raise_for_status()`). If downstream targets (Prometheus or Slack) experience transit drops, the script flags logs cleanly instead of breaking execution loops.
* **🪵 Structured Container Logging:** Replaced standard stdout `print()` scripts with Python's native thread-safe `logging` framework streaming structured telemetry strings (`TIMESTAMP [LEVEL] LOGGER_NAME: MESSAGE`) perfect for modern log aggregators (fluentd, Promtail, AWS CloudWatch).
* **🎯 Explicit Static Typing:** Enforces clean type-hint arrays (`Optional[float]`, `Tuple[X, Y]`, `Dict[str, Any]`), establishing a clear API boundary layout that accelerates automated CI/CD pipeline lint checks.

---

## 🚀 Getting Started & Local Sandbox Execution

### 1. Prerequisites
* Python 3.8+
* Docker Desktop & Docker Compose (for sandboxed runtime execution)

### 2. Run the Sandboxed Monitoring Stack
To spin up a local test suite containing a localized Prometheus container alongside an automated metrics load generator (`avalanche`), execute:

```bash
docker compose up -d



MSYS_NO_PATHCONV=1 docker run --rm \
  -v "$PWD":/app \
  -w /app \
  --network="host" \
  python:3.10-slim \
  bash -c "pip install -r requirements.txt && python scripts/slo_tracker.py"



export PROMETHEUS_URL="http://your-prometheus-cluster:9090"
export SLACK_WEBHOOK_URL="[https://hooks.slack.com/services/T000/B000/X000](https://hooks.slack.com/services/T000/B000/X000)"


.
├── .gitignore                          # Prevents environmental secret leaks (.env)
├── README.md                           # Core Project Architectural Blueprint
├── requirements.txt                    # Explicit pip dependencies file
├── dashboards/
│   └── grafana_slo_dashboard.json      # Declarative Grafana SLO Configuration Dashboard
└── scripts/
    └── slo_tracker.py                  # Core Resilient Calculation Application Logic
