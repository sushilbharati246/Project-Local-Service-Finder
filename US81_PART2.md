# Week 4 · US 8.1 · Part 2 of 10

## Booking acceptance notifications

When a provider accepts a pending request, the customer receives one **Booking accepted** alert in Notifications. It includes the booking reference, appointment date, local time and service name as recorded at acceptance. Open the alert to view the current booking details. Previously stored notifications keep their original text and links.

### Install over Part 1

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. You should see test_booking_acceptance.py beside run.py.
3. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_booking_acceptance test_booking_inbox test_week3 -v
```

If the tests pass, run `python run.py`. The update uses the existing MySQL tables and packages. No SQL setup is needed.

### Check with two test accounts

1. As a customer, request a future service from an approved provider. Note the booking reference, date and time.
2. As the matching provider, open Incoming Requests and click Accept request.
3. As the customer, open Notifications. Check for one Booking accepted alert with the expected appointment details. Tap Open booking details and verify that the reference matches and the status is Confirmed.
4. Refresh Notifications. The same alert should still be available without a duplicate. Switch to Nepali in Settings and check the translated title and message. The service name stays as entered.
5. Decline a separate test request. Its original status notification should still work.

This step covers in-app acceptance only. The decision and notification share a MySQL transaction. Decline details, reminders and delivery outside the app are planned separately.
