from fastapi import APIRouter, Header, status

from psp_api import services
from psp_api.schemas import AmountRequest, Payment, PaymentCreate

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("", response_model=Payment, status_code=status.HTTP_201_CREATED)
def create_payment(data: PaymentCreate, idempotency_key: str | None = Header(None)):
    return services.create_payment(data, idempotency_key)


@router.get("/{payment_id}", response_model=Payment)
def get_payment(payment_id: str):
    return services.get_payment(payment_id)


@router.post("/{payment_id}/capture", response_model=Payment)
def capture_payment(payment_id: str, data: AmountRequest | None = None):
    return services.capture_payment(payment_id, data.amount if data else None)


@router.post("/{payment_id}/refund", response_model=Payment)
def refund_payment(payment_id: str, data: AmountRequest | None = None):
    return services.refund_payment(payment_id, data.amount if data else None)
