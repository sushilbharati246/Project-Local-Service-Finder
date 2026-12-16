from functools import wraps
from flask import session, request, flash, redirect, url_for, jsonify
from app.models.usermodel import UserModel
from app.models.consentmodel import ConsentModel
from app.models.locationmodel import LocationModel
from app.models.auditmodel import AuditModel


class BaseController:
    """Parent of all controllers: login check, session and audit helpers."""

    @property
    def user_id(self):
        return session.get("user_id")

    @property
    def client_ip(self):
        return request.remote_addr

    @staticmethod
    def login_required(view):
        """Decorator: only logged-in users may open this method."""
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                if request.is_json:
                    return jsonify(ok=False, message="Please log in first."), 401
                flash("Please log in to continue.", "info")
                return redirect(url_for("auth.login"))
            return view(*args, **kwargs)
        return wrapper

    def start_session(self, user):
        session.clear()  # a fresh session after login prevents session fixation
        session.permanent = True
        session["user_id"] = user["user_id"]
        session["user_name"] = user["full_name"]

    def force_logout(self):
        session.clear()
        flash("Your session has ended. Please log in again.", "info")
        return redirect(url_for("auth.login"))

    def audit(self, event, user_id=None):
        with AuditModel() as audit:
            audit.log(event, user_id if user_id is not None else self.user_id)

    def load_account(self):
        """Return (public user, consents, location) of the logged-in user, or None if the user is gone."""
        with UserModel() as users:
            user = users.find_by_id(self.user_id)
            if user is None:
                return None
            consents = ConsentModel(users.db).get_all(self.user_id)
            location = LocationModel(users.db).get(self.user_id)
            return users.to_public(user), consents, location
