from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.services import blinder, blind_schedule

router = APIRouter(prefix="/api/blinds")


def _check(blind_id: str):
    # We check whether the id is exists
    if blind_id not in blinder.DEVICES:
        raise HTTPException(404, "Ismeretlen redőny")


class CoverIn(BaseModel):
    action: Optional[Literal["open", "close", "stop"]] = None
    position: Optional[int] = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def need_one(self):
        if self.action is None and self.position is None:
            raise ValueError("action vagy position kötelező")
        return self


class ScheduleIn(BaseModel):
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    action: Literal["open", "close", "position"]
    days: str = Field(default="1,2,3,4,5,6,7", pattern=r"^[1-7](,[1-7])*$")
    position: Optional[int] = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def position_rules(self):
        if self.action == "position" and self.position is None:
            raise ValueError("position művelethez meg kell adni a pozíciót (0..100)")
        return self


class EnabledIn(BaseModel):
    enabled: bool


# The blinders status gets updated
@router.get("/status")
def status():
    return blinder.get_all_states()


# Movement of blinder
@router.post("/{blind_id}/cover")
def cover(blind_id: str, body: CoverIn):
    _check(blind_id)
    if body.position is not None:          #Position overrides action
        blinder.blind_set_position(blind_id, body.position)
    elif body.action == "open":
        blinder.blind_open(blind_id)
    elif body.action == "close":
        blinder.blind_close(blind_id)
    else:
        blinder.blind_stop(blind_id)
    return {"status": "sent"}


@router.get("/{blind_id}/schedule")
def schedule_list(blind_id: str):
    _check(blind_id)
    return blind_schedule.schedule_list(blind_id)


@router.post("/{blind_id}/schedule", status_code=201)
def schedule_add(blind_id: str, body: ScheduleIn):
    _check(blind_id)
    sid = blind_schedule.schedule_create(blind_id, body.time, body.action, body.days, body.position)
    print(f"[SCHEDULE] mentve a Pi-n: #{sid} {blind_id} {body.time} {body.action} {body.days}")
    return {"id": sid}


@router.patch("/{blind_id}/schedule/{schedule_id}")
def schedule_toggle(blind_id: str, schedule_id: int, body: EnabledIn):
    _check(blind_id)
    if not blind_schedule.schedule_enable(blind_id, schedule_id, body.enabled):
        raise HTTPException(404, "Nincs ilyen időzítés")
    return {"status": "updated"}


@router.delete("/{blind_id}/schedule/{schedule_id}")
def schedule_delete(blind_id: str, schedule_id: int):
    _check(blind_id)
    if not blind_schedule.schedule_delete(blind_id, schedule_id):
        raise HTTPException(404, "Nincs ilyen időzítés")
    return {"status": "deleted"}
