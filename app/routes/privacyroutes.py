from app.routes.baseroutes import BaseRoutes
from app.controllers.privacycontroller import PrivacyController


class PrivacyRoutes(BaseRoutes):
    def __init__(self):
        """ Create the blueprint and controllers objects."""
        super().__init__('privacy', __name__, PrivacyController())

    def registerBlueprint(self):
        """
        Connect URLs to controller methods"""

        self.bp.route('/privacy')(self.controller.policy)
        self.bp.route('/settings')(self.controller.settings)
        self.bp.route('/settings/consent', methods=['POST'])(self.controller.update_consent)
        self.bp.route('/settings/location', methods=['POST'])(self.controller.save_location)
        self.bp.route('/settings/location/delete', methods=['POST'])(self.controller.delete_location)
        self.bp.route('/settings/export')(self.controller.export_data)
        self.bp.route('/settings/delete-account', methods=['POST'])(self.controller.delete_account)

        return self.bp
