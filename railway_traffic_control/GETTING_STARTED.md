# Railway Traffic Control System - Getting Started Guide

## First Steps After Project Setup

Congratulations! Your Railway Traffic Control System prototype is now set up. Follow these first steps to get started:

### 1. Install Backend Dependencies

Open a PowerShell terminal and navigate to the backend directory:

```powershell
cd railway_traffic_control\backend
pip install -r requirements.txt
```

This will install:

- FastAPI (web framework)
- Uvicorn (ASGI server)
- WebSockets (real-time communication)
- Pydantic (data validation)

### 2. Install Frontend Dependencies

Open a new PowerShell terminal and navigate to the frontend directory:

```powershell
cd railway_traffic_control\frontend
npm install
```

This will install:

- React & React DOM
- TypeScript
- Vite (build tool)
- Axios (HTTP client)

### 3. Start the Backend Server

In the backend terminal:

```powershell
python main.py
```

You should see output like:

```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 4. Start the Frontend Development Server

In the frontend terminal:

```powershell
npm run dev
```

You should see output like:

```
  VITE v4.4.5  ready in 500 ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
```

### 5. Open the Application

Open your web browser and navigate to:

```
http://localhost:5173
```

You should see the Railway Traffic Control System interface with:

- **Left Panel**: List of 3 active trains
- **Center Panel**: Live track visualization with 6 stations
- **Right Panel**: AI recommendations and control panel

### 6. Explore the Features

#### Train Visualization

- The center panel shows a live track diagram
- Trains are color-coded:
  - Red = Express trains
  - Green = Local trains
  - Purple = Freight trains
- Trains update their positions in real-time via WebSocket

#### Click on Trains

- Click on any train in the left panel to select it
- The selected train will be highlighted in orange on the track

#### View Conflicts

- When multiple trains are at the same station, conflicts will appear in the left panel
- Resolution options will be suggested

#### AI Recommendations

- The right panel shows AI-generated recommendations
- Recommendations include confidence levels and expected improvements

### 7. Understanding the Sample Data

The system initializes with realistic Indian Railways data:

**Stations (6)**:

1. New Delhi (Junction) - KM 0
2. Ghaziabad - KM 25
3. Moradabad (Junction) - KM 75
4. Bareilly - KM 125
5. Lucknow - KM 175
6. Goods Yard - KM 45

**Trains (3)**:

1. **EXP_001 - Rajdhani Express**

   - Type: Express
   - Priority: 9 (highest)
   - Max Speed: 130 km/h
   - Current Location: New Delhi

2. **LOC_002 - Mumbai Local**

   - Type: Local
   - Priority: 5 (medium)
   - Max Speed: 100 km/h
   - Current Location: Ghaziabad

3. **FRT_003 - Goods Special**
   - Type: Freight
   - Priority: 3 (low)
   - Max Speed: 75 km/h
   - Current Location: Moradabad

### 8. Next Steps for Development

Now that your foundation is set up, here are the next steps:

#### Phase 1: Test and Understand (Week 1)

1. Explore the codebase structure
2. Understand the data models in `backend/models/`
3. Review the API endpoints in `backend/main.py`
4. Examine the React components in `frontend/src/components/`

#### Phase 2: Enhance Visualization (Week 2)

1. Add train movement animations
2. Implement signal visualization
3. Add zoom and pan controls
4. Create better station graphics

#### Phase 3: Implement AI Features (Week 3-4)

1. Add conflict prediction algorithms
2. Implement basic optimization logic
3. Create schedule adherence tracking
4. Add performance metrics

#### Phase 4: Add Real Data (Week 5-6)

1. Import real Indian Railways timetable data
2. Add realistic delay scenarios
3. Implement historical data storage
4. Create performance dashboards

### 9. Customization Guide

#### Adding a New Station

Edit `backend/database/setup.py` and add a new station to the `stations` list:

```python
Station(
    id="STA_G",
    name="Your Station Name",
    position=200.0,  # KM position
    platforms=[
        Platform(id="PF_G1", length=400, track_id="TRK_XX", can_handle_trains=["express", "local"])
    ],
    is_crossing_station=False
)
```

#### Adding a New Train

Edit `backend/models/controller.py` in the `_create_sample_trains` method:

```python
new_train = Train(
    id="YOUR_001",
    name="Your Train Name",
    train_type=TrainType.EXPRESS,
    priority=8,
    current_station_id="STA_A",
    speed=100.0,
    max_speed=130
)
self.trains[new_train.id] = new_train
```

### 10. Troubleshooting

**Backend won't start?**

- Make sure Python 3.8+ is installed: `python --version`
- Check if port 8000 is available
- Verify all dependencies are installed: `pip list`

**Frontend won't start?**

- Make sure Node.js 16+ is installed: `node --version`
- Check if port 5173 is available
- Delete `node_modules` and run `npm install` again

**WebSocket not connecting?**

- Ensure backend is running on port 8000
- Check browser console for errors
- Verify no firewall is blocking WebSocket connections

**No trains showing on map?**

- Check browser console for errors
- Verify API is returning data: http://localhost:8000/api/trains
- Check if WebSocket is connected (green indicator in header)

### 11. Development Tools

**Recommended VS Code Extensions**:

- Python
- Pylance
- ES7+ React/Redux/React-Native snippets
- TypeScript Vue Plugin (Volar)
- Prettier - Code formatter

**Useful Commands**:

```powershell
# Backend
python main.py                    # Start server
pip freeze > requirements.txt     # Update dependencies

# Frontend
npm run dev                       # Development server
npm run build                     # Production build
npm run preview                   # Preview production build
```

### 12. Documentation References

- **FastAPI**: https://fastapi.tiangolo.com/
- **React**: https://react.dev/
- **TypeScript**: https://www.typescriptlang.org/
- **Vite**: https://vitejs.dev/

---

## Support

If you encounter issues, check:

1. The README.md for detailed setup instructions
2. The guide document for the overall architecture
3. Console logs (browser and terminal) for error messages

Happy coding! 🚂
