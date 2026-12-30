
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)
from app.models.provider import Provider

provider = Blueprint("provider", __name__)


@provider.route("/provider/profile", methods=["GET", "POST"])
def create_profile():

    if "user_id" not in session:
        flash("Please log in first.", "error")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "provider":
        flash(
            "Only service providers can create a provider profile.",
            "error"
        )
        return redirect(url_for("main.home"))

    existing_profile = Provider.get_profile_by_user_id(
        session["user_id"]
    )

    if existing_profile:
        flash("Your provider profile already exists.", "success")
        return redirect(url_for("main.home"))

    if request.method == "POST":

        business_name = request.form.get(
            "business_name", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        location = request.form.get(
            "location", ""
        ).strip()

        latitude = request.form.get("latitude", "").strip()
        longitude = request.form.get("longitude", "").strip()

        if not business_name or not location:
            flash(
                "Business name and location are required.",
                "error"
            )
            return redirect(url_for("provider.create_profile"))

        # Validate GPS coordinates if supplied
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
                return redirect(url_for("provider.create_profile"))

        else:
            latitude = None
            longitude = None

        success = Provider.create_profile(
            session["user_id"],
            business_name,
            description,
            location,
            latitude,
            longitude
        )

        if success:
            flash(
                "Provider profile created successfully!",
                "success"
            )
            return redirect(url_for("main.home"))

        flash(
            "Could not create your profile. Please try again.",
            "error"
        )

    return render_template("provider_profile.html")
