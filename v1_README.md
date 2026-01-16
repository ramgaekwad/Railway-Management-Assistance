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
- **Signal Systems**:  Automatic signal state management
- **Junction Control**: Route setting and conflict prevention

### Train Management
- **Multiple Train Types**: Express, Local, Freight, and Maintenance trains
- **Priority System**: Dynamic priority-based scheduling
- **Schedule Tracking**:  Planned vs actual timing analysis
- **Delay Management**: Real-time delay calculation and mitigation

## 🛠️ Technology Stack

- **Frontend**: React + TypeScript + Canvas API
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
```bash
cd backend
pip install -r requirements.txt
python main.py
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Docker Deployment
```bash
docker build -t railway-control . 
docker run -p 8000:8000 railway-control
```

## 🚀 Quick Start

1. **Start the Backend Server**: 
   ```bash
   cd backend && python main.py
   ```

2. **Start the Frontend Development Server**:
   ```bash
   cd frontend && npm run dev
   ```

3. **Access the Application**:
   - Open http://localhost:3000 in your browser
   - The system will automatically connect via WebSocket
   - Sample data with