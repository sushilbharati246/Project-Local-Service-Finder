from flask import render_template
from app.controllers.basecontroller import BaseController


class AccountController(BaseController):
    def __init__(self):
        pass

    @BaseController.login_required
    def dashboard(self):
        account = self.load_account()
        if account is None:
            return self.force_logout()
        user, consents, location = account
        return render_template("dashboard.html", user=user, consents=consents, location=location)

    @BaseController.login_required
    def profile(self):
        account = self.load_account()
        if account is None:
            return self.force_logout()
        user, consents, location = account
        return render_template("profile.html", user=user, consents=consents)

    def help(self):
        return render_template("help.html")
