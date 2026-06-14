from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class BrowserPageConfig:
    url: str
    wait_for_selector: str | None = None
    wait_until: str = "networkidle"
    timeout_ms: int = 30_000


def build_wait_plan(config: BrowserPageConfig) -> dict:
    if not config.url.startswith(("http://", "https://")):
        raise ValueError("Only http/https URLs are supported")
    return {
        "url": config.url,
        "wait_until": config.wait_until,
        "selector": config.wait_for_selector,
    }


def parse_js_page(
    config: BrowserPageConfig,
    output_json: str | Path,
    *,
    text_selector: str = "body",
    headless: bool = True,
) -> dict:
    """Render a JS page with Playwright and save extracted text/html metadata."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is required: python -m pip install playwright && playwright install chromium") from exc

    build_wait_plan(config)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page()
        page.goto(config.url, wait_until=config.wait_until, timeout=config.timeout_ms)
        if config.wait_for_selector:
            page.locator(config.wait_for_selector).wait_for(timeout=config.timeout_ms)
        text = page.locator(text_selector).inner_text(timeout=config.timeout_ms)
        title = page.title()
        html = page.content()
        browser.close()

    record = {
        "source_type": "js_page",
        "source_url": config.url,
        "title": title,
        "text": text,
        "html": html,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
    }
    out = Path(output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record
