# Week 4 — US 5.3 Part 1: booking management

This incremental update is based on the supplied Week 1–3 persistent-login
project with all three US 10.2 updates applied. Extract the contents into
the existing FlaskApp-OOP directory, with `app/` alongside the existing
`run.py`. Review overlaps with your team's current code before replacement.
Keep your existing .git, venv, configuration and instance directory.

## Working behavior

- In My Bookings, each existing booking has a Manage booking link.
- The GET-only details page shows the customer's own booking reference,
  provider, service, price, date, time, address, notes and status.
- Pending and confirmed show status eligibility; all other statuses are
  read-only and ineligible. Status eligibility alone does not establish
  permission to cancel or reschedule under the eventual policy.
- Requests for someone else's booking or unknown IDs return 404. Login and
  customer role checks are enforced. No status changes, cancellation actions,
  or rescheduling controls are exposed in this increment.
- English/Nepali translations and existing responsive CSS are reused.

No migration, new environment, or dependency is required.

## Eight-part roadmap

1. Booking management (this update): owned details and status eligibility.
2. Cancellation policy: show and evaluate the team-approved cancellation rules.
3. Cancellation: required reason, transactional status update and notification.
4. Provider availability: use the actual availability source and display slots.
5. Slot validation: exclude occupied times and handle invalid/date boundaries.
6. Rescheduling interface: select/preview available replacement slots.
7. Reschedule: transaction, ownership and concurrency checks, notification.
8. Integration and regression tests; fix verified defects.

Each milestone is cumulative and independently runnable. The exact
cancellation rules and availability schema must be confirmed before those
increments; this part intentionally makes no assumptions about fees, refunds
or business hours.

## Local verification

Run in the existing activated venv once the ZIP is extracted:
```powershell
python -m unittest test_booking_management test_week3 test_language test_performance test_auth_session -v
python run.py
```

Sign in with a customer account that owns pending, confirmed and declined
bookings. Open My Bookings and use Manage booking on each. Verify the correct
reference and eligibility. Check another customer's booking URL is rejected,
switch to Nepali, test a small screen, and verify that provider accept/decline
and persistent login still work.

Review changes with git status and git diff before committing. Use a commit
message such as "US 5.3 Part 1 - Add customer booking management and eligibility".
Push to suprimrawat2 and merge after team review. Do not force push.
