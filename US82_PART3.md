# Sprint 5 · US 8.2 Track Provider & ETA · Part 3 of 8

## Provider's browser sends its live location

After the provider presses **Start travelling**, the booking card shows **On the way** and the browser asks for permission to use the location. While the page is open, the browser sends the provider's position to the server every 5 seconds. The status line under the badge shows "Sharing your location with the customer." The customer cannot see it yet (that is Part 4).

How it works:

- `app/static/tracking.js` (plain JavaScript, no libraries) uses the browser's built-in `navigator.geolocation`. One watcher serves every travelling booking on the page.
- It posts to `POST /provider/requests/<id>/location` with the CSRF token. The server saves the position in `booking_tracking` (Part 1).
- Server rules: only the booking's own provider; only while the session is `travelling` and the booking is `confirmed`; latitude and longitude must be real numbers in range; at most one saved position per 2 seconds (otherwise HTTP 429). Answers are JSON with `no-store`.
- If tracking has ended or never started the server answers 404/409 and the browser stops sending and shows "Location sharing has ended for this booking."
- If the provider denies permission, or the browser has no location support, the page says so and stops. Messages are in English and Nepali.

Browsers only allow location on **HTTPS or `localhost`**. Open the app as `http://127.0.0.1:5000` or `http://localhost:5000` on the same computer. Opening it by a LAN address such as `http://192.168.x.x:5000` on a phone will be blocked by the browser until the site uses HTTPS.

The page must stay open and visible. Browsers slow down or pause background tabs, so sending can pause until the provider comes back to the tab.

### Install over Part 2

No SQL changes.

1. Stop Flask with Ctrl+C. Be on `suprimrawat2`.
2. Extract into your FlaskApp-OOP folder beside `run.py` and merge folders.
   - **New:** `app/static/tracking.js`, `testing/test_tracking_location.py`
   - **Replaced:** `app/models/tracking.py`, `app/controllers/tracking_controller.py`, `app/routes/booking_routes.py`, `app/templates/booking/incoming.html`, `app/models/static_assets.py` (adds `tracking.js` to the versioned files), `app/models/language.py`, `app/static/style.css`, `testing/test_tracking.py` (the SQLite helper now accepts `FOR UPDATE OF`)
   - `config.py` is not touched. If a teammate changed a replaced file, compare first.
3. Run from the folder that contains `run.py`:

```powershell
python -m unittest testing.test_tracking testing.test_tracking_start testing.test_tracking_location -v
```

   Then your older suites, for example `python -m unittest testing.test_booking_decline testing.test_booking_inbox testing.test_booking_reminders testing.test_notification_settings`.
4. `python run.py`, open `http://127.0.0.1:5000`.

### Check

1. Use a confirmed booking for today and press **Start travelling** as the provider.
2. Allow location in the browser prompt. Within a few seconds the text changes to "Sharing your location with the customer."
3. In Workbench, run `SELECT booking_id, status, provider_lat, provider_lng, location_updated_at FROM booking_tracking;` several times. `location_updated_at` moves forward about every 5 seconds.
4. Click **Block** for location in the browser (padlock icon) and reload. The page shows the "Location access was denied" message and nothing new is saved.
5. Mark the session ended in Workbench with `UPDATE booking_tracking SET status='stopped' WHERE booking_id=<id>;` Within about 5 seconds the page shows "Location sharing has ended for this booking."
6. Switch to Nepali and check the status texts.

Suggested commit: `US 8.2 Part 3 - Provider browser sends live location`
