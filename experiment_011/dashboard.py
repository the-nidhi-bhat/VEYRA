"""Loopback-only read-only dashboard for persisted Experiment 011 ledger rows."""

from __future__ import annotations

import html
import json
import math
import argparse
import tempfile
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evidence_ledger import EvidenceLedger


DEFAULT_LEDGER = Path(tempfile.gettempdir()) / "veyra-experiment-011-demo" / "evidence_ledger.jsonl"


def read_dashboard_data(ledger_path=DEFAULT_LEDGER):
    empty = {"verified": False, "errors": [], "events": [], "latency": [], "behavior": [],
             "quality": [], "alerts": [], "alert_breakdown": {}}
    try:
        ledger = EvidenceLedger(ledger_path, create=False)
        valid, _, errors = ledger.verify_chain()
        if not valid:
            empty["errors"] = list(errors)
            return empty
        records = ledger._read()
        events = []
        latencies, behaviors, qualities, alerts = [], [], [], []
        for record in records:
            if not isinstance(record, dict):
                continue
            details = record.get("details")
            e011 = details.get("experiment_011") if isinstance(details, dict) else None
            event = e011.get("event") if isinstance(e011, dict) else None
            if not isinstance(event, dict):
                continue
            event_alerts = e011.get("alerts", [])
            if not isinstance(event_alerts, list):
                event_alerts = []
            events.append({"event_id": event.get("event_id"), "session_id": event.get("session_id"),
                           "timestamp_utc": event.get("timestamp_utc"), "task_id": event.get("task_id"),
                           "status_code": event.get("status_code"), "total_latency_sec": event.get("total_latency_sec"),
                           "throughput_tps": event.get("throughput_tps"), "source": event.get("source")})
            for target, value in ((latencies, event.get("total_latency_sec")),
                                  (behaviors, record.get("anomaly_score"))):
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                    target.append(float(value))
            quality = e011.get("event_quality")
            if isinstance(quality, dict) and isinstance(quality.get("correctness"), bool):
                qualities.append(1.0 if quality["correctness"] else 0.0)
            alerts.extend(item for item in event_alerts if isinstance(item, dict))
        breakdown = Counter(str(a.get("category", "unknown")) for a in alerts)
        return {"verified": True, "errors": [], "events": events, "latency": latencies,
                "behavior": behaviors, "quality": qualities, "alerts": alerts,
                "alert_breakdown": dict(sorted(breakdown.items()))}
    except Exception as exc:
        empty["errors"] = [f"{type(exc).__name__}: ledger unavailable or malformed"]
        return empty


def _svg(values, label, color):
    if not values:
        return '<p class="empty">No verified persisted values.</p>'
    width, height = 700, 150
    low, high = min(values), max(values)
    span = high - low or 1.0
    points = " ".join(f"{25 + i * (width - 50) / max(1, len(values) - 1):.1f},{height - 25 - (v-low)/span*(height-50):.1f}"
                      for i, v in enumerate(values))
    return (f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(label)}">'
            f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{points}"/></svg>'
            f'<small>Persisted samples: {len(values)} · range {low:.4g}–{high:.4g}</small>')


def render_page(data):
    if not data["verified"]:
        charts = '<p>Charts suppressed because the local ledger is unverified or unavailable.</p>'
    else:
        charts = ('<div class="grid">' +
                  '<section><h2>Latency timeline (seconds)</h2>' + _svg(data["latency"], "Latency timeline", "#60d6c7") + '</section>' +
                  '<section><h2>Behavior anomaly trend</h2>' + _svg(data["behavior"], "Behavior anomaly trend", "#a991ff") + '</section>' +
                  '<section><h2>Quality trend</h2>' + _svg(data["quality"], "Quality trend", "#ffc66d") + '</section></div>')
    rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(event.get(k, '')))}</td>" for k in
                  ("timestamp_utc", "task_id", "status_code", "total_latency_sec", "throughput_tps")) + "</tr>"
                  for event in data["events"][-40:][::-1])
    breakdown = ", ".join(f"{html.escape(k)}: {v}" for k, v in data["alert_breakdown"].items()) or "None"
    alert_items = "".join(f"<li>{html.escape(str(a.get('rule_id', 'unknown')))} — {html.escape(str(a.get('message', '')))}</li>"
                          for a in data["alerts"][-40:][::-1]) or "<li>No persisted alerts</li>"
    state = "VERIFIED" if data["verified"] else "UNVERIFIED"
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<title>VEYRA Experiment 011</title><style>body{font:15px system-ui;background:#0c1220;color:#edf2ff;margin:2rem}"
            "main{max-width:1100px;margin:auto}section{background:#18243a;padding:1rem;border-radius:12px;margin:1rem 0}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:1rem}svg{width:100%}"
            "table{width:100%;border-collapse:collapse}td,th{padding:.5rem;border-bottom:1px solid #39465c;text-align:left}</style>"
            f"<main><small>TEAM INFINITY ∞ · EXPERIMENT 011</small><h1>Inference integrity evidence</h1>"
            f"<section><b>{state}</b> · {len(data['events'])} persisted events · {len(data['alerts'])} alerts</section>{charts}"
            f"<section><h2>Alert history and breakdown</h2><p>{breakdown}</p><ul>{alert_items}</ul></section>"
            f"<section><h2>Persisted event telemetry</h2><table><tr><th>UTC</th><th>Task</th><th>Status</th><th>Latency s</th><th>Tokens/s</th></tr>{rows}</table></section>"
            f"<section><h2>Ledger verification</h2><p>{state}</p><code>{html.escape('; '.join(data['errors']))}</code></section></main>")


def make_handler(ledger_path=DEFAULT_LEDGER):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            data = read_dashboard_data(ledger_path)
            if self.path == "/api/status":
                payload = {"verified": data["verified"], "errors": data["errors"],
                           "event_count": len(data["events"]), "alert_count": len(data["alerts"]),
                           "alert_breakdown": data["alert_breakdown"]}
                body, content_type = json.dumps(payload).encode(), "application/json"
            elif self.path == "/api/events":
                body, content_type = json.dumps({"verified": data["verified"], "events": data["events"],
                                                  "alerts": data["alerts"]}).encode(), "application/json"
            elif self.path == "/":
                body, content_type = render_page(data).encode(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *_args):
            pass
    return Handler


def serve(host="127.0.0.1", port=8011, ledger_path=DEFAULT_LEDGER):
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("Experiment 011 dashboard must bind to loopback")
    server = ThreadingHTTPServer((host, port), make_handler(ledger_path))
    print(f"Experiment 011 dashboard at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8011)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    arguments = parser.parse_args()
    serve(arguments.host, arguments.port, arguments.ledger)
