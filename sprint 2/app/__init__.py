
from flask import Flask
from dotenv import load_dotenv
import os


def create_app():

    # Load the Sprint 2 .env file
    base_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..")
    )

    env_path = os.path.join(base_dir, ".env")
    load_dotenv(env_path, override=True)

    app = Flask(__name__)

    app.config["SECRET_KEY"] = os.getenv(
        "SECRET_KEY", "development-key"
    )

    # Import blueprints
    from app.routes.main_routes import main
    from app.routes.auth_routes import auth
    from app.routes.provider_routes import provider
    from app.routes.message_routes import message

    # Register blueprints
    app.register_blueprint(main)
    app.register_blueprint(auth)
    app.register_blueprint(provider)
    app.register_blueprint(message)

    return app
