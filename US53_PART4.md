# Week 4 — User Story 5.3 Part 4: Provider rescheduling times

This incremental update requires Parts 1–3. It adds a small explicit data
source for rescheduling because the team's separate US 1.4 working-hours
feature is not available yet (confirmed by the student). It does not implement
weekly working days, public-profile availability, availability-based searches,
or original-booking restrictions. Those remain separate stories.

## 1. Install in the same project folder

1. Stop Flask (Ctrl+C) and back up MySQL.
2. Extract the ZIP contents directly into the existing FlaskApp-OOP folder
   (run.py and app/ are at that level). Compare overlapping teammate changes.
   Keep .git, venv, instance/, config.py and existing data.
3. Open us53_part4_update.sql in MySQL Workbench and execute the whole script
   using the database configured by config.py. Change the USE line only if
   your database is not local_service_finder_merged. Part 3 migration must
   already be applied. The new table can be created safely again if needed.
   Wait for READY: Part 4 migration complete; start Flask.
   If you get STOP or a SQL error, do not start the updated app yet.
   The included setup.sql is for a fresh install only; existing projects
   should use the incremental migration.
4. From the existing activated venv run:
   ```powershell
   python -m unittest test_reschedule_availability test_booking_cancellation test_cancellation_policy test_booking_management test_week3 test_language test_performance test_auth_session -v
   python run.py
   ```

No new packages, ORM, SQLite, or additional framework.

## 2. What is working

- Provider navigation includes Rescheduling times. The signed-in provider can
  publish future appointment-start dates and times, view their own upcoming
  times and remove their own published times. The current schema expects
  one provider profile per provider account; the existing first owned profile
  is used. Repeated date/time entries are rejected. The unique constraint
  and provider row lock also prevent duplicates in concurrent submissions.
- Exact start times are entered by the provider, not generated from guessed
  business hours. The new provider_reschedule_slots table stores published
  starts in the same local server time convention as existing bookings.
- The customer can open My Bookings → Manage booking → Review rescheduling
  times for a future pending/confirmed booking. Only the owned booking's
  active approved provider is queried, and no past times are returned.
  Without published times, the page displays an empty state.
- This is a **read-only published-time preview**, not a list of verified free
  slots. No reschedule button, slot selection, booking mutation or provider
  notification happens yet. Part 5 removes conflicts, including active
  bookings, before showing selectable availability. Part 6 adds preview and
  Part 7 performs the transaction and provider notification.
- Removing a published time does not alter any existing booking. The source
  stores start times only; the baseline has no service duration or weekly
  working hours. Later conflict checks can compare exact appointment starts.
- Ownership, role authentication, CSRF, bound PyMySQL parameters,
  English/Nepali and existing responsive styling are preserved.

When US 1.4 is completed, coordinate with the teammate and connect the
published-time source to their actual availability rather than maintain
two independent scheduling systems.

## 3. Manual test before Git

1. Sign in as an approved service provider and click Rescheduling times.
2. Add tomorrow at 11:00 and 14:00. Verify both appear sorted.
3. Add the same date/time again, and attempt a past time. Both should fail.
4. Sign in as a customer with a future pending or confirmed booking for
   that provider. Open Manage booking → Review rescheduling times. The
   same published times should appear. No existing booking changes.
5. Verify a different provider's times do not appear. Verify cancelled,
   declined, past and other customers' bookings cannot use the preview.
6. Remove one published time as the provider, and refresh the customer's
   preview to confirm it disappears. Try a provider with no times.
7. Switch to Nepali, repeat and verify Part 3 cancellation still works.

Optional read-only SQL verification in Workbench:
```sql
SELECT provider_id, starts_at, created_at
FROM provider_reschedule_slots
ORDER BY provider_id, starts_at;
```

Offline verification: 12 new policy/model tests passed, along with the
15 prior policy/transaction tests, 30 new template-render checks and 40
prior template-render checks. Controller/role/ownership/CSRF and empty-state
checks passed with framework/database stubs. The full Flask test client
and live MySQL migration must be tested in your local installed environment.

Suggested commit:
US 5.3 Part 4 - Add provider-published rescheduling time source
