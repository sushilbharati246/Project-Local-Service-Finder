from app.models.database import get_db_connection


class Message:

    @staticmethod
    def send_message(sender_id, receiver_id, message_text):
        connection = get_db_connection()

        if connection is None:
            return False

        cursor = connection.cursor()

        query = """
            INSERT INTO messages
            (sender_id, receiver_id, message_text)
            VALUES (%s, %s, %s)
        """

        cursor.execute(
            query,
            (sender_id, receiver_id, message_text)
        )

        connection.commit()

        cursor.close()
        connection.close()

        return True

    @staticmethod
    def get_conversation(user_id, receiver_id):
        connection = get_db_connection()

        if connection is None:
            return []

        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                m.message_id,
                m.sender_id,
                m.receiver_id,
                m.message_text,
                m.sent_at,
                m.is_read,
                u.full_name AS sender_name
            FROM messages m
            JOIN users u ON m.sender_id = u.user_id
            WHERE
                (m.sender_id = %s AND m.receiver_id = %s)
                OR
                (m.sender_id = %s AND m.receiver_id = %s)
            ORDER BY m.sent_at ASC
        """

        cursor.execute(
            query,
            (user_id, receiver_id, receiver_id, user_id)
        )

        messages = cursor.fetchall()

        cursor.close()
        connection.close()

        return messages

    @staticmethod
    def mark_as_read(receiver_id, sender_id):
        connection = get_db_connection()

        if connection is None:
            return False

        cursor = connection.cursor()

        query = """
            UPDATE messages
            SET is_read = TRUE
            WHERE receiver_id = %s
            AND sender_id = %s
            AND is_read = FALSE
        """

        cursor.execute(query, (receiver_id, sender_id))

        connection.commit()

        cursor.close()
        connection.close()

        return True

    @staticmethod
    def get_unread_count(user_id):
        connection = get_db_connection()

        if connection is None:
            return 0

        cursor = connection.cursor()

        query = """
            SELECT COUNT(*)
            FROM messages
            WHERE receiver_id = %s
            AND is_read = FALSE
        """

        cursor.execute(query, (user_id,))

        count = cursor.fetchone()[0]

        cursor.close()
        connection.close()

        return count