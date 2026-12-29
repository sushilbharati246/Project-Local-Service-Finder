
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)

message = Blueprint("message", __name__)


@message.route("/messages/<int:receiver_id>", methods=["GET", "POST"])
def chat(receiver_id):

    if "user_id" not in session:
        flash("Please log in to access messages.", "error")
        return redirect(url_for("auth.login"))

    if receiver_id == session["user_id"]:
        flash("You cannot message yourself.", "error")
        return redirect(url_for("main.home"))

    if request.method == "POST":

        message_text = request.form.get("message", "").strip()

        if not message_text:
            flash("Please enter a message.", "error")
            return redirect(
                url_for("message.chat", receiver_id=receiver_id)
            )

        # Message storage will be implemented in Commit 7.
        flash(
            "Messaging interface is ready. Message storage will be added next.",
            "success"
        )

    return render_template(
        "messages.html",
        receiver_id=receiver_id
    )
