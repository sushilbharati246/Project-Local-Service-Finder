import config
from app.models.basemodel import BaseModel


class ConsentModel(BaseModel):
    """What each user has agreed to, plus a permanent history as proof."""

    TYPES = ("privacy_policy", "location")

    def record(self, user_id, consent_type, granted, ip_address=None, commit=True):
        """Save the user's choice and add a line to the history."""
        if consent_type not in self.TYPES:
            raise ValueError("Unknown consent type.")
        flag = 1 if granted else 0
        version = config.POLICY_VERSION
        self._db.execute(
            "INSERT INTO consents (user_id, consent_type, is_granted, policy_version) "
            "VALUES (%s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE is_granted = %s, policy_version = %s",
            (user_id, consent_type, flag, version, flag, version),
            commit=False,
        )
        self._db.execute(
            "INSERT INTO consent_history (user_id, consent_type, action, policy_version, ip_address) "
            "VALUES (%s, %s, %s, %s, %s)",
            (user_id, consent_type, "granted" if granted else "withdrawn", version, ip_address),
            commit=False,
        )
        if commit:
            self._db.commit()

    def has_consent(self, user_id, consent_type):
        row = self._db.fetch_one(
            "SELECT is_granted FROM consents WHERE user_id = %s AND consent_type = %s",
            (user_id, consent_type),
        )
        return bool(row and row["is_granted"])

    def get_all(self, user_id):
        """Return {'privacy_policy': True/False, 'location': True/False}."""
        rows = self._db.fetch_all(
            "SELECT consent_type, is_granted FROM consents WHERE user_id = %s", (user_id,)
        )
        result = {consent_type: False for consent_type in self.TYPES}
        for row in rows:
            result[row["consent_type"]] = bool(row["is_granted"])
        return result

    def history(self, user_id, limit=10):
        return self._db.fetch_all(
            "SELECT consent_type, action, policy_version, created_at FROM consent_history "
            "WHERE user_id = %s ORDER BY created_at DESC, history_id DESC LIMIT %s",
            (user_id, limit),
        )
