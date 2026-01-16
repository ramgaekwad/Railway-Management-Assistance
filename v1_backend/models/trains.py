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