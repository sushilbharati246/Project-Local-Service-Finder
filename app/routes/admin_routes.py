from flask import Blueprint

from app.controllers.admin_controller import AdminController

a = AdminController()
from app.controllers.auth_controller import login_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
adm = login_required("admin")          # every admin page requires an admin login
P = ["POST"]

admin_bp.add_url_rule("/", endpoint="dashboard", view_func=adm(a.dashboard))
admin_bp.add_url_rule("/providers", endpoint="providers", view_func=adm(a.providers))
admin_bp.add_url_rule("/providers/<int:provider_id>", endpoint="provider_detail",
                      view_func=adm(a.provider_detail))
admin_bp.add_url_rule("/providers/<int:provider_id>/approve", endpoint="approve_provider",
                      view_func=adm(a.approve_provider), methods=P)
admin_bp.add_url_rule("/providers/<int:provider_id>/reject", endpoint="reject_provider",
                      view_func=adm(a.reject_provider), methods=P)
admin_bp.add_url_rule("/documents/<int:doc_id>", endpoint="view_document",
                      view_func=adm(a.view_document))
admin_bp.add_url_rule("/users", endpoint="users", view_func=adm(a.users))
admin_bp.add_url_rule("/users/<int:user_id>/suspend", endpoint="suspend_user",
                      view_func=adm(a.suspend_user), methods=P)
admin_bp.add_url_rule("/users/<int:user_id>/reactivate", endpoint="reactivate_user",
                      view_func=adm(a.reactivate_user), methods=P)

# Content report management
admin_bp.add_url_rule(
    "/reports",
    endpoint="reports",
    view_func=adm(a.reports)
)
admin_bp.add_url_rule(
    "/reports/<int:report_id>/update",
    endpoint="update_report",
    view_func=adm(a.update_report),
    methods=P
)
