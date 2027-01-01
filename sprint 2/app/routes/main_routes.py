
from flask import (
    Blueprint, session, redirect, url_for,
    flash, request, render_template
)

from app.models.database import get_db_connection
from app.models.provider import Provider
from app.models.message import Message

main = Blueprint("main", __name__)


@main.route("/")
def home():

    if "user_id" not in session:
        flash("Please log in to access the homepage.", "error")
        return redirect(url_for("auth.login"))

    providers = []

    # Get the selected search radius
    try:
        radius = float(request.args.get("radius", 5))
    except (ValueError, TypeError):
        radius = 5

    # Allow only supported radius options
    if radius not in (1, 5, 10):
        radius = 5

    customer_latitude = session.get("user_latitude")
    customer_longitude = session.get("user_longitude")

    if (
        customer_latitude is not None
        and customer_longitude is not None
    ):

        providers = Provider.get_all_providers_with_distance(
            customer_latitude,
            customer_longitude
        )

        # Remove providers without valid GPS coordinates
        providers = [
            provider for provider in providers
            if provider["distance"] is not None
        ]

        # Show providers within the selected radius
        providers = [
            provider for provider in providers
            if provider["distance"] <= radius
        ]

        # Sort nearest providers first
        providers.sort(
            key=lambda provider: provider["distance"]
        )

    # Get unread message notification count
    unread_count = Message.get_unread_count(session["user_id"])

    return render_template(
        "home.html",
        user_name=session["user_name"],
        user_role=session.get("user_role"),
        providers=providers,
        selected_radius=int(radius),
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

                if not (-90 <= latitude <= 90):
                    raise ValueError

                if not (-180 <= longitude <= 180):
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

        cursor = None

        try:
            cursor = connection.cursor()

            query = """
                UPDATE users
                SET location = %s,
                    latitude = %s,
                    longitude = %s
                WHERE user_id = %s
            """

            cursor.execute(
                query,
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
