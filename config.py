import os
import secrets
from pathlib import Path

class Config:
    SECRET_KEY = os.getenv("LSF_SECRET_KEY") or secrets.token_hex(32)
    MYSQL_HOST = os.getenv("LSF_MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("LSF_MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("LSF_MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("LSF_MYSQL_PASSWORD", "9864347426a")
    MYSQL_DB = os.getenv("LSF_MYSQL_DB", "local_service_finder_merged")
    UPLOAD_FOLDER = str(Path(__file__).resolve().parent / "uploads")
    PER_PAGE = 10
