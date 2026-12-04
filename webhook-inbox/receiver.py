"""Small local inbox for Alertmanager webhook notifications."""

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading


events = []
events_lock = threading.Lock()
MAX_BODY_BYTES = 1_000_000
MAX_EVENTS = 100


class WebhookInbox(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "healthy"})
            return
        if self.path != "/alerts":
            self.respond(404, {"error": "use /alerts or /health"})
            return
        with events_lock:
            snapshot = list(events)
        self.respond(200, {"count": len(snapshot), "events": snapshot})

    def do_POST(self):
        if self.path != "/alerts":
            self.respond(404, {"error": "use POST /alerts"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BODY_BYTES:
                self.respond(413, {"error": "request body size is invalid"})
                return
            payload = json.loads(self.rfile.read(size))
        except (ValueError, json.JSONDecodeError):
            self.respond(400, {"error": "request body must be valid JSON"})
            return
        if not isinstance(payload, dict) or not isinstance(payload.get("alerts", []), list):
            self.respond(400, {"error": "expected an Alertmanager payload with an alerts list"})
            return

        event = {
            "received_at": datetime.now(timezone.utc).isoformat(),
            "status": payload.get("status", "unknown"),
            "receiver": payload.get("receiver"),
            "alerts": payload.get("alerts", []),
        }
        with events_lock:
            events.append(event)
            del events[:-MAX_EVENTS]

        alert_names = [alert.get("labels", {}).get("alertname", "unknown") for alert in event["alerts"]]
        print(f"Alertmanager {event['status']}: {', '.join(alert_names) or 'no alerts'}", flush=True)
        self.respond(200, {"accepted": True, "alert_count": len(event["alerts"])})

    def log_message(self, format_string, *args):
        print("webhook-inbox: " + format_string % args, flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), WebhookInbox)
    print("Webhook inbox listening on port 8080", flush=True)
    server.serve_forever()
