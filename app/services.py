import hashlib
import os
from typing import Any
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

PSP_RELAY_URL = os.getenv(
    "PSP_RELAY_URL"
)
CARDS2_URL = os.getenv("CARDS2_URL")
PSP_API_ID = os.getenv("PSP_API_ID")
PSP_API_KEY = os.getenv("PSP_API_KEY")
PSP_TIMEOUT_SECONDS = 10.0


def get_hello_message(name: str | None = None) -> dict[str, str]:
    return {"message": f"Hola, {name}!" if name else "Hola mundo"}


def _build_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=PSP_TIMEOUT_SECONDS)


async def _forward(url: str | None, env_name: str, body: Any) -> tuple[int, Any]:
    if not url:
        raise HTTPException(status_code=500, detail=f"Falta configurar {env_name} en el .env")
    try:
        async with _build_client() as client:
            response = await client.post(url, json=body)
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502, detail=f"No se pudo contactar al PSP: {exc.__class__.__name__}"
        ) from exc

    try:
        psp_body = response.json()
    except ValueError:
        psp_body = {"raw": response.text}
    return response.status_code, psp_body


async def receive_encrypted_card(body: Any) -> tuple[int, Any]:
    print(body)
    return await _forward(PSP_RELAY_URL, "PSP_RELAY_URL", body)


async def receive_encrypted_card_2(body: Any) -> tuple[int, Any]:
    """Integración con transactionprotect. Lo que no mande el frontend toma los valores de prueba."""
    print(body)
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="El cuerpo debe ser un objeto JSON")
    if not PSP_API_ID or not PSP_API_KEY:
        raise HTTPException(status_code=500, detail="Faltan PSP_API_ID o PSP_API_KEY en el .env")

    amount = str(body.get("amount", "1"))
    sign = hashlib.sha256(f"{amount}{PSP_API_ID}{PSP_API_KEY}".encode("utf-8")).hexdigest()

    expiry = body.get("expiry") or {}
    expiry_year = str(expiry.get("year", body.get("expiryYear", "")))
    if len(expiry_year) == 2:
        expiry_year = f"20{expiry_year}"

    transaction = {
        "transaction": {
            "apiID": PSP_API_ID,
            "sign": sign,
            "amount": amount,
            "currency": body.get("currency", "USD"),
            "merchantReferenceId": body.get("merchantReferenceId") or f"REF-{uuid4().hex[:12]}",
            "firstName": body.get("firstName", "Alfonso"),
            "lastName": body.get("lastName", "Lopez"),
            "email": body.get("email", "alfonso@hotmail.com"),
            "phone": body.get("phone", "5555555555"),
            "address": body.get("address", "juarez"),
            "postalCode": body.get("postalCode", "1400"),
            "city": body.get("city", "mexico"),
            "state": body.get("state", "mexico"),
            "country": body.get("country", "MX"),
            "ip": body.get("ip", "192.204.187.67"),
            "holderName": body.get("holderName", "Alfonso Lopez"),
            "cardNumber": body.get("number", body.get("cardNumber")),
            "cvv": body.get("cvc", body.get("cvv")),
            "expiryMonth": str(expiry.get("month", body.get("expiryMonth", ""))),
            "expiryYear": expiry_year,
        }
    }
    return await _forward(CARDS2_URL, "CARDS2_URL", transaction)
