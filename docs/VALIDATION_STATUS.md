# AI381 Lab 5 validation status

Last updated: 2026-12-18. This file records observed CI and live Minikube results.
It does not claim that the application is deployed successfully while GHCR pulls
are unauthorized.

## Current status

- The Argo CD Application `ai381-lab5` is installed and reports `Synced`, but
  its health is `Degraded`. It has reconciled the Lab 5 resources from `main`.
- The Deployment requests two replicas. Both pods are currently in
  `ImagePullBackOff`; neither replica is Ready. Kubelet reports an anonymous
  GHCR token request returning HTTP 401 for
  `ghcr.io/skinny2k/ai381-churn-mlops:6149368`.
- An authenticated, read-only GHCR check using the local Git Credential Manager
  credential returned HTTP 403. The Docker credential helper had no GHCR
  credential. No image pull Secret was created with an unusable credential.
  The package metadata endpoint also returned HTTP 403, so exact package
  visibility could not be read through the available GitHub connection; the
  registry does require authentication for this image.
- The GitOps image-update workflow checked out `main`, selected the image tag,
  prepared the branch, and modified the deployment, but its push failed with
  `Invalid username or token`. The existing `GITOPS_TOKEN` value was not read,
  printed, or changed. PR #5 was pushed using the authenticated local Git
  session and merged after CI succeeded.
- Argo CD, Envoy Gateway, Prometheus, Alertmanager, and Grafana are installed
  in the existing Minikube cluster. Lab 1 containers remain healthy and
  untouched.

## GitHub and image evidence

- PR #3 merged to `main` at `8454332aa102fe81c20f5a6fd2584b1bb3ef939e`.
  CI run 15 and train-gate run 7 both completed successfully.
- PR #4 merged at `61493685b026f3c4ffbc31f2860d97f6b0acbb1d`. CI run 17 passed
  tests, Ruff, training quality gate, Docker build, container smoke test, and
  Trivy. Pytest reported `11 passed in 1.46s`; Ruff reported `All checks
  passed!`.
- CI run 17 published
  `ghcr.io/skinny2k/ai381-churn-mlops:6149368` with digest
  `sha256:bd18b34d9143e2f602bbbc67c6f4df83dcd68cfb52b5aedec00009b1a5a4fc63`.
- The GitOps image-update run after PR #4 failed at `git push` because GitHub
  rejected the configured token. The image-update branch was pushed locally,
  and PR #5 merged at `fda7cfb8ae8af635cc4b4f6d679f50a020687ec2`. PR CI run 18
  succeeded. The Argo Application now tracks that main revision.

## Live Kubernetes results

- Argo CD Application `ai381-lab5`: `Synced`, `Degraded`, revision
  `fda7cfb8ae8af635cc4b4f6d679f50a020687ec2` at the time of inspection.
- Live Deployment configuration was checked: desired replicas 2; non-root UID
  and GID 10001; read-only root filesystem; privilege escalation disabled;
  all Linux capabilities dropped; resource requests and limits set; startup,
  readiness, and liveness probes present. The container uses `/tmp` backed by
  an `emptyDir`. Both pods fail before container start because the image pull
  is unauthorized.
- HPA is present with minimum 2, maximum 6, and CPU target 60%. Its CPU target
  is currently `unknown` because the app containers are not running and no
  pod CPU metrics are available. No scale-out result has been observed.
- `GatewayClass/ai381-gateway` is Accepted. `HTTPRoute/churn-api` is Accepted
  and its references are resolved. The Gateway is not Programmed because its
  Envoy `LoadBalancer` Service has no external IP (`<pending>`). A request
  through a local port-forward reached Envoy and returned HTTP 503 because the
  backend pods have no working containers; a direct WSL request to the Minikube
  node IP timed out.
- `ServiceMonitor/churn-api` and `PrometheusRule/churn-api-slo` exist. Both
  discovered churn API scrape targets are down with connection refused because
  the application containers never started.

## Monitoring results

- kube-prometheus-stack chart 96.7.0 was upgraded to release revision 2 with
  Grafana enabled. Prometheus and Alertmanager pods are Ready; Grafana is Ready
  with 3/3 containers.
- Grafana credentials were generated in Python memory using a cryptographic
  random generator and piped directly to Kubernetes as Secret
  `monitoring/grafana-admin-credentials`. The password was not printed, saved
  locally, or committed. Secret key names and lengths were checked without
  reading values.
- Authenticated Grafana API checks returned HTTP 200 for health and dashboard
  retrieval. Dashboard `AI381 Churn API` loaded all four panels: requests per
  second, p95 latency, error rate, and prediction probability distribution.
- All four dashboard queries and all three Prometheus alert expressions were
  submitted through the live Prometheus query API; all seven returned
  `status=success`.
- Prometheus reports the three churn rules healthy (`health=ok`, state
  `inactive`). Application SLO results are not meaningful until the API is
  running and receiving traffic. Current platform alerts include pending
  `KubePodNotReady`, `KubeDeploymentReplicasMismatch`, `KubeContainerWaiting`,
  and `TargetDown` alerts while the image pulls are blocked.

## Resource and preservation checks

- At the last read-only `docker stats` check, Minikube used 3.686 GiB of its
  6 GiB container memory limit. `lab1-starter-api-1` was healthy at about
  137 MiB; `lab1-starter-mlflow-1` was healthy at about 1.97 GiB. No Lab 1
  containers or volumes were removed or changed.
- No Docker Desktop, Minikube, or Kubernetes service was started during this
  work. The checks and installs used the already-running WSL2 Minikube cluster.

## Still blocked or not run

- Obtain a valid GHCR pull credential with `read:packages` access and create an
  `ai381` imagePullSecret, or approve making the package public. Do not put a
  token in source control or chat. The deployment must reference the Secret
  through its pod spec or ServiceAccount before the replicas can start.
- Fix the existing repository Actions secret `GITOPS_TOKEN`; the workflow's
  Git push is rejected. No token value was requested or exposed.
- The Gateway needs a reachable external address, for example a reviewed
  `minikube tunnel` session, before external access can be tested. The route is
  accepted, but the only HTTP response observed was Envoy's 503 with the
  unavailable backend.
- k6 traffic, HPA scale-out, application metrics, SLO evaluation under load,
  alert firing/recovery, bad-image rollout, and Git-based rollback have not
  been performed. They depend on successful image pulls and a healthy rollout.
- No further PR has been merged without explicit user approval.

## Useful live checks

Run from WSL Ubuntu 24.04 with the existing Minikube context:

```sh
kubectl get application -n argocd ai381-lab5 -o wide
kubectl get deploy,pods,svc,hpa,gateway,httproute,servicemonitor,prometheusrule -n ai381
kubectl get events -n ai381 --sort-by=.lastTimestamp
kubectl get pods -n monitoring
```

Do not mark app rollout, Gateway access, HPA scale-out, load testing, bad rollout,
or rollback complete until the corresponding live checks succeed and the
results are recorded here.
