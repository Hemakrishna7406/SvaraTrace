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
)

CASE_BY_ID = {case.id: case for case in CASES}
