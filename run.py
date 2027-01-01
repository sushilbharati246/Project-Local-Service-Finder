from app import create_app

app = create_app()

if __name__ == '__main__':
    # HTTPS: "adhoc" makes a temporary self-signed certificate (needs the cryptography package).
    # The browser will warn about it once - choose "Advanced > Continue". Set USE_HTTPS = False in config.py to use plain HTTP.
    app.run(debug=True, ssl_context='adhoc' if config.USE_HTTPS else None)
if __name__ == "__main__":
    app.run()
