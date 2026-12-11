"""Settings for the test suite: SQLite by default, Postgres when DATABASE_URL is set (CI)."""
import os

os.environ.setdefault('TESTING', 'true')
os.environ.setdefault('ENABLE_SCHEDULER', 'false')

from .settings import *  # noqa: E402,F401,F403

if not os.environ.get('DATABASE_URL'):
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
REST_FRAMEWORK = {**REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': {'login': '1000/min'}}
MIDDLEWARE = [m for m in MIDDLEWARE if 'whitenoise' not in m]
