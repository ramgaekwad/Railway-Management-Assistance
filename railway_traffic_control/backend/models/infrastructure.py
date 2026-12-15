from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from abc import ABC, abstractmethod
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


# --- Consolidated Multi-System Signaling Simulation ---

class ZoneStatus(Enum):
    """Status of a railway zone (block section)"""
    CLEAR = "CLEAR"                    # Zone is free for use
    OCCUPIED = "OCCUPIED"              # Zone is occupied by a train
    INCOMPATIBLE = "INCOMPATIBLE"      # Zone is incompatible (route conflict)
    RESERVED = "RESERVED"              # Zone is reserved for a train


class SignalAspect(Enum):
    """Common signal aspects"""
    # French BAL/BAPR aspects
    VL = "VL"           # Voie Libre (Proceed)
    A = "A"             # Avertissement (Warning)
    S = "S"             # SÃ©maphore (Stop)
    C = "C"             # CarrÃ© (Absolute Stop)
    CV = "CV"           # CarrÃ© Violet (Shunting Stop)
    M = "M"             # Manoeuvre (Shunting Proceed)
    RR = "RR"           # Rappel Ralentissement (Speed Reminder)
    R = "R"             # Ralentissement (Slow)
    
    # TVM aspects (speed codes)
    TVM_000 = "000"     # Stop
    TVM_030 = "030"     # 30 km/h
    TVM_080 = "080"     # 80 km/h
    TVM_130 = "130"     # 130 km/h
    TVM_160 = "160"     # 160 km/h
    TVM_170 = "170"     # 170 km/h (TVM430)
    TVM_200 = "200"     # 200 km/h (TVM430)
    TVM_220 = "220"     # 220 km/h (TVM430)
    TVM_270 = "270"     # 270 km/h (TVM300)
    TVM_300 = "300"     # 300 km/h (TVM300)
    TVM_320 = "320"     # 320 km/h (TVM430)
    
    # ETCS aspects
    ETCS_FS = "FS"      # Full Supervision
    ETCS_OS = "OS"      # On Sight
    ETCS_SR = "SR"      # Staff Responsible
    ETCS_SH = "SH"      # Shunting
    ETCS_TR = "TR"      # Trip


@dataclass
class SignalState:
    """Complete signal state"""
    aspect: SignalAspect
    speed_limit: Optional[float] = None  # m/s, if aspect implies speed limit
    next_signal_distance: Optional[float] = None  # meters to next signal
    additional_info: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "aspect": self.aspect.value,
            "speed_limit": self.speed_limit,
            "next_signal_distance": self.next_signal_distance,
            "additional_info": self.additional_info
        }


@dataclass
class LogicalSignal:
    """Logical signal configuration"""
    id: str
    signaling_system: str  # BAL, BAPR, TVM300, TVM430, ETCS
    settings: Dict = field(default_factory=dict)
    default_parameters: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "signaling_system": self.signaling_system,
            "settings": self.settings,
            "default_parameters": self.default_parameters
        }


@dataclass
class PhysicalSignal:
    """Physical signal on track"""
    id: str
    name: Optional[str] = None
    track_id: str = ""
    position: float = 0.0  # meters from track start
    direction: str = "forward"
    logical_signals: List[LogicalSignal] = field(default_factory=list)
    sight_distance: float = 400.0  # meters
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "track_id": self.track_id,
            "position": self.position,
            "direction": self.direction,
            "logical_signals": [ls.to_dict() for ls in self.logical_signals],
            "sight_distance": self.sight_distance
        }


@dataclass
class Block:
    """Signaling block (space between signals)"""
    id: str
    entry_signal_id: str
    exit_signal_id: Optional[str] = None
    length: float = 0.0  # meters
    signaling_system: str = "BAL"
    zones: List[str] = field(default_factory=list)  # Zone IDs
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "entry_signal_id": self.entry_signal_id,
            "exit_signal_id": self.exit_signal_id,
            "length": self.length,
            "signaling_system": self.signaling_system,
            "zones": self.zones
        }


@dataclass
class Route:
    """Interlocking route"""
    id: str
    name: str
    entry_signal_id: str
    exit_signal_id: str
    entry_direction: str = "forward"
    zones: List[str] = field(default_factory=list)
    switches: Dict[str, str] = field(default_factory=dict)  # switch_id -> position
    release_detectors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "entry_signal_id": self.entry_signal_id,
            "exit_signal_id": self.exit_signal_id,
            "entry_direction": self.entry_direction,
            "zones": self.zones,
            "switches": self.switches,
            "release_detectors": self.release_detectors
        }


class SignalingSystemDriver(ABC):
    """
    Abstract base class for signaling system drivers.
    Each signaling system (BAL, TVM, ETCS) has its own driver.
    """
    
    @abstractmethod
    def get_system_name(self) -> str:
        """Get the name of this signaling system"""
        pass
    
    @abstractmethod
    def evaluate_signal(self, 
                       signal: LogicalSignal,
                       zone_states: Dict[str, ZoneStatus],
                       next_signal_state: Optional[SignalState] = None) -> SignalState:
        """
        Evaluate the state of a signal given zone states and next signal.
        """
        pass
    
    @abstractmethod
    def get_speed_for_aspect(self, aspect: SignalAspect) -> Optional[float]:
        """Get the speed limit (m/s) for a given aspect, or None if no limit"""
        pass


class BALDriver(SignalingSystemDriver):
    """
    French BAL (Block Automatique Lumineux) signaling system driver.
    
    BAL is the standard French automatic block signaling system.
    - Signals protect block sections
    - 3 or 4 aspect system (C, S, A, VL)
    """
    
    def get_system_name(self) -> str:
        return "BAL"
    
    def evaluate_signal(self,
                       signal: LogicalSignal,
                       zone_states: Dict[str, ZoneStatus],
                       next_signal_state: Optional[SignalState] = None) -> SignalState:
        """
        Evaluate BAL signal state.
        
        Logic:
        - If any zone ahead is INCOMPATIBLE: C (CarrÃ©)
        - If immediate zone is OCCUPIED: S (SÃ©maphore)
        - If next signal shows S or C: A (Avertissement)
        - Otherwise: VL (Voie Libre)
        """
        # Check for incompatible zones (route conflicts)
        for zone_id, status in zone_states.items():
            if status == ZoneStatus.INCOMPATIBLE:
                return SignalState(aspect=SignalAspect.C)
        
        # Check immediate zone occupation
        if zone_states:
            first_zone = list(zone_states.values())[0]
            if first_zone == ZoneStatus.OCCUPIED:
                return SignalState(aspect=SignalAspect.S)
        
        # Check next signal state
        if next_signal_state:
            if next_signal_state.aspect in [SignalAspect.S, SignalAspect.C]:
                return SignalState(
                    aspect=SignalAspect.A,
                    next_signal_distance=next_signal_state.next_signal_distance
                )
        
        # All clear
        return SignalState(aspect=SignalAspect.VL)
    
    def get_speed_for_aspect(self, aspect: SignalAspect) -> Optional[float]:
        """BAL doesn't impose direct speed limits, except for slow aspects"""
        speed_limits = {
            SignalAspect.R: 30 / 3.6,    # 30 km/h
            SignalAspect.RR: 60 / 3.6,   # 60 km/h
        }
        return speed_limits.get(aspect)


class BAPRDriver(SignalingSystemDriver):
    """
    French BAPR (Block Automatique Ã  PermissivitÃ© Restreinte) driver.
    
    BAPR is used on lines with lower traffic density.
    Similar to BAL but with some differences in permissive aspects.
    """
    
    def get_system_name(self) -> str:
        return "BAPR"
    
    def evaluate_signal(self,
                       signal: LogicalSignal,
                       zone_states: Dict[str, ZoneStatus],
                       next_signal_state: Optional[SignalState] = None) -> SignalState:
        """
        Evaluate BAPR signal state.
        Similar to BAL but with restricted permissive operation.
        """
        # Check for incompatible zones
        for zone_id, status in zone_states.items():
            if status == ZoneStatus.INCOMPATIBLE:
                return SignalState(aspect=SignalAspect.C)
        
        # Check immediate zone
        if zone_states:
            first_zone = list(zone_states.values())[0]
            if first_zone == ZoneStatus.OCCUPIED:
                return SignalState(aspect=SignalAspect.S)
        
        # Check next signal
        if next_signal_state:
            if next_signal_state.aspect in [SignalAspect.S, SignalAspect.C]:
                return SignalState(
                    aspect=SignalAspect.A,
                    next_signal_distance=next_signal_state.next_signal_distance
                )
        
        return SignalState(aspect=SignalAspect.VL)
    
    def get_speed_for_aspect(self, aspect: SignalAspect) -> Optional[float]:
        speed_limits = {
            SignalAspect.R: 30 / 3.6,
            SignalAspect.RR: 60 / 3.6,
        }
        return speed_limits.get(aspect)


class TVM300Driver(SignalingSystemDriver):
    """
    TVM300 (Transmission Voie-Machine 300) driver.
    
    TVM is the French cab signaling system for high-speed lines.
    TVM300 supports speeds up to 300 km/h.
    """
    
    SPEED_CODES = [0, 80, 130, 160, 200, 220, 270, 300]  # km/h
    
    def get_system_name(self) -> str:
        return "TVM300"
    
    def evaluate_signal(self,
                       signal: LogicalSignal,
                       zone_states: Dict[str, ZoneStatus],
                       next_signal_state: Optional[SignalState] = None) -> SignalState:
        """
        Evaluate TVM300 signal state (cab signal).
        
        TVM displays the maximum speed allowed, based on:
        - Track speed limits
        - Zone occupation ahead
        - Distance to next restriction
        """
        # Check for occupied/incompatible zones
        zones_clear = sum(1 for s in zone_states.values() if s == ZoneStatus.CLEAR)
        total_zones = len(zone_states)
        
        if any(s == ZoneStatus.INCOMPATIBLE for s in zone_states.values()):
            return SignalState(
                aspect=SignalAspect.TVM_000,
                speed_limit=0
            )
        
        if any(s == ZoneStatus.OCCUPIED for s in zone_states.values()):
            return SignalState(
                aspect=SignalAspect.TVM_000,
                speed_limit=0
            )
        
        # Calculate speed based on clear zones ahead
        if zones_clear >= 4:
            return SignalState(aspect=SignalAspect.TVM_300, speed_limit=300/3.6)
        elif zones_clear >= 3:
            return SignalState(aspect=SignalAspect.TVM_270, speed_limit=270/3.6)
        elif zones_clear >= 2:
            return SignalState(aspect=SignalAspect.TVM_160, speed_limit=160/3.6)
        elif zones_clear >= 1:
            return SignalState(aspect=SignalAspect.TVM_080, speed_limit=80/3.6)
        else:
            return SignalState(aspect=SignalAspect.TVM_000, speed_limit=0)
    
    def get_speed_for_aspect(self, aspect: SignalAspect) -> Optional[float]:
        speed_map = {
            SignalAspect.TVM_000: 0,
            SignalAspect.TVM_030: 30 / 3.6,
            SignalAspect.TVM_080: 80 / 3.6,
            SignalAspect.TVM_130: 130 / 3.6,
            SignalAspect.TVM_160: 160 / 3.6,
            SignalAspect.TVM_200: 200 / 3.6,
            SignalAspect.TVM_220: 220 / 3.6,
            SignalAspect.TVM_270: 270 / 3.6,
            SignalAspect.TVM_300: 300 / 3.6,
        }
        return speed_map.get(aspect)


class TVM430Driver(TVM300Driver):
    """
    TVM430 (Transmission Voie-Machine 430) driver.
    
    Enhanced version of TVM300 supporting speeds up to 320 km/h.
    """
    
    SPEED_CODES = [0, 80, 130, 160, 170, 200, 220, 270, 300, 320]  # km/h
    
    def get_system_name(self) -> str:
        return "TVM430"
    
    def evaluate_signal(self,
                       signal: LogicalSignal,
                       zone_states: Dict[str, ZoneStatus],
                       next_signal_state: Optional[SignalState] = None) -> SignalState:
        """Evaluate TVM430 signal state"""
        # Similar to TVM300 but with higher max speed
        zones_clear = sum(1 for s in zone_states.values() if s == ZoneStatus.CLEAR)
        
        if any(s in [ZoneStatus.INCOMPATIBLE, ZoneStatus.OCCUPIED] for s in zone_states.values()):
            return SignalState(aspect=SignalAspect.TVM_000, speed_limit=0)
        
        if zones_clear >= 5:
            return SignalState(aspect=SignalAspect.TVM_320, speed_limit=320/3.6)
        elif zones_clear >= 4:
            return SignalState(aspect=SignalAspect.TVM_300, speed_limit=300/3.6)
        elif zones_clear >= 3:
            return SignalState(aspect=SignalAspect.TVM_220, speed_limit=220/3.6)
        elif zones_clear >= 2:
            return SignalState(aspect=SignalAspect.TVM_160, speed_limit=160/3.6)
        elif zones_clear >= 1:
            return SignalState(aspect=SignalAspect.TVM_080, speed_limit=80/3.6)
        else:
            return SignalState(aspect=SignalAspect.TVM_000, speed_limit=0)
    
    def get_speed_for_aspect(self, aspect: SignalAspect) -> Optional[float]:
        speed_map = super().get_speed_for_aspect(aspect)
        if aspect == SignalAspect.TVM_320:
            return 320 / 3.6
        return speed_map


class ETCSDriver(SignalingSystemDriver):
    """
    ETCS (European Train Control System) Level 2 driver.
    
    ETCS provides continuous supervision with movement authorities.
    """
    
    def get_system_name(self) -> str:
        return "ETCS_LEVEL2"
    
    def evaluate_signal(self,
                       signal: LogicalSignal,
                       zone_states: Dict[str, ZoneStatus],
                       next_signal_state: Optional[SignalState] = None) -> SignalState:
        """
        Evaluate ETCS signal state.
        
        ETCS provides movement authority (MA) rather than aspects.
        """
        # Check for route availability
        all_clear = all(s == ZoneStatus.CLEAR for s in zone_states.values())
        
        if not zone_states:
            return SignalState(aspect=SignalAspect.ETCS_FS)
        
        if all_clear:
            return SignalState(
                aspect=SignalAspect.ETCS_FS,
                additional_info={"ma_length": len(zone_states) * 1000}  # Simplified
            )
        elif any(s == ZoneStatus.INCOMPATIBLE for s in zone_states.values()):
            return SignalState(aspect=SignalAspect.ETCS_TR)
        else:
            return SignalState(aspect=SignalAspect.ETCS_OS, speed_limit=40/3.6)
    
    def get_speed_for_aspect(self, aspect: SignalAspect) -> Optional[float]:
        speed_map = {
            SignalAspect.ETCS_OS: 40 / 3.6,  # On Sight
            SignalAspect.ETCS_SR: 40 / 3.6,  # Staff Responsible
            SignalAspect.ETCS_SH: 30 / 3.6,  # Shunting
            SignalAspect.ETCS_TR: 0,         # Trip
        }
        return speed_map.get(aspect)


class SignalingSimulator:
    """
    Main signaling simulation coordinator.
    
    Manages multiple signaling system drivers and evaluates
    signal states across the infrastructure.
    """
    
    def __init__(self):
        self.drivers: Dict[str, SignalingSystemDriver] = {}
        self.signals: Dict[str, PhysicalSignal] = {}
        self.blocks: Dict[str, Block] = {}
        self.routes: Dict[str, Route] = {}
        self.zone_states: Dict[str, ZoneStatus] = {}
        
        # Register default drivers
        self.register_driver(BALDriver())
        self.register_driver(BAPRDriver())
        self.register_driver(TVM300Driver())
        self.register_driver(TVM430Driver())
        self.register_driver(ETCSDriver())
    
    def register_driver(self, driver: SignalingSystemDriver):
        """Register a signaling system driver"""
        self.drivers[driver.get_system_name()] = driver
    
    def add_signal(self, signal: PhysicalSignal):
        """Add a physical signal to the infrastructure"""
        self.signals[signal.id] = signal
    
    def add_block(self, block: Block):
        """Add a signaling block"""
        self.blocks[block.id] = block
        # Initialize zone states
        for zone_id in block.zones:
            if zone_id not in self.zone_states:
                self.zone_states[zone_id] = ZoneStatus.CLEAR
    
    def add_route(self, route: Route):
        """Add an interlocking route"""
        self.routes[route.id] = route
    
    def set_zone_status(self, zone_id: str, status: ZoneStatus):
        """Set the status of a zone"""
        self.zone_states[zone_id] = status
    
    def set_zone_occupied(self, zone_id: str, occupied: bool):
        """Set zone occupation status"""
        if occupied:
            self.zone_states[zone_id] = ZoneStatus.OCCUPIED
        else:
            self.zone_states[zone_id] = ZoneStatus.CLEAR
    
    def evaluate_all_signals(self) -> Dict[str, SignalState]:
        """Evaluate the state of all signals"""
        results = {}
        
        for signal_id, signal in self.signals.items():
            for logical_signal in signal.logical_signals:
                driver = self.drivers.get(logical_signal.signaling_system)
                if driver:
                    # Get zones ahead of this signal
                    zones_ahead = self._get_zones_ahead(signal_id)
                    zone_states = {z: self.zone_states.get(z, ZoneStatus.CLEAR) for z in zones_ahead}
                    
                    # Get next signal state (simplified - would need proper topology)
                    next_signal_state = None
                    
                    state = driver.evaluate_signal(logical_signal, zone_states, next_signal_state)
                    results[signal_id] = state
        
        return results
    
    def evaluate_signal(self, signal_id: str) -> Optional[SignalState]:
        """Evaluate the state of a specific signal"""
        signal = self.signals.get(signal_id)
        if not signal or not signal.logical_signals:
            return None
        
        logical_signal = signal.logical_signals[0]
        driver = self.drivers.get(logical_signal.signaling_system)
        if not driver:
            return None
        
        zones_ahead = self._get_zones_ahead(signal_id)
        zone_states = {z: self.zone_states.get(z, ZoneStatus.CLEAR) for z in zones_ahead}
        
        return driver.evaluate_signal(logical_signal, zone_states)
    
    def _get_zones_ahead(self, signal_id: str, count: int = 4) -> List[str]:
        """Get zone IDs ahead of a signal"""
        zones = []
        
        # Find blocks that start with this signal
        for block in self.blocks.values():
            if block.entry_signal_id == signal_id:
                zones.extend(block.zones)
        
        return zones[:count]
    
    def get_speed_limit_at_signal(self, signal_id: str) -> Optional[float]:
        """Get the speed limit imposed by a signal"""
        state = self.evaluate_signal(signal_id)
        if state:
            return state.speed_limit
        return None
    
    def can_route_be_set(self, route_id: str) -> Tuple[bool, List[str]]:
        """Check if a route can be set (no conflicts)"""
        route = self.routes.get(route_id)
        if not route:
            return False, ["Route not found"]
        
        conflicts = []
        
        # Check zone availability
        for zone_id in route.zones:
            status = self.zone_states.get(zone_id, ZoneStatus.CLEAR)
            if status != ZoneStatus.CLEAR:
                conflicts.append(f"Zone {zone_id} is {status.value}")
        
        # Check switch positions (simplified)
        # In real implementation, would check actual switch states
        
        return len(conflicts) == 0, conflicts
    
    def to_dict(self) -> Dict:
        """Serialize simulator state"""
        return {
            "signals": {k: v.to_dict() for k, v in self.signals.items()},
            "blocks": {k: v.to_dict() for k, v in self.blocks.items()},
            "routes": {k: v.to_dict() for k, v in self.routes.items()},
            "zone_states": {k: v.value for k, v in self.zone_states.items()},
            "available_systems": list(self.drivers.keys())
        }


# Factory function to create signals
def create_bal_signal(signal_id: str, track_id: str, position: float, 
                     direction: str = "forward") -> PhysicalSignal:
    """Create a BAL signal"""
    return PhysicalSignal(
        id=signal_id,
        track_id=track_id,
        position=position,
        direction=direction,
        logical_signals=[
            LogicalSignal(id=f"{signal_id}_bal", signaling_system="BAL")
        ]
    )


def create_tvm_signal(signal_id: str, track_id: str, position: float,
                     tvm_version: str = "TVM300") -> PhysicalSignal:
    """Create a TVM cab signal marker"""
    return PhysicalSignal(
        id=signal_id,
        track_id=track_id,
        position=position,
        logical_signals=[
            LogicalSignal(id=f"{signal_id}_tvm", signaling_system=tvm_version)
        ]
    )
