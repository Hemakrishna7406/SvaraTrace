from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import auth, main, history
from backend.benchmark import GateConfig, compare_saved_live, fixture_benchmark
from backend.cases import CASES, CASE_BY_ID
from backend.sarvam import PipelineResult, SPEAKER, TTS_MODEL, PRO_TTS_MODEL, STT_MODEL


def make_result(i, *, mode="fixture", case_id="en-01", selection="flash", transcript=None):
    case = CASE_BY_ID[case_id]
    model = TTS_MODEL if selection == "flash" else PRO_TTS_MODEL
    return {
        "run_id": f"test-{i}", "created_at": f"2026-12-25T10:{i:02}:00+00:00",
        "case_id": case_id, "mode": mode,
        "model": model + " → " + STT_MODEL if mode == "live" else "synthetic fixture (no API)",
        "reference": case.reference, "transcript": transcript if transcript is not None else case.reference,
        "wer": 0.0, "entity_checks": [], "latency_ms": 1.0 if mode == "live" else None,
        "audio_url": "/api/audio/private", "request_ids": {"tts": "private"},
        "warnings": ["private provider message"], "notes": "test",
        "tts_model": selection if mode == "live" else None,
        "speaker": SPEAKER if mode == "live" else None, "expected_affect": case.expected_affect,
    }


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "runs" / "history.sqlite3"

    def test_persistence_privacy_and_selection(self):
        history.record_run(make_result(1), path=self.path)
        history.record_run(make_result(2, mode="live"), path=self.path)
        self.assertTrue(self.path.is_file())
        public = history.read_runs(include_live=False, path=self.path)
        self.assertEqual([r["run_id"] for r in public], ["test-1"])
        private = history.read_runs(include_live=True, path=self.path)
        self.assertEqual([r["run_id"] for r in private], ["test-2", "test-1"])
        self.assertIsNone(private[0]["audio_url"])
        self.assertEqual(private[0]["request_ids"], {})
        self.assertEqual(private[0]["warnings"], [])
        self.assertTrue(private[0]["history_saved"])
        with self.assertRaises(ValueError):
            history.record_run({**make_result(3), "reference": "unrecognized text"}, path=self.path)

    def test_concurrent_writes_bounded_retention(self):
        with patch.object(history, "MAX_ROWS", 5):
            with ThreadPoolExecutor(max_workers=6) as workers:
                list(workers.map(lambda i: history.record_run(make_result(i), path=self.path), range(12)))
            rows = history.read_runs(include_live=True, path=self.path)
        self.assertEqual([r["run_id"] for r in rows], [f"test-{i}" for i in range(11, 6, -1)])


class TestHistoryApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "history.sqlite3"
        self.env = patch.dict(os.environ, {
            "SVARATRACE_HISTORY_PATH": str(self.path), "SVARATRACE_PASSWORD": "",
            "SVARATRACE_PASSWORD_HASH": "", "SVARATRACE_ANALYSIS_ENABLED": "false", "SVARATRACE_TRANSLATION_ENABLED": "false", "SVARATRACE_PRISM_ENABLED": "false", "SVARATRACE_DICTATE_ENABLED": "false", "SVARATRACE_DOCUMENT_ENABLED": "false", "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "false", "SVARATRACE_COOKIE_SECURE": "false",
            "SVARATRACE_PUBLIC_ORIGIN": "", "SVARATRACE_LIVE_ENABLED": "false", "SARVAM_API_KEY": "",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        auth._sessions.clear(); auth._attempts.clear(); auth._global_attempts.clear()
        main._live_runs = 0; main._audio_cache.clear()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_fixture_public_live_history_private(self):
        live = make_result(1, mode="live")
        history.record_run(live, path=self.path)
        r = self.client.post("/api/runs", json={"case_id": "en-01"})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertTrue(data["history_saved"])
        self.assertTrue(data["run_id"])
        self.assertIn("+00:00", data["created_at"])
        public = self.client.get("/api/history")
        self.assertEqual(public.headers["cache-control"], "no-store")
        self.assertEqual([x["mode"] for x in public.json()["runs"]], ["fixture"])
        with patch.dict(os.environ, {"SVARATRACE_PASSWORD":"fixture-test-password"}):
            self.assertEqual(self.client.get("/api/history").status_code, 401)
            self.assertEqual(self.client.post("/api/auth/login", json={"password":"fixture-test-password"}).status_code, 200)
            rows = self.client.get("/api/history").json()["runs"]
            self.assertEqual(len(rows), 2)
            self.assertEqual({x["mode"] for x in rows}, {"fixture", "live"})
        main._audio_cache["private"] = b"private-audio"
        self.assertEqual(self.client.get("/api/audio/private").status_code, 404)

    def test_storage_failure_returns_successful_paid_result_safely(self):
        with patch.dict(os.environ, {"SVARATRACE_PASSWORD":"fixture-test-password",
              "SVARATRACE_LIVE_ENABLED":"true", "SARVAM_API_KEY":"test", "SVARATRACE_MAX_LIVE_RUNS":"2"}):
            self.assertEqual(self.client.post("/api/auth/login",json={"password":"fixture-test-password"}).status_code,200)
            upstream = PipelineResult(b"mock audio", CASE_BY_ID["en-01"].reference, 1, TTS_MODEL, SPEAKER, {}, ())
            with patch.object(main,"run_pipeline",return_value=upstream), patch.object(main,"record_run",side_effect=OSError("secret path")):
                r = self.client.post("/api/runs",json={"case_id":"en-01","mode":"live"})
            self.assertEqual(r.status_code,200)
            self.assertFalse(r.json()["history_saved"])
            self.assertIn("could not be saved",r.json()["warnings"][-1])
            self.assertNotIn("secret path",r.text)


class TestGate(unittest.TestCase):
    def test_synthetic_benchmark_has_no_release_pass(self):
        report=fixture_benchmark()
        self.assertGreaterEqual(report["case_count"],30)
        self.assertEqual(report["status"],"synthetic_smoke_only")
        fixtures=[make_result(j,mode="fixture",case_id=c.id) for j,c in enumerate(CASES)]
        self.assertEqual(compare_saved_live(fixtures)["status"],"insufficient_evidence")

    def test_pair_coverage_and_regression(self):
        first = make_result(1,mode="live",selection="flash")
        second = make_result(2,mode="live",selection="pro")
        self.assertEqual(compare_saved_live([first,second])["status"],"insufficient_evidence")
        paired=[]
        i=0
        for language in {case.language for case in CASES}:
            case=next(c for c in CASES if c.language==language and not c.pro_only)
            paired.extend([make_result(i,mode="live",case_id=case.id,selection="flash"),
                           make_result(i+1,mode="live",case_id=case.id,selection="pro")])
            i+=2
        config=GateConfig(min_pairs=5,min_coverage=0.1)
        self.assertEqual(compare_saved_live(paired,config)["status"],"pass")
        paired[1]["transcript"]=""
        bad=compare_saved_live(paired,config)
        self.assertEqual(bad["status"],"fail")
        self.assertTrue(bad["entity_regressions"])


if __name__ == "__main__":
    unittest.main()
