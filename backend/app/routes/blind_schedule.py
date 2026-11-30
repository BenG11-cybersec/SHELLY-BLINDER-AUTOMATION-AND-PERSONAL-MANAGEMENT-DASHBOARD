from fastapi import APIRouter, HTTPException

from app.models import BlindScheduleIn
from app.services import blind_schedule

router = APIRouter(prefix="/api/blind-schedule")

@router.get("")
def get_schedules():
    return blind_schedule.list_schedules()


@router.post("", status_code=201)
def create_schedule(s: BlindScheduleIn):
    return {"id": blind_schedule.create_schedule(s)}


@router.delete("/{schedule_id}")
def delete_schedule(schedule_id: int):
    if not blind_schedule.delete_schedule(schedule_id):
        raise HTTPException(404, "Nincs ilyen időzítés")
    return {"status": "deleted"}
