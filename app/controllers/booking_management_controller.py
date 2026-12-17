"""US 5.3 Part 1 — review an existing customer-owned booking."""
from flask import abort, render_template
from app.models.booking import BookingModel


class BookingManagementController:
    def __init__(self):
        self.bookingmodel = BookingModel()

    def details(self, user, booking_id):
        # Obtain customer ID from the authenticated user, never the URL/form.
        booking = self.bookingmodel.get_for_customer(booking_id, user['id'])
        if booking is None:
            abort(404)
        return render_template(
            'booking/manage.html',
            b=booking,
            status_eligible=self.bookingmodel.has_manageable_status(booking['status']),
        )
