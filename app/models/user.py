"""User queries for registration, authentication and account administration.

All database access uses parameterised PyMySQL statements; no ORM is used.
"""
from datetime import datetime

from .base_model import BaseModel


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class UserModel(BaseModel):
    def get_by_id(self, user_id):
        return self.db.query("SELECT * FROM users WHERE id = %s", (user_id,), one=True)

    def get_by_email(self, email):
        return self.db.query(
            "SELECT * FROM users WHERE lower(email) = %s",
            (email.strip().lower(),), one=True)

    def get_by_phone(self, phone):
        return self.db.query(
            "SELECT * FROM users WHERE phone = %s", (phone.strip(),), one=True)

    def get_by_identifier(self, identifier):
        identifier = identifier.strip()
        if "@" in identifier:
            return self.get_by_email(identifier)
        return self.get_by_phone(identifier)

    def create(self, full_name, email, phone, password_hash, role="user", verified=0):
        return self.db.execute(
            "INSERT INTO users "
            "(full_name, email, phone, password_hash, role, status, created_at, "
            "is_verified, failed_login_attempts, locked_until) "
            "VALUES (%s, %s, %s, %s, %s, 'active', %s, %s, 0, NULL)",
            (full_name, email.strip().lower() if email else None, phone or None,
             password_hash, role, now(), verified))

    def verify_account(self, user_id):
        self.db.execute("UPDATE users SET is_verified = 1 WHERE id = %s", (user_id,))

    def record_failed_login(self, user_id):
        self.db.execute(
            "UPDATE users SET failed_login_attempts = failed_login_attempts + 1, "
            "locked_until = CASE WHEN failed_login_attempts + 1 >= 5 "
            "THEN DATE_ADD(NOW(), INTERVAL 15 MINUTE) ELSE locked_until END "
            "WHERE id = %s", (user_id,))

    def reset_login_attempts(self, user_id):
        self.db.execute(
            "UPDATE users SET failed_login_attempts = 0, locked_until = NULL "
            "WHERE id = %s", (user_id,))

    def update_password(self, user_id, password_hash):
        self.db.execute(
            "UPDATE users SET password_hash = %s, failed_login_attempts = 0, "
            "locked_until = NULL WHERE id = %s", (password_hash, user_id))

    def list_users(self, search="", role="", status=""):
        sql = "SELECT * FROM users WHERE role <> 'admin'"
        args = []
        if search:
            sql += " AND (full_name LIKE %s OR email LIKE %s OR phone LIKE %s)"
            args += [f"%{search}%"] * 3
        if role:
            sql += " AND role = %s"
            args.append(role)
        if status:
            sql += " AND status = %s"
            args.append(status)
        sql += " ORDER BY created_at DESC, id DESC"
        return self.db.query(sql, args)

    def set_status(self, user_id, status, reason=None):
        self.db.execute(
            "UPDATE users SET status = %s, suspension_reason = %s WHERE id = %s",
            (status, reason if status == "suspended" else None, user_id))

    def counts(self):
        db = self.db
        one = lambda sql: db.query(sql, one=True)["c"]
        return {
            "users": one("SELECT COUNT(*) AS c FROM users WHERE role = 'user'"),
            "providers": one("SELECT COUNT(*) AS c FROM users WHERE role = 'provider'"),
            "suspended": one("SELECT COUNT(*) AS c FROM users WHERE status = 'suspended'"),
            "pending": one("SELECT COUNT(*) AS c FROM providers WHERE verification_status = 'pending'"),
            "approved": one("SELECT COUNT(*) AS c FROM providers WHERE verification_status = 'approved'"),
            "rejected": one("SELECT COUNT(*) AS c FROM providers WHERE verification_status = 'rejected'"),
        }
