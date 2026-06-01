from lifecopilot.core.config import get_settings, reload_settings


def test_get_settings_loads_env():
    reload_settings()
    s = get_settings()
    assert s.port == 8000
    assert s.llm_provider in ("mock", "openai", "deepseek")
    assert s.project_root.name == "LifeCopilot"
