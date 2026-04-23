#!/usr/bin/env python3
"""sre-weekly.py — grab a week of Prometheus metrics, summarize via Ollama.

Pulls a fixed set of PromQL queries (one value per query, averaged over 7d),
feeds them to a local LLM, prints a short weekly report in Markdown.

Usage:
    export PROM_URL=http://localhost:9090
    export OLLAMA_URL=http://localhost:11434
    export LLM_MODEL=llama3.1:8b
    python3 sre-weekly.py

The query set is opinionated (node_exporter + blackbox). Edit QUERIES for
your stack.
"""

from __future__ import annotations
import json
import os
import sys
import urllib.parse
import urllib.request

PROM_URL = os.environ.get("PROM_URL", "http://localhost:9090").rstrip("/")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "llama3.1:8b")
WINDOW = os.environ.get("WINDOW", "7d")

QUERIES: dict[str, str] = {
    "cpu_busy_avg":
        f"avg(1 - avg by(instance)(rate(node_cpu_seconds_total{{mode='idle'}}[{WINDOW}])))",
    "mem_used_pct_max":
        f"max_over_time((1 - node_memory_MemAvailable_bytes/node_memory_MemTotal_bytes)[{WINDOW}:5m])",
    "disk_lowest_free_pct":
        f"min(node_filesystem_avail_bytes{{fstype!~'tmpfs|overlay|squashfs'}} "
        f"/ node_filesystem_size_bytes)",
    "http_probe_success_ratio":
        f"avg_over_time(probe_success[{WINDOW}])",
    "failed_systemd_units":
        "sum(systemd_units_failed)",
    "node_reboots":
        f"sum(changes(node_boot_time_seconds[{WINDOW}]))",
}


def promq(expr: str) -> float | None:
    """Instant query against Prometheus. Returns a single float or None."""
    url = f"{PROM_URL}/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    with urllib.request.urlopen(url, timeout=10) as r:
        data = json.load(r)
    if data.get("status") != "success":
        return None
    results = data["data"]["result"]
    if not results:
        return None
    try:
        return float(results[0]["value"][1])
    except (KeyError, IndexError, ValueError):
        return None


def collect() -> dict[str, float | None]:
    return {name: promq(expr) for name, expr in QUERIES.items()}


def fmt_metrics(m: dict[str, float | None]) -> str:
    lines = []
    for name, v in m.items():
        lines.append(f"- {name}: {'n/a' if v is None else f'{v:.4f}'}")
    return "\n".join(lines)


def ask_llm(metrics: dict[str, float | None]) -> str:
    system = (
        "You are an SRE writing a WEEKLY HEALTH REPORT. The user supplies a"
        " list of metric name + current 7-day value. You return EXACTLY this"
        " Markdown:\n\n"
        "## Weekly SRE report — <today>\n\n"
        "### Top signals\n- 3-5 bullets, each citing a metric value\n\n"
        "### Watch next week\n- Up to 3 bullets, with the PromQL to monitor\n\n"
        "### What I would NOT act on\n- 1-2 bullets, things that look scary but are normal\n\n"
        "No preamble. Never invent metric names."
    )
    from datetime import date
    user = (
        f"Date: {date.today().isoformat()}\n"
        f"Window: {WINDOW}\n\n"
        f"Metrics:\n{fmt_metrics(metrics)}"
    )

    body = json.dumps({
        "model": LLM_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }).encode()

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.load(r)
    return resp.get("message", {}).get("content", "").strip()


def main() -> int:
    metrics = collect()
    if all(v is None for v in metrics.values()):
        print("All Prometheus queries returned no data — is Prom reachable?",
              file=sys.stderr)
        return 2

    print(ask_llm(metrics))
    return 0


if __name__ == "__main__":
    sys.exit(main())
