import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "PixelCraft AI — Autonomous Photo Editing Agent"
    APP_VERSION: str = "1.0.0"
    OUTPUT_DIR: str = "outputs"
    DEFAULT_BASE_URL: str = "https://api.groq.com/openai/v1"
    DEFAULT_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
os.makedirs(settings.OUTPUT_DIR, exist_ok=True)
