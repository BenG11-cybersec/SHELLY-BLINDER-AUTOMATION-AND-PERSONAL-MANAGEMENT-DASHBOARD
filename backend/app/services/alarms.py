from app.services.db import get_conn


def list_alarms():
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM alarms ORDER BY time")]


def create_alarm(a):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO alarms (time, message, days, enabled) VALUES (?, ?, ?, ?)",
            (a.time, a.message, a.days, int(a.enabled)),
        )
        return cur.lastrowid


def delete_alarm(alarm_id):
    with get_conn() as c:
        cur = c.execute("DELETE FROM alarms WHERE id = ?", (alarm_id,))
        return cur.rowcount > 0
