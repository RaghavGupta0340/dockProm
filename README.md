# Docker + Jenkins + Prometheus Deployment Risk Demo

This local course project builds a web app image, deploys it with Jenkins, waits for Prometheus to scrape that exact app version, calculates an explainable rules-based risk score from that version's metrics, and restores the last accepted image if the score is high or a health check fails. It does not use machine learning.

## GitHub Actions CI

The `Project CI` workflow runs for pull requests targeting `main`, pushes to `main`, and manual runs. It checks Python syntax, validates the Compose configuration, and builds the demo app image. In this GitHub repository, the `main` branch ruleset requires a pull request and a passing `Validate project and build app image` check before merge.

GitHub Actions validates changes; it does not deploy the app. After a pull request is merged, Jenkins detects the update through SCM polling and runs the deployment and risk/rollback pipeline.

## Architecture
```text
GitHub pull request -> GitHub Actions CI -> merge to main -> Jenkins SCM poll
                                                             |
                                                             v
                                    build candidate image -> deploy app -> health check
                                           |                         |
                                           +--> Prometheus <----------+
                                                  |
                                                  v
                                            Alertmanager
                                                  |
                                                  v
                                           local webhook inbox
                                                   |
                                                   v
                                           risk_score.py
                                                   |
                                  score below threshold: accept
                                  score at/above threshold: rollback
```

## Services

- **App**: Flask service with `/health`, `/version`, `/metrics`, and a demo failure switch.
- **Prometheus**: scrapes app metrics and evaluates alert rules.
- **Alertmanager**: groups Prometheus alerts and forwards firing/resolved notifications.
- **Webhook inbox**: stores the latest local notifications at `http://localhost:8082/alerts`.
- **Jenkins**: runs the checked-in `Jenkinsfile`, builds the app, deploys it, and runs the risk/rollback flow.

## Start the local stack

1. Install Docker Desktop and start it in Linux container mode.
2. From this folder, build and start the services with `docker compose -p risk-demo up -d --build`.
3. Check startup with `docker compose -p risk-demo ps`.
4. On a fresh installation, read the Jenkins first-run password with `docker compose -p risk-demo exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword`, then finish the setup wizard.
5. Open Jenkins at `http://localhost:8081`. Create a Pipeline job using **Pipeline script from SCM**, select Git, enter this repository's URL, set the branch to `*/main`, and set the script path to `Jenkinsfile`. Port 8081 allows this project to run alongside another Jenkins on port 8080.
6. Run the job once manually with both anomaly options off. This establishes the first accepted image and activates Jenkins SCM polling. A first deployment has no previous version to roll back to.
7. Prometheus is at `http://localhost:9090`, Alertmanager at `http://localhost:9093`, the webhook inbox at `http://localhost:8082/alerts`, and the app health page at `http://localhost:5000/health`.
8. Jenkins checks GitHub every two minutes and starts a build after a new commit reaches the configured branch. This works with local Jenkins without exposing it to the public internet.

When finished, stop the project with `docker compose -p risk-demo stop`. This stops the services while retaining the Jenkins and Prometheus volumes. Run `docker compose -p risk-demo up -d` to resume later.

The Jenkins container is configured to use the local Docker Engine socket so it can build and replace containers. This gives Jenkins control of the local Docker Engine. Only run this educational setup on a machine where you trust the Jenkins instance and its credentials; do not expose Jenkins to the public internet.

## Demo the scoring and rollback

1. Run the Jenkins job once and confirm the app reports its `build-N` version at `http://localhost:5000/version`.
2. Run the Jenkins job again with `SIMULATE_ANOMALY` selected. Jenkins will inject HTTP errors after the health check, wait for Prometheus to scrape the candidate version, calculate a high risk score using that version's metrics, restore the last accepted image, and verify that the restored version is healthy.
3. Check the Jenkins console output and Prometheus targets/alerts for evidence. Alertmanager forwards firing and resolved alert events to the local webhook inbox; open `http://localhost:8082/alerts` to inspect the JSON notifications. Each run also archives `risk-report.json` on its build page; download it to compare a healthy build with the anomaly run.

The risk script uses Jenkins pipeline and candidate health results along with Prometheus signals: a down target, elevated HTTP 5xx ratio, high CPU, and high process memory. The exact thresholds and evidence are printed as JSON. If Prometheus has not collected enough data, the report flags that limitation; run a normal healthy deployment first and wait for metric samples before demonstrating metric-based scoring.

## Main files

- `compose.yaml`: local app, Jenkins, Prometheus, Alertmanager, and webhook inbox services.
- `Jenkinsfile`: GitHub SCM polling, single-build-at-a-time protection, deployment, health checks, risk decision, and rollback verification.
- `scripts/risk_score.py`: transparent threshold-based risk score using candidate-version error metrics.
- `scripts/wait_for_prometheus.py`: waits for Prometheus to scrape the newly deployed version before scoring it.
- `risk-report.json`: archived Jenkins build artifact containing the score, measured metrics, and evidence for that run.
- `PROJECT_DEMO_GUIDE.md`: architecture, scoring rules, demonstrated results, and presentation walkthrough.
- `monitoring/`: scrape configuration, alert rules, and Alertmanager routing configuration.
- `webhook-inbox/`: small local receiver that records Alertmanager notifications for the demo.
- `app/`: instrumented demo web application and container image definition.

## Current limits

- The score uses a small set of thresholds to teach the workflow; it is not a trained model or production deployment policy.
- The app and monitoring stack are intended for a local demonstration.
- The first deployment cannot roll back because there is no previous accepted image.
- Alerts are delivered to the local webhook inbox; email and Slack delivery are not configured.
- Alert notifications do not trigger Jenkins directly; Jenkins rollback remains controlled by health checks and the risk score.
- Jenkins checks GitHub on a two-minute polling schedule rather than receiving an inbound GitHub webhook.
- GitHub branch protection is configured in this public repository; a separate clone or fork needs its own ruleset if the same merge requirement is desired.

## AI use disclosure

OpenAI Codex assisted with the initial project scaffolding and explanations. The student should review the implementation, make their own changes, and be ready to explain the tools, configuration, risk rules, and rollback flow during evaluation.
