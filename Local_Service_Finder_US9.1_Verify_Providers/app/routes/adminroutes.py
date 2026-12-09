from flask import Blueprint
from app.controllers.admincontroller import AdminController

class AdminRoutes:
    def __init__(self):
        self.bp = Blueprint('admin', __name__, url_prefix='/admin')
        self.controller = AdminController()

    def registerBlueprint(self):
        self.bp.route('/', methods=['GET'])(self.controller.login_required('admin')(self.controller.dashboard))
        self.bp.route('/providers', methods=['GET'])(self.controller.login_required('admin')(self.controller.providers))
        self.bp.route('/providers/<int:provider_id>', methods=['GET'])(self.controller.login_required('admin')(self.controller.provider_detail))
        self.bp.route('/providers/<int:provider_id>/approve', methods=['POST'])(self.controller.login_required('admin')(self.controller.approve_provider))
        self.bp.route('/providers/<int:provider_id>/reject', methods=['POST'])(self.controller.login_required('admin')(self.controller.reject_provider))
        self.bp.route('/documents/<int:doc_id>', methods=['GET'])(self.controller.login_required('admin')(self.controller.view_document))
        self.bp.route('/users', methods=['GET'])(self.controller.login_required('admin')(self.controller.users))
        self.bp.route('/users/<int:user_id>/suspend', methods=['POST'])(self.controller.login_required('admin')(self.controller.suspend_user))
        self.bp.route('/users/<int:user_id>/reactivate', methods=['POST'])(self.controller.login_required('admin')(self.controller.reactivate_user))
        return self.bp
