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