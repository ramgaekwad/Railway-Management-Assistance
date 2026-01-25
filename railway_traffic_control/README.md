# 🚂 Railway Traffic Control System

An intelligent railway traffic control and decision support system prototype designed for Indian Railways operations with OSRD-like features. This system demonstrates AI-powered decision-making for train precedence and crossings with realistic block section control, automatic signaling, and train protection systems.

## 🎯 Overview

This is a fully functional prototype of an **Intelligent Railway Traffic Control and Decision Support System** featuring:

- **Real-time Train Tracking**: Live visualization of train positions and movements
- **Automatic Block Section Control**: Prevents train conflicts with realistic blocking
- **4-Aspect Automatic Signaling**: Green → Yellow → Double Yellow → Red signal states
- **ATP (Automatic Train Protection)**: Emergency braking and collision prevention
- **Interactive Controls**: Add trains, control speeds, and manage operations
- **WebSocket Integration**: Real-time updates every 500ms
- **OSRD-Inspired Features**: Professional railway simulation capabilities

## ✅ What's Implemented

### Complete Project Structure

```
railway_traffic_control/
├── backend/                    ✅ Python FastAPI Backend
│   ├── main.py                # API server with WebSocket support
│   ├── requirements.txt       # Python dependencies
│   ├── models/
│   │   ├── infrastructure.py  # Track, Station, Block Section, Signal models
│   │   ├── trains.py         # Train and Schedule models
│   │   ├── controller.py     # AI Controller & Conflict Detection
│   │   ├── pathfinding.py    # A* pathfinding system
│   │   ├── rolling_stock.py  # Rolling stock management
│   │   ├── simulation.py     # Physics-based simulation
│   │   ├── signaling.py      # Multi-system signaling
│   │   └── stdcm.py          # STDCM routing
│   └── database/
│       └── setup.py          # Sample data initialization
│
├── frontend/                  ✅ React + TypeScript Frontend
│   ├── package.json          # Node dependencies
│   ├── vite.config.ts        # Build configuration
│   ├── tsconfig.json         # TypeScript config
│   ├── index.html            # Entry HTML
│   └── src/
│       ├── main.tsx          # React entry point
│       ├── App.tsx           # Main application
│       ├── types.ts          # TypeScript definitions
│       ├── components/
│       │   ├── TrackVisualization.tsx  # Live canvas track map
│       │   ├── TrainList.tsx           # Train status panel
│       │   ├── ConflictAlerts.tsx      # Conflict notifications
│       │   ├── ControlPanel.tsx        # System controls
│       │   └── AddTrainModal.tsx       # Add train interface
│       └── services/
│           └── api.ts        # Backend API client
│
├── README.md                 ✅ This documentation
├── SYSTEM_FEATURES_GUIDE.md  ✅ Complete features documentation
├── USER_GUIDE.md             ✅ Interactive controls and usage
├── Dockerfile                ✅ Container deployment
├── start-backend.ps1         ✅ Backend startup script
├── start-frontend.ps1        ✅ Frontend startup script
└── START_HERE.ps1           ✅ Automatic startup script
```

## 🛠️ Technology Stack

- **Frontend**: React + TypeScript + Canvas API + Vite
- **Backend**: Python + FastAPI + SQLite
- **Real-time Communication**: WebSockets
- **Visualization**: HTML5 Canvas with custom railway graphics
- **Database**: SQLite for development (easily upgradeable)

## 📦 Installation & Setup

### Prerequisites

- **Python 3.8+** installed
- **Node.js 16+** and npm installed
- **Terminal/PowerShell** access

### Quick Start (Automatic)

1. **Double-click** `START_HERE.ps1` in the `railway_traffic_control` folder
2. This automatically starts both backend and frontend servers
3. Wait for both servers to initialize
4. Open browser to **http://localhost:5173**

### Manual Installation

#### Backend Setup

1. Navigate to the backend directory:

````powershell
```powershell
cd railway_traffic_control/backend
pip install -r requirements.txt
python main.py
````

Server runs on: **http://localhost:8000**

#### Frontend Setup

```powershell
cd railway_traffic_control/frontend
npm install
npm run dev
```

Server runs on: **http://localhost:5173**

### Alternative Startup Scripts

- **Backend Only**: `.\start-backend.ps1`
- **Frontend Only**: `.\start-frontend.ps1`

## 🎮 Key Features at a Glance

### 🚦 Realistic Railway Operations

- **Block Section Control**: Trains cannot enter occupied blocks
- **Automatic Signaling**: 4-aspect signals (Green/Yellow/Double Yellow/Red)
- **Train Protection**: ATP prevents collisions with emergency braking
- **Double-Line Tracks**: Separate UP and DOWN lines
- **Route Reservation**: Multi-block route locking system

### 🎛️ Interactive Controls

- **Add New Trains**: Dynamic train creation with custom parameters
- **Speed Control**: Real-time speed adjustment with sliders
- **System Controls**: Start All, Stop All, Emergency Stop, Reset
- **Train Management**: Individual train start/stop/delete controls
- **Real-time Stats**: Live metrics and performance monitoring

### 📊 Advanced Features

- **OSRD-Inspired Systems**: Rolling stock, pathfinding, simulation
- **Multiple Signaling Systems**: BAL, BAPR, TVM300, TVM430, ETCS L2
- **Physics Simulation**: Realistic acceleration, braking, energy consumption
- **Conflict Detection**: AI-powered conflict prediction and resolution

## 🚀 Getting Started

1. **Installation**: Follow the setup instructions above
2. **Start System**: Use `START_HERE.ps1` or manual startup
3. **Open Browser**: Navigate to http://localhost:5173
4. **Add Trains**: Use the "➕ Add Train" button
5. **Watch Operations**: Observe automatic signaling and train movements
6. **Interact**: Use controls to manage train operations

## 📚 Documentation

- **[SYSTEM_FEATURES_GUIDE.md](SYSTEM_FEATURES_GUIDE.md)**: Complete technical features and implementation details
- **[USER_GUIDE.md](USER_GUIDE.md)**: Interactive controls, visual guide, and usage instructions

## 🎨 What You'll See

### Main Interface Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🚂 Railway Traffic Control System                    🟢 Connected     │
├──────────────┬─────────────────────────────────────────┬────────────────┤
│  TRAIN LIST  │      TRACK VISUALIZATION DIAGRAM        │  CONTROL PANEL │
│              │                                         │                │
│  • EXP_001   │  ┌─────────────────────────────────┐   │  System Stats  │
│    Express   │  │  [Station A]──🟢──[Block 1]──  │   │  • 4 Trains    │
│    120 km/h  │  │      UP:   ═══🚂═══════════     │   │  • 2 Running   │
│    🟢 Running│  │      DOWN: ═════════════════     │   │  • 95% OTP     │
│              │  │                                 │   │                │
│  [Controls]  │  │  [Block 2]──🔴──[Station B]──   │   │  Add Train     │
│  ▶️ Start    │  │      UP:   ═════════════════     │   │  ➕ Add Train  │
│  ⏸️ Stop     │  │      DOWN: ═══════════════🚂     │   │                │
│  🗑️ Delete   │  └─────────────────────────────────┘   │  System Ctrl   │
└──────────────┴─────────────────────────────────────────┴────────────────┘
```

### Track Elements

- **🟢 Green Signals**: Clear to proceed at line speed
- **🟡 Yellow Signals**: Caution, prepare to stop
- **🔴 Red Signals**: Stop, block ahead occupied
- **Block Overlays**: Blue (clear), Orange (reserved), Red (occupied)
- **Trains**: Color-coded rectangles with real-time movement

## 🔧 System Requirements

- **Operating System**: Windows 10/11, macOS, Linux
- **Python**: 3.8 or higher
- **Node.js**: 16.x or higher
- **Browser**: Chrome, Firefox, Safari, Edge (WebSocket support required)
- **RAM**: 2GB minimum, 4GB recommended
- **Storage**: 500MB for dependencies and data

## ⚡ Performance Features

- **Real-time Updates**: 500ms WebSocket refresh rate
- **Smooth Animations**: Canvas-based train movement
- **Efficient Rendering**: Optimized for 60fps visualization
- **Scalable Architecture**: Supports multiple simultaneous trains
- **Low Latency**: Sub-100ms response times for controls

## 🎯 Use Cases

- **Railway Training**: Educational tool for understanding traffic control
- **Prototype Development**: Base for more advanced railway systems
- **Demonstration**: Showcase of modern railway control concepts
- **Research**: Platform for testing routing and scheduling algorithms
- **Integration**: Foundation for larger railway management systems

## 🚨 Quick Troubleshooting

### Backend Won't Start

```powershell
# Check Python version
python --version

# Install dependencies
pip install -r requirements.txt

# Try alternative Python command
python3 main.py
```

### Frontend Won't Start

```powershell
# Check Node.js version
node --version

# Clear npm cache
npm cache clean --force

# Reinstall dependencies
rm -rf node_modules package-lock.json
npm install
```

### WebSocket Connection Issues

- Ensure backend is running on port 8000
- Check firewall settings
- Verify no other applications are using port 8000/5173

## 📞 Support

For issues or questions:

1. Check the troubleshooting section above
2. Review [SYSTEM_FEATURES_GUIDE.md](SYSTEM_FEATURES_GUIDE.md) for technical details
3. Consult [USER_GUIDE.md](USER_GUIDE.md) for usage instructions

---

**Ready to control trains like a professional railway dispatcher? Let's get started! 🚂✨**

- Dynamic scheduling optimization
- Pattern recognition for recurring delays

2. **Real-world Data Integration**
   - GPS tracking integration
   - Weather API integration
   - Maintenance schedule integration

3. **Enhanced Visualization**
   - 3D track layouts
   - Predictive timeline views
   - Mobile controller app

4. **Performance Analytics**
   - KPI dashboards
   - Historical analysis
   - Passenger impact metrics

## 🤝 Contributing

This is a prototype system for demonstration purposes. For production deployment:

- Implement proper authentication and authorization
- Add comprehensive error handling
- Increase test coverage
- Implement data validation
- Add logging and monitoring
- Scale database to PostgreSQL or similar

## 📄 License

This project is created as a prototype for Indian Railways traffic control system demonstration.

## 👥 Contact

For questions or feedback about this prototype, please refer to the project documentation.

---

**Note**: This is a prototype system demonstrating the core concepts of an intelligent railway traffic control system. It is not intended for production use without proper safety certifications and testing.
