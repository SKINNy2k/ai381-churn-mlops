# Lab 6 final offline audit

## Scope

This audit uses repository files, existing reports and local offline tests.
It does not establish current cluster health, image publication or cloud
deployment success. No services were started for this audit.

## Deliverables

| Area | Evidence | Status |
| --- | --- | --- |
| Agent and model integration | `llm/app.py`, `llm/ollama_client.py` | Offline tests pass. Native integration was recorded in earlier milestones. |
| Retrieval and tool | `llm/rag.py`, `llm/tools.py`, `llm/knowledge/churn.md` | Mocked tests pass. Customer arguments are validated before tool calls. |
| Packaging and CI | `llm/Dockerfile`, Compose files, `.github/workflows/lab6-image.yml` | Configuration inspected and YAML parsed. No image build or publication verified in this audit. |
| Tracing | `llm/tracing.py`, optional tracing requirements | Mocked tests pass. An earlier native MLflow trace readback is recorded in `llm/README.md`. |
| Evaluation | `llm/eval_data/golden.jsonl`, `llm/evaluate.py`, evaluation workflow | 24 deterministic cases pass, including seven Arabic cases. The saved live report scored 0.875, with a 0.850 threshold. The live run predates the latest changes. |
| Guardrails | `llm/guardrails.py`, security tests | English and Arabic cases and strict tool validation pass offline. Pattern matching has known limitations. |
| Monitoring | `llm/metrics.py`, `monitoring/values-llm.yaml`, dashboard JSON and ConfigMap | Endpoint tests pass. Nine dashboard panels are present. The overlay requires a reachable agent service. |
| Cost analysis | `COST.md` | Assumptions and illustrative scenarios documented. Current cloud prices were not verified. |
| Lab 5 preservation | Existing Lab 5 tests and dashboard panels | Tests pass. Lab 5 infrastructure was not started or changed. |

## Validation performed

- Lab 5 pytest 11 passed, 0 failed.
- LLM pytest 121 passed, 0 failed.
- Deterministic evaluation 24 of 24, score 1.000, gate passed. This uses
  reference fixtures and provides no new evidence of model quality.
- Ruff passed.
- YAML parsing passed for 16 Lab 6, monitoring and deployment files.
- Dashboard JSON parsed and the five added panels matched the ConfigMap.
- The local model manifest referenced 1,359,294,303 bytes. This was a metadata
  size check, not a checksum or runtime memory measurement.

## Evidence gaps and manual verification

- No official Lab 6 size threshold or model-selection rubric was found in the
  repository during the earlier audit. Confirm the professor's benchmark and
  packaging requirements before claiming rubric compliance.
- The README records a single native smoke request of 4.3665 seconds. It does
  not establish container startup, warm inference p95 or peak memory.
- Container image sizes, GPU access, full container inference and cloud
  deployment remain unverified in this audit. CI workflow files do not prove
  a successful remote run or GHCR publication.
- The saved live evaluation includes judge disagreement and exact-format
  failures. A model judging its own answers can be biased. Review low-scoring
  cases manually and rerun the live evaluation when permitted.
- The existing Kubernetes manifests describe the Lab 5 churn service.
  Lab 6 agent and Ollama deployments, their Service and Argo CD Application
  are not provided here. The monitoring overlay alone does not deploy them.
- Prometheus scraping, Grafana rendering and alert behavior require live
  infrastructure. Full PromQL validation with `promtool` remains pending.
- Cloud capacity and actual prices depend on region, SKU, runtime usage and
  storage. Confirm the model fits the selected resources before estimating a
  production budget.

## Submission checks

- Review the official rubric and reconcile any missing requirements.
- Review the saved evaluation report and cost assumptions.
- Review the working tree before submitting. Lab 6 files may still be
  untracked. No commit or push was performed by this audit.
- Perform live checks only with separate authorization and record actual
  evidence when available.
