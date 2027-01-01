from datetime import datetime, timedelta
import pymysql
import config
from app.models.basemodel import BaseModel
from app.models.security import PasswordHasher, DataEncryptor


class UserModel(BaseModel):
    """Everything about the users table."""

    def __init__(self, db=None):
        super().__init__(db)
        self.__hasher = PasswordHasher()
        self.__encryptor = DataEncryptor()

    # ---------- password rules ----------
    def check_password_strength(self, password):
        return self.__hasher.check_strength(password)

    def verify_password(self, user, password):
        return self.__hasher.verify(user["password_hash"], password)

    # ---------- find ----------
    def find_by_email(self, email):
        return self._db.fetch_one("SELECT * FROM users WHERE email = %s", (email,))

    def find_by_id(self, user_id):
        return self._db.fetch_one("SELECT * FROM users WHERE user_id = %s", (user_id,))

    # ---------- create / delete ----------
    def create(self, full_name, email, phone, password, commit=True):
        """Save a new user (password hashed, phone encrypted) and return the new user id."""
        try:
            return self._db.insert(
                "INSERT INTO users (full_name, email, phone_encrypted, password_hash) "
                "VALUES (%s, %s, %s, %s)",
                (full_name, email, self.__encryptor.encrypt(phone), self.__hasher.hash(password)),
                commit=commit,
            )
        except pymysql.err.IntegrityError:
            raise ValueError("An account with this email already exists.")

    def delete(self, user_id):
        """Delete the user. Consents, location and logs are removed too (ON DELETE CASCADE)."""
        return self._db.execute("DELETE FROM users WHERE user_id = %s", (user_id,))

    # ---------- brute-force protection ----------
    def is_locked(self, user):
        return bool(user["locked_until"]) and user["locked_until"] > datetime.now()

    def register_failed_login(self, user_id):
        """Count a wrong password. Returns True if this attempt locked the account."""
        user = self.find_by_id(user_id)
        attempts = user["failed_attempts"] + 1
        locked_until = None
        if attempts >= config.MAX_FAILED_LOGINS:
            locked_until = datetime.now() + timedelta(minutes=config.LOCK_MINUTES)
            attempts = 0
        self._db.execute(
            "UPDATE users SET failed_attempts = %s, locked_until = %s WHERE user_id = %s",
            (attempts, locked_until, user_id),
        )
        return locked_until is not None

    def reset_failed_logins(self, user_id):
        self._db.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL, last_login_at = %s "
            "WHERE user_id = %s",
            (datetime.now(), user_id),
        )

    # ---------- safe view for pages ----------
    def to_public(self, user):
        """Return only what a page may show. The hash and the encrypted phone never leave the model."""
        phone = self.__encryptor.decrypt(user["phone_encrypted"])
        return {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
            "created_at": user["created_at"],
            "last_login_at": user["last_login_at"],
            "has_phone": phone is not None,
            "phone": phone,
            "phone_masked": ("•••• ••• " + phone[-3:]) if phone else None,
        }
