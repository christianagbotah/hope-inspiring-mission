"""The CMS may only announce email delivery after an administrator validates transport."""
from django.conf import settings

NON_DELIVERING_BACKENDS = {
    "django.core.mail.backends.console.EmailBackend",
    "django.core.mail.backends.dummy.EmailBackend",
    "django.core.mail.backends.locmem.EmailBackend",
    "django.core.mail.backends.filebased.EmailBackend",
}


def delivery_enabled():
    if not getattr(settings, "HIM_EMAIL_DELIVERY_ENABLED", False):
        return False
    backend = settings.EMAIL_BACKEND
    if backend in NON_DELIVERING_BACKENDS:
        return False
    if backend == "django.core.mail.backends.smtp.EmailBackend" and not settings.EMAIL_HOST or settings.EMAIL_HOST == "localhost":
        return False
    if settings.EMAIL_USE_TLS and settings.EMAIL_USE_SSL:
        return False
    return True


def unsubscribe_link(email, base_url):
    """Provide an individual opt-out URL for all future mail campaigns."""
    from django.core import signing
    from django.urls import reverse
    signed = signing.dumps(email.strip().lower(), salt="hope-newsletter-unsubscribe-v1")
    return base_url.rstrip("/") + reverse("unsubscribe_newsletter", kwargs={"token": signed})
