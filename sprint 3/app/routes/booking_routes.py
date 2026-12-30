
import os
import uuid
from datetime import date

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    session,
    request,
    current_app
)
from werkzeug.utils import secure_filename

from app.models.database import get_db_connection
from app.models.booking import Booking
from app.models.booking_validation import validate_booking_datetime


booking = Blueprint("booking", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


@booking.route("/booking/<int:provider_id>", methods=["GET", "POST"])
def create_booking(provider_id):

    if "user_id" not in session:
        flash("Please log in to book a service.", "error")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "customer":
        flash("Only customers can book services.", "error")
        return redirect(url_for("main.home"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("main.home"))

    cursor = None
    saved_photo_path = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Check whether the provider exists
        cursor.execute(
            """
            SELECT provider_id, user_id, business_name, location
            FROM providers
            WHERE provider_id = %s
            """,
            (provider_id,)
        )

        provider = cursor.fetchone()

        if provider is None:
            flash("Provider not found.", "error")
            return redirect(url_for("main.home"))

        # Prevent providers from booking their own services
        if provider["user_id"] == session["user_id"]:
            flash("You cannot book your own service.", "error")
            return redirect(url_for("main.home"))

        # Display booking form
        if request.method == "GET":
            return render_template(
                "booking_form.html",
                provider=provider,
                today=date.today().isoformat()
            )

        # Collect submitted form data
        service_name = request.form.get(
            "service_name", ""
        ).strip()

        booking_date = request.form.get(
            "booking_date", ""
        ).strip()

        booking_time = request.form.get(
            "booking_time", ""
        ).strip()

        address = request.form.get(
            "address", ""
        ).strip()

        notes = request.form.get(
            "notes", ""
        ).strip()

        # Validate required fields
        if not all([
            service_name,
            booking_date,
            booking_time,
            address
        ]):
            flash("Please complete all required fields.", "error")
            return redirect(
                url_for(
                    "booking.create_booking",
                    provider_id=provider_id
                )
            )

        # Validate field lengths
        if len(service_name) > 150 or len(address) > 255:
            flash("Some fields exceed the allowed length.", "error")
            return redirect(
                url_for(
                    "booking.create_booking",
                    provider_id=provider_id
                )
            )

        # Validate booking date and time
        try:
            selected_date, selected_time = validate_booking_datetime(
                booking_date,
                booking_time
            )

        except ValueError as error:
            flash(str(error), "error")
            return redirect(
                url_for(
                    "booking.create_booking",
                    provider_id=provider_id
                )
            )

        # Check whether the provider already has an active booking
        # for the selected date and time
        cursor.execute(
            """
            SELECT booking_id
            FROM bookings
            WHERE provider_id = %s
              AND booking_date = %s
              AND booking_time = %s
              AND status IN ('pending', 'accepted')
            LIMIT 1
            """,
            (provider_id, selected_date, selected_time)
        )

        if cursor.fetchone():
            flash(
                "This time slot already has a booking. "
                "Please choose another.",
                "error"
            )

            return redirect(
                url_for(
                    "booking.create_booking",
                    provider_id=provider_id
                )
            )

        # Handle optional photo upload
        photo = request.files.get("photo")

        if photo and photo.filename:

            if not allowed_file(photo.filename):
                flash(
                    "Only PNG, JPG, JPEG and WEBP images are allowed.",
                    "error"
                )

                return redirect(
                    url_for(
                        "booking.create_booking",
                        provider_id=provider_id
                    )
                )

            photo_data = photo.read()

            if len(photo_data) > MAX_FILE_SIZE:
                flash(
                    "Photo size must not exceed 5 MB.",
                    "error"
                )

                return redirect(
                    url_for(
                        "booking.create_booking",
                        provider_id=provider_id
                    )
                )

            photo.seek(0)

            filename = secure_filename(photo.filename)
            extension = filename.rsplit(".", 1)[1].lower()

            unique_filename = (
                f"{uuid.uuid4().hex}.{extension}"
            )

            upload_folder = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "bookings"
            )

            os.makedirs(upload_folder, exist_ok=True)

            photo.save(
                os.path.join(
                    upload_folder,
                    unique_filename
                )
            )

            saved_photo_path = os.path.join(
                "uploads",
                "bookings",
                unique_filename
            ).replace("\\", "/")

        # Generate unique booking reference
        booking_reference = Booking.generate_reference()

        # Insert booking into database
        cursor.execute(
            """
            INSERT INTO bookings (
                booking_reference,
                customer_id,
                provider_id,
                service_name,
                booking_date,
                booking_time,
                address,
                notes,
                photo_path,
                status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
            """,
            (
                booking_reference,
                session["user_id"],
                provider_id,
                service_name,
                selected_date,
                selected_time,
                address,
                notes or None,
                saved_photo_path
            )
        )

        connection.commit()

        return redirect(
            url_for(
                "booking.confirmation",
                booking_reference=booking_reference
            )
        )

    except Exception as error:
        connection.rollback()

        if saved_photo_path:
            full_path = os.path.join(
                current_app.root_path,
                "static",
                saved_photo_path
            )

            if os.path.exists(full_path):
                os.remove(full_path)

        print(f"Booking submission error: {error}")

        flash(
            "Unable to submit your booking. Please try again.",
            "error"
        )

        return redirect(
            url_for(
                "booking.create_booking",
                provider_id=provider_id
            )
        )

    finally:
        if cursor:
            cursor.close()

        connection.close()


@booking.route(
    "/booking/confirmation/<string:booking_reference>"
)
def confirmation(booking_reference):

    if "user_id" not in session:
        flash("Please log in to view your booking.", "error")
        return redirect(url_for("auth.login"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("main.home"))

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                b.booking_reference,
                b.service_name,
                b.booking_date,
                b.booking_time,
                b.address,
                b.notes,
                b.photo_path,
                b.status,
                p.business_name,
                p.location AS provider_location
            FROM bookings b
            JOIN providers p
                ON b.provider_id = p.provider_id
            WHERE b.booking_reference = %s
              AND b.customer_id = %s
            """,
            (
                booking_reference,
                session["user_id"]
            )
        )

        booking_details = cursor.fetchone()

        if booking_details is None:
            flash("Booking not found.", "error")
            return redirect(url_for("main.home"))

        return render_template(
            "booking_confirmation.html",
            booking=booking_details
        )

    except Exception as error:
        print(f"Booking confirmation error: {error}")

        flash(
            "Unable to load booking confirmation.",
            "error"
        )

        return redirect(url_for("main.home"))

    finally:
        if cursor:
            cursor.close()

        connection.close()
