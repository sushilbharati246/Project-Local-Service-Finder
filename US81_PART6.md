# Week 4 · US 8.1 · Part 6 of 10

## Notification category settings

Customers and providers can choose which kinds of booking alerts they receive. Open **Settings → Notification settings** and tick or untick:

- **Booking requests and decisions**: new requests sent to you, and accepted or declined replies to your requests.
- **Booking rescheduling**: when an appointment time is moved.
- **Booking cancellations**: when a booking is cancelled.

Every category is on until you turn it off. Turning one off stops new alerts of that kind from being added. Alerts you already have stay in your list. Account and verification notices (profile approved or rejected, account suspended or reactivated) are always on. Administrators receive no booking alerts, so they do not see this page.

### Install over Parts 4 and 5

Install the combined Parts 4 + 5 package first if you have not already.

1. Stop Flask with Ctrl+C. Check `git status` and save local edits. Compare any teammate changes to the same files before replacing them.
2. **Run the SQL first.** Open `us81_part6_update.sql` in MySQL Workbench and run it. It adds one table, `notification_preferences`, and changes no existing data. It is safe to rerun. The final SELECT should show `columns_found` 4 and `primary_key_columns` 2. For a brand new database, `setup.sql` already includes the table.
3. Extract the contents into your existing FlaskApp-OOP folder beside run.py. Merge the app folders. New: `app/models/notification_preferences.py`, `app/templates/settings/_tabs.html`, `app/templates/settings/notifications.html`, `test_notification_settings.py`. Replaced: `app/models/provider.py`, `app/models/language.py`, `app/controllers/settings_controller.py`, `app/routes/settings_routes.py`, `app/templates/settings/language.html`, `app/static/language.css`, `setup.sql`.
4. With your existing virtual environment active, run the tests in VS Code.

```powershell
python -m unittest test_notification_settings test_language test_booking_decline test_booking_acceptance test_booking_rescheduled test_booking_cancellation_notice test_booking_inbox -v
```

If the tests pass, run `python run.py`.

If the SQL has not been run yet, the app keeps sending every alert as before, so bookings never stop working. The Notification settings page will show an error until the table exists.

### Check with two test accounts

1. Log in as a customer. Open Settings. You should see **Language** and **Notification settings** tabs. Open Notification settings. All three boxes are ticked.
2. Untick **Booking cancellations** and click Save. You should see "Notification settings saved." and the box stays unticked after a refresh.
3. As the customer, book a service. As the provider, accept it, then reschedule it as the customer. Both alerts should arrive as before.
4. As the customer, cancel the booking. As the provider, open Notifications: the cancellation notice is there (the provider's settings are separate). As the customer, open Notifications: there should be **no** new cancellation receipt.
5. Log in as the provider, open Notification settings and untick **Booking requests and decisions**. As another customer, send a new request to this provider. The provider should get no New service request alert, but the request still appears in Incoming Requests.
6. Tick the boxes again and repeat a booking. The alerts should return. Alerts that were skipped while a box was off are not created later.
7. Switch to Nepali in Settings and check the tabs, labels and the saved message.
8. Log in as an administrator. Settings shows only Language and there is no Notification settings tab.

Optional read-only SQL check in Workbench:

```sql
SELECT user_id, category, enabled, updated_at FROM notification_preferences ORDER BY updated_at DESC;
```

### Notes

- The setting is applied inside the same SQL statement that saves the alert. A skipped alert does not break the booking, decision, reschedule or cancellation that caused it, and the transaction behaviour from Parts 2 to 5 is unchanged.
- Only the three known category names are saved. Anything else in the form is ignored, and the account id always comes from the signed-in session.
- Reminders (Parts 7 and 8) and delivery outside the app (Part 9) will use these same categories. Part 7 adds a Reminders category.

Suggested commit: `US 8.1 Part 6 - Add notification category settings`
