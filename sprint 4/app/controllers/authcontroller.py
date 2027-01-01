import re
from flask import render_template, request, flash, redirect, url_for, session
from app.controllers.basecontroller import BaseController
from app.models.usermodel import UserModel
from app.models.consentmodel import ConsentModel


class AuthController(BaseController):
    def __init__(self):
        pass

    def login(self):
        if self.user_id:
            return redirect(url_for("account.dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not email or not password:
                flash("Please enter your email and password.", "error")
                return render_template("login.html", email=email)

            with UserModel() as users:
                user = users.find_by_email(email)

                if user and users.is_locked(user):
                    flash("Too many wrong attempts. This account is locked for a few minutes.", "error")
                    return render_template("login.html", email=email)

                if user is None or not users.verify_password(user, password):
                    if user:
                        locked = users.register_failed_login(user["user_id"])
                        self.audit("account_locked" if locked else "login_failed", user["user_id"])
                    flash("Wrong email or password.", "error")
                    return render_template("login.html", email=email)

                users.reset_failed_logins(user["user_id"])

            self.start_session(user)
            self.audit("login_success")
            flash("Welcome back, " + user["full_name"].split()[0] + "!", "success")
            return redirect(url_for("account.dashboard"))

        return render_template("login.html")

    def register(self):
        if self.user_id:
            return redirect(url_for("account.dashboard"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")
            accept_privacy = request.form.get("accept_privacy") == "on"
            allow_location = request.form.get("allow_location") == "on"

            def fail(message):
                flash(message, "error")
                return render_template("register.html", name=name, email=email, phone=phone,
                                       allow_location=allow_location)

            if not name or not email or not password:
                return fail("Please fill in your name, email and password.")
            if len(name) < 2 or len(name) > 100:
                return fail("Please enter your real name (2 to 100 characters).")
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 150:
                return fail("Please enter a valid email address.")
            if phone and not re.fullmatch(r"\+?[0-9][0-9 \-]{6,17}", phone):
                return fail("Please enter a valid phone number or leave it empty.")
            if password != confirm_password:
                return fail("The two passwords do not match.")
            if not accept_privacy:
                return fail("You must accept the Privacy Policy to create an account.")

            with UserModel() as users:
                problems = users.check_password_strength(password)
                if problems:
                    return fail("Your password needs " + ", ".join(problems) + ".")

                try:
                    # One transaction: the user and both consents are saved together or not at all
                    consents = ConsentModel(users.db)
                    user_id = users.create(name, email, phone, password, commit=False)
                    consents.record(user_id, "privacy_policy", True, self.client_ip, commit=False)
                    consents.record(user_id, "location", allow_location, self.client_ip, commit=False)
                    users.db.commit()
                except ValueError as error:
                    return fail(str(error))

            self.audit("account_created", user_id)
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))

        return render_template("register.html")

    def logout(self):
        self.audit("logout")
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("user.home"))
