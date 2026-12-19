"""Application settings, read from environment variables or a .env file.

Java analogy: a @ConfigurationProperties class. Every knob the agent has lives here,
so nothing is hard-coded deep inside the loop.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which model client to use. "fake" runs a rule-based stand-in, so the whole
    # pipeline works without an API key (handy for demos and CI).
    llm_provider: Literal["anthropic", "fake"] = "anthropic"

    anthropic_model: str = "claude-opus-5-5"
    # Effort trades depth of reasoning against tokens and latency: low | medium | high | xhigh | max.
    anthropic_effort: str = "medium"
    anthropic_max_tokens: int = 16000
    # If the model declines a request for safety reasons, let the API retry it on a
    # fallback model inside the same call (server-side fallback, beta).
    refusal_fallback: bool = True

    # Hard stop for the agent loop, so a confused model cannot spin forever.
    max_agent_iterations: int = 8

    service_name: str = "support-agent"
    environment: str = "dev"
    # Print spans to stdout when no OTLP endpoint is configured.
    trace_to_console: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
