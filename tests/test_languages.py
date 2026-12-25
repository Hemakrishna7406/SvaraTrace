import base64
from collections import Counter
from contextlib import closing
import io
import json
import os
import re
import tempfile
from pathlib import Path
import sqlite3
import unicodedata
import unittest
from unittest.mock import patch
import wave

import httpx
from fastapi.testclient import TestClient

from backend import main
from backend.benchmark import GateConfig, compare_saved_live, fixture_benchmark
from backend.cases import BASE_LANGUAGES, CASES, CASE_BY_ID
from backend.evaluation import entity_present
from backend.history import record_run, read_runs
from backend.sarvam import SPEAKER, TTS_MODEL, PRO_TTS_MODEL, STT_MODEL, run_pipeline

SCRIPTS = {"hi-IN":"DEVANAGARI", "mr-IN":"DEVANAGARI", "ta-IN":"TAMIL",
           "bn-IN":"BENGALI", "od-IN":"ORIYA", "gu-IN":"GUJARATI",
           "te-IN":"TELUGU", "kn-IN":"KANNADA", "ml-IN":"MALAYALAM", "pa-IN":"GURMUKHI"}


def make_wav():
    output=io.BytesIO()
    with wave.open(output,"wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\0\0"*160)
    return output.getvalue()


class TestLanguageCorpus(unittest.TestCase):
    def test_all_language_codes_categories_and_scripts(self):
        self.assertEqual(len(CASES),84)
        self.assertEqual(len(CASE_BY_ID),84)
        lexical=[case for case in CASES if not case.pro_only]
        self.assertEqual(len(lexical),78)
        self.assertEqual(len({case.language for case in lexical}),21)
        self.assertEqual({case.language_code for case in lexical},set(BASE_LANGUAGES))
        counts=Counter((c.language_code,c.code_mixed) for c in lexical)
        for code,script in SCRIPTS.items():
            self.assertGreaterEqual(counts[code,False],3)
            self.assertGreaterEqual(counts[code,True],3)
            for case in [c for c in lexical if c.language_code==code]:
                self.assertTrue(any(script in unicodedata.name(char,"") for char in case.text),case.id)
                if case.code_mixed:
                    self.assertRegex(case.text,r"[A-Za-z]{2,}")
                    self.assertEqual(case.stt_mode,"codemix")
                else:
                    self.assertNotRegex(case.text,r"[A-Za-z]")
                    self.assertEqual(case.stt_mode,"transcribe")
        self.assertEqual(counts["en-IN",True],0)
        for case in CASES:
            self.assertLessEqual(len(case.text),500,case.id)
            for entity in case.entities:
                self.assertTrue(entity_present(entity,case.reference),(case.id,entity))
        self.assertEqual(fixture_benchmark()["case_count"],84)

    def test_api_case_metadata_all_codes(self):
        with TestClient(main.app) as client:
            rows=client.get("/api/cases").json()["cases"]
        self.assertEqual({r["language_code"] for r in rows},set(BASE_LANGUAGES))
        self.assertTrue(all(r["pro_support_status"]=="candidate_unverified" for r in rows))
        odia=next(r for r in rows if r["id"]=="mix-od-01")
        self.assertEqual(odia["base_language"],"Odia")
        self.assertTrue(odia["code_mixed"])

    def test_mocked_modes_for_each_language_category(self):
        fixture=base64.b64encode(make_wav()).decode()
        representative={}
        for case in CASES:
            if not case.pro_only:
                representative.setdefault((case.language_code,case.code_mixed),case)
        for case in representative.values():
            observed=[]
            def handler(request):
                observed.append(request.url.path)
                if request.url.path=="/text-to-speech":
                    payload=json.loads(request.content)
                    self.assertEqual(payload["language_code"],case.language_code)
                    self.assertEqual(payload["model"],TTS_MODEL)
                    self.assertEqual(payload["text"],case.text)
                    return httpx.Response(200,json={"audios":[fixture]})
                self.assertIn(case.language_code.encode(),request.content)
                self.assertIn(case.stt_mode.encode(),request.content)
                return httpx.Response(200,json={"transcript":case.reference})
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                result=run_pipeline(case,"test",client=client)
            self.assertEqual(result.transcript,case.reference)
            self.assertEqual(observed,["/text-to-speech","/speech-to-text"])

    def test_expanded_gate_rejects_old_only_evidence(self):
        # Old language records remain comparable, but cannot satisfy expanded coverage.
        rows=[]
        for case in CASES:
            if case.language_code not in {"en-IN","hi-IN","ta-IN"} or case.pro_only:
                continue
            for selection,model in (("flash",TTS_MODEL),("pro",PRO_TTS_MODEL)):
                rows.append({"case_id":case.id,"mode":"live","speaker":SPEAKER,"tts_model":selection,
                             "model":model+" → "+STT_MODEL,"reference":case.reference,
                             "transcript":case.reference,"created_at":"2026-12-25T00:00:00+00:00",
                             "run_id":case.id+"-"+selection})
        report=compare_saved_live(rows,GateConfig(min_pairs=2,min_coverage=0.1))
        self.assertEqual(report["paired_cases"],30)
        self.assertEqual(report["status"],"insufficient_evidence")
        self.assertIn("Bengali",report["missing_base_languages"])
        self.assertIn("Odia-English",report["missing_languages"])

    def test_additive_history_metadata_for_previous_schema(self):
        # A previous DB has only original result keys; no migration/rewrite required.
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"history.sqlite3"
            case=CASE_BY_ID["mix-ta-01"]
            legacy={"case_id":case.id,"mode":"fixture","reference":case.reference,"transcript":case.reference}
            # sqlite3's transaction context commits but does not close its handle.
            # Windows cannot remove the temporary DB while that handle is open.
            with closing(sqlite3.connect(path)) as conn, conn:
                conn.execute("CREATE TABLE evidence (run_id TEXT PRIMARY KEY,created_at TEXT,mode TEXT,payload TEXT)")
                conn.execute("INSERT INTO evidence VALUES (?,?,?,?)",("legacy","2026-12-25T08:00:00Z","fixture",json.dumps(legacy)))
            with self.assertRaises(sqlite3.ProgrammingError):
                conn.execute("SELECT 1")
            result=read_runs(include_live=False,path=path)[0]
            self.assertEqual(result["reference"],case.reference)
            self.assertEqual(result["language_code"],"ta-IN")
            self.assertTrue(result["code_mixed"])
            self.assertEqual(result["base_language"],"Tamil")


if __name__=="__main__":
    unittest.main()
