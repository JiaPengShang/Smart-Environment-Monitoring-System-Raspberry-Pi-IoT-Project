"""
Temperature analysis module for the Smart Environment Monitoring System.

Provides spike/drop detection, trend identification, and basic threshold-
breach prediction using linear extrapolation over recent readings.

Author: Jiapeng Shang (23010093)
"""

from datetime import datetime

# Minimum absolute temperature change (°C) across the prediction window required
# before a prediction is considered meaningful.
_MIN_ABS_CHANGE_FOR_PREDICTION = 0.5

# Minimum rate of change (°C/min) required before a prediction is considered
# meaningful. Both conditions must be met to avoid noise-driven extrapolations
# (e.g. a 0.1°C oscillation over 12 seconds produces a 0.5°C/min rate that is
# mathematically large but physically insignificant sensor noise).
_MIN_RATE_FOR_PREDICTION = 0.5


def analyze_temperature(history, settings):
    """
    Analyze recent temperature history for anomalies, trends, and predictions.

    Args:
        history (list[dict]): Chronologically ordered readings (oldest first,
            newest last).  Each dict must contain at least ``"timestamp"``
            (ISO-format str) and ``"temperature"`` (float).
        settings (dict): Current warning thresholds.  Must include
            ``"temp_min"`` and ``"temp_max"`` (both float, in °C).

    Returns:
        dict: Analysis results with three keys:

        - **spike_drop** (*str*) — whether a sudden temperature change
          (>= 1 °C between consecutive readings) was detected.
        - **trend** (*str*) — whether the recent trajectory is consistently
          upward, downward, or stable (evaluated over the last 5 readings).
        - **prediction** (*str*) — estimated minutes until the temperature
          may breach a threshold, based on linear extrapolation of the
          rate of change over the most recent window.  Returns a stability
          message when the absolute change is below
          ``_MIN_ABS_CHANGE_FOR_PREDICTION`` (0.5°C) or the rate is below
          ``_MIN_RATE_FOR_PREDICTION`` (0.5°C/min) to avoid misleading
          extrapolations from sensor noise.
    """
    result = {
        "spike_drop": "Not enough data yet.",
        "trend": "Not enough data yet.",
        "prediction": "Not enough data yet."
    }

    if len(history) < 2:
        return result

    # --- Spike / Drop detection ---
    current_temp = history[-1]["temperature"]
    previous_temp = history[-2]["temperature"]
    diff = round(current_temp - previous_temp, 1)

    if diff >= 1.0:
        result["spike_drop"] = f"Sudden spike detected: +{diff}°C"
    elif diff <= -1.0:
        result["spike_drop"] = f"Sudden drop detected: {diff}°C"
    else:
        result["spike_drop"] = f"No sudden spike/drop. Latest change: {diff}°C"

    # --- Trend detection over most recent window ---
    recent = history[-5:] if len(history) >= 5 else history
    temps = [item["temperature"] for item in recent]

    positive_steps = 0
    negative_steps = 0

    for i in range(len(temps) - 1):
        if temps[i + 1] > temps[i]:
            positive_steps += 1
        elif temps[i + 1] < temps[i]:
            negative_steps += 1

    if positive_steps >= len(temps) - 2 and temps[-1] > temps[0]:
        result["trend"] = "Upward trend detected"
    elif negative_steps >= len(temps) - 2 and temps[-1] < temps[0]:
        result["trend"] = "Downward trend detected"
    else:
        result["trend"] = "No clear trend"

    # --- Linear-extrapolation prediction ---
    try:
        if len(recent) >= 2:
            t1 = datetime.fromisoformat(recent[0]["timestamp"])
            t2 = datetime.fromisoformat(recent[-1]["timestamp"])
            minutes = (t2 - t1).total_seconds() / 60.0

            if minutes <= 0:
                result["prediction"] = "Prediction unavailable: invalid time interval"
                return result

            temp_change = recent[-1]["temperature"] - recent[0]["temperature"]
            rate = temp_change / minutes  # degrees C per minute

            temp_max = settings["temp_max"]
            temp_min = settings["temp_min"]

            # Require both a minimum absolute change AND a minimum rate before
            # issuing a prediction.  Short polling intervals (e.g. 3 seconds)
            # can make tiny absolute changes (0.1°C sensor noise) appear as
            # large rates (0.5°C/min), producing misleading far-future
            # breach estimates.
            if abs(temp_change) < _MIN_ABS_CHANGE_FOR_PREDICTION or abs(rate) < _MIN_RATE_FOR_PREDICTION:
                result["prediction"] = (
                    f"Temperature is stable "
                    f"(change: {temp_change:+.2f}°C, rate: {rate:+.2f}°C/min). "
                    "No threshold breach expected soon."
                )
                return result

            if rate > 0 and current_temp < temp_max:
                mins_to_max = (temp_max - current_temp) / rate
                if mins_to_max > 0:
                    result["prediction"] = (
                        f"At current trend, temperature may exceed "
                        f"{temp_max}°C in about {mins_to_max:.1f} minutes"
                    )
                else:
                    result["prediction"] = "Temperature may exceed threshold very soon"

            elif rate < 0 and current_temp > temp_min:
                mins_to_min = (current_temp - temp_min) / abs(rate)
                if mins_to_min > 0:
                    result["prediction"] = (
                        f"At current trend, temperature may drop below "
                        f"{temp_min}°C in about {mins_to_min:.1f} minutes"
                    )
                else:
                    result["prediction"] = "Temperature may cross low threshold very soon"

            else:
                result["prediction"] = "No clear prediction at the moment"

    except Exception as e:
        result["prediction"] = f"Prediction error: {str(e)}"

    return result