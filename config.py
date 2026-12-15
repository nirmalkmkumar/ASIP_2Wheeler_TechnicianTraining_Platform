import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("SPARKL_DATA_DIR", BASE_DIR / "data"))
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = Path(os.environ.get("SPARKL_DB_PATH", DATA_DIR / "sparkl.db"))
SECRET_PATH = DATA_DIR / "secret.key"
STATIC_DIR = BASE_DIR / "static"

APP_NAME = "SparkL"
APP_SUBTITLE = "Two-Wheeler Technician Training Management Platform"
APP_TAGLINE = "Learn. Practise. Prove."

DEFAULT_HOST = os.environ.get("SPARKL_HOST", "0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("PORT", os.environ.get("SPARKL_PORT", "8080")))

SESSION_COOKIE_NAME = "sparkl_session"
SESSION_DURATION_HOURS = 24

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB per image
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png"}

DEFAULT_ADMIN_EMAIL = os.environ.get("SPARKL_ADMIN_EMAIL", "admin@sparkl.local")
DEFAULT_ADMIN_PASSWORD = os.environ.get("SPARKL_ADMIN_PASSWORD", "SparkL@2026")
DEFAULT_ADMIN_NAME = "Workshop Administrator"


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def get_secret_key() -> bytes:
    ensure_directories()
    if SECRET_PATH.exists():
        return SECRET_PATH.read_bytes().strip()
    key = secrets.token_hex(32).encode("utf-8")
    SECRET_PATH.write_bytes(key)
    return key
