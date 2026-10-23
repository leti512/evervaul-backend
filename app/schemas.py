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


class CardPayload(BaseModel):
    card: EncryptedCard


class CardReceived(BaseModel):
    status: str
    brand: str | None
    last_four: str | None
    expiry: str
