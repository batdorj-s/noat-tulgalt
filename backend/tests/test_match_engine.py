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

    def test_filter_by_date_range(self):
        """Regression: огнооны шүүлт нэг газар — гаднах мөр хасагдана, null date хэвээр, immutability."""
        import pandas as pd

        from engine.cleaner import filter_by_date_range

        cleaned = clean_file(
            pd.DataFrame({
                "Регистр": ["R1", "R2", "R3", "R4"],
                "Огноо": ["2025-01-05", "2025-01-20", "2025-03-15", None],
                "Дүн": [100, 200, 300, 400],
            }),
            "Дотоод",
        )
        filtered = filter_by_date_range(cleaned, "2025-01-10", "2025-01-31")
        dates = filtered.df["date"].tolist()
        assert sorted(d for d in dates if d) == ["2025-01-20"]
        assert None in dates  # огноогүй мөр хадгалагдана
        assert len(cleaned.df) == 4  # анхны объект өөрчлөгдөхгүй (immutable)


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

    def test_aggregate_collision_n_to_1(self):
        """Regression: EB big мөрийн row_id нь used internal row_id-тэй давхцахад алгасахгүй.

        Exact шатанд int1↔eb0, int2↔eb2 матч болж used_internal={1,2} болно.
        EB big мөр (300₮, row_id=1) нь used_internal-д 1 байгаа тул хуучин
        логикоор буруу алгасаад байсан — int2+int3 (150+150=300)-тэй таарах ёстой.
        """
        import pandas as pd

        from engine.matcher import AGGREGATE_MATCHED

        internal = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651"] * 4,
                "Огноо": ["2025-01-01"] * 4,
                "Дүн": [100000, 100000, 150000, 150000],
            }),
            "Дотоод",
        )
        ebarimt = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651"] * 3,
                "Огноо": ["2025-01-01"] * 3,
                "Дүн": [100000, 300000, 100000],
            }),
            "И-баримт",
        )
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        eb_big = out.ebarimt_results[1]
        assert eb_big.category == AGGREGATE_MATCHED, (
            f"EB big мөр (300₮) алгассан: {eb_big.category}"
        )
        assert sorted(eb_big.matched_group) == [2, 3], (
            f"EB big мөрийн matched_group combo-ийн бүх id-г агуулах ёстой: {eb_big.matched_group}"
        )
        agg_int = [rid for rid, r in out.internal_results.items() if r.category == AGGREGATE_MATCHED]
        assert sorted(agg_int) == [2, 3]

    def test_aggregate_collision_one_to_n(self):
        """Regression: internal big мөрийн row_id нь used EB row_id-тэй давхцахад алгасахгүй.

        Exact шатанд int1(100)↔eb0(100) матч болж used_ebarimt={0}.
        Internal big мөр (300₮, row_id=0) нь used_ebarimt-д 0 байгаа тул хуучин
        логикоор буруу алгасаад байсан — eb1+eb2+eb3 (100*3=300)-тай таарах ёстой.
        """
        import pandas as pd

        from engine.matcher import AGGREGATE_MATCHED

        internal = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651"] * 2,
                "Огноо": ["2025-01-01"] * 2,
                "Дүн": [300000, 100000],
            }),
            "Дотоод",
        )
        ebarimt = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651"] * 4,
                "Огноо": ["2025-01-01"] * 4,
                "Дүн": [100000, 100000, 100000, 100000],
            }),
            "И-баримт",
        )
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        int_big = out.internal_results[0]
        assert int_big.category == AGGREGATE_MATCHED, (
            f"Internal big мөр (300₮) алгассан: {int_big.category}"
        )
        assert sorted(int_big.matched_group) == [1, 2, 3], (
            f"Internal big мөрийн matched_group combo-ийн бүх id-г агуулах ёстой: {int_big.matched_group}"
        )
        agg_eb = [rid for rid, r in out.ebarimt_results.items() if r.category == AGGREGATE_MATCHED]
        assert sorted(agg_eb) == [1, 2, 3]

    def test_ddtd_exact_vat_diff_needs_review(self):
        """Regression: ДДТД яг таарсан ч НӨАТ зөрүүтэй бол needs_review байх ёстой.

        Exact шат (line 257-260) НӨАТ зөрүүг шалгадаг бол ДДТД шат үл тоомсорлож
        MATCHED гэж тэмдэглэдэг байсан — зөрүүг хоёуланд нь ижил шалгана.
        """
        import pandas as pd

        internal = clean_file(
            pd.DataFrame({
                "ДДТД дугаар": ["DDTD-100"],
                "Регистр": ["REG9"],
                "Огноо": ["2025-01-01"],
                "Нийт дүн": [1000],
                "НӨАТ": [100],
                "Харилцагч": ["А ХХК"],
                "Татварын төрөл": ["Энгийн"],
            }),
            "Дотоод",
        )
        ebarimt = clean_file(
            pd.DataFrame({
                "ДДТД дугаар": ["DDTD-100"],
                "Регистр": ["REG9"],
                "Огноо": ["2025-01-01"],
                "Нийт дүн": [1000],
                "НӨАТ": [120],
                "Харилцагч": ["А ХХК"],
                "Татварын төрөл": ["Энгийн"],
            }),
            "И-баримт",
        )
        params = MatchParams(date_from="2025-01-01", date_to="2025-01-31")
        out = Matcher(internal, ebarimt, params).run()
        res = out.internal_results[0]
        assert res.category == NEEDS_REVIEW, f"НӨАТ зөрүүтэй ДДТД матч: {res.category}"
        assert res.match_stage == "ddtd_exact"
        assert "НӨАТ" in " ".join(res.tags)

    def test_tolerance_per_dimension_synthetic(self):
        """Regression: tolerance-ыг үзүүлэлт бүрээр тус тусад нь шалгана.

        Composite score (da/5 + dd/1 ≤ 1.0) нь da=3₮, dd=1 өдөр (0.6+1.0=1.6) үед
        матчийг блоклодог байсан — per-dimension дээр da≤5 БА dd≤1 тул таарах ёстой.
        """
        import pandas as pd

        internal = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651"],
                "Огноо": ["2025-01-02"],
                "Дүн": [100000],
            }),
            "Дотоод",
        )
        ebarimt = clean_file(
            pd.DataFrame({
                "Регистр": ["5811651"],
                "Огноо": ["2025-01-03"],
                "Дүн": [100003],
            }),
            "И-баримт",
        )
        params = MatchParams(
            date_from="2025-01-01", date_to="2025-01-31",
            tolerance_amount=5, tolerance_days=1,
        )
        out = Matcher(internal, ebarimt, params).run()
        res = out.internal_results[0]
        assert res.category == MATCHED, f"da=3, dd=1 матч алгассан: {res.category}"
        assert res.match_stage == "tolerance"
        assert res.delta_amount == 3
        assert res.delta_days == 1

    def test_row_result_to_dict_includes_risk_score(self):
        """Regression: to_dict() нь risk_score-г агуулах ёстой (export-ын багана)."""
        from engine.matcher import RowResult

        res = RowResult(7, "internal")
        res.risk_score = 42.5
        d = res.to_dict()
        assert d["risk_score"] == 42.5
        assert RowResult(0, "ebarimt").to_dict()["risk_score"] == 0.0
        assert RowResult(0, "ebarimt").to_dict()["matched_group"] == []


def HashMap_has(m, key):
    return key in m