import argparse
import json
import time
import urllib.error
import urllib.request


parser = argparse.ArgumentParser(description="Wait until the candidate app responds successfully.")
parser.add_argument("--url", default="http://localhost:5000/health")
parser.add_argument("--timeout", type=int, default=60)
parser.add_argument("--expected-version", help="Require the health response to report this app version.")
args = parser.parse_args()

deadline = time.monotonic() + args.timeout
last_error = "no response yet"
while time.monotonic() < deadline:
    try:
        with urllib.request.urlopen(args.url, timeout=3) as response:
            if response.status == 200:
                payload = json.load(response)
                if not isinstance(payload, dict) or payload.get("status") != "healthy":
                    last_error = f"unexpected health response: {payload!r}"
                elif args.expected_version and payload.get("version") != args.expected_version:
                    last_error = (
                        f"expected version {args.expected_version}, "
                        f"received {payload.get('version')!r}"
                    )
                else:
                    suffix = f" (version {payload.get('version')})" if payload.get("version") else ""
                    print(f"Health check passed: {args.url}{suffix}")
                    raise SystemExit(0)
            else:
                last_error = f"HTTP {response.status}"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        last_error = str(error)
    time.sleep(2)

raise SystemExit(f"Health check failed after {args.timeout}s: {last_error}")

