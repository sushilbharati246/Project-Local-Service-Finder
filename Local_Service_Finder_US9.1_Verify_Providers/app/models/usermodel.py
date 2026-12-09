"""User queries: lookup, listing, suspend / reactivate."""
from datetime import datetime

from .basemodel import BaseModel


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class UserModel(BaseModel):
    def get_by_id(self, user_id):
        return self.db.fetch_one("SELECT * FROM users WHERE id = %s", (user_id,))

    def get_by_email(self, email):
        return self.db.fetch_one("SELECT * FROM users WHERE lower(email) = %s", (email.strip().lower(),))

    def create(self, full_name, email, phone, password_hash, role="user"):
        return self.db.execute(
            "INSERT INTO users (full_name, email, phone, password_hash, role, status, created_at) "
            "VALUES (%s, %s, %s, %s, %s, 'active', %s)",
            (full_name, email.strip().lower(), phone, password_hash, role, now()))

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
        return self.db.fetch_all(sql, args)

    def set_status(self, user_id, status, reason=None):
        self.db.execute(
            "UPDATE users SET status = %s, suspension_reason = %s WHERE id = %s",
            (status, reason if status == "suspended" else None, user_id))

    def counts(self):
        db = self.db
        one = lambda sql: db.fetch_one(sql)["c"]
        return {
            "users": one("SELECT COUNT(*) AS c FROM users WHERE role = 'user'"),
            "providers": one("SELECT COUNT(*) AS c FROM users WHERE role = 'provider'"),
            "suspended": one("SELECT COUNT(*) AS c FROM users WHERE status = 'suspended'"),
            "pending": one("SELECT COUNT(*) AS c FROM providers WHERE verification_status = 'pending'"),
            "approved": one("SELECT COUNT(*) AS c FROM providers WHERE verification_status = 'approved'"),
            "rejected": one("SELECT COUNT(*) AS c FROM providers WHERE verification_status = 'rejected'"),
        }
