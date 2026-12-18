# Troubleshooting

Use these commands only against the lab cluster. Do not put tokens, passwords,
or customer records in issue reports or screen recordings.

## Pods do not become Ready

    kubectl -n ai381 get pods
    kubectl -n ai381 describe pod <pod-name>
    kubectl -n ai381 logs <pod-name> --all-containers
    kubectl -n ai381 logs <pod-name> --previous

- ImagePullBackOff: confirm the tag exists in GHCR, package visibility is
  public or the namespace has a valid image pull Secret, and the Deployment
  references the intended repository.
- CrashLoopBackOff: inspect current/previous logs. Confirm the image contains
  models/model.joblib and models/metadata.json.
- Probe failures: verify /health works on port 8000. Startup probe allows
  150 seconds; inspect logs and CPU/memory pressure before changing probes.
- Permission errors: the app runs as UID/GID 10001 with a read-only root.
  Keep only /tmp writable through the supplied emptyDir; do not remove
  security settings to silence an error.
- Pending pods / OOMKilled: inspect node capacity and pod events. Requests and
  limits are explicit; two small nodes may be constrained by monitoring plus
  the application.

## HPA shows unknown or does not scale

    kubectl -n ai381 get hpa churn-api
    kubectl -n ai381 describe hpa churn-api
    kubectl top pods -n ai381
    kubectl get apiservices

Install or repair metrics-server, confirm CPU requests exist on the container,
and give metrics time to arrive. HPA cannot use CPU utilization without
requests. Load duration and node headroom affect observed scaling.

## Gateway returns no address or route

    kubectl get gatewayclass ai381-gateway -o yaml
    kubectl -n ai381 describe gateway ai381-gateway
    kubectl -n ai381 describe httproute churn-api
    kubectl -n ai381 get endpoints churn-api

Confirm Gateway API CRDs and Envoy Gateway are installed, the class controller
name matches, Gateway/Route conditions are Accepted and Programmed, and the
Service has ready endpoints.

## Argo CD is OutOfSync, Degraded, or cannot fetch Git

- Check the Application source URL, target revision main, and path deploy.
- Configure private-repository credentials inside Argo CD; never put them in
  the Application manifest.
- Check Gateway API CRDs if Argo reports unknown kinds.
- Confirm GITOPS_TOKEN exists in GitHub Actions secrets and grants only the
  required repository Contents and Pull requests permissions.
- Confirm main requires the test check and a maintainer reviews/merges the PR
  after checks pass.
- Argo ignores Deployment replicas for HPA management; compare image and other
  fields with Git rather than manually changing replicas.

## Prometheus has no API metrics or rules

    kubectl -n ai381 get servicemonitor,prometheusrule
    kubectl -n ai381 get service churn-api -o yaml

Check the ServiceMonitor selector/Service labels, http port name, namespace
selection, release label, and /metrics endpoint. Confirm Prometheus Operator
selectors include these resources and scraped series retain a namespace label.
Send requests before expecting nonzero rates.

## Grafana dashboard is missing or empty

- Confirm monitoring/dashboard-configmap.yaml was applied to namespace
  monitoring.
- Check the grafana_dashboard: "1" label and Grafana sidecar logs.
- Check the Prometheus datasource and ai381 namespace labels.
- Send API traffic before evaluating rate or probability panels.

## GitOps PR or image update failed

- Check that ci completed successfully on a push to main; failed builds do not
  trigger deployment updates.
- Check that GITOPS_TOKEN is configured and the workflow can push its
  gitops/image-update-* branch and open a PR.
- Verify the image tag equals the seven-character CI commit SHA.
- Ensure required PR checks actually run for deploy-only changes; merge only
  after reviewing the proposed tag and successful checks.
- If a PR already exists for the tag, inspect its status and checks.

## Drift report fails

Run from the repository root after installing requirements-mlops.txt. Confirm
both CSVs are present and src/schema.py maps monthly_fee to monthly_charges.
The script writes reports/drift_report.html; it does not retrain or deploy.
