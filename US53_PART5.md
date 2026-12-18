# Week 4 — User Story 5.3 Part 5: Available slot validation

This incremental update builds on Parts 1–4 in the same FlaskApp-OOP folder.
It uses your existing bookings and provider_reschedule_slots tables.

## Install

1. Stop Flask with Ctrl+C.
2. Extract this ZIP directly into the existing project directory containing
   run.py and app/. Replace only the included files. Compare any overlapping
   teammate edits before replacing them. Keep .git, venv, instance/, config.py
   and your existing database.
3. **No new MySQL migration or packages are required.** Part 4 must already
   have been installed successfully. Do not run setup.sql or recreate the
   database just for Part 5.
4. With the existing venv activated, run:

   ```powershell
   python -m unittest test_slot_validation test_reschedule_availability test_booking_cancellation test_cancellation_policy test_booking_management test_week3 test_language test_performance test_auth_session -v
   python run.py
   ```

## What changed

- My Bookings → Manage booking → Review rescheduling times now shows
  **Available rescheduling times** rather than all provider-published times.
- The server queries the actual booking and slot tables with bound PyMySQL
  parameters and a NOT EXISTS condition. It only returns future,
  minute-precision starts published by the authenticated customer's booking
  provider (active and approved). It excludes the current booked start and
  any start occupied by another pending or confirmed booking with that
  provider.
- A declined or cancelled booking is not an occupancy conflict. A matching
  time can appear again if it is still future, published, and not occupied by
  any other pending or confirmed booking.
- Past times, removed/unpublished times, and other providers' times cannot
  appear. Cancelled/declined/past bookings and other customers' bookings
  cannot access the rescheduling page.
- The availability model also contains validate_slot, which applies the
  exact same conditions to a specific slot ID for the next milestone.
  It rejects invalid IDs and never changes any data.
- No change to the provider's publishing/removal page, original service
  booking flow, or Part 3 cancellation functionality. English/Nepali and
  responsive layout are preserved.
- Still read-only: the customer cannot select or apply a new time until
  Parts 6 and 7. Availability is evaluated at the instant of the query, not
  reserved. Part 7 must recheck under a transaction/lock before saving.
- Since the current schema has no service duration, the conflict rule is
  exact provider appointment start, not duration-based overlap. The broad
  weekly availability feature (US 1.4) is still the teammate's responsibility.

## Test with MySQL and the website before pushing

Use test bookings and future times, not real appointments.

1. Create a future pending/confirmed booking for a test provider (call it A).
2. Sign in as that provider, open Rescheduling times, and publish three
   exact starts:
   - A's current date/time (must be hidden in A's customer preview);
   - a different future time B;
   - another future time C.
3. Using a test customer, create a new ordinary booking with the same
   provider at the exact date/time B. Leave it pending.
4. Sign in as A's customer and navigate to My Bookings → Manage booking →
   Review rescheduling times. A and B should be absent, C should appear.
   The old booking's date/time and status remain unchanged.
5. Confirm B as the provider; B stays hidden. Cancel B from its owner's
   account or decline a fresh pending test booking at B. Refresh A's
   preview: B can reappear if no other active booking occupies B.
6. Remove C using the provider's rescheduling-times page; refreshing the
   customer's availability page should remove C.
7. Publish a time as a different provider; it must not appear for A.
8. When no available times remain, the page should say "No available
   rescheduling times. Please check again later."
9. Verify cancellation still works, and change language to Nepali.

Optional Workbench read-only query: this shows the provider-published
future times and whether an active booking occupies each. It does not
modify the database or replace the ownership check in the app.

```sql
USE local_service_finder_merged;

SELECT s.provider_id, s.starts_at,
       CASE WHEN EXISTS (
           SELECT 1 FROM bookings b
           WHERE b.provider_id = s.provider_id
             AND b.status IN ('pending','confirmed')
             AND b.service_date = DATE(s.starts_at)
             AND b.service_time = TIME(s.starts_at)
       ) THEN 'occupied' ELSE 'no active booking' END AS slot_status
FROM provider_reschedule_slots s
WHERE s.starts_at > NOW()
ORDER BY s.provider_id, s.starts_at;
```

The application uses its existing local server clock. Use a matching
local timezone for the optional Workbench query.

## Verification and next increment

Offline verification: 7 new model tests and 27 previous model/policy tests
passed using mocked DB connections. 70 prior/revised template and route
checks passed with framework stubs, including both languages and the
filtered empty state. Syntax compilation also passed. The environment does
not have Flask/PyMySQL/MySQL installed, so the actual SQL execution and
full Flask test-client suite still need local verification.

Suggested commit:
US 5.3 Part 5 - Validate available rescheduling slots and exclude conflicts

Next: Part 6 — let the customer choose an available slot and preview it,
without updating the booking. Part 7 will make a transactional update and
notify the provider.
