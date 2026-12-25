"""Bounded Prometheus metrics for the Lab 6 agent."""

import time

from prometheus_client import CollectorRegistry, Counter, Histogram


class LLMMetrics:
    def __init__(self):
        # A registry per app keeps test instances and application factories isolated.
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "llm_requests_total", "Completed chat requests", ["status_class"], registry=self.registry
        )
        self.errors = Counter(
            "llm_request_errors_total", "Chat requests with 4xx or 5xx status", ["status_class"], registry=self.registry
        )
        self.latency = Histogram(
            "llm_request_duration_seconds", "End-to-end chat request latency",
            buckets=(0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 30, 60, 120, 180, 300), registry=self.registry,
        )
        self.prompt_tokens = Counter("llm_prompt_tokens_total", "Reported Ollama prompt tokens", registry=self.registry)
        self.completion_tokens = Counter(
            "llm_completion_tokens_total", "Reported Ollama completion tokens", registry=self.registry
        )
        self.tool_calls = Counter(
            "llm_tool_calls_total", "Churn tool calls by outcome", ["outcome"], registry=self.registry
        )
        for status in ("2xx", "4xx", "5xx"):
            self.requests.labels(status)
        for status in ("4xx", "5xx"):
            self.errors.labels(status)
        for outcome in ("success", "error"):
            self.tool_calls.labels(outcome)

    def record_request(self, status: int, seconds: float):
        status_class = f"{status // 100}xx" if 200 <= status < 600 else "other"
        self.requests.labels(status_class).inc()
        if status >= 400:
            self.errors.labels(status_class).inc()
        self.latency.observe(seconds)

    def record_usage(self, usage: dict):
        for key, counter in (("prompt_tokens", self.prompt_tokens), ("completion_tokens", self.completion_tokens)):
            value = usage.get(key)
            if type(value) is int and value >= 0:
                counter.inc(value)


class ChatMetricsMiddleware:
    """Measure POST /chat, including validation failures and unhandled errors."""

    def __init__(self, app, metrics: LLMMetrics):
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/chat" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        start = time.perf_counter()
        status = 500

        async def observe_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, observe_send)
        finally:
            self.metrics.record_request(status, time.perf_counter() - start)
