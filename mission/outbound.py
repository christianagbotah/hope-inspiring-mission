"""Only the approved hosted donation gateways may receive tracked redirects."""
from urllib.parse import urlsplit


ALLOWED_SUPPORT_DOMAINS = frozenset({
    "paypal.com", "www.paypal.com", "paypal.me", "www.paypal.me",
    "cash.app", "www.cash.app",
})


def approved_support_url(url):
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and parsed.hostname in ALLOWED_SUPPORT_DOMAINS
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
        )
    except (ValueError, TypeError):
        return False
