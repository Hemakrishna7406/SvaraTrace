from email import policy
from email.parser import BytesParser
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave

import httpx
from fastapi.testclient import TestClient

from backend import advisory, artifacts, auth, main, suites
from backend.cases import CASE_BY_ID
from backend.dictate import DICTATE_MODEL, evaluate_dictate
from backend.sarvam import PipelineResult, SPEAKER, TTS_MODEL


def wav():
    out=io.BytesIO()
    with wave.open(out,"wb") as stream:
        stream.setnchannels(1);stream.setsampwidth(2);stream.setframerate(16000);stream.writeframes(b"\0\0"*1600)
    return out.getvalue()


class TestPhase2Routes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{"SVARATRACE_HISTORY_PATH":str(Path(self.tmp.name)/"test.sqlite3"),
          "SVARATRACE_PASSWORD":"fixture-test-password","SVARATRACE_PASSWORD_HASH":"","SVARATRACE_COOKIE_SECURE":"false",
          "SVARATRACE_PUBLIC_ORIGIN":"","SARVAM_API_KEY":"test-api-key","SVARATRACE_LIVE_ENABLED":"true",
          "SVARATRACE_PRO_ENABLED":"false","SVARATRACE_ANALYSIS_ENABLED":"false","SVARATRACE_TRANSLATION_ENABLED":"false",
          "SVARATRACE_PRISM_ENABLED":"false","SVARATRACE_DICTATE_ENABLED":"true","SVARATRACE_MAX_DICTATE_RUNS":"1",
          "SVARATRACE_DOCUMENT_ENABLED":"true","SVARATRACE_MAX_DOCUMENT_RUNS":"1","SVARATRACE_MAX_DOCUMENT_POLLS":"1",
          "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED":"false","SVARATRACE_MAX_VOICE_AGENT_IMPORTS":"1",
          "SVARATRACE_MAX_LIVE_RUNS":"2"})
        self.env.start();self.addCleanup(self.env.stop)
        auth._sessions.clear();auth._attempts.clear();auth._global_attempts.clear()
        main._live_runs=0;main._audio_cache.clear();artifacts._run_index.clear()
        advisory._attempts.clear();suites._attempts.clear();suites._document_jobs.clear()
        self.client=TestClient(main.app);self.addCleanup(self.client.close)

    def login(self):
        self.assertEqual(self.client.post("/api/auth/login",json={"password":"fixture-test-password"}).status_code,200)

    def test_dictate_current_audio_only_budget_and_scores(self):
        self.login()
        case=CASE_BY_ID["en-01"]; audio=wav()
        upstream=PipelineResult(audio,case.reference.replace("4 PM","5 PM"),50,TTS_MODEL,SPEAKER,{},())
        with patch.object(main,"run_pipeline",return_value=upstream):
            live=self.client.post("/api/runs",json={"case_id":case.id,"mode":"live"}).json()
        self.assertTrue(live["history_saved"]);self.assertEqual(self.client.get(live["audio_url"]).content,audio)
        path="/api/runs/"+live["run_id"]+"/advisory/dictate"
        with patch.dict(os.environ,{"SVARATRACE_DICTATE_ENABLED":"false"}):
            self.assertEqual(self.client.post(path).status_code,503)
        observed=[]
        def handler(request):
            observed.append(request.url.path)
            msg=BytesParser(policy=policy.default).parsebytes(
                b"Content-Type: "+request.headers["content-type"].encode()+b"\r\nMIME-Version: 1.0\r\n\r\n"+request.content)
            fields={part.get_param("name",header="content-disposition"):part for part in msg.iter_parts()}
            self.assertEqual(fields["file"].get_payload(decode=True),audio)
            self.assertEqual(fields["language_code"].get_content(),"en-IN")
            self.assertNotIn(case.reference.encode(),request.content)
            return httpx.Response(200,json={"model":DICTATE_MODEL,"transcript":upstream.transcript,"text":case.reference,
                "language_code":"en-IN","degraded":None,"corrections":[],
                "usage":{"audio_duration_s":0.1,"words":9}})
        with httpx.Client(transport=httpx.MockTransport(handler)) as provider:
            with patch.object(advisory,"evaluate_dictate",side_effect=lambda a,e,k:evaluate_dictate(a,e,k,client=provider)):
                result=self.client.post(path)
                self.assertEqual(result.status_code,200,result.text)
                data=result.json()["result"]
                self.assertEqual(data["finished_score"]["wer"],0)
                self.assertGreater(data["raw_score"]["wer"],0)
                self.assertEqual(data["missing_usage_fields"], ["llm_input_tokens", "llm_output_tokens"])
                self.assertIsNone(data["usage"]["llm_input_tokens"])
                self.assertEqual(self.client.post(path).status_code,429)
        self.assertEqual(observed,["/v2/dictate"])
        self.assertEqual(advisory._attempts,{"dictate":1})
        self.assertEqual(self.client.get("/api/history").json()["runs"][0]["wer"],live["wer"])
        main._audio_cache.clear()
        advisory._attempts.clear()
        self.assertEqual(self.client.post(path).status_code,404)
        self.assertFalse(advisory._attempts)

    def test_document_local_handle_no_raw_id_and_separate_caps(self):
        self.assertEqual(self.client.post("/api/suites/document/submit").status_code,401)
        self.login()
        catalog=self.client.get("/api/suites").json()
        self.assertTrue(catalog["document"]["available"])
        with patch.object(suites,"submit_document",return_value={"job_id":"provider-private-id","status":"pending",
                "case_id":"document-invoice-en-01","model":"sarvam-vision-v1"}) as provider:
            response=self.client.post("/api/suites/document/submit",json={"file":"ignored"})
            self.assertEqual(response.status_code,200,response.text)
            data=response.json()
            self.assertNotIn("provider-private-id",response.text)
            self.assertRegex(data["job_handle"],r"^[0-9a-f]{32}$")
            self.assertEqual(provider.call_args.kwargs["idempotency_key"],data["job_handle"])
            self.assertEqual(self.client.post("/api/suites/document/submit").status_code,429)
        self.assertEqual(self.client.post("/api/suites/document/"+("0"*32)+"/status").status_code,404)
        with patch.object(suites,"read_document",return_value={"job_id":"provider-private-id","status":"completed",
                "fields":[{"field":"invoice","expected":"1","observed":"1","matched":True}],"matched":1,"total":1}) as provider:
            path="/api/suites/document/"+data["job_handle"]+"/status"
            result=self.client.post(path)
            self.assertEqual(result.status_code,200,result.text)
            self.assertNotIn("provider-private-id",result.text)
            self.assertEqual(provider.call_args.args[1],"provider-private-id")
            self.assertEqual(provider.call_args.kwargs["max_polls"],1)
            self.assertEqual(self.client.post(path).status_code,429)

    def test_voice_read_only_import_configuration_and_budget(self):
        self.login()
        path="/api/suites/voice-agents/import"
        self.assertEqual(self.client.post(path).status_code,503)
        with patch.object(suites,"voice_agents_available",return_value=True), patch.object(suites,"import_voice_agent_test",
                return_value={"status":"completed","total_executions":1,"completed_executions":1,"total_pass":1,"executions":[]}) as provider:
            result=self.client.post(path,json={"run_id":"untrusted"})
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(provider.call_args.args,())
            self.assertEqual(provider.call_args.kwargs,{})
            self.assertEqual(self.client.post(path).status_code,429)


if __name__=="__main__":
    unittest.main()
