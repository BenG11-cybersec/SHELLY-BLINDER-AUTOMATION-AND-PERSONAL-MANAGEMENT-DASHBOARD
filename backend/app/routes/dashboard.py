
from fastapi import APIRouter, HTTPException
from app.services import weather, blinder, events

router = APIRouter(prefix="/api")

@router.get("/dashboard")
def get_dashboard():
  try:
    return{
        "weather": weather.get_weather()
    }
  except Exception as e:
    print("[DASHBOARD] időjárás hiba:", e)
    raise HTTPException(502, "Az időjárás-szolgáltatás nem érhető el")

@router.get("/blinder_open")
def blinder_open():
    return blinder_open()
