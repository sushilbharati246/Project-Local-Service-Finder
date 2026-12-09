from flask import Blueprint
from app.controllers.authcontroller import AuthController

class AuthRoutes:
    def __init__(self):
        self.bp = Blueprint('auth', __name__, url_prefix='')
        self.controller = AuthController()

    def registerBlueprint(self):
        self.bp.route('/login', methods=['GET', 'POST'])(self.controller.login)
        self.bp.route('/logout', methods=['POST'])(self.controller.logout)
        return self.bp
