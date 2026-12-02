from __future__ import annotations

from app.agents.base import BaseAgent
from app.language import crop_display_name
from app.models import AgentContext, AgentResult


class SoilIrrigationAgent(BaseAgent):
    name = "soil_irrigation_agent"
    description_en = "Soil pH, organic carbon, texture (ISRIC SoilGrids), real-time soil moisture, and ET0 irrigation scheduling."
    description_sw = "Hali ya udongo (pH, mboji, muundo), unyevu wa ardhini, na ratiba ya umwagiliaji maji."

    def handle(self, ctx: AgentContext) -> AgentResult:
        crop = ctx.crop or "maize"
        crop_label = crop_display_name(crop, ctx.language)

        soil = self.apis.get_soilgrids_properties(ctx.lat, ctx.lon)
        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)

        ph = float(soil.get("ph", 6.1))
        oc = float(soil.get("organic_carbon_pct", 2.0))
        clay = float(soil.get("clay_pct", 30.0))
        sand = float(soil.get("sand_pct", 42.0))

        surface = weather["soil_surface"]
        sm_root = surface.get("soil_moisture_3_to_9cm_m3m3") or 0.24
        soil_temp = surface.get("soil_temperature_0cm_c") or 21.0

        et0_list = weather["daily"].get("et0_fao_evapotranspiration") or [4.0]
        rain_list = weather["daily"].get("precipitation_sum") or [0.0]
        et0_today = float(et0_list[0] or 4.0)
        rain_3d = sum(float(r or 0.0) for r in rain_list[:3])
        et0_3d = sum(float(e or 4.0) for e in et0_list[:3])
        net_irrig_3d_mm = round(max(et0_3d - rain_3d, 0.0), 1)
        liters_per_m2 = net_irrig_3d_mm  # 1 mm = 1 L/m2

        alerts: list[str] = []
        if ph < 5.5:
            alerts.append(
                f"Udongo una asidi kali (pH {ph}) — weka chokaa ya kilimo (agricultural lime) kabla ya kupanda."
                if ctx.language == "sw"
                else f"Acidic soil detected (pH {ph}) — apply agricultural lime before planting to unlock phosphorus."
            )
        if sm_root < 0.16:
            alerts.append(
                f"Unyevu wa udongo uko chini ({sm_root} m³/m³) — mwagilia haraka kuepuka mazao kunyauka."
                if ctx.language == "sw"
                else f"Low root-zone soil moisture ({sm_root} m³/m³) — irrigate promptly to avoid water stress."
            )

        if ctx.language == "sw":
            answer = (
                f"**Afya ya Udongo na Umwagiliaji ({crop_label}) — {ctx.location}**\n"
                f"- **Udongo (ISRIC SoilGrids):** pH **{ph}** | Kaboni hai (mboji): **{oc}%** | Mchanga {sand}%, Udongo wa mfinyanzi {clay}%.\n"
                f"- **Unyevu wa Udongo Sasa (Open-Meteo):** {sm_root} m³/m³ (kina 3–9 cm) | Joto la udongo: {soil_temp}°C.\n"
                f"- **Uvukizi wa Leo (FAO ET₀):** {et0_today} mm/siku.\n"
                f"- **Mahitaji ya Umwagiliaji (Siku 3 zijazo):** **{net_irrig_3d_mm} mm** (~lita {liters_per_m2} kwa kila m² ya shamba)."
            )
            recs = [
                "Tumia umwagiliaji wa matone (drip) asubuhi au jioni kupunguza upotevu wa maji.",
                f"{'Ongeza mbolea ya samadi/mboji kuongeza kaboni hai.' if oc < 2.0 else 'Endelea kutumia samadi na matandazo kudumisha rutuba.'}",
            ]
        else:
            answer = (
                f"**Soil Health & Irrigation Schedule ({crop_label}) — {ctx.location}**\n"
                f"- **Soil Profile (ISRIC SoilGrids):** pH **{ph}** | Organic Carbon: **{oc}%** | Sand {sand}%, Clay {clay}%.\n"
                f"- **Live Root-Zone Moisture (Open-Meteo):** {sm_root} m³/m³ (3–9 cm depth) | Soil Temp: {soil_temp}°C.\n"
                f"- **Today's Evapotranspiration (FAO ET₀):** {et0_today} mm/day.\n"
                f"- **3-Day Net Irrigation Need:** **{net_irrig_3d_mm} mm** (~{liters_per_m2} liters per m²)."
            )
            recs = [
                "Irrigate early morning or late afternoon (ideally via drip) to minimize evaporation losses.",
                f"{'Incorporate compost/manure (5-8 t/acre) to raise low organic carbon.' if oc < 2.0 else 'Maintain organic matter with crop residues and mulching.'}",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer=answer,
            summary_points=[
                f"Soil pH: {ph} | OC: {oc}%",
                f"Root moisture: {sm_root} m³/m³",
                f"3d irrigation need: {net_irrig_3d_mm} mm",
            ],
            recommendations=recs,
            alerts=alerts,
            apis_used=[soil["api"], weather["api"]],
            data={
                "soil": soil,
                "soil_surface": surface,
                "et0_today_mm": et0_today,
                "net_irrigation_3d_mm": net_irrig_3d_mm,
            },
        )
