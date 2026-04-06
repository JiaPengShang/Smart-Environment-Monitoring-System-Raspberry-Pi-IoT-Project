"""
Quick integration test: read one sensor sample, store it, and print recent rows.

Author: Jiapeng Shang (23010093)
"""

from sensor import read_sensor_data
from database import init_db, insert_reading, get_latest_readings

init_db()

data = read_sensor_data()
insert_reading(
    data["temperature"],
    data["humidity"],
    data["pressure"],
    data.get("sensor_status", "live")
)

print("Saved one reading:")
print(data)

print("\nLatest readings:")
rows = get_latest_readings(5)
for row in rows:
    print(row)
