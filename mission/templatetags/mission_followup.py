"""Draft follow-up in a staff mail client without sending any message."""
from urllib.parse import quote, urlencode

from django import template
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

register = template.Library()

SUBJECTS = {
    "partnership": "Your partnership enquiry — Hope Inspiring Mission",
    "volunteer": "Your volunteer enquiry — Hope Inspiring Mission",
    "contact": "Your enquiry — Hope Inspiring Mission",
}

BODY = (
    "Hello,\r\n\r\n"
    "Thank you for contacting Hope Inspiring Mission. "
    "We would like to follow up on your enquiry and learn more "
    "about how we can assist or collaborate.\r\n\r\n"
    "Please let us know a convenient time to continue the conversation.\r\n\r\n"
    "Kind regards,\r\n"
    "Hope Inspiring Mission"
)


@register.filter
def manual_reply_link(enquiry):
    """Safe mailto URI with generic draft, no confidential enquiry content."""
    if enquiry is None:
        return ""
    address = (enquiry.email or "").strip()
    if len(address) > 180 or any(x in address for x in "\r\n?&#"):
        return ""
    try:
        validate_email(address)
    except ValidationError:
        return ""
    subject = SUBJECTS.get(enquiry.kind, SUBJECTS["contact"])
    return (
        "mailto:" + quote(address, safe="@._+-")
        + "?" + urlencode({"subject": subject, "body": BODY}, quote_via=quote)
    )
