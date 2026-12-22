from flask import Blueprint, redirect, url_for

from app.controllers.auth_controller import AuthController, login_required

c = AuthController()

user_bp = Blueprint("user", __name__)

user_bp.add_url_rule("/", endpoint="index", view_func=lambda: redirect(url_for("user.login")))
user_bp.add_url_rule("/login", endpoint="login", view_func=c.login, methods=["GET", "POST"])
user_bp.add_url_rule("/logout", endpoint="logout", view_func=c.logout)
user_bp.add_url_rule("/home", endpoint="home", view_func=login_required()(c.home))
user_bp.add_url_rule("/notifications", endpoint="notifications",
                     view_func=login_required()(c.notifications))
