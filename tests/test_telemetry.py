import json
import os
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import telemetry as t


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.add_middleware(t.Traffic)
        app.get("/live")(t.live)
        app.get("/ready")(t.readiness)
        app.get("/metrics")(t.metrics)
        app.get("/items/{item}")(t.live)
        self.client = TestClient(app)

    def test_dependency(self):
        with patch.object(t, "connect", side_effect=t.DatabaseNotConfigured) as db:
            self.assertEqual(self.client.get("/live").status_code, 200)
            db.assert_not_called()
            self.assertEqual(self.client.get("/ready").status_code, 503)
            db.assert_called_once_with(timeout=2)
        with patch.object(t, "connect"):
            self.assertEqual(self.client.get("/ready").status_code, 200)

    def test_redaction(self):
        marker = "private-98765"
        with self.assertLogs(t.log) as captured:
            for path in ("/items/", "/missing/"):
                r = self.client.get(path + marker + "?key=" + marker,
                                    headers={"Authorization": marker, "X-Request-ID": marker})
                self.assertEqual(json.loads(captured.records[-1].msg)["request_id"], r.headers["x-request-id"])
        self.assertNotIn(marker, str(captured.output))
        with patch.dict(os.environ, SC_METRICS="0"):
            self.assertEqual(self.client.get("/metrics").status_code, 404)
        with patch.dict(os.environ, SC_METRICS="1"):
            body = self.client.get("/metrics").text
        self.assertNotIn(marker, body)
        self.assertIn('route="/items/{item}"', body)
        self.assertIn('route="unmatched"', body)
