# AI381 Lab 5 deployment runbook

This runbook assumes the project is pushed to the student's GitHub repository.
It contains no credentials and does not claim that a deployment has run.

## 1. Prepare GitHub and protected main

1. Require pull requests for main and require the ci workflow's test check.
   Image-update pull requests must be reviewed and merged manually by an
   authorized repository maintainer after required checks pass.
2. Confirm the existing Actions repository secret named GITOPS_TOKEN is
   available with repository Contents read/write and Pull requests read/write.
   Do not create another token or expose its value. Never put it in a file,
   command argument, or video.
3. Verify deploy/argocd/application.yaml points at this repository's HTTPS URL.
4. Make the GHCR image public, or create an imagePullSecret in namespace ai381
   and reference it in the Deployment pod spec.

The gitops-image-update workflow waits for successful ci runs on pushes to
main. It proposes the published SHA-tagged image in a PR and does not merge
it. It does not push around branch protection. After an authorized maintainer
reviews and merges the PR, Argo CD observes the new commit and syncs the
Deployment.

## 2. Install cluster prerequisites

Install Gateway API CRDs and a controller whose class controller name matches
gateway.envoyproxy.io/gatewayclass-controller (the manifest is written for
Envoy Gateway). Also install metrics-server, Argo CD, and the Prometheus
Operator / Grafana stack. Follow the official installation instructions for
the Kubernetes version and chosen controller; these prerequisites are not
vendored into this app's Kustomize base.

For a Minikube lab cluster that has already been started by its operator,
metrics-server can be enabled with:

    minikube addons enable metrics-server

Envoy Gateway's Helm chart installs its compatible Gateway API CRDs by
default. Do not install a second CRD bundle if the cluster already manages
compatible Gateway API CRDs. With Helm available:

    helm install eg oci://docker.io/envoyproxy/gateway-helm --version v1.10.1 --namespace envoy-gateway-system --create-namespace
    kubectl wait --timeout=5m -n envoy-gateway-system deployment/envoy-gateway --for=condition=Available

Install Argo CD in its standard namespace:

    kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
    kubectl apply -n argocd --server-side --force-conflicts -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

The commands above are documented for a later operator-run deployment; they
were not run during this offline task. See the [Envoy Gateway Helm install
guide](https://gateway.envoyproxy.io/docs/install/install-helm/) and [Argo CD
getting started guide](https://argo-cd.readthedocs.io/en/stable/getting_started/)
for current versions and compatibility notes.

Create the monitoring namespace and Grafana credential Secret before installing
the monitoring chart. Use a secret manager or protected local files for values;
do not type a password into a committed manifest:

    kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
    kubectl create secret generic grafana-admin-credentials -n monitoring --from-file=admin-user=secrets/admin-user.txt --from-file=admin-password=secrets/admin-password.txt
    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
    helm repo update
    helm upgrade --install monitoring prometheus-community/kube-prometheus-stack --version 96.7.0 --namespace monitoring -f monitoring/values.yaml
    kubectl apply -f monitoring/dashboard-configmap.yaml

The two files under secrets/ above are operator-created secret material and
must not be committed.

## 3. Validate and apply

From the project root, render the local manifests first:

    kubectl kustomize deploy

For a direct, non-Argo lab apply:

    kubectl apply -k deploy
    kubectl -n ai381 rollout status deployment/churn-api --timeout=180s

For GitOps, install Argo CD and ensure it can read the repository, then apply:

    kubectl apply -f deploy/argocd/application.yaml
    kubectl -n argocd get applications ai381-lab5

Argo CD is configured to prune and self-heal. The Application ignores
Deployment.spec.replicas and respects that ignore so the HPA manages replicas.

## 4. Publish and deploy an image

Push a source change to main. The existing ci workflow runs checks, builds,
scans, and publishes ghcr.io/<owner>/<repo>:<7-char-sha>. After success, the
GitOps workflow opens a PR to update the Deployment image. Review the diff and
wait for protected-main checks to pass, then have an authorized maintainer
review and manually merge the PR. Argo CD syncs the merged change.

## 5. Confirm the rollout

    kubectl -n ai381 get deployment,pods,service,hpa
    kubectl -n ai381 rollout status deployment/churn-api --timeout=180s
    kubectl -n ai381 get gateway,httproute
    kubectl -n argocd get application ai381-lab5

Use docs/LIVE_VERIFICATION.md for the full checklist, API smoke test, and
load-test procedure.
