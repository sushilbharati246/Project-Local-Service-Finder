import os
from pathlib import Path

SECRET_KEY = os.environ.get('LSF_SECRET_KEY', 'local-development-only-change-me')
MYSQL_HOST = os.environ.get('LSF_MYSQL_HOST', 'localhost')
MYSQL_PORT = int(os.environ.get('LSF_MYSQL_PORT', '3306'))
MYSQL_USER = os.environ.get('LSF_MYSQL_USER', 'root')
MYSQL_PASSWORD = os.environ.get('LSF_MYSQL_PASSWORD', '9864347426a')
MYSQL_DATABASE = 'local_service_finder1'
UPLOAD_FOLDER = str(Path(__file__).resolve().parent / 'uploads')
