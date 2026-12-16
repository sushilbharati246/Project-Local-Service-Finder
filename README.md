# Local Service Finder - User Story 10.1 (Secure Data & Consent)

Flask + MySQL 8.0, pure OOP, MVC. No ORM (no SQLAlchemy / Sequelize / Prisma), no SQLite - only `pymysql` and hand-written SQL.

## 1. MySQL Workbench 8.0 CE
1. Open Workbench and connect to your local instance (user `root`, password as in `config.py`).
2. `File > Open SQL Script...` > `database/schema.sql` > press the lightning bolt. (Optional: the app also does this on start-up.)
3. Refresh the SCHEMAS panel: `local_service_finder` has 5 tables. `database/useful_queries.sql` has checking queries.
4. EER diagram: `Database > Reverse Engineer...`

## 2. Run the project (VS Code terminal, myenv active)
    pip install -r requirement.txt
    python testdb.py        # checks the database class
    python run.py           # open https://127.0.0.1:5000  (accept the self-signed certificate warning once)

Edit `config.py` first: MySQL password and a new `ENCRYPTION_KEY` (command inside the file).
Set `USE_HTTPS = False` if you want plain http://127.0.0.1:5000.

## Structure
    run.py  config.py  requirement.txt  testdb.py
    database/schema.sql  database/useful_queries.sql
    app/__init__.py                  create_app()
    app/models/       database.py  basemodel.py  security.py  usermodel.py  consentmodel.py  locationmodel.py  auditmodel.py
    app/controllers/  basecontroller.py  usercontroller.py  authcontroller.py  accountcontroller.py  privacycontroller.py
    app/routes/       baseroutes.py  userroutes.py  authroutes.py  accountroutes.py  privacyroutes.py
    app/templates/    HTML pages          app/static/css, js

## OOP used
- Encapsulation: private `__connection` in `Database`; `UserModel` keeps the hasher and encryptor private and only returns `to_public()` data.
- Inheritance: `BaseModel` > 4 models, `BaseController` > 4 controllers, `BaseRoutes` (abstract) > 4 route classes.
- Abstraction: `PasswordHasher` and `DataEncryptor` hide how hashing / encryption works.
- Composition: models share one `Database` connection so a registration is one transaction.

## Acceptance criteria -> where
| Criterion | Where |
|---|---|
| Encrypt passwords and sensitive data | `models/security.py` (scrypt hash, Fernet for phone + location) |
| HTTPS | `run.py` (`ssl_context='adhoc'`), secure cookie + HSTS in `app/__init__.py` |
| Consent, location only when needed | register checkboxes, `privacycontroller.py`, `static/js/app.js` (reads location only on button click) |
| Delete account and personal data | Settings > Delete account (`ON DELETE CASCADE` in `schema.sql`) |

For a real deployment replace the self-signed certificate with a real one (for example behind nginx) and keep `ENCRYPTION_KEY` and `SECRET_KEY` out of Git.
# Local Service Finder — Weeks 1, 2 and 3 (US 9.1 + US 4.1 + US 5.2)

Python Flask, OOP, MVC, raw parameterized PyMySQL, MySQL Workbench, HTML/CSS/JavaScript. No ORM, SQLite, Sequelize or Prisma. Existing green theme and folder structure retained.

## 1. Set up MySQL (Windows)

- Back up your existing database before updating.
- Existing Week 1 + 2 database: open `week3_update.sql` in MySQL Workbench and execute the entire file. It adds `bookings` to `local_service_finder_merged` without dropping or clearing existing data. If you configured a different database name, change the `USE` statement accordingly.
- New installation: open `setup.sql` and execute the entire file (MySQL 8.0.16+ or MySQL 8.4 LTS). It creates the database and all eight tables. The SQL files use `CREATE TABLE IF NOT EXISTS`.
- Keep the original ZIP as a backup; extract the new ZIP and open its `FlaskApp-OOP` folder in VS Code.

## 2. Run in VS Code PowerShell

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
$env:LSF_MYSQL_PASSWORD = 'YOUR_MYSQL_PASSWORD'
.\venv\Scripts\python.exe test_db.py
.\venv\Scripts\python.exe test_model.py
.\venv\Scripts\python.exe run.py
```

If you already have the demo records, `test_model.py` skips existing demo data; you can omit that command. Use the password for your MySQL server (not the demo application password). If your server port/user/schema differs, set `LSF_MYSQL_PORT`, `LSF_MYSQL_USER`, or `LSF_MYSQL_DB` in the same terminal. Visit http://127.0.0.1:5000/login.

Demo password for all accounts: `Password@123`.

| Account | Email | Role |
|---|---|---|
| Site Admin | admin@lsf.com | Admin |
| Nita User | user@lsf.com | Customer |
| Hari Karki | hari@lsf.com | Approved provider |
| Ram Thapa | ram@lsf.com | Pending provider |
| Sita Gurung | sita@lsf.com | Pending provider |

## 3. Demonstrate Week 3 (US 5.2)

1. Log in as the customer (`user@lsf.com`). Choose Find Providers > Hari Karki > Book service. Select a service, future date/time, address, optional notes/photo. Send the request. My Bookings shows a unique reference and Pending status.
2. In another browser or an incognito window, log in as the provider (`hari@lsf.com`). Incoming Requests shows customer name, contact, service, price, date, time, address, notes, any photo and reference. Notifications contains the new request. If the provider was already online, the notification count and new-request banner update within about 3 seconds; click Refresh requests to see the new cards.
3. Click Accept request. Status is saved as Confirmed and a customer notification is created. The customer's already-open My Bookings page updates on the next 3-second poll (ordinary refresh also works).
4. Create a second request, then choose Decline request. Try to submit without a reason; the browser and server both reject blank reasons. Enter a reason and confirm. The customer sees Declined and the reason.
5. A decision is final for this story; repeat POSTs cannot overwrite it. Another provider cannot access or decide the booking. Customer and provider can access only their own booking photo.

## 4. Acceptance criteria mapping (source: User Stories of LSF (1).xlsx, Agile User Story With Priority, row 17)

| Criterion | Implementation |
|---|---|
| Show incoming requests with all booking details | `/provider/requests`, `BookingModel.incoming`, booking detail cards |
| Allow accepting or declining (reason required for decline) | POST decision route, mandatory reason in browser, controller, model and MySQL constraint |
| Update booking status for the user immediately | Transaction commits decision and notification together; My Bookings polls every 3 seconds |
| Notify provider when new request arrives | Persistent notification created in same transaction as booking; live unread counter and incoming banner |

## 5. MVC files added for Week 3

```text
app/
  models/booking.py
  controllers/booking_controller.py
  routes/booking_routes.py
  templates/booking/
    book.html
    incoming.html
    my_bookings.html
    _details.html
week3_update.sql
test_week3.py
```

`BookingModel` inherits `BaseModel`; `BookingController` owns model instances; `booking_bp` registers routes. `Database` encapsulates the connection and provides a transaction context manager. Existing session checks, notification model, CSRF protection and shared layout are reused. SQL queries are parameterized. The original Week 1 admin and Week 2 provider pages remain; provider login now goes to Incoming Requests. Fixed an existing date-format expression on the review template so MySQL datetime values can render.

## 6. Scope and verification

A basic request-creation form and customer status page are included to exercise US 5.2 because the original project did not have a booking feature. This is not full US 5.1 (availability calendar, slot-conflict checks and multiple photo uploads), US 5.5 (upcoming/past tabs and book again), US 5.6 (job completion) or messaging. The existing Message button belongs to a separate story. Notifications are in-app, not SMS/email. Status is committed immediately, and open customer screens refresh within about 3 seconds, not WebSocket push.

Run `python -m unittest -v test_week3` after installing dependencies for mocked route tests. Run the demonstration above against your MySQL server for real integration verification. Python syntax, Jinja template compilation and JavaScript syntax were checked in the build environment. Flask/PyMySQL and a MySQL server were not available there, so runtime tests and SQL execution have not been verified. Use demo credentials only locally; not a production deployment.


## 7. Persistent login update

A successful login automatically creates a persistent, HTTP-only session cookie.
Refresh, tab/browser closure and Flask restarts no longer normally require signing in again.
Visiting `/` or `/login` while signed in redirects to the user's role-specific dashboard.
Click Log out to clear the current browser session. Suspended accounts remain blocked.
No database changes are required.

- The cookie has a rolling 365-day lifetime; browser cookie deletion, expiry, or a changed signing key will require a new login.
- When `LSF_SECRET_KEY` is not supplied, the first run generates a random private key in `instance/secret_key`. Keep that file across restarts, never commit or share it. If you move the project, preserve the private key locally or configure the same `LSF_SECRET_KEY` securely.
- `LSF_SECRET_KEY`, if configured, must remain the same across restarts. For HTTPS deployments, set `LSF_HTTPS=1` to enable secure cookies. For local HTTP testing leave it unset.
- Use the same browser profile and hostname/port when testing; private browsing may discard cookies.
- Run `python -m unittest -v test_auth_session test_week3` after installing requirements for mocked route tests.
- Manual test: sign in, refresh, close and reopen the browser, restart Flask, reopen `/login`, and then log out. Verify that `/home` (customer), `/provider/requests` (provider), or `/admin` routes require login again.
