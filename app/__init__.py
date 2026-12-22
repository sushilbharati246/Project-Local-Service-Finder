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
        Database.seed_if_empty()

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

    from app.routes.searchroutes import SearchRoutes
    search_routes = SearchRoutes()
    app.register_blueprint(search_routes.registerBlueprint())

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

    return app
