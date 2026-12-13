"""Runtime configuration, read from environment variables and an optional `.env` file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- LLM ---------------------------------------------------------------
    # With an OpenRouter key, model names are OpenRouter slugs ("anthropic/claude-sonnet-5.5").
    # Without one, they are passed to Pydantic AI as-is ("anthropic:claude-sonnet-5-5"), which
    # then reads the provider's own key (e.g. ANTHROPIC_API_KEY) from the environment.
    openrouter_api_key: SecretStr | None = None
    specialist_model: str = Field("anthropic/claude-sonnet-5.5", validation_alias="AUDITOR_SPECIALIST_MODEL")
    synthesis_model: str = Field("anthropic/claude-opus-5.5", validation_alias="AUDITOR_SYNTHESIS_MODEL")
    # Used only by the evals, to grade the auditors' work. A different model family from the one
    # being graded, so the grader is not marking its own homework.
    judge_model: str = Field("openai/gpt-6.3-astra", validation_alias="AUDITOR_JUDGE_MODEL")
    agent_retries: int = Field(2, ge=0, le=5, validation_alias="AUDITOR_AGENT_RETRIES")
    agent_timeout_s: float = Field(120, gt=0, validation_alias="AUDITOR_AGENT_TIMEOUT_S")

    # --- Crawling ----------------------------------------------------------
    max_pages: int = Field(3, ge=1, le=5, validation_alias="AUDITOR_MAX_PAGES")
    fetch_timeout_s: float = Field(15, gt=0, validation_alias="AUDITOR_FETCH_TIMEOUT_S")
    max_html_bytes: int = Field(2_000_000, gt=0, validation_alias="AUDITOR_MAX_HTML_BYTES")
    user_agent: str = Field(
        "PaneAuditor/0.1 (website audit tool; respects robots.txt)", validation_alias="AUDITOR_USER_AGENT"
    )
    # Off by default so the server cannot be pointed at localhost or a private network (SSRF).
    allow_private_hosts: bool = Field(False, validation_alias="AUDITOR_ALLOW_PRIVATE_HOSTS")

    # --- Google PageSpeed Insights -------------------------------------------
    # Works without a key on Google's small shared quota; a free key gives you your own.
    pagespeed_enabled: bool = Field(True, validation_alias="AUDITOR_PAGESPEED")
    pagespeed_api_key: SecretStr | None = Field(None, validation_alias="PAGESPEED_API_KEY")
    pagespeed_timeout_s: float = Field(90, gt=0, validation_alias="AUDITOR_PAGESPEED_TIMEOUT_S")

    # --- Observability -----------------------------------------------------
    # A Logfire write token. Read here (so it works from .env, which the Logfire SDK does not load)
    # and handed to logfire.configure(). Without it, traces, logs and metrics stay on this machine.
    logfire_token: SecretStr | None = Field(None, validation_alias="LOGFIRE_TOKEN")
    environment: str = Field("local", validation_alias="AUDITOR_ENV")
    log_level: str = Field("INFO", validation_alias="AUDITOR_LOG_LEVEL")
    log_dir: Path = Field(Path("logs"), validation_alias="AUDITOR_LOG_DIR")
    console_traces: bool = Field(True, validation_alias="AUDITOR_CONSOLE_TRACES")

    # --- Storage -----------------------------------------------------------
    report_dir: Path = Field(Path("data/reports"), validation_alias="AUDITOR_REPORT_DIR")


@lru_cache
def get_settings() -> Settings:
    return Settings()
