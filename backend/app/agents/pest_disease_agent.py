from __future__ import annotations

from typing import Any, Optional

from app.agents.base import BaseAgent
from app.language import crop_display_name
from app.models import AgentContext, AgentResult
from app.symptoms import recognize_symptoms

PEST_DISEASE_KB: list[dict[str, Any]] = [
    {
        "key": "fall_armyworm",
        "scientific": "Spodoptera frugiperda",
        "wiki": "Fall armyworm",
        "triggers": ["armyworm", "viwavi", "holes", "matundu", "funza", "sawdust", "whorl", "worm"],
        "crops": {"maize", "sorghum"},
        "name_en": "Fall Armyworm (Spodoptera frugiperda)",
        "name_sw": "Viwavi Jeshi (Spodoptera frugiperda)",
        "ipm_en": "Scout whorls early morning; crush egg masses; apply Bacillus thuringiensis (Bt) or neem extract (Azadirachtin); if >20% whorl damage use Emamectin benzoate per label.",
        "ipm_sw": "Kagua shina la kati asubuhi; ponda mayai; nyunyizia Bacillus thuringiensis (Bt) au mafuta ya mwarobaini; kama mashambulizi ni >20% tumia Emamectin benzoate kwa kipimo sahihi.",
    },
    {
        "key": "late_blight",
        "scientific": "Phytophthora infestans",
        "wiki": "Phytophthora infestans",
        "triggers": ["blight", "ukungu", "dark spots", "madoa meusi", "rotting", "kuoza", "brown", "humidity"],
        "crops": {"tomatoes", "potatoes"},
        "name_en": "Late Blight (Phytophthora infestans)",
        "name_sw": "Ugonjwa wa Ukungu (Late Blight)",
        "ipm_en": "Remove infected lower leaves; stake tomatoes & avoid overhead irrigation at dusk; apply protective Copper/Mancozeb before rain or systemic Ridomil/Metalaxyl if spreading.",
        "ipm_sw": "Ondoa majani yaliyoathirika; weka miti ya kutegemeza nyanya na epuka kumwagilia jioni juu ya majani; nyunyizia dawa ya shaba/Mancozeb kabla ya mvua au Ridomil.",
    },
    {
        "key": "aphids",
        "scientific": "Aphis fabae",
        "wiki": "Aphid",
        "triggers": ["aphid", "aphids", "vidukari", "wadudu wadogo", "curling", "kujikunja", "sticky", "honeydew"],
        "crops": {"beans", "cabbage", "kale", "tomatoes"},
        "name_en": "Aphids & Sap Suckers",
        "name_sw": "Vidukari (Aphids)",
        "ipm_en": "Encourage ladybird predators; spray soapy water/neem solution under leaves; use yellow sticky traps; only use targeted Imidacloprid/Acetamiprid if severe.",
        "ipm_sw": "Hifadhi wadudu rafiki (ladybirds); nyunyizia maji ya sabuni laini au mwarobaini chini ya majani; tumia mitego ya njano.",
    },
    {
        "key": "grain_weevil",
        "scientific": "Sitophilus zeamais",
        "wiki": "Maize weevil",
        "triggers": ["weevil", "weevils", "dumuzi", "ghala", "stored", "powder", "unga", "holes in grain"],
        "crops": {"maize", "beans", "sorghum", "rice"},
        "name_en": "Maize/Grain Weevil (Sitophilus zeamais)",
        "name_sw": "Dumuzi wa Nafaka (Sitophilus zeamais)",
        "ipm_en": "Dry grain below 13% moisture; store in triple-layer hermetic (PICS) bags; clean store thoroughly between seasons.",
        "ipm_sw": "Kausha nafaka chini ya unyevu wa 13%; hifadhi kwenye mifuko ya PICS isiyoingiza hewa; safisha ghala kabla ya kuweka mavuno mapya.",
    },
]


class PestDiseaseAgent(BaseAgent):
    name = "pest_disease_agent"
    description_en = "Symptom triage, GBIF taxonomic ID, weather-driven fungal outbreak risk, and 3-tier IPM control."
    description_sw = "Utambuzi wa wadudu na magonjwa ya mazao, hatari ya ukungu kutokana na unyevu, na mbinu bora za udhibiti (IPM)."

    def _match_issue(self, query: str, crop: str) -> Optional[dict[str, Any]]:
        lower = query.lower()
        best = None
        best_score = -1
        for entry in PEST_DISEASE_KB:
            trigger_matches = sum(2 for trig in entry["triggers"] if trig in lower)
            score = trigger_matches
            if crop in entry["crops"]:
                score += 1
            if score > best_score:
                best_score = score
                best = entry
        return best if best_score > 1 else None

    def handle(self, ctx: AgentContext) -> AgentResult:
        crop = ctx.crop
        if not crop:
            symptom_matches = recognize_symptoms(ctx.query, domain="crop")
            answer = (
                "Which crop is affected? I can assess the symptoms more accurately with the crop name."
                if ctx.language == "en"
                else "Ni zao gani limeathirika? Nitaweza kutathmini dalili kwa usahihi zaidi nikijua jina la zao."
            )
            return AgentResult(
                agent_name=self.name,
                language=ctx.language,
                answer=answer,
                data={
                    "matched_symptoms": symptom_matches[0]["matched_symptoms"] if symptom_matches else [],
                },
            )

        symptom_matches = recognize_symptoms(ctx.query, domain="crop", subject=crop)
        if symptom_matches:
            top = symptom_matches[0]
            issue = {
                "key": top["key"],
                "scientific": top["scientific"],
                "wiki": top["wiki"],
                "name_en": top["name_en"],
                "name_sw": top["name_sw"],
                "ipm_en": top["treatment_en"],
                "ipm_sw": top["treatment_sw"],
                "matched_symptoms": top["matched_symptoms"],
                "confidence": top["confidence"],
            }
        else:
            matched_kb = self._match_issue(ctx.query, crop)
            if matched_kb is None:
                answer = (
                    "What symptoms do you see, and how long have they been present?"
                    if ctx.language == "en"
                    else "Unaona dalili zipi, na zimekuwepo kwa muda gani?"
                )
                return AgentResult(
                    agent_name=self.name,
                    language=ctx.language,
                    answer=answer,
                    data={"matched_symptoms": []},
                )
            issue = {**matched_kb, "matched_symptoms": [], "confidence": 0.55}
        crop_label = crop_display_name(crop, ctx.language)

        gbif = self.apis.get_gbif_species(issue["scientific"])
        wiki = self.apis.get_wikipedia_summary(issue["wiki"], lang="en")
        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)

        rh = float(weather["current"].get("relative_humidity_2m", 65))
        rain_3d = round(sum((weather["daily"].get("precipitation_sum") or [0, 0, 0])[:3]), 1)
        fungal_risk = "HIGH" if (rh >= 75 or rain_3d >= 15.0) else ("MEDIUM" if rh >= 62 else "LOW")

        alerts: list[str] = []
        if fungal_risk == "HIGH":
            alerts.append(
                f"Hatari KUU ya magonjwa ya ukungu: Unyevu ni {rh}% na mvua ya siku 3 ni {rain_3d} mm."
                if ctx.language == "sw"
                else f"HIGH fungal outbreak risk: Ambient RH is {rh}% with {rain_3d} mm rain forecast over 3 days."
            )

        wiki_snippet = (wiki.get("extract") or "")[:200].strip()
        sym_list = ", ".join(issue.get("matched_symptoms") or [])
        alt_names = [
            (m["name_sw"] if ctx.language == "sw" else m["name_en"])
            for m in symptom_matches[1:3]
        ]

        if ctx.language == "sw":
            answer = (
                f"**Utambuzi wa Wadudu na Magonjwa ({crop_label}) — {ctx.location}**\n"
                f"- **Tatizo Linaloshukiwa:** {issue['name_sw']} *(Familia GBIF: {gbif.get('family', 'N/A')})*.\n"
                + (f"- **Dalili Zilizotambuliwa:** {sym_list} (Uhakika ~{int(issue['confidence'] * 100)}%).\n" if sym_list else "")
                + (f"- **Uwezekano Mwingine:** {', '.join(alt_names)}.\n" if alt_names else "")
                + f"- **Hatari ya Ukungu Kutokana na Hewa:** {fungal_risk} (Unyevu {rh}%, Mvua 3d: {rain_3d} mm).\n"
                f"- **Udhibiti wa Hatua kwa Hatua (IPM):** {issue['ipm_sw']}\n"
                f"- **Usalama:** Vaa vifaa kinga (PPE) unapotumia viuatilifu na zingatia siku za kusubiri kabla ya kuvuna (PHI)."
            )
            if wiki_snippet:
                answer += f"\n- **Maelezo ya Ziada:** {wiki_snippet}..."
            recs = [
                "Kagua shamba lako mara mbili kwa wiki ili kugundua dalili mapema.",
                "Anza na mbinu za kibiolojia (mwarobaini/Bt) kabla ya kutumia kemikali kali.",
            ]
        else:
            answer = (
                f"**Pest & Disease Triage ({crop_label}) — {ctx.location}**\n"
                f"- **Probable Issue:** {issue['name_en']} *(GBIF Family: {gbif.get('family', 'N/A')})*.\n"
                + (f"- **Recognized Symptoms:** {sym_list} (~{int(issue['confidence'] * 100)}% symptom match).\n" if sym_list else "")
                + (f"- **Differential Possibilities:** {', '.join(alt_names)}.\n" if alt_names else "")
                + f"- **Weather Disease Pressure:** {fungal_risk} (RH {rh}%, 3-day Rain {rain_3d} mm).\n"
                f"- **Recommended IPM Action:** {issue['ipm_en']}\n"
                f"- **Safety:** Wear PPE when spraying and strictly observe Pre-Harvest Interval (PHI) on chemical labels."
            )
            if wiki_snippet:
                answer += f"\n- **Scientific Reference:** {wiki_snippet}..."
            recs = [
                "Scout 10-20 plants across a W-pattern twice weekly for early thresholds.",
                "Prioritize cultural & biological controls (Bt, neem, pruning) before synthetic pesticides.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer=answer,
            summary_points=[
                f"Probable: {issue['name_sw'] if ctx.language == 'sw' else issue['name_en']}",
                f"Disease pressure: {fungal_risk}",
            ] + ([f"Matched symptoms: {sym_list}"] if sym_list else []),
            recommendations=recs,
            alerts=alerts,
            apis_used=[gbif["api"], wiki["api"], weather["api"]],
            data={
                "issue": issue["key"],
                "scientific": issue["scientific"],
                "fungal_risk": fungal_risk,
                "matched_symptoms": issue.get("matched_symptoms", []),
                "symptom_matches": symptom_matches[:3],
                "gbif": gbif,
            },
        )
