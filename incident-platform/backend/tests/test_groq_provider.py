from uuid import uuid4
import httpx
import pytest
from app.core.config import Settings
from app.investigation.groq import generate


def test_groq_validates_evidence_and_preserves_deterministic_status(monkeypatch):
    evidence = str(uuid4())
    settings = Settings(_env_file=None, llm_provider="groq", groq_api_key="test-key", groq_model="test-model")
    original = httpx.Client
    payload = {"hypotheses": [{"category": "capacity", "evidence_ids": [evidence], "explanation": "Observed evidence"}], "diagnosis_explanation": "Inconclusive"}
    def mock_client(*args, **kwargs):
        def handler(request):
            assert request.url.host == "api.groq.com"
            return httpx.Response(200, json={"choices": [{"message": {"content": __import__('json').dumps(payload)}}]})
        return original(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(httpx, "Client", mock_client)
    hypotheses = [{"category": "capacity", "supporting_evidence_ids": [evidence]}]
    assert generate(settings, hypotheses, "inconclusive")["hypotheses"][0]["evidence_ids"] == [evidence]
    payload["hypotheses"][0]["evidence_ids"] = [str(uuid4())]
    assert generate(settings, hypotheses, "inconclusive") is None


@pytest.mark.parametrize("status", [429, 500])
def test_groq_failure_falls_back(monkeypatch, status):
    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda *a, **kw: original(transport=httpx.MockTransport(lambda _: httpx.Response(status))))
    settings = Settings(_env_file=None, llm_provider="groq", groq_api_key="test-key", groq_model="test-model")
    assert generate(settings, [], "inconclusive") is None


def test_groq_missing_credentials_timeout_and_malformed_response_fall_back(monkeypatch):
    assert generate(Settings(_env_file=None, llm_provider="groq", groq_model="test-model", groq_api_key=None), [], "inconclusive") is None
    original = httpx.Client
    def timeout(_):
        raise httpx.ReadTimeout("timeout")
    monkeypatch.setattr(httpx, "Client", lambda *a, **kw: original(transport=httpx.MockTransport(timeout)))
    settings = Settings(_env_file=None, llm_provider="groq", groq_api_key="test-key", groq_model="test-model")
    assert generate(settings, [], "inconclusive") is None
    monkeypatch.setattr(httpx, "Client", lambda *a, **kw: original(transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]}))))
    assert generate(settings, [], "inconclusive") is None
