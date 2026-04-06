"""
Configuration module for the Smart Environment Monitoring System.

Loads application secrets and admin credentials from environment variables,
falling back to development defaults when the variables are not set.
The raw admin password is hashed at import time so that only the hash
is kept in memory during application runtime.

Author: Jiapeng Shang (23010093)
"""

import os
from werkzeug.security import generate_password_hash

SECRET_KEY = os.environ.get("APP_SECRET_KEY", "change-this-secret-key")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")

_raw_password = os.environ.get("ADMIN_PASSWORD", "admin123")
ADMIN_PASSWORD_HASH = generate_password_hash(_raw_password)
del _raw_password
