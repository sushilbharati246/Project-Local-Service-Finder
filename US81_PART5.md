# Week 4 · US 8.1 · Part 5 of 10

## Booking cancellation notifications

When a customer confirms a cancellation, two alerts are now saved with the cancellation:

- **Customer receipt (new).** The customer gets one **Booking cancelled** alert in Notifications. It shows the booking reference, the appointment that was cancelled (date and time), the service name and the reason the customer entered. Open the alert to view the booking, which now shows Cancelled.
- **Provider notice (unchanged).** The provider still gets the same **Booking cancelled** alert from US 5.3 Part 3. Its text, recipient and link are untouched.

Existing cancellation alerts keep their original text and links.

### Install over Part 3

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. These files are replaced: `app/models/booking.py`, `app/models/booking_inbox.py`, `app/models/language.py`, `test_booking_cancellation.py` and `test_us53_integration.py`. `test_booking_cancellation_notice.py` is new.
3. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_booking_cancellation_notice test_booking_cancellation test_booking_decline test_booking_acceptance test_cancellation_policy test_rescheduling -v
```

If the tests pass, run `python run.py`. The update uses the existing MySQL tables and packages. No SQL setup is needed.

Part 5 does not depend on Part 4 (rescheduling alerts for the customer). It can be installed before or after it.

### Check with two test accounts

1. As a customer, book a future service with an approved provider. As the provider, accept it. Note the reference, date, time and service.
2. As the customer, open My Bookings → Cancel booking, enter a reason such as "Change of plans", check the cancellation and confirm.
3. As the customer, open Notifications. Check for one **Booking cancelled** alert with the same reference, the original date and time, the service and your reason. Tap Open booking details and verify the status is Cancelled with the same reason.
4. As the provider, open Notifications. Check for one **Booking cancelled** alert with the original wording, and that it opens the booking in Incoming Requests.
5. Refresh both Notifications pages. Each alert appears once. Go back to the old confirmation page and submit again. It is rejected and no second alert appears for either account.
6. Switch to Nepali in Settings and check the translated title and message on both accounts. The service name and reason stay as entered.
7. Cancel a **pending** (not yet accepted) booking too. It should produce the same two alerts.

Optional read-only SQL check in Workbench:

```sql
SELECT user_id, title, message, created_at
FROM notifications
WHERE title = 'Booking cancelled'
ORDER BY id DESC
LIMIT 4;
```

### Notes

- The status change, the provider notice and the customer receipt share one MySQL transaction. If either alert cannot be saved, the cancellation is rolled back.
- The receipt goes only to the customer taken from the locked booking record, never from the form or the preview. The reason is the one the server validated (1–500 characters).
- In the alert, line breaks in the reason become spaces. If service name plus reason would not fit the 500-character message column, the reason is cut with "…". My Bookings always shows the full reason.
- Appointments that are already cancelled, declined, started or changed in another tab are rejected before anything is written, so no receipt is created for them.

### Tests changed

Cancelling now writes three rows (status update, provider notice, customer receipt) instead of two. The expected counts were updated in `test_booking_cancellation.py` and `test_us53_integration.py`. Nothing else in those files changed.

### Known issue found while testing (not caused by Part 5)

In `test_booking_inbox.py` (3 route tests) and `test_us53_integration.py` (2 route tests), the setup stores `patch(...).start()` as `self.db` and then sets query results on it. The app calls `get_db()`, so the results should be set on `self.db.return_value`. These five tests fail the same way on the code as committed before Part 5. `test_booking_decline.py` and the new Part 5 page tests use the working pattern. Worth fixing in a separate commit.

Suggested commit: `US 8.1 Part 5 - Add customer cancellation receipt and keep provider notice`

Next: Part 6 — notification category settings. Part 4 (customer alert for rescheduling) is still to do.
