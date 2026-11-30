import sqlite3
from contextlib import contextmanager
from pathlib import Path

# db.py helye: backend/app/services/ -> három szint fel a backend/, ott a data/
DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "clever.db"
DB_PATH.parent.mkdir(exist_ok=True)


@contextmanager
def get_conn():
    """Minden művelet új kapcsolatot nyit: a FastAPI és az ütemező külön szálon
    fut, és egy sqlite3 kapcsolatot nem lehet szálak között megosztani."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # a sorok szótárként érhetők el: row["time"]
    try:
        yield conn
        conn.commit()      # siker esetén mentünk
    except Exception:
        conn.rollback()    # hiba esetén visszavonjuk a félkész változást
        raise
    finally:
        conn.close()


def init_db():
    with get_conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS alarms (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                time       TEXT    NOT NULL,                      -- 'HH:MM'
                message    TEXT    NOT NULL DEFAULT '',
                days       TEXT    NOT NULL DEFAULT '1,2,3,4,5,6,7', -- 1=hétfő .. 7=vasárnap
                enabled    INTEGER NOT NULL DEFAULT 1,
                last_fired TEXT                                    -- 'YYYY-MM-DD', hogy naponta egyszer szóljon
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS calendar(
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                ymd        TEXT    NOT NULL,                    -- YYYY-MM-DD
                hm         TEXT    NOT NULL,                    -- HH:MM
                place      TEXT    DEFAULT '',
                descr      TEXT    DEFAULT ''
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS blind_schedule (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                time       TEXT NOT NULL, action TEXT NOT NULL,
                days       TEXT NOT NULL DEFAULT '1,2,3,4,5,6,7',
                enabled    INTEGER NOT NULL DEFAULT 1, last_fired TEXT,
                blind_id   TEXT NOT NULL DEFAULT '',
                position   INTEGER)                               -- csak action='position' esetén: 0..100
        """)
        # A CREATE TABLE IF NOT EXISTS egy MÁR LÉTEZŐ táblát nem módosít. Ha a clever.db-d egy régebbi
        # változatból maradt, itt pótoljuk a hiányzó oszlopokat (egyszer fut le, utána nem csinál semmit).
        _ensure_column(c, "blind_schedule", "blind_id", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(c, "blind_schedule", "position", "INTEGER")


def _ensure_column(conn, table, column, decl):
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
