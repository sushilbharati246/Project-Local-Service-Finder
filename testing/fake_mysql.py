"""A small in-memory stand-in for the MySQL connection, written in plain Python.

The tests give the models this object instead of a real database. It understands exactly the
statements the models send (matched by their normalised text) and keeps the rows in lists of
dictionaries. A statement it does not know raises an error, so a new or changed SQL statement
cannot slip through the tests unnoticed.

It checks the models' logic: which rows are read, written, locked, rolled back. It does NOT check
MySQL syntax. That is checked by running the SQL scripts in MySQL Workbench."""
import copy
import re
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta

import pymysql


def _text(value):
    """Dates and times the way MySQL formats them inside TIMESTAMP(date, time)."""
    if isinstance(value, timedelta):                      # PyMySQL returns TIME columns as timedelta
        seconds = int(value.total_seconds())
        return f'{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}'
    if isinstance(value, (datetime, date, time)):
        return str(value)
    return str(value)


DEFAULT_DAY = '2030-01-15'


class FakeDb:
    TABLES = ('bookings', 'providers', 'notifications', 'notification_preferences',
              'booking_reminders', 'booking_tracking', 'booking_destinations')

    def __init__(self):
        self.tables = {name: [] for name in self.TABLES}
        self.next_id = {'notifications': 1, 'booking_reminders': 1}
        self.add('providers', id=3, user_id=8)
        self.add('providers', id=4, user_id=9)
        self.sql_log = []

    # ---- setup helpers used by the tests -----------------------------------------------
    def add(self, table, **row):
        self.tables[table].append(row)
        return row

    def rows(self, table, **where):
        return [copy.deepcopy(r) for r in self.tables[table] if all(r.get(k) == v for k, v in where.items())]

    def update(self, table, where=None, **fields):
        """Change columns on every row that matches `where` (a dict or a function of the row), or on all rows."""
        for row in self.tables[table]:
            hit = where(row) if callable(where) else all(row.get(k) == v for k, v in (where or {}).items())
            if hit:
                row.update(fields)

    def book(self, booking_id, status='confirmed', day=None, clock='09:30:00', provider_id=3,
             customer_id=2, service='Cleaning'):
        return self.add('bookings', id=booking_id, reference=f'LSF-T-{booking_id}', customer_id=customer_id,
                        provider_id=provider_id, service_name=service, service_date=f'{day or DEFAULT_DAY}',
                        service_time=clock, status=status)

    def prefer(self, user_id, category, enabled):
        self.add('notification_preferences', user_id=user_id, category=category, enabled=enabled)

    def alerts(self, user_id=None):
        return [dict(user_id=r['user_id'], title=r['title'], message=r['message'])
                for r in self.tables['notifications'] if user_id in (None, r['user_id'])]

    # ---- the connection interface the models use ----------------------------------------
    def query(self, sql, args=(), one=False):
        rows = self._run(sql, list(args))
        return (rows[0] if rows else None) if one else rows

    def execute(self, sql, args=()):
        return self._run(sql, list(args), writing=True)

    @contextmanager
    def transaction(self):
        saved = copy.deepcopy((self.tables, self.next_id))
        try:
            yield
        except BaseException:
            self.tables, self.next_id = saved
            raise

    # ---- statement handling ----------------------------------------------------------------
    @staticmethod
    def _normal(sql):
        sql = re.sub(r'\s+', ' ', sql).strip()
        return re.sub(r' FOR UPDATE( OF \w+)?$', '', sql)

    def _run(self, sql, args, writing=False):
        self.sql_log.append(sql)
        text = self._normal(sql)
        for pattern, handler in self._HANDLERS:
            match = pattern.match(text)
            if match:
                return handler(self, match, iter(args), text)
        raise AssertionError('FakeDb does not know this statement: ' + text)

    def _booking(self, booking_id):
        return next((b for b in self.tables['bookings'] if b['id'] == booking_id), None)

    def _tracking(self, booking_id):
        return next((t for t in self.tables['booking_tracking'] if t['booking_id'] == booking_id), None)

    def _pick(self, row, names):
        return {n.strip().split(' AS ')[-1].split('.')[-1]: row[n.strip().split(' AS ')[0].split('.')[-1]]
                for n in names.split(',')}

    # -- bookings --
    def _booking_of_provider(self, m, a, text):
        booking = self._booking(next(a))
        user_id = next(a)
        provider = next((p for p in self.tables['providers'] if booking and p['id'] == booking['provider_id']), None)
        if not booking or not provider or provider['user_id'] != user_id:
            return []
        return [self._pick(booking, m.group('cols'))]

    def _booking_of_customer(self, m, a, text):
        booking = self._booking(next(a))
        customer_id = next(a)
        if not booking or booking['customer_id'] != customer_id:
            return []
        return [self._pick(booking, m.group('cols'))]

    def _booking_with_tracking_for_customer(self, m, a, text):
        booking = self._booking(next(a))
        customer_id = next(a)
        if not booking or booking['customer_id'] != customer_id:
            return []
        track = self._tracking(booking['id'])
        return [dict(status=booking['status'], service_date=booking['service_date'],
                     service_time=booking['service_time'], tracking_status=track['status'] if track else None)]

    def _tracking_join(self, m, a, text):
        booking_id = next(a)
        track = self._tracking(booking_id)
        booking = self._booking(booking_id)
        if not track or not booking:
            return []
        if 'p.user_id=%s' in text:
            user_id = next(a)
            provider = next((p for p in self.tables['providers'] if p['id'] == booking['provider_id']), None)
            if not provider or provider['user_id'] != user_id:
                return []
        row = dict(tracking_status=track['status'], location_updated_at=track['location_updated_at'],
                   booking_status=booking['status'], reference=booking['reference'],
                   customer_id=booking['customer_id'], service_name=booking['service_name'])
        wanted = [c.strip().split(' AS ')[-1].split('.')[-1] for c in m.group('cols').split(',')]
        return [{k: row[k] for k in wanted}]

    def _bookings_by_reference(self, m, a, text):
        customer_id = next(a)
        refs = list(a)
        return [dict(id=b['id'], reference=b['reference']) for b in self.tables['bookings']
                if b['customer_id'] == customer_id and b['reference'] in refs]

    def _booking_by_id(self, m, a, text):
        booking = self._booking(next(a))
        return [copy.deepcopy(booking)] if booking else []

    def _provider_user(self, m, a, text):
        provider_id = next(a)
        return [dict(user_id=p['user_id']) for p in self.tables['providers'] if p['id'] == provider_id]

    # -- tracking --
    def _tracking_all(self, m, a, text):
        return [copy.deepcopy(t) for t in self.tables['booking_tracking']]

    def _tracking_one(self, m, a, text):
        row = self._tracking(next(a))
        if not row:
            return []
        cols = m.group('cols')
        return [copy.deepcopy(row)] if cols == '*' else [{c.strip(): row[c.strip()] for c in cols.split(',')}]

    def _tracking_in(self, m, a, text):
        ids = list(a)
        return [dict(booking_id=t['booking_id'], status=t['status'])
        return [dict(booking_id=t['booking_id'], status=t['status'], started_at=t['started_at'])
                for t in self.tables['booking_tracking'] if t['booking_id'] in ids]

    def _destinations_all(self, m, a, text):
        return [copy.deepcopy(d) for d in self.tables['booking_destinations']]

    def _destination_one(self, m, a, text):
        booking_id = next(a)
        return [dict(latitude=d['latitude'], longitude=d['longitude'])
                for d in self.tables['booking_destinations'] if d['booking_id'] == booking_id]

    def _tracking_insert(self, m, a, text):
        booking_id, status, started = next(a), next(a), next(a)
        if self._tracking(booking_id):
            raise pymysql.err.IntegrityError(1062, f"Duplicate entry '{booking_id}' for key 'PRIMARY'")
        self.add('booking_tracking', booking_id=booking_id, status=status, started_at=started, ended_at=None,
                 provider_lat=None, provider_lng=None, location_updated_at=None)
        return 0

    def _destination_replace(self, m, a, text):
        booking_id, lat, lng, stamp = next(a), next(a), next(a), next(a)
        self.tables['booking_destinations'] = [d for d in self.tables['booking_destinations']
                                               if d['booking_id'] != booking_id]
        self.add('booking_destinations', booking_id=booking_id, latitude=lat, longitude=lng, updated_at=stamp)
        return 0

    def _tracking_position(self, m, a, text):
        lat, lng, stamp, booking_id = next(a), next(a), next(a), next(a)
        row = self._tracking(booking_id)
        if row:
            row.update(provider_lat=lat, provider_lng=lng, location_updated_at=stamp)
        return 0

    def _tracking_end(self, m, a, text):
        status, stamp, booking_id = next(a), next(a), next(a)
        only = next(a) if 'AND status=%s' in text else None
        row = self._tracking(booking_id)
        if row and (only is None or row['status'] == only):
            row.update(status=status, ended_at=stamp, provider_lat=None, provider_lng=None,
                       location_updated_at=None)
        return 0

    def _tracking_delete(self, m, a, text):
        booking_id = next(a)
        self.tables['booking_tracking'] = [t for t in self.tables['booking_tracking']
                                           if t['booking_id'] != booking_id]
        return 0

    # -- notifications --
    def _notify_conditional(self, m, a, text):
        user_id, title, message, stamp = next(a), next(a), next(a), next(a)
        muted = any(p['user_id'] == user_id and p['category'] == m.group('category') and p['enabled'] == 0
                    for p in self.tables['notification_preferences'])
        if muted:
            return 0
        return self._store_alert(user_id, title, message, stamp)

    def _notify_plain(self, m, a, text):
        user_id, title, message, stamp = next(a), next(a), next(a), next(a)
        return self._store_alert(user_id, title, message, stamp)

    def _store_alert(self, user_id, title, message, stamp):
        number = self.next_id['notifications']
        self.next_id['notifications'] += 1
        self.add('notifications', id=number, user_id=user_id, title=title, message=message, is_read=0,
                 created_at=stamp)
        return number

    def _alerts_for_user(self, m, a, text):
        user_id = next(a)
        rows = [copy.deepcopy(n) for n in self.tables['notifications'] if n['user_id'] == user_id]
        return sorted(rows, key=lambda r: r['id'], reverse='DESC' in text)

    def _alerts_columns(self, m, a, text):
        cols = [c.strip() for c in m.group('cols').split(',')]
        rows = self.tables['notifications']
        if 'WHERE user_id=%s' in text:
            user_id = next(a)
            rows = [n for n in rows if n['user_id'] == user_id]
        return [{c: n[c] for c in cols} for n in sorted(rows, key=lambda r: r['id'])]

    def _mark_read(self, m, a, text):
        user_id = next(a)
        ids = list(a)
        for n in self.tables['notifications']:
            if n['user_id'] == user_id and n['is_read'] == 0 and n['id'] in ids:
                n['is_read'] = 1
        return 0

    # -- reminders --
    def _due(self, m, a, text):
        kind, low, high, limit = next(a), next(a), next(a), next(a)
        found = []
        for b in self.tables['bookings']:
            if b['status'] != 'confirmed' or b['service_date'] is None:
                continue
            starts = f"{_text(b['service_date'])} {_text(b['service_time'])}"
            claimed = any(r['booking_id'] == b['id'] and r['kind'] == kind and r['starts_at'] == starts
                          for r in self.tables['booking_reminders'])
            if not claimed and low < starts <= high:
                found.append((_text(b['service_date']), _text(b['service_time']), b['id']))
        return [dict(id=i) for _, _, i in sorted(found)[:limit]]

    def _claim(self, m, a, text):
        booking_id, kind, starts, sent = next(a), next(a), next(a), next(a)
        if any(r['booking_id'] == booking_id and r['kind'] == kind and r['starts_at'] == starts
               for r in self.tables['booking_reminders']):
            return 0                                          # INSERT IGNORE: nothing inserted
        number = self.next_id['booking_reminders']
        self.next_id['booking_reminders'] += 1
        self.add('booking_reminders', id=number, booking_id=booking_id, kind=kind, starts_at=starts, sent_at=sent)
        return number

    def _reminder_count(self, m, a, text):
        return [dict(n=len(self.tables['booking_reminders']))]

    def _reminder_pairs(self, m, a, text):
        rows = sorted(self.tables['booking_reminders'], key=lambda r: r['id'])
        return [dict(booking_id=r['booking_id'], kind=r['kind']) for r in rows]

    _HANDLERS = [
        (re.compile(r"^SELECT (?P<cols>b\.id, b\.status, b\.service_date, b\.service_time, b\.reference, b\.customer_id, b\.service_name) "
                    r"FROM bookings b JOIN providers p ON p\.id=b\.provider_id WHERE b\.id=%s AND p\.user_id=%s$"),
         _booking_of_provider),
        (re.compile(r"^SELECT (?P<cols>id, status, service_date, service_time) FROM bookings WHERE id=%s AND customer_id=%s$"),
         _booking_of_customer),
        (re.compile(r"^SELECT b\.status, b\.service_date, b\.service_time, t\.status AS tracking_status FROM bookings b "
                    r"LEFT JOIN booking_tracking t ON t\.booking_id=b\.id WHERE b\.id=%s AND b\.customer_id=%s$"),
         _booking_with_tracking_for_customer),
        (re.compile(r"^SELECT (?P<cols>t\.status AS tracking_status.*) FROM booking_tracking t JOIN bookings b ON b\.id=t\.booking_id "
                    r"JOIN providers p ON p\.id=b\.provider_id WHERE t\.booking_id=%s AND p\.user_id=%s$"),
         _tracking_join),
        (re.compile(r"^SELECT b\.id, b\.reference FROM bookings b WHERE b\.customer_id=%s AND b\.reference IN \((%s,? ?)+\)$"),
         _bookings_by_reference),
        (re.compile(r"^SELECT \* FROM bookings WHERE id=%s$"), _booking_by_id),
        (re.compile(r"^SELECT user_id FROM providers WHERE id=%s$"), _provider_user),
        (re.compile(r"^SELECT \* FROM booking_tracking$"), _tracking_all),
        (re.compile(r"^SELECT (?P<cols>\*|booking_id|status) FROM booking_tracking WHERE booking_id=%s$"), _tracking_one),
        (re.compile(r"^SELECT booking_id, status FROM booking_tracking WHERE booking_id IN \((%s,? ?)+\)$"), _tracking_in),
        (re.compile(r"^SELECT booking_id, status, started_at FROM booking_tracking WHERE booking_id IN \((%s,? ?)+\)$"), _tracking_in),
        (re.compile(r"^SELECT \* FROM booking_destinations$"), _destinations_all),
        (re.compile(r"^SELECT latitude, longitude FROM booking_destinations WHERE booking_id=%s$"), _destination_one),
        (re.compile(r"^INSERT INTO booking_tracking \(booking_id, status, started_at\) VALUES \(%s, %s, %s\)$"), _tracking_insert),
        (re.compile(r"^REPLACE INTO booking_destinations \(booking_id, latitude, longitude, updated_at\) VALUES \(%s, %s, %s, %s\)$"),
         _destination_replace),
        (re.compile(r"^UPDATE booking_tracking SET provider_lat=%s, provider_lng=%s, location_updated_at=%s WHERE booking_id=%s$"),
         _tracking_position),
        (re.compile(r"^UPDATE booking_tracking SET status=%s, ended_at=%s, provider_lat=NULL, provider_lng=NULL, "
                    r"location_updated_at=NULL WHERE booking_id=%s( AND status=%s)?$"), _tracking_end),
        (re.compile(r"^DELETE FROM booking_tracking WHERE booking_id=%s$"), _tracking_delete),
        (re.compile(r"^INSERT INTO notifications \(user_id, title, message, is_read, created_at\) SELECT n\.user_id, n\.title, "
                    r"n\.message, 0, n\.created_at FROM \(SELECT %s AS user_id, %s AS title, %s AS message, %s AS created_at\) AS n "
                    r"WHERE NOT EXISTS \(SELECT 1 FROM notification_preferences p WHERE p\.user_id = n\.user_id AND "
                    r"p\.category = '(?P<category>\w+)' AND p\.enabled = 0\)$"), _notify_conditional),
        (re.compile(r"^INSERT INTO notifications \(user_id, title, message, is_read, created_at\) VALUES \(%s, %s, %s, 0, %s\)$"),
         _notify_plain),
        (re.compile(r"^SELECT \* FROM notifications WHERE user_id = %s ORDER BY id DESC$"), _alerts_for_user),
        (re.compile(r"^SELECT (?P<cols>[a-z_, ]+) FROM notifications( WHERE user_id=%s)? ORDER BY id$"), _alerts_columns),
        (re.compile(r"^UPDATE notifications SET is_read=1 WHERE user_id=%s AND is_read=0 AND id IN \((%s,? ?)+\)$"), _mark_read),
        (re.compile(r"^SELECT b\.id FROM bookings b LEFT JOIN booking_reminders r ON r\.booking_id = b\.id AND r\.kind = %s "
                    r"AND r\.starts_at = TIMESTAMP\(b\.service_date, b\.service_time\) WHERE b\.status = 'confirmed' "
                    r"AND r\.id IS NULL AND TIMESTAMP\(b\.service_date, b\.service_time\) > %s "
                    r"AND TIMESTAMP\(b\.service_date, b\.service_time\) <= %s ORDER BY b\.service_date, b\.service_time LIMIT %s$"),
         _due),
        (re.compile(r"^INSERT IGNORE INTO booking_reminders \(booking_id, kind, starts_at, sent_at\) VALUES \(%s, %s, %s, %s\)$"), _claim),
        (re.compile(r"^SELECT COUNT\(\*\) AS n FROM booking_reminders$"), _reminder_count),
        (re.compile(r"^SELECT booking_id, kind FROM booking_reminders( ORDER BY id)?$"), _reminder_pairs),
    ]


# -- US 1.4 availability --
FakeDb.TABLES += ('provider_working_hours', 'provider_time_off')
_init = FakeDb.__init__


def _init_with_availability(self):
    _init(self)
    self.tables.setdefault('provider_working_hours', [])
    self.tables.setdefault('provider_time_off', [])


def _hours(self, m, a, text):
    provider_id = next(a)
    return [dict(r) for r in self.tables['provider_working_hours'] if r['provider_id'] == provider_id]


def _time_off(self, m, a, text):
    provider_id, today = next(a), next(a)
    return [dict(r) for r in self.tables['provider_time_off']
            if r['provider_id'] == provider_id and r['off_date'] >= today]


FakeDb.__init__ = _init_with_availability
FakeDb._HANDLERS = FakeDb._HANDLERS + [
    (re.compile(r'^SELECT weekday, start_time, end_time FROM provider_working_hours'), _hours),
    (re.compile(r'^SELECT id, off_date, start_time, end_time FROM provider_time_off'), _time_off),
]
