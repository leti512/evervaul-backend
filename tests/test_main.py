import hashlib
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import services
from app.main import app

client = TestClient(app)


@pytest.fixture
def fake_psp(monkeypatch):
    """Reemplaza la llamada HTTP al Relay y guarda las peticiones enviadas."""
    sent: list[httpx.Request] = []
    response = {"status_code": 200, "json": {"status": "approved"}}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(response["status_code"], json=response["json"])

    monkeypatch.setattr(
        services,
        "_build_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return {"sent": sent, "response": response}


def test_hola_mundo():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hola mundo"}


def test_hola_con_nombre():
    response = client.get("/", params={"name": "Leticia"})
    assert response.json() == {"message": "Hola, Leticia!"}


def test_reenvia_la_tarjeta_al_relay(fake_psp):
    body = {"card": {"number": "ev:Tk9D:number:abc123:$", "expiry": {"month": "12", "year": "28"}}}
    response = client.post("/cards", json=body)

    assert response.status_code == 200
    body_json = response.json()
    assert body_json["success"] is True
    assert body_json["message"] == "transaction approved"
    assert body_json["payload"] == {"status": "approved"}

    [request] = fake_psp["sent"]
    assert request.method == "POST"
    assert str(request.url).rstrip("/") == services.PSP_RELAY_URL
    assert request.read() == httpx.Request("POST", "/", json=body).read()


def test_devuelve_el_error_del_psp(fake_psp):
    fake_psp["response"].update(status_code=402, json={"error": "card_declined"})
    response = client.post("/cards", json={"card": {}})
    assert response.status_code == 402
    assert response.json()["success"] is False
    assert response.json()["message"] == "transaction was created but rejected"
    assert response.json()["payload"] == {"error": "card_declined"}


def test_respuesta_con_estructura_del_psp(fake_psp):
    psp_body = {
        "transaction": {
            "transactionID": 436218,
            "referenceID": "245179",
            "currency": "USD",
            "code": "Failed",
            "amount": "500.00",
            "redirect_url": "No URL",
            "errorCode": "500",
            "errorMessage": "Transaction failed",
        }
    }
    fake_psp["response"].update(status_code=200, json=psp_body)

    result = client.post("/cards", json={"card": {}}).json()

    assert result["success"] is False
    assert result["message"] == "Transaction failed"
    assert result["provider_id"] == 436218
    assert result["url"] is None
    assert result["payload"] == psp_body


@pytest.fixture
def cards2_config(monkeypatch):
    monkeypatch.setattr(services, "CARDS2_URL", "https://otra-api.test/transaction")
    monkeypatch.setattr(services, "PSP_API_ID", "api-id-test")
    monkeypatch.setattr(services, "PSP_API_KEY", "api-key-test")


def test_cards2_arma_la_transaccion_con_sign(fake_psp, cards2_config):
    body = {
        "number": "ev:Tk9D:number:abc123:$",
        "cvc": "ev:Tk9D:number:def456:$",
        "expiry": {"month": "10", "year": "31"},
        "amount": "25",
        "firstName": "Leticia",
    }
    response = client.post("/cards2", json=body)

    assert response.status_code == 200
    [request] = fake_psp["sent"]
    assert str(request.url) == "https://otra-api.test/transaction"

    transaction = json.loads(request.read())["transaction"]
    assert transaction["sign"] == hashlib.sha256(b"25api-id-testapi-key-test").hexdigest()
    assert transaction["apiID"] == "api-id-test"
    assert transaction["amount"] == "25"
    assert transaction["cardNumber"] == body["number"]
    assert transaction["cvv"] == body["cvc"]
    assert transaction["expiryMonth"] == "10"
    assert transaction["expiryYear"] == "2031"
    assert transaction["firstName"] == "Leticia"
    assert transaction["lastName"] == "Lopez"
    assert transaction["merchantReferenceId"].startswith("REF-")


def test_cards2_rechaza_cuerpo_que_no_es_objeto(fake_psp, cards2_config):
    assert client.post("/cards2", json=[1, 2]).status_code == 422
    assert fake_psp["sent"] == []


def test_cards2_sin_url_configurada_devuelve_500(fake_psp, cards2_config, monkeypatch):
    monkeypatch.setattr(services, "CARDS2_URL", None)
    response = client.post("/cards2", json={})
    assert response.status_code == 500
    assert fake_psp["sent"] == []


def test_psp_inalcanzable_devuelve_502(monkeypatch):
    def handler(request):
        raise httpx.ConnectError("sin conexión", request=request)

    monkeypatch.setattr(
        services,
        "_build_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    assert client.post("/cards", json={"card": {}}).status_code == 502
