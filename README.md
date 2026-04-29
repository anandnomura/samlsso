# Local SAML SSO Demo

This repo is a local SAML 2.0 demo with:

- a Flask Service Provider over local HTTPS
- a Dockerized SimpleSAMLphp Identity Provider
- a browser flow visualizer
- a browser-assisted CLI SSO sample

## Recommended Demo Flow

For a fresh checkout on Windows PowerShell, use the lifecycle script:

```powershell
.\demo.ps1 start -OpenBrowser
```

That start command does the full local bootstrap automatically:

- creates `.venv` if it does not exist
- upgrades `pip`
- installs Python dependencies from `pyproject.toml`
- generates local app and IdP certs if they are missing
- starts the local IdP with Docker
- starts the Flask app over HTTPS
- waits for the demo to become reachable
- optionally opens the browser

Other lifecycle commands:

```powershell
.\demo.ps1 status
.\demo.ps1 stop
.\demo.ps1 destroy
```

`destroy` is the clean-reset path. It stops the Flask app, tears down the Dockerized IdP, and removes generated local runtime artifacts including:

- `.venv`
- generated certs and private keys
- logs
- PID files
- caches
- editable package metadata

Then sign in with:

- `alice` / `password`
- `alicemanager` / `password`

## Fresh Clone Expectations

Generated local secrets are intentionally not part of source control.

On a clean checkout:

- `certs/app.crt` and `certs/app.key` are generated locally
- `idp/cert/server.crt` and `idp/cert/server.pem` are generated locally
- those files stay in the repo directory so the demo can use them
- those files are excluded from git by `.gitignore`

No private key material is embedded in tracked XML, PHP config, or Python config.
The tracked SAML and SimpleSAMLphp metadata only reference local filenames such as `server.pem` and `server.crt`.

## Manual Commands

If you want the lower-level commands, use [dev.ps1](/abs/path/c:/Users/User/Downloads/ssodemo/dev.ps1) and [run-demo.ps1](/abs/path/c:/Users/User/Downloads/ssodemo/run-demo.ps1).

Common commands:

```powershell
.\dev.ps1 setup
.\dev.ps1 cert
.\dev.ps1 app-cert
.\dev.ps1 idp-up
.\dev.ps1 app
.\dev.ps1 test
.\dev.ps1 verify-web
.\dev.ps1 verify-cli
.\dev.ps1 verify-all
.\dev.ps1 idp-down
```

`dev.ps1` now auto-creates `.venv` and auto-installs dependencies when needed for Python-backed tasks.

## Local URLs

App:

- `https://127.0.0.1:5000`
- `https://localhost:5000`

IdP:

- `https://localhost:8080/simplesaml/`

Use one app host consistently during a single login flow. Do not start on `localhost` and finish on `127.0.0.1`, or vice versa.

## Certificates

The local certificate generators now produce host-valid development certs for:

- `localhost`
- `127.0.0.1`

The app generator is [scripts/generate_app_cert.py](/abs/path/c:/Users/User/Downloads/ssodemo/scripts/generate_app_cert.py).
The IdP generator is [scripts/generate_idp_cert.py](/abs/path/c:/Users/User/Downloads/ssodemo/scripts/generate_idp_cert.py).

If you delete the generated certs, the helper scripts will recreate them.

## Verification

Unit tests:

```powershell
.\dev.ps1 test
```

Live browser verification:

```powershell
.\dev.ps1 verify-web
```

Live CLI verification:

```powershell
.\dev.ps1 verify-cli
```

Everything:

```powershell
.\dev.ps1 verify-all
```

## Project Files

- [run-demo.ps1](/abs/path/c:/Users/User/Downloads/ssodemo/run-demo.ps1)
- [demo.ps1](/abs/path/c:/Users/User/Downloads/ssodemo/demo.ps1)
- [dev.ps1](/abs/path/c:/Users/User/Downloads/ssodemo/dev.ps1)
- [run.py](/abs/path/c:/Users/User/Downloads/ssodemo/run.py)
- [src/sso_demo/app.py](/abs/path/c:/Users/User/Downloads/ssodemo/src/sso_demo/app.py)
- [src/sso_demo/saml.py](/abs/path/c:/Users/User/Downloads/ssodemo/src/sso_demo/saml.py)
- [docker-compose.yml](/abs/path/c:/Users/User/Downloads/ssodemo/docker-compose.yml)
- [idp/config/authsources.php](/abs/path/c:/Users/User/Downloads/ssodemo/idp/config/authsources.php)
- [idp/config/config-override.php](/abs/path/c:/Users/User/Downloads/ssodemo/idp/config/config-override.php)
- [idp/metadata/saml20-idp-hosted.php](/abs/path/c:/Users/User/Downloads/ssodemo/idp/metadata/saml20-idp-hosted.php)
- [idp/metadata/saml20-sp-remote.php](/abs/path/c:/Users/User/Downloads/ssodemo/idp/metadata/saml20-sp-remote.php)

## Stop Everything

Stop the Flask app with `Ctrl+C` if it is running in the foreground.

Stop the IdP container:

```powershell
.\dev.ps1 idp-down
```
