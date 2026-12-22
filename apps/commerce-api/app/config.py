from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str = "sqlite:///./twiggy.db"
    JWT_SECRET: str = "twiggy-dev-secret-change-me-0000000000000000"
    JWT_ALG: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 10080
    DATA_DIR: str = "../../data"

    @property
    def data_path(self) -> Path:
        return Path(self.DATA_DIR).resolve()

settings = Settings()
