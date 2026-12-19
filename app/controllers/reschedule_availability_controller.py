"""US 5.3 Parts 4–7 — publish, preview and confirm rescheduling times."""
from datetime import datetime
import secrets

import pymysql

from flask import abort, flash, redirect, render_template, request, session, url_for
from app.controllers.admin_controller import check_csrf
from app.models.booking import BookingModel
from app.models.rescheduling import ReschedulingModel
from app.models.cancellation_policy import CancellationPolicy
from app.models.reschedule_availability import ReschedulingPolicy, RescheduleAvailabilityModel


class RescheduleAvailabilityController:
    def __init__(self):
        self.availability = RescheduleAvailabilityModel()
        self.bookings = BookingModel()

    @staticmethod
    def _check_form_token():
        token = request.form.get('csrf', '')
        if not session.get('csrf') or not token or not token.isascii():
            abort(400, 'Invalid form token. Please go back and try again.')
        check_csrf()

    def provider_slots(self, user):
        slots = self.availability.for_owner(user['id'])
        if slots is None:
            abort(404)
        return render_template('booking/reschedule_slots.html', slots=slots,
                               today=datetime.now().date().isoformat())

    def add_slot(self, user):
        self._check_form_token()
        result = self.availability.add(user['id'], request.form.get('date', ''),
                                       request.form.get('time', ''))
        if result == 'missing':
            abort(404)
        message = {
            'added': 'Rescheduling time published.',
            'duplicate': 'This rescheduling time is already published.',
            'invalid': 'Choose a valid future date and time.',
        }[result]
        flash(message, 'success' if result == 'added' else 'error')
        return redirect(url_for('booking.reschedule_slots'), code=303)

    def remove_slot(self, user, slot_id):
        self._check_form_token()
        if self.availability.remove(user['id'], slot_id) == 'missing':
            abort(404)
        flash('Rescheduling time removed.', 'success')
        return redirect(url_for('booking.reschedule_slots'), code=303)

    def _eligible_booking(self, user, booking_id):
        booking = self.bookings.get_for_customer(booking_id, user['id'])
        if booking is None:
            abort(404)
        if not ReschedulingPolicy.eligible(booking):
            abort(403, 'Only future pending or confirmed bookings can be rescheduled.')
        return booking

    def _choices(self, booking, error=None):
        slots = self.availability.available_for_booking(booking)
        return render_template('booking/reschedule_times.html', b=booking, slots=slots,
                               current_start=CancellationPolicy.scheduled_start(booking),
                               selection_error=error)

    def customer_times(self, user, booking_id):
        return self._choices(self._eligible_booking(user, booking_id))

    def preview(self, user, booking_id):
        """Re-read ownership and availability before showing a proposed time."""
        self._check_form_token()
        booking = self._eligible_booking(user, booking_id)
        values = request.form.getlist('slot_id')
        value = values[0] if len(values) == 1 else ''
        # The MySQL slot key is a positive signed INT. Bound length before int().
        if not (1 <= len(value) <= 10 and value.isascii() and value.isdecimal()
                and 1 <= int(value) <= 2147483647):
            return self._choices(booking, 'Choose one available time.'), 400

        # Ignore any date, provider or customer fields sent by the browser.
        slot = self.availability.validate_slot(booking, int(value))
        if slot is None:
            return self._choices(booking, 'That time is no longer available. Choose another time.'), 409

        current = CancellationPolicy.scheduled_start(booking)
        # Only a nonce is submitted. The signed Flask session binds this preview
        # to the customer, booking, original state and exact offer they reviewed.
        nonce = secrets.token_urlsafe(24)
        session['reschedule_preview'] = {
            'nonce': nonce, 'customer_id': user['id'], 'booking_id': booking_id,
            'status': booking['status'], 'provider_id': booking['provider_id'],
            'current': current.isoformat(), 'slot_id': slot['id'],
            'proposed': slot['starts_at'].isoformat(),
        }
        return render_template('booking/reschedule_preview.html', b=booking,
                               current_start=current, proposed_start=slot['starts_at'],
                               preview_token=nonce)

    def confirm(self, user, booking_id):
        self._check_form_token()
        if request.form.getlist('confirm') != ['yes']:
            abort(400, 'Please confirm the new appointment time.')
        preview = session.get('reschedule_preview')
        tokens = request.form.getlist('preview_token')
        destination = url_for('booking.manage', booking_id=booking_id)
        if (not preview or preview['customer_id'] != user['id']
                or preview['booking_id'] != booking_id or len(tokens) != 1
                or not tokens[0].isascii()
                or not secrets.compare_digest(tokens[0], preview['nonce'])):
            flash('Please preview the appointment again before confirming.', 'error')
            return redirect(destination, code=303)

        session.pop('reschedule_preview')
        try:
            result = ReschedulingModel().confirm(booking_id, user['id'], preview)
        except pymysql.err.MySQLError:
            # Do not report success or automatically retry an interrupted commit.
            flash('Could not verify the change. Check My Bookings before trying again.', 'error')
            return redirect(url_for('booking.my_bookings'), code=303)
        if result == 'missing':
            abort(404)
        if result == 'unavailable':
            flash('That time is no longer available. Choose another time.', 'error')
            destination = url_for('booking.reschedule_times', booking_id=booking_id)
        elif result == 'changed':
            flash('This booking has changed. Review it before rescheduling.', 'error')
        elif result == 'rescheduled':
            flash('Booking rescheduled. The provider has been notified.', 'success')
        return redirect(destination, code=303)
