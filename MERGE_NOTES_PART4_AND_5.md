# US 8.1 Parts 4 + 5 combined

Part 4 (rescheduling alerts) and Part 5 (cancellation receipt) both change `booking_inbox.py`, `language.py` and `test_us53_integration.py`, so installing one zip over the other would remove the first one's changes. This package has both, merged.

Install it over Part 3 (or over Part 4 if you already installed that). Extract beside run.py and merge the app folders, then run:

```powershell
python -m unittest test_booking_cancellation_notice test_booking_rescheduled test_booking_cancellation test_rescheduling test_us53_integration test_booking_inbox test_booking_decline test_booking_acceptance -v
```

Combined write counts: rescheduling saves 4 rows (update, slot removal, provider alert, customer alert). Cancelling saves 3 rows (update, provider notice, customer receipt). Both are reflected in `test_rescheduling.py`, `test_booking_cancellation.py` and `test_us53_integration.py`.

`test_booking_inbox.py` and `test_us53_integration.py` also have a one-line test fix: `self.db = db.start()` became `self.db = db.start().return_value`. Without it, 5 route tests ran against an empty mock and failed, even though the app code was fine.

Suggested commit: `US 8.1 Parts 4-5 - Add customer rescheduling confirmation and cancellation receipt`
