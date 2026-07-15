from __future__ import annotations

import asyncio
import re
import sys
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote, unquote

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market_data import MarketData
from app.models.portfolio import AssetClass


WIKI_HEADERS = {
    "User-Agent": "InvestmentDiplomaApp/1.0 (educational project; Python httpx)",
    "Accept": "application/json",
}

WD_HEADERS = {
    **WIKI_HEADERS,
    "Accept": "application/sparql-results+json",
}

ELIGIBLE_CLASSES = {AssetClass.STOCK, AssetClass.BOND}
MAX_SENTENCES = 4
MAX_CHARS = 1800
MIN_DESCRIPTION_CHARS = 70


@dataclass(frozen=True)
class DescriptionTarget:
    ticker: str
    name: str
    asset_class: AssetClass
    isin: Optional[str] = None
    secid: Optional[str] = None


def _normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _clean_name(name: str, asset_class: AssetClass) -> str:
    text = _normalize_space(name)
    text = re.sub(r"[\"'«»“”()\[\]]+", " ", text)
    text = re.sub(
        r"\b(публичное\s+акционерное\s+общество|пао|оао|зао|нао|ао|plc|pjsc|ojsc|jsc|inc|ltd|llc)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\b(ао|ап|обыкновенн\w*|привилегированн\w*|ord|pref)\b", " ", text, flags=re.IGNORECASE)
    if asset_class == AssetClass.BOND:
        text = re.sub(
            r"\b(облигац\w*|биржев\w*|бонд\w*|bond\w*|серия|выпуск|бо|бп|офз|субфед\w*)\b",
            " ",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"\b[0-9]+[A-ZА-Я0-9.-]*\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip(" .,-")
    return text or _normalize_space(name)


def _significant_tokens(*parts: Optional[str]) -> List[str]:
    seen: set[str] = set()
    tokens: List[str] = []
    stop = {
        "акция",
        "акции",
        "облигация",
        "облигации",
        "компания",
        "банк",
        "россия",
        "российский",
        "российская",
        "group",
        "holding",
        "capital",
    }
    for part in parts:
        if not part:
            continue
        for raw in re.findall(r"[A-Za-zА-Яа-яЁё0-9]+", part):
            word = raw.strip()
            lw = word.lower()
            is_short_abbrev = 2 <= len(word) < 4 and word.upper() == word
            if (len(lw) < 4 and not is_short_abbrev) or lw in stop or lw in seen:
                continue
            seen.add(lw)
            tokens.append(word)
            if len(tokens) >= 10:
                return tokens
    return tokens


def _limit_to_sentences(text: str) -> str:
    raw = _normalize_space(text)
    if not raw:
        return ""
    parts = re.split(r"(?<=[.!?…])\s+", raw)
    out: List[str] = []
    for part in parts:
        part = part.strip()
        if len(part) < 12:
            continue
        out.append(part)
        if len(out) >= MAX_SENTENCES:
            break
    clipped = " ".join(out) if out else raw
    if len(clipped) > MAX_CHARS:
        clipped = clipped[: MAX_CHARS + 1].rsplit(" ", 1)[0].rstrip()
        if clipped and clipped[-1] not in ".!?…":
            clipped += "."
    return clipped


def _is_bad_extract(title: str, extract: str) -> bool:
    if len(extract or "") < 48:
        return True
    low = f"{title} {extract}".lower()
    bad_markers = (
        "значения термина",
        "может означать",
        "список значений",
        "страница значений",
        "не следует путать",
        "см. также",
        "список компаний",
        "одноимён",
        "одноимен",
        "населённый пункт",
        "населенный пункт",
        "облигация — эмиссионная",
        "ценная бумага",
    )
    bad_titles = {"облигация", "акция", "акции", "банк", "биржа"}
    return title.strip().lower() in bad_titles or any(marker in low for marker in bad_markers)


def _candidate_queries(target: DescriptionTarget) -> List[str]:
    cleaned = _clean_name(target.name, target.asset_class)
    tokens = _significant_tokens(cleaned, target.name)
    queries: List[str] = []
    seen: set[str] = set()

    def add(value: Optional[str]) -> None:
        value = _normalize_space(value or "")
        if len(value) < 3:
            return
        key = value.lower()
        if key in seen:
            return
        seen.add(key)
        queries.append(value)

    add(cleaned)
    if target.asset_class == AssetClass.STOCK:
        add(f"{cleaned} компания")
        add(f"{cleaned} банк")
    if target.asset_class == AssetClass.BOND:
        add(f"{cleaned} компания")
        add(f"{cleaned} эмитент")
    if tokens:
        add(" ".join(tokens[:3]))
        add(tokens[0])
    return queries[:8]


def _score_candidate(title: str, extract: str, target: DescriptionTarget) -> int:
    cleaned = _clean_name(target.name, target.asset_class)
    tokens = _significant_tokens(cleaned, target.name)
    haystack = f"{title} {extract[:1200]}".lower()
    title_low = title.lower()
    score = 0
    for token in tokens:
        low = token.lower()
        if low in title_low:
            score += min(len(token), 14) * 3
        if low in haystack:
            score += min(len(token), 14)
    if target.asset_class == AssetClass.BOND and "облигац" in haystack:
        score -= 8
    if any(word in haystack for word in ("компания", "банк", "предприятие", "эмитент", "холдинг", "корпорация")):
        score += 4
    return score


def _is_acceptable(title: str, extract: str, target: DescriptionTarget) -> bool:
    if _is_bad_extract(title, extract):
        return False
    tokens = _significant_tokens(_clean_name(target.name, target.asset_class), target.name)
    if not tokens:
        return False
    score = _score_candidate(title, extract, target)
    if score >= 12:
        return True
    strong_tokens = [token for token in tokens if len(token) >= 7]
    haystack = f"{title} {extract[:1200]}".lower()
    return bool(strong_tokens and any(token.lower() in haystack for token in strong_tokens))


async def _wikidata_titles_by_isin(client: httpx.AsyncClient, isin: Optional[str]) -> List[str]:
    isin = (isin or "").strip().upper()
    if not re.match(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$", isin):
        return []
    query = (
        "SELECT ?wp WHERE { "
        f'?item wdt:P1278 "{isin}" . '
        "?wp schema:about ?item . "
        'FILTER(CONTAINS(STR(?wp), "ru.wikipedia.org/wiki/")) '
        "} LIMIT 8"
    )
    try:
        response = await client.get(
            "https://query.wikidata.org/sparql",
            params={"query": query, "format": "json"},
            headers=WD_HEADERS,
            timeout=25.0,
        )
        if response.status_code != 200:
            return []
        titles: List[str] = []
        seen: set[str] = set()
        for row in ((response.json().get("results") or {}).get("bindings") or []):
            url = row.get("wp", {}).get("value")
            if not url or "ru.wikipedia.org/wiki/" not in url:
                continue
            title = unquote(url.split("/wiki/", 1)[-1]).replace("_", " ").strip()
            key = title.lower()
            if title and key not in seen:
                seen.add(key)
                titles.append(title)
        return titles
    except Exception:
        return []


async def _search_titles(client: httpx.AsyncClient, query: str) -> List[str]:
    try:
        response = await client.get(
            "https://ru.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": 12,
                "srnamespace": 0,
                "format": "json",
            },
            headers=WIKI_HEADERS,
            timeout=20.0,
        )
        if response.status_code != 200:
            return []
        return [
            item.get("title")
            for item in (response.json().get("query") or {}).get("search") or []
            if item.get("title")
        ]
    except Exception:
        return []


async def _summary_extract(client: httpx.AsyncClient, title: str) -> Optional[str]:
    try:
        url_title = quote(title.replace(" ", "_"), safe="")
        response = await client.get(
            f"https://ru.wikipedia.org/api/rest_v1/page/summary/{url_title}",
            headers=WIKI_HEADERS,
            timeout=20.0,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        if data.get("type") == "disambiguation":
            return None
        extract = data.get("extract")
        if not isinstance(extract, str):
            return None
        return re.sub(r"<[^>]+>", "", extract).strip()
    except Exception:
        return None


async def fetch_company_description_ru(
    client: httpx.AsyncClient,
    target: DescriptionTarget,
) -> Optional[str]:
    if target.asset_class not in ELIGIBLE_CLASSES:
        return None

    titles: List[str] = []
    seen_titles: set[str] = set()

    async def add_title(title: str) -> None:
        key = title.lower()
        if title and key not in seen_titles:
            seen_titles.add(key)
            titles.append(title)

    for title in await _wikidata_titles_by_isin(client, target.isin):
        await add_title(title)

    for query in _candidate_queries(target):
        for title in await _search_titles(client, query):
            await add_title(title)

    best: Optional[Tuple[int, str]] = None
    for title in titles[:30]:
        extract = await _summary_extract(client, title)
        if not extract or not _is_acceptable(title, extract, target):
            continue
        clipped = _limit_to_sentences(extract)
        if len(clipped) < MIN_DESCRIPTION_CHARS:
            continue
        score = _score_candidate(title, extract, target)
        if best is None or score > best[0]:
            best = (score, clipped)

    return best[1] if best else None


async def _load_targets(db: AsyncSession, tickers: Iterable[str]) -> List[DescriptionTarget]:
    tickers_u = sorted({str(t).strip().upper() for t in tickers if str(t).strip()})
    if not tickers_u:
        return []
    result = await db.execute(
        select(MarketData).where(
            func.upper(MarketData.ticker).in_(tickers_u),
            MarketData.asset_class.in_([AssetClass.STOCK, AssetClass.BOND]),
        )
    )
    targets: List[DescriptionTarget] = []
    for row in result.scalars().all():
        if row.asset_class not in ELIGIBLE_CLASSES:
            continue
        targets.append(
            DescriptionTarget(
                ticker=row.ticker.upper(),
                name=row.name or row.ticker,
                asset_class=row.asset_class,
                isin=row.isin,
                secid=row.secid,
            )
        )
    return targets


async def apply_company_descriptions_to_db(
    db: AsyncSession,
    tickers: List[str],
    concurrency: int = 3,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> int:
    targets = await _load_targets(db, tickers)
    if not targets:
        return 0

    sem = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()
    finished = 0
    total = len(targets)

    async with httpx.AsyncClient(timeout=45.0, headers=WIKI_HEADERS) as client:

        async def one(target: DescriptionTarget) -> Optional[Tuple[str, str]]:
            nonlocal finished
            text: Optional[str] = None
            async with sem:
                text = await fetch_company_description_ru(client, target)
                await asyncio.sleep(0.35)
            if progress_callback:
                async with lock:
                    finished += 1
                    progress_callback(finished, total, target.ticker)
            return (target.ticker, text) if text else None

        pairs = [item for item in await asyncio.gather(*(one(t) for t in targets)) if item]

    for ticker, text in pairs:
        result = await db.execute(
            select(MarketData).where(
                func.upper(MarketData.ticker) == ticker,
                MarketData.asset_class.in_([AssetClass.STOCK, AssetClass.BOND]),
            )
        )
        row = result.scalar_one_or_none()
        if row:
            row.company_description = text
    await db.commit()
    return len(pairs)


def print_wiki_progress_line(done: int, total: int, ticker: str, bar_width: int = 28) -> None:
    if total <= 0:
        return
    frac = min(1.0, max(0.0, done / total))
    filled = int(bar_width * frac)
    bar = "#" * filled + "-" * (bar_width - filled)
    sys.stdout.write(f"\r  descriptions [{bar}] {done}/{total} ({frac * 100:5.1f}%) {ticker[:12]:<12}")
    sys.stdout.flush()
