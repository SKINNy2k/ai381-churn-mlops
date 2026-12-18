# Lab 5 video script (target: about 7 minutes)

This follows the requirements available in the project request. The official
professor PDF was not present in the workspace or supplied starter, so compare
this outline with the official video instructions before recording. Replace
bracketed prompts with real evidence; never claim a test or deployment worked
unless its actual output is visible.

## 0:00–0:35 — Introduction

“This is my AI381 MLOps Lab 5 project, based on the professor-provided starter.
It packages a churn-prediction API and adds secure Kubernetes deployment,
GitOps, monitoring, load testing, and drift analysis. I will show the project
files and the results I actually verified.”

Show the repository title and folder tree. Do not show tokens or password files.

## 0:35–1:15 — Application and datasets

“The FastAPI service exposes health, prediction, and Prometheus metrics
endpoints. The model uses the starter's churn features. The drift workflow
compares the professor's v1 and v2 datasets; v2 renamed monthly_charges to
monthly_fee, which the shared schema maps.”

Show src/app/main.py, src/schema.py, both dataset names, and
scripts/drift_report.py. Show actual local test output only if the tests ran.

## 1:15–2:10 — Kubernetes security

“The namespace enforces restricted Pod Security. The Deployment has two
replicas, zero unavailable pods and one surge during rolling updates. It runs
as non-root, requests and limits CPU and memory, uses startup/readiness/
liveness probes, a read-only root filesystem, no privilege escalation, dropped
capabilities, and an emptyDir mounted at /tmp.”

Show deploy/namespace.yaml, deployment.yaml, service.yaml, and hpa.yaml.
State whether any rendered manifest was only rendered locally or applied live.

## 2:10–3:05 — Gateway, autoscaling, and Argo CD

“Gateway API routes HTTP traffic to the Service. The HPA targets 60% CPU and
scales from two to six replicas. Argo CD watches the deploy folder and
automatically syncs, prunes, and self-heals. It ignores the Deployment replica
field so HPA scaling is not reset.”

Show gateway.yaml, deploy/argocd/application.yaml, and hpa.yaml. For a live
cluster, show actual Gateway conditions and HPA output.

## 3:05–4:00 — Protected-main image update

“After CI succeeds on main and publishes the SHA-tagged GHCR image, the
image-update workflow uses the repository's GITOPS_TOKEN secret to open an
image-update pull request. A repository maintainer reviews and merges it after
main's required checks pass. The token is configured in GitHub and is never
stored in this project.”

Show the workflow and, if available, an actual redacted PR. Never reveal the
secret or token value. If no GitHub run occurred, describe the configuration
without claiming it ran.

## 4:00–4:50 — Monitoring and SLOs

“Prometheus scrapes the API through a ServiceMonitor. The rules track 99%
successful predictions and p95 latency below 300 milliseconds, with an
additional high-5xx alert. Grafana has request-rate, p95, error-rate, and
probability-distribution panels.”

Show the ServiceMonitor, PrometheusRule, and dashboard. Show live data only
after real requests have been sent.

## 4:50–5:35 — Load test and autoscaling evidence

“The k6 profile ramps to 20 virtual users, then 60, then back to zero. I use
the HPA watch to record actual desired and current replica counts.”

Show loadtest/k6.js. If run, show the actual k6 summary and HPA terminal.
Describe failed thresholds honestly.

## 5:35–6:15 — Drift analysis and cost

“Evidently compares churn_v1.csv to churn_v2.csv and writes
reports/drift_report.html. The cost document compares a two-node AKS setup
with Container Apps scale-to-zero. The cost figures are estimates; a
region-specific quote is still needed.”

Open the generated report if it exists. If not generated, state which
dependency or environment blocked it and show the script and exact command.

## 6:15–6:55 — Failure and recovery

“In the dedicated lab environment, I demonstrate a bad image tag, inspect the
failed rollout, then revert the Git change through a protected pull request.
Argo CD restores the known-good manifest.”

Show only actual failure and recovery evidence using docs/ROLLBACK_DEMO.md.
Never run this demonstration on a shared or production cluster.

## 6:55–7:10 — Close

“This completes my Lab 5 walkthrough. Remaining unverified items are
[state the actual items]. No credentials are included in the repository.”
