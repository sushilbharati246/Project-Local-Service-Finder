# Week 4 · User Story 5.3 · Part 8 of 8

## Install on top of Part 7

This ZIP contains only the final updates for Cancel or Reschedule Booking. Use your existing FlaskApp-OOP folder with Parts 1–7 installed and the database updated through Part 4. No new dependency, database migration or MySQL Workbench script is needed.

1. Stop Flask with Ctrl+C. Run `git status` and save local work. If teammates have since edited the same files, compare their changes in VS Code before replacing files.
2. Extract the ZIP contents beside run.py and merge the app folders. You should see check_us53_mysql.py and test_us53_integration.py beside run.py.
3. In your existing activated virtual environment, run the tests below. They mock database operations.

```powershell
python -m unittest test_us53_integration test_booking_management test_cancellation_policy test_booking_cancellation test_reschedule_availability test_slot_validation test_reschedule_preview test_rescheduling -v
```

4. With MySQL running, check the database used by the app.

```powershell
python check_us53_mysql.py
```

The checker runs SELECT queries. It checks the required columns, status choices and storage engines. It also tries the booking and availability queries for one future pending or confirmed booking without displaying personal details. SKIP means there is no suitable booking to read. A zero count means there are no alternative starts for that appointment. Publish a free time as its provider. A CHECK message means you should verify the selected database and earlier migrations before testing changes.

5. Start the app with `python run.py`. Refresh old browser tabs. Use test accounts and sample bookings because confirming a change updates MySQL and sends an in-app notification.

## What to verify

| Scenario | Expected result |
| --- | --- |
| Customer opens My Bookings | Future pending and confirmed bookings show Manage booking, Reschedule booking and Cancel booking. Past, cancelled and declined bookings retain access to details. |
| Customer selects Cancel booking | The page opens at the cancellation policy. An empty reason is rejected. Check cancellation displays a preview. Nothing changes until confirmation. |
| Provider publishes a future start | Only eligible times for this provider appear. The current time and occupied starts are excluded. |
| Customer confirms a new time | The reference and status stay the same. The chosen offer disappears. Incoming Requests shows the new time and Notifications shows the old and new times. |
| Provider removes a time after preview | Confirmation does not move the booking. The customer is asked to choose again. |
| Customer confirms cancellation | The booking shows Cancelled and the supplied reason. The provider receives one cancellation notice. Trying the same confirmation again does not create a second notice. |
| Customer changes language or narrows the browser | Check the action labels, validation messages and provider notifications in English and Nepali. |

## Two-tab check

1. In tab A, open a future booking, enter a reason and click **Check cancellation**. Leave the confirmation open.
2. In tab B, reschedule that same booking to another published time and confirm it.
3. Back in tab A, click **Confirm cancellation**. The app should ask you to review the changed appointment. Check that the new time is intact and the provider has only the reschedule notification.
4. If you intend to cancel the test booking, review it again, enter a reason and confirm. The provider should now see a separate cancellation notice.

Only the latest successful cancellation preview in a browser session can be used. The app rechecks the appointment and reason on confirmation. The time conflict rule uses matching start times because the existing database has no service duration field.
