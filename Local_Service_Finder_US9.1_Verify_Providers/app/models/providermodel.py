"""Provider verification, uploaded documents and notifications."""
from .basemodel import BaseModel
from .usermodel import now

_SELECT = (
    "SELECT p.*, u.full_name, u.email, u.status AS account_status, u.suspension_reason "
    "FROM providers p JOIN users u ON u.id = p.user_id"
)


class ProviderModel(BaseModel):
    def list_providers(self, status="", search=""):
        sql = _SELECT + " WHERE 1=1"
        args = []
        if status:
            sql += " AND p.verification_status = %s"
            args.append(status)
        if search:
            sql += " AND (u.full_name LIKE %s OR u.email LIKE %s OR p.category LIKE %s OR p.location LIKE %s)"
            args += [f"%{search}%"] * 4
        sql += " ORDER BY CASE p.verification_status WHEN 'pending' THEN 0 ELSE 1 END, p.created_at DESC"
        return self.db.fetch_all(sql, args)

    def get(self, provider_id):
        return self.db.fetch_one(_SELECT + " WHERE p.id = %s", (provider_id,))

    def documents(self, provider_id):
        return self.db.fetch_all(
            "SELECT * FROM provider_documents WHERE provider_id = %s ORDER BY doc_type, id",
            (provider_id,))

    def document(self, doc_id):
        return self.db.fetch_one("SELECT * FROM provider_documents WHERE id = %s", (doc_id,))

    def add_document(self, provider_id, doc_type, original_name, stored_name):
        return self.db.execute(
            "INSERT INTO provider_documents (provider_id, doc_type, original_name, stored_name, uploaded_at) "
            "VALUES (%s, %s, %s, %s, %s)", (provider_id, doc_type, original_name, stored_name, now()))

    def create(self, user_id, category, experience_years, location, phone):
        return self.db.execute(
            "INSERT INTO providers (user_id, category, experience_years, location, phone, "
            "verification_status, created_at) VALUES (%s, %s, %s, %s, %s, 'pending', %s)",
            (user_id, category, experience_years, location, phone, now()))

    def set_verification(self, provider_id, status, admin_id, reason=None):
        self.db.execute(
            "UPDATE providers SET verification_status = %s, rejection_reason = %s, "
            "reviewed_by = %s, reviewed_at = %s WHERE id = %s",
            (status, reason if status == "rejected" else None, admin_id, now(), provider_id))


class NotificationModel(BaseModel):
    def add(self, user_id, title, message):
        self.db.execute(
            "INSERT INTO notifications (user_id, title, message, is_read, created_at) "
            "VALUES (%s, %s, %s, 0, %s)", (user_id, title, message, now()))

    def for_user(self, user_id):
        return self.db.fetch_all(
            "SELECT * FROM notifications WHERE user_id = %s ORDER BY id DESC", (user_id,))

    def unread_count(self, user_id):
        return self.db.fetch_one(
            "SELECT COUNT(*) AS c FROM notifications WHERE user_id = %s AND is_read = 0", (user_id,))["c"]

    def mark_all_read(self, user_id):
        self.db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (user_id,))
