from __future__ import annotations

import re
from typing import Optional
from app.models import LanguageCode

# Swahili strong markers (words & agricultural terms)
SW_INDICATORS: set[str] = {
    "habari", "jambo", "mambo", "tafadhali", "asante", "shamba", "mazao", "zao",
    "mahindi", "maharage", "maharagwe", "nyanya", "viazi", "mpunga", "mchele",
    "kahawa", "chai", "mihogo", "mtama", "uwele", "wimbi", "vitunguu", "kabichi",
    "ndizi", "parachichi", "ngano", "alizeti", "mbegu", "mbolea", "udongo", "mvua",
    "joto", "baridi", "upepo", "unyevu", "ukame", "mafuriko", "hali", "hewa",
    "tabiri", "utabiri", "wadudu", "magonjwa", "ugonjwa", "dawa", "ukungu",
    "viwavi", "viroboto", "dumuzi", "vidukari", "majani", "mizizi", "shina",
    "matunda", "bei", "soko", "masoko", "kuuza", "kununua", "faida", "hasara",
    "ghala", "hifadhi", "kuhifadhi", "akiba", "kipimo", "kilo", "gunia", "magunia",
    "kuharibika", "oza", "kuoza", "maji", "umwagiliaji", "kunyunyizia", "kupanda",
    "kupalilia", "kuvuna", "mavuno", "ushauri", "msaada", "je", "nini", "gani",
    "lini", "wapi", "vipi", "kwanini", "kwa", "na", "ya", "wa", "za", "la",
    "katika", "kwenye", "yangu", "wangu", "langu", "changu", "zangu", "wetu",
    "leo", "kesho", "wiki", "mwezi", "msimu", "ongeza", "ondoa", "toa", "angalia",
    "onyesha", "orodha", "tani", "lita", "ekari", "hekta", "asidi", "rutuba",
    "kunde", "mbaazi", "ndengu", "choroko", "karanga", "soya", "nduma", "karoti",
    "pilipili", "maembe", "pasheni", "miwa", "mchicha", "picha", "tambua", "pakia",
    "ngombe", "ng'ombe", "maziwa", "kuku", "mayai", "mifugo", "ufugaji", "banda",
    "ndama", "kiwele", "vifaranga", "kuhara", "dalili", "homa",
}

EN_INDICATORS: set[str] = {
    "what", "when", "where", "which", "how", "why", "should", "can", "could",
    "check", "show", "list", "add", "remove", "store", "storage", "inventory",
    "stock", "warehouse", "granary", "silo", "crop", "crops", "maize", "corn",
    "beans", "tomato", "tomatoes", "potato", "potatoes", "rice", "coffee",
    "wheat", "soil", "moisture", "irrigation", "water", "weather", "rain",
    "forecast", "climate", "temperature", "humidity", "pest", "pests", "disease",
    "blight", "rust", "weevil", "armyworm", "aphids", "leaves", "yellow", "spots",
    "market", "price", "prices", "sell", "buy", "profit", "advice", "advisory",
    "plant", "planting", "harvest", "fertilizer", "manure", "spacing", "yield",
    "farm", "farmer", "spoilage", "mold", "aflatoxin", "capacity", "today", "week",
    "image", "photo", "picture", "upload", "identify", "scan", "cowpeas", "cassava",
    "mango", "avocado", "onion", "cabbage", "kale", "carrot", "pepper", "groundnut",
    "dairy", "cow", "cattle", "milk", "poultry", "chicken", "hen", "broiler",
    "layer", "eggs", "chick", "livestock", "symptoms", "rearing", "udder",
}

# Bilingual crop normalization map (input token -> canonical English key)
CROP_ALIASES: dict[str, str] = {
    "maize": "maize", "corn": "maize", "mahindi": "maize",
    "beans": "beans", "bean": "beans", "maharage": "beans", "maharagwe": "beans",
    "tomato": "tomatoes", "tomatoes": "tomatoes", "nyanya": "tomatoes",
    "potato": "potatoes", "potatoes": "potatoes", "viazi": "potatoes",
    "sweetpotato": "sweet_potatoes", "sweetpotatoes": "sweet_potatoes", "vitamu": "sweet_potatoes",
    "rice": "rice", "mpunga": "rice", "mchele": "rice",
    "coffee": "coffee", "kahawa": "coffee",
    "tea": "tea", "chai": "tea",
    "cassava": "cassava", "mihogo": "cassava", "muhogo": "cassava",
    "sorghum": "sorghum", "mtama": "sorghum",
    "millet": "millet", "uwele": "millet", "wimbi": "millet",
    "onion": "onions", "onions": "onions", "vitunguu": "onions", "kitunguu": "onions",
    "cabbage": "cabbage", "kabichi": "cabbage",
    "kale": "kale", "sukuma": "kale",
    "spinach": "spinach", "spinachi": "spinach", "mchicha": "spinach",
    "carrot": "carrots", "carrots": "carrots", "karoti": "carrots",
    "pepper": "peppers", "peppers": "peppers", "capsicum": "peppers", "pilipili": "peppers", "hoho": "peppers",
    "banana": "bananas", "bananas": "bananas", "ndizi": "bananas",
    "avocado": "avocado", "parachichi": "avocado",
    "mango": "mangoes", "mangoes": "mangoes", "embe": "mangoes", "maembe": "mangoes",
    "passion": "passion_fruit", "pasheni": "passion_fruit",
    "wheat": "wheat", "ngano": "wheat",
    "barley": "barley", "shayiri": "barley",
    "sunflower": "sunflower", "alizeti": "sunflower",
    "cowpea": "cowpeas", "cowpeas": "cowpeas", "kunde": "cowpeas",
    "pigeonpea": "pigeon_peas", "mbaazi": "pigeon_peas",
    "greengram": "green_grams", "greengrams": "green_grams", "ndengu": "green_grams", "choroko": "green_grams",
    "groundnut": "groundnuts", "groundnuts": "groundnuts", "peanut": "groundnuts", "peanuts": "groundnuts", "karanga": "groundnuts",
    "soybean": "soybeans", "soybeans": "soybeans", "soya": "soybeans",
    "arrowroot": "arrowroots", "arrowroots": "arrowroots", "nduma": "arrowroots",
    "sugarcane": "sugarcane", "miwa": "sugarcane",
}

CROP_PHRASE_ALIASES: dict[str, str] = {
    "sweet potato": "sweet_potatoes",
    "sweet potatoes": "sweet_potatoes",
    "viazi vitamu": "sweet_potatoes",
    "viazi mviringo": "potatoes",
    "green grams": "green_grams",
    "green gram": "green_grams",
    "pigeon peas": "pigeon_peas",
    "pigeon pea": "pigeon_peas",
    "passion fruit": "passion_fruit",
    "sukuma wiki": "kale",
    "pilipili hoho": "peppers",
}

CROP_NAMES_SW: dict[str, str] = {
    "maize": "Mahindi",
    "beans": "Maharage",
    "tomatoes": "Nyanya",
    "potatoes": "Viazi Mviringo",
    "sweet_potatoes": "Viazi Vitamu",
    "rice": "Mpunga",
    "coffee": "Kahawa",
    "tea": "Chai",
    "cassava": "Mihogo",
    "sorghum": "Mtama",
    "millet": "Uwele / Wimbi",
    "onions": "Vitunguu",
    "cabbage": "Kabichi",
    "kale": "Sukuma Wiki",
    "spinach": "Mchicha / Spinachi",
    "carrots": "Karoti",
    "peppers": "Pilipili Hoho",
    "bananas": "Ndizi",
    "avocado": "Parachichi",
    "mangoes": "Maembe",
    "passion_fruit": "Matunda ya Pasheni",
    "wheat": "Ngano",
    "barley": "Shayiri",
    "sunflower": "Alizeti",
    "cowpeas": "Kunde",
    "pigeon_peas": "Mbaazi",
    "green_grams": "Ndengu / Choroko",
    "groundnuts": "Karanga",
    "soybeans": "Soya",
    "arrowroots": "Nduma",
    "sugarcane": "Miwa",
}

KNOWN_LOCATIONS: list[str] = [
    "nakuru", "nairobi", "eldoret", "kisumu", "mombasa", "nyeri", "meru", "kitale",
    "thika", "machakos", "kisii", "kakamega", "bungoma", "narok", "nanyuki", "embu",
    "naivasha", "kericho", "kilifi", "malindi", "garissa", "isiolo", "murang'a",
    "arusha", "dar es salaam", "dodoma", "morogoro", "mbeya", "mwanza", "moshi",
    "iringa", "tanga", "kampala", "mbale", "jinja", "kigali", "addis ababa",
]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9'-]+", text.lower())


def detect_language(text: str, explicit: Optional[LanguageCode] = None) -> LanguageCode:
    if explicit in ("en", "sw"):
        return explicit

    tokens = tokenize(text)
    if not tokens:
        return "en"

    sw_hits = sum(1 for t in tokens if t in SW_INDICATORS)
    en_hits = sum(1 for t in tokens if t in EN_INDICATORS)

    sw_particles = {"ya", "wa", "za", "la", "kwa", "je", "gani", "nini", "kwenye", "yangu", "langu"}
    sw_hits += sum(1 for t in tokens if t in sw_particles)

    if sw_hits > en_hits:
        return "sw"
    if sw_hits == en_hits and sw_hits > 0:
        unmistakable_sw = {
            "mahindi", "maharage", "nyanya", "viazi", "udongo", "ghala", "wadudu",
            "mvua", "bei", "ushauri", "shamba", "mazao", "picha", "tambua", "kupanda",
        }
        if any(t in unmistakable_sw for t in tokens):
            return "sw"
    return "en"


def extract_crops(text: str) -> list[str]:
    """Extract all unique crops mentioned in the query in order of appearance."""
    lower = text.lower()
    found: list[str] = []
    seen: set[str] = set()

    for phrase, canonical in CROP_PHRASE_ALIASES.items():
        if re.search(rf"\b{re.escape(phrase)}\b", lower) and canonical not in seen:
            found.append(canonical)
            seen.add(canonical)

    for t in tokenize(text):
        canonical = CROP_ALIASES.get(t)
        if canonical and canonical not in seen:
            found.append(canonical)
            seen.add(canonical)
    return found


def extract_crop(text: str) -> Optional[str]:
    crops = extract_crops(text)
    return crops[0] if crops else None


def extract_location(text: str) -> Optional[str]:
    lower = text.lower()
    for loc in KNOWN_LOCATIONS:
        if re.search(rf"\b{re.escape(loc)}\b", lower):
            return loc.title()

    m = re.search(r"\b(?:in|at|near|around|katika|huko|maeneo ya)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)", text)
    if m:
        candidate = m.group(1).strip()
        if candidate.lower() not in {"my", "the", "a", "an", "shamba", "ghala", "storage", "market", "soko"}:
            return candidate
    return None


def crop_display_name(crop: Optional[str], lang: LanguageCode) -> str:
    if not crop:
        return "mazao" if lang == "sw" else "crop"
    if lang == "sw":
        return CROP_NAMES_SW.get(crop, crop.replace("_", " ").title())
    return crop.replace("_", " ").title()
