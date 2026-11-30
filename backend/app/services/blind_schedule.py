from app.services.db import get_conn

# A redőnyök időzítései a Raspberry Pi SQLite adatbázisában vannak (blind_schedule tábla), NEM a Shellyn.
# A scheduler.py percenként megnézi, melyik esedékes, és meghívja a blinder megfelelő függvényét.
# Ez Switch és Cover módú eszközre is egyformán működik, és a Pi kikapcsolása után is megmarad.
#
# action:  "open"      -> blinder.blind_open(blind_id)
#          "close"     -> blinder.blind_close(blind_id)
#          "position"  -> blinder.blind_set_position(blind_id, position)   (position: 0..100)
# days:    "1,2,3,4,5,6,7" (1 = hétfő ... 7 = vasárnap)
# time:    "HH:MM" a Pi helyi ideje szerint (ellenőrzés: timedatectl)

ALL_DAYS = "1,2,3,4,5,6,7"


def schedule_create(blind_id, time, action, days=ALL_DAYS, position=None, enabled=True):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO blind_schedule (blind_id, time, action, days, position, enabled) VALUES (?, ?, ?, ?, ?, ?)",
            (blind_id, time, action, days, position, 1 if enabled else 0))
        return cur.lastrowid


def schedule_list(blind_id):
    with get_conn() as c:
        rows = c.execute("SELECT * FROM blind_schedule WHERE blind_id = ? ORDER BY time", (blind_id,))
        return [dict(r) for r in rows]


def schedule_delete(blind_id, schedule_id):
    with get_conn() as c:
        return c.execute("DELETE FROM blind_schedule WHERE id = ? AND blind_id = ?",
                         (schedule_id, blind_id)).rowcount > 0


def schedule_enable(blind_id, schedule_id, enabled=True):
    """It sets a schedule on and off without deleting"""
    with get_conn() as c:
        return c.execute("UPDATE blind_schedule SET enabled = ? WHERE id = ? AND blind_id = ?",
                         (1 if enabled else 0, schedule_id, blind_id)).rowcount > 0
