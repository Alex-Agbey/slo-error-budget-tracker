#!/usr/bin/env python3
"""
slo_tracker.py
Calculates and reports Service Level Objective (SLO) compliance and error budgets 
by querying Prometheus metrics and dispatching alerts/reports to Slack.
"""

import logging
import os
import sys
from datetime import datetime
from typing import Any, Dict, Optional, Tuple
import requests

# Configure robust production logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("SLOTracker")

# Configuration via Environment Variables
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://localhost:9090").rstrip("/")
SLACK_WEBHOOK = os.environ.get("SLACK_WEBHOOK_URL", "")

# Service SLO Configurations
SERVICES = {
    "payment-service": {
        "availability_slo": 0.999,      # 99.9%
        "latency_slo_p99": 0.5,         # 500ms
        "window_days": 30,
    },
    "api-gateway": {
        "availability_slo": 0.9999,    # 99.99%
        "latency_slo_p99": 0.2,         # 200ms
        "window_days": 30,
    },
    "user-service": {
        "availability_slo": 0.999,      # 99.9%
        "latency_slo_p99": 1.0,         # 1 second
        "window_days": 30,
    },
}

def query_prometheus(query: str) -> Optional[float]:
    """Executes a PromQL instant query against the Prometheus API."""
    try:
        url = f"{PROMETHEUS_URL}/api/v1/query"
        response = requests.get(url, params={"query": query}, timeout=10)
        response.raise_for_status()
        
        result = response.json()
        if result.get("status") == "success" and result.get("data", {}).get("result"):
            return float(result["data"]["result"][0]["value"][1])
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Prometheus connection error for query [{query}]: {e}")
        return None
    except (ValueError, IndexError, KeyError) as e:
        logger.error(f"Failed to parse Prometheus response: {e}")
        return None

def get_availability(service: str, window: str = "30d") -> Optional[float]:
    """Calculates availability ratio over a moving time window."""
    query = f'''
    sum(rate(http_requests_total{{job="{service}",status_code=~"2..|3.."}}[{window}])) 
    / 
    sum(rate(http_requests_total{{job="{service}"}}[{window}]))
    '''
    return query_prometheus(query.strip())

def calculate_error_budget(
    current_availability: float, 
    slo_target: float, 
    window_minutes: int
) -> Tuple[Optional[float], Optional[float]]:
    """Calculates remaining error budget in minutes and percentages."""
    if current_availability is None:
        return None, None
        
    allowed_downtime = window_minutes * (1 - slo_target)
    actual_downtime = window_minutes * (1 - current_availability)
    remaining_budget = allowed_downtime - actual_downtime
    
    if allowed_downtime == 0:
        remaining_pct = 0.0 if actual_downtime > 0 else 100.0
    else:
        remaining_pct = (remaining_budget / allowed_downtime) * 100
        
    return remaining_budget, remaining_pct

def generate_report() -> Dict[str, Any]:
    """Evaluates all services and generates a structured health and budget report."""
    report = {
        "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), 
        "services": {}
    }
    
    for service, config in SERVICES.items():
        window_days = config.get("window_days", 30)
        window_minutes = window_days * 24 * 60
        window_str = f"{window_days}d"
        
        availability = get_availability(service, window=window_str)
        slo = config["availability_slo"]
        
        if availability is not None:
            remaining_min, remaining_pct = calculate_error_budget(
                availability, slo, window_minutes
            )
            if availability >= slo:
                status = "AT_RISK" if (remaining_pct is not None and remaining_pct < 10) else "OK"
            else:
                status = "BREACHED"
        else:
            remaining_min, remaining_pct, status = None, None, "NO_DATA"
            
        report["services"][service] = {
            "availability": round(availability * 100, 4) if availability is not None else None,
            "slo_target": round(slo * 100, 3),
            "status": status,
            "error_budget_remaining_minutes": round(remaining_min, 1) if remaining_min is not None else None,
            "error_budget_remaining_pct": round(remaining_pct, 1) if remaining_pct is not None else None,
        }
    return report

def post_to_slack(report: Dict[str, Any]) -> None:
    """Dispatches the formatted report to Slack blocks layout for readability."""
    if not SLACK_WEBHOOK:
        logger.warning("SLACK_WEBHOOK_URL environment variable is unset. Skipping alert.")
        return

    emoji_map = {"OK": "🟢", "AT_RISK": "⚠️", "BREACHED": "🔴", "NO_DATA": "⚪"}
    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": "📊 Weekly Infrastructure SLO Report"}},
        {"type": "divider"}
    ]

    for service, data in report["services"].items():
        emoji = emoji_map.get(data["status"], "⚪")
        avail = f"`{data['availability']}%`" if data['availability'] is not None else "*N/A*"
        
        if data['error_budget_remaining_pct'] is not None:
            budget_color = "_" if data['error_budget_remaining_pct'] >= 10 else "*"
            budget = f"{budget_color}{data['error_budget_remaining_pct']}% remaining{budget_color} ({data['error_budget_remaining_minutes']} min)"
        else:
            budget = "*N/A*"

        text_content = (
            f"{emoji} *{service}*\n"
            f"• Current Availability: {avail} (Target: `{data['slo_target']}%`)\n"
            f"• Error Budget: {budget}\n"
            f"• Status: `{data['status']}`"
        )
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": text_content}})

    try:
        response = requests.post(SLACK_WEBHOOK, json={"blocks": blocks}, timeout=10)
        response.raise_for_status()
        logger.info("Successfully posted SLO report to Slack.")
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to deliver Slack payload: {e}")

if __name__ == "__main__":
    logger.info("Starting automated SLO calculation engine...")
    slo_report = generate_report()
    import json
    print(json.dumps(slo_report, indent=2))
    post_to_slack(slo_report)
