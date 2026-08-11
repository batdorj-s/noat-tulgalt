"""Нийгтлэн бодох бүртгэл: сар/харилцагч/татварын төрлөөр нэгтгэсэн харьцуулалт."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List

from .cleaner import CleanedData


def _safe_amount(v: Any) -> float:
    try:
        return round(float(v), 2) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def monthly_summary(cleaned: CleanedData, label: str) -> List[Dict[str, Any]]:
    """Сараар нэгтгэсэн дүн: Нийт, НӨАТ, төрлөөр."""
    month_agg: Dict[str, Dict[str, float]] = {}
    tax_agg: Dict[str, Dict[str, float]] = {}
    for _, r in cleaned.df.iterrows():
        month = str(r["date"])[:7] if r["date"] else "unknown"
        m = month_agg.setdefault(month, {"count": 0, "total": 0.0, "vat": 0.0})
        m["count"] += 1
        m["total"] += _safe_amount(r["amount"])
        m["vat"] += _safe_amount(r["vat"])
        tax = r["tax_type"] or "unknown"
        t = tax_agg.setdefault(tax, {"count": 0, "total": 0.0, "vat": 0.0})
        t["count"] += 1
        t["total"] += _safe_amount(r["amount"])
        t["vat"] += _safe_amount(r["vat"])

    months = [
        {"month": k, "count": int(v["count"]), "total": round(v["total"], 2), "vat": round(v["vat"], 2)}
        for k, v in sorted(month_agg.items())
    ]
    tax_types = [
        {"tax_type": k, "count": int(v["count"]), "total": round(v["total"], 2), "vat": round(v["vat"], 2)}
        for k, v in sorted(tax_agg.items())
    ]
    return {"label": label, "months": months, "tax_types": tax_types}


def customer_comparison(
    internal: CleanedData, ebarimt: CleanedData
) -> List[Dict[str, Any]]:
    """Харилцагчаар нэгтгэсэн харьцуулалт: Дотоод vs И-баримт."""
    def agg(cleaned: CleanedData) -> Dict[str, Dict[str, float]]:
        out: Dict[str, Dict[str, float]] = defaultdict(lambda: {"count": 0, "total": 0.0})
        for _, r in cleaned.df.iterrows():
            name = r["company_name"] or "—"
            a = out[name]
            a["count"] += 1
            a["total"] += _safe_amount(r["amount"])
        return out

    int_agg = agg(internal)
    eb_agg = agg(ebarimt)
    names = set(int_agg) | set(eb_agg)
    rows = []
    for name in names:
        i = int_agg.get(name, {"count": 0, "total": 0.0})
        e = eb_agg.get(name, {"count": 0, "total": 0.0})
        rows.append(
            {
                "company_name": name,
                "internal_count": i["count"],
                "internal_total": round(i["total"], 2),
                "ebarimt_count": e["count"],
                "ebarimt_total": round(e["total"], 2),
                "diff": round(e["total"] - i["total"], 2),
            }
        )
    rows.sort(key=lambda x: abs(x["diff"]), reverse=True)
    return rows


def vat_return_summary(internal: CleanedData, ebarimt: CleanedData, matched_rows: Dict[int, Any]) -> Dict[str, Any]:
    """Татварын тайланд орох нэгтгэл: хүлээн зөвшөөрөгдсөн НӨАТ."""
    # matched_rows: {row_id: (category, amount, vat)}
    accepted_vat = 0.0
    review_vat = 0.0
    total_vat = 0.0
    for _, r in internal.df.iterrows():
        vat = _safe_amount(r["vat"])
        total_vat += vat
        if r.name in matched_rows:
            cat = matched_rows[r.name][0]
            if cat == "matched":
                accepted_vat += vat
            else:
                review_vat += vat
        else:
            review_vat += vat
    return {
        "total_vat": round(total_vat, 2),
        "accepted_vat": round(accepted_vat, 2),
        "review_vat": round(review_vat, 2),
        "acceptance_rate": round(accepted_vat / total_vat * 100, 1) if total_vat else 0.0,
    }