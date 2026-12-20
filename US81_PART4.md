# Week 4 · US 8.1 · Part 4 of 10

## Rescheduling notifications

When a customer reschedules a booking, both people are told in Notifications. The provider keeps the existing **Booking rescheduled** alert. The customer now also receives a **Booking rescheduled** confirmation with the booking reference, the old time, the new time and the service name. Open either alert to view the current booking. Previously stored alerts keep their original text and links.

### Install over Part 3

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. These files are replaced: `app/models/booking_inbox.py`, `app/models/language.py`, `app/models/rescheduling.py`, `test_rescheduling.py` and `test_us53_integration.py`. `test_booking_rescheduled.py` is new.
3. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_booking_rescheduled test_rescheduling test_us53_integration test_booking_inbox test_booking_decline test_booking_acceptance -v
```

If the tests pass, run `python run.py`. The update uses the existing MySQL tables and packages. No SQL setup is needed.

`test_rescheduling.py` and `test_us53_integration.py` changed only in their expected write and notification counts, because a reschedule now saves one more alert.

### Check with two test accounts

1. As a provider, publish a future rescheduling time in Rescheduling times.
2. As a customer with a pending or confirmed future booking with that provider, open the booking, choose Reschedule, pick the time and confirm. Note the old and new times.
3. As the customer, open Notifications. Check for one Booking rescheduled alert with the same reference, the old time, the new time and the service name. Tap Open booking details and verify that the booking shows the new time.
4. As the provider, open Notifications. Check that the existing Booking rescheduled alert is still there once, with the same times, and that it opens Incoming Requests.
5. Refresh both Notifications pages. Neither alert should be duplicated. Switch to Nepali in Settings and check the translated title and message. The service name stays as entered.
6. Try to confirm the same reschedule again from an old tab. It should be refused and send no new alerts.

### Notes

- The booking change, the used time slot and both alerts share one MySQL transaction. If either alert cannot be saved, the whole reschedule is rolled back.
- The customer is the signed-in account that owns the booking, never a value from the form.
- Times show as year-month-day and 24-hour time, the same as the provider alert.

This step covers rescheduling alerts only. Cancellation alerts, settings, reminders and delivery outside the app are planned separately.
