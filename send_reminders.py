"""Send any due 24-hour and 1-hour booking reminders once, then exit.

Run by hand:  python send_reminders.py
The app already does this every minute while it is running. Use this script to
test reminders, or from Windows Task Scheduler if the app is not always running.
"""
from app import create_app
from app.models.reminders import ReminderModel


def main():
    app = create_app({'REMINDERS_ENABLED': False})   # no background checker for a one-off run
    with app.app_context():
        count = ReminderModel().send_due()
    print(f'Booking reminders sent: {count}.')
    return count


if __name__ == '__main__':
    main()
