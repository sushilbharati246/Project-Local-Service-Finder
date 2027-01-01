from flask import Blueprint
from app.controllers.auth_controller import login_required
from app.controllers.settings_controller import SettingsController

settings_bp = Blueprint('settings', __name__)
controller = SettingsController()
settings_bp.add_url_rule('/settings/language', endpoint='language',
                         view_func=controller.language, methods=['GET', 'POST'])
settings_bp.add_url_rule('/settings/notifications', endpoint='notifications',
                         view_func=login_required()(controller.notifications),
                         methods=['GET', 'POST'])
settings_bp.app_context_processor(controller.template_context)


@settings_bp.after_app_request
def language_response_headers(response):
    # Public translated HTML must not be shared across language cookies.
    if response.mimetype == 'text/html':
        response.vary.add('Cookie')
        response.headers['Content-Language'] = controller.current_language()
    return response
