from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "Hotel Food Intelligence & Waste Management System"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    JWT_SECRET_KEY: str = "dev-only-change-before-production-secret-key-256bit"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    DATABASE_URL: str = "mysql+pymysql://root:@127.0.0.1:3307/hotel_food_intelligence"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    ML_MODELS_DIR: str = str(ROOT_DIR / "ml" / "saved_models")
    ML_DATASETS_DIR: str = str(ROOT_DIR / "ml" / "datasets")

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()

