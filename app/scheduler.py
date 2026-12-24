"""US 8.1 Part 7. Background checker that sends booking reminders while the app runs."""
import os
import threading


class ReminderScheduler:
    _started = False
    _lock = threading.Lock()

    def __init__(self, app, interval):
        self.app = app
        self.interval = max(5, int(interval))
        self._stop = threading.Event()
        self._last_error = None

    @classmethod
    def start_for(cls, app):
        """Start one checker per process. Off in tests, off if LSF_REMINDERS=0."""
        if not app.config.get('REMINDERS_ENABLED') or app.testing:
            return None
        if app.debug and os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
            return None                      # the auto-reloader's parent process
        with cls._lock:
            if cls._started:
                return None
            cls._started = True
        scheduler = cls(app, app.config['REMINDER_INTERVAL_SECONDS'])
        thread = threading.Thread(target=scheduler.run, name='lsf-reminders', daemon=True)
        thread.start()
        return scheduler

    def run(self):
        delay = 5                              # first check shortly after start-up
        while not self._stop.wait(delay):
            self.run_once()
            delay = self.interval

    def run_once(self):
        from app.models.reminders import ReminderModel
        with self.app.app_context():          # closes the DB connection when done
            try:
                ReminderModel().send_due()
                self._last_error = None
            except Exception as error:
                # Typically the table is missing (us81_part7_update.sql not run yet).
                # Log a given problem once instead of every minute.
                if str(error) != self._last_error:
                    self.app.logger.error('Reminder check failed: %s', error)
                self._last_error = str(error)

    def stop(self):
        self._stop.set()
