"""AI модулын unit tests — Groq API, rule-based fallback, эрсдэл, ангилал."""
import json
import os
import sys
import urllib.error
import urllib.request

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import warnings

warnings.filterwarnings("ignore", module="openpyxl")

from ai.modules import (
    GROQ_API_URL,
    ai_available,
    ai_explainer,
    ai_fuzzy_match,
    auto_tag,
    risk_scorer,
)

ROW = {
    "company_name": "Туушин ХХК",
    "date": "2025-01-15",
    "amount": 100000,
    "registry": "5811651",
}


def test_ai_available_false_without_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert ai_available() is False


def test_ai_available_true_with_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    assert ai_available() is True


def test_explainer_uses_rule_based_without_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    out = ai_explainer(ROW, "missing_in_internal", "")
    assert out["source"] == "rule_based"
    assert "бүртгэл" in out["explanation"]
    assert out["suggested_action"]


def test_explainer_falls_back_when_api_raises(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")

    def boom(*a, **k):
        raise urllib.error.URLError("network down")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    out = ai_explainer(ROW, "missing_in_ebarimt", "")
    assert out["source"] == "rule_based"
    assert "И-баримт" in out["explanation"]


class FakeResponse:
    def __init__(self, payload: bytes):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self) -> bytes:
        return self._payload


def test_call_groq_url_auth_and_parse(monkeypatch):
    from ai.modules import _call_groq, GROQ_MODEL

    monkeypatch.setenv("GROQ_API_KEY", "gsk-secret")
    captured: dict = {}

    def fake_urlopen(req, timeout=30):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode())
        return FakeResponse(
            json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": '{"explanation": "Тайлбар", '
                                '"suggested_action": "Үйлдэл", "confidence": 0.9}'
                            }
                        }
                    ]
                }
            ).encode()
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    out = _call_groq(ROW, "needs_review", "зөрүү")

    assert captured["url"] == GROQ_API_URL
    assert captured["auth"] == "Bearer gsk-secret"
    assert captured["body"]["model"] == GROQ_MODEL
    assert captured["body"]["messages"][0]["role"] == "user"
    assert "НӨАТ" in captured["body"]["messages"][0]["content"]
    assert out["source"] == "groq"
    assert out["explanation"] == "Тайлбар"
    assert out["confidence"] == 0.9


def test_exec_groq_without_key_raises(monkeypatch):
    from ai.modules import _call_groq

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        _call_groq(ROW, "needs_review", "")


def test_risk_score_matched_is_zero():
    assert risk_scorer(ROW, "matched", "exact", 0.0) == 0.0


def test_risk_score_missing_large_amount_is_high():
    row = {**ROW, "amount": 5_000_000}
    score = risk_scorer(row, "missing_in_internal", "none", 0.0)
    assert 50 <= score <= 100


def test_risk_score_ai_suggested_baseline():
    assert risk_scorer(ROW, "ai_suggested", "ai_fuzzy", 0.0) >= 20.0


def test_auto_tag_category_amount_and_month():
    row = {"company_name": "x", "amount": 2_000_000, "date": "2025-01-01"}
    tags = auto_tag(row, "missing_in_ebarimt", "exact")
    assert "дутуу бүртгэл" in tags
    assert "том гүйлгээ" in tags
    assert "сарын эхний өдөр" in tags


def test_fuzzy_match_finds_identical_name():
    ints = [{"row_id": 1, "company_name": "Туушин ХХК"}]
    ebs = [{"row_id": 10, "company_name": "Туушин ХХК"}]
    out = ai_fuzzy_match(ints, ebs)
    assert len(out) == 1
    assert out[0]["ebarimt_id"] == 10
    assert out[0]["confidence"] > 0.9


def test_fuzzy_match_dedups_shared_ebarimt():
    ints = [
        {"row_id": 1, "company_name": "Ааа ХХК"},
        {"row_id": 2, "company_name": "Ааа ХХК"},
    ]
    ebs = [{"row_id": 10, "company_name": "Ааа ХХК"}]
    out = ai_fuzzy_match(ints, ebs)
    assert len(out) == 1
    assert out[0]["internal_id"] in (1, 2)
