# Shamba Hai

Shamba Hai is a bilingual English/Kiswahili agricultural assistant for smallholder farmers. It combines conversational crop advice, weather and soil data, market information, pest and disease guidance, plant image identification, and SQLite-backed farm inventory management.

The frontend is a React + TypeScript PWA dashboard. The backend is a FastAPI application with nine specialized agents and a keyword- and symptom-based orchestration layer.

## Features

### Bilingual agricultural chat

- English and Kiswahili responses with a quick `EN` / `SW` toggle in the header
- Light and dark theme toggle in the header, retracted icon sidebar with persistent chat history, and a dedicated Farm Inventory page
- Automatic language detection or a forced language in the request / Settings
- Local farm location (with automatic geocoding on update), latitude, longitude, currency, farm type, and prompt context
- Combined multi-crop query support (e.g., `how to plant maize, beans and cassava`)
- Clarity-aware follow-up questions (`clarity_score`, `needs_clarification`, `follow_up_questions`) to refine solutions
- Routing to one primary agent and, when relevant, supporting agents
- Grounded answers that can optionally be polished by an OpenAI-compatible LLM

### Nine specialized agents

| Agent | Responsibilities |
| --- | --- |
| `crop_intel_agent` | Crop profiles, varieties, maturity, rainfall requirements, altitude, soil pH, taxonomy, yields, and climate fit |
| `advisory_agent` | Planting depth, spacing, seed rates, fertilizer schedules, intercropping, multi-crop plans, rotation, and harvest guidance |
| `inventory_agent` | Storage facilities, stock batches, FEFO/expiry inspection, inventory commands, and spoilage risk |
| `market_intel_agent` | Farmgate and wholesale estimates, currency conversion, market trends, and sell-or-hold guidance |
| `weather_climate_agent` | Open-Meteo forecasts, NASA POWER agro-climate data, rainfall alerts, and spray windows |
| `pest_disease_agent` | Bilingual symptom-dictionary matching, fungal pressure, taxonomic references, and integrated pest management |
| `soil_irrigation_agent` | ISRIC SoilGrids properties, soil moisture, FAO evapotranspiration, and irrigation needs |
| `image_id_agent` | Plant or leaf identification, disease triage, RGB foliage telemetry, and optional species identification (reports `Not sure` when confidence is low) |
| `dairy_poultry_agent` | Dairy cattle & poultry management, rearing, housing, feeding rations, vaccination schedules, and symptom-based disease triage |

### Plant image identification

- Upload a photo from the chat interface
- Capture a live camera scan in supported browsers
- Disease and crop inference using a locally cached ONNX MobileNetV2 model
- Optional 7,806-species PlantCLEF inference
- Severity estimation based on image signals and model predictions
- Optional LLM enhancement after the grounded identification is produced

### Farm inventory and storage

- Empty database on first run; no demonstration farm or stock records are inserted
- Track crop, quantity, moisture, grade, shelf life, facility, and notes
- View capacity utilization and estimated stock value
- Add or dispatch batches
- First-expiry-first-out guidance
- Facility temperature and humidity conditions
- Spoilage and high-risk batch alerts
- Record crops or livestock, veterinary checkups, location-based soil/climate snapshots, sales, and feed/fertilizer inventory

### Farm configuration

- Town/sub-county or latitude/longitude location
- Browser GPS support
- Default language and currency
- Farm type
- Custom prompt context
- Default starter prompt
- Persistent browser and backend configuration

## Project Structure

```text
Shamba-Hai/
├── backend/
│   ├── main.py                 # FastAPI application and API routes
│   ├── run.py                  # Interactive startup runner
│   ├── app/
│   │   ├── agents/             # Nine specialist agents (crops, livestock, vision, weather, market, storage)
│   │   ├── services/           # HTTP/API, LLM, and ONNX integrations
│   │   ├── storage/db.py       # SQLite inventory repository
│   │   ├── config.py           # Environment and runtime settings
│   │   ├── language.py         # Language, multi-crop, and location helpers
│   │   ├── models.py           # Pydantic request and response models
│   │   ├── symptoms.py         # Bilingual symptom-to-disease dictionary (crops & livestock)
│   │   └── orchestrator.py     # Query routing, clarity assessment, and agent coordination
│   ├── data/                   # Runtime configuration and local ONNX models
│   └── tests/                  # Backend integration tests
├── frontend/
│   └── src/
│       ├── App.tsx             # Main dashboard and chat interface
│       ├── components/         # Supporting UI components
│       └── sw.ts               # Service worker source
├── scripts/
│   ├── start.sh                # Linux/macOS wrapper to start backend & frontend
│   └── start.ps1               # Windows PowerShell wrapper to start backend & frontend
└── docs/                       # Project diagrams and additional material
```

## Requirements

Install the following before setup:

- Python 3.10 or newer
- Node.js 20 or newer
- npm
- Internet access for external APIs and first-time ONNX model download

The ONNX plant models can be stored locally under `backend/data/models/`. Once downloaded, the image workflow does not need to download the disease model on every request.

## Quick Start

From the repository root, run the launcher script for your OS. It automatically checks for `npm`, creates `backend/.venv` and installs `backend/requirements.txt` if missing, creates `backend/.env` from `backend/.env.example` if missing, installs `frontend/node_modules` if missing, and starts both the FastAPI backend (`http://127.0.0.1:8000`) and Vite frontend:

Linux / macOS:

```bash
./scripts/start.sh
```

Windows PowerShell:

```powershell
.\scripts\start.ps1
```

## Manual Setup

### 1. Clone the repository

```bash
git clone https://github.com/boaz205-lab/Shamba-Hai.git
cd Shamba-Hai
```

### 2. Configure the backend

Create a virtual environment:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Copy the environment template:

```bash
cp .env.example .env
```

For Windows Command Prompt, use:

```cmd
copy .env.example .env
```

Edit `backend/.env` as needed. The application also provides defaults, so an API key is not required for the core workflow.

### 3. Start the backend manually

Interactive startup prompt:

```bash
python run.py
```

Headless startup:

```bash
python run.py --no-prompt
```

Direct Uvicorn startup:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Verify the service:

```bash
curl http://127.0.0.1:8000/health
```

The interactive API documentation is available at:

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

### 4. Start the frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Vite serves the dashboard locally and proxies `/ask`, `/api`, and `/health` to `http://127.0.0.1:8000`.

## Environment Configuration

`backend/.env` supports the following settings:

| Variable | Purpose | Default |
| --- | --- | --- |
| `DEFAULT_LOCATION` | Initial farm location label | `Nakuru, Kenya` |
| `DEFAULT_LAT` | Initial latitude | `-0.3031` |
| `DEFAULT_LON` | Initial longitude | `36.0800` |
| `DEFAULT_CURRENCY` | Initial currency | `KES` |
| `DEFAULT_LANGUAGE` | Initial language: `auto`, `en`, or `sw` | `auto` |
| `DEFAULT_FARM_TYPE` | Initial farm profile | `Mixed Crops` |
| `CUSTOM_PROMPT_CONTEXT` | Additional context included in LLM enhancement | Empty |
| `STARTER_PROMPT` | Initial chat prompt | Empty |
| `DB_PATH` | SQLite inventory database path | `backend/data/farmer_inventory.db` |
| `FARM_CONFIG_PATH` | Saved runtime configuration path | `backend/data/farm_config.json` |
| `HTTP_TIMEOUT_SECONDS` | External API timeout | `8` |
| `LLM_API_KEY` | Optional OpenAI-compatible API key | Empty |
| `LLM_PROVIDER` | LLM provider | `openai` |
| `LLM_MODEL` | Model name | `gpt-4o-mini` |
| `LLM_BASE_URL` | OpenAI-compatible chat completions base URL | `https://api.openai.com/v1` |
| `PLANT_MODEL_DIR` | Disease ONNX model directory | `backend/data/models/plant_disease_mobilenetv2` |
| `PLANTCLEF_MODEL_DIR` | PlantCLEF model directory | `backend/data/models/plantclef2024` |

`LLM_API_KEY` is optional. If it is absent or request enhancement fails, Shamba Hai returns the grounded agent draft.

## How to Use

### Configure the farm

1. Open the dashboard.
2. Open the left menu.
3. Select **Settings**.
4. Enter or geocode a location, or use browser GPS.
5. Confirm latitude and longitude.
6. Set language, currency, farm type, custom prompt context, and a starter prompt.
7. Save the setup.

Configuration is stored in `backend/data/farm_config.json` and the frontend also uses browser local storage as a fallback.

### Ask an agricultural question

Enter a question in English or Kiswahili, for example:

- `Which avocado varieties fit Murang'a climate?`
- `How should I plant groundnuts and space the rows?`
- `What is the market price of beans in Nairobi?`
- `Utabiri wa hali ya hewa Eldoret wiki hii`
- `Majani ya mahindi yana mashimo na viwavi jeshi`
- `Kipimo cha udongo pH na umwagiliaji wa viazi`

The orchestrator detects language and crop/location context, calculates routing scores, selects a primary agent, and adds a secondary agent only when confidence and relevance conditions are met.

### Upload or scan a plant image

1. Click the **Image** icon button beside the chat input area and choose **Camera** or **Upload**.
2. Upload a clear image or allow camera access for live scanning.
3. Point the camera at the leaf or plant.
4. Submit or wait for the live scan result.
5. Review crop, disease, severity, scientific species, and confidence details (if uncertain, Shamba Hai reports `Not sure` instead of guessing).

Live camera identification requires a browser that allows camera access and may require HTTPS or `localhost`.

### Manage inventory

1. Open the left menu and select **Farm Inventory**.
2. Add a storage facility before entering stored crop batches; facilities and stock start empty.
3. Add harvest batches with crop, quantity, moisture, and facility.
4. Use **Farm Records** to track livestock/crops, veterinary checkups, soil and climate history, sales, feed, and fertilizer.
5. Ask the inventory agent to inspect or process stored crop stock through the chat.

For natural-language inventory commands, include an action and quantity, for example:

- `Add 500 kg of maize to storage`
- `Dispatch 90 kg of beans`
- `Angalia hali ya ghala langu`

## Workflow

1. The React dashboard sends a farmer query to `POST /ask`.
2. The orchestrator normalizes the query and detects language.
3. It extracts crop/location hints and scores every specialist agent.
4. It creates an `AgentContext` containing location, coordinates, currency, crop, and image telemetry.
5. The primary agent calls the required APIs or local SQLite service.
6. Optional secondary agents add supporting context.
7. The response is saved to chat history in the browser.
8. If the selected agent is inventory, the frontend refreshes storage data.

For uploaded images, the image agent decodes and validates the image, performs ONNX inference, combines disease/crop evidence with RGB telemetry, and can add weather or taxonomic context.

## API Reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service and agent availability |
| `GET` | `/api/agents` | List agents and sample routing keywords |
| `GET` | `/api/config` | Read startup/runtime configuration |
| `POST` | `/api/config` | Update and persist startup/runtime configuration |
| `GET` / `POST` | `/api/farm/records` | List or add animal/crop records and quantities |
| `GET` / `POST` | `/api/farm/veterinary-checkups` | List or add veterinary checkups, comments, and next visit dates |
| `GET` | `/api/farm/environment` | Read saved soil and climate snapshots |
| `POST` | `/api/farm/environment/sync` | Fetch live soil/climate data for configured farm coordinates and save a dated snapshot |
| `GET` / `POST` | `/api/sales` | List or add sales; gross cost is calculated as quantity × unit cost |
| `GET` / `POST` | `/api/farm/inventory` | List or add feed and fertilizer quantities |
| `POST` | `/ask` | Main conversational and image-identification endpoint |
| `POST` | `/api/ask` | Alias for `/ask` |
| `POST` | `/api/identify-image` | Image identification through the normal orchestrator |
| `POST` | `/api/identify-realtime` | Direct low-latency image-identification response |
| `GET` | `/api/storage/facilities` | Facilities and storage summary |
| `POST` | `/api/storage/facilities` | Create a storage facility |
| `PATCH` | `/api/storage/facilities/{facility_id}/conditions` | Update temperature and humidity |
| `GET` | `/api/inventory` | Inventory batches and summary |
| `POST` | `/api/inventory` | Add a stock batch |
| `POST` | `/api/inventory/{item_id}/adjust` | Adjust stock quantity |

Farm record input example:

```json
{
  "farm_type": "animals",
  "name": "Chicken",
  "quantity": 40,
  "category": "layers",
  "purpose": "commercial"
}
```

For crops, set `farm_type` to `"crops"`, provide the crop name, and omit `category`. Animal categories are `dairy`, `beef`, `broiler`, `layers`, `hybrid`, and `kienyeji`; purpose is `commercial` or `domestic`. Veterinary checkups are linked to an animal farm record. The environment sync uses the saved farm location/coordinates and stores only live API soil/climate readings alongside any farmer-entered soil type; unavailable external readings are not filled with sample values. Sales gross cost is computed server-side.

Example text request:

```json
{
  "query": "What is the market price of beans?",
  "language": "en",
  "location": "Nairobi",
  "lat": -1.2864,
  "lon": 36.8172,
  "currency": "KES"
}
```

Example image request:

```json
{
  "query": "Identify this crop leaf",
  "image_base64": "data:image/jpeg;base64,<encoded-image>",
  "image_filename": "tomato_leaf.jpg",
  "use_llm_enhancement": true
}
```

## Testing

Run backend tests from `backend/`:

```bash
pytest -v
```

The test suite covers agent routing, bilingual responses, ONNX vision behavior, real-time identification, local geocoding, startup configuration, and inventory/storage endpoints.

Run frontend validation:

```bash
cd frontend
npm run lint
npm run build
```

## Production Build

Build the frontend:

```bash
cd frontend
npm run build
```

The generated `frontend/dist/` directory contains the dashboard and compiled service worker. Run the FastAPI backend separately or deploy a reverse proxy that serves `/ask`, `/api`, `/health`, and the built frontend.

## Backend Architecture and Redundancy Notes

The active implementation is the `backend/app/` package:

- `backend/main.py`
- `backend/app/orchestrator.py`
- `backend/app/agents/`
- `backend/app/services/`
- `backend/app/storage/`
- `backend/app/config.py`

A separate legacy LangGraph-style implementation exists under `backend/agents/`, `backend/orchestrator.py`, and `backend/schema.py`. It is not imported by the active FastAPI application and should not be treated as a second supported backend.

Candidates for cleanup after a repository-wide reference check:

```text
backend/config.py
backend/orchestrator.py
backend/schema.py
backend/agents/
```

Before deleting legacy modules, search all source and deployment files:

```bash
rg -n 'from orchestrator|import orchestrator|from schema|agents\.registry|agents\.weather|from config|import config' .
```

Do not remove `backend/app/agents/weather_climate_agent.py`; it is the active weather agent.

The legacy `backend/agents/weather/routes.py` exposes `/api/weather/`, but that route is not registered in `backend/main.py`. Integrate that endpoint into the active application or remove the unused weather component; do not maintain duplicate weather implementations.

## Troubleshooting

### The backend cannot be reached

- Start the backend on port `8000`.
- Open http://127.0.0.1:8000/health.
- Check CORS and proxy settings if frontend and backend use different hosts.
- Ensure no other process already occupies port `8000`.

### The frontend cannot reach `/ask` or `/api`

- Confirm Vite is running.
- Confirm `frontend/vite.config.ts` proxies requests to port `8000`.
- Check terminal output for backend startup exceptions.

### Image models are unavailable

- Confirm model files exist in `backend/data/models/`.
- Set `PLANT_MODEL_DIR` or `PLANTCLEF_MODEL_DIR` only if the model directories were moved.
- Retry once with internet access so the disease model can be downloaded and cached locally.

### Camera scanning does not start

- Use `localhost` or HTTPS.
- Allow browser camera permission.
- If live camera access is unavailable, use the photo upload flow.

### External APIs fail

- Core routing, SQLite inventory, and many model fallbacks can continue locally.
- API failures are generally handled as missing or fallback data.
- Check `HTTP_TIMEOUT_SECONDS`, network access, and provider availability.

## Security and Data Notes

- The SQLite database and runtime configuration are local application data.
- Do not commit `backend/.env`, API keys, private credentials, or local database files.
- CORS is currently permissive in the development backend; restrict `allow_origins` before internet deployment.
- Add authentication and HTTPS before exposing write endpoints publicly.
- Verify agricultural recommendations with a local agronomist or extension officer when decisions affect health, chemical use, or crop value.
