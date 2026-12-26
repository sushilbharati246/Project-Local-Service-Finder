
class Config:
    SECRET_KEY = "change-this-to-a-random-secret-key"
    UPLOAD_FOLDER = "uploads"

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
