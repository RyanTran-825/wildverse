"""Cấu hình ứng dụng, đọc từ biến môi trường hoặc file .env.

Vì sao không viết thẳng mật khẩu vào code? Vì code được đưa lên GitHub công khai,
còn .env thì nằm trong .gitignore. Mỗi môi trường (máy bạn, CI, production)
chỉ cần một .env khác nhau, code giữ nguyên.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Tìm .env ở thư mục hiện tại (backend/) rồi ở thư mục gốc dự án.
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_env: str = "local"
    database_url: str = "postgresql+psycopg://wildverse:wildverse@localhost:5434/wildverse"
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Đọc cấu hình một lần rồi dùng lại (cache)."""
    return Settings()
