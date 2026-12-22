# Week 4 · US 8.1 · Part 7 of 10

## Automatic 24-hour reminders

While the app is running, it checks once a minute for **confirmed** bookings that start within the next 24 hours. For each one, the customer and the provider each receive one **Booking reminder** in Notifications, with the reference, date, time and service. Open the reminder to view the booking.

Rules:

- Only confirmed bookings are reminded. Pending, declined and cancelled bookings are not.
- Each appointment time is reminded **once**, even if the checker runs many times or runs in two places at once.
- If a booking is rescheduled, the new time gets its own reminder.
- A booking that is cancelled or moved just before the check is skipped.
- A booking that is confirmed with less than 24 hours left is reminded at the next check. A booking that is already inside its last hour is left for Part 8 (1-hour reminders).
- Reminders are a new category on **Settings → Notification settings** ("Booking reminders"). Turning it off skips reminders for that account only.

### Install over Part 6

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. **Run the SQL first.** In MySQL Workbench, open and run `lsf_full_schema_through_US81_Part7.sql` (your full script with Part 7 added). It is safe to rerun and only adds one table, `booking_reminders`. Run the whole script. The last results should be `READY: Part 7 schema verified` and `READY: Database updated through US 8.1 Part 7`. If you prefer only the new part, run `us81_part7_update.sql` instead.
3. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. New: `app/scheduler.py`, `app/models/reminders.py`, `send_reminders.py`, `test_booking_reminders.py`. Replaced: `app/__init__.py`, `app/models/booking_inbox.py`, `app/models/notification_preferences.py`, `app/models/language.py`, `setup.sql`, `test_notification_settings.py`. Your `config.py` is not changed.
4. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_booking_reminders test_notification_settings test_booking_inbox test_booking_decline test_booking_acceptance test_booking_rescheduled test_booking_cancellation_notice -v
```

If the tests pass, run `python run.py`. The reminder checker starts by itself, about 5 seconds after start-up, then every 60 seconds.

If the SQL has not been run yet, the app keeps working. The terminal shows one "Reminder check failed" line and no reminders are sent until the table exists.

### Check with two test accounts

1. As a customer, book a service for **tomorrow** at a time less than 24 hours from now (for example, now plus 10 hours). As the matching provider, accept it.
2. Within a minute, open Notifications as the customer and then as the provider. Each should have one **Booking reminder** with the same reference, date, time and service. Open it to see the booking.
3. Wait two more minutes and refresh. There should still be exactly one reminder per account.
4. In Workbench, run `SELECT * FROM booking_reminders;`. There should be one row for this booking with kind `24h`.
5. Reschedule the booking to another time within the next 24 hours. Within a minute, both accounts receive a second reminder for the new time.
6. Book and accept a second service within 24 hours, then cancel it straight away as the customer. Neither account should get a reminder.
7. As the customer, untick **Booking reminders** in Notification settings and save. Book and accept a third service within 24 hours. Only the provider should receive the reminder.
8. Switch to Nepali in Settings and check the reminder title and message.

To send reminders on demand without waiting for the minute check, run this in the project folder with the virtual environment active. It prints how many bookings were reminded.

```powershell
python send_reminders.py
```

### Notes

- Reminders are only sent while the app (or `send_reminders.py`) is running. If the app was off, the next check after start-up sends the reminders that are still due.
- Times are your computer's local time, the same as bookings and the rest of the app.
- To stop the background checker without removing the feature, set `LSF_REMINDERS=0` before starting the app. `LSF_REMINDER_INTERVAL` changes the seconds between checks (default 60, minimum 5).
- If the app is not always running, `send_reminders.py` can be run by Windows Task Scheduler every 5 minutes. Use the project's `venv\Scripts\python.exe` as the program, `send_reminders.py` as the argument and the project folder as "Start in". It never sends a reminder twice.
- Each reminder and its claim are saved in one MySQL transaction. If saving an alert fails, no reminder is recorded, so the next check tries again.

Suggested commit: `US 8.1 Part 7 - Add automatic 24-hour booking reminders`
