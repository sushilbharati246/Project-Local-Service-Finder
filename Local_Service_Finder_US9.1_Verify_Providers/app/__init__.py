from flask import Flask
from flask_wtf.csrf import CSRFProtect
import config
from app.models.database import Database
from app.routes.authroutes import AuthRoutes
from app.routes.userroutes import UserRoutes
from app.routes.adminroutes import AdminRoutes

def create_app():
    app = Flask(__name__)
    app.config.from_object(config)
    CSRFProtect(app)
    app.teardown_appcontext(Database.close_request)
    for routes in (AuthRoutes(), UserRoutes(), AdminRoutes()):
        app.register_blueprint(routes.registerBlueprint())
    return app
