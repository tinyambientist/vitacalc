"""Check that the running stack works from end to end.

Run it after generate_traffic.py. Every check is repeated until it passes or
the time limit is reached. The exit code is 1 if any check failed.
"""

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

APP = "http://localhost:8080"
PROMETHEUS = "http://localhost:9090"
LOKI = "http://localhost:3100"
GRAFANA = "http://localhost:3000"

DASHBOARD = Path(__file__).parent.parent / "monitoring/grafana/dashboards/vitacalc.json"


def get_json(url: str, **params):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)


def prometheus_query(expression: str) -> list:
    return get_json(f"{PROMETHEUS}/api/v1/query", query=expression)["data"]["result"]


def loki_query(expression: str) -> list:
    return get_json(f"{LOKI}/loki/api/v1/query_range", query=expression)["data"]["result"]


def app_is_healthy() -> bool:
    return get_json(f"{APP}/health")["status"] == "ok"


def target_is_up() -> bool:
    result = prometheus_query('up{job="vitacalc"}')
    return bool(result) and result[0]["value"][1] == "1"


def alert_rules_are_loaded() -> bool:
    groups = get_json(f"{PROMETHEUS}/api/v1/rules")["data"]["groups"]
    names = {rule["name"] for group in groups for rule in group["rules"]}
    return {"VitaCalcDown", "VitaCalcHighErrorRate"} <= names


def grafana_is_healthy() -> bool:
    return get_json(f"{GRAFANA}/api/health")["database"] == "ok"


def datasources_exist() -> bool:
    uids = {source["uid"] for source in get_json(f"{GRAFANA}/api/datasources")}
    return {"prometheus", "loki"} <= uids


def dashboard_exists() -> bool:
    return get_json(f"{GRAFANA}/api/dashboards/uid/vitacalc")["dashboard"]["uid"] == "vitacalc"


def build_checks() -> list:
    """Return (description, function) pairs; a function returns something true on success."""

    checks = [
        ("app: /health answers ok", app_is_healthy),
        ("prometheus: target vitacalc is up", target_is_up),
        ("prometheus: both alert rules are loaded", alert_rules_are_loaded),
    ]
    # Send every Prometheus query of the dashboard to Prometheus itself.
    for panel in json.loads(DASHBOARD.read_text(encoding="utf-8"))["panels"]:
        if panel["datasource"]["uid"] == "prometheus":
            for target in panel["targets"]:
                checks.append((
                    f"dashboard query has data: {panel['title']}",
                    lambda expression=target["expr"]: prometheus_query(expression),
                ))
    checks += [
        ("loki: application logs arrive", lambda: loki_query('{service="vitacalc"}')),
        ("loki: filter by level ERROR", lambda: loki_query('{service="vitacalc", level="ERROR"}')),
        ("grafana: /api/health is ok", grafana_is_healthy),
        ("grafana: both data sources exist", datasources_exist),
        ("grafana: dashboard vitacalc exists", dashboard_exists),
    ]
    return checks


def passes_before(check, deadline: float) -> tuple[bool, str]:
    """Repeat one check until it passes or the deadline is reached."""

    while True:
        try:
            if check():
                return True, ""
            reason = "no data or unexpected answer"
        except (OSError, ValueError, KeyError) as error:
            reason = str(error)  # not started yet, or not the expected JSON
        if time.monotonic() >= deadline:
            return False, reason
        time.sleep(2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=120, help="seconds for all checks together")
    args = parser.parse_args()

    deadline = time.monotonic() + args.timeout
    failed = 0
    for description, check in build_checks():
        passed, reason = passes_before(check, deadline)
        if passed:
            print(f"PASS  {description}", flush=True)
        else:
            failed += 1
            print(f"FAIL  {description} ({reason})", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
