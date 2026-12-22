"""US 1.1 - Register and log in with email or phone, OTP verification and reset."""
from datetime import datetime, timedelta
import hashlib
import secrets

from flask import (abort, current_app, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from app.models.booking_inbox import BookingInbox
from app.models.user import UserModel


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = UserModel().get_by_id(uid)
    if not user or user["status"] == "suspended":
        session.clear()
        return None
    return user


def login_required(role=None):
    from functools import wraps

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


def _otp_hash(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _issue_otp(purpose, user_id=None, payload=None):
    code = f"{secrets.randbelow(1_000_000):06d}"
    session["otp"] = {
        "purpose": purpose,
        "code_hash": _otp_hash(code),
        "expires": (datetime.utcnow() + timedelta(minutes=5)).timestamp(),
        "user_id": user_id,
        "payload": payload or {},
    }
    # Local demonstration transport. Replace with an email/SMS provider in production.
    current_app.logger.warning("LOCAL DEMO OTP (%s): %s", purpose, code)
    return code


def _valid_otp(purpose, code):
    data = session.get("otp") or {}
    return (data.get("purpose") == purpose
            and datetime.utcnow().timestamp() <= data.get("expires", 0)
            and secrets.compare_digest(data.get("code_hash", ""), _otp_hash(code.strip())))


def _password_ok(password):
    return (len(password) >= 8 and any(c.isalpha() for c in password)
            and any(c.isdigit() for c in password))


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
            identifier = request.form.get("identifier", "").strip()
            password = request.form.get("password", "")
            account = self.usermodel.get_by_identifier(identifier) if identifier else None
            if not account or not check_password_hash(account["password_hash"], password):
                if account:
                    self.usermodel.record_failed_login(account["id"])
                    if account.get("failed_login_attempts", 0) + 1 >= 5:
                        flash("Too many failed attempts. Try again in 15 minutes.", "error")
                        return render_template("login.html"), 423
                flash("Invalid email/phone or password.", "error")
                return render_template("login.html"), 401

            if account["status"] == "suspended":
                flash("Your account has been suspended. Please contact support.", "error")
                return render_template("login.html"), 403
            if not account.get("is_verified", 1):
                flash("Please verify your account before logging in.", "error")
                return redirect(url_for("user.verify"))
            if account.get("locked_until") and account["locked_until"] > datetime.now():
                flash("Your account is temporarily locked. Try again later.", "error")
                return render_template("login.html"), 423

            self.usermodel.reset_login_attempts(account["id"])
            session.clear()
            session.permanent = True
            session["user_id"] = account["id"]
            session["role"] = account["role"]
            return self.redirect_to_dashboard(account)
        return render_template("login.html")

    def register(self):
        if request.method == "POST":
            name = request.form.get("full_name", "").strip()
            identifier = request.form.get("identifier", "").strip()
            password = request.form.get("password", "")
            confirm = request.form.get("confirm_password", "")
            email = identifier.lower() if "@" in identifier else ""
            phone = identifier if not email else ""
            if not name or len(name) > 120:
                flash("Enter your name (up to 120 characters).", "error")
            elif email and ("." not in email.split("@")[-1] or len(email) > 150):
                flash("Enter a valid email address.", "error")
            elif phone and (not phone.replace("+", "").isdigit() or len(phone) < 7 or len(phone) > 30):
                flash("Enter a valid phone number, including country code if needed.", "error")
            elif not _password_ok(password):
                flash("Password must be at least 8 characters and include letters and numbers.", "error")
            elif password != confirm:
                flash("Passwords do not match.", "error")
            elif self.usermodel.get_by_identifier(identifier):
                flash("An account already exists with that email or phone number.", "error")
            else:
                uid = self.usermodel.create(name, email, phone, generate_password_hash(password),
                                            role="user", verified=0)
                _issue_otp("registration", uid)
                flash("A 6-digit verification code was generated. Check the Flask terminal for this local demo.", "success")
                return redirect(url_for("user.verify"))
            return render_template("register.html"), 400
        return render_template("register.html")

    def verify(self):
        if request.method == "POST":
            code = request.form.get("otp", "")
            data = session.get("otp") or {}
            if not _valid_otp("registration", code):
                flash("The code is invalid or expired. Register again to request a new code.", "error")
                return render_template("verify_otp.html"), 400
            self.usermodel.verify_account(data["user_id"])
            session.pop("otp", None)
            flash("Your account is verified. You can now log in.", "success")
            return redirect(url_for("user.login"))
        if (session.get("otp") or {}).get("purpose") != "registration":
            flash("Start by creating an account.", "error")
            return redirect(url_for("user.register"))
        return render_template("verify_otp.html")

    def forgot_password(self):
        if request.method == "POST":
            identifier = request.form.get("identifier", "").strip()
            user = self.usermodel.get_by_identifier(identifier)
            if not user:
                flash("No account was found for that email/phone number.", "error")
                return render_template("forgot_password.html"), 404
            _issue_otp("reset", user["id"])
            flash("A password-reset code was generated. Check the Flask terminal for this local demo.", "success")
            return redirect(url_for("user.reset_password"))
        return render_template("forgot_password.html")

    def reset_password(self):
        if request.method == "POST":
            code = request.form.get("otp", "")
            password = request.form.get("password", "")
            confirm = request.form.get("confirm_password", "")
            data = session.get("otp") or {}
            if not _valid_otp("reset", code):
                flash("The code is invalid or expired.", "error")
            elif not _password_ok(password):
                flash("Password must be at least 8 characters and include letters and numbers.", "error")
            elif password != confirm:
                flash("Passwords do not match.", "error")
            else:
                self.usermodel.update_password(data["user_id"], generate_password_hash(password))
                session.pop("otp", None)
                flash("Password updated. Please log in.", "success")
                return redirect(url_for("user.login"))
            return render_template("reset_password.html"), 400
        if (session.get("otp") or {}).get("purpose") != "reset":
            return redirect(url_for("user.forgot_password"))
        return render_template("reset_password.html")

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
