"""(English, Tamil, Hindi, Telugu): the foods added in the expanded food list (INDB recipes and USDA single foods), plus
their serving units. Everyday Indian dish words are written in the local script; descriptive names are translated.
Regional alias names in brackets are left out of the translation. Machine-drafted and NOT reviewed by native speakers;
see documentation/MULTILINGUAL_SUPPORT.md."""
import csv
from pathlib import Path

# word -> (Tamil, Hindi, Telugu) used to build the many "X raita / X chutney / X soup / X pulao" names
W = {
    "peanut": ("வேர்க்கடலை", "मूँगफली", "వేరుశెనగ"), "sprouted moong": ("முளைகட்டிய பாசிப்பயறு", "अंकुरित मूँग", "మొలకెత్తిన పెసలు"),
    "bottle gourd": ("சுரைக்காய்", "लौकी", "సొరకాయ"), "carrot and spinach": ("கேரட் பசலைக்கீரை", "गाजर और पालक", "క్యారెట్ పాలకూర"),
    "mint": ("புதினா", "पुदीना", "పుదీనా"), "carrot": ("கேரட்", "गाजर", "క్యారెట్"), "pumpkin": ("பூசணிக்காய்", "कद्दू", "గుమ్మడికాయ"),
    "spinach": ("பசலைக்கீரை", "पालक", "పాలకూర"), "cabbage": ("முட்டைக்கோஸ்", "पत्तागोभी", "క్యాబేజీ"),
    "pomegranate": ("மாதுளை", "अनार", "దానిమ్మ"), "onion": ("வெங்காயம்", "प्याज़", "ఉల్లిపాయ"),
    "garlic": ("பூண்டு", "लहसुन", "వెల్లుల్లి"), "tomato ginger": ("தக்காளி இஞ்சி", "टमाटर अदरक", "టమాటా అల్లం"),
    "mint tomato": ("புதினா தக்காளி", "पुदीना टमाटर", "పుదీనా టమాటా"), "mint and coriander": ("புதினா கொத்தமல்லி", "पुदीना धनिया", "పుదీనా కొత్తిమీర"),
    "green": ("பச்சை", "हरी", "ఆకుపచ్చ"), "gooseberry": ("நெல்லிக்காய்", "आँवला", "ఉసిరి"),
    "dry coconut": ("உலர் தேங்காய்", "सूखे नारियल", "ఎండు కొబ్బరి"), "gun powder": ("கன்பவுடர் (பொடி)", "गनपाउडर (पोडी)", "గన్ పౌడర్ (పొడి)"),
    "tomato": ("தக்காளி", "टमाटर", "టమాటా"), "vegetable": ("காய்கறி", "सब्ज़ी", "కూరగాయల"), "lemon coriander": ("எலுமிச்சை கொத்தமல்லி", "नींबू धनिया", "నిమ్మ కొత్తిమీర"),
    "garlic chickpea": ("பூண்டு கொண்டைக்கடலை", "लहसुन चना", "వెల్లుల్లి శనగ"), "green pea": ("பச்சை பட்டாணி", "हरी मटर", "పచ్చి బఠానీ"),
    "curried cauliflower": ("கறி மசாலா காலிஃபிளவர்", "करी वाली फूलगोभी", "కర్రీ కాలీఫ్లవర్"),
    "mushroom": ("காளான்", "मशरूम", "పుట్టగొడుగు"), "sprouted moong ": ("முளைகட்டிய பாசிப்பயறு", "अंकुरित मूँग", "మొలకెత్తిన పెసలు"),
    "navratan": ("நவரத்தின", "नवरतन", "నవరత్న"), "cumin": ("சீரகம்", "जीरा", "జీలకర్ర"), "peas": ("பட்டாணி", "मटर", "బఠానీ"),
    "plain": ("சாதா", "सादा", "సాదా"), "green chickpeas": ("பச்சை கொண்டைக்கடலை", "हरे चने", "పచ్చి శనగ"),
    "split bengal gram and vegetable": ("கடலைப்பருப்பு காய்கறி", "चना दाल और सब्ज़ी", "శనగపప్పు కూరగాయల"),
    "black channa": ("கருப்பு கொண்டைக்கடலை", "काले चने", "నల్ల శనగ"),
}


def build(pattern):
    ta, hi, te = pattern
    return ta, hi, te


def raita(word):
    t, h, e = W[word]
    return (f"{t} ரைதா", f"{h} का रायता", f"{e} రైతా")


def chutney(word):
    t, h, e = W[word]
    return (f"{t} சட்னி", f"{h} की चटनी", f"{e} చట్నీ")


def soup(word):
    t, h, e = W[word]
    return (f"{t} சூப்", f"{h} का सूप", f"{e} సూప్")


def pulao(word):
    t, h, e = W[word]
    return (f"{t} புலாவ்", f"{h} पुलाव", f"{e} పులావ్")


T = {
    # ---- breakfast and tiffin
    "Cracked wheat porridge (Meetha daliya)": ("கோதுமை ரவை கஞ்சி (இனிப்பு)", "मीठा दलिया", "గోధుమ రవ్వ గంజి (తీపి)"),
    "Semolina porridge (Suji/Rava daliya)": ("ரவா கஞ்சி", "सूजी (रवा) दलिया", "రవ్వ గంజి"),
    "Poached egg": ("வேகவைத்த முட்டை (பொச்)", "पोच्ड अंडा", "పోచ్ చేసిన గుడ్డు"),
    "Scrambled egg (Ande ki bhurji)": ("முட்டை பொரியல் (புர்ஜி)", "अंडे की भुर्जी", "గుడ్డు బుర్జీ"),
    "Stuffed egg omelette/omlet": ("நிரப்பிய முட்டை ஆம்லெட்", "भरा हुआ ऑमलेट", "స్టఫ్డ్ ఆమ్లెట్"),
    "Rice upma": ("அரிசி உப்புமா", "चावल का उपमा", "బియ్యం ఉప్మా"),
    "Poha": ("அவல்", "पोहा", "అటుకులు (పోహా)"),
    "Instant idli (with semolina)": ("உடனடி ரவா இட்லி", "इंस्टेंट सूजी इडली", "ఇన్‌స్టంట్ రవ్వ ఇడ్లీ"),
    "Masala dosa mixed vegetable fillings": ("காய்கறி மசாலா தோசை", "मिक्स सब्ज़ी मसाला डोसा", "మిక్స్‌డ్ వెజిటబుల్ మసాలా దోశ"),
    "Masala dosa paneer fillings": ("பனீர் மசாலா தோசை", "पनीर मसाला डोसा", "పనీర్ మసాలా దోశ"),
    "Semolina dosa (Suji/Rava dosa)": ("ரவா தோசை", "सूजी (रवा) डोसा", "రవ్వ దోశ"),
    "Gram flour chilla/cheela (Besan chilla/cheela)": ("கடலை மாவு சீலா", "बेसन चीला", "శనగపిండి చీలా"),
    "Besan bathua chilla/cheela": ("கடலை மாவு பத்துவா கீரை சீலா", "बेसन बथुआ चीला", "శనగపిండి బతువా చీలా"),
    "Poshtik chilla/cheela": ("சத்தான சீலா", "पौष्टिक चीला", "పౌష్టిక్ చీలా"),
    "Methi thepla": ("வெந்தயக்கீரை தெப்லா", "मेथी थेपला", "మెంతి తేప్లా"),
    "Dal parantha/paratha": ("பருப்பு பராத்தா", "दाल पराठा", "పప్పు పరాఠా"),
    "Sprouted moong parantha/paratha": ("முளைகட்டிய பாசிப்பயறு பராத்தா", "अंकुरित मूँग पराठा", "మొలకెత్తిన పెసల పరాఠా"),
    "Sprouted moong daliya": ("முளைகட்டிய பாசிப்பயறு கஞ்சி", "अंकुरित मूँग दलिया", "మొలకెత్తిన పెసల గంజి"),
    "Sprouted moong poha": ("முளைகட்டிய பாசிப்பயறு அவல்", "अंकुरित मूँग पोहा", "మొలకెత్తిన పెసల పోహా"),
    "Poha with curd (Poha aur dahi)": ("தயிர் அவல்", "दही पोहा", "పెరుగు పోహా"),
    "Dhokla": ("தோக்ளா", "ढोकला", "ఢోక్లా"), "Instant dhokla": ("உடனடி தோக்ளா", "इंस्टेंट ढोकला", "ఇన్‌స్టంట్ ఢోక్లా"),
    "Khaman (dhokla)": ("கமன் (தோக்ளா)", "खमण (ढोकला)", "ఖమన్ (ఢోక్లా)"),
    "Semolina dhokla (Suji/Rava dhokla)": ("ரவா தோக்ளா", "सूजी (रवा) ढोकला", "రవ్వ ఢోక్లా"),
    "Makki ki roti": ("மக்காச்சோள ரொட்டி", "मक्की की रोटी", "మొక్కజొన్న రొట్టె"),
    "Paushtik roti": ("சத்தான ரொட்டி", "पौष्टिक रोटी", "పౌష్టిక్ రొట్టె"), "Soya roti": ("சோயா ரொட்டி", "सोया रोटी", "సోయా రొట్టె"),
    "Sago khitchdi/khichri (Sabudana khitchdi/khichri)": ("ஜவ்வரிசி கிச்சடி", "साबूदाना खिचड़ी", "సగ్గుబియ్యం కిచిడీ"),
    "Poshtik khichdi/khichri": ("சத்தான கிச்சடி", "पौष्टिक खिचड़ी", "పౌష్టిక్ కిచిడీ"),
    "Mutton biryani/biriyani": ("மட்டன் பிரியாணி", "मटन बिरयानी", "మటన్ బిర్యానీ"),
    "Dal dhokli": ("தால் தோக்லி", "दाल ढोकली", "దాల్ ఢోక్లీ"),
    # ---- dals and legumes
    "Washed urad dal (Dhuli urad ki dal)": ("உளுத்தம்பருப்பு தால்", "धुली उड़द की दाल", "మినపప్పు పప్పు"),
    "Split bengal gram with bottle gourd (Channa dal with ghiya/lauki)": ("சுரைக்காய் கடலைப்பருப்பு", "चना दाल लौकी", "సొరకాయ శనగపప్పు"),
    "Dry washed urad": ("உலர் உளுத்தம்பருப்பு", "सूखी धुली उड़द", "పొడి మినపప్పు"),
    "Whole moong (Moong ki dal)": ("முழு பாசிப்பயறு", "साबुत मूँग दाल", "పెసలు (పూర్తి)"),
    "Whole masoor (Masoor ki dal)": ("முழு மசூர் பருப்பு", "साबुत मसूर दाल", "మసూర్ పప్పు (పూర్తి)"),
    "Whole moth (Moth ki dal)": ("முழு மோத் பயறு", "साबुत मोठ दाल", "మోత్ పప్పు (పూర్తి)"),
    "Whole urad (Urad ki dal)": ("முழு உளுந்து", "साबुत उड़द दाल", "మినుములు (పూర్తి)"),
    "Moti mahal dal (Urad rajmah mix dal)": ("மோதி மஹால் தால்", "मोती महल दाल", "మోతీ మహల్ దాల్"),
    "Khatta channa": ("புளிப்பு கொண்டைக்கடலை", "खट्टा चना", "పుల్లని శనగలు"),
    "Dal moong": ("பாசிப்பருப்பு தால்", "मूँग दाल", "పెసరపప్పు"),
    "Sour lentils (Khatti dal)": ("புளிப்பு பருப்பு", "खट्टी दाल", "పులుపు పప్పు"),
    "Urad special dehusked": ("உளுத்தம்பருப்பு சிறப்பு தால்", "उड़द स्पेशल (छिलका रहित)", "మినపప్పు స్పెషల్"),
    "Moong dal with vadi": ("வடி சேர்த்த பாசிப்பருப்பு", "वड़ी वाली मूँग दाल", "వడియాలతో పెసరపప్పు"),
    "Green gram whole with baghar (Sabut moong dal with tadka)": ("தாளித்த முழு பாசிப்பயறு", "तड़के वाली साबुत मूँग", "తాలింపు పెసలు"),
    "Urad sabut special": ("முழு உளுந்து சிறப்பு தால்", "साबुत उड़द स्पेशल", "మినుములు స్పెషల్"),
    "Kabuli channa curry": ("காபூலி கொண்டைக்கடலை கறி", "काबुली चना करी", "కాబూలీ శనగ కూర"),
    "Dal makhani": ("தால் மக்கனி", "दाल मखनी", "దాల్ మఖనీ"),
    "Split bengal gram dal (Channa dal)": ("கடலைப்பருப்பு தால்", "चना दाल", "శనగపప్పు"),
    "Horsegram dal (Kulthi dal)": ("கொள்ளு பருப்பு", "कुलथी दाल", "ఉలవల పప్పు"),
    "Panchmel dal": ("பஞ்சமேல் தால்", "पंचमेल दाल", "పంచమేల్ దాల్"),
    "Maa chaane ki dal": ("மா சானே கி தால்", "माँ चने की दाल", "మా చనే కీ దాల్"),
    "Classic seasoned black beans": ("தாளித்த கருப்பு பீன்ஸ்", "मसालेदार काली फलियाँ", "మసాలా నల్ల బీన్స్"),
    # ---- vegetables
    "Potato cauliflower (Aloo gobhi)": ("உருளைக்கிழங்கு காலிஃபிளவர் (ஆலு கோபி)", "आलू गोभी", "ఆలూ గోబీ"),
    "Cabbage and peas (Pattagobhi aur matar)": ("முட்டைக்கோஸ் பட்டாணி", "पत्तागोभी और मटर", "క్యాబేజీ బఠానీ"),
    "Carrot and fenugreek leaves (Gajar methi)": ("கேரட் வெந்தயக்கீரை", "गाजर मेथी", "క్యారెట్ మెంతికూర"),
    "Potato fenugreek (Aloo methi)": ("உருளைக்கிழங்கு வெந்தயக்கீரை", "आलू मेथी", "ఆలూ మెంతి"),
    "Brinjal bhartha (Baingan ka bhartha)": ("கத்தரிக்காய் பர்த்தா", "बैंगन का भर्ता", "వంకాయ భర్తా"),
    "Cauliflower with coconut (Nariyal ke saath phoolgobhi)": ("தேங்காய் காலிஃபிளவர் பொரியல்", "नारियल वाली फूलगोभी", "కొబ్బరి కాలీఫ్లవర్ కూర"),
    "Carrot and cabbage with coconut (Nariyal ke saath pattagobhi aur gajar)": ("தேங்காய் கேரட் முட்டைக்கோஸ் பொரியல்", "नारियल वाली गाजर पत्तागोभी", "కొబ్బరి క్యారెట్ క్యాబేజీ కూర"),
    "Raw turnip with coconut": ("தேங்காய் டர்னிப் பொரியல்", "नारियल वाली शलजम", "కొబ్బరి టర్నిప్ కూర"),
    "Raw papaya with coconut (Papaya thoran)": ("பப்பாளி தோரன்", "नारियल वाला कच्चा पपीता (तोरन)", "కొబ్బరి బొప్పాయి తోరన్"),
    "Stuffed okra (Bharwa bhindi)": ("நிரப்பிய வெண்டைக்காய்", "भरवाँ भिंडी", "స్టఫ్డ్ బెండకాయ"),
    "Stuffed capsicum (Bharwa shimla mirch)": ("நிரப்பிய குடைமிளகாய்", "भरवाँ शिमला मिर्च", "స్టఫ్డ్ క్యాప్సికం"),
    "Pea potato curry (Aloo matar)": ("உருளைக்கிழங்கு பட்டாணி கறி (ஆலு மட்டர்)", "आलू मटर", "ఆలూ మటర్"),
    "Pea paneer curry (Matar paneer)": ("பட்டாணி பனீர் கறி", "मटर पनीर", "మటర్ పనీర్"),
    "Pea mushroom curry (Matar mushroom)": ("பட்டாணி காளான் கறி", "मटर मशरूम", "మటర్ మష్రూమ్"),
    "Pea curry (Matar ki sabzi)": ("பட்டாணி கறி", "मटर की सब्ज़ी", "బఠానీ కూర"),
    "Paneer curry": ("பனீர் கறி", "पनीर की सब्ज़ी", "పనీర్ కూర"),
    "Lotus stem curry (Kamal kakdi curry)": ("தாமரைத் தண்டு கறி", "कमल ककड़ी की सब्ज़ी", "తామర కాడ కూర"),
    "Sarson ka saag": ("கடுகுக்கீரை சாக்", "सरसों का साग", "ఆవాకు సాగ్"), "Shahi paneer": ("ஷாஹி பனீர்", "शाही पनीर", "షాహీ పనీర్"),
    "Kadhai Paneer": ("கடாய் பனீர்", "कढ़ाई पनीर", "కడాయి పనీర్"), "Mushroom matar": ("காளான் பட்டாணி", "मशरूम मटर", "మష్రూమ్ మటర్"),
    "Soya chunks and peas (Nutrinugget matar)": ("சோயா துண்டுகள் பட்டாணி", "सोया चंक्स और मटर", "సోయా చంక్స్ బఠానీ"),
    "Spinach mushroom (Palak mushroom)": ("பசலைக்கீரை காளான்", "पालक मशरूम", "పాలకూర మష్రూమ్"),
    "Potato curry (Aloo ki sabzi)": ("உருளைக்கிழங்கு கறி", "आलू की सब्ज़ी", "బంగాళదుంప కూర"),
    "Spinach and potato (Palak aloo)": ("பசலைக்கீரை உருளைக்கிழங்கு", "पालक आलू", "పాలకూర ఆలూ"),
    "Mooli bhujia": ("முள்ளங்கி பொரியல்", "मूली भुजिया", "ముల్లంగి కూర"),
    "Dry arbi (Sookhi arbi)": ("சேப்பங்கிழங்கு வறுவல்", "सूखी अरबी", "చామదుంప వేపుడు"),
    "Masala arbi": ("மசாலா சேப்பங்கிழங்கு", "मसाला अरबी", "మసాలా చామదుంప"),
    "Peas brinjal bhartha (Matar baingan bhartha)": ("பட்டாணி கத்தரிக்காய் பர்த்தா", "मटर बैंगन भर्ता", "బఠానీ వంకాయ భర్తా"),
    "Okra/Lady's fingers fry (Bhindi sabzi/sabji/subji)": ("வெண்டைக்காய் பொரியல்", "भिंडी की सब्ज़ी", "బెండకాయ వేపుడు"),
    "Stuffed bittergourd (wet) (Bharwa karele)": ("நிரப்பிய பாகற்காய்", "भरवाँ करेला", "స్టఫ్డ్ కాకరకాయ"),
    "Cauliflower pea and potato bhujia (Phoolgobhi, matar aur aloo bhujia)": ("காலிஃபிளவர் பட்டாணி உருளைக்கிழங்கு பொரியல்", "फूलगोभी मटर आलू भुजिया", "కాలీఫ్లవర్ బఠానీ ఆలూ కూర"),
    "Vegetable jalfrezi": ("காய்கறி ஜால்ஃப்ரெசி", "वेजिटेबल जालफ्रेज़ी", "వెజిటబుల్ జల్‌ఫ్రెజీ"),
    "Vegetables stir fry": ("காய்கறி வதக்கல்", "सब्ज़ियों की स्टर फ्राई", "కూరగాయల స్టిర్ ఫ్రై"),
    "Broccoli delight": ("ப்ரோக்கோலி டிலைட்", "ब्रोकली डिलाइट", "బ్రోకలీ డిలైట్"),
    "Roasted cauliflower steak": ("வறுத்த காலிஃபிளவர் துண்டு", "भुनी फूलगोभी स्टेक", "రోస్టెడ్ కాలీఫ్లవర్ స్టీక్"),
    "Sauteed radishes with green beans": ("முள்ளங்கி பீன்ஸ் வதக்கல்", "मूली और हरी बीन्स की सब्ज़ी", "ముల్లంగి బీన్స్ వేపుడు"),
    # ---- non-vegetarian
    "Roghan josh": ("ரோகன் ஜோஷ்", "रोगन जोश", "రోగన్ జోష్"), "Spinach mutton (Palak mutton)": ("பசலைக்கீரை மட்டன்", "पालक मटन", "పాలకూర మటన్"),
    "Fish tikka": ("மீன் டிக்கா", "फिश टिक्का", "ఫిష్ టిక్కా"), "Tandoori fish": ("தந்தூரி மீன்", "तंदूरी मछली", "తందూరీ చేప"),
    "Roast chicken": ("வறுத்த கோழி", "रोस्ट चिकन", "రోస్ట్ చికెన్"), "Tomato chicken": ("தக்காளி கோழி", "टमाटर चिकन", "టమాటా చికెన్"),
    "Ginger chicken": ("இஞ்சி கோழி", "अदरक चिकन", "అల్లం చికెన్"), "Bengal fish curry (Bengali machli curry)": ("வங்காள மீன் குழம்பு", "बंगाली मछली करी", "బెంగాలీ చేప కూర"),
    "Chicken korma": ("சிக்கன் கோர்மா", "चिकन कोरमा", "చికెన్ కుర్మా"), "Mutton korma": ("மட்டன் கோர்மா", "मटन कोरमा", "మటన్ కుర్మా"),
    "Chicken yakhni": ("சிக்கன் யக்னி", "चिकन यखनी", "చికెన్ యఖ్నీ"), "Pea keema curry (Matar keema ki sabzi)": ("பட்டாணி கீமா கறி", "मटर कीमा", "బఠానీ కీమా కూర"),
    "Handi chicken": ("ஹாண்டி சிக்கன்", "हांडी चिकन", "హండీ చికెన్"), "Hariyali Fish Tikka": ("ஹரியாலி மீன் டிக்கா", "हरियाली फिश टिक्का", "హరియాలీ ఫిష్ టిక్కా"),
    "Baked eggs in tomato sauce": ("தக்காளி சாஸில் சுட்ட முட்டை", "टमाटर सॉस में बेक्ड अंडे", "టమాటా సాస్‌లో బేక్ చేసిన గుడ్లు"),
    "Spinach mushroom scrambled egg (Palak mushroom bhurji)": ("பசலைக்கீரை காளான் முட்டை பொரியல்", "पालक मशरूम अंडा भुर्जी", "పాలకూర మష్రూమ్ గుడ్డు బుర్జీ"),
    "Corn omelette/omlet": ("சோள ஆம்லெட்", "कॉर्न ऑमलेट", "కార్న్ ఆమ్లెట్"),
    "Indian style egg bhujia (Anda bhujia (Indian style))": ("இந்திய முறை முட்டை பொரியல்", "देसी अंडा भुजिया", "ఇండియన్ స్టైల్ గుడ్డు కూర"),
    # ---- raita, salad, chutney, soup
    "Peanut raita (Mungfali ka raita)": raita("peanut"), "Sprouted moong raita": raita("sprouted moong"),
    "Bottle gourd raita (Ghiya/Lauki ka raita)": raita("bottle gourd"), "Carrot and spinach raita (Gajar aur palak ka raita)": raita("carrot and spinach"),
    "Mint raita (Pudinay ka raita)": raita("mint"), "Carrot raita (Gajar ka raita)": raita("carrot"), "Pumpkin raita (Kaddu ka raita)": raita("pumpkin"),
    "Spinach raita (Palak ka raita)": raita("spinach"), "Cabbage raita (Pattagobhi raita)": raita("cabbage"),
    "Pomegranate raita (Anaar ka raita)": raita("pomegranate"), "Onion raita (Pyaaz ka raita)": raita("onion"),
    "Mixed vegetable salad with curd sauce": ("தயிர் சாஸுடன் காய்கறி சாலட்", "दही सॉस वाला मिक्स सब्ज़ी सलाद", "పెరుగు సాస్‌తో కూరగాయల సలాడ్"),
    "Beetroot and egg salad (Chukandar aur ande ka salad)": ("பீட்ரூட் முட்டை சாலட்", "चुकंदर और अंडे का सलाद", "బీట్‌రూట్ గుడ్డు సలాడ్"),
    "Kale salad": ("கேல் கீரை சாலட்", "केल सलाद", "కేల్ సలాడ్"),
    "Peanut chutney (Mungfali ki chutney)": chutney("peanut"), "Garlic chutney/Poondu chutney (Lahasun ki chutney)": chutney("garlic"),
    "Gun powder chutney": ("கன்பவுடர் பொடி", "गनपाउडर चटनी (पोडी)", "గన్ పౌడర్ పొడి"),
    "Dessicated coconut chutney (Sookhe kase nariyal ki chutney)": chutney("dry coconut"),
    "Mint and coriander chutney (Pudinay aur dhaniye ki chutney)": chutney("mint and coriander"),
    "Tomato ginger chutney (Tamatar adarak ki chutney)": chutney("tomato ginger"), "Mint tomato chutney (Pudinay aur tamatar ki chutney)": chutney("mint tomato"),
    "Green chutney": ("பச்சை சட்னி", "हरी चटनी", "ఆకుపచ్చ చట్నీ"), "Gooseberry chutney (Amla chutney)": chutney("gooseberry"),
    "Clear tomato soup (Tamatar ka soup)": ("தெளிந்த தக்காளி சூப்", "टमाटर का सूप (क्लियर)", "క్లియర్ టమాటా సూప్"),
    "Vegetable soup": soup("vegetable"), "Bottle gourd soup (Ghiya/Lauki soup)": soup("bottle gourd"), "Pumpkin soup": soup("pumpkin"),
    "Lemon coriander soup": soup("lemon coriander"), "Garlic soup": soup("garlic"),
    "Garlic chickpea soup (Lahasun aur chane ka shoraba)": soup("garlic chickpea"), "Green pea soup (Matar ka soup)": soup("green pea"),
    "Curried Cauliflower soup": soup("curried cauliflower"),
    # ---- pulao
    "Plain pulao": pulao("plain"), "Mushroom pulao": pulao("mushroom"), "Sprouted moong pulao": pulao("sprouted moong"),
    "Peanut pulao": pulao("peanut"), "Navratan pulao": pulao("navratan"),
    "Green chickpeas pulao (Choliya pulao/Hare chane ka pulao)": pulao("green chickpeas"), "Cumin pulao (Jeera/Zeera pulao)": pulao("cumin"),
    "Peas pulao (Matar pulao)": pulao("peas"), "Split bengal gram dal and vegetable pulao (Channa dal and vegetable pulao)": pulao("split bengal gram and vegetable"),
    "Black channa pulao/ Bengal gram pulao (Kale chane ka pulao)": pulao("black channa"),
    # ---- snacks and small items
    "Murmura (Puffed rice)": ("பொரி (அரிசி பொரி)", "मुरमुरा (मुरमुरे)", "మరమరాలు"), "Khakhra": ("கக்ரா", "खाखरा", "ఖాఖ్రా"),
    "Channa murmura premix": ("கடலை பொரி கலவை", "चना मुरमुरा मिक्स", "శనగ మరమరాల మిక్స్"),
    "Rice flakes and roasted channa": ("அவல் வறுத்த கடலை", "चिवड़ा और भुना चना", "అటుకులు వేయించిన శనగలు"),
    "Potato with curd": ("தயிர் உருளைக்கிழங்கு", "दही आलू", "పెరుగు బంగాళదుంప"),
    "Paneer apple and pineapple salad": ("பனீர் ஆப்பிள் அன்னாசி சாலட்", "पनीर सेब अनानास सलाद", "పనీర్ ఆపిల్ పైనాపిల్ సలాడ్"),
    "Mashed banana with milk": ("பால் வாழைப்பழ மசியல்", "दूध के साथ मसला केला", "పాలతో అరటిపండు మెత్తగా"),
    "Stewed apple": ("வேகவைத்த ஆப்பிள்", "उबला सेब", "ఉడికించిన ఆపిల్"),
    # ---- single foods (USDA)
    "Millet (cooked)": ("வேகவைத்த தினை", "पका हुआ बाजरा/कंगनी", "ఉడికించిన సజ్జలు/కొర్రలు"),
    "Sorghum (jowar, whole grain)": ("சோளம் (முழு தானியம்)", "ज्वार (साबुत अनाज)", "జొన్నలు (పూర్తి ధాన్యం)"),
    "Amaranth (cooked)": ("வேகவைத்த அமரந்த்", "पका हुआ रामदाना", "ఉడికించిన తోటకూర గింజలు"),
    "Buckwheat (cooked)": ("வேகவைத்த பக்வீட்", "पका हुआ कुट्टू", "ఉడికించిన బక్‌వీట్"),
    "Barley (cooked)": ("வேகவைத்த பார்லி", "पका हुआ जौ", "ఉడికించిన బార్లీ"),
    "Brown rice (cooked)": ("வேகவைத்த பழுப்பு அரிசி", "पका हुआ ब्राउन राइस", "ఉడికించిన బ్రౌన్ రైస్"),
    "White rice (cooked)": ("வேகவைத்த வெள்ளை அரிசி", "पका हुआ सफ़ेद चावल", "ఉడికించిన తెల్ల బియ్యం"),
    "Bulgur (broken wheat, cooked)": ("வேகவைத்த கோதுமை ரவை", "पका हुआ दलिया (बुलगुर)", "ఉడికించిన గోధుమ రవ్వ"),
    "Quinoa (cooked)": ("வேகவைத்த குயினோவா", "पकी हुई क्विनोआ", "ఉడికించిన క్వినోవా"),
    "Lentils (masoor, boiled)": ("வேகவைத்த மசூர் பருப்பு", "उबली मसूर दाल", "ఉడికించిన మసూర్ పప్పు"),
    "Chickpeas (boiled)": ("வேகவைத்த கொண்டைக்கடலை", "उबले चने", "ఉడికించిన శనగలు"),
    "Pigeon peas (toor, boiled)": ("வேகவைத்த துவரம் பருப்பு", "उबली अरहर (तूर)", "ఉడికించిన కందులు"),
    "Cowpeas (lobia, boiled)": ("வேகவைத்த காராமணி", "उबली लोबिया", "ఉడికించిన బొబ్బర్లు"),
    "Mung beans (boiled)": ("வேகவைத்த பாசிப்பயறு", "उबली मूँग", "ఉడికించిన పెసలు"),
    "Spinach (raw)": ("பசலைக்கீரை (பச்சை)", "पालक (कच्चा)", "పాలకూర (పచ్చి)"),
    "Okra (lady's finger, boiled)": ("வேகவைத்த வெண்டைக்காய்", "उबली भिंडी", "ఉడికించిన బెండకాయ"),
    "Pumpkin (raw)": ("பூசணிக்காய் (பச்சை)", "कद्दू (कच्चा)", "గుమ్మడికాయ (పచ్చి)"),
    "Cabbage (raw)": ("முட்டைக்கோஸ் (பச்சை)", "पत्तागोभी (कच्ची)", "క్యాబేజీ (పచ్చి)"),
    "Carrot (raw)": ("கேரட் (பச்சை)", "गाजर (कच्ची)", "క్యారెట్ (పచ్చి)"),
    "Cauliflower (raw)": ("காலிஃபிளவர் (பச்சை)", "फूलगोभी (कच्ची)", "కాలీఫ్లవర్ (పచ్చి)"),
    "Broccoli (raw)": ("ப்ரோக்கோலி (பச்சை)", "ब्रोकली (कच्ची)", "బ్రోకలీ (పచ్చి)"),
    "Beetroot (raw)": ("பீட்ரூட் (பச்சை)", "चुकंदर (कच्चा)", "బీట్‌రూట్ (పచ్చి)"),
    "Cucumber (raw)": ("வெள்ளரிக்காய் (பச்சை)", "खीरा (कच्चा)", "దోసకాయ (పచ్చి)"),
    "Tomato (raw)": ("தக்காளி (பச்சை)", "टमाटर (कच्चा)", "టమాటా (పచ్చి)"),
    "Radish (raw)": ("முள்ளங்கி (பச்சை)", "मूली (कच्ची)", "ముల్లంగి (పచ్చి)"),
    "Brinjal (eggplant, raw)": ("கத்தரிக்காய் (பச்சை)", "बैंगन (कच्चा)", "వంకాయ (పచ్చి)"),
    "Onion (raw)": ("வெங்காயம் (பச்சை)", "प्याज़ (कच्चा)", "ఉల్లిపాయ (పచ్చి)"),
    "Drumstick (murungai, raw)": ("முருங்கைக்காய் (பச்சை)", "सहजन की फली (कच्ची)", "మునగకాయ (పచ్చి)"),
    "Mustard greens (raw)": ("கடுகுக்கீரை (பச்சை)", "सरसों का साग (कच्चा)", "ఆవాకు (పచ్చి)"),
    "Coriander leaves (raw)": ("கொத்தமல்லி (பச்சை)", "धनिया पत्ती (कच्ची)", "కొత్తిమీర (పచ్చి)"),
    "Green peas (raw)": ("பச்சை பட்டாணி (பச்சை)", "हरी मटर (कच्ची)", "పచ్చి బఠానీ (పచ్చి)"),
    "Green beans (raw)": ("பீன்ஸ் (பச்சை)", "हरी फलियाँ (कच्ची)", "బీన్స్ (పచ్చి)"),
    "Mango (ripe)": ("மாம்பழம்", "आम (पका)", "మామిడిపండు"), "Pineapple": ("அன்னாசிப்பழம்", "अनानास", "పైనాపిల్"),
    "Grapes": ("திராட்சை", "अंगूर", "ద్రాక్ష"), "Plum": ("பிளம் பழம்", "आलूबुखारा", "ప్లమ్ పండు"),
    "Lemon (raw)": ("எலுமிச்சை", "नींबू", "నిమ్మకాయ"), "Muskmelon (cantaloupe)": ("முலாம்பழம்", "खरबूजा", "ఖర్బూజ"),
    "Jackfruit (raw)": ("பலாப்பழம்", "कटहल", "పనసపండు"), "Dates (medjool)": ("பேரீச்சம்பழம் (மெட்ஜூல்)", "खजूर (मेडजूल)", "ఖర్జూరం (మెజూల్)"),
    "Dried figs": ("உலர் அத்திப்பழம்", "सूखे अंजीर", "ఎండిన అంజీర"), "Plain low-fat curd (yogurt)": ("குறைந்த கொழுப்பு தயிர்", "कम वसा वाला दही", "తక్కువ కొవ్వు పెరుగు"),
    "Hard-boiled egg (USDA)": ("வேகவைத்த முட்டை", "उबला अंडा", "ఉడికించిన గుడ్డు"), "Tofu (regular)": ("டோஃபு", "टोफू", "టోఫు"),
    "Chicken breast (roasted)": ("வறுத்த கோழி மார்பு", "भुना चिकन ब्रेस्ट", "రోస్ట్ చేసిన చికెన్ బ్రెస్ట్"),
}
# serving units that were not in the first list
U = {
    "50 g": ("50 கி", "50 ग्राम", "50 గ్రా"), "capsicum": ("குடைமிளகாய்", "शिमला मिर्च", "క్యాప్సికం"),
    "cauliflower steak": ("காலிஃபிளவர் துண்டு", "फूलगोभी स्टेक", "కాలీఫ్లవర్ స్టీక్"), "dhokla": ("தோக்ளா", "ढोकला", "ఢోక్లా"),
    "glass jar": ("கண்ணாடி ஜாடி", "काँच का जार", "గాజు జాడీ"), "joint": ("துண்டு", "टुकड़ा", "ముక్క"),
    "kebab": ("கபாப்", "कबाब", "కబాబ్"), "khakhra": ("கக்ரா", "खाखरा", "ఖాఖ్రా"), "parantha": ("பராத்தா", "पराठा", "పరాఠా"),
    "piece": ("துண்டு", "टुकड़ा", "ముక్క"), "roti": ("ரொட்டி", "रोटी", "రొట్టె"), "thepla": ("தெப்லா", "थेपला", "తేప్లా"),
}


def _csv_names():
    path = Path(__file__).resolve().parents[2] / "data" / "food_data.csv"
    with open(path, encoding="utf-8", newline="") as handle:
        return [row["name"] for row in csv.DictReader(handle)]


E = []
_by_stripped = {k.strip(): v for k, v in T.items()}
for _name in _csv_names():
    if _name.strip() in _by_stripped:
        E.append((_name.strip(), *_by_stripped[_name.strip()]))
for _unit, _tr in U.items():
    E.append((_unit, *_tr))
