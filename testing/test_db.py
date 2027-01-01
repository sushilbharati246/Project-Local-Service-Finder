"""Verify MySQL connection and required tables without inserting data."""
from app import create_app
from app.models.base_model import get_db

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        db = get_db()
        print(db.query("SELECT DATABASE() AS database_name", one=True))
        tables = {next(iter(row.values())) for row in db.query("SHOW TABLES")}
        required = {"users", "providers", "provider_documents", "notifications", "provider_services", "provider_media", "reviews", "bookings"}
        if required - tables:
            raise SystemExit(f"Missing tables: {sorted(required - tables)}. Run setup.sql in Workbench.")
        print("Database connection and all eight tables OK.")
