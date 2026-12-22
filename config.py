import os
import secrets
from pathlib import Path
from datetime import timedelta

class Config:
    SECRET_KEY = os.getenv("LSF_SECRET_KEY") or secrets.token_hex(32)
    PERMANENT_SESSION_LIFETIME = timedelta(days=365)
    SESSION_REFRESH_EACH_REQUEST = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Enable secure cookies when serving the application over HTTPS.
    SESSION_COOKIE_SECURE = os.getenv("LSF_HTTPS", "0") == "1"
    MYSQL_HOST = os.getenv("LSF_MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("LSF_MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("LSF_MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("LSF_MYSQL_PASSWORD", "")
    MYSQL_DB = os.getenv("LSF_MYSQL_DB", "local_service_finder_merged")
    UPLOAD_FOLDER = str(Path(__file__).resolve().parent / "uploads")
    PER_PAGE = 10

    @staticmethod
    def load_secret_key(instance_path):
        """Keep a private signing key across local Flask restarts."""
        folder = Path(instance_path)
        folder.mkdir(parents=True, exist_ok=True)
        key_path = folder / "secret_key"
        try:
            fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as key_file:
                key_file.write(secrets.token_hex(32))
        key = key_path.read_text(encoding="utf-8").strip()
        if not key:
            raise RuntimeError("Session secret key file is empty. Restore or remove it and restart.")
        return key
