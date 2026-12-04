from pathlib import Path
from typing import cast
from decouple import Csv, config

# ==========================================
# BASE DIRECTORY
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent


# ==========================================
# SECURITY SETTINGS
# ==========================================

SECRET_KEY = config("DJANGO_SECRET_KEY")

DEBUG = config("DEBUG", default=True, cast=bool)

SITE_BASE_URL = str(config("SITE_BASE_URL", default="")).rstrip("/")

ALLOWED_HOSTS: list[str] = cast(
    list[str],
    config(
        "ALLOWED_HOSTS",
        default="127.0.0.1,localhost",
        cast=Csv(),
    ),
)

CSRF_TRUSTED_ORIGINS: list[str] = cast(
    list[str],
    config(
        "CSRF_TRUSTED_ORIGINS",
        default="",
        cast=Csv(),
    ),
)

# Dukungan domain publik (ngrok/tunnel/hosting) untuk pemesanan mandiri pelanggan
NGROK_HOSTS: list[str] = [".ngrok-free.app", ".ngrok.io", ".ngrok-free.dev"]
NGROK_CSRF_ORIGINS: list[str] = [
    "https://*.ngrok-free.app",
    "https://*.ngrok.io",
    "https://*.ngrok-free.dev",
]

if DEBUG:
    for host in NGROK_HOSTS:
        if host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(host)
    for origin in NGROK_CSRF_ORIGINS:
        if origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(origin)

# ==========================================
# KONFIGURASI PRODUCTION (aktif saat DEBUG=False)
# ==========================================

if not DEBUG:
    # Proteksi SSL/TLS dan cookie saat produksi/HTTPS
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

    # ALLOWED_HOSTS diambil dari .env (sudah dibaca di atas),
    # tidak ada penambahan otomatis host lokal/ngrok di mode produksi.

# ==========================================
# MIDTRANS CONFIGURATION
# ==========================================

MIDTRANS_SERVER_KEY = config("MIDTRANS_SERVER_KEY")
MIDTRANS_SNAP_SERVER_KEY = config("MIDTRANS_SNAP_SERVER_KEY")
MIDTRANS_CLIENT_KEY = config("MIDTRANS_CLIENT_KEY")
MIDTRANS_SIGNATURE_KEY = config("MIDTRANS_SIGNATURE_KEY")
MIDTRANS_IS_PRODUCTION = config(
    "MIDTRANS_IS_PRODUCTION",
    default=False,
    cast=bool,
)


# ==========================================
# INSTALLED APPLICATIONS
# ==========================================

INSTALLED_APPS = [
    # Django Built-in Apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Third-party Apps
    "django_extensions",
    # Resto D'Besto Apps
    "apps.accounts",
    "apps.menus",
    "apps.orders.apps.OrdersConfig",
    "apps.payments",
    "apps.kitchen.apps.KitchenConfig",
    "apps.inventory",
    "apps.reports",
]


# ==========================================
# MIDDLEWARE
# ==========================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ==========================================
# URL CONFIGURATION
# ==========================================

ROOT_URLCONF = "config.urls"


# ==========================================
# TEMPLATE CONFIGURATION
# ==========================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            BASE_DIR / "templates",
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# ==========================================
# WSGI CONFIGURATION
# ==========================================

WSGI_APPLICATION = "config.wsgi.application"


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


# ==========================================
# PASSWORD VALIDATION
# ==========================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ==========================================
# INTERNATIONALIZATION
# ==========================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Makassar"

USE_I18N = True

USE_TZ = True


# ==========================================
# STATIC FILES
# ==========================================

# ==========================================
# STATIC FILES
# ==========================================

STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATIC_ROOT = BASE_DIR / "staticfiles"


# ==========================================
# MEDIA FILES
# ==========================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# ==========================================
# EMAIL CONFIGURATION
# ==========================================

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"


# ==========================================
# CUSTOM USER MODEL
# ==========================================

AUTH_USER_MODEL = "accounts.User"


# ==========================================
# DEFAULT PRIMARY KEY
# ==========================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ==========================================
# CENTRALIZED LOGGING
# ==========================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {name} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {
            "format": "{levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
