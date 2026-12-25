from dataclasses import replace
import base64
import io
import json
import os
import re
import unittest
from unittest.mock import patch
import wave

import httpx
from fastapi.testclient import TestClient

from backend import auth, main
from backend.cases import CASES, CASE_BY_ID
from backend.sarvam import PipelineError, PipelineResult, PRO_TTS_MODEL, SPEAKER, run_pipeline


def wav_bytes():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(b"\0\0" * 1600)
    return stream.getvalue()


class TestProAdapter(unittest.TestCase):
    def test_pro_payload_shared_voice_timeout_and_warnings(self):
        case = CASE_BY_ID["pro-happy-01"]
        observed = []

        def handler(request):
            self.assertEqual(request.headers["api-subscription-key"], "private-key")
            observed.append(request.url.path)
            if request.url.path == "/text-to-speech":
                payload = json.loads(request.content)
                self.assertEqual(payload["model"], PRO_TTS_MODEL)
                self.assertEqual(payload["speaker"], SPEAKER)
                self.assertEqual(payload["text"], case.text)
                self.assertEqual(payload["speech_sample_rate"], 16000)
                self.assertEqual(payload["output_audio_codec"], "wav")
                self.assertEqual(request.extensions["timeout"]["read"], 120.0)
                return httpx.Response(200, json={"audios": [base64.b64encode(wav_bytes()).decode()],
                    "request_id": "tts-123", "warnings": ["private-key warning", {"message": "review tag"}]})
            return httpx.Response(200, json={"transcript": case.reference, "request_id": "stt-1"})

        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            result = run_pipeline(case, "private-key", tts_model="pro", client=c)
        self.assertEqual(result.model, PRO_TTS_MODEL)
        self.assertEqual(result.speaker, SPEAKER)
        self.assertEqual(result.request_ids, {"tts": "tts-123", "stt": "stt-1"})
        self.assertEqual(result.warnings, ("[redacted] warning", "review tag"))
        self.assertEqual(observed, ["/text-to-speech", "/speech-to-text"])

    def test_pro_disabled_error_no_fallback_and_id(self):
        observed = []
        def handler(request):
            observed.append(request.url.path)
            return httpx.Response(422, json={"request_id": "rejected-1", "secret": "do-not-echo"})
        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            with self.assertRaises(PipelineError) as err:
                run_pipeline(CASE_BY_ID["en-01"], "test", tts_model="pro", client=c)
        self.assertIn("422", str(err.exception))
        self.assertIn("rejected-1", str(err.exception))
        self.assertNotIn("do-not-echo", str(err.exception))
        self.assertEqual(observed, ["/text-to-speech"])

    def test_invalid_case_no_network(self):
        with httpx.Client(transport=httpx.MockTransport(lambda _: self.fail("unexpected network"))) as c:
            with self.assertRaises(PipelineError):
                run_pipeline(replace(CASE_BY_ID["en-01"], text="a"*501), "test", tts_model="pro", client=c)
            with self.assertRaises(PipelineError):
                run_pipeline(CASE_BY_ID["pro-happy-01"], "test", client=c)


class TestProApi(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "SVARATRACE_PASSWORD": "fixture-test-password", "SVARATRACE_PASSWORD_HASH": "", "SVARATRACE_ANALYSIS_ENABLED": "false", "SVARATRACE_TRANSLATION_ENABLED": "false", "SVARATRACE_PRISM_ENABLED": "false", "SVARATRACE_DICTATE_ENABLED": "false", "SVARATRACE_DOCUMENT_ENABLED": "false", "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "false",
            "SVARATRACE_COOKIE_SECURE": "false", "SVARATRACE_PUBLIC_ORIGIN": "",
            "SVARATRACE_LIVE_ENABLED": "true", "SARVAM_API_KEY": "test",
            "SVARATRACE_PRO_ENABLED": "false", "SVARATRACE_MAX_LIVE_RUNS": "1",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        auth._sessions.clear(); auth._attempts.clear(); auth._global_attempts.clear()
        main._live_runs = 0; main._audio_cache.clear()
        store_patch = patch.object(main, "record_run")
        store_patch.start()
        self.addCleanup(store_patch.stop)
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        self.assertEqual(self.client.post("/api/auth/login", json={"password": "fixture-test-password"}).status_code, 200)

    def test_pro_opt_in_and_shared_budget(self):
        self.assertEqual(self.client.get("/api/health").json(), {"live_available": True, "pro_available": False, "analysis_available": False, "translation_available": False, "prism_available": False, "dictate_available": False, "document_available": False, "voice_agents_available": False})
        with patch.object(main, "run_pipeline", side_effect=AssertionError("unexpected network")):
            self.assertEqual(self.client.post("/api/runs", json={"case_id": "en-01", "mode":"live", "tts_model":"pro"}).status_code, 503)
            self.assertEqual(self.client.post("/api/runs", json={"case_id": "pro-happy-01", "mode":"live"}).status_code, 422)
        self.assertEqual(main._live_runs, 0)
        with patch.dict(os.environ, {"SVARATRACE_PRO_ENABLED": "true"}):
            self.assertEqual(self.client.get("/api/health").json(), {"live_available": True, "pro_available": True, "analysis_available": False, "translation_available": False, "prism_available": False, "dictate_available": False, "document_available": False, "voice_agents_available": False})
            result = PipelineResult(wav_bytes(), "Good news! Your appointment is confirmed for 4 PM.", 300, PRO_TTS_MODEL, SPEAKER, {"tts":"mock-id"}, ("mock-warning",))
            with patch.object(main, "run_pipeline", return_value=result) as pipeline:
                response = self.client.post("/api/runs", json={"case_id":"pro-happy-01", "mode":"live","tts_model":"pro"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(pipeline.call_args.kwargs["tts_model"], "pro")
                data = response.json()
                self.assertEqual(data["tts_model"], "pro")
                self.assertEqual(data["wer"], 0.0)
                self.assertEqual(data["request_ids"], {"tts":"mock-id"})
                self.assertIn("Affect is not measured", data["notes"])
                self.assertEqual(self.client.post("/api/runs", json={"case_id":"en-01","mode":"live"}).status_code, 429)

    def test_tagged_fixtures_do_not_measure_affect(self):
        tagged = [case for case in CASES if case.pro_only]
        self.assertGreaterEqual(len(tagged), 6)
        with patch.object(main, "run_pipeline", side_effect=AssertionError("unexpected network")):
            for case in tagged:
                self.assertLessEqual(len(case.text), 500)
                stripped = re.sub(r"</?\w+>|\[(?:LAUGH|CRY|SIGH|COUGH)\]", "", case.text)
                self.assertEqual(" ".join(stripped.split()), case.reference)
                data = self.client.post("/api/runs", json={"case_id":case.id}).json()
                self.assertEqual(data["reference"], case.reference)
                self.assertIsNone(data["audio_url"])
                self.assertIsNone(data["tts_model"])
                self.assertIn("Affect is not measured", data["notes"])
        self.assertEqual(main._live_runs, 0)


if __name__ == "__main__":
    unittest.main()
