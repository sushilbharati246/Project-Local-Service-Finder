# Week 4 — User Story 5.3 Part 3: Cancel Booking and Notify Provider

Builds on Part 1 (booking management) and Part 2 (cancellation policy/preview).
Keep using the existing FlaskApp-OOP project and its existing Git repository.

## 1. Installation (existing project)

1. Stop Flask with Ctrl+C. Back up your MySQL database.
2. Extract this ZIP directly into the existing FlaskApp-OOP folder containing
   run.py and app/. Replace included files, but compare any overlaps with
   teammates' changes first. Do not replace config.py, .git, venv or instance/.
3. In MySQL Workbench, connect to the database used in config.py. Open
   us53_part3_update.sql and run the whole script. Default schema is
   local_service_finder_merged; edit the USE line only if you use another name.
   The script preserves existing booking rows; it appends the cancelled status,
   adds nullable cancellation_reason and cancelled_at, preserves the previous
   decline check and adds a cancellation check. It ensures the notifications
   table uses InnoDB if needed for atomic writes. It recognizes the exact
   supplied Week 3 baseline or the already-updated schema (safe to rerun).
   Check the final part3_status: READY means the expected schema is installed.
   If it reports STOP or any MySQL error, stop and share the error before
   starting Flask. Do not delete/recreate the database.
4. The included setup.sql is updated for a fresh installation only. Existing
   projects must use the migration above instead of reinstalling the schema.
5. Start in the existing activated virtual environment:
   ```powershell
   python -m unittest test_booking_cancellation test_cancellation_policy test_booking_management test_week3 test_language test_performance test_auth_session -v
   python run.py
   ```

No new packages, ORM, SQLite, or additional frameworks.

## 2. Working cancellation

- A customer opens My Bookings → Manage booking, enters a reason, checks it,
  then clicks Confirm cancellation. The preview is still read-only.
- The actual POST checks the authenticated customer's ownership and CSRF
  token, locks the booking row, then revalidates its current status,
  scheduled time and reason. Direct or stale submissions cannot bypass
  the policy. Only future pending/confirmed bookings can be cancelled.
- The cancellation sets status to cancelled, saves the normalized reason
  (1–500 characters after trimming) and cancellation time. Existing booking
  reference, date, time, price and provider decision history are retained.
- The provider receives one in-app notification containing the booking
  reference. The full reason is visible on their Incoming Requests page.
  Both writes use the same InnoDB transaction; failure rolls back both.
- Repeated confirmation and attempts to accept or decline a cancelled
  request cannot change that booking or send duplicate cancellation notices.
- Status, reason and time are available in customer and provider views,
  with English/Nepali support. Customer live polling updates those values.
  The provider's existing change banner indicates when to refresh.
- No payment, penalty, refund or email notification is invented. The
  provisional policy from Part 2 is retained: cancel before appointment
  start, with no additional deadline or fee. Confirm the policy with your
  team before deploying. The app uses its existing local server clock.
- Rescheduling will be added in the later increments; Part 3 cancels only.

## 3. Manual test with local MySQL

Use test bookings, not real appointments.

1. Sign in as a customer. Create a future booking. Open Manage booking,
   fill a reason, select Check cancellation, then check its status is
   still pending. Click Confirm cancellation. Status becomes Cancelled,
   and the reason and cancellation time appear.
2. Sign in as its service provider. Check Notifications and Incoming
   Requests. The provider sees the matching reference, cancelled status,
   reason, and no Accept or Decline buttons.
3. Repeat with a future booking the provider has already confirmed.
4. Try a past booking or declined booking; the form is unavailable.
   Verify blank reasons fail before confirmation. Reload a cancelled
   booking: it cannot be cancelled again.
5. Switch to Nepali; verify the status, cancellation text and notification.
   Confirm that persistent login and previous user stories still work.

To inspect the committed result in the Workbench, use:
```sql
SELECT reference, status, cancellation_reason, cancelled_at
FROM bookings
WHERE status = 'cancelled'
ORDER BY cancelled_at DESC;

SELECT user_id, title, message, created_at
FROM notifications
WHERE title = 'Booking cancelled'
ORDER BY id DESC;
```

Offline verification: 15 policy/model tests passed with mocked database
connection, and 40 rendered GET/preview checks plus controller/route,
ownership, CSRF, provider/customer view and polling checks passed using
framework stubs. Python and JS syntax checks passed. Live MySQL and full
Flask test-client checks require your local dependencies/server. Run the
above tests and actual MySQL walkthrough before Git commit or merge.

Suggested commit: US 5.3 Part 3 - Cancel bookings and notify providers
