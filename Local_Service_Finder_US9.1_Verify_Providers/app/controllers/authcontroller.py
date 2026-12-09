"""Login / logout (suspended accounts are blocked) and provider notifications."""
from functools import wraps

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.models.providermodel import NotificationModel
from app.models.usermodel import UserModel


from .basecontroller import BaseController

class AuthController(BaseController):
    def login(self):
        if request.method == "POST":
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "")
            user = self.user_model.get_by_email(email) if email else None

            if not user or not check_password_hash(user["password_hash"], password):
                flash("Invalid email or password.", "error")
                return render_template("login.html"), 401

            # US 9.1 - suspended accounts can never log in
            if user["status"] == "suspended":
                reason = user["suspension_reason"] or "No reason given"
                flash(f"Your account has been suspended. Reason: {reason}. "
                      "Please contact support.", "error")
                return render_template("login.html"), 403

            session.clear()
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            if user["role"] == "admin":
                return redirect(url_for("admin.dashboard"))
            if user["role"] == "provider":
                return redirect(url_for("user.notifications"))
            return redirect(url_for("user.home"))
        return render_template("login.html")


    def logout(self):
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("auth.login"))


