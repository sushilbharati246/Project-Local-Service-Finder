"""US 5.3 — review and confirm cancellation of the appointment shown."""
import secrets
from hashlib import sha256

import pymysql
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

    def _render(self, booking, token=None, reason='', error=None):
        eligible = ReschedulingPolicy.eligible(booking)
        return render_template(
            'booking/manage.html',
            b=booking,
            status_eligible=eligible,
            reschedule_eligible=eligible,
            cancellation_error=self.policy.eligibility_error(booking),
            preview=bool(token),
            cancellation_token=token,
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

    @staticmethod
    def _reason_digest(reason):
        # Browsers normalize form line endings. Keep the reason out of the session.
        normalized = reason.replace('\r\n', '\n').replace('\r', '\n')
        return sha256(normalized.encode('utf-8')).hexdigest()

    def cancellation_preview(self, user, booking_id):
        self._check_form_token()
        booking = self._owned_booking(user, booking_id)
        reason, error = self.policy.validate(booking, request.form.get('reason', ''))
        if error:
            return self._render(booking, reason=reason, error=error), 400

        nonce = secrets.token_urlsafe(24)
        session['cancellation_preview'] = {
            'nonce': nonce, 'customer_id': user['id'], 'booking_id': booking_id,
            'provider_id': booking['provider_id'], 'status': booking['status'],
            'current': self.policy.scheduled_start(booking).isoformat(),
            'reason_digest': self._reason_digest(reason),
        }
        return self._render(booking, token=nonce, reason=reason), 200

    def cancel(self, user, booking_id):
        self._check_form_token()
        if request.form.getlist('confirm') != ['yes']:
            abort(400, 'Please confirm the cancellation.')
        destination = url_for('booking.manage', booking_id=booking_id)
        preview = session.get('cancellation_preview')
        tokens = request.form.getlist('cancellation_token')
        reasons = request.form.getlist('reason')
        if (not preview or preview['customer_id'] != user['id']
                or preview['booking_id'] != booking_id or len(tokens) != 1
                or not tokens[0].isascii()
                or not secrets.compare_digest(tokens[0], preview['nonce'])
                or len(reasons) != 1
                or self._reason_digest(reasons[0]) != preview['reason_digest']):
            flash('Review the appointment and cancellation reason again.', 'error')
            return redirect(destination, code=303)

        session.pop('cancellation_preview')
        try:
            result, error = self.bookingmodel.cancel(
                booking_id, user['id'], reasons[0], reviewed=preview)
        except pymysql.err.MySQLError:
            flash('Could not verify the change. Check My Bookings before trying again.', 'error')
            return redirect(url_for('booking.my_bookings'), code=303)
        if result == 'missing':
            abort(404)
        if result == 'cancelled':
            flash('Booking cancelled. The provider has been notified.', 'success')
        else:
            flash(error, 'error')
        return redirect(destination, code=303)
