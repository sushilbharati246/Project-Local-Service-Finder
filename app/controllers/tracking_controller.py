"""US 8.2 - provider travel tracking (Part 2: the provider starts travelling)."""
from flask import abort, flash, redirect, url_for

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
