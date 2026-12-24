"""US 8.2 - provider travel tracking (Part 2: the provider starts travelling)."""
from flask import abort, flash, jsonify, redirect, render_template, request, url_for

from app.controllers.admin_controller import check_csrf
from app.models.booking import BookingModel
from app.models.tracking import TrackingModel


class TrackingController:
    # Messages are translated at display time by LanguageCatalog.system_message.
    _MESSAGES = {
        'started': ('You are now on the way. Tracking started for this booking.', 'success'),
        'not_confirmed': ('Tracking can only be started for a confirmed booking.', 'error'),
        'not_today': ('Tracking can only be started on the day of the service.', 'error'),
        'already': ('Tracking has already started for this booking.', 'error'),
    }
    _ARRIVED = {
        'arrived': ('You have arrived. Tracking has stopped.', 'success'),
        'stopped': ('Tracking is not active for this booking.', 'error'),
    }

    def __init__(self):
        self.trackingmodel = TrackingModel()
        self.bookingmodel = BookingModel()

    def start_travel(self, user, booking_id):
        check_csrf()
        result = self.trackingmodel.start_for_provider(booking_id, user['id'])
        if result == 'missing':
            abort(404)                      # not this provider's booking
        message, category = self._MESSAGES[result]
        flash(message, category)
        return redirect(url_for('booking.incoming'))

    # US 8.2 Part 6 - the provider presses "I've arrived".
    def arrived(self, user, booking_id):
        check_csrf()
        result = self.trackingmodel.arrive_for_provider(booking_id, user['id'])
        if result == 'missing':
            abort(404)
        message, category = self._ARRIVED[result]
        flash(message, category)
        return redirect(url_for('booking.incoming'))

    # US 8.2 Part 3 - receives the provider's browser position (a fetch POST, answered with JSON).
    _LOCATION = {'saved': (200, None), 'arrived': (200, None), 'invalid': (400, 'Invalid location.'),
                 'missing': (404, 'Tracking has not started.'), 'stopped': (409, 'Tracking has ended.'),
                 'too_fast': (429, 'Sending too often.')}

    def send_location(self, user, booking_id):
        check_csrf()
        result = self.trackingmodel.record_for_provider(
            booking_id, user['id'], request.form.get('latitude'), request.form.get('longitude'))
        status, error = self._LOCATION[result]
        response = (jsonify(ok=True, arrived=result == 'arrived') if error is None
                    else jsonify(ok=False, error=error))
        response.status_code = status
        response.headers['Cache-Control'] = 'no-store'
        return response

    # US 8.2 Part 4 - the customer's tracking page, its JSON feed and the destination pin.
    def track_page(self, user, booking_id):
        booking = self.bookingmodel.get_for_customer(booking_id, user['id']) or abort(404)
        return render_template('booking/track.html', b=booking)

    @staticmethod
    def _json(payload, status=200):
        response = jsonify(payload)
        response.status_code = status
        response.headers['Cache-Control'] = 'no-store'
        return response

    def tracking_data(self, user, booking_id):
        snap = self.trackingmodel.snapshot_for_customer(booking_id, user['id'])
        if snap is None:
            return self._json({'ok': False, 'error': 'Booking not found.'}, 404)
        return self._json(dict(snap, ok=True))

    _DESTINATION = {'saved': (200, None), 'invalid': (400, 'Invalid location.'),
                    'missing': (404, 'Booking not found.'),
                    'not_confirmed': (409, 'Only a confirmed booking can be tracked.'),
                    'not_today': (409, 'Tracking is only available on the day of the service.'),
                    'ended': (409, 'Tracking has ended.')}

    def set_destination(self, user, booking_id):
        check_csrf()
        result = self.trackingmodel.set_destination_for_customer(
            booking_id, user['id'], request.form.get('latitude'), request.form.get('longitude'))
        status, error = self._DESTINATION[result]
        if error:
            return self._json({'ok': False, 'error': error}, status)
        return self._json({'ok': True, 'destination': self.trackingmodel.destination(booking_id)})
