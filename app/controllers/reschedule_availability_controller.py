"""US 5.3 Parts 4–5 — publish times and review conflict-checked availability."""
from datetime import datetime

from flask import abort, flash, redirect, render_template, request, session, url_for
from app.controllers.admin_controller import check_csrf
from app.models.booking import BookingModel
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

    def customer_times(self, user, booking_id):
        booking = self.bookings.get_for_customer(booking_id, user['id'])
        if booking is None:
            abort(404)
        if not ReschedulingPolicy.eligible(booking):
            abort(403, 'Only future pending or confirmed bookings can be rescheduled.')
        # Read-only, conflict-checked times for the authenticated customer's booking.
        # There is no customer-supplied provider ID and no booking mutation.
        slots = self.availability.available_for_booking(booking)
        return render_template('booking/reschedule_times.html', b=booking, slots=slots)
