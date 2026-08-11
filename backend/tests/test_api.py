"""API-н интеграц тест: reconcile → status → result → export цуврал.

UploadFile-г background thread-д унших ("I/O operation on closed file") bug-ийн
регресс шалгалтыг багтаана.
"""
import os
import time
import sys
from collections import Counter

import pytest

sys.path.insert(0, os.path.dirname(__file__) + "/..")

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
INTERNAL_FILE = os.path.join(FIXTURES, "NUAT.xlsx")
EBARIMT_FILE = os.path.join(FIXTURES, "EBARIMT_export.xlsx")

client = TestClient(app)


@pytest.fixture()
def job_id():
    with open(INTERNAL_FILE, "rb") as f_int, open(EBARIMT_FILE, "rb") as f_eb:
        resp = client.post(
            "/api/v1/reconcile",
            files={
                "internal_file": ("NUAT.xlsx", f_int, "application/octet-stream"),
                "ebarimt_file": ("EBARIMT_export.xlsx", f_eb, "application/octet-stream"),
            },
            data={"tolerance_amount": "5", "tolerance_days": "1", "enable_ai_matching": "false"},
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "processing"
    assert body["job_id"]
    return body["job_id"]


@pytest.fixture()
def job_id_date_filtered():
    """2025-01-10 → 2025-01-31 хугацаатай reconcile job."""
    with open(INTERNAL_FILE, "rb") as f_int, open(EBARIMT_FILE, "rb") as f_eb:
        resp = client.post(
            "/api/v1/reconcile",
            files={
                "internal_file": ("NUAT.xlsx", f_int, "application/octet-stream"),
                "ebarimt_file": ("EBARIMT_export.xlsx", f_eb, "application/octet-stream"),
            },
            data={
                "tolerance_amount": "5", "tolerance_days": "1", "enable_ai_matching": "false",
                "date_from": "2025-01-10", "date_to": "2025-01-31",
            },
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "processing"
    assert body["job_id"]
    return body["job_id"]


def _wait_result(jid: str, timeout: float = 120.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/v1/result/{jid}")
        assert resp.status_code == 200
        body = resp.json()
        if body["status"] == "success":
            return body
        if body["status"] == "error":
            pytest.fail(f"Job failed: {body}")
        time.sleep(1.0)
    pytest.fail("Job timeout")


def test_full_reconcile_flow(job_id):
    result = _wait_result(job_id)
    summary = result["summary"]
    assert summary["total_matched_count"] >= 0
    assert summary["needs_review_count"] >= 0
    assert len(result["data"]["items"]) > 0
    assert result["balance"]["internal_total"] > 0
    assert "customer_comparison" in result["aggregate"]
    assert "vat_return" in result["aggregate"]
    assert "months" in result["aggregate"]["internal"]


def test_items_no_duplicates_and_counts_consistent(job_id):
    """Regression: items-д (source, row_id) давхардал байхгүй, 'missing' ангиллууд summary-тай яг таарах ёстой.

    Жич: summary нь MATCHED/needs_review-г зөвхөн internal side-ээс тоолдог
    (matcher._compute_summary), харин items-д матчны хоёр талын мөр багтдаг тул
    эдгээрээр харьцуулдаггүй — 'Дотоодод байхгүй' (EB side) гэх сануулсан bug-ийн
    ангилал нь 1:1 таарч байхыг баталгаажуулна.
    """
    result = _wait_result(job_id)
    items = result["data"]["items"]
    summary = result["summary"]

    keys = [(it["source"], it["row_id"]) for it in items]
    assert len(keys) == len(set(keys)), f"Давхар (source, row_id) мөр илэрлээ: {len(keys) - len(set(keys))}"

    cats = Counter(it["category"] for it in items)
    assert cats["missing_in_internal"] == summary["missing_in_internal_count"]
    assert cats["missing_in_ebarimt"] == summary["missing_in_ebarimt_count"]
    assert sum(cats.values()) == len(items)


def test_items_source_is_side(job_id):
    """Regression: items-ийн 'source' нь талын утга байх ёстой.

    Хуучин код: {**res.to_dict(), **row} spread-д row['source']
    ('Хаанаас үүссэн' багана: ПОС/ИБАРИМТ, дотоодод None) нь res-ийн
    source-ыг дарж талын мэдээлэл алдагддаг байсан.
    """
    result = _wait_result(job_id)
    items = result["data"]["items"]
    assert items
    sides = {it["source"] for it in items}
    assert sides <= {"internal", "ebarimt"}, f"source талын утга биш: {sides}"
    assert "internal" in sides and "ebarimt" in sides, f"хоёр тал хоёулаа байх ёстой: {sides}"


def test_date_filtered_aggregates_match_balance(job_id_date_filtered):
    """Regression: огнооны шүүлттэй үед aggregate months == balance (ижил өгөгдөл).

    Хуучин код: balance нь шүүсэн мөрүүдээр, monthly_summary нь бүтэн файлаар
    (587 мөр, Jan-Mar) бодогддог байсан — хугацааны шүүлт өгөхөд тэнцвэргүй байсан.
    """
    result = _wait_result(job_id_date_filtered)
    months_total = round(
        sum(m["total"] for m in result["aggregate"]["internal"]["months"]), 2
    )
    assert months_total == round(result["balance"]["internal_total"], 2)


def test_status_reports_progress(job_id):
    resp = client.get(f"/api/v1/status/{job_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in {"queued", "processing", "done"}


def test_export_excel(job_id):
    _wait_result(job_id)
    resp = client.post("/api/v1/export", data={"job_id": job_id})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert resp.content[:2] == b"PK"


def test_ai_explain_degrades_gracefully(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    resp = client.post(
        "/api/v1/ai/explain",
        json={
            "record": {
                "company_name": "Тест ХХК",
                "date": "2025-01-15",
                "amount": 100000,
                "registry": "УБ20250101",
                "category": "needs_review",
                "match_stage": "ddtd_exact",
                "note": "",
            }
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "explanation" in body
    assert "suggested_action" in body


def test_missing_job_returns_404():
    resp = client.get("/api/v1/result/nonexistent")
    assert resp.status_code == 404
    assert resp.json()["detail"]["error_code"] == "JOB_NOT_FOUND"


def test_rejects_invalid_file_format():
    resp = client.post(
        "/api/v1/reconcile",
        files={
            "internal_file": ("bad.txt", b"hello", "text/plain"),
            "ebarimt_file": ("EBARIMT_export.xlsx", open(EBARIMT_FILE, "rb"), "application/octet-stream"),
        },
    )
    assert resp.status_code == 400
    assert resp.json()["detail"]["error_code"] == "INVALID_FILE_FORMAT"
