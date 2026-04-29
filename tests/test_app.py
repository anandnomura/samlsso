from src.sso_demo import create_app


def test_index_page_loads() -> None:
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert b"react-root" in response.data
    assert b"saml-bootstrap" in response.data
    assert b'"user": null' in response.data
    assert b'"animate_flow": false' in response.data


def test_metadata_endpoint_returns_xml() -> None:
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        response = client.get("/metadata")

    assert response.status_code == 200
    assert response.mimetype == "text/xml"
    assert b"EntityDescriptor" in response.data


def test_signed_in_view_shows_email_and_access_rights() -> None:
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["samlNameId"] = "alice@example.com"
            session["samlUserdata"] = {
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

        response = client.get("/")

    assert response.status_code == 200
    assert b"alice@example.com" in response.data
    assert b"Engineering dashboard" in response.data
    assert b"Admin console" in response.data
    assert b"Senior Developer" in response.data
    assert b"Platform Engineering" in response.data
    assert b"Developer" in response.data
    assert b"Alice Example\\u0027s engineering workspace" in response.data
    assert b'"animate_flow": false' in response.data


def test_cli_exchange_returns_user_summary() -> None:
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["samlNameId"] = "alice@example.com"
            session["samlUserdata"] = {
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
            session["cli_redirect_uri"] = "http://127.0.0.1:8400/callback"
            session["cli_state"] = "test-state"

        complete = client.get("/cli/complete")

        assert complete.status_code == 302
        location = complete.headers["Location"]
        assert "code=" in location
        code = location.split("code=", 1)[1]

        exchange = client.post("/api/cli/exchange", data={"code": code})

    payload = exchange.get_json()
    assert exchange.status_code == 200
    assert payload["email"] == "alice@example.com"
    assert "Engineering dashboard" in payload["access_rights"]


def test_manager_profile_gets_manager_access_rights() -> None:
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["samlNameId"] = "alicemanager@example.com"
            session["samlUserdata"] = {
                "email": ["alicemanager@example.com"],
                "displayName": ["Alice Manager"],
                "persona": ["Manager"],
                "title": ["Engineering Manager"],
                "department": ["Platform Engineering"],
                "location": ["Chicago, IL"],
                "employeeType": ["People Manager"],
                "manager": ["Jordan Lee"],
                "groups": ["engineering", "leadership"],
                "roles": ["manager"],
            }

        response = client.get("/")

    assert response.status_code == 200
    assert b"Alice Manager" in response.data
    assert b"Engineering Manager" in response.data
    assert b"Manager" in response.data
    assert b"Logout" in response.data
    assert b"Manager approvals queue" in response.data
    assert b"Alice Manager\\u0027s leadership console" in response.data


def test_logout_clears_session_and_redirects_to_signed_out_page() -> None:
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        with client.session_transaction() as session:
            session["samlNameId"] = "alice@example.com"
            session["samlUserdata"] = {
                "email": ["alice@example.com"],
                "displayName": ["Alice Example"],
            }

        response = client.get("/logout", follow_redirects=True)

        with client.session_transaction() as session:
            assert "samlNameId" not in session
            assert "samlUserdata" not in session

    assert response.status_code == 200
    assert b"You have been signed out" in response.data
    assert b"Sign in again" in response.data
