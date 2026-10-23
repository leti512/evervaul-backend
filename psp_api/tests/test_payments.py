from fastapi.testclient import TestClient

from psp_api.main import app

client = TestClient(app)


def _payment(last_four="4242", year="30", **overrides):
    body = {
        "amount": 15000,
        "currency": "MXN",
        "card": {
            "number": "ev:Tk9D:number:abc123:$",
            "cvc": "ev:Tk9D:number:def456:$",
            "expiry": {"month": "12", "year": year},
            "brand": "visa",
            "lastFour": last_four,
        },
    }
    body.update(overrides)
    return body


def test_pago_aprobado_y_capturado():
    response = client.post("/payments", json=_payment())
    assert response.status_code == 201
    payment = response.json()
    assert payment["status"] == "captured"
    assert payment["captured_amount"] == 15000
    assert payment["card"] == {"brand": "visa", "last_four": "4242"}
    assert "number" not in payment["card"]


def test_pago_rechazado_por_fondos_insuficientes():
    payment = client.post("/payments", json=_payment(last_four="9995")).json()
    assert payment["status"] == "declined"
    assert payment["decline_code"] == "insufficient_funds"


def test_pago_rechazado_por_tarjeta_vencida():
    payment = client.post("/payments", json=_payment(year="20")).json()
    assert payment["decline_code"] == "expired_card"


def test_error_del_psp_devuelve_502():
    response = client.post("/payments", json=_payment(last_four="0119"))
    assert response.status_code == 502


def test_autorizar_y_capturar_despues():
    payment = client.post("/payments", json=_payment(capture=False)).json()
    assert payment["status"] == "authorized"

    captured = client.post(f"/payments/{payment['id']}/capture", json={"amount": 10000})
    assert captured.json()["status"] == "captured"
    assert captured.json()["captured_amount"] == 10000

    again = client.post(f"/payments/{payment['id']}/capture")
    assert again.status_code == 409


def test_reembolso_parcial_y_total():
    payment_id = client.post("/payments", json=_payment()).json()["id"]

    partial = client.post(f"/payments/{payment_id}/refund", json={"amount": 5000}).json()
    assert partial["status"] == "partially_refunded"

    too_much = client.post(f"/payments/{payment_id}/refund", json={"amount": 50000})
    assert too_much.status_code == 400

    full = client.post(f"/payments/{payment_id}/refund").json()
    assert full["status"] == "refunded"
    assert full["refunded_amount"] == 15000


def test_no_se_reembolsa_un_pago_rechazado():
    payment_id = client.post("/payments", json=_payment(last_four="0002")).json()["id"]
    assert client.post(f"/payments/{payment_id}/refund").status_code == 409


def test_idempotency_key_no_duplica_el_cobro():
    headers = {"Idempotency-Key": "orden-123"}
    first = client.post("/payments", json=_payment(), headers=headers).json()
    second = client.post("/payments", json=_payment(), headers=headers).json()
    assert first["id"] == second["id"]


def test_rechaza_tarjeta_sin_cifrar():
    body = _payment()
    body["card"]["number"] = "4242424242424242"
    assert client.post("/payments", json=body).status_code == 422


def test_pago_inexistente():
    assert client.get("/payments/pay_noexiste").status_code == 404
