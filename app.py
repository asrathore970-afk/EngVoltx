"""EngVoltx Study — Electrical Engineering learning platform."""

from datetime import date, datetime

from flask import Flask, jsonify, redirect, render_template, request, url_for

import database as db

app = Flask(__name__)
app.config["SECRET_KEY"] = "engvoltx-dev-key"


@app.before_request
def setup():
    db.init_db()


# --- Pages ---

@app.route("/")
def dashboard():
    today = date.today()
    live = db.get_live_sessions_for_date(today.isoformat())
    stats = db.get_attention_stats()
    classes = db.get_all_classes()
    events = db.get_events_for_month(today.year, today.month)
    today_events = [e for e in events if e["event_date"] == today.isoformat()]
    return render_template(
        "index.html",
        live_sessions=live,
        stats=stats,
        class_count=len(classes),
        today_events=today_events,
        today=today,
    )


@app.route("/classes")
def classes_page():
    return render_template("classes.html", classes=db.get_all_classes())


@app.route("/attention")
def attention_page():
    return render_template(
        "attention.html",
        sessions=db.get_attention_sessions(),
        stats=db.get_attention_stats(),
    )


@app.route("/circuit")
def circuit_page():
    return render_template("circuit.html")


@app.route("/calendar")
def calendar_page():
    today = date.today()
    return render_template(
        "calendar.html",
        year=today.year,
        month=today.month,
        events=db.get_events_for_month(today.year, today.month),
    )


@app.route("/live-classes")
def live_classes_page():
    target = request.args.get("date", date.today().isoformat())
    return render_template(
        "live_classes.html",
        sessions=db.get_live_sessions_for_date(target),
        classes=db.get_all_classes(),
        selected_date=target,
    )


# --- API: Classes ---

@app.route("/api/classes", methods=["GET"])
def api_classes():
    return jsonify([dict(c) for c in db.get_all_classes()])


@app.route("/api/classes", methods=["POST"])
def api_add_class():
    data = request.get_json(force=True)
    required = ["name", "subject", "instructor", "schedule_day", "start_time", "end_time"]
    if not all(data.get(k) for k in required):
        return jsonify({"error": "Missing required fields"}), 400
    cid = db.add_class(data)
    return jsonify({"id": cid, "message": "Class created"}), 201


@app.route("/api/classes/<int:class_id>", methods=["PUT"])
def api_update_class(class_id):
    data = request.get_json(force=True)
    if not db.get_class(class_id):
        return jsonify({"error": "Not found"}), 404
    db.update_class(class_id, data)
    return jsonify({"message": "Class updated"})


@app.route("/api/classes/<int:class_id>", methods=["DELETE"])
def api_delete_class(class_id):
    if not db.get_class(class_id):
        return jsonify({"error": "Not found"}), 404
    db.delete_class(class_id)
    return jsonify({"message": "Class deleted"})


# --- API: Attention ---

@app.route("/api/attention", methods=["GET"])
def api_attention():
    return jsonify([dict(s) for s in db.get_attention_sessions()])


@app.route("/api/attention", methods=["POST"])
def api_add_attention():
    data = request.get_json(force=True)
    if not data.get("student_name") or data.get("focus_score") is None:
        return jsonify({"error": "student_name and focus_score required"}), 400
    try:
        focus_score = float(data["focus_score"])
    except (TypeError, ValueError):
        return jsonify({"error": "focus_score must be a number"}), 400
    if not 0 <= focus_score <= 100:
        return jsonify({"error": "focus_score must be between 0 and 100"}), 400
    data["focus_score"] = focus_score
    sid = db.add_attention_session(data)
    return jsonify({"id": sid, "message": "Session recorded"}), 201


@app.route("/api/attention/stats")
def api_attention_stats():
    return jsonify(db.get_attention_stats())


# --- API: Calendar ---

@app.route("/api/calendar/<int:year>/<int:month>")
def api_calendar(year, month):
    if not 1 <= month <= 12:
        return jsonify({"error": "month must be between 1 and 12"}), 400
    return jsonify([dict(e) for e in db.get_events_for_month(year, month)])


@app.route("/api/calendar", methods=["POST"])
def api_add_event():
    data = request.get_json(force=True)
    if not data.get("title") or not data.get("event_date"):
        return jsonify({"error": "title and event_date required"}), 400
    eid = db.add_calendar_event(data)
    return jsonify({"id": eid, "message": "Event created"}), 201


@app.route("/api/calendar/<int:event_id>", methods=["DELETE"])
def api_delete_event(event_id):
    db.delete_calendar_event(event_id)
    return jsonify({"message": "Event deleted"})


# --- API: Live classes ---

@app.route("/api/live-classes")
def api_live_classes():
    target = request.args.get("date", date.today().isoformat())
    return jsonify([dict(s) for s in db.get_live_sessions_for_date(target)])


@app.route("/api/live-classes/<int:session_id>/status", methods=["PATCH"])
def api_live_status(session_id):
    data = request.get_json(force=True)
    status = data.get("status")
    if status not in ("scheduled", "live", "ended"):
        return jsonify({"error": "Invalid status"}), 400
    db.update_live_status(session_id, status)
    return jsonify({"message": "Status updated"})


# --- API: Circuit simulation ---

@app.route("/api/circuit/simulate", methods=["POST"])
def api_circuit_simulate():
    """Calculate series or parallel DC circuit values."""
    data = request.get_json(force=True)

    try:
        voltage = float(data.get("voltage", 12))
    except (TypeError, ValueError):
        return jsonify({"error": "voltage must be a number"}), 400
    if voltage <= 0:
        return jsonify({"error": "voltage must be greater than 0"}), 400

    mode = data.get("mode", "series")
    if mode not in ("series", "parallel"):
        return jsonify({"error": "mode must be 'series' or 'parallel'"}), 400

    try:
        resistors = [float(r) for r in data.get("resistors", [100]) if float(r) > 0]
    except (TypeError, ValueError):
        return jsonify({"error": "resistors must be numbers"}), 400

    if not resistors:
        return jsonify({"error": "At least one resistor required"}), 400

    if mode == "series":
        total_r = sum(resistors)
        currents = [voltage / total_r] * len(resistors)
        voltages = [currents[0] * r for r in resistors]
        powers = [v * i for v, i in zip(voltages, currents)]
    else:
        reciprocals = sum(1 / r for r in resistors)
        total_r = 1 / reciprocals
        total_i = voltage / total_r
        currents = [total_i] * len(resistors)
        voltages = [voltage] * len(resistors)
        powers = [v * i for v, i in zip(voltages, currents)]

    return jsonify({
        "mode": mode,
        "voltage": voltage,
        "resistors": resistors,
        "total_resistance": round(total_r, 4),
        "total_current": round(total_i if mode == "parallel" else currents[0], 6),
        "branch_currents": [round(c, 6) for c in currents],
        "branch_voltages": [round(v, 4) for v in voltages],
        "branch_powers": [round(p, 4) for p in powers],
        "total_power": round(sum(powers), 4),
    })


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
