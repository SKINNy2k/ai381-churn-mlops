# AI381 Lab 5 — churn API MLOps deployment

Professor's Lab 5 starter project, extended with offline Kubernetes, GitOps,
monitoring, load-test, drift-analysis, and cost artifacts. The existing FastAPI
service, training pipeline, promotion gate, and CI workflows are retained.

## Architecture

The FastAPI API loads the tested churn model and serves /health, /predict,
and Prometheus /metrics. A two-replica Kubernetes Deployment runs the API
with restricted Pod Security, non-root execution, probes, resource bounds, and
a read-only root filesystem. A Service exposes it inside the cluster; Gateway
API provides HTTP ingress; an HPA targets 60% CPU utilization. Prometheus
scrapes /metrics through a ServiceMonitor and evaluates availability, latency,
and error alerts. Grafana displays traffic, latency, errors, and probability
distribution. Argo CD watches deploy/ and applies Git changes.

## Folder structure

- src/, tests/, data/: existing churn API, model pipeline, tests, and the
  professor-provided churn_v1.csv / churn_v2.csv data.
- deploy/: namespace, secure Deployment, Service, HPA, Gateway API,
  ServiceMonitor, PrometheusRule, and Kustomize entry point.
- deploy/argocd/application.yaml: Argo CD Application.
- monitoring/: kube-prometheus-stack values and Grafana dashboard JSON and
  ConfigMap.
- loadtest/k6.js: 20 → 60 → 0 virtual-user load profile.
- scripts/drift_report.py: Evidently report generator.
- .github/workflows/gitops-image-update.yml: updates the manifest after a
  successful CI image publish.
- COST.md: estimated AKS and Container Apps comparison.

## Local testing and build

Run in a Python 3.12 environment from the repository root:

    python -m venv .venv
    # Windows PowerShell:
    .venv\Scripts\Activate.ps1
    # macOS/Linux: source .venv/bin/activate
    python -m pip install -r requirements-dev.txt -r requirements-mlops.txt
    python -m src.train.train
    pytest -q
    ruff check .
    uvicorn src.app.main:app --host 127.0.0.1 --port 8000

In a separate terminal, check health, submit the sample request, and inspect
metrics:

    curl http://127.0.0.1:8000/health
    curl -X POST http://127.0.0.1:8000/predict -H "Content-Type: application/json" --data-binary @sample_request.json
    curl http://127.0.0.1:8000/metrics

Build the container when Docker is available:

    docker build --build-arg GIT_SHA=local -t churn-api:local .

## Kubernetes deployment

Image placeholder ghcr.io/OWNER/REPOSITORY:TAG must be replaced with a
published image. The GitOps workflow replaces it with
ghcr.io/<owner>/<repository>:<short-sha> after CI publishes the image.

Install a Gateway API implementation matching
gateway.envoyproxy.io/gatewayclass-controller (for example, Envoy Gateway),
the Gateway API CRDs, metrics-server, and the Prometheus Operator / Grafana
stack. The GatewayClass is an API resource only; this repository does not
install its controller. Create the monitoring namespace and the
grafana-admin-credentials Secret with admin-user and admin-password keys, then
install the stack and dashboard:

    kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
    kubectl create secret generic grafana-admin-credentials --namespace monitoring --from-file=admin-user=secrets/admin-user.txt --from-file=admin-password=secrets/admin-password.txt
    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
    helm repo update
    helm upgrade --install monitoring prometheus-community/kube-prometheus-stack --version 96.7.0 --namespace monitoring --create-namespace -f monitoring/values.yaml
    kubectl apply -f monitoring/dashboard-configmap.yaml

Supply Secret values through your approved secret manager or protected local
files. Do not put password literals in this repository. The dashboard ConfigMap
is labeled for the kube-prometheus-stack Grafana sidecar.

Validate and deploy:

    kubectl kustomize deploy
    kubectl apply -k deploy
    kubectl -n ai381 rollout status deployment/churn-api
    kubectl -n ai381 get pods,svc,hpa,gateway,httproute

For private GHCR packages, create an imagePullSecret in namespace ai381
and add imagePullSecrets to the pod template. Making the package public avoids
that credential setup for this lab. Never commit registry credentials.

## GitOps workflow

1. Confirm deploy/argocd/application.yaml points at
   https://github.com/SKINNy2k/ai381-churn-mlops.git before applying it.
2. Install Argo CD in the cluster and apply the Application:
   kubectl apply -f deploy/argocd/application.yaml.
3. For a private repository, configure repository access in Argo CD using its
   supported repository credential mechanism; do not put a token in this repo.
   A public repo needs no repository credential.
4. Enable GitHub Actions in the repository. The existing ci workflow tests
   and publishes ghcr.io/<owner>/<repo>:<7-char-sha> with GITHUB_TOKEN.
   Make the GHCR package public or configure a cluster pull secret.
5. After a successful ci push build publishes its seven-character commit-SHA
   image, gitops-image-update.yml proposes that exact tag in a GitOps pull
   request. It does not merge or push to main. Require pull requests and the
   ci test check on main, review the image-update PR, then merge it manually
   through the repository's normal protected-main process.
6. Confirm the existing repository Actions secret named GITOPS_TOKEN is
   configured with the required fine-grained permissions: Contents read/write
   and Pull requests read/write. Do not create another token, reveal its value,
   or add it to files or command history. The workflow uses this secret for
   checkout, branch push, and the GitHub CLI.
7. The workflow accepts only a successful CI push to main and derives the
   image tag from that run's commit SHA. Argo CD automatically syncs, prunes
   removed resources, and self-heals live drift after the reviewed PR merges.
   The Application ignores the Deployment replica field so HPA scaling is
   preserved. Review the PR and rollout health in Argo CD.

GITOPS_TOKEN is an operator-provided GitHub credential; this project does not
create or contain one. Argo CD repository credentials and any GHCR pull
credentials remain operator configuration and must never be fabricated or
committed.

## Monitoring and SLOs

ServiceMonitor scrapes /metrics every 15 seconds. PrometheusRule alerts
when successful /predict requests fall below 99%, p95 /predict latency
exceeds 300 ms, or 5xx rate exceeds 5%. Dashboard source is
monitoring/dashboards/churn-api.json, also embedded in
monitoring/dashboard-configmap.yaml. The four panels show requests/second,
p95 latency, 5xx error rate, and prediction probability histogram buckets.
Prometheus Operator selectors and metric relabeling must preserve the
namespace target label for the supplied queries.

## Load testing and HPA

With the service reachable at the target URL and k6 installed:

    # local app
    k6 run loadtest/k6.js
    # deployed Gateway (bash)
    BASE_URL=http://<gateway-address> k6 run loadtest/k6.js

On Windows PowerShell:

    $env:BASE_URL = "http://<gateway-address>"
    k6 run loadtest/k6.js

The stages ramp to 20 VUs, then 60 VUs, then ramp down to zero. In another
terminal, observe kubectl -n ai381 get hpa -w and kubectl -n ai381 get pods -w.
The HPA needs metrics-server; scaling depends on node capacity and measured
CPU and may not reach six replicas on a brief run. Confirm TARGETS reports
CPU rather than <unknown>.

## Drift detection

The report compares features from the supplied churn_v1.csv reference dataset
to churn_v2.csv; identifiers and churn target are excluded. The schema maps
the professor's monthly_fee rename back to monthly_charges.

    python -m pip install -r requirements-mlops.txt
    python scripts/drift_report.py

Output: reports/drift_report.html. This generated report is included in the
submission. No model retraining or deployment is triggered by the drift report.

## Remaining manual steps

- Push the reviewed project branch to the configured GitHub repository.
- Choose and install a Gateway API controller, metrics-server, Argo CD, and
  Prometheus/Grafana in a cluster.
- Configure Argo CD repository access if private and GHCR image pulls if the
  package is private.
- Verify the existing GITOPS_TOKEN secret and protected-main pull request
  checks. Ask before changing repository protection settings. Merge image-
  update PRs manually after review.
- Set secure Grafana credentials and choose monitoring retention/resources.
- Deploy only after reviewing the rendered manifests and cloud costs.
- Regenerate and open the HTML drift report when changing either dataset or
  the analysis script.

## Operations and submission documents

- docs/DEPLOYMENT_RUNBOOK.md: prerequisites, GitHub setup, monitoring install,
  apply, and image release steps.
- docs/LIVE_VERIFICATION.md: actual cluster, API, SLO, HPA, dashboard, and
  GitOps evidence checklist.
- docs/ROLLBACK_DEMO.md: controlled bad image rollout and protected Git revert.
- docs/TROUBLESHOOTING.md: common pod, HPA, Gateway, Argo, monitoring, and drift
  failures.
- docs/VIDEO_SCRIPT.md: approximately seven-minute walkthrough; compare it to
  the official video rubric before recording.
- docs/FINAL_SUBMISSION_CHECKLIST.md: repository, validation, live evidence,
  cost, and submission checklist.
- docs/VALIDATION_STATUS.md: actual offline checks, environment blockers, and
  exact commands to rerun.

No live cluster deployment is claimed by these offline artifacts.
