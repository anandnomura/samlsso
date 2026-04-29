from __future__ import annotations

import requests
from bs4 import BeautifulSoup


def main() -> None:
    session = requests.Session()
    response = session.get("https://localhost:5000/login", allow_redirects=True, verify=False, timeout=20)
    login_form = BeautifulSoup(response.text, "html.parser").find("form")
    if login_form is None:
        raise SystemExit("Could not find the IdP login form.")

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
        raise SystemExit("Could not find the IdP POST-back form.")

    acs_fields = {
        field.get("name"): field.get("value", "")
        for field in acs_form.find_all("input")
        if field.get("name")
    }
    final_response = session.post(
        acs_form.get("action"),
        data=acs_fields,
        allow_redirects=True,
        verify=False,
        timeout=20,
    )

    body = final_response.text
    required_markers = [
        "alice@example.com",
        "Engineering dashboard",
        "Finance reports",
        "Admin console",
    ]
    missing = [marker for marker in required_markers if marker not in body]
    if missing:
        raise SystemExit(f"SSO verification failed. Missing markers: {missing}")

    print("SSO verification succeeded.")


if __name__ == "__main__":
    main()
