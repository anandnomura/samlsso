from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def build_flask_request(request: Any) -> dict[str, Any]:
    return {
        "https": "on" if request.scheme == "https" else "off",
        "http_host": request.host,
        "server_port": request.environ.get("SERVER_PORT"),
        "script_name": request.path,
        "get_data": request.args.copy(),
        "post_data": request.form.copy(),
        "query_string": request.query_string,
    }


def build_saml_settings(base_url: str) -> dict[str, Any]:
    x509cert = _resolve_idp_certificate()
    idp_entity_id = os.getenv("SAML_IDP_ENTITY_ID", "__DYNAMIC:1__")
    idp_sso_url = os.getenv("SAML_IDP_SSO_URL", "https://localhost:8080/simplesaml/saml2/idp/SSOService.php")
    idp_slo_url = os.getenv("SAML_IDP_SLO_URL", "https://localhost:8080/simplesaml/saml2/idp/SingleLogoutService.php")
    name_id_format = os.getenv("SAML_NAME_ID_FORMAT", "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress")
    want_assertions_signed = _env_bool("SAML_WANT_ASSERTIONS_SIGNED", False)
    want_messages_signed = _env_bool("SAML_WANT_MESSAGES_SIGNED", False)
    requested_authn_context = _env_bool("SAML_REQUESTED_AUTHN_CONTEXT", False)

    return {
        "strict": True,
        "debug": True,
        "sp": {
            "entityId": f"{base_url}/metadata",
            "assertionConsumerService": {
                "url": f"{base_url}/saml/acs",
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST",
            },
            "singleLogoutService": {
                "url": f"{base_url}/logout",
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
            },
            "NameIDFormat": name_id_format,
            "x509cert": "",
            "privateKey": "",
        },
        "idp": {
            "entityId": idp_entity_id,
            "singleSignOnService": {
                "url": idp_sso_url,
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
            },
            "singleLogoutService": {
                "url": idp_slo_url,
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
            },
            "x509cert": x509cert,
        },
        "security": {
            "nameIdEncrypted": False,
            "authnRequestsSigned": False,
            "logoutRequestSigned": False,
            "logoutResponseSigned": False,
            "signMetadata": False,
            "wantMessagesSigned": want_messages_signed,
            "wantAssertionsSigned": want_assertions_signed,
            "wantAssertionsEncrypted": False,
            "wantNameId": True,
            "wantNameIdEncrypted": False,
            "requestedAuthnContext": requested_authn_context,
            "wantXMLValidation": True,
        },
    }


def _resolve_idp_certificate() -> str:
    inline_cert = os.getenv("SAML_IDP_X509CERT", "").strip()
    if inline_cert:
        return _normalize_cert(inline_cert)

    configured_path = os.getenv("SAML_IDP_X509CERT_PATH", "").strip()
    if configured_path:
        path = Path(configured_path)
        if path.exists():
            return _normalize_cert(path.read_text(encoding="utf-8"))

    default_path = Path(__file__).resolve().parents[2] / "idp" / "cert" / "server.crt"
    if default_path.exists():
        return _normalize_cert(default_path.read_text(encoding="utf-8"))

    return ""


def _normalize_cert(cert_text: str) -> str:
    return "".join(
        line.strip()
        for line in cert_text.splitlines()
        if "BEGIN CERTIFICATE" not in line and "END CERTIFICATE" not in line and line.strip()
    )


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}
