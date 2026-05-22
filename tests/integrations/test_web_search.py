from unittest.mock import MagicMock, patch

from lifecopilot.integrations.web_search import WebSearchService


def test_web_search_returns_hits():
    svc = WebSearchService(enabled=True, max_results=3)
    fake_rows = [
        {"title": "治愈歌单", "body": "适合伤心时听的歌", "href": "https://example.com/a"},
    ]
    with patch("duckduckgo_search.DDGS") as mock_ddgs:
        instance = MagicMock()
        instance.__enter__.return_value = instance
        instance.__exit__.return_value = False
        instance.text.return_value = fake_rows
        mock_ddgs.return_value = instance
        result = svc.search("伤心 听什么歌")
    assert result["backend"] == "duckduckgo"
    assert len(result["hits"]) == 1
    assert "治愈" in result["hits"][0]["snippet"]


def test_web_search_disabled_fallback():
    svc = WebSearchService(enabled=False)
    result = svc.search("测试")
    assert result["backend"] == "fallback"
