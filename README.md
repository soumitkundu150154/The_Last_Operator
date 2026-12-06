# THE LAST OPERATOR
**A Synthetic Visual Benchmark for Industrial Fault Reasoning**

`THE LAST OPERATOR` is a reproducible synthetic benchmark generation and multimodal AI evaluation platform. It pairs an automated **Visual Task Factory** (generating controlled industrial machine scenarios, PNG/SVG visual evidence, reasoning tasks, and independently computed deterministic ground truth) with a **Model Lab & Evaluation Platform** powered by Google Gemini.

---

## Architecture

```
the-last-operator/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI entrypoint, CORS, StaticFiles, migrations & seeding
│   │   ├── config.py                   # Path-safe Settings (.env + GEMINI_API_KEY)
│   │   ├── api/routes.py               # Versioned REST API (/api/v1/*)
│   │   ├── database/session.py         # SQLite SQLAlchemy engine + safe schema migrations
│   │   ├── models/entities.py          # Scenarios, Visuals, Tasks, Reports, ModelConfigs/Runs/Responses, Evaluations
│   │   ├── schemas/benchmark.py        # Pydantic request/response contracts
│   │   ├── providers/
│   │   │   ├── base.py                 # Provider-agnostic ModelAdapter interface
│   │   │   └── gemini_adapter.py       # Google Gemini multimodal adapter (google-genai Interactions API)
│   │   ├── utils/svg_rasterizer.py     # Rasterizes SVG evidence to PNG bytes for VLM vision input
│   │   └── engines/
│   │       ├── fault_engine.py         # Machine profiles & deterministic fault perturbations
│   │       ├── scenario_engine.py      # Deterministic scenario & leakage-resistant split generator
│   │       ├── visual_engine.py        # Reproducible Pillow/OpenCV/SVG visual factory
│   │       ├── ground_truth_engine.py  # Independent deterministic rule-based truth computation
│   │       ├── task_engine.py          # Programmatic reasoning task generator
│   │       ├── validation_engine.py    # 12-point integrity, metadata & orphan validator
│   │       ├── inference_engine.py     # Leak-free VLM prompt builder & inference orchestrator
│   │       ├── evaluation_engine.py    # Negation/boundary-aware deterministic evaluation & metrics
│   │       └── export_engine.py        # JSON, CSV, Images ZIP, Complete Package & Evaluations export
│   ├── generated/                      # Per-scenario PNG & SVG visual evidence
│   ├── tests/test_benchmark.py         # 7-test automated QA suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/                 # Reusable UI badges & widgets
│   │   ├── layouts/                    # Industrial dark-graphite dashboard shell (8 sidebar sections)
│   │   ├── pages/                      # Overview, Generator, Explorer, Model Lab, Evaluation, Validation, Export, Settings
│   │   ├── services/api.ts             # Typed REST API client
│   │   ├── hooks/useBenchmarkData.ts   # Live telemetry hook
│   │   ├── types/benchmark.ts          # TypeScript interfaces
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── Dockerfile
├── dataset/                            # Exported JSON & CSV benchmark snapshots (v1.1.0)
├── docker-compose.yml
├── .env.example
└── .env                                # Local runtime config (fill in GEMINI_API_KEY; git-ignored)
```

---

## Domains, Splits & Visual Evidence

1. **Component Deterioration (`component_deterioration`)** — `worn_gear`, `damaged_bearing`, `surface_crack`, `shaft_misalignment`, and `healthy_normal` baselines.
2. **Instrument Interpretation (`instrument_interpretation`)** — `abnormal_pressure`, `excessive_temperature`, `warning_indicator_activation`, and `normal_instrument_conditions`.
3. **Maintenance Reasoning (`maintenance_reasoning`)** — `gearbox_wear_overheat`, `bearing_seizure_risk`, `pressure_seal_failure`, `alignment_vibration_fault`, and `healthy_normal`.

- **Dataset Version**: `1.1.0` (`45` balanced validated scenarios across `train`, `validation`, and `test` splits assigned deterministically by seed family to prevent leakage).
- **Visual Assets**: Programmatic PNG (Pillow + OpenCV) and SVG illustrations with SHA-256 deterministic textures and controlled viewing-angle variations.

---

## Quick Start (Local)

### 1. Configure Environment & Gemini API Key
A `.env` file is provided at the repository root (git-ignored). Open `.env` and add your Google AI Studio key if you want live multimodal inference in **Model Lab**:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_DEFAULT_MODEL=gemini-4-hydrogen
```
If `GEMINI_API_KEY` is left blank, all benchmark generation, validation, manual evaluation, and export features still work offline, and **Model Lab** reports the Gemini provider as `UNCONFIGURED` (never fabricating model outputs).

### 2. Start Backend (Python 3.11+)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 3. Start Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173`.

### 4. Docker Compose
```bash
docker compose up --build
```

---

## Running Tests & Production Build
```powershell
# Backend test suite (7 tests)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check & Vite build
cd frontend
npm run build
```

---

## REST API Reference (`/api/v1`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service, SQLite, and directory readiness |
| `GET` | `/dashboard/stats` | Live scenario, validation, model, and inference run counts |
| `POST` | `/scenarios/generate` | Generate deterministic scenario batch |
| `GET` | `/scenarios` | Search & filter scenarios (`domain`, `fault_type`, `difficulty`, `split`, `validation_status`) |
| `GET` | `/scenarios/{scenario_id}` | Full scenario metadata, telemetry, visuals, tasks & ground truth |
| `GET` | `/scenarios/{scenario_id}/tasks` | List tasks for a scenario |
| `POST` | `/validation/run` | Run 12-point integrity, metadata & orphan validation suite |
| `GET` | `/validation/report` | Retrieve latest validation report |
| `GET` | `/models/providers` | Provider availability & configuration status |
| `GET` | `/models/available` | Supported Gemini vision models (`gemini-4-hydrogen`, `argon`, `neon`, `carbon`, `3.5-flash-lite`) |
| `POST` | `/models/configure` | Persist non-secret model configuration record |
| `POST` | `/inference/run` | Run leak-free multimodal VLM inference on a single task |
| `POST` | `/inference/batch` | Run batch VLM inference across validated scenarios |
| `GET` | `/inference/runs` | List inference run history, latency & token usage |
| `GET` | `/inference/runs/{run_id}` | Inspect single inference run |
| `GET` | `/inference/responses/{response_id}` | Inspect raw & parsed model response |
| `POST` | `/evaluation/submit` | Submit manual model response for deterministic grading |
| `GET` | `/evaluation/results` | Aggregate accuracy, FPR, grounding & per-model breakdown |
| `GET` | `/export/json` | Download validated benchmark JSON |
| `GET` | `/export/csv` | Download flattened task CSV |
| `GET` | `/export/images` | Download images-only ZIP archive |
| `GET` | `/export/package` | Download complete benchmark ZIP (JSON + CSV + images) |
| `GET` | `/export/evaluations` | Download evaluation results & metrics JSON |

---

## Limitations & Scientific Notes
- Synthetic visual plates enable controlled, reproducible testing of fault recognition and threshold reasoning, but do not replace validation on real factory photography before industrial deployment.
- Free-text response grading uses deterministic boundary-aware and negation-aware rules; ambiguous phrasing is flagged via `scoring_limitation` rather than awarding misleading credit.
