from __future__ import annotations

import base64
from dataclasses import replace
from pathlib import Path
import struct
import sys
import zlib

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.config as cfg_mod
from app.models import (
    FarmStartupConfigUpdate,
    FarmEnvironmentSyncRequest,
    FarmInventoryCreate,
    FarmRecordCreate,
    FarmerQuery,
    ImageTelemetry,
    InventoryAdjustRequest,
    InventoryItemCreate,
    SaleCreate,
    StorageConditionUpdate,
    StorageFacilityCreate,
    VeterinaryCheckupCreate,
)
from app.orchestrator import FarmerOrchestrator
from app.services.free_apis import FreeAgriAPIs
from app.services.http_client import ResilientHttpClient
from app.services.open_vision import OpenSourcePlantVision
from app.storage.db import InventoryStorageDB
from main import create_app


def make_offline_orchestrator(tmp_path: Path) -> FarmerOrchestrator:
    http = ResilientHttpClient(timeout_seconds=0.01)
    http.get_json = lambda *args, **kwargs: None  # type: ignore[method-assign]
    apis = FreeAgriAPIs(http_client=http)
    db = InventoryStorageDB(db_path=tmp_path / "shamba_test.db")
    vision = OpenSourcePlantVision(
        model_dir=tmp_path / "models",
        plantclef_dir=tmp_path / "plantclef",
        allow_auto_download=False,
    )
    return FarmerOrchestrator(apis=apis, db=db, vision=vision)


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
    assert health["agents"] == 9

    agents = handlers["/api/agents"]()["agents"]
    assert len(agents) == 9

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

    facility = handlers["/api/storage/facilities"](
        StorageFacilityCreate(name="Test Store", capacity_kg=500.0)
    )["facility"]
    added = handlers["/api/inventory"](
        InventoryItemCreate(crop="beans", quantity_kg=120.0, facility_id=facility["id"], moisture_pct=12.4)
    )
    item_id = added["item"]["id"]
    assert added["item"]["quantity_kg"] == 120.0

    adjusted = handlers["/api/inventory/{item_id}/adjust"](
        item_id, InventoryAdjustRequest(delta_kg=-20.0, action="sell", notes="Market dispatch")
    )
    assert adjusted["item"]["quantity_kg"] == 100.0

    updated_fac = handlers["/api/storage/facilities/{facility_id}/conditions"](
        facility["id"], StorageConditionUpdate(current_temp_c=18.5, current_humidity_pct=54.0)
    )
    assert updated_fac["facility"]["current_humidity_pct"] == 54.0


def test_old_demo_storage_rows_are_removed_without_deleting_farmer_stock(tmp_path: Path):
    db_path = tmp_path / "legacy_storage.db"
    db = InventoryStorageDB(db_path=db_path)
    facility = db.create_facility(StorageFacilityCreate(name="Main Hermetic Granary", capacity_kg=10000.0))
    db.add_inventory_item(
        InventoryItemCreate(
            crop="maize",
            variety="H614D Hybrid",
            quantity_kg=3200.0,
            facility_id=facility["id"],
            notes="Stored in PICS hermetic bags",
        )
    )
    db.add_inventory_item(
        InventoryItemCreate(
            crop="maize",
            variety="H614D Hybrid",
            quantity_kg=100.0,
            facility_id=facility["id"],
            notes="Farmer's own stock",
        )
    )

    migrated_db = InventoryStorageDB(db_path=db_path)
    items = migrated_db.list_inventory(crop="maize")
    assert len(items) == 1
    assert items[0]["quantity_kg"] == 100.0
    assert items[0]["notes"] == "Farmer's own stock"


def test_farm_records_sales_vet_environment_and_inventory_persist_without_seed_data(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        cfg_mod,
        "settings",
        replace(cfg_mod.settings, config_path=tmp_path / "farm_config.json"),
    )
    orch = make_offline_orchestrator(tmp_path)
    orch.apis.get_soilgrids_properties = lambda *_: {  # type: ignore[method-assign]
        "live": True, "api": "Soil source", "ph": 6.4, "clay_pct": 24.0,
    }
    orch.apis.get_weather_and_soil_moisture = lambda *_: {  # type: ignore[method-assign]
        "live": True, "api": "Weather source", "current": {"temperature_2m": 22.0},
    }
    orch.apis.get_nasa_power_agro = lambda *_: {  # type: ignore[method-assign]
        "live": False, "api": "Climate fallback", "avg_temp_c": 20.0,
    }
    app = create_app(orchestrator=orch)
    handlers = {
        (route.path, method): route.endpoint
        for route in app.routes
        if hasattr(route, "endpoint")
        for method in (route.methods or set())
    }

    assert handlers[("/api/storage/facilities", "GET")]()["facilities"] == []
    assert handlers[("/api/inventory", "GET")]()["items"] == []

    animal_record = handlers[("/api/farm/records", "POST")](FarmRecordCreate(
        farm_type="animals", name="Chicken", quantity=25, category="kienyeji", purpose="commercial"
    ))["record"]
    crop_record = handlers[("/api/farm/records", "POST")](FarmRecordCreate(
        farm_type="crops", name="Maize", quantity=2.5, purpose="domestic"
    ))["record"]
    assert animal_record["category"] == "kienyeji"
    assert crop_record["quantity"] == 2.5

    checkup = handlers[("/api/farm/veterinary-checkups", "POST")](VeterinaryCheckupCreate(
        farm_record_id=animal_record["id"],
        checkup_date="2026-01-10",
        vet_comments="Vaccinated; healthy.",
        next_checkup_date="2026-07-10",
    ))["checkup"]
    assert checkup["vet_comments"] == "Vaccinated; healthy."
    assert checkup["next_checkup_date"] == "2026-07-10"

    sale = handlers[("/api/sales", "POST")](SaleCreate(product="Eggs", quantity=12, unit="dozen", unit_cost=300, sale_date="2026-01-11"))["sale"]
    assert sale["gross_cost"] == 3600

    supply = handlers[("/api/farm/inventory", "POST")](FarmInventoryCreate(item_name="Layer mash", category="feed", quantity=50, unit="kg"))["item"]
    assert supply["quantity"] == 50

    saved_config = handlers[("/api/config", "POST")](
        FarmStartupConfigUpdate(location="Njoro", lat=-0.3335, lon=35.9431, geocode_if_location_only=False)
    )
    snapshot = handlers[("/api/farm/environment/sync", "POST")](FarmEnvironmentSyncRequest(soil_type="Loam"))["snapshot"]
    assert snapshot["location"] == saved_config.location
    assert snapshot["soil_data"]["ph"] == 6.4
    assert snapshot["climate_data"]["weather"]["current"]["temperature_2m"] == 22.0
    assert "Climate fallback" not in snapshot["sources"]


def test_local_geocoding_and_startup_prompt_config(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        cfg_mod,
        "settings",
        replace(cfg_mod.settings, config_path=tmp_path / "farm_config.json"),
    )
    orch = make_offline_orchestrator(tmp_path)
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    # Sub-county gazetteer resolution
    geo_njoro = orch.apis.geocode_location("Njoro")
    assert geo_njoro["precision"] == "local_gazetteer"
    assert round(geo_njoro["lat"], 2) == -0.33

    # Direct GPS string resolution
    geo_gps = orch.apis.geocode_location("-0.4832, 37.1274")
    assert geo_gps["precision"] == "gps"
    assert geo_gps["lat"] == -0.4832
    assert geo_gps["lon"] == 37.1274

    # Persist startup configuration via /api/config
    saved = handlers["/api/config"](
        FarmStartupConfigUpdate(
            location="Njoro",
            currency="KES",
            language="sw",
            farm_type="Horticulture & Vegetables",
            custom_prompt_context="Ekari 2, udongo mwekundu wa volkano",
            starter_prompt="Utabiri wa mvua Njoro",
        )
    )
    assert saved.configured_on_startup is True
    assert "Njoro" in saved.location
    assert saved.farm_type == "Horticulture & Vegetables"
    assert saved.custom_prompt_context == "Ekari 2, udongo mwekundu wa volkano"

    # Subsequent query without location/language picks up saved local coordinates, farm type & context
    res = handlers["/ask"](FarmerQuery(query="Weather forecast this week"))
    assert res.language == "sw"
    assert "Njoro" in res.answer
    assert "Horticulture & Vegetables" in res.answer
    assert "Ekari 2, udongo mwekundu wa volkano" in res.answer


def test_open_source_onnx_vision_crop_and_disease_inference(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    # Stub OpenSourcePlantVision.classify to simulate an ONNX prediction on an unlabelled filename
    orch.agents["image_id_agent"].vision.classify = lambda _raw_bytes: {  # type: ignore[attr-defined, method-assign]
        "available": True,
        "model": "onnx-community/mobilenet_v2_1.0_224-plant-disease-identification-ONNX",
        "top_label": "Tomato with Late Blight",
        "confidence": 0.912,
        "is_healthy": False,
        "inferred_crop": "tomatoes",
        "top_predictions": [
            {"label": "Tomato with Late Blight", "confidence": 0.912},
            {"label": "Tomato with Early Blight", "confidence": 0.061},
            {"label": "Potato with Late Blight", "confidence": 0.018},
        ],
        "species_predictions": [],
    }
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    res = handlers["/api/identify-image"](
        FarmerQuery(
            query="",
            image_base64=make_tiny_png_b64(),
            image_filename="IMG_20261202.png",
        )
    )
    assert res.routing.selected_agent == "image_id_agent"
    assert res.primary_result.data["inferred_crop"] == "tomatoes"
    assert res.primary_result.data["severity"] == "HIGH"
    assert "Tomato with Late Blight (91.2%)" in res.answer
    assert any("Open-Source ONNX" in api for api in res.primary_result.apis_used)


def test_realtime_plant_identification_and_species_mapping(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    assert OpenSourcePlantVision.infer_crop_from_scientific("Phaseolus vulgaris L.") == "beans"
    assert OpenSourcePlantVision.infer_crop_from_scientific("Coffea arabica L.") == "coffee"
    assert OpenSourcePlantVision.infer_crop_from_scientific("Manihot esculenta Crantz") == "cassava"

    orch.agents["image_id_agent"].vision.classify = lambda _raw_bytes: {  # type: ignore[attr-defined, method-assign]
        "available": True,
        "model": "onnx-community/mobilenet_v2_1.0_224-plant-disease-identification-ONNX",
        "species_model": "PlantNet/mobilenetv4-conv-s-plantclef2024",
        "top_label": "Healthy Soybean Plant",
        "confidence": 0.72,
        "is_healthy": True,
        "inferred_crop": "beans",
        "top_predictions": [{"label": "Healthy Soybean Plant", "confidence": 0.72}],
        "species_predictions": [
            {"species": "Phaseolus vulgaris L.", "genus": "Phaseolus", "family": "Fabaceae", "confidence": 0.89}
        ],
        "inference_ms": 42.5,
    }
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}
    rt = handlers["/api/identify-realtime"](
        FarmerQuery(
            query="",
            image_base64=make_tiny_png_b64(),
            image_filename="live_scan.jpg",
        )
    )
    assert rt["crop"] == "beans"
    assert rt["severity"] == "LOW"
    assert rt["inference_ms"] == 42.5
    assert rt["species_model_active"] is True
    assert rt["species_predictions"][0]["species"] == "Phaseolus vulgaris L."


def test_combined_multi_crop_queries_and_symptoms_and_dairy_poultry(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    # 1. Combined multi-crop query
    combined_res = handlers["/ask"](FarmerQuery(query="how to plant ,maize, beans and cassava"))
    assert combined_res.routing.selected_agent == "advisory_agent"
    assert combined_res.routing.extracted_crops == ["maize", "beans", "cassava"]
    assert "Maize" in combined_res.answer
    assert "Beans" in combined_res.answer
    assert "Cassava" in combined_res.answer
    assert "Combined Multi-Crop Plan" in combined_res.answer

    # 2. Crop symptom recognition linked to diseases
    sym_res = handlers["/ask"](
        FarmerQuery(query="My tomatoes have dark spots and white mold under leaf")
    )
    assert sym_res.routing.selected_agent == "pest_disease_agent"
    assert sym_res.primary_result.data["issue"] == "late_blight"
    assert "dark spots" in sym_res.primary_result.data["matched_symptoms"]

    # 3. Dairy & poultry management + symptom recognition
    dairy_res = handlers["/ask"](
        FarmerQuery(query="My dairy cow has a swollen udder and clots in milk")
    )
    assert dairy_res.routing.selected_agent == "dairy_poultry_agent"
    assert dairy_res.primary_result.data["symptom_matches"][0]["key"] == "mastitis"
    assert len(dairy_res.primary_result.alerts) >= 1

    poultry_res = handlers["/ask"](
        FarmerQuery(query="Jinsi ya ufugaji wa kuku wa mayai na ratiba ya chanjo")
    )
    assert poultry_res.language == "sw"
    assert poultry_res.routing.selected_agent == "dairy_poultry_agent"
    assert "Vifaranga" in poultry_res.answer or "Layers" in poultry_res.answer

    # 4. Follow-up questions on unclear input & previous_query refinement
    vague_res = handlers["/ask"](FarmerQuery(query="how to plant"))
    assert vague_res.needs_clarification is True
    assert vague_res.clarity_score < 0.65
    assert len(vague_res.follow_up_questions) >= 1
    assert "maize" not in vague_res.primary_result.answer.lower()

    refined_res = handlers["/ask"](
        FarmerQuery(query="beans and cassava", previous_query="how to plant")
    )
    assert refined_res.routing.extracted_crops == ["beans", "cassava"]
    assert "Beans" in refined_res.answer and "Cassava" in refined_res.answer


def test_unclear_market_and_inventory_requests_do_not_assume_maize(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)

    market_res = orch.handle_query(
        FarmerQuery(query="What are the market prices?", use_llm_enhancement=False)
    )
    assert market_res.routing.selected_agent == "market_intel_agent"
    assert market_res.needs_clarification is True
    assert "maize" not in market_res.primary_result.answer.lower()

    before = orch.db.list_inventory()
    inventory_res = orch.handle_query(
        FarmerQuery(query="Add 100 kg to storage", use_llm_enhancement=False)
    )
    assert inventory_res.routing.selected_agent == "inventory_agent"
    assert "maize" not in inventory_res.primary_result.answer.lower()
    assert orch.db.list_inventory() == before

    disease_res = orch.handle_query(
        FarmerQuery(query="What disease is affecting my crop?", use_llm_enhancement=False)
    )
    assert disease_res.routing.selected_agent == "pest_disease_agent"
    assert "maize" not in disease_res.primary_result.answer.lower()


def test_agent_requested_input_keeps_followup_open_and_uses_reply_context(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    orch.db.create_facility(StorageFacilityCreate(name="Farmer store", capacity_kg=1000.0))
    before = orch.db.list_inventory()

    first = orch.handle_query(
        FarmerQuery(query="Add 100 kg to storage", use_llm_enhancement=False)
    )
    assert first.needs_clarification is True
    assert first.follow_up_questions
    assert "Which crop" in first.follow_up_questions[0]
    assert orch.db.list_inventory() == before

    beans_before = sum(item["quantity_kg"] for item in orch.db.list_inventory(crop="beans"))
    resolved = orch.handle_query(
        FarmerQuery(
            query="beans",
            previous_query=first.query,
            use_llm_enhancement=False,
        )
    )
    assert resolved.needs_clarification is False
    beans_after = sum(item["quantity_kg"] for item in orch.db.list_inventory(crop="beans"))
    assert beans_after == beans_before + 100


def test_image_id_returns_not_sure_instead_of_maize_default(tmp_path: Path):
    orch = make_offline_orchestrator(tmp_path)
    app = create_app(orchestrator=orch)
    handlers = {r.path: r.endpoint for r in app.routes if hasattr(r, "endpoint")}

    res = handlers["/api/identify-image"](
        FarmerQuery(
            query="",
            image_base64=make_tiny_png_b64(),
            image_filename="unknown_leaf.png",
        )
    )
    assert res.routing.selected_agent == "image_id_agent"
    assert res.primary_result.data["inferred_crop"] is None
    assert "Not sure" in res.answer
    assert "Maize" not in res.answer

    rt = handlers["/api/identify-realtime"](
        FarmerQuery(
            query="",
            image_base64=make_tiny_png_b64(),
            image_filename="unknown_leaf.png",
        )
    )
    assert rt["crop"] == "unknown"
    assert "Not sure" in rt["crop_label"]
    assert "Not sure" in rt["finding"]



