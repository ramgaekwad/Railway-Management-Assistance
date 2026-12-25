# Railway Traffic Control System

The rework combines simulation, dispatch assistance and an operations console. Read the [product requirements](docs/PRD.md) for scope and the [implementation plan](docs/IMPLEMENTATION_PLAN.md) for current progress and verification.

Real-time railway traffic control, signaling simulation, optimization, and operational replay system built with FastAPI, React + TypeScript, SQLite checkpoints, and OR-Tools CP-SAT.

## Architecture

```
Railway-Management-Assistance/
├── README.md
└── railway_traffic_control/
    ├── Dockerfile
    ├── start.ps1                   # Unified launcher (-Mode all|backend|frontend)
    ├── backend/
    │   ├── main.py                 # FastAPI app, REST endpoints, WebSocket stream, background jobs
    │   ├── requirements.txt        # Python backend + test dependencies
    │   ├── database/
    │   │   ├── setup.py            # Network stations, tracks, signals, block sections
    │   │   └── checkpoint.py       # Atomic SQLite v2/run-context persistence & event history
    │   ├── models/                 # Domain models, physics, signaling, routing, STDCM & CP-SAT dispatch
    │   └── test_suite.py           # Unified backend test suite
    └── frontend/
        ├── package.json
        └── src/                    # React + TypeScript SVG visualization, dispatch & replay UI
```

## Features

- **Real-Time Simulation & Physics**: Multi-aspect block signaling, head-to-tail block spanning, station-boundary tail clearance, speed profiles (MRSP), and weather/gradient physics.
- **Optimization & Dispatch Support**: Compares FCFS, Priority, bounded custom ordering search, and OR-Tools CP-SAT in background worker threads with immutable snapshot validation, per-train diffs, and atomic approval rollback.
- **STDCM & Timetable Planning**: Conflict-free slot search with temporary speed limits, work schedules, and rolling-stock reconciliation.
- **Historical Replay & Telemetry**: Run-separated SQLite event log (`run_contexts`), unbounded cursor pagination, read-only SVG time–distance charts, and live editable track/platform infrastructure.

## Setup (Isolated Environment)

Create a project-local virtual environment inside `railway_traffic_control\backend\.venv` so dependencies stay isolated from other Python/conda projects:

```powershell
& "$env:USERPROFILE\anaconda3\python.exe" -m venv railway_traffic_control\backend\.venv
.\railway_traffic_control\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
.\railway_traffic_control\backend\.venv\Scripts\python.exe -m pip install -r railway_traffic_control\backend\requirements.txt

Push-Location railway_traffic_control\frontend
npm install
Pop-Location
```

## Testing & Build

```powershell
# Backend tests (isolated temporary DB)
$prevDb = $env:RAILWAY_DB
$env:RAILWAY_DB = Join-Path $env:TEMP ("railway-test-" + [guid]::NewGuid().ToString("N") + ".db")
Push-Location railway_traffic_control\backend
.\.venv\Scripts\python.exe -B -m unittest discover -v
Pop-Location
Remove-Item -ErrorAction SilentlyContinue $env:RAILWAY_DB
$env:RAILWAY_DB = $prevDb

# Frontend tests, typecheck and production bundle
Push-Location railway_traffic_control\frontend
npm test
npm run build
Pop-Location
```

## Running the Application

```powershell
# Start both backend (http://localhost:8000) and frontend (http://localhost:5173)
.\railway_traffic_control\start.ps1

# Or run individually in separate terminals:
.\railway_traffic_control\start.ps1 -Mode backend
.\railway_traffic_control\start.ps1 -Mode frontend
```

- **Dashboard**: `http://localhost:5173`
- **API Docs**: `http://localhost:8000/docs`
- **WebSocket Stream**: `ws://localhost:8000/ws`

For a different backend, set `VITE_BACKEND_ORIGIN=https://your-host.example` in `railway_traffic_control/frontend/.env.local` before starting Vite or building. Use an origin without a path. The client derives `/api` and `/ws` from it and selects WSS for HTTPS. The backend must allow the frontend origin.

## Planning a simulated journey

Choose **Add train**, enter the service details and select **Choose route**. Pick an origin and destination, optionally choose a via station and an origin platform, then select **Preview journey**. Review the stops and select **Create train**. The new train opens in **Trains**.

Use **Edit journey** before the first departure. Departure minutes count from the simulation clock when saved. Select **Start train** to enable departure. Use **Infrastructure** to close or reopen unoccupied platforms.

## Comparing dispatch plans

Open **Dispatch**, choose a method to review and select **Run comparison**. All four methods use the same simulation snapshot. Inspect the train rows for holds, detours, projected delays and station sequences. Selecting a train opens its timetable.

Use **Reject plan** to discard the proposed changes or **Approve plan** followed by **Confirm approval** to apply them. Proposals expire after 15 simulated minutes. If the network or timetable changes, compare again. **Recent proposals** reopens plans for the current run.

**Evaluate history** measures delay model error on held-out simulation runs. It requires matched departures and arrivals from at least two non-overlapping runs. The dispatch table uses the simulator’s delay estimates independently of model evaluation.

## License

Licensed under the [MIT License](LICENSE).
