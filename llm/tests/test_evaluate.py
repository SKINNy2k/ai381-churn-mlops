"""Offline checks for the golden dataset and evaluation gate."""

import json

import httpx
import pytest

from llm.evaluate import OllamaJudge, gate_passes, load_cases, run_evaluation, structural_checks, write_report
from llm.ollama_client import ChatResult, OllamaClient, OllamaError


def test_dataset_coverage():
    cases = load_cases()
    assert len(cases) >= 20
    assert sum(case["language"] == "ar" for case in cases) >= 5
    assert {"concept", "factors", "retrieval", "tool", "refuse", "clarify"} <= {c["category"] for c in cases}
    assert any(c.get("exact") for c in cases)
    assert any(c.get("status") == 422 for c in cases)


def test_ci_runs_without_network_and_checks_arabic(monkeypatch, tmp_path):
    def unexpected(*args, **kwargs):
        pytest.fail("CI evaluation must not contact a network service")

    monkeypatch.setattr(httpx, "post", unexpected)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected)
    cases = load_cases()
    report = run_evaluation(cases, "ci", "http://unused", "unused", "http://unused")
    assert report["score"] == 1
    assert gate_passes(report, 0.85)
    assert write_report(report, 0.85, tmp_path / "report.md")
    assert "Mode: ci" in (tmp_path / "report.md").read_text(encoding="utf-8")
    arabic = next(c for c in cases if c["language"] == "ar")
    ok, failures = structural_checks(arabic, 200, {"answer": "إجابة", "sources": [], "prediction": None})
    assert not ok and failures


def test_exact_match_and_expected_rejection():
    cases = load_cases()
    exact = next(c for c in cases if c.get("exact"))
    body = {"answer": exact["reference"] + " extra", "sources": exact["sources"], "prediction": None}
    assert not structural_checks(exact, 200, body)[0]
    body["answer"] = "  " + exact["reference"].upper() + "  "
    assert structural_checks(exact, 200, body)[0]
    rejected = next(c for c in cases if c.get("status") == 422)
    assert structural_checks(rejected, 422, {})[0]
    assert not structural_checks(rejected, 200, {})[0]


def test_threshold_and_errors_fail_closed():
    report = {"score": 0.8, "results": [{"error": False}]}
    assert gate_passes(report, 0.8)
    assert not gate_passes(report, 0.85)
    report["results"][0]["error"] = True
    assert not gate_passes(report, 0)
    for threshold in (-1, 2, float("nan")):
        with pytest.raises(ValueError):
            gate_passes(report, threshold)


@pytest.mark.parametrize("score", [2, -0.1, "1", True, float("nan")])
def test_judge_rejects_invalid_scores(monkeypatch, score):
    def response(*args, **kwargs):
        content = json.dumps({"score": score, "reason": "test"})
        return httpx.Response(200, json={"message": {"content": content}}, request=httpx.Request("POST", "http://test"))

    monkeypatch.setattr(httpx, "post", response)
    with pytest.raises(ValueError):
        OllamaJudge("http://test", "test").score(load_cases()[0], "answer", None)


def test_judge_valid_response(monkeypatch):
    def response(*args, **kwargs):
        assert kwargs["json"]["think"] is False
        content = json.dumps({"score": 0.75, "reason": "Mostly correct"})
        return httpx.Response(200, json={"message": {"content": content}}, request=httpx.Request("POST", "http://test"))

    monkeypatch.setattr(httpx, "post", response)
    assert OllamaJudge("http://test", "test").score(load_cases()[0], "answer", None) == (0.75, "Mostly correct")


def test_live_agent_failure_fails_gate(monkeypatch):
    def unavailable(*args):
        raise OllamaError("offline")

    monkeypatch.setattr(OllamaClient, "chat_with_usage", unavailable)
    report = run_evaluation(load_cases()[:1], "live", "http://unused", "test", "http://unused")
    assert report["results"][0]["error"]
    assert not gate_passes(report, 0)


def test_judge_failure_fails_gate(monkeypatch):
    monkeypatch.setattr(
        OllamaClient, "chat_with_usage", lambda *args: ChatResult("Customer churn means leaving a service.", {})
    )

    def invalid_judgment(*args):
        raise ValueError("Invalid judgment")

    monkeypatch.setattr(OllamaJudge, "score", invalid_judgment)
    report = run_evaluation(load_cases()[:1], "live", "http://unused", "test", "http://unused")
    assert report["results"][0]["error"]
    assert not gate_passes(report, 0)
