
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)
from app.models.user import User
from werkzeug.security import generate_password_hash, check_password_hash
from email_validator import validate_email, EmailNotValidError

auth = Blueprint("auth", __name__)


# USER REGISTRATION
@auth.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "customer")

        if not full_name or not email or not password or not confirm_password:
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("auth.register"))

        if role not in ["customer", "provider"]:
            flash("Invalid account type.", "error")
            return redirect(url_for("auth.register"))

        try:
            validate_email(email, check_deliverability=False)
        except EmailNotValidError:
            flash("Please enter a valid email address.", "error")
            return redirect(url_for("auth.register"))

        if User.get_user_by_email(email):
            flash("An account with this email already exists.", "error")
            return redirect(url_for("auth.register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return redirect(url_for("auth.register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("auth.register"))

        password_hash = generate_password_hash(password)

        success = User.create_user(
            full_name,
            email,
            password_hash,
            phone or None,
            role
        )

        if success:
            flash("Registration successful! You can now log in.", "success")
            return redirect(url_for("auth.login"))

        flash("Registration failed. Please try again.", "error")
        return redirect(url_for("auth.register"))

    return render_template("register.html")


# USER LOGIN
@auth.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.", "error")
            return redirect(url_for("auth.login"))

        user = User.get_user_by_email(email)

        if user and check_password_hash(user["password_hash"], password):

            session.clear()

            session["user_id"] = user["user_id"]
            session["user_name"] = user["full_name"]
            session["user_role"] = user["role"]
            session["user_email"] = user["email"]

            # Restore saved location and GPS coordinates
            session["user_location"] = user.get("location") or ""
            session["user_latitude"] = user.get("latitude")
            session["user_longitude"] = user.get("longitude")

            flash("Login successful! Welcome back.", "success")
            return redirect(url_for("main.home"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("auth.login"))

    return render_template("login.html")


# USER LOGOUT
@auth.route("/logout")
def logout():

    session.clear()

    flash("You have been logged out successfully.", "success")
    return redirect(url_for("auth.login"))
