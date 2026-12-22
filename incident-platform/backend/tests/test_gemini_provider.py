import json
from uuid import uuid4

import httpx
import pytest

from app.core.config import Settings
from app.investigation.gemini import generate


def test_gemini_fixed_endpoint_validates_references(monkeypatch):
    evidence = str(uuid4())
    output = {"hypotheses": [{"category": "capacity", "evidence_ids": [evidence], "explanation": "Observation"}], "diagnosis_explanation": "Inconclusive"}
    original = httpx.Client
    def fake(*args, **kwargs):
        def handler(request):
            assert request.url.host == "generativelanguage.googleapis.com"
            assert request.url.path == "/v1beta/models/test-model:generateContent"
            assert "test-key" not in str(request.url)
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(output)}]}}]})
        return original(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(httpx, "Client", fake)
    settings = Settings(_env_file=None, llm_provider="gemini", gemini_api_key="test-key", gemini_model="test-model")
    hypotheses = [{"category": "capacity", "supporting_evidence_ids": [evidence]}]
    advisory = generate(settings, hypotheses, "inconclusive")
    assert advisory["hypotheses"][0]["evidence_ids"] == [evidence]
    assert advisory["diagnosis_explanation"] == "Deterministic evaluation is inconclusive."
    assert advisory["hypotheses"][0]["claim_type"] == "candidate"
    output["hypotheses"][0]["evidence_ids"] = [str(uuid4())]
    assert generate(settings, hypotheses, "inconclusive") is None
    output["hypotheses"][0]["category"] = "availability"
    assert generate(settings, hypotheses, "inconclusive") is None


@pytest.mark.parametrize("mode", ["missing", "timeout", "rate", "failure", "malformed"])
def test_gemini_failures_fall_back(monkeypatch, mode):
    settings = Settings(_env_file=None, llm_provider="gemini", gemini_api_key=None if mode == "missing" else "test-key", gemini_model="test-model")
    original = httpx.Client
    def handler(_):
        if mode == "timeout":
            raise httpx.ReadTimeout("timeout")
        return httpx.Response({"rate": 429, "failure": 500, "malformed": 200}.get(mode, 200), text="not-json")
    monkeypatch.setattr(httpx, "Client", lambda *a, **k: original(transport=httpx.MockTransport(handler)))
    assert generate(settings, [], "inconclusive") is None


def test_empty_model_is_safe_when_provider_disabled():
    assert Settings(_env_file=None, gemini_model="").gemini_model == ""
