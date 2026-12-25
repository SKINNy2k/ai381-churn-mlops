# Lab 6 LLM application foundation

This independent FastAPI service retrieves short sections from knowledge/churn.md,
optionally calls the existing churn API with validated customer fields, and sends
the evidence to Ollama. The model cannot choose or execute tools. Sources in the
response identify retrieved sections and do not guarantee the model used them.

## Model configuration

Set OLLAMA_MODEL to the model selected by the professor's model-selection
procedure. No selection script or Lab 6 rubric was found in the repository.
This service does not select, pull, or download a model. OLLAMA_BASE_URL defaults
to http://localhost:11434. CHURN_API_URL defaults to
http://churn-api.ai381.svc.cluster.local:8000. Set it to the reachable churn API
address when running outside Kubernetes. These settings are operator controlled.

## Offline tests

From the repository root in a separate Python 3.12 environment, install
llm/requirements-dev.txt and run python -m pytest -q llm/tests. The tests use
mock HTTP transports and require neither Ollama nor a running churn API.

## Run when services are available

Install llm/requirements.txt in the separate environment. Set the environment
variables above, then run python -m uvicorn llm.app:app --host 0.0.0.0 --port 8080.
GET /health reports process liveness and whether a model name is configured.
It does not check upstream readiness. POST /chat accepts a message and an
optional customer object. A customer object invokes the fixed churn prediction
tool. For example

    {
      "message": "Explain this customer's churn risk",
      "customer": {
        "tenure_months": 5,
        "monthly_charges": 89.9,
        "contract": "month-to-month",
        "internet_service": "fiber",
        "support_calls": 3
      }
    }

The response includes the model answer, retrieved source IDs, and the validated
prediction if requested. Input limits and a narrow instruction override check
provide basic guardrails. Treat model output as untrusted and review it before
using it for consequential decisions. The service never runs model-proposed
commands or sends requests to user-supplied URLs.

Optional MLflow tracing, evaluation and monitoring are described below.
The local live Ollama integration was checked in Milestone 1.

## Docker packaging

The agent builds from the `llm/` context. Its image contains the Python
application and knowledge files, with no model weights or Lab 5 datasets.
Compose runs the official Ollama image on a private network at
`http://ollama:11434`. Model data lives in the separate
`ai381-lab6_ollama-data` volume. The Windows Ollama server remains independent.
The default setup uses CPU inference. The GPU override requires Docker
Desktop with working NVIDIA GPU access.

From the repository root in PowerShell, once Docker is available:

    docker compose -f llm/compose.yaml config --quiet
    docker compose -f llm/compose.yaml build agent

To reuse the already installed Windows model, copy only the selected model
into the new, empty volume. The source is mounted read-only and each blob is
verified by SHA-256. The seed operation refuses a nonempty model store.
It requires the default Ollama Windows model location or the actual configured
model directory.

    $env:OLLAMA_MODEL = "qwen3:1.7b"
    $env:OLLAMA_MODELS_SOURCE = "$env:USERPROFILE/.ollama/models"
    docker compose -f llm/compose.yaml --profile seed run --rm --build model-seed
    docker compose -f llm/compose.yaml --profile churn up -d --build --wait
    docker compose -f llm/compose.yaml exec ollama ollama list

The optional `churn` profile runs the existing published Lab 5 API image in
this separate Compose project. Without the profile, chat works and requests
with a customer require another reachable churn API. No Lab 5 Kubernetes
resources are changed. The seed step does not download model weights. If the
Windows store is unavailable, an operator can explicitly pull the same model
into the volume after starting Ollama with
`docker compose -f llm/compose.yaml exec ollama ollama pull qwen3:1.7b`.
That alternative downloads about 1.4 GB.

For GPU inference, use both Compose files for the initial `up` and later
commands:

    docker compose -f llm/compose.yaml -f llm/compose.gpu.yaml --profile churn up -d --build --wait
    docker compose -f llm/compose.yaml -f llm/compose.gpu.yaml exec ollama ollama ps

The agent is exposed only on `127.0.0.1:18080`, leaving native Ollama on
11434 and the local Lab 5 API on 8000 unaffected.

    Invoke-RestMethod http://127.0.0.1:18080/health
    $body = @{ message = "Explain customer churn." } | ConvertTo-Json
    Invoke-RestMethod http://127.0.0.1:18080/chat -Method Post -ContentType application/json -Body $body -TimeoutSec 90

For the churn tool, add the customer object shown above. The `/health`
endpoint checks agent liveness. Check `ollama list` and a real `/chat`
request to verify model readiness.

Stop only this Compose project, preserving the model volume.

    docker compose -f llm/compose.yaml --profile churn stop

## Image publication and measurement

The Lab 6 image workflow tests Python code, builds the agent image and checks
its HTTP health endpoint. Pushes to main publish
`ghcr.io/<owner>/<repository>-llm:<seven-character-sha>` using the workflow's
`GITHUB_TOKEN` with packages write permission. Pull requests build without
publishing. Ollama remains the pinned upstream image and is not republished.
The workflow does not download model weights or benchmark inference.

Record local image sizes and live resource use after startup.

    docker image inspect ai381-lab6-agent:local --format '{{.Size}}'
    docker image inspect (docker compose -f llm/compose.yaml images -q ollama) --format '{{.Size}}'
    docker compose -f llm/compose.yaml --profile churn ps
    docker stats --no-stream (docker compose -f llm/compose.yaml --profile churn ps -q)

The pinned upstream image's Docker Hub metadata lists about 3.51 GB for Linux
amd64. This is registry metadata, and local unpacked disk usage can be larger.
The agent image size is reported by the workflow and local image inspection.
Ollama weights occupy additional volume space. On a 16 GB computer, the
Compose defaults cap Ollama at 4 GiB of host RAM and the agent and optional
churn service at 512 MiB each. Docker Desktop, other containers, GPU memory,
and context size still need headroom. Watch for out-of-memory errors.

Measure startup and inference in PowerShell once the images and model are
available. The startup measurement includes container creation and readiness.
The first chat can include model loading time.

    docker compose -f llm/compose.yaml --profile churn stop
    $startup = [Diagnostics.Stopwatch]::StartNew()
    docker compose -f llm/compose.yaml --profile churn up -d --wait
    $startup.Stop()
    $startup.Elapsed.TotalSeconds
    $body = @{ message = "Explain customer churn in two sentences." } | ConvertTo-Json
    $latency = [Diagnostics.Stopwatch]::StartNew()
    Invoke-RestMethod http://127.0.0.1:18080/chat -Method Post -ContentType application/json -Body $body -TimeoutSec 90
    $latency.Stop()
    $latency.Elapsed.TotalSeconds

Repeat the chat measurement for warm inference. The official Lab 6 size
threshold and benchmark procedure remain unverified because the rubric was
not available in the searched files.

For a repeatable report, use the benchmark script after building and seeding.
It records end-to-end chat latency, image sizes and a snapshot of container
memory. The `--start` option times Compose startup using existing images
and does not build or pull them. Stop this project first to measure a fresh
container start. Add `--gpu` if using the GPU override.

    docker compose -f llm/compose.yaml --profile churn stop
    python llm/scripts/benchmark.py --start --churn --docker-stats --requests 5

The report is printed as JSON. Memory is a snapshot rather than peak usage.
Cold model loading can be included in the warmup timing. For an already running
deployment, omit `--start`. These measurements cover the full agent request,
including retrieval and network time.

## Milestone 2B validation

The Python suites passed 41 tests, including checks for model seed integrity,
benchmark summaries and refusal to overwrite an existing store. Ruff, actionlint and both Compose
configuration variants passed. The Windows model manifest referenced six
locally present blobs. Their checksums will be verified during seeding.

The benchmark script also completed one smoke request against the existing
native Windows agent. This measured 4.3665 seconds end to end and does not
represent container performance.

The Docker daemon was unavailable, so the attempted agent build failed before
building. Container health, real container chat, GPU access, local image sizes,
startup time, memory use and container inference latency remain unverified.
The GHCR workflow has not been run or published from this session.

## MLflow tracing

Tracing is disabled by default. Set `LLM_TRACING_ENABLED=true` to enable it.
The agent records a root `agent.request` span with child spans
`rag.retrieve`, `churn.predict` when a customer is supplied, and
`ollama.generate`. Span duration measures elapsed time. Ollama token counts
and total duration are recorded when the response provides them.

For privacy, traces contain metadata such as message length, local source IDs,
whether a prediction was returned, and answer length. They omit raw questions,
customer fields, prompts, answers and prediction values. Exceptions are marked
as errors without passing their messages or tracebacks to MLflow. Tracing is
best effort and failures are logged without stopping chat.

Install the optional dependencies in your LLM environment if needed using
`python -m pip install -r llm/requirements-tracing.txt`. The existing Lab 5
environment already includes MLflow 3.17.0.

Start a local tracking server from PowerShell in a separate terminal.

    $python = (Resolve-Path "..\AI381_Lab5_Starter\.venv\Scripts\python.exe").Path
    $traceDir = Join-Path $env:LOCALAPPDATA "AI381\mlflow-lab6"
    New-Item -ItemType Directory -Force -Path $traceDir | Out-Null
    $dbUri = "sqlite:///$($traceDir.Replace('\', '/'))/tracking.db"
    & $python -m mlflow server --host 127.0.0.1 --port 5001 --workers 1 --backend-store-uri $dbUri --default-artifact-root (Join-Path $traceDir "artifacts") --no-serve-artifacts

In the agent terminal, from the repository root, run

    $python = (Resolve-Path "..\AI381_Lab5_Starter\.venv\Scripts\python.exe").Path
    $env:LLM_TRACING_ENABLED = "true"
    $env:MLFLOW_TRACKING_URI = "http://127.0.0.1:5001"
    $env:MLFLOW_EXPERIMENT_NAME = "ai381-lab6-agent"
    $env:OLLAMA_BASE_URL = "http://127.0.0.1:11434"
    $env:OLLAMA_MODEL = "qwen3:1.7b"
    $env:CHURN_API_URL = "http://127.0.0.1:8000"
    & $python -m uvicorn llm.app:app --host 127.0.0.1 --port 18081

The churn URL needs a reachable API for requests with a customer object. Send
a request to `http://127.0.0.1:18081/chat` using the example above, then open
`http://127.0.0.1:5001`, select the experiment and open its Traces tab.
Without `MLFLOW_TRACKING_URI`, opt-in tracing uses a local SQLite database
at `mlruns/llm-traces.db` in the working directory. For immediate development
readback, set `MLFLOW_ENABLE_ASYNC_TRACE_LOGGING=false` before starting the
agent. The default asynchronous mode can delay visibility.

The default Docker agent image omits MLflow to keep it small. An optional
tracing build accepts `ENABLE_MLFLOW_TRACING=1` as a build argument. A container
needs a tracking URI reachable from its own network.

The native live check used a local MLflow server, Windows Ollama and the local
churn API. One trace contained all four spans, including token usage. The trace
ID was `tr-4d59d84d95886f0727532e016aa87c66`. The temporary server data is
in `ca/work/lab6-mlflow-89e0a155-51ea-4a3d-b95d-914f13486c78`.

## Golden evaluation gate

`llm/eval_data/golden.jsonl` contains 24 synthetic cases, including seven
Arabic questions. Each case has evaluation criteria and a reference answer.
Cases cover concepts, inputs, retrieval, tool calls, clarification and refusal.
The expected source IDs refer to sections in `llm/knowledge/churn.md`.
Two short-answer cases require an exact match after whitespace and case
normalization. The instruction-override case expects HTTP 422.

From the repository root in PowerShell, using the existing Python environment

    $python = (Resolve-Path "..\AI381_Lab5_Starter\.venv\Scripts\python.exe").Path
    & $python -m llm.evaluate --mode ci --threshold 0.85 --report reports/llm_eval_ci.md

CI mode runs the actual agent with reference-response and churn-tool fixtures.
It checks response shape, expected retrieval, prediction presence, exact answers
and rejection behavior. It needs no Ollama server or model download. Its score
measures these fixture-based checks, and provides no evidence of model quality.
The GitHub Actions job `golden-evaluation-gate` runs on pull requests and pushes
to main and publishes its report in the job summary.

To evaluate the real native model, keep Windows Ollama running with
`qwen3:1.7b` already installed. The tool cases also need the existing churn API
at the supplied URL. The evaluator calls the agent in process and asks Ollama
to score each eligible answer against its case criteria and reference.

    & $python -m llm.evaluate --mode live --model qwen3:1.7b --ollama-url http://127.0.0.1:11434 --churn-url http://127.0.0.1:8000 --threshold 0.85 --report reports/llm_eval_live.md

Each case contributes a score from 0 to 1. Failed structural checks and expected
guardrail rejections are scored as 0 and 1 respectively. The gate requires the
mean to meet the threshold and fails on evaluation errors regardless of the
threshold. The command exits with code 1 on gate failure. Set `EVAL_THRESHOLD`
or pass `--threshold` to configure the gate.

The live judge uses the same model as the agent, so scores can be biased and
vary between runs. Review low-scoring cases manually. Reports contain case IDs,
scores, timings and judge reasons, and omit raw answers and customer fields.

The most recent native run scored 0.875 with a threshold of 0.850 and passed.
Cases c09 and c10 missed exact formatting, and c18 received a zero from the
judge. The judge's explanation for c18 partly contradicts its score, so that
case needs human review. Earlier runs before the prompt adjustments scored
0.708 and 0.792. The included report can be regenerated with the command above.

## LLM monitoring

GET `/metrics` exposes Prometheus text from the agent. Only `POST /chat`
contributes to request counters and latency, including rejected requests.
Health checks and scrapes are excluded. Labels contain only status classes
or tool outcomes. No prompt, customer field, model name or URL is a label.

The metrics and example PromQL expressions below use the `llm-agent` scrape job.

| Metric | Meaning | PromQL |
| --- | --- | --- |
| `llm_requests_total` | Completed chat requests by status class | `sum(rate(llm_requests_total{job="llm-agent"}[5m]))` |
| `llm_request_duration_seconds` | End-to-end chat latency histogram | `histogram_quantile(0.95, sum by (le) (rate(llm_request_duration_seconds_bucket{job="llm-agent"}[5m])))` |
| `llm_request_errors_total` | Chat responses with 4xx or 5xx status | `sum(rate(llm_request_errors_total{job="llm-agent"}[5m])) / clamp_min(sum(rate(llm_requests_total{job="llm-agent"}[5m])), 1e-9)` |
| `llm_prompt_tokens_total` | Reported prompt tokens | `sum(rate(llm_prompt_tokens_total{job="llm-agent"}[5m]))` |
| `llm_completion_tokens_total` | Reported completion tokens | `sum(rate(llm_completion_tokens_total{job="llm-agent"}[5m]))` |
| `llm_tool_calls_total` | Churn tool attempts by outcome | `sum by (outcome) (rate(llm_tool_calls_total{job="llm-agent"}[5m]))` |

Token counters advance only when Ollama returns valid usage counts.
The dashboard displays error ratio as a percentage. Latency includes
validation, retrieval and upstream calls.

`monitoring/values-llm.yaml` adds a static scrape job to the existing
kube-prometheus-stack values. It expects a reachable `llm-agent` Service on
port 8080 in `ai381`. No such Service is created by the overlay. Adjust the
target and job labels if the deployment uses different names. For a native
Windows agent, configure a reachable host address instead of the cluster DNS
name and restrict access to the metrics endpoint.

When the service and monitoring stack are available, merge the values and
apply the dashboard ConfigMap from the repository root

    helm upgrade --install monitoring prometheus-community/kube-prometheus-stack --version 96.7.0 --namespace monitoring --create-namespace -f monitoring/values.yaml -f monitoring/values-llm.yaml
    kubectl apply -f monitoring/dashboard-configmap.yaml

In Grafana, open **AI381 Churn API** for the original Lab 5 panels and the
five added LLM panels. Check the Prometheus targets page for the `llm-agent`
job and send chat traffic to populate rate queries. These instructions
require an existing cluster and are not run by the offline tests.

Metrics are per process. Use one Uvicorn worker per replica with this
implementation, or configure Prometheus client multiprocess collection.
Counters reset on restart, and rates need multiple scrapes. Restrict access
to `/metrics` on untrusted networks. The metrics do not measure answer quality
or GPU utilization.

## Input and tool security

The chat endpoint accepts at most 2,000 message characters and a 32 KiB
request body. It rejects unsupported controls, bidirectional formatting
controls, explicit instruction overrides and common requests for system
prompts, credentials or internal configuration. Detection normalizes Unicode
for matching and handles some Arabic variants and diacritics. Ordinary
questions about churn or security remain valid.

Customer input requires exactly the five documented fields. Numeric values
must have the expected types and ranges, with finite charges and no string
or boolean coercion. Contract and service values are restricted. The tool
validates the customer again before calling the operator-configured endpoint.
Invalid requests receive a generic 422 response without the rejected input.
Oversized bodies receive 413. Rejected requests do not call either upstream.

The application does not log request bodies. MLflow spans contain metadata
instead of raw messages and customer fields. Valid messages still go to
Ollama, and validated customer fields go to the churn API. Avoid putting
personal data or secrets in messages. For native serving, `--no-access-log`
also avoids Uvicorn recording query strings in access logs.

These checks are a defense in depth measure. They can miss paraphrases,
other languages and obfuscated attacks, and can reject benign requests.
The model may still produce unsafe or inaccurate output. The service has no
authentication, rate limiting, comprehensive personal-data filtering or
guaranteed output filtering. Restrict network access and add appropriate
controls before exposing it to untrusted users.

Run the offline security tests and evaluation from the repository root

    & $python -m pytest -q llm/tests/test_guardrails.py
    & $python -m llm.evaluate --mode ci --threshold 0.85
