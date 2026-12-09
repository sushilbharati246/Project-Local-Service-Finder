# Local Service Finder — merged US 9.1 + US 4.1

## Setup (Windows)
1. In MySQL Workbench connect to your existing server (MySQL 8.0+). Open setup.sql and execute the entire script. This creates a new schema, leaving old databases untouched.
2. Extract this ZIP and open the FlaskApp-OOP folder in VS Code. In PowerShell:
```
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
$env:LSF_MYSQL_PASSWORD = 'YOUR_MYSQL_PASSWORD'
.\venv\Scripts\python.exe test_db.py
.\venv\Scripts\python.exe test_model.py
.\venv\Scripts\python.exe run.py
```
3. Browse http://127.0.0.1:5000/providers or http://127.0.0.1:5000/login.
Demo password for all accounts: Password@123. Admin: admin@lsf.com. Providers: ram@lsf.com, sita@lsf.com, hari@lsf.com. Customer: user@lsf.com. Hari is approved; Ram and Sita pending. Admin can approve pending providers (demo documents supplied), reject, suspend and reactivate. Public listing only shows approved active providers. Demo photos/documents are colored placeholder PNGs.

The SQL creates tables; test_model.py inserts demo users, services, reviews and files. Use a fresh merged schema for the demo seed; it skips existing demo admin and existing services. No migration of old database records is performed. Keep your original projects and databases as backups. No ORM; raw parameterized PyMySQL. Models inherit BaseModel, controllers use model instances, Flask blueprints handle routing. Existing HTML/CSS designs retained with shared navigation and a small JS confirmation handler. No live MySQL test was performed here.
