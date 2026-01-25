"""
Signaling System Module - Inspired by OSRD
https://github.com/OpenRailAssociation/osrd

This module provides signaling system simulation including:
- French signaling systems (BAL, BAPR, TVM300, TVM430)
- ETCS/ERTMS Level 1 and 2
- Block-based signal state calculation
- Zone status tracking
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from enum import Enum
from abc import ABC, abstractmethod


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
    S = "S"             # Sémaphore (Stop)
    C = "C"             # Carré (Absolute Stop)
    CV = "CV"           # Carré Violet (Shunting Stop)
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
        - If any zone ahead is INCOMPATIBLE: C (Carré)
        - If immediate zone is OCCUPIED: S (Sémaphore)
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
    French BAPR (Block Automatique à Permissivité Restreinte) driver.
    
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
