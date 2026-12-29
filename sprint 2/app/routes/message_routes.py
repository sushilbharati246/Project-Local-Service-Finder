from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)

from app.models.message import Message
from app.models.database import get_db_connection

message = Blueprint("message", __name__)


@message.route("/messages/<int:receiver_id>", methods=["GET", "POST"])
def chat(receiver_id):

    if "user_id" not in session:
        flash("Please log in to access messages.", "error")
        return redirect(url_for("auth.login"))

    user_id = session["user_id"]

    if receiver_id == user_id:
        flash("You cannot message yourself.", "error")
        return redirect(url_for("main.home"))

    # Check whether the receiver exists
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("main.home"))

    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT user_id, full_name FROM users WHERE user_id = %s",
        (receiver_id,)
    )

    receiver = cursor.fetchone()

    cursor.close()
    connection.close()

    if receiver is None:
        flash("User not found.", "error")
        return redirect(url_for("main.home"))

    if request.method == "POST":

        message_text = request.form.get("message", "").strip()

        if not message_text:
            flash("Please enter a message.", "error")

        else:
            success = Message.send_message(
                user_id,
                receiver_id,
                message_text
            )

            if success:
                flash("Message sent successfully!", "success")
            else:
                flash("Could not send your message.", "error")

        return redirect(
            url_for("message.chat", receiver_id=receiver_id)
        )

    # Mark messages received from this user as read
    Message.mark_as_read(user_id, receiver_id)

    # Retrieve conversation history
    messages = Message.get_conversation(user_id, receiver_id)

    unread_count = Message.get_unread_count(user_id)

    return render_template(
        "messages.html",
        receiver_id=receiver_id,
        receiver=receiver,
        messages=messages,
        unread_count=unread_count
    )