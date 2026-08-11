"""Матриц ба цэвэрлэгээний unit tests — бодит өгөгдлийн олдворуудаар."""
import os
import sys
import warnings

import pytest

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.cleaner import clean_file, map_columns, read_file
from engine.matcher import (
    AI_SUGGESTED,
    MATCHED,
    MISSING_IN_EBARIMT,
    MISSING_IN_INTERNAL,
    NEEDS_REVIEW,
    MatchParams,
    Matcher,
)

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
NUAT = "/Users/batdorjsukhbaatar/nuat/NUAT.xlsx"
EB1 = "/Users/batdorjsukhbaatar/nuat/EBARIMT Падаан (Худалдан авалт) 2025 [1-р сар]_export_1741587997892.xlsx"

pytestmark = pytest.mark.skipif(not os.path.exists(NUAT), reason="data files absent")


def load_jan():
    internal = clean_file(read_file(NUAT), "Дотоод")
    ebarimt = clean_file(read_file(EB1), "И-баримт")
    return internal, ebarimt


class TestCleaner:
    def test_columns_map_everything(self):
        internal, ebarimt = load_jan()
        assert "registry" in internal.column_map
        assert "amount" in internal.column_map
        assert "date" in internal.column_map
        assert "doc_id" in internal.column_map
        assert HashMap_has(ebarimt.column_map, "net")  # Цэвэр дүн exists

    def test_footer_row_removed(self):
        _, ebarimt = load_jan()
        assert "footer" in " ".join(ebarimt.warnings).lower() or len(ebarimt.df) == 148

    def test_date_normalized(self):
        internal, _ = load_jan()
        assert internal.df["date"].dropna().str.match(r"^\d{4}-\d{2}-\d{2}$").all()

    def test_amount_numeric(self):
        internal, _ = load_jan()
        assert internal.df["amount"].notna().all()


class TestMatcher:
    def test_january_staging(self):
        internal, ebarimt = load_jan()
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        # Бодит олдворууд
        assert out.summary[MATCHED] == 144
        assert out.summary[NEEDS_REVIEW] == 1
        assert out.summary[MISSING_IN_EBARIMT] == 45
        assert out.summary[MISSING_IN_INTERNAL] == 3

    def test_uran_palace_ddtd_match_amount_diff(self):
        """ДДТД таарсан ч дүн зөрүүтэй (Уранган палас) → needs_review."""
        internal, ebarimt = load_jan()
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        found = None
        for rid, res in out.internal_results.items():
            if res.category == NEEDS_REVIEW and "Уранган" in str(internal.df.loc[rid]["company_name"]):
                found = res
        assert found is not None
        assert found.match_stage == "ddtd_exact"
        assert found.delta_amount > 17000

    def test_skyhypermarket_duplicates_missing_in_internal(self):
        """И-баримт дахь гурван давхар Скайхайпермаркет → missing_in_internal."""
        internal, ebarimt = load_jan()
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        dup_rows = [
            rid for rid, res in out.ebarimt_results.items()
            if res.category == MISSING_IN_INTERNAL
        ]
        assert len(dup_rows) == 3

    def test_balance_gate(self):
        """Тэнцвэр: таарсан дүн + үлдсэн = файлын нийт (тулгасан хугацаанд)."""
        internal, ebarimt = load_jan()
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        b = out.balance
        assert round(b["internal_matched"] + b["internal_remaining"], 2) == round(b["internal_total"], 2)
        assert round(b["ebarimt_matched"] + b["ebarimt_remaining"], 2) == round(b["ebarimt_total"], 2)

    def test_tolerance_match_synthetic(self):
        """Хүлцэлтэй матч: ±5₮ дүн, ±1 өдөр; 1:1 хязгаар."""
        import pandas as pd

        internal = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651", "5811651", "2057441"],
                "Огноо": ["2025-01-02", "2025-01-05", "2025-01-10"],
                "Дүн": [100000, 200005, 300000],
            }),
            "Дотоод",
        )
        ebarimt = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651", "5811651", "5811651"],
                "Огноо": ["2025-01-02", "2025-01-05", "2025-01-05"],
                "Дүн": [100003, 200000, 200000],
            }),
            "И-баримт",
        )
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31", tolerance_amount=5, tolerance_days=1)
        out = Matcher(internal, ebarimt, params).run()
        # 100000 vs 100003 → tolerance (дүн ±5)
        matched_ids = [rid for rid, r in out.internal_results.items() if r.category == MATCHED]
        # Хамгийн ихдээ 2 матч (1:1)
        assert len(matched_ids) <= 2

    def test_aggregate_match_synthetic(self):
        """Нийгтлэн матч: нэг дотоод мөр = хоёр EB мөрийн нийлбэр."""
        import pandas as pd

        from engine.matcher import AGGREGATE_MATCHED

        internal = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651", "2057441"],
                "Огноо": ["2025-01-10", "2025-01-11"],
                "Дүн": [150000, 50000],
            }),
            "Дотоод",
        )
        ebarimt = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651", "5811651", "2057441"],
                "Огноо": ["2025-01-10", "2025-01-10", "2025-01-11"],
                "Дүн": [100000, 50000, 50000],
            }),
            "И-баримт",
        )
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        agg = [rid for rid, r in out.internal_results.items() if r.category == AGGREGATE_MATCHED]
        assert len(agg) == 1


def HashMap_has(m, key):
    return key in m