"""Turn on the demo failure mode and generate 5xx samples for Prometheus."""

import argparse
import time
import urllib.error
import urllib.request


parser = argparse.ArgumentParser(description="Generate a controlled error-rate anomaly for the demo.")
parser.add_argument("--url", default="http://localhost:5000")
args = parser.parse_args()
base = args.url.rstrip("/")

request = urllib.request.Request(f"{base}/demo/failure?enabled=true", method="POST")
with urllib.request.urlopen(request, timeout=5) as response:
    print("Enabled demo failure mode:", response.read().decode("utf-8"))

failed = 0
for _ in range(20):
    try:
        urllib.request.urlopen(f"{base}/", timeout=3)
    except urllib.error.HTTPError as error:
        if error.code >= 500:
            failed += 1
        else:
            raise
    time.sleep(1)

print(f"Generated {failed} HTTP 5xx samples; waiting for Prometheus to scrape them.")
time.sleep(6)
