# 🚂 Railway Traffic Control System - Quick Start Guide

## ✅ System is Ready!

Your Railway Traffic Control System is now fully configured with **dynamic, interactive features**!

## 🎮 Interactive Features

This system is **NOT static** - it's fully dynamic and interactive:

- ✨ **Trains move automatically** in real-time
- 🎛️ **Control train speeds** with interactive sliders
- 🖱️ **Click and hover** on trains for details
- ⏸️ **Stop/Start trains** with control buttons
- 📊 **Real-time updates** via WebSocket (500ms)
- 🚨 **Live conflict detection** and AI recommendations

**See [INTERACTIVE_FEATURES.md](INTERACTIVE_FEATURES.md) for complete interactive features guide!**

## 🚀 How to Start the System

### Option 1: Automatic Startup (Easiest!)

1. Double-click `START_HERE.ps1` in the `railway_traffic_control` folder
2. This will automatically start both backend and frontend servers in separate windows
3. Wait a few seconds for both servers to initialize

### Option 2: Manual Startup

#### Start Backend Server:

1. Open PowerShell in the `railway_traffic_control` folder
2. Run: `.\start-backend.ps1`
3. Backend will be available at: http://localhost:8000

#### Start Frontend Server:

1. Open another PowerShell window in the `railway_traffic_control` folder
2. Run: `.\start-frontend.ps1`
3. Frontend will be available at: http://localhost:5173

### Option 3: Individual Component Startup

**Backend Only:**

```powershell
cd railway_traffic_control/backend
C:/H/Downloads/PS22/.venv/Scripts/python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Frontend Only:**

```powershell
cd railway_traffic_control/frontend
npm run dev
```

## 🌐 Access the Application

Once both servers are running:

1. **Open your browser** and go to: **http://localhost:5173**
2. The Railway Traffic Control System interface will load
3. You'll see:
   - Live track visualization with trains
   - Train status panel
   - Conflict alerts
   - AI recommendations

## 📡 API Endpoints

With the backend running, you can access:

- **API Documentation**: http://localhost:8000/docs
- **Infrastructure Data**: http://localhost:8000/api/infrastructure
- **Train Data**: http://localhost:8000/api/trains
- **Conflicts**: http://localhost:8000/api/conflicts
- **Recommendations**: http://localhost:8000/api/recommendations
- **WebSocket**: ws://localhost:8000/ws

## 🎯 What You Can Do

1. **View Live Train Positions**: See trains moving on the track
2. **Monitor Train Status**: Check speed, delays, and priorities
3. **Detect Conflicts**: See when trains have conflicts at stations
4. **Get AI Recommendations**: View intelligent suggestions for traffic control
5. **Real-time Updates**: WebSocket connection provides live updates every 2 seconds

## 🛠️ System Components

- **Backend**: FastAPI + Python (Port 8000)
  - 6 Stations (New Delhi, Ghaziabad, Moradabad, Bareilly, Lucknow, Goods Yard)
  - 6 Track Sections
  - 3 Active Trains (Express, Local, Freight)
  - 2 Junctions

- **Frontend**: React + TypeScript + Vite (Port 5173)
  - Interactive canvas-based track visualization
  - Real-time train tracking
  - Conflict alerts
  - Control panel with recommendations

## 🔧 Troubleshooting

**Port Already in Use:**

```powershell
# Find and stop process on port 8000
Get-NetTCPConnection -LocalPort 8000 | Select-Object -ExpandProperty OwningProcess | Stop-Process -Force

# Find and stop process on port 5173
Get-NetTCPConnection -LocalPort 5173 | Select-Object -ExpandProperty OwningProcess | Stop-Process -Force
```

**Backend Not Connecting:**

- Ensure Python virtual environment is activated
- Check that all dependencies are installed
- Verify port 8000 is not blocked by firewall

**Frontend Not Loading:**

- Clear browser cache
- Check browser console for errors
- Ensure backend is running first

## 📚 Additional Documentation

- See [README.md](README.md) for detailed features
- See [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) for architecture details
- See [GETTING_STARTED.md](GETTING_STARTED.md) for development guide

## 🎉 Enjoy!

The system is now running and ready to demonstrate intelligent railway traffic control!
