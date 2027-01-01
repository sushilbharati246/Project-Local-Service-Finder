from flask import Blueprint
﻿from flask import Blueprint

from app.controllers.provider_controller import ProviderController
from app.controllers.report_controller import ReportController
from app.controllers.auth_controller import login_required

c = ProviderController()
r = ReportController()

profile_bp = Blueprint("profile", __name__)

profile_bp.add_url_rule(
    "/providers",
    endpoint="provider_list",
    view_func=c.provider_list
)

profile_bp.add_url_rule(
    "/providers/suggestions",
    endpoint="provider_suggestions",
    view_func=c.provider_suggestions,
    methods=["GET"]
)

profile_bp.add_url_rule(
    "/providers/nearby-search",
    endpoint="nearby_page",
    view_func=c.nearby_page
)

profile_bp.add_url_rule(
    "/providers/nearby",
    endpoint="nearby_providers",
    view_func=c.nearby_providers
)

profile_bp.add_url_rule(
    "/provider/<int:provider_id>",
    endpoint="provider_profile",
    view_func=c.provider_profile
)

profile_bp.add_url_rule(
    "/provider/media/<int:media_id>",
    endpoint="media",
    view_func=c.media
)
)

profile_bp.add_url_rule(
    "/report",
    endpoint="submit_report",
    view_func=login_required()(r.submit),
    methods=["POST"]
)
