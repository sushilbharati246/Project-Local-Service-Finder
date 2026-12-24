# Sprint 5 · US 8.2 Track Provider & ETA · Part 8 of 8 (final)

## Tracking notifications and final integration test

### Notifications for the customer (through the US 8.1 system)

- **Provider on the way:** created when the provider presses **Start travelling**. Opening it takes the customer to the tracking map.
- **Provider arrived:** created when tracking ends because the provider pressed **I've arrived** or reached the destination. Opening it takes the customer to the booking page.

Both appear on the **Notifications** page and in the unread count, with the booking reference, in English and Nepali. Each alert is written in the same database transaction as the change itself, so there is never a trip without its alert, or an alert without its trip, and a repeated press or a parallel request creates no second alert. Cancelling a trip sends no "arrived" alert. Providers get no tracking alerts.

**Settings:** a new category, **Provider tracking**, appears under Settings → Notification settings (on by default). If a customer turns it off, the alerts are skipped but tracking itself keeps working. No SQL is needed: the existing `notification_preferences` table stores it. (Providers also see the checkbox because the page is shared, but it only affects customers.)

### Install over Part 7

No SQL changes.

1. Stop Flask with Ctrl+C. Be on `suprimrawat2`.
2. Extract into your FlaskApp-OOP folder beside `run.py` and merge folders.
   - **New:** `testing/test_tracking_notifications.py`
   - **Replaced:** `app/models/tracking.py`, `app/models/booking_inbox.py`, `app/models/notification_preferences.py`, `app/models/language.py`, `app/templates/notifications.html`, `testing/test_tracking_start.py` (the test database gets a notifications table), `testing/test_notification_settings.py` (now five categories)
   - `config.py` is not touched. Compare first if a teammate changed `booking_inbox.py` or `notification_preferences.py`.
3. Run from the folder that contains `run.py`:

```powershell
python -m unittest testing.test_tracking testing.test_tracking_start testing.test_tracking_location testing.test_tracking_map testing.test_tracking_eta testing.test_tracking_arrival testing.test_tracking_access testing.test_tracking_notifications -v
python -m unittest testing.test_notification_settings testing.test_booking_inbox testing.test_booking_reminders -v
```

   `test_tracking_notifications.py` includes the **whole journey** through the real routes: pin, start, positions with a shrinking ETA, automatic arrival, rejected late positions, both alerts, and privacy checks for other customers and providers.
4. `python run.py`.

### Final check of all four acceptance criteria

Use a booking that is **confirmed and dated today**. A booking for another day correctly shows no tracking (Part 7). To move a test booking to today in Workbench: `UPDATE bookings SET service_date = CURDATE() WHERE reference = '<your reference>';`. To reuse a booking, clear its trip: `DELETE FROM booking_tracking WHERE booking_id = <id>;`

1. **Live location on a map after the provider starts:** provider presses Start travelling and allows location. The customer opens **Track provider** (or the "Provider on the way" notification) and sees the blue circle move.
2. **ETA displayed and updated:** the customer sets a destination pin. The "Estimated arrival" line shows minutes, km and a clock time and shrinks as the provider gets closer (use DevTools → Sensors to move).
3. **Stops on arrival:** the provider presses **I've arrived**, or comes within 30 m of the pin. The map clears, the page says tracking has stopped, and the customer's Notifications page has the "Provider arrived" alert.
4. **Only confirmed bookings on the day:** a pending booking or one for another day shows no Track provider or Start travelling button, and opening the address directly shows the "only available on the day of the service" message. Cancelling during a trip stops it.

Also check **Settings → Notification settings → Provider tracking** off, then start a new trip: no alerts appear, tracking still works. Switch to Nepali and check the alerts.

### Before you merge to `main`

- Your branch has no Content-Security-Policy. `main`'s `app/__init__.py` has one that would block the OpenStreetMap map tiles; `https://tile.openstreetmap.org` must be added to `img-src` (see Part 4).
- Browser location needs `localhost` or HTTPS.
- All US 8.2 SQL is in `lsf_full_schema_through_US82_Part1.sql` (Part 1). Parts 2–8 need no SQL.

Suggested commit: `US 8.2 Part 8 - Tracking notifications and final integration tests`
