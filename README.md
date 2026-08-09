# EngVoltx Study

A small Flask app for an electrical-engineering study platform: class schedule,
live-session status, a focus/attention log, a term calendar, and a DC
series/parallel circuit solver.

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

The first run creates `engvoltx.db` (SQLite) next to `app.py` and seeds it
with a few demo classes, sessions, and events so the app isn't empty. Delete
`engvoltx.db` any time to reset to a clean seeded state.

## Structure

- `app.py` — routes and JSON API
- `database.py` — SQLite schema, queries, demo-data seeding
- `templates/` — Jinja pages (dashboard, classes, live classes, calendar, attention, circuit lab)
- `static/css/style.css` — theme
- `static/js/` — per-page fetch/render logic
