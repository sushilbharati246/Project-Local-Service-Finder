
"""US 9.1 - Admin: verify providers and manage users."""

import os
import secrets

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from app.models.provider import NotificationModel, ProviderModel
from app.models.user import UserModel
from app.models.content_report import ContentReportModel


# ---- CSRF protection ---------------------------------------------------------

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def check_csrf():
    if not secrets.compare_digest(
        request.form.get("csrf", ""),
        session.get("csrf", "x")
    ):
        abort(400, "Invalid form token. Please go back and try again.")


def _reason():
    return request.form.get("reason", "").strip()


def _back():
    nxt = request.form.get("next", "")
    return redirect(
        nxt if nxt.startswith("/admin/") else url_for("admin.users")
    )


# ---- Admin controller --------------------------------------------------------

class AdminController:

    def __init__(self):
        self.usermodel = UserModel()
        self.providermodel = ProviderModel()
        self.notificationmodel = NotificationModel()
        self.reportmodel = ContentReportModel()

    # ---- Dashboard -----------------------------------------------------------

    def dashboard(self, admin):
        return render_template(
            "admin/admin_dashboard.html",
            admin=admin,
            counts=self.usermodel.counts(),
            pending=self.providermodel.list_providers(status="pending")[:5]
        )

    # ---- Provider verification ----------------------------------------------

    def providers(self, admin):
        status = request.args.get("status", "")
        search = request.args.get("q", "").strip()

        return render_template(
            "admin/admin_providers.html",
            admin=admin,
            status=status,
            search=search,
            providers=self.providermodel.list_providers(status, search)
        )

    def provider_detail(self, admin, provider_id):
        provider = self.providermodel.get(provider_id) or abort(404)

        return render_template(
            "admin/admin_provider_detail.html",
            admin=admin,
            p=provider,
            docs=self.providermodel.documents(provider_id)
        )

    def view_document(self, admin, doc_id):
        """Show an uploaded ID or certificate to the admin."""

        doc = self.providermodel.document(doc_id) or abort(404)
        folder = current_app.config["UPLOAD_FOLDER"]

        return send_from_directory(
            folder,
            os.path.basename(doc["stored_name"]),
            download_name=doc["original_name"]
        )

    def approve_provider(self, admin, provider_id):
        check_csrf()

        provider = self.providermodel.get(provider_id) or abort(404)

        if not self.providermodel.documents(provider_id):
            flash(
                "This provider has not uploaded any documents, so cannot be approved.",
                "error"
            )
            return redirect(
                url_for("admin.provider_detail", provider_id=provider_id)
            )

        self.providermodel.set_verification(
            provider_id, "approved", admin["id"]
        )

        self.notificationmodel.add(
            provider["user_id"],
            "Profile approved",
            "Congratulations! Your documents were verified and your profile now shows the Verified badge."
        )

        flash(
            f"{provider['full_name']} was approved and notified.",
            "success"
        )

        return redirect(
            url_for("admin.provider_detail", provider_id=provider_id)
        )

    def reject_provider(self, admin, provider_id):
        check_csrf()

        provider = self.providermodel.get(provider_id) or abort(404)
        reason = _reason()

        if not reason:
            flash(
                "A reason is required to reject a provider.",
                "error"
            )
            return redirect(
                url_for("admin.provider_detail", provider_id=provider_id)
            )

        self.providermodel.set_verification(
            provider_id, "rejected", admin["id"], reason
        )

        self.notificationmodel.add(
            provider["user_id"],
            "Profile rejected",
            f"Your verification was rejected. Reason: {reason}. Please upload correct documents and resubmit."
        )

        flash(
            f"{provider['full_name']} was rejected and notified.",
            "success"
        )

        return redirect(
            url_for("admin.provider_detail", provider_id=provider_id)
        )

    # ---- User management -----------------------------------------------------

    def users(self, admin):
        role = request.args.get("role", "")
        status = request.args.get("status", "")
        search = request.args.get("q", "").strip()

        return render_template(
            "admin/admin_users.html",
            admin=admin,
            role=role,
            status=status,
            search=search,
            users=self.usermodel.list_users(search, role, status)
        )

    def suspend_user(self, admin, user_id):
        check_csrf()

        target = self.usermodel.get_by_id(user_id) or abort(404)

        if target["role"] == "admin":
            flash(
                "Administrator accounts cannot be suspended.",
                "error"
            )
            return _back()

        reason = _reason()

        if not reason:
            flash(
                "Please give a reason for suspending the account.",
                "error"
            )
            return _back()

        self.usermodel.set_status(user_id, "suspended", reason)

        self.notificationmodel.add(
            user_id,
            "Account suspended",
            f"Your account was suspended by an administrator. Reason: {reason}."
        )

        flash(
            f"{target['full_name']} has been suspended.",
            "success"
        )

        return _back()

    def reactivate_user(self, admin, user_id):
        check_csrf()

        target = self.usermodel.get_by_id(user_id) or abort(404)

        self.usermodel.set_status(user_id, "active")

        self.notificationmodel.add(
            user_id,
            "Account reactivated",
            "Your account has been reactivated. You can log in again."
        )

        flash(
            f"{target['full_name']} has been reactivated.",
            "success"
        )

        return _back()

    # ---- Content report management ------------------------------------------

    def reports(self, admin):
        status = request.args.get("status", "").strip()

        if status and status not in ContentReportModel.STATUSES:
            abort(400, "Invalid report status.")

        return render_template(
            "admin/admin_reports.html",
            admin=admin,
            status=status,
            reports=self.reportmodel.list_reports(status)
        )

    def update_report(self, admin, report_id):
        check_csrf()

        self.reportmodel.get_report(report_id) or abort(404)

        status = request.form.get("status", "").strip().lower()
        admin_note = request.form.get("admin_note", "").strip()

        try:
            self.reportmodel.update_status(
                report_id,
                status,
                admin_note
            )
        except ValueError as error:
            flash(str(error), "error")
        else:
            flash(
                f"Report #{report_id} status updated successfully.",
                "success"
            )

        return redirect(url_for("admin.reports"))
