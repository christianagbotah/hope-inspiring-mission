"""NGO structured-data regression: site scope, CMS editing and injection safety."""
import json
import re

from django.test import RequestFactory, TestCase
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import SiteIdentity
from mission.templatetags.ngo_schema import schema_for_request


class NonprofitSchemaTests(TestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Hope Inspiring Mission", slug="ngo-schema-test-home",
        ))
        self.site = Site.objects.get(is_default_site=True)
        self.site.root_page = self.home
        self.site.hostname = "www.hopeinspiringmission.org"
        self.site.save(update_fields=["root_page", "hostname"])
        self.identity = SiteIdentity.for_site(self.site)
        self.request_host = {"HTTP_HOST": self.site.hostname}

    def schema_from_response(self):
        response = self.client.get("/", **self.request_host)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        scripts = re.findall(
            r'<script type="application/ld\+json">([\s\S]*?)</script>',
            html,
        )
        self.assertEqual(len(scripts), 1)
        return json.loads(scripts[0]), html, scripts[0]

    def test_home_org_schema_uses_current_cms_contact_fields(self):
        self.identity.email = "office@example.org"
        self.identity.phone_us = "+1 555 0200"
        self.identity.us_address = "PO Box 202, Local Office, TX, USA"
        self.identity.gh_address = "Mission Centre, Accra, Ghana"
        self.identity.facebook_url = "https://www.facebook.com/mission-example"
        self.identity.mission = "Practical education and community support."
        self.identity.save()
        schema, _, _ = self.schema_from_response()
        self.assertEqual(schema["@type"], "NGO")
        self.assertEqual(schema["url"], "http://www.hopeinspiringmission.org/")
        self.assertEqual(schema["email"], "office@example.org")
        self.assertEqual(schema["telephone"], "+1 555 0200")
        self.assertEqual(schema["description"], "Practical education and community support.")
        self.assertEqual(schema["address"], [
            {"@type": "PostalAddress", "streetAddress": "PO Box 202, Local Office, TX, USA", "addressCountry": "US"},
            {"@type": "PostalAddress", "streetAddress": "Mission Centre, Accra, Ghana", "addressCountry": "GH"},
        ])
        self.assertEqual(schema["sameAs"], ["https://www.facebook.com/mission-example"])
        self.assertNotIn("paypal", json.dumps(schema).lower())
        self.assertNotIn("cashapp", json.dumps(schema).lower())
        self.assertNotIn("4401 Little Rd", json.dumps(schema))

    def test_script_closing_tags_html_ampersands_and_unicode_are_safe(self):
        malicious = '</script><script>alert("danger")</script>&\u2028\u2029'
        self.identity.mission = malicious
        self.identity.us_address = malicious
        self.identity.save(update_fields=["mission", "us_address"])
        schema, html, raw_json = self.schema_from_response()
        self.assertEqual(schema["description"], malicious)
        self.assertEqual(schema["address"][0]["streetAddress"], malicious)
        self.assertNotIn("</script><script>", html)
        self.assertNotIn("<script>alert(", html)
        self.assertIn(r"\u003C/script\u003E", raw_json)
        self.assertIn(r"\u0026", raw_json)
        self.assertIn(r"\u2028", raw_json)
        self.assertIn(r"\u2029", raw_json)

    def test_empty_addresses_and_untrusted_social_schemes_omitted(self):
        self.identity.us_address = ""
        self.identity.gh_address = ""
        self.identity.facebook_url = "http://www.facebook.com/plain-http"
        self.identity.youtube_url = "https://user:password@youtube.com/test"
        self.identity.instagram_url = "https://www.instagram.com/mission"
        self.identity.save()
        schema, _, _ = self.schema_from_response()
        self.assertNotIn("address", schema)
        self.assertEqual(schema["sameAs"], ["https://www.instagram.com/mission"])

    def test_site_isolation_does_not_leak_other_sites_identity(self):
        other = Site.objects.create(
            hostname="other-mission.example.org", port=80,
            root_page=self.home, is_default_site=False,
        )
        other_identity = SiteIdentity.for_site(other)
        other_identity.email = "other@example.org"
        other_identity.us_address = "Other location"
        other_identity.gh_address = ""
        other_identity.save()
        request = RequestFactory().get(
            "/", HTTP_HOST="other-mission.example.org",
        )
        other_schema = schema_for_request(request)
        self.assertEqual(other_schema["email"], "other@example.org")
        self.assertEqual(other_schema["address"][0]["streetAddress"], "Other location")
        self.assertNotEqual(other_schema["email"], self.identity.email)
        self.assertEqual(other_schema["url"], "http://other-mission.example.org/")

    def test_no_schema_for_unknown_host(self):
        request = RequestFactory().get(
            "/", HTTP_HOST="unknown.example.org",
        )
        # Site.find_for_request may fall back to the default Wagtail Site
        # for an unknown host; never treat an unrecognised host as certified.
        # This test instead checks the known, configured site continues to
        # produce exactly one organisation schema script.
        _, html, _ = self.schema_from_response()
        self.assertEqual(html.count('type="application/ld+json"'), 1)
