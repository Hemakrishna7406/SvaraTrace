"""Offline tests of the operator-run local validation script; no network."""
import json
import unittest

from scripts.verify_local_products import (
    CASE_ID, REQUIRED, ValidationStop, run_validation,
)

RUN = "a" * 32
HANDLE = "b" * 32


class MockLocal:
    def __init__(self, fail_path=None, pending=False, missing=False):
        self.calls = []
        self.fail_path = fail_path
        self.pending = pending
        self.missing = missing
        self.signins = 0

    def authenticate(self, password_prompt):
        self.signins += 1

    def request(self, path, *, method="GET", body=None, timeout=20):
        self.calls.append((method, path, body))
        if path == self.fail_path:
            raise ValidationStop("request failed (HTTP 429). No retry was attempted.")
        if path == "/api/health":
            return {**{flag: True for flag in REQUIRED}, "pro_available": True,
                    **({"dictate_available": False} if self.missing else {})}
        if path == "/api/cases":
            return {"cases":[{"id":CASE_ID,"language_code":"ta-IN","code_mixed":False,"pro_only":False}]}
        if path == "/api/suites":
            return {"document":{"available":True},"voice_agents":{"available":True}}
        if path == "/api/runs":
            assert body == {"case_id":CASE_ID,"mode":"live","tts_model":"pro"}
            return {"run_id":RUN,"case_id":CASE_ID,"mode":"live","tts_model":"pro",
                    "model":"bulbul:v4-pro → saaras:v4","history_saved":True,"audio_url":"/api/audio/private",
                    "wer":0.125,"entity_checks":[{"entity":"private-text","matched":False}],"latency_ms":250,
                    "transcript":"private-transcript","request_ids":{"tts":"provider-secret-id"}}
        if "/advisory/" in path:
            action = path.rsplit("/",1)[1]
            cases = {
                "analysis":{"model":"sarvam-105b","status":"completed","summary":"private-summary",
                            "differences":[{}],"next_steps":["private-step"]},
                "translation":{"model":"sarvam-translate:v1","status":"completed","source_language_code":"ta-IN",
                               "target_language_code":"en-IN","reference_translation":"private-ref","transcript_translation":"private-observed"},
                "prism":{"model":"sarvam-prism","status":"completed","meaning_agreement":{"choice":"partial","confidence":0.4},
                         "critical_meaning":{"choice":"changed","confidence":0.9}},
                "dictate":{"model":"dictate-v1-2026-11-04","status":"degraded",
                           "raw_score":{"wer":0.25,"entity_checks":[{"matched":False}]},
                           "finished_score":{"wer":0.25,"entity_checks":[{"matched":False}]}}
            }
            return {"run_id":RUN,"action":action,"advisory":True,"result":cases[action]}
        if path == "/api/suites/document/submit":
            return {"job_handle":HANDLE,"status":"pending","job_id":"provider-secret-job"}
        if path == f"/api/suites/document/{HANDLE}/status":
            if self.pending:
                return {"job_handle":HANDLE,"status":"pending","retry_after":0}
            return {"job_handle":HANDLE,"status":"completed","fields":[{"private":"data"}],"matched":1,"total":1}
        if path == "/api/suites/voice-agents/import":
            return {"status":"completed","scope":"test_case","total_executions":1,"completed_executions":1,
                    "total_pass":1,"executions":[{"turns":["private-voice"]}]}
        raise AssertionError("Unexpected route: " + path)


class LocalScriptTests(unittest.TestCase):
    def run_script(self, client, confirm="RUN", checks=1):
        report={"status":"started","results":[]}
        prompts=[]
        handle=run_validation(client,report,model="pro",document_checks=checks,
                              confirm=lambda text:(prompts.append(text) or confirm),pause=lambda _:None)
        return report,handle,prompts

    def test_exact_bounded_actions_one_confirmation_and_redacted_output(self):
        client=MockLocal()
        report,handle,prompts=self.run_script(client)
        self.assertEqual(len(prompts),1)
        self.assertIsNone(handle)
        posts=[path for method,path,_ in client.calls if method=="POST"]
        self.assertEqual(posts,["/api/runs",*[f"/api/runs/{RUN}/advisory/{a}" for a in ("analysis","translation","prism","dictate")],
                               "/api/suites/document/submit",f"/api/suites/document/{HANDLE}/status",
                               "/api/suites/voice-agents/import"])
        self.assertEqual(report["status"],"completed_with_noncompleted_results")
        self.assertEqual(report["results"][0]["metrics"]["wer"],0.125)
        self.assertEqual(len(report["results"]),7)
        rendered=json.dumps(report)
        self.assertNotIn(RUN,rendered)
        self.assertNotIn(HANDLE,rendered)
        self.assertNotIn("private-",rendered)
        self.assertNotIn("provider-secret",rendered)

    def test_missing_flag_or_cancel_no_paid_posts(self):
        for client,confirmation in ((MockLocal(missing=True),"RUN"),(MockLocal(),"no")):
            report,_,_=self.run_script(client,confirmation)
            self.assertIn(report["status"],("stopped","cancelled"))
            self.assertFalse(any(method=="POST" for method,_,_ in client.calls))

    def test_provider_failure_stops_immediately_no_retry(self):
        path=f"/api/runs/{RUN}/advisory/analysis"
        client=MockLocal(fail_path=path)
        report,_,_=self.run_script(client)
        self.assertEqual(report["status"],"stopped")
        self.assertEqual(report["stopped_at"],"Sarvam 105B")
        self.assertEqual([p for method,p,_ in client.calls if method=="POST"],["/api/runs",path])

    def test_pending_document_three_bounded_status_reads_no_resubmit(self):
        client=MockLocal(pending=True)
        report,handle,prompts=self.run_script(client,checks=3)
        self.assertEqual(handle,HANDLE)
        self.assertEqual(len(prompts),1)
        posts=[path for method,path,_ in client.calls if method=="POST"]
        self.assertEqual(posts.count("/api/suites/document/submit"),1)
        self.assertEqual(posts.count(f"/api/suites/document/{HANDLE}/status"),3)
        self.assertEqual(posts[-1],"/api/suites/voice-agents/import")
        self.assertNotIn(HANDLE,json.dumps(report))


if __name__=="__main__":
    unittest.main()
