"""Settings for pytest: fast, no external services needed (CI provides Postgres via DATABASE_URL)."""

import os

# Decide before settings.py reads .env: only a DATABASE_URL set in the real environment (CI) counts.
_EXPLICIT_DATABASE_URL = os.environ.get("DATABASE_URL")
os.environ.setdefault("DEBUG", "False")
os.environ.setdefault("SECRET_KEY", "test-secret-key-only-for-tests")

from .settings import *  # noqa: E402,F401,F403

ALLOWED_HOSTS = ["testserver", "localhost"]
SECURE_SSL_REDIRECT = False

if not _EXPLICIT_DATABASE_URL:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
