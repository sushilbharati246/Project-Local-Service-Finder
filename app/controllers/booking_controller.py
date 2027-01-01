
"""US 5.2 - booking intake, provider decisions and live customer status."""
from datetime import datetime
from io import BytesIO

from flask import (
    abort, flash, jsonify, redirect, render_template,
    request, send_file, url_for
)
from werkzeug.utils import secure_filename

from app.controllers.admin_controller import check_csrf
from app.models.booking import BookingModel
from app.models.reschedule_availability import ReschedulingPolicy
from app.models.provider import ProfileModel, NotificationModel
from app.models.tracking import TrackingModel
from app.models.tracking_policy import TrackingPolicy


class BookingController:
    def __init__(self):
        self.bookingmodel = BookingModel()
        self.profilemodel = ProfileModel()
        self.notificationmodel = NotificationModel()

    def book(self, user, provider_id):
        provider = self.profilemodel.get_public(provider_id) or abort(404)
        services = self.profilemodel.services(provider_id)

        if request.method == 'POST':
            check_csrf()
            form = request.form
            address = form.get('address', '').strip()
            notes = form.get('notes', '').strip()
            error = None
            photo = None

            try:
                service_id = int(form.get('service_id', ''))
                when = datetime.strptime(
                    form.get('date', '') + ' ' + form.get('time', ''),
                    '%Y-%m-%d %H:%M'
                )

                if when <= datetime.now():
                    raise ValueError('Choose a future date and time.')

                if not any(s['id'] == service_id for s in services):
                    raise ValueError('Select a valid service.')

                if not address or len(address) > 255 or len(notes) > 1000:
                    raise ValueError(
                        'Enter an address (up to 255 characters) and notes up to 1000 characters.'
                    )

                upload = request.files.get('photo')

                if upload and upload.filename:
                    data = upload.stream.read(2 * 1024 * 1024 + 1)

                    mime = (
                        'image/png' if data.startswith(b'\x89PNG\r\n\x1a\n')
                        else 'image/jpeg' if data.startswith(b'\xff\xd8\xff')
                        else None
                    )

                    if not mime or len(data) > 2 * 1024 * 1024:
                        raise ValueError(
                            'Attach a PNG or JPEG image of at most 2 MB.'
                        )

                    photo = (
                        secure_filename(upload.filename)[:200] or 'photo',
                        mime,
                        data
                    )

            except (ValueError, TypeError) as exc:
                error = (
                    str(exc)
                    if str(exc) in (
                        'Choose a future date and time.',
                        'Select a valid service.',
                        'Enter an address (up to 255 characters) and notes up to 1000 characters.',
                        'Attach a PNG or JPEG image of at most 2 MB.'
                    )
                    else 'Choose a valid service, date and time.'
                )

            if not error:
                booking_id = self.bookingmodel.create(
                    user['id'],
                    provider_id,
                    service_id,
                    when.date(),
                    when.time(),
                    address,
                    notes,
                    photo
                )

                if booking_id:
                    flash(
                        'Request sent to the provider. Your booking is pending.',
                        'success'
                    )
                    return redirect(url_for('booking.my_bookings'))

                error = (
                    'This provider, service or time is unavailable. '
                    'Please check your selection.'
                )

            flash(error, 'error')

        return render_template(
            'booking/book.html',
            p=provider,
            services=services,
            today=datetime.now().date().isoformat()
        )

    def incoming(self, user):
        items = self.bookingmodel.incoming(user['id'])

        # Add tracking status and permission fields required by incoming.html.
        items = TrackingModel().annotate(items)

        return render_template('booking/incoming.html', items=items)

    def decide(self, user, booking_id):
        check_csrf()

        action = request.form.get('action')
        reason = request.form.get('reason', '').strip()

        if action not in ('accept', 'decline'):
            abort(400, 'Invalid decision.')

        if action == 'decline' and (not reason or len(reason) > 500):
            flash('Enter a decline reason (1–500 characters).', 'error')
            return redirect(url_for('booking.incoming'))

        result = self.bookingmodel.decide(
            booking_id,
            user['id'],
            'confirmed' if action == 'accept' else 'declined',
            reason if action == 'decline' else ''
        )

        if result == 'missing':
            abort(404)

        flash(
            'Booking updated. The customer has been notified.'
            if result == 'updated'
            else 'This request has already been decided.',
            'success' if result == 'updated' else 'error'
        )

        return redirect(url_for('booking.incoming'))

    def complete(self, user, booking_id):
        """Mark an owned confirmed booking as completed."""
        check_csrf()

        result = self.bookingmodel.complete(booking_id, user['id'])

        if result == 'missing':
            abort(404)

        if result == 'invalid':
            flash(
                'Only confirmed bookings can be marked as completed.',
                'error'
            )
        else:
            flash(
                'Service marked as completed. The customer has been notified.',
                'success'
            )

        return redirect(url_for('booking.incoming'))

    def my_bookings(self, user):
        items = self.bookingmodel.for_customer(user['id'])

        for item in items:
            item['can_change'] = ReschedulingPolicy.eligible(item)
            item['can_track'] = TrackingPolicy.allowed(item)

        # US 8.2: tell the customer which of today's providers are already on the way.
        trackable = [item['id'] for item in items if item['can_track']]
        on_the_way = TrackingModel().statuses(trackable) if trackable else {}
        for item in items:
            item['on_the_way'] = on_the_way.get(item['id']) == TrackingModel.TRAVELLING

        return render_template('booking/my_bookings.html', items=items)

    def updates(self, user):
        items = (
            self.bookingmodel.customer_updates(user['id'])
            if user['role'] == 'user'
            else self.bookingmodel.provider_updates(user['id'])
            if user['role'] == 'provider'
            else []
        )

        response = jsonify(
            bookings=[
                {
                    'id': b['id'],
                    'status': b['status'],
                    'reason': b['decline_reason'],
                    'can_change': (
                        user['role'] == 'user'
                        and ReschedulingPolicy.eligible(b)
                    ),
                    'service_date': (
                        str(b['service_date'])
                        if b.get('service_date') else None
                    ),
                    'service_time': (
                        str(b['service_time'])
                        if b.get('service_time') is not None else None
                    ),
                    'cancellation_reason': b.get('cancellation_reason'),
                    'cancelled_at': (
                        str(b['cancelled_at'])
                        if b.get('cancelled_at') else None
                    )
                }
                for b in items
            ],
            unread=self.notificationmodel.unread_count(user['id'])
        )

        response.headers['Cache-Control'] = 'no-store'
        return response

    def photo(self, user, booking_id):
        item = self.bookingmodel.photo(
            booking_id,
            user['id'],
            user['role']
        )

        if not item or not item['photo_data']:
            abort(404)

        response = send_file(
            BytesIO(item['photo_data']),
            mimetype=item['photo_mime'],
            download_name=item['photo_name'],
            as_attachment=True,
            max_age=0
        )

        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'private, no-store'

        return response
