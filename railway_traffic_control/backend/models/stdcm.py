"""
STDCM (Short-Term Dynamic Capacity Management) Module - Inspired by OSRD
https://github.com/OpenRailAssociation/osrd

This module provides functionality for finding available train slots in
an existing timetable (Short-Term Dynamic Capacity Management).

STDCM Features:
- Find conflict-free train paths
- Calculate departure delays to avoid conflicts
- Temporary speed limit handling
- Work schedule consideration
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Set
from datetime import datetime, timedelta
from enum import Enum

from .rolling_stock import RollingStock, ComfortLevel
from .pathfinding import (
    Pathfinder, InfrastructureGraph, PathfindingResult, PathfindingStatus,
    PathSegment, ConflictDetector, RouteRequirement, ConflictInfo
)
from .simulation import (
    TrainSimulator, SimulationResult, MarginValue, MarginType,
    SimulationScheduleItem, ReceptionSignal
)


class STDCMStatus(Enum):
    """Status of STDCM search"""
    SUCCESS = "success"
    NO_PATH_FOUND = "no_path_found"
    NO_SLOT_FOUND = "no_slot_found"
    TIMEOUT = "timeout"
    INVALID_REQUEST = "invalid_request"


@dataclass
class STDCMPathItem:
    """Path item for STDCM request"""
    location_id: str           # Station/operational point ID
    stop_duration: Optional[float] = None  # seconds, None = don't stop
    arrival_time: Optional[datetime] = None  # Requested arrival time
    arrival_tolerance_before: float = 0.0   # seconds
    arrival_tolerance_after: float = 0.0    # seconds
    
    def to_dict(self) -> Dict:
        return {
            "location_id": self.location_id,
            "stop_duration": self.stop_duration,
            "arrival_time": self.arrival_time.isoformat() if self.arrival_time else None,
            "arrival_tolerance_before": self.arrival_tolerance_before,
            "arrival_tolerance_after": self.arrival_tolerance_after
        }


@dataclass
class TemporarySpeedLimit:
    """Temporary speed limit on track"""
    track_id: str
    start_position: float   # meters
    end_position: float     # meters
    speed_limit: float      # m/s
    valid_from: datetime
    valid_until: datetime
    
    def is_active(self, at_time: datetime) -> bool:
        """Check if speed limit is active at given time"""
        return self.valid_from <= at_time <= self.valid_until
    
    def to_dict(self) -> Dict:
        return {
            "track_id": self.track_id,
            "start_position": self.start_position,
            "end_position": self.end_position,
            "speed_limit": self.speed_limit,
            "valid_from": self.valid_from.isoformat(),
            "valid_until": self.valid_until.isoformat()
        }


@dataclass
class WorkSchedule:
    """Work schedule blocking track"""
    id: str
    track_id: str
    start_position: float
    end_position: float
    start_time: datetime
    end_time: datetime
    work_type: str  # maintenance, construction, etc.
    
    def blocks_time(self, at_time: datetime) -> bool:
        """Check if work blocks track at given time"""
        return self.start_time <= at_time <= self.end_time
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "track_id": self.track_id,
            "start_position": self.start_position,
            "end_position": self.end_position,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "work_type": self.work_type
        }


@dataclass
class STDCMRequest:
    """Request for STDCM calculation"""
    rolling_stock: RollingStock
    path_items: List[STDCMPathItem]
    start_time: datetime
    maximum_departure_delay: timedelta = timedelta(hours=2)
    maximum_run_time: timedelta = timedelta(hours=24)
    time_gap_before: float = 35.0   # seconds - gap before train
    time_gap_after: float = 35.0    # seconds - gap after train
    comfort: ComfortLevel = ComfortLevel.STANDARD
    margin: Optional[MarginValue] = None
    speed_limit_tag: Optional[str] = None
    temporary_speed_limits: List[TemporarySpeedLimit] = field(default_factory=list)
    work_schedules: List[WorkSchedule] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "rolling_stock_id": self.rolling_stock.id,
            "path_items": [p.to_dict() for p in self.path_items],
            "start_time": self.start_time.isoformat(),
            "maximum_departure_delay": self.maximum_departure_delay.total_seconds(),
            "maximum_run_time": self.maximum_run_time.total_seconds(),
            "time_gap_before": self.time_gap_before,
            "time_gap_after": self.time_gap_after,
            "comfort": self.comfort.value,
            "margin": self.margin.to_dict() if self.margin else None,
            "speed_limit_tag": self.speed_limit_tag,
            "temporary_speed_limits": [t.to_dict() for t in self.temporary_speed_limits],
            "work_schedules": [w.to_dict() for w in self.work_schedules]
        }


@dataclass
class STDCMConflict:
    """Conflict found during STDCM search"""
    conflict_type: str   # spacing, routing, work_schedule
    train_id: Optional[str] = None
    zone_id: Optional[str] = None
    time_start: datetime = None
    time_end: datetime = None
    description: str = ""
    
    def to_dict(self) -> Dict:
        return {
            "conflict_type": self.conflict_type,
            "train_id": self.train_id,
            "zone_id": self.zone_id,
            "time_start": self.time_start.isoformat() if self.time_start else None,
            "time_end": self.time_end.isoformat() if self.time_end else None,
            "description": self.description
        }


@dataclass
class STDCMResult:
    """Result of STDCM calculation"""
    status: STDCMStatus
    departure_time: Optional[datetime] = None
    arrival_time: Optional[datetime] = None
    path: List[PathSegment] = field(default_factory=list)
    simulation: Optional[SimulationResult] = None
    conflicts: List[STDCMConflict] = field(default_factory=list)
    total_distance: float = 0.0
    total_time: float = 0.0  # seconds
    delay_from_requested: float = 0.0  # seconds
    
    def to_dict(self) -> Dict:
        return {
            "status": self.status.value,
            "departure_time": self.departure_time.isoformat() if self.departure_time else None,
            "arrival_time": self.arrival_time.isoformat() if self.arrival_time else None,
            "path": [p.to_dict() for p in self.path],
            "simulation": self.simulation.to_dict() if self.simulation else None,
            "conflicts": [c.to_dict() for c in self.conflicts],
            "total_distance": self.total_distance,
            "total_time": self.total_time,
            "delay_from_requested": self.delay_from_requested
        }


class STDCMCalculator:
    """
    STDCM (Short-Term Dynamic Capacity Management) Calculator.
    
    Finds conflict-free train paths in an existing timetable.
    This is the core feature for adding trains to a busy network.
    """
    
    def __init__(self, 
                 graph: InfrastructureGraph,
                 conflict_detector: ConflictDetector):
        """
        Initialize STDCM calculator.
        
        Args:
            graph: Infrastructure graph for pathfinding
            conflict_detector: Conflict detector with existing train requirements
        """
        self.graph = graph
        self.pathfinder = Pathfinder(graph)
        self.conflict_detector = conflict_detector
        self.simulator = TrainSimulator()
        self.time_step = 5.0  # minutes
    
    def calculate(self, request: STDCMRequest) -> STDCMResult:
        """
        Calculate STDCM - find a conflict-free slot for a new train.
        
        The algorithm:
        1. Find a path from origin to destination
        2. Simulate the train on this path
        3. Generate route requirements from simulation
        4. Check for conflicts with existing trains
        5. If conflicts, try delaying departure
        6. Repeat until success or timeout
        """
        # Validate request
        if len(request.path_items) < 2:
            return STDCMResult(
                status=STDCMStatus.INVALID_REQUEST,
                conflicts=[STDCMConflict(
                    conflict_type="validation",
                    description="At least 2 path items required"
                )]
            )
        
        origin = request.path_items[0].location_id
        destination = request.path_items[-1].location_id
        
        # Find path
        path_result = self.pathfinder.find_path(
            origin, destination, request.rolling_stock
        )
        
        if path_result.status != PathfindingStatus.SUCCESS:
            return STDCMResult(
                status=STDCMStatus.NO_PATH_FOUND,
                conflicts=[STDCMConflict(
                    conflict_type="pathfinding",
                    description=f"No path found: {path_result.constraint_violations}"
                )]
            )
        
        # Try different departure times
        current_delay = timedelta(0)
        max_delay = request.maximum_departure_delay
        
        while current_delay <= max_delay:
            departure_time = request.start_time + current_delay
            
            # Check work schedules
            work_conflicts = self._check_work_schedules(
                path_result.path, departure_time, request
            )
            
            if work_conflicts:
                current_delay += timedelta(minutes=self.time_step)
                continue
            
            # Simulate train
            schedule_items = self._build_schedule_items(request.path_items)
            
            simulation = self.simulator.simulate(
                path=path_result.path,
                rolling_stock=request.rolling_stock,
                schedule=schedule_items,
                initial_speed=0.0,
                comfort=request.comfort
            )
            
            # Generate route requirements
            requirements = self._generate_requirements(
                path_result.path,
                simulation,
                departure_time,
                request.rolling_stock.length,
                request.time_gap_before,
                request.time_gap_after
            )
            
            # Check for conflicts
            conflicts = self._check_conflicts(requirements)
            
            if not conflicts:
                # Success! Calculate arrival time
                run_time = simulation.final.times[-1] if simulation.final.times else 0
                arrival_time = departure_time + timedelta(seconds=run_time)
                
                return STDCMResult(
                    status=STDCMStatus.SUCCESS,
                    departure_time=departure_time,
                    arrival_time=arrival_time,
                    path=path_result.path,
                    simulation=simulation,
                    total_distance=path_result.total_distance,
                    total_time=run_time,
                    delay_from_requested=current_delay.total_seconds()
                )
            
            # Try next time slot
            current_delay += timedelta(minutes=self.time_step)
        
        # No slot found
        return STDCMResult(
            status=STDCMStatus.NO_SLOT_FOUND,
            path=path_result.path,
            conflicts=[STDCMConflict(
                conflict_type="capacity",
                description=f"No conflict-free slot found within {max_delay}"
            )]
        )
    
    def _check_work_schedules(self, 
                              path: List[PathSegment],
                              departure_time: datetime,
                              request: STDCMRequest) -> List[STDCMConflict]:
        """Check if path is blocked by work schedules"""
        conflicts = []
        
        for segment in path:
            for work in request.work_schedules:
                if segment.track_id != work.track_id:
                    continue
                
                # Check if work schedule overlaps with estimated passage time
                # (simplified - would need proper time calculation)
                if work.blocks_time(departure_time):
                    conflicts.append(STDCMConflict(
                        conflict_type="work_schedule",
                        description=f"Track {work.track_id} blocked by {work.work_type}"
                    ))
        
        return conflicts
    
    def _build_schedule_items(self, 
                             path_items: List[STDCMPathItem]) -> List[SimulationScheduleItem]:
        """Convert STDCM path items to simulation schedule items"""
        items = []
        position = 0.0  # Would need proper position calculation
        
        for path_item in path_items:
            if path_item.stop_duration:
                items.append(SimulationScheduleItem(
                    position=position,
                    stop_duration=path_item.stop_duration,
                    reception_signal=ReceptionSignal.OPEN
                ))
            position += 10000  # Placeholder - would calculate from graph
        
        return items
    
    def _generate_requirements(self,
                               path: List[PathSegment],
                               simulation: SimulationResult,
                               departure_time: datetime,
                               train_length: float,
                               gap_before: float,
                               gap_after: float) -> List[RouteRequirement]:
        """Generate route requirements from simulation for conflict detection"""
        requirements = []
        
        for segment in path:
            for block_id in segment.block_section_ids:
                # Find when train enters and exits this block
                # (simplified - would use zone_updates from simulation)
                entry_time = departure_time  # Placeholder
                exit_time = entry_time + timedelta(minutes=5)  # Placeholder
                
                # Add time gaps
                begin_time = entry_time - timedelta(seconds=gap_before)
                end_time = exit_time + timedelta(seconds=gap_after)
                
                requirements.append(RouteRequirement(
                    route_id=f"route_{segment.track_id}",
                    zone_id=block_id,
                    entry_detector="",
                    exit_detector="",
                    begin_time=begin_time,
                    end_time=end_time
                ))
        
        return requirements
    
    def _check_conflicts(self, 
                        requirements: List[RouteRequirement]) -> List[ConflictInfo]:
        """Check requirements against existing trains"""
        # Add temporary requirements to detector
        temp_train_id = "__stdcm_temp__"
        self.conflict_detector.add_train_requirements(temp_train_id, requirements)
        
        # Check for conflicts
        conflicts = self.conflict_detector.detect_conflicts()
        
        # Remove temporary requirements
        self.conflict_detector.train_requirements.pop(temp_train_id, None)
        
        # Filter to only conflicts involving the temp train
        return [c for c in conflicts if temp_train_id in c.train_ids]


class TimetableManager:
    """
    Manages timetable with STDCM support.
    
    Provides high-level interface for:
    - Adding trains to timetable
    - Finding available slots (STDCM)
    - Conflict detection and resolution
    """
    
    def __init__(self, graph: InfrastructureGraph):
        self.graph = graph
        self.conflict_detector = ConflictDetector()
        self.stdcm = STDCMCalculator(graph, self.conflict_detector)
        self.train_schedules: Dict[str, Dict] = {}
    
    def add_train_schedule(self, train_id: str, 
                          requirements: List[RouteRequirement],
                          schedule_data: Dict = None):
        """Add a train schedule to the timetable"""
        self.conflict_detector.add_train_requirements(train_id, requirements)
        self.train_schedules[train_id] = schedule_data or {}
    
    def remove_train_schedule(self, train_id: str):
        """Remove a train from the timetable"""
        self.conflict_detector.train_requirements.pop(train_id, None)
        self.train_schedules.pop(train_id, None)
    
    def find_slot(self, request: STDCMRequest) -> STDCMResult:
        """Find an available slot for a new train (STDCM)"""
        return self.stdcm.calculate(request)
    
    def get_conflicts(self, train_ids: List[str] = None) -> List[ConflictInfo]:
        """Get conflicts between specified trains"""
        return self.conflict_detector.detect_conflicts(train_ids)
    
    def get_all_schedules(self) -> Dict[str, Dict]:
        """Get all train schedules"""
        return self.train_schedules.copy()
    
    def get_capacity_usage(self, 
                          time_range: Tuple[datetime, datetime],
                          zone_ids: List[str] = None) -> Dict[str, float]:
        """
        Calculate capacity usage for zones in time range.
        
        Returns dict of zone_id -> usage percentage (0-100)
        """
        usage = {}
        time_span = (time_range[1] - time_range[0]).total_seconds()
        
        for train_id, requirements in self.conflict_detector.train_requirements.items():
            for req in requirements:
                if zone_ids and req.zone_id not in zone_ids:
                    continue
                
                # Check if requirement overlaps time range
                if req.end_time < time_range[0] or req.begin_time > time_range[1]:
                    continue
                
                # Calculate overlap
                overlap_start = max(req.begin_time, time_range[0])
                overlap_end = min(req.end_time, time_range[1])
                overlap_seconds = (overlap_end - overlap_start).total_seconds()
                
                if req.zone_id not in usage:
                    usage[req.zone_id] = 0.0
                
                usage[req.zone_id] += (overlap_seconds / time_span) * 100
        
        return usage


# Convenience function to create STDCM request
def create_stdcm_request(
    rolling_stock: RollingStock,
    origin: str,
    destination: str,
    start_time: datetime,
    via_points: List[str] = None,
    stop_durations: Dict[str, float] = None,
    margin_percentage: float = 5.0
) -> STDCMRequest:
    """
    Create an STDCM request with sensible defaults.
    
    Args:
        rolling_stock: Train rolling stock
        origin: Origin station ID
        destination: Destination station ID
        start_time: Desired departure time
        via_points: Intermediate station IDs
        stop_durations: Dict of station_id -> stop duration in seconds
        margin_percentage: Margin as percentage of running time
    """
    path_items = [STDCMPathItem(location_id=origin)]
    
    if via_points:
        for via in via_points:
            duration = (stop_durations or {}).get(via, 60.0)
            path_items.append(STDCMPathItem(
                location_id=via,
                stop_duration=duration
            ))
    
    path_items.append(STDCMPathItem(location_id=destination))
    
    margin = MarginValue(
        margin_type=MarginType.PERCENTAGE,
        value=margin_percentage
    )
    
    return STDCMRequest(
        rolling_stock=rolling_stock,
        path_items=path_items,
        start_time=start_time,
        margin=margin
    )
