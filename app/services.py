import os
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

PSP_RELAY_URL = os.getenv(
    "PSP_RELAY_URL"
)
PSP_TIMEOUT_SECONDS = 10.0


def get_hello_message(name: str | None = None) -> dict[str, str]:
    return {"message": f"Hola, {name}!" if name else "Hola mundo"}


def _build_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=PSP_TIMEOUT_SECONDS)


async def receive_encrypted_card(body: Any) -> tuple[int, Any]:
    print(body)
    try:
        async with _build_client() as client:
            response = await client.post(PSP_RELAY_URL, json=body)
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502, detail=f"No se pudo contactar al PSP: {exc.__class__.__name__}"
        ) from exc

    try:
        psp_body = response.json()
    except ValueError:
        psp_body = {"raw": response.text}
    return response.status_code, psp_body
