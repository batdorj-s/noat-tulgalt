"""Excel экспортын unit tests — balance sheet И-баримт багана, header style, risk_score."""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openpyxl import load_workbook  # noqa: E402

from engine.exporter import build_report_xlsx  # noqa: E402
from engine.matcher import RowResult  # noqa: E402


def _load(xlsx: bytes, sheet: str):
    wb = load_workbook(io.BytesIO(xlsx))
    return wb[sheet]


def test_balance_sheet_writes_ebarimt_column():
    """Regression: балансын хүснэгтэд И-баримтын дүн бичигдэнэ (C багана).

    Хуучин: И-баримт багана үргэлж хоосон "" байсан.
    """
    balance = {
        "internal_total": 1000.0, "internal_matched": 800.0, "internal_remaining": 200.0,
        "ebarimt_total": 900.0, "ebarimt_matched": 700.0, "ebarimt_remaining": 200.0,
    }
    ws = _load(build_report_xlsx([], [], {}, {}, balance, []), "Нийгтлэн тайлан")
    # row2 = Нийт, row3 = Таарсан, row4 = Үлдсэн зөрүү
    assert ws.cell(row=2, column=3).value == 900.0
    assert ws.cell(row=3, column=3).value == 700.0
    assert ws.cell(row=4, column=3).value == 200.0


def test_balance_customer_header_styled():
    """Regression: header fill нь харилцагчийн header (мөр 6)-д өгөгдөнө.

    Хуучин _style_header(ws2, 6) нь мөр 1 (баланс header)-ыг буддаг байсан тул
    харилцагчийн header будаггүй үлддэг байсан.
    """
    ws = _load(build_report_xlsx([], [], {}, {}, {}, []), "Нийгтлэн тайлан")
    assert ws.cell(row=6, column=1).fill.start_color.rgb == "001F4E79"


def test_detail_risk_score_column():
    """Regression: 'Эрсдэлийн оноо' баганад бодит оноо бичигдэнэ.

    main.py-ийн урсгал: res.risk_score = rs (динамик assign) → to_dict() →
    build_report_xlsx. Хуучин to_dict() нь risk_score-г оруулдаггүй байсан тул
    export-ын багана үргэлж 0 байсан.
    """
    res = RowResult(0, "internal", category="needs_review", match_stage="exact",
                    delta_amount=10.0, delta_days=1)
    res.risk_score = 7.5  # main.py _build_result-ын динамик assign-ыг дуурайна
    internal_rows = [{
        "row_id": 0, "doc_id": None, "registry": "REG1", "date": "2025-01-01",
        "amount": 1000.0, "vat": 100.0, "company_name": "А ХХК", "tax_type": "Энгийн",
        "source": "internal",
    }]
    ws = _load(
        build_report_xlsx(internal_rows, [], {0: res.to_dict()}, {}, {}, []),
        "Тулгалтын үр дүн",
    )
    # header: 14=Зөрүү өдөр, 15=Эрсдэлийн оноо
    assert ws.cell(row=2, column=15).value == 7.5


def test_aggregate_note_shows_member_ids():
    """Regression: нийгтлэн матчийн note-д combo-ийн мөрийн id харагдана.

    matched_with нь зөвхөн сүүлийн гишүүний id-г агуулдаг тул аудит хийхэд
    'аль мөрүүд нийлбэрлэгдсэн' гэдгийг matched_group-аар харуулна.
    """
    res = RowResult(46, "internal", category="aggregate_matched", match_stage="aggregate",
                    delta_amount=0.0, delta_days=0,
                    note="Нийгтлэн: 2 мөрийн нийлбэр = 1,424,128.00₮")
    res.matched_group = [17, 18]
    internal_rows = [{
        "row_id": 46, "doc_id": None, "registry": "Голомтбанк", "date": "2025-01-15",
        "amount": 1424128.0, "vat": 0.0, "company_name": "Голомтбанк", "tax_type": "Энгийн",
        "source": "internal",
    }]
    ws = _load(
        build_report_xlsx(internal_rows, [], {46: res.to_dict()}, {}, {}, []),
        "Тулгалтын үр дүн",
    )
    note = str(ws.cell(row=2, column=16).value)  # 16 = Тайлбар
    assert "мөр: 17, 18" in note
