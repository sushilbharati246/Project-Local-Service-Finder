# Week 4 · US 5.3 · Part 7 of 8

Customers can now confirm a new appointment time. The app keeps the booking reference, service, price, address and current pending or confirmed status. The provider receives one in-app notification with the reference and both times.

## Install over Part 6

1. Stop the Flask server with Ctrl+C. In the existing FlaskApp-OOP folder, run `git status` and save any work in progress. If teammates have edited these files since Part 6, compare their versions in VS Code before replacing them.
2. Extract this ZIP into that same folder. Merge the app directories. The new test_rescheduling.py file should sit beside run.py.
3. Keep your current configuration, MySQL database and virtual environment. This update uses the tables through Part 4 and the code through Part 6. No new packages or MySQL scripts are required.

Run the focused tests from the activated virtual environment in VS Code.

```powershell
python -m unittest test_rescheduling test_reschedule_preview test_slot_validation test_reschedule_availability test_booking_cancellation -v
```

If the tests pass, start the app with `python run.py`.

## Check with test accounts

Use a test booking because confirming saves a real schedule change in your configured database.

1. Sign in as an approved provider. Open **Rescheduling times** and publish a free future time different from the existing booking.
2. In another browser profile, sign in as the customer who owns a future pending or confirmed booking with that provider. Record its reference, time and status.
3. Open **My Bookings → Manage booking → Review rescheduling times**. Select the published time and choose **Preview new time**. The original time remains in effect at this point.
4. Click **Confirm reschedule**. Check that the booking details show the new date and time with the same reference and status. Refresh to verify that the change persists.
5. As the provider, check **Incoming Requests** and **Notifications**. The notification should show the reference and both times. Check that the chosen time has left the published list.
6. Try another booking. Remove the proposed slot as the provider after preview and before confirmation. The customer should see a new choice list, the booking should remain unchanged and no successful change notification should be added.
7. Test English and Nepali. Try going back and submitting a previously confirmed form again. It should not generate a duplicate notification.

## Booking rules

- Only the latest preview in the signed-in browser session can be confirmed. If you preview a different choice in another tab, preview the one you want again.
- MySQL locks the provider and rechecks ownership, status, original appointment, proposed time and availability at confirmation. The update, removal of the used offer and provider notification share a transaction.
- An old time is never automatically published. Providers can offer a time again from Rescheduling times.
- Both new requests and reschedules check for another pending or confirmed booking for the same provider at the exact start time. The project has no service duration field, so different starts are not checked for duration overlap.
- My Bookings and Incoming Requests refresh their date and time fields through the existing update feed. The notification is visible inside the app. No email or SMS is sent.

## Optional MySQL Workbench check

Replace the sample reference with the reference of the test booking. These queries only read data.

```sql
USE local_service_finder_merged;
SET @booking_ref = 'LSF-REPLACE-ME';

SELECT reference, status, service_date, service_time
FROM bookings WHERE reference = @booking_ref;

SELECT n.title, n.message, n.created_at
FROM notifications n
JOIN providers p ON p.user_id = n.user_id
JOIN bookings b ON b.provider_id = p.id
WHERE b.reference = @booking_ref
  AND n.title = 'Booking rescheduled'
  AND n.message LIKE CONCAT(@booking_ref, ':%')
ORDER BY n.id DESC;
```
