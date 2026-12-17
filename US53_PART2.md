# Week 4 — US 5.3 Part 2: cancellation policy and validation

## Install into the same VS Code project

This is an incremental update to the Part 1 booking management code.
Extract the ZIP contents into the existing FlaskApp-OOP folder (the one
containing run.py and app/), allowing the included files to replace their
previous versions. If a teammate modified one of those files, compare and
merge the changes instead of overwriting their work. Keep the existing
.git, venv, config.py, instance directory, MySQL tables and data.

No SQL migration, ORM, new framework or package installation is needed.

## What changed

- My Bookings → Manage booking displays cancellation policy and eligibility.
- A signed-in customer with an owned, eligible booking can enter a reason
  and use Check cancellation. This performs server-side validation only.
- The provisional rule is that only pending or confirmed bookings can be
  cancelled before the appointment starts. The project already uses the
  server-local clock for booking date/time checks, and this rule follows it.
  The supplied user story does not specify a cancellation deadline, fee or
  refund policy. Confirm the proposed rule with the team before implementing
  the permanent cancellation in Part 3. There is no payment handling here.
- A nonblank reason of up to 500 characters is required after trimming.
  Past appointments and invalid stored times are rejected.
- Ownership, customer-role authentication and CSRF validation are checked.
- English and Nepali labels use the existing language catalog.
- No booking, notification, payment or database schema is changed by the preview.
  Actual cancellation and the provider notification will come in Part 3.

## Test before committing

Activate your existing virtual environment and run these from the project root:

```powershell
python -m unittest test_cancellation_policy test_booking_management test_week3 test_language test_performance test_auth_session -v
python run.py
```

1. Sign in as a customer. Open My Bookings → Manage booking for a future
   pending or confirmed booking.
2. Check the cancellation policy, type a reason and click Check cancellation.
3. Confirm the preview success message and the unchanged booking status.
4. Try an empty or whitespace-only reason. It must be rejected.
5. Open a declined or past booking. The cancellation form must be unavailable.
6. Switch to Nepali and check the policy and preview again.
7. Check the existing provider accept/decline and login features still work.

Offline verification covered policy unit tests and Jinja rendering with
framework/database stubs. The live Flask/MySQL integration tests require
your local installed dependencies and, for manual testing, MySQL.

Suggested commit: US 5.3 Part 2 - Add cancellation policy and reason validation

Continue with Part 3 only after testing, committing, and confirming the
final cancellation policy.
