"""
Production settings for Family Bookkeeping project.
"""
from .base import *
import os

# Production settings
DEBUG = False
ALLOWED_HOSTS = [
    'api.mywaitime.com',
    '208.109.215.53',
    'localhost',
    '127.0.0.1',
]

# PostgreSQL for production
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'family_bookkeeping'),
        'USER': os.environ.get('DB_USER', 'postgres'),
        'PASSWORD': os.environ.get('DB_PASSWORD', ''),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}

# CORS for production
CORS_ALLOWED_ORIGINS = [
    "https://api.mywaitime.com",
    "https://zub165.github.io",
    "https://mywaitime.com",
    "https://www.mywaitime.com",
    "https://familybookkeeping.store",
    "https://www.familybookkeeping.store",
]

CORS_ALLOW_CREDENTIALS = True

# Shared paywall rule for all GitHub Pages apps (https://<user>.github.io),
# plus any custom domains listed in CORS_EXTRA_ORIGINS (comma-separated).
CORS_ALLOWED_ORIGIN_REGEXES = [
    r'^https://[A-Za-z0-9-]+\.github\.io$',
]
CORS_ALLOWED_ORIGINS += [
    o.strip() for o in os.environ.get('CORS_EXTRA_ORIGINS', '').split(',') if o.strip()
]

# Web unlock / PayPal shared settings (also defined in base.py)
WEB_UNLOCK_PAYPAL_BUSINESS = os.environ.get('WEB_UNLOCK_PAYPAL_BUSINESS', '')
WEB_UNLOCK_CONTACT_EMAIL = os.environ.get('WEB_UNLOCK_CONTACT_EMAIL', '')

# Email configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'dedrelay.secureserver.net')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '25'))
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'False').lower() == 'true'
EMAIL_USE_SSL = os.environ.get('EMAIL_USE_SSL', 'False').lower() == 'true'
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'noreply@your-domain.com')
SERVER_EMAIL = os.environ.get('SERVER_EMAIL', 'noreply@your-domain.com')

# Web unlock / PayPal (shared rule across apps via WEB_UNLOCK_APPS)
PAYPAL_IPN_VERIFY_URL = os.environ.get('PAYPAL_IPN_VERIFY_URL', 'https://ipnpb.paypal.com/cgi-bin/webscr')
WEB_UNLOCK_ADMIN_SECRET = os.environ.get('WEB_UNLOCK_ADMIN_SECRET', '')
WEB_UNLOCK_PAYPAL_RECEIVERS = [e.strip().lower() for e in os.environ.get('WEB_UNLOCK_PAYPAL_RECEIVERS', '').split(',') if e.strip()]
_WEB_UNLOCK_APPS_JSON = os.environ.get('WEB_UNLOCK_APPS_JSON', '')
if _WEB_UNLOCK_APPS_JSON:
    import json as _json
    try:
        WEB_UNLOCK_APPS = _json.loads(_WEB_UNLOCK_APPS_JSON)
    except Exception:
        WEB_UNLOCK_APPS = {}


# Security settings
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Static files (app-local — no /var/www writes required)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Logging for production
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': os.path.join(BASE_DIR, 'logs', 'family_bookkeeping.log'),
            'formatter': 'verbose',
        },
        'console': {
            'level': 'ERROR',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['file', 'console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
        'api': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
