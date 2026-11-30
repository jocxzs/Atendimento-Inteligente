import os

from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

class Settings(BaseSettings):
    load_dotenv()   
    gemini_api_key: str = os.getenv("GEMINI_API_KEY")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
settings = Settings()