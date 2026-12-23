import logging
import re

from tavily import TavilyClient

from app.config import settings

logger = logging.getLogger(__name__)

_PRICE_SIGNAL_RE = re.compile(
    r"(₹|rs\.?|inr|\$|usd|€|eur|£|gbp|quintal|qtl|per\s*kg|/\s*kg|/\s*lb|per\s*lb|"
    r"cwt|bushel|ton|modal|min(?:imum)?\s*(?:price|rate)|max(?:imum)?\s*(?:price|rate)|"
    r"mandi\s*rate|bazaar\s*bhav|bhav|market\s*price|wholesale\s*price)",
    re.IGNORECASE,
)


class SearchConfigurationError(RuntimeError):
    pass


def _has_price_signal(item: dict) -> bool:
    text = f"{item.get('title', '')} {item.get('content', '')}"
    return bool(_PRICE_SIGNAL_RE.search(text)) and bool(re.search(r"\d", text))


def _price_score(item: dict) -> tuple[int, int]:
    """Rank results with explicit currency/unit/mandi price signals first."""
    text = f"{item.get('title', '')} {item.get('content', '')}"
    hits = len(_PRICE_SIGNAL_RE.findall(text))
    has_digits = 1 if re.search(r"\d{2,}", text) else 0
    return (has_digits, hits)


def _dedupe_queries(queries: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for q in queries:
        norm = " ".join((q or "").split()).strip()
        key = norm.lower()
        if norm and key not in seen:
            seen.add(key)
            cleaned.append(norm)
    return cleaned


def _run_single_search(client: TavilyClient, query: str, max_results: int) -> list[dict]:
    response = client.search(
        query=query,
        search_depth=settings.tavily_search_depth,
        max_results=max_results,
        include_answer=False,
        timeout=20,
    )
    raw_results = response.get("results", []) if isinstance(response, dict) else []
    items: list[dict] = []
    for item in raw_results:
        url = (item.get("url") or "").strip()
        content = (item.get("content") or "").strip()
        if not url or not content:
            continue
        items.append(
            {
                "title": (item.get("title") or url).strip(),
                "url": url,
                "content": content[:900],
                "published_date": item.get("published_date"),
                "matched_query": query,
            }
        )
    return items


def search_crop_prices(
    query: str,
    fallback_queries: list[str] | None = None,
    max_total_results: int = 10,
) -> list[dict]:
    """
    Versatile multi-query Tavily web search:
      1. Runs the exact-location query first.
      2. Runs alternate/local-term and nearby-market fallback queries whenever
         results are sparse or lack clear price signals.
      3. Deduplicates by URL and ranks snippets with explicit price signals first.
    """
    if not settings.tavily_api_key.strip():
        raise SearchConfigurationError(
            "TAVILY_API_KEY is not configured in .env."
        )

    all_queries = _dedupe_queries([query, *(fallback_queries or [])])[:4]
    if not all_queries:
        return []

    client = TavilyClient(api_key=settings.tavily_api_key)
    per_query_limit = max(3, min(settings.tavily_max_results, 6))

    by_url: dict[str, dict] = {}
    last_error: Exception | None = None

    for idx, q in enumerate(all_queries):
        # After running at least the primary + one alternate query, stop early
        # if we already have plenty of price-rich snippets.
        if idx >= 2:
            price_rich = sum(1 for item in by_url.values() if _has_price_signal(item))
            if price_rich >= 4:
                break

        try:
            batch = _run_single_search(client, q, per_query_limit)
        except Exception as exc:
            logger.warning("Tavily query failed (%s): %s", q, exc)
            last_error = exc
            continue

        for item in batch:
            url = item["url"]
            if url not in by_url:
                by_url[url] = item

    if not by_url and last_error is not None:
        raise last_error

    ranked = sorted(by_url.values(), key=_price_score, reverse=True)
    return ranked[:max_total_results]
