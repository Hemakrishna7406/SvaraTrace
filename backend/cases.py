"""Curated synthetic reference utterances; no user data or benchmark claims."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    language: str
    language_code: str
    text: str
    entities: tuple[str, ...]
    fixture_transcript: str
    stt_mode: str = "codemix"
    pro_only: bool = False
    spoken_reference: str | None = None
    expected_affect: str | None = None

    @property
    def reference(self) -> str:
        """Spoken lexical reference, excluding non-spoken markup."""
        return self.spoken_reference if self.spoken_reference is not None else self.text


CASES = (
    Case("ta-01", "Tamil", "ta-IN", "மதுரைக்கு காலை 9 மணிக்கு பேருந்து புறப்படும்.", ("மதுரைக்கு", "9"), "மதுரைக்கு காலை 9 மணிக்கு பேருந்து புறப்படும்.", "transcribe"),
    Case("ta-02", "Tamil", "ta-IN", "உங்கள் சந்திப்பு சென்னை சென்ட்ரலில் 3 மணிக்கு.", ("சென்னை சென்ட்ரலில்", "3"), "உங்கள் சந்திப்பு சென்னை சென்ட்ரலில் 5 மணிக்கு.", "transcribe"),
    Case("ta-03", "Tamil", "ta-IN", "மருந்து 2 முறை எடுத்துக் கொள்ளவும்.", ("2",), "மருந்து 2 முறை எடுத்துக் கொள்ளவும்.", "transcribe"),
    Case("mix-ta-01", "Tanglish", "ta-IN", "நாளைக்கு Zoom meeting 10 மணிக்கு start ஆகும்.", ("Zoom", "10"), "நாளைக்கு Zoom meeting 10 மணிக்கு start ஆகும்."),
    Case("mix-ta-02", "Tanglish", "ta-IN", "Payment reference ST 478 ஐ note பண்ணுங்க.", ("ST 478",), "Payment reference ST 487 ஐ note பண்ணுங்க."),
    Case("mix-ta-03", "Tanglish", "ta-IN", "சென்னை office ல் Priya கிட்ட 250 ரூபாய் கொடுங்க.", ("Priya", "250"), "சென்னை office ல் Priya கிட்ட 250 ரூபாய் கொடுங்க."),
    Case("hi-01", "Hindi", "hi-IN", "आपकी ट्रेन 6 बजे जयपुर से निकलेगी।", ("6", "जयपुर"), "आपकी ट्रेन 6 बजे जयपुर से निकलेगी।", "transcribe"),
    Case("hi-02", "Hindi", "hi-IN", "दवा सुबह 2 बजे नहीं, 8 बजे लें।", ("2", "नहीं", "8"), "दवा सुबह 2 बजे, 8 बजे लें।", "transcribe"),
    Case("mix-hi-01", "Hinglish", "hi-IN", "आपका order number 473 है, delivery Friday को होगी।", ("473", "Friday"), "आपका order number 437 है, delivery Friday को होगी।"),
    Case("mix-hi-02", "Hinglish", "hi-IN", "Neha को OTP नहीं बताना, सिर्फ email भेजना।", ("Neha", "OTP", "नहीं"), "Neha को OTP नहीं बताना, सिर्फ email भेजना।"),
    Case("en-01", "English", "en-IN", "The appointment is with Dr Rao at 4 PM.", ("Dr Rao", "4"), "The appointment is with Dr Rao at 4 PM.", "transcribe"),
    Case("en-02", "English", "en-IN", "Your invoice number is 4812 and the total is 350 rupees.", ("4812", "350"), "Your invoice number is 4812 and the total is 530 rupees.", "transcribe"),
    # Explicit Pro-only scripts. Affect is a listening rubric, never an ASR score.
    Case("pro-happy-01", "English", "en-IN",
         "<happy>Good news! Your appointment is confirmed for 4 PM.</happy>",
         ("4 PM",), "Good news! Your appointment is confirmed for 4 PM.", "transcribe",
         pro_only=True, spoken_reference="Good news! Your appointment is confirmed for 4 PM.",
         expected_affect="Happy; listen for an upbeat, natural delivery."),
    Case("pro-sad-01", "English", "en-IN",
         "<sad>I'm sorry, the Chennai train has been cancelled.</sad>",
         ("Chennai", "cancelled"), "I'm sorry, the Chennai train has been cancelled.", "transcribe",
         pro_only=True, spoken_reference="I'm sorry, the Chennai train has been cancelled.",
         expected_affect="Sad; listen for a subdued, empathetic tone."),
    Case("pro-angry-01", "English", "en-IN",
         "<angry>The wrong invoice was sent. Please correct invoice 4812 today.</angry>",
         ("4812",), "The wrong invoice was sent. Please correct invoice 4821 today.", "transcribe",
         pro_only=True, spoken_reference="The wrong invoice was sent. Please correct invoice 4812 today.",
         expected_affect="Angry; listen for controlled frustration, not merely loudness."),
    Case("pro-whisper-01", "English", "en-IN",
         "<whisper>The library closes at 6 PM. Please speak softly.</whisper>",
         ("6 PM",), "The library closes at 6 PM. Please speak softly.", "transcribe",
         pro_only=True, spoken_reference="The library closes at 6 PM. Please speak softly.",
         expected_affect="Whisper; listen for breathy, quiet intelligibility."),
    Case("pro-laugh-01", "English", "en-IN",
         "That was a funny story. [LAUGH] Let's meet in Chennai tomorrow.",
         ("Chennai",), "That was a funny story. Let's meet in Chennai tomorrow.", "transcribe",
         pro_only=True, spoken_reference="That was a funny story. Let's meet in Chennai tomorrow.",
         expected_affect="Laugh; listen for a natural laugh at the intended boundary."),
    Case("pro-sigh-01", "English", "en-IN",
         "The queue is long. [SIGH] Our ticket number is 52.",
         ("52",), "The queue is long. Our ticket number is 52.", "transcribe",
         pro_only=True, spoken_reference="The queue is long. Our ticket number is 52.",
         expected_affect="Sigh; listen for a natural sigh between sentences."),
)

CASE_BY_ID = {case.id: case for case in CASES}
