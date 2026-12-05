from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

LanguageCode = Literal["en", "sw"]


class ImageTelemetry(BaseModel):
    width: Optional[int] = None
    height: Optional[int] = None
    green_pct: Optional[float] = Field(default=None, ge=0, le=100)
    yellow_pct: Optional[float] = Field(default=None, ge=0, le=100)
    brown_dark_pct: Optional[float] = Field(default=None, ge=0, le=100)
    white_pale_pct: Optional[float] = Field(default=None, ge=0, le=100)


class FarmerQuery(BaseModel):
    query: str = Field(default="", description="Farmer question or command in EN or SW")
    language: Optional[LanguageCode] = Field(
        default=None,
        description="Optional forced language ('en' or 'sw'). Auto-detected if omitted.",
    )
    location: Optional[str] = Field(
        default=None,
        description="Optional town/region name (e.g., 'Nakuru', 'Arusha', 'Eldoret')",
    )
    lat: Optional[float] = Field(default=None, description="Optional latitude")
    lon: Optional[float] = Field(default=None, description="Optional longitude")
    currency: Optional[str] = Field(default=None, description="Preferred currency code, e.g. KES, TZS, UGX, USD")
    image_base64: Optional[str] = Field(default=None, description="Optional base64 or data-URL encoded crop/leaf image")
    image_filename: Optional[str] = Field(default=None, description="Original uploaded image filename")
    image_stats: Optional[ImageTelemetry] = Field(default=None, description="Optional client-side RGB foliage telemetry")
    previous_query: Optional[str] = Field(default=None, description="Optional prior user turn for follow-up context")
    use_llm_enhancement: bool = Field(default=True, description="Use optional LLM polish if LLM_API_KEY is configured")


class RoutingDecision(BaseModel):
    selected_agent: str
    secondary_agents: list[str] = Field(default_factory=list)
    confidence: float
    matched_keywords: list[str] = Field(default_factory=list)
    scores: dict[str, float] = Field(default_factory=dict)
    detected_language: LanguageCode
    extracted_crop: Optional[str] = None
    extracted_crops: list[str] = Field(default_factory=list)
    extracted_location: Optional[str] = None


class AgentContext(BaseModel):
    query: str
    language: LanguageCode
    location: str
    lat: float
    lon: float
    currency: str
    crop: Optional[str] = None
    crops: list[str] = Field(default_factory=list)
    matched_keywords: list[str] = Field(default_factory=list)
    image_base64: Optional[str] = None
    image_filename: Optional[str] = None
    image_stats: Optional[ImageTelemetry] = None


class AgentResult(BaseModel):
    agent_name: str
    language: LanguageCode
    answer: str
    summary_points: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    apis_used: list[str] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)


class OrchestratorResponse(BaseModel):
    query: str
    language: LanguageCode
    routing: RoutingDecision
    primary_result: AgentResult
    secondary_results: list[AgentResult] = Field(default_factory=list)
    answer: str
    llm_enhanced: bool = False
    clarity_score: float = 1.0
    needs_clarification: bool = False
    follow_up_questions: list[str] = Field(default_factory=list)


class StorageFacilityCreate(BaseModel):
    name: str = Field(..., min_length=1)
    facility_type: str = Field(default="granary", description="granary | cold_room | silo | warehouse | hermetic_store")
    location: str = Field(default="Main Farm")
    capacity_kg: float = Field(default=5000.0, gt=0)
    target_temp_c: float = Field(default=18.0)
    target_humidity_pct: float = Field(default=55.0, ge=0, le=100)
    current_temp_c: Optional[float] = None
    current_humidity_pct: Optional[float] = None


class StorageConditionUpdate(BaseModel):
    current_temp_c: float
    current_humidity_pct: float = Field(..., ge=0, le=100)


class InventoryItemCreate(BaseModel):
    crop: str = Field(..., min_length=1)
    variety: str = Field(default="Standard")
    quantity_kg: float = Field(..., gt=0)
    facility_id: int = Field(default=1, ge=1)
    moisture_pct: float = Field(default=13.0, ge=0, le=100)
    grade: str = Field(default="Grade A")
    shelf_life_days: int = Field(default=180, ge=1)
    unit_cost_kes: float = Field(default=40.0, ge=0)
    notes: str = Field(default="")


class InventoryAdjustRequest(BaseModel):
    delta_kg: float = Field(..., description="Positive to add stock, negative to dispatch/sell/spoilage")
    action: str = Field(default="adjust", description="restock | dispatch | sell | spoilage | adjust")
    notes: str = Field(default="")


class FarmStartupConfig(BaseModel):
    location: str = Field(default="Nakuru, Kenya")
    lat: float = Field(default=-0.3031, ge=-90, le=90)
    lon: float = Field(default=36.0800, ge=-180, le=180)
    currency: str = Field(default="KES")
    language: str = Field(default="auto")
    farm_type: str = Field(default="Mixed Crops")
    custom_prompt_context: str = Field(default="")
    starter_prompt: str = Field(default="")
    configured_on_startup: bool = Field(default=False)


class FarmStartupConfigUpdate(BaseModel):
    location: Optional[str] = None
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lon: Optional[float] = Field(default=None, ge=-180, le=180)
    currency: Optional[str] = None
    language: Optional[Literal["auto", "en", "sw"]] = None
    farm_type: Optional[str] = None
    custom_prompt_context: Optional[str] = None
    starter_prompt: Optional[str] = None
    geocode_if_location_only: bool = True
