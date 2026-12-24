from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from jimi_core.database import is_reachable

router = APIRouter(prefix="/api")


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unreachable"]


@router.get("/health", responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Health}})
async def get_health(request: Request, response: Response) -> Health:
    if await is_reachable(request.app.state.engine):
        return Health(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(status="degraded", database="unreachable")
