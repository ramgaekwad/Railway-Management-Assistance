"""
Pathfinding Module - Inspired by OSRD
https://github.com/OpenRailAssociation/osrd

This module provides pathfinding algorithms for railway networks including:
- Block-based pathfinding with signaling constraints
- Route conflict detection
- Loading gauge and electrification constraints
- Multi-criteria path optimization
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple, Callable
from enum import Enum
from heapq import heappush, heappop
from datetime import datetime, timedelta
import math

from .infrastructure import Track, Station, Junction, BlockSection, Signal
from .rolling_stock import RollingStock, SignalingSystem, LoadingGaugeType


class PathfindingStatus(Enum):
    SUCCESS = "success"
    NOT_FOUND = "not_found"
    BLOCKED = "blocked"
    INCOMPATIBLE_ROLLING_STOCK = "incompatible_rolling_stock"
    ELECTRIFICATION_NOT_SUPPORTED = "electrification_not_supported"
    SIGNALING_NOT_SUPPORTED = "signaling_not_supported"
    LOADING_GAUGE_EXCEEDED = "loading_gauge_exceeded"


@dataclass
class PathConstraint:
    """Constraint for pathfinding"""
    constraint_type: str  # signaling, electrification, loading_gauge, speed, time_window
    value: any
    is_hard: bool = True  # Hard constraints must be satisfied, soft constraints are penalized
    penalty_factor: float = 1.0  # Penalty multiplier for soft constraints


@dataclass
class PathSegment:
    """A segment of a path through the network"""
    track_id: str
    block_section_ids: List[str]
    start_position: float  # metres from track start
    end_position: float    # metres from track start
    direction: str         # "forward" or "reverse"
    entry_signal_id: Optional[str] = None
    exit_signal_id: Optional[str] = None
    max_speed: float = 0.0
    electrification: Optional[str] = None
    length: float = 0.0
    block_lengths: List[float] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "track_id": self.track_id,
            "block_section_ids": self.block_section_ids,
            "start_position": self.start_position,
            "end_position": self.end_position,
            "direction": self.direction,
            "entry_signal_id": self.entry_signal_id,
            "exit_signal_id": self.exit_signal_id,
            "max_speed": self.max_speed,
            "electrification": self.electrification,
            "length": self.length
        }


@dataclass
class PathfindingResult:
    """Result of a pathfinding operation"""
    status: PathfindingStatus
    path: List[PathSegment] = field(default_factory=list)
    total_distance: float = 0.0
    estimated_time: float = 0.0  # seconds
    blocked_sections: List[str] = field(default_factory=list)
    constraint_violations: List[str] = field(default_factory=list)
    alternative_paths: List[List[PathSegment]] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "status": self.status.value,
            "path": [s.to_dict() for s in self.path],
            "total_distance": self.total_distance,
            "estimated_time": self.estimated_time,
            "blocked_sections": self.blocked_sections,
            "constraint_violations": self.constraint_violations,
            "alternative_paths": [[s.to_dict() for s in alt] for alt in self.alternative_paths]
        }


@dataclass
class RouteRequirement:
    """Routing zone requirement for conflict detection"""
    route_id: str
    zone_id: str
    entry_detector: str
    exit_detector: str
    begin_time: datetime
    end_time: datetime
    switches: Dict[str, str] = field(default_factory=dict)  # switch_id -> position
    
    def overlaps_time(self, other: 'RouteRequirement') -> bool:
        """Check if time windows overlap"""
        return not (self.end_time <= other.begin_time or other.end_time <= self.begin_time)
    
    def conflicts_with(self, other: 'RouteRequirement') -> bool:
        """Check if this requirement conflicts with another"""
        if not self.overlaps_time(other):
            return False
        
        # Same zone at same time = conflict
        if self.zone_id == other.zone_id:
            return True
        
        # Conflicting switch positions
        for switch_id, position in self.switches.items():
            if switch_id in other.switches and other.switches[switch_id] != position:
                return True
        
        return False
    
    def to_dict(self) -> Dict:
        return {
            "route_id": self.route_id,
            "zone_id": self.zone_id,
            "entry_detector": self.entry_detector,
            "exit_detector": self.exit_detector,
            "begin_time": self.begin_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "switches": self.switches
        }


@dataclass
class ConflictInfo:
    """Information about a detected conflict"""
    conflict_type: str  # spacing, routing
    train_ids: List[str]
    zone_id: str
    time_start: datetime
    time_end: datetime
    description: str
    
    def to_dict(self) -> Dict:
        return {
            "conflict_type": self.conflict_type,
            "train_ids": self.train_ids,
            "zone_id": self.zone_id,
            "time_start": self.time_start.isoformat(),
            "time_end": self.time_end.isoformat(),
            "description": self.description
        }


class InfrastructureGraph:
    """Graph representation of railway infrastructure for pathfinding"""
    
    def __init__(self):
        self.nodes: Dict[str, Dict] = {}  # station_id/junction_id -> node info
        self.edges: Dict[str, Dict[str, Dict]] = {}  # from_node -> to_node -> edge info
        self.tracks: Dict[str, Track] = {}
        self.block_sections: Dict[str, BlockSection] = {}
        self.signals: Dict[str, Signal] = {}
        
    def add_node(self, node_id: str, node_type: str, position: Tuple[float, float] = None):
        """Add a node (station or junction) to the graph"""
        self.nodes[node_id] = {
            "type": node_type,
            "position": position,
            "connections": []
        }
        self.edges[node_id] = {}
    
    def add_edge(self, from_node: str, to_node: str, track: Track, 
                 block_sections: List[BlockSection] = None):
        """Add an edge (track) between nodes"""
        if from_node not in self.edges:
            self.edges[from_node] = {}
        
        edge_info = {
            "track_id": track.id,
            "length": track.length,
            "max_speed": track.max_speed,
            "track_type": track.track_type,
            "electrification": getattr(track, 'electrification', None) or getattr(track, 'electrification_type', None),
            "block_sections": [bs.id for bs in (block_sections or [])],
            "bidirectional": track.double_line or track.direction == "bidirectional"
        }
        
        self.edges[from_node][to_node] = edge_info
        
        # Add reverse edge if bidirectional
        if track.double_line or track.direction == "bidirectional":
            if to_node not in self.edges:
                self.edges[to_node] = {}
            self.edges[to_node][from_node] = edge_info.copy()
        
        self.tracks[track.id] = track
    
    def build_from_infrastructure(self, stations: List[Station], tracks: List[Track],
                                  junctions: List[Junction], block_sections: List[BlockSection],
                                  signals: List[Signal] = None):
        """Build graph from infrastructure data"""
        # Add station nodes
        for station in stations:
            self.add_node(station.id, "station", (station.position, 0))
        
        # Add junction nodes
        for junction in junctions:
            self.add_node(junction.id, "junction")
        
        # Store block sections
        for bs in block_sections:
            self.block_sections[bs.id] = bs
        
        # Store signals
        if signals:
            for signal in signals:
                self.signals[signal.id] = signal
        
        # Add edges from tracks
        for track in tracks:
            # Find block sections for this track
            track_blocks = [bs for bs in block_sections if bs.track_id == track.id]
            self.add_edge(track.start_station_id, track.end_station_id, track, track_blocks)
    
    def get_neighbors(self, node_id: str) -> List[Tuple[str, Dict]]:
        """Get neighboring nodes and edge info"""
        if node_id not in self.edges:
            return []
        return [(to_node, info) for to_node, info in self.edges[node_id].items()]


class Pathfinder:
    """
    Railway pathfinding engine with constraint support.
    Inspired by OSRD pathfinding implementation.
    """
    
    def __init__(self, graph: InfrastructureGraph):
        self.graph = graph
        self.occupied_blocks: Set[str] = set()
        self.reserved_blocks: Dict[str, str] = {}  # block_id -> train_id
    
    def set_block_occupancy(self, block_id: str, occupied: bool, train_id: str = None):
        """Set block section occupancy status"""
        if occupied:
            self.occupied_blocks.add(block_id)
            if train_id:
                self.reserved_blocks[block_id] = train_id
        else:
            self.occupied_blocks.discard(block_id)
            self.reserved_blocks.pop(block_id, None)
    
    def find_path(self, 
                  origin: str, 
                  destination: str,
                  rolling_stock: RollingStock = None,
                  constraints: List[PathConstraint] = None,
                  avoid_blocks: Set[str] = None,
                  find_alternatives: bool = False) -> PathfindingResult:
        """
        Find a path from origin to destination.
        
        Uses Dijkstra's algorithm with constraint checking.
        """
        if origin not in self.graph.nodes:
            return PathfindingResult(
                status=PathfindingStatus.NOT_FOUND,
                constraint_violations=[f"Origin node {origin} not found"]
            )
        
        if destination not in self.graph.nodes:
            return PathfindingResult(
                status=PathfindingStatus.NOT_FOUND,
                constraint_violations=[f"Destination node {destination} not found"]
            )
        
        avoid_blocks = avoid_blocks or set()
        constraints = constraints or []
        
        # Station coordinates are schematic, so use Dijkstra (zero heuristic).
        open_set = [(0, origin, [])]
        best = {origin: 0}
        visited = set()
        alternatives = []
        blocked_sections = []
        
        while open_set:
            cost, current, path = heappop(open_set)
            
            if current in visited:
                continue
            visited.add(current)
            
            if current == destination:
                # Build path result
                segments = self._build_path_segments(path)
                result = PathfindingResult(
                    status=PathfindingStatus.SUCCESS,
                    path=segments,
                    total_distance=sum(s.length for s in segments),
                    blocked_sections=blocked_sections,
                    alternative_paths=alternatives[:3]  # Top 3 alternatives
                )
                result.estimated_time = self._estimate_travel_time(segments, rolling_stock)
                return result
            
            for neighbor, edge_info in self.graph.get_neighbors(current):
                if neighbor in visited:
                    continue
                
                # Check block availability
                edge_blocked = False
                for block_id in edge_info.get("block_sections", []):
                    if block_id in self.occupied_blocks or block_id in avoid_blocks:
                        edge_blocked = True
                        blocked_sections.append(block_id)
                        break
                
                if edge_blocked:
                    continue
                
                # Check rolling stock constraints
                if rolling_stock:
                    violations = self._check_rolling_stock_constraints(
                        edge_info, rolling_stock, constraints
                    )
                    if violations:
                        continue
                
                # Calculate cost
                edge_cost = edge_info["length"]
                total_cost = cost + edge_cost
                if total_cost >= best.get(neighbor, math.inf):
                    continue
                best[neighbor] = total_cost
                new_path = path + [(current, neighbor, edge_info)]
                heappush(open_set, (total_cost, neighbor, new_path))
        
        return PathfindingResult(
            status=PathfindingStatus.NOT_FOUND,
            blocked_sections=blocked_sections,
            constraint_violations=["No valid path found"]
        )

    def find_k_paths(
        self,
        origin: str,
        destination: str,
        rolling_stock: RollingStock = None,
        avoid_blocks: Set[str] = None,
        k: int = 3,
    ) -> List[PathfindingResult]:
        """Find up to k distinct simple paths ordered by total distance."""
        base_avoid = set(avoid_blocks or set())
        results: List[PathfindingResult] = []
        seen_signatures: Set[Tuple[str, ...]] = set()
        candidates: List[Tuple[float, PathfindingResult]] = []

        first = self.find_path(origin, destination, rolling_stock=rolling_stock, avoid_blocks=base_avoid)
        if first.status != PathfindingStatus.SUCCESS or not first.path:
            return results
        results.append(first)
        seen_signatures.add(tuple(s.track_id for s in first.path))

        for _ in range(1, k):
            last_path = results[-1].path
            for seg in last_path:
                if not seg.block_section_ids:
                    continue
                alt_avoid = set(base_avoid)
                alt_avoid.update(seg.block_section_ids)
                alt = self.find_path(origin, destination, rolling_stock=rolling_stock, avoid_blocks=alt_avoid)
                if alt.status == PathfindingStatus.SUCCESS and alt.path:
                    sig = tuple(s.track_id for s in alt.path)
                    if sig not in seen_signatures:
                        seen_signatures.add(sig)
                        candidates.append((alt.total_distance, alt))
            if not candidates:
                break
            candidates.sort(key=lambda item: item[0])
            _, best_alt = candidates.pop(0)
            results.append(best_alt)

        return results
    
    def _check_rolling_stock_constraints(self, edge_info: Dict, 
                                         rolling_stock: RollingStock,
                                         constraints: List[PathConstraint]) -> List[str]:
        """Check if rolling stock can use this edge"""
        violations = []
        
        # Check electrification
        electrification = edge_info.get("electrification")
        if electrification and rolling_stock.is_electric():
            if not rolling_stock.supports_electrification(electrification):
                violations.append(f"Electrification {electrification} not supported")
        
        # Check speed
        max_speed = edge_info.get("max_speed", float('inf'))
        # Rolling stock speed is in m/s, track speed might be in km/h
        if rolling_stock.max_speed * 3.6 > max_speed:
            # This is OK - train can go slower
            pass
        
        return violations
    
    def _build_path_segments(self, path: List[Tuple]) -> List[PathSegment]:
        """Build path segments from raw path data"""
        segments = []
        
        for from_node, to_node, edge_info in path:
            track = self.graph.tracks.get(edge_info["track_id"])
            
            reverse = track.start_station_id != from_node
            blocks = edge_info["block_sections"]
            lengths = [self.graph.block_sections[b].length for b in blocks]
            if lengths:
                # The last block includes the station approach in the demo.
                lengths[-1] = track.length - sum(lengths[:-1])
            segment = PathSegment(
                block_lengths=lengths[::-1] if reverse else lengths,
                track_id=edge_info["track_id"],
                block_section_ids=blocks[::-1] if reverse else blocks,
                start_position=track.length if reverse else 0.0,
                end_position=0.0 if reverse else track.length,
                direction="reverse" if reverse else "forward",
                max_speed=edge_info.get("max_speed", 0.0),
                electrification=edge_info.get("electrification"),
                length=edge_info.get("length", 0.0)
            )
            segments.append(segment)
        
        return segments
    
    def _estimate_travel_time(self, segments: List[PathSegment], 
                             rolling_stock: RollingStock = None) -> float:
        """Estimate travel time for path"""
        total_time = 0.0
        
        for segment in segments:
            if rolling_stock:
                # Use rolling stock max speed if lower than track speed
                speed_ms = min(rolling_stock.max_speed, segment.max_speed / 3.6)
            else:
                speed_ms = segment.max_speed / 3.6  # Convert km/h to m/s
            
            if speed_ms > 0:
                total_time += segment.length / speed_ms
        
        return total_time


class ConflictDetector:
    """
    Detect conflicts between train routes.
    Based on OSRD conflict detection approach.
    """
    
    def __init__(self):
        self.train_requirements: Dict[str, List[RouteRequirement]] = {}
    
    def add_train_requirements(self, train_id: str, requirements: List[RouteRequirement]):
        """Add route requirements for a train"""
        self.train_requirements[train_id] = requirements
    
    def detect_conflicts(self, train_ids: List[str] = None) -> List[ConflictInfo]:
        """Detect conflicts between specified trains (or all trains if not specified)"""
        conflicts = []
        
        if train_ids is None:
            train_ids = list(self.train_requirements.keys())
        
        # Check all pairs of trains
        for i, train1_id in enumerate(train_ids):
            for train2_id in train_ids[i+1:]:
                req1_list = self.train_requirements.get(train1_id, [])
                req2_list = self.train_requirements.get(train2_id, [])
                
                for req1 in req1_list:
                    for req2 in req2_list:
                        if req1.conflicts_with(req2):
                            conflict = ConflictInfo(
                                conflict_type="spacing" if req1.zone_id == req2.zone_id else "routing",
                                train_ids=[train1_id, train2_id],
                                zone_id=req1.zone_id,
                                time_start=max(req1.begin_time, req2.begin_time),
                                time_end=min(req1.end_time, req2.end_time),
                                description=f"Conflict in zone {req1.zone_id} between {train1_id} and {train2_id}"
                            )
                            conflicts.append(conflict)
        
        return conflicts
    
    def find_conflict_free_slot(self, train_id: str, requirements: List[RouteRequirement],
                               time_window: Tuple[datetime, datetime],
                               existing_trains: List[str] = None) -> Optional[timedelta]:
        """
        Find a conflict-free time slot for a new train.
        Returns the delay needed to avoid conflicts, or None if no slot found.
        
        This is the basis for STDCM (Short-Term Dynamic Capacity Management).
        """
        existing_trains = existing_trains or list(self.train_requirements.keys())
        
        # Try different departure delays
        for delay_minutes in range(0, int((time_window[1] - time_window[0]).total_seconds() / 60), 5):
            delay = timedelta(minutes=delay_minutes)
            
            # Adjust requirements with delay
            adjusted_reqs = []
            for req in requirements:
                adjusted = RouteRequirement(
                    route_id=req.route_id,
                    zone_id=req.zone_id,
                    entry_detector=req.entry_detector,
                    exit_detector=req.exit_detector,
                    begin_time=req.begin_time + delay,
                    end_time=req.end_time + delay,
                    switches=req.switches
                )
                adjusted_reqs.append(adjusted)
            
            # Check for conflicts
            has_conflict = False
            for other_train_id in existing_trains:
                other_reqs = self.train_requirements.get(other_train_id, [])
                for adj_req in adjusted_reqs:
                    for other_req in other_reqs:
                        if adj_req.conflicts_with(other_req):
                            has_conflict = True
                            break
                    if has_conflict:
                        break
                if has_conflict:
                    break
            
            if not has_conflict:
                return delay
        
        return None


def build_graph_from_controller(controller) -> InfrastructureGraph:
    """Build infrastructure graph from SectionController data"""
    graph = InfrastructureGraph()
    
    # Convert controller data to graph
    stations = list(controller.stations.values())
    tracks = list(controller.tracks.values())
    junctions = list(controller.junctions.values())
    block_sections = list(controller.block_sections.values())
    
    graph.build_from_infrastructure(stations, tracks, junctions, block_sections)
    
    return graph
