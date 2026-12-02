import unittest

from capitalbridge.web import app


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_dashboard_and_styles(self):
        result = self.client.get("/")
        self.assertEqual(result.status_code, 200)
        self.assertIn(b"Financial health", result.data)
        self.assertIn(b"Financing risk", result.data)
        with self.client.get("/static/app.css") as css:
            self.assertEqual(css.status_code, 200)
        self.assertEqual(self.client.get("/healthz").json["status"], "ok")

    def test_reports_replay_scenario(self):
        args = "?case=low&preset=downside&shock=275&multiple_source=Reviewer+sheet"
        view = self.client.get("/" + args)
        html = self.client.get("/report.html" + args)
        report = self.client.get("/report.json" + args)
        self.assertEqual(view.status_code, 200)
        self.assertEqual(html.status_code, 200)
        self.assertIn("capitalbridge-low.html", html.headers["Content-Disposition"])
        self.assertIn(b"Reviewer sheet", html.data)
        self.assertIn(b"275.00bp", html.data)
        self.assertEqual(report.json["analysis"]["case"]["ticker"], "LOW")
        self.assertEqual(report.json["analysis"]["inputs"]["shock"], 275)

    def test_invalid_values_and_unknown_case(self):
        result = self.client.get("/?wacc=2&terminal=3")
        self.assertEqual(result.status_code, 400)
        self.assertIn(b"Set terminal growth below", result.data)
        self.assertNotIn(b"Download JSON", result.data)
        self.assertEqual(self.client.get("/report.json?wacc=2&terminal=3").status_code, 400)
        self.assertEqual(self.client.get("/?case=missing").status_code, 404)

    def test_external_host_is_rejected(self):
        self.assertEqual(self.client.get("/", headers={"Host": "example.test"}).status_code, 400)

    def test_source_text_is_escaped(self):
        response = self.client.get("/report.html", query_string={"multiple_source": "<b>Sample</b>"})
        self.assertIn(b"&lt;b&gt;Sample&lt;/b&gt;", response.data)
        self.assertNotIn(b"<b>Sample</b>", response.data)
