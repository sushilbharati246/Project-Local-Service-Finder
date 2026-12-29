
from flask import (
    Blueprint, session, redirect, url_for,
    flash, request, render_template
)

from app.models.database import get_db_connection

main = Blueprint("main", __name__)


@main.route("/")
def home():

    if "user_id" not in session:
        flash("Please log in to access the homepage.", "error")
        return redirect(url_for("auth.login"))

    return render_template(
        "home.html",
        user_name=session["user_name"],
        user_role=session.get("user_role")
    )


@main.route("/location", methods=["GET", "POST"])
def update_location():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("auth.login"))

    if request.method == "POST":

        location = request.form.get("location", "").strip()

        if not location:
            flash("Please enter your location.", "error")
            return redirect(url_for("main.update_location"))

        connection = get_db_connection()

        if connection is None:
            flash("Database connection failed.", "error")
            return redirect(url_for("main.update_location"))

        cursor = None

        try:
            cursor = connection.cursor()

            query = """
                UPDATE users
                SET location = %s
                WHERE user_id = %s
            """

            cursor.execute(
                query,
                (location, session["user_id"])
            )

            connection.commit()

            session["user_location"] = location

            flash("Your location has been saved successfully!", "success")
            return redirect(url_for("main.home"))

        except Exception as error:
            connection.rollback()
            print(f"Location update error: {error}")
            flash("Could not save your location.", "error")

        finally:
            if cursor:
                cursor.close()
            connection.close()

    return render_template("location.html")
