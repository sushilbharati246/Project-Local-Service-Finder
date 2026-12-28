from flask import Blueprint, render_template, request, redirect, url_for, flash
from app.models.user import User
from werkzeug.security import generate_password_hash
from email_validator import validate_email, EmailNotValidError

auth = Blueprint("auth", __name__)


@auth.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password or not confirm_password:
            flash("Please fill in all required fields.", "error")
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

        if User.create_user(full_name, email, password_hash, phone or None):
            flash("Registration successful! You can now log in.", "success")
            return redirect(url_for("auth.register"))

        flash("Something went wrong. Please try again.", "error")
        return redirect(url_for("auth.register"))

    return render_template("register.html")