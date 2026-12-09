"""Login / logout (suspended accounts are blocked) and provider notifications."""
from functools import wraps

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.models.providermodel import NotificationModel
from app.models.usermodel import UserModel


from .basecontroller import BaseController

class UserController(BaseController):
    def index(self):
        return redirect(url_for("auth.login"))

    def home(self, user):
        return render_template("home.html", user=user)


    def notifications(self, user):
        items = self.notifications_model.for_user(user["id"])
        self.notifications_model.mark_all_read(user["id"])   # viewing the page marks them read
        self.notifications_model.db.commit()
        return render_template("notifications.html", user=user, items=items)
