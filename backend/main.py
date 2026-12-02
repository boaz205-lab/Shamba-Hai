from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.models import (
    FarmerQuery,
    InventoryAdjustRequest,
    InventoryItemCreate,
    OrchestratorResponse,
    StorageConditionUpdate,
    StorageFacilityCreate,
)
from app.orchestrator import FarmerOrchestrator


def create_app(orchestrator: Optional[FarmerOrchestrator] = None) -> FastAPI:
    orch = orchestrator or FarmerOrchestrator()

    app = FastAPI(
        title="Shamba-Hai",
        description="Shamba-Hai bilingual (EN / SW) agricultural intelligence backend with 8 specialized agents, image identification, and storage management.",
        version="1.1.0",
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
