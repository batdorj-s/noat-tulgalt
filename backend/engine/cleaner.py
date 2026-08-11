"""Date цэвэрлэгч: баганын alias зураглал, нормалчлал, validation.

Шат 0 - Тулгалт эхлэхээс өмнөх цэвэрлэгээ ба баталгаажуулалт.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, date
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "column_aliases.json"

REQUIRED_COLUMNS = ("registry", "date", "amount")
ROW_LIMIT = 150_000

# Регистрийн дугаар: 0-2 кирилл үсэг + 6-8 орон (жишээ: 5811651, ХЗ82081904, УБ90123456)
REGISTRY_PATTERN = re.compile(r"^[А-ЯЁӨҮ]{0,2}\d{6,8}$")


def _normalize_name(name: str) -> Optional[str]:
    if name is None:
        return None
    # Таб, шинэ мөр, олон хоосон зайг нэг зай болгох
    norm = re.sub(r"\s+", " ", str(name)).strip()
    return norm or None


def _normalize_registry(value: Any) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip().upper()
    # Мөрийн дугаараас шинэ мөр салгах
    s = s.split("\n")[0].strip()
    if s.endswith(".0") and set(s[:-2]) <= set("0123456789"):
        s = s[:-2]
    return s or None


def _normalize_date(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    s = str(value).strip()
    # "2025-01-02 00:00:00" цуцлах
    s = s.split(" ")[0].split("T")[0]
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%Y/%m/%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Хэрэв Excel serialize өгсөн бол
    try:
        parsed = datetime.fromordinal(datetime(1899, 12, 30).toordinal() + int(float(s)))
        return parsed.strftime("%Y-%m-%d")
    except (ValueError, TypeError, OSError):
        return None


def _normalize_amount(value: Any, round2: bool = True) -> Optional[float]:
    if value is None:
        return None
    s = str(value).strip().replace(",", "").replace(" ", "")
    if s in ("", "null", "None", "-"):
        return None
    try:
        f = float(s)
        return round(f, 2) if round2 else f
    except ValueError:
        return None


@dataclass
class ValidationIssue:
    row: int
    field: str
    issue_type: str  # invalid_format | non_numeric | missing_required | duplicate | value_not_matched
    message: str


@dataclass
class CleanedData:
    df: Any  # pandas DataFrame, стандарт баганатай
    issues: List[ValidationIssue] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    column_map: Dict[str, str] = field(default_factory=dict)


def load_aliases() -> Dict[str, List[str]]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def map_columns(columns: List[str], aliases: Dict[str, List[str]]) -> Dict[str, str]:
    """Өгөгдсөн багануудыг стандарт нэрээр зураглах."""
    lowered = {c: c.strip() for c in columns}
    mapping: Dict[str, str] = {}
    for std_name, candidates in aliases.items():
        for candidate in candidates:
            for orig in columns:
                if orig.strip().lower() == candidate.lower():
                    mapping[std_name] = orig
                    break
            if std_name in mapping:
                break
    return mapping


def read_file(path: str) -> pd.DataFrame:
    """xlsx / csv файлыг DataFrame болгон уншина."""
    import pandas as pd

    ext = Path(path).suffix.lower()
    if ext == ".csv":
        return pd.read_csv(path, dtype=str)
    # xlsx / xlsm
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb.active
    headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()
    df = pd.DataFrame(rows, columns=headers)
    return df


def clean_file(
    df: pd.DataFrame,
    file_label: str,
    aliases: Optional[Dict[str, List[str]]] = None,
) -> CleanedData:
    """Файлын DataFrame-г цэвэрлэж стандарт баганатай болгоно."""
    import pandas as pd

    aliases = aliases or load_aliases()
    issues: List[ValidationIssue] = []
    warnings: List[str] = []

    if df is None or df.empty or df.columns.size == 0:
        raise ValueError(f"{file_label}: Файл хоосон байна")

    column_map = map_columns(list(df.columns), aliases)
    missing = [c for c in REQUIRED_COLUMNS if c not in column_map]
    if missing:
        std_names = {"registry": "Регистр/ТТД", "date": "Огноо", "amount": "Дүн"}
        raise ValueError(
            f"{file_label}: Заавал байх багана олдсонгүй: "
            + ", ".join(std_names[m] for m in missing)
            + f" — байгаа баганууд: {', '.join(str(c) for c in df.columns)}"
        )

    if len(df) > ROW_LIMIT:
        raise ValueError(f"{file_label}: Файл хэт том ({len(df)} мөр, дээд хязгаар {ROW_LIMIT})")

    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    # Стандарт нэртэй шинэ баганууд
    std_df = pd.DataFrame(index=df.index)
    for std in ("doc_id", "registry", "date", "amount", "vat", "net", "company_name"):
        src = column_map.get(std)
        if src:
            if std == "date":
                std_df["date"] = df[src].apply(_normalize_date)
            elif std == "amount":
                std_df["amount"] = df[src].apply(_normalize_amount)
            elif std == "vat":
                std_df["vat"] = df[src].apply(_normalize_amount)
            elif std == "net":
                std_df["net"] = df[src].apply(_normalize_amount)
            elif std == "doc_id":
                std_df["doc_id"] = df[src].apply(lambda v: str(v).strip() if v is not None else None)
            elif std == "registry":
                std_df["registry"] = df[src].apply(_normalize_registry)
            elif std == "company_name":
                std_df["company_name"] = df[src].apply(_normalize_name)
        else:
            std_df[std] = None

    std_df["tax_type"] = (
        df[column_map["tax_type"]].astype(str).str.strip()
        if column_map.get("tax_type")
        else None
    )
    std_df["source"] = (
        df[column_map["source"]].astype(str).str.strip()
        if column_map.get("source")
        else None
    )
    std_df["status"] = (
        df[column_map["status"]].astype(str).str.strip()
        if column_map.get("status")
        else None
    )
    std_df["invoice_no"] = (
        df[column_map["invoice_no"]].astype(str).str.strip()
        if column_map.get("invoice_no")
        else None
    )

    # Хоосон болон нийт дүнгийн (footer) мөрүүдийг хасах:
    # footer мөр = ключ талбарууд (registry/date/company_name/doc_id) байхгүй,
    # зөвхөн дүнгийн баганууд дүүрсэн байдаг (жишээ: Excel-ийн доод нийтлэг мөр).
    key_cols = ["registry", "date", "company_name", "doc_id"]
    key_missing = std_df[key_cols].isna().all(axis=1)
    amount_present = std_df[["amount", "vat", "net"]].notna().any(axis=1)
    footer_mask = key_missing & amount_present

    empty_mask = key_missing
    skipped_footer = int(footer_mask.sum())
    if skipped_footer:
        warnings.append(f"{file_label}: {skipped_footer} нийт дүнгийн (footer) мөр устгагдлаа")
    skipped_empty = int((empty_mask & ~footer_mask).sum())
    if skipped_empty:
        warnings.append(f"{file_label}: {skipped_empty} хоосон мөр устгагдлаа")
    std_df = std_df.loc[~empty_mask]

    # Validation: заавал байх талбарууд
    for i, row in std_df.iterrows():
        for field_name in ("registry", "date", "amount"):
            val = row[field_name]
            if val is None or (isinstance(val, float) and val != val):
                issues.append(
                    ValidationIssue(
                        row=int(i) + 2,
                        field=field_name,
                        issue_type="missing_required",
                        message=f"{file_label}: мөр {int(i)+2} — '{field_name}' хоосон",
                    )
                )
        if row["date"] is None and row["registry"] is not None:
            issues.append(
                ValidationIssue(
                    row=int(i) + 2,
                    field="date",
                    issue_type="invalid_format",
                    message=f"{file_label}: мөр {int(i)+2} — огнооны формат буруу",
                )
            )
        if isinstance(row["amount"], float) and row["amount"] != row["amount"]:
            issues.append(
                ValidationIssue(
                    row=int(i) + 2,
                    field="amount",
                    issue_type="non_numeric",
                    message=f"{file_label}: мөр {int(i)+2} — дүн тоон бус утга",
                )
            )

    # Регистрийн формат
    bad_registry = 0
    for i, row in std_df.iterrows():
        reg = row["registry"]
        if reg and not REGISTRY_PATTERN.match(reg):
            bad_registry += 1
            issues.append(
                ValidationIssue(
                    row=int(i) + 2,
                    field="registry",
                    issue_type="invalid_format",
                    message=f"{file_label}: мөр {int(i)+2} — '{reg}' регистрийн формат буруу",
                )
            )
    if bad_registry:
        warnings.append(f"{file_label}: {bad_registry} мөрийн регистр формат буруу (үлдээгдэв)")

    # Давхар ДДТД
    non_null_doc = std_df["doc_id"].dropna()
    dups = non_null_doc[non_null_doc.duplicated(keep=False)]
    if not dups.empty:
        dup_set = sorted(set(dups.astype(str)))
        warnings.append(f"{file_label}: {len(dup_set)} ДДТД давхардсан байна (манай систем 1:1 тулгалт хийнэ)")
        for d in dup_set[:5]:
            issues.append(
                ValidationIssue(
                    row=0,
                    field="doc_id",
                    issue_type="duplicate",
                    message=f"{file_label}: ДДТД '{d}' давхардсан",
                )
            )

    # Төлөв байдал
    std_df = std_df.reset_index(drop=True)

    return CleanedData(df=std_df, issues=issues, warnings=warnings, column_map=column_map)


def filter_by_date_range(
    cleaned: CleanedData,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> CleanedData:
    """Огнооны хүрээгээр шүүсэн шинэ CleanedData буцаана (анхны объект өөрчлөгдөхгүй).

    Matcher-ийн _filter_by_date-тэй ижил семантик: огноогүй мөр хадгалагдана.
    """
    if not date_from and not date_to:
        return cleaned
    import pandas as pd

    in_range = pd.Series(True, index=cleaned.df.index)
    if date_from:
        in_range &= cleaned.df["date"] >= date_from
    if date_to:
        in_range &= cleaned.df["date"] <= date_to
    keep = cleaned.df["date"].isna() | in_range
    return CleanedData(
        df=cleaned.df.loc[keep].reset_index(drop=True),
        issues=list(cleaned.issues),
        warnings=list(cleaned.warnings),
        column_map=dict(cleaned.column_map),
    )


def preview_summary(cleaned: CleanedData) -> Dict[str, Any]:
    """Preview-д зориулсан дүгнэлт (validation дататай хамт)."""
    df = cleaned.df
    dates = [str(d) for d in df["date"].dropna()]
    amounts = df["amount"].dropna().astype(float)
    return {
        "columns": {k: v for k, v in cleaned.column_map.items() if v},
        "row_count": int(len(df)),
        "date_range": [min(dates) if dates else None, max(dates) if dates else None],
        "total_amount": round(float(amounts.sum()), 2) if not amounts.empty else 0.0,
        "warnings": cleaned.warnings,
        "issues": [
            {
                "row": i.row,
                "field": i.field,
                "issue_type": i.issue_type,
                "message": i.message,
            }
            for i in cleaned.issues
        ],
    }