"""Start a bounded CPU and memory anomaly and allow Prometheus to observe it."""

import argparse
import json
import time
import urllib.request


parser = argparse.ArgumentParser(description="Start the demo app's bounded resource anomaly.")
parser.add_argument("--url", default="http://localhost:5000")
parser.add_argument("--seconds", type=int, default=90)
parser.add_argument("--memory-mib", type=int, default=300)
args = parser.parse_args()

url = f"{args.url.rstrip('/')}/demo/resource-anomaly?seconds={args.seconds}&memory_mib={args.memory_mib}"
request = urllib.request.Request(url, method="POST")
with urllib.request.urlopen(request, timeout=5) as response:
    print("Started bounded resource anomaly:", json.loads(response.read().decode("utf-8")))

print("Waiting 65 seconds for CPU samples and Prometheus alert evaluation.")
time.sleep(65)
