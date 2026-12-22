# Local Service Finder - Week 1 + Week 2
User Story 10.1 (Secure Data & Consent) and User Story 2.2 (Search with Suggestions)

Flask + MySQL 8.0, pure OOP, MVC. No ORM (no SQLAlchemy / Sequelize / Prisma), no SQLite - only `pymysql` and hand-written SQL.

## 1. MySQL Workbench 8.0 CE
1. Open Workbench and connect to your local instance (user `root`, password as in `config.py`).
2. `File > Open SQL Script...` > `database/schema.sql` > press the lightning bolt. (Optional: the app also does this on start-up.)
3. Sample providers: `database/seed.sql` (loaded automatically on the first start; to load by hand run it once in Workbench on an empty database).
4. Refresh the SCHEMAS panel: `local_service_finder` has 8 tables (5 from US 10.1, 3 from US 2.2: `categories`, `providers`, `provider_services`). `database/useful_queries.sql` has checking queries.
5. EER diagram: `Database > Reverse Engineer...`

## 2. Run the project (VS Code terminal, myenv active)
    pip install -r requirement.txt
    python testdb.py        # checks the database class
    python testsearch.py    # checks User Story 2.2 search
    python run.py           # open https://127.0.0.1:5000  (accept the self-signed certificate warning once)

Edit `config.py` first: MySQL password and a new `ENCRYPTION_KEY` (command inside the file).
Set `USE_HTTPS = False` if you want plain http://127.0.0.1:5000.

## Structure
    run.py  config.py  requirement.txt  testdb.py
    database/schema.sql  database/seed.sql  database/useful_queries.sql
    app/__init__.py                  create_app()
    app/models/       database.py  basemodel.py  security.py  usermodel.py  consentmodel.py  locationmodel.py  auditmodel.py  searchmodel.py
    app/controllers/  basecontroller.py  usercontroller.py  authcontroller.py  accountcontroller.py  privacycontroller.py  searchcontroller.py
    app/routes/       baseroutes.py  userroutes.py  authroutes.py  accountroutes.py  privacyroutes.py  searchroutes.py
    app/templates/    HTML pages          app/static/css, js (search.js = live suggestions)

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

## User Story 2.2 - Search with Suggestions
| Acceptance criterion | Where |
|---|---|
| Search bar on home and search screens | `templates/_searchbar.html` (used by `home.html` and `search.html`) |
| Suggestions update as each character is typed | `static/js/search.js` (class `SearchSuggest`, 180 ms debounce, keyboard + screen-reader support) > `GET /api/search/suggestions` > `SearchModel.suggest()` |
| Result shows provider name, category, rating, location | `templates/search.html`, `ProviderCard` in `models/searchmodel.py` |
| Clear message when nothing is found | "Sorry, we found nothing..." block in `search.html` |

OOP: `ProviderCard` (private fields, properties), `SearchModel` > `BaseModel`, `SearchController` > `BaseController`, `SearchRoutes` > `BaseRoutes`, JS class `SearchSuggest`.
Safety: all SQL uses `%s` parameters, `%` and `_` typed by the user are escaped, only providers with `status = 'approved'` are searchable, search text is never logged.
