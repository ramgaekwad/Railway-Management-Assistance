from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
import logging

from .trains import Train, TrainSchedule, TrainStatus, TrainType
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
    severity: str  # low, medium, high, critical
    estimated_time: datetime
    resolution_options: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": self.type,
            "description": self.description,
            "trains_involved": self.trains_involved,
            "severity": self.severity,
            "estimated_time": self.estimated_time.isoformat(),
            "resolution_options": self.resolution_options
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
            self.stations[station.id] = station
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
            train = self.trains[train_id]
            train.current_station_id = station_id
            train.progress_on_track = progress
            logger.info(f"Updated position for train {train_id}: station={station_id}, progress={progress}")
            return True
        return False
    
    def update_train_speed(self, train_id: str, speed: float) -> bool:
        """Update train speed"""
        if train_id in self.trains:
            train = self.trains[train_id]
            train.speed = min(speed, train.max_speed)  # Don't exceed max speed
            logger.info(f"Updated speed for train {train_id}: {speed} km/h")
            return True
        return False
    
    def simulate_train_movement(self):
        """Simulate realistic train movement"""
        for train in self.trains.values():
            if train.speed > 0:
                # Move train along track
                train.progress_on_track += (train.speed / 120.0) * 0.002  # Scale movement
                
                # Wrap around or change tracks
                if train.progress_on_track >= 1.0:
                    train.progress_on_track = 0.0
                    # Randomly adjust speed
                    import random
                    train.speed = random.uniform(train.speed * 0.8, min(train.max_speed, train.speed * 1.2))
                    
                # Update current track if needed
                if not train.current_track_id and len(self.tracks) > 0:
                    # Assign to first available track
                    train.current_track_id = list(self.tracks.keys())[0]
                    train.current_station_id = None
    
    def detect_conflicts(self) -> List[Dict]:
        """Detect potential train conflicts"""
        conflicts = []
        trains_list = list(self.trains.values())
        
        # Check for platform conflicts
        station_occupancy = {}
        for train in trains_list:
            if train.current_station_id:
                if train.current_station_id not in station_occupancy:
                    station_occupancy[train.current_station_id] = []
                station_occupancy[train.current_station_id].append(train)
        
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
        recommendations.append({
            "id": f"rec_{len(recommendations) + 1}",
            "type": "optimization",
            "description": "Optimize Express train schedule for minimal stops",
            "confidence": 0.92,
            "expected_improvement": "Improve punctuality by 15%",
            "related_conflict": None
        })
        
        return recommendations
