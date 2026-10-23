from datetime import datetime, timezone
from uuid import uuid4

from psp_api import psp
from psp_api.schemas import CardSummary, Payment, PaymentCreate, PaymentStatus

# Almacenamiento en memoria: se pierde al reiniciar el servidor.
_payments: dict[str, Payment] = {}
_idempotency_keys: dict[str, str] = {}


class PaymentError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail


def _call_psp(operation, *args):
    try:
        return operation(*args)
    except psp.PSPError as exc:
        raise PaymentError(502, f"El PSP no pudo procesar la operación: {exc}") from exc


def create_payment(data: PaymentCreate, idempotency_key: str | None = None) -> Payment:
    if idempotency_key in _idempotency_keys:
        return _payments[_idempotency_keys[idempotency_key]]

    result = _call_psp(psp.authorize, data.card, data.amount, data.currency)

    payment = Payment(
        id=f"pay_{uuid4().hex[:16]}",
        status=PaymentStatus.AUTHORIZED if result.approved else PaymentStatus.DECLINED,
        amount=data.amount,
        currency=data.currency,
        description=data.description,
        card=CardSummary(brand=data.card.brand, last_four=data.card.last_four),
        psp_reference=result.reference,
        decline_code=result.decline_code,
        created_at=datetime.now(timezone.utc),
    )
    _payments[payment.id] = payment
    if idempotency_key:
        _idempotency_keys[idempotency_key] = payment.id

    if result.approved and data.capture:
        capture_payment(payment.id)
    return payment


def get_payment(payment_id: str) -> Payment:
    payment = _payments.get(payment_id)
    if payment is None:
        raise PaymentError(404, "Pago no encontrado")
    return payment


def capture_payment(payment_id: str, amount: int | None = None) -> Payment:
    payment = get_payment(payment_id)
    if payment.status != PaymentStatus.AUTHORIZED:
        raise PaymentError(409, f"No se puede capturar un pago en estado '{payment.status.value}'")

    amount = amount or payment.amount
    if amount > payment.amount:
        raise PaymentError(400, "El monto a capturar excede el monto autorizado")

    _call_psp(psp.capture, payment.psp_reference, amount)
    payment.captured_amount = amount
    payment.status = PaymentStatus.CAPTURED
    return payment


def refund_payment(payment_id: str, amount: int | None = None) -> Payment:
    payment = get_payment(payment_id)
    if payment.status not in (PaymentStatus.CAPTURED, PaymentStatus.PARTIALLY_REFUNDED):
        raise PaymentError(409, f"No se puede reembolsar un pago en estado '{payment.status.value}'")

    available = payment.captured_amount - payment.refunded_amount
    amount = amount or available
    if amount > available:
        raise PaymentError(400, f"El monto a reembolsar excede lo disponible ({available})")

    _call_psp(psp.refund, payment.psp_reference, amount)
    payment.refunded_amount += amount
    payment.status = (
        PaymentStatus.REFUNDED
        if payment.refunded_amount == payment.captured_amount
        else PaymentStatus.PARTIALLY_REFUNDED
    )
    return payment
