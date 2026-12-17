"""US 5.3 Parts 1–3 — customer booking review, preview and cancellation."""
from flask import abort, flash, redirect, render_template, request, session, url_for
from app.controllers.admin_controller import check_csrf
from app.models.booking import BookingModel
from app.models.cancellation_policy import CancellationPolicy
from app.models.reschedule_availability import ReschedulingPolicy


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
            reschedule_eligible=ReschedulingPolicy.eligible(booking),
            cancellation_error=self.policy.eligibility_error(booking),
            preview=preview,
            reason=reason,
            preview_error=error,
            reason_limit=self.policy.MAX_REASON_LENGTH,
        )

    def details(self, user, booking_id):
        return self._render(self._owned_booking(user, booking_id))

    @staticmethod
    def _check_form_token():
        # Reuse the existing CSRF protection but reject missing/non-ASCII tokens
        # before compare_digest, including requests made before opening a form.
        token = request.form.get('csrf', '')
        if not session.get('csrf') or not token or not token.isascii():
            abort(400, 'Invalid form token. Please go back and try again.')
        check_csrf()

    def cancellation_preview(self, user, booking_id):
        self._check_form_token()
        booking = self._owned_booking(user, booking_id)
        reason, error = self.policy.validate(booking, request.form.get('reason', ''))
        # The preview is still read-only. A separate POST confirms cancellation.
        return self._render(booking, preview=error is None, reason=reason, error=error), (400 if error else 200)


    def cancel(self, user, booking_id):
        self._check_form_token()
        if request.form.get('confirm') != 'yes':
            abort(400, 'Please confirm the cancellation.')
        result, error = self.bookingmodel.cancel(booking_id, user['id'], request.form.get('reason', ''))
        if result == 'missing':
            abort(404)
        if result == 'cancelled':
            flash('Booking cancelled. The provider has been notified.', 'success')
        else:
            flash(error, 'error')
        return redirect(url_for('booking.manage', booking_id=booking_id), code=303)
