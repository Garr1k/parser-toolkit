from parser_toolkit.markdown_site import CrawlTarget, normalize_markdown_result


def test_normalize_markdown_result_accepts_common_crawl4ai_shape():
    target = CrawlTarget(url="https://example.com/page")
    result = type("Result", (), {"markdown": "# Title\nBody", "success": True})()

    record = normalize_markdown_result(target, result)

    assert record["source_url"] == "https://example.com/page"
    assert record["source_type"] == "web_markdown"
    assert record["markdown"] == "# Title\nBody"
    assert record["success"] is True


def test_normalize_markdown_result_falls_back_to_text_field():
    target = CrawlTarget(url="https://example.com/page")
    result = {"text": "plain text", "success": False, "error": "blocked"}

    record = normalize_markdown_result(target, result)

    assert record["markdown"] == "plain text"
    assert record["success"] is False
    assert record["error"] == "blocked"
