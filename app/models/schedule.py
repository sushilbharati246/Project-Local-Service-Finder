"""US 1.4 - the availability rules, with no database or Flask code."""
from datetime import date, datetime, time, timedelta

DAY_NAMES = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
DISPLAY_ORDER = (6, 0, 1, 2, 3, 4, 5)  # Sunday first


def to_time(value):
    if isinstance(value, time):
        return value
    if isinstance(value, timedelta):  # PyMySQL returns TIME columns as timedelta
        return (datetime.min + value).time()
    try:
        return datetime.strptime(value or '', '%H:%M').time()
    except ValueError:
        raise ValueError('Please enter a valid time.') from None


class TimeRange:
    """From start (included) to end (excluded). Always valid once created."""

    def __init__(self, start, end):
        start, end = to_time(start), to_time(end)
        if end <= start:
            raise ValueError('End time must be after start time.')
        self.__start, self.__end = start, end

    @property
    def start(self):
        return self.__start

    @property
    def end(self):
        return self.__end

    @property
    def label(self):
        return f'{self.__start:%H:%M} - {self.__end:%H:%M}'

    def contains(self, clock):
        return self.__start <= clock < self.__end

    def overlaps(self, other):
        return self.__start < other.end and other.start < self.__end


class TimeOff:
    """Parent of the two kinds of unavailability."""

    def __init__(self, day, off_id=None):
        self.__day, self.__id = day, off_id

    @property
    def day(self):
        return self.__day

    @property
    def id(self):
        return self.__id

    @property
    def period(self):
        return None

    @property
    def label(self):
        raise NotImplementedError

    def blocks(self, clock):
        raise NotImplementedError

    def clashes_with(self, other):
        return self.day == other.day and (
            self.period is None or other.period is None or self.period.overlaps(other.period))

    @staticmethod
    def create(day, start=None, end=None, off_id=None):
        if start in (None, '') and end in (None, ''):
            return FullDayOff(day, off_id)
        return PartialDayOff(day, TimeRange(start, end), off_id)


class FullDayOff(TimeOff):
    @property
    def label(self):
        return 'Whole day'

    def blocks(self, clock):
        return True


class PartialDayOff(TimeOff):
    def __init__(self, day, period, off_id=None):
        super().__init__(day, off_id)
        self.__period = period

    @property
    def period(self):
        return self.__period

    @property
    def label(self):
        return self.__period.label

    def blocks(self, clock):
        return self.__period.contains(clock)


class Schedule:
    """A provider's weekly hours and time off."""

    def __init__(self, weekly, time_off):
        self.__weekly = dict(weekly)  # {weekday: TimeRange}
        self.__time_off = tuple(time_off)

    @property
    def time_off(self):
        return self.__time_off

    @property
    def has_hours(self):
        return bool(self.__weekly)

    def week(self):
        return [{'weekday': d, 'name': DAY_NAMES[d], 'hours': self.__weekly.get(d)} for d in DISPLAY_ORDER]

    def allows(self, day, clock):
        """Can an appointment start then? Without saved hours only time off blocks."""
        if self.has_hours:
            hours = self.__weekly.get(day.weekday())
            if hours is None or not hours.contains(clock):
                return False
        return not any(off.day == day and off.blocks(clock) for off in self.__time_off)

    def day_summary(self, day):
        """What the booking page needs to check a chosen time."""
        hours = self.__weekly.get(day.weekday())
        offs = [off for off in self.__time_off if off.day == day]
        closed = (self.has_hours and hours is None) or any(off.period is None for off in offs)
        return {'closed': closed,
                'start': f'{hours.start:%H:%M}' if hours else None,
                'end': f'{hours.end:%H:%M}' if hours else None,
                'blocked': [[f'{o.period.start:%H:%M}', f'{o.period.end:%H:%M}'] for o in offs if o.period]}
