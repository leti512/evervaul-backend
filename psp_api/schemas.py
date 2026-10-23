from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _must_be_encrypted(value: str) -> str:
    if not value.startswith("ev:"):
        raise ValueError("debe venir cifrado por Evervault (prefijo 'ev:')")
    return value


EncryptedStr = Annotated[str, AfterValidator(_must_be_encrypted)]


class CardExpiry(BaseModel):
    month: str = Field(..., pattern=r"^(0[1-9]|1[0-2])$")
    year: str = Field(..., pattern=r"^\d{2}$")


class EncryptedCard(BaseModel):
    """Mismo formato que entrega el componente Card de Evervault UI."""

    model_config = ConfigDict(populate_by_name=True)

    number: EncryptedStr
    cvc: EncryptedStr
    expiry: CardExpiry
    name: str | None = None
    brand: str | None = None
    bin: str | None = Field(None, pattern=r"^\d{6,8}$")
    last_four: str | None = Field(None, alias="lastFour", pattern=r"^\d{4}$")


class PaymentStatus(str, Enum):
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"
    DECLINED = "declined"


class PaymentCreate(BaseModel):
    amount: int = Field(..., gt=0, description="Monto en centavos")
    currency: str = Field("MXN", pattern=r"^[A-Z]{3}$")
    capture: bool = Field(True, description="Si es false, solo se autoriza")
    description: str | None = None
    card: EncryptedCard


class AmountRequest(BaseModel):
    amount: int | None = Field(None, gt=0, description="Si se omite, se usa el total disponible")


class CardSummary(BaseModel):
    brand: str | None
    last_four: str | None


class Payment(BaseModel):
    id: str
    status: PaymentStatus
    amount: int
    currency: str
    captured_amount: int = 0
    refunded_amount: int = 0
    description: str | None
    card: CardSummary
    psp_reference: str
    decline_code: str | None = None
    created_at: datetime
