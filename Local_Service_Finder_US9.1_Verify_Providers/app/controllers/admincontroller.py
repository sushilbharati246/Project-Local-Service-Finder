"""US 9.1 - Admin: verify providers and manage users."""
import os
import secrets

from flask import (abort, current_app, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)

from app.models.providermodel import NotificationModel, ProviderModel
from app.models.usermodel import UserModel


from .basecontroller import BaseController

class AdminController(BaseController):
    def __init__(self):
        super().__init__()
        self.providers_model = ProviderModel()

    def _reason(self):
        return request.form.get("reason", "").strip()


    # ---- dashboard ---------------------------------------------------------------
    def dashboard(self, admin):
        return render_template("admin_dashboard.html", admin=admin, counts=self.user_model.counts(),
                               pending=self.providers_model.list_providers(status="pending")[:5])


    # ---- provider verification ---------------------------------------------------
    def providers(self, admin):
        status = request.args.get("status", "")
        search = request.args.get("q", "").strip()
        return render_template("admin_providers.html", admin=admin, status=status, search=search,
                               providers=self.providers_model.list_providers(status, search))


    def provider_detail(self, admin, provider_id):
        provider = self.providers_model.get(provider_id) or abort(404)
        return render_template("admin_provider_detail.html", admin=admin, p=provider,
                               docs=self.providers_model.documents(provider_id))


    def view_document(self, admin, doc_id):
        """Show an uploaded ID / certificate to the admin."""
        doc = self.providers_model.document(doc_id) or abort(404)
        folder = current_app.config["UPLOAD_FOLDER"]
        return send_from_directory(folder, os.path.basename(doc["stored_name"]),
                                   download_name=doc["original_name"])


    def approve_provider(self, admin, provider_id):

        provider = self.providers_model.get(provider_id) or abort(404)
        if not self.providers_model.documents(provider_id):
            flash("This provider has not uploaded any documents, so cannot be approved.", "error")
            return redirect(url_for("admin.provider_detail", provider_id=provider_id))

        self.providers_model.set_verification(provider_id, "approved", admin["id"])
        self.notifications_model.add(
            provider["user_id"], "Profile approved",
            "Congratulations! Your documents were verified and your profile now shows the Verified badge.")
        self.user_model.db.commit()
        flash(f"{provider['full_name']} was approved and notified.", "success")
        return redirect(url_for("admin.provider_detail", provider_id=provider_id))


    def reject_provider(self, admin, provider_id):

        provider = self.providers_model.get(provider_id) or abort(404)
        reason = self._reason()
        if not reason or len(reason) > 255:
            flash("A reason is required to reject a provider.", "error")
            return redirect(url_for("admin.provider_detail", provider_id=provider_id))

        self.providers_model.set_verification(provider_id, "rejected", admin["id"], reason)
        self.notifications_model.add(
            provider["user_id"], "Profile rejected",
            f"Your verification was rejected. Reason: {reason}. Please upload correct documents and resubmit.")
        self.user_model.db.commit()
        flash(f"{provider['full_name']} was rejected and notified.", "success")
        return redirect(url_for("admin.provider_detail", provider_id=provider_id))


    # ---- user management ---------------------------------------------------------
    def users(self, admin):
        role = request.args.get("role", "")
        status = request.args.get("status", "")
        search = request.args.get("q", "").strip()
        return render_template("admin_users.html", admin=admin, role=role, status=status,
                               search=search, users=self.user_model.list_users(search, role, status))


    def _back(self):
        nxt = request.form.get("next", "")
        return redirect(nxt if nxt.startswith("/admin/") else url_for("admin.users"))


    def suspend_user(self, admin, user_id):

        target = self.user_model.get_by_id(user_id) or abort(404)
        if target["role"] == "admin":
            flash("Administrator accounts cannot be suspended.", "error")
            return self._back()
        reason = self._reason()
        if not reason or len(reason) > 255:
            flash("Please give a reason for suspending the account.", "error")
            return self._back()

        self.user_model.set_status(user_id, "suspended", reason)
        self.notifications_model.add(user_id, "Account suspended",
                              f"Your account was suspended by an administrator. Reason: {reason}.")
        self.user_model.db.commit()
        flash(f"{target['full_name']} has been suspended.", "success")
        return self._back()


    def reactivate_user(self, admin, user_id):

        target = self.user_model.get_by_id(user_id) or abort(404)
        if target["role"] == "admin":
            abort(403)
        self.user_model.set_status(user_id, "active")
        self.notifications_model.add(user_id, "Account reactivated",
                              "Your account has been reactivated. You can log in again.")
        self.user_model.db.commit()
        flash(f"{target['full_name']} has been reactivated.", "success")
        return self._back()
