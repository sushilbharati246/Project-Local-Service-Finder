from flask import Blueprint

main = Blueprint("main", __name__)


@main.route("/")
def home():
    return "<h1>Local Service Finder</h1><p>Welcome to our platform!</p>"