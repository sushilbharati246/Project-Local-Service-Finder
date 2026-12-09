"""Login / logout (suspended accounts are blocked) and provider notifications."""
from functools import wraps

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.models.providermodel import NotificationModel
from app.models.usermodel import UserModel



class BaseController:
    def __init__(self):
        self.user_model = UserModel()
        self.notifications_model = NotificationModel()
    def current_user(self):
        """Always re-read from the DB so a suspension takes effect immediately."""
        uid = session.get("user_id")
        if not uid:
            return None
        user = self.user_model.get_by_id(uid)
        if not user or user["status"] == "suspended":
            session.clear()
            return None
        return user


    def login_required(self, role=None):
        def decorator(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                user = self.current_user()
                if not user:
                    flash("Please log in to continue.", "error")
                    return redirect(url_for("auth.login"))
                if role and user["role"] != role:
                    flash("You do not have permission to open that page.", "error")
                    return redirect(url_for("auth.login"))
                return view(user, *args, **kwargs)
            return wrapped
        return decorator


