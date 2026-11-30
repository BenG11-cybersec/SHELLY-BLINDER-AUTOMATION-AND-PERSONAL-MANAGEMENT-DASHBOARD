from app.services.db import get_conn

COLS = "id, ymd AS date, hm AS time, end_hm AS end_time, place, descr AS text, note"

def list_events(from_date):
    with get_conn() as c:
        rows = c.execute(f"SELECT {COLS} FROM calendar WHERE ymd >= ? ORDER BY ymd, hm", (from_date,))
        return [dict(r) for r in rows]


def create_event(e):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO calendar (ymd, hm, end_hm, place, descr, note) VALUES (?, ?, ?, ?, ?, ?)",
            (e.date, e.time, e.end_time, e.place, e.text, e.note))
        return cur.lastrowid


def delete_event(event_id):
    with get_conn() as c:
        return c.execute("DELETE FROM calendar WHERE id = ?", (event_id,)).rowcount > 0
