from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.language import crop_display_name
from app.models import AgentContext, AgentResult

GAP_GUIDE: dict[str, dict[str, Any]] = {
    "maize": {
        "spacing": "75 cm x 25-30 cm (1 seed/hole, ~21,300 plants/acre)",
        "seed_rate": "10 kg / acre",
        "depth_method": "3-5 cm deep at onset of steady rains (dry-plant 1 week early only in reliable zones)",
        "basal": "DAP or NPK 23:23:0 (50 kg/acre) + 4-6 tons/acre well-rotted manure",
        "topdress": "CAN (50 kg/acre) at knee-high (3-4 weeks) when soil is moist",
        "intercrop": "Intercrop with bush beans, cowpeas, or desmodium (push-pull)",
        "harvest_en": "Harvest when husks dry and black layer forms at kernel base (~18-20% moisture), then dry to <=13%.",
        "harvest_sw": "Vuna maganda yanapokauka na doa jeusi likionekana chini ya punje, kisha kausha hadi unyevu <=13%.",
    },
    "beans": {
        "spacing": "45-50 cm x 15-20 cm (1-2 seeds/hole)",
        "seed_rate": "20-25 kg / acre",
        "depth_method": "3-4 cm deep in well-drained loam; avoid waterlogged furrows",
        "basal": "DAP or TSP (35-50 kg/acre) or Rhizobium inoculant + manure",
        "topdress": "Usually not needed; apply foliar micronutrient feed at flowering if pale",
        "intercrop": "Ideal intercrop with maize, sorghum, or young orchard trees",
        "harvest_en": "Harvest when 80-90% of pods turn yellow-brown before shattering; dry to 12-13% moisture.",
        "harvest_sw": "Vuna asilimia 80-90 ya maganda yanapokuwa ya njano-kahawia kabla hayajapasuka; kausha hadi 12-13%.",
    },
    "tomatoes": {
        "spacing": "60 cm x 45 cm (transplanted after 3-4 weeks in raised nursery)",
        "seed_rate": "50-70 g / acre (nursery raised beds)",
        "depth_method": "Sow 1 cm in nursery; transplant evening/cloudy day up to first true leaves",
        "basal": "Compost (8-10 tons/acre) + DAP/TSP (60 kg/acre) at transplanting",
        "topdress": "CAN at 3 weeks, then NPK 17:17:17 + Calcium Nitrate at flowering/fruiting to prevent blossom-end rot",
        "intercrop": "Rotate away from potatoes/peppers (Solanaceae) for 2-3 seasons; plant marigolds at borders",
        "harvest_en": "Pick at breaker/pink stage for distant markets; keep crates in shade.",
        "harvest_sw": "Chuma zikianza kubadilika rangi (pink) kwa soko la mbali; hifadhi kwenye kreti kivulini.",
    },
    "potatoes": {
        "spacing": "75 cm x 30 cm, ridging/earthing up to 25 cm height",
        "seed_rate": "800-1,000 kg certified sprouted seed tubers / acre",
        "depth_method": "Plant sprouted tubers 8-10 cm deep with sprouts facing upward",
        "basal": "NPK 17:17:17 or DAP (100-150 kg/acre) placed beside tubers (not touching)",
        "topdress": "Earthing up (kuinua matuta) at 3-4 weeks + CAN (50 kg/acre) before canopy closure",
        "intercrop": "Rotate with maize, wheat, or brassicas every 3 seasons to prevent bacterial wilt",
        "harvest_en": "Dehaulm (cut tops) 10-14 days before harvest to harden skins against bruising.",
        "harvest_sw": "Kata majani siku 10-14 kabla ya kuchimba ili ngozi ya viazi ikomae vizuri.",
    },
    "sweet_potatoes": {
        "spacing": "90-100 cm ridges x 30 cm between vines",
        "seed_rate": "11,000-13,000 clean tip vine cuttings (30 cm long) / acre",
        "depth_method": "Bury 2/3 of vine nodes on ridges at 45° angle",
        "basal": "Well-rotted compost/manure (4-6 tons/acre); avoid excess nitrogen (causes leaves over roots)",
        "topdress": "Light potassium/ash boost at 4 weeks if soils are sandy",
        "intercrop": "Great ground cover; rotate with cereals or beans",
        "harvest_en": "Harvest when leaves yellow and soil cracks (~3.5-4.5 months); cure tubers 5-7 days in shade.",
        "harvest_sw": "Vuna majani yanapoanza njano na udongo kupasuka (miezi 3.5-4.5); hifadhi kivulini siku 5-7.",
    },
    "rice": {
        "spacing": "20 cm x 20 cm (transplanted at 21 days) or 25 cm rows (upland direct)",
        "seed_rate": "15-20 kg / acre (nursery) or 25-30 kg / acre (direct seeded)",
        "depth_method": "2-3 seedlings per hill in puddled paddy or 2-3 cm deep in moist upland soil",
        "basal": "DAP or TSP (50 kg/acre) + Zinc sulphate if deficient",
        "topdress": "Urea or Sulphate of Ammonia split at active tillering (25d) and panicle initiation (50d)",
        "intercrop": "Rotate with green grams, cowpeas, or vegetables during dry fallow",
        "harvest_en": "Drain paddies 10-14 days before harvest; cut when 80-85% of panicles turn straw-gold.",
        "harvest_sw": "Kausha maji siku 10-14 kabla ya kuvuna; kata asilimia 80-85 ya masuke yanapokuwa dhahabu.",
    },
    "sorghum": {
        "spacing": "60-75 cm x 15-20 cm (thin to 1-2 plants/hill at 2 weeks)",
        "seed_rate": "3-4 kg / acre",
        "depth_method": "2-3 cm deep in firm seedbed; ideal for semi-arid dryland zones",
        "basal": "DAP (25-40 kg/acre) or tied ridges with farmyard manure",
        "topdress": "CAN (25-30 kg/acre) at 3-4 weeks if rainfall is reliable",
        "intercrop": "Intercrop with cowpeas, green grams, or pigeon peas",
        "harvest_en": "Harvest when grains are hard and dry; guard against quelea birds at milk stage.",
        "harvest_sw": "Vuna punje zinapokuwa ngumu na kavu; linda dhidi ya ndege wakati wa kutunga maziwa.",
    },
    "millet": {
        "spacing": "30 cm rows x 10 cm (thinning) or 45 cm x 15 cm",
        "seed_rate": "2-3 kg / acre (mix with dry sand/ash for even sowing)",
        "depth_method": "Shallow 1-2 cm sowing into fine tilth",
        "basal": "Manure (3-5 tons/acre) + DAP/TSP (25 kg/acre)",
        "topdress": "CAN (25 kg/acre) at 3-4 weeks after thinning",
        "intercrop": "Intercrop with cowpeas or groundnuts",
        "harvest_en": "Cut heads with sharp knife as they turn golden-brown; dry thoroughly before threshing.",
        "harvest_sw": "Kata masuke yakigeuka kahawia-dhahabu; anika yakauke kabla ya kupura.",
    },
    "cassava": {
        "spacing": "1 m x 1 m (4,000 cuttings / acre)",
        "seed_rate": "4,000 disease-free stem cuttings (25-30 cm each, 5-7 nodes)",
        "depth_method": "Plant slanted (45°) or horizontally 5-8 cm deep on ridges/mounds",
        "basal": "Compost/manure at planting; potash helps root bulking in poor soils",
        "topdress": "Keep weed-free for first 3 months (critical stage)",
        "intercrop": "Intercrop with beans, cowpeas, or groundnuts during first 3 months",
        "harvest_en": "Harvest piece-meal from 8-12 months; process or market within 48 hours of uprooting.",
        "harvest_sw": "Vuna kuanzia miezi 8-12; tumia au uza ndani ya saa 48 baada ya kung'oa.",
    },
    "onions": {
        "spacing": "15-20 cm between rows x 8-10 cm between plants (sunken beds)",
        "seed_rate": "1.5-2 kg / acre (nursery for 6-8 weeks before transplant)",
        "depth_method": "Transplant pencil-thick seedlings shallow (bulb neck above soil)",
        "basal": "Well-decomposed manure (8 tons/acre) + DAP/TSP (50 kg/acre)",
        "topdress": "CAN at 3 weeks, then NPK 17:17:17 at bulbing; stop nitrogen 4 weeks before harvest",
        "intercrop": "Rotate with brassicas or legumes; avoid successive allium crops",
        "harvest_en": "Stop watering when 50% of tops fall over; cure bulbs in dry shade 10-14 days.",
        "harvest_sw": "Simamisha umwagiliaji majani nusu yanapolala; kausha kivulini siku 10-14 kabla ya kuhifadhi.",
    },
    "cabbage": {
        "spacing": "60 cm x 45-60 cm",
        "seed_rate": "100-150 g / acre (nursery for 4-5 weeks)",
        "depth_method": "Transplant in cool evening with moist root ball",
        "basal": "Manure (8-10 tons/acre) + DAP (60 kg/acre)",
        "topdress": "CAN (50 kg/acre) at 3 weeks and again at head initiation",
        "intercrop": "Intercrop borders with onions or coriander to repel diamondback moth",
        "harvest_en": "Cut heads when firm and compact, leaving 2-3 outer wrapper leaves for transport.",
        "harvest_sw": "Kata vichwa vinapokuwa vigumu na kushikamana, ukiacha majani 2-3 ya nje kulinda wakati wa kusafirisha.",
    },
    "kale": {
        "spacing": "45-60 cm x 30-45 cm",
        "seed_rate": "150-200 g / acre (nursery)",
        "depth_method": "Transplant at 4 weeks when 4-5 true leaves form",
        "basal": "Compost/manure (6-8 tons/acre) + DAP (50 kg/acre)",
        "topdress": "CAN or foliar nitrogen every 4-6 weeks for continuous leaf regrowth",
        "intercrop": "Intercrop with onions or tomatoes (avoid cabbages together)",
        "harvest_en": "Pick lower mature leaves weekly from week 6 while leaving the growing tip intact.",
        "harvest_sw": "Chuma majani ya chini kila wiki kuanzia wiki ya 6 bila kuharibu ncha ya juu.",
    },
    "carrots": {
        "spacing": "25-30 cm rows, thin seedlings to 4-5 cm apart",
        "seed_rate": "2-2.5 kg / acre",
        "depth_method": "Direct sow 1 cm deep in deep, stone-free, loose soil (fresh manure causes forking)",
        "basal": "TSP or NPK 17:17:17 (50 kg/acre); use only fully cured compost, never fresh manure",
        "topdress": "Light CAN/potassium side-dress at 4 weeks after thinning",
        "intercrop": "Intercrop with onions or chives (mutual pest deterrence)",
        "harvest_en": "Water lightly before lifting roots at 75-95 days so taproots pull cleanly without snapping.",
        "harvest_sw": "Mwagilia kidogo kabla ya kung'oa siku 75-95 ili karoti zitoke bila kuvunjika.",
    },
    "peppers": {
        "spacing": "60 cm x 45 cm",
        "seed_rate": "80-100 g / acre (nursery 5-6 weeks)",
        "depth_method": "Transplant hardened seedlings at same depth as nursery soil",
        "basal": "Manure (8 tons/acre) + DAP (60 kg/acre)",
        "topdress": "CAN at 3 weeks, NPK + Calcium/Boron foliar feed during flowering",
        "intercrop": "Rotate away from tomatoes and eggplants for 2+ years",
        "harvest_en": "Harvest glossy firm green fruits (or full red/yellow) using secateurs to protect branches.",
        "harvest_sw": "Chuma matunda imara yanayong'aa kwa mkasi wa bustani ili usivunje matawi.",
    },
    "cowpeas": {
        "spacing": "45-60 cm x 15-20 cm",
        "seed_rate": "10-12 kg / acre",
        "depth_method": "Direct sow 3 cm deep at start of rains",
        "basal": "TSP/DAP (25 kg/acre) or manure; fixes its own nitrogen",
        "topdress": "No nitrogen top-dress needed; focus on pod-borer/aphid scouting at flowering",
        "intercrop": "Excellent dryland intercrop with sorghum, millet, or maize",
        "harvest_en": "Pick tender leaves at 3-5 weeks (if dual-purpose) or dry pods at 60-85 days.",
        "harvest_sw": "Chuma majani machanga wiki 3-5 au vuna maganda makavu siku 60-85.",
    },
    "green_grams": {
        "spacing": "45 cm x 10-15 cm",
        "seed_rate": "6-8 kg / acre",
        "depth_method": "Direct sow 2-3 cm deep in warm, well-drained soil",
        "basal": "TSP (25 kg/acre) or starter DAP (20 kg/acre)",
        "topdress": "Usually none; foliar feed at early pod set if stressed",
        "intercrop": "Intercrop with sorghum or early-maturing dryland maize",
        "harvest_en": "Hand-pick black/brown mature pods in 2-3 rounds before pods shatter.",
        "harvest_sw": "Chuma maganda meusi/kahawia yaliyokomaa kwa awamu 2-3 kabla hayajapasuka.",
    },
    "groundnuts": {
        "spacing": "45 cm x 15 cm (bunch) or 60 cm x 15 cm (runner)",
        "seed_rate": "25-35 kg shelled kernels / acre",
        "depth_method": "Plant 4-5 cm deep in loose sandy-loam ridges; keep soil friable for pegging",
        "basal": "Gypsum (Calcium) at flowering/pegging prevents empty pods ('pops'); TSP (30 kg/acre) at planting",
        "topdress": "Earth up gently before flowering; avoid disturbing pegs after flowering",
        "intercrop": "Intercrop with sorghum, cassava, or maize",
        "harvest_en": "Lift when inner pod shell shows dark veining; dry rapidly off the ground to prevent aflatoxin.",
        "harvest_sw": "Ng'oa ndani ya ganda likionyesha mistari myeusi; kausha juu ya turubai kuepuka sumukuvu (aflatoxin).",
    },
    "avocado": {
        "spacing": "7 m x 7 m or 8 m x 8 m (~65-80 grafted trees/acre)",
        "seed_rate": "65-80 certified grafted seedlings (Hass/Fuerte) / acre",
        "depth_method": "Dig 60x60x60 cm holes 1 month early; mix topsoil with 2 buckets manure + 200 g TSP",
        "basal": "Organic manure + phosphorus in planting hole; keep graft union 15 cm above soil",
        "topdress": "Annual ring application of CAN/NPK + mulch ring (keep mulch 15 cm off trunk)",
        "intercrop": "Intercrop with beans or cabbages during years 1-3 before canopy closes",
        "harvest_en": "Test dry matter (>=21% for Hass) and clip with short stem; never shake fruit off trees.",
        "harvest_sw": "Vuna matunda yaliyokomaa (dry matter >=21% kwa Hass) kwa kukata kikonyo; usitikise mti.",
    },
    "bananas": {
        "spacing": "3 m x 3 m (~440 tissue-culture plantlets/acre)",
        "seed_rate": "440 clean tissue-culture plantlets / acre",
        "depth_method": "60x60x60 cm holes filled with 2 wheelbarrows manure + 200 g DAP/TSP",
        "basal": "Heavy organic manure + phosphorus at planting; maintain heavy mulch",
        "topdress": "CAN/NPK rich in Potassium every 3 months; desucker to keep 3 stems/mat (mother, daughter, granddaughter)",
        "intercrop": "Intercrop with beans during establishment months 1-5",
        "harvest_en": "Harvest when fruit fingers lose sharp angles and become plump/rounded.",
        "harvest_sw": "Kata mkungu ndizi zinapojaa na kupoteza pembe kali.",
    },
    "sunflower": {
        "spacing": "75 cm x 30 cm",
        "seed_rate": "2-3 kg / acre",
        "depth_method": "Direct sow 3 cm deep; thin to 1 strong plant per hole",
        "basal": "DAP or NPK (40 kg/acre) + manure",
        "topdress": "CAN (30 kg/acre) at 4 weeks; ensure boron availability for seed filling",
        "intercrop": "Good rotation crop after maize/wheat; attracts honeybees",
        "harvest_en": "Harvest when back of flower heads turn lemon-yellow to brown and bracts dry.",
        "harvest_sw": "Vuna nyuma ya ua likigeuka njano-kahawia na mbegu zikiwa ngumu.",
    },
}


class AdvisoryAgent(BaseAgent):
    name = "advisory_agent"
    description_en = "Comprehensive Good Agricultural Practices (GAP) for 20+ crops: planting depth, spacing, fertilizers, intercropping, and harvest."
    description_sw = "Ushauri mpana wa kilimo bora kwa mazao 20+: upandaji, nafasi, mbolea, mzunguko wa mazao, na uvunaji."

    def _guide_for(self, crop: str) -> dict[str, Any]:
        return GAP_GUIDE.get(crop) or {
            "spacing": "Follow crop-specific row spacing allowing airflow & weeding",
            "seed_rate": "Use certified seed matched to local agro-zone",
            "depth_method": "Plant 2-4 cm deep into moist, weed-free, well-drained soil",
            "basal": "Incorporate 5-8 tons/acre compost/manure + phosphorus starter (DAP/TSP)",
            "topdress": "Side-dress nitrogen (CAN) 3-4 weeks after emergence when soil is moist",
            "intercrop": "Rotate cereals/vegetables with legumes (beans, cowpeas, green grams)",
            "harvest_en": "Harvest at physiological maturity and dry/cool rapidly to reduce post-harvest loss.",
            "harvest_sw": "Vuna zao likikomaa kikamilifu na hifadhi au kausha haraka kuepuka hasara.",
        }

    def handle(self, ctx: AgentContext) -> AgentResult:
        crops = ctx.crops or ([ctx.crop] if ctx.crop else [])
        if not crops:
            answer = (
                "Which crop are you planning to plant? I can tailor planting, spacing, and fertilizer advice once I know."
                if ctx.language == "en"
                else "Unapanda zao gani? Nitaweza kutoa ushauri unaofaa kuhusu upandaji, nafasi na mbolea nikijua zao hilo."
            )
            return AgentResult(
                agent_name=self.name,
                language=ctx.language,
                answer=answer,
            )

        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)
        wiki = self.apis.get_wikipedia_summary("Good_agricultural_practice", lang="en")
        daily = weather["daily"]
        soil_surface = weather.get("soil_surface", {})
        soil_temp = soil_surface.get("soil_temperature_0cm_c")
        rain_3d = round(sum((daily.get("precipitation_sum") or [0, 0, 0])[:3]), 1)
        rain_7d = round(sum((daily.get("precipitation_sum") or [0] * 7)[:7]), 1)
        max_prob = max((daily.get("precipitation_probability_max") or [0])[:3])

        if rain_3d >= 5.0 or max_prob >= 55:
            window_en = (
                f"Favorable planting & top-dressing moisture ahead ({rain_3d} mm in 3d / {rain_7d} mm in 7d, {max_prob}% rain prob). "
                "Avoid foliar spraying right before rain."
            )
            window_sw = (
                f"Unyevu mzuri wa kupanda au kuweka mbolea ya kukuzia ({rain_3d} mm katika siku 3 / {rain_7d} mm kwa wiki, uwezekano {max_prob}%). "
                "Epuka kunyunyizia dawa muda mfupi kabla ya mvua."
            )
        else:
            window_en = (
                f"Dry 3-day window ({rain_3d} mm in 3d, {rain_7d} mm in 7d). Ideal for land prep, weeding, harvesting, or drying; "
                "provide pre-irrigation if planting now."
            )
            window_sw = (
                f"Kipindi kikavu cha siku 3 ({rain_3d} mm, na {rain_7d} mm kwa wiki). Kinafaa sana kwa kuandaa shamba, palizi, kuvuna, au kuanika; "
                "mwagilia kabla ya kupanda ikiwa unapanda sasa."
            )

        soil_temp_note_en = f" (Soil temp: {soil_temp}°C)" if soil_temp is not None else ""
        soil_temp_note_sw = f" (Joto la udongo: {soil_temp}°C)" if soil_temp is not None else ""

        sections: list[str] = []
        summary_points: list[str] = []
        guides_map: dict[str, dict[str, Any]] = {}

        for crop in crops:
            guide = self._guide_for(crop)
            guides_map[crop] = guide
            crop_label = crop_display_name(crop, ctx.language)
            if ctx.language == "sw":
                sections.append(
                    f"**Ushauri wa Kilimo na Upandaji ({crop_label}) — {ctx.location}**\n"
                    f"- **Nafasi & Kiwango cha Mbegu:** {guide['spacing']} | **Mbegu:** {guide['seed_rate']}.\n"
                    f"- **Kina & Mbinu ya Kupanda:** {guide['depth_method']}{soil_temp_note_sw}.\n"
                    f"- **Mbolea ya Kupandia:** {guide['basal']}.\n"
                    f"- **Mbolea ya Kukuzia:** {guide['topdress']}.\n"
                    f"- **Mchanganyiko & Mzunguko wa Mazao:** {guide['intercrop']}.\n"
                    f"- **Wakati wa Kuvuna:** {guide['harvest_sw']}"
                )
            else:
                sections.append(
                    f"**Planting & Agronomic Advisory ({crop_label}) — {ctx.location}**\n"
                    f"- **Spacing & Seed Rate:** {guide['spacing']} | **Seed Rate:** {guide['seed_rate']}.\n"
                    f"- **Planting Depth & Method:** {guide['depth_method']}{soil_temp_note_en}.\n"
                    f"- **Land Prep & Basal Nutrition:** {guide['basal']}.\n"
                    f"- **Top-Dressing Schedule:** {guide['topdress']}.\n"
                    f"- **Intercropping & Rotation:** {guide['intercrop']}.\n"
                    f"- **Harvest & Post-Harvest:** {guide['harvest_en']}"
                )
            summary_points.append(f"{crop_label}: {guide['spacing']}")

        if len(crops) > 1:
            joined_labels = ", ".join(crop_display_name(c, ctx.language) for c in crops)
            if ctx.language == "sw":
                sections.append(
                    f"**Ushauri wa Mchanganyiko ({joined_labels})**\n"
                    f"- **Mpangilio wa Shamba:** Tenga mistari au changanya mikunde (kama maharage/kunde) katikati ya mistari ya mazao marefu wakati wa miezi 3 ya kwanza kabla ya kivuli kuongezeka.\n"
                    f"- **Dirisha la Shamba Wiki Hii:** {window_sw}"
                )
            else:
                sections.append(
                    f"**Combined Multi-Crop Plan ({joined_labels})**\n"
                    f"- **Intercropping Layout:** Pair short-duration legumes (e.g., beans/cowpeas) between wider rows during the first 2-3 months before tall/root crops close canopy.\n"
                    f"- **This Week's Field Window:** {window_en}"
                )
        else:
            if ctx.language == "sw":
                sections[-1] += f"\n- **Dirisha la Shamba Wiki Hii:** {window_sw}"
            else:
                sections[-1] += f"\n- **This Week's Field Window:** {window_en}"

        if ctx.language == "sw":
            recs = [
                "Palilia shamba ndani ya wiki 2-3 za kwanza kuzuia ushindani wa magugu.",
                "Andaa shamba kwa kina na changanya mbolea ya asili kabla ya mvua kuanza.",
            ]
        else:
            recs = [
                "Weed within the first 2-3 weeks after emergence to protect early yield potential.",
                "Prepare seedbeds cleanly and incorporate organic compost before onset of rains.",
            ]

        summary_points.append(f"3d/7d rain: {rain_3d} / {rain_7d} mm")

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer="\n\n".join(sections),
            summary_points=summary_points,
            recommendations=recs,
            apis_used=[weather["api"], wiki["api"]],
            data={"crop": crops[0], "crops": crops, "guide": guides_map[crops[0]], "guides": guides_map, "rain_3d_mm": rain_3d, "rain_7d_mm": rain_7d},
        )
