"""Тулгалтын хөдөлгүүр — алгоритмын цөм.

Шат 0: Цэвэрлэгээ (cleaner)
Шат 1: ДДТД-exact матч (хамгийн хүчтэй түлхүүр)
Шат 2: ТТД+Огноо+Нийт дүн exact
Шат 3: Tolerance (±5₮ / ±1 өдөр, composite score ≤1.0, 1:1)
Шат 3.5: Нийгтлэн (aggregate) матч — 1:N / N:1 нийлбэр
Шат 4: AI fuzzy матч (компанийн нэрээр)
Шат 5: Ангилал + давхардал илрүүлэг
Шат 6: Тэнцвэрийн gate (таарсан + үлдсэн = нийт)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .cleaner import CleanedData

MATCHED = "matched"
AGGREGATE_MATCHED = "aggregate_matched"
AI_SUGGESTED = "ai_suggested"
MISSING_IN_EBARIMT = "missing_in_ebarimt"
MISSING_IN_INTERNAL = "missing_in_internal"
NEEDS_REVIEW = "needs_review"

STAGE_EXACT = "exact"
STAGE_DDTD = "ddtd_exact"
STAGE_TOLERANCE = "tolerance"
STAGE_AGGREGATE = "aggregate"
STAGE_AI = "ai_fuzzy"
STAGE_NONE = "none"


@dataclass
class MatchParams:
    tolerance_amount: float = 5.0
    tolerance_days: int = 1
    enable_ai_matching: bool = True
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    ai_confidence_threshold: float = 0.85


@dataclass
class RowResult:
    row_id: int
    source: str  # internal | ebarimt
    category: str = MISSING_IN_EBARIMT
    match_stage: str = STAGE_NONE
    matched_with: Optional[int] = None  # нөгөө талын row_id
    delta_amount: float = 0.0
    delta_days: int = 0
    note: str = ""
    tags: List[str] = field(default_factory=list)
    risk_score: float = 0.0
    matched_group: List[int] = field(default_factory=list)  # нийгтлэн матчийн combo-ийн бүх id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "row_id": self.row_id,
            "source": self.source,
            "category": self.category,
            "match_stage": self.match_stage,
            "matched_with": self.matched_with,
            "delta_amount": round(self.delta_amount, 2),
            "delta_days": self.delta_days,
            "note": self.note,
            "tags": self.tags,
            "risk_score": round(self.risk_score, 2),
            "matched_group": self.matched_group,
        }


@dataclass
class MatchOutput:
    summary: Dict[str, int]
    internal_results: Dict[int, RowResult]
    ebarimt_results: Dict[int, RowResult]
    internal_remaining_ids: List[int]
    ebarimt_remaining_ids: List[int]
    balance: Dict[str, Any] = field(default_factory=dict)
    ai_candidates: List[Dict[str, Any]] = field(default_factory=list)


def _rows_as_dicts(cleaned: CleanedData) -> List[Dict[str, Any]]:
    df = cleaned.df
    rows: List[Dict[str, Any]] = []
    for i, r in df.iterrows():
        rows.append(
            {
                "row_id": int(i),
                "doc_id": r["doc_id"],
                "registry": r["registry"],
                "date": r["date"],
                "amount": r["amount"],
                "vat": r["vat"],
                "company_name": r["company_name"],
                "tax_type": r["tax_type"],
                "source": r["source"],
                "status": r["status"],
                "invoice_no": r["invoice_no"],
            }
        )
    return rows


def _amount(v: Any) -> float:
    return float(v) if v is not None else 0.0


def _date_distance(d1: Optional[str], d2: Optional[str]) -> int:
    if not d1 or not d2:
        return 9999
    try:
        a = date.fromisoformat(d1)
        b = date.fromisoformat(d2)
        return abs((b - a).days)
    except ValueError:
        return 9999


def _filter_by_date(rows: List[Dict[str, Any]], date_from: Optional[str], date_to: Optional[str]) -> List[Dict[str, Any]]:
    if not date_from and not date_to:
        return rows
    out = []
    for r in rows:
        d = r["date"]
        if not d:
            out.append(r)
            continue
        if date_from and d < date_from:
            continue
        if date_to and d > date_to:
            continue
        out.append(r)
    return out


class Matcher:
    def __init__(self, internal: CleanedData, ebarimt: CleanedData, params: MatchParams):
        self.internal = _rows_as_dicts(internal)
        self.ebarimt = _rows_as_dicts(ebarimt)
        self.params = params
        self.int_results: Dict[int, RowResult] = {}
        self.eb_results: Dict[int, RowResult] = {}
        self.used_internal: set = set()
        self.used_ebarimt: set = set()
        self.ai_candidates: List[Dict[str, Any]] = []

    # ---------------------------------------------------------------
    def run(self) -> MatchOutput:
        # Шат 0: хугацааны шүүлт
        internal = _filter_by_date(self.internal, self.params.date_from, self.params.date_to)
        ebarimt = _filter_by_date(self.ebarimt, self.params.date_from, self.params.date_to)

        self.int_rows = internal
        self.eb_rows = ebarimt

        self.int_results = {r["row_id"]: RowResult(r["row_id"], "internal") for r in internal}
        self.eb_results = {r["row_id"]: RowResult(r["row_id"], "ebarimt") for r in ebarimt}

        # Шат 1: ДДТД-matc
        self._stage_ddtd()
        # Шат 2: exact
        self._stage_exact()
        # Шат 3: tolerance
        self._stage_tolerance()
        # Шат 3.5: aggregate
        self._stage_aggregate()
        # Шат 4: AI fuzzy
        if self.params.enable_ai_matching:
            self._stage_ai_fuzzy()
        # Шат 5: ангилал + давхардал
        self._classify_remaining()
        self._detect_duplicates()

        summary = self._compute_summary()
        balance = self._balance_check(internal, ebarimt)
        return MatchOutput(
            summary=summary,
            internal_results=self.int_results,
            ebarimt_results=self.eb_results,
            internal_remaining_ids=[r["row_id"] for r in internal if r["row_id"] not in self.used_internal],
            ebarimt_remaining_ids=[r["row_id"] for r in ebarimt if r["row_id"] not in self.used_ebarimt],
            balance=balance,
            ai_candidates=self.ai_candidates,
        )

    # ---------------- Шат 1: ДДТД ----------------
    def _stage_ddtd(self):
        ddtd_index: Dict[str, List[int]] = {}
        for r in self.eb_rows:
            if r["doc_id"]:
                ddtd_index.setdefault(str(r["doc_id"]).strip(), []).append(r["row_id"])

        for ir in self.int_rows:
            if ir["row_id"] in self.used_internal or not ir["doc_id"]:
                continue
            candidates = ddtd_index.get(str(ir["doc_id"]).strip(), [])
            if not candidates:
                continue
            # ДДТД таарсан — дүн/огноо/регистр шалгах
            best: Optional[Tuple[float, int]] = None
            for eb_id in candidates:
                if eb_id in self.used_ebarimt:
                    continue
                er = next(x for x in self.eb_rows if x["row_id"] == eb_id)
                da = abs(_amount(ir["amount"]) - _amount(er["amount"]))
                dd = _date_distance(ir["date"], er["date"])
                reg_ok = ir["registry"] == er["registry"]
                score = da + dd * 10_000.0 if not reg_ok else da + dd
                if best is None or score < best[0]:
                    best = (score, eb_id)

            if best is None:
                continue
            _, eb_id = best
            er = next(x for x in self.eb_rows if x["row_id"] == eb_id)
            da = round(abs(_amount(ir["amount"]) - _amount(er["amount"])), 2)
            dd = _date_distance(ir["date"], er["date"])
            vat_diff = self._vat_difference(ir, er)

            if da == 0 and dd == 0:
                if vat_diff:
                    self._mark_match(ir, er, NEEDS_REVIEW, STAGE_DDTD, 0, 0,
                                     note=f"ДДТД таарсан, НӨАТ {vat_diff:,.2f}₮ зөрүүтэй",
                                     tags=["НӨАТ зөрүү"], vat_diff=vat_diff)
                else:
                    self._mark_match(ir, er, MATCHED, STAGE_DDTD)
            elif da <= self.params.tolerance_amount and dd <= self.params.tolerance_days:
                # ДДТД таарсан, бага зөрүүтэй → tolerance
                if vat_diff:
                    self._mark_match(ir, er, NEEDS_REVIEW, STAGE_DDTD, da, dd,
                                     note=f"ДДТД таарсан, НӨАТ {vat_diff:,.2f}₮ зөрүүтэй (хүлцэлд багтна)",
                                     tags=["НӨАТ зөрүү"], vat_diff=vat_diff)
                else:
                    self._mark_match(ir, er, MATCHED, STAGE_TOLERANCE, da, dd,
                                     note=f"ДДТД таарсан, зөрүү {da}₮ / {dd} өдөр (хүлцэлд багтна)")
            else:
                # ДДТД таарсан ч дүн/огноо зөрүүтэй → ХЯНАХ (Уранган палас төрөл)
                reason = []
                if da > 0:
                    reason.append(f"Дүн {da:,.2f}₮-аар зөрүүтэй")
                if dd > 0:
                    reason.append(f"Огноо {dd} өдрөөр зөрүүтэй")
                self._mark_match(ir, er, NEEDS_REVIEW, STAGE_DDTD, da, dd,
                                 note="ДДТД таарсан боловч " + ", ".join(reason),
                                 tags=["дүн зөрүү"] if da > 0 else ["огноо зөрүү"],
                                 vat_diff=vat_diff)

    # ---------------- Шат 2: exact ----------------
    def _stage_exact(self):
        # (registry, date, amount) → ebarimt rows
        key_index: Dict[Tuple[Any, Any, float], List[int]] = {}
        for r in self.eb_rows:
            if r["row_id"] in self.used_ebarimt or r["amount"] is None:
                continue
            key_index.setdefault((r["registry"], r["date"], round(_amount(r["amount"]), 2)), []).append(r["row_id"])

        for ir in self.int_rows:
            if ir["row_id"] in self.used_internal or ir["amount"] is None:
                continue
            cands = key_index.get((ir["registry"], ir["date"], round(_amount(ir["amount"]), 2)), [])
            free = [e for e in cands if e not in self.used_ebarimt]
            if not free:
                continue
            eb_id = free[0]
            er = next(x for x in self.eb_rows if x["row_id"] == eb_id)
            vat_diff = self._vat_difference(ir, er)
            if vat_diff:
                self._mark_match(ir, er, NEEDS_REVIEW, STAGE_EXACT, 0, 0,
                                 note=f"Нийт дүн таарсан боловч НӨАТ {vat_diff:,.2f}₮-аар зөрүүтэй",
                                 tags=["НӨАТ зөрүү"])
            else:
                self._mark_match(ir, er, MATCHED, STAGE_EXACT)

    # ---------------- Шат 3: tolerance ----------------
    def _stage_tolerance(self):
        # Нэг регистрийн дотоод ба EB мөрүүд
        pending_int = [r for r in self.int_rows if r["row_id"] not in self.used_internal]
        pending_eb = [r for r in self.eb_rows if r["row_id"] not in self.used_ebarimt]

        # Per-dimension: үзүүлэлт бүрийг хүлцэлд тусад нь шалгана (ДДТД шаттай нийцүүлэн)
        candidates: List[Tuple[float, int, int]] = []  # (score, int_id, eb_id)
        eb_by_reg: Dict[str, List[int]] = {}
        for er in pending_eb:
            if er["registry"] and er["amount"] is not None:
                eb_by_reg.setdefault(str(er["registry"]), []).append(er["row_id"])

        for ir in pending_int:
            if ir["registry"] is None or ir["amount"] is None:
                continue
            for eb_id in eb_by_reg.get(str(ir["registry"]), []):
                er = next(x for x in self.eb_rows if x["row_id"] == eb_id)
                if er["amount"] is None:
                    continue
                da = abs(_amount(ir["amount"]) - _amount(er["amount"]))
                dd = _date_distance(ir["date"], er["date"])
                if da > self.params.tolerance_amount or dd > max(self.params.tolerance_days, 1):
                    continue  # аль нэг үзүүлэлт хүлцлээс хэтэрсэн — тохирохгүй
                if da > 0 or dd > 0:
                    score = da / self.params.tolerance_amount + dd / max(self.params.tolerance_days, 1)
                    candidates.append((score, ir["row_id"], eb_id))

        # 1:1 — score-ээр эрэмбэлж сонгох
        used_i: set = set()
        used_e: set = set()
        for score, i_id, e_id in sorted(candidates, key=lambda x: (x[0], x[1])):
            if i_id in used_i or e_id in used_e:
                continue
            ir = next(x for x in self.int_rows if x["row_id"] == i_id)
            er = next(x for x in self.eb_rows if x["row_id"] == e_id)
            da = round(abs(_amount(ir["amount"]) - _amount(er["amount"])), 2)
            dd = _date_distance(ir["date"], er["date"])
            self._mark_match(ir, er, MATCHED, STAGE_TOLERANCE, da, dd,
                             note=self._tolerance_note(da, dd))
            used_i.add(i_id)
            used_e.add(e_id)

    # ---------------- Шат 3.5: нийгтлэн ----------------
    def _stage_aggregate(self):
        pending_int = [r for r in self.int_rows if r["row_id"] not in self.used_internal]
        pending_eb = [r for r in self.eb_rows if r["row_id"] not in self.used_ebarimt]

        # 1→N: нэг дотоод мөр = хэдэн EB мөрийн нийлбэр
        self._aggregate_one_to_many(pending_int, pending_eb, source="internal")
        # N→1: нэг EB мөр = хэдэн дотоод мөрийн нийлбэр
        pending_int = [r for r in self.int_rows if r["row_id"] not in self.used_internal]
        pending_eb = [r for r in self.eb_rows if r["row_id"] not in self.used_ebarimt]
        self._aggregate_one_to_many(pending_eb, pending_int, source="ebarimt")
        # 2→2 ба бусад нийлбэрийг хоёр талдаа давхар шалгахгүй 1:N / N:1 хангалттай

    def _aggregate_one_to_many(self, big_side: List[Dict], small_side: List[Dict], source: str):
        """big_side-ийн мөр бүрд small_side-оос 2-3 мөрийн нийлбэрээр хайх."""
        from itertools import combinations

        small_by_reg: Dict[str, List[Any]] = {}
        for s in small_side:
            if s["registry"] and s["amount"] is not None:
                small_by_reg.setdefault(str(s["registry"]), []).append(s)

        for b in big_side:
            # big side-ийн мөр зөвхөн өөрийн талын used-д шалгагдана:
            # row_id нь internal/ebarimt хоёрт 0-ээс эхэлдэг тул
            # харилцан used_* гэж хольж шалгавал буруу блок болно
            if source == "internal":
                if b["row_id"] in self.used_internal:
                    continue
            else:
                if b["row_id"] in self.used_ebarimt:
                    continue
            if b["amount"] is None or b["registry"] is None:
                continue
            smalls = small_by_reg.get(str(b["registry"]), [])
            if len(smalls) < 2:
                continue
            target = _amount(b["amount"])
            best_hit: Optional[Tuple[float, List[Any]]] = None
            for n in (2, 3):
                if len(smalls) < n:
                    continue
                for combo in combinations(smalls, n):
                    ids = [s["row_id"] for s in combo]
                    # small_side-ийн мөрүүд л used шалгагдана:
                    # row_id нь internal/ebarimt хоёрт 0-ээс эхэлдэг тул
                    # харилцан used_* гэж хольж шалгавал буруу блок болно
                    if source == "internal":
                        if any(i in self.used_ebarimt for i in ids):
                            continue
                    else:
                        if any(i in self.used_internal for i in ids):
                            continue
                    s = sum(_amount(x["amount"]) for x in combo)
                    diff = abs(s - target)
                    if diff <= self.params.tolerance_amount:
                        if best_hit is None or diff < best_hit[0]:
                            best_hit = (diff, list(combo))
            if best_hit:
                diff, combo = best_hit
                for s in combo:
                    if source == "internal":
                        self._mark_match(b, s, AGGREGATE_MATCHED, STAGE_AGGREGATE, diff, 0,
                                         note=f"Nийгтлэн: {len(combo)} мөрийн нийлбэр = {round(sum(_amount(x['amount']) for x in combo),2):,.2f}₮",
                                         tags=["нийгтлэн таарал"])
                    else:
                        self._mark_match(s, b, AGGREGATE_MATCHED, STAGE_AGGREGATE, diff, 0,
                                         note=f"Nийгтлэн: {len(combo)} мөрийн нийлбэр нийцсэн",
                                         tags=["нийгтлэн таарал"])
                # Аудит: matched_with зөвхөн сүүлийн гишүүний id-г хадгалдаг тул
                # combo-ийн бүх гишүүний id-г том талын мөрөнд хадгална
                big_res = self.int_results[b["row_id"]] if source == "internal" else self.eb_results[b["row_id"]]
                big_res.matched_group = [s["row_id"] for s in combo]

    # ---------------- Шат 4: AI fuzzy ----------------
    def _stage_ai_fuzzy(self):
        try:
            from ai.smart_matcher import ai_fuzzy_match
        except Exception:
            return
        pending_int = [r for r in self.int_rows if r["row_id"] not in self.used_internal]
        pending_eb = [r for r in self.eb_rows if r["row_id"] not in self.used_ebarimt]
        if not pending_int or not pending_eb:
            return
        self.ai_candidates = ai_fuzzy_match(pending_int, pending_eb, self.params.ai_confidence_threshold)
        for cand in self.ai_candidates:
            if cand["internal_id"] in self.used_internal or cand["ebarimt_id"] in self.used_ebarimt:
                continue
            ir = next(x for x in self.int_rows if x["row_id"] == cand["internal_id"])
            er = next(x for x in self.eb_rows if x["row_id"] == cand["ebarimt_id"])
            conf = cand["confidence"]
            da = round(abs(_amount(ir["amount"]) - _amount(er["amount"])), 2)
            dd = _date_distance(ir["date"], er["date"])
            if conf >= self.params.ai_confidence_threshold:
                self._mark_match(ir, er, AI_SUGGESTED, STAGE_AI, da, dd,
                                 note=f"AI санал: нэр төстэй (итгэлцэл {conf:.2f})",
                                 tags=["AI санал"])
            else:
                self._mark_match(ir, er, NEEDS_REVIEW, STAGE_AI, da, dd,
                                 note=f"AI итгэлцэл бага ({conf:.2f}) — хянах",
                                 tags=["AI бага итгэлцэл"])

    # ---------------- Шат 5: ангилал, давхардал ----------------
    def _classify_remaining(self):
        for r in self.int_rows:
            if r["row_id"] not in self.used_internal:
                self.int_results[r["row_id"]].category = MISSING_IN_EBARIMT
                self.int_results[r["row_id"]].note = "Дотоод бүртгэлд байгаа ч И-баримтад олдсонгүй"
        for r in self.eb_rows:
            if r["row_id"] not in self.used_ebarimt:
                self.eb_results[r["row_id"]].category = MISSING_IN_INTERNAL
                self.eb_results[r["row_id"]].note = "И-баримтад байгаа ч дотоод бүртгэлд олдсонгүй"

    def _detect_duplicates(self):
        """Ижил (регистр, огноо, дүн) давхардсан, ашиглагдаагүй мөрүүдийг тэмдэглэх."""
        from collections import Counter

        for results, rows, used in (
            (self.int_results, self.int_rows, self.used_internal),
            (self.eb_results, self.eb_rows, self.used_ebarimt),
        ):
            key_counter: Counter = Counter()
            for r in rows:
                if r["row_id"] in used:
                    continue
                if r["amount"] is None:
                    continue
                key_counter[(r["registry"], r["date"], round(_amount(r["amount"]), 2))] += 1
            for r in rows:
                if r["row_id"] in used:
                    continue
                k = (r["registry"], r["date"], round(_amount(r["amount"]), 2))
                if key_counter[k] > 1:
                    results[r["row_id"]].tags.append("давхардсан баримт")
                    results[r["row_id"]].note = (
                        results[r["row_id"]].note + " — ижил дүн/огноо/регистртэй "
                        f"{key_counter[k]} мөр давхардаж байна"
                    ).strip()

    # ---------------- helpers ----------------
    def _vat_difference(self, ir: Dict, er: Dict) -> float:
        """Нийт дүн таарсан ч НӨАТ зөрүүтэй эсэх (зөвхөн Энгийн төрөлд л шалгах)."""
        if ir.get("tax_type") != "Энгийн" and er.get("tax_type") != "Энгийн":
            return 0.0
        if ir.get("vat") is None or er.get("vat") is None:
            return 0.0
        diff = round(abs(_amount(ir["vat"]) - _amount(er["vat"])), 2)
        return diff if diff > 0.01 else 0.0

    def _mark_match(
        self, ir: Dict, er: Dict, category: str, stage: str,
        da: float = 0.0, dd: int = 0, note: str = "", tags: Optional[List[str]] = None,
        vat_diff: float = 0.0,
    ):
        i_res = self.int_results[ir["row_id"]]
        e_res = self.eb_results[er["row_id"]]
        i_res.category = category
        i_res.match_stage = stage
        i_res.matched_with = er["row_id"]
        i_res.delta_amount = da
        i_res.delta_days = dd
        i_res.note = note
        i_res.tags = list(tags or [])
        e_res.category = category
        e_res.match_stage = stage
        e_res.matched_with = ir["row_id"]
        e_res.delta_amount = da
        e_res.delta_days = dd
        e_res.note = note
        e_res.tags = list(tags or [])
        if vat_diff:
            e_res.note = i_res.note = f"НӨАТ {vat_diff:,.2f}₮ зөрүүтэй — хянах шаардлагатай"
        self.used_internal.add(ir["row_id"])
        self.used_ebarimt.add(er["row_id"])

    def _tolerance_note(self, da: float, dd: int) -> str:
        parts = []
        if da > 0:
            parts.append(f"дүн {da:,.2f}₮ зөрүү")
        if dd > 0:
            parts.append(f"огноо {dd} өдөр зөрүү")
        return "Хүлцэлтэй таарал: " + ", ".join(parts) if parts else "Хүлцэлтэй таарал"

    # ---------------- Шат 6: тэнцвэрийн gate ----------------
    def _compute_summary(self) -> Dict[str, int]:
        counts: Dict[str, int] = {c: 0 for c in
                                   (MATCHED, AGGREGATE_MATCHED, AI_SUGGESTED,
                                    MISSING_IN_EBARIMT, MISSING_IN_INTERNAL, NEEDS_REVIEW)}

        # Нэг-нэгд 1:1 таарал тул both side-оос тоолохгүй (internal side байхад хангалттай).
        # Харин missing_in_internal зөвхөн EB side-д байдаг тул тусад нь тоолно.
        contradict: set = set()  # нэг internal мөр 2 өөр category-д давхардсан эсэхийг шалгах
        for res in self.int_results.values():
            if res.category in counts:
                counts[res.category] += 1
            if res.matched_with is not None and res.category != MATCHED:
                contradict.add(res.row_id)

        for res in self.eb_results.values():
            if res.category == MISSING_IN_INTERNAL:
                counts[MISSING_IN_INTERNAL] += 1

        return counts

    def _balance_check(self, internal: List[Dict], ebarimt: List[Dict]) -> Dict[str, Any]:
        def total(rows, used, results):
            s = 0.0
            for r in rows:
                if r["row_id"] in used:
                    s += _amount(r["amount"])
                elif results[r["row_id"]].category in (AGGREGATE_MATCHED, AI_SUGGESTED):
                    s += _amount(r["amount"])
            return round(s, 2)

        int_total = round(sum(_amount(r["amount"]) for r in internal if r["amount"]), 2)
        eb_total = round(sum(_amount(r["amount"]) for r in ebarimt if r["amount"]), 2)
        int_matched = total(internal, self.used_internal, self.int_results)
        eb_matched = total(ebarimt, self.used_ebarimt, self.eb_results)
        return {
            "internal_total": int_total,
            "internal_matched": int_matched,
            "internal_remaining": round(int_total - int_matched, 2),
            "ebarimt_total": eb_total,
            "ebarimt_matched": eb_matched,
            "ebarimt_remaining": round(eb_total - eb_matched, 2),
        }


def reconcile(
    internal: CleanedData,
    ebarimt: CleanedData,
    params: Optional[MatchParams] = None,
) -> MatchOutput:
    """Тулгалтын үндсэн entry point."""
    matcher = Matcher(internal, ebarimt, params or MatchParams())
    return matcher.run()