# Project Demo and Evaluation Guide

## Project summary

This project demonstrates a containerized web app deployment controlled by Jenkins and monitored by Prometheus. Jenkins builds and deploys each candidate image, checks the app version and health, waits for Prometheus to scrape that candidate, and calculates a transparent rules-based risk score. If risk reaches the threshold, Jenkins restores and verifies the previous accepted image.

The scoring script uses explicit rules. It is not machine learning.

## Components

| Component | Purpose |
| --- | --- |
| Docker Compose | Runs the app, Jenkins, Prometheus, Alertmanager, and local webhook inbox. |
| Flask demo app | Provides `/health`, `/version`, and version-labeled Prometheus metrics. Its demo mode generates HTTP 5xx responses. |
| Jenkins | Checks out the GitHub repository, builds and deploys candidate images, calculates risk, and rolls back high-risk candidates. |
| Prometheus | Scrapes app metrics and evaluates availability, error-rate, CPU, and memory alert rules. |
| Alertmanager | Groups alerts and sends firing and resolved events to the local webhook receiver. |
| Webhook inbox | Displays received alert events as JSON at `http://localhost:8082/alerts`. |
| `risk_score.py` | Combines candidate health and Prometheus metrics into a readable JSON risk report. |
| `wait_for_prometheus.py` | Prevents scoring before Prometheus has scraped the current candidate version. |

## Deployment flow

```text
GitHub main
    -> Jenkins polls GitHub every two minutes
    -> Jenkins checks out Jenkinsfile (only one deployment runs at a time)
    -> Build risk-demo-app:build-N
    -> Deploy candidate and verify expected version/health
    -> Wait for Prometheus to scrape candidate metrics
    -> Calculate rules-based risk score
       -> LOW: record candidate as last known good
       -> HIGH: restore last known good image and verify its health
    -> Archive risk-report.json on the Jenkins build
```

## Risk rules

The threshold is **40**. The report lists each signal and its contribution.

| Signal | Score added |
| --- | ---: |
| Jenkins pipeline failed | +60 |
| Jenkins pipeline unstable | +25 |
| Candidate health check failed | +50 |
| Prometheus app target is down | +50 |
| Candidate HTTP 5xx ratio is at least 10% | +40 |
| Candidate HTTP 5xx ratio is at least 2% | +20 |
| App CPU is at least 0.80 cores | +25 |
| App process memory is at least 256 MiB | +25 |

Signals can add together. A score at or above 40 is HIGH. In this demo, Jenkins deliberately marks a high-risk build as failed after running the rollback. A red build status therefore indicates the candidate was rejected; check the rollback verification line to confirm recovery.

## Demonstrated results

- **Normal deployment:** the example healthy report scored **0 / LOW**, with the Prometheus target up and candidate health passed. Jenkins accepted the candidate image.
- **HTTP anomaly deployment:** an example candidate had a **94.4%** HTTP 5xx ratio and scored **40 / HIGH** while its health check still passed. Jenkins restored the previous accepted image and verified that it was healthy.

These outcomes show that health alone is not the only signal: the app can answer its health check while its request error rate makes the deployment unsafe to keep.

## Live demonstration steps

1. Open Jenkins at `http://localhost:8081` and select the `dockProm-risk-pipeline` job.
2. Run **Build with Parameters** with `SIMULATE_ANOMALY` unchecked. Show the successful build and its `risk-report.json` artifact.
3. Run it again with `SIMULATE_ANOMALY` checked. Show the HIGH risk score, automatic rollback, and rollback health verification in Console Output. The build is expected to finish as FAILURE because the risky candidate was rejected.
4. For the resource demonstration, first run a normal build with `SIMULATE_RESOURCE_ANOMALY` unchecked. Then run **Build with Parameters** with only `SIMULATE_RESOURCE_ANOMALY` checked. Jenkins starts a bounded 90-second CPU load and 300 MiB memory allocation; Prometheus evaluates CPU and memory alerts, and the combined resource risk score reaches HIGH so Jenkins rolls back.
5. Open `http://localhost:5000/health` and `http://localhost:5000/version` to show the restored version.
6. Open Prometheus at `http://localhost:9090` and run `up{job="app"}`. A value of `1` means Prometheus is scraping the app. Under **Alerts**, inspect `DemoAppHighCPU` and `DemoAppHighMemory` during the resource run.
7. Open `http://localhost:8082/alerts` and show the webhook inbox entries for the firing and resolved resource alerts.
8. Compare the build artifacts: a healthy report should be LOW; the HTTP anomaly report should show a high 5xx ratio; the resource anomaly report should show CPU and memory evidence and a HIGH verdict.

## Automatic GitHub builds

The Jenkinsfile polls the configured Git branch every two minutes. After creating the Pipeline job from SCM, run one normal build to load the pipeline and establish the first accepted image. Later commits to the configured branch are picked up by polling. The job disables concurrent builds because all pipeline runs deploy to the same local Compose app container. This polling setup does not require GitHub to reach local Jenkins over the internet.

## GitHub Actions pull request flow

The `Project CI` workflow in `.github/workflows/ci.yml` runs on pull requests targeting `main`, pushes to `main`, and manual workflow runs. It checks Python syntax, validates `compose.yaml`, and builds the app image. It does not deploy the app; deployment, monitoring-based risk scoring, and rollback remain in Jenkins.

For a code or documentation change, create a branch from `main`, commit the change to that branch, and open a pull request targeting `main`. Wait for **Validate project and build app image** to pass before merging. This repository's active `main` ruleset requires that check. After merge, the push to `main` also runs GitHub Actions, and Jenkins starts its own build when SCM polling detects the merge.

## How to read the risk report

`risk-report.json` records the score, threshold, verdict, candidate version, sampled metrics, and evidence lines. A `null` error ratio means Prometheus did not yet have enough samples for a rate calculation. It does not by itself mean the app is unhealthy. The pipeline waits for the current candidate's first Prometheus scrape before scoring.

## Limitations and future work

- The score is an explainable rules-based demo, not a trained AI/ML prediction or a production deployment policy.
- Alerts are forwarded locally to the webhook inbox; email and Slack integrations are not configured.
- The resource anomaly is intentionally bounded to 30–120 seconds and at most 320 MiB of additional app memory. It is for a local classroom demonstration.
- The first deployment has no previous accepted image to restore.
- The Jenkins container has access to the local Docker Engine socket. Keep this demo local and do not expose Jenkins publicly.
- The `main` branch ruleset belongs to this GitHub repository and does not automatically carry over to a fork.

## Short presentation explanation

“Jenkins builds and deploys a versioned Docker image. The app exposes health and version endpoints and publishes metrics for Prometheus. After Prometheus scrapes the candidate version, a Python script scores its health and performance using readable rules. A low-risk candidate becomes the last known good version. A high-risk candidate—demonstrated by a high HTTP 5xx rate—is automatically rolled back, and Jenkins verifies that the previous version is healthy. The JSON report is archived with each build. This project uses rules-based scoring rather than machine learning.”
