"""Frontend upgrade/cache consistency regressions. No provider requests."""
import hashlib
import re
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from backend.main import app

ROOT = Path(__file__).resolve().parents[1] / "frontend"

class TestFrontendCache(unittest.TestCase):
    def test_index_no_store_and_content_versioned_assets(self):
        with TestClient(app) as client:
            for route in ("/", "/index.html"):
                response = client.get(route)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("cache-control"), "no-store")
                for asset in ("app.js", "dashboard-runtime.js", "styles.css", "boardui.css", "product-design.css"):
                    body = (ROOT / asset).read_bytes()
                    expected = hashlib.sha256(body).hexdigest()[:16]
                    self.assertIn(f'/{asset}?v={expected}', response.text)
                    result = client.get(f'/{asset}?v={expected}')
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.content, body)
                    self.assertIn("no-cache", result.headers.get("cache-control", ""))
                    legacy = client.get(f'/{asset}')
                    self.assertEqual(legacy.content, body)
                    self.assertIn("must-revalidate", legacy.headers.get("cache-control", ""))
                self.assertRegex(response.text, r'<meta name="svaratrace-build" content="[0-9a-f]{16}">')
