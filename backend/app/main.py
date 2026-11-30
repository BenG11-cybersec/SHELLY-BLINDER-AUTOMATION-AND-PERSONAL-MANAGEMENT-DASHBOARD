from fastapi import FastAPI
from app.routes import dashboard, alarm, events, blinds
from app.services import blinder, db, scheduler
from app import auth
from pathlib import Path
from fastapi.staticfiles import StaticFiles

app = FastAPI(title = "Clever-Display")
app.include_router(dashboard.router)
app.include_router(alarm.router)
app.include_router(auth.router)
app.include_router(events.router)
app.include_router(blinds.router)

@app.on_event("startup")
def start():
    blinder.start()
    db.init_db()
    scheduler.start()

@app.on_event("shutdown")
def close():
    blinder.stop()
    scheduler.stop()

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
