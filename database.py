"""
Database module for the Smart Environment Monitoring System.

Manages SQLite storage for sensor readings, user-configurable warning
thresholds, and system error logs.  All public functions obtain their
own connection via a context manager so callers never need to handle
connection lifecycle directly.

Author: Jiapeng Shang (23010093)
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime

DB_NAME = "environment.db"

DEFAULT_SETTINGS = {
    "temp_min": 0.0,
    "temp_max": 40.0,
    "hum_min": 10.0,
    "hum_max": 90.0,
    "press_min": 970.0,
    "press_max": 1030.0
}


@contextmanager
def get_connection():
    """
    Provide a transactional SQLite connection as a context manager.

    Yields:
        sqlite3.Connection: An open database connection.

    The connection is automatically closed when the context exits,
    preventing resource leaks under both normal and error conditions.
    """
    conn = sqlite3.connect(DB_NAME)
    try:
        yield conn
    finally:
        conn.close()


def _column_exists(cursor, table_name, column_name):
    """
    Check whether a column exists in a given SQLite table.

    Args:
        cursor (sqlite3.Cursor): An active database cursor.
        table_name (str): Name of the table to inspect.
        column_name (str): Name of the column to look for.

    Returns:
        bool: True if the column exists, False otherwise.
    """
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    return any(col[1] == column_name for col in columns)


def init_db():
    """
    Initialize the database schema.

    Creates the ``readings``, ``settings``, and ``error_logs`` tables if
    they do not already exist, applies any pending schema migrations
    (e.g. adding the ``sensor_status`` column), and inserts the default
    warning thresholds when the settings table is empty.
    """
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                temperature REAL NOT NULL,
                humidity REAL NOT NULL,
                pressure REAL NOT NULL
            )
        """)

        if not _column_exists(cursor, "readings", "sensor_status"):
            cursor.execute("""
                ALTER TABLE readings
                ADD COLUMN sensor_status TEXT DEFAULT 'live'
            """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                temp_min REAL NOT NULL,
                temp_max REAL NOT NULL,
                hum_min REAL NOT NULL,
                hum_max REAL NOT NULL,
                press_min REAL NOT NULL,
                press_max REAL NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS error_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                component TEXT NOT NULL,
                message TEXT NOT NULL
            )
        """)

        cursor.execute("SELECT COUNT(*) FROM settings")
        count = cursor.fetchone()[0]

        if count == 0:
            cursor.execute("""
                INSERT INTO settings (
                    id, temp_min, temp_max, hum_min, hum_max, press_min, press_max
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                1,
                DEFAULT_SETTINGS["temp_min"],
                DEFAULT_SETTINGS["temp_max"],
                DEFAULT_SETTINGS["hum_min"],
                DEFAULT_SETTINGS["hum_max"],
                DEFAULT_SETTINGS["press_min"],
                DEFAULT_SETTINGS["press_max"]
            ))

        conn.commit()


def insert_reading(temperature, humidity, pressure, sensor_status="live"):
    """
    Insert a new sensor reading into the database.

    Args:
        temperature (float): Temperature in degrees Celsius.
        humidity (float): Relative humidity as a percentage.
        pressure (float): Atmospheric pressure in hPa.
        sensor_status (str): ``"live"`` for a direct hardware reading or
            ``"fallback"`` when the value comes from a cached previous reading.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO readings (timestamp, temperature, humidity, pressure, sensor_status)
            VALUES (?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            temperature,
            humidity,
            pressure,
            sensor_status
        ))
        conn.commit()


def get_latest_readings(limit=10):
    """
    Retrieve the most recent sensor readings.

    Args:
        limit (int): Maximum number of rows to return (default 10).

    Returns:
        list[tuple]: Rows of ``(timestamp, temperature, humidity, pressure,
        sensor_status)`` ordered from newest to oldest.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, temperature, humidity, pressure, sensor_status
            FROM readings
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
        return cursor.fetchall()


def get_settings():
    """
    Load the current warning thresholds from the database.

    Returns:
        dict: Keys are ``temp_min``, ``temp_max``, ``hum_min``, ``hum_max``,
        ``press_min``, ``press_max`` — all float values.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT temp_min, temp_max, hum_min, hum_max, press_min, press_max
            FROM settings
            WHERE id = 1
        """)
        row = cursor.fetchone()
        return {
            "temp_min": row[0],
            "temp_max": row[1],
            "hum_min": row[2],
            "hum_max": row[3],
            "press_min": row[4],
            "press_max": row[5]
        }


def update_settings(temp_min, temp_max, hum_min, hum_max, press_min, press_max):
    """
    Persist new warning thresholds chosen by the user.

    Args:
        temp_min (float): Minimum safe temperature in °C.
        temp_max (float): Maximum safe temperature in °C.
        hum_min (float): Minimum safe humidity in %.
        hum_max (float): Maximum safe humidity in %.
        press_min (float): Minimum safe pressure in hPa.
        press_max (float): Maximum safe pressure in hPa.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE settings
            SET temp_min = ?, temp_max = ?, hum_min = ?, hum_max = ?, press_min = ?, press_max = ?
            WHERE id = 1
        """, (temp_min, temp_max, hum_min, hum_max, press_min, press_max))
        conn.commit()


def log_error(component, message):
    """
    Record a system error for later diagnostics.

    Args:
        component (str): Subsystem that raised the error
            (e.g. ``"sensor"``, ``"database_insert"``).
        message (str): Human-readable error description.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO error_logs (timestamp, component, message)
            VALUES (?, ?, ?)
        """, (datetime.now().isoformat(), component, message))
        conn.commit()


def get_recent_errors(limit=10):
    """
    Retrieve the most recent error log entries.

    Args:
        limit (int): Maximum number of entries to return (default 10).

    Returns:
        list[tuple]: Rows of ``(timestamp, component, message)`` ordered
        from newest to oldest.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, component, message
            FROM error_logs
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
        return cursor.fetchall()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
    print("Current settings:", get_settings())
