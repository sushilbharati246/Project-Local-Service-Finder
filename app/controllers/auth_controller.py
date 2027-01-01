"""Login / logout (suspended accounts are blocked) and provider notifications."""
from functools import wraps

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.models.booking_inbox import BookingInbox
from app.models.user import UserModel


def current_user():
    """Always re-read from the DB so a suspension takes effect immediately."""
    uid = session.get("user_id")
    if not uid:
        return None
    user = UserModel().get_by_id(uid)
    if not user or user["status"] == "suspended":
        session.clear()
        return None
    return user


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                flash("Please log in to continue.", "error")
                return redirect(url_for("user.login"))
            if role and user["role"] != role:
                flash("You do not have permission to open that page.", "error")
                return redirect(url_for("user.login"))
            return view(user, *args, **kwargs)
        return wrapped
    return decorator










class AuthController:
    def __init__(self):
        self.usermodel = UserModel()
        self.notificationmodel = BookingInbox()

    @staticmethod
    def redirect_to_dashboard(user):
        if user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        if user["role"] == "provider":
            return redirect(url_for("booking.incoming"))
        return redirect(url_for("user.home"))

    def login(self):
        user = current_user()
        if user:
            return self.redirect_to_dashboard(user)

        if request.method == "POST":
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "")
            user = self.usermodel.get_by_email(email) if email else None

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
            session.permanent = True
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            return self.redirect_to_dashboard(user)
        return render_template("login.html")

    def logout(self):
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("user.login"))

    def home(self, user):
        return render_template("home.html", user=user)

    def notifications(self, user):
        items = self.notificationmodel.for_account(user["id"], user["role"])
        page = render_template("notifications.html", user=user, items=items)
        self.notificationmodel.mark_displayed_read(user["id"], items)
        return page
