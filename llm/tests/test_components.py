"""Check retrieval and upstream response validation."""

import httpx
import pytest

from llm.ollama_client import OllamaClient, OllamaError
from llm.rag import Document, load_documents, retrieve


def test_knowledge_file_and_retrieval():
    docs = load_documents()
    assert len(docs) >= 3
    results = retrieve("monthly_charges contract internet_service", docs, limit=1)
    assert len(results) == 1
    assert results[0].title == "Prediction inputs"


def test_retrieval_is_bounded_and_deterministic():
    docs = [Document("b", "risk", "risk score"), Document("a", "risk", "risk score")]
    assert [doc.id for doc in retrieve("risk", docs, limit=1)] == ["a"]
    assert retrieve("unrelatedword", docs) == []


def test_arabic_churn_question_retrieves_knowledge():
    results = retrieve("ما هو معدل تسرب العملاء؟", load_documents())
    assert results
    assert results[0].title == "Customer churn"


@pytest.mark.parametrize("body", [{}, {"message": {}}, {"message": {"content": ""}}, {"message": {"content": 42}}])
def test_malformed_ollama_responses_are_rejected(body):
    client = OllamaClient(
        "http://ollama.test", "selected-model", transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body))
    )
    with pytest.raises(OllamaError):
        client.chat([{"role": "user", "content": "hello"}])


def test_connection_error_is_reported_without_leaking_details():
    def fail(req):
        raise httpx.ConnectError("private connection detail", request=req)

    client = OllamaClient("http://ollama.test", "selected-model", transport=httpx.MockTransport(fail))
    with pytest.raises(OllamaError, match="^Ollama request failed$"):
        client.chat([{"role": "user", "content": "hello"}])
