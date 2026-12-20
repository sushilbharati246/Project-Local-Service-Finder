# Week 4 · US 8.1 · Part 3 of 10

## Booking decline notifications with reason

When a provider declines a pending request, the customer receives one **Booking declined** alert in Notifications. It shows the booking reference and the reason the provider entered. Open the alert to view the booking details. Previously stored decline alerts keep their original text and links.

### Install over Part 2

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. These files are replaced: `app/models/booking.py`, `app/models/booking_inbox.py`, `app/models/language.py` and `test_booking_acceptance.py`. `test_booking_decline.py` is new.
3. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_booking_decline test_booking_acceptance test_booking_inbox test_week3 -v
```

If the tests pass, run `python run.py`. The update uses the existing MySQL tables and packages. No SQL setup is needed.

`test_booking_acceptance.py` changed in one place: its decline test now expects the new Booking declined alert instead of the old generic status text.

### Check with two test accounts

1. As a customer, request a future service from an approved provider. Note the booking reference.
2. As the matching provider, open Incoming Requests, enter a reason such as "Fully booked that day" and click Confirm decline.
3. As the customer, open Notifications. Check for one Booking declined alert with the same reference and the reason you entered. Tap Open booking details and verify that the status is Declined and the same reason is shown.
4. Refresh Notifications. The alert should appear once, with no duplicate. Switch to Nepali in Settings and check the translated title and message. The reason stays as the provider entered it.
5. Accept a separate test request. Its Booking accepted alert should still work.

### Notes

- The decline, the saved reason and the notification share one MySQL transaction. If the notification cannot be saved, the decline is rolled back.
- A reason is required (1–500 characters). In the alert, line breaks become spaces, and a reason too long for the 500-character message column is cut with "…". My Bookings always shows the full reason.
- The alert goes only to the booking's customer, taken from the locked booking record and never from the form.

This step covers in-app decline only. Rescheduling, cancellation, settings, reminders and delivery outside the app are planned separately.
