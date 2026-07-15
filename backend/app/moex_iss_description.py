"""
Поля справочника MOEX ISS (/iss/securities/{SECID}.json, iss.only=description).
Используется для извлечения юр. наименования при поиске текста о компании (Википедия).
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple


DEFAULT_MOEX_ISS_BASE = "https://iss.moex.com/iss"


def _description_rows_to_map(data: Dict[str, Any]) -> Dict[str, Any]:
    block = (data or {}).get("description") or {}
    rows = block.get("data") or []
    cols = block.get("columns") or []
    if not rows or not cols:
        return {}
    try:
        name_i = cols.index("name")
        value_i = cols.index("value")
    except ValueError:
        name_i, value_i = 0, 2
    by_field: Dict[str, Any] = {}
    for row in rows:
        if len(row) > max(name_i, value_i):
            key = row[name_i]
            if key is not None:
                by_field[str(key)] = row[value_i]
    return by_field


def _s(by_field: Dict[str, Any], key: str) -> Optional[str]:
    v = by_field.get(key)
    if v is None:
        return None
    t = str(v).strip()
    return t or None


def parse_moex_iss_legal_and_short(data: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """Полное и краткое наименование из блока description (NAME, SHORTNAME)."""
    by_field = _description_rows_to_map(data)
    return _s(by_field, "NAME"), _s(by_field, "SHORTNAME")


def parse_moex_iss_instrument_meta(
    data: Dict[str, Any],
) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """
    NAME, SHORTNAME, ISIN, LATNAME из MOEX ISS description — для точной привязки к Википедии.
    """
    by_field = _description_rows_to_map(data)
    return (
        _s(by_field, "NAME"),
        _s(by_field, "SHORTNAME"),
        _s(by_field, "ISIN"),
        _s(by_field, "LATNAME"),
    )
