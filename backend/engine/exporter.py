"""Excel экспорт: битүү будагтай үр дүн + Consolidated summary хуудас."""
from __future__ import annotations

import io
from typing import Any, Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
GREEN_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
YELLOW_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
ORANGE_FILL = PatternFill(start_color="F8CBAD", end_color="F8CBAD", fill_type="solid")

CATEGORY_FILL = {
    "matched": GREEN_FILL,
    "aggregate_matched": GREEN_FILL,
    "ai_suggested": ORANGE_FILL,
    "needs_review": RED_FILL,
    "missing_in_ebarimt": YELLOW_FILL,
    "missing_in_internal": YELLOW_FILL,
}


def _style_header(ws, ncols: int, row: int = 1):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        ws.column_dimensions[get_column_letter(c)].width = 24


def build_report_xlsx(
    internal_rows: List[Dict[str, Any]],
    ebarimt_rows: List[Dict[str, Any]],
    internal_results: Dict[int, Dict[str, Any]],
    ebarimt_results: Dict[int, Dict[str, Any]],
    balance: Dict[str, Any],
    customer_compare: List[Dict[str, Any]],
) -> bytes:
    """Мөр-түвшний үр дүн + нийгтлэн тайлан агуулсан Excel буцаана."""
    wb = Workbook()

    # ---- Хуудас 1: Үр дүн (нийтлэг) ----
    ws = wb.active
    ws.title = "Тулгалтын үр дүн"
    ws.append(
        [
            "Тал", "Мөр ID", "ДДТД", "Регистр", "Огноо", "Харилцагчийн нэр",
            "Дүн", "НӨАТ", "Татварын төрөл", "Статус", "Тохирол", "Хаанаас",
            "Зөрүү дүн", "Зөрүү өдөр", "Эрсдэлийн оноо", "Тайлбар", "Tag",
        ]
    )
    _style_header(ws, 17)

    def append_row(ws, source: str, r: Dict[str, Any], res: Dict[str, Any]):
        fill = CATEGORY_FILL.get(res["category"], None)
        note = res.get("note") or ""
        group = res.get("matched_group") or []
        if group:
            note += f" (мөр: {', '.join(str(i) for i in group)})"
        ws.append(
            [
                source, r["row_id"], r.get("doc_id") or "", r.get("registry") or "",
                r.get("date") or "", r.get("company_name") or "",
                r.get("amount") or 0, r.get("vat") or 0, r.get("tax_type") or "",
                res["category"], res.get("match_stage") or "", r.get("source") or "",
                res.get("delta_amount") or 0, res.get("delta_days") or 0,
                res.get("risk_score") or 0, note, ", ".join(res.get("tags") or []),
            ]
        )
        last_row = ws.max_row
        if fill:
            for c in range(1, 18):
                ws.cell(row=last_row, column=c).fill = fill

    for r in internal_rows:
        if r["row_id"] in internal_results:
            append_row(ws, "Дотоод", r, internal_results[r["row_id"]])
    for r in ebarimt_rows:
        if r["row_id"] in ebarimt_results:
            append_row(ws, "И-баримт", r, ebarimt_results[r["row_id"]])

    ws.freeze_panes = "A2"

    # ---- Хуудас 2: Нийгтлэн тайлан ----
    ws2 = wb.create_sheet("Нийгтлэн тайлан")
    ws2.append(["Нийт дүнгийн тэнцвэр", "Дотоод", "И-баримт"])
    for key, label in (
        ("internal_total", "Нийт"),
        ("internal_matched", "Таарсан"),
        ("internal_remaining", "Үлдсэн зөрүү"),
    ):
        eb_key = "ebarimt" + key[len("internal"):]
        ws2.append([label, balance.get(key, 0), balance.get(eb_key, 0)])
    ws2.append([])
    ws2.append(
        [
            "Харилцагчийн нэр", "Дотоод мөр", "Дотоод дүн",
            "И-баримт мөр", "И-баримт дүн", "Зөрүү",
        ]
    )
    _style_header(ws2, 3)
    _style_header(ws2, 6, row=6)
    for c in customer_compare:
        ws2.append(
            [
                c["company_name"], c["internal_count"], c["internal_total"],
                c["ebarimt_count"], c["ebarimt_total"], c["diff"],
            ]
        )

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()