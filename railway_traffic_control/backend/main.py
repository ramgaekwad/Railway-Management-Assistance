from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import sqlite3
import logging

from models.infrastructure import Track, Station, Junction, BlockSection, WeatherConditions
from models.trains import Train, TrainSchedule
from models.controller import SectionController
from database.setup import init_database, get_sample_data

# OSRD-inspired modules
from models.rolling_stock import (
    RollingStock, create_high_speed_train, create_freight_locomotive, 
    create_commuter_train, ComfortLevel, SignalingSystem
)
from models.pathfinding import (
    Pathfinder, InfrastructureGraph, ConflictDetector,
    build_graph_from_controller, PathfindingStatus
)
from models.simulation import (
    TrainSimulator, MarginValue, MarginType, SimulationScheduleItem,
    ReceptionSignal, ConstraintDistribution
)
from models.signaling import (
    SignalingSimulator, ZoneStatus, PhysicalSignal, Block, Route,
    create_bal_signal
)
from models.stdcm import (
    STDCMCalculator, TimetableManager, STDCMRequest, STDCMPathItem,
    create_stdcm_request
)

# Transport Fever 2 inspired world simulation
from models.world_simulation import (
    WorldSimulator, WorldClock, WeatherSystem, TrainPhysicsEngine,
    TimeScale, WeatherType, create_world_simulator
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Railway Traffic Control System",
    description="Advanced railway traffic control with OSRD-inspired features",
    version="2.0.0"
)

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

# Initialize OSRD-inspired components
infra_graph = build_graph_from_controller(controller)
pathfinder = Pathfinder(infra_graph)
signaling_sim = SignalingSimulator()
conflict_detector = ConflictDetector()
timetable_manager = TimetableManager(infra_graph)
train_simulator = TrainSimulator()

# Sample rolling stock catalog
rolling_stock_catalog: Dict[str, RollingStock] = {
    "HST_001": create_high_speed_train("HST_001", "TGV Duplex", 320),
    "FRT_001": create_freight_locomotive("FRT_001", "BB 27000", 100),
    "COM_001": create_commuter_train("COM_001", "Transilien", 140),
}

# Initialize Transport Fever 2 style world simulator
world_simulator = create_world_simulator()
logger.info("World simulator initialized with Transport Fever 2 features")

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
    stations, tracks, junctions, block_sections = get_sample_data()
    
    # Get current status of block sections from controller
    block_sections_with_status = []
    for block in block_sections:
        block_dict = block.to_dict()
        # Update with current occupation status from controller
        if block.id in controller.block_sections:
            live_block = controller.block_sections[block.id]
            block_dict.update({
                "is_occupied": live_block.is_occupied,
                "occupying_train_id": live_block.occupying_train_id,
                "reserved_for_train_id": live_block.reserved_for_train_id
            })
        block_sections_with_status.append(block_dict)
    
    return {
        "stations": [station.to_dict() for station in stations],
        "tracks": [track.to_dict() for track in tracks],
        "junctions": [junction.to_dict() for junction in junctions],
        "block_sections": block_sections_with_status,
        "weather": controller.weather.to_dict()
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

# ============================================
# World Simulation API (Transport Fever 2 style)
# ============================================

@app.get("/api/world")
async def get_world_state():
    """Get current world simulation state including time, weather, and statistics"""
    return world_simulator.get_state()

@app.post("/api/world/time-scale")
async def set_time_scale(data: dict):
    """Set simulation time scale (PAUSED, NORMAL, FAST, FASTER, ULTRA)"""
    scale_name = data.get("scale", "NORMAL").upper()
    try:
        scale = TimeScale[scale_name]
        world_simulator.set_time_scale(scale)
        return {"success": True, "time_scale": scale.name}
    except KeyError:
        return {"success": False, "error": f"Invalid time scale: {scale_name}"}

@app.post("/api/world/pause")
async def pause_simulation():
    """Pause the world simulation"""
    world_simulator.pause()
    return {"success": True, "paused": True}

@app.post("/api/world/resume")
async def resume_simulation():
    """Resume the world simulation"""
    world_simulator.resume()
    return {"success": True, "paused": False}

@app.post("/api/world/weather")
async def set_weather(data: dict):
    """Set weather conditions manually"""
    weather_name = data.get("weather", "clear").lower()
    try:
        weather_type = WeatherType(weather_name)
        world_simulator.weather.current_weather = weather_type
        world_simulator.weather._update_weather_effects()
        
        # Also set temperature if provided
        if "temperature" in data:
            world_simulator.weather.temperature = float(data["temperature"])
        if "wind_speed" in data:
            world_simulator.weather.wind_speed = float(data["wind_speed"])
            
        return {
            "success": True, 
            "weather": world_simulator.weather.to_dict()
        }
    except ValueError:
        return {"success": False, "error": f"Invalid weather type: {weather_name}"}

@app.get("/api/world/train/{train_id}/physics")
async def get_train_physics(train_id: str):
    """Get detailed physics state for a specific train"""
    physics = world_simulator.get_train_physics(train_id)
    if physics:
        return {"success": True, "physics": physics}
    return {"success": False, "error": "Train physics data not found"}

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

@app.get("/api/metrics")
async def get_system_metrics():
    """Get real-time system metrics"""
    trains = controller.get_all_trains()
    conflicts = controller.detect_conflicts()
    
    total_platforms = sum(len(station.platforms) for station in controller.stations.values())
    occupied_platforms = sum(
        sum(1 for p in station.platforms if p.current_occupancy is not None)
        for station in controller.stations.values()
    )
    
    return {
        "total_trains_active": len([t for t in trains if t.speed > 0]),
        "total_platforms_occupied": occupied_platforms,
        "total_platforms_available": total_platforms - occupied_platforms,
        "average_delay": sum(t.delay_minutes for t in trains) / len(trains) if trains else 0,
        "on_time_percentage": sum(t.on_time_performance for t in trains) / len(trains) if trains else 0,
        "conflicts_count": len(conflicts),
        "energy_consumption_total": sum(t.energy_consumption for t in trains),
        "passenger_count_current": sum(getattr(t, 'current_passengers', 0) for t in trains),
        "track_occupancy_percentage": len([t for t in trains if t.current_track_id]) / len(trains) * 100 if trains else 0,
        "signal_failures": 0,
        "weather_impact_level": "low" if controller.weather.speed_restriction_factor > 0.9 else "medium" if controller.weather.speed_restriction_factor > 0.7 else "high"
    }

@app.post("/api/weather")
async def update_weather(weather_data: dict):
    """Update weather conditions"""
    weather = WeatherConditions(
        temperature=weather_data.get("temperature", 25.0),
        precipitation=weather_data.get("precipitation", "none"),
        visibility=weather_data.get("visibility", 10000.0),
        wind_speed=weather_data.get("wind_speed", 10.0),
        track_conditions=weather_data.get("track_conditions", "dry"),
        speed_restriction_factor=weather_data.get("speed_restriction_factor", 1.0)
    )
    controller.update_weather(weather)
    return {"success": True, "weather": weather.to_dict()}

@app.post("/api/trains/add")
async def add_train(train_data: dict):
    """Add a new train to the system"""
    try:
        train = Train(
            id=train_data["id"],
            train_number=train_data["train_number"],
            name=train_data.get("name", f"Train {train_data['train_number']}"),
            current_station_id=train_data["start_station_id"],
            destination_station_id=train_data["end_station_id"],
            speed=0.0,
            max_speed=train_data.get("max_speed", 120.0),
            status=train_data.get("status", "stopped")
        )
        
        schedule = TrainSchedule(
            train_id=train.id,
            stations=[train_data["start_station_id"], train_data["end_station_id"]],
            departure_times=[datetime.now().isoformat()],
            arrival_times=[]
        )
        
        controller.trains[train.id] = train
        controller.schedules[train.id] = schedule
        
        await manager.broadcast({
            "type": "train_added",
            "train": train.to_dict(),
            "timestamp": datetime.now().isoformat()
        })
        
        logger.info(f"Train {train.train_number} added successfully")
        return {"success": True, "train": train.to_dict()}
    except Exception as e:
        logger.error(f"Error adding train: {str(e)}")
        return {"success": False, "error": str(e)}

@app.post("/api/trains/{train_id}/start")
async def start_train(train_id: str):
    """Start a specific train"""
    if train_id in controller.trains:
        train = controller.trains[train_id]
        train.status = "running"
        train.speed = train.max_speed * 0.5  # Start at 50% of max speed
        
        await manager.broadcast({
            "type": "train_started",
            "train_id": train_id,
            "timestamp": datetime.now().isoformat()
        })
        
        logger.info(f"Train {train_id} started")
        return {"success": True, "train": train.to_dict()}
    
    return {"success": False, "error": "Train not found"}

@app.post("/api/trains/{train_id}/stop")
async def stop_train(train_id: str):
    """Stop a specific train"""
    if train_id in controller.trains:
        train = controller.trains[train_id]
        train.status = "stopped"
        train.speed = 0.0
        
        await manager.broadcast({
            "type": "train_stopped",
            "train_id": train_id,
            "timestamp": datetime.now().isoformat()
        })
        
        logger.info(f"Train {train_id} stopped")
        return {"success": True, "train": train.to_dict()}
    
    return {"success": False, "error": "Train not found"}

@app.delete("/api/trains/{train_id}")
async def delete_train(train_id: str):
    """Delete a train from the system"""
    if train_id in controller.trains:
        train = controller.trains.pop(train_id)
        if train_id in controller.schedules:
            controller.schedules.pop(train_id)
        
        # Release any occupied blocks
        for block in controller.block_sections.values():
            if block.occupying_train_id == train_id:
                block.release()
            if block.reserved_for_train_id == train_id:
                block.reserved_for_train_id = None
        
        await manager.broadcast({
            "type": "train_deleted",
            "train_id": train_id,
            "timestamp": datetime.now().isoformat()
        })
        
        logger.info(f"Train {train_id} deleted")
        return {"success": True}
    
    return {"success": False, "error": "Train not found"}

@app.post("/api/simulation/start-all")
async def start_all_trains():
    """Start all trains in the system"""
    count = 0
    for train in controller.trains.values():
        if train.status == "stopped":
            train.status = "running"
            train.speed = train.max_speed * 0.5
            count += 1
    
    await manager.broadcast({
        "type": "all_trains_started",
        "count": count,
        "timestamp": datetime.now().isoformat()
    })
    
    logger.info(f"Started {count} trains")
    return {"success": True, "count": count}

@app.post("/api/simulation/stop-all")
async def stop_all_trains():
    """Stop all trains in the system"""
    count = 0
    for train in controller.trains.values():
        if train.status == "running":
            train.status = "stopped"
            train.speed = 0.0
            count += 1
    
    await manager.broadcast({
        "type": "all_trains_stopped",
        "count": count,
        "timestamp": datetime.now().isoformat()
    })
    
    logger.info(f"Stopped {count} trains")
    return {"success": True, "count": count}

@app.post("/api/simulation/emergency-stop")
async def emergency_stop():
    """Emergency stop all trains immediately"""
    for train in controller.trains.values():
        train.status = "emergency_stop"
        train.speed = 0.0
    
    await manager.broadcast({
        "type": "emergency_stop",
        "timestamp": datetime.now().isoformat()
    })
    
    logger.warning("EMERGENCY STOP activated")
    return {"success": True, "message": "All trains stopped immediately"}

@app.post("/api/simulation/reset")
async def reset_simulation():
    """Reset the entire simulation to initial state"""
    # Reinitialize database
    init_database()
    
    # Clear controller state
    controller.trains.clear()
    controller.schedules.clear()
    
    # Reload initial data
    stations, tracks, junctions, block_sections = get_sample_data()
    
    # Reset block sections
    for block in block_sections:
        if block.id in controller.block_sections:
            controller.block_sections[block.id].release()
            controller.block_sections[block.id].reserved_for_train_id = None
    
    await manager.broadcast({
        "type": "simulation_reset",
        "timestamp": datetime.now().isoformat()
    })
    
    logger.info("Simulation reset to initial state")
    return {"success": True, "message": "Simulation reset successfully"}


# ============================================
# OSRD-Inspired Advanced API Endpoints
# ============================================

# Pydantic models for request validation
class SimulationRequest(BaseModel):
    rolling_stock_id: str
    origin: str
    destination: str
    comfort: str = "STANDARD"
    margin_type: Optional[str] = None
    margin_value: Optional[float] = None

class PathfindingRequest(BaseModel):
    origin: str
    destination: str
    rolling_stock_id: Optional[str] = None
    avoid_blocks: Optional[List[str]] = None

class STDCMRequestModel(BaseModel):
    rolling_stock_id: str
    origin: str
    destination: str
    start_time: str
    via_points: Optional[List[str]] = None
    stop_durations: Optional[Dict[str, float]] = None
    margin_percentage: float = 5.0
    max_departure_delay_minutes: int = 120

# Rolling Stock Endpoints
@app.get("/api/v2/rolling-stock")
async def get_rolling_stock_catalog():
    """Get available rolling stock catalog"""
    return {
        "rolling_stock": [rs.to_dict() for rs in rolling_stock_catalog.values()],
        "total": len(rolling_stock_catalog)
    }

@app.get("/api/v2/rolling-stock/{rs_id}")
async def get_rolling_stock(rs_id: str):
    """Get specific rolling stock details"""
    rs = rolling_stock_catalog.get(rs_id)
    if not rs:
        raise HTTPException(status_code=404, detail="Rolling stock not found")
    return rs.to_dict()

@app.get("/api/v2/rolling-stock/{rs_id}/effort-curve")
async def get_effort_curve(rs_id: str, speed: float = None):
    """Get effort curve data for rolling stock"""
    rs = rolling_stock_catalog.get(rs_id)
    if not rs:
        raise HTTPException(status_code=404, detail="Rolling stock not found")
    
    if speed is not None:
        effort = rs.get_tractive_effort(speed)
        return {"speed": speed, "effort": effort}
    
    return {"effort_curves": {k: v.to_dict() for k, v in rs.effort_curves.items()}}

# Pathfinding Endpoints
@app.post("/api/v2/pathfinding")
async def find_path(request: PathfindingRequest):
    """Find path between two points with optional rolling stock constraints"""
    rolling_stock = rolling_stock_catalog.get(request.rolling_stock_id) if request.rolling_stock_id else None
    avoid_blocks = set(request.avoid_blocks) if request.avoid_blocks else None
    
    result = pathfinder.find_path(
        origin=request.origin,
        destination=request.destination,
        rolling_stock=rolling_stock,
        avoid_blocks=avoid_blocks
    )
    
    return result.to_dict()

@app.get("/api/v2/pathfinding/graph")
async def get_infrastructure_graph():
    """Get infrastructure graph for visualization"""
    return {
        "nodes": list(infra_graph.nodes.keys()),
        "edges": {k: list(v.keys()) for k, v in infra_graph.edges.items()},
        "total_tracks": len(infra_graph.tracks)
    }

# Simulation Endpoints
@app.post("/api/v2/simulation")
async def run_simulation(request: SimulationRequest):
    """Run train simulation on a path"""
    rolling_stock = rolling_stock_catalog.get(request.rolling_stock_id)
    if not rolling_stock:
        raise HTTPException(status_code=404, detail="Rolling stock not found")
    
    # Find path
    path_result = pathfinder.find_path(request.origin, request.destination, rolling_stock)
    if path_result.status != PathfindingStatus.SUCCESS:
        raise HTTPException(status_code=400, detail=f"Pathfinding failed: {path_result.status.value}")
    
    # Setup margin if provided
    margin = None
    if request.margin_type and request.margin_value:
        margin_type = MarginType(request.margin_type)
        margin = MarginValue(margin_type=margin_type, value=request.margin_value)
    
    # Run simulation
    comfort = ComfortLevel[request.comfort]
    result = train_simulator.simulate(
        path=path_result.path,
        rolling_stock=rolling_stock,
        comfort=comfort
    )
    
    return {
        "path": path_result.to_dict(),
        "simulation": result.to_dict(),
        "summary": {
            "total_distance_km": path_result.total_distance / 1000,
            "estimated_time_minutes": result.final.times[-1] / 60 if result.final.times else 0,
            "energy_consumption_kwh": result.final.energy_consumption,
            "max_speed_reached_kmh": max(result.final.speeds) * 3.6 if result.final.speeds else 0
        }
    }

@app.get("/api/v2/simulation/mrsp")
async def calculate_mrsp(origin: str, destination: str, rolling_stock_id: str):
    """Calculate Most Restrictive Speed Profile for a path"""
    rolling_stock = rolling_stock_catalog.get(rolling_stock_id)
    if not rolling_stock:
        raise HTTPException(status_code=404, detail="Rolling stock not found")
    
    path_result = pathfinder.find_path(origin, destination, rolling_stock)
    if path_result.status != PathfindingStatus.SUCCESS:
        raise HTTPException(status_code=400, detail="Pathfinding failed")
    
    mrsp = train_simulator.compute_mrsp(path_result.path, rolling_stock)
    return mrsp.to_dict()

# Signaling Endpoints
@app.get("/api/v2/signaling/status")
async def get_signaling_status():
    """Get current signaling system status"""
    # Sync zone states from controller
    for block_id, block in controller.block_sections.items():
        status = ZoneStatus.OCCUPIED if block.is_occupied else ZoneStatus.CLEAR
        signaling_sim.set_zone_status(block_id, status)
    
    signal_states = signaling_sim.evaluate_all_signals()
    
    return {
        "signals": {k: v.to_dict() for k, v in signal_states.items()},
        "zone_states": {k: v.value for k, v in signaling_sim.zone_states.items()},
        "available_systems": list(signaling_sim.drivers.keys())
    }

@app.get("/api/v2/signaling/signal/{signal_id}")
async def get_signal_state(signal_id: str):
    """Get state of specific signal"""
    state = signaling_sim.evaluate_signal(signal_id)
    if not state:
        raise HTTPException(status_code=404, detail="Signal not found")
    return state.to_dict()

@app.post("/api/v2/signaling/zone/{zone_id}/occupy")
async def occupy_zone(zone_id: str, occupied: bool = True):
    """Set zone occupation status"""
    signaling_sim.set_zone_occupied(zone_id, occupied)
    
    # Re-evaluate affected signals
    signal_states = signaling_sim.evaluate_all_signals()
    
    return {
        "zone_id": zone_id,
        "occupied": occupied,
        "affected_signals": {k: v.to_dict() for k, v in signal_states.items()}
    }

# STDCM Endpoints
@app.post("/api/v2/stdcm")
async def calculate_stdcm(request: STDCMRequestModel):
    """Calculate STDCM - find available slot for a new train"""
    rolling_stock = rolling_stock_catalog.get(request.rolling_stock_id)
    if not rolling_stock:
        raise HTTPException(status_code=404, detail="Rolling stock not found")
    
    start_time = datetime.fromisoformat(request.start_time)
    
    stdcm_request = create_stdcm_request(
        rolling_stock=rolling_stock,
        origin=request.origin,
        destination=request.destination,
        start_time=start_time,
        via_points=request.via_points,
        stop_durations=request.stop_durations,
        margin_percentage=request.margin_percentage
    )
    stdcm_request.maximum_departure_delay = timedelta(minutes=request.max_departure_delay_minutes)
    
    result = timetable_manager.find_slot(stdcm_request)
    
    return result.to_dict()

@app.get("/api/v2/stdcm/conflicts")
async def get_stdcm_conflicts(train_ids: Optional[str] = None):
    """Get conflicts between trains in timetable"""
    train_id_list = train_ids.split(",") if train_ids else None
    conflicts = timetable_manager.get_conflicts(train_id_list)
    return {"conflicts": [c.to_dict() for c in conflicts]}

@app.get("/api/v2/stdcm/capacity")
async def get_capacity_usage(start_time: str, end_time: str, zones: Optional[str] = None):
    """Get capacity usage for zones in time range"""
    time_range = (
        datetime.fromisoformat(start_time),
        datetime.fromisoformat(end_time)
    )
    zone_ids = zones.split(",") if zones else None
    
    usage = timetable_manager.get_capacity_usage(time_range, zone_ids)
    return {"capacity_usage": usage}

# Conflict Detection Endpoints
@app.post("/api/v2/conflicts/detect")
async def detect_route_conflicts(train_requirements: Dict[str, List[Dict]]):
    """Detect conflicts between provided train route requirements"""
    from models.pathfinding import RouteRequirement
    
    for train_id, reqs in train_requirements.items():
        requirements = []
        for req in reqs:
            requirements.append(RouteRequirement(
                route_id=req.get("route_id", ""),
                zone_id=req.get("zone_id", ""),
                entry_detector=req.get("entry_detector", ""),
                exit_detector=req.get("exit_detector", ""),
                begin_time=datetime.fromisoformat(req["begin_time"]),
                end_time=datetime.fromisoformat(req["end_time"]),
                switches=req.get("switches", {})
            ))
        conflict_detector.add_train_requirements(train_id, requirements)
    
    conflicts = conflict_detector.detect_conflicts()
    return {"conflicts": [c.to_dict() for c in conflicts]}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        last_tick_time = datetime.now()
        
        while True:
            # Calculate real time delta
            current_time = datetime.now()
            real_delta = (current_time - last_tick_time).total_seconds()
            last_tick_time = current_time
            
            # Update world simulation (Transport Fever 2 style)
            world_state = world_simulator.tick(real_delta)
            
            # Apply weather effects to controller
            weather_adhesion = world_simulator.weather.get_adhesion_factor()
            weather_speed_factor = world_simulator.weather.get_speed_restriction_factor()
            controller.weather.speed_restriction_factor = weather_speed_factor
            
            # Simulate train movement with physics
            for train in controller.trains.values():
                if train.speed > 0 or train.current_track_id:
                    track = controller.tracks.get(train.current_track_id)
                    gradient = track.gradient if track else 0.0
                    
                    # Get curve radius (assume straight if not specified)
                    curve_radius = getattr(track, 'curve_radius', 0) if track else 0
                    
                    # Use physics engine for realistic movement
                    physics_state = world_simulator.simulate_train(
                        train_id=train.id,
                        train_mass=train.mass,
                        max_power=train.power,
                        target_speed=train.speed if train.speed > 0 else train.max_speed * 0.8,
                        max_speed=train.max_speed,
                        gradient=gradient,
                        curve_radius=curve_radius,
                        delta_time=real_delta * world_simulator.clock.time_scale.value,
                        has_regen_braking=train.brake_type == "regenerative"
                    )
                    
                    # Update train energy consumption from physics
                    train.energy_consumed = physics_state.energy_consumed
            
            # Run the standard movement simulation for block sections and signals
            controller.simulate_realistic_movement(1.0 * world_simulator.clock.time_scale.value)
            
            # Get all block sections status
            block_sections_status = {
                block_id: {
                    **block.to_dict(),
                    "signal_aspect": next((sig.aspect for track in controller.tracks.values() 
                                          for sig in track.signals 
                                          if sig.controls_block_section == block_id), "unknown")
                }
                for block_id, block in controller.block_sections.items()
            }
            
            # Get all signals status
            signals_status = {
                sig.id: sig.to_dict()
                for track in controller.tracks.values()
                for sig in track.signals
            }
            
            # Get train physics for each train
            trains_data = []
            for train in controller.get_all_trains():
                train_dict = train.to_dict()
                physics = world_simulator.get_train_physics(train.id)
                if physics:
                    train_dict["physics"] = physics
                trains_data.append(train_dict)
            
            # Send periodic updates with world simulation data
            data = {
                "type": "status_update",
                "trains": trains_data,
                "block_sections": block_sections_status,
                "signals": signals_status,
                "conflicts": controller.detect_conflicts(),
                "world": {
                    "clock": world_state.get("clock", {}),
                    "weather": world_state.get("weather", {}),
                    "statistics": world_state.get("statistics", {})
                },
                "timestamp": datetime.now().isoformat()
            }
            await websocket.send_text(json.dumps(data))
            await asyncio.sleep(0.5)  # Update every 500ms for smooth animation
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)