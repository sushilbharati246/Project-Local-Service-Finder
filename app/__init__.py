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
