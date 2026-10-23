from typing import Any

from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse

from app import services

router = APIRouter(prefix="/cards", tags=["cards"])


@router.post("")
async def receive_card(body: Any = Body(...)):
    status_code, psp_body = await services.receive_encrypted_card(body)
    return JSONResponse(status_code=status_code, content=psp_body)
