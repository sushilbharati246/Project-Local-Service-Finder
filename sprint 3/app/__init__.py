
from flask import Flask
from dotenv import load_dotenv
import os


def create_app():
    load_dotenv()

    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.getenv(
        "SECRET_KEY", "development-key"
    )

    from app.routes.main_routes import main
    from app.routes.auth_routes import auth
    from app.routes.provider_routes import provider
    from app.routes.message_routes import message
    from app.routes.booking_routes import booking

    app.register_blueprint(main)
    app.register_blueprint(auth)
    app.register_blueprint(provider)
    app.register_blueprint(message)
    app.register_blueprint(booking)

    return app
