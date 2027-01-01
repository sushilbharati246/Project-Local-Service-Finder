from app.routes.baseroutes import BaseRoutes
from app.controllers.searchcontroller import SearchController


class SearchRoutes(BaseRoutes):
    def __init__(self):
        """ Create the blueprint and controllers objects."""
        super().__init__('search', __name__, SearchController())

    def registerBlueprint(self):
        """
        Connect URLs to controller methods"""

        self.bp.route('/search')(self.controller.results)
        self.bp.route('/api/search/suggestions')(self.controller.suggestions)

        return self.bp
