import xml.etree.ElementTree as ET

from test_accounts import PROFILE, TOKEN, csrf
from test_accounts import accounts as accounts

COPY = "8ea2ed40-86da-473e-9a29-6b54615d7f97"
FILM = "74201d07-e778-4e43-9a4d-35d3c0825b93"
LOAN = "fa2e2398-f93f-4b80-85f6-9913472e7d2b"
SCANNER = "/inventaire/identifier"


def manager(client, api):
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)


def copied(state):
    return {
        "kind": "copy",
        "copy": {
            "id": COPY,
            "movie_id": FILM,
            "support": "blu-ray",
            "location": "Rayon 2",
            "condition": "good",
            "_etag": '"copy"',
        },
        "movie": {"id": FILM, "title": "Le théâtre du banc", "year": 1942},
        "edition": None,
        "state": state,
        "active_loan_id": LOAN if state == "on_loan" else None,
        "work_waiting": 1,
        "work_available": 0,
    }


def test_scanner_refuses_non_managers_and_uses_explicit_return_link(accounts):
    client, api = accounts
    assert client.get(SCANNER).status_code == 403
    client.set_cookie("cinevault_auth", TOKEN)
    assert client.get(SCANNER).status_code == 403
    assert api.inventory_lookup.call_count == 0
    manager(client, api)
    token = csrf(client.get(SCANNER))
    assert client.post(SCANNER, data={"code": COPY}).status_code == 400
    api.inventory_lookup.return_value = copied("on_loan")
    response = client.post(
        SCANNER, data={"csrf_token": token, "code": f"CINEVAULT:COPY:{COPY.upper()}"}
    )
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    assert "En prêt" in response.text and "Édition non renseignée" in response.text
    assert (
        'id="scan-record-title" tabindex="-1" autofocus aria-label="Le théâtre du banc (1942) · En prêt"'
        in response.text
    )
    assert 'class="scan-state" data-copy-state="on_loan">En prêt' in response.text
    assert f'href="/emprunts/{LOAN}/retour"' in response.text
    api.inventory_lookup.assert_called_once_with(
        TOKEN, f"CINEVAULT:COPY:{COPY.upper()}", after=None
    )
    api.loan_action.assert_not_called()


def test_scanner_rejects_unrecognized_content_locally(accounts):
    client, api = accounts
    manager(client, api)
    token = csrf(client.get(SCANNER))
    response = client.post(SCANNER, data={"csrf_token": token, "code": "https://example.org/auth"})
    assert response.status_code == 422 and response.location is None
    assert (
        'aria-describedby="scan-feedback scan-help" aria-invalid="true" autofocus' in response.text
    )
    assert 'id="scan-feedback" class="field-error" role="alert"' in response.text
    api.inventory_lookup.assert_not_called()


def test_ean_lookup_focuses_the_edition_result_with_its_summary(accounts):
    client, api = accounts
    manager(client, api)
    token = csrf(client.get(SCANNER))
    api.inventory_lookup.return_value = {"kind": "edition", "matches": [], "next_after": None}
    response = client.post(SCANNER, data={"csrf_token": token, "code": "9780201379624"})
    assert response.status_code == 200
    assert (
        'id="scan-edition-title" tabindex="-1" autofocus aria-label="Éditions correspondant à l’EAN 9780201379624 · Aucune édition enregistrée pour cet EAN."'
        in response.text
    )
    assert "<p>Aucune édition enregistrée pour cet EAN.</p>" in response.text


def test_printed_label_is_generated_from_copy_identity(accounts):
    client, api = accounts
    url = f"/inventaire/exemplaires/{COPY}/etiquette"
    assert client.get(url).status_code == 403
    manager(client, api)
    api.inventory_lookup.return_value = copied("on_shelf")
    label = client.get(url)
    assert label.status_code == 200
    assert f"CINEVAULT:COPY:{COPY.upper()}" in label.text
    qr = client.get(url + "/qr")
    assert qr.status_code == 200 and qr.mimetype == "image/svg+xml"
    assert qr.headers["Cache-Control"] == "no-store"
    svg = ET.fromstring(qr.data)
    assert svg.tag.endswith("svg") and "viewBox" in svg.attrib
    assert qr.data.count(b"<path") == 1 and b"<script" not in qr.data
