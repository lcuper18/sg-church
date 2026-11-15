"""
Django base settings for SG Church project.
"""

import os
import tempfile
from pathlib import Path

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# SECURITY
# No insecure fallbacks here: local.py/test.py/standalone.py set their own
# safe development defaults, and production-like settings must come from the
# environment. Failing loudly beats silently running with DEBUG on or a
# guessable SECRET_KEY.
try:
    SECRET_KEY = os.environ["SECRET_KEY"]
except KeyError as exc:
    raise RuntimeError(
        "SECRET_KEY environment variable is not set. Copy .env.example to "
        ".env and set a real secret key before running the app."
    ) from exc
DEBUG = os.environ.get("DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = [h for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h]

# Application definition
INSTALLED_APPS = [
    # Django apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    # Third party
    "rest_framework",
    "corsheaders",
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "allauth.socialaccount",
    # Local apps
    "core",
    "tenants",
    "members",
    "finance",
    "emails",
    "notifications",
    "education",
    "events",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "tenants.middleware.TenantMiddleware",
    # Last, so signal handlers can tell which user is acting (see core.audit).
    "core.audit.AuditContextMiddleware",
]

ROOT_URLCONF = "sg_church.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.support_donations",
            ],
        },
    },
]

WSGI_APPLICATION = "sg_church.wsgi.application"

# Database
# No default password: a well-known default ("postgres") is a real risk if
# someone forgets to configure .env. local.py/docker-compose.dev.yml provide
# their own explicit (non-production) credentials.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DATABASE_NAME", "sgchurch"),
        "USER": os.environ.get("DATABASE_USER", "postgres"),
        "PASSWORD": os.environ["DATABASE_PASSWORD"],
        "HOST": os.environ.get("DATABASE_HOST", "localhost"),
        "PORT": os.environ.get("DATABASE_PORT", "5432"),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "es"
TIME_ZONE = "America/New_York"
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Media files
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Site ID for django-allauth
SITE_ID = 1

# Custom user model
AUTH_USER_MODEL = "members.User"

# django-allauth settings
ACCOUNT_AUTHENTICATION_METHOD = "email"
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_USERNAME_REQUIRED = False
ACCOUNT_EMAIL_VERIFICATION = "optional"
ACCOUNT_SIGNUP_PASSWORD_ENTER_TWICE = False
ACCOUNT_SESSION_REMEMBER = True
ACCOUNT_AUTHENTICATED_LOGIN_REDIRECTS = True
ACCOUNT_ADAPTER = "core.adapters.AccountAdapter"

# Brute-force protection (allauth keeps the counters in the cache; production uses a
# cache shared by every worker, see production.py). `ip` limits one address, `key`
# limits one e-mail address however many addresses the attempts come from.
ACCOUNT_RATE_LIMITS = {
    "login_failed": "10/m/ip,5/5m/key",  # wrong passwords
    "reset_password": "10/m/ip,3/m/key",  # asking for a reset e-mail
    "reset_password_from_key": "20/m/ip",
    "signup": "20/m/ip",
}
# How many reverse proxies sit in front of the app (they append the client's address to
# X-Forwarded-For). 0 = trust nothing and use the connecting address.
TRUSTED_PROXY_COUNT = int(os.environ.get("TRUSTED_PROXY_COUNT", "0"))

# Two-step verification (authenticator app + recovery codes). Changing it, or
# viewing the recovery codes, asks for the password again if the login is older than 5 min.
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
MFA_TOTP_ISSUER = "SG Church"
ACCOUNT_REAUTHENTICATION_REQUIRED = True
ACCOUNT_REAUTHENTICATION_TIMEOUT = 300

# Email authentication
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# Login URLs
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"

# Stripe Configuration
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
STRIPE_API_VERSION = "2023-10-16"

# "Support the development" PayPal button shown in the footer. These are the
# developer's own PayPal hosted-button values (public, not secrets). Self-hosted
# installs can point them at their own account, or set the button id to an
# empty string to hide the button.
PAYPAL_SUPPORT_CLIENT_ID = os.environ.get(
    "PAYPAL_SUPPORT_CLIENT_ID",
    "BAAeHwermjfdashQEhPRNze-sQXJtS6Rehek3o2Dj-Cl0yHiLgev8X-PGYsmtnsqUbwPc6ulZnVYsYLfVI",
)
PAYPAL_SUPPORT_BUTTON_ID = os.environ.get("PAYPAL_SUPPORT_BUTTON_ID", "W32XZFDS3DCVL")

# REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
}

# CORS
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = os.environ.get(
    "CORS_ALLOWED_ORIGINS", "http://localhost:8000"
).split(",")

# Celery
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND", "redis://localhost:6379/0"
)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
USE_TZ = True

# Celery Beat. The schedule lives in code (below) and beat remembers its state
# in a local file, so it needs neither extra Django apps nor database tables.
from celery.schedules import crontab  # noqa: E402

CELERY_BEAT_SCHEDULER = "celery.beat:PersistentScheduler"
CELERY_BEAT_SCHEDULE = {}

# Backups (see core/backup.py and docs/DEPLOYMENT.md). Local files are kept in
# BACKUP_DIR (mount a volume there); set BACKUP_S3_BUCKET to also copy each one
# to an S3-compatible bucket (MinIO, AWS...) using the AWS_* credentials.
BACKUP_DIR = os.environ.get("BACKUP_DIR", str(BASE_DIR / "backups"))
BACKUP_KEEP = int(os.environ.get("BACKUP_KEEP", "14"))
BACKUP_HOUR = int(os.environ.get("BACKUP_HOUR", "3"))
BACKUP_S3_BUCKET = os.environ.get("BACKUP_S3_BUCKET", "")
BACKUP_S3_ENDPOINT_URL = os.environ.get("BACKUP_S3_ENDPOINT_URL", "")
BACKUP_S3_PREFIX = os.environ.get("BACKUP_S3_PREFIX", "sg-church")
# Copies kept in the bucket per kind (the oldest are deleted after each upload).
BACKUP_REMOTE_KEEP = int(os.environ.get("BACKUP_REMOTE_KEEP", "30"))
# Who is told by e-mail when the nightly backup fails or cannot be copied off-site
# (comma separated; empty = nobody). Needs working EMAIL_* settings.
BACKUP_ALERT_EMAIL = os.environ.get("BACKUP_ALERT_EMAIL", "")

# Days a deleted record stays in the trash before the nightly job removes it for good.
# Where an uploaded CSV waits between the preview and the confirmation.
IMPORT_TMP_DIR = os.environ.get(
    "IMPORT_TMP_DIR", str(Path(tempfile.gettempdir()) / "sgchurch-imports")
)

TRASH_RETENTION_DAYS = int(os.environ.get("TRASH_RETENTION_DAYS", "90"))
# Reminders 1 day and 1 hour before each event (events/reminders.py).
CELERY_BEAT_SCHEDULE["event-reminders"] = {
    "task": "events.tasks.send_event_reminders",
    "schedule": crontab(minute="*/5"),
}
CELERY_BEAT_SCHEDULE["clear-sessions"] = {
    "task": "core.tasks.clear_expired_sessions",
    "schedule": crontab(hour=4, minute=15),
}
CELERY_BEAT_SCHEDULE["purge-trash"] = {
    "task": "core.tasks.purge_trash",
    "schedule": crontab(hour=3, minute=30),
}
if os.environ.get("BACKUP_ENABLED", "true").lower() == "true":
    CELERY_BEAT_SCHEDULE["nightly-backup"] = {
        "task": "core.tasks.run_backup",
        "schedule": crontab(hour=BACKUP_HOUR, minute=0),
    }

# Email
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() == "true"
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "noreply@sgchurch.app")
EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "SG Church")

# Resend API (Email provider)
# Absolute site URL for links in e-mails sent outside a request (webhooks).
SITE_URL = os.environ.get("SITE_URL", "")

# AWS S3 Storage (production)
AWS_STORAGE_BUCKET_NAME = os.environ.get("AWS_STORAGE_BUCKET_NAME", "")
AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
AWS_S3_REGION_NAME = os.environ.get("AWS_S3_REGION_NAME", "us-east-1")

# Where uploaded files live. Django 5.1 removed the DEFAULT_FILE_STORAGE / STATICFILES_STORAGE
# settings: only this STORAGES dict counts. On disk they are served through core/media.py
# (permission-checked). On S3 the bucket must stay PRIVATE: files are opened with short-lived
# signed links (no public domain, no public ACL).
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
if os.environ.get("DEFAULT_FILE_STORAGE"):  # explicit override (kept for existing installs)
    STORAGES["default"]["BACKEND"] = os.environ["DEFAULT_FILE_STORAGE"]
if AWS_STORAGE_BUCKET_NAME:
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage"}
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = True
    AWS_QUERYSTRING_EXPIRE = 3600
    AWS_S3_FILE_OVERWRITE = False

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.environ.get("LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

# Multi-tenancy settings
TENANT_RESOLUTION_STRATEGY = os.environ.get("TENANT_RESOLUTION_STRATEGY", "subdomain")

# Where the Django admin lives. Changing it from the default hides it from scanners; it is
# also protected by the normal sign-in (with two-step verification), see sg_church/urls.py.
ADMIN_URL = os.environ.get("ADMIN_URL", "admin/").strip("/") + "/"

# Who may create a church. The onboarding wizard and the sign-up page are public on the
# hosted service; set ALLOW_PUBLIC_SIGNUP=false to close them (churches are then created by
# hand or with `manage.py create_tenant`). A single-church (standalone) install only lets the
# wizard run while there is no church yet. Each address may create at most
# ONBOARDING_MAX_PER_HOUR churches per hour.
ALLOW_PUBLIC_SIGNUP = os.environ.get("ALLOW_PUBLIC_SIGNUP", "true").lower() == "true"
ONBOARDING_MAX_PER_HOUR = int(os.environ.get("ONBOARDING_MAX_PER_HOUR", "5"))
SINGLE_CHURCH_INSTALL = False
BASE_DOMAIN = os.environ.get("BASE_DOMAIN", "localhost:8000")

# Mensajes: Bootstrap usa "danger" para errores
from django.contrib.messages import constants as message_constants  # noqa: E402

MESSAGE_TAGS = {message_constants.ERROR: "danger"}
