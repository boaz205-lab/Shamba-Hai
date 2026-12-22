from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.agents.advisory_agent import AdvisoryAgent
from app.agents.base import BaseAgent
from app.agents.crop_intel_agent import CropIntelAgent
from app.agents.dairy_poultry_agent import DairyPoultryAgent
from app.agents.image_id_agent import ImageIdentificationAgent
from app.agents.inventory_agent import InventoryAgent
from app.agents.market_intel_agent import MarketIntelAgent
from app.agents.pest_disease_agent import PestDiseaseAgent
from app.agents.soil_irrigation_agent import SoilIrrigationAgent
from app.agents.weather_climate_agent import WeatherClimateAgent
from app.config import get_runtime_config
from app.language import detect_language, extract_crop, extract_crops, extract_location, tokenize
from app.models import (
    AgentContext,
    AgentResult,
    FarmerQuery,
    LanguageCode,
    OrchestratorResponse,
    RoutingDecision,
)
from app.services.free_apis import FreeAgriAPIs
from app.services.llm_enhancer import optionally_enhance_answer
from app.services.open_vision import OpenSourcePlantVision
from app.storage.db import InventoryStorageDB
from app.symptoms import recognize_symptoms


@dataclass(frozen=True)
class AgentKeywordProfile:
    keywords: dict[str, float]
    phrases: dict[str, float]


# Bilingual (English + Swahili) keyword routing table across 8 specialized agents
KEYWORD_ROUTING_TABLE: dict[str, AgentKeywordProfile] = {
    "image_id_agent": AgentKeywordProfile(
        keywords={
            # EN
            "image": 4.2, "photo": 4.2, "picture": 4.2, "upload": 3.8, "identify": 3.8,
            "scan": 3.8, "camera": 3.5, "snapshot": 3.5, "diagnose": 3.2,
            # SW
            "picha": 4.5, "tambua": 3.8, "pakia": 3.8, "kamera": 3.5, "changanua": 3.5,
        },
        phrases={
            "identify this": 4.8, "uploaded image": 5.0, "leaf photo": 4.8,
            "picha hii": 5.0, "piga picha": 4.8, "pakia picha": 5.0,
        },
    ),
    "inventory_agent": AgentKeywordProfile(
        keywords={
            "inventory": 3.5, "stock": 3.0, "storage": 3.5, "store": 2.5, "stored": 2.8,
            "warehouse": 3.2, "granary": 3.5, "silo": 3.5, "cold": 2.0, "spoilage": 3.2,
            "aflatoxin": 3.0, "capacity": 2.8, "batch": 2.5, "batches": 2.5, "fifo": 3.0,
            "dispatch": 3.0, "restock": 3.0, "add": 1.8, "remove": 2.0, "bags": 1.8,
            "kg": 1.5, "expiry": 3.0, "expiring": 3.0,
            "ghala": 3.8, "maghala": 3.8, "hifadhi": 3.2, "kuhifadhi": 3.2, "akiba": 3.5,
            "kuharibika": 3.0, "ongeza": 2.2, "ondoa": 2.4, "toa": 2.0, "kilo": 1.6,
            "gunia": 1.8, "magunia": 1.8, "ukaguzi": 1.5, "kuoza": 2.6,
        },
        phrases={
            "cold room": 4.0, "storage facility": 4.0, "storage risk": 4.0,
            "hali ya ghala": 4.5, "ghala langu": 4.5, "kuhifadhi mazao": 4.0,
        },
    ),
    "market_intel_agent": AgentKeywordProfile(
        keywords={
            "market": 3.5, "markets": 3.5, "price": 3.5, "prices": 3.5, "sell": 3.0,
            "selling": 3.0, "buy": 2.2, "buyer": 2.8, "buyers": 2.8, "profit": 2.8,
            "wholesale": 3.2, "farmgate": 3.2, "kes": 2.2, "tzs": 2.2, "ugx": 2.2,
            "usd": 2.0, "demand": 2.5, "trend": 2.4, "export": 2.4, "value": 2.0,
            "soko": 3.8, "masoko": 3.8, "bei": 3.8, "kuuza": 3.2, "uza": 3.0,
            "wanunuzi": 3.0, "mnunuzi": 3.0, "faida": 3.0, "hasara": 2.4,
            "biashara": 2.6, "thamani": 2.2, "shilingi": 2.0, "jumla": 2.2,
        },
        phrases={
            "bei ya": 4.2, "price of": 3.5, "market price": 4.5, "should i sell": 4.2,
            "sell or hold": 4.5, "niuza au": 4.0, "soko la": 4.0,
        },
    ),
    "weather_climate_agent": AgentKeywordProfile(
        keywords={
            "weather": 3.8, "forecast": 3.8, "rain": 3.2, "rainfall": 3.4, "climate": 3.2,
            "temperature": 2.6, "wind": 2.4, "frost": 3.2, "drought": 3.2, "flood": 3.0,
            "sunny": 2.4, "storm": 3.0, "cloud": 2.0, "nino": 2.0,
            "hewa": 3.0, "mvua": 3.5, "utabiri": 3.8, "tabiri": 3.5, "tabianchi": 3.4,
            "joto": 2.6, "baridi": 2.8, "upepo": 2.6, "ukame": 3.2, "mafuriko": 3.2,
            "jua": 2.2, "anga": 2.2,
        },
        phrases={
            "hali ya hewa": 5.0, "utabiri wa hewa": 5.0, "weather forecast": 5.0,
            "will it rain": 4.5, "je kutakuwa na mvua": 4.5, "next 7 days": 3.8,
        },
    ),
    "pest_disease_agent": AgentKeywordProfile(
        keywords={
            "pest": 3.8, "pests": 3.8, "disease": 3.8, "diseases": 3.8, "blight": 3.8,
            "armyworm": 4.0, "aphid": 3.8, "aphids": 3.8, "weevil": 3.8, "weevils": 3.8,
            "worm": 3.0, "worms": 3.0, "insect": 3.2, "insects": 3.2, "fungus": 3.4,
            "fungal": 3.4, "mold": 3.0, "rust": 3.2, "spots": 2.8, "yellowing": 2.8,
            "wilting": 2.8, "holes": 2.6, "spray": 2.4, "pesticide": 3.2, "ipm": 3.5,
            "infected": 3.0, "curling": 2.6,
            "wadudu": 4.0, "mdudu": 3.8, "magonjwa": 4.0, "ugonjwa": 3.8, "ukungu": 3.8,
            "viwavi": 4.0, "vidukari": 3.8, "dumuzi": 3.8, "kutu": 3.4, "madoa": 3.0,
            "matundu": 2.8, "kujikunja": 2.8, "kunyauka": 2.8, "dawa": 2.4,
            "viuatilifu": 3.2, "funza": 3.4,
        },
        phrases={
            "fall armyworm": 5.0, "late blight": 5.0, "viwavi jeshi": 5.0,
            "madoa meusi": 4.2, "dark spots": 4.0, "leaves curling": 4.0,
        },
    ),
    "soil_irrigation_agent": AgentKeywordProfile(
        keywords={
            "soil": 3.8, "irrigation": 3.8, "irrigate": 3.8, "moisture": 3.2, "ph": 3.6,
            "acidity": 3.4, "acidic": 3.4, "lime": 3.2, "nitrogen": 3.0, "phosphorus": 3.0,
            "potassium": 3.0, "clay": 2.8, "sand": 2.6, "loam": 2.8, "drip": 3.2,
            "water": 2.6, "watering": 3.0, "drainage": 3.0, "compost": 2.4, "erosion": 2.8,
            "udongo": 4.0, "umwagiliaji": 4.0, "mwagilia": 3.8, "asidi": 3.6,
            "chokaa": 3.2, "maji": 2.6, "unyevu": 2.8, "rutuba": 3.2, "mchanga": 2.6,
            "mfinyanzi": 2.8, "mboji": 2.6, "matone": 3.0,
        },
        phrases={
            "soil moisture": 4.8, "soil ph": 4.8, "how much water": 4.2,
            "unyevu wa udongo": 4.8, "kipimo cha udongo": 4.5, "ratiba ya umwagiliaji": 4.8,
        },
    ),
    "advisory_agent": AgentKeywordProfile(
        keywords={
            "advice": 3.2, "advisory": 3.5, "plant": 2.8, "planting": 3.4, "spacing": 3.6,
            "fertilizer": 3.4, "manure": 2.8, "dap": 3.2, "can": 2.2, "npk": 3.2,
            "weed": 3.0, "weeding": 3.2, "harvest": 2.8, "harvesting": 3.0, "prune": 3.0,
            "pruning": 3.0, "rotate": 2.8, "rotation": 3.0, "intercrop": 3.4,
            "intercropping": 3.4, "practice": 2.6, "schedule": 2.5, "grow": 2.4,
            "growing": 2.6, "nursery": 3.2, "transplant": 3.4, "transplanting": 3.4,
            "germination": 3.2, "depth": 3.0, "ridging": 3.2, "seedbed": 3.2,
            "ushauri": 3.5, "kupanda": 3.6, "panda": 3.2, "nafasi": 3.4, "mbolea": 3.6,
            "kupalilia": 3.4, "palizi": 3.4, "kuvuna": 3.0, "mavuno": 2.6, "mzunguko": 3.0,
            "kitalu": 3.2, "kupandikiza": 3.4, "kina": 3.0, "matuta": 3.2, "kutunza": 2.8,
            "kilimo": 2.6, "bora": 2.0, "jinsi": 1.8,
        },
        phrases={
            "how to plant": 4.8, "when to plant": 4.5, "fertilizer schedule": 4.5,
            "seed rate": 4.5, "planting depth": 4.5, "how to grow": 4.5,
            "jinsi ya kupanda": 4.8, "ratiba ya mbolea": 4.8, "kilimo bora": 4.5,
            "nafasi ya kupanda": 4.8,
        },
    ),
    "crop_intel_agent": AgentKeywordProfile(
        keywords={
            "crop": 3.0, "crops": 3.0, "variety": 3.5, "varieties": 3.5, "seed": 3.0,
            "seeds": 3.0, "hybrid": 3.2, "maturity": 3.2, "yield": 3.0, "suitable": 3.2,
            "suitability": 3.4, "scientific": 3.2, "species": 3.2, "taxonomy": 3.4,
            "biology": 3.0, "cultivar": 3.4, "altitude": 2.8, "characteristics": 2.8,
            "zao": 3.2, "mazao": 2.8, "mbegu": 3.2, "aina": 3.0, "kukomaa": 3.2,
            "kustawi": 3.4, "inastawi": 3.4, "kisayansi": 3.2, "mavuno": 2.4,
            "mwinuko": 2.8, "sifa": 2.6,
        },
        phrases={
            "best variety": 4.5, "which crop": 4.2, "is it suitable": 4.2,
            "mbegu bora": 4.6, "zao gani": 4.4, "linastawi": 4.2,
        },
    ),
    "dairy_poultry_agent": AgentKeywordProfile(
        keywords={
            # EN
            "dairy": 4.2, "cow": 4.0, "cows": 4.0, "cattle": 4.0, "milk": 3.8,
            "milking": 3.8, "calf": 3.8, "calves": 3.8, "heifer": 3.8, "udder": 4.0,
            "mastitis": 4.4, "poultry": 4.4, "chicken": 4.2, "chickens": 4.2, "hen": 4.0,
            "hens": 4.0, "broiler": 4.2, "broilers": 4.2, "layer": 4.0, "layers": 4.0,
            "chick": 4.0, "chicks": 4.0, "egg": 3.6, "eggs": 3.6, "kienyeji": 4.0,
            "coop": 3.8, "brooder": 4.0, "livestock": 3.8, "rearing": 3.6,
            "newcastle": 4.4, "coccidiosis": 4.4, "coryza": 4.2, "fmd": 4.2,
            "ecf": 4.2, "ticks": 3.6, "silage": 3.6, "napier": 3.5, "fodder": 3.5,
            # SW
            "ng'ombe": 4.2, "ngombe": 4.2, "maziwa": 4.0, "ndama": 4.0, "kiwele": 4.2,
            "kukamua": 3.8, "kuku": 4.4, "mayai": 3.8, "vifaranga": 4.2, "mtetea": 4.0,
            "jogoo": 3.8, "mifugo": 4.0, "ufugaji": 3.8, "mdondo": 4.4, "kideri": 4.4,
            "kupe": 3.6, "malisho": 3.6,
        },
        phrases={
            "dairy cow": 5.0, "dairy cattle": 5.0, "poultry farming": 5.0,
            "chicken coop": 4.6, "swollen udder": 5.0, "clots in milk": 5.0,
            "bloody diarrhea": 4.8, "twisted neck": 4.8, "drop in egg": 4.8,
            "ng'ombe wa maziwa": 5.0, "ufugaji wa kuku": 5.0, "kuhara damu": 4.8,
            "kiwele kimevimba": 5.0, "banda la kuku": 4.8,
        },
    ),
}


class FarmerOrchestrator:
    """Keyword-driven bilingual (EN/SW) orchestrator dispatching across 9 specialized agents."""

    def __init__(
        self,
        apis: Optional[FreeAgriAPIs] = None,
        db: Optional[InventoryStorageDB] = None,
        vision: Optional[OpenSourcePlantVision] = None,
    ) -> None:
        self.apis = apis or FreeAgriAPIs()
        self.db = db or InventoryStorageDB()

        self.agents: dict[str, BaseAgent] = {
            "crop_intel_agent": CropIntelAgent(self.apis),
            "inventory_agent": InventoryAgent(self.apis, self.db),
            "advisory_agent": AdvisoryAgent(self.apis),
            "market_intel_agent": MarketIntelAgent(self.apis, self.db),
            "weather_climate_agent": WeatherClimateAgent(self.apis),
            "pest_disease_agent": PestDiseaseAgent(self.apis),
            "soil_irrigation_agent": SoilIrrigationAgent(self.apis),
            "image_id_agent": ImageIdentificationAgent(self.apis, vision=vision),
            "dairy_poultry_agent": DairyPoultryAgent(self.apis),
        }

    def list_agents(self) -> list[dict[str, str]]:
        return [
            {
                "name": agent.name,
                "description_en": agent.description_en,
                "description_sw": agent.description_sw,
                "keywords_sample": ", ".join(list(KEYWORD_ROUTING_TABLE[agent.name].keywords.keys())[:8]),
            }
            for agent in self.agents.values()
        ]

    def route(self, farmer_query: FarmerQuery) -> RoutingDecision:
        runtime_cfg = get_runtime_config()
        effective_query = farmer_query.query.strip() or (
            "Identify uploaded plant image" if farmer_query.image_base64 else ""
        )
        forced_lang = farmer_query.language
        if forced_lang is None and runtime_cfg.get("language") in ("en", "sw"):
            forced_lang = runtime_cfg["language"]
        lang = detect_language(effective_query, explicit=forced_lang)
        lower = effective_query.lower()
        tokens = tokenize(effective_query)
        token_set = set(tokens)

        scores: dict[str, float] = {name: 0.0 for name in self.agents}
        matched_by_agent: dict[str, list[str]] = {name: [] for name in self.agents}

        for agent_name, profile in KEYWORD_ROUTING_TABLE.items():
            for phrase, weight in profile.phrases.items():
                if phrase in lower:
                    scores[agent_name] += weight
                    matched_by_agent[agent_name].append(phrase)
            for kw, weight in profile.keywords.items():
                if kw in token_set:
                    scores[agent_name] += weight
                    matched_by_agent[agent_name].append(kw)

        # Symptom dictionary boost for crop & livestock triage
        crop_syms = recognize_symptoms(effective_query, domain="crop")
        if crop_syms:
            scores["pest_disease_agent"] += min(6.0, 2.5 * len(crop_syms[0]["matched_symptoms"]))
            for s in crop_syms[0]["matched_symptoms"]:
                matched_by_agent["pest_disease_agent"].append(s)

        livestock_syms = recognize_symptoms(effective_query, domain="livestock")
        if livestock_syms:
            scores["dairy_poultry_agent"] += min(7.0, 3.0 * len(livestock_syms[0]["matched_symptoms"]))
            for s in livestock_syms[0]["matched_symptoms"]:
                matched_by_agent["dairy_poultry_agent"].append(s)

        # Uploaded image strongly boosts image_id_agent
        if farmer_query.image_base64:
            scores["image_id_agent"] += 10.0
            matched_by_agent["image_id_agent"].append("uploaded_image")

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        top_agent, top_score = ranked[0]

        extracted_crops = extract_crops(effective_query)
        file_crop = extract_crop(farmer_query.image_filename or "")
        if file_crop and file_crop not in extracted_crops:
            extracted_crops.append(file_crop)

        if top_score == 0.0:
            top_agent = "crop_intel_agent" if extracted_crops else "advisory_agent"
            confidence = 0.35
        else:
            total_positive = sum(s for _, s in ranked if s > 0)
            confidence = round(min(0.99, max(0.45, top_score / max(total_positive, 1.0) + 0.15)), 2)

        secondary: list[str] = []
        for name, sc in ranked[1:]:
            if len(secondary) >= 2:
                break
            if farmer_query.image_base64 and name in ("pest_disease_agent", "crop_intel_agent") and sc >= 3.0:
                secondary.append(name)
                continue
            if sc >= 3.0 and top_score > 0 and (sc / top_score) >= 0.45:
                secondary.append(name)

        return RoutingDecision(
            selected_agent=top_agent,
            secondary_agents=secondary,
            confidence=confidence,
            matched_keywords=list(dict.fromkeys(matched_by_agent[top_agent])),
            scores={k: round(v, 2) for k, v in scores.items() if v > 0},
            detected_language=lang,
            extracted_crop=extracted_crops[0] if extracted_crops else None,
            extracted_crops=extracted_crops,
            extracted_location=farmer_query.location or extract_location(effective_query),
        )

    def _assess_clarity_and_followups(
        self,
        query: str,
        decision: RoutingDecision,
        ctx: AgentContext,
        primary_result: AgentResult,
    ) -> tuple[float, bool, list[str]]:
        """Evaluate query clarity and generate targeted follow-up questions."""
        if ctx.image_base64:
            return 0.9, False, []

        tokens = tokenize(query)
        lang: LanguageCode = ctx.language
        agent = decision.selected_agent
        score = 0.85
        followups: list[str] = []

        if len(tokens) <= 3:
            score -= 0.35
        elif len(tokens) <= 5:
            score -= 0.15

        if decision.confidence < 0.5:
            score -= 0.25

        if agent in ("advisory_agent", "crop_intel_agent") and not decision.extracted_crops:
            score -= 0.3
            followups.append(
                "Ni zao gani hasa unalolima au unataka kupanda (mf. mahindi, maharage, nyanya, mihogo)?"
                if lang == "sw"
                else "Which specific crop(s) are you planning to plant (e.g., maize, beans, tomatoes, cassava)?"
            )
            followups.append(
                "Je, shamba lako lina ukubwa gani na linategemea mvua au umwagiliaji?"
                if lang == "sw"
                else "What is your farm size and is it rain-fed or irrigated?"
            )
        elif agent == "pest_disease_agent":
            matched_syms = primary_result.data.get("matched_symptoms") or []
            if not decision.extracted_crops:
                score -= 0.2
                followups.append(
                    "Ni zao gani limeathirika na tatizo hili?"
                    if lang == "sw"
                    else "Which crop is showing these symptoms?"
                )
            if not matched_syms:
                score -= 0.25
                followups.append(
                    "Unaona dalili zipi hasa (madoa meusi, majani kujikunja, matundu, au kunyauka) na zimekuwepo kwa siku ngapi?"
                    if lang == "sw"
                    else "What exact symptoms do you see (spots, curling, holes, or wilting) and how long have they been present?"
                )
        elif agent == "dairy_poultry_agent":
            species = primary_result.data.get("species") or []
            sym_matches = primary_result.data.get("symptom_matches") or []
            if len(species) > 1:
                score -= 0.25
                followups.append(
                    "Je, unahitaji ushauri kuhusu ng'ombe wa maziwa au kuku (wa mayai, nyama, au kienyeji)?"
                    if lang == "sw"
                    else "Are you asking about dairy cattle or poultry (layers, broilers, or kienyeji)?"
                )
            if not sym_matches and any(w in query.lower() for w in ("sick", "disease", "umwa", "ugonjwa", "dying", "kufa")):
                score -= 0.25
                followups.append(
                    "Eleza dalili unazoona (homa, kuhara, kiwele kuvimba, kukohoa, au kupungua kwa maziwa/mayai)."
                    if lang == "sw"
                    else "What specific symptoms are visible (fever, diarrhea, swollen udder, coughing, or drop in milk/eggs)?"
                )
        elif agent == "market_intel_agent" and not decision.extracted_crops:
            score -= 0.25
            followups.append(
                "Unataka kujua bei ya soko la zao gani na katika mji upi?"
                if lang == "sw"
                else "Which crop's market price would you like to check, and in which town?"
            )
        elif agent == "soil_irrigation_agent" and not decision.extracted_crops:
            score -= 0.2
            followups.append(
                "Ni zao gani unapanda na aina ya udongo wako ni upi (mfinyanzi, tifutifu, au mchanga)?"
                if lang == "sw"
                else "Which crop are you growing and what is your soil type (clay, loam, or sandy)?"
            )

        # Helpful refinement follow-up when query is clear enough but can be personalized further
        if not followups and agent in ("advisory_agent", "crop_intel_agent") and len(decision.extracted_crops) >= 1:
            followups.append(
                "Je, ungependa ratiba ya mbolea na udhibiti wa wadudu kwa mazao haya?"
                if lang == "sw"
                else "Would you like a pest-control and fertilizer top-dressing schedule for these crops?"
            )

        # Some agents explicitly ask for required input and return no result data.
        # Keep those turns open so the reply is routed with the original request.
        if not primary_result.data and "?" in primary_result.answer:
            score = min(score, 0.5)
            if not followups:
                question = primary_result.answer.split("?", 1)[0].strip() + "?"
                if question != "?":
                    followups.append(question)

        clarity_score = round(max(0.1, min(1.0, score)), 2)
        needs_clarification = clarity_score < 0.65
        return clarity_score, needs_clarification, followups[:3]

    def handle_query(self, farmer_query: FarmerQuery) -> OrchestratorResponse:
        runtime_cfg = get_runtime_config()
        raw_query = farmer_query.query.strip()
        if farmer_query.previous_query and raw_query:
            combined_input = f"{farmer_query.previous_query.strip()} — {raw_query}"
        else:
            combined_input = raw_query
        effective_query = combined_input or (
            "Identify uploaded plant image" if farmer_query.image_base64 else ""
        )
        normalized = farmer_query.model_copy(update={"query": effective_query})
        decision = self.route(normalized)

        if normalized.lat is not None and normalized.lon is not None:
            lat = round(float(normalized.lat), 4)
            lon = round(float(normalized.lon), 4)
            loc_label = decision.extracted_location or str(runtime_cfg["location"])
        elif decision.extracted_location:
            geo = self.apis.geocode_location(decision.extracted_location)
            lat, lon, loc_label = round(float(geo["lat"]), 4), round(float(geo["lon"]), 4), geo["label"]
        else:
            lat = round(float(runtime_cfg["lat"]), 4)
            lon = round(float(runtime_cfg["lon"]), 4)
            loc_label = str(runtime_cfg["location"])

        ctx = AgentContext(
            query=effective_query,
            language=decision.detected_language,
            location=loc_label,
            lat=lat,
            lon=lon,
            currency=(normalized.currency or str(runtime_cfg["currency"])).upper(),
            crop=decision.extracted_crop,
            crops=decision.extracted_crops,
            matched_keywords=decision.matched_keywords,
            image_base64=normalized.image_base64,
            image_filename=normalized.image_filename,
            image_stats=normalized.image_stats,
        )

        primary_agent = self.agents[decision.selected_agent]
        primary_result = primary_agent.handle(ctx)

        secondary_results: list[AgentResult] = []
        combined_answer = primary_result.answer
        for sec_name in decision.secondary_agents:
            sec_res = self.agents[sec_name].handle(ctx)
            secondary_results.append(sec_res)
            divider = (
                "\n\n---\n**Taarifa ya Ziada ({0}):**\n"
                if ctx.language == "sw"
                else "\n\n---\n**Supporting Context ({0}):**\n"
            )
            combined_answer += divider.format(sec_name) + sec_res.answer

        farm_type = str(runtime_cfg.get("farm_type") or "").strip()
        custom_ctx = str(runtime_cfg.get("custom_prompt_context") or "").strip()
        profile_bits = [b for b in [farm_type, custom_ctx] if b]
        if profile_bits:
            joined_profile = " — ".join(profile_bits)
            note_prefix = "Wasifu wa Shamba" if ctx.language == "sw" else "Farm Profile"
            combined_answer += f"\n\n- **{note_prefix}:** {joined_profile}"
            llm_query = f"{effective_query} [Farm profile: {joined_profile}]"
        else:
            llm_query = effective_query

        llm_enhanced = False
        if normalized.use_llm_enhancement:
            combined_answer, llm_enhanced = optionally_enhance_answer(
                query=llm_query,
                draft_answer=combined_answer,
                language=ctx.language,
                agent_name=primary_agent.name,
            )

        clarity_score, needs_clarification, follow_ups = self._assess_clarity_and_followups(
            effective_query, decision, ctx, primary_result
        )

        return OrchestratorResponse(
            query=raw_query or effective_query,
            language=ctx.language,
            routing=decision,
            primary_result=primary_result,
            secondary_results=secondary_results,
            answer=combined_answer,
            llm_enhanced=llm_enhanced,
            clarity_score=clarity_score,
            needs_clarification=needs_clarification,
            follow_up_questions=follow_ups,
        )
