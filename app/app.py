import os
import threading
import time

from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, make_wsgi_app
from werkzeug.middleware.dispatcher import DispatcherMiddleware


app = Flask(__name__)
version = os.getenv("APP_VERSION", "local")
failure_mode = False
failure_lock = threading.Lock()
resource_lock = threading.Lock()
resource_buffers = []

http_requests = Counter(
    "app_http_requests_total",
    "HTTP requests handled by the demo app",
    ("method", "route", "status", "version"),
)
request_latency = Histogram(
    "app_http_request_duration_seconds",
    "Time spent handling HTTP requests",
    ("route", "version"),
)


@app.before_request
def start_timer():
    request.start_time = time.perf_counter()


@app.after_request
def record_request(response):
    elapsed = time.perf_counter() - getattr(request, "start_time", time.perf_counter())
    route = request.url_rule.rule if request.url_rule else "unmatched"
    http_requests.labels(request.method, route, str(response.status_code), version).inc()
    request_latency.labels(route, version).observe(elapsed)
    return response


@app.get("/")
def index():
    with failure_lock:
        failing = failure_mode
    if failing:
        return jsonify(error="demo failure mode is enabled", version=version), 503
    return jsonify(message="risk demo app is healthy", version=version)


@app.get("/health")
def health():
    with failure_lock:
        failing = failure_mode
    if failing:
        return jsonify(status="unhealthy", version=version), 503
    return jsonify(status="healthy", version=version)


@app.post("/demo/failure")
def set_failure_mode():
    global failure_mode
    enabled = request.args.get("enabled", "true").lower() in {"1", "true", "yes"}
    with failure_lock:
        failure_mode = enabled
    return jsonify(failure_mode=failure_mode, version=version)


@app.get("/version")
def get_version():
    return jsonify(version=version)


def run_resource_load(duration_seconds, memory_mib):
    """Keep a bounded memory allocation and CPU loop alive for the demo window."""
    buffer = bytearray(memory_mib * 1024 * 1024)
    for offset in range(0, len(buffer), 4096):
        buffer[offset] = 1
    with resource_lock:
        resource_buffers.append(buffer)
    deadline = time.monotonic() + duration_seconds
    try:
        while time.monotonic() < deadline:
            sum(range(10000))
    finally:
        with resource_lock:
            resource_buffers.remove(buffer)


@app.post("/demo/resource-anomaly")
def resource_anomaly():
    duration_seconds = request.args.get("seconds", default=90, type=int)
    memory_mib = request.args.get("memory_mib", default=300, type=int)
    if not 30 <= duration_seconds <= 120:
        return jsonify(error="seconds must be between 30 and 120"), 400
    if not 0 <= memory_mib <= 320:
        return jsonify(error="memory_mib must be between 0 and 320"), 400

    worker = threading.Thread(
        target=run_resource_load,
        args=(duration_seconds, memory_mib),
        daemon=True,
    )
    worker.start()
    return jsonify(
        message="bounded resource anomaly started",
        duration_seconds=duration_seconds,
        memory_mib=memory_mib,
        version=version,
    ), 202


app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {"/metrics": make_wsgi_app()})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
