# Final Lab 5 submission checklist

## Repository and automation

- [ ] Use only the professor's Lab 5 starter project.
- [ ] Verify deploy/argocd/application.yaml points at the intended repository.
- [ ] Protect main; require the ci test check and pull requests.
- [ ] Verify the existing GITOPS_TOKEN secret and protected-main PR checks;
      ask before changing repository settings, and manually merge after review.
- [ ] Keep tokens/passwords outside Git; inspect the final diff for secrets.
- [ ] Confirm successful CI publishes a SHA-tagged GHCR image.
- [ ] Confirm image-update opens a PR and Argo CD syncs the merge.

## Offline validation

- [ ] Install dependencies using the commands in README.
- [ ] Run pytest -q and ruff check .; preserve actual output as evidence.
- [ ] Validate all YAML and run kubectl kustomize deploy.
- [ ] Validate Grafana JSON and the embedded ConfigMap dashboard JSON.
- [ ] Check GitHub Actions workflow syntax with a workflow validator.
- [ ] Generate and open reports/drift_report.html.
- [ ] Record failures and unavailable tools accurately; do not claim skipped
      checks passed.

## Live cluster evidence

- [ ] Install Gateway API controller/CRDs, metrics-server, Argo CD, and the
      Prometheus/Grafana stack.
- [ ] Apply the Argo CD Application and verify Synced/Healthy.
- [ ] Verify Deployment rollout, security context, probes, requests/limits,
      Service, Gateway, HTTPRoute, and HPA (2–6 replicas, CPU 60%).
- [ ] Verify ServiceMonitor target is UP and Prometheus rules are loaded.
- [ ] Show all four dashboard panels with real test traffic.
- [ ] Run k6 stages 20 → 60 → 0 and record actual HPA observations.
- [ ] Complete the controlled bad-rollout/Git-revert demo in the lab cluster.
- [ ] Record real image tags, commit SHAs, outputs, and timestamps.

## Report and presentation

- [ ] Complete COST.md assumptions and use a current regional estimate if
      required by the instructor.
- [ ] Confirm required files are committed and include generated drift HTML if
      the assignment expects it.
- [ ] Compare the repository against the official Lab 5 PDF and add omitted
      rubric items.
- [ ] Record a 5–8 minute walkthrough based on docs/VIDEO_SCRIPT.md, adjusted
      to the official PDF/video rubric.
- [ ] Review the recording for exposed credentials, private data, and
      unsupported success claims.
- [ ] Submit the repository link and video through the instructor's channel.
