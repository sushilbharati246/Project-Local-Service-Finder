import re
from cryptography.fernet import Fernet, InvalidToken
from werkzeug.security import generate_password_hash, check_password_hash
import config


class PasswordHasher:
    """Passwords are never stored: only a salted one-way hash (scrypt) is saved."""

    MIN_LENGTH = 8

    def hash(self, password):
        return generate_password_hash(password)

    def verify(self, password_hash, password):
        return check_password_hash(password_hash, password)

    def check_strength(self, password):
        """Return a list of problems (empty list = strong enough)."""
        problems = []
        if len(password) < self.MIN_LENGTH:
            problems.append(f"at least {self.MIN_LENGTH} characters")
        if not re.search(r"[A-Za-z]", password):
            problems.append("a letter")
        if not re.search(r"\d", password):
            problems.append("a number")
        return problems


class DataEncryptor:
    """Encrypts sensitive values (phone, location) so MySQL only ever holds unreadable text."""

    def __init__(self, key=None):
        self.__fernet = Fernet((key or config.ENCRYPTION_KEY).encode())

    def encrypt(self, plain_text):
        if plain_text is None or str(plain_text) == "":
            return None
        return self.__fernet.encrypt(str(plain_text).encode()).decode()

    def decrypt(self, token):
        if not token:
            return None
        try:
            return self.__fernet.decrypt(token.encode()).decode()
        except InvalidToken:
            return None
