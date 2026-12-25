from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager, suppress
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import os
from pathlib import Path
from dataclasses import replace
import copy
import logging
import threading
import time
import uuid

from models.infrastructure import SignalingSimulator, WeatherConditions, ZoneStatus
from models.trains import (
    Train, TrainType, TrainStatus, RollingStock,
    build_default_rolling_stock_catalog, create_high_speed_train,
    create_freight_locomotive, create_commuter_train, ComfortLevel,
)
from models.controller import SectionController
from database.checkpoint import (
    count_events, list_runs, load_all_events, load_events,
    load_run_context, restore_checkpoint, save_checkpoint,
)

# OSRD-inspired modules
from models.pathfinding import ConflictDetector, PathfindingStatus, Pathfinder, build_graph_from_controller
from models.simulation import TrainSimulator, MarginValue, MarginType, SimulationMargins
from models.stdcm import TimetableManager, create_stdcm_request
from models.world_simulation import TimeScale, WeatherType
from models.dispatch import (
    build_historical_replay_view, build_time_distance_from_events, compare_dispatch_methods,
    compute_scenario_signature, evaluate_delay_predictor, get_deterministic_fixtures,
    run_scale_benchmarks, scenario_from_controller, validate_dispatch_plan,
    verify_time_distance_consistency,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_approval_lock = threading.RLock()
optimization_executor: Optional[ThreadPoolExecutor] = None
optimization_jobs: Dict[str, Dict[str, Any]] = {}
_optimization_cancel_events: Dict[str, threading.Event] = {}
_optimization_tasks: Dict[str, asyncio.Task] = {}


def _ensure_executor() -> ThreadPoolExecutor:
    global optimization_executor
    if optimization_executor is None:
        optimization_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="opt-worker")
    return optimization_executor


def _cancel_obsolete_jobs(reason: str = "Simulation reset"):
    for jid, job in list(optimization_jobs.items()):
        if job.get("status") in ("queued", "running"):
            ev = _optimization_cancel_events.get(jid)
            if ev is not None:
                ev.set()
            job["status"] = "obsolete"
            job["error"] = reason
            job["finished_at"] = datetime.now().isoformat()

def advance_simulation(elapsed):
    clock = world_simulator.clock
    if clock.is_paused or not clock.time_scale.value:
        return
    # Bound physics steps even when running at 64x.
    while elapsed > 0:
        step = min(elapsed, 1 / clock.time_scale.value)
        world_simulator.tick(step)
        controller.weather.speed_restriction_factor = world_simulator.weather.get_speed_restriction_factor()
        controller.simulate_realistic_movement(step * clock.time_scale.value)
        elapsed -= step
    controller.refresh_statistics()


async def simulation_loop():
    loop = asyncio.get_running_loop()
    last = saved = loop.time()
    while True:
        await asyncio.sleep(0.25)
        now = loop.time()
        advance_simulation(now - last)
        last = now
        if now - saved >= 5:
            save_checkpoint(app.state.database, controller)
            saved = now


@asynccontextmanager
async def lifespan(app):
    global dispatch_proposals, optimization_executor
    initialize_simulation()
    _ensure_executor()
    app.state.database = os.getenv("RAILWAY_DB") or Path(__file__).with_name("railway_control.db")
    if restore_checkpoint(app.state.database, controller):
        rebuild_planning_graph()
        dispatch_proposals = controller.dispatch_proposals
        timetable_manager.sync_planned_services(controller, rolling_stock_catalog)
    controller.refresh_statistics()
    save_checkpoint(app.state.database, controller)
    task = asyncio.create_task(simulation_loop())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        _cancel_obsolete_jobs("Server shutting down")
        for t in list(_optimization_tasks.values()):
            t.cancel()
            with suppress(asyncio.CancelledError):
                await t
        _optimization_tasks.clear()
        save_checkpoint(app.state.database, controller)
        if optimization_executor is not None:
            optimization_executor.shutdown(wait=False, cancel_futures=True)
            optimization_executor = None
        del app.state.database


app = FastAPI(
    lifespan=lifespan,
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

@app.middleware("http")
async def persist_commands(request, call_next):
    response = await call_next(request)
    if (request.method in ("POST", "PATCH", "DELETE") and response.status_code < 400
            and (
                not request.url.path.startswith("/api/v2/")
                or request.url.path.endswith("/occupy")
                or request.url.path.endswith("/what-if")
                or request.url.path.endswith("/reject")
            )
            and hasattr(app.state, "database")):
        save_checkpoint(app.state.database, controller)
    return response


def rebuild_planning_graph():
    global pathfinder, infra_graph, timetable_manager
    controller.pathfinder = Pathfinder(build_graph_from_controller(controller))
    pathfinder = controller.pathfinder
    infra_graph = pathfinder.graph
    timetable_manager = TimetableManager(infra_graph)


def initialize_simulation():
    global controller, world_simulator, infra_graph, pathfinder
    global signaling_sim, conflict_detector, timetable_manager, train_simulator
    global dispatch_proposals
    controller = SectionController()
    world_simulator = controller.world
    pathfinder = controller.pathfinder
    infra_graph = pathfinder.graph
    signaling_sim = SignalingSimulator()
    conflict_detector = ConflictDetector()
    timetable_manager = TimetableManager(infra_graph)
    train_simulator = TrainSimulator()
    dispatch_proposals = controller.dispatch_proposals


initialize_simulation()

# Sample rolling stock catalog
rolling_stock_catalog: Dict[str, RollingStock] = build_default_rolling_stock_catalog()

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
    return {
        "stations": [station.to_dict() for station in controller.stations.values()],
        "tracks": [track.to_dict() for track in controller.tracks.values()],
        "junctions": [junction.to_dict() for junction in controller.junctions.values()],
        "block_sections": [block.to_dict() for block in controller.block_sections.values()],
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
    train = controller.trains.get(train_id)
    if not train:
        raise HTTPException(404, "Train not found")
    if train.current_track_id or train.status == TrainStatus.RUNNING:
        raise HTTPException(409, "Cannot reposition an active service")
    station = position_data.get("current_station")
    if station not in controller.stations or position_data.get("progress", 0) != 0:
        raise HTTPException(422, "Choose a station with zero track progress")
    destination = controller.schedules[train_id].stops[-1].station_id
    moved = replace(train, current_station_id=station, leg_index=0, dwell_remaining=0)
    try:
        controller.plan_trip(moved, destination)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    controller.trains[train_id] = moved
    return {"success": True}

@app.post("/api/trains/{train_id}/speed")
async def update_train_speed(train_id: str, speed_data: dict):
    """Update train speed"""
    train = controller.trains.get(train_id)
    if not train:
        raise HTTPException(404, "Train not found")
    if train.status == TrainStatus.ARRIVED:
        raise HTTPException(409, "Journey complete")
    try:
        speed = float(speed_data.get("speed", 0.0))
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, "Invalid speed value") from exc
    if not controller.update_train_speed(train_id, speed):
        raise HTTPException(422, f"Speed must be between 0 and {train.max_speed} km/h")
    controller.emit_event("speed_updated", train_id, {"speed": speed})
    await manager.broadcast({
        "type": "train_speed_update",
        "train_id": train_id,
        "speed": speed,
        "timestamp": datetime.now().isoformat()
    })
    return {"success": True, "train": train.to_dict()}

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
    scale_name = str(data.get("scale", "NORMAL")).upper()
    try:
        scale = TimeScale[scale_name]
    except KeyError as exc:
        raise HTTPException(422, f"Invalid time scale: {scale_name}") from exc
    world_simulator.set_time_scale(scale)
    controller.emit_event("time_scale_changed", None, {"time_scale": scale.name})
    return {"success": True, "time_scale": scale.name}

@app.post("/api/world/pause")
async def pause_simulation():
    """Pause the world simulation"""
    world_simulator.pause()
    controller.emit_event("simulation_paused")
    return {"success": True, "paused": True}

@app.post("/api/world/resume")
async def resume_simulation():
    """Resume the world simulation"""
    world_simulator.resume()
    controller.emit_event("simulation_resumed")
    return {"success": True, "paused": False}

@app.post("/api/world/weather")
async def set_weather(data: dict):
    """Set weather conditions manually"""
    weather_name = str(data.get("weather", "clear")).lower()
    try:
        weather_type = WeatherType(weather_name)
    except ValueError as exc:
        raise HTTPException(422, f"Invalid weather type: {weather_name}") from exc
    world_simulator.weather.current_weather = weather_type
    world_simulator.weather._update_weather_effects()
    if "temperature" in data:
        world_simulator.weather.temperature = float(data["temperature"])
    if "wind_speed" in data:
        world_simulator.weather.wind_speed = float(data["wind_speed"])
    controller.weather.speed_restriction_factor = world_simulator.weather.get_speed_restriction_factor()
    controller.bump_revision()
    controller.emit_event("weather_changed", None, {"weather": weather_type.value})
    return {
        "success": True,
        "weather": world_simulator.weather.to_dict()
    }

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
    """Get rule-based recommendations for traffic control"""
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
    
    arrivals = [stop for schedule in controller.schedules.values()
                for stop in schedule.stops if stop.actual_arrival is not None]
    return {
        "total_trains_active": len([t for t in trains if t.speed > 0]),
        "total_platforms_occupied": occupied_platforms,
        "total_platforms_available": total_platforms - occupied_platforms,
        "average_delay": sum(t.delay_minutes for t in trains) / len(trains) if trains else 0,
        "on_time_percentage": (100 * sum(stop.actual_arrival <= stop.planned_arrival for stop in arrivals)
                               / len(arrivals) if arrivals else None),
        "conflicts_count": len(conflicts),
        "energy_consumption_total": sum(t.energy_consumption for t in trains),
        "passenger_count_current": sum(getattr(t, 'current_passengers', 0) for t in trains),
        "track_occupancy_percentage": 100 * len({t.current_track_id for t in trains
                                                  if t.current_track_id}) / max(1, len(controller.tracks)),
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

class JourneyPlan(BaseModel):
    end_station_id: str
    via_station_id: Optional[str] = None
    dwell_seconds: int = Field(default=60, ge=0, le=3600)
    departure_minutes: int = Field(default=0, ge=0, le=1440)
    platform_id: Optional[str] = None


class NewTrain(JourneyPlan):
    id: str = Field(min_length=1, pattern=r"^[a-zA-Z0-9_-]+$")
    train_number: str = Field(min_length=1)
    name: str = ""
    start_station_id: str
    max_speed: float = Field(default=120, ge=1, le=500)
    train_type: TrainType = TrainType.EXPRESS
    priority: int = Field(default=5, ge=1, le=10)
    rolling_stock_id: Optional[str] = None


def new_train(data: NewTrain):
    if data.id in controller.trains:
        raise HTTPException(409, "Train ID already exists")
    rs = None
    if data.rolling_stock_id:
        rs = rolling_stock_catalog.get(data.rolling_stock_id)
        if not rs:
            raise HTTPException(422, f"Unknown rolling_stock_id: {data.rolling_stock_id}")
    return Train(
        id=data.id,
        train_number=data.train_number,
        name=data.name or f"Train {data.train_number}",
        train_type=data.train_type,
        priority=data.priority,
        current_station_id=data.start_station_id,
        max_speed=min(data.max_speed, rs.max_speed * 3.6) if rs else data.max_speed,
        length=rs.length if rs else 200.0,
        mass=(rs.mass / 1000.0) if rs else 800.0,
        rolling_stock_id=data.rolling_stock_id,
    )


def prepare_journey(train: Train, data: JourneyPlan):
    try:
        schedule = controller.build_schedule(train, data.end_station_id, data.via_station_id,
                                             data.dwell_seconds, data.departure_minutes)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    station = controller.stations[train.current_station_id]
    platform = None
    if data.platform_id:
        platform = next((p for p in station.platforms if p.id == data.platform_id), None)
        if not platform:
            raise HTTPException(422, "Select a platform at the origin station")
        candidate = copy.copy(platform)
        if candidate.current_occupancy and candidate.current_occupancy.train_id == train.id:
            candidate.current_occupancy = None
        if not candidate.can_accommodate_train(train.length, train.train_type.value, world_simulator.clock.current_time):
            raise HTTPException(409, "Platform unavailable or incompatible with the train type or length")
        schedule.stops[0].platform_id = platform.id
    return schedule, platform


def editable_train(train_id: str):
    train = controller.trains.get(train_id)
    if not train:
        raise HTTPException(404, "Train not found")
    if (train.status != TrainStatus.STOPPED or train.current_track_id or train.leg_index != 0
            or controller.schedules[train_id].stops[0].actual_departure):
        raise HTTPException(409, "Only a stopped train at its original departure station can be edited")
    return train


def save_journey(train, schedule, platform):
    controller.release_platform_for_train(train.id)
    controller.trains[train.id] = train
    controller.schedules[train.id] = schedule
    train.next_station_id = schedule.stops[1].station_id
    if platform:
        controller.assign_platform(train, platform, schedule.stops[0].planned_departure)


@app.post("/api/v2/trains/preview")
async def preview_train(data: NewTrain):
    train = new_train(data)
    schedule, _ = prepare_journey(train, data)
    return {"train": train.to_dict(), "schedule": schedule.to_dict()}


@app.post("/api/v2/trains/{train_id}/preview")
async def preview_edit(train_id: str, data: JourneyPlan):
    train = editable_train(train_id)
    schedule, _ = prepare_journey(train, data)
    return {"train": train.to_dict(), "schedule": schedule.to_dict()}


@app.patch("/api/trains/{train_id}/schedule")
async def edit_schedule(train_id: str, data: JourneyPlan):
    train = editable_train(train_id)
    schedule, platform = prepare_journey(train, data)
    save_journey(train, schedule, platform)
    controller.bump_revision()
    controller.emit_event("route_changed", train.id, {
        "station_sequence": [s.station_id for s in schedule.stops], "schedule": schedule.to_dict(),
    })
    await manager.broadcast({"type": "schedule_changed", "train_id": train.id})
    return {"train": train.to_dict(), "schedule": schedule.to_dict()}


@app.get("/api/schedules/{train_id}")
async def get_schedule(train_id: str):
    schedule = controller.schedules.get(train_id)
    if not schedule:
        raise HTTPException(404, "Schedule not found")
    return schedule.to_dict()


@app.post("/api/trains/add")
async def add_train(data: NewTrain):
    train = new_train(data)
    schedule, platform = prepare_journey(train, data)
    save_journey(train, schedule, platform)
    controller.bump_revision()
    controller.emit_event(
        "train_added",
        train.id,
        {
            "start_station_id": data.start_station_id,
            "end_station_id": data.end_station_id,
            "max_speed": train.max_speed,
            "schedule": controller.schedules[train.id].to_dict() if train.id in controller.schedules else None,
        },
    )
    await manager.broadcast({"type": "train_added", "train": train.to_dict()})
    return {"success": True, "train": train.to_dict()}


@app.post("/api/trains/{train_id}/start")
async def start_train(train_id: str):
    """Start a specific train"""
    train = controller.trains.get(train_id)
    if not train:
        raise HTTPException(404, "Train not found")
    if train.status == TrainStatus.ARRIVED:
        raise HTTPException(409, "Journey complete")
    controller.start_train(train)
    controller.bump_revision()
    controller.emit_event("train_started", train_id)
    await manager.broadcast({
        "type": "train_started",
        "train_id": train_id,
        "timestamp": datetime.now().isoformat()
    })
    logger.info(f"Train {train_id} started")
    return {"success": True, "train": train.to_dict()}

@app.post("/api/trains/{train_id}/stop")
async def stop_train(train_id: str):
    """Stop a specific train"""
    train = controller.trains.get(train_id)
    if not train:
        raise HTTPException(404, "Train not found")
    controller.stop_train(train)
    controller.bump_revision()
    controller.emit_event("train_stopped", train_id)
    await manager.broadcast({
        "type": "train_stopped",
        "train_id": train_id,
        "timestamp": datetime.now().isoformat()
    })
    logger.info(f"Train {train_id} stopped")
    return {"success": True, "train": train.to_dict()}

@app.delete("/api/trains/{train_id}")
async def delete_train(train_id: str):
    """Delete a train from the system"""
    if train_id not in controller.trains:
        raise HTTPException(404, "Train not found")
    train = controller.trains.pop(train_id)
    controller.refresh_statistics()
    controller.schedules.pop(train_id, None)
    controller.dispatch_holds.pop(train_id, None)
    controller.release_block(train)
    controller.release_platform_for_train(train_id)
    world_simulator.physics.states.pop(train_id, None)
    for block in controller.block_sections.values():
        if block.occupying_train_id == train_id:
            block.release()
        if block.reserved_for_train_id == train_id:
            block.reserved_for_train_id = None
    controller.bump_revision()
    controller.emit_event("train_deleted", train_id)
    await manager.broadcast({
        "type": "train_deleted",
        "train_id": train_id,
        "timestamp": datetime.now().isoformat()
    })
    logger.info(f"Train {train_id} deleted")
    return {"success": True}

@app.post("/api/simulation/start-all")
async def start_all_trains():
    """Start all trains in the system"""
    count = 0
    for train in controller.trains.values():
        if controller.start_train(train):
            count += 1
    controller.emit_event("all_trains_started", None, {"count": count})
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
        if train.status == TrainStatus.RUNNING:
            controller.stop_train(train)
            count += 1
    controller.emit_event("all_trains_stopped", None, {"count": count})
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
        controller.stop_train(train, emergency=True)
    controller.emit_event("emergency_stop")
    await manager.broadcast({
        "type": "emergency_stop",
        "timestamp": datetime.now().isoformat()
    })
    logger.warning("EMERGENCY STOP activated")
    return {"success": True, "message": "All trains stopped immediately"}

@app.post("/api/simulation/reset")
async def reset_simulation():
    """Reset the entire simulation to initial state"""
    _cancel_obsolete_jobs("Simulation was reset; discarding obsolete optimization job")
    next_run_id = getattr(controller, "run_id", 1) + 1
    initialize_simulation()
    controller.run_id = next_run_id
    controller.bump_revision()
    controller.emit_event("simulation_reset")
    await manager.broadcast({
        "type": "simulation_reset",
        "timestamp": datetime.now().isoformat()
    })
    logger.info("Simulation reset to initial state")
    return {"success": True, "run_id": controller.run_id, "message": "Simulation reset successfully"}


class TrackUpdateRequest(BaseModel):
    max_speed: Optional[int] = Field(default=None, ge=10, le=500)
    track_condition: Optional[str] = None
    direction: Optional[str] = None


class PlatformUpdateRequest(BaseModel):
    is_operational: bool


@app.patch("/api/infrastructure/tracks/{track_id}")
async def update_track_infrastructure(track_id: str, data: TrackUpdateRequest):
    track = controller.tracks.get(track_id)
    if not track:
        raise HTTPException(404, "Track not found")
    if data.max_speed is not None:
        track.max_speed = data.max_speed
    if data.track_condition is not None:
        if data.track_condition not in ("excellent", "good", "fair", "poor", "under_repair"):
            raise HTTPException(422, f"Invalid track_condition: {data.track_condition}")
        track.track_condition = data.track_condition
    if data.direction is not None:
        if data.direction not in ("up", "down", "bidirectional"):
            raise HTTPException(422, f"Invalid direction: {data.direction}")
        track.direction = data.direction
        track.double_line = data.direction != "bidirectional"
    rebuild_planning_graph()
    controller.bump_revision()
    controller.emit_event(
        "infrastructure_updated",
        track_id,
        {
            "max_speed": track.max_speed,
            "track_condition": track.track_condition,
            "direction": track.direction,
            "track": track.to_dict(),
        },
    )
    return {"success": True, "track": track.to_dict()}


@app.patch("/api/infrastructure/stations/{station_id}/platforms/{platform_id}")
async def update_platform_infrastructure(station_id: str, platform_id: str, data: PlatformUpdateRequest):
    station = controller.stations.get(station_id)
    if not station:
        raise HTTPException(404, "Station not found")
    platform = next((p for p in station.platforms if p.id == platform_id), None)
    if not platform:
        raise HTTPException(404, "Platform not found")
    if not data.is_operational and platform.current_occupancy:
        raise HTTPException(409, "An occupied platform cannot be taken out of service")
    platform.is_operational = data.is_operational
    controller.bump_revision()
    controller.emit_event(
        "infrastructure_updated",
        platform_id,
        {"station_id": station_id, "is_operational": data.is_operational, "station": station.to_dict()},
    )
    await manager.broadcast({"type": "infrastructure_changed"})
    return {"success": True, "platform": platform.to_dict()}


@app.get("/api/events")
async def get_simulation_events(
    limit: int = 200,
    offset: Optional[int] = None,
    after_seq: Optional[int] = None,
    event_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    run_id: Optional[int] = None,
):
    if hasattr(app.state, "database"):
        events = load_events(
            app.state.database,
            limit=limit,
            event_type=event_type,
            entity_id=entity_id,
            run_id=run_id,
            offset=offset,
            after_seq=after_seq,
        )
        total_count = count_events(app.state.database, run_id=run_id)
        runs = list_runs(app.state.database)
        if after_seq is not None:
            has_more = len(events) == limit and (
                len(load_events(
                    app.state.database,
                    limit=1,
                    event_type=event_type,
                    entity_id=entity_id,
                    run_id=run_id,
                    after_seq=events[-1]["seq"],
                )) > 0
            )
        elif offset is not None:
            has_more = (offset + len(events)) < total_count
        else:
            has_more = False
    else:
        events = [
            e for e in controller.recent_events
            if (not event_type or e["event_type"] == event_type)
            and (not entity_id or e["entity_id"] == entity_id)
        ]
        total_count = len(events)
        if after_seq is not None:
            events = [e for e in events if (e.get("seq") or 0) > after_seq][:limit]
            has_more = False
        elif offset is not None:
            has_more = (offset + limit) < total_count
            events = events[offset:offset + limit]
        else:
            events = events[-limit:]
            has_more = False
        runs = [getattr(controller, "run_id", 1)]
    next_after_seq = events[-1].get("seq") if events else after_seq
    return {
        "events": events,
        "total": len(events),
        "total_count": total_count,
        "runs": runs,
        "next_after_seq": next_after_seq,
        "has_more": has_more,
    }


@app.get("/api/replay/time-distance")
async def get_time_distance_replay(run_id: Optional[int] = None, as_of_seq: Optional[int] = None):
    if hasattr(app.state, "database"):
        runs = list_runs(app.state.database)
        selected_run = run_id if run_id is not None else runs[-1]
        events = load_all_events(app.state.database, run_id=selected_run)
        run_context = load_run_context(app.state.database, selected_run)
    else:
        selected_run = getattr(controller, "run_id", 1)
        runs = [selected_run]
        events = list(controller.recent_events)
        run_context = (
            getattr(controller, "initial_run_context", None)
            if selected_run == getattr(controller, "run_id", 1)
            else None
        )
    view = build_historical_replay_view(events, run_context, run_id=selected_run, as_of_seq=as_of_seq)
    return {
        "run_id": selected_run,
        "runs": runs,
        **view,
    }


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
    start_time: datetime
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
    avoid_blocks = set(request.avoid_blocks or [])
    avoid_blocks.update(b.id for b in controller.block_sections.values()
                        if b.is_occupied or b.reserved_for_train_id)
    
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
    margins = None
    if request.margin_type and request.margin_value is not None:
        try:
            margin_type = MarginType(request.margin_type)
        except ValueError as exc:
            raise HTTPException(422, f"Invalid margin_type: {request.margin_type}") from exc
        margin = MarginValue(margin_type=margin_type, value=request.margin_value)
        margins = SimulationMargins(values=[margin])
    
    # Run simulation
    try:
        comfort = ComfortLevel[request.comfort]
    except KeyError as exc:
        raise HTTPException(422, f"Invalid comfort level: {request.comfort}") from exc
    result = train_simulator.simulate(
        path=path_result.path,
        rolling_stock=rolling_stock,
        margins=margins,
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
    
    return {
        "signals": {s.id: s.to_dict() for track in controller.tracks.values() for s in track.signals},
        "zone_states": {k: v.value for k, v in signaling_sim.zone_states.items()},
        "available_systems": list(signaling_sim.drivers.keys())
    }

@app.get("/api/v2/signaling/signal/{signal_id}")
async def get_signal_state(signal_id: str):
    """Get state of specific signal"""
    for track in controller.tracks.values():
        for signal in track.signals:
            if signal.id == signal_id:
                return signal.to_dict()
    raise HTTPException(404, "Signal not found")


@app.post("/api/v2/signaling/zone/{zone_id}/occupy")
async def occupy_zone(zone_id: str, occupied: bool = True):
    block = controller.block_sections.get(zone_id)
    if not block:
        raise HTTPException(404, "Unknown block")
    if block.occupying_train_id is not None or block.reserved_for_train_id:
        raise HTTPException(409, "Block is assigned to a train")
    block.is_occupied = occupied
    controller._update_signals_for_block(block)
    controller.bump_revision()
    controller.emit_event("block_closure_changed", zone_id, {"occupied": occupied})
    return {"zone_id": zone_id, "occupied": occupied,
            "affected_signals": {s.id: s.to_dict() for s in controller.tracks[block.track_id].signals}}


def local_time(value: datetime):
    # Existing world clocks and sample schedules use local naive datetimes.
    return value.astimezone().replace(tzinfo=None) if value.tzinfo else value


# STDCM Endpoints
@app.post("/api/v2/stdcm")
async def calculate_stdcm(request: STDCMRequestModel):
    """Calculate STDCM - find available slot for a new train"""
    rolling_stock = rolling_stock_catalog.get(request.rolling_stock_id)
    if not rolling_stock:
        raise HTTPException(status_code=404, detail="Rolling stock not found")
    
    start_time = local_time(request.start_time)
    timetable_manager.sync_planned_services(controller, rolling_stock_catalog)
    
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
    timetable_manager.sync_planned_services(controller, rolling_stock_catalog)
    train_id_list = train_ids.split(",") if train_ids else None
    conflicts = timetable_manager.get_conflicts(train_id_list)
    return {"conflicts": [c.to_dict() for c in conflicts]}

@app.get("/api/v2/stdcm/capacity")
async def get_capacity_usage(start_time: datetime, end_time: datetime, zones: Optional[str] = None):
    """Get capacity usage for zones in time range"""
    timetable_manager.sync_planned_services(controller, rolling_stock_catalog)
    time_range = (local_time(start_time), local_time(end_time))
    if time_range[0] >= time_range[1]:
        raise HTTPException(422, "End must follow start")
    zone_ids = zones.split(",") if zones else None
    
    usage = timetable_manager.get_capacity_usage(time_range, zone_ids)
    return {"capacity_usage": usage}


class WhatIfRequest(BaseModel):
    fixture_name: Optional[str] = None
    method: str = "cpsat"
    time_limit_seconds: float = Field(default=5.0, ge=0.05, le=30.0)


def _build_what_if_proposal_from_comparison(
    scenario,
    target: str,
    method: str,
    comparison: Dict[str, Any],
    source_run_id: int,
    source_revision: int,
) -> Dict[str, Any]:
    chosen_result = comparison[method]
    now_dt = controller.world.clock.current_time
    proposal_id = f"prop_{uuid.uuid4().hex[:8]}"
    fresh_sig = (
        compute_scenario_signature(controller)
        if target == "live_state"
        else scenario.snapshot_signature
    )
    stale_during_solve = (
        target == "live_state" and fresh_sig != scenario.snapshot_signature
    )
    proposal = {
        "proposal_id": proposal_id,
        "provenance": "v2",
        "status": "stale" if stale_during_solve else "pending_approval",
        "target": target,
        "run_id": source_run_id,
        "requested_method": method,
        "recommended_method": method,
        "executed_method": chosen_result["executed_method"],
        "solver_status": chosen_result["status"],
        "is_executable": bool(scenario.services and not stale_during_solve and chosen_result["is_executable"]),
        "stale_reason": "Network state changed while comparison ran" if stale_during_solve else None,
        "created_at": now_dt.isoformat(),
        "expires_at": (now_dt + timedelta(minutes=15)).isoformat(),
        "state_revision": controller.state_revision if target == "live_state" else source_revision,
        "snapshot_signature": scenario.snapshot_signature,
        "affected_services": [svc.train_id for svc in scenario.services],
        "per_train_changes": chosen_result.get("per_train_changes", {}),
        "comparison": comparison,
    }
    return proposal


def _submit_background_job(
    job_type: str,
    worker_fn,
    timeout_seconds: float = 30.0,
    on_complete=None,
) -> Dict[str, Any]:
    job_id = f"job_{uuid.uuid4().hex[:8]}"
    cancel_event = threading.Event()
    source_run_id = getattr(controller, "run_id", 1)
    source_revision = getattr(controller, "state_revision", 0)
    t_submit = time.perf_counter()
    job = {
        "job_id": job_id,
        "job_type": job_type,
        "status": "queued",
        "progress": 0.0,
        "source_run_id": source_run_id,
        "source_revision": source_revision,
        "created_at": datetime.now().isoformat(),
        "finished_at": None,
        "elapsed_ms": 0.0,
        "error": None,
        "result": None,
        "proposal": None,
    }
    optimization_jobs[job_id] = job
    _optimization_cancel_events[job_id] = cancel_event

    def _set_progress(p: float):
        if job["status"] in ("queued", "running"):
            job["progress"] = round(max(0.0, min(0.99, float(p))), 3)

    async def _runner():
        job["status"] = "running"
        loop = asyncio.get_running_loop()
        try:
            raw_res = await asyncio.wait_for(
                loop.run_in_executor(_ensure_executor(), worker_fn, cancel_event, _set_progress),
                timeout=float(timeout_seconds),
            )
            elapsed_ms = round((time.perf_counter() - t_submit) * 1000.0, 2)
            job["elapsed_ms"] = elapsed_ms
            if cancel_event.is_set() or job["status"] == "cancelled":
                if job["status"] != "obsolete":
                    job["status"] = "cancelled"
                job["finished_at"] = datetime.now().isoformat()
                return
            if getattr(controller, "run_id", 1) != source_run_id:
                job["status"] = "obsolete"
                job["error"] = "Simulation was reset while job was running; obsolete result discarded"
                job["finished_at"] = datetime.now().isoformat()
                return
            if on_complete is not None:
                final_res = on_complete(raw_res, job)
            else:
                final_res = raw_res
            job["result"] = final_res
            job["progress"] = 1.0
            job["status"] = "completed"
            job["finished_at"] = datetime.now().isoformat()
        except asyncio.TimeoutError:
            cancel_event.set()
            job["elapsed_ms"] = round((time.perf_counter() - t_submit) * 1000.0, 2)
            job["status"] = "timed_out"
            job["error"] = f"Job exceeded {timeout_seconds:.2f}s budget"
            job["finished_at"] = datetime.now().isoformat()
        except asyncio.CancelledError:
            cancel_event.set()
            if job["status"] not in ("obsolete", "cancelled"):
                job["status"] = "cancelled"
            job["finished_at"] = datetime.now().isoformat()
        except Exception as exc:
            job["elapsed_ms"] = round((time.perf_counter() - t_submit) * 1000.0, 2)
            job["status"] = "failed"
            job["error"] = str(exc)
            job["finished_at"] = datetime.now().isoformat()
        finally:
            _optimization_tasks.pop(job_id, None)

    _optimization_tasks[job_id] = asyncio.create_task(_runner())
    return {k: v for k, v in job.items() if k not in ("result", "proposal")}


@app.get("/api/v2/dispatch/benchmarks")
async def get_dispatch_benchmarks():
    """Compare FCFS, Priority, custom_search, and OR-Tools CP-SAT across all deterministic fixtures off the event loop."""
    fixtures = copy.deepcopy(get_deterministic_fixtures())
    loop = asyncio.get_running_loop()
    results = await loop.run_in_executor(
        _ensure_executor(),
        lambda: [compare_dispatch_methods(scenario) for scenario in fixtures.values()],
    )
    return {"benchmarks": results, "total": len(results)}


@app.get("/api/v2/dispatch/scale-benchmarks")
async def get_scale_benchmarks(seed: int = 42, time_limit_seconds: float = 2.0):
    """Benchmark 10, 25, 50, and 100 services with fixed seeds off the event loop."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _ensure_executor(),
        lambda: run_scale_benchmarks(sizes=(10, 25, 50, 100), seed=seed, time_limit_seconds=time_limit_seconds),
    )


@app.post("/api/v2/dispatch/what-if")
async def create_what_if_proposal(request: WhatIfRequest):
    """Run a what-if comparison across dispatchers off the event loop and stage a proposal."""
    if request.method not in ("fcfs", "priority", "custom_search", "cpsat"):
        raise HTTPException(422, f"Unsupported dispatch method: {request.method}")
    source_run_id = getattr(controller, "run_id", 1)
    source_rev = getattr(controller, "state_revision", 0)
    if request.fixture_name:
        fixtures = get_deterministic_fixtures()
        scenario = copy.deepcopy(fixtures.get(request.fixture_name))
        if not scenario:
            raise HTTPException(404, f"Unknown fixture: {request.fixture_name}")
        target = "fixture"
    else:
        scenario = copy.deepcopy(scenario_from_controller(controller))
        target = "live_state"

    loop = asyncio.get_running_loop()
    comparison = await loop.run_in_executor(
        _ensure_executor(),
        lambda: compare_dispatch_methods(scenario, time_limit_seconds=request.time_limit_seconds),
    )
    if getattr(controller, "run_id", 1) != source_run_id:
        raise HTTPException(409, "Simulation was reset while comparison was running; proposal discarded")

    proposal = _build_what_if_proposal_from_comparison(
        scenario, target, request.method, comparison, source_run_id, source_rev
    )
    dispatch_proposals[proposal["proposal_id"]] = proposal
    controller.emit_event("dispatch_proposed", proposal["proposal_id"], {"target": target, "method": request.method})
    return proposal


@app.post("/api/v2/jobs/what-if", status_code=202)
async def submit_what_if_job(request: WhatIfRequest):
    """Submit a non-blocking background what-if optimization job."""
    if request.method not in ("fcfs", "priority", "custom_search", "cpsat"):
        raise HTTPException(422, f"Unsupported dispatch method: {request.method}")
    source_run_id = getattr(controller, "run_id", 1)
    source_rev = getattr(controller, "state_revision", 0)
    if request.fixture_name:
        fixtures = get_deterministic_fixtures()
        scenario = copy.deepcopy(fixtures.get(request.fixture_name))
        if not scenario:
            raise HTTPException(404, f"Unknown fixture: {request.fixture_name}")
        target = "fixture"
    else:
        scenario = copy.deepcopy(scenario_from_controller(controller))
        target = "live_state"

    def _work(cancel_ev, set_prog):
        set_prog(0.2)
        if cancel_ev.is_set():
            return None
        comp = compare_dispatch_methods(scenario, time_limit_seconds=request.time_limit_seconds)
        set_prog(0.95)
        return comp

    def _finish(comparison, job_meta):
        proposal = _build_what_if_proposal_from_comparison(
            scenario, target, request.method, comparison, source_run_id, source_rev
        )
        dispatch_proposals[proposal["proposal_id"]] = proposal
        controller.emit_event("dispatch_proposed", proposal["proposal_id"], {"target": target, "method": request.method})
        if hasattr(app.state, "database"):
            save_checkpoint(app.state.database, controller)
        job_meta["proposal"] = proposal
        return proposal

    return _submit_background_job(
        "what_if",
        _work,
        timeout_seconds=max(5.0, request.time_limit_seconds * 4.0 + 5.0),
        on_complete=_finish,
    )


@app.post("/api/v2/jobs/benchmarks", status_code=202)
async def submit_benchmarks_job():
    fixtures = copy.deepcopy(get_deterministic_fixtures())

    def _work(cancel_ev, set_prog):
        items = list(fixtures.values())
        out = []
        for idx, scen in enumerate(items):
            if cancel_ev.is_set():
                return None
            out.append(compare_dispatch_methods(scen))
            set_prog((idx + 1) / max(1, len(items)))
        return {"benchmarks": out, "total": len(out)}

    return _submit_background_job("dispatch_benchmarks", _work, timeout_seconds=45.0)


@app.post("/api/v2/jobs/scale-benchmarks", status_code=202)
async def submit_scale_benchmarks_job(seed: int = 42, time_limit_seconds: float = 2.0):
    def _work(cancel_ev, set_prog):
        if cancel_ev.is_set():
            return None
        set_prog(0.25)
        res = run_scale_benchmarks(sizes=(10, 25, 50, 100), seed=seed, time_limit_seconds=time_limit_seconds)
        set_prog(0.95)
        return res

    return _submit_background_job("scale_benchmarks", _work, timeout_seconds=max(15.0, time_limit_seconds * 10.0))


@app.post("/api/v2/jobs/evaluate-predictor", status_code=202)
async def submit_evaluate_predictor_job():
    events_snapshot = (
        copy.deepcopy(load_all_events(app.state.database))
        if hasattr(app.state, "database")
        else copy.deepcopy(list(controller.recent_events))
    )

    def _work(cancel_ev, set_prog):
        if cancel_ev.is_set():
            return None
        set_prog(0.3)
        res = evaluate_delay_predictor(events_snapshot)
        set_prog(0.95)
        return res

    return _submit_background_job("evaluate_predictor", _work, timeout_seconds=30.0)


@app.get("/api/v2/jobs")
async def list_optimization_jobs():
    return {"jobs": list(optimization_jobs.values())}


@app.get("/api/v2/jobs/{job_id}")
async def get_optimization_job(job_id: str):
    job = optimization_jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Optimization job not found")
    return job


@app.post("/api/v2/jobs/{job_id}/cancel")
async def cancel_optimization_job(job_id: str):
    job = optimization_jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Optimization job not found")
    if job["status"] in ("completed", "failed", "timed_out", "obsolete"):
        return job
    ev = _optimization_cancel_events.get(job_id)
    if ev is not None:
        ev.set()
    task = _optimization_tasks.get(job_id)
    if task is not None and not task.done():
        task.cancel()
    job["status"] = "cancelled"
    job["finished_at"] = datetime.now().isoformat()
    return job


@app.get("/api/v2/dispatch/proposals")
async def list_dispatch_proposals():
    items = []
    for prop in dispatch_proposals.values():
        if prop.get("provenance") != "v2":
            annotated = dict(prop)
            annotated.setdefault("provenance", "legacy")
            annotated["is_executable"] = False
            items.append(annotated)
        else:
            items.append(prop)
    return {"proposals": items}


@app.get("/api/v2/dispatch/proposals/{proposal_id}/review")
async def review_proposal(proposal_id: str):
    """Lightweight read-only status for reviewers, including decisions by other viewers."""
    proposal = dispatch_proposals.get(proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal unavailable. Run a new comparison.")
    status = proposal["status"]
    reason = proposal.get("stale_reason")
    if status == "pending_approval":
        if proposal.get("provenance") != "v2" or proposal.get("target") != "live_state":
            return {"status": "read_only", "reason": "Only current live proposals can be applied."}
        if world_simulator.clock.current_time > datetime.fromisoformat(proposal["expires_at"]):
            status, reason = "stale", "The comparison expired on the simulation clock."
        elif proposal.get("snapshot_signature") != compute_scenario_signature(controller):
            status, reason = "stale", "The timetable or network changed after the comparison."
    return {"status": status, "reason": reason}


@app.post("/api/v2/dispatch/proposals/{proposal_id}/approve")
async def approve_dispatch_proposal(proposal_id: str):
    global dispatch_proposals
    with _approval_lock:
        return _approve_dispatch_proposal_sync(proposal_id)


def _approve_dispatch_proposal_sync(proposal_id: str):
    global dispatch_proposals
    proposal = dispatch_proposals.get(proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    if proposal.get("provenance") != "v2":
        raise HTTPException(409, "Legacy proposal lacks provenance; run a fresh comparison before approval")
    if proposal.get("target") != "live_state":
        raise HTTPException(409, "Fixture proposals are read-only and cannot be applied to live trains")
    if proposal["status"] != "pending_approval":
        raise HTTPException(409, f"Proposal already {proposal['status']}")
    if not proposal.get("is_executable"):
        raise HTTPException(409, "Proposal is not executable or infeasible; run a fresh comparison")

    expires_at = proposal.get("expires_at")
    if expires_at and controller.world.clock.current_time > datetime.fromisoformat(expires_at):
        proposal["status"] = "stale"
        raise HTTPException(409, "Proposal expired; run a fresh comparison")

    # Revalidate material snapshot and feasibility at current simulation time.
    fresh_scenario = scenario_from_controller(controller)
    if proposal.get("snapshot_signature") != fresh_scenario.snapshot_signature:
        proposal["status"] = "stale"
        raise HTTPException(409, "Proposal is stale because network state changed; run a fresh comparison")

    method = proposal["recommended_method"]
    method_result = proposal["comparison"][method]
    holds = method_result["holds_seconds"]
    chosen_routes = method_result["chosen_routes"]
    ok, _, val_reasons = validate_dispatch_plan(fresh_scenario, holds, chosen_routes)
    if not ok:
        proposal["status"] = "stale"
        raise HTTPException(409, f"Proposal is no longer feasible: {'; '.join(val_reasons)}")

    # Atomic in-memory + SQLite checkpoint apply with full rollback on persistence failure.
    backup_trains = copy.deepcopy(controller.trains)
    backup_schedules = copy.deepcopy(controller.schedules)
    backup_stations = copy.deepcopy(controller.stations)
    backup_blocks = copy.deepcopy(controller.block_sections)
    backup_holds = dict(controller.dispatch_holds)
    backup_proposals = copy.deepcopy(controller.dispatch_proposals)
    backup_rev = controller.state_revision
    backup_pending_events = copy.deepcopy(controller._pending_events)
    backup_recent_events = copy.deepcopy(controller.recent_events)
    backup_tt_schedules = copy.deepcopy(timetable_manager.train_schedules)
    backup_tt_reqs = copy.deepcopy(timetable_manager.conflict_detector.train_requirements)

    try:
        per_train = proposal.get("per_train_changes") or {}
        for train_id, hold_s in holds.items():
            if train_id not in controller.trains:
                continue
            train = controller.trains[train_id]
            change = per_train.get(train_id) or {}
            if change.get("route_changed") and change.get("station_sequence") and train.current_track_id is None:
                controller.apply_reroute(train_id, change["station_sequence"])
            # Explicitly replace superseded holds, including setting zero to clear prior holds.
            if float(hold_s) > 0.0 and train.current_track_id is None:
                controller.dispatch_holds[train_id] = float(hold_s)
            else:
                controller.dispatch_holds.pop(train_id, None)

        proposal["status"] = "approved"
        proposal["approved_at"] = controller.world.clock.current_time.isoformat()
        controller.bump_revision()
        controller.emit_event(
            "dispatch_applied",
            proposal_id,
            {"method": method, "holds_seconds": holds, "chosen_routes": chosen_routes},
        )
        timetable_manager.sync_planned_services(controller, rolling_stock_catalog)
        if hasattr(app.state, "database"):
            save_checkpoint(app.state.database, controller)
    except Exception as exc:
        controller.trains = backup_trains
        controller.schedules = backup_schedules
        controller.stations = backup_stations
        controller.block_sections = backup_blocks
        controller.dispatch_holds = backup_holds
        controller.dispatch_proposals = backup_proposals
        controller.state_revision = backup_rev
        controller._pending_events = backup_pending_events
        controller.recent_events = backup_recent_events
        timetable_manager.train_schedules = backup_tt_schedules
        timetable_manager.conflict_detector.train_requirements = backup_tt_reqs
        dispatch_proposals = controller.dispatch_proposals
        raise HTTPException(500, f"Failed to persist approved proposal: {exc}") from exc

    return proposal


@app.post("/api/v2/dispatch/proposals/{proposal_id}/reject")
async def reject_dispatch_proposal(proposal_id: str):
    proposal = dispatch_proposals.get(proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    if proposal["status"] != "pending_approval":
        raise HTTPException(409, f"Proposal already {proposal['status']}")
    proposal["status"] = "rejected"
    proposal["rejected_at"] = controller.world.clock.current_time.isoformat()
    controller.emit_event("dispatch_rejected", proposal_id)
    return proposal


@app.get("/api/v2/dispatch/evaluate-predictor")
async def evaluate_predictor_endpoint():
    if hasattr(app.state, "database"):
        events = copy.deepcopy(load_all_events(app.state.database))
    else:
        events = copy.deepcopy(list(controller.recent_events))
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(_ensure_executor(), evaluate_delay_predictor, events)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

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
        while True:
            world_state = world_simulator.get_state()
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
                "recommendations": controller.get_recommendations(),
                "world": {
                    "clock": world_state.get("clock", {}),
                    "weather": world_state.get("weather", {}),
                    "statistics": world_state.get("statistics", {})
                },
                "timestamp": datetime.now().isoformat()
            }
            await websocket.send_text(json.dumps(data))
            await asyncio.sleep(0.5)  # Update every 500ms for smooth animation
            
    except (WebSocketDisconnect, RuntimeError, ConnectionResetError):
        pass
    finally:
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)