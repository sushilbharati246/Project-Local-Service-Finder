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
