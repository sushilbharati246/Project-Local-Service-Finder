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

    app.register_blueprint(main)
    app.register_blueprint(auth)

    return app