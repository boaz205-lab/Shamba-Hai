# Shamba Hai

Shamba Hai is a farm-advisory application with a React frontend and a FastAPI
backend. The backend uses LangGraph to route chat questions to registered
agents.

## Project structure

```text
Shamba-Hai/
├── backend/       # FastAPI app, orchestrator, and agents
├── frontend/      # React + TypeScript app
├── docs/          # Project documentation and diagrams
└── requirements.txt
```

## Prerequisites

- Python 3.11 or newer
- Node.js and npm

## Run the backend

From the repository root:

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

- Windows: `.venv\Scripts\activate`
- Linux/macOS: `source .venv/bin/activate`

Install the pinned dependencies from the repository root:

```bash
python -m pip install -r ../requirements.txt
```

Start the API from the `backend/` directory:

```bash
uvicorn main:app --reload --port 8000
```

Useful endpoints:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Check that the backend is running |
| `POST` | `/ask` | Send a chat question and optional photo to the orchestrator |
| `GET` | `/api/weather/?latitude=...&longitude=...` | Get current weather and a seven-day forecast |

`POST /ask` accepts multipart form data with a required `question` field and
an optional `photo` file. For example:

```bash
curl -X POST -F 'question=Will it rain tomorrow?' http://localhost:8000/ask
```

The response contains `decision`, `answer`, `confidence`, `sources`, and
`agents`.

## Run the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The Vite development server proxies `/ask` and `/health` to
`http://localhost:8000`. The advisor submits the question and optional photo
to `/ask` and displays the returned `answer`.

## Agent workflow

The `/ask` endpoint in `backend/main.py` calls `backend/orchestrator.py`.
The orchestrator selects agents based on the question and available inputs,
runs them, validates their results, and combines them into the response.

To add an agent:

1. Implement an agent module with a `run(state)` function that returns an
   `AgentResult` from `backend/schema.py`.
2. Register the function in `backend/agents/registry.py`.
3. Add a matching route name and selection rule in `backend/orchestrator.py`.
4. Ensure the state assembled by `backend/main.py` contains any inputs the
   agent requires.
5. Add frontend changes only if the agent needs UI-specific fields or a
   dedicated feature. Ordinary chat answers continue to use `/ask`.

The weather agent is registered as `weather`. It uses
`backend/agents/weather/service.py` to query Open-Meteo and formats the result
as an `AgentResult`. It requires `latitude` and `longitude` in the farm data.
The current `/ask` handler only supplies a location name (`Rongo`), so weather
questions through chat currently receive a request for coordinates rather
than a local forecast.

## Current integration status

- The direct weather API endpoint accepts coordinates and returns Open-Meteo
  weather data.
- The frontend weather panel is not yet connected to that endpoint; it still
  expects forecast data from the earlier calendar API.
- The orchestrator routes image requests to `crop_health`, but that agent is
  not registered yet. Photo-based crop diagnosis is therefore not implemented.
- The current orchestrator uses keyword rules for weather routing; it does
  not use an LLM to classify questions.

## Configuration

`backend/config.py` loads environment variables from `backend/.env`. The
current weather and chat flow does not require an LLM API key. Keep secrets
out of source control if adding integrations that need them.

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found | Try `python3`, or install Python and add it to `PATH` |
| `uvicorn` not found | Activate `backend/.venv` and install `../requirements.txt` |
| Port 8000 already in use | Start Uvicorn with `--port 8001` and update the Vite proxy target |
| Frontend shows the backend as offline | Confirm the backend is running on port 8000 and `GET /health` returns `200` |
| Weather chat asks for coordinates | Add farm latitude and longitude to the data passed by `backend/main.py` |
