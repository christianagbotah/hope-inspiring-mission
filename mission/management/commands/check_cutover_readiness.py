"""Read-only safeguards for moving the Hope Wagtail site to the public domain.

Never changes DNS, Wagtail Site records, Nginx, WordPress or credentials.
"""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from wagtail.models import Page, Site
from wagtail.images import get_image_model
from wagtail.contrib.redirects.models import Redirect

from home.models import HomeHeroSlide
from mission.mail_config import delivery_enabled
from mission.models import SiteIdentity


class Command(BaseCommand):
    help = "Check safety gates for Hope Wagtail production cutover."

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true", help="Emit structured status")

    def handle(self, *args, **opts):
        site = Site.objects.get(is_default_site=True)
        identity = SiteIdentity.for_site(site)
        backup_root = Path("/home/lightworld/backups/hope-wagtail-daily")
        snapshots = [
            f for f in backup_root.glob("20??????T??????Z")
            if f.is_dir()
            and (f / "database.sql.gz").is_file()
            and (f / "media.tar.gz").is_file()
            and (f / "SHA256SUMS").is_file()
        ] if backup_root.is_dir() else []
        User = get_user_model()
        checks = {
            "wagtail_superuser_configured": any(
                account.has_usable_password()
                for account in User.objects.filter(
                    is_active=True, is_staff=True, is_superuser=True
                )
            ),
            "outbound_email_test_gate_enabled": delivery_enabled(),
            "editable_tree_logo_exists": bool(identity.site_logo_id),
            "editable_favicon_exists": bool(identity.site_favicon_id),
            "multiple_homepage_slides": HomeHeroSlide.objects.count() >= 2,
            "historical_content_imported": Page.objects.live().count() >= 30,
            "legacy_redirects_imported": Redirect.objects.count() >= 15,
            "backup_snapshot_present": bool(snapshots),
            "database_uses_postgresql": settings.DATABASES["default"]["ENGINE"].endswith(
                "postgresql"
            ),
            "secure_session_cookies": bool(settings.SESSION_COOKIE_SECURE),
            "secure_csrf_cookies": bool(settings.CSRF_COOKIE_SECURE),
            "public_domain_allowed": all(
                hostname in settings.ALLOWED_HOSTS
                for hostname in ("www.hopeinspiringmission.org","hopeinspiringmission.org")
            ),
            "production_indexing_enabled": not settings.HIM_STAGING,
        }
        blockers = [key for key, passed in checks.items() if not passed]
        info = {
            "ready_for_main_domain_cutover": not blockers,
            "checks": checks,
            "blocking_checks": blockers,
            "active_staging_hostname": site.hostname,
            "staging_noindex_active": bool(settings.HIM_STAGING),
            "main_domain_in_allowed_hosts": all(
                host in settings.ALLOWED_HOSTS
                for host in ("hopeinspiringmission.org", "www.hopeinspiringmission.org")
            ),
            "note": (
                "A passing preflight does not switch the site. Final domain "
                "routing, SSL, canonical, redirects and real email tests are "
                "separate controlled deployment steps."
            ),
        }
        if opts["json"]:
            self.stdout.write(json.dumps(info, indent=2, sort_keys=True))
        else:
            for key, passed in checks.items():
                self.stdout.write(
                    ("PASS " if passed else "BLOCK ") + key
                )
            self.stdout.write("CUTOVER_PRECHECK_READY=" + str(not blockers))
        if blockers:
            raise CommandError(
                "Production cutover is blocked until all required gates pass."
            )
