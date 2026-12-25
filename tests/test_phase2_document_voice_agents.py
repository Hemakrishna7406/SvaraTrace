import json
import os
import re
import unittest
from unittest.mock import patch

import httpx

from backend.document_qa import (document_case, document_fixture, document_schema,
                                 read_document, submit_document)
from backend.phase2_common import Phase2Error
from backend.voice_agents_qa import (import_voice_agent_test, voice_agent_case,
                                     voice_agents_available)


DOC_ID = "doc-model-job-01"
DOC_KEY = "mock-document-secret-42"
VOICE_KEY = "mock-voice-secret-42"
VOICE_ENV = {
    "SVARATRACE_VOICE_AGENT_IMPORT_ENABLED": "true",
    "SVARATRACE_VOICE_AGENT_SYNTHETIC_ONLY": "true",
    "SARVAM_VOICE_AGENTS_API_KEY": VOICE_KEY,
    "SVARATRACE_VOICE_AGENT_ORG_ID": "org-test",
    "SVARATRACE_VOICE_AGENT_WORKSPACE_ID": "workspace-test",
    "SVARATRACE_VOICE_AGENT_SUITE_ID": "suite-test",
    "SVARATRACE_VOICE_AGENT_RUN_ID": "run-test",
    "SVARATRACE_VOICE_AGENT_CASE_ID": "case-test",
    "SVARATRACE_VOICE_AGENT_APP_ID": "app-test",
    "SVARATRACE_VOICE_AGENT_APP_VERSION": "3",
}


def mocked_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def doc_status(status="completed"):
    return {"job_id": DOC_ID, "status": status, "pipeline": "extract",
            "results_url": "https://untrusted.example/should-not-follow"}


def doc_result(status="completed"):
    expected = document_case()["expected"]
    result = dict(expected)
    result["buyer"] = None
    annotations = {key: {
        "confidence": 0 if value is None else 0.92,
        "sources": [] if value is None else [{
            "page_num": 1, "filename": "svaratrace-synthetic-invoice.pdf",
            "document_id": "provider-private-id", "bbox_norm": [.1, .2, .3, .4],
            "source_url": "https://untrusted.example/ignored",
        }],
    } for key, value in result.items()}
    usage = {"pages_total": 1, "pages_processed": 1,
             "pages_succeeded": 1 if status == "completed" else 0,
             "pages_failed": 0 if status == "completed" else 1}
    return {"job_id": DOC_ID, "type": "extract", "status": status, "usage": usage,
            "result": result, "annotations": annotations,
            "source_map": {"private-id": {"url": "https://untrusted.example/"}}}


class DocumentTests(unittest.TestCase):
    def test_fixture_is_deterministic_one_page_with_valid_xref(self):
        pdf = document_fixture()
        self.assertEqual(pdf, document_fixture())
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertEqual(pdf.count(b"/Type /Page "), 1)
        for field in document_case()["expected"].values():
            self.assertIn(str(field).encode("ascii"), pdf)
        self.assertIn(b"TEST DATA ONLY", pdf)
        xref = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
        self.assertEqual(pdf[xref:xref+4], b"xref")
        entries = pdf[xref:].splitlines()[3:8]
        for n, entry in enumerate(entries, 1):
            offset = int(entry.split()[0])
            self.assertTrue(pdf[offset:].startswith(f"{n} 0 obj".encode("ascii")))
        self.assertEqual(document_schema()["properties"]["total_inr"]["type"], "integer")

    def test_submit_exact_multipart_and_no_poll(self):
        requests = []
        def handler(request):
            requests.append(request)
            self.assertEqual(request.url.host, "api.sarvam.ai")
            self.assertEqual(request.url.path, "/doc-ai/v1/job/extract")
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.headers["api-subscription-key"], DOC_KEY)
            self.assertEqual(request.headers["Idempotency-Key"], "safe-test-id")
            body = request.read()
            self.assertIn(b"multipart/form-data", request.headers["content-type"].encode())
            for part in (b'name="file"', document_fixture(), b'name="schema"', b'"type":"object"',
                         b'name="mode"', b'basic', b'name="language"', b'en-IN',
                         b'name="model"', b'sarvam-vision-v1', b'name="output_format"', b'json'):
                self.assertIn(part, body)
            return httpx.Response(201, json={"job_id": DOC_ID, "status": "pending"})
        with mocked_client(handler) as client:
            result = submit_document(DOC_KEY, client=client, idempotency_key="safe-test-id")
        self.assertEqual(result["job_id"], DOC_ID)
        self.assertEqual(result["status"], "pending")
        self.assertEqual(len(requests), 1)

    def test_pending_is_one_status_get_and_no_resubmission(self):
        paths = []
        def handler(request):
            paths.append((request.method, request.url.host, request.url.path))
            return httpx.Response(200, json=doc_status("running"), headers={"Retry-After": "6"})
        with mocked_client(handler) as client:
            result = read_document(DOC_KEY, DOC_ID, client=client)
        self.assertEqual(result["status"], "running")
        self.assertEqual(result["retry_after"], 6)
        self.assertNotIn("fields", result)
        self.assertEqual(paths, [("GET", "api.sarvam.ai", f"/doc-ai/v1/job/{DOC_ID}/status")])

    def test_completed_validates_fields_and_redacts_source_metadata(self):
        paths = []
        def handler(request):
            paths.append((request.method, request.url.host, request.url.path))
            self.assertEqual(request.headers["api-subscription-key"], DOC_KEY)
            return httpx.Response(200, json=doc_status() if request.url.path.endswith("status") else doc_result())
        with mocked_client(handler) as client:
            result = read_document(DOC_KEY, DOC_ID, client=client)
        self.assertEqual(result["matched"], 3)
        self.assertEqual(result["total"], 4)
        buyer = next(x for x in result["fields"] if x["field"] == "buyer")
        self.assertEqual((buyer["matched"], buyer["observed"], buyer["confidence"]), (False, None, 0))
        total = next(x for x in result["fields"] if x["field"] == "total_inr")
        self.assertEqual(total["sources"], [{"page": 1, "bbox": [.1, .2, .3, .4]}])
        serialized = json.dumps(result)
        self.assertNotIn(DOC_KEY, serialized)
        self.assertNotIn("untrusted.example", serialized)
        self.assertNotIn("provider-private-id", serialized)
        self.assertEqual(len(paths), 2)
        self.assertTrue(all(method == "GET" and host == "api.sarvam.ai" for method, host, _ in paths))

    def test_partial_is_not_completed(self):
        def handler(request):
            return httpx.Response(200, json=doc_status("partially_completed")
                                  if request.url.path.endswith("status") else doc_result("partially_completed"))
        with mocked_client(handler) as client:
            result = read_document(DOC_KEY, DOC_ID, client=client)
        self.assertEqual(result["status"], "partially_completed")
        self.assertIn("Partial provider result", result["note"])

    def test_failed_or_rejected_no_result_get(self):
        for status in ("failed", "rejected"):
            with self.subTest(status=status):
                calls = []
                def handler(request):
                    calls.append(request)
                    return httpx.Response(200, json=doc_status(status))
                with mocked_client(handler) as client:
                    result = read_document(DOC_KEY, DOC_ID, client=client)
                self.assertEqual(result["status"], status)
                self.assertNotIn("fields", result)
                self.assertEqual(len(calls), 1)

    def test_invalid_provider_result_rejected(self):
        for mutation in (
            lambda b: b["result"].update(total_inr=True),
            lambda b: b["result"].update(extra="unrequested data"),
            lambda b: b["result"].update(invoice_number=DOC_KEY),
            lambda b: b["annotations"]["invoice_number"].update(confidence=1.01),
            lambda b: b["annotations"]["invoice_number"]["sources"][0].update(page_num=2),
            lambda b: b["annotations"]["invoice_number"]["sources"][0].update(bbox_norm=[0, 0, 3, 1]),
            lambda b: b["annotations"]["invoice_number"]["sources"][0].update(filename="private.pdf"),
            lambda b: b["usage"].update(pages_total=2),
            lambda b: b.update(job_id="different-id"),
        ):
            bad = doc_result()
            mutation(bad)
            with mocked_client(lambda req: httpx.Response(200, json=doc_status()
                               if req.url.path.endswith("status") else bad)) as client:
                with self.assertRaises(Phase2Error):
                    read_document(DOC_KEY, DOC_ID, client=client)

    def test_invalid_job_id_never_requests(self):
        with mocked_client(lambda _: self.fail("Unexpected network request")) as client:
            with self.assertRaises(Phase2Error):
                read_document(DOC_KEY, "https://outside.example/path", client=client)

    def test_key_redirect_and_provider_body_not_leaked(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(307, headers={"location": "http://outside.example/"}, text=DOC_KEY)
        with mocked_client(handler) as client:
            with self.assertRaises(Phase2Error) as result:
                submit_document(DOC_KEY, client=client)
        self.assertEqual(len(calls), 1)
        self.assertNotIn(DOC_KEY, str(result.exception))
        self.assertIn("redirect refused", str(result.exception))

    def test_credit_rate_limit_and_ambiguous_timeout_are_not_retried(self):
        for status in (402, 429, 503):
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(status, text=DOC_KEY)
            with mocked_client(handler) as client:
                with self.assertRaises(Phase2Error) as result:
                    submit_document(DOC_KEY, client=client)
            self.assertEqual(len(calls), 1)
            self.assertNotIn(DOC_KEY, str(result.exception))
        def timeout(request):
            raise httpx.ReadTimeout(DOC_KEY, request=request)
        with mocked_client(timeout) as client:
            with self.assertRaisesRegex(Phase2Error, "do not automatically submit again") as result:
                submit_document(DOC_KEY, client=client)
        self.assertNotIn(DOC_KEY, str(result.exception))


def voice_run(status="completed"):
    completed = 1 if status == "completed" else 0
    return {"run_id": "run-test", "test_suite_id": "suite-test", "app_id": "app-test",
            "app_version": 3, "scope": "test_case", "status": status,
            "frequency": 1, "total_executions": 1, "completed_executions": completed,
            "total_pass": completed, "created_by": {"type": "api_key", "id": VOICE_KEY},
            "test_cases": [{"test_case_id": "case-test", "total_executions": 1, "passed": completed}]}


def voice_result():
    return {"run_id": "run-test", "test_case_id": "case-test", "executions": [{
        "run_id": "run-test", "test_suite_id": "suite-test", "test_case_id": "case-test",
        "frequency_index": 0, "interaction_id": "hidden-provider-id",
        "transcript": [{"role": "user", "content": "காலை 9 மணிக்கு demo booking வேண்டும்"},
                       {"role": "assistant", "content": "Demo slot காலை 9 மணிக்கு."}],
        "evaluation_results": [{"name": "Repeats test time", "verdict": "Pass",
                                "reasoning": "The synthetic time is preserved."}],
    }]}


class VoiceAgentsTests(unittest.TestCase):
    def test_disabled_or_untrusted_ids_do_not_get_provider(self):
        for env in ({}, {**VOICE_ENV, "SVARATRACE_VOICE_AGENT_SYNTHETIC_ONLY": "false"},
                    {**VOICE_ENV, "SVARATRACE_VOICE_AGENT_CASE_ID": "../other"},
                    {**VOICE_ENV, "SVARATRACE_VOICE_AGENT_APP_VERSION": "0"}):
            with patch.dict(os.environ, env, clear=True):
                self.assertFalse(voice_agents_available())
                with mocked_client(lambda _: self.fail("Unexpected API call")) as client:
                    with self.assertRaises(Phase2Error):
                        import_voice_agent_test(client=client)

    def test_read_only_exact_ids_version_and_result(self):
        calls = []
        def handler(request):
            calls.append((request.method, request.url.host, request.url.path))
            self.assertEqual(request.headers["X-API-Key"], VOICE_KEY)
            self.assertNotIn("api-subscription-key", request.headers)
            return httpx.Response(200, json=voice_result() if request.url.path.endswith("/test-cases/case-test")
                                  else voice_run())
        with patch.dict(os.environ, VOICE_ENV, clear=True):
            self.assertTrue(voice_agents_available())
            with mocked_client(handler) as client:
                result = import_voice_agent_test(client=client)
        base = "/api/evals/v1/org-test/workspace-test/test-suites/suite-test/runs/run-test"
        self.assertEqual(calls, [("GET", "apps.sarvam.ai", base),
                                 ("GET", "apps.sarvam.ai", base + "/test-cases/case-test")])
        self.assertEqual(result["app_version"], 3)
        self.assertEqual(result["executions"][0]["turns"][0]["content"], "காலை 9 மணிக்கு demo booking வேண்டும்")
        self.assertEqual(result["executions"][0]["verdicts"][0]["verdict"], "Pass")
        self.assertIn("provider AI judge", result["note"])
        out = json.dumps(result, ensure_ascii=False)
        self.assertNotIn(VOICE_KEY, out)
        self.assertNotIn("hidden-provider-id", out)
        self.assertNotIn("workspace-test", out)
        self.assertEqual(voice_agent_case()["estimated_cost_inr"], 0)

    def test_wrong_version_or_scope_never_fetches_evidence(self):
        for changes in ({"app_version": 4}, {"scope": "suite"}, {"app_id": "another"},
                        {"test_cases": [{"test_case_id": "other-case", "total_executions": 1, "passed": 1}]}):
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(200, json={**voice_run(), **changes})
            with patch.dict(os.environ, VOICE_ENV, clear=True), mocked_client(handler) as client:
                with self.assertRaises(Phase2Error):
                    import_voice_agent_test(client=client)
            self.assertEqual(len(calls), 1)

    def test_running_or_failed_not_scored(self):
        for status in ("created", "running", "failed"):
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(200, json=voice_run(status))
            with patch.dict(os.environ, VOICE_ENV, clear=True), mocked_client(handler) as client:
                result = import_voice_agent_test(client=client)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result["status"], status)
            self.assertNotIn("executions", result)

    def test_invalid_transcript_and_verdict_are_not_imported(self):
        for mutate in (
            lambda b: b["executions"][0]["transcript"][0].update(role="tool"),
            lambda b: b["executions"][0]["transcript"][0].update(content=VOICE_KEY),
            lambda b: b["executions"][0]["evaluation_results"][0].update(verdict="Maybe"),
            lambda b: b["executions"][0]["evaluation_results"][0].update(verdict="Fail"),
            lambda b: b["executions"][0].update(test_case_id="different"),
            lambda b: b.update(executions=[]),
        ):
            bad = voice_result()
            mutate(bad)
            def handler(request):
                return httpx.Response(200, json=bad if request.url.path.endswith("/test-cases/case-test")
                                      else voice_run())
            with patch.dict(os.environ, VOICE_ENV, clear=True), mocked_client(handler) as client:
                with self.assertRaises(Phase2Error) as result:
                    import_voice_agent_test(client=client)
            self.assertNotIn(VOICE_KEY, str(result.exception))

    def test_http_error_and_redirect_dont_leak_or_follow(self):
        for status in (307, 401, 403, 429):
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(status, text=VOICE_KEY,
                                      headers={"Location": "http://outside.example"})
            with patch.dict(os.environ, VOICE_ENV, clear=True), mocked_client(handler) as client:
                with self.assertRaises(Phase2Error) as result:
                    import_voice_agent_test(client=client)
            self.assertEqual(len(calls), 1)
            self.assertNotIn(VOICE_KEY, str(result.exception))


if __name__ == "__main__":
    unittest.main()
