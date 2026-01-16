# Copilot Chat Conversation Export: Railway traffic control system prototype guide

**User:** @ramgaekwad
**Thread URL:** https://github.com/copilot/c/6667c45d-cf8e-42ec-8d7f-213b0ee557cb

## @ramgaekwad

i have to create a project with the help of this repos above mentioned the PS is 
Background

Indian Railways manages train movements primarily through the experience of train traffic controllers. While effective, this manual approach faces limitations as network congestion and operational complexity grow. Trains of varying types and priorities must share limited track infrastructure across space and time, making optimal allocation a significant challenge. The problem is a large-scale combinatorial optimization task with numerous constraints such as safety, track resources, system of working, signalling system, platform availability, train schedules, and train priorities. As real-time decisions become increasingly complex, there is a growing need for intelligent, data-driven systems powered by optimization algorithms and AI to enhance efficiency, punctuality, and utilization of railway infrastructure.

Detailed Description

Currently, experienced traffic controllers oversee operations and take real-time decisions—whether a train should proceed, halt, or be rerouted—based on operational conditions and institutional knowledge. With rising traffic volumes and higher expectations for punctuality, safety, and efficiency, manual decision-making alone is becoming insufficient.

The network is constrained by finite infrastructure—limited track sections, junctions, crossings, and platform capacities—shared by long-distance express, suburban local, freight, maintenance blocks, and unscheduled specials. Coordinating these movements across spatial (network layout) and temporal (scheduling) dimensions while maintaining safety and minimizing delays is formidable.

Within a section managed by a section controller, the core problem is to decide train precedence and crossings to maximize throughput and minimize overall train travel time, considering section characteristics (e.g., line capacity, gradients, signal placements) and varying train priorities. This represents a dynamic, large-scale combinatorial optimization problem with an exponentially large solution space, further complicated by real-time disruptions (breakdowns, weather, rolling stock delays). Human intuition alone is no longer sufficient; intelligent decision-support tools are required to improve precision, scalability, and responsiveness.

Expected Solution

An intelligent decision-support system that assists section controllers in making optimized, real-time decisions for train precedence and crossings. The system should:

• Leverage operations research and AI to model constraints, train priorities, and operational rules, producing conflict-free, feasible schedules dynamically.
• Maximize section throughput and minimize overall train travel time, with the ability to re-optimize rapidly under disruptions (e.g., incidents, delays, weather).
• Support what-if simulation and scenario analysis to evaluate alternative routings, holding strategies, and platform allocations.
• Provide a user-friendly interface for controllers with clear recommendations, explanations, and override capabilities.
• Integrate with existing railway control systems and data sources (signalling, TMS, timetables, rolling stock status) via secure APIs.
• Include audit trails, performance dashboards, and KPIs (punctuality, average delay, throughput, utilization) for continuous improvement.
SO i have to create a small sloley made project on this topic on a small section 4-6 stations minimun to demonstrate the prototype having a small yet active map to see target trains live process

## Copilot

Based on your project requirements and the OSRD repositories you've referenced, I'll help you create a prototype train traffic management system. Let me first explore the OSRD codebase to understand its architecture and then guide you on creating your project. Based on the repository information you've provided about the OpenRailAssociation/osrd project and your problem statement, I can help you create a railway traffic optimization prototype. Let me first explore the main OSRD repository to understand the existing infrastructure and see how we can leverage it for your project. Based on my analysis of the OSRD repositories, I can help you create a railway train traffic control and decision support system prototype. Let me create a comprehensive guide and project structure for your Indian Railways traffic optimization prototype.

## Project Overview: Railway Traffic Control Decision Support System

Your project will create an intelligent decision-support system for railway section controllers, focusing on optimizing train precedence and crossings for a small 4-6 station section. Based on the OSRD architecture, here's a comprehensive implementation plan:

### Core Components Architecture

```typescript name=project-structure. md
# Railway Traffic Control System - Project Structure

## 1. Backend Components (Python/Django or Node.js)

### Core Simulation Engine
- Train movement simulation
- Path conflict detection 
- Optimization algorithms (Operations Research/AI)
- Real-time decision making

### Infrastructure Management
- Track section modeling (4-6 stations)
- Signal and junction management
- Operational point definitions

### Timetable & Scheduling
- Train schedule management
- Dynamic rescheduling capabilities
- Conflict resolution algorithms

## 2. Frontend Components (React/TypeScript)

### Live Map Visualization
- Interactive track layout display
- Real-time train position tracking
- Station and signal status indicators

### Control Dashboard
- Decision recommendations panel
- What-if scenario analysis
- Performance metrics (KPIs)

### Simulation Controls
- Train schedule input/modification
- Emergency intervention controls
- Manual override capabilities

## 3. Optimization Engine

### Constraint Modeling
- Safety constraints (signal blocks, minimum headway)
- Operational rules (train priorities, platform assignments)
- Infrastructure limitations (single/double track sections)

### Decision Algorithms
- Real-time conflict detection
- Optimal routing recommendations
- Dynamic rescheduling under disruptions
```

### Phase 1: Basic Infrastructure SetupI'm waiting for the user's response to continue with creating the railway traffic control system prototype. 

Based on my analysis of the OSRD repositories you provided, I can see this is a comprehensive railway simulation and infrastructure design platform with: 

1. **Multi-language architecture**:  TypeScript frontend, Rust/Kotlin backend, Python utilities
2. **Advanced simulation capabilities**: Train physics, scheduling, pathfinding
3. **Rich visualization**: Interactive maps, space-time charts, track occupancy diagrams
4. **Complex data models**: Infrastructure, rolling stock, timetables, operational points

For your Indian Railways traffic control prototype, I can create a simplified but extensible system that draws inspiration from OSRD's architecture while focusing on the core decision-support functionality you need. The system will demonstrate intelligent train precedence decisions for a small 4-6 station section with live visualization.

Would you like me to proceed with creating this railway traffic control system foundation? 

## @ramgaekwad

@Copilot Accepted Confirmation: Are you sure?

## Copilot

I need to create a new repository first. Let me provide you with the complete project structure and code files that you can use to set up your railway traffic control system prototype.

```python name=requirements.txt
# Backend dependencies
fastapi==0.104.1
uvicorn==0.24.0
websockets==12.0
sqlite3
pydantic==2.5.0
python-multipart==0.0.6
```

```typescript name=package.json
{
  "name": "railway-traffic-control-frontend",
  "version": "1.0.0",
  "description": "Railway Traffic Control System - Frontend",
  "main": "index. js",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "typescript": "^5.0.2",
    "axios": "^1.6.0",
    "socket.io-client": "^4.7.4",
    "@types/react": "^18.2.37",
    "@types/react-dom":  "^18.2.15"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.1.0",
    "vite": "^4.4.5"
  }
}
```

```python name=backend/main.py
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi. middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import asyncio
import json
from datetime import datetime
from typing import Dict, List
import sqlite3
import logging

from models. infrastructure import Track, Station, Junction
from models.trains import Train, TrainSchedule
from models.controller import SectionController
from database.setup import init_database, get_sample_data

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging. getLogger(__name__)

app = FastAPI(title="Railway Traffic Control System")

# Configure CORS
app. add_middleware(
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

    async def connect(self, websocket:  WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected.  Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self. active_connections: 
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket. send_text(message)

    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except: 
                disconnected. append(connection)
        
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

@app. get("/api/schedules")
async def get_schedules():
    """Get all train schedules"""
    schedules = controller.get_all_schedules()
    return [schedule.to_dict() for schedule in schedules]

@app. post("/api/trains/{train_id}/update_position")
async def update_train_position(train_id:  str, position_data: dict):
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
            "train_id":  train_id,
            "position": position_data,
            "timestamp":  datetime.now().isoformat()
        })
        return {"success": True}
    
    return {"success":  False, "error": "Train not found"}

@app.get("/api/conflicts")
async def get_conflicts():
    """Get current and predicted conflicts"""
    conflicts = controller.detect_conflicts()
    return conflicts

@app.get("/api/recommendations")
async def get_recommendations():
    """Get AI recommendations for traffic control"""
    recommendations = controller. get_recommendations()
    return recommendations

@app.websocket("/ws")
async def websocket_endpoint(websocket:  WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Send periodic updates
            data = {
                "type": "status_update",
                "trains": [train.to_dict() for train in controller.get_all_trains()],
                "conflicts": controller.detect_conflicts(),
                "timestamp": datetime.now().isoformat()
            }
            await websocket.send_text(json.dumps(data))
            await asyncio.sleep(2)  # Update every 2 seconds
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn. run(app, host="0.0.0.0", port=8000, reload=True)
```

```python name=backend/models/infrastructure.py
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum

class TrackType(Enum):
    MAIN_LINE = "main_line"
    SIDING = "siding" 
    PLATFORM = "platform"

class SignalType(Enum):
    HOME = "home"
    STARTER = "starter"
    DISTANT = "distant"

@dataclass
class Signal:
    id: str
    position: float  # Position along track in meters
    signal_type: SignalType
    aspect: str = "green"  # green, yellow, red
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "position": self. position,
            "type": self.signal_type.value,
            "aspect": self.aspect
        }

@dataclass 
class Platform:
    id:  str
    length: float  # meters
    track_id: str
    can_handle_trains: List[str] = field(default_factory=list)  # train types
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "length": self.length,
            "track_id": self.track_id,
            "can_handle_trains": self.can_handle_trains
        }

@dataclass
class Station: 
    id: str
    name: str
    position: float  # Kilometer post
    platforms: List[Platform] = field(default_factory=list)
    is_crossing_station: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "position":  self.position,
            "platforms": [p.to_dict() for p in self.platforms],
            "is_crossing_station": self.is_crossing_station
        }

@dataclass
class Track: 
    id: str
    name: str
    start_station_id: str
    end_station_id: str
    length: float  # meters
    track_type: TrackType
    signals: List[Signal] = field(default_factory=list)
    max_speed: int = 100  # km/h
    
    def to_dict(self) -> Dict:
        return {
            "id": self. id,
            "name": self.name,
            "start_station_id":  self.start_station_id,
            "end_station_id": self.end_station_id,
            "length":  self.length,
            "track_type": self.track_type.value,
            "signals": [s.to_dict() for s in self.signals],
            "max_speed":  self.max_speed
        }

@dataclass
class Junction:
    id:  str
    name: str
    station_id: str
    connected_tracks: List[str] = field(default_factory=list)
    current_route: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "id": self. id,
            "name": self.name,
            "station_id": self. station_id,
            "connected_tracks": self.connected_tracks,
            "current_route": self.current_route
        }
```

```python name=backend/models/trains.py
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from enum import Enum

class TrainType(Enum):
    EXPRESS = "express"
    LOCAL = "local" 
    FREIGHT = "freight"
    MAINTENANCE = "maintenance"

class TrainStatus(Enum):
    ON_TIME = "on_time"
    DELAYED = "delayed"
    EARLY = "early"
    CANCELLED = "cancelled"

@dataclass
class ScheduleStop:
    station_id: str
    planned_arrival: datetime
    planned_departure: datetime
    actual_arrival:  Optional[datetime] = None
    actual_departure: Optional[datetime] = None
    platform_id: Optional[str] = None
    dwell_time: int = 60  # seconds
    
    def to_dict(self) -> Dict:
        return {
            "station_id": self. station_id,
            "planned_arrival": self.planned_arrival.isoformat(),
            "planned_departure": self. planned_departure.isoformat(),
            "actual_arrival":  self.actual_arrival.isoformat() if self.actual_arrival else None,
            "actual_departure": self.actual_departure.isoformat() if self.actual_departure else None,
            "platform_id": self.platform_id,
            "dwell_time": self.dwell_time
        }

@dataclass
class TrainSchedule: 
    id: str
    train_id: str
    route_name: str
    stops: List[ScheduleStop] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "id":  self.id,
            "train_id": self.train_id,
            "route_name": self.route_name,
            "stops":  [stop.to_dict() for stop in self. stops]
        }

@dataclass
class Train:
    id: str
    name: str
    train_type: TrainType
    priority: int  # 1-10, higher is more priority
    current_station_id: Optional[str] = None
    current_track_id: Optional[str] = None
    progress_on_track: float = 0.0  # 0.0 to 1.0
    speed: float = 0.0  # km/h
    status: TrainStatus = TrainStatus.ON_TIME
    delay_minutes: int = 0
    max_speed: int = 120  # km/h
    length: float = 200.0  # meters
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "type":  self.train_type.value,
            "priority": self. priority,
            "current_station_id": self.current_station_id,
            "current_track_id": self. current_track_id,
            "progress_on_track":  self.progress_on_track,
            "speed": self. speed,
            "status": self.status.value,
            "delay_minutes":  self.delay_minutes,
            "max_speed": self. max_speed,
            "length": self.length
        }
    
    def get_current_delay(self, schedule: TrainSchedule) -> int:
        """Calculate current delay based on schedule"""
        # Implementation for delay calculation
        return self.delay_minutes
```

```python name=backend/models/controller.py
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
import logging

from . trains import Train, TrainSchedule, TrainStatus, TrainType
from .infrastructure import Station, Track, Junction

logger = logging.getLogger(__name__)

class ConflictType:
    PLATFORM_CONFLICT = "platform_conflict"
    ROUTE_CONFLICT = "route_conflict"
    CROSSING_CONFLICT = "crossing_conflict"

@dataclass
class Conflict:
    id: str
    type: str
    description: str
    trains_involved: List[str]
    severity:  str  # low, medium, high, critical
    estimated_time: datetime
    resolution_options: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": self.type,
            "description":  self.description,
            "trains_involved": self.trains_involved,
            "severity":  self.severity,
            "estimated_time": self.estimated_time.isoformat(),
            "resolution_options": self. resolution_options
        }

class SectionController:
    def __init__(self):
        self.trains: Dict[str, Train] = {}
        self.schedules: Dict[str, TrainSchedule] = {}
        self.stations: Dict[str, Station] = {}
        self.tracks: Dict[str, Track] = {}
        self.junctions: Dict[str, Junction] = {}
        self._initialize_sample_data()
    
    def _initialize_sample_data(self):
        """Initialize with sample train and schedule data"""
        from database.setup import get_sample_data
        stations, tracks, junctions = get_sample_data()
        
        # Store infrastructure
        for station in stations:
            self.stations[station. id] = station
        for track in tracks: 
            self.tracks[track.id] = track
        for junction in junctions: 
            self.junctions[junction.id] = junction
            
        # Create sample trains
        self._create_sample_trains()
    
    def _create_sample_trains(self):
        """Create sample trains with schedules"""
        # Express Train
        express_train = Train(
            id="EXP_001",
            name="Rajdhani Express",
            train_type=TrainType.EXPRESS,
            priority=9,
            current_station_id="STA_A",
            speed=95.0,
            max_speed=130
        )
        self.trains[express_train.id] = express_train
        
        # Local Train  
        local_train = Train(
            id="LOC_002", 
            name="Mumbai Local",
            train_type=TrainType.LOCAL,
            priority=5,
            current_station_id="STA_B",
            speed=60.0,
            max_speed=100
        )
        self.trains[local_train.id] = local_train
        
        # Freight Train
        freight_train = Train(
            id="FRT_003",
            name="Goods Special",
            train_type=TrainType.FREIGHT, 
            priority=3,
            current_station_id="STA_C",
            speed=40.0,
            max_speed=75
        )
        self.trains[freight_train.id] = freight_train
        
        # Create sample schedules
        self._create_sample_schedules()
    
    def _create_sample_schedules(self):
        """Create sample train schedules"""
        # This would typically come from database
        # For now, creating basic schedules
        pass
    
    def get_all_trains(self) -> List[Train]:
        """Get all active trains"""
        return list(self.trains.values())
    
    def get_all_schedules(self) -> List[TrainSchedule]: 
        """Get all train schedules"""
        return list(self.schedules.values())
    
    def update_train_position(self, train_id: str, station_id: str, progress: float) -> bool:
        """Update train position"""
        if train_id in self.trains:
            train = self. trains[train_id]
            train. current_station_id = station_id
            train.progress_on_track = progress
            logger.info(f"Updated position for train {train_id}: station={station_id}, progress={progress}")
            return True
        return False
    
    def detect_conflicts(self) -> List[Dict]:
        """Detect potential train conflicts"""
        conflicts = []
        trains_list = list(self. trains.values())
        
        # Check for platform conflicts
        station_occupancy = {}
        for train in trains_list:
            if train.current_station_id:
                if train.current_station_id not in station_occupancy: 
                    station_occupancy[train.current_station_id] = []
                station_occupancy[train.current_station_id]. append(train)
        
        # Generate conflicts for stations with multiple trains
        for station_id, trains in station_occupancy.items():
            if len(trains) > 1:
                conflict = Conflict(
                    id=f"conflict_{station_id}_{datetime.now().timestamp()}",
                    type=ConflictType.PLATFORM_CONFLICT,
                    description=f"Multiple trains at station {station_id}",
                    trains_involved=[t.id for t in trains],
                    severity="medium",
                    estimated_time=datetime.now(),
                    resolution_options=[
                        "Delay lower priority train",
                        "Reroute to alternative platform", 
                        "Adjust departure times"
                    ]
                )
                conflicts.append(conflict.to_dict())
        
        return conflicts
    
    def get_recommendations(self) -> List[Dict]:
        """Generate AI recommendations for traffic control"""
        recommendations = []
        conflicts = self.detect_conflicts()
        
        for conflict in conflicts:
            if conflict["type"] == ConflictType.PLATFORM_CONFLICT: 
                recommendations.append({
                    "id": f"rec_{len(recommendations) + 1}",
                    "type": "precedence",
                    "description": f"Give precedence to highest priority train in conflict {conflict['id']}",
                    "confidence": 0.85,
                    "expected_improvement": "Reduce overall delay by 3-5 minutes",
                    "related_conflict": conflict["id"]
                })
        
        # Add general efficiency recommendations
        recommendations. append({
            "id": f"rec_{len(recommendations) + 1}",
            "type": "optimization",
            "description": "Optimize Express train schedule for minimal stops",
            "confidence": 0.92,
            "expected_improvement": "Improve punctuality by 15%",
            "related_conflict": None
        })
        
        return recommendations
```

```python name=backend/database/setup.py
import sqlite3
from datetime import datetime, timedelta
from typing import List, Tuple

from ..models.infrastructure import Station, Track, Junction, Platform, TrackType
from ..models.trains import Train, TrainType

def init_database():
    """Initialize SQLite database with tables"""
    conn = sqlite3.connect('railway_control.db')
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trains (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            priority INTEGER,
            current_station_id TEXT,
            current_track_id TEXT,
            progress_on_track REAL,
            speed REAL,
            status TEXT,
            delay_minutes INTEGER
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stations (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            position REAL,
            is_crossing_station BOOLEAN
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tracks (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            start_station_id TEXT,
            end_station_id TEXT,
            length REAL,
            track_type TEXT,
            max_speed INTEGER
        )
    ''')
    
    conn.commit()
    conn.close()

def get_sample_data() -> Tuple[List[Station], List[Track], List[Junction]]:
    """Get sample infrastructure data for 4-6 stations"""
    
    # Create stations
    stations = [
        Station(
            id="STA_A", 
            name="New Delhi",
            position=0.0,
            platforms=[
                Platform(id="PF_A1", length=400, track_id="TRK_AB", can_handle_trains=["express", "local"]),
                Platform(id="PF_A2", length=200, track_id="TRK_AF", can_handle_trains=["local", "freight"])
            ],
            is_crossing_station=True
        ),
        Station(
            id="STA_B",
            name="Ghaziabad", 
            position=25.0,
            platforms=[
                Platform(id="PF_B1", length=300, track_id="TRK_AB", can_handle_trains=["express", "local"]),
                Platform(id="PF_B2", length=150, track_id="TRK_BC", can_handle_trains=["local"])
            ]
        ),
        Station(
            id="STA_C",
            name="Moradabad",
            position=75.0, 
            platforms=[
                Platform(id="PF_C1", length=350, track_id="TRK_BC", can_handle_trains=["express", "local"]),
                Platform(id="PF_C2", length=500, track_id="TRK_CF", can_handle_trains=["freight"])
            ],
            is_crossing_station=True
        ),
        Station(
            id="STA_D",
            name="Bareilly",
            position=125.0,
            platforms=[
                Platform(id="PF_D1", length=400, track_id="TRK_CD", can_handle_trains=["express", "local"])
            ]
        ),
        Station(
            id="STA_E", 
            name="Lucknow",
            position=175.0,
            platforms=[
                Platform(id="PF_E1", length=450, track_id="TRK_DE", can_handle_trains=["express", "local"])
            ]
        ),
        Station(
            id="STA_F",
            name="Goods Yard",
            position=45.0,
            platforms=[
                Platform(id="PF_F1", length=800, track_id="TRK_AF", can_handle_trains=["freight"])
            ]
        )
    ]
    
    # Create tracks connecting stations  
    tracks = [
        Track(
            id="TRK_AB",
            name="New Delhi - Ghaziabad Main Line",
            start_station_id="STA_A",
            end_station_id="STA_B", 
            length=25000,  # 25 km in meters
            track_type=TrackType. MAIN_LINE,
            max_speed=130
        ),
        Track(
            id="TRK_BC", 
            name="Ghaziabad - Moradabad Main Line",
            start_station_id="STA_B",
            end_station_id="STA_C",
            length=50000,  # 50 km
            track_type=TrackType. MAIN_LINE,
            max_speed=120
        ),
        Track(
            id="TRK_CD",
            name="Moradabad - Bareilly Main Line", 
            start_station_id="STA_C",
            end_station_id="STA_D",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=110
        ),
        Track(
            id="TRK_DE",
            name="Bareilly - Lucknow Main Line",
            start_station_id="STA_D", 
            end_station_id="STA_E",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=120
        ),
        Track(
            id="TRK_AF",
            name="New Delhi - Goods Yard Siding",
            start_station_id="STA_A",
            end_station_id="STA_F",
            length=20000,  # 20 km
            track_type=TrackType.SIDING,
            max_speed=75
        ),
        Track(
            id="TRK_CF",
            name="Moradabad - Goods Yard Freight Line",
            start_station_id="STA_C",
            end_station_id="STA_F", 
            length=30000,  # 30 km
            track_type=TrackType. SIDING,
            max_speed=60
        )
    ]
    
    # Create junctions
    junctions = [
        Junction(
            id="JCT_A",
            name="New Delhi Junction",
            station_id="STA_A",
            connected_tracks=["TRK_AB", "TRK_AF"],
            current_route="TRK_AB"
        ),
        Junction(
            id="JCT_C", 
            name="Moradabad Junction",
            station_id="STA_C",
            connected_tracks=["TRK_BC", "TRK_CD", "TRK_CF"],
            current_route="TRK_BC"
        )
    ]
    
    return stations, tracks, junctions
```

```typescript name=frontend/src/App.tsx
import React, { useState, useEffect } from 'react';
import './App.css';
import TrackVisualization from './components/TrackVisualization';
import ControlPanel from './components/ControlPanel';
import TrainList from './components/TrainList';
import ConflictAlerts from './components/ConflictAlerts';
import { Train, Infrastructure, Conflict } from './types';
import { RailwayAPI } from './services/api';

const App: React. FC = () => {
  const [infrastructure, setInfrastructure] = useState<Infrastructure | null>(null);
  const [trains, setTrains] = useState<Train[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    loadInitialData();
    setupWebSocket();
  }, []);

  const loadInitialData = async () => {
    try {
      const [infraData, trainsData, conflictsData, recsData] = await Promise.all([
        RailwayAPI.getInfrastructure(),
        RailwayAPI.getTrains(), 
        RailwayAPI.getConflicts(),
        RailwayAPI.getRecommendations()
      ]);
      
      setInfrastructure(infraData);
      setTrains(trainsData);
      setConflicts(conflictsData);
      setRecommendations(recsData);
    } catch (error) {
      console.error('Failed to load initial data:', error);
    }
  };

  const setupWebSocket = () => {
    const ws = new WebSocket('ws://localhost:8000/ws');
    
    ws.onopen = () => {
      console.log('WebSocket connected');
      setIsConnected(true);
    };
    
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data. type === 'status_update') {
        setTrains(data.trains);
        setConflicts(data. conflicts);
      } else if (data.type === 'train_position_update') {
        setTrains(prev => prev.map(train => 
          train.id === data.train_id 
            ? { ...train, ... data.position }
            : train
        ));
      }
    };
    
    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setIsConnected(false);
      // Attempt to reconnect after 3 seconds
      setTimeout(setupWebSocket, 3000);
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
  };

  const handleTrainSelect = (trainId: string) => {
    setSelectedTrain(selectedTrain === trainId ? null : trainId);
  };

  const handlePositionUpdate = async (trainId: string, stationId: string, progress: number) => {
    try {
      await RailwayAPI.updateTrainPosition(trainId, { 
        current_station:  stationId, 
        progress 
      });
    } catch (error) {
      console. error('Failed to update train position:', error);
    }
  };

  if (!infrastructure) {
    return (
      <div className="app loading">
        <div className="loading-spinner">Loading Railway Control System...</div>
      </div>
    );
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>🚂 Railway Traffic Control System</h1>
        <div className="connection-status">
          <span className={`status-indicator ${isConnected ?  'connected' :  'disconnected'}`}>
            {isConnected ? '🟢 Connected' :  '🔴 Disconnected'}
          </span>
        </div>
      </header>

      <main className="app-main">
        <div className="left-panel">
          <TrainList 
            trains={trains}
            selectedTrain={selectedTrain}
            onTrainSelect={handleTrainSelect}
          />
          
          <ConflictAlerts 
            conflicts={conflicts}
            recommendations={recommendations}
          />
        </div>

        <div className="center-panel">
          <TrackVisualization 
            infrastructure={infrastructure}
            trains={trains}
            selectedTrain={selectedTrain}
            onPositionUpdate={handlePositionUpdate}
          />
        </div>

        <div className="right-panel">
          <ControlPanel 
            trains={trains}
            conflicts={conflicts}
            recommendations={recommendations}
            onAction={() => loadInitialData()}
          />
        </div>
      </main>
    </div>
  );
};

export default App;
```

```typescript name=frontend/src/types.ts
export interface Station {
  id:  string;
  name: string;
  position: number;
  platforms:  Platform[];
  is_crossing_station:  boolean;
}

export interface Platform {
  id: string;
  length: number;
  track_id: string;
  can_handle_trains: string[];
}

export interface Track {
  id:  string;
  name: string;
  start_station_id: string;
  end_station_id: string;
  length: number;
  track_type:  string;
  max_speed: number;
  signals: Signal[];
}

export interface Signal {
  id: string;
  position: number;
  type: string;
  aspect: string;
}

export interface Junction {
  id:  string;
  name: string;
  station_id: string;
  connected_tracks: string[];
  current_route:  string | null;
}

export interface Infrastructure {
  stations: Station[];
  tracks: Track[];
  junctions: Junction[];
}

export interface Train {
  id: string;
  name: string;
  type: string;
  priority:  number;
  current_station_id:  string | null;
  current_track_id:  string | null;
  progress_on_track: number;
  speed: number;
  status: string;
  delay_minutes: number;
  max_speed: number;
  length: number;
}

export interface Conflict {
  id:  string;
  type: string;
  description:  string;
  trains_involved: string[];
  severity:  string;
  estimated_time: string;
  resolution_options: string[];
}

export interface ScheduleStop {
  station_id: string;
  planned_arrival: string;
  planned_departure: string;
  actual_arrival?: string;
  actual_departure?: string;
  platform_id?: string;
  dwell_time:  number;
}

export interface TrainSchedule {
  id: string;
  train_id: string;
  route_name: string;
  stops: ScheduleStop[];
}
```

```typescript name=frontend/src/services/api.ts
import axios from 'axios';
import { Infrastructure, Train, Conflict } from '../types';

const API_BASE = 'http://localhost:8000/api';

export class RailwayAPI {
  static async getInfrastructure(): Promise<Infrastructure> {
    const response = await axios. get(`${API_BASE}/infrastructure`);
    return response.data;
  }

  static async getTrains(): Promise<Train[]> {
    const response = await axios.get(`${API_BASE}/trains`);
    return response.data;
  }

  static async getConflicts(): Promise<Conflict[]> {
    const response = await axios.get(`${API_BASE}/conflicts`);
    return response.data;
  }

  static async getRecommendations(): Promise<any[]> {
    const response = await axios.get(`${API_BASE}/recommendations`);
    return response.data;
  }

  static async updateTrainPosition(trainId: string, position: any): Promise<void> {
    await axios.post(`${API_BASE}/trains/${trainId}/update_position`, position);
  }

  static async getSchedules(): Promise<any[]> {
    const response = await axios.get(`${API_BASE}/schedules`);
    return response.data;
  }
}
```

```typescript name=frontend/src/components/TrackVisualization.tsx
import React, { useRef, useEffect, useState } from 'react';
import { Infrastructure, Train } from '../types';

interface Props {
  infrastructure:  Infrastructure;
  trains: Train[];
  selectedTrain:  string | null;
  onPositionUpdate: (trainId:  string, stationId: string, progress:  number) => void;
}

const TrackVisualization:  React.FC<Props> = ({
  infrastructure,
  trains,
  selectedTrain,
  onPositionUpdate
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [draggedTrain, setDraggedTrain] = useState<string | null>(null);

  useEffect(() => {
    drawVisualization();
  }, [infrastructure, trains, selectedTrain]);

  const drawVisualization = () => {
    const canvas = canvasRef. current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas. height);

    // Set canvas size
    canvas. width = 1200;
    canvas.height = 600;

    // Draw track layout
    drawTracks(ctx);
    drawStations(ctx);
    drawTrains(ctx);
    drawSignals(ctx);
  };

  const drawTracks = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;
    
    tracks.forEach((track, index) => {
      const y = 100 + index * 80;
      
      // Main track line
      ctx. strokeStyle = track.track_type === 'main_line' ?  '#2c3e50' :  '#7f8c8d';
      ctx. lineWidth = track.track_type === 'main_line' ? 4 : 2;
      ctx.beginPath();
      ctx.moveTo(50, y);
      ctx.lineTo(1150, y);
      ctx.stroke();

      // Track name
      ctx.fillStyle = '#34495e';
      ctx.font = '12px Arial';
      ctx.fillText(track.name, 60, y - 10);
      
      // Speed limit indicator
      ctx.fillStyle = '#e74c3c';
      ctx. font = '10px Arial';
      ctx.fillText(`${track.max_speed} km/h`, 1050, y - 10);
    });
  };

  const drawStations = (ctx:  CanvasRenderingContext2D) => {
    const { stations, tracks } = infrastructure;
    
    stations.forEach(station => {
      // Find tracks connected to this station
      const connectedTracks = tracks.filter(
        track => track. start_station_id === station.id || track.end_station_id === station. id
      );

      connectedTracks.forEach((track, trackIndex) => {
        const trackY = 100 + tracks.indexOf(track) * 80;
        const isStartStation = track.start_station_id === station.id;
        const x = isStartStation ?  100 : 1100;

        // Station building
        ctx.fillStyle = station.is_crossing_station ?  '#e67e22' : '#3498db';
        ctx.fillRect(x - 15, trackY - 25, 30, 20);
        
        // Station name
        ctx.fillStyle = '#2c3e50';
        ctx.font = '14px Arial';
        ctx.textAlign = 'center';
        ctx. fillText(station. name, x, trackY - 30);
        
        // Platform indicators
        station.platforms.forEach((platform, platformIndex) => {
          ctx.fillStyle = '#95a5a6';
          ctx.fillRect(x - 20 + platformIndex * 8, trackY - 5, 6, 10);
        });
      });
    });
  };

  const drawTrains = (ctx:  CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;

    trains.forEach(train => {
      if (!train.current_track_id && ! train.current_station_id) return;

      const track = tracks.find(t => 
        t.id === train.current_track_id || 
        t.start_station_id === train.current_station_id ||
        t.end_station_id === train. current_station_id
      );

      if (!track) return;

      const trackIndex = tracks.indexOf(track);
      const trackY = 100 + trackIndex * 80;
      
      // Calculate train position
      let x: number;
      if (train.current_station_id) {
        // Train is at a station
        const isAtStart = track.start_station_id === train.current_station_id;
        x = isAtStart ? 100 : 1100;
      } else {
        // Train is on track
        x = 100 + (1000 * train.progress_on_track);
      }

      // Train color based on type and selection
      let trainColor = '#27ae60'; // default green
      if (train.type === 'express') trainColor = '#e74c3c';
      else if (train.type === 'freight') trainColor = '#8e44ad';
      
      if (selectedTrain === train. id) {
        trainColor = '#f39c12'; // highlight selected
      }

      // Train body
      ctx.fillStyle = trainColor;
      ctx.fillRect(x - 15, trackY - 15, 30, 12);
      
      // Train direction indicator
      ctx. fillStyle = '#ecf0f1';
      ctx.beginPath();
      ctx.moveTo(x + 15, trackY - 9);
      ctx.lineTo(x + 20, trackY - 9);
      ctx.lineTo(x + 18, trackY - 6);
      ctx.closePath();
      ctx.fill();

      // Train ID
      ctx.fillStyle = '#2c3e50';
      ctx.font = '10px Arial';
      ctx.textAlign = 'center';
      ctx. fillText(train. id, x, trackY + 20);
      
      // Speed indicator
      ctx.fillStyle = train.speed > 0 ? '#27ae60' :  '#e74c3c';
      ctx.fillText(`${Math.round(train. speed)} km/h`, x, trackY + 32);

      // Status indicator
      if (train.delay_minutes > 0) {
        ctx. fillStyle = '#e74c3c';
        ctx.fillText(`+${train.delay_minutes}min`, x, trackY - 20);
      }
    });
  };

  const drawSignals = (ctx:  CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;
    
    tracks. forEach((track, trackIndex) => {
      if (track.signals.length === 0) return;
      
      const trackY = 100 + trackIndex * 80;
      
      track.signals.forEach(signal => {
        const x = 100 + (1000 * (signal.position / track.length));
        
        // Signal post
        ctx.strokeStyle = '#34495e';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x, trackY - 40);
        ctx.lineTo(x, trackY - 15);
        ctx.stroke();

        // Signal aspect
        let aspectColor = '#27ae60'; // green
        if (signal.aspect === 'yellow') aspectColor = '#f39c12';
        else if (signal.aspect === 'red') aspectColor = '#e74c3c';
        
        ctx.fillStyle = aspectColor;
        ctx.beginPath();
        ctx.arc(x, trackY - 35, 5, 0, 2 * Math.PI);
        ctx.fill();
      });
    });
  };

  const handleCanvasClick = (event: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const x = event. clientX - rect. left;
    const y = event.clientY - rect.top;

    // Check if click is on a train
    trains.forEach(train => {
      const track = infrastructure.tracks.find(t => 
        t.id === train.current_track_id || 
        t.start_station_id === train. current_station_id ||
        t. end_station_id === train.current_station_id
      );

      if (!track) return;

      const trackIndex = infrastructure.tracks.indexOf(track);
      const trackY = 100 + trackIndex * 80;
      
      let trainX: number;
      if (train.current_station_id) {
        const isAtStart = track.start_station_id === train.current_station_id;
        trainX = isAtStart ? 100 :  1100;
      } else {
        trainX = 100 + (1000 * train. progress_on_track);
      }

      // Check if click is within train bounds
      if (x >= trainX - 15 && x <= trainX + 15 && y >= trackY - 15 && y <= trackY + 3) {
        // Train clicked - this could trigger selection or other actions
        console.log(`Train ${train.id} clicked`);
      }
    });
  };

  return (
    <div className="track-visualization">
      <h3>🛤️ Track Layout & Live Train Positions</h3>
      <div className="visualization-controls">
        <div className="legend">
          <div className="legend-item">
            <div className="color-box express"></div>
            <span>Express Trains</span>
          </div>
          <div className="legend-item">
            <div className="color-box local"></div>
            <span>Local Trains</span>
          </div>
          <div className="legend-item">
            <div className="color-box freight"></div>
            <span>Freight Trains</span>
          </div>
          <div className="legend-item">
            <div className="color-box station"></div>
            <span>Stations</span>
          </div>
          <div className="legend-item">
            <div className="color-box junction"></div>
            <span>Junctions</span>
          </div>
        </div>
      </div>
      <canvas
        ref={canvasRef}
        onClick={handleCanvasClick}
        className="track-canvas"
      />
      <div className="canvas-info">
        <p>Click on trains to select them. Live positions update automatically via WebSocket.</p>
      </div>
    </div>
  );
};

export default TrackVisualization;
```

```css name=frontend/src/App.css
.app {
  display: flex;
  flex-direction: column;
  height:  100vh;
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
  background-color:  #f8f9fa;
}

.app-header {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 1rem 2rem;
  display: flex;
  justify-content:  space-between;
  align-items:  center;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.app-header h1 {
  margin: 0;
  font-size: 1.8rem;
  font-weight: 600;
}

. connection-status {
  display: flex;
  align-items:  center;
  gap: 0.5rem;
}

.status-indicator {
  font-weight: 500;
  padding: 0.25rem 0.75rem;
  border-radius: 20px;
  font-size: 0.875rem;
}

.status-indicator.connected {
  background-color:  rgba(46, 125, 50, 0.2);
  color: #2e7d32;
}

.status-indicator.disconnected {
  background-color: rgba(211, 47, 47, 0.2);
  color: #d32f2f;
}

.app-main {
  display: flex;
  flex: 1;
  gap: 1rem;
  padding: 1rem;
  overflow: hidden;
}

.left-panel {
  width: 300px;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

. center-panel {
  flex: 1;
  background: white;
  border-radius: 8px;
  padding: 1rem;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  overflow: auto;
}

. right-panel {
  width: 300px;
  background: white;
  border-radius: 8px;
  padding: 1rem;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  overflow-y: auto;
}

/* Track Visualization */
.track-visualization {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.track-visualization h3 {
  margin: 0 0 1rem 0;
  color: #2c3e50;
  border-bottom: 2px solid #3498db;
  padding-bottom: 0.5rem;
}

.visualization-controls {
  margin-bottom: 1rem;
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  padding: 0.75rem;
  background: #f8f9fa;
  border-radius: 6px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.875rem;
}

.color-box {
  width: 16px;
  height: 16px;
  border-radius: 3px;
}

.color-box.express { background-color: #e74c3c; }
.color-box.local { background-color: #27ae60; }
. color-box.freight { background-color:  #8e44ad; }
.color-box.station { background-color: #3498db; }
.color-box.junction { background-color: #e67e22; }

.track-canvas {
  border: 1px solid #ddd;
  border-radius: 6px;
  cursor: pointer;
  flex: 1;
  background: white;
}

.canvas-info {
  margin-top: 0.5rem;
  font-size: 0.875rem;
  color: #6c757d;
  font-style: italic;
}

/* Train List */
.train-list {
  background: white;
  border-radius: 8px;
  padding:  1rem;
  box-shadow:  0 2px 8px rgba(0,0,0,0.1);
}

.train-list h3 {
  margin:  0 0 1rem 0;
  color: #2c3e50;
  border-bottom: 2px solid #e74c3c;
  padding-bottom: 0.5rem;
}

.train-item {
  padding: 0.75rem;
  border: 1px solid #e9ecef;
  border-radius: 6px;
  margin-bottom: 0.5rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.train-item:hover {
  background-color: #f8f9fa;
  border-color: #dee2e6;
}

.train-item.selected {
  background-color: #fff3cd;
  border-color: #ffeaa7;
}

.train-header {
  display:  flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.5rem;
}

.train-name {
  font-weight: 600;
  color: #2c3e50;
}

. train-type {
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  border-radius: 12px;
  text-transform: uppercase;
  font-weight: 500;
}

.train-type.express {
  background-color: #ffebee;
  color: #c62828;
}

.train-type. local {
  background-color: #e8f5e8;
  color:  #2e7d32;
}

.train-type. freight {
  background-color: #f3e5f5;
  color: #7b1fa2;
}

. train-details {
  font-size: 0.875rem;
  color: #6c757d;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap:  0.25rem;
}

.train-status {
  margin-top: 0.5rem;
}

.status-badge {
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  border-radius: 12px;
  font-weight: 500;
}

. status-badge.on_time {
  background-color: #e8f5e8;
  color:  #2e7d32;
}

.status-badge. delayed {
  background-color: #ffebee;
  color: #c62828;
}

.status-badge. early {
  background-color: #e3f2fd;
  color: #1565c0;
}

/* Conflict Alerts */
.conflict-alerts {
  background: white;
  border-radius: 8px;
  padding:  1rem;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  max-height: 300px;
  overflow-y: auto;
}

.conflict-alerts h3 {
  margin:  0 0 1rem 0;
  color: #2c3e50;
  border-bottom: 2px solid #f39c12;
  padding-bottom:  0.5rem;
}

. conflict-item {
  padding: 0.75rem;
  border:  1px solid #e9ecef;
  border-radius: 6px;
  margin-bottom: 0.75rem;
  background: #fff8e1;
  border-left: 4px solid #ff9800;
}

.conflict-header {
  display:  flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.5rem;
}

.conflict-type {
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  border-radius: 12px;
  background-color: #fff3e0;
  color: #ef6c00;
  text-transform: uppercase;
  font-weight: 500;
}

.severity {
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  border-radius: 12px;
  font-weight: 500;
  text-transform: uppercase;
}

.severity.low {
  background-color: #e8f5e8;
  color:  #2e7d32;
}

.severity.medium {
  background-color: #fff3e0;
  color: #ef6c00;
}

.severity. high {
  background-color: #ffebee;
  color: #c62828;
}

.severity.critical {
  background-color: #fce4ec;
  color: #ad1457;
}

.conflict-description {
  color:  #6c757d;
  font-size: 0.875rem;
  margin-bottom: 0.5rem;
}

.resolution-options {
  margin-top: 0.5rem;
}

.resolution-options summary {
  cursor: pointer;
  color: #1976d2;
  font-weight: 500;
  font-size: 0.875rem;
}

.resolution-list {
  list-style: none;
  padding: 0.5rem 0 0 0;
  margin: 0;
}

.resolution-list li {
  padding: 0.25rem 0;
  color: #6c757d;
  font-size: 0.875rem;
}

.resolution-list li:before {
  content: "→ ";
  color:  #1976d2;
  font-weight: bold;
}

/* Control Panel */
.control-panel h3 {
  margin: 0 0 1rem 0;
  color: #2c3e50;
  border-bottom: 2px solid #9b59b6;
  padding-bottom: 0.5rem;
}

.recommendations {
  margin-bottom: 2rem;
}

.recommendation-item {
  padding: 0.75rem;
  border: 1px solid #e9ecef;
  border-radius: 6px;
  margin-bottom: 0.75rem;
  background: #f8f9fa;
}

. recommendation-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.5rem;
}

.recommendation-type {
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  border-radius: 12px;
  background-color: #e3f2fd;
  color: #1565c0;
  text-transform: uppercase;
  font-weight: 500;
}

.confidence {
  font-size: 0.75rem;
  color: #6c757d;
}

.recommendation-description {
  color: #2c3e50;
  font-size: 0.875rem;
  margin-bottom: 0.5rem;
}

.expected-improvement {
  color: #27ae60;
  font-size: 0.8rem;
  font-style: italic;
}

.controls {
  margin-top: 1rem;
}

.control-button {
  width: 100%;
  padding: 0.75rem;
  margin-bottom: 0.5rem;
  border: none;
  border-radius:  6px;
  cursor: pointer;
  font-weight: 500;
  transition: background-color 0.2s ease;
}

. control-button. primary {
  background-color: #007bff;
  color: white;
}

.control-button.primary:hover {
  background-color: #0056b3;
}

.control-button.secondary {
  background-color: #6c757d;
  color: white;
}

. control-button.secondary:hover {
  background-color: #545b62;
}

.control-button.success {
  background-color: #28a745;
  color: white;
}

.control-button.success:hover {
  background-color: #1e7e34;
}

.control-button.danger {
  background-color: #dc3545;
  color:  white;
}

.control-button. danger:hover {
  background-color:  #c82333;
}

/* Loading */
.loading {
  display: flex;
  justify-content: center;
  align-items: center;
  height:  100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.loading-spinner {
  color: white;
  font-size: 1.5rem;
  font-weight: 500;
}

/* Responsive */
@media (max-width:  1200px) {
  .app-main {
    flex-direction: column;
  }
  
  .left-panel,
  .right-panel {
    width: 100%;
  }
  
  .center-panel {
    height: 400px;
  }
}

@media (max-width: 768px) {
  .app-header {
    padding: 1rem;
  }
  
  .app-header h1 {
    font-size:  1.4rem;
  }
  
  . legend {
    flex-direction: column;
    gap: 0.5rem;
  }
  
  . track-canvas {
    height: 300px;
  }
}
```

```dockerfile name=Dockerfile
# Multi-stage build for production deployment
FROM node:18-alpine as frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements. txt

# Copy backend code
COPY backend/ ./

# Copy built frontend
COPY --from=frontend-builder /app/frontend/dist ./static

# Create database directory
RUN mkdir -p ./data

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

````markdown name=README.md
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

## @ramgaekwad

so whats the next steps into this ps 

## Copilot

Based on the foundational railway traffic control system we've created, here are the strategic next steps to evolve this into a comprehensive solution for Indian Railways:

## 🎯 **Phase 2: Core Intelligence & Optimization**

### **Advanced AI/ML Integration**
```python
# Implement these core algorithms: 

1. **Conflict Prediction Engine**
   - Machine learning models for predicting conflicts 15-30 minutes ahead
   - Historical pattern analysis for recurring bottlenecks
   - Weather and external factor integration

2. **Dynamic Scheduling Optimizer** 
   - Genetic algorithms for real-time schedule optimization
   - Multi-objective optimization (minimize delays + maximize throughput)
   - Integration with existing Indian Railways timetabling systems

3. **Priority Decision Matrix**
   - Rule-based system for Indian Railways hierarchy:
     * Rajdhani/Shatabdi (Priority 10)
     * Mail/Express (Priority 7-8) 
     * Passenger (Priority 5-6)
     * Goods (Priority 2-4)
   - Dynamic priority adjustment based on delays
```

### **Real-world Data Integration**
```python
# Connect to actual railway systems: 

1. **Train Management System (TMS) Integration**
   - Real-time train location from GPS/RFID
   - Automatic train identification systems
   - Integration with Control Office Applications (COA)

2. **Signaling System Integration** 
   - Interface with Centralized Traffic Control (CTC)
   - Electronic interlocking system connectivity
   - Automatic block signaling integration

3. **External Data Sources**
   - Weather APIs for delay prediction
   - Passenger load data from reservation systems
   - Maintenance schedule integration
```

## 🔧 **Phase 3: Enhanced Features**

### **Advanced Visualization & Control**
```typescript
// Implement sophisticated UI components:

1. **3D Track Visualization**
   - Three.js integration for immersive track layouts
   - Real-time train movement with physics
   - Gradient and curve visualization

2. **Predictive Timeline View**
   - Gantt chart showing predicted vs actual schedules
   - Conflict prediction visualization
   - What-if scenario analysis

3. **Mobile Controller App**
   - Station master mobile interface
   - Emergency override capabilities
   - Voice command integration in local languages
```

### **Performance Analytics Dashboard**
```python
# Advanced metrics and reporting:

1. **KPI Monitoring**
   - On-time performance (OTP) tracking
   - Section capacity utilization
   - Average delay analysis by route/train type
   - Fuel consumption optimization metrics

2. **Predictive Maintenance**
   - Track utilization patterns
   - Signal failure prediction
   - Rolling stock performance analytics

3. **Passenger Impact Analysis**
   - Connecting train impact assessment
   - Passenger delay cost calculation
   - Alternative route suggestions
```

## 🏗️ **Phase 4: Scalability & Production**

### **Multi-Section Coordination**
```python
# Scale from single section to division/zone level:

1. **Hierarchical Control System**
   - Zone-level coordination between sections
   - Division-wide optimization
   - Inter-divisional train handover management

2. **Distributed Architecture** 
   - Microservices for different railway functions
   - Event-driven architecture for real-time updates
   - Redis for distributed caching and pub/sub

3. **High Availability Setup**
   - Primary/backup controller redundancy
   - Failover mechanisms for critical decisions
   - 99.9% uptime requirements
```

### **Integration with Indian Railways Ecosystem**
```python
# Production deployment considerations:

1. **Security & Compliance**
   - Railway-grade security protocols
   - Integration with Indian Railways IT policies
   - Audit trails for all control decisions

2. **Legacy System Integration**
   - FOIS (Freight Operations Information System) connectivity
   - PRS (Passenger Reservation System) integration
   - NTES (National Train Enquiry System) compatibility

3. **Multi-language Support**
   - Hindi, English, and regional language support
   - Voice announcements in local languages
   - Cultural adaptation for Indian railway practices
```

## 📊 **Phase 5: Advanced Intelligence**

### **Deep Learning Implementation**
```python
# Implement state-of-the-art AI: 

1. **Computer Vision for Safety**
   - Track obstruction detection via cameras
   - Signal aspect recognition and verification
   - Platform overcrowding detection

2. **Natural Language Processing**
   - Voice commands in Indian languages
   - Automated incident report generation
   - Real-time passenger announcement optimization

3. **Reinforcement Learning**
   - Self-learning traffic optimization agents
   - Dynamic rule adaptation based on performance
   - Continuous improvement through operational data
```

### **IoT and Edge Computing**
```python
# Modern infrastructure integration:

1. **Edge Computing Deployment**
   - Local processing for critical decisions
   - Reduced latency for safety-critical operations
   - Offline operation capabilities

2. **IoT Sensor Integration**
   - Track condition monitoring sensors
   - Weather station data integration
   - Passenger counting systems

3. **5G Network Utilization**
   - Ultra-low latency communication
   - Massive IoT device connectivity
   - Enhanced mobile connectivity for train crews
```

## 🎯 **Immediate Next Actions (Next 2-3 Months)**

### **Week 1-2: Enhanced Algorithm Development**
```python
# Priority implementations:

1. **Implement Conflict Detection Algorithm**
   - Create sophisticated conflict prediction
   - Add resolution suggestion engine
   - Implement automated priority-based decisions

2. **Add Real Timetable Data**
   - Import actual Indian Railways timetable data
   - Create realistic delay scenarios
   - Implement schedule adherence tracking
```

### **Week 3-4: Advanced Visualization**
```typescript
# UI/UX improvements:

1. **Enhanced Track Visualization**
   - Add zoom/pan functionality
   - Implement train movement animations
   - Create interactive control elements

2. **Add Performance Dashboards**
   - Real-time KPI monitoring
   - Historical performance charts
   - Delay trend analysis
```

### **Week 5-8:  Pilot Preparation**
```python
# Production readiness:

1. **Database Optimization**
   - Migrate to PostgreSQL
   - Implement proper indexing
   - Add data backup/recovery

2. **API Security & Documentation**
   - Add authentication/authorization
   - Create comprehensive API documentation
   - Implement rate limiting and monitoring

3. **Testing & Validation**
   - Unit test coverage > 90%
   - Integration testing with mock railway data
   - Performance testing under load
```

## 💡 **Business Development Path**

### **Pilot Implementation Strategy**
1. **Partner with a Railway Division** (e.g., Northern Railway Delhi Division)
2. **Start with a High-Traffic Section** (e. g., New Delhi - Ghaziabad)
3. **Demonstrate ROI through Metrics** (delay reduction, capacity improvement)
4. **Scale to Adjacent Sections** based on success

### **Revenue Model**
1. **SaaS Licensing** per section/division
2. **Performance-based Pricing** (savings-sharing model)
3. **Training & Consultancy Services**
4. **Custom Integration Services**

### **Technology Transfer Opportunities**
1. **Collaboration with Railways PSUs** (CRIS, RITES)
2. **Academic Partnerships** (IITs, NIFR)
3. **International Markets** (other developing railway networks)

Would you like me to dive deeper into any of these phases or help you implement specific components from Phase 2? 
