"""US 1.4 routes."""
from flask import Blueprint

from app.controllers.auth_controller import login_required
from app.controllers.availability_controller import AvailabilityController

c = AvailabilityController()
availability_bp = Blueprint('availability', __name__)

for rule, name, view, method in (
        ('/provider/availability', 'manage', c.manage, 'GET'),
        ('/provider/availability/week', 'save_week', c.save_week, 'POST'),
        ('/provider/availability/time-off', 'add_time_off', c.add_time_off, 'POST'),
        ('/provider/availability/time-off/<int:off_id>/remove', 'remove_time_off', c.remove_time_off, 'POST')):
    availability_bp.add_url_rule(rule, endpoint=name, view_func=login_required('provider')(view), methods=[method])

availability_bp.add_url_rule('/provider/<int:provider_id>/availability', endpoint='day', view_func=c.day)
