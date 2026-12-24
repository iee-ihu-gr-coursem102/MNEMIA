"""Django settings for config project."""
from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Any

import dj_database_url
import psycopg
from dotenv import load_dotenv

BASE_DIR: Path = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def _parse_csv_env(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


def _can_connect_postgres(db_url: str, timeout: int) -> bool:
    kwargs: dict[str, Any] = {'connect_timeout': timeout}
    if 'sslmode=' not in db_url:
        kwargs['sslmode'] = 'require'
    try:
        with psycopg.connect(db_url, **kwargs):
            return True
    except (psycopg.Error, OSError, ValueError):
        return False


def _parse_postgres_config(db_url: str, timeout: int) -> dict[str, Any]:
    cfg = dj_database_url.parse(
        db_url, conn_max_age=60, conn_health_checks=True, ssl_require='sslmode=' not in db_url
    )
    cfg.setdefault('OPTIONS', {})['connect_timeout'] = timeout
    return cfg


def _build_database_config(base_dir: Path) -> dict[str, Any]:
    sqlite_default = f"sqlite:///{base_dir / 'db.sqlite3'}"
    force_sqlite = os.getenv('FORCE_SQLITE', 'False').lower() == 'true'
    db_url = os.getenv('DATABASE_URL', '').strip()
    if force_sqlite or not db_url:
        return dj_database_url.parse(sqlite_default)
    if db_url.startswith('sqlite://'):
        return dj_database_url.parse(db_url)
    timeout = max(1, int(os.getenv('DB_CONNECT_TIMEOUT', '3')))
    if db_url.startswith(('postgres://', 'postgresql://')) and _can_connect_postgres(db_url, timeout):
        return _parse_postgres_config(db_url, timeout)
    warnings.warn('Aiven PostgreSQL μη διαθέσιμη. Μετάβαση σε db.sqlite3.', stacklevel=2)
    return dj_database_url.parse(sqlite_default)


SECRET_KEY: str = os.getenv('DJANGO_SECRET_KEY', 'dev-only-change-before-deployment')
DEBUG: bool = os.getenv('DJANGO_DEBUG', 'True').lower() == 'true'
ALLOWED_HOSTS: list[str] = _parse_csv_env('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost')

INSTALLED_APPS: list[str] = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'explore',
]

MIDDLEWARE: list[str] = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF: str = 'config.urls'

TEMPLATES: list[dict[str, Any]] = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION: str = 'config.wsgi.application'

DATABASES: dict[str, dict[str, Any]] = {'default': _build_database_config(BASE_DIR)}

AUTH_PASSWORD_VALIDATORS: list[dict[str, str]] = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE: str = 'el'
TIME_ZONE: str = 'Europe/Athens'
USE_I18N: bool = True
USE_TZ: bool = True

STATIC_URL: str = 'static/'
STATIC_ROOT: Path = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD: str = 'django.db.models.BigAutoField'

EMAIL_BACKEND: str = 'django.core.mail.backends.console.EmailBackend'

LOGIN_URL: str = 'login'
LOGIN_REDIRECT_URL: str = 'profile'
LOGOUT_REDIRECT_URL: str = 'search'

PRIVATE_DOCUMENT_ROOT: Path = BASE_DIR / 'private_role_documents'

ENABLE_HTTPS_SECURITY: bool = os.getenv('DJANGO_ENABLE_HTTPS', 'False').lower() == 'true'
SECURE_SSL_REDIRECT: bool = ENABLE_HTTPS_SECURITY
SESSION_COOKIE_SECURE: bool = ENABLE_HTTPS_SECURITY
CSRF_COOKIE_SECURE: bool = ENABLE_HTTPS_SECURITY

MNEMIA_API_CORS_ORIGINS: list[str] = _parse_csv_env(
    'MNEMIA_API_CORS_ORIGINS',
    'http://127.0.0.1:8000,http://localhost:8000',
)
MNEMIA_API_TOKEN_TTL_SECONDS: int = int(os.getenv('MNEMIA_API_TOKEN_TTL_SECONDS', '3600'))
MNEMIA_API_DEFAULT_LIMIT: int = int(os.getenv('MNEMIA_API_DEFAULT_LIMIT', '20'))
MNEMIA_API_MAX_LIMIT: int = int(os.getenv('MNEMIA_API_MAX_LIMIT', '100'))