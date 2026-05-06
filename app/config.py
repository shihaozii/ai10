from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    anthropic_base_url: str | None = None  # 第三方 API 地址，为空则用官方地址
    jwt_secret: str = "change-me"
    admin_password: str = "admin"
    database_path: str = "data/chat.db"
    daily_token_limit: int = 0  # 0 = unlimited

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
