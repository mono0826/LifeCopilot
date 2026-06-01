import os

import pytest

os.environ["LIFECOPILOT_API_KEY"] = "test-key"
os.environ["LIFECOPILOT_LLM_PROVIDER"] = "mock"
os.environ["CHROMA_ENABLED"] = "false"
os.environ["NEO4J_ENABLED"] = "false"

from lifecopilot.core.config import reload_settings

reload_settings()


@pytest.fixture
def api_key():
    return "test-key"
