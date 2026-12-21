from app.models.basemodel import BaseModel


class AuditModel(BaseModel):
    """Security events (login, consent change, data export...). Holds no email and no IP address."""

    def log(self, event, user_id=None):
        self._db.execute(
            "INSERT INTO security_logs (user_id, event) VALUES (%s, %s)", (user_id, event)
        )

    def recent(self, user_id, limit=8):
        return self._db.fetch_all(
            "SELECT event, created_at FROM security_logs WHERE user_id = %s "
            "ORDER BY created_at DESC, log_id DESC LIMIT %s",
            (user_id, limit),
        )
