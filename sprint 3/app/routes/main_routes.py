
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)

from app.models.provider import Provider
from app.models.message import Message
from app.models.database import get_db_connection


main = Blueprint("main", __name__)


@main.route("/")
def home():

    if "user_id" not in session:
        flash("Please log in to access the homepage.", "error")
        return redirect(url_for("auth.login"))

    # Retrieve the latest user information
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("auth.logout"))

    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT role, location, latitude, longitude
        FROM users
        WHERE user_id = %s
        """,
        (session["user_id"],)
    )

    user = cursor.fetchone()

    cursor.close()
    connection.close()

    if user is None:
        session.clear()
        return redirect(url_for("auth.login"))

    # Update session information
    session["user_role"] = user["role"]
    session["user_location"] = user["location"]
    session["user_latitude"] = user["latitude"]
    session["user_longitude"] = user["longitude"]

    unread_count = Message.get_unread_count(session["user_id"])

    providers = []
    radius = request.args.get("radius", default=5, type=int)

    if radius not in (1, 5, 10):
        radius = 5

    if user["latitude"] is not None and user["longitude"] is not None:

        providers = Provider.get_all_providers_with_distance(
            user["latitude"],
            user["longitude"]
        )

        providers = [
            provider for provider in providers
            if provider["distance"] is not None
            and provider["distance"] <= radius
        ]

        providers.sort(key=lambda provider: provider["distance"])

    return render_template(
        "home.html",
        providers=providers,
        radius=radius,
        unread_count=unread_count
    )


@main.route("/location", methods=["GET", "POST"])
def update_location():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("auth.login"))

    if request.method == "POST":

        location = request.form.get("location", "").strip()
        latitude = request.form.get("latitude", "").strip()
        longitude = request.form.get("longitude", "").strip()

        if not location:
            flash("Please enter your location.", "error")
            return redirect(url_for("main.update_location"))

        if latitude or longitude:

            try:
                latitude = float(latitude)
                longitude = float(longitude)

                if not -90 <= latitude <= 90:
                    raise ValueError

                if not -180 <= longitude <= 180:
                    raise ValueError

            except (ValueError, TypeError):
                flash("Invalid GPS coordinates.", "error")
                return redirect(url_for("main.update_location"))

        else:
            latitude = None
            longitude = None

        connection = get_db_connection()

        if connection is None:
            flash("Database connection failed.", "error")
            return redirect(url_for("main.update_location"))

        cursor = connection.cursor()

        try:
            cursor.execute(
                """
                UPDATE users
                SET location = %s,
                    latitude = %s,
                    longitude = %s
                WHERE user_id = %s
                """,
                (
                    location,
                    latitude,
                    longitude,
                    session["user_id"]
                )
            )

            connection.commit()

            session["user_location"] = location
            session["user_latitude"] = latitude
            session["user_longitude"] = longitude

            flash("Location updated successfully!", "success")

        except Exception as error:
            connection.rollback()
            print(f"Location update error: {error}")
            flash("Could not update your location.", "error")

        finally:
            cursor.close()
            connection.close()

        return redirect(url_for("main.home"))

    return render_template("location.html")
