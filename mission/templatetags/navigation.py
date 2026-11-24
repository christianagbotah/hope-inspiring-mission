"""Wagtail-aware, accessible active-state markup for the public navigation."""
from django import template

register = template.Library()


@register.simple_tag
def navigation_state(current_page, menu_page, exact_only=False):
    """Return 'page' for exact match, 'location' for a descendant, else ''.

    Wagtail's materialised-tree path distinguishes /news/ from /newsletter/
    and does not rely on browser-side URL substring matching. A navigation
    parent can remain highlighted on its child pages without inaccurately
    claiming the parent link points to the exact current page.
    """
    if current_page is None or menu_page is None:
        return ""
    try:
        if current_page.pk is None or menu_page.pk is None:
            return ""
        if current_page.pk == menu_page.pk:
            return "page"
        if (
            not exact_only
            and current_page.depth > menu_page.depth
            and current_page.path.startswith(menu_page.path)
        ):
            return "location"
    except (AttributeError, TypeError, ValueError):
        return ""
    return ""


@register.simple_tag
def navigation_group_state(current_page, group_pages):
    """An active child (or its descendant) highlights the parent dropdown.

    Do not put aria-current on a summary: only the exact or ancestor page
    link should carry it, keeping one semantic current link in the nav.
    """
    return "active" if any(
        navigation_state(current_page, item) for item in group_pages
    ) else ""
