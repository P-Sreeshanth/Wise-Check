from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    wikipedia_max_results: int = 3
    pubmed_max_results: int = 3
    request_timeout_seconds: int = 30


settings = Settings()
