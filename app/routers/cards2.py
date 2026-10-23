from typing import Any

from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse

from app import services

router = APIRouter(prefix="/cards2", tags=["cards2"])


@router.post("")
async def receive_card(body: Any = Body(...)):
    status_code, psp_body = await services.receive_encrypted_card_2(body)
    return JSONResponse(status_code=status_code, content=psp_body)
