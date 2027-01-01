from app.routes.baseroutes import BaseRoutes
from app.controllers.accountcontroller import AccountController


class AccountRoutes(BaseRoutes):
    def __init__(self):
        """ Create the blueprint and controllers objects."""
        super().__init__('account', __name__, AccountController())

    def registerBlueprint(self):
        """
        Connect URLs to controller methods"""

        self.bp.route('/dashboard')(self.controller.dashboard)
        self.bp.route('/profile')(self.controller.profile)
        self.bp.route('/help')(self.controller.help)

        return self.bp
