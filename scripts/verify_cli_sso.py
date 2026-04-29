from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup


def main() -> None:
    session = requests.Session()
    response = session.get(
        "https://localhost:5000/cli/login?redirect_uri=http://127.0.0.1:8400/callback",
        allow_redirects=True,
        verify=False,
        timeout=20,
    )
    login_form = BeautifulSoup(response.text, "html.parser").find("form")
    if login_form is None:
        raise SystemExit("Could not find the IdP login form for CLI flow.")

    login_fields = {
        field.get("name"): field.get("value", "")
        for field in login_form.find_all("input")
        if field.get("name")
    }
    login_fields["username"] = "alice"
    login_fields["password"] = "password"

    idp_response = session.post(
        requests.compat.urljoin(response.url, login_form.get("action")),
        data=login_fields,
        allow_redirects=True,
        verify=False,
        timeout=20,
    )
    acs_form = BeautifulSoup(idp_response.text, "html.parser").find("form")
    if acs_form is None:
        raise SystemExit("Could not find the IdP POST-back form for CLI flow.")

    acs_fields = {
        field.get("name"): field.get("value", "")
        for field in acs_form.find_all("input")
        if field.get("name")
    }
    acs_response = session.post(
        acs_form.get("action"),
        data=acs_fields,
        allow_redirects=False,
        verify=False,
        timeout=20,
    )
    login_complete_response = session.get(
        acs_response.headers["Location"],
        allow_redirects=False,
        verify=False,
        timeout=20,
    )
    cli_complete_response = session.get(
        login_complete_response.headers["Location"],
        allow_redirects=False,
        verify=False,
        timeout=20,
    )

    redirect_location = cli_complete_response.headers.get("Location", "")
    code = parse_qs(urlparse(redirect_location).query).get("code", [""])[0]
    if not code:
        raise SystemExit("CLI flow did not return an authorization code.")

    exchange = requests.post(
        "https://localhost:5000/api/cli/exchange",
        data={"code": code},
        verify=False,
        timeout=20,
    )
    exchange.raise_for_status()
    payload = exchange.json()

    if payload.get("email") != "alice@example.com":
        raise SystemExit(f"Unexpected CLI email payload: {payload}")
    if "Admin console" not in payload.get("access_rights", []):
        raise SystemExit(f"Unexpected CLI access rights payload: {payload}")

    print("CLI SSO verification succeeded.")


if __name__ == "__main__":
    main()
