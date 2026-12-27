"""Dictate clip contract tests: exact cached bytes, no network or credentials."""
from email import policy
from email.parser import BytesParser
import io
import json
import unittest
import wave

import httpx

from backend.dictate import DICTATE_MODEL, DictateError, evaluate_dictate, validate_wav

KEY = "mock-dictate-key-never-real"
META = {"language_code": "ta-IN", "code_mixed": False, "reference": "do not send this"}


def wav(seconds=1, *, rate=8000):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(b"\0\0" * int(rate * seconds))
    return buffer.getvalue()


AUDIO = wav()


def body(**overrides):
    return dict({
        "model": DICTATE_MODEL, "transcript": "hello um world", "text": "Hello world.",
        "language_code": "ta-IN", "degraded": None, "request_id": "private-provider-request",
        "corrections": [],
        "usage": {"audio_duration_s": 1.0, "words": 3, "llm_input_tokens": 30, "llm_output_tokens": 3},
    }, **overrides)


def parts(request):
    msg = BytesParser(policy=policy.default).parsebytes(
        b"Content-Type: " + request.headers["content-type"].encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + request.content
    )
    return {part.get_param("name", header="content-disposition"): part for part in msg.iter_parts()}


class DictateTests(unittest.TestCase):
    def call(self, handler, audio=AUDIO, meta=META):
        requests = []

        def wrapped(request):
            requests.append(request)
            self.assertEqual(str(request.url), "https://api.sarvam.ai/v2/dictate")
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.headers["api-subscription-key"], KEY)
            return handler(request)

        # Even an injected client configured to redirect must not follow upstream.
        with httpx.Client(transport=httpx.MockTransport(wrapped), follow_redirects=True) as client:
            result = evaluate_dictate(audio, meta, KEY, client=client)
        return result, requests

    def test_same_audio_multipart_exact_options(self):
        def inspect(request):
            self.assertTrue(request.headers["content-type"].startswith("multipart/form-data;"))
            fields = parts(request)
            self.assertEqual(set(fields), {"language_code", "mode", "model", "style", "file"})
            self.assertEqual(fields["file"].get_payload(decode=True), AUDIO)
            self.assertEqual(fields["file"].get_filename(), "sample.wav")
            self.assertEqual(fields["file"].get_content_type(), "audio/wav")
            self.assertEqual(fields["language_code"].get_content(), "ta-IN")
            self.assertEqual(fields["mode"].get_content(), "transcribe")
            self.assertEqual(fields["model"].get_content(), DICTATE_MODEL)
            self.assertEqual(json.loads(fields["style"].get_content()), {"preset": "clean"})
            self.assertNotIn(b"do not send this", request.content)
            return httpx.Response(200, json=body())
        result, requests = self.call(inspect)
        self.assertEqual(len(requests), 1)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["transcript"], "hello um world")
        self.assertEqual(result["text"], "Hello world.")
        self.assertEqual(result["usage"]["words"], 3)
        self.assertNotIn("request_id", result)

    def test_odia_codemix_endpoint_specific_code(self):
        def inspect(request):
            fields = parts(request)
            self.assertEqual(fields["language_code"].get_content(), "or-IN")
            self.assertEqual(fields["mode"].get_content(), "codemix")
            return httpx.Response(200, json=body(language_code="or-IN"))
        result, requests = self.call(inspect, meta=dict(META, language_code="od-IN", code_mixed=True))
        self.assertEqual(result["requested_language_code"], "or-IN")
        self.assertEqual(result["mode"], "codemix")
        self.assertEqual(len(requests), 1)

    def test_degraded_is_raw_fallback(self):
        for reason in ("llm_timeout", "llm_error", "llm_guard_failed", "llm_context_limit", "asr_error", "asr_timeout"):
            with self.subTest(reason=reason):
                result, _ = self.call(lambda _: httpx.Response(200, json=body(text="hello um world", degraded=reason)))
                self.assertEqual(result["status"], "degraded")
                self.assertEqual(result["transcript"], result["text"])
                self.assertEqual(result["degraded"], reason)
                self.assertIn("raw fallback", result["notes"])

    def test_silence_valid_empty_text(self):
        result, _ = self.call(lambda _: httpx.Response(200, json=body(
            text="", transcript="", language_code=None, usage={
                "audio_duration_s": 1, "words": 0, "llm_input_tokens": None, "llm_output_tokens": None
            })))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["text"], "")
        self.assertIn("No speech", result["notes"])
        self.assertIsNone(result["usage"]["llm_input_tokens"])

    def test_valid_corrections_only_safe_fields(self):
        result, _ = self.call(lambda _: httpx.Response(200, json=body(corrections=[
            {"heard": "nee", "wrote": "நீ", "source": "vocabulary", "ignored": KEY}
        ])))
        self.assertEqual(result["corrections"], [{"heard": "nee", "wrote": "நீ", "source": "vocabulary"}])

    def test_invalid_wav_rejected_before_call(self):
        for audio in (None, b"", b"definitely not wav", "path.wav", bytearray(AUDIO),
                      AUDIO[:-2], wav(0), wav(30), b"x"*10_000_001):
            with self.subTest(value_type=type(audio), size=len(audio) if audio is not None else 0):
                with self.assertRaises(DictateError):
                    self.call(lambda _: self.fail("Unexpected provider call"), audio=audio)
        self.assertAlmostEqual(validate_wav(wav(29.999)), 29.999, places=2)

    def test_invalid_metadata_rejected_before_call(self):
        for meta in ({}, None, dict(META, language_code="auto"), dict(META, code_mixed="true"),
                     dict(META, language_code=["ta-IN"]), dict(META, language_code="xx-IN")):
            with self.subTest(meta=meta):
                with self.assertRaises(DictateError):
                    self.call(lambda _: self.fail("Unexpected provider call"), meta=meta)

    def test_malformed_outcomes_rejected(self):
        cases = [body(text=None), body(transcript=KEY), body(text=KEY), body(text="x"*16001),
                 body(text="\x00"), body(model="dictate-v1"), body(degraded="unknown"),
                 body(degraded="llm_error"), body(language_code="od-IN"), body(language_code=[]),
                 body(corrections=[{"heard":"x","wrote":"y","source": "invented"}]),
                 body(corrections=[{"heard":"x","wrote":KEY,"source":"reference"}]),
                 body(corrections=None), body(usage=None)]
        for field in ("degraded", "language_code", "transcript", "text", "corrections", "usage"):
            value = body()
            del value[field]
            cases.append(value)
        for value in cases:
            with self.subTest(value=value):
                with self.assertRaises(DictateError) as ctx:
                    self.call(lambda _: httpx.Response(200, json=value))
                self.assertNotIn(KEY, str(ctx.exception))

    def test_incomplete_usage_counts_keep_valid_text_without_invention(self):
        for usage in ({"audio_duration_s": 1, "words": 3}, {"audio_duration_s": 1}):
            result, requests = self.call(lambda _: httpx.Response(200, json=body(usage=usage)))
            self.assertEqual(len(requests), 1)
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["transcript"], "hello um world")
            self.assertEqual(result["text"], "Hello world.")
            for field in ("words", "llm_input_tokens", "llm_output_tokens"):
                self.assertEqual(result["usage"][field], usage.get(field))
            self.assertIn("llm_input_tokens", result["missing_usage_fields"])
            self.assertIn("unavailable", result["notes"])

    def test_invalid_usage_rejected(self):
        for updates in ({"audio_duration_s": True}, {"audio_duration_s": 0}, {"audio_duration_s": 30},
                        {"audio_duration_s": 12.5}, {"words": True}, {"words": -1},
                        {"llm_input_tokens": -1}, {"llm_output_tokens": 0.5}):
            usage = dict(body()["usage"], **updates)
            with self.subTest(updates=updates):
                with self.assertRaises(DictateError):
                    self.call(lambda _: httpx.Response(200, json=body(usage=usage)))

    def test_http_error_redirect_and_no_retry(self):
        for code in (307, 403, 429, 503):
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(code, headers={"location": "http://api.sarvam.ai/v2/dictate"},
                                      json={"message": KEY})
            with self.subTest(code=code):
                with self.assertRaises(DictateError) as ctx:
                    self.call(handler)
                self.assertEqual(len(calls), 1)
                self.assertIn(str(code), str(ctx.exception))
                self.assertNotIn(KEY, str(ctx.exception))

    def test_timeout_invalid_json_and_oversize(self):
        def timeout(request):
            raise httpx.ReadTimeout(KEY, request=request)
        for handler in (timeout, lambda _: httpx.Response(200, content=b"not json"),
                        lambda _: httpx.Response(200, content=b"x"*(256*1024+1))):
            with self.assertRaises(DictateError) as ctx:
                self.call(handler)
            self.assertNotIn(KEY, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
