from flask import Blueprint
from app.controllers.usercontroller import UserController

class UserRoutes:
    def __init__(self):
        self.bp = Blueprint('user', __name__, url_prefix='')
        self.controller = UserController()

    def registerBlueprint(self):
        self.bp.route('/', methods=['GET'])(self.controller.index)
        self.bp.route('/home', methods=['GET'])(self.controller.login_required()(self.controller.home))
        self.bp.route('/notifications', methods=['GET'])(self.controller.login_required()(self.controller.notifications))
        return self.bp
