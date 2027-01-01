from flask import Blueprint, session, redirect, url_for, flash

main = Blueprint("main", __name__)


@main.route("/")
def home():

    if "user_id" not in session:
        flash("Please log in to access the homepage.", "error")
        return redirect(url_for("auth.login"))

    return f"""
        <h1>Local Service Finder</h1>
        <h2>Welcome, {session['user_name']}!</h2>
        <p>Welcome to our platform!</p>
        <a href="{url_for('auth.logout')}">Logout</a>
    """