# Week 4 · US 8.1 · Part 1 of 10

## Booking links in Notifications

Install this update over US 5.3 Part 8 in the existing FlaskApp-OOP folder. No new package, table or SQL script is required.

1. Stop Flask with Ctrl+C. Run `git status` in VS Code. Save any work in progress and compare overlapping edits from teammates before replacing files.
2. Extract the contents of the ZIP into the folder that contains run.py. Merge the app folders. The new test_booking_inbox.py should be beside run.py.
3. In the project's activated virtual environment, run the tests.

```powershell
python -m unittest test_booking_inbox -v
```

If all nine tests pass, start the app with `python run.py`.

## Check in the website

Use test accounts. An existing accepted or declined booking notification also works.

1. As a customer, send a booking request. As the matching provider, open Notifications and tap the new request. Incoming Requests should highlight that booking.
2. Accept or decline the test request. Open Notifications as the customer. Select the status notification. Check that the reference matches the Manage booking page.
3. Reopen Notifications. The item stays clickable and the New notification label disappears. Try the same flow in Nepali.
4. Account messages, missing bookings and messages without a recognized reference should have no booking link. A signed-in customer cannot open a different customer's booking by editing the URL.

This version reads the booking reference at the beginning of recognized event messages and checks it against the signed-in customer's or provider's actual bookings. It only marks the retrieved unread items as read. An alert that arrives after the query stays unread for the next visit.

Part 1 reuses existing in-app alerts. The later parts add the remaining events, preferences and scheduled delivery.

## Proposed sequence

1. Open the matching booking from an existing notification.
2. Show service and appointment details in acceptance alerts.
3. Explain declined requests and link to the provider's reason.
4. Send the customer a change alert showing the old and new appointment.
5. Send the customer a cancellation receipt and preserve the provider notice.
6. Save separate notification category preferences.
7. Schedule 24-hour reminders for confirmed bookings and prevent duplicates.
8. Add 1-hour reminders and recheck changes and cancellations.
9. Add opt-in delivery outside the app and handle delivery failures.
10. Test the full notification journey, timing, permissions and both languages.
