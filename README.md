# Smart Environment Monitoring System

A Raspberry Pi-based prototype that monitors temperature, humidity, and atmospheric pressure using the Sense HAT. Sensor data is displayed in real time through a responsive web dashboard, stored in a local SQLite database, and analyzed for anomalies and trends.

## Features

- **Real-time monitoring** — temperature, humidity, and pressure updated every 3 seconds.
- **Historical visualization** — interactive Chart.js line graph of temperature history.
- **Customizable warning thresholds** — adjust min/max limits for all three metrics via a settings panel.
- **Dual warning display** — warnings appear on the web dashboard and the Sense HAT LED matrix.
- **Temperature analysis** — spike/drop detection, trend identification, and threshold-breach prediction.
- **Security** — password hashing, CSRF protection, rate-limited login, and security HTTP headers.
- **Resilience** — sensor fallback mechanism, comprehensive error logging, and graceful degradation.

## Prerequisites

- Raspberry Pi (any model with 40-pin GPIO header)
- Sense HAT (or Sense HAT Emulator for development)
- Python 3.9 or later

## Setup and Installation

These steps match a **tested Raspberry Pi OS** setup with a physical Sense HAT. The Sense HAT Python stack is tied to system libraries on Raspberry Pi OS; an isolated venv without system packages can fail to import `sense_hat` or native modules (e.g. RTIMU). Using `apt` for the system package and `--system-site-packages` avoids that.

1. **Clone** the project onto your Raspberry Pi:

   ```bash
   git clone https://github.com/JiaPengShang/Smart-Environment-Monitoring-System-Raspberry-Pi-IoT-Project.git
   cd Smart-Environment-Monitoring-System-Raspberry-Pi-IoT-Project
   ```

2. **Install system packages** (Sense HAT support and venv tooling):

   ```bash
   sudo apt update
   sudo apt install -y sense-hat python3-venv
   ```

3. **Create a virtual environment** that can use the system-installed Sense HAT libraries. If an old `venv` folder already exists from a previous attempt without `--system-site-packages`, remove it first (`rm -rf venv`).

   ```bash
   python3 -m venv --system-site-packages venv
   source venv/bin/activate
   ```

4. **Install Python dependencies** for the web application (Flask, CSRF, rate limiting, etc.):

   ```bash
   python -m pip install -r requirements.txt
   ```

5. **(Optional) Configure environment variables** for production use:

   ```bash
   export APP_SECRET_KEY="your-random-secret-key"
   export ADMIN_USERNAME="your-admin-name"
   export ADMIN_PASSWORD="your-strong-password"
   ```

   If these are not set, the application falls back to development defaults.

## Running the Application

```bash
python app.py
```

The web interface will be available at `http://<raspberry-pi-ip>:5000`.

**Note:** The physical Sense HAT is expected to be available through Raspberry Pi OS packages. The venv uses `--system-site-packages` so the app can import `sense_hat` and system libraries while keeping Flask-related packages inside the venv.

## Project Structure

| File / Directory   | Description                                          |
|--------------------|------------------------------------------------------|
| `app.py`           | Flask application — routes, APIs, CSRF, rate limiting |
| `config.py`        | Application secrets and admin credentials             |
| `database.py`      | SQLite operations — readings, settings, error logs    |
| `sensor.py`        | Sense HAT reading with validation and fallback        |
| `analysis.py`      | Temperature trend analysis and prediction             |
| `templates/`       | Jinja2 HTML templates (dashboard, login, settings)    |
| `static/style.css` | Stylesheet for the web interface                      |
| `requirements.txt` | Python package dependencies                           |
| `environment.db`   | SQLite database (created on first run)                |
| `test_save.py`     | Quick integration smoke test                          |

## User Manual

### Dashboard

Open `http://<raspberry-pi-ip>:5000` in any modern browser. The dashboard displays:

- **Real-time readings** for temperature (°C), humidity (%), and pressure (hPa).
- **Sensor status** indicator — green for live, orange for fallback, red for error.
- **Warnings** — a red alert box appears whenever a reading is outside its threshold.
- **Temperature history chart** — an interactive line graph of recent readings.
- **Temperature analysis** — spike/drop detection, trend direction, and threshold prediction.

### Adjusting Warning Thresholds

1. Click **Login** on the dashboard and enter admin credentials.
   - Default username: `admin`
   - Default password: `admin123`
2. Navigate to **Settings**.
3. Adjust the minimum and maximum values for temperature, humidity, and pressure.
4. Click **Save Settings** — changes take effect on the next data refresh cycle (3 seconds).

### Sense HAT LED Indicators

| LED Letter | Colour | Meaning                        |
|------------|--------|--------------------------------|
| O          | Green  | All readings within thresholds |
| T          | Red    | Temperature out of range       |
| H          | Red    | Humidity out of range          |
| P          | Red    | Pressure out of range          |
| W          | Red    | Multiple warnings active       |

## Troubleshooting

| Issue                        | Possible Solution                                                        |
|------------------------------|--------------------------------------------------------------------------|
| Sense HAT not detected       | Ensure the HAT is firmly seated on the GPIO header; run `sudo apt install -y sense-hat` |
| `ModuleNotFoundError` / RTIMU errors | Use `python3 -m venv --system-site-packages venv` and `sudo apt install -y sense-hat`; then `source venv/bin/activate` |
| `ModuleNotFoundError` (Flask) | Activate the virtual environment: `source venv/bin/activate`             |
| Database locked              | Stop other processes using `environment.db`; restart the application     |
| Login fails                  | Verify `ADMIN_USERNAME` and `ADMIN_PASSWORD` environment variables       |
| Web page not loading         | Confirm Flask is running on port 5000; check firewall / network settings |
| Stale readings (fallback)    | Check the sensor status indicator; reconnect or restart the Sense HAT    |
| CSRF token error on settings | Clear browser cookies and log in again                                   |

## Author

Jiapeng Shang
