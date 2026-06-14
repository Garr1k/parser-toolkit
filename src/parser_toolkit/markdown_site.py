from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CrawlTarget:
    url: str


def _get_field(obj: Any, name: str, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def normalize_markdown_result(target: CrawlTarget, result: Any) -> dict:
    markdown = _get_field(result, "markdown") or _get_field(result, "text") or _get_field(result, "cleaned_html") or ""
    success = bool(_get_field(result, "success", True))
    error = _get_field(result, "error")
    return {
        "source_type": "web_markdown",
        "source_url": target.url,
        "markdown": markdown,
        "success": success,
        "error": error,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
    }


async def crawl_url_to_markdown_async(target: CrawlTarget) -> dict:
    """Use Crawl4AI to fetch a URL as markdown without LLM analysis tokens."""
    try:
        from crawl4ai import AsyncWebCrawler
    except ImportError as exc:
        raise RuntimeError("Crawl4AI is required: python -m pip install crawl4ai") from exc

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(url=target.url)
    return normalize_markdown_result(target, result)


def crawl_url_to_markdown(target: CrawlTarget, output_json: str | Path | None = None) -> dict:
    record = asyncio.run(crawl_url_to_markdown_async(target))
    if output_json:
        out = Path(output_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record
