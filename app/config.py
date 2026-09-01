from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "Finance Dashboard API"
    VERSION: str = "1.0.0"
    DEBUG: bool = True

    # JWT
    JWT_SECRET: str = "finance_dev_secret_change_in_prod"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_DAYS: int = 7

    # DB — SQLite file, auto-created in data/
    DATABASE_URL: str = "data/finance.db"

    class Config:
        env_file = ".env"


settings = Settings()
