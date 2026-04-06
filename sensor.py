"""
Sensor module for the Smart Environment Monitoring System.

Reads temperature, humidity, and pressure from the Raspberry Pi Sense HAT.
Includes broad-range validation and a fallback mechanism that returns the
last known-good reading when the hardware produces invalid or out-of-range
values.

Author: Jiapeng Shang (23010093)
"""

from datetime import datetime

try:
    from sense_hat import SenseHat
    sense = SenseHat()
    _SENSE_AVAILABLE = True
except Exception:
    sense = None
    _SENSE_AVAILABLE = False

_last_valid_reading = None


def _is_valid_reading(temperature, humidity, pressure):
    """
    Validate that raw sensor values fall within physically plausible ranges.

    These are broad hardware-validity bounds, **not** the user-configurable
    warning thresholds stored in the database.

    Args:
        temperature (float): Temperature reading in °C.
        humidity (float): Relative humidity reading in %.
        pressure (float): Atmospheric pressure reading in hPa.

    Returns:
        bool: True if all values are within acceptable sensor ranges.
    """
    return (
        -20.0 <= temperature <= 80.0 and
        0.0 <= humidity <= 100.0 and
        300.0 <= pressure <= 1200.0
    )


def read_sensor_data():
    """
    Read environmental data from the physical Sense HAT.

    Returns:
        dict: A dictionary with the following keys:

        - **temperature** (*float*) — temperature in °C.
        - **humidity** (*float*) — relative humidity in %.
        - **pressure** (*float*) — atmospheric pressure in hPa.
        - **timestamp** (*str*) — ISO-format capture time.
        - **sensor_status** (*str*) — ``"live"`` for a fresh reading or
          ``"fallback"`` when the cached previous reading is used.
        - **sensor_error** (*str*, optional) — present only on fallback,
          describes the original error.

    Raises:
        RuntimeError: If the sensor fails and no previous valid reading
            is available as a fallback.
    """
    global _last_valid_reading

    if not _SENSE_AVAILABLE:
        raise RuntimeError(
            "Sense HAT is not available. Ensure the hardware is connected "
            "and the sense-hat package is installed."
        )

    try:
        temperature = round(sense.get_temperature(), 1)
        humidity = round(sense.get_humidity(), 1)
        pressure = round(sense.get_pressure(), 1)

        if not _is_valid_reading(temperature, humidity, pressure):
            raise ValueError(
                f"Invalid sensor values: temp={temperature}, hum={humidity}, pressure={pressure}"
            )

        reading = {
            "temperature": temperature,
            "humidity": humidity,
            "pressure": pressure,
            "timestamp": datetime.now().isoformat(),
            "sensor_status": "live"
        }

        _last_valid_reading = reading
        return reading

    except Exception as e:
        if _last_valid_reading is not None:
            fallback = _last_valid_reading.copy()
            fallback["timestamp"] = datetime.now().isoformat()
            fallback["sensor_status"] = "fallback"
            fallback["sensor_error"] = str(e)
            return fallback

        raise RuntimeError(f"Sensor read failed and no fallback available: {str(e)}")


if __name__ == "__main__":
    data = read_sensor_data()
    print("Temperature:", data["temperature"], "°C")
    print("Humidity:", data["humidity"], "%")
    print("Pressure:", data["pressure"], "hPa")
    print("Sensor status:", data["sensor_status"])
    if "sensor_error" in data:
        print("Sensor error:", data["sensor_error"])