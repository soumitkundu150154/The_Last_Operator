# THE LAST OPERATOR
**A Synthetic Visual Benchmark for Industrial Fault Reasoning**

`THE LAST OPERATOR` is a reproducible synthetic benchmark generation and evaluation platform. It acts as an automated **Visual Task Factory** that produces deterministic industrial machine scenarios, programmatic visual inspection plates (PNG & SVG), reasoning tasks, independently computed ground-truth answers, automated validation reports, and manual model evaluation scoring—completely locally with zero external API keys.

---

## Architecture

```
the-last-operator/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI entrypoint, CORS, StaticFiles, startup seeding
│   │   ├── config.py                  # Environment & storage path configuration
│   │   ├── api/routes.py              # REST API endpoints (/api/v1/*)
│   │   ├── database/session.py        # SQLite SQLAlchemy engine & session dependency
│   │   ├── models/entities.py         # ORM models (scenarios, visuals, tasks, reports, evaluations)
│   │   ├── schemas/benchmark.py       # Pydantic request/response contracts
│   │   └── engines/
│   │       ├── fault_engine.py        # Machine profiles & deterministic fault perturbations
│   │       ├── visual_engine.py       # Programmatic Pillow/OpenCV/SVG visual generator
│   │       ├── ground_truth_engine.py # Independent deterministic rule-based truth computation
│   │       ├── task_engine.py         # Programmatic reasoning question generator
│   │       ├── validation_engine.py   # 9-point integrity & consistency validator
│   │       ├── evaluation_engine.py   # Deterministic response grading & benchmark metrics
│   │       └── export_engine.py       # JSON, CSV, and complete ZIP bundle exporter
│   ├── generated/                     # Generated per-scenario PNG & SVG visual evidence
│   ├── tests/test_benchmark.py        # End-to-end automated verification test
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/                # Reusable UI badges & widgets
│   │   ├── layouts/                   # Industrial graphite dashboard shell
│   │   ├── pages/                     # Overview, Generator, Explorer, Evaluation, Validation, Export, Settings
│   │   ├── services/api.ts            # Typed API client
│   │   ├── hooks/useBenchmarkData.ts  # Live telemetry state hook
│   │   ├── types/benchmark.ts         # TypeScript interfaces
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── Dockerfile
├── dataset/                           # Exported JSON & CSV benchmark snapshots
├── docker-compose.yml
└── .env.example
```

---

## Domains & Visual Evidence Types

1. **Component Deterioration (`component_deterioration`)**
   - Faults: `worn_gear`, `damaged_bearing`, `surface_crack`, `shaft_misalignment`, plus `healthy_normal` baselines.
   - Visuals: Gear assembly inspection (PNG), healthy vs. worn gear comparison (PNG), bearing raceway inspection (PNG), NDT dye-penetrant surface crack plate (PNG), machine alignment schematic (SVG).
2. **Instrument Interpretation (`instrument_interpretation`)**
   - Faults: `abnormal_pressure`, `excessive_temperature`, `warning_indicator_activation`, plus `normal_instrument_conditions`.
   - Visuals: Analog & digital pressure gauge (SVG), thermal gauge (SVG), operator annunciator warning panel (SVG).
3. **Maintenance Reasoning (`maintenance_reasoning`)**
   - Faults: `gearbox_wear_overheat`, `bearing_seizure_risk`, `pressure_seal_failure`, `alignment_vibration_fault`, plus `healthy_normal`.
   - Visuals: Cross-evidence machine topology schematics (SVG), multi-channel baseline comparison plates (PNG), component inspections, and telemetry panels.

---

## Quick Start (Local)

### 1. Backend (Python 3.11+)
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
On first startup, the backend automatically initializes SQLite, seeds **30 reproducible benchmark scenarios** (10 per domain, mixing healthy & faulty cases across easy/medium/hard), generates all visual evidence files, runs the validation suite, and writes initial dataset exports to `dataset/`.

API documentation is available at `http://localhost:8000/docs`.

### 2. Frontend (React + Vite + Tailwind)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### 3. Docker Compose
```bash
docker compose up --build
```

---

## Running Tests
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```

---

## REST API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Service, database, and storage readiness |
| `GET` | `/api/v1/dashboard/stats` | Live scenario, validation, and distribution counts |
| `POST` | `/api/v1/scenarios/generate` | Generate deterministic batch by domain, fault, difficulty, and seed |
| `GET` | `/api/v1/scenarios` | Search & filter benchmark scenarios |
| `GET` | `/api/v1/scenarios/{scenario_id}` | Full scenario metadata, telemetry, visuals, tasks, and ground truth |
| `GET` | `/api/v1/scenarios/{scenario_id}/tasks` | List generated reasoning tasks for a scenario |
| `POST` | `/api/v1/validation/run` | Execute 9-point integrity & ground-truth validation suite |
| `GET` | `/api/v1/validation/report` | Retrieve latest validation report |
| `POST` | `/api/v1/evaluation/submit` | Submit a real model response for deterministic grading |
| `GET` | `/api/v1/evaluation/results` | Aggregate benchmark accuracy & per-evaluation history |
| `GET` | `/api/v1/export/json` | Download validated benchmark JSON |
| `GET` | `/api/v1/export/csv` | Download flattened task-level CSV |
| `GET` | `/api/v1/export/package` | Download ZIP archive containing JSON, CSV, and all PNG/SVG visuals |
