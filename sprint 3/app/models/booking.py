
import uuid
from app.models.database import get_db_connection


class Booking:

    @staticmethod
    def generate_reference():
        """Generate a unique booking reference."""
        return f"LSF-{uuid.uuid4().hex[:10].upper()}"

    @staticmethod
    def create_booking_table():
        """Create the bookings table if it does not exist."""

        connection = get_db_connection()

        if connection is None:
            return False

        cursor = None

        try:
            cursor = connection.cursor()

            query = """
                CREATE TABLE IF NOT EXISTS bookings (
                    booking_id INT AUTO_INCREMENT PRIMARY KEY,
                    booking_reference VARCHAR(20) NOT NULL UNIQUE,
                    customer_id INT NOT NULL,
                    provider_id INT NOT NULL,
                    service_name VARCHAR(150) NOT NULL,
                    booking_date DATE NOT NULL,
                    booking_time TIME NOT NULL,
                    address VARCHAR(255) NOT NULL,
                    notes TEXT DEFAULT NULL,
                    photo_path VARCHAR(255) DEFAULT NULL,
                    status ENUM(
                        'pending',
                        'accepted',
                        'declined',
                        'completed',
                        'cancelled'
                    ) NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    CONSTRAINT fk_booking_customer
                        FOREIGN KEY (customer_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE,

                    CONSTRAINT fk_booking_provider
                        FOREIGN KEY (provider_id)
                        REFERENCES providers(provider_id)
                        ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """

            cursor.execute(query)
            connection.commit()

            return True

        except Exception as error:
            print(f"Booking table creation error: {error}")
            connection.rollback()
            return False

        finally:
            if cursor:
                cursor.close()

            connection.close()
