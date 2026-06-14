from pathlib import Path

from parser_toolkit.cli import main


def test_firecrawl_scrape_command_writes_rag_outputs(monkeypatch, tmp_path: Path, capsys):
    def fake_scrape(url, *, output_dir=None, max_words=800, overlap_words=80):
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        result = {"jsonl": out / "web_chunks.jsonl", "markdown": out / "web_readable.md", "manifest": out / "web_manifest.json", "raw": out / "web_raw_documents.json"}
        for path in result.values():
            path.write_text("ok", encoding="utf-8")
        return result

    monkeypatch.setattr("parser_toolkit.cli.firecrawl_scrape_to_rag", fake_scrape)

    code = main(["firecrawl-scrape", "--url", "https://example.com", "--output-dir", str(tmp_path)])

    assert code == 0
    assert (tmp_path / "web_chunks.jsonl").exists()
    assert "Firecrawl RAG written" in capsys.readouterr().out


def test_firecrawl_search_command_passes_query_limit_and_output(monkeypatch, tmp_path: Path):
    calls = {}

    def fake_search(query, *, output_dir=None, limit=5, max_words=800, overlap_words=80):
        calls.update({"query": query, "output_dir": output_dir, "limit": limit})
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        return {"jsonl": out / "web_chunks.jsonl", "markdown": out / "web_readable.md", "manifest": out / "web_manifest.json", "raw": out / "web_raw_documents.json"}

    monkeypatch.setattr("parser_toolkit.cli.firecrawl_search_to_rag", fake_search)

    code = main(["firecrawl-search", "--query", "youtube 2026", "--limit", "3", "--output-dir", str(tmp_path)])

    assert code == 0
    assert calls == {"query": "youtube 2026", "output_dir": str(tmp_path), "limit": 3}


def test_firecrawl_crawl_command_passes_guardrail_limit(monkeypatch, tmp_path: Path):
    calls = {}

    def fake_crawl(url, *, output_dir=None, limit=20, max_depth=None, include_paths=None, exclude_paths=None, max_words=800, overlap_words=80):
        calls.update({"url": url, "limit": limit, "max_depth": max_depth, "include_paths": include_paths, "exclude_paths": exclude_paths})
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        return {"jsonl": out / "web_chunks.jsonl", "markdown": out / "web_readable.md", "manifest": out / "web_manifest.json", "raw": out / "web_raw_documents.json"}

    monkeypatch.setattr("parser_toolkit.cli.firecrawl_crawl_to_rag", fake_crawl)

    code = main([
        "firecrawl-crawl", "--url", "https://example.com/docs", "--limit", "7", "--max-depth", "2",
        "--include-path", "/docs/*", "--exclude-path", "/blog/*", "--output-dir", str(tmp_path),
    ])

    assert code == 0
    assert calls == {"url": "https://example.com/docs", "limit": 7, "max_depth": 2, "include_paths": ["/docs/*"], "exclude_paths": ["/blog/*"]}
