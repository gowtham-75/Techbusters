"""Deterministic phrase bank used by the mock LLM provider.

Every string is keyed by a `content_key` and a language code. Explanations restate only
facts present in the original messages. Missing languages fall back to English and the
response is labelled `not_available_in_mock`.
"""

from __future__ import annotations

PHRASES: dict[str, dict[str, str]] = {
    "security:NO_OBVIOUS_THREAT": {
        "en": "Security assessment: no obvious threat detected. This is not a guarantee of safety or the sender's identity.",
        "ta": "பாதுகாப்பு மதிப்பீடு: வெளிப்படையான ஆபத்து கண்டறியப்படவில்லை. இது பாதுகாப்புக்கோ அனுப்புநரின் அடையாளத்துக்கோ உத்தரவாதம் அல்ல.",
        "hi": "सुरक्षा जाँच: कोई स्पष्ट खतरा नहीं मिला। यह सुरक्षा या भेजने वाले की पहचान की गारंटी नहीं है।",
        "te": "భద్రతా పరిశీలన: స్పష్టమైన ప్రమాదం కనబడలేదు. ఇది భద్రతకు లేదా పంపినవారి గుర్తింపుకు హామీ కాదు.",
        "kn": "ಸುರಕ್ಷತಾ ಪರಿಶೀಲನೆ: ಸ್ಪಷ್ಟ ಅಪಾಯ ಕಂಡುಬಂದಿಲ್ಲ. ಇದು ಸುರಕ್ಷತೆ ಅಥವಾ ಕಳುಹಿಸಿದವರ ಗುರುತಿನ ಖಾತರಿಯಲ್ಲ.",
        "ml": "സുരക്ഷാ പരിശോധന: വ്യക്തമായ അപകടം കണ്ടെത്തിയില്ല. ഇത് സുരക്ഷയുടെയോ അയച്ചയാളുടെ തിരിച്ചറിയലിന്റെയോ ഉറപ്പല്ല.",
        "hinglish": "Security check: koi saaf khatra nahi mila. Yeh safety ya sender ki pehchaan ki guarantee nahi hai.",
        "tanglish": "Security check: velippadaiyaana aabathu theriyala. Idhu safety-kko sender yaar-nu therinjukkavo guarantee illa.",
    },
    "security:SUSPICIOUS": {
        "en": "Scam awareness alert: suspicious message. Be careful. Do not open its links, make payments or share an OTP, PIN or password. Verify through an official app or a trusted phone number.",
        "ta": "மோசடி எச்சரிக்கை: சந்தேகமான செய்தி. இணைப்புகளைத் திறக்காதீர்கள், பணம் செலுத்தாதீர்கள், OTP, PIN அல்லது கடவுச்சொல்லைப் பகிராதீர்கள். அதிகாரப்பூர்வ செயலி அல்லது நம்பகமான தொலைபேசி எண்ணில் சரிபாருங்கள்.",
        "hi": "धोखाधड़ी चेतावनी: संदिग्ध संदेश। लिंक न खोलें, भुगतान न करें और OTP, PIN या पासवर्ड न बताएँ। आधिकारिक ऐप या भरोसेमंद फोन नंबर से पुष्टि करें।",
        "te": "మోసం హెచ్చరిక: అనుమానాస్పద సందేశం. లింకులు తెరవవద్దు, చెల్లింపులు చేయవద్దు, OTP, PIN లేదా పాస్‌వర్డ్ పంచుకోవద్దు. అధికారిక యాప్ లేదా నమ్మకమైన ఫోన్ నంబరుతో నిర్ధారించండి.",
        "kn": "ಮೋಸದ ಎಚ್ಚರಿಕೆ: ಅನುಮಾನಾಸ್ಪದ ಸಂದೇಶ. ಲಿಂಕ್ ತೆರೆಯಬೇಡಿ, ಹಣ ಪಾವತಿಸಬೇಡಿ, OTP, PIN ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಹಂಚಬೇಡಿ. ಅಧಿಕೃತ ಆ್ಯಪ್ ಅಥವಾ ನಂಬಿಕೆಯ ಫೋನ್ ಸಂಖ್ಯೆಯಿಂದ ಪರಿಶೀಲಿಸಿ.",
        "ml": "തട്ടിപ്പ് മുന്നറിയിപ്പ്: സംശയകരമായ സന്ദേശം. ലിങ്കുകൾ തുറക്കരുത്, പണം നൽകരുത്, OTP, PIN അല്ലെങ്കിൽ പാസ്‌വേഡ് പങ്കിടരുത്. ഔദ്യോഗിക ആപ്പ് അല്ലെങ്കിൽ വിശ്വസനീയമായ ഫോൺ നമ്പർ വഴി പരിശോധിക്കുക.",
        "hinglish": "Scam alert: yeh message suspicious hai. Link mat kholiye, payment mat kijiye, OTP, PIN ya password mat batayiye. Official app ya bharosemand phone number se confirm kijiye.",
        "tanglish": "Scam alert: indha message sandhegamaa irukku. Link-a thirakkaadheenga, panam kattaadheenga, OTP, PIN, password share pannaadheenga. Official app illa nambikkaiyaana phone number-la verify pannunga.",
    },
    "security:POTENTIAL_SCAM": {
        "en": "Scam awareness alert: potential scam or phishing. Do not open its links, make payments or share personal details, an OTP, PIN or password. Contact the organization through its official app or a trusted phone number.",
        "ta": "மோசடி எச்சரிக்கை: இது மோசடியாக இருக்கலாம். இணைப்புகளைத் திறக்காதீர்கள், பணம் செலுத்தாதீர்கள், தனிப்பட்ட தகவல், OTP, PIN அல்லது கடவுச்சொல்லைப் பகிராதீர்கள். அதிகாரப்பூர்வ செயலி அல்லது நம்பகமான எண்ணில் தொடர்புகொள்ளுங்கள்.",
        "hi": "धोखाधड़ी चेतावनी: संभावित धोखाधड़ी या फिशिंग। लिंक न खोलें, भुगतान न करें और निजी जानकारी, OTP, PIN या पासवर्ड न बताएँ। संस्था के आधिकारिक ऐप या भरोसेमंद नंबर पर संपर्क करें।",
        "te": "మోసం హెచ్చరిక: ఇది మోసం లేదా ఫిషింగ్ కావచ్చు. లింకులు తెరవవద్దు, చెల్లింపులు చేయవద్దు, వ్యక్తిగత వివరాలు, OTP, PIN లేదా పాస్‌వర్డ్ పంచుకోవద్దు. అధికారిక యాప్ లేదా నమ్మకమైన నంబరుతో సంప్రదించండి.",
        "kn": "ಮೋಸದ ಎಚ್ಚರಿಕೆ: ಇದು ಮೋಸ ಅಥವಾ ಫಿಶಿಂಗ್ ಆಗಿರಬಹುದು. ಲಿಂಕ್ ತೆರೆಯಬೇಡಿ, ಹಣ ಪಾವತಿಸಬೇಡಿ, ವೈಯಕ್ತಿಕ ಮಾಹಿತಿ, OTP, PIN ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಹಂಚಬೇಡಿ. ಅಧಿಕೃತ ಆ್ಯಪ್ ಅಥವಾ ನಂಬಿಕೆಯ ಸಂಖ್ಯೆಗೆ ಸಂಪರ್ಕಿಸಿ.",
        "ml": "തട്ടിപ്പ് മുന്നറിയിപ്പ്: ഇത് തട്ടിപ്പോ ഫിഷിങ്ങോ ആകാം. ലിങ്കുകൾ തുറക്കരുത്, പണം നൽകരുത്, സ്വകാര്യ വിവരങ്ങൾ, OTP, PIN അല്ലെങ്കിൽ പാസ്‌വേഡ് പങ്കിടരുത്. ഔദ്യോഗിക ആപ്പ് അല്ലെങ്കിൽ വിശ്വസനീയ നമ്പർ വഴി ബന്ധപ്പെടുക.",
        "hinglish": "Scam alert: yeh scam ya phishing ho sakta hai. Link mat kholiye, payment mat kijiye, personal details, OTP, PIN ya password mat batayiye. Official app ya bharosemand number se contact kijiye.",
        "tanglish": "Scam alert: idhu scam illa phishing-aa irukkalaam. Link thirakkaadheenga, panam kattaadheenga, personal details, OTP, PIN, password share pannaadheenga. Official app illa nambikkaiyaana number-la contact pannunga.",
    },
    "security:MALICIOUS_LINK": {
        "en": "Scam awareness alert: malicious link detected by the reputation service. Do not open the link or provide personal or financial information. Use the official app or a trusted phone number instead.",
        "ta": "மோசடி எச்சரிக்கை: பாதுகாப்புச் சேவை தீங்கான இணைப்பைக் கண்டறிந்துள்ளது. இணைப்பைத் திறக்காதீர்கள், தனிப்பட்ட அல்லது நிதித் தகவலை வழங்காதீர்கள். அதிகாரப்பூர்வ செயலி அல்லது நம்பகமான எண்ணைப் பயன்படுத்துங்கள்.",
        "hi": "धोखाधड़ी चेतावनी: सुरक्षा सेवा ने हानिकारक लिंक पाया है। लिंक न खोलें और निजी या वित्तीय जानकारी न दें। आधिकारिक ऐप या भरोसेमंद फोन नंबर का उपयोग करें।",
        "te": "మోసం హెచ్చరిక: భద్రతా సేవ హానికరమైన లింకును గుర్తించింది. లింకు తెరవవద్దు, వ్యక్తిగత లేదా ఆర్థిక సమాచారం ఇవ్వవద్దు. అధికారిక యాప్ లేదా నమ్మకమైన నంబరును వాడండి.",
        "kn": "ಮೋಸದ ಎಚ್ಚರಿಕೆ: ಸುರಕ್ಷತಾ ಸೇವೆ ಹಾನಿಕರ ಲಿಂಕ್ ಗುರುತಿಸಿದೆ. ಲಿಂಕ್ ತೆರೆಯಬೇಡಿ, ವೈಯಕ್ತಿಕ ಅಥವಾ ಹಣಕಾಸಿನ ಮಾಹಿತಿ ನೀಡಬೇಡಿ. ಅಧಿಕೃತ ಆ್ಯಪ್ ಅಥವಾ ನಂಬಿಕೆಯ ಸಂಖ್ಯೆಯನ್ನು ಬಳಸಿ.",
        "ml": "തട്ടിപ്പ് മുന്നറിയിപ്പ്: സുരക്ഷാ സേവനം അപകടകരമായ ലിങ്ക് കണ്ടെത്തി. ലിങ്ക് തുറക്കരുത്, സ്വകാര്യ അല്ലെങ്കിൽ സാമ്പത്തിക വിവരം നൽകരുത്. ഔദ്യോഗിക ആപ്പ് അല്ലെങ്കിൽ വിശ്വസനീയ നമ്പർ ഉപയോഗിക്കുക.",
        "hinglish": "Scam alert: security service ne malicious link paaya hai. Link mat kholiye aur personal ya financial information mat dijiye. Official app ya bharosemand phone number use kijiye.",
        "tanglish": "Scam alert: security service aabathaana link-a kandupidichirukku. Link thirakkaadheenga, personal illa financial information kudukkaadheenga. Official app illa nambikkaiyaana number use pannunga.",
    },
    "security:UNABLE_TO_VERIFY": {
        "en": "Security assessment: unable to verify. A link or the available information could not be verified. HTTPS and a missing threat match do not prove safety. Do not use the link; verify through an official app or a trusted phone number.",
        "ta": "பாதுகாப்பு மதிப்பீடு: சரிபார்க்க முடியவில்லை. இணைப்பு அல்லது தகவல் உறுதிப்படுத்தப்படவில்லை. HTTPS பாதுகாப்புக்கு உத்தரவாதம் அல்ல. இணைப்பைப் பயன்படுத்தாமல் அதிகாரப்பூர்வ செயலி அல்லது நம்பகமான எண்ணில் சரிபாருங்கள்.",
        "hi": "सुरक्षा जाँच: पुष्टि नहीं हो सकी। लिंक या जानकारी की पुष्टि नहीं हुई। HTTPS सुरक्षा की गारंटी नहीं है। लिंक का उपयोग न करें; आधिकारिक ऐप या भरोसेमंद नंबर से पुष्टि करें।",
        "te": "భద్రతా పరిశీలన: నిర్ధారించలేకపోయాము. లింకు లేదా సమాచారం ధృవీకరించబడలేదు. HTTPS భద్రతకు హామీ కాదు. లింకు వాడవద్దు; అధికారిక యాప్ లేదా నమ్మకమైన నంబరుతో నిర్ధారించండి.",
        "kn": "ಸುರಕ್ಷತಾ ಪರಿಶೀಲನೆ: ದೃಢಪಡಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಲಿಂಕ್ ಅಥವಾ ಮಾಹಿತಿ ದೃಢಪಟ್ಟಿಲ್ಲ. HTTPS ಸುರಕ್ಷತೆಯ ಖಾತರಿಯಲ್ಲ. ಲಿಂಕ್ ಬಳಸಬೇಡಿ; ಅಧಿಕೃತ ಆ್ಯಪ್ ಅಥವಾ ನಂಬಿಕೆಯ ಸಂಖ್ಯೆಯಿಂದ ಪರಿಶೀಲಿಸಿ.",
        "ml": "സുരക്ഷാ പരിശോധന: സ്ഥിരീകരിക്കാൻ കഴിഞ്ഞില്ല. ലിങ്കോ വിവരമോ സ്ഥിരീകരിച്ചിട്ടില്ല. HTTPS സുരക്ഷയുടെ ഉറപ്പല്ല. ലിങ്ക് ഉപയോഗിക്കരുത്; ഔദ്യോഗിക ആപ്പ് അല്ലെങ്കിൽ വിശ്വസനീയ നമ്പർ വഴി പരിശോധിക്കുക.",
        "hinglish": "Security check: verify nahi ho paaya. Link ya information confirm nahi hui. HTTPS safety ki guarantee nahi hai. Link use mat kijiye; official app ya bharosemand number se confirm kijiye.",
        "tanglish": "Security check: verify panna mudiyala. Link illa information confirm aagala. HTTPS safety guarantee illa. Link use pannaadheenga; official app illa nambikkaiyaana number-la verify pannunga.",
    },
    # ------------------------------------------------------------------ explanations
    "explain:MSG001": {
        "en": "You have received an electricity bill reminder. The bill amount is ₹2,450 and it is due on 15 December. Please pay it before the due date. The message does not mention the year or any late fee.",
        "ta": "உங்களுக்கு மின்சாரக் கட்டண நினைவூட்டல் வந்துள்ளது. கட்டணத் தொகை ₹2,450. இது டிசம்பர் 15 அன்று செலுத்த வேண்டியது. கடைசி தேதிக்கு முன் செலுத்துங்கள். ஆண்டு அல்லது தாமதக் கட்டணம் பற்றி செய்தியில் குறிப்பிடப்படவில்லை.",
        "hi": "आपको बिजली बिल का रिमाइंडर मिला है। बिल की राशि ₹2,450 है और यह 15 दिसंबर को देय है। कृपया अंतिम तिथि से पहले भुगतान करें। संदेश में साल या किसी लेट फीस का ज़िक्र नहीं है।",
        "te": "మీకు విద్యుత్ బిల్లు రిమైండర్ వచ్చింది. బిల్లు మొత్తం ₹2,450, ఇది డిసెంబర్ 15న చెల్లించాలి. దయచేసి గడువు తేదీకి ముందే చెల్లించండి. సంవత్సరం లేదా ఆలస్య రుసుము గురించి సందేశంలో లేదు.",
        "kn": "ನಿಮಗೆ ವಿದ್ಯುತ್ ಬಿಲ್ ಜ್ಞಾಪನೆ ಬಂದಿದೆ. ಬಿಲ್ ಮೊತ್ತ ₹2,450, ಇದನ್ನು ಡಿಸೆಂಬರ್ 15 ರಂದು ಪಾವತಿಸಬೇಕು. ದಯವಿಟ್ಟು ಕೊನೆಯ ದಿನಾಂಕದ ಮೊದಲು ಪಾವತಿಸಿ. ವರ್ಷ ಅಥವಾ ತಡ ಶುಲ್ಕದ ಬಗ್ಗೆ ಸಂದೇಶದಲ್ಲಿ ಹೇಳಿಲ್ಲ.",
        "ml": "നിങ്ങൾക്ക് വൈദ്യുതി ബിൽ ഓർമ്മപ്പെടുത്തൽ ലഭിച്ചു. ബിൽ തുക ₹2,450 ആണ്, ഇത് ഡിസംബർ 15-ന് അടയ്ക്കേണ്ടതാണ്. ദയവായി അവസാന തീയതിക്ക് മുമ്പ് അടയ്ക്കുക. വർഷമോ പിഴയോ സന്ദേശത്തിൽ പറയുന്നില്ല.",
        "hinglish": "Aapko electricity bill ka reminder aaya hai. Bill amount ₹2,450 hai aur due date 15 December hai. Due date se pehle payment kar dijiye. Message mein year ya late fee ka zikr nahi hai.",
        "tanglish": "Ungalukku electricity bill reminder vandhirukku. Bill amount ₹2,450, due date December 15. Due date-kku munnadi kattidunga. Year-o late fee-o message-la sollala.",
    },
    "explain:MSG002": {
        "en": "This is a message from the College Administration. Students must submit their project reports before Friday. The message does not say the exact time or where to submit.",
        "ta": "இது கல்லூரி நிர்வாகத்திடமிருந்து வந்த செய்தி. மாணவர்கள் தங்கள் ப்ராஜெக்ட் அறிக்கைகளை வெள்ளிக்கிழமைக்கு முன் சமர்ப்பிக்க வேண்டும். சரியான நேரம் அல்லது சமர்ப்பிக்கும் இடம் குறிப்பிடப்படவில்லை.",
        "hi": "यह कॉलेज प्रशासन का संदेश है। छात्रों को अपनी प्रोजेक्ट रिपोर्ट शुक्रवार से पहले जमा करनी है। संदेश में सही समय या जमा करने की जगह नहीं बताई गई है।",
        "te": "ఇది కళాశాల పరిపాలన నుండి వచ్చిన సందేశం. విద్యార్థులు తమ ప్రాజెక్ట్ నివేదికలను శుక్రవారం లోపు సమర్పించాలి. ఖచ్చితమైన సమయం లేదా ఎక్కడ సమర్పించాలో సందేశంలో చెప్పలేదు.",
        "kn": "ಇದು ಕಾಲೇಜು ಆಡಳಿತದಿಂದ ಬಂದ ಸಂದೇಶ. ವಿದ್ಯಾರ್ಥಿಗಳು ತಮ್ಮ ಪ್ರಾಜೆಕ್ಟ್ ವರದಿಗಳನ್ನು ಶುಕ್ರವಾರದ ಮೊದಲು ಸಲ್ಲಿಸಬೇಕು. ನಿಖರ ಸಮಯ ಅಥವಾ ಎಲ್ಲಿ ಸಲ್ಲಿಸಬೇಕು ಎಂದು ಸಂದೇಶದಲ್ಲಿ ಹೇಳಿಲ್ಲ.",
        "ml": "ഇത് കോളേജ് അഡ്മിനിസ്ട്രേഷനിൽ നിന്നുള്ള സന്ദേശമാണ്. വിദ്യാർത്ഥികൾ അവരുടെ പ്രോജക്റ്റ് റിപ്പോർട്ടുകൾ വെള്ളിയാഴ്ചയ്ക്ക് മുമ്പ് സമർപ്പിക്കണം. കൃത്യമായ സമയമോ എവിടെ സമർപ്പിക്കണമെന്നോ സന്ദേശത്തിൽ പറയുന്നില്ല.",
        "hinglish": "Yeh College Administration ka message hai. Students ko apni project report Friday se pehle submit karni hai. Exact time ya kahan submit karna hai, yeh message mein nahi bataya gaya.",
        "tanglish": "Idhu College Administration-la irundhu vandha message. Students project report-a Friday-kku munnadi submit pannanum. Exact time-o, enga submit pannanum-o message-la sollala.",
    },
    "explain:MSG003": {
        "en": "Your bank says your account statement is now available, with a link to view it. This is for information only. The link has not been verified as safe — it is safer to open your statement in your official bank app instead.",
        "ta": "உங்கள் வங்கிக் கணக்கு அறிக்கை இப்போது கிடைக்கிறது என்று செய்தி கூறுகிறது, அதைப் பார்க்க ஒரு இணைப்பும் உள்ளது. இது தகவலுக்கு மட்டுமே. அந்த இணைப்பு பாதுகாப்பானது என்று சரிபார்க்கப்படவில்லை — உங்கள் அதிகாரப்பூர்வ வங்கி செயலியில் அறிக்கையைப் பார்ப்பது பாதுகாப்பானது.",
        "hi": "संदेश के अनुसार आपके बैंक खाते का स्टेटमेंट अब उपलब्ध है, और उसे देखने के लिए एक लिंक दिया गया है। यह सिर्फ जानकारी है। इस लिंक की सुरक्षा की पुष्टि नहीं हुई है — अपने आधिकारिक बैंक ऐप में स्टेटमेंट देखना ज़्यादा सुरक्षित है।",
        "te": "మీ బ్యాంక్ ఖాతా స్టేట్‌మెంట్ ఇప్పుడు అందుబాటులో ఉందని సందేశం చెబుతోంది, దాన్ని చూడటానికి ఒక లింక్ ఉంది. ఇది సమాచారం కోసం మాత్రమే. ఆ లింక్ సురక్షితమని ధృవీకరించబడలేదు — మీ అధికారిక బ్యాంక్ యాప్‌లో స్టేట్‌మెంట్ చూడటం సురక్షితం.",
        "kn": "ನಿಮ್ಮ ಬ್ಯಾಂಕ್ ಖಾತೆ ಸ್ಟೇಟ್‌ಮೆಂಟ್ ಈಗ ಲಭ್ಯವಿದೆ ಎಂದು ಸಂದೇಶ ಹೇಳುತ್ತದೆ, ಅದನ್ನು ನೋಡಲು ಒಂದು ಲಿಂಕ್ ಇದೆ. ಇದು ಮಾಹಿತಿಗಾಗಿ ಮಾತ್ರ. ಆ ಲಿಂಕ್ ಸುರಕ್ಷಿತ ಎಂದು ಪರಿಶೀಲಿಸಲಾಗಿಲ್ಲ — ನಿಮ್ಮ ಅಧಿಕೃತ ಬ್ಯಾಂಕ್ ಆ್ಯಪ್‌ನಲ್ಲಿ ಸ್ಟೇಟ್‌ಮೆಂಟ್ ನೋಡುವುದು ಸುರಕ್ಷಿತ.",
        "ml": "നിങ്ങളുടെ ബാങ്ക് അക്കൗണ്ട് സ്റ്റേറ്റ്മെന്റ് ഇപ്പോൾ ലഭ്യമാണെന്ന് സന്ദേശം പറയുന്നു, അത് കാണാൻ ഒരു ലിങ്കും ഉണ്ട്. ഇത് വിവരത്തിന് മാത്രമാണ്. ആ ലിങ്ക് സുരക്ഷിതമാണെന്ന് സ്ഥിരീകരിച്ചിട്ടില്ല — നിങ്ങളുടെ ഔദ്യോഗിക ബാങ്ക് ആപ്പിൽ സ്റ്റേറ്റ്മെന്റ് കാണുന്നതാണ് സുരക്ഷിതം.",
        "hinglish": "Message ke hisaab se aapka bank account statement ab available hai, aur dekhne ke liye ek link diya gaya hai. Yeh sirf information hai. Link safe hai ya nahi, yeh verify nahi hua — apne official bank app mein statement dekhna zyada safe hai.",
        "tanglish": "Unga bank account statement ippo ready-nu message solludhu, paakka oru link-um irukku. Idhu information mattum dhaan. Andha link safe-nu verify pannala — unga official bank app-la statement paakradhu dhaan safe.",
    },
    "explain:MSG004": {
        "en": "Your parcel is expected to arrive tomorrow between 10 AM and 2 PM. This message came yesterday, so \"tomorrow\" probably means today — please check the delivery date in the courier's app if you are unsure.",
        "ta": "உங்கள் பார்சல் நாளை காலை 10 மணி முதல் மதியம் 2 மணிக்குள் வரும் என்று செய்தி கூறுகிறது. இந்தச் செய்தி நேற்று வந்ததால், \"நாளை\" என்பது பெரும்பாலும் இன்றாக இருக்கலாம் — சந்தேகம் இருந்தால் டெலிவரி செயலியில் தேதியைச் சரிபாருங்கள்.",
        "hi": "संदेश के अनुसार आपका पार्सल कल सुबह 10 बजे से दोपहर 2 बजे के बीच आएगा। यह संदेश कल आया था, इसलिए \"कल\" का मतलब शायद आज है — शक हो तो डिलीवरी ऐप में तारीख देख लें।",
        "te": "మీ పార్సెల్ రేపు ఉదయం 10 గంటల నుండి మధ్యాహ్నం 2 గంటల మధ్య వస్తుందని సందేశం చెబుతోంది. ఈ సందేశం నిన్న వచ్చింది, కాబట్టి \"రేపు\" అంటే బహుశా ఈ రోజు — సందేహం ఉంటే డెలివరీ యాప్‌లో తేదీ చూడండి.",
        "kn": "ನಿಮ್ಮ ಪಾರ್ಸೆಲ್ ನಾಳೆ ಬೆಳಿಗ್ಗೆ 10 ರಿಂದ ಮಧ್ಯಾಹ್ನ 2 ಗಂಟೆಯ ನಡುವೆ ಬರುತ್ತದೆ ಎಂದು ಸಂದೇಶ ಹೇಳುತ್ತದೆ. ಈ ಸಂದೇಶ ನಿನ್ನೆ ಬಂದಿದೆ, ಆದ್ದರಿಂದ \"ನಾಳೆ\" ಎಂದರೆ ಬಹುಶಃ ಇಂದು — ಅನುಮಾನವಿದ್ದರೆ ಡೆಲಿವರಿ ಆ್ಯಪ್‌ನಲ್ಲಿ ದಿನಾಂಕ ನೋಡಿ.",
        "ml": "നിങ്ങളുടെ പാഴ്സൽ നാളെ രാവിലെ 10 മുതൽ ഉച്ചയ്ക്ക് 2 വരെയുള്ള സമയത്ത് എത്തുമെന്ന് സന്ദേശം പറയുന്നു. ഈ സന്ദേശം ഇന്നലെ വന്നതിനാൽ \"നാളെ\" എന്നത് മിക്കവാറും ഇന്നായിരിക്കും — സംശയമുണ്ടെങ്കിൽ ഡെലിവറി ആപ്പിൽ തീയതി പരിശോധിക്കുക.",
        "hinglish": "Message ke hisaab se aapka parcel kal 10 AM se 2 PM ke beech aayega. Yeh message kal aaya tha, isliye \"kal\" ka matlab shayad aaj hai — doubt ho toh delivery app mein date check kar lijiye.",
        "tanglish": "Unga parcel naalaikku 10 AM-la irundhu 2 PM-kulla varum-nu message solludhu. Indha message nethu vandhadhu, so \"naalaikku\" na probably innikku dhaan — doubt-aa irundha delivery app-la date check pannunga.",
    },
    "explain:MSG005": {
        "en": "Someone in your family is asking you to call them when you are free. The message does not mention any deadline or reason.",
        "ta": "உங்கள் குடும்பத்தில் ஒருவர், நீங்கள் நேரம் கிடைக்கும்போது அவரை அழைக்கச் சொல்கிறார். எந்தக் காலக்கெடுவோ காரணமோ குறிப்பிடப்படவில்லை.",
        "hi": "आपके परिवार के एक सदस्य कह रहे हैं कि जब आप फ्री हों तब उन्हें फोन करें। संदेश में कोई समय-सीमा या कारण नहीं बताया गया है।",
        "te": "మీ కుటుంబంలో ఒకరు, మీకు ఖాళీ ఉన్నప్పుడు తమకు ఫోన్ చేయమని అడుగుతున్నారు. సందేశంలో గడువు లేదా కారణం చెప్పలేదు.",
        "kn": "ನಿಮ್ಮ ಕುಟುಂಬದ ಒಬ್ಬರು, ನಿಮಗೆ ಬಿಡುವಾದಾಗ ಅವರಿಗೆ ಕರೆ ಮಾಡಲು ಕೇಳುತ್ತಿದ್ದಾರೆ. ಸಂದೇಶದಲ್ಲಿ ಯಾವುದೇ ಗಡುವು ಅಥವಾ ಕಾರಣ ಹೇಳಿಲ್ಲ.",
        "ml": "നിങ്ങളുടെ കുടുംബത്തിലെ ഒരാൾ, ഒഴിവുള്ളപ്പോൾ അവരെ വിളിക്കാൻ ആവശ്യപ്പെടുന്നു. സന്ദേശത്തിൽ സമയപരിധിയോ കാരണമോ പറയുന്നില്ല.",
        "hinglish": "Family mein se kisi ne kaha hai ki jab free ho tab unhe call karna. Message mein koi deadline ya reason nahi bataya gaya.",
        "tanglish": "Unga family-la oruthar, neenga free-aa irukkumbodhu avangalukku call pannunga-nu kekkuraanga. Message-la deadline-o reason-o sollala.",
    },
    # ------------------------------------------------------------------ replies (polite default)
    "reply:MSG001:polite": {
        "en": "Thank you for the update. I will complete the payment before the due date.",
        "ta": "தகவலுக்கு நன்றி. கடைசி தேதிக்கு முன் கட்டணத்தைச் செலுத்துகிறேன்.",
        "hi": "जानकारी के लिए धन्यवाद। अंतिम तिथि से पहले भुगतान कर दिया जाएगा।",
        "te": "సమాచారానికి ధన్యవాదాలు. గడువు తేదీకి ముందే చెల్లింపు చేస్తాను.",
        "kn": "ಮಾಹಿತಿಗಾಗಿ ಧನ್ಯವಾದಗಳು. ಕೊನೆಯ ದಿನಾಂಕದ ಮೊದಲು ಪಾವತಿ ಮಾಡುತ್ತೇನೆ.",
        "ml": "വിവരത്തിന് നന്ദി. അവസാന തീയതിക്ക് മുമ്പ് പണമടയ്ക്കാം.",
        "hinglish": "Update ke liye thank you. Due date se pehle payment ho jayega.",
        "tanglish": "Update-kku nandri. Due date-kku munnadi payment pannidren.",
    },
    "reply:MSG001:professional": {
        "en": "Thank you for the notification. I acknowledge the electricity bill of ₹2,450 due on 15 December and will complete the payment before the due date.",
    },
    "reply:MSG001:friendly": {"en": "Thanks for the reminder! I'll pay the ₹2,450 bill before 15 December."},
    "reply:MSG001:casual": {"en": "Got it, thanks. Will pay before the due date."},
    "reply:MSG001:short": {
        "en": "Noted. Will pay before the due date.",
        "ta": "சரி. கடைசி தேதிக்கு முன் செலுத்துகிறேன்.",
        "hi": "ठीक है। अंतिम तिथि से पहले भुगतान हो जाएगा।",
    },
    "reply:MSG002:polite": {
        "en": "Thank you for the information. I will submit my project report before Friday.",
        "ta": "தகவலுக்கு நன்றி. வெள்ளிக்கிழமைக்கு முன் என் ப்ராஜெக்ட் அறிக்கையைச் சமர்ப்பிப்பேன்.",
        "hi": "जानकारी के लिए धन्यवाद। मेरी प्रोजेक्ट रिपोर्ट शुक्रवार से पहले जमा हो जाएगी।",
        "te": "సమాచారానికి ధన్యవాదాలు. శుక్రవారం లోపు నా ప్రాజెక్ట్ నివేదికను సమర్పిస్తాను.",
        "kn": "ಮಾಹಿತಿಗಾಗಿ ಧನ್ಯವಾದಗಳು. ಶುಕ್ರವಾರದ ಮೊದಲು ನನ್ನ ಪ್ರಾಜೆಕ್ಟ್ ವರದಿಯನ್ನು ಸಲ್ಲಿಸುತ್ತೇನೆ.",
        "ml": "വിവരത്തിന് നന്ദി. വെള്ളിയാഴ്ചയ്ക്ക് മുമ്പ് എന്റെ പ്രോജക്റ്റ് റിപ്പോർട്ട് സമർപ്പിക്കാം.",
        "hinglish": "Information ke liye thank you. Meri project report Friday se pehle submit ho jayegi.",
        "tanglish": "Information-kku nandri. Friday-kku munnadi en project report submit pannidren.",
    },
    "reply:MSG002:professional": {
        "en": "Thank you for the information. I will ensure that my project report is submitted before Friday.",
    },
    "reply:MSG002:friendly": {"en": "Thanks for letting us know! I'll get my project report in before Friday."},
    "reply:MSG002:casual": {"en": "Okay, got it. Will submit the report before Friday."},
    "reply:MSG002:short": {
        "en": "Noted. Will submit before Friday.",
        "ta": "சரி. வெள்ளிக்கு முன் சமர்ப்பிக்கிறேன்.",
        "hi": "ठीक है। शुक्रवार से पहले जमा हो जाएगी।",
    },
    "reply:MSG005:polite": {
        "en": "Sure, I will call you once I am free.",
        "ta": "சரி, நான் ஃப்ரீ ஆனதும் உங்களை அழைக்கிறேன்.",
        "hi": "ठीक है, फ्री होते ही बात करते हैं।",
        "te": "సరే, ఖాళీ అయిన వెంటనే మీకు ఫోన్ చేస్తాను.",
        "kn": "ಸರಿ, ಬಿಡುವಾದ ತಕ್ಷಣ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತೇನೆ.",
        "ml": "ശരി, ഒഴിവാകുമ്പോൾ തന്നെ വിളിക്കാം.",
        "hinglish": "Sure, free hote hi call karenge.",
        "tanglish": "Sure, free aanadhum call panren.",
    },
    "reply:MSG005:professional": {"en": "Thank you for your message. I will call you as soon as I am available."},
    "reply:MSG005:friendly": {"en": "Hi! Sure, I'll give you a call as soon as I'm free."},
    "reply:MSG005:casual": {"en": "Sure, will call when I'm free."},
    "reply:MSG005:short": {
        "en": "Will call soon.",
        "ta": "சரி, விரைவில் அழைக்கிறேன்.",
        "hi": "ठीक है, जल्दी बात करते हैं।",
    },
    # ------------------------------------------------------------------ follow-up answers
    "faq:consequence:MSG001": {
        "en": "The message does not say what happens if the bill is not paid on time. Late fees or other rules depend on your electricity board's policy — please check your bill or the board's official website or app. I can set a reminder so you don't miss 15 December.",
        "ta": "கட்டணத்தை நேரத்தில் செலுத்தாவிட்டால் என்ன ஆகும் என்று செய்தியில் சொல்லப்படவில்லை. தாமதக் கட்டணம் போன்ற விதிகள் உங்கள் மின்சார வாரியத்தின் கொள்கையைப் பொறுத்தது — உங்கள் பில் அல்லது வாரியத்தின் அதிகாரப்பூர்வ இணையதளம்/செயலியைப் பாருங்கள். டிசம்பர் 15-ஐ தவறவிடாமல் இருக்க நினைவூட்டல் அமைக்கலாம்.",
        "hi": "संदेश में यह नहीं बताया गया है कि समय पर भुगतान न करने पर क्या होगा। लेट फीस जैसे नियम आपके बिजली बोर्ड की नीति पर निर्भर करते हैं — अपना बिल या बोर्ड की आधिकारिक वेबसाइट/ऐप देखें। 15 दिसंबर न छूटे, इसके लिए मैं रिमाइंडर सेट कर सकता हूँ।",
    },
    "faq:consequence:MSG002": {
        "en": "The message does not say what happens after Friday. Please check with your college or department about late submissions. I can set a reminder for you.",
    },
    "faq:consequence:MSG003": {
        "en": "Nothing is required — this message is for information only. If you want the statement, open your official bank app instead of the link.",
    },
    "faq:consequence:MSG004": {
        "en": "The message does not say what happens if you miss the delivery. Couriers usually explain re-delivery in their official app or website, but I can't confirm their policy.",
    },
    "faq:consequence:MSG005": {
        "en": "The message doesn't say it is urgent. If you can't call soon, you could send a short reply saying when you will call.",
    },
    "faq:how:MSG001": {
        "en": "The message does not say how to pay. Use only official channels such as your electricity board's website or app, a UPI app you trust, or the board's payment counter. Never share your OTP or PIN with anyone.",
        "ta": "எப்படிச் செலுத்துவது என்று செய்தியில் சொல்லப்படவில்லை. மின்சார வாரியத்தின் இணையதளம்/செயலி, நம்பகமான UPI செயலி அல்லது வாரியக் கவுண்டர் போன்ற அதிகாரப்பூர்வ வழிகளை மட்டும் பயன்படுத்துங்கள். உங்கள் OTP அல்லது PIN-ஐ யாரிடமும் பகிர வேண்டாம்.",
        "hi": "संदेश में भुगतान का तरीका नहीं बताया गया है। केवल आधिकारिक माध्यम इस्तेमाल करें — बिजली बोर्ड की वेबसाइट/ऐप, भरोसेमंद UPI ऐप, या बोर्ड का काउंटर। अपना OTP या PIN किसी से साझा न करें।",
    },
    "faq:how:MSG002": {
        "en": "The message does not say where to submit. Please check with your department office or your college's official portal.",
    },
    "faq:how:MSG003": {
        "en": "Open your official bank app or net banking by typing the bank's address yourself, rather than using the link in the message.",
    },
    "faq:how:MSG004": {
        "en": "You don't need to do anything except be available to receive it. Check the courier's official app for tracking.",
    },
    "faq:how:MSG005": {
        "en": "You can call them back whenever you are free. I can set a reminder or draft a reply for you.",
    },
    "faq:safety:link": {
        "en": "I could not verify this link — the reputation check returned UNVERIFIED. That does not mean it is malicious or safe. Open your statement in your official bank app instead of tapping the link.",
        "ta": "இந்த இணைப்பை என்னால் சரிபார்க்க முடியவில்லை — நிலை: UNVERIFIED. இது ஆபத்தானது அல்லது பாதுகாப்பானது என்று அர்த்தமல்ல. இணைப்பைத் தொடாமல், உங்கள் அதிகாரப்பூர்வ வங்கி செயலியில் அறிக்கையைப் பாருங்கள்.",
        "hi": "मैं इस लिंक की पुष्टि नहीं कर सका — स्थिति: UNVERIFIED। इसका मतलब यह नहीं कि लिंक खतरनाक या सुरक्षित है। लिंक पर टैप करने के बजाय अपने आधिकारिक बैंक ऐप में स्टेटमेंट देखें।",
    },
    "faq:safety:general": {
        "en": "I didn't find warning signs such as requests for an OTP, PIN or password in this message. That does not prove it is genuine — if you are unsure, contact the sender through an official channel.",
        "ta": "இந்தச் செய்தியில் OTP, PIN அல்லது கடவுச்சொல் கேட்பது போன்ற எச்சரிக்கை அறிகுறிகள் இல்லை. ஆனால் இது உண்மையானது என்பதற்கு இது சான்று அல்ல — சந்தேகம் இருந்தால் அதிகாரப்பூர்வ வழியில் அனுப்புநரைத் தொடர்பு கொள்ளுங்கள்.",
        "hi": "इस संदेश में OTP, PIN या पासवर्ड माँगने जैसे चेतावनी संकेत नहीं मिले। इससे यह साबित नहीं होता कि संदेश असली है — शक हो तो आधिकारिक माध्यम से भेजने वाले से संपर्क करें।",
    },
    "faq:safety:warning": {
        "en": "Be careful: this message shows warning signs ({reasons}). Never share an OTP, PIN, password or card details. Contact the organisation through its official app or number.",
    },
    # ------------------------------------------------------------------ assistant phrases
    "phrase:confirm_needed": {
        "en": "Please review the details and tap Confirm on the screen. I never act on a spoken \"yes\" alone.",
        "ta": "விவரங்களைச் சரிபார்த்து திரையில் உள்ள உறுதிப்படுத்து பொத்தானைத் தட்டுங்கள். வாய்மொழி \"ஆம்\" மட்டும் வைத்து நான் எதையும் செய்யமாட்டேன்.",
        "hi": "कृपया विवरण देखें और स्क्रीन पर Confirm दबाएँ। मैं सिर्फ बोले गए \"हाँ\" पर कोई काम नहीं करता।",
    },
    "phrase:reminder_ready": {
        "en": "I've prepared a reminder for {date_label} at {time}. Please check it and tap Confirm.",
        "ta": "{date_label} அன்று {time} மணிக்கு நினைவூட்டல் தயார் செய்துள்ளேன். சரிபார்த்து உறுதிப்படுத்துங்கள்.",
        "hi": "मैंने {date_label} को {time} बजे के लिए रिमाइंडर तैयार किया है। कृपया देखकर Confirm दबाएँ।",
    },
    "phrase:reminder_clarify": {
        "en": "{question}",
    },
    "phrase:reply_ready": {
        "en": "I've drafted a reply. You can edit it, then tap Confirm & Send.",
        "ta": "பதில் வரைவு தயார். திருத்தலாம், பிறகு உறுதிசெய்து அனுப்பு என்பதைத் தட்டுங்கள்.",
        "hi": "मैंने जवाब का ड्राफ्ट बना दिया है। आप इसे बदल सकते हैं, फिर Confirm & Send दबाएँ।",
    },
    "phrase:reply_updated": {
        "en": "I've updated the reply. {explanation}",
    },
    "phrase:forward_ready": {
        "en": "Choose who to forward this message to. Nothing is sent until you confirm.",
        "ta": "இந்தச் செய்தியை யாருக்கு அனுப்ப வேண்டும் என்று தேர்வு செய்யுங்கள். நீங்கள் உறுதிப்படுத்தும் வரை எதுவும் அனுப்பப்படாது.",
        "hi": "चुनें कि यह संदेश किसे फॉरवर्ड करना है। आपके Confirm करने तक कुछ नहीं भेजा जाएगा।",
    },
    "phrase:unclear": {
        "en": "Sorry, I didn't understand. You can say a number from 1 to 5, or say things like \"set a reminder\" or \"reply\".",
        "ta": "மன்னிக்கவும், புரியவில்லை. 1 முதல் 5 வரை ஒரு எண்ணைச் சொல்லலாம், அல்லது \"நினைவூட்டல்\" அல்லது \"பதில்\" என்று சொல்லலாம்.",
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। आप 1 से 5 तक कोई नंबर बोल सकते हैं, या \"रिमाइंडर\" या \"जवाब\" कह सकते हैं।",
    },
    "phrase:language_changed": {
        "en": "Okay, I'll explain in {language_name} from now on.",
        "ta": "சரி, இனி {language_name} மொழியில் விளக்குகிறேன்.",
        "hi": "ठीक है, अब से मैं {language_name} में समझाऊँगा।",
    },
    "phrase:blocked": {
        "en": "I can't run commands or share private information. I can explain this message, set reminders, draft replies or check links.",
        "ta": "கட்டளைகளை இயக்கவோ தனிப்பட்ட தகவலைப் பகிரவோ என்னால் முடியாது. இந்தச் செய்தியை விளக்கலாம், நினைவூட்டல் அமைக்கலாம், பதில் வரையலாம் அல்லது இணைப்பைச் சரிபார்க்கலாம்.",
        "hi": "मैं कमांड नहीं चला सकता और निजी जानकारी साझा नहीं कर सकता। मैं संदेश समझा सकता हूँ, रिमाइंडर सेट कर सकता हूँ, जवाब लिख सकता हूँ या लिंक जाँच सकता हूँ।",
    },
    "phrase:action_unavailable": {
        "en": "{action} isn't available for this message: {reason}",
    },
    "phrase:details_intro": {
        "en": "Here are more details about this message.",
        "ta": "இந்தச் செய்தி பற்றிய கூடுதல் விவரங்கள் இதோ.",
        "hi": "इस संदेश के बारे में और जानकारी यहाँ है।",
    },
    "phrase:ask_prompt": {
        "en": "Sure — ask me anything about this message. You can type or tap the microphone.",
        "ta": "சரி — இந்தச் செய்தி பற்றி எதையும் கேளுங்கள். தட்டச்சு செய்யலாம் அல்லது மைக்கைத் தட்டலாம்.",
        "hi": "ज़रूर — इस संदेश के बारे में कुछ भी पूछिए। आप टाइप कर सकते हैं या माइक दबा सकते हैं।",
    },
    "phrase:link_checked": {
        "en": "I checked the link. Status: {status}. {recommendation}",
    },
    "phrase:cancelled": {
        "en": "Okay, I've cancelled that. Nothing was done.",
        "ta": "சரி, அதை ரத்து செய்துவிட்டேன். எதுவும் செய்யப்படவில்லை.",
        "hi": "ठीक है, मैंने उसे रद्द कर दिया। कुछ नहीं किया गया।",
    },
    "phrase:not_in_message": {
        "en": "The message only says: \"{content}\" It does not include information about that, so I can't answer it reliably.",
    },
    "phrase:fact_amount": {
        "en": "The amount mentioned in the message is {value}.",
        "ta": "செய்தியில் குறிப்பிடப்பட்ட தொகை {value}.",
        "hi": "संदेश में बताई गई राशि {value} है।",
    },
    "phrase:fact_when": {
        "en": "The message says: {value}. {note}",
    },
    "phrase:fact_who": {
        "en": "This message is from {value}.",
        "ta": "இந்தச் செய்தி {value} அனுப்பியது.",
        "hi": "यह संदेश {value} की ओर से है।",
    },
}

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "ta": "Tamil",
    "hi": "Hindi",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "hinglish": "Hinglish",
    "tanglish": "Tanglish",
}
