"""Curated synthetic reference utterances; no user data or benchmark claims."""
from dataclasses import dataclass

# Public Flash/Saaras REST intersection. No Pro-wide access claim is implied.
BASE_LANGUAGES = {
    'en-IN': 'English', 'hi-IN': 'Hindi', 'ta-IN': 'Tamil', 'bn-IN': 'Bengali',
    'mr-IN': 'Marathi', 'od-IN': 'Odia', 'gu-IN': 'Gujarati', 'te-IN': 'Telugu',
    'kn-IN': 'Kannada', 'ml-IN': 'Malayalam', 'pa-IN': 'Punjabi',
}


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
    def base_language(self) -> str:
        return BASE_LANGUAGES[self.language_code]

    @property
    def code_mixed(self) -> bool:
        return self.stt_mode == 'codemix'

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
    # Expanded native-script/English synthetic corpus: 3 native + 3 code-mixed
    # samples per additional Indic language. Native-speaker review pending.
    Case("bn-01", "Bengali", "bn-IN", "শিলিগুড়ি থেকে কলকাতার ট্রেন সকাল 7টায় ছাড়বে।", ("শিলিগুড়ি", "7টায়"), "শিলিগুড়ি থেকে কলকাতার ট্রেন সকাল 7টায় ছাড়বে।", "transcribe"),
    Case("bn-02", "Bengali", "bn-IN", "আপনার আবেদনের নম্বর 4821 এবং শেষ তারিখ 17 জানুয়ারি।", ("4821", "17 জানুয়ারি"), "আপনার আবেদনের নম্বর 4812 এবং শেষ তারিখ 17 জানুয়ারি।", "transcribe"),
    Case("bn-03", "Bengali", "bn-IN", "মোট বিল 1250 টাকা 75 পয়সা, এখনই পরিশোধ করবেন না।", ("1250", "75", "না"), "মোট বিল 1250 টাকা 75 পয়সা, এখনই পরিশোধ করবেন না।", "transcribe"),
    Case("mix-bn-01", "Bengali-English", "bn-IN", "আগামীকাল Riya-র Zoom meeting সকাল 10টায় শুরু হবে।", ("Riya", "Zoom meeting", "10টায়"), "আগামীকাল Riya-র Zoom meeting সকাল 10টায় শুরু হবে।"),
    Case("mix-bn-02", "Bengali-English", "bn-IN", "Invoice ID BN 407-টা payment করার আগে verify করুন।", ("BN 407", "payment"), "Invoice ID BN 470-টা payment করার আগে verify করুন।"),
    Case("mix-bn-03", "Bengali-English", "bn-IN", "Backup শেষ না হওয়া পর্যন্ত server NODE 17 restart করবেন না।", ("Backup", "NODE 17", "না"), "Backup শেষ না হওয়া পর্যন্ত server NODE 17 restart করবেন না।"),

    Case("mr-01", "Marathi", "mr-IN", "पुण्याला जाणारी बस सकाळी 8 वाजता सुटेल.", ("पुण्याला", "8"), "पुण्याला जाणारी बस सकाळी 8 वाजता सुटेल.", "transcribe"),
    Case("mr-02", "Marathi", "mr-IN", "आपला अर्ज क्रमांक 6148 आहे आणि अंतिम तारीख 28 फेब्रुवारी आहे.", ("6148", "28 फेब्रुवारी"), "आपला अर्ज क्रमांक 6418 आहे आणि अंतिम तारीख 28 फेब्रुवारी आहे.", "transcribe"),
    Case("mr-03", "Marathi", "mr-IN", "एकूण रक्कम 1350 रुपये आहे, 1530 रुपये नाही.", ("1350", "1530", "नाही"), "एकूण रक्कम 1350 रुपये आहे, 1530 रुपये नाही.", "transcribe"),
    Case("mix-mr-01", "Marathi-English", "mr-IN", "उद्या Neha सोबत Zoom meeting सकाळी 11 वाजता आहे.", ("Neha", "Zoom meeting", "11"), "उद्या Neha सोबत Zoom meeting सकाळी 11 वाजता आहे."),
    Case("mix-mr-02", "Marathi-English", "mr-IN", "Order ID MH 705 आहे, payment करण्याआधी तपासा.", ("MH 705", "payment"), "Order ID MH 750 आहे, payment करण्याआधी तपासा."),
    Case("mix-mr-03", "Marathi-English", "mr-IN", "Backup पूर्ण होईपर्यंत server NODE 6 restart करू नका.", ("Backup", "NODE 6", "नका"), "Backup पूर्ण होईपर्यंत server NODE 6 restart करू नका."),

    Case("od-01", "Odia", "od-IN", "କଟକରୁ ପୁରୀ ଯାଉଥିବା ବସ୍ ସକାଳ 8ଟାରେ ଛାଡ଼ିବ।", ("କଟକରୁ", "ପୁରୀ", "8ଟାରେ"), "କଟକରୁ ପୁରୀ ଯାଉଥିବା ବସ୍ ସକାଳ 8ଟାରେ ଛାଡ଼ିବ।", "transcribe"),
    Case("od-02", "Odia", "od-IN", "ଆପଣଙ୍କ ଆବେଦନ ନମ୍ବର 5621 ଏବଂ ଶେଷ ତାରିଖ 17 ଜାନୁଆରୀ।", ("5621", "17 ଜାନୁଆରୀ"), "ଆପଣଙ୍କ ଆବେଦନ ନମ୍ବର 5261 ଏବଂ ଶେଷ ତାରିଖ 17 ଜାନୁଆରୀ।", "transcribe"),
    Case("od-03", "Odia", "od-IN", "ମୋଟ ଦେୟ 750 ଟଙ୍କା 50 ପଇସା, ଏବେ ଦିଅନ୍ତୁ ନାହିଁ।", ("750", "50", "ନାହିଁ"), "ମୋଟ ଦେୟ 750 ଟଙ୍କା 50 ପଇସା, ଏବେ ଦିଅନ୍ତୁ ନାହିଁ।", "transcribe"),
    Case("mix-od-01", "Odia-English", "od-IN", "ଆସନ୍ତାକାଲି Ananya ସହ Zoom meeting ସକାଳ 10ଟାରେ ହେବ।", ("Ananya", "Zoom meeting", "10ଟାରେ"), "ଆସନ୍ତାକାଲି Ananya ସହ Zoom meeting ସକାଳ 10ଟାରେ ହେବ।"),
    Case("mix-od-02", "Odia-English", "od-IN", "Order ID OD 409 ଅଛି, payment କରିବା ପୂର୍ବରୁ ଯାଞ୍ଚ କରନ୍ତୁ।", ("OD 409", "payment"), "Order ID OD 490 ଅଛି, payment କରିବା ପୂର୍ବରୁ ଯାଞ୍ଚ କରନ୍ତୁ।"),
    Case("mix-od-03", "Odia-English", "od-IN", "Backup ଶେଷ ନହେବା ପର୍ଯ୍ୟନ୍ତ server NODE 9 restart କରନ୍ତୁ ନାହିଁ।", ("Backup", "NODE 9", "ନାହିଁ"), "Backup ଶେଷ ନହେବା ପର୍ଯ୍ୟନ୍ତ server NODE 9 restart କରନ୍ତୁ ନାହିଁ।"),

    Case("gu-01", "Gujarati", "gu-IN", "સુરતથી અમદાવાદ જતી ટ્રેન સવારે 7 વાગ્યે ઉપડશે.", ("સુરતથી", "અમદાવાદ", "7"), "સુરતથી અમદાવાદ જતી ટ્રેન સવારે 7 વાગ્યે ઉપડશે.", "transcribe"),
    Case("gu-02", "Gujarati", "gu-IN", "તમારી અરજીનો નંબર 3158 છે અને છેલ્લી તારીખ 17 જાન્યુઆરી છે.", ("3158", "17 જાન્યુઆરી"), "તમારી અરજીનો નંબર 3518 છે અને છેલ્લી તારીખ 17 જાન્યુઆરી છે.", "transcribe"),
    Case("gu-03", "Gujarati", "gu-IN", "કુલ રકમ 1250 રૂપિયા છે, 1520 રૂપિયા નથી.", ("1250", "1520", "નથી"), "કુલ રકમ 1250 રૂપિયા છે, 1520 રૂપિયા નથી.", "transcribe"),
    Case("mix-gu-01", "Gujarati-English", "gu-IN", "કાલે Meera સાથે Zoom meeting સવારે 10 વાગ્યે છે.", ("Meera", "Zoom meeting", "10"), "કાલે Meera સાથે Zoom meeting સવારે 10 વાગ્યે છે."),
    Case("mix-gu-02", "Gujarati-English", "gu-IN", "Order ID GJ 602 છે, payment કરતાં પહેલાં ચકાસો.", ("GJ 602", "payment"), "Order ID GJ 620 છે, payment કરતાં પહેલાં ચકાસો."),
    Case("mix-gu-03", "Gujarati-English", "gu-IN", "Backup પૂરું ન થાય ત્યાં સુધી server NODE 4 restart કરશો નહીં.", ("Backup", "NODE 4", "નહીં"), "Backup પૂરું ન થાય ત્યાં સુધી server NODE 4 restart કરશો નહીં."),

    Case("te-01", "Telugu", "te-IN", "విజయవాడ నుంచి గుంటూరుకు వెళ్లే బస్సు ఉదయం 6 గంటలకు బయలుదేరుతుంది.", ("విజయవాడ", "గుంటూరుకు", "6"), "విజయవాడ నుంచి గుంటూరుకు వెళ్లే బస్సు ఉదయం 6 గంటలకు బయలుదేరుతుంది.", "transcribe"),
    Case("te-02", "Telugu", "te-IN", "మీ దరఖాస్తు సంఖ్య 7261, చివరి తేదీ 17 జనవరి.", ("7261", "17 జనవరి"), "మీ దరఖాస్తు సంఖ్య 7621, చివరి తేదీ 17 జనవరి.", "transcribe"),
    Case("te-03", "Telugu", "te-IN", "మొత్తం చెల్లించాల్సిన డబ్బు 950 రూపాయలు, ఇప్పుడు చెల్లించవద్దు.", ("950", "చెల్లించవద్దు"), "మొత్తం చెల్లించాల్సిన డబ్బు 950 రూపాయలు, ఇప్పుడు చెల్లించవద్దు.", "transcribe"),
    Case("mix-te-01", "Telugu-English", "te-IN", "రేపు Kavya తో Zoom meeting ఉదయం 11 గంటలకు ఉంది.", ("Kavya", "Zoom meeting", "11"), "రేపు Kavya తో Zoom meeting ఉదయం 11 గంటలకు ఉంది."),
    Case("mix-te-02", "Telugu-English", "te-IN", "Order ID AP 309, payment చేసే ముందు చెక్ చేయండి.", ("AP 309", "payment"), "Order ID AP 390, payment చేసే ముందు చెక్ చేయండి."),
    Case("mix-te-03", "Telugu-English", "te-IN", "Backup పూర్తయ్యే వరకు server NODE 8 restart చేయవద్దు.", ("Backup", "NODE 8", "చేయవద్దు"), "Backup పూర్తయ్యే వరకు server NODE 8 restart చేయవద్దు."),

    Case("kn-01", "Kannada", "kn-IN", "ಮಂಗಳೂರಿನಿಂದ ಮೈಸೂರಿಗೆ ಹೋಗುವ ರೈಲು ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ ಹೊರಡುತ್ತದೆ.", ("ಮಂಗಳೂರಿನಿಂದ", "ಮೈಸೂರಿಗೆ", "9"), "ಮಂಗಳೂರಿನಿಂದ ಮೈಸೂರಿಗೆ ಹೋಗುವ ರೈಲು ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ ಹೊರಡುತ್ತದೆ.", "transcribe"),
    Case("kn-02", "Kannada", "kn-IN", "ನಿಮ್ಮ ಅರ್ಜಿ ಸಂಖ್ಯೆ 6142 ಮತ್ತು ಕೊನೆಯ ದಿನಾಂಕ 28 ಫೆಬ್ರವರಿ.", ("6142", "28 ಫೆಬ್ರವರಿ"), "ನಿಮ್ಮ ಅರ್ಜಿ ಸಂಖ್ಯೆ 6412 ಮತ್ತು ಕೊನೆಯ ದಿನಾಂಕ 28 ಫೆಬ್ರವರಿ.", "transcribe"),
    Case("kn-03", "Kannada", "kn-IN", "ಒಟ್ಟು ಮೊತ್ತ 1750 ರೂಪಾಯಿ, ಈಗ ಪಾವತಿಸಬೇಡಿ.", ("1750", "ಪಾವತಿಸಬೇಡಿ"), "ಒಟ್ಟು ಮೊತ್ತ 1750 ರೂಪಾಯಿ, ಈಗ ಪಾವತಿಸಬೇಡಿ.", "transcribe"),
    Case("mix-kn-01", "Kannada-English", "kn-IN", "ನಾಳೆ Anil ಜೊತೆ Zoom meeting ಬೆಳಿಗ್ಗೆ 10 ಗಂಟೆಗೆ ಇದೆ.", ("Anil", "Zoom meeting", "10"), "ನಾಳೆ Anil ಜೊತೆ Zoom meeting ಬೆಳಿಗ್ಗೆ 10 ಗಂಟೆಗೆ ಇದೆ."),
    Case("mix-kn-02", "Kannada-English", "kn-IN", "Order ID KA 506, payment ಮಾಡುವ ಮೊದಲು ಪರಿಶೀಲಿಸಿ.", ("KA 506", "payment"), "Order ID KA 560, payment ಮಾಡುವ ಮೊದಲು ಪರಿಶೀಲಿಸಿ."),
    Case("mix-kn-03", "Kannada-English", "kn-IN", "Backup ಮುಗಿಯುವವರೆಗೂ server NODE 12 restart ಮಾಡಬೇಡಿ.", ("Backup", "NODE 12", "ಮಾಡಬೇಡಿ"), "Backup ಮುಗಿಯುವವರೆಗೂ server NODE 12 restart ಮಾಡಬೇಡಿ."),

    Case("ml-01", "Malayalam", "ml-IN", "കൊച്ചിയിൽ നിന്ന് തൃശ്ശൂരിലേക്കുള്ള ബസ് രാവിലെ 8 മണിക്ക് പുറപ്പെടും.", ("കൊച്ചിയിൽ", "തൃശ്ശൂരിലേക്കുള്ള", "8"), "കൊച്ചിയിൽ നിന്ന് തൃശ്ശൂരിലേക്കുള്ള ബസ് രാവിലെ 8 മണിക്ക് പുറപ്പെടും.", "transcribe"),
    Case("ml-02", "Malayalam", "ml-IN", "നിങ്ങളുടെ അപേക്ഷാ നമ്പർ 5814, അവസാന തീയതി 17 ജനുവരി.", ("5814", "17 ജനുവരി"), "നിങ്ങളുടെ അപേക്ഷാ നമ്പർ 5184, അവസാന തീയതി 17 ജനുവരി.", "transcribe"),
    Case("ml-03", "Malayalam", "ml-IN", "ആകെ തുക 1250 രൂപയും 75 പൈസയും ആണ്, ഇപ്പോൾ അടയ്ക്കരുത്.", ("1250", "75", "അടയ്ക്കരുത്"), "ആകെ തുക 1250 രൂപയും 75 പൈസയും ആണ്, ഇപ്പോൾ അടയ്ക്കരുത്.", "transcribe"),
    Case("mix-ml-01", "Malayalam-English", "ml-IN", "നാളെ Deepa യുമായി Zoom meeting രാവിലെ 10 മണിക്ക് ഉണ്ട്.", ("Deepa", "Zoom meeting", "10"), "നാളെ Deepa യുമായി Zoom meeting രാവിലെ 10 മണിക്ക് ഉണ്ട്."),
    Case("mix-ml-02", "Malayalam-English", "ml-IN", "Order ID KL 705 ആണ്, payment ചെയ്യുന്നതിനു മുമ്പ് പരിശോധിക്കുക.", ("KL 705", "payment"), "Order ID KL 750 ആണ്, payment ചെയ്യുന്നതിനു മുമ്പ് പരിശോധിക്കുക."),
    Case("mix-ml-03", "Malayalam-English", "ml-IN", "Backup പൂർത്തിയാകുന്നതുവരെ server NODE 5 restart ചെയ്യരുത്.", ("Backup", "NODE 5", "ചെയ്യരുത്"), "Backup പൂർത്തിയാകുന്നതുവരെ server NODE 5 restart ചെയ്യരുത്."),

    Case("pa-01", "Punjabi", "pa-IN", "ਲੁਧਿਆਣਾ ਤੋਂ ਅੰਮ੍ਰਿਤਸਰ ਜਾਣ ਵਾਲੀ ਗੱਡੀ ਸਵੇਰੇ 7 ਵਜੇ ਚੱਲੇਗੀ।", ("ਲੁਧਿਆਣਾ", "ਅੰਮ੍ਰਿਤਸਰ", "7"), "ਲੁਧਿਆਣਾ ਤੋਂ ਅੰਮ੍ਰਿਤਸਰ ਜਾਣ ਵਾਲੀ ਗੱਡੀ ਸਵੇਰੇ 7 ਵਜੇ ਚੱਲੇਗੀ।", "transcribe"),
    Case("pa-02", "Punjabi", "pa-IN", "ਤੁਹਾਡੀ ਅਰਜ਼ੀ ਦਾ ਨੰਬਰ 4318 ਹੈ ਅਤੇ ਆਖਰੀ ਮਿਤੀ 17 ਜਨਵਰੀ ਹੈ।", ("4318", "17 ਜਨਵਰੀ"), "ਤੁਹਾਡੀ ਅਰਜ਼ੀ ਦਾ ਨੰਬਰ 4138 ਹੈ ਅਤੇ ਆਖਰੀ ਮਿਤੀ 17 ਜਨਵਰੀ ਹੈ।", "transcribe"),
    Case("pa-03", "Punjabi", "pa-IN", "ਕੁੱਲ ਰਕਮ 1550 ਰੁਪਏ ਹੈ, ਹੁਣੇ ਭੁਗਤਾਨ ਨਾ ਕਰੋ।", ("1550", "ਨਾ"), "ਕੁੱਲ ਰਕਮ 1550 ਰੁਪਏ ਹੈ, ਹੁਣੇ ਭੁਗਤਾਨ ਨਾ ਕਰੋ।", "transcribe"),
    Case("mix-pa-01", "Punjabi-English", "pa-IN", "ਕੱਲ੍ਹ Harpreet ਨਾਲ Zoom meeting ਸਵੇਰੇ 11 ਵਜੇ ਹੈ।", ("Harpreet", "Zoom meeting", "11"), "ਕੱਲ੍ਹ Harpreet ਨਾਲ Zoom meeting ਸਵੇਰੇ 11 ਵਜੇ ਹੈ।"),
    Case("mix-pa-02", "Punjabi-English", "pa-IN", "Order ID PB 607 ਹੈ, payment ਕਰਨ ਤੋਂ ਪਹਿਲਾਂ ਜਾਂਚ ਕਰੋ।", ("PB 607", "payment"), "Order ID PB 670 ਹੈ, payment ਕਰਨ ਤੋਂ ਪਹਿਲਾਂ ਜਾਂਚ ਕਰੋ।"),
    Case("mix-pa-03", "Punjabi-English", "pa-IN", "Backup ਪੂਰਾ ਹੋਣ ਤੱਕ server NODE 7 restart ਨਾ ਕਰੋ।", ("Backup", "NODE 7", "ਨਾ"), "Backup ਪੂਰਾ ਹੋਣ ਤੱਕ server NODE 7 restart ਨਾ ਕਰੋ।"),

)

CASE_BY_ID = {case.id: case for case in CASES}
