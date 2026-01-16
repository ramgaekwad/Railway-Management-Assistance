# Railway Traffic Control System

An intelligent railway traffic control and decision support system prototype designed for Indian Railways operations. This system demonstrates AI-powered decision-making for train precedence and crossings in a railway section.

## 🚂 Features

### Core Functionality

- **Real-time Train Tracking**: Live visualization of train positions and movements
- **Intelligent Conflict Detection**: Automatic identification of potential train conflicts
- **AI Decision Support**: Smart recommendations for traffic controllers
- **Interactive Track Layout**: Visual representation of railway infrastructure
- **Performance Monitoring**: Track delays, throughput, and efficiency metrics
- **WebSocket Integration**: Real-time updates for live monitoring

### Infrastructure Modeling

- **Multi-track Support**: Main lines, sidings, and freight tracks
- **Station Management**: Platforms, crossing points, and operational details
- **Signal Systems**: Automatic signal state management
- **Junction Control**: Route setting and conflict prevention

### Train Management

- **Multiple Train Types**: Express, Local, Freight, and Maintenance trains
- **Priority System**: Dynamic priority-based scheduling
- **Schedule Tracking**: Planned vs actual timing analysis
- **Delay Management**: Real-time delay calculation and mitigation

## 🛠️ Technology Stack

- **Frontend**: React + TypeScript + Canvas API + Vite
- **Backend**: Python + FastAPI + SQLite
- **Real-time Communication**: WebSockets
- **Visualization**: HTML5 Canvas with custom railway graphics
- **Database**: SQLite for development (easily upgradeable)

## 📦 Installation & Setup

### Prerequisites

- Python 3.8+
- Node.js 16+
- npm or yarn

### Backend Setup

1. Navigate to the backend directory:

```powershell
cd railway_traffic_control/backend
```

2. Install Python dependencies:

```powershell
pip install -r requirements.txt
```

3. Start the backend server:

```powershell
python main.py
```

The backend API will be available at http://localhost:8000

### Frontend Setup

1. Navigate to the frontend directory:

```powershell
cd railway_traffic_control/frontend
```

2. Install Node dependencies:

```powershell
npm install
```

3. Start the development server:

```powershell
npm run dev
```

The frontend will be available at http://localhost:5173

### Docker Deployment (Optional)

```powershell
docker build -t railway-control .
docker run -p 8000:8000 railway-control
```

## 🚀 Quick Start

1. **Start the Backend Server**:

   ```powershell
   cd backend
   python main.py
   ```

2. **Start the Frontend Development Server**:

   ```powershell
   cd frontend
   npm run dev
   ```

3. **Access the Application**:
   - Open http://localhost:5173 in your browser
   - The system will automatically connect via WebSocket
   - Sample data with 3 trains and 6 stations will be loaded

## 📊 Project Structure

```
railway_traffic_control/
├── backend/
│   ├── main.py                 # FastAPI application entry point
│   ├── requirements.txt        # Python dependencies
│   ├── models/
│   │   ├── infrastructure.py   # Track, Station, Junction models
│   │   ├── trains.py          # Train and Schedule models
│   │   └── controller.py      # Section Controller logic
│   └── database/
│       └── setup.py           # Database initialization
├── frontend/
│   ├── package.json           # Node dependencies
│   ├── vite.config.ts         # Vite configuration
│   ├── tsconfig.json          # TypeScript configuration
│   ├── index.html             # HTML entry point
│   └── src/
│       ├── main.tsx           # React entry point
│       ├── App.tsx            # Main application component
│       ├── App.css            # Application styles
│       ├── types.ts           # TypeScript type definitions
│       ├── components/
│       │   ├── TrackVisualization.tsx
│       │   ├── TrainList.tsx
│       │   ├── ConflictAlerts.tsx
│       │   └── ControlPanel.tsx
│       └── services/
│           └── api.ts         # API client
├── Dockerfile                 # Docker configuration
└── README.md                  # This file
```

## 🎯 Sample Data

The system initializes with:

- **6 Stations**: New Delhi, Ghaziabad, Moradabad, Bareilly, Lucknow, Goods Yard
- **6 Track Sections**: Main lines and sidings connecting stations
- **2 Junctions**: New Delhi Junction and Moradabad Junction
- **3 Active Trains**:
  - Rajdhani Express (Priority 9, Express)
  - Mumbai Local (Priority 5, Local)
  - Goods Special (Priority 3, Freight)

## 🔧 API Endpoints

### Infrastructure

- `GET /api/infrastructure` - Get all stations, tracks, and junctions

### Trains

- `GET /api/trains` - Get all active trains
- `POST /api/trains/{train_id}/update_position` - Update train position

### Schedules

- `GET /api/schedules` - Get all train schedules

### Decision Support

- `GET /api/conflicts` - Get detected conflicts
- `GET /api/recommendations` - Get AI recommendations

### WebSocket

- `WS /ws` - Real-time updates (connects automatically)

## 📈 Next Steps (Phase 2)

1. **Advanced AI/ML Integration**

   - Conflict prediction algorithms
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
