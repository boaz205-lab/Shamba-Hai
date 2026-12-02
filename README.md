# Shamba Hai

Bilingual (**English** & **Kiswahili**) agricultural intelligence platform with 8 specialized AI agents, hyperlocal weather & soil lookups, plant image triage, and farm storage management.

## Project Structure

```text
Shamba-Hai/
├── backend/     # FastAPI + 8-Agent Keyword Orchestrator + SQLite Storage
├── frontend/    # React + TypeScript PWA Dashboard (EN / SW)
├── docs/        # Diagrams, notes, pitch material
└── README.md
```

## Quick Start

### 1. Backend (with Interactive Startup Prompt)

From `backend/`:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux / macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Start with interactive startup configuration (prompts for local farm town/sub-county or `lat, lon`, language, currency, and custom farm prompt context):

```bash
python run.py
```

Or start headlessly using defaults / `.env`:

```bash
uvicorn main:app --reload --port 8000
```

### 2. Frontend

From `frontend/`:

```bash
npm install
npm run dev
```

Vite proxies `/ask`, `/api`, and `/health` to `http://localhost:8000`.

## Local Weather Coordinates & Startup Prompt Config

You can set your farm's local coordinates and AI prompt context in any of three ways:
1. **Interactive terminal prompt:** `python run.py`
2. **In the UI:** Open **Farm & Prompt Setup** (appears automatically on first launch) to enter a sub-county (e.g. `Njoro`, `Karatina`, `Mwea`, `Lushoto`), exact `lat, lon`, or click **Use My GPS**, plus optional farm prompt context and starter prompt.
3. **Environment variables:** Copy `backend/.env.example` to `backend/.env` and set `DEFAULT_LOCATION`, `DEFAULT_LAT`, `DEFAULT_LON`, `DEFAULT_CURRENCY`, `DEFAULT_LANGUAGE`, `CUSTOM_PROMPT_CONTEXT`, and optional `LLM_API_KEY`.

## Specialized Agents (EN / SW)

- `crop_intel_agent`: 24+ East African & global crop profiles, varieties, GBIF taxonomy, and climate fit.
- `advisory_agent`: Planting depth, spacing, seed rates, fertilizer schedules, intercropping, and rain windows.
- `inventory_agent`: SQLite storage facilities, FEFO stock dispatch, and ambient humidity spoilage alerts.
- `market_intel_agent`: FX-adjusted farmgate/wholesale prices and sell-vs-hold guidance.
- `weather_climate_agent`: Hyperlocal 7-day Open-Meteo forecasts + NASA POWER agroclimatology.
- `pest_disease_agent`: Symptom matching, fungal humidity pressure, and 3-tier IPM recommendations.
- `soil_irrigation_agent`: ISRIC SoilGrids pH/SOC/texture + live soil moisture & ET₀ irrigation need.
- `image_id_agent`: Crop/leaf photo identification using the open-source ONNX Plant Disease MobileNetV2 model (`onnx-community/mobilenet_v2_1.0_224-plant-disease-identification-ONNX`, auto-cached locally, zero API key; optional 7,806-species `PlantNet/mobilenetv4-conv-s-plantclef2024` via `ENABLE_PLANTCLEF_SPECIES=true`), RGB foliage telemetry, weather/GBIF context, and optional Vision LLM.

## Tests

From `backend/`:

```bash
pytest -v
```
