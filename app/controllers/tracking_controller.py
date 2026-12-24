"""US 8.2 - provider travel tracking (Part 2: the provider starts travelling)."""
from flask import abort, flash, jsonify, redirect, request, url_for

from app.controllers.admin_controller import check_csrf
from app.models.tracking import TrackingModel


class TrackingController:
    # Messages are translated at display time by LanguageCatalog.system_message.
    _MESSAGES = {
        'started': ('You are now on the way. Tracking started for this booking.', 'success'),
        'not_confirmed': ('Tracking can only be started for a confirmed booking.', 'error'),
        'not_today': ('Tracking can only be started on the day of the service.', 'error'),
        'already': ('Tracking has already started for this booking.', 'error'),
    }

    def __init__(self):
        self.trackingmodel = TrackingModel()

    def start_travel(self, user, booking_id):
        check_csrf()
        result = self.trackingmodel.start_for_provider(booking_id, user['id'])
        if result == 'missing':
            abort(404)                      # not this provider's booking
        message, category = self._MESSAGES[result]
        flash(message, category)
        return redirect(url_for('booking.incoming'))

    # US 8.2 Part 3 - receives the provider's browser position (a fetch POST, answered with JSON).
    _LOCATION = {'saved': (200, None), 'invalid': (400, 'Invalid location.'),
                 'missing': (404, 'Tracking has not started.'), 'stopped': (409, 'Tracking has ended.'),
                 'too_fast': (429, 'Sending too often.')}

    def send_location(self, user, booking_id):
        check_csrf()
        result = self.trackingmodel.record_for_provider(
            booking_id, user['id'], request.form.get('latitude'), request.form.get('longitude'))
        status, error = self._LOCATION[result]
        response = jsonify(ok=error is None) if error is None else jsonify(ok=False, error=error)
        response.status_code = status
        response.headers['Cache-Control'] = 'no-store'
        return response
