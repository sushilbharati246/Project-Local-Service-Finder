"""US 1.4 - providers set availability; customers see it."""
from datetime import date

from flask import abort, flash, jsonify, redirect, render_template, request, url_for

from app.controllers.admin_controller import check_csrf
from app.models.availability import AvailabilityModel
from app.models.provider import ProfileModel
from app.models.schedule import TimeRange, TimeOff


def _date(text):
    try:
        return date.fromisoformat(text or '')
    except ValueError:
        raise ValueError('Please choose a valid date.') from None


class AvailabilityController:
    def __init__(self):
        self.availability = AvailabilityModel()
        self.profiles = ProfileModel()

    def _provider_id(self, user):
        return self.availability.provider_id_for(user['id'])

    def manage(self, user):
        provider_id = self._provider_id(user)
        if not provider_id:
            flash('Create your provider profile first.', 'error')
            return redirect(url_for('provider_profile.edit'))
        return render_template('provider/availability.html', provider_id=provider_id,
                               schedule=self.availability.schedule(provider_id),
                               today=date.today().isoformat())

    def _change(self, user, action, success):
        """Shared steps of every POST."""
        check_csrf()
        if not self._provider_id(user):
            abort(404)
        try:
            action()
            flash(success, 'success')
        except ValueError as error:
            flash(str(error), 'error')
        return redirect(url_for('availability.manage'))

    def save_week(self, user):
        def action():
            weekly = {}
            for value in request.form.getlist('days'):
                if value not in ('0', '1', '2', '3', '4', '5', '6'):
                    raise ValueError('Choose a valid day.')
                weekly[int(value)] = TimeRange(request.form.get('start_' + value),
                                               request.form.get('end_' + value))
            self.availability.save_week(user['id'], weekly)
        return self._change(user, action, 'Working days and hours saved.')

    def add_time_off(self, user):
        def action():
            start = end = None
            if request.form.get('whole_day') != 'on':
                start, end = request.form.get('start'), request.form.get('end')
                if not (start and end):
                    raise ValueError('Enter both times, or tick Whole day.')
            off = TimeOff.create(_date(request.form.get('date')), start, end)
            self.availability.add_time_off(user['id'], off)
        return self._change(user, action, 'Marked as unavailable.')

    def remove_time_off(self, user, off_id):
        return self._change(user, lambda: self.availability.remove_time_off(user['id'], off_id),
                            'Time off removed.')

    def day(self, provider_id):
        if not self.profiles.get_public(provider_id):
            abort(404)
        try:
            day = _date(request.args.get('date'))
        except ValueError:
            abort(400)
        return jsonify(self.availability.schedule(provider_id).day_summary(day))
