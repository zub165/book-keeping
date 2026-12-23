"""Shared web unlock / PayPal subscription configuration (one rule for all GitHub apps).

Configure apps via settings.WEB_UNLOCK_APPS (or WEB_UNLOCK_APPS_JSON env).
Example:
    WEB_UNLOCK_APPS = {
        'familybookkeeping': {
            'name': 'Family Bookkeeping',
            'app_url': 'https://familybookkeeping.store/app/',
            'paypal_business': 'billing@yourdomain.com',
            'receivers': ['billing@yourdomain.com'],
            'amount': '4.99', 'currency': 'USD',
            'code_prefix': 'FBK-WEB', 'billing': 'monthly', 'period_days': 31,
            'max_demo_uses': 3,
        },
        'myotherapp': { ... },
    }
"""
from django.conf import settings as django_settings
from django.core import signing

DEFAULT_APP = {
    'name': 'Web App',
    'app_url': '',
    'paypal_business': '',
    'receivers': [],
    'amount': '4.99',
    'currency': 'USD',
    'code_prefix': 'WEB',
    'billing': 'monthly',
    'period_days': 31,
    'max_demo_uses': 3,
    'contact_email': '',
}

SIGNING_SALT = 'familybookkeeping-web-unlock'


def _default_apps():
    receivers = [e.strip().lower() for e in getattr(django_settings, 'WEB_UNLOCK_PAYPAL_RECEIVERS', []) if e]
    business = getattr(django_settings, 'WEB_UNLOCK_PAYPAL_BUSINESS', '') or (receivers[0] if receivers else '')
    contact = getattr(django_settings, 'WEB_UNLOCK_CONTACT_EMAIL', '') or business
    return {
        'familybookkeeping': {
            'name': 'Family Bookkeeping',
            'app_url': 'https://familybookkeeping.store/app/',
            'paypal_business': business,
            'receivers': receivers,
            'amount': '4.99',
            'currency': 'USD',
            'code_prefix': 'FBK-WEB',
            'billing': 'monthly',
            'period_days': 31,
            'max_demo_uses': 3,
            'contact_email': contact,
        }
    }


def get_app_configs():
    apps = getattr(django_settings, 'WEB_UNLOCK_APPS', None) or _default_apps()
    normalized = {}
    for key, raw in apps.items():
        cfg = dict(DEFAULT_APP)
        cfg.update(raw or {})
        cfg['app_key'] = key
        # Paypal receiver must be set for verification; fall back to global receivers.
        global_receivers = [e.strip().lower() for e in getattr(django_settings, 'WEB_UNLOCK_PAYPAL_RECEIVERS', []) if e]
        receivers = [str(e).strip().lower() for e in (cfg.get('receivers') or []) if str(e).strip()]
        cfg['receivers'] = receivers or global_receivers
        cfg['paypal_business'] = str(cfg.get('paypal_business') or (receivers[0] if receivers else '')).strip()
        cfg['contact_email'] = str(cfg.get('contact_email') or cfg['paypal_business'] or '').strip()
        cfg['storage_key'] = str(cfg.get('storage_key') or f'web_unlock_paid_v1_{key}')
        cfg['max_demo_uses'] = int(cfg.get('max_demo_uses') or 3)
        cfg['period_days'] = int(cfg.get('period_days') or 31)
        cfg['amount'] = str(cfg.get('amount') or '4.99')
        cfg['currency'] = str(cfg.get('currency') or 'USD').upper()
        cfg['code_prefix'] = str(cfg.get('code_prefix') or key.upper().replace('-', '_')[:8])
        cfg['billing'] = str(cfg.get('billing') or 'monthly').lower()
        cfg['name'] = str(cfg.get('name') or key)
        cfg['app_url'] = str(cfg.get('app_url') or '')
        normalized[key] = cfg
    return normalized


def get_app_config(app_key):
    return get_app_configs().get((app_key or '').strip())


def make_unlock_token(app_key, code):
    return signing.dumps({'app_key': app_key, 'code': code}, salt=SIGNING_SALT)


def load_unlock_token(token, max_age=600):
    try:
        data = signing.loads(token, salt=SIGNING_SALT, max_age=max_age)
        if not isinstance(data, dict) or not data.get('app_key') or not data.get('code'):
            return None
        return data
    except Exception:
        return None
