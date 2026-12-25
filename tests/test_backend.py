import base64
import io
import json
import os
import unittest
from unittest.mock import patch
import wave

import httpx
from fastapi.testclient import TestClient

from backend import auth, main
from backend.cases import CASES, CASE_BY_ID
from backend.evaluation import entity_present, tokens, word_error_rate
from backend.sarvam import PipelineError, PipelineResult, run_pipeline


class TestEvaluation(unittest.TestCase):
    def test_tamil_marks_preserved(self):
        self.assertEqual(tokens("மதுரை! ௯"), ["மதுரை", "9"])
        self.assertEqual(tokens("ஹாய், Zoom."), ["ஹாய்", "zoom"])

    def test_edit_distance(self):
        self.assertEqual(word_error_rate("A B", "a C"), 0.5)
        self.assertEqual(word_error_rate("a b", ""), 1)
        self.assertEqual(word_error_rate("a", "a b c"), 2)

    def test_entity_whole_token_and_multitoken(self):
        self.assertTrue(entity_present("Dr Rao", "See DR RAO today."))
        self.assertFalse(entity_present("47", "147"))
        self.assertFalse(entity_present("ST 478", "ST 487"))
        self.assertTrue(entity_present("9", "९"))

    def test_fixture_entities_appear_in_reference_and_id_unique(self):
        self.assertEqual(len(CASE_BY_ID), len(CASES))
        for case in CASES:
            for entity in case.entities:
                self.assertTrue(entity_present(entity, case.reference), (case.id, entity))


class TestApi(unittest.TestCase):
    def setUp(self):
        self.auth_env = patch.dict(os.environ, {"SVARATRACE_PASSWORD": "", "SVARATRACE_PASSWORD_HASH": "", "SVARATRACE_ANALYSIS_ENABLED": "false", "SVARATRACE_TRANSLATION_ENABLED": "false", "SVARATRACE_PRISM_ENABLED": "false", "SVARATRACE_DICTATE_ENABLED": "false", "SVARATRACE_DOCUMENT_ENABLED": "false", "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "false", "SVARATRACE_COOKIE_SECURE": "false", "SVARATRACE_PUBLIC_ORIGIN": ""})
        self.auth_env.start()
        self.addCleanup(self.auth_env.stop)
        auth._sessions.clear()
        auth._attempts.clear()
        auth._global_attempts.clear()
        store_patch = patch.object(main, "record_run")
        store_patch.start()
        self.addCleanup(store_patch.stop)
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        main._live_runs = 0
        main._audio_cache.clear()

    def test_fixtures_no_network(self):
        with patch.object(main, "run_pipeline", side_effect=AssertionError("network call")):
            response = self.client.get("/api/cases")
            self.assertEqual(len(response.json()["cases"]), len(CASES))
            for case in CASES:
                r = self.client.post("/api/runs", json={"case_id": case.id, "mode": "fixture"})
                self.assertEqual(r.status_code, 200)
                result = r.json()
                self.assertEqual(result["mode"], "fixture")
                self.assertIsNone(result["audio_url"])
                self.assertIsNone(result["latency_ms"])
                self.assertIn("Synthetic", result["notes"])

    def test_disabled_and_unknown(self):
        with patch.dict(os.environ, {"SVARATRACE_LIVE_ENABLED": "false", "SARVAM_API_KEY": "test"}):
            self.assertEqual(self.client.get("/api/health").json(), {"live_available": False, "pro_available": False, "analysis_available": False, "translation_available": False, "prism_available": False, "dictate_available": False, "document_available": False, "voice_agents_available": False})
            self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01", "mode": "live"}).status_code, 503)
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "bad", "mode": "fixture"}).status_code, 404)
        self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01", "mode": "other"}).status_code, 422)

    def test_live_audio_and_budget(self):
        with patch.dict(os.environ, {"SVARATRACE_LIVE_ENABLED": "true", "SARVAM_API_KEY": "test", "SVARATRACE_MAX_LIVE_RUNS": "1", "SVARATRACE_PASSWORD":"fixture-test-password"}):
            self.assertEqual(self.client.post("/api/auth/login", json={"password":"fixture-test-password"}).status_code, 200)
            with patch.object(main, "run_pipeline", return_value=PipelineResult(b"audio-test", "The appointment is with Dr Rao at 4 PM.", 120, "bulbul:v4-flash", "simran_en_customer", {}, ())):
                r = self.client.post("/api/runs", json={"case_id": "en-01", "mode": "live"})
                self.assertEqual(r.status_code, 200)
                result = r.json()
                self.assertEqual(result["wer"], 0.0)
                audio = self.client.get(result["audio_url"])
                self.assertEqual(audio.content, b"audio-test")
                self.assertEqual(audio.headers["cache-control"], "no-store")
                self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01", "mode": "live"}).status_code, 429)


class TestAdapter(unittest.TestCase):
    def test_documented_pipeline_contract(self):
        stream = io.BytesIO()
        with wave.open(stream, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(16000)
            f.writeframes(b"\0\0" * 1600)
        audio = stream.getvalue()
        observed = []

        def handler(request):
            self.assertEqual(request.headers["api-subscription-key"], "test")
            observed.append(request.url.path)
            if request.url.path == "/text-to-speech":
                payload = json.loads(request.content)
                self.assertEqual(payload["model"], "bulbul:v4-flash")
                self.assertEqual(payload["language_code"], "en-IN")
                self.assertIn("text", payload)
                return httpx.Response(200, json={"audios": [base64.b64encode(audio).decode()]})
            self.assertIn(b"saaras:v4", request.content)
            self.assertIn(b"transcribe", request.content)
            return httpx.Response(200, json={"transcript": "ok"})

        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            result = run_pipeline(CASE_BY_ID["en-01"], "test", client=c)
        self.assertEqual(result.audio, audio)
        self.assertEqual(result.transcript, "ok")
        self.assertGreaterEqual(result.latency_ms, 0)
        self.assertEqual(observed, ["/text-to-speech", "/speech-to-text"])

    def test_provider_errors_hide_response_body(self):
        with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(403, json={"secret": "do-not-leak"}))) as c:
            with self.assertRaises(PipelineError) as err:
                run_pipeline(CASE_BY_ID["en-01"], "test", client=c)
        self.assertNotIn("do-not-leak", str(err.exception))


if __name__ == "__main__":
    unittest.main()
