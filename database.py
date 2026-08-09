"""SQLite data layer for EngVoltx Study."""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "engvoltx.db"

_INITIALIZED = False


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables once per process and seed a little demo data."""
    global _INITIALIZED
    if _INITIALIZED:
        return
    conn = get_connection()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            subject TEXT NOT NULL,
            instructor TEXT NOT NULL,
            schedule_day TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            description TEXT DEFAULT '',
            color TEXT DEFAULT '#C87F3E'
        );

        CREATE TABLE IF NOT EXISTS attention_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            class_id INTEGER,
            focus_score REAL NOT NULL,
            session_date TEXT NOT NULL,
            duration_minutes INTEGER DEFAULT 0,
            notes TEXT DEFAULT '',
            FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS calendar_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            event_date TEXT NOT NULL,
            event_type TEXT DEFAULT 'general',
            description TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS live_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL,
            session_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            status TEXT DEFAULT 'scheduled',
            meeting_link TEXT DEFAULT '',
            FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE CASCADE
        );
        """
    )
    conn.commit()

    # Seed demo data only if the database is empty, so the app is usable
    # immediately instead of showing blank screens.
    if conn.execute("SELECT COUNT(*) FROM classes").fetchone()[0] == 0:
        _seed(conn)

    conn.close()
    _INITIALIZED = True


def _seed(conn):
    today = date.today()

    classes = [
        ("Circuit Analysis I", "Electrical Engineering", "Dr. R. Menon", "Monday", "09:00", "10:30", "DC/AC circuit fundamentals, Kirchhoff's laws.", "#C87F3E"),
        ("Signals & Systems", "Electrical Engineering", "Dr. A. Kapoor", "Tuesday", "11:00", "12:30", "Convolution, Fourier and Laplace transforms.", "#4ADE9A"),
        ("Power Electronics", "Electrical Engineering", "Prof. S. Rao", "Wednesday", "14:00", "15:30", "Converters, inverters, switching devices.", "#E8A33D"),
        ("Digital Logic Design", "Electrical Engineering", "Dr. N. Iyer", "Thursday", "10:00", "11:30", "Combinational and sequential logic, FSMs.", "#7DB8E8"),
    ]
    cur = conn.executemany(
        "INSERT INTO classes (name, subject, instructor, schedule_day, start_time, end_time, description, color) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        classes,
    )
    class_ids = [row[0] for row in conn.execute("SELECT id FROM classes ORDER BY id")]

    students = ["Aditi Sharma", "Rohan Verma", "Priya Nair", "Karan Mehta"]
    attention_rows = []
    for i in range(10):
        d = (today - timedelta(days=i % 5)).isoformat()
        attention_rows.append(
            (students[i % len(students)], class_ids[i % len(class_ids)], 55 + (i * 7) % 40, d, 45, "")
        )
    conn.executemany(
        "INSERT INTO attention_sessions (student_name, class_id, focus_score, session_date, duration_minutes, notes) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        attention_rows,
    )

    events = [
        ("Circuit Analysis Midterm", today.isoformat(), "exam", "Chapters 1-5, bring calculator."),
        ("Power Electronics Assignment Due", (today + timedelta(days=3)).isoformat(), "assignment", "Converter design problem set."),
        ("Digital Logic Lab", (today + timedelta(days=1)).isoformat(), "live-class", "FPGA lab session."),
    ]
    conn.executemany(
        "INSERT INTO calendar_events (title, event_date, event_type, description) VALUES (?, ?, ?, ?)",
        events,
    )

    live_rows = [
        (class_ids[0], today.isoformat(), "09:00", "10:30", "live", "https://meet.example.com/circuits1"),
        (class_ids[1], today.isoformat(), "11:00", "12:30", "scheduled", "https://meet.example.com/signals"),
        (class_ids[2], (today + timedelta(days=1)).isoformat(), "14:00", "15:30", "scheduled", "https://meet.example.com/power"),
    ]
    conn.executemany(
        "INSERT INTO live_sessions (class_id, session_date, start_time, end_time, status, meeting_link) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        live_rows,
    )
    conn.commit()


# --- Classes ---

def get_all_classes():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM classes ORDER BY schedule_day, start_time").fetchall()
    conn.close()
    return rows


def get_class(class_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
    conn.close()
    return row


def add_class(data):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO classes (name, subject, instructor, schedule_day, start_time, end_time, description, color) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["name"], data["subject"], data["instructor"], data["schedule_day"],
            data["start_time"], data["end_time"], data.get("description", ""),
            data.get("color", "#C87F3E"),
        ),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def update_class(class_id, data):
    conn = get_connection()
    existing = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
    if not existing:
        conn.close()
        return
    merged = {**dict(existing), **data}
    conn.execute(
        "UPDATE classes SET name=?, subject=?, instructor=?, schedule_day=?, start_time=?, end_time=?, "
        "description=?, color=? WHERE id=?",
        (
            merged["name"], merged["subject"], merged["instructor"], merged["schedule_day"],
            merged["start_time"], merged["end_time"], merged.get("description", ""),
            merged.get("color", "#C87F3E"), class_id,
        ),
    )
    conn.commit()
    conn.close()


def delete_class(class_id):
    conn = get_connection()
    conn.execute("DELETE FROM classes WHERE id = ?", (class_id,))
    conn.commit()
    conn.close()


# --- Attention ---

def get_attention_sessions():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT a.*, c.name AS class_name
        FROM attention_sessions a
        LEFT JOIN classes c ON a.class_id = c.id
        ORDER BY a.session_date DESC, a.id DESC
        """
    ).fetchall()
    conn.close()
    return rows


def add_attention_session(data):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO attention_sessions (student_name, class_id, focus_score, session_date, duration_minutes, notes) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            data["student_name"], data.get("class_id"), data["focus_score"],
            data.get("session_date", date.today().isoformat()),
            data.get("duration_minutes", 0), data.get("notes", ""),
        ),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_attention_stats():
    conn = get_connection()
    row = conn.execute(
        "SELECT COUNT(*) AS total_sessions, AVG(focus_score) AS avg_focus, "
        "COUNT(DISTINCT student_name) AS students_tracked FROM attention_sessions"
    ).fetchone()
    recent = conn.execute(
        "SELECT AVG(focus_score) AS avg_focus FROM attention_sessions "
        "WHERE session_date >= date('now', '-2 day')"
    ).fetchone()
    conn.close()
    return {
        "total_sessions": row["total_sessions"] or 0,
        "avg_focus": round(row["avg_focus"], 1) if row["avg_focus"] is not None else 0,
        "students_tracked": row["students_tracked"] or 0,
        "recent_avg_focus": round(recent["avg_focus"], 1) if recent["avg_focus"] is not None else 0,
    }


# --- Calendar ---

def get_events_for_month(year, month):
    conn = get_connection()
    month_str = f"{year:04d}-{month:02d}"
    rows = conn.execute(
        "SELECT * FROM calendar_events WHERE event_date LIKE ? ORDER BY event_date",
        (f"{month_str}%",),
    ).fetchall()
    conn.close()
    return rows


def add_calendar_event(data):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO calendar_events (title, event_date, event_type, description) VALUES (?, ?, ?, ?)",
        (data["title"], data["event_date"], data.get("event_type", "general"), data.get("description", "")),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def delete_calendar_event(event_id):
    conn = get_connection()
    conn.execute("DELETE FROM calendar_events WHERE id = ?", (event_id,))
    conn.commit()
    conn.close()


# --- Live classes ---

def get_live_sessions_for_date(target_date):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT l.*, c.name AS class_name, c.subject AS subject, c.instructor AS instructor, c.color AS color
        FROM live_sessions l
        JOIN classes c ON l.class_id = c.id
        WHERE l.session_date = ?
        ORDER BY l.start_time
        """,
        (target_date,),
    ).fetchall()
    conn.close()
    return rows


def update_live_status(session_id, status):
    conn = get_connection()
    conn.execute("UPDATE live_sessions SET status = ? WHERE id = ?", (status, session_id))
    conn.commit()
    conn.close()
