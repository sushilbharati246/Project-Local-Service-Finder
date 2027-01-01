"""US 6.2 - Handle customer reports of providers and reviews."""

import secrets

from flask import abort, flash, redirect, request, session, url_for

from app.models.content_report import ContentReportModel


class ReportController:
    def __init__(self):
        self.report_model = ContentReportModel()

    def submit(self, user):
        if not secrets.compare_digest(
            request.form.get("csrf", ""),
            session.get("csrf", "x"),
        ):
            abort(400, "Invalid form token. Please go back and try again.")

        target_type = request.form.get("target_type", "")
        target_id = request.form.get("target_id", "")
        reason = request.form.get("reason", "")
        details = request.form.get("details", "")

        try:
            self.report_model.create(
                reporter_id=user["id"],
                target_type=target_type,
                target_id=target_id,
                reason=reason,
                details=details,
            )
        except ValueError as error:
            flash(str(error), "error")
        else:
            flash("Thank you. Your report has been submitted for review.", "success")

        if target_type == "provider":
            try:
                provider_id = int(target_id)
            except (TypeError, ValueError):
                abort(400, "Invalid provider ID.")

            return redirect(url_for("profile.provider_profile", provider_id=provider_id))

        return redirect(request.referrer or url_for("profile.provider_list"))
