from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.language import crop_display_name
from app.models import AgentContext, AgentResult

CROP_PROFILES: dict[str, dict[str, Any]] = {
    "maize": {
        "scientific": "Zea mays", "wiki_en": "Maize", "wiki_sw": "Mahindi",
        "temp_min": 18.0, "temp_max": 30.0, "rain_season_mm": "500-800 mm",
        "altitude_m": "0-2,400 m", "maturity_days": "90-150 days", "ph_range": "5.5-7.0",
        "varieties": "H614D, H6213, DK8031, DH04, Katumani (dryland)",
        "yield_acre": "18-30 bags (90 kg) / acre",
    },
    "beans": {
        "scientific": "Phaseolus vulgaris", "wiki_en": "Phaseolus vulgaris", "wiki_sw": "Maharage",
        "temp_min": 16.0, "temp_max": 26.0, "rain_season_mm": "350-500 mm",
        "altitude_m": "600-2,100 m", "maturity_days": "75-95 days", "ph_range": "6.0-7.0",
        "varieties": "Rosecoco GLP2, Mwitemania, Nyota, KK8, Wairimu",
        "yield_acre": "6-10 bags (90 kg) / acre",
    },
    "tomatoes": {
        "scientific": "Solanum lycopersicum", "wiki_en": "Tomato", "wiki_sw": "Nyanya",
        "temp_min": 18.0, "temp_max": 28.0, "rain_season_mm": "400-600 mm",
        "altitude_m": "0-2,000 m", "maturity_days": "70-90 days after transplanting", "ph_range": "6.0-6.8",
        "varieties": "Rio Grande, Anna F1, Kilele F1, Rambo F1, Cal J",
        "yield_acre": "12-25 tonnes / acre",
    },
    "potatoes": {
        "scientific": "Solanum tuberosum", "wiki_en": "Potato", "wiki_sw": "Viazi mviringo",
        "temp_min": 14.0, "temp_max": 22.0, "rain_season_mm": "500-700 mm",
        "altitude_m": "1,400-2,800 m", "maturity_days": "90-115 days", "ph_range": "5.2-6.4",
        "varieties": "Shangi, Unica, Dutch Robijn, Markies, Destiny",
        "yield_acre": "8-14 tonnes / acre",
    },
    "sweet_potatoes": {
        "scientific": "Ipomoea batatas", "wiki_en": "Sweet potato", "wiki_sw": "Kiazi kitamu",
        "temp_min": 20.0, "temp_max": 30.0, "rain_season_mm": "500-750 mm",
        "altitude_m": "0-2,100 m", "maturity_days": "105-135 days", "ph_range": "5.5-6.5",
        "varieties": "SPK004 (Kakamega), Kabode, Vitaa, Bungoma",
        "yield_acre": "6-10 tonnes / acre",
    },
    "rice": {
        "scientific": "Oryza sativa", "wiki_en": "Rice", "wiki_sw": "Mpunga",
        "temp_min": 20.0, "temp_max": 34.0, "rain_season_mm": "1,000-1,500 mm",
        "altitude_m": "0-1,500 m", "maturity_days": "110-140 days", "ph_range": "5.5-6.8",
        "varieties": "Basmati 370, IR2793, Komboka, SARO 5, NERICA 4 (upland)",
        "yield_acre": "20-32 bags (75 kg) / acre",
    },
    "coffee": {
        "scientific": "Coffea arabica", "wiki_en": "Coffea arabica", "wiki_sw": "Kahawa",
        "temp_min": 15.0, "temp_max": 24.0, "rain_season_mm": "1,200-1,800 mm / year",
        "altitude_m": "1,300-2,100 m", "maturity_days": "3 years to first harvest", "ph_range": "5.2-6.2",
        "varieties": "SL28, SL34, Ruiru 11, Batian",
        "yield_acre": "800-1,500 kg clean coffee / acre",
    },
    "tea": {
        "scientific": "Camellia sinensis", "wiki_en": "Camellia sinensis", "wiki_sw": "Mchai",
        "temp_min": 14.0, "temp_max": 25.0, "rain_season_mm": "1,400-2,200 mm / year",
        "altitude_m": "1,500-2,400 m", "maturity_days": "3 years to plucking", "ph_range": "4.5-5.6",
        "varieties": "TRFK 6/8, TRFK 303/577, TRFK 31/8",
        "yield_acre": "3,000-5,000 kg green leaf / acre / year",
    },
    "sorghum": {
        "scientific": "Sorghum bicolor", "wiki_en": "Sorghum", "wiki_sw": "Mtama",
        "temp_min": 20.0, "temp_max": 34.0, "rain_season_mm": "300-550 mm",
        "altitude_m": "0-1,800 m", "maturity_days": "90-120 days", "ph_range": "5.5-7.5",
        "varieties": "Gadam, Serena, Seredo, KARI Mtama 1",
        "yield_acre": "10-18 bags (90 kg) / acre",
    },
    "millet": {
        "scientific": "Eleusine coracana", "wiki_en": "Finger millet", "wiki_sw": "Uwele",
        "temp_min": 19.0, "temp_max": 32.0, "rain_season_mm": "350-600 mm",
        "altitude_m": "0-2,200 m", "maturity_days": "95-120 days", "ph_range": "5.0-7.0",
        "varieties": "P224, U15, Snapping Green, Okhale-1",
        "yield_acre": "8-14 bags (90 kg) / acre",
    },
    "cassava": {
        "scientific": "Manihot esculenta", "wiki_en": "Cassava", "wiki_sw": "Muhogo",
        "temp_min": 22.0, "temp_max": 33.0, "rain_season_mm": "600-1,200 mm",
        "altitude_m": "0-1,500 m", "maturity_days": "8-12 months", "ph_range": "5.5-6.8",
        "varieties": "Tajirika, Siri, Karembo, NASE 14",
        "yield_acre": "10-18 tonnes fresh roots / acre",
    },
    "wheat": {
        "scientific": "Triticum aestivum", "wiki_en": "Wheat", "wiki_sw": "Ngano",
        "temp_min": 12.0, "temp_max": 23.0, "rain_season_mm": "450-650 mm",
        "altitude_m": "1,600-2,600 m", "maturity_days": "110-135 days", "ph_range": "6.0-7.0",
        "varieties": "Kenya Korongo, Robin, Eagle 10, Kwale",
        "yield_acre": "15-24 bags (90 kg) / acre",
    },
    "onions": {
        "scientific": "Allium cepa", "wiki_en": "Onion", "wiki_sw": "Kitunguu",
        "temp_min": 16.0, "temp_max": 27.0, "rain_season_mm": "350-550 mm",
        "altitude_m": "500-2,000 m", "maturity_days": "90-120 days post-transplant", "ph_range": "6.0-7.0",
        "varieties": "Red Creole, Red Pinoy F1, Jambar F1, Bombay Red",
        "yield_acre": "10-18 tonnes / acre",
    },
    "cabbage": {
        "scientific": "Brassica oleracea", "wiki_en": "Cabbage", "wiki_sw": "Kabichi",
        "temp_min": 15.0, "temp_max": 24.0, "rain_season_mm": "450-650 mm",
        "altitude_m": "800-2,400 m", "maturity_days": "75-100 days post-transplant", "ph_range": "6.0-6.8",
        "varieties": "Gloria F1, Copenhagen Market, Queen F1, Victoria F1",
        "yield_acre": "18-30 tonnes / acre",
    },
    "kale": {
        "scientific": "Brassica oleracea var. sabellica", "wiki_en": "Kale", "wiki_sw": "Sukuma wiki",
        "temp_min": 15.0, "temp_max": 26.0, "rain_season_mm": "400-600 mm",
        "altitude_m": "500-2,400 m", "maturity_days": "45-60 days (continuous picking)", "ph_range": "6.0-7.0",
        "varieties": "Thousand Headed, Collards Mfalme F1, Malkia F1",
        "yield_acre": "8-14 tonnes / acre",
    },
    "carrots": {
        "scientific": "Daucus carota", "wiki_en": "Carrot", "wiki_sw": "Karoti",
        "temp_min": 15.0, "temp_max": 24.0, "rain_season_mm": "400-550 mm",
        "altitude_m": "1,000-2,400 m", "maturity_days": "75-95 days", "ph_range": "6.0-6.8",
        "varieties": "Nantes, Chantenay, Super Kuroda",
        "yield_acre": "8-14 tonnes / acre",
    },
    "peppers": {
        "scientific": "Capsicum annuum", "wiki_en": "Bell pepper", "wiki_sw": "Pilipili hoho",
        "temp_min": 18.0, "temp_max": 28.0, "rain_season_mm": "450-650 mm",
        "altitude_m": "0-1,900 m", "maturity_days": "70-85 days post-transplant", "ph_range": "6.0-6.8",
        "varieties": "California Wonder, Yolo Wonder, Commandant F1",
        "yield_acre": "8-15 tonnes / acre",
    },
    "cowpeas": {
        "scientific": "Vigna unguiculata", "wiki_en": "Cowpea", "wiki_sw": "Kunde",
        "temp_min": 21.0, "temp_max": 34.0, "rain_season_mm": "300-500 mm",
        "altitude_m": "0-1,600 m", "maturity_days": "60-85 days", "ph_range": "5.5-7.0",
        "varieties": "K80, M66, KVU 27-1, Kundu Mboga",
        "yield_acre": "5-9 bags (90 kg) / acre",
    },
    "green_grams": {
        "scientific": "Vigna radiata", "wiki_en": "Mung bean", "wiki_sw": "Ndengu",
        "temp_min": 22.0, "temp_max": 35.0, "rain_season_mm": "300-450 mm",
        "altitude_m": "0-1,500 m", "maturity_days": "65-80 days", "ph_range": "6.0-7.5",
        "varieties": "N26 (Nylon), KS20 (Uncle), Biashara, Tosha",
        "yield_acre": "5-8 bags (90 kg) / acre",
    },
    "groundnuts": {
        "scientific": "Arachis hypogaea", "wiki_en": "Peanut", "wiki_sw": "Karanga",
        "temp_min": 22.0, "temp_max": 32.0, "rain_season_mm": "450-650 mm",
        "altitude_m": "0-1,500 m", "maturity_days": "95-120 days", "ph_range": "5.8-6.8",
        "varieties": "Red Valencia, CG7, Manipinta, Homa Bay",
        "yield_acre": "6-10 bags (unshelled) / acre",
    },
    "avocado": {
        "scientific": "Persea americana", "wiki_en": "Avocado", "wiki_sw": "Parachichi",
        "temp_min": 16.0, "temp_max": 26.0, "rain_season_mm": "1,000-1,600 mm / year",
        "altitude_m": "1,000-2,200 m", "maturity_days": "3-4 years (grafted)", "ph_range": "5.5-6.5",
        "varieties": "Hass (export), Fuerte, Pinkerton",
        "yield_acre": "6-10 tonnes / acre (mature orchard)",
    },
    "bananas": {
        "scientific": "Musa acuminata", "wiki_en": "Banana", "wiki_sw": "Ndizi",
        "temp_min": 20.0, "temp_max": 32.0, "rain_season_mm": "1,200-1,800 mm / year",
        "altitude_m": "0-1,800 m", "maturity_days": "10-14 months", "ph_range": "5.5-6.8",
        "varieties": "Williams, Grand Nain, FHIA-17, Kampala, Ng'ombe",
        "yield_acre": "15-25 tonnes / acre",
    },
    "mangoes": {
        "scientific": "Mangifera indica", "wiki_en": "Mango", "wiki_sw": "Embe",
        "temp_min": 22.0, "temp_max": 35.0, "rain_season_mm": "600-1,200 mm / year",
        "altitude_m": "0-1,400 m", "maturity_days": "3-4 years (grafted)", "ph_range": "5.5-7.2",
        "varieties": "Apple Mango, Ngowe, Kent, Tommy Atkins, Van Dyke",
        "yield_acre": "8-14 tonnes / acre (mature)",
    },
    "sunflower": {
        "scientific": "Helianthus annuus", "wiki_en": "Common sunflower", "wiki_sw": "Alizeti",
        "temp_min": 18.0, "temp_max": 30.0, "rain_season_mm": "400-650 mm",
        "altitude_m": "500-2,100 m", "maturity_days": "95-115 days", "ph_range": "6.0-7.5",
        "varieties": "Kenya Fedha, Kenya Shaba, H8998, Record",
        "yield_acre": "8-14 bags (70 kg) / acre",
    },
}


class CropIntelAgent(BaseAgent):
    name = "crop_intel_agent"
    description_en = "Crop biology, 24+ East African & global crop profiles, climate suitability, varieties, and yield benchmarks."
    description_sw = "Taarifa za kisayansi kwa mazao 24+, mbegu bora, mwinuko, kustawi kulingana na hali ya hewa, na mavuno."

    def _profile_for(self, crop: str) -> dict[str, Any]:
        return CROP_PROFILES.get(crop) or {
            "scientific": crop.replace("_", " ").title(),
            "wiki_en": crop.replace("_", " ").title(),
            "wiki_sw": crop_display_name(crop, "sw"),
            "temp_min": 18.0,
            "temp_max": 28.0,
            "rain_season_mm": "450-800 mm",
            "altitude_m": "500-2,000 m",
            "maturity_days": "80-120 days",
            "ph_range": "5.8-6.8",
            "varieties": "Certified local agro-dealer varieties",
            "yield_acre": "Consult local extension baseline",
        }

    def handle(self, ctx: AgentContext) -> AgentResult:
        crops = ctx.crops or ([ctx.crop] if ctx.crop else [])
        if not crops:
            answer = (
                "Which crop would you like information about? I can then check its climate fit, varieties, and yield profile."
                if ctx.language == "en"
                else "Ungependa taarifa kuhusu zao gani? Nikijua, nitaangalia hali ya hewa inayolifaa, aina za mbegu na mavuno."
            )
            return AgentResult(
                agent_name=self.name,
                language=ctx.language,
                answer=answer,
            )

        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)
        nasa = self.apis.get_nasa_power_agro(ctx.lat, ctx.lon)
        cur_temp = float(weather["current"].get("temperature_2m", 22.0))

        sections: list[str] = []
        summary_points: list[str] = []
        apis_used: list[str] = [weather["api"], nasa["api"]]
        first_profile = self._profile_for(crops[0])
        first_gbif: dict[str, Any] = {}

        for idx, crop in enumerate(crops):
            profile = self._profile_for(crop)
            crop_label = crop_display_name(crop, ctx.language)
            gbif = self.apis.get_gbif_species(profile["scientific"])
            wiki = (
                self.apis.get_wikipedia_summary(
                    profile["wiki_sw"] if ctx.language == "sw" else profile["wiki_en"],
                    lang=ctx.language,
                )
                if idx == 0
                else {}
            )
            if idx == 0:
                first_gbif = gbif
                for a in (gbif["api"], wiki["api"]):
                    if a not in apis_used:
                        apis_used.append(a)

            tmin, tmax = profile["temp_min"], profile["temp_max"]
            if tmin <= cur_temp <= tmax:
                suitability_en = f"SUITABLE ({cur_temp}°C is within optimal {tmin}-{tmax}°C)"
                suitability_sw = f"INAFAA ({cur_temp}°C iko ndani ya kiwango bora cha {tmin}-{tmax}°C)"
            elif cur_temp < tmin:
                suitability_en = f"COOLER THAN OPTIMAL ({cur_temp}°C vs {tmin}-{tmax}°C)"
                suitability_sw = f"BARIDI KIDOGO ({cur_temp}°C ikilinganishwa na {tmin}-{tmax}°C)"
            else:
                suitability_en = f"WARMER THAN OPTIMAL ({cur_temp}°C vs {tmin}-{tmax}°C)"
                suitability_sw = f"JOTO KIDOGO ({cur_temp}°C ikilinganishwa na {tmin}-{tmax}°C)"

            wiki_snippet = (wiki.get("extract") or "")[:260].strip()
            if ctx.language == "sw":
                sec = (
                    f"**Ujasusi wa Zao: {crop_label} ({gbif.get('scientific_name', profile['scientific'])}) — {ctx.location}**\n"
                    f"- **Kustawi kwa sasa:** {suitability_sw}.\n"
                    f"- **Familia (GBIF):** {gbif.get('family', 'N/A')} | **Mwinuko:** {profile['altitude_m']} | **pH Bora:** {profile['ph_range']}.\n"
                    f"- **Muda wa kukomaa:** {profile['maturity_days']} | **Mahitaji ya mvua:** {profile['rain_season_mm']}.\n"
                    f"- **Mbegu/Aina bora:** {profile['varieties']}.\n"
                    f"- **Mavuno tarajiwa:** {profile['yield_acre']}."
                )
                if idx == 0:
                    sec += f"\n- **Hali ya NASA POWER (siku 7):** Joto wastani {nasa.get('avg_temp_c')}°C, Mionzi ya jua {nasa.get('avg_solar_kwh_m2_day')} kWh/m²/siku, Mvua {nasa.get('recent_7d_rain_mm')} mm."
                if wiki_snippet:
                    sec += f"\n- **Muhtasari (Wikipedia):** {wiki_snippet}..."
            else:
                sec = (
                    f"**Crop Intelligence: {crop_label} ({gbif.get('scientific_name', profile['scientific'])}) — {ctx.location}**\n"
                    f"- **Current Climate Fit:** {suitability_en}.\n"
                    f"- **Taxonomy (GBIF):** Family {gbif.get('family', 'N/A')} | **Altitude:** {profile['altitude_m']} | **Optimal Soil pH:** {profile['ph_range']}.\n"
                    f"- **Maturity Window:** {profile['maturity_days']} | **Seasonal Rainfall:** {profile['rain_season_mm']}.\n"
                    f"- **Recommended Varieties:** {profile['varieties']}.\n"
                    f"- **Expected Yield:** {profile['yield_acre']}."
                )
                if idx == 0:
                    sec += f"\n- **NASA POWER Agro-7d:** Avg Temp {nasa.get('avg_temp_c')}°C, Solar {nasa.get('avg_solar_kwh_m2_day')} kWh/m²/day, Recent Rain {nasa.get('recent_7d_rain_mm')} mm."
                if wiki_snippet:
                    sec += f"\n- **Reference Summary (Wikipedia):** {wiki_snippet}..."
            sections.append(sec)
            summary_points.append(f"{crop_label}: {suitability_sw if ctx.language == 'sw' else suitability_en}")

        if ctx.language == "sw":
            recs = [
                f"Chagua mbegu zilizoidhinishwa kama {first_profile['varieties'].split(',')[0].strip()} kulingana na mwinuko wa {ctx.location}.",
                f"Hakikisha pH ya udongo iko kati ya {first_profile['ph_range']} kabla ya kupanda.",
            ]
        else:
            recs = [
                f"Select certified seed such as {first_profile['varieties'].split(',')[0].strip()} matched to {ctx.location}'s altitude.",
                f"Verify soil pH stays within {first_profile['ph_range']} for peak nutrient uptake.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer="\n\n".join(sections),
            summary_points=summary_points,
            recommendations=recs,
            apis_used=apis_used,
            data={"crop": crops[0], "crops": crops, "profile": first_profile, "gbif": first_gbif, "nasa_power": nasa, "current_weather": weather["current"]},
        )
