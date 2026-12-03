"""Explainable deployment risk score based on the running app's Prometheus metrics."""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request


def query_prometheus(base_url, expression):
    url = f"{base_url.rstrip('/')}/api/v1/query?{urllib.parse.urlencode({'query': expression})}"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        payload = json.load(response)
    if payload.get("status") != "success":
        raise RuntimeError(payload.get("error", "Prometheus query failed"))
    return payload.get("data", {}).get("result", [])


def scalar(results):
    if not results:
        return None
    return float(results[0]["value"][1])


def main():
    parser = argparse.ArgumentParser(description="Score deployment risk using simple, documented rules.")
    parser.add_argument("--prometheus-url", default="http://localhost:9090")
    parser.add_argument("--candidate-version", help="Score HTTP errors for this app version only.")
    parser.add_argument("--pipeline-status", choices=("success", "unstable", "failure"), default="success")
    parser.add_argument("--candidate-health", choices=("passed", "failed"), default="passed")
    parser.add_argument("--threshold", type=int, default=40)
    parser.add_argument("--fail-on-high", action="store_true", help="Exit with code 2 if score meets threshold.")
    parser.add_argument("--output", help="Optional path to save the JSON score report.")
    args = parser.parse_args()

    score = 0
    evidence = []
    metrics = {}

    if args.pipeline_status == "failure":
        score += 60
        evidence.append("Jenkins pipeline failed: +60")
    elif args.pipeline_status == "unstable":
        score += 25
        evidence.append("Jenkins pipeline is unstable: +25")
    else:
        evidence.append("Jenkins build stage passed: +0")

    if args.candidate_health == "failed":
        score += 50
        evidence.append("Candidate health check failed: +50")
    else:
        evidence.append("Candidate health check passed: +0")
    version_matcher = f',version="{args.candidate_version}"' if args.candidate_version else ""
    queries = {
        "app_up": 'min(up{job="app"})',
        "error_ratio": f'sum(rate(app_http_requests_total{{job="app",status=~"5.."{version_matcher}}}[2m])) / clamp_min(sum(rate(app_http_requests_total{{job="app"{version_matcher}}}[2m])), 0.001)',
        "cpu_cores": 'rate(process_cpu_seconds_total{job="app"}[2m])',
        "memory_bytes": 'process_resident_memory_bytes{job="app"}',
    }

    for name, expression in queries.items():
        try:
            metrics[name] = scalar(query_prometheus(args.prometheus_url, expression))
        except (OSError, ValueError, KeyError, RuntimeError, urllib.error.URLError) as error:
            metrics[name] = None
            evidence.append(f"Could not read {name} from Prometheus: {error}")

    if metrics["app_up"] is None:
        evidence.append("No app scrape data yet; risk score has low confidence until Prometheus collects samples.")
    elif metrics["app_up"] < 1:
        score += 50
        evidence.append("App target is down: +50")

    error_ratio = metrics["error_ratio"]
    if error_ratio is not None:
        if error_ratio >= 0.10:
            score += 40
            evidence.append(f"HTTP 5xx ratio is {error_ratio:.1%} (at least 10%): +40")
        elif error_ratio >= 0.02:
            score += 20
            evidence.append(f"HTTP 5xx ratio is {error_ratio:.1%} (at least 2%): +20")

    cpu_cores = metrics["cpu_cores"]
    if cpu_cores is not None and cpu_cores >= 0.80:
        score += 15
        evidence.append(f"App CPU is {cpu_cores:.2f} cores (at least 0.80): +15")

    memory = metrics["memory_bytes"]
    if memory is not None and memory >= 268435456:
        score += 15
        evidence.append(f"App memory is {memory / 1048576:.0f} MiB (at least 256 MiB): +15")

    if not any(value is not None for value in metrics.values()):
        evidence.append("No usable monitoring values were found; confirm Prometheus is scraping the app before relying on this score.")

    verdict = "HIGH" if score >= args.threshold else "LOW"
    report = {
        "risk_score": score,
        "threshold": args.threshold,
        "verdict": verdict,
        "pipeline_status": args.pipeline_status,
        "candidate_health": args.candidate_health,
        "candidate_version": args.candidate_version,
        "metrics": metrics,
        "evidence": evidence or ["No configured risk conditions were met."],
        "scoring_note": "This is a transparent rules-based score, not a trained machine-learning prediction.",
    }
    rendered = json.dumps(report, indent=2)
    print(rendered)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as output:
            output.write(rendered + "\n")
    if args.fail_on_high and verdict == "HIGH":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

