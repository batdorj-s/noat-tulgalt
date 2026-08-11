"""НӨАТ Тулгалтын Систем — FastAPI application.

Endpoints:
  POST /api/v1/preview          — файл унших + validation (тулгалтын өмнөх preview)
  POST /api/v1/reconcile        — тулгалт эхлүүлэх (background job)
  GET  /api/v1/status/{job_id}  — job-ийн явц
  GET  /api/v1/result/{job_id}  — үр дүн (summary + data + AI тайлбар)
  POST /api/v1/export           — Excel татах
  POST /api/v1/ai/explain       — тодорхой мөрний AI тайлбар
"""
from __future__ import annotations

import io
import os
import tempfile
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from engine.cleaner import CleanedData, clean_file, filter_by_date_range, preview_summary, read_file
from engine.aggregator import customer_comparison, monthly_summary, vat_return_summary
from engine.exporter import build_report_xlsx
from engine.matcher import (
    AGGREGATE_MATCHED,
    AI_SUGGESTED,
    MATCHED,
    MISSING_IN_EBARIMT,
    MISSING_IN_INTERNAL,
    NEEDS_REVIEW,
    MatchParams,
    reconcile,
)
from ai import ai_available, ai_explainer, auto_tag, risk_scorer

app = FastAPI(title="НӨАТ Тулгалтын Систем", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# ---------------------------------------------------------------- job store
class Job:
    def __init__(self, job_id: str):
        self.job_id = job_id
        self.status = "queued"          # queued | processing | done | error
        self.progress = 0               # 0-100
        self.stage = ""
        self.error: Optional[Dict[str, Any]] = None
        self.internal_cleaned: Optional[CleanedData] = None
        self.ebarimt_cleaned: Optional[CleanedData] = None
        self.result: Optional[Dict[str, Any]] = None
        self.excel_bytes: Optional[bytes] = None


JOBS: Dict[str, Job] = {}
JOBS_LOCK = threading.Lock()


def _error(status: int, code: str, message: str, details: Any = None):
    body = {"status": "error", "error_code": code, "message": message}
    if details is not None:
        body["details"] = details
    raise HTTPException(status_code=status, detail=body)


# ---------------------------------------------------------------- helpers
def _clean_from_bytes(content: bytes, filename: str, label: str) -> CleanedData:
    """Upload-ийн агуулгыг цэвэрлэсэн өгөгдөл болгоно (background thread-д аюулгүй)."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in (".xlsx", ".xlsm", ".csv"):
        _error(400, "INVALID_FILE_FORMAT",
               f"{label}: зөвхөн .xlsx, .csv файл зөвшөөрнө (та {ext or '—'} илгээсэн)")
    if len(content) > MAX_FILE_SIZE:
        _error(413, "FILE_TOO_LARGE", f"{label}: файл 50MB-с их байна")
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name
    try:
        df = read_file(tmp_path)
    except Exception as exc:
        _error(422, "INVALID_FILE_CONTENT", f"{label}: файлыг уншиж чадсангүй — {exc}")
    finally:
        os.unlink(tmp_path)
    try:
        return clean_file(df, label)
    except ValueError as exc:
        _error(422, "MISSING_COLUMN", str(exc))


def _read_upload(file: UploadFile, label: str) -> CleanedData:
    content = file.file.read()
    return _clean_from_bytes(content, file.filename or "", label)


def _rows_dicts(cleaned: CleanedData) -> List[Dict[str, Any]]:
    out = []
    for _, r in cleaned.df.iterrows():
        out.append(
            {
                "row_id": int(r.name),
                "doc_id": r["doc_id"],
                "registry": r["registry"],
                "date": r["date"],
                "amount": r["amount"],
                "vat": r["vat"],
                "company_name": r["company_name"],
                "tax_type": r["tax_type"],
                "source": r["source"],
            }
        )
    return out


# ---------------------------------------------------------------- API models
class ExplainRequest(BaseModel):
    record: Dict[str, Any]
    candidates: Optional[List[Dict[str, Any]]] = []


# ---------------------------------------------------------------- POST /preview
@app.post("/api/v1/preview")
def api_preview(
    internal_file: UploadFile = File(...),
    ebarimt_file: UploadFile = File(...),
):
    internal = _read_upload(internal_file, "Дотоод бүртгэл")
    ebarimt = _read_upload(ebarimt_file, "И-баримт")
    return {
        "status": "ok",
        "files": {
            "internal": preview_summary(internal),
            "ebarimt": preview_summary(ebarimt),
        },
    }


# ---------------------------------------------------------------- POST /reconcile
@app.post("/api/v1/reconcile")
def api_reconcile(
    internal_file: UploadFile = File(...),
    ebarimt_file: UploadFile = File(...),
    tolerance_amount: float = Form(5.0),
    tolerance_days: int = Form(1),
    enable_ai_matching: bool = Form(True),
    date_from: Optional[str] = Form(None),
    date_to: Optional[str] = Form(None),
):
    job_id = uuid.uuid4().hex[:12]
    job = Job(job_id)
    with JOBS_LOCK:
        JOBS[job_id] = job

    # Upload файлыг request handler дотор уншина (background thread-д файл хаалттай байдаг)
    internal_content = internal_file.file.read()
    ebarimt_content = ebarimt_file.file.read()
    internal_name = internal_file.filename or ""
    ebarimt_name = ebarimt_file.filename or ""

    # Формат, хэмжээг эхлүүлэхэд synchronously шалгана (thread-д биш)
    for content, name, label in (
        (internal_content, internal_name, "Дотоод бүртгэл"),
        (ebarimt_content, ebarimt_name, "И-баримт"),
    ):
        ext = os.path.splitext(name)[1].lower()
        if ext not in (".xlsx", ".xlsm", ".csv"):
            _error(400, "INVALID_FILE_FORMAT",
                   f"{label}: зөвхөн .xlsx, .csv файл зөвшөөрнө (та {ext or '—'} илгээсэн)")
        if len(content) > MAX_FILE_SIZE:
            _error(413, "FILE_TOO_LARGE", f"{label}: файл 50MB-с их байна")

    def _work():
        try:
            job.status = "processing"
            job.stage = "clean"
            job.progress = 10
            internal = _clean_from_bytes(internal_content, internal_name, "Дотоод бүртгэл")
            ebarimt = _clean_from_bytes(ebarimt_content, ebarimt_name, "И-баримт")
            # Огнооны шүүлтийг нэг газар хэрэглэвэл balance, aggregate,
            # vat_return, customer_comparison, export бүгд ижил өгөгдөл ашиглана
            internal = filter_by_date_range(internal, date_from, date_to)
            ebarimt = filter_by_date_range(ebarimt, date_from, date_to)
            job.internal_cleaned = internal
            job.ebarimt_cleaned = ebarimt

            job.progress = 40
            job.stage = "matching"
            params = MatchParams(
                tolerance_amount=tolerance_amount,
                tolerance_days=tolerance_days,
                enable_ai_matching=enable_ai_matching,
                date_from=date_from or None,
                date_to=date_to or None,
            )
            output = reconcile(internal, ebarimt, params)
            job.progress = 75
            job.stage = "ai"
            job.result = _build_result(internal, ebarimt, output)
            job.progress = 100
            job.stage = "done"
            job.status = "done"

            # Excel урьдчилж бэлдэх (export хурдан байх)
            internal_rows = _rows_dicts(internal)
            ebarimt_rows = _rows_dicts(ebarimt)
            int_res = {k: v.to_dict() for k, v in output.internal_results.items()}
            eb_res = {k: v.to_dict() for k, v in output.ebarimt_results.items()}
            cust = customer_comparison(internal, ebarimt)
            job.excel_bytes = build_report_xlsx(
                internal_rows, ebarimt_rows, int_res, eb_res,
                output.balance, cust,
            )
        except HTTPException as exc:
            job.status = "error"
            job.error = exc.detail
        except Exception as exc:  # noqa: BLE001
            job.status = "error"
            job.error = {"status": "error", "error_code": "INTERNAL_ERROR", "message": str(exc)}

    threading.Thread(target=_work, daemon=True).start()
    return {"status": "processing", "job_id": job_id}


def _build_result(internal, ebarimt, output) -> Dict[str, Any]:
    """Үр дүнг AI тайлбар, эрсдэлийн оноо, customer stats-тай нэгтгэнэ."""
    # Харилцагчийн зөрүү статистик (risk scorer-д)
    cust_stats: Dict[str, Dict[str, float]] = {}
    from collections import defaultdict
    counters: Dict[str, Dict[str, float]] = defaultdict(lambda: {"count": 0.0, "mismatch": 0.0})
    for _, r in internal.df.iterrows():
        name = str(r["company_name"] or "—")
        counters[name]["count"] += 1
    for rid, res in output.internal_results.items():
        if res.category != MATCHED:
            row = internal.df.loc[rid]
            name = str(row["company_name"] or "—")
            counters[name]["mismatch"] += 1
    for k, v in counters.items():
        cust_stats[k] = {
            "count": v["count"],
            "mismatch_count": v["mismatch"],
            "mismatch_rate": round(v["mismatch"] / v["count"], 3) if v["count"] else 0.0,
        }

    # Мөрүүдийг бүтэн дататай нь цуглуулна
    internal_rows = _rows_dicts(internal)
    ebarimt_rows = _rows_dicts(ebarimt)
    int_by_id = {r["row_id"]: r for r in internal_rows}
    eb_by_id = {r["row_id"]: r for r in ebarimt_rows}

    items: List[Dict[str, Any]] = []
    for rid, res in output.internal_results.items():
        row = int_by_id[rid]
        cust = cust_stats.get(str(row["company_name"] or "—"), {})
        rs = risk_scorer(
            row, res.category, res.match_stage, res.delta_amount, cust,
        )
        res.risk_score = rs
        if res.category != MATCHED:
            tags = auto_tag(row, res.category, res.match_stage)
            res.tags = list(dict.fromkeys(res.tags + tags))
            expl = ai_explainer(row, res.category, res.note)
            res.note = expl["explanation"]
            res.ai_suggestion = expl.get("suggested_action", "")
            res.ai_confidence = expl.get("confidence", 0.0)
        items.append({**res.to_dict(), **row, "risk_score": rs})

    for rid, res in output.ebarimt_results.items():
        row = eb_by_id[rid]
        rs = risk_scorer(row, res.category, res.match_stage, res.delta_amount, cust_stats.get(str(row["company_name"] or "—"), {}))
        res.risk_score = rs
        items.append({**res.to_dict(), **row, "risk_score": rs})

    items.sort(key=lambda x: x.get("risk_score", 0), reverse=True)

    # AI санал (нийгтлэн/ai категорийн хослол өөрөө тодорхой)
    return {
        "status": "success",
        "summary": {
            "total_matched_count": output.summary[MATCHED],
            "aggregate_matched_count": output.summary[AGGREGATE_MATCHED],
            "ai_matched_count": output.summary[AI_SUGGESTED],
            "missing_in_ebarimt_count": output.summary[MISSING_IN_EBARIMT],
            "missing_in_internal_count": output.summary[MISSING_IN_INTERNAL],
            "needs_review_count": output.summary[NEEDS_REVIEW],
            "ai_available": ai_available(),
        },
        "data": {"items": items},
        "balance": output.balance,
        "aggregate": {
            "internal": monthly_summary(internal, "Дотоод бүртгэл"),
            "ebarimt": monthly_summary(ebarimt, "И-баримт"),
            "customer_comparison": customer_comparison(internal, ebarimt),
            "vat_return": vat_return_summary(
                internal, ebarimt,
                {rid: (r.category, r.delta_amount, 0) for rid, r in output.internal_results.items()},
            ),
        },
    }


# ---------------------------------------------------------------- GET /status
@app.get("/api/v1/status/{job_id}")
def api_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        _error(404, "JOB_NOT_FOUND", "job_id олдсонгүй эсвэл дууссан")
    if job.status == "error":
        return {"status": "error", **job.error}
    return {"status": job.status, "progress": job.progress, "stage": job.stage}


# ---------------------------------------------------------------- GET /result
@app.get("/api/v1/result/{job_id}")
def api_result(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        _error(404, "JOB_NOT_FOUND", "job_id олдсонгүй эсвэл дууссан")
    if job.status == "error":
        return {"status": "error", **job.error}
    if job.status != "done":
        return {
            "status": job.status,
            "progress": job.progress,
            "stage": job.stage,
            "message": "Тулгалт боловсруулагдаж байна...",
        }
    return job.result


# ---------------------------------------------------------------- POST /export
@app.post("/api/v1/export")
def api_export(job_id: str = Form(...)):
    job = JOBS.get(job_id)
    if not job:
        _error(404, "JOB_NOT_FOUND", "job_id олдсонгүй")
    if job.status != "done" or job.excel_bytes is None:
        _error(422, "JOB_NOT_READY", "Тулгалт хараахан дуусаагүй байна")
    return __import__("fastapi").responses.Response(
        content=job.excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="tulgalt_{job.job_id}.xlsx"'},
    )


# ---------------------------------------------------------------- POST /ai/explain
@app.post("/api/v1/ai/explain")
def api_ai_explain(req: ExplainRequest):
    record = req.record
    category = record.get("category", "needs_review")
    note = record.get("note", "")
    expl = ai_explainer(record, category, note)
    if not ai_available():
        expl["degraded"] = True
    return {"status": "ok", **expl}


# ---------------------------------------------------------------- GET /health
@app.get("/health")
def health():
    return {"status": "ok", "ai_available": ai_available()}