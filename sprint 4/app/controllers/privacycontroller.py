import json
from flask import render_template, request, flash, redirect, url_for, session, jsonify, Response
from app.controllers.basecontroller import BaseController
from app.models.usermodel import UserModel
from app.models.consentmodel import ConsentModel
from app.models.locationmodel import LocationModel
from app.models.auditmodel import AuditModel


class PrivacyController(BaseController):
    """User Story 10.1: consent, location, data export and account deletion."""

    def __init__(self):
        pass

    def policy(self):
        return render_template("policy.html")

    @BaseController.login_required
    def settings(self):
        account = self.load_account()
        if account is None:
            return self.force_logout()
        user, consents, location = account
        with ConsentModel() as consent_model:
            history = consent_model.history(self.user_id)
            logs = AuditModel(consent_model.db).recent(self.user_id)
        return render_template("settings.html", user=user, consents=consents,
                               location=location, history=history, logs=logs)

    @BaseController.login_required
    def update_consent(self):
        data = request.get_json(silent=True) or {}
        consent_type = data.get("consent_type")
        granted = data.get("granted") is True

        if consent_type != "location":
            return jsonify(ok=False, message="The privacy policy consent is needed to use the service. "
                                             "You can withdraw it by deleting your account."), 400

        with ConsentModel() as consents:
            consents.record(self.user_id, "location", granted, self.client_ip)
            if not granted:
                LocationModel(consents.db).delete(self.user_id)  # withdrawn consent = stored location removed

        self.audit("location_consent_granted" if granted else "location_consent_withdrawn")
        message = ("Location consent saved. We only use your location when you tap 'Use my location'."
                   if granted else "Location consent withdrawn and your saved location was deleted.")
        return jsonify(ok=True, granted=granted, message=message)

    @BaseController.login_required
    def save_location(self):
        data = request.get_json(silent=True) or {}

        with ConsentModel() as consents:
            if not consents.has_consent(self.user_id, "location"):
                return jsonify(ok=False, error="consent_required",
                               message="Please give location consent first."), 403
            try:
                saved = LocationModel(consents.db).save(self.user_id, data.get("latitude"), data.get("longitude"))
            except (TypeError, ValueError):
                return jsonify(ok=False, message="Those coordinates are not valid."), 400

        self.audit("location_saved")
        return jsonify(ok=True, message="Location saved (rounded and encrypted).", **saved)

    @BaseController.login_required
    def delete_location(self):
        with LocationModel() as locations:
            locations.delete(self.user_id)
        self.audit("location_deleted")
        flash("Your saved location was deleted.", "success")
        return redirect(url_for("privacy.settings"))

    @BaseController.login_required
    def export_data(self):
        account = self.load_account()
        if account is None:
            return self.force_logout()
        user, consents, location = account
        with ConsentModel() as consent_model:
            history = consent_model.history(self.user_id, limit=1000)

        data = {
            "profile": {
                "name": user["full_name"],
                "email": user["email"],
                "phone": user["phone"],
                "role": user["role"],
                "created_at": user["created_at"],
            },
            "consents": consents,
            "consent_history": history,
            "saved_location": location,
        }
        self.audit("data_exported")
        return Response(
            json.dumps(data, indent=2, default=str),
            mimetype="application/json",
            headers={"Content-Disposition": "attachment; filename=my_local_service_finder_data.json"},
        )

    @BaseController.login_required
    def delete_account(self):
        password = request.form.get("password", "")
        confirm_text = request.form.get("confirm_text", "").strip()

        if confirm_text != "DELETE":
            flash("Type DELETE exactly to confirm.", "error")
            return redirect(url_for("privacy.settings"))

        with UserModel() as users:
            user = users.find_by_id(self.user_id)
            if user is None or not users.verify_password(user, password):
                flash("Wrong password. Your account was not deleted.", "error")
                return redirect(url_for("privacy.settings"))
            users.delete(self.user_id)

        session.clear()
        self.audit("account_deleted")  # session is empty now, so it is saved without any user id (anonymous)
        flash("Your account and all your personal data were permanently deleted.", "success")
        return redirect(url_for("user.home"))
