from flask import render_template, request, flash, redirect, url_for
from app.controllers.basecontroller import BaseController


class UserController(BaseController):
    def __init__(self):
        pass

    def home(self):
        return render_template("home.html")

    def about(self):
        return render_template("about.html")

    def contact(self):
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            message = request.form.get("message", "").strip()

            if not name or not email or not message:
                flash("Please fill in your name, email and message.", "error")
                return render_template("contact.html", name=name, email=email, message=message)

            # No messages table exists in this project yet, so nothing is stored (data minimisation).
            flash("Thanks " + name + "! Your message was checked but not saved, "
                  "because this project has no messages table yet.", "success")
            return redirect(url_for("user.contact"))

        return render_template("contact.html")
