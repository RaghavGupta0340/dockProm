"""Wait until Prometheus has scraped a request from the candidate version."""

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request


def query_prometheus(base_url, expression):
    query = urllib.parse.urlencode({"query": expression})
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/v1/query?{query}",
        headers={"Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        payload = json.load(response)
    if payload.get("status") != "success":
        raise RuntimeError(payload.get("error", "Prometheus query failed"))
    return payload.get("data", {}).get("result", [])


parser = argparse.ArgumentParser(
    description="Wait for Prometheus to scrape metrics from the candidate app version."
)
parser.add_argument("--prometheus-url", default="http://localhost:9090")
parser.add_argument("--expected-version", required=True)
parser.add_argument("--timeout", type=int, default=45)
args = parser.parse_args()

expression = f'app_http_requests_total{{job="app",version="{args.expected_version}"}}'
deadline = time.monotonic() + args.timeout
last_error = "no candidate-version metric has been scraped yet"

while time.monotonic() < deadline:
    try:
        if query_prometheus(args.prometheus_url, expression):
            print(f"Prometheus scraped candidate version {args.expected_version}.")
            raise SystemExit(0)
    except (OSError, ValueError, RuntimeError, urllib.error.URLError) as error:
        last_error = str(error)
    time.sleep(2)

raise SystemExit(
    f"Prometheus did not scrape {args.expected_version} within {args.timeout}s: {last_error}"
)

