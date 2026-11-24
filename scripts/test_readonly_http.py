"""Offline regression coverage for the read-only external website checker."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

import check_http


class FakeResponse:
    status = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, payload=b"<main>Public page</main>"):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class ReadOnlyHttpCheckTests(unittest.TestCase):
    def test_fetch_uses_get_only_and_returns_public_html(self):
        with patch("check_http.urlopen", return_value=FakeResponse()) as request:
            status, kind, body = check_http.fetch(
                "https://www.hopeinspiringmission.org", "/contact/", 8
            )
        self.assertEqual(status, 200)
        self.assertIn("text/html", kind)
        self.assertIn(b"Public page", body)
        self.assertEqual(request.call_args.args[0].get_method(), "GET")
        self.assertEqual(
            request.call_args.args[0].full_url,
            "https://www.hopeinspiringmission.org/contact/",
        )

    def test_public_form_presence_validation_is_structure_based(self):
        parser = check_http.FormParser()
        parser.feed(
            '<form method="post" action="/api/contact/"></form>'
            '<form method="get" action="/search/"></form>'
        )
        self.assertEqual(parser.enquiry_forms, 1)

    def test_clean_smoke_does_not_send_or_write_any_data(self):
        def fake_fetch(_base, path, _timeout):
            markup = (
                b'<form method="post" action="/api/contact/"></form>'
                if path in check_http.FORMS
                else (b'<main id="main"><form method="get" action="/search/">'
                      b'<input name="query"></form></main>'
                      if path == "/search/" else b"<p>OK</p>")
            )
            return 200, "text/html", markup

        with patch("check_http.fetch", side_effect=fake_fetch) as request:
            with patch.object(sys, "argv", ["check_http.py"]):
                report = io.StringIO()
                with redirect_stdout(report):
                    result = check_http.main()
        self.assertEqual(result, 0)
        self.assertEqual(request.call_count, len(check_http.PUBLIC_PATHS))
        parsed = json.loads(report.getvalue())
        self.assertTrue(parsed["read_only"])
        self.assertEqual(parsed["issue_count"], 0)

    def test_missing_form_is_detected(self):
        with patch(
            "check_http.fetch",
            return_value=(200, "text/html", b"<h1>Missing form</h1>"),
        ):
            with patch.object(sys, "argv", ["check_http.py"]):
                out = io.StringIO()
                with redirect_stdout(out):
                    result = check_http.main()
        self.assertEqual(result, 1)
        parsed = json.loads(out.getvalue())
        self.assertEqual(parsed["issue_count"], len(check_http.FORMS) + 1)

    def test_search_marker_rejects_old_blank_search_template(self):
        parser = check_http.SearchParser()
        parser.feed('<header>Hope Mission</header><footer>©</footer>')
        self.assertEqual(parser.main_count, 0)
        self.assertEqual(parser.search_forms, 0)
        self.assertEqual(parser.query_inputs, 0)

    def test_search_marker_accepts_accessible_get_search(self):
        parser = check_http.SearchParser()
        parser.feed(
            '<main id="main"><form method="get" action="/search/">'
            '<label>Search <input name="query" type="search"></label>'
            '</form></main>'
        )
        self.assertEqual(parser.main_count, 1)
        self.assertEqual(parser.search_forms, 1)
        self.assertEqual(parser.query_inputs, 1)

    def test_arbitrary_url_or_insecure_scheme_is_rejected(self):
        for url in (
            "http://www.hopeinspiringmission.org",
            "https://example.com",
            "https://127.0.0.1",
            "https://www.hopeinspiringmission.org/path",
        ):
            with self.subTest(url=url):
                with patch.object(
                    sys, "argv", ["check_http.py", "--base", url]
                ):
                    with redirect_stderr(io.StringIO()):
                        with patch("check_http.fetch") as request:
                            with self.assertRaises(SystemExit) as raised:
                                check_http.main()
                            self.assertEqual(raised.exception.code, 2)
                            request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
