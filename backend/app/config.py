import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    def __init__(self) -> None:
        self.db_host: str = os.getenv("DB_HOST", "127.0.0.1")
        self.db_port: int = int(os.getenv("DB_PORT", "3306"))
        self.db_user: str = os.getenv("DB_USER", "root")
        self.db_password: str = os.getenv("DB_PASSWORD", "")
        self.db_name: str = os.getenv("DB_NAME", "doc_platform")
        self._explicit_db_url: str = os.getenv("DATABASE_URL", "").strip()

        self.app_host: str = os.getenv("APP_HOST", "0.0.0.0")
        self.http_port: int = int(os.getenv("HTTP_PORT", "8000"))
        self.https_port: int = int(os.getenv("HTTPS_PORT", "8443"))
        self.session_expire_hours: int = int(os.getenv("SESSION_EXPIRE_HOURS", "24"))
        self.cookie_name: str = "doc_session_id"

        self.security_defense_enabled: bool = (
            os.getenv("SECURITY_DEFENSE_ENABLED", "false").lower() in ("1", "true", "yes", "on")
        )

        self.cert_file: Path = PROJECT_ROOT / "certs" / "server.crt"
        self.key_file: Path = PROJECT_ROOT / "certs" / "server.key"
        self.frontend_dist: Path = PROJECT_ROOT / "frontend" / "dist"

    @property
    def database_url(self) -> str:
        if self._explicit_db_url:
            return self._explicit_db_url
        user = quote_plus(self.db_user)
        pwd = quote_plus(self.db_password)
        return (
            f"mysql+pymysql://{user}:{pwd}@{self.db_host}:{self.db_port}/"
            f"{self.db_name}?charset=utf8mb4"
        )

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


settings = Settings()
