# Local Service Finder — US 9.1

Python Flask MVC, class-based controllers and routes, inherited models, private PyMySQL connection. MySQL Server 8.0 only.

## Windows setup
1. Install MySQL Server 8.0 and MySQL Workbench 8.0 CE. Start the server and connect in Workbench.
2. Open setup.sql using File > Open SQL Script, then execute the entire script using the lightning bolt. Refresh Schemas. This creates local_service_finder and four tables. Use a fresh schema if an incompatible old schema exists; the script does not delete existing data.
3. Open this folder in VS Code. In PowerShell run:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:LSF_MYSQL_PASSWORD = 'YOUR_MYSQL_PASSWORD'
$env:LSF_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python testdb.py
python run.py
```

Python 3.12 recommended for the screenshot dependency versions. If using another installed compatible Python, adjust the first command. If activation is blocked, use venv\Scripts\python.exe directly. Change MYSQL_USER/HOST/PORT in config.py or set the corresponding LSF_MYSQL_* environment variables if needed. Keep the same terminal for environment variables.

Open http://127.0.0.1:5000/login.

Demo accounts (local testing only; all passwords Password@123): admin@lsf.com, ram@lsf.com, sita@lsf.com, hari@lsf.com, user@lsf.com. Seed script creates synthetic placeholder images, not genuine identity documents. It skips seeding if the demo admin already exists. Do not use demo credentials or debug mode in production.

## Test workflow
- Admin: dashboard, filter providers, open a document, approve or reject with reason, suspend or reactivate a customer/provider.
- Provider: sign in and view notifications after a decision.
- Suspended account: login denied; existing sessions denied on next protected request.
- Customer: sign in and view notifications.
- Non-admin: admin routes denied.

Scope: original US 9.1 admin verification and account management; provider self-registration/upload and public service marketplace are not part of the supplied user story. The seed supplies sample documents. No live MySQL test was performed in the build environment.
