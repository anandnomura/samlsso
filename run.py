from src.sso_demo import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        use_reloader=False,
        ssl_context=("certs/app.crt", "certs/app.key"),
    )
