from lifecopilot.agent.routing import get_strategy_hint


def test_sad_song_hint_allows_dual_path():
    hint = get_strategy_hint("伤心的时候听什么歌曲")
    assert "内置" in hint or "直接" in hint
    assert "web_search" in hint or "联网" in hint


def test_latest_hint_prefers_web():
    hint = get_strategy_hint("2025年最新热门悲伤歌单排行")
    assert "web_search" in hint
