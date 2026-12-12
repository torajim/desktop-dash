import importlib.util
import io
import json
import unittest
from pathlib import Path
from unittest import mock

from desktop_dash import serverless

ROOT = Path(__file__).resolve().parent.parent


class BuildTests(unittest.TestCase):
    def test_success_is_cached_at_the_edge(self):
        with mock.patch.dict(serverless.FETCHERS, {"crypto": lambda cfg: {"items": [1]}}):
            body, cache = serverless.build("crypto")
        self.assertTrue(body["ok"])
        self.assertEqual(body["data"], {"items": [1]})
        self.assertIn("s-maxage=9", cache)
        self.assertIn("stale-while-revalidate", cache)

    def test_failure_is_not_cached(self):
        def boom(cfg):
            raise RuntimeError("upstream down")

        with mock.patch.dict(serverless.FETCHERS, {"news": boom}):
            body, cache = serverless.build("news")
        self.assertFalse(body["ok"])
        self.assertIsNone(body["data"])
        self.assertEqual(cache, "no-store")

    def test_config(self):
        body, _ = serverless.build("config")
        self.assertEqual(body["cities"], ["수원", "분당", "서울"])
        self.assertIn("refresh", body)


class FunctionFileTests(unittest.TestCase):
    def test_every_source_has_a_vercel_function(self):
        for name in ["weather", "stocks", "crypto", "news", "config"]:
            path = ROOT / "api" / f"{name}.py"
            spec = importlib.util.spec_from_file_location(f"api_{name}", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.assertTrue(hasattr(mod.handler, "do_GET"), name)

    def test_handler_writes_json(self):
        spec = importlib.util.spec_from_file_location("api_config", ROOT / "api" / "config.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        h = mod.handler.__new__(mod.handler)
        h.wfile = io.BytesIO()
        h.request_version = "HTTP/1.1"
        h.requestline = "GET /api/config HTTP/1.1"
        h.command = "GET"
        h.log_request = lambda *a, **k: None
        h._headers_buffer = []
        h.do_GET()
        raw = h.wfile.getvalue().decode("utf-8")
        head, _, payload = raw.partition("\r\n\r\n")
        self.assertIn("200", head.splitlines()[0])
        self.assertIn("application/json", head)
        self.assertEqual(json.loads(payload)["cities"][0], "수원")


if __name__ == "__main__":
    unittest.main()
