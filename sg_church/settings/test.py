"""
Test settings for SG Church.

This module configures Django settings specifically for running tests.
It uses an in-memory SQLite database for fast test execution.
"""

import os

# Dev-only fallbacks so `base.py`'s hard requirements don't block test runs;
# DATABASES is fully overridden with SQLite below regardless.
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only-do-not-use-in-production")
os.environ.setdefault("DATABASE_PASSWORD", "unused-in-tests")

from .base import *  # noqa: E402,F401,F403

# Use SQLite for tests (file-based for compatibility)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",
    }
}

# Debug is False for tests
DEBUG = False

# Use a test-specific secret key
SECRET_KEY = "test-secret-key-for-testing-only-do-not-use-in-production"

# Test email backend (prints to console)
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Disable caching during tests
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# Password hashers - use fast hasher for tests
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Faster session engine
SESSION_ENGINE = "django.contrib.sessions.backends.cache"
SESSION_CACHE_ALIAS = "default"

# Disable logging during tests
LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "handlers": {
        "null": {
            "class": "logging.NullHandler",
        },
    },
    "root": {
        "handlers": ["null"],
        "level": "CRITICAL",
    },
}

# Test runner settings
TEST_RUNNER = "django.test.runner.DiscoverRunner"

# Allow all hosts during tests
ALLOWED_HOSTS = ["*"]

# CORS for testing
CORS_ALLOW_ALL_ORIGINS = True

# Celery - use synchronous mode for tests
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Rest Framework test settings
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
}

# Media files
MEDIA_ROOT = "/tmp/test_media"

# File storage
MEDIA_URL = "/media/"

