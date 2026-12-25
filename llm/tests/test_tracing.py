"""Tracing tests use an in-memory backend and mocked HTTP services."""

import asyncio
import json
from contextlib import contextmanager

import httpx
import pytest

from llm.app import create_app
from llm.ollama_client import OllamaClient, response_usage
from llm.tools import ChurnTool
from llm.tracing import Tracer


class FakeSpan:
    def __init__(self, name, span_type, parent, fail_updates=False):
        self.name = name
        self.span_type = span_type
        self.parent = parent
        self.inputs = None
        self.outputs = None
        self.status = None
        self.fail_updates = fail_updates

    def set_inputs(self, value):
        if self.fail_updates:
            raise RuntimeError("sensitive telemetry failure")
        self.inputs = value

    def set_outputs(self, value):
        if self.fail_updates:
            raise RuntimeError("sensitive telemetry failure")
        self.outputs = value

    def set_status(self, value):
        self.status = value


class FakeBackend:
    def __init__(self, fail_start=False, fail_updates=False, fail_finish=False):
        self.spans = []
        self.stack = []
        self.fail_start = fail_start
        self.fail_updates = fail_updates
        self.fail_finish = fail_finish

    @contextmanager
    def start_span(self, name, span_type):
        if self.fail_start:
            raise RuntimeError("sensitive telemetry failure")
        span = FakeSpan(name, span_type, self.stack[-1].name if self.stack else None, self.fail_updates)
        self.spans.append(span)
        self.stack.append(span)
        try:
            yield span
        finally:
            self.stack.pop()
            if self.fail_finish:
                raise RuntimeError("sensitive telemetry failure")


def send_chat(tracer, model_status=200):
    def ollama_handler(_):
        return httpx.Response(
            model_status,
            json={
                "message": {"content": "An answer"},
                "prompt_eval_count": 17,
                "eval_count": 4,
                "total_duration": 250000000,
            },
        )

    model = OllamaClient("http://ollama.test", "qwen3:1.7b", transport=httpx.MockTransport(ollama_handler))
    tool = ChurnTool(
        "http://churn.test",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"churn_probability": 0.8, "model_version": "v"})),
    )
    app = create_app(model, tool, tracer)

    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.post(
                "/chat",
                json={
                    "message": "Private customer question",
                    "customer": {
                        "tenure_months": 5,
                        "monthly_charges": 89.9,
                        "contract": "month-to-month",
                        "internet_service": "fiber",
                        "support_calls": 3,
                    },
                },
            )

    return asyncio.run(send())


def test_spans_are_nested_and_do_not_capture_private_data():
    backend = FakeBackend()
    response = send_chat(Tracer(enabled=True, backend=backend))
    assert response.status_code == 200
    assert [span.name for span in backend.spans] == ["agent.request", "rag.retrieve", "churn.predict", "ollama.generate"]
    assert [span.parent for span in backend.spans] == [None, "agent.request", "agent.request", "agent.request"]
    assert [span.span_type for span in backend.spans] == ["CHAIN", "RETRIEVER", "TOOL", "LLM"]
    assert backend.spans[-1].outputs == {
        "answer_chars": 9, "prompt_tokens": 17, "completion_tokens": 4, "total_duration_ms": 250.0
    }
    captured = json.dumps([vars(span) for span in backend.spans])
    for private in ("Private customer question", "An answer", "monthly_charges", "89.9", "0.8", "month-to-month"):
        assert private not in captured


@pytest.mark.parametrize("failure", ["fail_start", "fail_updates", "fail_finish"])
def test_telemetry_failures_do_not_break_chat(failure):
    backend = FakeBackend(**{failure: True})
    assert send_chat(Tracer(enabled=True, backend=backend)).status_code == 200


def test_disabled_tracing_never_calls_backend():
    backend = FakeBackend(fail_start=True)
    assert send_chat(Tracer(enabled=False, backend=backend)).status_code == 200
    assert backend.spans == []


def test_application_error_marks_spans_without_logging_exception():
    backend = FakeBackend()
    assert send_chat(Tracer(enabled=True, backend=backend), model_status=503).status_code == 502
    assert backend.spans[0].status == "ERROR"
    assert backend.spans[-1].status == "ERROR"
    assert "Private customer question" not in json.dumps([vars(span) for span in backend.spans])


def test_usage_ignores_invalid_or_missing_counts():
    assert response_usage({"prompt_eval_count": True, "eval_count": -1, "total_duration": "bad"}) == {}
