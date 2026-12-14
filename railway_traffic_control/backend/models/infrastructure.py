from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum
from datetime import datetime

class TrackType(Enum):
    MAIN_LINE = "main_line"
    SIDING = "siding"
    PLATFORM = "platform"
    LOOP_LINE = "loop_line"
    GOODS_LINE = "goods_line"

class SignalType(Enum):
    HOME = "home"
    STARTER = "starter"
    DISTANT = "distant"
    ADVANCED_STARTER = "advanced_starter"
    SHUNT = "shunt"

class StationCategory(Enum):
    MAJOR_TERMINAL = "major_terminal"
    JUNCTION = "junction"
    INTERMEDIATE = "intermediate"
    HALT = "halt"
    GOODS_YARD = "goods_yard"

class InterlockingType(Enum):
    MECHANICAL = "mechanical"
    ELECTRICAL = "electrical"
    ELECTRONIC = "electronic"
    COMPUTER_BASED = "computer_based"

@dataclass
class WeatherConditions:
    temperature: float
    precipitation: str  # none, light_rain, heavy_rain, snow, fog
    visibility: float  # meters
    wind_speed: float  # km/h
    track_conditions: str  # dry, wet, icy, slippery
    speed_restriction_factor: float = 1.0  # 0.0 to 1.0
    
    def to_dict(self) -> Dict:
        return {
            "temperature": self.temperature,
            "precipitation": self.precipitation,
            "visibility": self.visibility,
            "wind_speed": self.wind_speed,
            "track_conditions": self.track_conditions,
            "speed_restriction_factor": self.speed_restriction_factor
        }

@dataclass
class MaintenanceWindow:
    id: str
    start_time: datetime
    end_time: datetime
    maintenance_type: str  # routine, repair, upgrade, inspection
    priority: int
    blocks_platform: bool
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "maintenance_type": self.maintenance_type,
            "priority": self.priority,
            "blocks_platform": self.blocks_platform
        }

@dataclass
class PlatformOccupancy:
    train_id: str
    occupied_since: datetime
    expected_departure: datetime
    occupancy_percentage: float
    platform_section: str  # full, front, middle, rear
    
    def to_dict(self) -> Dict:
        return {
            "train_id": self.train_id,
            "occupied_since": self.occupied_since.isoformat(),
            "expected_departure": self.expected_departure.isoformat(),
            "occupancy_percentage": self.occupancy_percentage,
            "platform_section": self.platform_section
        }

@dataclass
class PlatformFacilities:
    has_waiting_room: bool = False
    has_refreshments: bool = False
    wheelchair_accessible: bool = False
    has_digital_displays: bool = False
    has_announcement_system: bool = False
    parking_capacity: int = 0
    
    def to_dict(self) -> Dict:
        return {
            "has_waiting_room": self.has_waiting_room,
            "has_refreshments": self.has_refreshments,
            "wheelchair_accessible": self.wheelchair_accessible,
            "has_digital_displays": self.has_digital_displays,
            "has_announcement_system": self.has_announcement_system,
            "parking_capacity": self.parking_capacity
        }

@dataclass
class Platform:
    id: str
    platform_number: str
    length: float  # meters
    track_id: str
    can_handle_trains: List[str] = field(default_factory=list)  # train types
    current_occupancy: Optional[PlatformOccupancy] = None
    facilities: PlatformFacilities = field(default_factory=PlatformFacilities)
    maintenance_schedule: List[MaintenanceWindow] = field(default_factory=list)
    is_operational: bool = True
    platform_type: str = "side"  # island, side, terminal, bay
    electrification: str = "ac"  # ac, dc, non_electrified
    height: int = 840  # mm
    max_train_length: float = 400.0
    has_cover: bool = False
    
    def is_available(self, at_time: Optional[datetime] = None) -> bool:
        """Check if platform is available for allocation"""
        if not self.is_operational:
            return False
        if self.current_occupancy is not None:
            return False
        # Check maintenance windows
        now = at_time or datetime.now()
        for window in self.maintenance_schedule:
            if window.blocks_platform and window.start_time <= now <= window.end_time:
                return False
        return True
    
    def can_accommodate_train(self, train_length: float, train_type: str, at_time: Optional[datetime] = None) -> bool:
        """Check if platform can accommodate a specific train"""
        if train_length > self.max_train_length:
            return False
        if train_type not in self.can_handle_trains:
            return False
        return self.is_available(at_time)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "platform_number": self.platform_number,
            "length": self.length,
            "track_id": self.track_id,
            "can_handle_trains": self.can_handle_trains,
            "current_occupancy": self.current_occupancy.to_dict() if self.current_occupancy else None,
            "facilities": self.facilities.to_dict(),
            "maintenance_schedule": [m.to_dict() for m in self.maintenance_schedule],
            "is_operational": self.is_operational,
            "platform_type": self.platform_type,
            "electrification": self.electrification,
            "height": self.height,
            "max_train_length": self.max_train_length,
            "has_cover": self.has_cover
        }

@dataclass
class StationFacilities:
    ticket_counters: int = 2
    waiting_rooms: int = 1
    refreshment_rooms: int = 0
    parking_slots: int = 50
    wifi_enabled: bool = False
    atm_count: int = 0
    medical_facility: bool = False
    police_station: bool = False
    control_room: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "ticket_counters": self.ticket_counters,
            "waiting_rooms": self.waiting_rooms,
            "refreshment_rooms": self.refreshment_rooms,
            "parking_slots": self.parking_slots,
            "wifi_enabled": self.wifi_enabled,
            "atm_count": self.atm_count,
            "medical_facility": self.medical_facility,
            "police_station": self.police_station,
            "control_room": self.control_room
        }

@dataclass
class InterlockingSystem:
    system_type: InterlockingType
    is_operational: bool = True
    route_locking_enabled: bool = True
    automatic_signaling: bool = False
    centralized_control: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "system_type": self.system_type.value,
            "is_operational": self.is_operational,
            "route_locking_enabled": self.route_locking_enabled,
            "automatic_signaling": self.automatic_signaling,
            "centralized_control": self.centralized_control
        }

@dataclass
class Station:
    id: str
    name: str
    position: float  # Kilometer post
    station_code: str
    platforms: List[Platform] = field(default_factory=list)
    is_crossing_station: bool = False
    is_junction: bool = False
    station_category: StationCategory = StationCategory.INTERMEDIATE
    annual_passengers: int = 0
    staff_count: int = 0
    facilities: StationFacilities = field(default_factory=StationFacilities)
    platform_allocation_strategy: str = "dynamic"  # dynamic, fixed, priority_based
    maximum_platform_capacity: int = 2
    waiting_area_capacity: int = 500
    has_yard: bool = False
    yard_capacity: int = 0
    interlocking_system: InterlockingSystem = field(default_factory=lambda: InterlockingSystem(InterlockingType.ELECTRICAL))
    block_sections: List[str] = field(default_factory=list)
    
    def clearance_length_for_train(self, train_length: float, allocated_platform_id: Optional[str] = None) -> float:
        """Return station stopping envelope available for a train (in meters)."""
        if allocated_platform_id:
            for p in self.platforms:
                if p.id == allocated_platform_id:
                    return float(p.length)
        operational = [float(p.length) for p in self.platforms if p.is_operational]
        if operational:
            return max(operational)
        if self.platforms:
            return max(float(p.length) for p in self.platforms)
        return 0.0

    def tail_overhang_for_train(
        self,
        train_length: float,
        allocated_platform_id: Optional[str] = None,
        is_terminal: bool = False,
    ) -> float:
        """Return tail overhang outside the station entrance boundary (0.0 for terminal yard arrival)."""
        if is_terminal:
            return 0.0
        clearance = self.clearance_length_for_train(train_length, allocated_platform_id)
        return max(0.0, float(train_length) - clearance)

    def get_current_platform_utilization(self) -> float:
        """Calculate current platform utilization percentage"""
        if not self.platforms:
            return 0.0
        occupied = sum(1 for p in self.platforms if p.current_occupancy is not None)
        return (occupied / len(self.platforms)) * 100
    
    def allocate_platform(self, train_length: float, train_type: str, priority: int = 5, at_time: Optional[datetime] = None) -> Optional[Platform]:
        """Dynamically allocate best available platform for a train"""
        available_platforms = [
            p for p in self.platforms 
            if p.can_accommodate_train(train_length, train_type, at_time=at_time)
        ]
        
        if not available_platforms:
            return None
        
        if self.platform_allocation_strategy == "priority_based":
            # Allocate longer platforms to higher priority trains
            if priority >= 8:
                available_platforms.sort(key=lambda p: p.length, reverse=True)
            else:
                available_platforms.sort(key=lambda p: p.length)
        elif self.platform_allocation_strategy == "dynamic":
            # Optimize platform utilization - use smallest suitable platform
            available_platforms.sort(key=lambda p: abs(p.max_train_length - train_length))
        
        return available_platforms[0] if available_platforms else None
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "position": self.position,
            "station_code": self.station_code,
            "platforms": [p.to_dict() for p in self.platforms],
            "is_crossing_station": self.is_crossing_station,
            "is_junction": self.is_junction,
            "station_category": self.station_category.value,
            "annual_passengers": self.annual_passengers,
            "staff_count": self.staff_count,
            "facilities": self.facilities.to_dict(),
            "platform_allocation_strategy": self.platform_allocation_strategy,
            "maximum_platform_capacity": self.maximum_platform_capacity,
            "current_platform_utilization": self.get_current_platform_utilization(),
            "waiting_area_capacity": self.waiting_area_capacity,
            "has_yard": self.has_yard,
            "yard_capacity": self.yard_capacity,
            "interlocking_system": self.interlocking_system.to_dict(),
            "block_sections": self.block_sections
        }

@dataclass
class Signal:
    id: str
    position: float  # Position along track in meters
    signal_type: SignalType
    aspect: str = "green"  # green, double_yellow, yellow, red, flashing_yellow
    is_automatic: bool = False
    controls_block_section: Optional[str] = None
    next_signal_id: Optional[str] = None
    approach_locking: bool = False
    is_approach_locked: bool = False
    
    def update_aspect(self, block_ahead_occupied: bool, block_ahead_ahead_occupied: bool = False):
        """Update signal aspect based on block occupancy ahead (4-aspect signaling)"""
        if block_ahead_occupied:
            self.aspect = "red"  # Block ahead occupied - STOP
        elif block_ahead_ahead_occupied:
            self.aspect = "yellow"  # Block ahead clear, but next block occupied - CAUTION
        else:
            self.aspect = "green"  # All clear - PROCEED
    
    def set_double_yellow(self):
        """Set signal to double yellow (preliminary caution)"""
        self.aspect = "double_yellow"
    
    def lock_approach(self):
        """Lock signal on train approach to prevent aspect change"""
        if self.approach_locking:
            self.is_approach_locked = True
    
    def unlock_approach(self):
        """Unlock signal after train passes"""
        self.is_approach_locked = False
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "position": self.position,
            "type": self.signal_type.value,
            "aspect": self.aspect,
            "is_automatic": self.is_automatic,
            "controls_block_section": self.controls_block_section,
            "next_signal_id": self.next_signal_id,
            "approach_locking": self.approach_locking,
            "is_approach_locked": self.is_approach_locked
        }

class TrackDirection(Enum):
    UP = "up"  # Towards major terminal
    DOWN = "down"  # Away from major terminal
    BIDIRECTIONAL = "bidirectional"

@dataclass
class BlockSection:
    id: str
    name: str
    start_signal_id: str
    end_signal_id: str
    track_id: str
    length: float
    is_occupied: bool = False
    occupying_train_id: Optional[str] = None
    block_type: str = "automatic"  # absolute, automatic, permissive
    max_trains_allowed: int = 1
    has_atp: bool = False  # Automatic Train Protection
    direction: str = "up"  # up, down, bidirectional
    reserved_for_train_id: Optional[str] = None  # Route reservation
    occupation_time: Optional[datetime] = None  # When block was occupied
    next_block_section_id: Optional[str] = None
    previous_block_section_id: Optional[str] = None
    
    def can_enter(self, train_id: str) -> bool:
        """Check if a train can enter this block section"""
        return not self.is_occupied and self.reserved_for_train_id in (None, train_id)

    def occupy(self, train_id: str) -> bool:
        """Occupy this block section with a train"""
        if self.can_enter(train_id):
            self.is_occupied = True
            self.occupying_train_id = train_id
            self.occupation_time = datetime.now()
            return True
        return False
    
    def release(self) -> bool:
        """Release this block section"""
        self.is_occupied = False
        self.occupying_train_id = None
        self.occupation_time = None
        self.reserved_for_train_id = None  # Clear reservation on release
        return True
    
    def reserve(self, train_id: str) -> bool:
        """Reserve this block for a train's route"""
        if not self.is_occupied and not self.reserved_for_train_id:
            self.reserved_for_train_id = train_id
            return True
        return False
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "start_signal_id": self.start_signal_id,
            "end_signal_id": self.end_signal_id,
            "track_id": self.track_id,
            "length": self.length,
            "is_occupied": self.is_occupied,
            "occupying_train_id": self.occupying_train_id,
            "block_type": self.block_type,
            "max_trains_allowed": self.max_trains_allowed,
            "has_atp": self.has_atp,
            "direction": self.direction,
            "reserved_for_train_id": self.reserved_for_train_id,
            "occupation_time": self.occupation_time.isoformat() if self.occupation_time else None,
            "next_block_section_id": self.next_block_section_id,
            "previous_block_section_id": self.previous_block_section_id
        }

@dataclass
class SpeedRestriction:
    id: str
    start_km: float
    end_km: float
    restricted_speed: int
    reason: str  # curve, bridge, gradient, maintenance, temporary, permanent
    applies_to: List[str] = field(default_factory=list)  # train types
    start_date: datetime = field(default_factory=datetime.now)
    end_date: Optional[datetime] = None
    
    def is_active(self) -> bool:
        now = datetime.now()
        if now < self.start_date:
            return False
        if self.end_date and now > self.end_date:
            return False
        return True
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "start_km": self.start_km,
            "end_km": self.end_km,
            "restricted_speed": self.restricted_speed,
            "reason": self.reason,
            "applies_to": self.applies_to,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat() if self.end_date else None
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
    block_sections: List[BlockSection] = field(default_factory=list)
    gradient: float = 0.0  # percentage
    curvature: float = 0.0  # radius in meters (0 = straight)
    track_condition: str = "good"  # excellent, good, fair, poor, under_repair
    electrification_type: str = "ac_25kv"  # ac_25kv, dc_1500v, dc_3000v, non_electrified
    gauge: str = "broad_gauge"  # broad_gauge, meter_gauge, narrow_gauge
    double_line: bool = True  # Most modern railways are double line
    direction: str = "up"  # up, down, bidirectional (for double line)
    parallel_track_id: Optional[str] = None  # ID of parallel track (for double line)
    axle_load_limit: float = 22.9  # tonnes
    speed_restrictions: List[SpeedRestriction] = field(default_factory=list)
    
    def get_effective_max_speed(self, train_type: str, weather_factor: float = 1.0) -> int:
        """Calculate effective maximum speed considering all restrictions"""
        effective_speed = self.max_speed
        
        # Apply track condition
        if self.track_condition == "fair":
            effective_speed = int(effective_speed * 0.9)
        elif self.track_condition == "poor":
            effective_speed = int(effective_speed * 0.7)
        elif self.track_condition == "under_repair":
            effective_speed = int(effective_speed * 0.5)
        
        # Apply active speed restrictions
        for restriction in self.speed_restrictions:
            if restriction.is_active() and (not restriction.applies_to or train_type in restriction.applies_to):
                effective_speed = min(effective_speed, restriction.restricted_speed)
        
        # Apply weather factor
        effective_speed = int(effective_speed * weather_factor)
        
        return effective_speed
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "start_station_id": self.start_station_id,
            "end_station_id": self.end_station_id,
            "length": self.length,
            "track_type": self.track_type.value,
            "signals": [s.to_dict() for s in self.signals],
            "max_speed": self.max_speed,
            "block_sections": [b.to_dict() for b in self.block_sections],
            "gradient": self.gradient,
            "curvature": self.curvature,
            "track_condition": self.track_condition,
            "electrification_type": self.electrification_type,
            "gauge": self.gauge,
            "double_line": self.double_line,
            "direction": self.direction,
            "parallel_track_id": self.parallel_track_id,
            "axle_load_limit": self.axle_load_limit,
            "speed_restrictions": [sr.to_dict() for sr in self.speed_restrictions]
        }

@dataclass
class Point:
    id: str
    position: str = "normal"  # normal, reverse
    is_locked: bool = False
    point_machine_type: str = "electric"  # manual, electric, hydraulic
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "position": self.position,
            "is_locked": self.is_locked,
            "point_machine_type": self.point_machine_type
        }

@dataclass
class RouteOption:
    id: str
    from_track: str
    to_track: str
    points_required: List[Dict[str, str]] = field(default_factory=list)  # [{"point_id": "PT1", "position": "normal"}]
    conflicting_routes: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "from_track": self.from_track,
            "to_track": self.to_track,
            "points_required": self.points_required,
            "conflicting_routes": self.conflicting_routes
        }

@dataclass
class InterlockingRoute:
    route_id: str
    signal_id: str
    points_setting: Dict[str, str] = field(default_factory=dict)  # {"PT1": "normal", "PT2": "reverse"}
    track_sections_to_clear: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "route_id": self.route_id,
            "signal_id": self.signal_id,
            "points_setting": self.points_setting,
            "track_sections_to_clear": self.track_sections_to_clear
        }

@dataclass
class Junction:
    id: str
    name: str
    station_id: str
    connected_tracks: List[str] = field(default_factory=list)
    current_route: Optional[str] = None
    points: List[Point] = field(default_factory=list)
    route_options: List[RouteOption] = field(default_factory=list)
    interlocking_table: List[InterlockingRoute] = field(default_factory=list)
    
    def can_set_route(self, route_id: str) -> bool:
        """Check if a route can be safely set"""
        route = next((r for r in self.route_options if r.id == route_id), None)
        if not route:
            return False
        
        # Check if conflicting routes are active
        if self.current_route in route.conflicting_routes:
            return False
        
        # Check if required points are available
        for point_req in route.points_required:
            point = next((p for p in self.points if p.id == point_req["point_id"]), None)
            if point and point.is_locked and point.position != point_req["position"]:
                return False
        
        return True
    
    def set_route(self, route_id: str) -> bool:
        """Set a specific route at the junction"""
        if not self.can_set_route(route_id):
            return False
        
        route = next((r for r in self.route_options if r.id == route_id), None)
        if not route:
            return False
        
        # Set points to required positions
        for point_req in route.points_required:
            point = next((p for p in self.points if p.id == point_req["point_id"]), None)
            if point:
                point.position = point_req["position"]
                point.is_locked = True
        
        self.current_route = route_id
        return True
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "station_id": self.station_id,
            "connected_tracks": self.connected_tracks,
            "current_route": self.current_route,
            "points": [p.to_dict() for p in self.points],
            "route_options": [r.to_dict() for r in self.route_options],
            "interlocking_table": [i.to_dict() for i in self.interlocking_table]
        }
