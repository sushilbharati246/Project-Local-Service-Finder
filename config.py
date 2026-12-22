SECRET_KEY = "change-this-to-a-random-secret-key"

# Key used to encrypt sensitive data (phone number, location) before it goes into MySQL.
# Make your own:  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# If you lose or change this key, data that was already encrypted can no longer be read.
ENCRYPTION_KEY = "_3PuZvtZ3h8hVFzsnZqIycUZCuXxnE9pbDzC9J5rShk="

# MySQL Database Settings
MYSQL_HOST = "localhost"
MYSQL_USER = "root"
MYSQL_PASSWORD = "whataboutme"
MYSQL_DATABASE = "local_service_finder"

# Security & Privacy Settings (User Story 10.1)
USE_HTTPS = True          # run.py serves the app over HTTPS (self-signed certificate for development)
POLICY_VERSION = "1.0"    # saved with every consent so we know which policy the user agreed to
SESSION_MINUTES = 30      # automatic logout after this much time
MAX_FAILED_LOGINS = 5     # wrong passwords allowed before the account is locked
LOCK_MINUTES = 15         # how long the account stays locked

# Search with Suggestions (User Story 2.2)
SEARCH_MAX_LENGTH = 60        # longest search text accepted
SUGGESTION_LIMIT = 8          # suggestions shown while typing
RESULT_LIMIT = 30             # providers shown on the results page
