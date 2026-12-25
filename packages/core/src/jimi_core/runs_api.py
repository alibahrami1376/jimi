from fastapi import APIRouter, Request

from jimi_core.runs import RecentRun, list_all_recent

router = APIRouter(prefix="/api/runs")

RECENT = 10


@router.get("")
async def list_runs(request: Request) -> list[RecentRun]:
    return await list_all_recent(request.app.state.engine, limit=RECENT)
