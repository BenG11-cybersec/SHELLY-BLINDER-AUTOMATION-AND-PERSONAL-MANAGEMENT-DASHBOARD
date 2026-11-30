import threading
from datetime import datetime

from app.services import blinder
from app.services.db import get_conn

_stop = threading.Event()

GRACE_MIN = {"alarms": 1, "blind_schedule": 5}


def _due(table, now):
    today, wd = now.strftime("%Y-%m-%d"), str(now.isoweekday())
    now_min = now.hour * 60 + now.minute
    with get_conn() as c:
        rows = c.execute(
            f"SELECT * FROM {table} WHERE enabled = 1 AND (last_fired IS NULL OR last_fired != ?)",
            (today,)).fetchall()
    due = []
    for r in rows:
        h, m = r["time"].split(":")
        late = now_min - (int(h) * 60 + int(m))
        if 0 <= late <= GRACE_MIN[table] and wd in r["days"].split(","):
            due.append(r)
    return due


def _mark(table, row_id, today):
    with get_conn() as c:
        c.execute(f"UPDATE {table} SET last_fired = ? WHERE id = ?", (today, row_id))


def fire_alarm(a):
    # IDE KERÜL a te meglévő ébresztő/TTS kód
    print(f"[ALARM] {a['time']} - {a['message'] or '(automatikus összefoglaló)'}")


def fire_blind(s):
    dev, action = s["blind_id"], s["action"]
    if dev not in blinder.DEVICES:
        print(f"[BLIND] ismeretlen redőny az időzítésben: {dev!r}")
        return
    print(f"[BLIND] {s['time']} {dev} {action}")
    if action == "open":
        blinder.blind_open(dev)
    elif action == "close":
        blinder.blind_close(dev)
    elif action == "position" and s["position"] is not None:
        blinder.blind_set_position(dev, int(s["position"]))
    else:
        print(f"[BLIND] ismeretlen művelet az időzítésben: {action!r}")


def _loop():
    while not _stop.is_set():
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        for table, fire in (("alarms", fire_alarm), ("blind_schedule", fire_blind)):
            try:
                for row in _due(table, now):
                    _mark(table, row["id"], today)  # előbb jelöljük, így nem futhat le kétszer
                    try:
                        fire(row)
                    except Exception as e:
                        print("[SCHEDULER] hiba:", e)
            except Exception as e:
                print("[SCHEDULER] lekérdezési hiba:", e)
        # A következő perc elejéig alszunk (percenként 1 lekérdezés a korábbi 3 helyett).
        t = datetime.now()
        _stop.wait(max(1.0, 60.5 - (t.second + t.microsecond / 1e6)))


def start():
    _stop.clear()
    threading.Thread(target=_loop, daemon=True).start()


def stop():
    _stop.set()
