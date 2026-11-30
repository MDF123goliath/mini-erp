"""Production : durcissement des paramètres de sécurité."""
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import SECRET_KEY

DEBUG = False

if SECRET_KEY == "dev-insecure-key-change-me-0123456789abcdef":
    raise ImproperlyConfigured("Définissez DJANGO_SECRET_KEY en production.")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
