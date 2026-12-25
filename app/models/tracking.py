"""US 8.2 Part 1. Storage for provider tracking: one tracking session per booking,
the provider's latest position and the customer's destination.

This part only stores and reads data. The buttons, pages, map and ETA come in later parts.
Raw parameterised SQL only (no ORM)."""
import math
from datetime import datetime, timedelta

import pymysql

from .base_model import BaseModel
from .booking_inbox import BookingInbox
from .eta import EtaCalculator
from .tracking_policy import TrackingPolicy


class TrackingModel(BaseModel):
    ARRIVAL_RADIUS_KM = 0.03    # US 8.2 Part 6: within 30 m of the destination counts as arrived
    MIN_INTERVAL = timedelta(seconds=2)     # US 8.2 Part 3: at most one saved position per 2 seconds
    TRAVELLING = 'travelling'
    ARRIVED = 'arrived'
    STOPPED = 'stopped'

    @staticmethod
    def parse_coordinates(latitude, longitude):
        """Return (latitude, longitude) as floats rounded to 6 places, or raise ValueError."""
        values = []
        for value, limit, name in ((latitude, 90, 'Latitude'), (longitude, 180, 'Longitude')):
            if isinstance(value, bool) or value is None:
                raise ValueError(f'{name} is required.')
            try:
                number = float(str(value).strip()) if isinstance(value, str) else float(value)
            except (TypeError, ValueError):
                raise ValueError(f'{name} must be a number.') from None
            if not math.isfinite(number):
                raise ValueError(f'{name} must be a number.')
            if abs(number) > limit:
                raise ValueError(f'{name} must be between -{limit} and {limit}.')
            values.append(round(number, 6))
        return values[0], values[1]

    @staticmethod
    def _stamp(moment):
        return f'{(moment or datetime.now()):%Y-%m-%d %H:%M:%S}'

    @staticmethod
    def _text(value):
        if value is None or isinstance(value, str):
            return value
        return value.isoformat(sep=' ')

    @staticmethod
    def _number(value):
        return None if value is None else float(value)

    # ---- reading -------------------------------------------------------
    def get(self, booking_id):
        return self.db.query('SELECT * FROM booking_tracking WHERE booking_id=%s', (booking_id,), one=True)

    def destination(self, booking_id):
        """The customer's saved destination as {'latitude','longitude'}, or None."""
        row = self.db.query('SELECT latitude, longitude FROM booking_destinations WHERE booking_id=%s',
                            (booking_id,), one=True)
        if not row:
            return None
        return {'latitude': self._number(row['latitude']), 'longitude': self._number(row['longitude'])}

    def snapshot(self, booking_id):
        """JSON-safe view of the tracking state, or None if tracking never started.
        The provider's position is only included while the provider is travelling."""
        row = self.get(booking_id)
        if not row:
            return None
        live = row['status'] == self.TRAVELLING
        return {
            'booking_id': booking_id,
            'status': row['status'],
            'latitude': self._number(row['provider_lat']) if live else None,
            'longitude': self._number(row['provider_lng']) if live else None,
            'updated_at': self._text(row['location_updated_at']) if live else None,
            'started_at': self._text(row['started_at']),
            'ended_at': self._text(row['ended_at']),
            'destination': self.destination(booking_id),
        }

    # ---- writing -------------------------------------------------------
    def set_destination(self, booking_id, latitude, longitude, moment=None):
        latitude, longitude = self.parse_coordinates(latitude, longitude)
        self.db.execute('REPLACE INTO booking_destinations (booking_id, latitude, longitude, updated_at) '
                        'VALUES (%s, %s, %s, %s)', (booking_id, latitude, longitude, self._stamp(moment)))

    def begin(self, booking_id, moment=None):
        """Open the tracking session. A booking gets one session. Returns False if one exists."""
        try:
            with self.db.transaction():
                return self._open(booking_id, moment)
        except pymysql.err.IntegrityError:
            return False                   # a parallel request opened it first

    def _open(self, booking_id, moment):
        # Runs inside the caller's transaction.
        if self.db.query('SELECT booking_id FROM booking_tracking WHERE booking_id=%s FOR UPDATE',
                         (booking_id,), one=True):
            return False
        self.db.execute('INSERT INTO booking_tracking (booking_id, status, started_at) '
                        'VALUES (%s, %s, %s)', (booking_id, self.TRAVELLING, self._stamp(moment)))
        return True

    # US 8.2 Part 2 - the provider starts travelling.
    def start_for_provider(self, booking_id, provider_user_id, now=None):
        """Open tracking for the provider's own confirmed booking on the day of service.
        Returns 'started', 'missing', 'not_confirmed', 'not_today' or 'already'."""
        now = now or datetime.now()
        try:
            with self.db.transaction():
                # Same row lock the cancel, reschedule and decision flows use, so a booking
                # cancelled or moved a moment ago cannot be started.
                booking = self.db.query(
                    'SELECT b.id, b.status, b.service_date, b.service_time, b.reference, b.customer_id, '
                    'b.service_name FROM bookings b JOIN providers p ON p.id=b.provider_id WHERE b.id=%s AND p.user_id=%s FOR UPDATE',
                    (booking_id, provider_user_id), one=True)
                if not booking:
                    return 'missing'
                problem = TrackingPolicy.problem(booking, now)
                if problem:
                    return problem
                if not self._open(booking_id, now):
                    return 'already'
                BookingInbox().notify_on_the_way(booking)       # US 8.2 Part 8, same transaction
                return 'started'
        except pymysql.err.IntegrityError:
            return 'already'

    def statuses(self, booking_ids):
        """{booking_id: tracking status} for the bookings that have a session."""
        return {number: row['status'] for number, row in self._sessions(booking_ids).items()}

    def _sessions(self, booking_ids):
        """{booking_id: {'status', 'started_at'}} for the bookings that have a session."""
        ids = [int(i) for i in booking_ids]
        if not ids:
            return {}
        marks = ', '.join(['%s'] * len(ids))
        rows = self.db.query('SELECT booking_id, status, started_at FROM booking_tracking '
                             'WHERE booking_id IN (' + marks + ')', ids)
        return {row['booking_id']: row for row in rows}

    def annotate(self, items, now=None):
        """Add 'tracking_status', 'travel_started_at' and 'can_start_travel' to the provider's
        booking rows."""
        now = now or datetime.now()
        confirmed = [item for item in items if item.get('status') == 'confirmed']
        found = self._sessions([item['id'] for item in confirmed])
        for item in items:
            session = found.get(item['id'])
            item['tracking_status'] = session['status'] if session else None
            item['travel_started_at'] = self._moment(session['started_at']) if session else None
            item['can_start_travel'] = (item in confirmed and item['id'] not in found
                                        and TrackingPolicy.allowed(item, now))
        return items

    def record_location(self, booking_id, latitude, longitude, moment=None):
        """Save the provider's latest position. Only works while travelling; returns False otherwise."""
        latitude, longitude = self.parse_coordinates(latitude, longitude)
        with self.db.transaction():
            if not self._locked_travelling(booking_id):
                return False
            self.db.execute('UPDATE booking_tracking SET provider_lat=%s, provider_lng=%s, '
                            'location_updated_at=%s WHERE booking_id=%s',
                            (latitude, longitude, self._stamp(moment), booking_id))
        return True

    # US 8.2 Part 3 - the provider's browser sends its position.
    def record_for_provider(self, booking_id, provider_user_id, latitude, longitude, now=None):
        """Save the provider's latest position for their own travelling booking.
        Returns 'saved', 'arrived' (reached the destination), 'invalid', 'missing',
        'stopped' or 'too_fast'."""
        try:
            latitude, longitude = self.parse_coordinates(latitude, longitude)
        except ValueError:
            return 'invalid'
        now = now or datetime.now()
        with self.db.transaction():
            row = self.db.query(
                'SELECT t.status AS tracking_status, t.location_updated_at, b.status AS booking_status, '
                'b.reference, b.customer_id, b.service_name FROM booking_tracking t JOIN bookings b ON b.id=t.booking_id '
                'JOIN providers p ON p.id=b.provider_id '
                'WHERE t.booking_id=%s AND p.user_id=%s FOR UPDATE OF t',
                (booking_id, provider_user_id), one=True)
            if not row:
                return 'missing'
            if row['tracking_status'] != self.TRAVELLING or row['booking_status'] != 'confirmed':
                return 'stopped'
            last = self._moment(row['location_updated_at'])
            if last and timedelta(0) <= now - last < self.MIN_INTERVAL:
                return 'too_fast'
            if self._at_destination(booking_id, latitude, longitude):
                # US 8.2 Part 6: close enough to the destination, so tracking ends by itself.
                self._end(booking_id, self.ARRIVED, now)
                BookingInbox().notify_provider_arrived(row)
                return 'arrived'
            self.db.execute('UPDATE booking_tracking SET provider_lat=%s, provider_lng=%s, '
                            'location_updated_at=%s WHERE booking_id=%s',
                            (latitude, longitude, self._stamp(now), booking_id))
        return 'saved'

    def _at_destination(self, booking_id, latitude, longitude):
        target = self.destination(booking_id)
        return bool(target) and EtaCalculator.distance_km(
            latitude, longitude, target['latitude'], target['longitude']) <= self.ARRIVAL_RADIUS_KM

    # US 8.2 Part 6 - the provider presses "I've arrived".
    def arrive_for_provider(self, booking_id, provider_user_id, now=None):
        """End tracking for the provider's own travelling booking.
        Returns 'arrived', 'missing' (not theirs, or never started) or 'stopped' (already ended)."""
        with self.db.transaction():
            row = self.db.query(
                'SELECT t.status AS tracking_status, b.reference, b.customer_id, b.service_name '
                'FROM booking_tracking t '
                'JOIN bookings b ON b.id=t.booking_id JOIN providers p ON p.id=b.provider_id '
                'WHERE t.booking_id=%s AND p.user_id=%s FOR UPDATE OF t',
                (booking_id, provider_user_id), one=True)
            if not row:
                return 'missing'
            if row['tracking_status'] != self.TRAVELLING:
                return 'stopped'
            self._end(booking_id, self.ARRIVED, now)
            BookingInbox().notify_provider_arrived(row)
        return 'arrived'

    @staticmethod
    def _moment(value):
        if isinstance(value, str):
            try:
                return datetime.strptime(value[:19], '%Y-%m-%d %H:%M:%S')
            except ValueError:
                return None
        return value

    # US 8.2 Part 7 - called inside the cancel and reschedule transactions of the booking.
    def end_for_cancellation(self, booking_id, moment=None):
        """Stop a session that is still travelling. Runs in the caller's transaction."""
        self._quietly('UPDATE booking_tracking SET status=%s, ended_at=%s, provider_lat=NULL, '
                      'provider_lng=NULL, location_updated_at=NULL WHERE booking_id=%s AND status=%s',
                      (self.STOPPED, self._stamp(moment), booking_id, self.TRAVELLING))

    def reset_for_reschedule(self, booking_id):
        """A moved appointment starts again: forget the old session. Runs in the caller's transaction."""
        self._quietly('DELETE FROM booking_tracking WHERE booking_id=%s', (booking_id,))

    def _quietly(self, sql, args):
        # A missing tracking table (database script not run yet) must never block a cancellation.
        try:
            self.db.execute(sql, args)
        except pymysql.err.ProgrammingError as error:
            if error.args[0] != 1146:
                raise

    # US 8.2 Part 4 - what the customer's tracking page may see.
    def snapshot_for_customer(self, booking_id, customer_id, now=None):
        """Tracking state for the booking's own customer, or None when it is not theirs.
        The provider's position is only included while the provider is travelling and the
        booking is still confirmed."""
        booking = self.db.query('SELECT id, status, service_date, service_time FROM bookings '
                                'WHERE id=%s AND customer_id=%s', (booking_id, customer_id), one=True)
        if not booking:
            return None
        found = self.snapshot(booking_id)
        snap = found or {
            'booking_id': booking_id, 'status': 'not_started', 'latitude': None, 'longitude': None,
            'updated_at': None, 'started_at': None, 'ended_at': None,
            'destination': self.destination(booking_id)}
        snap['reason'] = None
        problem = TrackingPolicy.problem(booking, now)
        if snap['status'] == self.TRAVELLING and booking['status'] != 'confirmed':
            snap.update(status=self.STOPPED, latitude=None, longitude=None, updated_at=None)
            snap['reason'] = problem
        elif snap['status'] == 'not_started' and problem:
            # US 8.2 Part 7: nothing can be tracked unless confirmed and on the day of service.
            snap.update(status='unavailable', destination=None)
            snap['reason'] = problem
        last = self._moment(snap['updated_at'])
        snap['age_seconds'] = (max(0, int(((now or datetime.now()) - last).total_seconds()))
                               if last else None)
        snap['booking_status'] = booking['status']
        snap['trip_minutes'] = self.trip_minutes(snap)
        # US 8.2 Part 5: only while the position is shown and the customer has set a destination.
        snap['eta'] = (EtaCalculator.estimate(snap, snap['destination'], now)
                       if snap['latitude'] is not None and snap['destination'] else None)
        return snap

    def trip_minutes(self, snap):
        """Whole minutes between starting and arriving (None while travelling or when the trip
        was stopped, because a stopped trip never reached the customer)."""
        if snap.get('status') != self.ARRIVED:
            return None
        started, ended = self._moment(snap.get('started_at')), self._moment(snap.get('ended_at'))
        if not started or not ended or ended < started:
            return None
        return max(1, round((ended - started).total_seconds() / 60))

    def set_destination_for_customer(self, booking_id, customer_id, latitude, longitude, now=None):
        """Save where the customer is waiting. Returns 'saved', 'invalid', 'missing',
        'not_confirmed', 'not_today' or 'ended' (tracking already finished)."""
        try:
            latitude, longitude = self.parse_coordinates(latitude, longitude)
        except ValueError:
            return 'invalid'
        with self.db.transaction():
            row = self.db.query(
                'SELECT b.status, b.service_date, b.service_time, t.status AS tracking_status '
                'FROM bookings b LEFT JOIN booking_tracking t ON t.booking_id=b.id '
                'WHERE b.id=%s AND b.customer_id=%s FOR UPDATE OF b', (booking_id, customer_id), one=True)
            if not row:
                return 'missing'
            if row['status'] != 'confirmed':
                return 'not_confirmed'
            if row['tracking_status'] in (self.ARRIVED, self.STOPPED):
                return 'ended'
            if row['tracking_status'] is None and TrackingPolicy.problem(row, now):
                return 'not_today'                      # a pin can only be set on the day of service
            self.set_destination(booking_id, latitude, longitude, now)
        return 'saved'

    def arrive(self, booking_id, moment=None):
        return self._finish(booking_id, self.ARRIVED, moment)

    def stop(self, booking_id, moment=None):
        return self._finish(booking_id, self.STOPPED, moment)

    def _finish(self, booking_id, status, moment):
        with self.db.transaction():
            if not self._locked_travelling(booking_id):
                return False
            self._end(booking_id, status, moment)
        return True

    def _end(self, booking_id, status, moment):
        # Ends tracking and forgets the last position, so nothing stays visible afterwards.
        # Runs inside the caller's transaction, on a row the caller has locked.
        self.db.execute('UPDATE booking_tracking SET status=%s, ended_at=%s, provider_lat=NULL, '
                        'provider_lng=NULL, location_updated_at=NULL WHERE booking_id=%s',
                        (status, self._stamp(moment), booking_id))

    def _locked_travelling(self, booking_id):
        row = self.db.query('SELECT status FROM booking_tracking WHERE booking_id=%s FOR UPDATE',
                            (booking_id,), one=True)
        return bool(row) and row['status'] == self.TRAVELLING
