# US 5.3 Part 6 of 8 — Choose and preview an appointment time

## Install over Part 5

Use your existing FlaskApp-OOP folder containing run.py and app. This update requires Parts 1–5 and the existing MySQL setup through Part 4. There are no SQL scripts or new dependencies to install.

1. Stop the Flask server with Ctrl+C. Run `git status` and save a backup of local work. If teammates changed any of the same files after Part 5, compare those files in VS Code and merge the edits before replacing them.
2. Extract the ZIP contents directly into FlaskApp-OOP, merging the app folders. The new test file belongs next to run.py. Keep the existing config.py, uploads and virtual environment.
3. Open that folder in VS Code. With your existing virtual environment active, run the focused tests first.

```powershell
python -m unittest test_reschedule_preview test_slot_validation test_reschedule_availability -v
```

If the tests pass, run `python run.py`.

## Try the customer flow

1. Use a future pending or confirmed booking. Its approved, active provider should publish a different future time under **Rescheduling times**. The time must be free of pending and confirmed bookings for that provider.
2. Sign in as the customer who owns the booking. Open **My Bookings → Manage booking → Review rescheduling times**.
3. Choose one time and click **Preview new time**. Check the service, booking reference, provider and both appointment times.
4. **Choose another time** returns to the list. **Keep current appointment** returns to booking management. Both leave the original booking and provider availability unchanged.
5. Try the same steps in Nepali and in a narrow browser window.

## Check a change in availability

Open the time list as the customer and select a time. In a separate browser profile, sign in as the provider and remove that time. Now click **Preview new time** as the customer. The page should explain the time is unavailable and show refreshed options, or a retry link if none remain.

The preview rechecks customer ownership, booking eligibility and the selected slot on the server. It does not reserve a time, change a booking or notify the provider. Part 5 checks conflicts at the exact appointment start because bookings have no duration field. Part 7 will handle confirmation and saving.
