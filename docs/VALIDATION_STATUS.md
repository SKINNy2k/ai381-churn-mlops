# Offline validation status

Audit date: 2026-12-17. This records only commands actually run in this
workspace. No Docker Desktop, Minikube, Kubernetes cluster, or other cluster
was started.

## Follow-up repository review (2026-12-18)

- The Grafana dashboard JSON parsed successfully with Node.js and contains the
  four required panel titles.
- WSL Python's standard library parsed all 14 project Python files. The
  already-installed PyYAML parser accepted all 16 tracked YAML/YML files.
- WSL `kubectl kustomize deploy` rendered 9 resources, and a server-side dry
  run accepted the Argo CD Application.
- The GitOps workflow was changed to run only after a successful CI push to
  main, derive the image tag from that CI run's commit SHA, and create/update
  a PR without auto-merging. Documentation now describes manual review/merge.
- `.env`, `.env.*`, and `secrets/` are excluded from Git and Docker build
  contexts.
- Unescalated host calls cannot run the existing Python aliases, actionlint,
  Docker, or WSL. A scoped elevated shell was used only for the Minikube and
  Docker read/install operations recorded below. Windows `kubectl kustomize
  deploy` stopped with an evalsymlink access-denied error. The remote PR
  workflow supplied fresh pytest, Ruff, and Docker build evidence.

## Live Minikube and pull-request results (2026-12-18)

- PR [#3](https://github.com/SKINNy2k/ai381-churn-mlops/pull/3) is open against
  `main` and has not been merged. Latest CI run 10 succeeded: Ruff passed,
  training quality gate passed, pytest reported `11 passed in 1.49s`, the Docker image
  built, the container smoke test passed, and Trivy passed. GHCR publication
  was skipped for the pull request. The train-gate workflow's train/promotion
  job passed; its main-only build and Azure deploy jobs were skipped.
- Read-only checks confirmed Minikube is running under WSL2, Kubernetes 1.37.0,
  containerd 2.3.4, one node with 4 CPUs and about 7.76 GiB allocatable RAM.
  The two protected Lab 1 Docker containers were present before and after
  installation and were not modified.
- Argo CD 3.6.7 was installed in `argocd`; all seven Argo pods reached Ready.
- Envoy Gateway Helm release `eg` 1.10.1 is deployed in
  `envoy-gateway-system`; the Gateway API CRDs are installed.
- kube-prometheus-stack 96.7.0 is deployed in `monitoring`. Prometheus,
  Alertmanager, the Operator, kube-state-metrics, and node-exporter are Ready.
  The dashboard ConfigMap is applied. Grafana was disabled at install because
  `grafana-admin-credentials` is absent; its admin credential must be supplied
  through the documented secret files/approved secret manager.
- The three Prometheus SLO/alert expressions were submitted to the live
  Prometheus query API and parsed successfully. They return no application
  series yet because the churn API is not deployed and has received no traffic.
- At the last resource check, Minikube used about 2.7 GiB of its 6 GiB Docker
  memory limit. No Argo Application, app namespace, app Deployment, Gateway,
  HPA, image publication, or live SLO/load test has been applied/run yet.
  Applying the app from `main` requires merging PR #3, and the image update
  then requires a separate reviewed image PR. Neither PR is auto-merged.

## Environment and install attempt

The bundled Python is 3.12 and its virtual environment at .venv contains only
pip. It does not have pytest, Ruff, PyYAML, pandas, NumPy, scikit-learn,
FastAPI, Evidently, or the project's other runtime packages.

A pip dependency install was attempted. Dependency resolution consumed
substantial CPU time and did not install packages; it was stopped to respect
the machine's resource limit. No further dependency resolution was attempted.
The venv can be reused when there is time and a normal package-install window.

## Checks that passed

- Python syntax compilation:
  python -m compileall -q src scripts tests
- Standalone Grafana dashboard JSON parsing; exactly four required panels were
  found.
- Embedded JSON extracted from monitoring/dashboard-configmap.yaml parsed and
  contained the same four panels.
- README-linked artifact paths checked and found.
- Python standard-library CSV header inspection confirmed v1 uses
  monthly_charges and v2 uses monthly_fee.
- Static checks confirmed k6 stage targets 20, 60, and 0.
- Static GitOps checks confirmed GITOPS_TOKEN, workflow_run gating,
  workflow_dispatch, and PR auto-merge configuration.
- The GitOps image substitution logic was exercised in memory for the first
  placeholder replacement and a subsequent SHA-tag update.
- Static checks confirmed Argo CD ignores Deployment replicas, the Dockerfile
  includes its non-root runtime and health check directives, and the expected
  artifacts are present.
- The API middleware was corrected to record unhandled 500s and their latency;
  a regression test was added but could not be executed without dependencies.
- .gitignore now allows reports/drift_report.html to be included in the
  submission while ignoring other report output.

These checks do not substitute for pytest, Ruff, YAML parsing, actionlint,
PromQL parsing, or a live cluster.

## Checks not completed

- pytest: unavailable because pytest and application/test dependencies are not
  installed.
- Ruff: unavailable because Ruff is not installed.
- YAML parsing: no YAML parser/linter is installed.
- Kustomize: kubectl exists, but kubectl kustomize deploy failed before reading
  manifests with a Windows evalsymlink access-denied error. A copied deploy
  folder failed the same way. No cluster was contacted.
- GitHub Actions syntax: actionlint and a YAML/workflow parser are absent.
- PromQL: a static check found three rules, required thresholds, and balanced
  delimiters. promtool is absent, so PromQL grammar was not parsed.
- YAML scope: the repository contains 15 .yaml/.yml files. None received a
  formal YAML parser check in this environment.
- Evidently report: Evidently and its dependencies are absent, so
  reports/drift_report.html was not generated.
- Dockerfile: reviewed statically; hadolint is unavailable.
- Live behavior: rollout, Gateway, HPA, metrics, Argo reconciliation, alerts,
  and load tests require the lab cluster.

## Commands for a later validation session

Run these from the project root in PowerShell after package installation is
available:

    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-mlops.txt
    .\.venv\Scripts\python.exe -m pytest -q
    .\.venv\Scripts\ruff.exe check .
    .\.venv\Scripts\python.exe -m compileall -q src scripts tests
    .\.venv\Scripts\python.exe scripts\drift_report.py
    node -e "JSON.parse(require('fs').readFileSync('monitoring/dashboards/churn-api.json','utf8'))"
    kubectl kustomize deploy
    actionlint .github/workflows/ci.yml .github/workflows/gitops-image-update.yml .github/workflows/train-gate.yml

For all YAML files, install yamllint and run:

    yamllint -d relaxed deploy monitoring .github/workflows docker-compose.yml

For PrometheusRule expressions, with mikefarah yq and Prometheus promtool:

    yq -o=yaml '.spec' deploy/prometheusrule.yaml > work/prometheus-rules.yaml
    promtool check rules work/prometheus-rules.yaml

For a static Dockerfile check, install hadolint and run:

    hadolint Dockerfile

The package command is the project's declared setup command; its dependency
resolver was not able to complete in the available session. Do not report any
blocked command as passed.
