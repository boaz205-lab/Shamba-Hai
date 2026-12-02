from __future__ import annotations

import base64
from pathlib import Path
import struct
import sys
import zlib

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import (
    FarmerQuery,
    ImageTelemetry,
    InventoryAdjustRequest,
    InventoryItemCreate,
    StorageConditionUpdate,
)
from app.orchestrator import FarmerOrchestrator
from app.services.free_apis import FreeAgriAPIs
from app.services.http_client import ResilientHttpClient
from app.storage.db import InventoryStorageDB
from main import create_app


def make_offline_orchestrator(tmp_path: Path) -> FarmerOrchestrator:
    http = ResilientHttpClient(timeout_seconds=0.01)
    http.get_json = lambda *args, **kwargs: None  # type: ignore[method-assign]
    apis = FreeAgriAPIs(http_client=http)
    db = InventoryStorageDB(db_path=tmp_path / "shamba_test.db")
    return FarmerOrchestrator(apis=apis, db=db)


def make_tiny_png_b64() -> str:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
    idat = chunk(b"IDAT", zlib.compress(b"\x00\x20\xa0\x20\x20\xa0\x20\x00\x20\xa0\x20\x20\xa0\x20"))
    iend = chunk(b"IEND", b"")
    png = b"\x89PNG\r\n\x1a\n" + ihdr + idat + iend
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def test_shamba_hai_routes_and_eight_bilingual_agents(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    app = create_app(orchestrator=orch)

    route_paths = {r.path for r in app.routes}
    assert {
        "/health", "/ask", "/api/ask", "/api/identify-image",
        "/api/agents", "/api/inventory", "/api/storage/facilities",
    }.issubset(route_paths)

    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}
    health = handlers["/health"]()
    assert health["status"] == "ok"
    assert health["agents"] == 8

    agents = handlers["/api/agents"]()["agents"]
    assert len(agents) == 8

    cases = [
        ("Which avocado varieties fit Murang'a climate?", "en", "crop_intel_agent", "avocado"),
        ("Angalia hali ya ghala langu", "sw", "inventory_agent", None),
        ("How to plant groundnuts, spacing, depth and intercropping?", "en", "advisory_agent", "groundnuts"),
        ("Jinsi ya kupanda vitunguu na ratiba ya mbolea", "sw", "advisory_agent", "onions"),
        ("What is the market price of beans in Nairobi?", "en", "market_intel_agent", "beans"),
        ("Utabiri wa hali ya hewa Eldoret wiki hii", "sw", "weather_climate_agent", None),
        ("My maize leaves have holes and fall armyworm", "en", "pest_disease_agent", "maize"),
        ("Kipimo cha udongo pH na umwagiliaji wa viazi", "sw", "soil_irrigation_agent", "potatoes"),
        ("Tambua picha hii ya ndengu", "sw", "image_id_agent", "green_grams"),
    ]
    for query, exp_lang, exp_agent, exp_crop in cases:
        res = handlers["/ask"](FarmerQuery(query=query))
        assert res.language == exp_lang
        assert res.routing.selected_agent == exp_agent
        if exp_crop:
            assert res.routing.extracted_crop == exp_crop
        assert len(res.answer) > 30


def test_image_identification_upload_and_telemetry(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    png_data_url = make_tiny_png_b64()
    res = handlers["/api/identify-image"](
        FarmerQuery(
            query="Picha hii ya nyanya ina madoa meusi",
            image_base64=png_data_url,
            image_filename="nyanya_leaf.png",
            image_stats=ImageTelemetry(
                width=2, height=2, green_pct=45.0, yellow_pct=15.0, brown_dark_pct=28.0, white_pale_pct=12.0
            ),
        )
    )
    assert res.language == "sw"
    assert res.routing.selected_agent == "image_id_agent"
    assert res.primary_result.data["mime"] == "image/png"
    assert res.primary_result.data["width"] == 2
    assert res.primary_result.data["severity"] == "HIGH"
    assert "nyanya_leaf.png" in res.answer

    healthy_res = handlers["/ask"](
        FarmerQuery(
            query="",
            image_base64=png_data_url,
            image_filename="cassava_plot.png",
            image_stats=ImageTelemetry(
                width=2, height=2, green_pct=82.0, yellow_pct=5.0, brown_dark_pct=3.0, white_pale_pct=10.0
            ),
        )
    )
    assert healthy_res.routing.selected_agent == "image_id_agent"
    assert healthy_res.routing.extracted_crop == "cassava"
    assert healthy_res.primary_result.data["severity"] == "LOW"


def test_shamba_hai_inventory_storage_endpoints(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    added = handlers["/api/inventory"](
        InventoryItemCreate(crop="beans", quantity_kg=120.0, facility_id=1, moisture_pct=12.4)
    )
    item_id = added["item"]["id"]
    assert added["item"]["quantity_kg"] == 120.0

    adjusted = handlers["/api/inventory/{item_id}/adjust"](
        item_id, InventoryAdjustRequest(delta_kg=-20.0, action="sell", notes="Market dispatch")
    )
    assert adjusted["item"]["quantity_kg"] == 100.0

    updated_fac = handlers["/api/storage/facilities/{facility_id}/conditions"](
        1, StorageConditionUpdate(current_temp_c=18.5, current_humidity_pct=54.0)
    )
    assert updated_fac["facility"]["current_humidity_pct"] == 54.0
