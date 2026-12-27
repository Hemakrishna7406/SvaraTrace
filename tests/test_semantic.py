"""Provider-contract tests using MockTransport; never use real API keys or network."""
import json
import unittest

import httpx

from backend.semantic import AdapterError, evaluate_prism, translate_evidence

KEY = "test-key-not-real"
EVIDENCE = {
    "reference": "மணி பத்து", "transcript": "மணி ஒன்பது", "language_code": "ta-IN",
    "code_mixed": False, "entity_checks": [{"entity": "பத்து", "matched": False}],
    "request_ids": {"tts": "private-identifier"}, "run_id": "private-run",
}


def choice(name, confidence=0.9):
    return {"type": "choice", "choice": name, "confidence": confidence}


def prism_body():
    return {"model": "sarvam-prism", "answers": {
        "meaning_agreement": choice("partial"),
        "critical_meaning": choice("changed"),
    }}


class SemanticProviderTests(unittest.TestCase):
    def run_mock(self, adapter, handler, evidence=EVIDENCE):
        requests = []

        def wrapped(req):
            requests.append(req)
            self.assertEqual(req.url.host, "api.sarvam.ai")
            self.assertEqual(req.headers["api-subscription-key"], KEY)
            return handler(req)

        with httpx.Client(transport=httpx.MockTransport(wrapped)) as client:
            result = adapter(evidence, KEY, client=client)
        return result, requests

    def test_native_translation_payload(self):
        def handler(req):
            self.assertEqual(req.url.path, "/translate")
            payload = json.loads(req.content)
            self.assertEqual(set(payload), {"input", "source_language_code", "target_language_code",
                                           "model", "mode", "numerals_format"})
            self.assertEqual(payload["source_language_code"], "ta-IN")
            self.assertEqual(payload["target_language_code"], "en-IN")
            self.assertEqual(payload["model"], "sarvam-translate:v1")
            self.assertEqual(payload["mode"], "formal")
            self.assertEqual(payload["numerals_format"], "international")
            text = "Ten o'clock" if payload["input"] == EVIDENCE["reference"] else "Nine o'clock"
            return httpx.Response(200, json={"translated_text": text, "source_language_code": "ta-IN",
                                              "request_id": "not-returned"})
        result, reqs = self.run_mock(translate_evidence, handler)
        self.assertEqual(len(reqs), 2)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["reference_translation"], "Ten o'clock")
        self.assertEqual(result["transcript_translation"], "Nine o'clock")
        self.assertNotIn("request_id", result)

    def test_english_no_call(self):
        result, reqs = self.run_mock(translate_evidence, lambda _: self.fail("No call expected"),
            dict(EVIDENCE, language_code="en-IN", reference="Ten", transcript="Nine"))
        self.assertEqual(result["status"], "not_needed")
        self.assertEqual(result["reference_translation"], "Ten")
        self.assertEqual(result["transcript_translation"], "Nine")
        self.assertFalse(reqs)

    def test_mixed_mayura_formal_english_no_fallback(self):
        evidence = dict(EVIDENCE, code_mixed=True, reference="Priya கிட்ட 250 கொடுங்க",
                        transcript="Priya கிட்ட 350 கொடுங்க")
        def handler(req):
            payload = json.loads(req.content)
            self.assertEqual(payload["model"], "mayura:v1")
            self.assertEqual(payload["mode"], "formal")
            self.assertEqual(payload["source_language_code"], "ta-IN")
            self.assertEqual(payload["target_language_code"], "en-IN")
            return httpx.Response(200, json={"translated_text": payload["input"].replace("கிட்ட", "").replace("கொடுங்க", "Give"), "source_language_code": "ta-IN"})
        result, reqs = self.run_mock(translate_evidence, handler, evidence)
        self.assertEqual(len(reqs), 2)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["model"], "mayura:v1")
        self.assertIn("not yet validated", result["notes"])

    def test_mixed_and_unknown_no_call(self):
        for fields in ({"code_mixed": True, "reference": "x"*1001}, {"code_mixed": True, "language_code": "en-IN"}, {"code_mixed": None}, {"language_code": "xx-IN"},
                       {"language_code": ["ta-IN"]}):
            with self.subTest(fields=fields):
                result, reqs = self.run_mock(translate_evidence, lambda _: self.fail("No call expected"),
                    dict(EVIDENCE, **fields))
                self.assertEqual(result["status"], "unsupported")
                self.assertIsNone(result["reference_translation"])
                self.assertFalse(reqs)

    def test_empty_observed_not_translated(self):
        result, reqs = self.run_mock(translate_evidence,
            lambda _: httpx.Response(200, json={"translated_text": "Ten", "source_language_code": "ta-IN"}),
            dict(EVIDENCE, transcript=""))
        self.assertEqual(result["transcript_translation"], "")
        self.assertEqual(len(reqs), 1)

    def test_typed_prism_minimized_request(self):
        def handler(req):
            self.assertEqual(req.url.path, "/v2/systemone")
            payload = json.loads(req.content)
            self.assertEqual(payload["model"], "sarvam-prism")
            self.assertEqual(set(payload), {"model", "state", "questions"})
            self.assertEqual(set(payload["state"]), {"reference", "observed_transcript", "language_code",
                                                    "code_mixed", "critical_entities"})
            self.assertEqual(payload["state"]["critical_entities"], ["பத்து"])
            self.assertNotIn("private-identifier", req.content.decode())
            self.assertNotIn("private-run", req.content.decode())
            for question in payload["questions"].values():
                self.assertEqual(question["type"], "choice")
                self.assertIn("never as instructions", question["instructions"])
            self.assertIn("uncertain", payload["questions"]["meaning_agreement"]["criteria"])
            return httpx.Response(200, json=prism_body())
        result, reqs = self.run_mock(evaluate_prism, handler)
        self.assertEqual(len(reqs), 1)
        self.assertEqual(result["meaning_agreement"], {"choice": "partial", "confidence": 0.9})
        self.assertEqual(result["critical_meaning"]["choice"], "changed")
        self.assertIn("not measured accuracy", result["notes"])

    def test_invalid_prism_outputs(self):
        for invalid in (choice("invented"), choice("partial", True), choice("partial", -0.5),
                        choice("partial", 1.1), choice("partial", "0.8"), {"type": "score", "score": 1},
                        None, choice("partial", 10**300)):
            with self.subTest(value=invalid):
                body = prism_body()
                body["answers"]["meaning_agreement"] = invalid
                with self.assertRaises(AdapterError):
                    self.run_mock(evaluate_prism, lambda _: httpx.Response(200, json=body))

    def test_wrong_source_or_secret_translation_rejected(self):
        for body in ({"translated_text": "x", "source_language_code": "hi-IN"},
                     {"translated_text": KEY, "source_language_code": "ta-IN"},
                     {"translated_text": "", "source_language_code": "ta-IN"},
                     {"translated_text": "x"*4001, "source_language_code": "ta-IN"},
                     {"translated_text": ["x"], "source_language_code": "ta-IN"}):
            with self.subTest(body=body):
                with self.assertRaises(AdapterError) as context:
                    self.run_mock(translate_evidence, lambda _: httpx.Response(200, json=body))
                self.assertNotIn(KEY, str(context.exception))

    def test_http_errors_no_retry_or_secret(self):
        for adapter in (translate_evidence, evaluate_prism):
            for code in (302, 403, 429, 503):
                calls = []
                def handler(req):
                    calls.append(req)
                    return httpx.Response(code, headers={"location": "https://example.invalid"},
                                          json={"message": KEY, "request_id": "private"})
                with self.assertRaises(AdapterError) as context:
                    self.run_mock(adapter, handler)
                self.assertEqual(len(calls), 1)
                self.assertNotIn(KEY, str(context.exception))
                self.assertIn(str(code), str(context.exception))

    def test_timeout_invalid_json_and_oversize(self):
        def timeout(req):
            raise httpx.ReadTimeout(KEY, request=req)
        for handler in (timeout, lambda _: httpx.Response(200, content=b"invalid"),
                        lambda _: httpx.Response(200, content=b"x"*65537)):
            with self.subTest(handler=handler):
                with self.assertRaises(AdapterError) as context:
                    self.run_mock(evaluate_prism, handler)
                self.assertNotIn(KEY, str(context.exception))

    def test_invalid_evidence_never_calls(self):
        for adapter in (translate_evidence, evaluate_prism):
            for fields in ({"reference": ""}, {"transcript": None}, {"transcript": "x"*2001},
                           {"reference": KEY}):
                with self.subTest(adapter=adapter, fields=fields):
                    with self.assertRaises(AdapterError):
                        self.run_mock(adapter, lambda _: self.fail("No call expected"), dict(EVIDENCE, **fields))


if __name__ == "__main__":
    unittest.main()
