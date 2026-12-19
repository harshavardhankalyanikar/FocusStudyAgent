from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Locate root directory containing .env
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent

class Settings(BaseSettings):
    PYTHON_ENV: str = "development"
    FASTAPI_HOST: str = "127.0.0.1"
    FASTAPI_PORT: int = 8000
    
    # Security & Cryptography
    SECRET_KEY: str = "focus_study_agent_super_secure_random_key_min_32_bytes_3894729384723"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PAIRING_CODE_EXPIRE_MINUTES: int = 5
    
    # Database
    DATABASE_URL: str = "sqlite:///./focus_study_agent.db"
    
    # Agent & Scheduling
    AI_AGENT_AUTONOMY_LEVEL: str = "supervised"
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"
    DEBUG: bool = False

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
