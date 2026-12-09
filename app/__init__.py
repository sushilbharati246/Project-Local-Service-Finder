import os

from flask import Flask, render_template

from config import Config


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    from app.models.base_model import close_db
    from app.controllers.admin_controller import csrf_token
    from app.routes.admin_routes import admin_bp
    from app.routes.provider_routes import profile_bp
    from app.routes.auth_routes import user_bp

    app.teardown_appcontext(close_db)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(profile_bp)
    app.jinja_env.globals["csrf_token"] = csrf_token
    def show_error(error):
        return render_template("errors/error.html", error=error), error.code

    for code in (400, 403, 404, 500):
        app.register_error_handler(code, show_error)
    return app
