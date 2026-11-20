from .base import *
import os
if not os.getenv("DJANGO_SECRET_KEY"):
    raise RuntimeError("Production requires a private DJANGO_SECRET_KEY")
if not os.getenv("POSTGRES_PASSWORD"):
    raise RuntimeError("Production requires its own PostgreSQL database")
DEBUG = False
# The only reachable application listener is localhost; Nginx overwrites this header.
USE_X_FORWARDED_PORT = True
# HTTPS terminates at the trusted Nginx proxy. Do not tie secure session
# cookies to Django SECURE_SSL_REDIRECT; proxy-level HTTP redirects are separate.
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

ALLOWED_HOSTS = [host.strip() for host in os.environ["DJANGO_ALLOWED_HOSTS"].split(",") if host.strip()]
# Staging is served from a trusted, local-only reverse proxy until HTTPS DNS is ready.

# HTTPS terminates in Nginx; secure authentication cookies are mandatory.
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
