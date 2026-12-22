from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import settings
from app.models import (
    FarmInventoryCreate,
    FarmRecordCreate,
    InventoryItemCreate,
    SaleCreate,
    StorageFacilityCreate,
    VeterinaryCheckupCreate,
)


class InventoryStorageDB:
    """SQLite repository for farm inventory batches and storage facility management."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path or settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._remove_demo_seed_data()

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

                CREATE TABLE IF NOT EXISTS farm_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farm_type TEXT NOT NULL CHECK (farm_type IN ('animals', 'crops')),
                    name TEXT NOT NULL,
                    quantity REAL NOT NULL CHECK (quantity > 0),
                    category TEXT,
                    purpose TEXT NOT NULL CHECK (purpose IN ('commercial', 'domestic')),
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS veterinary_checkups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    farm_record_id INTEGER NOT NULL,
                    checkup_date TEXT NOT NULL,
                    vet_comments TEXT NOT NULL,
                    next_checkup_date TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (farm_record_id) REFERENCES farm_records(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS farm_environment_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    soil_type TEXT,
                    soil_data_json TEXT NOT NULL,
                    climate_data_json TEXT NOT NULL,
                    sources_json TEXT NOT NULL,
                    captured_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sales (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product TEXT NOT NULL,
                    quantity REAL NOT NULL CHECK (quantity > 0),
                    unit TEXT NOT NULL,
                    unit_cost REAL NOT NULL CHECK (unit_cost >= 0),
                    gross_cost REAL NOT NULL CHECK (gross_cost >= 0),
                    sale_date TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS farm_inventory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_name TEXT NOT NULL,
                    category TEXT NOT NULL CHECK (category IN ('feed', 'fertilizer')),
                    quantity REAL NOT NULL CHECK (quantity > 0),
                    unit TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _remove_demo_seed_data(self) -> None:
        """Remove the exact sample batches and facilities added by older releases."""
        with self._connect() as conn:
            sample_batches = (
                ("maize", "H614D Hybrid", 3200.0, "Stored in PICS hermetic bags"),
                ("beans", "Rosecoco GLP2", 950.0, "Clean sorted dry beans"),
                ("potatoes", "Shangi", 1400.0, "Ventilated crates in cold room"),
                ("tomatoes", "Rio Grande", 420.0, "Needs quick market dispatch"),
                ("sorghum", "Gadam", 1800.0, "Monitor silo humidity closely"),
            )
            conn.executemany(
                """
                DELETE FROM inventory_items
                WHERE LOWER(crop) = LOWER(?) AND variety = ? AND quantity_kg = ? AND notes = ?
                  AND facility_id IN (
                    SELECT id FROM storage_facilities
                    WHERE name IN ('Main Hermetic Granary', 'Cold Room A', 'Dry Grain Silo 1')
                  )
                """,
                sample_batches,
            )
            conn.execute(
                """
                DELETE FROM storage_facilities
                WHERE name IN ('Main Hermetic Granary', 'Cold Room A', 'Dry Grain Silo 1')
                  AND NOT EXISTS (
                    SELECT 1 FROM inventory_items WHERE facility_id = storage_facilities.id
                  )
                """
            )

    @staticmethod
    def _record_dict(row: sqlite3.Row) -> dict[str, Any]:
        return dict(row)

    def list_farm_records(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM farm_records ORDER BY id DESC").fetchall()
            return [self._record_dict(row) for row in rows]

    def create_farm_record(self, payload: FarmRecordCreate) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO farm_records (farm_type, name, quantity, category, purpose, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.farm_type,
                    payload.name.strip(),
                    payload.quantity,
                    payload.category,
                    payload.purpose,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            row = conn.execute("SELECT * FROM farm_records WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._record_dict(row)

    def list_veterinary_checkups(self, farm_record_id: Optional[int] = None) -> list[dict[str, Any]]:
        sql = """
            SELECT v.*, f.name AS animal_name
            FROM veterinary_checkups v
            JOIN farm_records f ON f.id = v.farm_record_id
        """
        params: tuple[Any, ...] = ()
        if farm_record_id is not None:
            sql += " WHERE v.farm_record_id = ?"
            params = (farm_record_id,)
        sql += " ORDER BY v.checkup_date DESC, v.id DESC"
        with self._connect() as conn:
            return [self._record_dict(row) for row in conn.execute(sql, params).fetchall()]

    def create_veterinary_checkup(self, payload: VeterinaryCheckupCreate) -> dict[str, Any]:
        with self._connect() as conn:
            farm_record = conn.execute(
                "SELECT farm_type FROM farm_records WHERE id = ?", (payload.farm_record_id,)
            ).fetchone()
            if not farm_record or farm_record["farm_type"] != "animals":
                raise ValueError(f"Animal farm record id={payload.farm_record_id} not found")
            cur = conn.execute(
                """
                INSERT INTO veterinary_checkups (
                    farm_record_id, checkup_date, vet_comments, next_checkup_date, created_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    payload.farm_record_id,
                    payload.checkup_date.isoformat(),
                    payload.vet_comments.strip(),
                    payload.next_checkup_date.isoformat(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            row = conn.execute(
                """
                SELECT v.*, f.name AS animal_name FROM veterinary_checkups v
                JOIN farm_records f ON f.id = v.farm_record_id WHERE v.id = ?
                """,
                (cur.lastrowid,),
            ).fetchone()
            return self._record_dict(row)

    def list_environment_snapshots(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM farm_environment_snapshots ORDER BY captured_at DESC, id DESC"
            ).fetchall()
            result = []
            for row in rows:
                record = self._record_dict(row)
                record["soil_data"] = json.loads(record.pop("soil_data_json"))
                record["climate_data"] = json.loads(record.pop("climate_data_json"))
                record["sources"] = json.loads(record.pop("sources_json"))
                result.append(record)
            return result

    def create_environment_snapshot(
        self,
        *,
        location: str,
        latitude: float,
        longitude: float,
        soil_type: Optional[str],
        soil_data: dict[str, Any],
        climate_data: dict[str, Any],
        sources: list[str],
    ) -> dict[str, Any]:
        captured_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO farm_environment_snapshots (
                    location, latitude, longitude, soil_type, soil_data_json,
                    climate_data_json, sources_json, captured_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    location,
                    latitude,
                    longitude,
                    soil_type.strip() if soil_type else None,
                    json.dumps(soil_data),
                    json.dumps(climate_data),
                    json.dumps(sources),
                    captured_at,
                ),
            )
            row = conn.execute(
                "SELECT * FROM farm_environment_snapshots WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            record = self._record_dict(row)
            record["soil_data"] = json.loads(record.pop("soil_data_json"))
            record["climate_data"] = json.loads(record.pop("climate_data_json"))
            record["sources"] = json.loads(record.pop("sources_json"))
            return record

    def list_sales(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM sales ORDER BY sale_date DESC, id DESC").fetchall()
            return [self._record_dict(row) for row in rows]

    def create_sale(self, payload: SaleCreate) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO sales (product, quantity, unit, unit_cost, gross_cost, sale_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.product.strip(),
                    payload.quantity,
                    payload.unit,
                    payload.unit_cost,
                    round(payload.quantity * payload.unit_cost, 2),
                    payload.sale_date.isoformat(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            return self._record_dict(
                conn.execute("SELECT * FROM sales WHERE id = ?", (cur.lastrowid,)).fetchone()
            )

    def list_farm_inventory(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM farm_inventory ORDER BY id DESC").fetchall()
            return [self._record_dict(row) for row in rows]

    def create_farm_inventory_item(self, payload: FarmInventoryCreate) -> dict[str, Any]:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO farm_inventory (item_name, category, quantity, unit, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    payload.item_name.strip(),
                    payload.category,
                    payload.quantity,
                    payload.unit,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            return self._record_dict(
                conn.execute("SELECT * FROM farm_inventory WHERE id = ?", (cur.lastrowid,)).fetchone()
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
