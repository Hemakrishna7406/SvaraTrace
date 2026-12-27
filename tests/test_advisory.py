import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend import auth, advisory, main
from backend.semantic import translate_evidence, evaluate_prism
from backend.cases import CASE_BY_ID
from backend.sarvam import PipelineResult, SPEAKER, TTS_MODEL
from backend.triage import analyze_evidence, TriageError, MODEL, MAX_TOKENS, _USER_TASK


def valid_triage():
    return {"summary":"The transcript substitutes a number.",
            "differences":[{"reference_excerpt":"4 PM","transcript_excerpt":"5 PM","observation":"Hour differs."}],
            "possible_causes":["Recognition or synthesis mismatch."],
            "next_steps":["Listen to the original audio near the appointment time."]}


def provider_body(data=None):
    return {"id":"provider-private-id","model":MODEL,"choices":[{"finish_reason":"stop",
        "message":{"content":json.dumps(valid_triage() if data is None else data)}}]}


class TestTriageAdapter(unittest.TestCase):
    def test_documented_payload_and_grounded_json(self):
        evidence={"reference":"Appointment 4 PM.","transcript":"Appointment 5 PM.","wer":0.33,"entity_checks":[]}
        observed=[]
        def handler(request):
            observed.append(str(request.url))
            self.assertEqual(request.headers["api-subscription-key"],"test-api-key")
            payload=json.loads(request.content)
            self.assertEqual(payload["model"],MODEL)
            self.assertIsNone(payload["reasoning_effort"])
            self.assertEqual(payload["max_tokens"],MAX_TOKENS)
            self.assertEqual(payload["response_format"]["type"],"json_schema")
            self.assertEqual(json.loads(payload["messages"][1]["content"].removeprefix(_USER_TASK)),evidence)
            self.assertNotIn("test-api-key",request.content.decode())
            return httpx.Response(200,json=provider_body())
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            result=analyze_evidence(evidence,"test-api-key",client=client)
        self.assertEqual(observed,["https://api.sarvam.ai/v2/chat/completions"])
        self.assertEqual(result["summary"],valid_triage()["summary"])
        self.assertNotIn("provider-private-id",str(result))

    def test_generic_or_ungrounded_response_rejected(self):
        evidence = {"reference": "Appointment 4 PM.", "transcript": "Appointment 5 PM.", "wer": 0.33}
        generic = "The user wants a summary of the user's request."
        for data in ({"summary": generic, "differences": [], "possible_causes": [generic], "next_steps": [generic]},
                     dict(valid_triage(), differences=[]),
                     dict(valid_triage(), differences=[{"reference_excerpt": "PM", "transcript_excerpt": "PM", "observation": "Same"}])):
            with self.subTest(data=data):
                with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=provider_body(data)))) as client:
                    with self.assertRaises(TriageError):
                        analyze_evidence(evidence, "test-api-key", client=client)

    def test_invalid_hypothesis_excerpt_and_provider_errors(self):
        evidence={"reference":"Appointment 4 PM.","transcript":"Appointment 5 PM."}
        hallucinated=valid_triage()
        hallucinated["differences"][0]["reference_excerpt"]="not present"
        for response in (httpx.Response(200,json=provider_body(hallucinated)),
                         httpx.Response(403,json={"error":"private provider message"}),
                         httpx.Response(200,json={"model":MODEL,"choices":[{"finish_reason":"length","message":{"content":""}}]})):
            with httpx.Client(transport=httpx.MockTransport(lambda _:response)) as client:
                with self.assertRaises(TriageError) as caught:
                    analyze_evidence(evidence,"test-api-key",client=client)
                self.assertNotIn("private provider message",str(caught.exception))


class TestAdvisoryApi(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{"SVARATRACE_HISTORY_PATH":str(Path(self.tmp.name)/"test.sqlite3"),
            "SVARATRACE_PASSWORD":"fixture-test-password","SVARATRACE_PASSWORD_HASH":"",
            "SVARATRACE_COOKIE_SECURE":"false","SVARATRACE_PUBLIC_ORIGIN":"",
            "SVARATRACE_LIVE_ENABLED":"true","SVARATRACE_PRO_ENABLED":"false",
            "SVARATRACE_ANALYSIS_ENABLED":"true","SVARATRACE_MAX_ANALYSIS_RUNS":"1",
            "SVARATRACE_TRANSLATION_ENABLED":"false","SVARATRACE_PRISM_ENABLED":"false","SVARATRACE_DICTATE_ENABLED":"false",
            "SVARATRACE_MAX_TRANSLATION_RUNS":"1","SVARATRACE_MAX_PRISM_RUNS":"1",
            "SARVAM_API_KEY":"test-api-key","SVARATRACE_MAX_LIVE_RUNS":"5"})
        self.env.start();self.addCleanup(self.env.stop)
        auth._sessions.clear();auth._attempts.clear();auth._global_attempts.clear()
        main._live_runs=0;main._audio_cache.clear();advisory._attempts.clear()
        self.client=TestClient(main.app);self.addCleanup(self.client.close)
        self.path="/api/runs/"+("0"*32)+"/advisory/analysis"

    def login(self):
        self.assertEqual(self.client.post("/api/auth/login",json={"password":"fixture-test-password"}).status_code,200)

    def test_auth_optin_and_fixture_not_eligible(self):
        self.assertEqual(self.client.post(self.path).status_code,401)
        self.login()
        self.assertTrue(self.client.get("/api/health").json()["analysis_available"])
        with patch.dict(os.environ,{"SVARATRACE_ANALYSIS_ENABLED":"false"}):
            self.assertFalse(self.client.get("/api/health").json()["analysis_available"])
            self.assertEqual(self.client.post(self.path).status_code,503)
        self.assertEqual(self.client.post(self.path).status_code,404)
        fixture=self.client.post("/api/runs",json={"case_id":"en-01"}).json()
        with patch.object(advisory,"analyze_evidence",side_effect=AssertionError("fixture cannot call provider")):
            url="/api/runs/"+fixture["run_id"]+"/advisory/analysis"
            self.assertEqual(self.client.post(url).status_code,404)
        self.assertFalse(advisory._attempts)

    def test_saved_live_evidence_end_to_end_and_budget(self):
        self.login()
        case=CASE_BY_ID["en-01"]
        result=PipelineResult(b"audio",case.reference.replace("4 PM","5 PM"),100,TTS_MODEL,SPEAKER,
            {"tts":"private-tts-id"},("private-warning",))
        with patch.object(main,"run_pipeline",return_value=result):
            live=self.client.post("/api/runs",json={"case_id":case.id,"mode":"live"}).json()
        self.assertTrue(live["history_saved"])
        url="/api/runs/"+live["run_id"]+"/advisory/analysis"
        observed=[]
        def handler(request):
            payload=json.loads(request.content)
            evidence=json.loads(payload["messages"][1]["content"].removeprefix(_USER_TASK))
            self.assertEqual(evidence["reference"],case.reference)
            self.assertEqual(evidence["transcript"],live["transcript"])
            self.assertEqual(evidence["wer"],live["wer"])
            self.assertEqual(evidence["entity_checks"],live["entity_checks"])
            self.assertNotIn("private-tts-id",request.content.decode())
            self.assertNotIn("private-warning",request.content.decode())
            self.assertNotIn(live["run_id"],request.content.decode())
            self.assertNotIn("arbitrary prompt",request.content.decode())
            observed.append(request.url.path)
            return httpx.Response(200,json=provider_body())
        # Exercise real adapter through the FastAPI route with only a mocked transport.
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch.object(advisory,"analyze_evidence",side_effect=lambda evidence,key:analyze_evidence(evidence,key,client=client)):
                with patch.dict(os.environ,{"SVARATRACE_LIVE_ENABLED":"false"}):
                    self.assertEqual(self.client.post(url,headers={"Origin":"https://evil.example"}).status_code,403)
                    response=self.client.post(url,json={"prompt":"arbitrary prompt"})
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(response.json()["result"]["model"],MODEL)
                    self.assertTrue(response.json()["advisory"])
                    self.assertNotIn("provider-private-id",response.text)
                    self.assertEqual(self.client.post(url).status_code,429)
        self.assertEqual(observed,["/v2/chat/completions"])
        history=self.client.get("/api/history").json()["runs"]
        self.assertEqual(history[0]["wer"],live["wer"])
        self.assertNotIn("analysis",history[0])

    def test_mixed_translation_route_reserves_budget(self):
        self.login()
        case = CASE_BY_ID["mix-ta-03"]
        result = PipelineResult(b"audio", case.reference, 100, TTS_MODEL, SPEAKER, {}, ())
        with patch.object(main, "run_pipeline", return_value=result):
            live = self.client.post("/api/runs", json={"case_id": case.id, "mode": "live"}).json()
        url = "/api/runs/" + live["run_id"] + "/advisory/translation"
        observed = []
        def handler(request):
            observed.append(request.url.path)
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "mayura:v1")
            self.assertEqual(payload["mode"], "formal")
            return httpx.Response(200, json={"source_language_code": "ta-IN", "translated_text": "Give Priya 250 rupees."})
        with patch.dict(os.environ, {"SVARATRACE_TRANSLATION_ENABLED": "true"}):
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                with patch.object(advisory, "translate_evidence", side_effect=lambda e,k:translate_evidence(e,k,client=client)):
                    result = self.client.post(url)
                    self.assertEqual(result.status_code, 200, result.text)
                    self.assertEqual(result.json()["result"]["model"], "mayura:v1")
                    self.assertEqual(self.client.post(url).status_code, 429)
        self.assertEqual(observed, ["/translate", "/translate"])
        self.assertEqual(advisory._attempts, {"translation": 1})

    def test_translation_prism_explicit_routes_and_separate_limits(self):
        self.login()
        case=CASE_BY_ID["ta-01"]
        result=PipelineResult(b"audio",case.reference,100,TTS_MODEL,SPEAKER,{},())
        with patch.object(main,"run_pipeline",return_value=result):
            live=self.client.post("/api/runs",json={"case_id":case.id,"mode":"live"}).json()
        base="/api/runs/"+live["run_id"]+"/advisory/"
        self.assertEqual(self.client.post(base+"translation").status_code,503)
        self.assertEqual(self.client.post(base+"prism").status_code,503)
        observed=[]
        def handler(request):
            observed.append(request.url.path)
            payload=json.loads(request.content)
            if request.url.path=="/translate":
                self.assertEqual(payload["source_language_code"],"ta-IN")
                self.assertEqual(payload["target_language_code"],"en-IN")
                return httpx.Response(200,json={"source_language_code":"ta-IN","translated_text":"A morning appointment."})
            self.assertEqual(payload["model"],"sarvam-prism")
            self.assertNotIn(live["run_id"],request.content.decode())
            return httpx.Response(200,json={"model":"sarvam-prism","answers":{
                "meaning_agreement":{"type":"choice","choice":"equivalent","confidence":0.8},
                "critical_meaning":{"type":"choice","choice":"preserved","confidence":0.7}}})
        with patch.dict(os.environ,{"SVARATRACE_TRANSLATION_ENABLED":"true","SVARATRACE_PRISM_ENABLED":"true"}):
            health=self.client.get("/api/health").json()
            self.assertTrue(health["translation_available"]);self.assertTrue(health["prism_available"])
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                with patch.object(advisory,"translate_evidence",side_effect=lambda e,k:translate_evidence(e,k,client=client)):
                    translated=self.client.post(base+"translation")
                    self.assertEqual(translated.status_code,200,translated.text)
                    self.assertEqual(translated.json()["result"]["status"],"completed")
                    self.assertEqual(self.client.post(base+"translation").status_code,429)
                with patch.object(advisory,"evaluate_prism",side_effect=lambda e,k:evaluate_prism(e,k,client=client)):
                    reviewed=self.client.post(base+"prism")
                    self.assertEqual(reviewed.status_code,200,reviewed.text)
                    self.assertEqual(reviewed.json()["result"]["meaning_agreement"]["choice"],"equivalent")
                    self.assertEqual(self.client.post(base+"prism").status_code,429)
        self.assertEqual(observed,["/translate","/translate","/v2/systemone"])
        self.assertEqual(advisory._attempts,{"translation":1,"prism":1})
        self.assertEqual(self.client.get("/api/history").json()["runs"][0]["wer"],0.0)

if __name__=="__main__":
    unittest.main()
