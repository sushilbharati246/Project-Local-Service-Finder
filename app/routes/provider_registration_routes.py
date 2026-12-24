from flask import Blueprint
from app.controllers.provider_registration_controller import ProviderRegistrationController

c = ProviderRegistrationController()
provider_profile_bp = Blueprint("provider_profile", __name__)

provider_profile_bp.add_url_rule(
    "/provider/register", endpoint="register", view_func=c.register, methods=["GET", "POST"])
provider_profile_bp.add_url_rule(
    "/provider/profile/edit", endpoint="edit", view_func=c.edit, methods=["GET", "POST"])
