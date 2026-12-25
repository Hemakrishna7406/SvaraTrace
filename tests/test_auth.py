import os
from hashlib import pbkdf2_hmac
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import auth, main


class TestWorkspaceAuth(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "SVARATRACE_PASSWORD": "fixture-test-password",
            "SVARATRACE_PASSWORD_HASH": "", "SVARATRACE_ANALYSIS_ENABLED": "false", "SVARATRACE_TRANSLATION_ENABLED": "false", "SVARATRACE_PRISM_ENABLED": "false", "SVARATRACE_DICTATE_ENABLED": "false", "SVARATRACE_DOCUMENT_ENABLED": "false", "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "false",
            "SVARATRACE_COOKIE_SECURE": "true",
            "SVARATRACE_PUBLIC_ORIGIN": "",
            "SVARATRACE_LIVE_ENABLED": "false",
            "SARVAM_API_KEY": "",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        auth._sessions.clear()
        auth._attempts.clear()
        auth._global_attempts.clear()
        store_patch = patch.object(main, "record_run")
        store_patch.start()
        self.addCleanup(store_patch.stop)
        self.client = TestClient(main.app, base_url="https://testserver")
        self.addCleanup(self.client.close)

    def login(self):
        return self.client.post("/api/auth/login", json={"password": "fixture-test-password"})

    def test_session_login_logout_and_cookie_flags(self):
        self.assertEqual(self.client.get("/api/auth/session").json(), {"authenticated": False, "required": True})
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01"}).status_code, 401)
        self.assertEqual(self.client.get("/api/audio/nonexistent").status_code, 401)
        result = self.login()
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {"authenticated": True, "required": True})
        cookie = result.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)
        self.assertIn("secure", cookie)
        self.assertNotIn("fixture-test-password", cookie)
        self.assertEqual(self.client.get("/api/auth/session").json()["authenticated"], True)
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01"}).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout").json()["authenticated"], False)
        self.assertFalse(auth._sessions)
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01"}).status_code, 401)

    def test_wrong_password_throttle_and_invalid_payload_not_echoed(self):
        for _ in range(auth.PER_CLIENT_ATTEMPTS):
            result = self.client.post("/api/auth/login", json={"password": "wrong-sensitive-value"})
            self.assertEqual(result.status_code, 401)
            self.assertNotIn("wrong-sensitive-value", result.text)
        result = self.login()
        self.assertEqual(result.status_code, 429)
        auth._attempts.clear()
        auth._global_attempts.clear()
        result = self.client.post("/api/auth/login", json={"password": "secret-to-hide", "extra": 1})
        self.assertEqual(result.status_code, 400)
        self.assertNotIn("secret-to-hide", result.text)

    def test_cross_origin_writes_denied(self):
        self.assertEqual(self.client.post("/api/auth/login", json={"password": "fixture-test-password"}, headers={"Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout", headers={"Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01"}, headers={"Origin": "https://evil.example"}).status_code, 403)

    def test_expiration(self):
        self.assertEqual(self.login().status_code, 200)
        for key in auth._sessions:
            auth._sessions[key] = 0
        self.assertEqual(self.client.get("/api/auth/session").json()["authenticated"], False)
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01"}).status_code, 401)

    def test_live_requires_configured_auth(self):
        with patch.dict(os.environ, {"SVARATRACE_PASSWORD": "", "SVARATRACE_PASSWORD_HASH": "", "SVARATRACE_ANALYSIS_ENABLED": "false", "SVARATRACE_TRANSLATION_ENABLED": "false", "SVARATRACE_PRISM_ENABLED": "false", "SVARATRACE_DICTATE_ENABLED": "false", "SVARATRACE_DOCUMENT_ENABLED": "false", "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "false", "SVARATRACE_LIVE_ENABLED": "true", "SARVAM_API_KEY": "test"}):
            self.assertEqual(self.client.get("/api/auth/session").json(), {"authenticated": True, "required": False})
            self.assertEqual(self.client.get("/api/health").json(), {"live_available": False, "pro_available": False, "analysis_available": False, "translation_available": False, "prism_available": False, "dictate_available": False, "document_available": False, "voice_agents_available": False})
            self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01", "mode": "live"}).status_code, 503)
            self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01"}).status_code, 200)

    def test_hash_precedence(self):
        salt = b"0123456789ABCDEF"
        digest = pbkdf2_hmac("sha256", b"fixture-test-password", salt, auth.ITERATIONS)
        value = f"pbkdf2_sha256${auth.ITERATIONS}${salt.hex()}${digest.hex()}"
        with patch.dict(os.environ, {"SVARATRACE_PASSWORD_HASH": value, "SVARATRACE_PASSWORD": "different-password"}):
            self.assertEqual(self.login().status_code, 200)
        with patch.dict(os.environ, {"SVARATRACE_PASSWORD_HASH": "malformed"}):
            self.assertEqual(self.login().status_code, 401)


if __name__ == "__main__":
    unittest.main()
