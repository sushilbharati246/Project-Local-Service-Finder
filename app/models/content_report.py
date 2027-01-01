"""US 6.2 - Report fake or inappropriate providers and reviews."""

from app.models.base_model import BaseModel
from app.models.user import now


class ContentReportModel(BaseModel):
    REASONS = (
        "Fake or misleading",
        "Inappropriate content",
        "Spam",
        "Harassment or abuse",
        "Other",
    )

    STATUSES = ("open", "reviewing", "resolved", "dismissed")

    @staticmethod
    def validate(target_type, target_id, reason, details=""):
        target_type = str(target_type).strip().lower()
        reason = str(reason).strip()
        details = str(details or "").strip()

        if target_type not in ("provider", "review"):
            raise ValueError("Invalid report target.")

        try:
            target_id = int(target_id)
        except (TypeError, ValueError):
            raise ValueError("Invalid report target.")

        if target_id <= 0:
            raise ValueError("Invalid report target.")

        if reason not in ContentReportModel.REASONS:
            raise ValueError("Please select a valid report reason.")

        if len(details) > 1000:
            raise ValueError("Additional details must be 1000 characters or fewer.")

        return target_type, target_id, reason, details

    def create(self, reporter_id, target_type, target_id, reason, details=""):
        target_type, target_id, reason, details = self.validate(
            target_type, target_id, reason, details
        )

        if target_type == "provider":
            target = self.db.query(
                "SELECT id FROM providers WHERE id = %s",
                (target_id,),
                one=True,
            )
        else:
            target = self.db.query(
                "SELECT id FROM reviews WHERE id = %s",
                (target_id,),
                one=True,
            )

        if not target:
            raise ValueError("The item you are reporting could not be found.")

        return self.db.execute(
            "INSERT INTO content_reports "
            "(reporter_id, target_type, target_id, reason, details, status, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, 'open', %s, %s)",
            (reporter_id, target_type, target_id, reason, details or None, now(), now()),
        )

    def list_reports(self, status=""):
        sql = (
            "SELECT cr.*, u.full_name AS reporter_name, u.email AS reporter_email "
            "FROM content_reports cr "
            "JOIN users u ON u.id = cr.reporter_id"
        )
        args = []

        if status:
            if status not in self.STATUSES:
                raise ValueError("Invalid report status.")
            sql += " WHERE cr.status = %s"
            args.append(status)

        sql += " ORDER BY cr.created_at DESC, cr.id DESC"
        return self.db.query(sql, args)

    def get_report(self, report_id):
        return self.db.query(
            "SELECT cr.*, u.full_name AS reporter_name, u.email AS reporter_email "
            "FROM content_reports cr "
            "JOIN users u ON u.id = cr.reporter_id "
            "WHERE cr.id = %s",
            (report_id,),
            one=True,
        )

    def update_status(self, report_id, status, admin_note=""):
        status = str(status).strip().lower()
        admin_note = str(admin_note or "").strip()

        if status not in self.STATUSES:
            raise ValueError("Invalid report status.")

        if len(admin_note) > 1000:
            raise ValueError("Admin note must be 1000 characters or fewer.")

        return self.db.execute(
            "UPDATE content_reports "
            "SET status = %s, admin_note = %s, updated_at = %s "
            "WHERE id = %s",
            (status, admin_note or None, now(), report_id),
        )
