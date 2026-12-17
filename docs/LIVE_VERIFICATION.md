# Live verification checklist

Record actual outputs and timestamps during the lab. Do not mark a row complete
until you have observed it. No cluster results are prefilled in this file.

## Application and security

- [ ] kubectl -n ai381 rollout status deployment/churn-api --timeout=180s
- [ ] kubectl -n ai381 get deployment churn-api -o wide reports two or more
      available replicas and a desired count between 2 and 6.
- [ ] kubectl -n ai381 get pods shows Ready pods with the expected GHCR tag.
- [ ] kubectl get namespace ai381 --show-labels includes
      pod-security.kubernetes.io/enforce=restricted.
- [ ] kubectl -n ai381 get deployment churn-api -o yaml shows rolling update
      maxUnavailable: 0, maxSurge: 1, resource requests and limits, all
      three probes, non-root user, RuntimeDefault seccomp, no privilege
      escalation, read-only root filesystem, all capabilities dropped, and
      /tmp mounted from emptyDir.
- [ ] kubectl -n ai381 get hpa churn-api shows CPU metrics rather than
      <unknown> and the configured 60% target.

## Gateway and API

- [ ] kubectl -n ai381 get gateway,httproute shows the Gateway and Route.
- [ ] kubectl -n ai381 describe gateway ai381-gateway reports programmed and
      accepted conditions and a controller address.
- [ ] kubectl -n ai381 describe httproute churn-api reports accepted/resolved
      references and the churn-api backend.
- [ ] Send GET /health, POST sample_request.json to /predict, and GET /metrics
      through the Gateway address. Record actual status codes.

Example PowerShell smoke test after obtaining the Gateway address:

    $baseUrl = "http://<gateway-address>"
    Invoke-RestMethod "$baseUrl/health"
    Invoke-RestMethod "$baseUrl/predict" -Method Post -ContentType "application/json" -InFile sample_request.json
    Invoke-WebRequest "$baseUrl/metrics"

## Monitoring and SLOs

- [ ] kubectl -n ai381 get servicemonitor,prometheusrule finds the API
      ServiceMonitor and SLO rules.
- [ ] Prometheus Targets shows churn-api as UP.
- [ ] Query sum(rate(http_requests_total{namespace="ai381",path="/predict"}[5m]))
      returns a series after test traffic.
- [ ] Query histogram_quantile(0.95,sum by(le)(rate(http_request_duration_seconds_bucket{namespace="ai381",path="/predict"}[5m])))
      returns p95 latency after enough samples.
- [ ] Verify the 99% successful-request and 300 ms p95 alerts appear in the
      Prometheus rule page. Do not induce alerts on a shared environment.
- [ ] Grafana dashboard AI381 Churn API displays request rate, p95 latency,
      5xx error rate, and prediction-probability buckets.

## Load and drift

- [ ] Run k6 run loadtest/k6.js against the Gateway using BASE_URL.
- [ ] In a second terminal, run kubectl -n ai381 get hpa -w; record observed
      current/desired replicas and CPU. A short load may not reach six replicas.
- [ ] Run python scripts/drift_report.py; verify reports/drift_report.html
      opens and includes both datasets.

## GitOps

- [ ] GitHub Actions shows ci succeeded and published the matching SHA tag.
- [ ] gitops-image-update opened a PR using GITOPS_TOKEN; protected-main checks
      passed and an authorized maintainer reviewed and manually merged it.
- [ ] Argo CD Application shows Synced and Healthy after merge.
- [ ] kubectl -n ai381 get deployment churn-api -o jsonpath="{.spec.template.spec.containers[0].image}"
      matches the merged manifest.
- [ ] Record actual commit SHA, image tag, Argo status, replica count, and
      dashboard view for the lab submission.
