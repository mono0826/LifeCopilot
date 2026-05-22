import os

import pytest

os.environ["LIFECOPILOT_API_KEY"] = "test-key"
os.environ["LIFECOPILOT_LLM_PROVIDER"] = "mock"

from lifecopilot.core.config import reload_settings

reload_settings()


@pytest.fixture
def api_key():
    return "test-key"
