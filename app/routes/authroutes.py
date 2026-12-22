from app.routes.baseroutes import BaseRoutes
from app.controllers.authcontroller import AuthController


class AuthRoutes(BaseRoutes):
    def __init__(self):
        """ Create the blueprint and controllers objects."""
        super().__init__('auth', __name__, AuthController())

    def registerBlueprint(self):
        """
        Connect URLs to controller methods"""

        self.bp.route('/login', methods=['GET', 'POST'])(self.controller.login)
        self.bp.route('/register', methods=['GET', 'POST'])(self.controller.register)
        self.bp.route('/logout', methods=['POST'])(self.controller.logout)

        return self.bp
