from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.agents.image_id_agent import ImageIdentificationAgent
from app.config import get_runtime_config, save_runtime_config
from app.models import (
    FarmEnvironmentSyncRequest,
    FarmInventoryCreate,
    FarmRecordCreate,
    FarmStartupConfig,
    FarmStartupConfigUpdate,
    FarmerQuery,
    InventoryAdjustRequest,
    InventoryItemCreate,
    OrchestratorResponse,
    SaleCreate,
    StorageConditionUpdate,
    StorageFacilityCreate,
    VeterinaryCheckupCreate,
)
from app.orchestrator import FarmerOrchestrator


def create_app(orchestrator: Optional[FarmerOrchestrator] = None) -> FastAPI:
    orch = orchestrator or FarmerOrchestrator()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        img_agent = orch.agents.get("image_id_agent")
        if isinstance(img_agent, ImageIdentificationAgent):
            img_agent.vision.warmup()
        yield

    app = FastAPI(
        title="Shamba-Hai",
        description="Shamba-Hai bilingual (EN / SW) agricultural intelligence backend with 9 specialized agents, real-time ONNX plant identification, symptom triage, dairy & poultry advisory, and storage management.",
        version="1.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "agents": len(orch.agents), "languages": ["en", "sw"]}

    @app.get("/api/agents")
    def list_agents() -> dict[str, object]:
        return {"agents": orch.list_agents()}

    @app.get("/api/config", response_model=FarmStartupConfig)
    def read_startup_config() -> FarmStartupConfig:
        return FarmStartupConfig(**get_runtime_config())

    @app.post("/api/config", response_model=FarmStartupConfig)
    def update_startup_config(payload: FarmStartupConfigUpdate) -> FarmStartupConfig:
        updates = payload.model_dump(exclude_none=True, exclude={"geocode_if_location_only"})
        if payload.location and payload.geocode_if_location_only and (payload.lat is None or payload.lon is None):
            geo = orch.apis.geocode_location(payload.location)
            updates["location"] = geo["label"]
            updates["lat"] = geo["lat"]
            updates["lon"] = geo["lon"]
        elif payload.lat is not None and payload.lon is not None:
            updates["lat"] = round(float(payload.lat), 4)
            updates["lon"] = round(float(payload.lon), 4)
        saved = save_runtime_config(updates)
        return FarmStartupConfig(**saved)

    @app.get("/api/farm/records")
    def get_farm_records() -> dict[str, object]:
        return {"records": orch.db.list_farm_records()}

    @app.post("/api/farm/records")
    def create_farm_record(payload: FarmRecordCreate) -> dict[str, object]:
        return {"record": orch.db.create_farm_record(payload)}

    @app.get("/api/farm/veterinary-checkups")
    def get_veterinary_checkups(farm_record_id: Optional[int] = None) -> dict[str, object]:
        return {"checkups": orch.db.list_veterinary_checkups(farm_record_id)}

    @app.post("/api/farm/veterinary-checkups")
    def create_veterinary_checkup(payload: VeterinaryCheckupCreate) -> dict[str, object]:
        try:
            return {"checkup": orch.db.create_veterinary_checkup(payload)}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/farm/environment")
    def get_farm_environment() -> dict[str, object]:
        return {"snapshots": orch.db.list_environment_snapshots()}

    @app.post("/api/farm/environment/sync")
    def sync_farm_environment(payload: FarmEnvironmentSyncRequest) -> dict[str, object]:
        cfg = get_runtime_config()
        lat = float(cfg["lat"])
        lon = float(cfg["lon"])
        soil = orch.apis.get_soilgrids_properties(lat, lon)
        weather = orch.apis.get_weather_and_soil_moisture(lat, lon)
        climate = orch.apis.get_nasa_power_agro(lat, lon)

        soil_data = {key: value for key, value in soil.items() if key not in {"live", "api"}}
        climate_data: dict[str, object] = {}
        sources = []
        if payload.soil_type:
            sources.append("Farmer-entered soil type")
        if soil.get("live"):
            sources.append(str(soil.get("api", "Soil data API")))
        else:
            soil_data = {}
        if weather.get("live"):
            climate_data["weather"] = {
                key: value for key, value in weather.items() if key not in {"live", "api"}
            }
            sources.append(str(weather.get("api", "Weather API")))
        if climate.get("live"):
            climate_data["agroclimate"] = {
                key: value for key, value in climate.items() if key not in {"live", "api"}
            }
            sources.append(str(climate.get("api", "Agroclimate API")))

        if not sources and not payload.soil_type:
            raise HTTPException(
                status_code=503,
                detail="No live soil or climate data is available for this location right now.",
            )

        snapshot = orch.db.create_environment_snapshot(
            location=str(cfg["location"]),
            latitude=lat,
            longitude=lon,
            soil_type=payload.soil_type,
            soil_data=soil_data,
            climate_data=climate_data,
            sources=sources,
        )
        return {"snapshot": snapshot}

    @app.get("/api/sales")
    def get_sales() -> dict[str, object]:
        return {"sales": orch.db.list_sales()}

    @app.post("/api/sales")
    def create_sale(payload: SaleCreate) -> dict[str, object]:
        return {"sale": orch.db.create_sale(payload)}

    @app.get("/api/farm/inventory")
    def get_farm_inventory() -> dict[str, object]:
        return {"items": orch.db.list_farm_inventory()}

    @app.post("/api/farm/inventory")
    def create_farm_inventory_item(payload: FarmInventoryCreate) -> dict[str, object]:
        return {"item": orch.db.create_farm_inventory_item(payload)}

    @app.post("/ask", response_model=OrchestratorResponse)
    @app.post("/api/ask", response_model=OrchestratorResponse)
    @app.post("/api/identify-image", response_model=OrchestratorResponse)
    def ask_farmer_ai(payload: FarmerQuery) -> OrchestratorResponse:
        if not payload.query.strip() and not payload.image_base64:
            raise HTTPException(status_code=422, detail="Provide either a text query or an uploaded image.")
        try:
            return orch.handle_query(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/identify-realtime")
    def identify_plant_realtime(payload: FarmerQuery) -> dict[str, object]:
        if not payload.image_base64:
            raise HTTPException(status_code=422, detail="Provide image_base64 for real-time identification.")
        img_agent = orch.agents.get("image_id_agent")
        if not isinstance(img_agent, ImageIdentificationAgent):
            raise HTTPException(status_code=500, detail="image_id_agent unavailable")
        try:
            cfg = get_runtime_config()
            lang = payload.language or (cfg.get("language") if cfg.get("language") in ("en", "sw") else "en")
            return img_agent.identify_realtime(
                image_base64=payload.image_base64,
                image_filename=payload.image_filename,
                image_stats=payload.image_stats,
                language=str(lang),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/storage/facilities")
    def get_facilities() -> dict[str, object]:
        return {"facilities": orch.db.list_facilities(), "summary": orch.db.summary_metrics()}

    @app.post("/api/storage/facilities")
    def create_facility(payload: StorageFacilityCreate) -> dict[str, object]:
        try:
            facility = orch.db.create_facility(payload)
            return {"facility": facility}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.patch("/api/storage/facilities/{facility_id}/conditions")
    def update_facility_conditions(facility_id: int, payload: StorageConditionUpdate) -> dict[str, object]:
        updated = orch.db.update_facility_conditions(
            facility_id=facility_id,
            temp_c=payload.current_temp_c,
            humidity_pct=payload.current_humidity_pct,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Facility not found")
        return {"facility": updated}

    @app.get("/api/inventory")
    def get_inventory(crop: Optional[str] = None) -> dict[str, object]:
        return {
            "items": orch.db.list_inventory(crop=crop),
            "summary": orch.db.summary_metrics(),
            "recent_transactions": orch.db.recent_transactions(limit=10),
        }

    @app.post("/api/inventory")
    def add_inventory(payload: InventoryItemCreate) -> dict[str, object]:
        try:
            item = orch.db.add_inventory_item(payload)
            return {"item": item, "summary": orch.db.summary_metrics()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/inventory/{item_id}/adjust")
    def adjust_inventory(item_id: int, payload: InventoryAdjustRequest) -> dict[str, object]:
        try:
            item = orch.db.adjust_item_quantity(
                item_id=item_id,
                delta_kg=payload.delta_kg,
                action=payload.action,
                notes=payload.notes,
            )
            return {"item": item, "summary": orch.db.summary_metrics()}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()
