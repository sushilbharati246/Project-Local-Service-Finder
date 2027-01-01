
from app.models.database import get_db_connection


class User:

    @staticmethod
    def create_user(full_name, email, password_hash, phone=None, role="customer"):
        connection = get_db_connection()

        if connection is None:
            return False

        cursor = connection.cursor()

        query = """
            INSERT INTO users (full_name, email, password_hash, phone, role)
            VALUES (%s, %s, %s, %s, %s)
        """

        cursor.execute(
            query,
            (full_name, email, password_hash, phone, role)
        )

        connection.commit()

        cursor.close()
        connection.close()

        return True

    @staticmethod
    def get_user_by_email(email):
        connection = get_db_connection()

        if connection is None:
            return None

        cursor = connection.cursor(dictionary=True)

        query = "SELECT * FROM users WHERE email = %s"
        cursor.execute(query, (email,))

        user = cursor.fetchone()

        cursor.close()
        connection.close()

        return user
