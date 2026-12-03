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


app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {"/metrics": make_wsgi_app()})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

