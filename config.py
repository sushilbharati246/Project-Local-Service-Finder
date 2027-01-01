
class Config:
    SECRET_KEY = "change-this-to-a-random-secret-key"
    UPLOAD_FOLDER = "uploads"
    SECRET_KEY = os.getenv("LSF_SECRET_KEY")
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

    # Encryption key
    ENCRYPTION_KEY = "_3PuZvtZ3h8hVFzsnZqIycUZCuXxnE9pbDzC9J5rShk="

    # MySQL Database Settings
    MYSQL_HOST = "localhost"
    MYSQL_USER = "root"
    MYSQL_PASSWORD = "whataboutme"
    MYSQL_DATABASE = "local_service_finder"

    # Security & Privacy Settings
    USE_HTTPS = True
    POLICY_VERSION = "1.0"
    SESSION_MINUTES = 30
    MAX_FAILED_LOGINS = 5
    LOCK_MINUTES = 15

    # Search with Suggestions
    SEARCH_MAX_LENGTH = 60
    SUGGESTION_LIMIT = 8
    RESULT_LIMIT = 30
# Backward compatibility for modules using config.MYSQL_HOST
MYSQL_HOST = Config.MYSQL_HOST
MYSQL_USER = Config.MYSQL_USER
MYSQL_PASSWORD = Config.MYSQL_PASSWORD
MYSQL_DATABASE = Config.MYSQL_DATABASE
USE_HTTPS = Config.USE_HTTPS
