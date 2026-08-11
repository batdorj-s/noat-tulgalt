"""AI модулиуд: ухаалаг тохируулга, эрсдэлийн оноо, тайлбарлагч, ангилагч.

Зарчим: AI нь зөвхөн санал болгодог (assistive), эцсийн шийдвэр хүнийх.
Голограмм (graceful) degradation: Groq API байхгүй/алдаатай үед зөвхөн дүрэмд
суурилсан (rule-based) функц ажиллана.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import rapidfuzz

GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


def ai_available() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _norm(s: Optional[str]) -> str:
    if not s:
        return ""
    return " ".join(str(s).lower().split())


# ---------------------------------------------------------------------------
# 7.1 Ухаалаг тохируулгын хөдөлгүүр
# ---------------------------------------------------------------------------
def ai_fuzzy_match(
    pending_int: List[Dict[str, Any]],
    pending_eb: List[Dict[str, Any]],
    threshold: float = 0.85,
    top_n: int = 5,
) -> List[Dict[str, Any]]:
    """RapidFuzz-аар компанийн нэрийг харьцуулж, итгэлцлийн оноо гаргана.

    Embeddings (sentence-transformers) суулгаагүй бол зөвхөн fuzzy-оор ажиллана.
    Гаралт: [{internal_id, ebarimt_id, confidence, reason}]
    """
    candidates: List[Dict[str, Any]] = []

    for ir in pending_int:
        name_i = _norm(ir.get("company_name"))
        if not name_i:
            continue
        best: Optional[Dict[str, Any]] = None
        for er in pending_eb:
            name_e = _norm(er.get("company_name"))
            if not name_e:
                continue
            ratio = rapidfuzz.fuzz.token_set_ratio(name_i, name_e) / 100.0
            partial = rapidfuzz.fuzz.partial_ratio(name_i, name_e) / 100.0
            score = max(ratio, partial * 0.95)
            if best is None or score > best["score"]:
                best = {"ebarimt_id": er["row_id"], "score": score}
        if best and best["score"] > 0.5:
            candidates.append(
                {
                    "internal_id": ir["row_id"],
                    "ebarimt_id": best["ebarimt_id"],
                    "confidence": round(best["score"], 3),
                    "reason": "компанийн нэр төстэй",
                }
            )

    # Нэг-нэгд харгалзуулах: internal.id давхардахаар бол хамгийн өндөр оноотойг нь
    candidates.sort(key=lambda c: c["confidence"], reverse=True)
    seen_e: set = set()
    result: List[Dict[str, Any]] = []
    for c in candidates:
        if c["ebarimt_id"] in seen_e:
            continue
        seen_e.add(c["ebarimt_id"])
        result.append(c)
        if len(result) >= top_n * 4:
            break
    return result


# ---------------------------------------------------------------------------
# 7.2 Эрсдэлийн онооны систем (rule-based эхний хувилбар, 0..100)
# ---------------------------------------------------------------------------
def risk_scorer(
    row: Dict[str, Any],
    category: str,
    match_stage: str,
    delta_amount: float,
    customer_stats: Optional[Dict[str, float]] = None,
    singleton_amount: float = 100_000.0,
) -> float:
    """Гүйлгээ бүрт эрсдэлийн оноо (0-100).

    Хүчин зүйлс: зөрүүний хэмжээ, гүйлгээний хэмжээ, харилцагчийн түүхэн зөрүү,
    хүндрэлийн ангилал.
    """
    if category == "matched":
        return 0.0

    score = 0.0
    amount = float(row.get("amount") or 0.0)

    # Зөрүүний хэмжээ (ийм их зөрүү = илүү эрсдэл)
    if match_stage == "ddtd_exact" and delta_amount > 0:
        score += min(40.0, 5 + (delta_amount / max(singleton_amount, 1)) * 35)
    elif match_stage in ("tolerance", "aggregate"):
        score += 5 + min(20.0, (delta_amount / max(singleton_amount, 1)) * 15)
    elif category == "ai_suggested":
        score += 20.0
    elif category in ("missing_in_ebarimt", "missing_in_internal"):
        score += 25.0 + min(25.0, amount / max(singleton_amount * 5, 1) * 20)

    # Харилцагчийн түүхэн зөрүү (байнга зөрүүтэй ирдэг байгууллага)
    if customer_stats:
        mismatch_rate = customer_stats.get("mismatch_rate", 0.0)
        score += min(20.0, mismatch_rate * 40.0)

    # Гүйлгээний хэмжээ (том дүн = илүү анхаарал)
    score += min(15.0, amount / max(singleton_amount * 10, 1) * 15)

    return round(min(100.0, max(0.0, score)), 1)


# ---------------------------------------------------------------------------
# 7.3 AI Тайлбарлагч (Groq API, Монгол хэл)
# ---------------------------------------------------------------------------
def rule_based_explanation(row: Dict[str, Any], category: str, note: str) -> Dict[str, Any]:
    """API байхгүй үеийн дүрэмд суурилсан тайлбар."""
    amount = float(row.get("amount") or 0.0)
    name = row.get("company_name") or "үл мэдэгдэх харилцагч"
    date_s = row.get("date") or "—"

    if category == "missing_in_ebarimt":
        msg = (
            f"Энэ гүйлтээ ({date_s}, {amount:,.0f}₮, {name}) дотоод бүртгэлд орсон боловч "
            "И-баримтын системд олдсонгүй. И-баримт хожимдуулагдсан, эсвэл гараар бүртгэсэн "
            "байж болзошгүй тул баталгаажуулна уу."
        )
        action = "И-баримтын системээс тухайн баримтыг хайж, баримт дугаарыг нь бүртгэлд нэмж шалгана."
    elif category == "missing_in_internal":
        msg = (
            f"И-баримтад ({date_s}, {amount:,.0f}₮, {name}) бүртгэгдсэн боловч дотоод "
            "бүртгэлд олдсонгүй. Дотоод бүртгэлийн системд орхигдуулсан эсвэл буруу огноотой "
            "бүртгэгдсэн байж болзошгүй."
        )
        action = "Дотоод бүртгэлд нэмж оруулах эсвэл зөрүүний шалтгааныг тодруулна."
    elif category == "needs_review":
        msg = f"Энэ гүйлгээ хянах шаардлагатай: {note or 'зөрүү илэрсэн'}"
        action = "Баримтыг харьцуулан шалгаж, зөрүүг засах эсвэл тайлбар нэмнэ."
    elif category == "ai_suggested":
        msg = "Тохироогүй байсан ч ижил харилцагчийн нэрээр AI боломжит таарал санал болгож байна."
        action = "Санал болгож буй тааралыг баталгаажуулж, баримтыг шалгана."
    else:
        msg = "Энэ гүйлгээ тулгалтад хамрагдсан."
        action = ""

    return {
        "explanation": msg,
        "suggested_action": action,
        "confidence": 0.0 if category in ("ai_suggested",) else 0.9,
        "source": "rule_based",
    }


def ai_explainer(row: Dict[str, Any], category: str, note: str) -> Dict[str, Any]:
    """Groq API байгаа бол AI тайлбар, үгүй бол rule-based тайлбар буцаана."""
    if not ai_available():
        return rule_based_explanation(row, category, note)

    try:
        return _call_groq(row, category, note)
    except Exception:
        return rule_based_explanation(row, category, note)


def _call_groq(row: Dict[str, Any], category: str, note: str) -> Dict[str, Any]:
    import json

    import urllib.request

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY тохируулаагүй")

    prompt = (
        "Та НӨАТ-ын тулгалтын системийн тайлбарлагч юм. Монгол хэлээр, нягтлан бодогчид "
        "ойлгомжтой, энгийн үгээр хялбар тайлбар өгнө. Дараах гүйлгээний мэдээлэл өгөгдсөн:\n"
        + json.dumps(
            {
                "company": row.get("company_name"),
                "date": row.get("date"),
                "amount": row.get("amount"),
                "registry": row.get("registry"),
                "category": category,
                "note": note,
            },
            ensure_ascii=False,
        )
        + "\n\nДараах JSON бүтцээр харуулна:\n"
        '{"explanation": "яагаад тохирохгүй байна вэ", "suggested_action": "юу хийх ёстой вэ", '
        '"confidence": 0.0}'
    )

    body = json.dumps(
        {
            "model": GROQ_MODEL,
            "max_tokens": 300,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode()
    req = urllib.request.Request(
        GROQ_API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "nuat-ai/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    text = data["choices"][0]["message"]["content"].strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = json.loads(text[text.find("{") : text.rfind("}") + 1])
    if not parsed.get("explanation"):
        raise RuntimeError("Groq буруу/хоосон тайлбар буцаалаа")
    return {
        "explanation": parsed.get("explanation"),
        "suggested_action": parsed.get("suggested_action", ""),
        "confidence": float(parsed.get("confidence", 0.0)),
        "source": "groq",
    }


# ---------------------------------------------------------------------------
# 7.5 Автомат ангилал ба тэмдэглэгээ (Auto-tagging)
# ---------------------------------------------------------------------------
def auto_tag(row: Dict[str, Any], category: str, match_stage: str) -> List[str]:
    tags: List[str] = []
    if category == "missing_in_ebarimt":
        tags.append("дутуу бүртгэл")
    elif category == "missing_in_internal":
        tags.append("бүртгэлд ороогүй")
    elif category == "needs_review":
        tags.append("хянах шаардлагатай")
    elif category == "ai_suggested":
        tags.append("AI санал")
    if match_stage == "ddtd_exact":
        tags.append("ДДТД таарсан")
    elif match_stage == "tolerance":
        tags.append("хүлцэлтэй")
    elif match_stage == "aggregate":
        tags.append("нийгтлэн")
    elif match_stage == "ai_fuzzy":
        tags.append("нэр төстэй")

    # Огнооны хазайлт
    if row.get("date"):
        d = row["date"]
        if isinstance(d, str) and len(d) >= 10:
            month = d[:7]
            if month.endswith("-01"):
                tags.append("сарын эхний өдөр")
    if (row.get("amount") or 0) is not None and float(row.get("amount") or 0) >= 1_000_000:
        tags.append("том гүйлгээ")
    return tags