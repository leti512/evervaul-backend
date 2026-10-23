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
    assert response.json() == {"status": "approved"}

    [request] = fake_psp["sent"]
    assert request.method == "POST"
    assert str(request.url).rstrip("/") == services.PSP_RELAY_URL
    assert request.read() == httpx.Request("POST", "/", json=body).read()


def test_devuelve_el_error_del_psp(fake_psp):
    fake_psp["response"].update(status_code=402, json={"error": "card_declined"})
    response = client.post("/cards", json={"card": {}})
    assert response.status_code == 402
    assert response.json() == {"error": "card_declined"}


def test_psp_inalcanzable_devuelve_502(monkeypatch):
    def handler(request):
        raise httpx.ConnectError("sin conexión", request=request)

    monkeypatch.setattr(
        services,
        "_build_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    assert client.post("/cards", json={"card": {}}).status_code == 502
