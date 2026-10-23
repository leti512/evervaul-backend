"""PSP simulado. Para integrar un proveedor real, reemplaza estas funciones por
llamadas a su API (pasando por Evervault Relay para descifrar la tarjeta)."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from psp_api.schemas import EncryptedCard

# Tarjetas de prueba: los últimos 4 dígitos determinan la respuesta del PSP.
DECLINE_RULES = {
    "0002": "card_declined",
    "9995": "insufficient_funds",
    "0069": "expired_card",
    "0127": "incorrect_cvc",
}
PROCESSING_ERROR_LAST_FOUR = "0119"


class PSPError(Exception):
    pass


@dataclass
class AuthorizationResult:
    approved: bool
    reference: str
    decline_code: str | None = None


def _reference(prefix: str) -> str:
    return f"psp_{prefix}_{uuid4().hex[:12]}"


def _is_expired(card: EncryptedCard) -> bool:
    now = datetime.now(timezone.utc)
    expiry = (2000 + int(card.expiry.year), int(card.expiry.month))
    return expiry < (now.year, now.month)


def authorize(card: EncryptedCard, amount: int, currency: str) -> AuthorizationResult:
    if card.last_four == PROCESSING_ERROR_LAST_FOUR:
        raise PSPError("processing_error")

    decline_code = DECLINE_RULES.get(card.last_four or "")
    if decline_code is None and _is_expired(card):
        decline_code = "expired_card"

    return AuthorizationResult(
        approved=decline_code is None,
        reference=_reference("auth"),
        decline_code=decline_code,
    )


def capture(reference: str, amount: int) -> str:
    return _reference("cap")


def refund(reference: str, amount: int) -> str:
    return _reference("ref")
