from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_admin
from app.models import EventIn
from app.services import events

router = APIRouter(prefix="/api/events")


@router.get("")
def get_events():
    return events.list_events(date.today().isoformat())


@router.post("", status_code=201, dependencies=[Depends(require_admin)])
def create_event(event: EventIn):
    return {"id": events.create_event(event)}


@router.delete("/{event_id}", dependencies=[Depends(require_admin)])
def delete_event(event_id: int):
    if not events.delete_event(event_id):
        raise HTTPException(404, "Nincs ilyen bejegyzés")
    return {"status": "deleted"}
