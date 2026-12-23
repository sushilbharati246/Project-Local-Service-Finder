# Week 4 · US 8.1 · Part 8 of 10

## Automatic 1-hour reminders

Part 7 sent one reminder when a confirmed booking was 24 hours away. Part 8 adds a second one when the booking is **within the next hour**. The customer and the provider each get a **Booking reminder** in Notifications, for example: "Reminder: your appointment starts within 1 hour, on 2030-01-15 at 08:15. Service: Cleaning". Open it to view the booking.

Rules:

- A booking gets at most one 24-hour reminder and one 1-hour reminder for each appointment time.
- The two windows never overlap. A reminder is sent when the booking starts later than 1 hour from now and up to 24 hours (24-hour reminder), or later than now and up to 1 hour (1-hour reminder).
- A booking confirmed with less than 1 hour left gets only the 1-hour reminder. A booking that has already started gets none.
- Only confirmed bookings are reminded. If a booking is cancelled before the check, it gets no further reminder.
- If a booking is rescheduled, the new time starts again from the 24-hour reminder.
- Both reminders use the same **Booking reminders** setting from Part 6. Turning it off skips both for that account.

### Install over Part 7

No SQL changes. Part 7's `booking_reminders` table already stores the reminder kind, so there is nothing to run in MySQL Workbench.

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. Replaced: `app/models/reminders.py`, `app/models/booking_inbox.py`, `app/models/language.py`, `send_reminders.py`, `test_booking_reminders.py`. Nothing is new, and `config.py` is not touched.
3. If your team keeps tests in a `testing` folder as well, copy `test_booking_reminders.py` there too.
4. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_booking_reminders test_notification_settings test_booking_inbox test_booking_decline test_booking_acceptance test_booking_rescheduled test_booking_cancellation_notice -v
```

If the tests pass, run `python run.py`. The checker that started in Part 7 now sends both kinds.

### Check with two test accounts

1. As a customer, book a service for **today**, about 40 minutes from now. As the matching provider, accept it.
2. Within a minute, both accounts should have one **Booking reminder** that says "within 1 hour". There should be no 24-hour reminder, because less than an hour was left.
3. In Workbench, run `SELECT booking_id, kind, starts_at FROM booking_reminders ORDER BY id;`. The booking should have one row with kind `1h`.
4. Wait a few minutes and refresh Notifications. There should still be exactly one reminder per account.
5. To see both kinds for one booking, book a service about 25 hours from now and accept it. Later, once it is within 24 hours, both accounts get the 24-hour reminder. About an hour before the start, they get the 1-hour reminder. Do this test by changing the booking time in the app (reschedule) if you do not want to wait.
6. Cancel a booking after its 24-hour reminder. No 1-hour reminder should arrive.
7. Switch to Nepali in Settings and check the 1-hour message.

To send due reminders at once instead of waiting for the one-minute check, run `python send_reminders.py`. It prints the number of reminders sent.

### Notes

- As in Part 7, reminders are only sent while the app (or `send_reminders.py`) is running, and times are your computer's local time.
- If the app was off for a while, the next check sends whichever reminders are still due. A reminder whose window has already passed is skipped.
- If you run `send_reminders.py` from Windows Task Scheduler, run it every 5 minutes or less, so the 1-hour reminder arrives close to the hour.
- Each reminder and its record are saved together in one MySQL transaction. If saving an alert fails, the next check tries again.

Suggested commit: `US 8.1 Part 8 - Add automatic 1-hour booking reminders`
