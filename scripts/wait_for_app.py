import argparse
import time
import urllib.error
import urllib.request


parser = argparse.ArgumentParser(description="Wait until the candidate app responds successfully.")
parser.add_argument("--url", default="http://localhost:5000/health")
parser.add_argument("--timeout", type=int, default=60)
args = parser.parse_args()

deadline = time.monotonic() + args.timeout
last_error = "no response yet"
while time.monotonic() < deadline:
    try:
        with urllib.request.urlopen(args.url, timeout=3) as response:
            if response.status == 200:
                print(f"Health check passed: {args.url}")
                raise SystemExit(0)
            last_error = f"HTTP {response.status}"
    except (urllib.error.URLError, TimeoutError) as error:
        last_error = str(error)
    time.sleep(2)

raise SystemExit(f"Health check failed after {args.timeout}s: {last_error}")
