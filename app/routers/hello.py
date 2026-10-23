from fastapi import APIRouter

from app import services

router = APIRouter(tags=["hello"])


@router.get("/")
def hello(name: str | None = None):
    return services.get_hello_message(name)
