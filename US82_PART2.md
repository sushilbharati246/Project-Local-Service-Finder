# Sprint 5 · US 8.2 Track Provider & ETA · Part 2 of 8

## Provider "Start travelling"

On the provider's **Incoming Requests** page, a confirmed booking now has a **Start travelling** button. Pressing it opens the tracking session that Part 1 prepared, and the booking shows an **On the way** badge.

Rules (checked on the server, not only by hiding the button):

- Only the provider who owns the booking can start it. Anyone else gets 404.
- Only `confirmed` bookings. Pending, declined and cancelled bookings are refused.
- Only on the day of the service (the booking's date is today). Earlier or later, the card shows "Travel tracking can be started on the day of the service."
- A booking can be started once. A second press, or two parallel presses, give "Tracking has already started" and create nothing.
- The booking row is locked while the check runs, so a booking cancelled or rescheduled a moment earlier cannot be started.
- The button is a POST form with the same CSRF token as the other provider forms.

This part does not send the provider's location yet (Part 3), show a map to the customer (Part 4) or calculate an ETA (Part 5).

### Install over Part 1

No SQL changes. Part 1's tables are used as they are.

1. Stop Flask with Ctrl+C. Check `git status`. You must be on `suprimrawat2` (see the note in Part 1 about leaving the merge).
2. Extract into your FlaskApp-OOP folder beside `run.py` and merge folders.
   - **New:** `app/controllers/tracking_controller.py`, `testing/test_tracking_start.py`
   - **Replaced:** `app/models/tracking.py` (adds the start logic), `app/controllers/booking_controller.py` (the provider requests page adds the tracking status), `app/routes/booking_routes.py` (one new route), `app/templates/booking/incoming.html`, `app/models/language.py` (Nepali texts), `app/static/style.css` (two badge colours)
   - `config.py` is not touched.
   - If a teammate changed any replaced file, compare before overwriting.
3. Run the tests from the folder that contains `run.py`:

```powershell
python -m unittest testing.test_tracking testing.test_tracking_start -v
```

   Then run the older suites too, for example `python -m unittest testing.test_booking_decline testing.test_booking_inbox testing.test_booking_reminders testing.test_notification_settings`.
4. `python run.py`, then use the check below.

### Check with two accounts

1. As a customer, book a provider's service for **today** (a time later today is fine). As the provider, open **Incoming Requests** and accept it.
2. The accepted card shows **Start travelling**. Press it. The page reloads with "You are now on the way. Tracking started for this booking." and an **On the way** badge, and the button is gone.
3. In Workbench: `SELECT booking_id, status, started_at FROM booking_tracking;` shows one row with `travelling`.
4. Book another service for **tomorrow** and accept it. The card shows the text "Travel tracking can be started on the day of the service." and no button.
5. A pending request shows no travel button at all.
6. Switch to Nepali in Settings and check the button and badge text.

To retry on the same booking, delete the test row in Workbench: `DELETE FROM booking_tracking WHERE booking_id = <id>;`

Suggested commit: `US 8.2 Part 2 - Provider can start travelling on the service day`
