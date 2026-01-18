from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import asyncio
import json
from datetime import datetime
from typing import Dict, List
import sqlite3
import logging

from models.infrastructure import Track, Station, Junction
from models.trains import Train, TrainSchedule
from models.controller import SectionController
from database.setup import init_database, get_sample_data

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Railway Traffic Control System")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database and controller
init_database()
controller = SectionController()

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except:
                disconnected.append(connection)
        
        # Remove disconnected connections
        for conn in disconnected:
            self.disconnect(conn)

manager = ConnectionManager()

@app.get("/")
async def root():
    return {"message": "Railway Traffic Control System API"}

@app.get("/api/infrastructure")
async def get_infrastructure():
    """Get complete infrastructure data"""
    stations, tracks, junctions = get_sample_data()
    return {
        "stations": [station.to_dict() for station in stations],
        "tracks": [track.to_dict() for track in tracks],
        "junctions": [junction.to_dict() for junction in junctions]
    }

@app.get("/api/trains")
async def get_trains():
    """Get all trains with current positions"""
    trains = controller.get_all_trains()
    return [train.to_dict() for train in trains]

@app.get("/api/schedules")
async def get_schedules():
    """Get all train schedules"""
    schedules = controller.get_all_schedules()
    return [schedule.to_dict() for schedule in schedules]

@app.post("/api/trains/{train_id}/update_position")
async def update_train_position(train_id: str, position_data: dict):
    """Update train position"""
    success = controller.update_train_position(
        train_id,
        position_data.get("current_station"),
        position_data.get("progress", 0.0)
    )
    
    if success:
        # Broadcast update to all connected clients
        await manager.broadcast({
            "type": "train_position_update",
            "train_id": train_id,
            "position": position_data,
            "timestamp": datetime.now().isoformat()
        })
        return {"success": True}
    
    return {"success": False, "error": "Train not found"}

@app.post("/api/trains/{train_id}/speed")
async def update_train_speed(train_id: str, speed_data: dict):
    """Update train speed"""
    success = controller.update_train_speed(train_id, speed_data.get("speed", 0.0))
    
    if success:
        await manager.broadcast({
            "type": "train_speed_update",
            "train_id": train_id,
            "speed": speed_data.get("speed"),
            "timestamp": datetime.now().isoformat()
        })
        return {"success": True}
    
    return {"success": False, "error": "Train not found"}

@app.get("/api/conflicts")
async def get_conflicts():
    """Get current and predicted conflicts"""
    conflicts = controller.detect_conflicts()
    return conflicts

@app.get("/api/recommendations")
async def get_recommendations():
    """Get AI recommendations for traffic control"""
    recommendations = controller.get_recommendations()
    return recommendations

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Simulate train movement
            controller.simulate_train_movement()
            
            # Send periodic updates
            data = {
                "type": "status_update",
                "trains": [train.to_dict() for train in controller.get_all_trains()],
                "conflicts": controller.detect_conflicts(),
                "timestamp": datetime.now().isoformat()
            }
            await websocket.send_text(json.dumps(data))
            await asyncio.sleep(0.5)  # Update every 500ms for smooth animation
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
