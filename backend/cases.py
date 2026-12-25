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

    # Additional synthetic stress cases for lexical regression coverage.
    Case("ta-04", "Tamil", "ta-IN", "புதிய விண்ணப்பத்தின் கடைசி தேதி 17-01-2027.", ("17-01-2027",), "புதிய விண்ணப்பத்தின் கடைசி தேதி 17-01-2027.", "transcribe"),
    Case("ta-05", "Tamil", "ta-IN", "திருச்சியில் இருந்து கோயம்புத்தூருக்கு 187 கிலோமீட்டர் பயணம்.", ("திருச்சியில்", "கோயம்புத்தூருக்கு", "187"), "திருச்சியில் இருந்து கோயம்புத்தூருக்கு 178 கிலோமீட்டர் பயணம்.", "transcribe"),
    Case("ta-06", "Tamil", "ta-IN", "மொத்தத் தொகை 1250 ரூபாய் 75 பைசா.", ("1250", "75"), "மொத்தத் தொகை 1250 ரூபாய் 75 பைசா.", "transcribe"),
    Case("ta-07", "Tamil", "ta-IN", "அறை எண் 208, கட்டிடம் எண் 3.", ("208", "3"), "அறை எண் 280, கட்டிடம் எண் 3.", "transcribe"),
    Case("mix-ta-04", "Tanglish", "ta-IN", "AWS region Mumbai, instance ID AB 907 ஐ verify பண்ணுங்க.", ("AWS", "Mumbai", "AB 907"), "AWS region Mumbai, instance ID AB 907 ஐ verify பண்ணுங்க."),
    Case("mix-ta-05", "Tanglish", "ta-IN", "Invoice 7042 இல் GST 18 percent correct இருக்கணும்.", ("7042", "GST", "18 percent"), "Invoice 7402 இல் GST 18 percent correct இருக்கணும்."),
    Case("mix-ta-06", "Tanglish", "ta-IN", "GitHub issue 135 ஐ close பண்ண வேண்டாம்.", ("GitHub", "135", "வேண்டாம்"), "GitHub issue 135 ஐ close பண்ண வேண்டாம்."),
    Case("mix-ta-07", "Tanglish", "ta-IN", "Deploy version 2.14.3, backup மட்டும் இப்போ run பண்ணு.", ("2.14.3", "backup"), "Deploy version 2.14.3, backup மட்டும் இப்போ run பண்ணு."),
    Case("hi-03", "Hindi", "hi-IN", "आपका टोकन 407 है और काउंटर नंबर 12 है।", ("407", "12"), "आपका टोकन 470 है और काउंटर नंबर 12 है।", "transcribe"),
    Case("hi-04", "Hindi", "hi-IN", "अगली परीक्षा 28 फरवरी को 9 बजे होगी।", ("28", "फरवरी", "9"), "अगली परीक्षा 28 फरवरी को 9 बजे होगी।", "transcribe"),
    Case("hi-05", "Hindi", "hi-IN", "कुल राशि 1500 रुपये और छूट 12 प्रतिशत है।", ("1500", "12"), "कुल राशि 1500 रुपये और छूट 15 प्रतिशत है।", "transcribe"),
    Case("mix-hi-03", "Hinglish", "hi-IN", "कृपया Delhi office में ticket code RX 509 verify करें।", ("Delhi", "RX 509"), "कृपया Delhi office में ticket code RX 509 verify करें।"),
    Case("mix-hi-04", "Hinglish", "hi-IN", "API version 3.2.1 है, पुराने endpoint को use मत करना।", ("API", "3.2.1", "मत"), "API version 3.2.1 है, पुराने endpoint को use करना।"),
    Case("mix-hi-05", "Hinglish", "hi-IN", "Payment amount 785 rupees है, account नहीं बदलना।", ("785", "नहीं"), "Payment amount 758 rupees है, account नहीं बदलना।"),
    Case("en-03", "English", "en-IN", "Change request CR 902 is due on 17 January 2027.", ("CR 902", "17 January 2027"), "Change request CR 902 is due on 17 January 2027.", "transcribe"),
    Case("en-04", "English", "en-IN", "Do not restart server NODE 17 until the backup completes.", ("not", "NODE 17"), "Do restart server NODE 17 until the backup completes.", "transcribe"),
    Case("en-05", "English", "en-IN", "The final reading is 23.75 kilograms, not 27.35.", ("23.75", "not", "27.35"), "The final reading is 23.75 kilograms, not 27.35.", "transcribe"),
    Case("en-06", "English", "en-IN", "Flight AB 208 departs Bengaluru at 8:35 PM.", ("AB 208", "Bengaluru", "8:35 PM"), "Flight AB 208 departs Bengaluru at 8:53 PM.", "transcribe"),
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
