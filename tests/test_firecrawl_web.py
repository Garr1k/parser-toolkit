import json
from pathlib import Path

import pytest

from parser_toolkit.firecrawl_web import (
    FirecrawlClient,
    FirecrawlConfig,
    chunk_markdown_records,
    load_dotenv_values,
    normalize_firecrawl_document,
    write_web_rag_outputs,
)


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload, ensure_ascii=False)

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"method": "POST", "url": url, "headers": headers, "json": json, "timeout": timeout})
        if url.endswith("/v1/scrape"):
            return FakeResponse({"success": True, "data": {"markdown": "# Title\nBody", "metadata": {"title": "Title", "sourceURL": json["url"]}}})
        if url.endswith("/v1/search"):
            return FakeResponse({"success": True, "data": [{"url": "https://a.test", "title": "A", "markdown": "Alpha text"}]})
        if url.endswith("/v1/crawl"):
            return FakeResponse({"success": True, "data": [{"url": "https://a.test/1", "markdown": "Page one"}]})
        return FakeResponse({}, 404)


def test_load_dotenv_values_reads_simple_env_file(tmp_path: Path):
    env = tmp_path / ".env"
    env.write_text("FIRECRAWL_API_KEY=dummy-firecrawl-key\nOTHER=value\n", encoding="utf-8")

    values = load_dotenv_values(env)

    assert values["FIRECRAWL_API_KEY"] == "dummy-firecrawl-key"


def test_client_requires_api_key():
    with pytest.raises(ValueError, match="FIRECRAWL_API_KEY"):
        FirecrawlConfig(api_key="")


def test_scrape_calls_firecrawl_api_and_returns_payload():
    session = FakeSession()
    key = "dummy-firecrawl-key"
    client = FirecrawlClient(FirecrawlConfig(api_key=key), session=session)

    payload = client.scrape("https://example.com")

    assert payload["success"] is True
    assert session.calls[0]["url"].endswith("/v1/scrape")
    assert session.calls[0]["headers"]["Authorization"] == f"Bearer {key}"
    assert session.calls[0]["json"]["formats"] == ["markdown"]


def test_search_requests_full_markdown_results_with_limit():
    session = FakeSession()
    key = "dummy-firecrawl-key"
    client = FirecrawlClient(FirecrawlConfig(api_key=key), session=session)

    payload = client.search("youtube 2026", limit=3)

    assert payload["success"] is True
    assert session.calls[0]["url"].endswith("/v1/search")
    assert session.calls[0]["json"]["query"] == "youtube 2026"
    assert session.calls[0]["json"]["limit"] == 3
    assert session.calls[0]["json"]["scrapeOptions"]["formats"] == ["markdown"]


def test_normalize_firecrawl_document_supports_nested_data_shape():
    payload = {"data": {"markdown": "# Hello", "metadata": {"title": "Hello", "sourceURL": "https://x.test"}}}

    doc = normalize_firecrawl_document(payload, fallback_url="https://fallback.test")

    assert doc["source_url"] == "https://x.test"
    assert doc["title"] == "Hello"
    assert doc["markdown"] == "# Hello"
    assert doc["source_type"] == "web_firecrawl"


def test_chunk_markdown_records_makes_analyze_rag_compatible_chunks():
    docs = [{"source_url": "https://x.test", "title": "X", "markdown": "one two three four five six"}]

    chunks = chunk_markdown_records(docs, max_words=4, overlap_words=1)

    assert len(chunks) == 2
    assert chunks[0]["source_type"] == "web_firecrawl"
    assert chunks[0]["source_url"] == "https://x.test"
    assert chunks[0]["text"] == "one two three four"
    assert chunks[1]["text"] == "four five six"


def test_write_web_rag_outputs_creates_jsonl_markdown_and_manifest(tmp_path: Path):
    docs = [{"source_url": "https://x.test", "title": "X", "markdown": "one two three four"}]

    result = write_web_rag_outputs(docs, tmp_path / "web", max_words=10, overlap_words=0)

    assert result["jsonl"].exists()
    assert result["markdown"].exists()
    assert result["manifest"].exists()
    assert json.loads(result["jsonl"].read_text(encoding="utf-8").splitlines()[0])["source_url"] == "https://x.test"
    assert "https://x.test" in result["markdown"].read_text(encoding="utf-8")
