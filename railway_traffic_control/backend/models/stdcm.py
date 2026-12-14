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

from .rolling_stock import RollingStock, ComfortLevel, build_default_rolling_stock_catalog, reconcile_rolling_stock_for_train
from .pathfinding import (
    Pathfinder, InfrastructureGraph, PathfindingResult, PathfindingStatus,
    PathSegment, ConflictDetector, RouteRequirement, ConflictInfo
)
from .simulation import (
    TrainSimulator, SimulationResult, MarginValue, MarginType,
    SimulationMargins, SimulationScheduleItem, ReceptionSignal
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
        
        path_result = PathfindingResult(status=PathfindingStatus.SUCCESS)
        schedule_items = []
        for start, end in zip(request.path_items, request.path_items[1:]):
            leg = self.pathfinder.find_path(start.location_id, end.location_id, request.rolling_stock)
            if not leg.path:
                return STDCMResult(status=STDCMStatus.NO_PATH_FOUND,
                                   conflicts=[STDCMConflict(conflict_type="pathfinding",
                                                            description="No route between requested stops")])
            path_result.path.extend(leg.path)
            path_result.total_distance += leg.total_distance
            if end.stop_duration:
                schedule_items.append(SimulationScheduleItem(
                    position=path_result.total_distance, stop_duration=end.stop_duration))
        margins = SimulationMargins(values=[request.margin]) if request.margin else None

        def active_tsls(at_time: datetime) -> List[Tuple[float, float, float]]:
            tsls: List[Tuple[float, float, float]] = []
            if not request.temporary_speed_limits:
                return tsls
            seg_offset = 0.0
            for seg in path_result.path:
                for tsl in request.temporary_speed_limits:
                    if tsl.track_id == seg.track_id and tsl.is_active(at_time):
                        local_start = max(0.0, min(seg.length, tsl.start_position))
                        local_end = max(local_start, min(seg.length, tsl.end_position))
                        if local_end > local_start:
                            tsls.append((seg_offset + local_start, seg_offset + local_end, tsl.speed_limit))
                seg_offset += seg.length
            return tsls

        base_tsls = active_tsls(request.start_time)
        simulation = self.simulator.simulate(
            path=path_result.path, rolling_stock=request.rolling_stock,
            schedule=schedule_items, margins=margins, initial_speed=0.0,
            comfort=request.comfort, temporary_speed_limits=base_tsls or None)

        run_time = simulation.final.times[-1] if simulation.final.times else 0
        if run_time > request.maximum_run_time.total_seconds():
            return STDCMResult(
                status=STDCMStatus.NO_SLOT_FOUND,
                path=path_result.path,
                conflicts=[STDCMConflict(
                    conflict_type="run_time",
                    description=f"Run time {run_time:.0f}s exceeds maximum_run_time {request.maximum_run_time.total_seconds():.0f}s"
                )]
            )

        # Try different departure times
        current_delay = timedelta(0)
        max_delay = request.maximum_departure_delay
        
        while current_delay <= max_delay:
            departure_time = request.start_time + current_delay
            step_tsls = active_tsls(departure_time)
            if step_tsls != base_tsls:
                simulation = self.simulator.simulate(
                    path=path_result.path, rolling_stock=request.rolling_stock,
                    schedule=schedule_items, margins=margins, initial_speed=0.0,
                    comfort=request.comfort, temporary_speed_limits=step_tsls or None)
                base_tsls = step_tsls
                run_time = simulation.final.times[-1] if simulation.final.times else 0
                if run_time > request.maximum_run_time.total_seconds():
                    current_delay += timedelta(minutes=self.time_step)
                    continue
            
            # Check work schedules against simulated segment traversal windows
            work_conflicts = self._check_work_schedules(
                path_result.path, departure_time, request, simulation
            )
            
            if work_conflicts:
                current_delay += timedelta(minutes=self.time_step)
                continue
            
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
                              request: STDCMRequest,
                              simulation: Optional[SimulationResult] = None) -> List[STDCMConflict]:
        """Check if path is blocked by work schedules during the simulated passage window."""
        conflicts = []
        if not request.work_schedules:
            return conflicts

        # Derive per-segment entry/exit times from simulation zone_updates when available.
        events = list(simulation.zone_updates) if simulation else []
        event_idx = 0
        for segment in path:
            block_count = len(segment.block_section_ids)
            if events and block_count and event_idx + 2 * block_count <= len(events):
                seg_start_s = events[event_idx].time
                seg_end_s = events[event_idx + 2 * block_count - 1].time
                event_idx += 2 * block_count
            else:
                seg_start_s = 0.0
                seg_end_s = simulation.final.times[-1] if simulation and simulation.final.times else 0.0

            seg_entry = departure_time + timedelta(seconds=seg_start_s)
            seg_exit = departure_time + timedelta(seconds=seg_end_s)

            for work in request.work_schedules:
                if segment.track_id != work.track_id:
                    continue
                if seg_exit > work.start_time and work.end_time > seg_entry:
                    conflicts.append(STDCMConflict(
                        conflict_type="work_schedule",
                        time_start=max(seg_entry, work.start_time),
                        time_end=min(seg_exit, work.end_time),
                        description=f"Track {work.track_id} blocked by {work.work_type}"
                    ))
        
        return conflicts
    
    def _generate_requirements(self, path, simulation, departure_time, train_length,
                               gap_before, gap_after) -> List[RouteRequirement]:
        # Zone updates already account for train length, direction and dwell.
        requirements = []
        events = iter(simulation.zone_updates)
        for segment in path:
            for block_id in segment.block_section_ids:
                entry, exit_event = next(events), next(events)
                requirements.append(RouteRequirement(
                    route_id=f"route_{segment.track_id}", zone_id=block_id,
                    entry_detector="", exit_detector="",
                    begin_time=departure_time + timedelta(seconds=entry.time - gap_before),
                    end_time=departure_time + timedelta(seconds=exit_event.time + gap_after)))
        return requirements

    def _check_conflicts(self, 
                        requirements: List[RouteRequirement]) -> List[ConflictInfo]:
        """Check requirements against existing trains"""
        # Add temporary requirements to detector
        temp_train_id = "__stdcm_temp__"
        while temp_train_id in self.conflict_detector.train_requirements:
            temp_train_id += "_"
        self.conflict_detector.add_train_requirements(temp_train_id, requirements)
        
        try:
            conflicts = self.conflict_detector.detect_conflicts()
        finally:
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
    
    def sync_planned_services(self, controller, rolling_stock_catalog: Optional[Dict[str, RollingStock]] = None):
        """Project each planned or live-delayed leg onto blocks in traversal order."""
        catalog = rolling_stock_catalog or build_default_rolling_stock_catalog()
        for removed in self.train_schedules.keys() - controller.schedules.keys():
            self.remove_train_schedule(removed)
        world_now = controller.world.clock.current_time
        for train_id, schedule in controller.schedules.items():
            train = controller.trains[train_id]
            if getattr(getattr(train, "status", None), "value", None) == "arrived":
                self.remove_train_schedule(train_id)
                continue
            rs = reconcile_rolling_stock_for_train(train, catalog)
            requirements = []
            leg_start_index = getattr(train, "leg_index", 0)
            delay_offset = timedelta(minutes=max(0, getattr(train, "delay_minutes", 0)))
            carry_time = None
            for idx, (start, end) in enumerate(zip(schedule.stops, schedule.stops[1:])):
                if idx < leg_start_index:
                    continue
                edge = self.graph.edges[start.station_id][end.station_id]
                track = self.graph.tracks[edge["track_id"]]
                blocks = list(track.block_sections)
                lengths = [b.length for b in blocks]
                if not lengths:
                    continue
                lengths[-1] = track.length - sum(lengths[:-1])
                reverse = start.station_id != track.start_station_id
                if reverse:
                    blocks.reverse()
                    lengths.reverse()
                seg = PathSegment(
                    track_id=track.id,
                    block_section_ids=[b.id for b in blocks],
                    start_position=track.length if reverse else 0.0,
                    end_position=0.0 if reverse else track.length,
                    direction="reverse" if reverse else "forward",
                    max_speed=track.max_speed,
                    electrification=getattr(track, "electrification_type", None),
                    length=track.length,
                    block_lengths=lengths,
                )
                leg_sim = self.stdcm.simulator.simulate([seg], rs)
                sim_duration = timedelta(seconds=leg_sim.final.times[-1]) if leg_sim.final.times else (end.planned_arrival - start.planned_departure)
                if idx == leg_start_index and getattr(train, "current_track_id", None) == track.id:
                    dep_time = start.actual_departure or start.planned_departure
                    live_delay = max(delay_offset, (world_now - dep_time) - sim_duration * getattr(train, "progress_on_track", 0.0))
                    dep_time = dep_time + max(timedelta(0), live_delay)
                else:
                    base_dep = start.planned_departure + delay_offset
                    if carry_time is not None:
                        base_dep = max(base_dep, carry_time + timedelta(seconds=start.dwell_time))
                    elif idx == leg_start_index:
                        dwell_rem = max(0.0, getattr(train, "dwell_remaining", 0.0))
                        if world_now + timedelta(seconds=dwell_rem) > base_dep:
                            base_dep = world_now + timedelta(seconds=dwell_rem)
                    dep_time = base_dep
                carry_time = dep_time + sim_duration
                events = iter(leg_sim.zone_updates)
                end_station = controller.stations.get(end.station_id)
                is_terminal_leg = (idx + 1 == len(schedule.stops) - 1)
                tail_overhang = (
                    end_station.tail_overhang_for_train(train.length, is_terminal=is_terminal_leg)
                    if end_station else 0.0
                )
                extra_approach_hold = timedelta(0)
                if tail_overhang > 0.0 and not is_terminal_leg:
                    clearance_speed_mps = max(5.0, min(train.max_speed, track.max_speed) / 3.6 * 0.5)
                    extra_approach_hold = timedelta(seconds=max(0.0, end.dwell_time) + tail_overhang / clearance_speed_mps)
                for b_idx, block in enumerate(blocks):
                    entry_ev, exit_ev = next(events), next(events)
                    exit_dt = dep_time + timedelta(seconds=exit_ev.time)
                    if b_idx == len(blocks) - 1 and extra_approach_hold > timedelta(0):
                        exit_dt = exit_dt + extra_approach_hold
                    requirements.append(RouteRequirement(
                        track.id,
                        block.id,
                        "",
                        "",
                        dep_time + timedelta(seconds=entry_ev.time),
                        exit_dt,
                    ))
            self.add_train_schedule(train_id, requirements, schedule.to_dict())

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
        start, end = time_range
        if end <= start:
            raise ValueError("End must follow start")
        intervals = {}
        for requirements in self.conflict_detector.train_requirements.values():
            for req in requirements:
                if zone_ids and req.zone_id not in zone_ids:
                    continue
                left, right = max(start, req.begin_time), min(end, req.end_time)
                if left < right:
                    intervals.setdefault(req.zone_id, []).append((left, right))
        for zone, ranges in intervals.items():
            covered = timedelta()
            cursor = start
            for left, right in sorted(ranges):
                if right > cursor:
                    covered += right - max(cursor, left)
                    cursor = right
            usage[zone] = 100 * (covered / (end - start))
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
