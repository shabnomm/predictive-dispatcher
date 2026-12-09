# Field Service Dispatcher

A proof-of-concept dispatch system for fleet maintenance. It takes vehicle sensor alerts and a list of technicians, ranks the alerts by risk, assigns the best available technician to each one, plans a route per technician, and writes a short summary for the operations manager.

> **How "risk" is scored today:** the scoring engine is **rule-based**. It combines sensor thresholds, short-term sensor trends and anomaly duration into a 0 to 100+ score. It is not a trained machine learning model. A learned failure-prediction model is the main planned next step (see below).

## Hosted app

- Streamlit dashboard: https://predictive-dispatcher-7euzkgvrt3cebfrhlk64q7.streamlit.app/
- Backend API docs (FastAPI): https://predictive-dispatcher.onrender.com/docs

The backend runs on a free tier and can take up to a minute to wake up on the first request.

## Architecture

```text
Vehicle sensor alerts + technician roster + dispatch policy
        │
        ▼
Risk scoring (rule-based: thresholds, trends, duration) ──► priority tier
        │
        ▼
Technician assignment (greedy, highest risk first)
  skill match + distance + remaining capacity
        │
        ▼
Route planning per technician (nearest-neighbour, haversine distance)
        │
        ▼
Manager summary (LLM if enabled, otherwise a labelled rule-based summary)
        │
        ▼
Streamlit dashboard
```

## How it works

**1. Risk scoring** (`backend/app/services/scoring.py`)

| Signal | Points |
|---|---|
| Engine temperature critical (> 110 °C) / warning (≥ 106 °C) | 70 / 40 |
| Fuel consumption spike (> 18 L/h) | 25 |
| High vibration (> 3.0 RMS) | 20 |
| Low battery (< 11.8 V) | 20 |
| Engine temperature rising ≥ 8 °C across recent readings | 15 |
| Fuel rate rising ≥ 4 L/h across recent readings | 10 |
| Anomaly duration ≥ 30 min / ≥ 15 min | 20 / 10 |

Tiers: CRITICAL ≥ 80, HIGH ≥ 50, MEDIUM ≥ 25, otherwise LOW. Each alert also gets the skills it needs (engine, fuel, electrical or general) and a plain-English explanation of its score.

**2. Technician assignment** (`assignment.py`)

Alerts are handled from highest to lowest score. Eligible technicians have every required skill and remaining job capacity under the policy limit. Among them, the system picks the highest weighted score:

- CRITICAL / HIGH: 55% skill level, 30% distance, 15% remaining capacity (optional bonus for a top-level specialist on CRITICAL alerts)
- MEDIUM / LOW: 45% distance, 35% skill level, 20% remaining capacity

Alerts with no eligible technician are listed as unassigned with the reason.

**3. Route planning** (`routing.py`)

Each technician's stops are ordered with a nearest-neighbour heuristic from their start location, using great-circle (haversine) distance. This is a fast approximation, not an optimal route, and does not use road networks.

**4. Manager summary** (`backend/app/ai/reasoning.py`)

With `ENABLE_LLM=true` and an OpenAI key, an LLM writes a 4 to 8 sentence summary from the computed results and is instructed not to change any assignment or route. Without a key, or if the call fails, the app returns a rule-based summary computed from the same results and labels it as such.

**5. Dashboard** (`frontend/streamlit_app.py`)

Generate a sample payload (synthetic alerts and technicians around Dhaka), edit technicians, alerts and policy, run the dispatcher, and inspect ranked alerts, assignments, routes and the summary.

## Running locally

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # optional: set ENABLE_LLM and OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
pip install -r requirements.txt
BACKEND_URL=http://localhost:8000 streamlit run streamlit_app.py
```

### API

| Method | Path | Purpose |
|---|---|---|
| GET | `/mock-data?alerts=10&techs=4&seed=42` | Synthetic request payload |
| POST | `/recommendations` | Ranked alerts, assignments, routes and summary |

### Tests

```bash
cd backend
pip install pytest
python -m pytest tests
```

Covers tier thresholds, deterministic scoring, route ordering and an end-to-end run on synthetic data without an LLM.

## Project structure

```text
predictive-dispatcher/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app
│   │   ├── api/dispatch.py      # /mock-data and /recommendations
│   │   ├── models/schemas.py    # Pydantic models
│   │   ├── services/            # scoring, assignment, routing, dispatcher, mock data
│   │   └── ai/reasoning.py      # manager summary (LLM or rule-based)
│   ├── tests/
│   └── requirements.txt
└── frontend/
    ├── streamlit_app.py
    └── requirements.txt
```

## Tech stack

Python, FastAPI, Pydantic, Streamlit, OpenAI API (optional). Deployed on Render (API) and Streamlit Community Cloud (dashboard).

## Limitations

- Risk scores come from hand-set rules and thresholds, not from data on real failures.
- Sample data is synthetic.
- Routes use straight-line distance and a greedy heuristic.
- Technician shift times are part of the data model but are not yet used in assignment.

## Next steps

- Train and validate a failure-prediction model on historical telemetry and maintenance records, and compare it against the current rules.
- Use technician shifts and SLAs in assignment.
- Road-network routing (OSRM or a maps API) and a proper vehicle-routing solver.
- Real-time telemetry ingestion.
