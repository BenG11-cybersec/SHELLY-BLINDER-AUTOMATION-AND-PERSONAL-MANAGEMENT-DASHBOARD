from fastapi import APIRouter, HTTPException, Depends
from app.models import AlarmConfig
from app.services import alarms
from app.auth import require_admin

router = APIRouter(prefix="/api/alarms")


@router.get("")
def get_alarms():
    return alarms.list_alarms()


@router.post("", status_code=201,dependencies=[Depends(require_admin)])
def create_alarm(alarm: AlarmConfig):
    print("nigga")
    return {"id": alarms.create_alarm(alarm)}


@router.delete("/{alarm_id}",dependencies=[Depends(require_admin)])
def delete_alarm(alarm_id: int):
    if not alarms.delete_alarm(alarm_id):
        raise HTTPException(404, "Nincs ilyen ébresztő")
    return {"status": "deleted"}
