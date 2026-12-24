# Tests: sqlite3 removed

Before, three test files used Python's built-in `sqlite3` as an in-memory stand-in for MySQL (`test_tracking.py`, `test_tracking_start.py`, `test_booking_reminders.py`) and a fourth used it for one test class (`test_notification_settings.py`). No test or app file imports or mentions SQLite any more.

## What replaced it

`testing/fake_mysql.py` holds `FakeDb`, a small in-memory database written in plain Python (lists of dictionaries). The tests give it to the models instead of the real MySQL connection.

- It understands exactly the SQL statements the models send. A statement it does not know raises an error, so a new or changed SQL statement cannot slip through unnoticed.
- It supports the same things the models rely on: transactions with rollback, duplicate-key errors, `INSERT IGNORE`, `REPLACE`, row locks (ignored), joins and the "skip when the category is off" insert.
- It checks the models' logic (which rows are read, written, locked, rolled back). It does **not** check MySQL syntax. The SQL scripts are checked by running them in MySQL Workbench.

All 394 tests pass.

## Install

1. Extract into your FlaskApp-OOP folder beside `run.py` and merge folders. All files are inside `testing/`:
   - **New:** `fake_mysql.py`
   - **Replaced:** `test_tracking.py`, `test_tracking_start.py`, `test_tracking_location.py`, `test_tracking_map.py`, `test_tracking_eta.py`, `test_tracking_arrival.py`, `test_tracking_access.py`, `test_tracking_notifications.py`, `test_booking_reminders.py`, `test_notification_settings.py`
2. **Finish or abort the git merge first** (your last zip had conflict markers in `test_notification_settings.py`). This zip's `test_notification_settings.py` is the version without conflict markers. If your merge changed that file on purpose, tell me before overwriting it.
3. From the folder that contains `run.py`:

```powershell
python -m unittest testing.test_tracking testing.test_tracking_start testing.test_tracking_location testing.test_tracking_map testing.test_tracking_eta testing.test_tracking_arrival testing.test_tracking_access testing.test_tracking_notifications testing.test_booking_reminders testing.test_notification_settings -v
```

4. To confirm nothing mentions SQLite in code: `Select-String -Path app\*.py,testing\*.py -Pattern sqlite -Recurse` should print nothing. (The README sentence "No ORM, SQLite, ..." is allowed; it says it is not used.)
