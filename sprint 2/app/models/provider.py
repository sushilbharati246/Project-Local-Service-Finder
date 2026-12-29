
from app.models.database import get_db_connection


class Provider:

    @staticmethod
    def create_profile(user_id, business_name, description, location):
        connection = get_db_connection()

        if connection is None:
            return False

        try:
            cursor = connection.cursor()

            query = """
                INSERT INTO providers
                (user_id, business_name, description, location)
                VALUES (%s, %s, %s, %s)
            """

            cursor.execute(
                query,
                (user_id, business_name, description, location)
            )

            connection.commit()
            return True

        except Exception as error:
            print(f"Provider profile creation error: {error}")
            connection.rollback()
            return False

        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()

    @staticmethod
    def get_profile_by_user_id(user_id):
        connection = get_db_connection()

        if connection is None:
            return None

        try:
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT * FROM providers
                WHERE user_id = %s
            """

            cursor.execute(query, (user_id,))
            profile = cursor.fetchone()

            return profile

        except Exception as error:
            print(f"Provider profile retrieval error: {error}")
            return None

        finally:
            if connection.is_connected():
                cursor.close()
                connection.close()
