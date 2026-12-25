# AI381 Lab 5 validation status

Last updated: 2026-12-18 UTC, during the current live validation session. The
results below are from the existing WSL2 Ubuntu-24.04 Minikube cluster; no
cluster reset, Docker cleanup, Lab 1 container, or Lab 1 volume operation was
performed.

## Repository state

- Work was performed from branch `docs/live-validation-status`, initially at
  commit `b90ecb0` tracking `origin/docs/live-validation-status` with a clean
  worktree.
- Main remains at `fda7cfb8ae8af635cc4b4f6d679f50a020687ec2`; no PR was merged
  and no GitHub branch protection or credential settings were changed.
- The Argo CD Application tracks `main` at that revision. Its sync status is
  `Synced`; its health is `Progressing` because the Gateway has no assigned
  address, not because the API Deployment is unavailable.

## GHCR package and image inspection

- Before changing visibility, the Dockerfile, `.dockerignore`, tracked
  `src/`, `data/`, and `artifacts/` inputs were inspected. `.dockerignore`
  excludes `.env` files, `secrets/`, both professor churn CSV files, and
  unrelated project material. The tracked artifacts directory contained only
  an empty `.gitkeep`; the runtime image contains the trained model and
  application source, not the professor datasets. A high-confidence credential
  pattern scan of the image inputs found no matches.
- As authorized by the user after that inspection, the GHCR package
  `ghcr.io/skinny2k/ai381-churn-mlops` was changed from private to public. The
  GitHub package settings page confirmed the new public visibility; an
  anonymous GHCR token request returned HTTP 200. No image pull Secret was
  needed, and no credential was exposed.
- Both API replicas pulled
  `ghcr.io/skinny2k/ai381-churn-mlops:6149368` and became Ready.

## Application and Gateway

- `kubectl rollout status deployment/churn-api -n ai381` reported a successful
  rollout. At the latest captured state, the Deployment had 3/3 Ready replicas
  during HPA scale-down, all on image tag `6149368`; the HPA later observed
  state is described below. Service endpoints were populated.
- Through a temporary local port-forward to the Envoy proxy, `GET /health`
  returned HTTP 200 with model version `6149368`; a valid `POST /predict`
  returned HTTP 200 and a churn probability. `/metrics` returned the expected
  Prometheus metric families.
- `GatewayClass/ai381-gateway` is Accepted. `HTTPRoute/churn-api` had previously
  been observed Accepted with resolved references. The Gateway itself remains
  `Programmed=False` (`AddressNotAssigned`), and the Envoy LoadBalancer Service
  has `EXTERNAL-IP <pending>`. Thus Gateway routing was verified through a
  local port-forward; externally reachable Gateway access is not verified.

## Prometheus and Grafana

- Prometheus, Alertmanager, and Grafana pods were Running/Ready in the current
  cluster session. The dashboard had previously loaded successfully through
  the authenticated Grafana API with all four required panels: requests per
  second, p95 latency, error rate, and prediction probability distribution.
- A live Prometheus target/API query found three current `churn-api` targets,
  each with `up=1`. Prometheus returned successful `/predict` request counters
  and a nonzero 5-minute request rate after the load run. At the captured
  query, the currently retained counter total was 45,890 and the 5-minute rate
  was about 102.4 requests/second; terminated pod series are not included in
  that current total.
- The HPA CPU metrics API was available after Minikube resumed. Earlier
  Prometheus dashboard and rule expression queries were validated in a prior
  session; no alert firing/recovery exercise was performed here.

## k6 load test and HPA

- Ran `loadtest/k6.js` to completion against the Envoy proxy using the required
  stages (20 VUs, 60 VUs, then ramp to zero). k6 was installed user-locally in
  WSL from the official v2.4.0 release after its published SHA-256 checksum
  verified successfully.
- Actual k6 summary: 59,975 HTTP requests; 59,975 iterations; 119,950 checks,
  all passed; HTTP failure rate 0.00%; request p95 187.1 ms; average request
  duration 86.93 ms; maximum 3.35 s. Both k6 thresholds passed: failure rate
  below 1% and prediction p95 below 300 ms. Full output is in WSL
  `/tmp/lab5-k6-full.txt`.
- Before load, HPA was at 2 replicas and 2% CPU. Under load it reached 6/6
  replicas (the configured maximum), with CPU observed at 449% against a 60%
  target. After load, CPU returned to 2%; the HPA scaled from 6 to 3 and then
  back to its minimum of 2 replicas after the stabilization interval. The
  final Deployment state was 2/2 Ready and HPA showed `2%/60%`.
- The Minikube container stayed below its 6 GiB memory limit in captured
  samples (about 4.4 GiB at peak during load). Lab 1 API and MLflow containers
  remained healthy throughout.

## Bad-image rollout and recovery

- To exercise a failure without changing Git or merging a PR, the live
  Deployment was temporarily given the nonexistent image tag `bad-image-demo`.
  The new ReplicaSet created a pod; kubelet reported `ErrImagePull` because the
  tag does not exist. The existing known-good ReplicaSet remained available.
- Argo CD self-healing restored the image declared by the tracked Git revision,
  `ghcr.io/skinny2k/ai381-churn-mlops:6149368`. A follow-up query observed the
  good image and three Ready replicas; the bad ReplicaSet returned to zero.
  This demonstrates recovery to Git's last known-good desired state without a
  direct Git edit or PR merge.
- A Git history revert commit that first changes `main` to a bad image and then
  reverts that commit was not performed. It would require changes to protected
  `main` via PRs; no PR may be merged without the user's approval. Do not claim
  that a Git revert PR was merged or deployed.

## Preservation and remaining checks

- The Lab 1 containers `lab1-starter-api-1` and `lab1-starter-mlflow-1` were
  healthy in the latest Docker snapshot. No Lab 1 container or volume was
  removed or modified.
- Remaining before recording: optionally recheck all four Grafana panels live
  and decide whether to request approval for a separate two-PR bad-image and
  Git-revert demonstration on protected `main`. No further PR was merged in
  this session.
- Do not describe the Gateway as externally reachable: its LoadBalancer
  address is still pending. The local Envoy port-forward path did return
  successful application responses.

## Recheck commands (WSL Ubuntu 24.04)

```sh
minikube status
kubectl -n argocd get application ai381-lab5 -o wide
kubectl -n ai381 get deploy,pods,svc,hpa -o wide
kubectl top pods -n ai381
kubectl -n monitoring get pods
kubectl -n ai381 get events --sort-by=.lastTimestamp
```

Prometheus can be queried through a temporary local forward:

```sh
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 19090:9090
```

Then open `http://127.0.0.1:19090/targets` or query `up{namespace="ai381",service="churn-api"}`. Stop the port-forward with Ctrl+C.
