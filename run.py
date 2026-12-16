import config
from app import create_app

app = create_app()

if __name__ == '__main__':
    # HTTPS: "adhoc" makes a temporary self-signed certifihttps://github.com/sushilbharati246/Project-Local-Service-Finder/pull/1/conflict?name=run.py&base_oid=c5b7814377272a9e18a48a60f5d849a8d4200bfa&head_oid=fe05d461e764114a13de9db08e9d8bf8782824accate (needs the cryptography package).
    # The browser will warn about it once - choose "Advanced > Continue". Set USE_HTTPS = False in config.py to use plain HTTP.
    app.run(debug=True, ssl_context='adhoc' if config.USE_HTTPS else None)
if __name__ == "__main__":
    app.run()
