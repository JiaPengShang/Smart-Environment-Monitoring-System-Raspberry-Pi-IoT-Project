"""
Main application module for the Smart Environment Monitoring System.

Provides Flask routes for the dashboard, authentication, settings management,
and JSON APIs consumed by the real-time frontend.  Integrates CSRF protection,
login rate-limiting, and secure password verification.

Author: Jiapeng Shang (23010093)
"""

from datetime import timedelta
from functools import wraps
from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import check_password_hash

from config import SECRET_KEY, ADMIN_USERNAME, ADMIN_PASSWORD_HASH
from sensor import sense, _SENSE_AVAILABLE, read_sensor_data
from database import (
    init_db,
    insert_reading,
    get_latest_readings,
    get_settings,
    update_settings,
    log_error,
    get_recent_errors
)
from analysis import analyze_temperature

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Sessions expire after 30 minutes of inactivity.
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)

csrf = CSRFProtect(app)
# No global default limit: the dashboard polls /api/* every 3s (~3600 req/hour).
# Rate limiting is applied only to /login (see @limiter.limit below).
limiter = Limiter(get_remote_address, app=app)

init_db()


def login_required(view_func):
    """
    Decorator that redirects unauthenticated users to the login page.

    Args:
        view_func: The Flask view function to protect.

    Returns:
        function: Wrapped view that checks ``session["logged_in"]``.
    """
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)
    return wrapped_view


@app.after_request
def add_security_headers(response):
    """
    Append security-related HTTP headers to every response.

    Mitigates MIME-sniffing, clickjacking, referrer leakage, and
    sensitive-data caching.
    """
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


def build_warnings(data, settings):
    """
    Compare current sensor readings against user-defined thresholds.

    Args:
        data (dict): Sensor reading with keys ``temperature``, ``humidity``,
            ``pressure``, and optionally ``sensor_status``.
        settings (dict): Threshold values with keys ``temp_min``, ``temp_max``,
            ``hum_min``, ``hum_max``, ``press_min``, ``press_max``.

    Returns:
        list[str]: Human-readable warning messages (empty when all normal).
    """
    warnings = []

    if data["temperature"] < settings["temp_min"] or data["temperature"] > settings["temp_max"]:
        warnings.append(
            f"Temperature warning: {data['temperature']}°C is outside "
            f"{settings['temp_min']}°C to {settings['temp_max']}°C"
        )

    if data["humidity"] < settings["hum_min"] or data["humidity"] > settings["hum_max"]:
        warnings.append(
            f"Humidity warning: {data['humidity']}% is outside "
            f"{settings['hum_min']}% to {settings['hum_max']}%"
        )

    if data["pressure"] < settings["press_min"] or data["pressure"] > settings["press_max"]:
        warnings.append(
            f"Pressure warning: {data['pressure']} hPa is outside "
            f"{settings['press_min']} to {settings['press_max']} hPa"
        )

    if data.get("sensor_status") == "fallback":
        warnings.insert(
            0, "Sensor reliability warning: using last valid reading due to sensor read issue."
        )

    return warnings


def update_hat_display(warnings):
    """
    Show a single-letter status indicator on the Sense HAT LED matrix.

    Displays green ``O`` when all readings are normal, or a red letter
    identifying the warning category: ``T`` for temperature, ``H`` for
    humidity, ``P`` for pressure, or ``W`` when multiple warnings are active.

    Uses the shared ``sense`` instance imported from the sensor module to
    avoid creating a duplicate SenseHat object.  Does nothing when the
    Sense HAT hardware is unavailable.

    Args:
        warnings (list[str]): Current warning messages from ``build_warnings()``.
    """
    if not _SENSE_AVAILABLE:
        return

    try:
        if not warnings:
            sense.show_letter("O", text_colour=(0, 255, 0), back_colour=(0, 0, 0))
            return

        if len(warnings) > 1:
            sense.show_letter("W", text_colour=(255, 0, 0), back_colour=(0, 0, 0))
            return

        warning = warnings[0]

        if warning.startswith("Temperature"):
            sense.show_letter("T", text_colour=(255, 0, 0), back_colour=(0, 0, 0))
        elif warning.startswith("Humidity"):
            sense.show_letter("H", text_colour=(255, 0, 0), back_colour=(0, 0, 0))
        elif warning.startswith("Pressure"):
            sense.show_letter("P", text_colour=(255, 0, 0), back_colour=(0, 0, 0))
        else:
            sense.show_letter("W", text_colour=(255, 0, 0), back_colour=(0, 0, 0))
    except Exception as e:
        log_error("sense_hat_display", str(e))


@app.route("/")
def index():
    """Render the main dashboard page with real-time sensor data."""
    return render_template("index.html", logged_in=session.get("logged_in", False))


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    """
    Handle user authentication.

    GET  — display the login form.
    POST — validate credentials and create a session on success.
    Rate-limited to 5 attempts per minute to deter brute-force attacks.
    Sessions are marked permanent so the 30-minute inactivity timeout applies.
    """
    error = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if username == ADMIN_USERNAME and check_password_hash(ADMIN_PASSWORD_HASH, password):
            session.clear()           # Prevent session fixation
            session.permanent = True  # Apply PERMANENT_SESSION_LIFETIME timeout
            session["logged_in"] = True
            session["username"] = username
            return redirect(url_for("settings_page"))
        else:
            error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    """Clear the current session and redirect to the dashboard."""
    session.clear()
    return redirect(url_for("index"))


@app.route("/settings")
@login_required
def settings_page():
    """Render the threshold settings page (login required)."""
    return render_template("settings.html", logged_in=session.get("logged_in", False))


@app.route("/api/current")
def api_current():
    """
    Return the latest sensor reading, warnings, and sensor status as JSON.

    Also persists the reading in the database and updates the Sense HAT
    LED display to reflect the current warning state.
    """
    try:
        data = read_sensor_data()
    except Exception as e:
        log_error("sensor", str(e))
        return jsonify({
            "error": "Sensor read failed.",
            "temperature": None,
            "humidity": None,
            "pressure": None,
            "warnings": ["Sensor read failed and no fallback reading is available."],
            "sensor_status": "error"
        }), 500

    try:
        insert_reading(
            data["temperature"],
            data["humidity"],
            data["pressure"],
            data.get("sensor_status", "live")
        )
    except Exception as e:
        log_error("database_insert", str(e))

    try:
        settings = get_settings()
    except Exception as e:
        log_error("settings_read", str(e))
        settings = {
            "temp_min": 0.0,
            "temp_max": 40.0,
            "hum_min": 10.0,
            "hum_max": 90.0,
            "press_min": 970.0,
            "press_max": 1030.0
        }

    warnings = build_warnings(data, settings)
    update_hat_display(warnings)

    return jsonify({
        "temperature": data["temperature"],
        "humidity": data["humidity"],
        "pressure": data["pressure"],
        "warnings": warnings,
        "sensor_status": data.get("sensor_status", "live"),
        "sensor_error": data.get("sensor_error", "")
    })


@app.route("/api/history")
def api_history():
    """
    Return the most recent 20 sensor readings as a JSON array.

    Each entry contains ``timestamp``, ``temperature``, ``humidity``,
    ``pressure``, and ``sensor_status`` fields.
    """
    try:
        rows = get_latest_readings(20)
    except Exception as e:
        log_error("history_read", str(e))
        return jsonify([])

    history = []
    for row in rows:
        history.append({
            "timestamp": row[0],
            "temperature": row[1],
            "humidity": row[2],
            "pressure": row[3],
            "sensor_status": row[4] if len(row) > 4 else "live"
        })

    return jsonify(history)


@app.route("/api/analysis")
def api_analysis():
    """
    Perform temperature data analysis and return results as JSON.

    Includes spike/drop detection, trend identification, and a simple
    linear prediction of when thresholds may be breached.
    """
    try:
        rows = get_latest_readings(20)

        history = []
        for row in rows:
            history.append({
                "timestamp": row[0],
                "temperature": row[1],
                "humidity": row[2],
                "pressure": row[3],
                "sensor_status": row[4] if len(row) > 4 else "live"
            })

        history.reverse()

        settings = get_settings()
        result = analyze_temperature(history, settings)
        return jsonify(result)

    except Exception as e:
        log_error("analysis", str(e))
        return jsonify({
            "spike_drop": "Analysis unavailable.",
            "trend": "Analysis unavailable.",
            "prediction": "Analysis unavailable."
        })


@app.route("/api/settings", methods=["GET"])
def api_get_settings():
    """Return the current warning thresholds as JSON (login required)."""
    if not session.get("logged_in"):
        return jsonify({"error": "Unauthorized"}), 401

    try:
        return jsonify(get_settings())
    except Exception as e:
        log_error("settings_get", str(e))
        return jsonify({"error": "Failed to load settings."}), 500


@app.route("/api/settings", methods=["POST"])
def api_update_settings():
    """
    Update warning thresholds from a JSON payload (login required).

    Validates that each minimum value is strictly less than its
    corresponding maximum before persisting the change.  Internal error
    details are written to the error log rather than returned to the
    client to avoid leaking implementation information.
    """
    if not session.get("logged_in"):
        return jsonify({"error": "Unauthorized"}), 401

    try:
        data = request.get_json()

        temp_min = float(data["temp_min"])
        temp_max = float(data["temp_max"])
        hum_min = float(data["hum_min"])
        hum_max = float(data["hum_max"])
        press_min = float(data["press_min"])
        press_max = float(data["press_max"])

        if temp_min >= temp_max:
            return jsonify({"error": "Temperature min must be less than max."}), 400
        if hum_min >= hum_max:
            return jsonify({"error": "Humidity min must be less than max."}), 400
        if press_min >= press_max:
            return jsonify({"error": "Pressure min must be less than max."}), 400

        update_settings(temp_min, temp_max, hum_min, hum_max, press_min, press_max)

        return jsonify({
            "message": "Settings updated successfully.",
            "settings": get_settings()
        })

    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Invalid settings data. Please check all fields."}), 400
    except Exception as e:
        log_error("settings_update", str(e))
        return jsonify({"error": "Failed to save settings. Please try again."}), 500


@app.route("/api/status")
def api_status():
    """Return a system health summary including recent error log entries."""
    try:
        errors = get_recent_errors(5)
        formatted_errors = [
            {
                "timestamp": row[0],
                "component": row[1],
                "message": row[2]
            }
            for row in errors
        ]

        return jsonify({
            "status": "ok",
            "recent_errors": formatted_errors
        })
    except Exception as e:
        return jsonify({
            "status": "degraded",
            "recent_errors": [],
            "error": str(e)
        }), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)