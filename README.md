# Shamba Hai


## Project structure

```
Shamba-Hai/
├── backend/     # FastAPI + LangGraph (Python)
├── frontend/    # React + TypeScript PWA (added in Phase 0, Action 4)
├── docs/        # Diagrams, notes, pitch material
├── .gitignore
└── README.md
```

---

### Prerequisites

| Tool | Version | Check with |
|------|---------|------------|
| Git or GitHub Desktop | any recent | `git --version` |
| Python | 3.11 or newer | `python --version` |

### Backend skeleton

1. From the repo root:
   ```bash
   cd backend
   python -m venv .venv
   ```
2. Activate the virtual environment:
   - Windows: `.venv\Scripts\activate`
   - Linux / macOS: `source .venv/bin/activate`
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
### Secrets

1. Stored in .env file:
   ```bash
   cp .env.example .env
   ```
2. Generate a random JWT secret:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   
3. In `backend/.env` (not committed):
   ```
   LLM_API_KEY=your-key-here
   JWT_SECRET=paste-the-generated-value-here
   ```

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `python` not found | Try `python3`, or reinstall Python and tick "Add to PATH" |
| `uvicorn` not found | The virtual environment is not active. Re-run the activate command |
| Port 8000 already in use | Use `--port 8001` |
| Phone cannot reach the backend | Same Wi-Fi, use your computer's local IP, and allow Python through the firewall |
| `.env` shows up in `git status` | Add it to `.gitignore`, then run `git rm --cached backend/.env` |

## Next

Phase 0, Action 4: frontend skeleton (React + Vite + Tailwind + PWA).