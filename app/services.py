import hashlib
import json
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


def _is_url(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def client_response(status_code: int, psp_body: Any, log_id: str | None = None) -> dict[str, Any]:
    """Arma la respuesta para el cliente. `payload` es la respuesta completa del PSP."""
    data = psp_body if isinstance(psp_body, dict) else {}
    transaction = data.get("transaction") if isinstance(data.get("transaction"), dict) else {}
    source = transaction or data

    if "success" in data:
        success = bool(data["success"])
    else:
        code = str(source.get("code", "")).strip().lower()
        failed = code in {"failed", "declined", "error", "rejected", "rechazado"}
        error_code = source.get("errorCode")
        has_error = error_code not in (None, "", "0", "00", "000")
        success = status_code < 400 and not failed and not has_error

    message = data.get("message") or source.get("errorMessage")
    if not message:
        message = "transaction approved" if success else "transaction was created but rejected"

    url = data.get("url") if _is_url(data.get("url")) else None
    if url is None and _is_url(source.get("redirect_url")):
        url = source["redirect_url"]

    return {
        "success": success,
        "message": message,
        "type": data.get("type") or ("redirect" if url else None),
        "autoApproved": bool(data.get("autoApproved", False)),
        "provider_id": data.get("provider_id", source.get("transactionID")),
        "url": url,
        "log": data.get("log") or log_id,
        "payload": psp_body,
    }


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

    evervault = {
        key: response.headers[header]
        for header, key in (
            ("x-evervault-request-id", "request_id"),
            ("x-evervault-region", "region"),
        )
        if header in response.headers
    }
    result = client_response(response.status_code, psp_body, evervault.get("request_id"))
    print(f"[pago] {env_name}\n{json.dumps(result, ensure_ascii=False, default=str)}")
    return response.status_code, result


async def receive_encrypted_card(body: Any) -> tuple[int, Any]:
    print(body)
    amount = str(body.get("amount", "1"))
    expiry = body.get("expiry") or {}
    expiry_year = str(expiry.get("year", body.get("expiryYear", "")))
    if len(expiry_year) == 2:
        expiry_year = f"20{expiry_year}"
    transaction = {
            "transaction": {
                "apiID": PSP_API_ID,
               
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
                "cardNumber": body.get("number",),
                "cvv": body.get("cvc"),
                "expiryMonth": str(expiry.get("month", body.get("expiryMonth", ""))),
                "expiryYear": expiry_year,
            
        }
        }
    return await _forward(PSP_RELAY_URL, "PSP_RELAY_URL", transaction)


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
            "cardNumber": body.get("number",),
            "cvv": body.get("cvc"),
            "expiryMonth": str(expiry.get("month", body.get("expiryMonth", ""))),
            "expiryYear": expiry_year,
        
    }
    }
    print(transaction)
    return await _forward(CARDS2_URL, "CARDS2_URL", transaction)
