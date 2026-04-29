from __future__ import annotations

import os
import secrets
from typing import Any

from flask import Flask, has_request_context, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from onelogin.saml2.auth import OneLogin_Saml2_Auth
from onelogin.saml2.settings import OneLogin_Saml2_Settings

from .saml import build_flask_request, build_saml_settings


def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates")
    app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")
    app.config["SAML_BASE_URL"] = os.getenv("SAML_BASE_URL", "https://localhost:5000")
    app.config["APP_SECURITY_MODE"] = os.getenv("APP_SECURITY_MODE", "demo").lower()
    app.config["CLI_CODE_TTL_SECONDS"] = int(os.getenv("CLI_CODE_TTL_SECONDS", "120"))
    app.config["CLI_ALLOWED_REDIRECT_HOSTS"] = {
        host.strip() for host in os.getenv("CLI_ALLOWED_REDIRECT_HOSTS", "127.0.0.1,localhost").split(",") if host.strip()
    }

    _configure_security(app)

    @app.get("/")
    def index() -> str:
        user = session.get("samlUserdata")
        summary = _build_user_summary(user or {}, session.get("samlNameId"))
        dashboard = _build_dashboard(summary)
        saml_story = _build_saml_story(_current_base_url(), user or {}, session.get("samlNameId"))
        animate_flow = bool(session.pop("play_sso_animation", False))
        return render_template(
            "index.html",
            user=user,
            name_id=session.get("samlNameId"),
            summary=summary,
            dashboard=dashboard,
            saml_story=saml_story,
            animate_flow=animate_flow,
        )

    @app.get("/login")
    def login() -> Any:
        auth = _build_auth(request)
        return redirect(auth.login(return_to=_external_url("index"), force_authn=True))

    @app.get("/cli/login")
    def cli_login() -> Any:
        redirect_uri = request.args.get("redirect_uri", "").strip()
        if not _is_allowed_cli_redirect(redirect_uri):
            return render_template(
                "error.html",
                title="Invalid CLI redirect URI",
                details="The CLI redirect URI must point to localhost or 127.0.0.1.",
                reason=redirect_uri or "No redirect URI was supplied.",
            ), 400

        session["cli_redirect_uri"] = redirect_uri
        session["cli_state"] = secrets.token_urlsafe(16)
        auth = _build_auth(request)
        return redirect(auth.login(return_to=_external_url("cli_complete"), force_authn=True))

    @app.post("/saml/acs")
    def acs() -> Any:
        auth = _build_auth(request)
        request_id = session.get("AuthNRequestID")
        auth.process_response(request_id=request_id)
        errors = auth.get_errors()
        if errors:
            return render_template(
                "error.html",
                title="SAML response error",
                details=", ".join(errors),
                reason=auth.get_last_error_reason(),
            ), 400

        if not auth.is_authenticated():
            return render_template(
                "error.html",
                title="Authentication failed",
                details="The identity provider did not authenticate the user.",
                reason="No valid authenticated session was established.",
            ), 401

        relay_state = request.form.get("RelayState")
        completion_token = _login_completion_serializer(app).dumps(
            {
                "attributes": auth.get_attributes(),
                "name_id": auth.get_nameid(),
                "session_index": auth.get_session_index(),
                "relay_state": relay_state or _external_url("index"),
            }
        )
        session.pop("AuthNRequestID", None)
        return redirect(_external_url("login_complete", token=completion_token))

    @app.get("/auth/complete")
    def login_complete() -> Any:
        token = request.args.get("token", "")
        try:
            payload = _login_completion_serializer(app).loads(token, max_age=120)
        except SignatureExpired:
            return render_template(
                "error.html",
                title="Login completion expired",
                details="The sign-in completion token expired before it could be finalized.",
                reason="Try signing in again.",
            ), 400
        except BadSignature:
            return render_template(
                "error.html",
                title="Login completion invalid",
                details="The sign-in completion token could not be validated.",
                reason="Try signing in again.",
            ), 400

        session["samlUserdata"] = payload["attributes"]
        session["samlNameId"] = payload["name_id"]
        session["samlSessionIndex"] = payload["session_index"]
        session["play_sso_animation"] = True

        relay_state = payload.get("relay_state")
        if relay_state and relay_state not in {_external_url("acs"), _external_url("login_complete")}:
            return redirect(relay_state)
        return redirect(url_for("index"))

    @app.get("/cli/complete")
    def cli_complete() -> Any:
        redirect_uri = session.get("cli_redirect_uri")
        cli_state = session.get("cli_state")
        summary = _build_user_summary(session.get("samlUserdata", {}), session.get("samlNameId"))
        if not redirect_uri or not cli_state or not summary:
            return render_template(
                "error.html",
                title="CLI SSO state missing",
                details="No CLI redirect target or authenticated user was present in the session.",
                reason="Start the flow again from the CLI.",
            ), 400

        code = _cli_serializer(app).dumps(
            {
                "state": cli_state,
                "summary": summary,
            }
        )
        session.pop("cli_redirect_uri", None)
        session.pop("cli_state", None)
        return redirect(f"{redirect_uri}?code={code}")

    @app.post("/api/cli/exchange")
    def cli_exchange() -> Any:
        code = request.form.get("code", "")
        try:
            payload = _cli_serializer(app).loads(code, max_age=app.config["CLI_CODE_TTL_SECONDS"])
        except SignatureExpired:
            return {"error": "expired_code"}, 400
        except BadSignature:
            return {"error": "invalid_code"}, 400

        return {
            "email": payload["summary"]["email"],
            "display_name": payload["summary"]["display_name"],
            "groups": payload["summary"]["groups"],
            "roles": payload["summary"]["roles"],
            "access_rights": payload["summary"]["access_rights"],
            "state": payload["state"],
        }

    @app.get("/logout")
    def logout() -> Any:
        session.clear()
        return redirect(url_for("logged_out"))

    @app.get("/logged-out")
    def logged_out() -> str:
        return render_template("logged_out.html")

    @app.get("/metadata")
    def metadata() -> Any:
        saml_settings = OneLogin_Saml2_Settings(
            settings=build_saml_settings(_current_base_url()),
            custom_base_path=None,
        )
        metadata = saml_settings.get_sp_metadata()
        errors = saml_settings.validate_metadata(metadata)
        if errors:
            return render_template(
                "error.html",
                title="Metadata validation error",
                details=", ".join(errors),
                reason="Generated SP metadata did not validate.",
            ), 500
        return app.response_class(metadata, mimetype="text/xml")

    return app


def _build_auth(flask_request: Any) -> OneLogin_Saml2_Auth:
    auth = OneLogin_Saml2_Auth(
        build_flask_request(flask_request),
        old_settings=build_saml_settings(_current_base_url()),
    )
    session["AuthNRequestID"] = auth.get_last_request_id()
    return auth


def _current_base_url() -> str:
    if has_request_context():
        return request.host_url.rstrip("/")
    return os.getenv("SAML_BASE_URL", "https://localhost:5000")


def _external_url(endpoint: str, **values: Any) -> str:
    return url_for(endpoint, _external=True, _scheme=request.scheme, **values)


def _first(values: list[str] | None, default: str = "Not provided") -> str:
    if values:
        return values[0]
    return default


def _build_user_summary(attributes: dict[str, list[str]], name_id: str | None) -> dict[str, Any] | None:
    if not attributes and not name_id:
        return None

    groups = attributes.get("groups", [])
    roles = attributes.get("roles", [])
    access_rights = []
    highlights = []

    if "engineering" in groups:
        access_rights.append("Engineering dashboard")
        highlights.append("Active engineering project access")
    if "finance" in groups:
        access_rights.append("Finance reports")
        highlights.append("Budget and spend visibility")
    if "admin" in roles:
        access_rights.append("Admin console")
        highlights.append("Privileged administration")
    if "manager" in roles or "leadership" in groups:
        access_rights.append("Team planning workspace")
        access_rights.append("Manager approvals queue")
        highlights.append("People management tools")
    if not access_rights:
        access_rights.append("Standard self-service access")
    if not highlights:
        highlights.append("Standard employee workspace")

    return {
        "email": _first(attributes.get("email"), name_id or "Not provided"),
        "display_name": _first(attributes.get("displayName")),
        "uid": _first(attributes.get("uid")),
        "persona": _first(attributes.get("persona")),
        "title": _first(attributes.get("title")),
        "department": _first(attributes.get("department")),
        "location": _first(attributes.get("location")),
        "employee_type": _first(attributes.get("employeeType")),
        "manager": _first(attributes.get("manager")),
        "groups": groups,
        "roles": roles,
        "access_rights": access_rights,
        "highlights": highlights,
    }


def _build_dashboard(summary: dict[str, Any] | None) -> dict[str, Any] | None:
    if not summary:
        return None

    roles = set(summary["roles"])
    groups = set(summary["groups"])
    uid = summary.get("uid")

    if "manager" in roles or "leadership" in groups or uid == "alicemanager" or summary.get("persona") == "Manager":
        return {
            "persona": "manager",
            "headline": "Manager workspace: team planning, approvals, and leadership metrics",
            "theme_class": "theme-manager",
            "hero_title": "Alice Manager's leadership console",
            "hero_copy": "You are seeing manager-only content driven by SAML roles and group membership from the IdP.",
            "primary_card_title": "Team snapshot",
            "primary_card_items": [
                "8 direct reports across Platform Engineering",
                "2 promotion packets awaiting review this week",
                "Quarterly budget is 92% on track",
            ],
            "secondary_card_title": "Manager actions",
            "secondary_card_items": [
                "Approve contractor extension for API migration squad",
                "Review headcount request for Staff SRE opening",
                "Finalize Q3 goals with Priya and Jordan",
            ],
            "spotlight_title": "Leadership-only access",
            "spotlight_items": [
                "Manager approvals queue",
                "Team planning workspace",
                "Department capacity dashboard",
                "Leadership KPI rollup",
            ],
        }

    return {
        "persona": "developer",
        "headline": "Developer workspace: projects, deployments, and engineering tools",
        "theme_class": "theme-developer",
        "hero_title": "Alice Example's engineering workspace",
        "hero_copy": "You are seeing developer-focused content driven by SAML attributes coming from the IdP.",
        "primary_card_title": "Current sprint",
        "primary_card_items": [
            "Ship SAML attribute mapper for internal apps",
            "Finish audit logging for admin actions",
            "Prepare Friday deploy checklist for identity services",
        ],
        "secondary_card_title": "Developer actions",
        "secondary_card_items": [
            "3 pull requests need review",
            "1 staging deploy scheduled for 4:30 PM",
            "Finance report access granted for cost-analysis feature work",
        ],
        "spotlight_title": "Engineer access",
        "spotlight_items": [
            "Engineering dashboard",
            "Admin console",
            "Finance reports",
            "Project delivery board",
        ],
    }


def _configure_security(app: Flask) -> None:
    mode = app.config["APP_SECURITY_MODE"]
    if mode not in {"demo", "hardened"}:
        raise ValueError("APP_SECURITY_MODE must be either 'demo' or 'hardened'.")

    if mode == "hardened" and app.config["SECRET_KEY"] == "dev-secret-change-me":
        raise ValueError("Set FLASK_SECRET_KEY before running in hardened mode.")

    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="None",
        SESSION_COOKIE_SECURE=True,
    )


def _build_saml_story(
    base_url: str,
    attributes: dict[str, list[str]],
    name_id: str | None,
) -> dict[str, Any]:
    settings = build_saml_settings(base_url)
    sp = settings["sp"]
    idp = settings["idp"]
    security = settings["security"]

    observed_attributes = attributes or _demo_attribute_example()
    observed_name_id = name_id or _first(observed_attributes.get("email"), "alice@example.com")
    session_projection = {
        "samlNameId": observed_name_id,
        "samlSessionIndex": "session-index-from-idp",
        "samlUserdata": observed_attributes,
    }

    return {
        "actors": [
            {
                "name": "Browser",
                "kind": "browser",
                "detail": "Follows redirects, submits forms, and carries cookies between the SP and IdP.",
            },
            {
                "name": "Flask SP",
                "kind": "sp",
                "detail": "Creates the AuthnRequest, validates the SAMLResponse, and turns assertion data into an app session.",
            },
            {
                "name": "SimpleSAMLphp IdP",
                "kind": "idp",
                "detail": "Authenticates the user and issues the signed SAML assertion back to the SP.",
            },
        ],
        "settings": {
            "sp_entity_id": sp["entityId"],
            "acs_url": sp["assertionConsumerService"]["url"],
            "logout_url": sp["singleLogoutService"]["url"],
            "idp_entity_id": idp["entityId"],
            "idp_sso_url": idp["singleSignOnService"]["url"],
            "idp_slo_url": idp["singleLogoutService"]["url"],
            "name_id_format": sp["NameIDFormat"],
            "want_assertions_signed": security["wantAssertionsSigned"],
            "want_messages_signed": security["wantMessagesSigned"],
        },
        "sequence_steps": [
            {
                "number": "1",
                "title": "Browser requests the app",
                "from": "Browser",
                "to": "Flask SP",
                "endpoint": "GET /",
                "transport": "HTTPS",
                "purpose": "The user lands on the application and has no local SP session yet.",
                "payload": {
                    "request": {
                        "method": "GET",
                        "path": "/",
                        "cookies": "No authenticated Flask session yet",
                    },
                    "response": {
                        "status": 200,
                        "body": "Signed-out landing page with a Sign in with SAML button",
                    },
                },
            },
            {
                "number": "2",
                "title": "SP starts SAML login",
                "from": "Browser",
                "to": "Flask SP",
                "endpoint": "GET /login",
                "transport": "HTTPS",
                "purpose": "The browser asks the SP to start federated login.",
                "payload": {
                    "request": {
                        "method": "GET",
                        "path": "/login",
                    },
                    "sp_work": {
                        "creates": "SAML AuthnRequest",
                        "tracks": "AuthNRequestID in the Flask session for InResponseTo validation",
                        "builds_redirect_to": idp["singleSignOnService"]["url"],
                    },
                    "response": {
                        "status": 302,
                        "location": f"{idp['singleSignOnService']['url']}?SAMLRequest=...&RelayState={base_url}/",
                    },
                },
            },
            {
                "number": "3",
                "title": "Browser reaches the IdP",
                "from": "Browser",
                "to": "SimpleSAMLphp IdP",
                "endpoint": "GET IdP SSO URL",
                "transport": "HTTPS",
                "purpose": "The browser delivers the AuthnRequest to the IdP.",
                "payload": {
                    "request": {
                        "query_params": {
                            "SAMLRequest": "Deflated and Base64-encoded AuthnRequest XML",
                            "RelayState": f"{base_url}/",
                        },
                    },
                    "idp_work": {
                        "checks": [
                            "Which SP is requesting login",
                            "Whether the user already has an IdP session",
                        ],
                    },
                    "response": {
                        "body": "IdP login screen for demo credentials",
                    },
                },
            },
            {
                "number": "4",
                "title": "User authenticates at the IdP",
                "from": "Browser",
                "to": "SimpleSAMLphp IdP",
                "endpoint": "POST IdP login form",
                "transport": "HTTPS",
                "purpose": "The user proves identity directly to the IdP, not to the SP.",
                "payload": {
                    "request": {
                        "form_fields": {
                            "username": "alice or alicemanager",
                            "password": "password",
                        },
                    },
                    "idp_work": {
                        "loads_identity_attributes": _demo_attribute_example(),
                    },
                },
            },
            {
                "number": "5",
                "title": "IdP posts the SAMLResponse to the SP",
                "from": "SimpleSAMLphp IdP",
                "to": "Browser -> Flask SP",
                "endpoint": f"POST {sp['assertionConsumerService']['url']}",
                "transport": "HTTPS form POST",
                "purpose": "The IdP returns the assertion to the SP via the browser.",
                "payload": {
                    "form_fields": {
                        "SAMLResponse": {
                            "Issuer": idp["entityId"],
                            "NameID": observed_name_id,
                            "Audience": sp["entityId"],
                            "Recipient": sp["assertionConsumerService"]["url"],
                            "Attributes": observed_attributes,
                        },
                        "RelayState": f"{base_url}/",
                    },
                },
            },
            {
                "number": "6",
                "title": "SP validates and extracts identity",
                "from": "Flask SP",
                "to": "Flask SP",
                "endpoint": "POST /saml/acs",
                "transport": "Local backend processing",
                "purpose": "The SP verifies that the assertion is meant for this app and can be trusted.",
                "payload": {
                    "validation_checks": [
                        "Match InResponseTo against AuthNRequestID",
                        "Check issuer against configured IdP entity ID",
                        "Check audience and recipient against SP metadata",
                        "Validate XML and signature requirements",
                    ],
                    "extracted_data": {
                        "name_id": observed_name_id,
                        "session_index": "session-index-from-idp",
                        "attributes": observed_attributes,
                    },
                    "response": {
                        "status": 302,
                        "location": "GET /auth/complete?token=...",
                    },
                },
            },
            {
                "number": "7",
                "title": "SP finalizes the app session",
                "from": "Browser",
                "to": "Flask SP",
                "endpoint": "GET /auth/complete",
                "transport": "HTTPS",
                "purpose": "The SP converts validated SAML data into its own application session.",
                "payload": {
                    "session_written": session_projection,
                    "response": {
                        "status": 302,
                        "location": "GET /",
                        "set_cookie": "Flask session cookie",
                    },
                },
            },
            {
                "number": "8",
                "title": "App renders authorization-aware UI",
                "from": "Browser",
                "to": "Flask SP",
                "endpoint": "GET /",
                "transport": "HTTPS",
                "purpose": "The app uses SAML attributes to customize what the user can see.",
                "payload": {
                    "inputs_used": {
                        "groups": observed_attributes.get("groups", []),
                        "roles": observed_attributes.get("roles", []),
                        "persona": observed_attributes.get("persona", []),
                    },
                    "outputs": {
                        "dashboard_variant": "Developer or Manager",
                        "app_access": _build_user_summary(observed_attributes, observed_name_id)["access_rights"],
                    },
                },
            },
        ],
        "pipeline_stages": [
            {
                "name": "Discover resource",
                "owner": "Browser -> SP",
                "status": "complete" if attributes else "ready",
                "summary": "User reaches the app and sees the protected entry point.",
            },
            {
                "name": "Create AuthnRequest",
                "owner": "SP",
                "status": "complete" if attributes else "ready",
                "summary": "Flask builds a SAML login request and remembers the request ID.",
            },
            {
                "name": "Redirect to IdP",
                "owner": "Browser",
                "status": "complete" if attributes else "ready",
                "summary": "The browser carries SAMLRequest and RelayState to the IdP SSO endpoint.",
            },
            {
                "name": "Authenticate user",
                "owner": "IdP",
                "status": "complete" if attributes else "waiting",
                "summary": "SimpleSAMLphp checks credentials and loads the user's identity attributes.",
            },
            {
                "name": "Issue SAMLResponse",
                "owner": "IdP",
                "status": "complete" if attributes else "waiting",
                "summary": "The IdP signs and posts the assertion back to the SP ACS endpoint.",
            },
            {
                "name": "Validate assertion",
                "owner": "SP",
                "status": "complete" if attributes else "waiting",
                "summary": "Flask validates issuer, audience, recipient, and request correlation.",
            },
            {
                "name": "Materialize app session",
                "owner": "SP",
                "status": "complete" if attributes else "waiting",
                "summary": "The SP writes NameID, session index, and attributes into the Flask session.",
            },
            {
                "name": "Authorize UI",
                "owner": "SP -> Browser",
                "status": "complete" if attributes else "waiting",
                "summary": "The app maps SAML attributes to dashboard sections and access-right tiles.",
            },
        ],
        "attribute_cards": [
            {
                "label": key,
                "values": values,
                "explanation": _attribute_explanation(key),
            }
            for key, values in observed_attributes.items()
        ],
        "session_projection": session_projection,
        "signed_in": bool(attributes),
    }


def _demo_attribute_example() -> dict[str, list[str]]:
    return {
        "uid": ["alice"],
        "email": ["alice@example.com"],
        "displayName": ["Alice Example"],
        "persona": ["Developer"],
        "title": ["Senior Developer"],
        "department": ["Platform Engineering"],
        "location": ["Austin, TX"],
        "employeeType": ["Individual Contributor"],
        "manager": ["Priya Shah"],
        "groups": ["engineering", "finance"],
        "roles": ["admin"],
    }


def _attribute_explanation(name: str) -> str:
    explanations = {
        "uid": "Stable internal identifier for the subject.",
        "email": "Primary user identifier shown throughout the app.",
        "displayName": "Friendly label used in the signed-in header and dashboard.",
        "persona": "High-level persona used to tune the UI narrative.",
        "title": "Job title shown in the profile snapshot.",
        "department": "Business unit used for profile context.",
        "location": "Office or region associated with the user.",
        "employeeType": "Employment classification shown as a user tag.",
        "manager": "Manager relationship exposed by the IdP.",
        "groups": "Team or directory memberships used for authorization decisions.",
        "roles": "Application-facing entitlements such as admin or manager.",
    }
    return explanations.get(name, "Attribute received from the SAML assertion.")


def _cli_serializer(app: Flask) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="cli-sso")


def _login_completion_serializer(app: Flask) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="login-complete")


def _is_allowed_cli_redirect(redirect_uri: str) -> bool:
    from urllib.parse import urlparse

    if not redirect_uri:
        return False
    parsed = urlparse(redirect_uri)
    return parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}
