
import math
from app.models.database import get_db_connection


class Provider:

    @staticmethod
    def create_profile(
        user_id,
        business_name,
        description,
        location,
        latitude=None,
        longitude=None
    ):
        connection = get_db_connection()

        if connection is None:
            return False

        cursor = None

        try:
            cursor = connection.cursor()

            query = """
                INSERT INTO providers
                (user_id, business_name, description, location,
                 latitude, longitude)
                VALUES (%s, %s, %s, %s, %s, %s)
            """

            cursor.execute(
                query,
                (
                    user_id,
                    business_name,
                    description,
                    location,
                    latitude,
                    longitude
                )
            )

            connection.commit()
            return True

        except Exception as error:
            print(f"Provider profile creation error: {error}")
            connection.rollback()
            return False

        finally:
            if cursor:
                cursor.close()
            connection.close()

    @staticmethod
    def get_profile_by_user_id(user_id):
        connection = get_db_connection()

        if connection is None:
            return None

        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT * FROM providers
                WHERE user_id = %s
            """

            cursor.execute(query, (user_id,))
            return cursor.fetchone()

        except Exception as error:
            print(f"Provider profile retrieval error: {error}")
            return None

        finally:
            if cursor:
                cursor.close()
            connection.close()

    @staticmethod
    def calculate_distance(
        latitude1,
        longitude1,
        latitude2,
        longitude2
    ):
        """
        Calculate distance between two GPS coordinates
        using the Haversine formula.

        Returns distance in kilometres.
        """

        if None in (
            latitude1,
            longitude1,
            latitude2,
            longitude2
        ):
            return None

        earth_radius = 6371.0

        latitude1 = math.radians(float(latitude1))
        longitude1 = math.radians(float(longitude1))
        latitude2 = math.radians(float(latitude2))
        longitude2 = math.radians(float(longitude2))

        latitude_difference = latitude2 - latitude1
        longitude_difference = longitude2 - longitude1

        a = (
            math.sin(latitude_difference / 2) ** 2
            + math.cos(latitude1)
            * math.cos(latitude2)
            * math.sin(longitude_difference / 2) ** 2
        )

        c = 2 * math.atan2(
            math.sqrt(a),
            math.sqrt(1 - a)
        )

        distance = earth_radius * c

        return round(distance, 2)

    @staticmethod
    def get_all_providers_with_distance(
        customer_latitude,
        customer_longitude
    ):
        """
        Retrieve all providers and calculate their distance
        from the customer's current location.
        """

        connection = get_db_connection()

        if connection is None:
            return []

        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT
                    p.provider_id,
                    p.user_id,
                    p.business_name,
                    p.description,
                    p.location,
                    p.latitude,
                    p.longitude,
                    u.phone
                FROM providers p
                JOIN users u ON p.user_id = u.user_id
            """

            cursor.execute(query)
            providers = cursor.fetchall()

            for provider in providers:
                provider["distance"] = Provider.calculate_distance(
                    customer_latitude,
                    customer_longitude,
                    provider["latitude"],
                    provider["longitude"]
                )

            return providers

        except Exception as error:
            print(f"Provider distance retrieval error: {error}")
            return []

        finally:
            if cursor:
                cursor.close()

            connection.close()
