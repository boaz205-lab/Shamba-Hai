from __future__ import annotations

from app.agents.base import BaseAgent
from app.models import AgentContext, AgentResult


class WeatherClimateAgent(BaseAgent):
    name = "weather_climate_agent"
    description_en = "7-day hyperlocal weather forecast, rainfall probabilities, agro-climate alerts, and spray windows."
    description_sw = "Utabiri wa hali ya hewa wa siku 7, uwezekano wa mvua, tahadhari za ukame/baridi, na muda mzuri wa shughuli."

    def handle(self, ctx: AgentContext) -> AgentResult:
        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)
        nasa = self.apis.get_nasa_power_agro(ctx.lat, ctx.lon)

        cur = weather["current"]
        daily = weather["daily"]
        dates = daily.get("time", [])
        tmax = daily.get("temperature_2m_max", [])
        tmin = daily.get("temperature_2m_min", [])
        rain = daily.get("precipitation_sum", [])
        prob = daily.get("precipitation_probability_max", [])

        total_rain_7d = round(sum(r or 0.0 for r in rain[:7]), 1)
        max_day_temp = max(tmax[:7]) if tmax else cur.get("temperature_2m", 25.0)
        min_night_temp = min(tmin[:7]) if tmin else 12.0

        alerts: list[str] = []
        if total_rain_7d >= 50.0:
            alerts.append(
                f"Mvua kubwa ({total_rain_7d} mm/wiki) — safisha mifereji ya maji na epuka kuvuna bila hifadhi kavu."
                if ctx.language == "sw"
                else f"Heavy 7-day rainfall ({total_rain_7d} mm) — clear field drainage and protect harvested grain."
            )
        elif total_rain_7d < 5.0:
            alerts.append(
                f"Kipindi kikavu ({total_rain_7d} mm/wiki) — panga umwagiliaji mapema asubuhi au jioni."
                if ctx.language == "sw"
                else f"Dry 7-day stretch ({total_rain_7d} mm) — schedule supplemental irrigation early morning/evening."
            )
        if min_night_temp <= 8.0:
            alerts.append(
                f"Tahadhari ya baridi kali usiku ({min_night_temp}°C) — linda miche michanga."
                if ctx.language == "sw"
                else f"Cold night alert ({min_night_temp}°C) — protect frost-sensitive seedlings."
            )

        forecast_lines = []
        for idx in range(min(5, len(dates))):
            forecast_lines.append(
                f"  • {dates[idx]}: {tmin[idx]}–{tmax[idx]}°C | "
                + (f"Mvua {rain[idx]} mm ({prob[idx]}%)" if ctx.language == "sw" else f"Rain {rain[idx]} mm ({prob[idx]}%)")
            )

        if ctx.language == "sw":
            answer = (
                f"**Hali ya Hewa na Tabianchi — {ctx.location}**\n"
                f"- **Sasa:** {cur.get('temperature_2m')}°C | Unyevu {cur.get('relative_humidity_2m')}% | Upepo {cur.get('wind_speed_10m')} km/h.\n"
                f"- **Jumla ya Mvua (Siku 7 zijazo):** {total_rain_7d} mm | **Joto:** {min_night_temp}–{max_day_temp}°C.\n"
                f"- **NASA POWER (Siku 7 zilizopita):** Mvua {nasa.get('recent_7d_rain_mm')} mm, Mionzi {nasa.get('avg_solar_kwh_m2_day')} kWh/m²/siku.\n"
                "**Utabiri wa Siku 5:**\n" + "\n".join(forecast_lines)
            )
            recs = [
                "Nyunyizia dawa za majani siku zisizo na mvua (uwezekano <30%) asubuhi mapema.",
                "Tumia matandazo (mulching) kuhifadhi unyevu wa udongo iwapo mvua ni chache.",
            ]
        else:
            answer = (
                f"**Weather & Agro-Climate Forecast — {ctx.location}**\n"
                f"- **Current:** {cur.get('temperature_2m')}°C | Humidity {cur.get('relative_humidity_2m')}% | Wind {cur.get('wind_speed_10m')} km/h.\n"
                f"- **7-Day Rainfall Total:** {total_rain_7d} mm | **Temp Range:** {min_night_temp}–{max_day_temp}°C.\n"
                f"- **NASA POWER (Past 7d):** Rain {nasa.get('recent_7d_rain_mm')} mm, Solar {nasa.get('avg_solar_kwh_m2_day')} kWh/m²/day.\n"
                "**5-Day Outlook:**\n" + "\n".join(forecast_lines)
            )
            recs = [
                "Schedule foliar spraying on low-rain days (<30% rain probability) during calm early morning hours.",
                "Apply organic mulch to conserve soil moisture if 7-day rainfall stays below 10 mm.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer=answer,
            summary_points=[
                f"Current: {cur.get('temperature_2m')}°C, {cur.get('relative_humidity_2m')}% RH",
                f"7d Rain Forecast: {total_rain_7d} mm",
            ],
            recommendations=recs,
            alerts=alerts,
            apis_used=[weather["api"], nasa["api"]],
            data={"current": cur, "daily": daily, "nasa_power": nasa, "total_rain_7d_mm": total_rain_7d},
        )
