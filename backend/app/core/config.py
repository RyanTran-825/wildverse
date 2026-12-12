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

    # Dịch bài sang tiếng Việt bằng AI. Không có key nào: tắt tính năng dịch (trang hiện bản gốc).
    # translate_provider: auto (Gemini nếu có key, không thì Claude) | gemini | claude
    translate_provider: str = "auto"
    gemini_api_key: str | None = None  # gói miễn phí của Google AI Studio
    gemini_model: str = "gemini-3.8-flash"
    anthropic_api_key: str | None = None  # Claude, tính phí theo lượng chữ
    claude_model: str = "claude-sonnet-5-5"
    # Giới hạn số bài dịch mỗi ngày (mỗi lần khởi động lại backend thì đếm lại), tránh tốn phí
    translate_daily_limit: int = 100

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Đọc cấu hình một lần rồi dùng lại (cache)."""
    return Settings()
