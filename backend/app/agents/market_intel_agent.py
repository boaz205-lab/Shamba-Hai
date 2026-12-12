from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.language import crop_display_name
from app.models import AgentContext, AgentResult
from app.services.free_apis import FreeAgriAPIs
from app.storage.db import InventoryStorageDB

# Reference East Africa farmgate & wholesale prices in USD/kg (live FX converted to KES/TZS/UGX/RWF)
MARKET_BENCHMARKS_USD_KG: dict[str, dict[str, Any]] = {
    "maize": {"farmgate_usd": 0.34, "wholesale_usd": 0.43, "trend": "RISING", "bag_kg": 90},
    "beans": {"farmgate_usd": 0.92, "wholesale_usd": 1.15, "trend": "STABLE_HIGH", "bag_kg": 90},
    "tomatoes": {"farmgate_usd": 0.52, "wholesale_usd": 0.72, "trend": "VOLATILE", "bag_kg": 64},
    "potatoes": {"farmgate_usd": 0.32, "wholesale_usd": 0.44, "trend": "SEASONAL_DIP", "bag_kg": 50},
    "rice": {"farmgate_usd": 0.95, "wholesale_usd": 1.22, "trend": "STABLE", "bag_kg": 75},
    "coffee": {"farmgate_usd": 3.20, "wholesale_usd": 4.10, "trend": "BULLISH", "bag_kg": 60},
    "sorghum": {"farmgate_usd": 0.38, "wholesale_usd": 0.48, "trend": "RISING", "bag_kg": 90},
    "onions": {"farmgate_usd": 0.65, "wholesale_usd": 0.88, "trend": "RISING", "bag_kg": 50},
    "cabbage": {"farmgate_usd": 0.22, "wholesale_usd": 0.34, "trend": "STABLE", "bag_kg": 50},
}


class MarketIntelAgent(BaseAgent):
    name = "market_intel_agent"
    description_en = "Live FX-adjusted commodity prices, World Bank agri index, and sell-vs-hold inventory valuation."
    description_sw = "Bei za mazao sokoni kwa sarafu hai, mwenendo wa soko, na ushauri wa kuuza au kuhifadhi."

    def __init__(self, apis: FreeAgriAPIs, db: InventoryStorageDB) -> None:
        super().__init__(apis)
        self.db = db

    def handle(self, ctx: AgentContext) -> AgentResult:
        crops = ctx.crops or ([ctx.crop] if ctx.crop else [])
        if not crops:
            answer = (
                "Which crop's market price would you like to check, and in which town?"
                if ctx.language == "en"
                else "Unataka kujua bei ya soko la zao gani, na katika mji upi?"
            )
            return AgentResult(
                agent_name=self.name,
                language=ctx.language,
                answer=answer,
            )

        fx = self.apis.get_exchange_rates()
        wb_country = "TZA" if "tanzania" in ctx.location.lower() or ctx.currency == "TZS" else "KEN"
        wb = self.apis.get_world_bank_crop_index(wb_country)

        cur = ctx.currency.upper() if ctx.currency.upper() in fx["rates"] else "KES"
        rate = float(fx["rates"][cur])

        sections: list[str] = []
        summary_points: list[str] = []
        first_data: dict[str, Any] = {}

        for idx, crop in enumerate(crops):
            crop_label = crop_display_name(crop, ctx.language)
            bench = MARKET_BENCHMARKS_USD_KG.get(crop)
            if bench is None:
                sections.append(
                    (
                        f"No reference market benchmark is available for {crop_label}."
                        if ctx.language == "en"
                        else f"Hakuna bei ya rejea ya soko inayopatikana kwa {crop_label}."
                    )
                )
                summary_points.append(f"{crop_label}: no market benchmark available")
                continue

            farmgate_local = round(bench["farmgate_usd"] * rate, 2)
            wholesale_local = round(bench["wholesale_usd"] * rate, 2)
            bag_kg = bench["bag_kg"]
            bag_wholesale = round(wholesale_local * bag_kg, 0)

            stock_lots = self.db.list_inventory(crop=crop)
            total_stock_kg = round(sum(i["quantity_kg"] for i in stock_lots), 1)
            est_revenue = round(total_stock_kg * wholesale_local, 0)

            perishable = crop in {"tomatoes", "cabbage", "potatoes"}
            if perishable:
                strategy_en = "SELL NOW via regional wholesale/co-op to avoid post-harvest spoilage."
                strategy_sw = "UZA SASA kupitia soko la jumla au ushirika kuepuka kuharibika kwa mazao."
            elif bench["trend"] in ("RISING", "BULLISH"):
                strategy_en = "HOLD IN HERMETIC STORAGE if moisture <13.5% — prices are trending upward."
                strategy_sw = "HIFADHI KWENYE GHALA BORA (kama unyevu <13.5%) — bei zinapanda."
            else:
                strategy_en = "SELL IN STAGED BATCHES to lock steady cashflow and reduce price swings."
                strategy_sw = "UZA KWA AWAMU ili kupata fedha za uhakika na kupunguza hatari ya kushuka kwa bei."

            if ctx.language == "sw":
                sec = (
                    f"**Ujasusi wa Soko: {crop_label} — {ctx.location} ({cur})**\n"
                    f"- **Bei ya Shambani (makadirio):** {cur} {farmgate_local:,.2f}/kg.\n"
                    f"- **Bei ya Jumla Sokoni:** {cur} {wholesale_local:,.2f}/kg (~{cur} {bag_wholesale:,.0f} kwa gunia la {bag_kg} kg).\n"
                    f"- **Mwenendo wa Soko:** {bench['trend']} | **Kiwango cha Ubadilishaji ({fx['api']}):** 1 USD = {rate:,.2f} {cur}.\n"
                    f"- **Akiba Yako Ghalani:** {total_stock_kg} kg (Thamani ya jumla ~{cur} {est_revenue:,.0f}).\n"
                    f"- **Mkakati wa Mauzo:** {strategy_sw}"
                )
                if idx == 0:
                    sec += f"\n- **Fahirisi ya Uzalishaji (World Bank - {wb['country']} {wb['year']}):** {wb['crop_production_index']}."
            else:
                sec = (
                    f"**Market Intelligence: {crop_label} — {ctx.location} ({cur})**\n"
                    f"- **Estimated Farmgate Price:** {cur} {farmgate_local:,.2f}/kg.\n"
                    f"- **Estimated Wholesale Price:** {cur} {wholesale_local:,.2f}/kg (~{cur} {bag_wholesale:,.0f} per {bag_kg}-kg bag).\n"
                    f"- **Price Trend:** {bench['trend']} | **Live FX ({fx['api']}):** 1 USD = {rate:,.2f} {cur}.\n"
                    f"- **Your Stored Stock:** {total_stock_kg} kg (Est. wholesale value ~{cur} {est_revenue:,.0f}).\n"
                    f"- **Recommended Strategy:** {strategy_en}"
                )
                if idx == 0:
                    sec += f"\n- **National Crop Production Index (World Bank - {wb['country']} {wb['year']}):** {wb['crop_production_index']}."
            sections.append(sec)
            summary_points.append(f"{crop_label}: {cur} {wholesale_local:,.2f}/kg")
            if not first_data:
                first_data = {
                    "crop": crop,
                    "crops": crops,
                    "currency": cur,
                    "fx_rate_per_usd": rate,
                    "farmgate_per_kg": farmgate_local,
                    "wholesale_per_kg": wholesale_local,
                    "bag_wholesale": bag_wholesale,
                    "stored_kg": total_stock_kg,
                    "world_bank": wb,
                }

        if ctx.language == "sw":
            recs = [
                "Linganisha wanunuzi wa moja kwa moja na vyama vya ushirika kabla ya kuuza.",
                "Chambua na panga daraja (Grade A/B) kabla ya kufika sokoni kupata bei ya juu.",
            ]
        else:
            recs = [
                "Compare direct cooperative buyers vs. local wholesale brokers before dispatching bags.",
                "Grade and clean produce before market delivery to capture Grade-A wholesale premiums.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer="\n\n".join(sections),
            summary_points=summary_points,
            recommendations=recs,
            apis_used=[fx["api"], wb["api"]],
            data=first_data,
        )
