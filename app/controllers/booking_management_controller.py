"""US 5.3 Parts 1–2 — customer-owned booking review and cancellation preview."""
from flask import abort, render_template, request, session
from app.controllers.admin_controller import check_csrf
from app.models.booking import BookingModel
from app.models.cancellation_policy import CancellationPolicy


class BookingManagementController:
    def __init__(self):
        self.bookingmodel = BookingModel()
        self.policy = CancellationPolicy()

    def _owned_booking(self, user, booking_id):
        # Obtain customer ID from the authenticated user, never the URL/form.
        booking = self.bookingmodel.get_for_customer(booking_id, user['id'])
        if booking is None:
            abort(404)
        return booking

    def _render(self, booking, preview=False, reason='', error=None):
        return render_template(
            'booking/manage.html',
            b=booking,
            status_eligible=self.bookingmodel.has_manageable_status(booking['status']),
            cancellation_error=self.policy.eligibility_error(booking),
            preview=preview,
            reason=reason,
            preview_error=error,
            reason_limit=self.policy.MAX_REASON_LENGTH,
        )

    def details(self, user, booking_id):
        return self._render(self._owned_booking(user, booking_id))

    def cancellation_preview(self, user, booking_id):
        # Reuse the existing CSRF protection but reject missing/non-ASCII tokens
        # before compare_digest, including requests made before opening a form.
        token = request.form.get('csrf', '')
        if not session.get('csrf') or not token or not token.isascii():
            abort(400, 'Invalid form token. Please go back and try again.')
        check_csrf()
        booking = self._owned_booking(user, booking_id)
        reason, error = self.policy.validate(booking, request.form.get('reason', ''))
        # Part 2 deliberately performs no UPDATE, notification, or fee operation.
        return self._render(booking, preview=error is None, reason=reason, error=error), (400 if error else 200)
