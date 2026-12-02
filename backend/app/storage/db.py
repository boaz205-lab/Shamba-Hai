from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import settings
from app.models import InventoryItemCreate, StorageFacilityCreate


class InventoryStorageDB:
    """SQLite repository for farm inventory batches and storage facility management."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path or settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_if_empty()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS storage_facilities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    facility_type TEXT NOT NULL DEFAULT 'granary',
                    location TEXT NOT NULL DEFAULT 'Main Farm',
                    capacity_kg REAL NOT NULL,
                    target_temp_c REAL NOT NULL DEFAULT 18.0,
                    target_humidity_pct REAL NOT NULL DEFAULT 55.0,
                    current_temp_c REAL,
                    current_humidity_pct REAL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inventory_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    crop TEXT NOT NULL,
                    variety TEXT NOT NULL DEFAULT 'Standard',
                    quantity_kg REAL NOT NULL,
                    facility_id INTEGER NOT NULL,
                    moisture_pct REAL NOT NULL DEFAULT 13.0,
                    grade TEXT NOT NULL DEFAULT 'Grade A',
                    stored_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    unit_cost_kes REAL NOT NULL DEFAULT 40.0,
                    notes TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (facility_id) REFERENCES storage_facilities(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS inventory_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id INTEGER NOT NULL,
                    crop TEXT NOT NULL,
                    action TEXT NOT NULL,
                    delta_kg REAL NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE CASCADE
                );
                """
            )

    def _seed_if_empty(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM storage_facilities").fetchone()[0]
            if count > 0:
                return

            now = datetime.now(timezone.utc)
            now_iso = now.isoformat()

            facilities = [
                ("Main Hermetic Granary", "hermetic_store", "Nakuru North", 10000.0, 18.0, 55.0, 20.5, 58.0, now_iso),
                ("Cold Room A", "cold_room", "Nakuru Packhouse", 3500.0, 8.0, 88.0, 9.2, 86.0, now_iso),
                ("Dry Grain Silo 1", "silo", "Nakuru Central", 15000.0, 20.0, 50.0, 24.5, 67.0, now_iso),
            ]
            conn.executemany(
                """
                INSERT INTO storage_facilities (
                    name, facility_type, location, capacity_kg,
                    target_temp_c, target_humidity_pct, current_temp_c, current_humidity_pct, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                facilities,
            )

            items = [
                ("maize", "H614D Hybrid", 3200.0, 1, 12.8, "Grade A", now_iso, (now + timedelta(days=150)).isoformat(), 42.0, "Stored in PICS hermetic bags"),
                ("beans", "Rosecoco GLP2", 950.0, 1, 13.5, "Grade A", now_iso, (now + timedelta(days=120)).isoformat(), 110.0, "Clean sorted dry beans"),
                ("potatoes", "Shangi", 1400.0, 2, 78.0, "Grade A", now_iso, (now + timedelta(days=21)).isoformat(), 35.0, "Ventilated crates in cold room"),
                ("tomatoes", "Rio Grande", 420.0, 2, 92.0, "Grade B", now_iso, (now + timedelta(days=5)).isoformat(), 55.0, "Needs quick market dispatch"),
                ("sorghum", "Gadam", 1800.0, 3, 14.9, "Grade A", now_iso, (now + timedelta(days=95)).isoformat(), 48.0, "Monitor silo humidity closely"),
            ]
            conn.executemany(
                """
                INSERT INTO inventory_items (
                    crop, variety, quantity_kg, facility_id, moisture_pct,
                    grade, stored_at, expires_at, unit_cost_kes, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                items,
            )

    def list_facilities(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    f.*,
                    COALESCE(SUM(i.quantity_kg), 0.0) AS used_kg
                FROM storage_facilities f
                LEFT JOIN inventory_items i ON i.facility_id = f.id
                GROUP BY f.id
                ORDER BY f.id
                """
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                cap = max(d["capacity_kg"], 1.0)
                d["utilization_pct"] = round((d["used_kg"] / cap) * 100.0, 1)
                d["available_kg"] = round(max(cap - d["used_kg"], 0.0), 2)
                result.append(d)
            return result

    def create_facility(self, payload: StorageFacilityCreate) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO storage_facilities (
                    name, facility_type, location, capacity_kg,
                    target_temp_c, target_humidity_pct, current_temp_c, current_humidity_pct, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.name,
                    payload.facility_type,
                    payload.location,
                    payload.capacity_kg,
                    payload.target_temp_c,
                    payload.target_humidity_pct,
                    payload.current_temp_c if payload.current_temp_c is not None else payload.target_temp_c,
                    payload.current_humidity_pct if payload.current_humidity_pct is not None else payload.target_humidity_pct,
                    now_iso,
                ),
            )
            fid = cur.lastrowid
        return next(f for f in self.list_facilities() if f["id"] == fid)

    def update_facility_conditions(self, facility_id: int, temp_c: float, humidity_pct: float) -> Optional[dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE storage_facilities
                SET current_temp_c = ?, current_humidity_pct = ?, updated_at = ?
                WHERE id = ?
                """,
                (temp_c, humidity_pct, now_iso, facility_id),
            )
            if cur.rowcount == 0:
                return None
        return next((f for f in self.list_facilities() if f["id"] == facility_id), None)

    def list_inventory(self, crop: Optional[str] = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            sql = """
                SELECT
                    i.*,
                    f.name AS facility_name,
                    f.facility_type,
                    f.current_temp_c,
                    f.current_humidity_pct,
                    f.target_temp_c,
                    f.target_humidity_pct
                FROM inventory_items i
                JOIN storage_facilities f ON f.id = i.facility_id
            """
            params: list[Any] = []
            if crop:
                sql += " WHERE LOWER(i.crop) = LOWER(?)"
                params.append(crop)
            sql += " ORDER BY i.expires_at ASC, i.id ASC"
            rows = conn.execute(sql, params).fetchall()

        now = datetime.now(timezone.utc)
        enriched = []
        for r in rows:
            d = dict(r)
            exp = datetime.fromisoformat(d["expires_at"])
            days_left = max((exp - now).days, 0)
            d["days_until_expiry"] = days_left
            d["risk_level"] = self._evaluate_item_risk(d)
            enriched.append(d)
        return enriched

    @staticmethod
    def _evaluate_item_risk(item: dict[str, Any]) -> str:
        days_left = item.get("days_until_expiry", 999)
        crop = str(item.get("crop", "")).lower()
        moisture = float(item.get("moisture_pct", 12.0))
        cur_h = item.get("current_humidity_pct")
        tgt_h = item.get("target_humidity_pct")
        cur_t = item.get("current_temp_c")
        tgt_t = item.get("target_temp_c")

        dry_grains = {"maize", "beans", "sorghum", "millet", "rice", "wheat", "coffee"}
        if days_left <= 7:
            return "HIGH"
        if crop in dry_grains and moisture > 14.0:
            return "HIGH" if moisture > 15.0 else "MEDIUM"
        if cur_h is not None and tgt_h is not None and (cur_h - tgt_h) >= 12.0 and crop in dry_grains:
            return "HIGH"
        if cur_t is not None and tgt_t is not None and (cur_t - tgt_t) >= 4.0:
            return "MEDIUM"
        if days_left <= 21:
            return "MEDIUM"
        return "LOW"

    def add_inventory_item(self, payload: InventoryItemCreate) -> dict[str, Any]:
        facilities = self.list_facilities()
        facility = next((f for f in facilities if f["id"] == payload.facility_id), None)
        if not facility:
            raise ValueError(f"Storage facility id={payload.facility_id} not found")
        if payload.quantity_kg > facility["available_kg"]:
            raise ValueError(
                f"Insufficient capacity in {facility['name']}: available {facility['available_kg']} kg, requested {payload.quantity_kg} kg"
            )

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        exp_iso = (now + timedelta(days=payload.shelf_life_days)).isoformat()

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO inventory_items (
                    crop, variety, quantity_kg, facility_id, moisture_pct,
                    grade, stored_at, expires_at, unit_cost_kes, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.crop.lower().strip(),
                    payload.variety,
                    payload.quantity_kg,
                    payload.facility_id,
                    payload.moisture_pct,
                    payload.grade,
                    now_iso,
                    exp_iso,
                    payload.unit_cost_kes,
                    payload.notes,
                ),
            )
            item_id = cur.lastrowid
            conn.execute(
                """
                INSERT INTO inventory_transactions (item_id, crop, action, delta_kg, notes, created_at)
                VALUES (?, ?, 'restock', ?, ?, ?)
                """,
                (item_id, payload.crop.lower().strip(), payload.quantity_kg, payload.notes or "Initial stock entry", now_iso),
            )

        return next(i for i in self.list_inventory() if i["id"] == item_id)

    def adjust_item_quantity(self, item_id: int, delta_kg: float, action: str = "adjust", notes: str = "") -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM inventory_items WHERE id = ?", (item_id,)).fetchone()
            if not row:
                raise ValueError(f"Inventory item id={item_id} not found")
            current_qty = float(row["quantity_kg"])
            new_qty = current_qty + delta_kg
            if new_qty < 0:
                raise ValueError(f"Cannot reduce stock below 0 kg (current: {current_qty} kg, delta: {delta_kg} kg)")

            if delta_kg > 0:
                facility = next(f for f in self.list_facilities() if f["id"] == row["facility_id"])
                if delta_kg > facility["available_kg"]:
                    raise ValueError(f"Exceeds facility capacity ({facility['available_kg']} kg available)")

            now_iso = datetime.now(timezone.utc).isoformat()
            conn.execute("UPDATE inventory_items SET quantity_kg = ? WHERE id = ?", (round(new_qty, 2), item_id))
            conn.execute(
                """
                INSERT INTO inventory_transactions (item_id, crop, action, delta_kg, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (item_id, row["crop"], action, delta_kg, notes, now_iso),
            )

        return next(i for i in self.list_inventory() if i["id"] == item_id)

    def dispatch_crop_fifo(self, crop: str, quantity_kg: float, action: str = "dispatch", notes: str = "") -> dict[str, Any]:
        """Dispatch quantity using FEFO/FIFO (earliest expiry first)."""
        items = [i for i in self.list_inventory(crop=crop) if i["quantity_kg"] > 0]
        total_avail = sum(i["quantity_kg"] for i in items)
        if quantity_kg <= 0:
            raise ValueError("Dispatch quantity must be positive")
        if total_avail < quantity_kg:
            raise ValueError(f"Insufficient {crop} stock: available {total_avail} kg, requested {quantity_kg} kg")

        remaining = quantity_kg
        dispatched_from = []
        for item in items:
            if remaining <= 0:
                break
            take = min(item["quantity_kg"], remaining)
            self.adjust_item_quantity(item["id"], -take, action=action, notes=notes or f"FEFO {action}")
            dispatched_from.append({"item_id": item["id"], "facility": item["facility_name"], "taken_kg": take})
            remaining = round(remaining - take, 2)

        return {"crop": crop, "dispatched_kg": quantity_kg, "batches": dispatched_from}

    def recent_transactions(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM inventory_transactions ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def summary_metrics(self) -> dict[str, Any]:
        facilities = self.list_facilities()
        items = self.list_inventory()
        total_capacity = sum(f["capacity_kg"] for f in facilities)
        total_used = sum(f["used_kg"] for f in facilities)
        total_value_kes = sum(i["quantity_kg"] * i["unit_cost_kes"] for i in items)
        high_risk = [i for i in items if i["risk_level"] == "HIGH"]
        medium_risk = [i for i in items if i["risk_level"] == "MEDIUM"]
        return {
            "total_facilities": len(facilities),
            "total_batches": len(items),
            "total_capacity_kg": round(total_capacity, 2),
            "total_used_kg": round(total_used, 2),
            "overall_utilization_pct": round((total_used / max(total_capacity, 1.0)) * 100.0, 1),
            "estimated_stock_value_kes": round(total_value_kes, 2),
            "high_risk_batches": high_risk,
            "medium_risk_batches": medium_risk,
        }
