# Local Service Finder

A web-based local service marketplace developed using Python Flask, Object-Oriented Programming, MVC architecture, MySQL and parameterized PyMySQL queries.

**Technology stack:** Python, Flask, MySQL, PyMySQL, HTML, CSS and JavaScript.

The application uses raw parameterized SQL queries through PyMySQL. It does not use SQLAlchemy, SQLite, Sequelize or Prisma.

## 1. Project Setup

### Requirements

- Python 3.10+
- MySQL 8.0+
- MySQL Workbench
- Visual Studio Code

### Create a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Activate the virtual environment when you want to use its Python environment:

```powershell
.\venv\Scripts\Activate.ps1
```

### Configure MySQL

The default database configuration is:

| Setting | Default |
|---|---|
| Host | localhost |
| Port | 3306 |
| User | root |
| Database | local_service_finder_merged |
| Character set | utf8mb4 |

The project includes `setup.sql` for initial database and schema creation.

To initialize a new database, open MySQL Workbench, connect to your MySQL server and execute `setup.sql`.

The project also contains incremental SQL update scripts for different user stories and development stages. These should be applied according to the database version and required features. Back up an existing database before applying migrations. Do not execute every update script indiscriminately against an already updated database.

### Configure environment variables

Set the MySQL password in PowerShell:

```powershell
$env:LSF_MYSQL_PASSWORD = 'YOUR_MYSQL_PASSWORD'
```

Optional database settings:

- `LSF_MYSQL_HOST`
- `LSF_MYSQL_PORT`
- `LSF_MYSQL_USER`
- `LSF_MYSQL_DB`

The Flask application can use `LSF_SECRET_KEY` for its session signing key. If it is not supplied, the application generates and stores a persistent key in the instance directory.

Set `LSF_HTTPS=1` when serving the application over HTTPS to enable secure session cookies.

### Run the application

```powershell
python run.py
```

Open the application:

http://127.0.0.1:5000

## 2. User Roles

The application supports three primary roles:

| Role | Main responsibilities |
|---|---|
| Customer | Search providers, book services and manage bookings |
| Provider | Create and manage provider profiles, services and booking requests |
| Administrator | Manage users, verify providers and oversee platform activities |

## 3. Provider Registration — US 1.2

Providers can create an account and submit their professional information through the provider registration page.

### Registration features

- Provider name and contact information.
- Email and password registration.
- Service category selection.
- Experience information.
- Location information.
- Profile photo upload.
- Verification document uploads.
- Multiple service entries with descriptions and prices.

### Upload restrictions

| Upload | Requirement |
|---|---|
| Profile photo | Required |
| Profile photo formats | JPG, JPEG, PNG |
| Verification documents | Maximum 5 |
| Document formats | PDF, JPG, JPEG, PNG |
| Maximum file size | 10 MB per file |

Uploaded files are stored using generated filenames to avoid filename conflicts.

If registration fails, newly saved files are cleaned up.

### Registration validation

The backend validates:

- Required profile fields.
- Email format.
- Minimum password length of 8 characters.
- Maximum field lengths.
- Experience between 0 and 60 years.
- Service names and descriptions.
- Whole-number, nonnegative service prices.
- At least one service.

Provider registration and related database records are handled within a database transaction.

New providers receive a pending verification status and are not publicly listed until approved by an administrator.

## 4. Provider Profile and Service Management

Signed-in providers can access their profile management page.

Route:

`/provider/profile/edit`

### Profile management

- Update full name.
- Update service category.
- Update experience.
- Update location.
- Update phone number.

### Service management

- Add new services.
- Edit existing services.
- Update service descriptions.
- Update service prices.
- Delete existing services.

Changes are validated on the server before database updates.

Service updates and profile changes are handled transactionally.

## 5. Provider Verification

The administrator can review provider registration information and submitted verification documents.

Provider verification statuses include:

- Pending
- Approved
- Rejected

Only approved providers with active accounts appear in the public provider directory.

## 6. Booking Management — US 5.2

Customers can submit booking requests to providers.

### Customer features

- Select a provider.
- Select a service.
- Choose a future date and time.
- Enter the service address.
- Add optional notes and photos.
- View booking references and statuses.

### Provider features

- View incoming booking requests.
- Review customer and booking details.
- Accept booking requests.
- Decline requests with a reason.
- Receive in-app notifications.

Booking decisions are saved transactionally with the corresponding notification.

The customer booking page periodically refreshes to display updated statuses.

## 7. Testing

The project includes automated tests for provider registration, authentication, bookings, notifications, rescheduling, tracking and other application features.

### Provider registration and profile validation

Run:

```powershell
python -m unittest -v testing.test_provider_profile_us12
```

The tests cover:

- Valid provider profile information.
- Missing required fields.
- Email normalization.
- Multiple service entries.
- Required service validation.
- Negative service prices.
- Excessively long service names.
- Excessively long service descriptions.
- Excessively long profile fields.

### Run the complete test suite

```powershell
python -m unittest discover -s testing -p "test_*.py" -v
```

### Test verification

The complete test suite was successfully executed:

**409 tests passed.**

```text
Ran 409 tests in 6.520s

OK
```

### Additional manual verification

- Check database connectivity.
- Verify registration using the application.
- Verify provider profile updates.
- Verify service additions, updates and deletions.
- Verify provider document uploads.
- Verify administrator verification workflow.

## 8. Security and Data Validation

The application uses:

- Parameterized SQL queries.
- Password hashing.
- CSRF protection.
- Role-based access control.
- Server-side input validation.
- Restricted file extensions.
- Upload size restrictions.
- Generated filenames for uploaded files.
- Database transaction handling.
- Secure session cookie configuration.

Uploaded files and sensitive configuration values should not be committed to version control.

## 9. Project Architecture

The application follows MVC architecture.

```text
Project-Local-Service-Finder/
│
├── app/
│   ├── controllers/
│   ├── models/
│   ├── routes/
│   ├── templates/
│   └── static/
│
├── database/
├── testing/
├── uploads/
├── config.py
├── run.py
├── setup.sql
├── requirements.txt
└── README.md
```

### Architecture responsibilities

| Component | Responsibility |
|---|---|
| Models | Database operations and data persistence |
| Controllers | Application logic and request handling |
| Routes | URL routing and access control |
| Templates | User interface |
| Static | CSS, JavaScript and other static resources |
| Testing | Automated validation and application tests |
| Database | SQL setup and migration scripts |
| Uploads | Uploaded provider photos and documents |

## 10. Future Improvements

Potential future enhancements include:

- Advanced provider search and filtering.
- Provider availability management.
- Payment gateway integration.
- Customer reviews and ratings.
- Improved notification delivery.
- Additional administrative reporting.

## 11. Content Reporting — US 6.2

Customers can report fake, misleading or inappropriate providers and reviews.

### Customer features

- Report a provider from the provider profile.
- Report an individual review.
- Select a reporting reason:
  - Fake or misleading
  - Inappropriate content
  - Spam
  - Harassment or abuse
  - Other
- Provide optional additional details (maximum 1000 characters).
- Receive confirmation after submitting a report.

### Administrator features

- View submitted content reports.
- Filter reports by status.
- Update report status:
  - Open
  - Reviewing
  - Resolved
  - Dismissed
- Add an optional administrator note.
- Automatically notify the reporting customer when the report status changes.

### Report validation and security

- Only authenticated users can submit reports.
- CSRF protection is applied to report submission and status updates.
- Invalid targets and reporting reasons are rejected.
- Report details and administrator notes are limited to 1000 characters.

### Run content report tests

```powershell
python -m unittest testing.test_content_reports -v
```

## Project Completion

The Local Service Finder project has completed its development and integration phase.

The project combines Flask, MySQL, user authentication, service provider management, bookings, notifications, reporting, and customer reviews.