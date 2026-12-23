from datetime import timedelta
from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFProtect, CSRFError
import config
from app.models.database import Database


def create_app():
    app = Flask(__name__)

    app.secret_key = config.SECRET_KEY
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,            # JavaScript cannot read the session cookie
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.USE_HTTPS,  # cookie is only sent over HTTPS
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=config.SESSION_MINUTES),
    )

    CSRFProtect(app)  # every POST form / fetch must carry the CSRF token

    with app.app_context():
        Database.create_tables()

    from app.routes.userroutes import UserRoutes
    user_routes = UserRoutes()
    app.register_blueprint(user_routes.registerBlueprint())

    from app.routes.authroutes import AuthRoutes
    auth_routes = AuthRoutes()
    app.register_blueprint(auth_routes.registerBlueprint())

    from app.routes.accountroutes import AccountRoutes
    account_routes = AccountRoutes()
    app.register_blueprint(account_routes.registerBlueprint())

    from app.routes.privacyroutes import PrivacyRoutes
    privacy_routes = PrivacyRoutes()
    app.register_blueprint(privacy_routes.registerBlueprint())

    @app.context_processor
    def inject_user():
        return {"logged_in": "user_id" in session, "user_name": session.get("user_name")}

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'"
        )
        if config.USE_HTTPS:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if "user_id" in session:
            response.headers["Cache-Control"] = "no-store"  # private pages are not kept in the browser cache
        return response

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", code=404, title="Page not found",
                               message="That page does not exist."), 404

    @app.errorhandler(CSRFError)
    def csrf_failed(error):
        return render_template("error.html", code=400, title="Session expired",
                               message="The security token of this form expired. Go back, refresh the page and try again."), 400

import os

from flask import Flask, render_template, request, session, url_for

from config import Config


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = Config.load_secret_key(app.instance_path)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    from app.models.base_model import close_db
    from app.models.static_assets import StaticAssets
    from app.controllers.admin_controller import csrf_token
    from app.routes.admin_routes import admin_bp
    from app.routes.provider_routes import profile_bp
    from app.routes.auth_routes import user_bp

    from app.routes.booking_routes import booking_bp
    from app.routes.settings_routes import settings_bp

    app.teardown_appcontext(close_db)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(settings_bp)
    app.jinja_env.globals["csrf_token"] = csrf_token

    assets = StaticAssets(app.static_folder)

    def asset_url(filename):
        return url_for('static', filename=filename, v=assets.version(filename))

    app.jinja_env.globals['asset_url'] = asset_url

    @app.after_request
    def prevent_private_page_caching(response):
        # Only explicitly versioned, non-sensitive application assets may be
        # reused by the browser. Never cache private HTML, JSON or uploads.
        if (request.endpoint == 'static' and response.status_code in (200, 304)
                and assets.matches((request.view_args or {}).get('filename'), request.args.get('v'))):
            response.headers['Cache-Control'] = f'private, max-age={assets.MAX_AGE}, immutable'
        elif (response.mimetype == 'text/html' or session.get('user_id')
              or request.endpoint in ('user.login', 'user.logout', 'booking.updates')):
            response.headers['Cache-Control'] = 'no-store'
        return response

    def show_error(error):
        return render_template("errors/error.html", error=error), error.code

    for code in (400, 403, 404, 500):
        app.register_error_handler(code, show_error)

    from app.scheduler import ReminderScheduler
    # US 8.1 Part 7: sends due booking reminders. LSF_REMINDERS=0 turns the checker off.
    app.config.setdefault("REMINDERS_ENABLED", os.getenv("LSF_REMINDERS", "1") == "1")
    app.config.setdefault("REMINDER_INTERVAL_SECONDS", int(os.getenv("LSF_REMINDER_INTERVAL", "60")))
    ReminderScheduler.start_for(app)
    return app
