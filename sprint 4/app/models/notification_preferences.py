
"""US 8.1 Part 6. Per-account notification category settings."""
from .base_model import BaseModel
from .user import now


class NotificationPreferences(BaseModel):
    # Settings page order. Keys are stored in MySQL, so never rename one.
    CATEGORIES = ('booking_requests', 'rescheduling', 'cancellations', 'reminders', 'tracking')
    INFO = {
        'booking_requests': ('Booking requests and decisions',
                             'New requests sent to you, and accepted or declined replies to your requests, including completion updates.'),
        'rescheduling': ('Booking rescheduling', 'When an appointment time is moved.'),
        'cancellations': ('Booking cancellations', 'When a booking is cancelled.'),
        'reminders': ('Booking reminders', 'Automatic reminders before your appointments.'),
        'tracking': ('Provider tracking', 'When your provider starts travelling to you or arrives.'),
    }
    # Alert title -> category. Titles that are not listed (profile approval or
    # rejection, account suspension or reactivation) are never switched off.
    _TITLES = {
        'New service request': 'booking_requests',
        'Booking accepted': 'booking_requests',
        'Booking declined': 'booking_requests',
        'Booking status updated': 'booking_requests',
        'Service completed': 'booking_requests',
        'Booking rescheduled': 'rescheduling',
        'Booking cancelled': 'cancellations',
        'Booking reminder': 'reminders',
        'Provider on the way': 'tracking',
        'Provider arrived': 'tracking',
    }
    # Roles that receive booking alerts and therefore see the settings page.
    ROLES = ('user', 'provider')

    @classmethod
    def category_for(cls, title):
        return cls._TITLES.get(title)

    @classmethod
    def delivery_sql(cls, category):
        """INSERT that saves the alert unless this account turned the category off.

        One statement keeps the alert in the caller's transaction and keeps the
        four bound values (user, title, message, time). The category is spliced
        in from the fixed list above, never from a request.
        """
        if category not in cls.CATEGORIES:
            raise ValueError('Unknown notification category')
        return ('INSERT INTO notifications (user_id, title, message, is_read, created_at) '
                'SELECT n.user_id, n.title, n.message, 0, n.created_at '
                'FROM (SELECT %s AS user_id, %s AS title, %s AS message, %s AS created_at) AS n '
                'WHERE NOT EXISTS (SELECT 1 FROM notification_preferences p '
                "WHERE p.user_id = n.user_id AND p.category = '" + category + "' AND p.enabled = 0)")

    def for_user(self, user_id):
        """Every category is on until the account turns it off."""
        settings = {category: True for category in self.CATEGORIES}
        rows = self.db.query('SELECT category, enabled FROM notification_preferences WHERE user_id=%s',
                             (user_id,))
        for row in rows:
            if row['category'] in settings:
                settings[row['category']] = bool(row['enabled'])
        return settings

    def save(self, user_id, enabled):
        """Store all categories at once: those in `enabled` are on, the rest are off."""
        chosen = set(enabled)
        stamp = now()
        with self.db.transaction():
            for category in self.CATEGORIES:
                value = 1 if category in chosen else 0
                self.db.execute(
                    'INSERT INTO notification_preferences (user_id, category, enabled, updated_at) '
                    'VALUES (%s, %s, %s, %s) '
                    'ON DUPLICATE KEY UPDATE enabled=%s, updated_at=%s',
                    (user_id, category, value, stamp, value, stamp))
