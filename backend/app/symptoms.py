from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Optional


@dataclass(frozen=True)
class DiseaseSymptomProfile:
    key: str
    domain: str  # "crop" | "livestock"
    subjects: tuple[str, ...]  # crop keys or livestock species ("dairy", "poultry")
    scientific: str
    wiki: str
    name_en: str
    name_sw: str
    symptoms: tuple[str, ...]  # EN + SW symptom phrases/keywords
    treatment_en: str
    treatment_sw: str
    urgency: str = "MEDIUM"  # "LOW" | "MEDIUM" | "HIGH"


# Symptoms dictionary linked to crop diseases & pests (EN + SW)
CROP_SYMPTOM_PROFILES: tuple[DiseaseSymptomProfile, ...] = (
    DiseaseSymptomProfile(
        key="fall_armyworm",
        domain="crop",
        subjects=("maize", "sorghum", "millet"),
        scientific="Spodoptera frugiperda",
        wiki="Fall armyworm",
        name_en="Fall Armyworm (Spodoptera frugiperda)",
        name_sw="Viwavi Jeshi (Spodoptera frugiperda)",
        symptoms=(
            "holes in leaves", "ragged leaves", "sawdust in whorl", "frass",
            "window-pane", "armyworm", "worm in whorl", "caterpillar",
            "matundu kwenye majani", "viwavi", "funza", "unga kwenye shina", "majani kutafunwa",
        ),
        treatment_en="Scout whorls early morning; crush egg masses; apply Bacillus thuringiensis (Bt) or neem extract (Azadirachtin); if >20% whorl damage use Emamectin benzoate per label.",
        treatment_sw="Kagua shina la kati asubuhi; ponda mayai; nyunyizia Bacillus thuringiensis (Bt) au mafuta ya mwarobaini; kama mashambulizi ni >20% tumia Emamectin benzoate kwa kipimo sahihi.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="late_blight",
        domain="crop",
        subjects=("tomatoes", "potatoes"),
        scientific="Phytophthora infestans",
        wiki="Phytophthora infestans",
        name_en="Late Blight (Phytophthora infestans)",
        name_sw="Ugonjwa wa Ukungu (Late Blight)",
        symptoms=(
            "dark spots", "water-soaked lesions", "brown blotches", "white mold under leaf",
            "rotting fruit", "rotting tubers", "blight", "blackened stems",
            "madoa meusi", "ukungu", "majani kuoza", "shina jeusi", "kuoza matunda",
        ),
        treatment_en="Remove infected lower leaves; stake tomatoes & avoid overhead irrigation at dusk; apply protective Copper/Mancozeb before rain or systemic Metalaxyl if spreading.",
        treatment_sw="Ondoa majani yaliyoathirika; weka miti ya kutegemeza nyanya na epuka kumwagilia jioni juu ya majani; nyunyizia dawa ya shaba/Mancozeb kabla ya mvua au Metalaxyl.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="maize_lethal_necrosis",
        domain="crop",
        subjects=("maize",),
        scientific="Maize chlorotic mottle virus",
        wiki="Maize lethal necrosis disease",
        name_en="Maize Lethal Necrosis (MLN)",
        name_sw="Ugonjwa wa Kukauka Mahindi (MLN)",
        symptoms=(
            "yellowing from tip", "chlorotic streaks", "dead heart", "drying leaves",
            "mottled leaves", "stunted maize", "barren cob",
            "majani ya njano", "michirizi ya njano", "mahindi kudumaa", "moyo kufa", "kukauka mapema",
        ),
        treatment_en="Uproot and burn infected plants immediately; control thrips/aphids/beetles; rotate with legumes (beans/cowpeas) for at least 2 seasons; use tolerant varieties.",
        treatment_sw="Ng'oa na teketeza mimea iliyoathirika mara moja; dhibiti wadudu wabebaji (vidukari/thrips); fanya mzunguko na mikunde kwa misimu 2.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="aphids",
        domain="crop",
        subjects=("beans", "cabbage", "kale", "tomatoes", "peppers", "cowpeas"),
        scientific="Aphis fabae",
        wiki="Aphid",
        name_en="Aphids & Sap Suckers",
        name_sw="Vidukari (Aphids)",
        symptoms=(
            "curling leaves", "curled leaves", "sticky leaves", "honeydew", "sooty mold",
            "tiny green bugs", "black clusters on stem", "aphid", "aphids",
            "majani kujikunja", "kujikunja", "vidukari", "wadudu wadogo", "majani kunata",
        ),
        treatment_en="Encourage ladybird predators; spray soapy water/neem solution under leaves; use yellow sticky traps; only use targeted Imidacloprid/Acetamiprid if severe.",
        treatment_sw="Hifadhi wadudu rafiki (ladybirds); nyunyizia maji ya sabuni laini au mwarobaini chini ya majani; tumia mitego ya njano.",
        urgency="MEDIUM",
    ),
    DiseaseSymptomProfile(
        key="powdery_mildew",
        domain="crop",
        subjects=("beans", "peppers", "tomatoes", "mangoes", "cowpeas", "green_grams"),
        scientific="Podosphaera xanthii",
        wiki="Powdery mildew",
        name_en="Powdery Mildew",
        name_sw="Ugonjwa wa Unga Mweupe (Powdery Mildew)",
        symptoms=(
            "white powder", "white powdery spots", "flour-like coating", "dusty white leaves",
            "unga mweupe", "ukoga mweupe", "madoa meupe kwenye majani",
        ),
        treatment_en="Prune dense foliage for airflow; avoid excess nitrogen; spray wettable sulphur or potassium bicarbonate early morning.",
        treatment_sw="Punguza matawi yaliyosongamana kuruhusu hewa; nyunyizia dawa ya salfa (wettable sulphur) asubuhi.",
        urgency="MEDIUM",
    ),
    DiseaseSymptomProfile(
        key="bacterial_wilt",
        domain="crop",
        subjects=("tomatoes", "potatoes", "bananas", "peppers"),
        scientific="Ralstonia solanacearum",
        wiki="Bacterial wilt",
        name_en="Bacterial Wilt (Ralstonia solanacearum)",
        name_sw="Mnyauko Bakteria (Bacterial Wilt)",
        symptoms=(
            "sudden wilting", "wilting without yellowing", "oozing stem", "milky ooze in water",
            "drooping green leaves", "wilting",
            "kunyauka ghafla", "kunyauka", "ute mweupe kwenye shina", "mnyauko",
        ),
        treatment_en="Do not compost infected plants — uproot and burn; sanitize tools with bleach; rotate with maize/cereals for 3+ seasons; use certified disease-free seed.",
        treatment_sw="Ng'oa na choma mimea iliyoathirika (usiiweke kwenye mboji); safisha vifaa kwa dawa ya kuua bakteria; fanya mzunguko na nafaka kwa misimu 3+.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="rust_fungus",
        domain="crop",
        subjects=("beans", "maize", "coffee", "wheat"),
        scientific="Puccinia sorghi",
        wiki="Rust (fungus)",
        name_en="Leaf Rust (Puccinia / Uromyces)",
        name_sw="Kutu ya Majani (Leaf Rust)",
        symptoms=(
            "orange pustules", "reddish-brown spots", "rusty powder", "rust", "yellow halo spots",
            "kutu", "madoa ya kutu", "vumbi la kahawia chini ya jani",
        ),
        treatment_en="Remove heavily rusted lower leaves; plant resistant varieties; apply copper or azoxystrobin/tebuconazole fungicide if spreading before flowering.",
        treatment_sw="Ondoa majani yaliyoathirika sana; panda mbegu zinazostahimili kutu; nyunyizia dawa ya ukungu mapema kabla ya maua.",
        urgency="MEDIUM",
    ),
    DiseaseSymptomProfile(
        key="cassava_mosaic",
        domain="crop",
        subjects=("cassava",),
        scientific="Cassava mosaic virus",
        wiki="Cassava mosaic virus",
        name_en="Cassava Mosaic Disease (CMD)",
        name_sw="Ugonjwa wa Batobato ya Mihogo (CMD)",
        symptoms=(
            "mosaic pattern", "twisted cassava leaves", "yellow-green patches", "stunted cassava",
            "distorted leaves", "whiteflies",
            "batobato", "majani kujikunja mihogo", "madoa ya njano na kijani", "inzi weupe",
        ),
        treatment_en="Use virus-free certified cuttings (e.g., Tajirika, Nase 14); rogue infected young plants early; control whiteflies.",
        treatment_sw="Tumia vipande vya mihogo visivyo na virusi (kama Tajirika); ng'oa mimea yenye dalili mapema; dhibiti inzi weupe.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="grain_weevil",
        domain="crop",
        subjects=("maize", "beans", "sorghum", "rice", "wheat"),
        scientific="Sitophilus zeamais",
        wiki="Maize weevil",
        name_en="Maize/Grain Weevil (Sitophilus zeamais)",
        name_sw="Dumuzi wa Nafaka (Sitophilus zeamais)",
        symptoms=(
            "holes in grain", "powder in store", "weevil", "weevils", "bored kernels", "stored grain damage",
            "dumuzi", "matundu kwenye nafaka", "unga kwenye gunia", "wadudu ghalani",
        ),
        treatment_en="Dry grain below 13% moisture; store in triple-layer hermetic (PICS) bags; clean store thoroughly between seasons.",
        treatment_sw="Kausha nafaka chini ya unyevu wa 13%; hifadhi kwenye mifuko ya PICS isiyoingiza hewa; safisha ghala kabla ya kuweka mavuno mapya.",
        urgency="MEDIUM",
    ),
)


# Symptoms dictionary linked to dairy cattle & poultry diseases (EN + SW)
LIVESTOCK_SYMPTOM_PROFILES: tuple[DiseaseSymptomProfile, ...] = (
    DiseaseSymptomProfile(
        key="mastitis",
        domain="livestock",
        subjects=("dairy",),
        scientific="Staphylococcus / Streptococcus spp.",
        wiki="Mastitis in dairy cattle",
        name_en="Bovine Mastitis",
        name_sw="Ugonjwa wa Kiwele (Mastitis)",
        symptoms=(
            "swollen udder", "hot udder", "painful udder", "clots in milk", "watery milk",
            "blood in milk", "flakes in milk", "drop in milk", "mastitis",
            "kiwele kimevimba", "kiwele cha moto", "mabonge kwenye maziwa", "damu kwenye maziwa", "maziwa kupungua",
        ),
        treatment_en="Strip-test every quarter before milking; milk affected quarter last and discard milk; apply warm compress and consult vet for intramammary antibiotic tubes; use post-milking teat dip.",
        treatment_sw="Kagua maziwa kwa kikombe maalumu kabla ya kukamua; kamua kiwele kilichoathirika mwisho na utupe maziwa; tumia dawa ya kuosha chuchu na muite daktari wa mifugo kwa dawa ya bomba la kiwele.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="east_coast_fever",
        domain="livestock",
        subjects=("dairy",),
        scientific="Theileria parva",
        wiki="East Coast fever",
        name_en="East Coast Fever (ECF / Theileriosis)",
        name_sw="Ndigana Kali (East Coast Fever)",
        symptoms=(
            "swollen lymph nodes", "high fever", "ticks", "labored breathing", "frothy nasal discharge",
            "corneal opacity", "cloudy eyes", "loss of appetite", "ecf",
            "tezi zimevimba", "homa kali", "kupe", "kupumua kwa shida", "kukosa hamu ya kula", "macho kuwa meupe",
        ),
        treatment_en="URGENT VET CARE: Administer Buparvaquone (Butalex) early; enforce strict weekly acaricide spraying/dipping to kill brown ear ticks.",
        treatment_sw="HARAKA KWA DAKTARI WA MIFUGO: Tiba ya mapema kwa Buparvaquone (Butalex); ogesha au nyunyizia ng'ombe dawa ya kupe kila wiki.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="foot_and_mouth",
        domain="livestock",
        subjects=("dairy",),
        scientific="Aphthovirus (FMDV)",
        wiki="Foot-and-mouth disease",
        name_en="Foot-and-Mouth Disease (FMD)",
        name_sw="Ugonjwa wa Mdomo na Miguu (FMD)",
        symptoms=(
            "blisters on mouth", "excessive salivation", "drooling", "sores on hooves", "lameness",
            "limping", "smacking lips", "blisters on teats",
            "vidonda mdomoni", "kutoa mate mengi", "vidonda kwatoni", "kuchechemea", "malengelenge",
        ),
        treatment_en="Isolate sick animals immediately and report to local veterinary officer (notifiable); wash lesions with mild disinfectant/antiseptic; vaccinate herd every 6 months.",
        treatment_sw="Tenga mnyama mgonjwa mara moja na toa taarifa kwa afisa mifugo; safisha vidonda kwa dawa laini ya kuua vijidudu; chanja mifugo kila miezi 6.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="milk_fever",
        domain="livestock",
        subjects=("dairy",),
        scientific="Hypocalcemia",
        wiki="Milk fever",
        name_en="Milk Fever (Hypocalcemia)",
        name_sw="Homa ya Maziwa / Upungufu wa Kalsiamu",
        symptoms=(
            "cow unable to stand", "downer cow", "cold ears", "staggering after calving",
            "muscle tremors", "s-shaped neck", "weak after calving",
            "ng'ombe hawezi kusimama", "masikio baridi", "kutetemeka baada ya kuzaa", "kushindwa kusimama",
        ),
        treatment_en="EMERGENCY: Call vet immediately for slow IV Calcium Borogluconate; keep cow propped upright on sternum; provide calcium drench and balanced dry-cow mineral ration before calving.",
        treatment_sw="DHARURA: Muite daktari wa mifugo haraka amchome Calcium Borogluconate; mweke ng'ombe amelala kifudifudi; mpe madini ya kalsiamu kabla na baada ya kuzaa.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="newcastle_disease",
        domain="livestock",
        subjects=("poultry",),
        scientific="Avian orthoavulavirus 1",
        wiki="Newcastle disease",
        name_en="Newcastle Disease",
        name_sw="Mdondo / Kideri (Newcastle Disease)",
        symptoms=(
            "twisted neck", "torticollis", "greenish diarrhea", "drooping wings", "gasping",
            "sudden death", "paralysis", "tremors", "drop in egg", "soft-shelled eggs",
            "shingo kupinda", "kuhara kijani", "mabawa kulegea", "kuku kufa ghafla", "kupooza", "mayai kupungua",
        ),
        treatment_en="No cure once infected — isolate/cull severely sick birds, disinfect coop thoroughly, and vaccinate healthy flock (Lasota/I-2) strictly on schedule (Day 7, Day 21, then every 3 months).",
        treatment_sw="Haina tiba baada ya kuambukiza — tenga kuku wagonjwa, safisha banda kwa dawa ya kuua virusi, na chanja kuku wazima chanjo ya Lasota/I-2 (Siku ya 7, 21, na kila miezi 3).",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="coccidiosis",
        domain="livestock",
        subjects=("poultry",),
        scientific="Eimeria spp.",
        wiki="Coccidiosis",
        name_en="Avian Coccidiosis",
        name_sw="Ugonjwa wa Kuhara Damu kwa Kuku (Coccidiosis)",
        symptoms=(
            "bloody diarrhea", "blood in droppings", "ruffled feathers", "huddling",
            "pale comb", "droopy chicks", "wet litter",
            "kuhara damu", "manyoya kuvurugika", "vifaranga kujikusanya", "ushungi mweupe", "kinyesi chenye damu",
        ),
        treatment_en="Treat flock immediately with Amprolium or Toltrazuril in clean drinking water for 3-5 days; replace wet litter and keep drinkers dry and raised.",
        treatment_sw="Tibu kuku mara moja kwa dawa ya Amprolium au Toltrazuril kwenye maji ya kunywa kwa siku 3-5; badilisha maranda/matandiko yaliyolowa.",
        urgency="HIGH",
    ),
    DiseaseSymptomProfile(
        key="infectious_coryza",
        domain="livestock",
        subjects=("poultry",),
        scientific="Avibacterium paragallinarum",
        wiki="Infectious coryza",
        name_en="Infectious Coryza",
        name_sw="Mafua ya Kuku (Infectious Coryza)",
        symptoms=(
            "swollen face", "swollen eyes", "foul-smelling nasal discharge", "sneezing",
            "coughing", "watery eyes", "rattling breathing",
            "uso kuvimba", "macho kuvimba", "kamasi", "kukohoa", "kupiga chafya", "mafua ya kuku",
        ),
        treatment_en="Isolate affected birds; administer vet-prescribed Tylosin, Oxytetracycline, or Sulfadimidine in water; improve coop ventilation without cold drafts.",
        treatment_sw="Tenga kuku wagonjwa; wape dawa ya Tylosin au Oxytetracycline kwenye maji kwa ushauri wa daktari; boresha hewa bandani bila upepo baridi.",
        urgency="MEDIUM",
    ),
    DiseaseSymptomProfile(
        key="fowl_pox",
        domain="livestock",
        subjects=("poultry",),
        scientific="Fowlpox virus",
        wiki="Fowlpox",
        name_en="Fowl Pox",
        name_sw="Ndui ya Kuku (Fowl Pox)",
        symptoms=(
            "warts on comb", "scabs on wattles", "nodules on face", "sores around eyes",
            "lesions on comb", "fowl pox",
            "vipele kwenye ushungi", "vidonda usoni", "ndui ya kuku", "malengelenge kichwani",
        ),
        treatment_en="Apply iodine/glycerin or gentian violet to scabs to prevent secondary infection; control mosquitoes; vaccinate healthy flocks at 6-8 weeks (wing-web).",
        treatment_sw="Paka dawa ya iodine au gentian violet kwenye vidonda; dhibiti mbu bandani; chanja kuku wazima chanjo ya ndui wakiwa na wiki 6-8.",
        urgency="MEDIUM",
    ),
)


ALL_SYMPTOM_PROFILES: tuple[DiseaseSymptomProfile, ...] = CROP_SYMPTOM_PROFILES + LIVESTOCK_SYMPTOM_PROFILES

# Build flat lookup dictionary: symptom_phrase -> list of disease keys
SYMPTOMS_DICTIONARY: dict[str, list[str]] = {}
for _prof in ALL_SYMPTOM_PROFILES:
    for _sym in _prof.symptoms:
        SYMPTOMS_DICTIONARY.setdefault(_sym, []).append(_prof.key)


def recognize_symptoms(
    query: str,
    domain: Optional[str] = None,
    subject: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Match user-described symptoms against the bilingual symptoms dictionary
    and return ranked disease/pest candidates.
    """
    lower = query.lower()
    matches: list[dict[str, Any]] = []

    for prof in ALL_SYMPTOM_PROFILES:
        if domain and prof.domain != domain:
            continue

        matched_syms: list[str] = []
        score = 0.0
        for sym in prof.symptoms:
            if " " in sym:
                if sym in lower:
                    matched_syms.append(sym)
                    score += 3.0
            else:
                if re.search(rf"\b{re.escape(sym)}\b", lower):
                    matched_syms.append(sym)
                    score += 2.0

        if not matched_syms:
            continue

        if subject and subject in prof.subjects:
            score += 1.5

        confidence = round(min(0.98, 0.45 + 0.12 * len(matched_syms) + (0.08 if subject and subject in prof.subjects else 0.0)), 2)
        matches.append(
            {
                "key": prof.key,
                "domain": prof.domain,
                "subjects": list(prof.subjects),
                "scientific": prof.scientific,
                "wiki": prof.wiki,
                "name_en": prof.name_en,
                "name_sw": prof.name_sw,
                "matched_symptoms": list(dict.fromkeys(matched_syms)),
                "score": score,
                "confidence": confidence,
                "treatment_en": prof.treatment_en,
                "treatment_sw": prof.treatment_sw,
                "urgency": prof.urgency,
            }
        )

    matches.sort(key=lambda m: (m["score"], len(m["matched_symptoms"])), reverse=True)
    return matches
