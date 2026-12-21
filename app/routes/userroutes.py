from app.routes.baseroutes import BaseRoutes
from app.controllers.usercontroller import UserController


class UserRoutes(BaseRoutes):
    def __init__(self):
        """ Create the blueprint and controllers objects."""
        super().__init__('user', __name__, UserController())

    def registerBlueprint(self):
        """
        Connect URLs to controller methods"""

        self.bp.route('/')(self.controller.home)
        self.bp.route('/about')(self.controller.about)
        self.bp.route('/contact', methods=['GET', 'POST'])(self.controller.contact)

        return self.bp
