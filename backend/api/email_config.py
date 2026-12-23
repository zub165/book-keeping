"""SMTP settings for Family Bookkeeping (GoDaddy relay on VPS 208.109.215.53)."""
import os

EMAIL_CONFIG = {
    'EMAIL_HOST': os.environ.get('EMAIL_HOST', 'dedrelay.secureserver.net'),
    'EMAIL_PORT': int(os.environ.get('EMAIL_PORT', '25')),
    'EMAIL_USE_TLS': os.environ.get('EMAIL_USE_TLS', 'False').lower() == 'true',
    'EMAIL_USE_SSL': os.environ.get('EMAIL_USE_SSL', 'False').lower() == 'true',
    'EMAIL_HOST_USER': os.environ.get('EMAIL_HOST_USER', ''),
    'EMAIL_HOST_PASSWORD': os.environ.get('EMAIL_HOST_PASSWORD', ''),
    'DEFAULT_FROM_EMAIL': os.environ.get(
        'DEFAULT_FROM_EMAIL', 'noreply@mywaitime.com'
    ),
    'SERVER_EMAIL': os.environ.get('SERVER_EMAIL', 'noreply@mywaitime.com'),
    'EMAIL_TIMEOUT': int(os.environ.get('EMAIL_TIMEOUT', '30')),
}
