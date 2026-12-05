from __future__ import annotations

from typing import Any, Optional

from app.agents.base import BaseAgent
from app.models import AgentContext, AgentResult
from app.symptoms import recognize_symptoms

DAIRY_TERMS = {
    "dairy", "cow", "cows", "cattle", "milk", "milking", "calf", "calves",
    "heifer", "bull", "udder", "teat", "silage", "hay", "napier", "mastitis",
    "ecf", "fmd", "calving", "fresian", "friesian", "ayrshire", "jersey",
    "ng'ombe", "ngombe", "maziwa", "ndama", "kiwele", "kukamua", "malisho", "nyasi",
}

POULTRY_TERMS = {
    "poultry", "chicken", "chickens", "hen", "hens", "broiler", "broilers",
    "layer", "layers", "chick", "chicks", "egg", "eggs", "kienyeji", "kuroiler",
    "coop", "brooder", "brooding", "mash", "newcastle", "coccidiosis", "coryza",
    "kuku", "mayai", "vifaranga", "banda la kuku", "mtetea", "jogoo", "mdondo", "kideri",
}


class DairyPoultryAgent(BaseAgent):
    name = "dairy_poultry_agent"
    description_en = (
        "Dairy cattle & poultry management: rearing, housing, feeding rations, "
        "vaccination schedules, and symptom-based disease triage."
    )
    description_sw = (
        "Usimamizi wa ng'ombe wa maziwa na kuku: ufugaji, mabanda, lishe, "
        "ratiba ya chanjo, na utambuzi wa magonjwa kupitia dalili."
    )

    @staticmethod
    def _detect_species(query: str) -> list[str]:
        lower = query.lower()
        has_dairy = any(term in lower for term in DAIRY_TERMS)
        has_poultry = any(term in lower for term in POULTRY_TERMS)
        if has_dairy and has_poultry:
            return ["dairy", "poultry"]
        if has_poultry:
            return ["poultry"]
        if has_dairy:
            return ["dairy"]
        return ["dairy", "poultry"]

    def _build_dairy_rearing(self, lang: str, location: str, temp_c: float) -> str:
        heat_note_en = (
            f"Current temp {temp_c}°C: provide shade and cool drinking water to prevent heat stress."
            if temp_c >= 28.0
            else f"Current temp {temp_c}°C: favorable comfort zone for dairy cows."
        )
        heat_note_sw = (
            f"Joto la sasa {temp_c}°C: hakikisha kivuli na maji safi ya kutosha kuzuia msongo wa joto."
            if temp_c >= 28.0
            else f"Joto la sasa {temp_c}°C: hali nzuri kwa ng'ombe wa maziwa."
        )
        if lang == "sw":
            return (
                f"**Usimamizi na Ufugaji wa Ng'ombe wa Maziwa — {location}**\n"
                f"- **Banda (Zero-Grazing):** Weka sakafu isiyoteleza yenye mteremko wa mifereji, vyumba vya kupumzikia (cubicles) vyenye matandiko makavu (maranda/majani makavu), na hewa safi.\n"
                f"- **Lishe & Maji:** Lisha majani bora (Napier/Boma Rhodes/Silage) kilo 15-20 kavu kwa siku, Dairy Meal (kilo 1 kwa kila lita 2-3 za maziwa zaidi ya lita 5), mawe ya chumvi/madini, na maji safi lita 60-100/siku.\n"
                f"- **Usafi wa Kukamua:** Osha kiwele kwa maji ya uvuguvugu, kausha kwa taulo safi (moja kwa kila ng'ombe), pima kwa strip cup, na tumbukiza chuchu kwenye dawa baada ya kukamua.\n"
                f"- **Utunzaji wa Ndama & Uzazi:** Ndama anywe dang'a (colostrum) ndani ya saa 2 za kuzaliwa; tumia AI saa 12 baada ya joto kali kuonekana.\n"
                f"- **Hali ya Hewa:** {heat_note_sw}"
            )
        return (
            f"**Dairy Cattle Rearing & Management — {location}**\n"
            f"- **Housing (Zero-Grazing):** Provide non-slip sloped concrete floors, dry bedded cubicles (sawdust/straw), good ventilation, and separate calving/calf pens.\n"
            f"- **Feeding & Water:** Feed quality forage (Napier, Boma Rhodes hay, or maize silage at ~3% body weight DM), Dairy Meal (1 kg per 2-3 L milk above 5 L/day), dairy mineral licks, and 60-100 L clean water daily.\n"
            f"- **Milking Hygiene:** Wash udder with warm water, dry with individual clean cloth, strip-test for mastitis clots, and apply post-milking teat dip.\n"
            f"- **Calf Rearing & Breeding:** Feed colostrum within 2 hours of birth; wean at 10-12 weeks; breed via AI 12 hours after standing heat.\n"
            f"- **Weather Comfort:** {heat_note_en}"
        )

    def _build_poultry_rearing(self, lang: str, location: str, temp_c: float) -> str:
        brood_note_en = (
            f"Ambient temp is {temp_c}°C — maintain brooder at 32-35°C in Week 1 and step down 3°C weekly."
        )
        brood_note_sw = (
            f"Joto la nje ni {temp_c}°C — tunza joto la kitalu cha vifaranga (brooder) 32-35°C wiki ya 1 na punguza 3°C kila wiki."
        )
        if lang == "sw":
            return (
                f"**Usimamizi na Ufugaji wa Kuku (Layers / Broilers / Kienyeji) — {location}**\n"
                f"- **Banda & Nafasi:** Sakafu kavu yenye maranda (wood shavings) sentimita 7-10; kuku 8-10 wa nyama au 5-6 wa mayai kwa mita moja ya mraba; weka kidimbwi cha dawa mlangoni (footbath).\n"
                f"- **Joto la Vifaranga:** {brood_note_sw}\n"
                f"- **Lishe kwa Hatua:** Vifaranga (Chick/Starter Mash wiki 0-8), Kuku wanaokua (Growers Mash wiki 8-18), Kuku wa mayai (Layers Mash kuanzia wiki 18 + mwanga saa 16/siku); Broilers: Starter (wiki 0-3) kisha Finisher (wiki 4-6).\n"
                f"- **Ratiba ya Chanjo Muhimu:** Siku 1: Marek's (kutoka hatchery) | Siku 7 & 21: Mdondo/Newcastle (Lasota) | Siku 14 & 28: Gumboro | Wiki 6-8: Ndui ya Kuku (Fowl Pox)."
            )
        return (
            f"**Poultry Rearing & Management (Layers / Broilers / Kienyeji) — {location}**\n"
            f"- **Housing & Biosecurity:** Keep 7-10 cm dry wood-shaving litter; stock 8-10 broilers or 5-6 layers per m²; enforce a disinfectant footbath at the coop entrance and all-in/all-out batches.\n"
            f"- **Brooding Temperature:** {brood_note_en}\n"
            f"- **Stage Feeding:** Layers/Kienyeji: Chick Mash (wk 0-8) -> Growers Mash (wk 8-18) -> Layers Mash (wk 18+, 16 hrs light/day). Broilers: Starter (wk 0-3) -> Finisher (wk 4-6) with clean water ad lib.\n"
            f"- **Core Vaccination Schedule:** Day 1: Marek's (hatchery) | Day 7 & 21: Newcastle (Lasota/I-2) | Day 14 & 28: Gumboro (IBD) | Week 6-8: Fowl Pox (wing-web)."
        )

    def handle(self, ctx: AgentContext) -> AgentResult:
        species_list = self._detect_species(ctx.query)
        primary_species: Optional[str] = species_list[0] if len(species_list) == 1 else None
        symptom_matches = recognize_symptoms(ctx.query, domain="livestock", subject=primary_species)

        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)
        temp_c = float(weather["current"].get("temperature_2m", 22.0))

        sections: list[str] = []
        alerts: list[str] = []
        summary_points: list[str] = []
        apis_used: list[str] = [weather["api"]]

        if symptom_matches:
            top = symptom_matches[0]
            wiki = self.apis.get_wikipedia_summary(top["wiki"], lang="en")
            apis_used.append(wiki["api"])
            sym_str = ", ".join(top["matched_symptoms"])
            alt_names = [
                (m["name_sw"] if ctx.language == "sw" else m["name_en"])
                for m in symptom_matches[1:3]
            ]

            if top["urgency"] == "HIGH":
                alerts.append(
                    f"TAHADHARI YA HARAKA ({top['name_sw']}): Dalili zilizotambuliwa ({sym_str}) zinahitaji uangalizi wa haraka wa daktari wa mifugo."
                    if ctx.language == "sw"
                    else f"URGENT VET ALERT ({top['name_en']}): Recognized symptoms ({sym_str}) require prompt veterinary attention and isolation."
                )

            if ctx.language == "sw":
                diag_sec = (
                    f"**Utambuzi wa Dalili za Magonjwa ya Mifugo — {ctx.location}**\n"
                    f"- **Ugonjwa Unaoshukiwa:** {top['name_sw']} *(Uhakika ~{int(top['confidence'] * 100)}%)*.\n"
                    f"- **Dalili Zilizotambuliwa:** {sym_str}.\n"
                    + (f"- **Uwezekano Mwingine:** {', '.join(alt_names)}.\n" if alt_names else "")
                    + f"- **Hatua za Tiba & Udhibiti:** {top['treatment_sw']}"
                )
            else:
                diag_sec = (
                    f"**Livestock Symptom Triage & Disease Advisory — {ctx.location}**\n"
                    f"- **Suspected Condition:** {top['name_en']} *(~{int(top['confidence'] * 100)}% symptom match)*.\n"
                    f"- **Recognized Symptoms:** {sym_str}.\n"
                    + (f"- **Differential Possibilities:** {', '.join(alt_names)}.\n" if alt_names else "")
                    + f"- **Recommended Action & Treatment:** {top['treatment_en']}"
                )
            sections.append(diag_sec)
            summary_points.append(f"Suspected: {top['name_sw'] if ctx.language == 'sw' else top['name_en']}")
            summary_points.append(f"Symptoms: {sym_str}")

        # Always include relevant rearing/management guidance if asked or as supporting care
        lower = ctx.query.lower()
        rearing_requested = not symptom_matches or any(
            w in lower
            for w in (
                "rear", "rearing", "manage", "management", "feed", "feeding", "house", "housing",
                "breed", "vaccin", "brood", "ration", "milk", "egg", "ufugaji", "lishe", "banda", "chanjo",
            )
        )
        if rearing_requested:
            if "dairy" in species_list:
                sections.append(self._build_dairy_rearing(ctx.language, ctx.location, temp_c))
                summary_points.append("Dairy management & nutrition covered")
            if "poultry" in species_list:
                sections.append(self._build_poultry_rearing(ctx.language, ctx.location, temp_c))
                summary_points.append("Poultry housing, feed & vaccination covered")

        if ctx.language == "sw":
            recs = [
                "Weka daftari la chanjo, dawa za minyoo, na uzalishaji wa maziwa/mayai kila siku.",
                "Tenga mnyama au kuku yeyote anayeonyesha dalili za ugonjwa na wasiliana na daktari wa mifugo.",
            ]
        else:
            recs = [
                "Maintain daily records of milk/egg output, feed intake, deworming, and vaccinations.",
                "Isolate any animal or bird showing early lethargy, diarrhea, or respiratory signs and consult a vet.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer="\n\n".join(sections),
            summary_points=summary_points,
            recommendations=recs,
            alerts=alerts,
            apis_used=apis_used,
            data={
                "species": species_list,
                "symptom_matches": symptom_matches[:3],
                "temp_c": temp_c,
            },
        )
