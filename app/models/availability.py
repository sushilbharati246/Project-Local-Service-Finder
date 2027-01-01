"""US 1.4 - reads and writes working hours and time off."""
from datetime import date

from .base_model import BaseModel
from .schedule import Schedule, TimeRange, TimeOff


class AvailabilityModel(BaseModel):
    def provider_id_for(self, user_id, lock=False):
        row = self.db.query(
            'SELECT id FROM providers WHERE user_id=%s ORDER BY id LIMIT 1'
            + (' FOR UPDATE' if lock else ''), (user_id,), one=True)
        return row['id'] if row else None

    def schedule(self, provider_id):
        weekly = {row['weekday']: TimeRange(row['start_time'], row['end_time']) for row in self.db.query(
            'SELECT weekday, start_time, end_time FROM provider_working_hours WHERE provider_id=%s',
            (provider_id,))}
        time_off = [TimeOff.create(row['off_date'], row['start_time'], row['end_time'], row['id'])
                    for row in self.db.query(
                        'SELECT id, off_date, start_time, end_time FROM provider_time_off '
                        'WHERE provider_id=%s AND off_date>=%s ORDER BY off_date, start_time',
                        (provider_id, date.today()))]
        return Schedule(weekly, time_off)

    def save_week(self, user_id, weekly):
        # The provider row lock is the same one bookings wait on.
        with self.db.transaction():
            provider_id = self.provider_id_for(user_id, lock=True)
            self.db.execute('DELETE FROM provider_working_hours WHERE provider_id=%s', (provider_id,))
            for weekday, hours in weekly.items():
                self.db.execute(
                    'INSERT INTO provider_working_hours (provider_id, weekday, start_time, end_time) '
                    'VALUES (%s,%s,%s,%s)', (provider_id, weekday, hours.start, hours.end))

    def add_time_off(self, user_id, off):
        if off.day < date.today():
            raise ValueError('You cannot mark a past date.')
        with self.db.transaction():
            provider_id = self.provider_id_for(user_id, lock=True)
            if any(off.clashes_with(old) for old in self.schedule(provider_id).time_off):
                raise ValueError('That time is already marked unavailable.')
            period = off.period
            self.db.execute(
                'INSERT INTO provider_time_off (provider_id, off_date, start_time, end_time) VALUES (%s,%s,%s,%s)',
                (provider_id, off.day, period.start if period else None, period.end if period else None))

    def remove_time_off(self, user_id, off_id):
        provider_id = self.provider_id_for(user_id)
        self.db.execute('DELETE FROM provider_time_off WHERE id=%s AND provider_id=%s', (off_id, provider_id))
