import pytest

from parser_toolkit.js_site import BrowserPageConfig, build_wait_plan


def test_build_wait_plan_defaults_to_networkidle_and_optional_selector():
    config = BrowserPageConfig(url="https://example.com", wait_for_selector="main")

    plan = build_wait_plan(config)

    assert plan == {"url": "https://example.com", "wait_until": "networkidle", "selector": "main"}


def test_build_wait_plan_rejects_non_http_urls():
    with pytest.raises(ValueError, match="http"):
        build_wait_plan(BrowserPageConfig(url="file:///tmp/a.html"))
