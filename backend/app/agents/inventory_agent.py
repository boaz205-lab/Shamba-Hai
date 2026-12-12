from __future__ import annotations

import re
from typing import Optional

from app.agents.base import BaseAgent
from app.language import crop_display_name
from app.models import AgentContext, AgentResult, InventoryItemCreate
from app.services.free_apis import FreeAgriAPIs
from app.storage.db import InventoryStorageDB


class InventoryAgent(BaseAgent):
    name = "inventory_agent"
    description_en = "Farm stock tracking, storage facility capacity, temp/humidity spoilage alerts, and FEFO dispatch."
    description_sw = "Usimamizi wa akiba ya mazao, uwezo wa maghala, tahadhari za unyevu/uharibifu, na utoaji wa bidhaa."

    def __init__(self, apis: FreeAgriAPIs, db: InventoryStorageDB) -> None:
        super().__init__(apis)
        self.db = db

    def _parse_quantity_kg(self, text: str) -> Optional[float]:
        # Support "500 kg", "kilo 500", "3 bags" (~90kg each)
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kilo|kgs|kilograms?)\b", text, re.IGNORECASE)
        if m:
            return float(m.group(1))
        m_sw = re.search(r"\bkilo\s*(\d+(?:\.\d+)?)\b", text, re.IGNORECASE)
        if m_sw:
            return float(m_sw.group(1))
        m_bags = re.search(r"(\d+(?:\.\d+)?)\s*(?:bags?|magunia|gunia)\b", text, re.IGNORECASE)
        if m_bags:
            return float(m_bags.group(1)) * 90.0
        return None

    def _detect_action(self, lower: str) -> str:
        add_words = ("add", "store", "deposit", "restock", "receive", "ongeza", "weka", "hifadhi", "ingiza")
        dispatch_words = ("remove", "dispatch", "sell", "withdraw", "deduct", "ondoa", "toa", "uza", "punguza")
        if any(re.search(rf"\b{w}\b", lower) for w in add_words) and self._parse_quantity_kg(lower) is not None:
            return "add"
        if any(re.search(rf"\b{w}\b", lower) for w in dispatch_words) and self._parse_quantity_kg(lower) is not None:
            return "dispatch"
        return "inspect"

    def handle(self, ctx: AgentContext) -> AgentResult:
        lower = ctx.query.lower()
        action = self._detect_action(lower)
        qty_kg = self._parse_quantity_kg(lower)
        crop = ctx.crop
        if action in ("add", "dispatch") and qty_kg and not crop:
            answer = (
                "Which crop should I add or dispatch? I haven't changed your inventory."
                if ctx.language == "en"
                else "Ni zao gani niongeze au nitoe? Sijabadilisha akiba yako."
            )
            return AgentResult(
                agent_name=self.name,
                language=ctx.language,
                answer=answer,
            )

        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)
        ambient_rh = float(weather["current"].get("relative_humidity_2m", 65))
        ambient_temp = float(weather["current"].get("temperature_2m", 22.0))

        action_note = ""
        action_error = ""
        if action == "add" and qty_kg:
            try:
                perishable = crop in {"tomatoes", "potatoes", "cabbage", "kale", "bananas", "avocado"}
                facility_id = 2 if perishable else 1
                created = self.db.add_inventory_item(
                    InventoryItemCreate(
                        crop=crop,
                        quantity_kg=qty_kg,
                        facility_id=facility_id,
                        moisture_pct=85.0 if perishable else 13.0,
                        shelf_life_days=14 if perishable else 150,
                        notes=f"Added via AI command: {ctx.query[:60]}",
                    )
                )
                action_note = (
                    f"Imeongezwa kilo {qty_kg:g} za {crop_display_name(crop, 'sw')} katika {created['facility_name']}."
                    if ctx.language == "sw"
                    else f"Added {qty_kg:g} kg of {crop} into {created['facility_name']}."
                )
            except ValueError as exc:
                action_error = str(exc)
        elif action == "dispatch" and qty_kg:
            try:
                res = self.db.dispatch_crop_fifo(crop=crop, quantity_kg=qty_kg, action="dispatch", notes=ctx.query[:60])
                action_note = (
                    f"Imetolewa kilo {res['dispatched_kg']:g} za {crop_display_name(crop, 'sw')} (mfumo wa FEFO)."
                    if ctx.language == "sw"
                    else f"Dispatched {res['dispatched_kg']:g} kg of {crop} using FEFO (earliest-expiry-first)."
                )
            except ValueError as exc:
                action_error = str(exc)

        summary = self.db.summary_metrics()
        facilities = self.db.list_facilities()
        items = self.db.list_inventory(crop=ctx.crop if (action == "inspect" and ctx.crop) else None)
        if not items and ctx.crop:
            items = self.db.list_inventory()

        alerts: list[str] = []
        if action_error:
            alerts.append(action_error)
        if ambient_rh >= 72.0:
            alerts.append(
                f"Unyevu wa nje ni juu ({ambient_rh}%) — funga maghala vizuri kuepuka ukungu (aflatoxin)."
                if ctx.language == "sw"
                else f"High ambient humidity ({ambient_rh}%) — keep grain stores sealed to prevent mold/aflatoxin."
            )
        for hr in summary["high_risk_batches"]:
            cname = crop_display_name(hr["crop"], ctx.language)
            alerts.append(
                f"Hatari KUU: {cname} ({hr['quantity_kg']} kg) katika {hr['facility_name']} — siku {hr['days_until_expiry']} zimebaki, unyevu {hr['moisture_pct']}%."
                if ctx.language == "sw"
                else f"HIGH RISK: {cname} ({hr['quantity_kg']} kg) in {hr['facility_name']} — {hr['days_until_expiry']}d left, moisture {hr['moisture_pct']}%."
            )

        facility_lines = []
        for f in facilities:
            if ctx.language == "sw":
                facility_lines.append(
                    f"  • **{f['name']}** ({f['facility_type']}): {f['used_kg']}/{f['capacity_kg']} kg ({f['utilization_pct']}%) | Joto {f['current_temp_c']}°C, Unyevu {f['current_humidity_pct']}%"
                )
            else:
                facility_lines.append(
                    f"  • **{f['name']}** ({f['facility_type']}): {f['used_kg']}/{f['capacity_kg']} kg ({f['utilization_pct']}%) | {f['current_temp_c']}°C, {f['current_humidity_pct']}% RH"
                )

        batch_lines = []
        for it in items[:6]:
            cname = crop_display_name(it["crop"], ctx.language)
            if ctx.language == "sw":
                batch_lines.append(
                    f"  • #{it['id']} {cname} ({it['variety']}): **{it['quantity_kg']} kg** @ {it['facility_name']} | Hatari: {it['risk_level']} | Siku {it['days_until_expiry']}"
                )
            else:
                batch_lines.append(
                    f"  • #{it['id']} {cname} ({it['variety']}): **{it['quantity_kg']} kg** @ {it['facility_name']} | Risk: {it['risk_level']} | {it['days_until_expiry']}d left"
                )

        if ctx.language == "sw":
            header = f"**Usimamizi wa Ghala na Akiba — {ctx.location}**\n"
            if action_note:
                header += f"✅ {action_note}\n"
            if action_error:
                header += f"⚠️ {action_error}\n"
            answer = (
                header
                + f"- **Matumizi ya jumla ya maghala:** {summary['total_used_kg']}/{summary['total_capacity_kg']} kg ({summary['overall_utilization_pct']}%)\n"
                + f"- **Thamani ya akiba:** KES {summary['estimated_stock_value_kes']:,.0f}\n"
                + f"- **Hali ya hewa ya nje ({weather['api']}):** {ambient_temp}°C, Unyevu {ambient_rh}%\n"
                + "**Maghala:**\n" + "\n".join(facility_lines) + "\n"
                + "**Akiba Iliyopo:**\n" + ("\n".join(batch_lines) if batch_lines else "  • Hakuna akiba iliyosajiliwa.")
            )
            recs = [
                "Uza au sambaza kwanza mazao yenye hatari KUU (mfano nyanya au nafaka zenye unyevu >14%).",
                "Kausha mahindi na maharage hadi unyevu chini ya 13.5% kabla ya kuhifadhi kwenye mifuko ya PICS.",
            ]
        else:
            header = f"**Inventory & Storage Management — {ctx.location}**\n"
            if action_note:
                header += f"✅ {action_note}\n"
            if action_error:
                header += f"⚠️ {action_error}\n"
            answer = (
                header
                + f"- **Total Storage Utilization:** {summary['total_used_kg']}/{summary['total_capacity_kg']} kg ({summary['overall_utilization_pct']}%)\n"
                + f"- **Estimated Stock Value:** KES {summary['estimated_stock_value_kes']:,.0f}\n"
                + f"- **Ambient Conditions ({weather['api']}):** {ambient_temp}°C, {ambient_rh}% RH\n"
                + "**Facilities:**\n" + "\n".join(facility_lines) + "\n"
                + "**Active Stock Batches:**\n" + ("\n".join(batch_lines) if batch_lines else "  • No stock batches found.")
            )
            recs = [
                "Dispatch HIGH-risk perishable batches first (FEFO) to prevent post-harvest loss.",
                "Dry cereals/legumes below 13.5% moisture before sealing in hermetic bags or silos.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer=answer,
            summary_points=[
                f"Utilization: {summary['overall_utilization_pct']}%",
                f"Stock value: KES {summary['estimated_stock_value_kes']:,.0f}",
                f"High-risk lots: {len(summary['high_risk_batches'])}",
            ],
            recommendations=recs,
            alerts=alerts,
            apis_used=[weather["api"], "SQLite Storage Ledger"],
            data={"summary": summary, "facilities": facilities, "items": items, "action": action},
        )
