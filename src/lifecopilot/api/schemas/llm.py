from pydantic import BaseModel


class LlmStatusResponse(BaseModel):
    provider: str
    model_type: str
    model_name: str
    has_openai_key: bool
    has_deepseek_key: bool
