# 🚂 Railway Traffic Control System

> An intelligent, AI-powered railway traffic control and decision support system prototype — built for Indian Railways operations using a modern full-stack architecture.

![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104-009688?style=flat&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?style=flat&logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat&logo=docker&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=flat&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)
![Status](https://img.shields.io/badge/Status-In%20Progress-orange?style=flat)

---

## 📌 About

This project is a real-time **Railway Traffic Control & Decision Support System** designed to simulate intelligent operations management for Indian Railways. It demonstrates AI-powered conflict detection, train precedence logic, and live monitoring — all through a full-stack web interface.

> 🤖 **Built with AI-assisted development** using GitHub Copilot (Claude Sonnet) — showcasing modern AI-human collaborative engineering workflows.

---

## ✨ Features

### 🔴 Core Functionality
| Feature | Description |
|---|---|
| Real-time Train Tracking | Live visualization of train positions and movements |
| Conflict Detection | Automatic identification of potential train collisions/crossings |
| AI Decision Support | Smart recommendations for traffic controllers |
| Interactive Track Layout | Visual representation of Indian railway infrastructure |
| Performance Monitoring | Track delays, throughput, and efficiency metrics |
| WebSocket Integration | Push-based real-time updates — no polling |

### 🏗️ Infrastructure Modeling
- **Multi-track Support** — Main lines, sidings, and freight tracks
- **Station Management** — Platforms, crossing points, operational details
- **Signal Systems** — Automatic signal state management
- **Junction Control** — Route setting and conflict prevention

### 🚆 Train Management
- **Multiple Train Types** — Express, Local, Freight, and Maintenance
- **Priority Scheduling** — Dynamic priority-based train ordering
- **Schedule Tracking** — Planned vs actual timing analysis
- **Delay Management** — Real-time delay calculation and mitigation

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.8+ · FastAPI · Uvicorn · Pydantic |
| **Frontend** | React · TypeScript · HTML5 Canvas API |
| **Real-time** | WebSockets (bidirectional push updates) |
| **Database** | SQLite (dev) — upgradeable to PostgreSQL |
| **DevOps** | Docker · Docker Compose ready |

---

## 📁 Project Structure

```
Railway-Management-Assistance/
├── v1_backend/
│   ├── main.py                  # FastAPI app, WebSocket server, REST endpoints
│   ├── models/
│   │   ├── infrastructure.py    # Track, Station, Junction models
│   │   ├── trains.py            # Train & TrainSchedule models
│   │   └── controller.py        # SectionController — conflict detection + AI logic
│   └── database/
│       └── setup.py             # DB initialization & sample data
├── v1_frontend/
│   └── src/
│       ├── App.tsx              # Root React component
│       ├── types.ts             # Full TypeScript type definitions
│       ├── components/          # UI components (track map, train list, dashboard)
│       └── services/            # WebSocket & API service layer
├── railway_traffic_control/     # Core traffic control algorithm module
├── railway_control.db           # SQLite database
├── v1_Dockerfile                # Docker build config
├── v1_requirements.txt          # Python dependencies
└── v1_package.json              # Node.js dependencies
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.8+
- Node.js 16+
- npm or yarn

### 1. Clone the Repository
```bash
git clone https://github.com/ramgaekwad/Railway-Management-Assistance.git
cd Railway-Management-Assistance
```

### 2. Backend Setup
```bash
cd v1_backend
pip install -r ../v1_requirements.txt
python main.py
```
> Backend runs on `http://localhost:8000`

### 3. Frontend Setup
```bash
cd v1_frontend
npm install
npm run dev
```
> Frontend runs on `http://localhost:5173` (Vite) or `http://localhost:3000`

### 4. Docker (One-command setup)
```bash
docker build -f v1_Dockerfile -t railway-control .
docker run -p 8000:8000 railway-control
```

---

## 🔌 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Health check |
| `GET` | `/api/infrastructure` | Get all stations, tracks, junctions |
| `GET` | `/api/trains` | Get all trains with live positions |
| `GET` | `/api/schedules` | Get all train schedules |
| `POST` | `/api/trains/{id}/update_position` | Update a train's position |
| `GET` | `/api/conflicts` | Get current & predicted conflicts |
| `GET` | `/api/recommendations` | Get AI traffic recommendations |
| `WS` | `/ws` | WebSocket — live status stream (2s updates) |

---

## 🗺️ Roadmap

- [x] **v1** — Backend API (FastAPI + WebSockets + SQLite)
- [x] **v1** — Frontend UI (React + TypeScript + Canvas)
- [x] **v1** — Real-time conflict detection engine
- [x] **v1** — Docker deployment
- [ ] **v2** — ML Delay Prediction model (`scikit-learn` integration)
- [ ] **v2** — `/api/predict_delay` endpoint
- [ ] **v2** — Analytics Dashboard (Chart.js / Recharts)
- [ ] **v2** — Unit tests + CI/CD pipeline
- [ ] **v2** — Live demo deployment (Render / Railway.app)

---

## 🤝 Development Methodology

This project was built using **AI-assisted development** with GitHub Copilot powered by Claude Sonnet. The `chat_with_copliot.md` file in the repo documents the full AI-human development conversation — a transparent record of how modern collaborative engineering works.

This is intentional and a feature, not a footnote. In 2025–26, working effectively with AI tools is a core engineering skill.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

<div align="center">
  Built by <a href="https://github.com/ramgaekwad">@ramgaekwad</a> · B.Tech AI & Data Science · 2nd Year
</div>