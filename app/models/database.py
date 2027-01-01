import os
import pymysql
import config


class Database:
    """Handles all MySQL work for the app."""

    def __init__(self):
        """Open a database connection when the object is created."""
        self.__connection = pymysql.connect(
            host=config.MYSQL_HOST,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            database=config.MYSQL_DATABASE,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
        )

    def fetch_one(self, query, params=None):
        """Run a query and return ONE result (or None)."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        result = cursor.fetchone()
        cursor.close()
        return result

    def fetch_all(self, query, params=None):
        """Run a query and return ALL results as a list."""
        cursor = self.__connection.cursor()
        cursor.execute(query, params)
        results = cursor.fetchall()
        cursor.close()
        return results

    def execute(self, query, params=None, commit=True):
        """Run INSERT / UPDATE / DELETE and return the number of rows changed."""
        cursor = self.__connection.cursor()
        try:
            cursor.execute(query, params)
            if commit:
                self.__connection.commit()
            return cursor.rowcount
        except pymysql.MySQLError:
            self.__connection.rollback()
            raise
        finally:
            cursor.close()

    def insert(self, query, params=None, commit=True):
        """Run an INSERT and return the id of the new row."""
        cursor = self.__connection.cursor()
        try:
            cursor.execute(query, params)
            if commit:
                self.__connection.commit()
            return cursor.lastrowid
        except pymysql.MySQLError:
            self.__connection.rollback()
            raise
        finally:
            cursor.close()

    def commit(self):
        """Save all changes made with commit=False."""
        self.__connection.commit()

    def rollback(self):
        """Undo all changes made with commit=False."""
        self.__connection.rollback()

    def close(self):
        """Close the connection."""
        self.__connection.close()

    @classmethod
    def _read_statements(cls, file_name):
        """Read database/<file_name> and return its SQL statements (comment lines removed)."""
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(root, "database", file_name), encoding="utf-8") as file:
            lines = [line for line in file if not line.strip().startswith("--")]
        return [s.strip() for s in "".join(lines).split(";") if s.strip()]

    @classmethod
    def _run_file(cls, file_name, use_database):
        connection = pymysql.connect(
            host=config.MYSQL_HOST,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            charset="utf8mb4",
        )
        try:
            with connection.cursor() as cursor:
                # The database name comes from config.py, so skip the CREATE DATABASE / USE lines of the file
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{config.MYSQL_DATABASE}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                cursor.execute(f"USE `{config.MYSQL_DATABASE}`")
                for statement in cls._read_statements(file_name):
                    if statement.upper().startswith(("CREATE DATABASE", "USE ")):
                        continue
                    cursor.execute(statement)
            connection.commit()
        finally:
            connection.close()

    @classmethod
    def create_tables(cls):
        """Create the database and every table from database/schema.sql (safe to run many times)."""
        cls._run_file("schema.sql", True)

    @classmethod
    def seed_if_empty(cls):
        """Load the sample categories and providers from database/seed.sql, but only once."""
        db = cls()
        try:
            row = db.fetch_one("SELECT COUNT(*) AS total FROM categories")
        finally:
            db.close()
        if row["total"] == 0:
            cls._run_file("seed.sql", True)
