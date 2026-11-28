import os
from typing import List

class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:secret@localhost:5432/incident_ledger")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "http://mac-studio:11434/v1")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "inkling-2-mini:26b-a5b")
    LLM_TIMEOUT_SECONDS: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    OFFLINE_MODE: bool = os.getenv("OFFLINE_MODE", "false").lower() == "true"
    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    CORS_ORIGINS: List[str] = os.getenv("CORS_ORIGINS", '["http://localhost:5173", "http://127.0.0.1:5173"]').replace('[', '').replace(']', '').replace('"', '').split(',')

    def __init__(self):
        self.CORS_ORIGINS = [origin.strip() for origin in self.CORS_ORIGINS]

settings = Settings()
