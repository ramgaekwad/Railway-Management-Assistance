from dataclasses import dataclass, field
from typing import Any, List, Dict, Optional, Tuple
from datetime import datetime, timedelta
import logging
import random

from .pathfinding import Pathfinder, build_graph_from_controller
from .world_simulation import create_world_simulator
from .trains import ScheduleStop, Train, TrainSchedule, TrainStatus, TrainType, TrainCrew, TractionType
from .infrastructure import (
    Station, Track, Junction, BlockSection, WeatherConditions,
    Platform, PlatformOccupancy, StationCategory, InterlockingType, Signal
)

logger = logging.getLogger(__name__)

class ConflictType:
    PLATFORM_CONFLICT = "platform_conflict"
    ROUTE_CONFLICT = "route_conflict"
    CROSSING_CONFLICT = "crossing_conflict"
    BLOCK_SECTION_CONFLICT = "block_section_conflict"
    SPEED_CONFLICT = "speed_conflict"
    CREW_FATIGUE = "crew_fatigue"

@dataclass
class Recommendation:
    id: str
    type: str  # platform_allocation, route_optimization, speed_advisory, crew_scheduling, maintenance_scheduling
    description: str
    related_conflict: Optional[str] = None
    implementation_steps: List[str] = field(default_factory=list)
    auto_implementable: bool = False
    expected_improvement: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": self.type,
            "description": self.description,
            "confidence": None,
            "method": "rule_based",
            "expected_improvement": self.expected_improvement,
            "related_conflict": self.related_conflict,
            "implementation_steps": self.implementation_steps,
            "estimated_impact": None,
            "auto_implementable": self.auto_implementable
        }

@dataclass
class Conflict:
    id: str
    type: str
    description: str
    trains_involved: List[str]
    severity: str  # low, medium, high, critical
    estimated_time: datetime
    resolution_options: List[str] = field(default_factory=list)
    auto_resolution_possible: bool = False
    estimated_delay_impact: int = 0  # minutes
    affected_passengers: int = 0
    financial_impact: float = 0.0
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": self.type,
            "description": self.description,
            "trains_involved": self.trains_involved,
            "severity": self.severity,
            "estimated_time": self.estimated_time.isoformat(),
            "resolution_options": self.resolution_options,
            "auto_resolution_possible": self.auto_resolution_possible,
            "estimated_delay_impact": self.estimated_delay_impact,
            "affected_passengers": self.affected_passengers,
            "financial_impact": self.financial_impact
        }

class SectionController:
    def __init__(self):
        self.trains: Dict[str, Train] = {}
        self.schedules: Dict[str, TrainSchedule] = {}
        self.stations: Dict[str, Station] = {}
        self.tracks: Dict[str, Track] = {}
        self.junctions: Dict[str, Junction] = {}
        self.block_sections: Dict[str, BlockSection] = {}
        self.weather: WeatherConditions = WeatherConditions(
            temperature=25.0,
            precipitation="none",
            visibility=10000.0,
            wind_speed=10.0,
            track_conditions="dry",
            speed_restriction_factor=1.0
        )
        self.world = create_world_simulator()
        self.dispatch_holds: Dict[str, float] = {}
        self.dispatch_proposals: Dict[str, Dict] = {}
        self.state_revision: int = 0
        self.run_id: int = 1
        self._pending_events: List[Dict] = []
        self.recent_events: List[Dict] = []
        self.initial_run_context: Optional[Dict[str, Any]] = None
        self._initialize_sample_data()

    def capture_initial_run_context(self) -> Dict[str, Any]:
        """Snapshot baseline infrastructure and schedules for the active run."""
        self.initial_run_context = {
            "stations": {sid: st.to_dict() for sid, st in self.stations.items()},
            "tracks": {tid: trk.to_dict() for tid, trk in self.tracks.items()},
            "schedules": {tid: sch.to_dict() for tid, sch in self.schedules.items()},
        }
        return self.initial_run_context

    def bump_revision(self) -> int:
        self.state_revision += 1
        return self.state_revision

    def emit_event(self, event_type: str, entity_id: Optional[str] = None, payload: Optional[Dict] = None):
        event = {
            "run_id": self.run_id,
            "sim_time": self.world.clock.current_time.isoformat(),
            "real_time": datetime.now().isoformat(),
            "event_type": event_type,
            "entity_id": entity_id,
            "payload": payload or {},
        }
        self._pending_events.append(event)
        self.recent_events.append(event)
        if len(self.recent_events) > 500:
            self.recent_events = self.recent_events[-500:]

    def drain_pending_events(self) -> List[Dict]:
        events = self._pending_events
        self._pending_events = []
        return events
    
    def _initialize_sample_data(self):
        """Initialize with sample train and schedule data"""
        from database.setup import get_sample_data
        stations, tracks, junctions, block_sections = get_sample_data()
        
        # Store infrastructure
        for station in stations:
            self.stations[station.id] = station
        for track in tracks:
            self.tracks[track.id] = track
        for junction in junctions:
            self.junctions[junction.id] = junction
        for block_section in block_sections:
            self.block_sections[block_section.id] = block_section
            
        # Create sample trains
        self.pathfinder = Pathfinder(build_graph_from_controller(self))
        self._create_sample_trains()
        self.capture_initial_run_context()
    
    def _create_sample_trains(self):
        """Create sample trains with schedules and realistic data"""
        # Express Train with full crew
        express_crew = TrainCrew(
            driver_id="DRV_001",
            driver_name="Rajesh Kumar",
            guard_id="GRD_001",
            guard_name="Amit Singh",
            certifications=["express", "superfast", "high_speed"]
        )
        
        express_train = Train(
            id="EXP_001",
            name="Rajdhani Express",
            train_type=TrainType.EXPRESS,
            priority=9,
            current_station_id="STA_A",
            speed=0.0,
            max_speed=130,
            length=400.0,
            mass=900.0,
            power=6000.0,
            acceleration=0.6,
            deceleration=0.9,
            axle_load=20.5,
            crew=express_crew,
            traction_type=TractionType.ELECTRIC_AC,
            passenger_capacity=1200,
            current_passengers=950,
            has_atp=True,
            has_aws=True,
            cab_signaling=True,
            brake_type="air",
            on_time_performance=92.5
        )
        self.trains[express_train.id] = express_train
        
        # Local Train
        local_crew = TrainCrew(
            driver_id="DRV_002",
            driver_name="Suresh Patil",
            certifications=["local", "suburban"]
        )
        
        local_train = Train(
            id="LOC_002",
            name="Mumbai Local",
            train_type=TrainType.LOCAL,
            priority=5,
            current_station_id="STA_B",
            speed=0.0,
            max_speed=100,
            length=200.0,
            mass=500.0,
            power=3000.0,
            acceleration=0.8,
            deceleration=1.0,
            crew=local_crew,
            traction_type=TractionType.ELECTRIC_DC,
            passenger_capacity=800,
            current_passengers=650,
            has_aws=True,
            brake_type="regenerative"
        )
        self.trains[local_train.id] = local_train
        
        # Freight Train
        freight_crew = TrainCrew(
            driver_id="DRV_003",
            driver_name="Prakash Yadav",
            certifications=["freight", "heavy_haul"]
        )
        
        freight_train = Train(
            id="FRT_003",
            name="Goods Special",
            train_type=TrainType.FREIGHT,
            priority=3,
            current_station_id="STA_F",
            speed=0.0,
            max_speed=75,
            length=800.0,
            mass=2500.0,
            power=8000.0,
            acceleration=0.3,
            deceleration=0.6,
            axle_load=22.9,
            crew=freight_crew,
            traction_type=TractionType.DIESEL,
            cargo_weight=1800.0,
            has_aws=True,
            brake_type="air"
        )
        self.trains[freight_train.id] = freight_train
        
        # Superfast Train
        superfast_crew = TrainCrew(
            driver_id="DRV_004",
            driver_name="Vijay Sharma",
            guard_id="GRD_002",
            guard_name="Rahul Verma",
            certifications=["express", "superfast", "premium"]
        )
        
        superfast_train = Train(
            id="SF_004",
            name="Shatabdi Express",
            train_type=TrainType.SUPERFAST,
            priority=10,
            current_station_id="STA_C",
            speed=0.0,
            max_speed=150,
            length=350.0,
            mass=700.0,
            power=7000.0,
            acceleration=0.7,
            deceleration=1.0,
            crew=superfast_crew,
            traction_type=TractionType.ELECTRIC_AC,
            passenger_capacity=900,
            current_passengers=720,
            has_atp=True,
            has_aws=True,
            cab_signaling=True,
            brake_type="regenerative",
            on_time_performance=95.8
        )
        self.trains[superfast_train.id] = superfast_train
        
        destinations = {"EXP_001": "STA_E", "LOC_002": "STA_C",
                        "FRT_003": "STA_A", "SF_004": "STA_E"}
        for train in self.trains.values():
            self.plan_trip(train, destinations[train.id])

    def plan_trip(self, train: Train, destination: str):
        schedule = self.build_schedule(train, destination)
        self.schedules[train.id] = schedule
        train.status = TrainStatus.STOPPED
        train.next_station_id = schedule.stops[1].station_id

    def build_schedule(self, train: Train, destination: str, via=None, dwell_seconds=60,
                       departure_minutes=0) -> TrainSchedule:
        """Build a preview without changing the live train, timetable or reservations."""
        from .trains import build_default_rolling_stock_catalog, reconcile_rolling_stock_for_train
        from .simulation import TrainSimulator

        origin = train.current_station_id
        waypoints = [origin, via, destination] if via else [origin, destination]
        if len(set(waypoints)) != len(waypoints) or any(s not in self.stations for s in waypoints):
            raise ValueError("Choose distinct stations connected by a route")
        legs = []
        for source, target in zip(waypoints, waypoints[1:]):
            # A via leg must not pass the destination or double back over its inbound route.
            avoid = {bid for leg in legs for bid in leg.block_section_ids}
            if target != destination:
                for edge in self.pathfinder.graph.edges.get(destination, {}).values():
                    avoid.update(edge["block_sections"])
            result = self.pathfinder.find_path(source, target, avoid_blocks=avoid)
            if not result.path:
                raise ValueError("No connected route between the selected stations")
            legs.extend(result.path)
        rs = reconcile_rolling_stock_for_train(train, build_default_rolling_stock_catalog())
        sim = TrainSimulator()
        start = now = self.world.clock.current_time + timedelta(minutes=departure_minutes)
        stops = [ScheduleStop(origin, now, now, dwell_time=0)]
        visited = {origin}
        for leg in legs:
            track = self.tracks[leg.track_id]
            station = track.end_station_id if leg.direction == "forward" else track.start_station_id
            if station in visited:
                raise ValueError("This route revisits a station. Choose another intermediate stop.")
            visited.add(station)
            leg_sim = sim.simulate([leg], rs)
            leg_seconds = leg_sim.final.times[-1] if leg_sim.final.times else (leg.length * 3.6 / min(train.max_speed, leg.max_speed))
            arrival = now + timedelta(seconds=leg_seconds)
            dwell = 0 if station == destination else dwell_seconds
            now = arrival + timedelta(seconds=dwell)
            stops.append(ScheduleStop(station, arrival, now, dwell_time=dwell))
        return TrainSchedule(
            id=f"SCH_{train.id}", train_id=train.id, route_name=f"{origin} to {destination}",
            stops=stops, scheduled_distance=sum(leg.length for leg in legs),
            scheduled_duration=round((now - start).total_seconds() / 60),
            service_class=train.train_type.value, via_station_id=via)

    def get_all_trains(self) -> List[Train]:
        """Get all active trains"""
        return list(self.trains.values())
    
    def get_all_schedules(self) -> List[TrainSchedule]:
        """Get all train schedules"""
        return list(self.schedules.values())
    
    def allocate_platform_for_train(self, train_id: str, station_id: str) -> Optional[Platform]:
        """Intelligently allocate platform for a train at a station"""
        if train_id not in self.trains or station_id not in self.stations:
            return None
        
        train = self.trains[train_id]
        station = self.stations[station_id]
        now = self.world.clock.current_time
        
        # Use station's allocation strategy
        platform = station.allocate_platform(
            train.length,
            train.train_type.value,
            train.priority,
            at_time=now,
        )
        
        if platform:
            self.assign_platform(train, platform, now)
        else:
            logger.warning(f"No suitable platform available for train {train_id} at station {station_id}")
        return platform

    def assign_platform(self, train, platform, expected_departure):
        now = self.world.clock.current_time
        train_id = train.id
        platform.current_occupancy = PlatformOccupancy(
            train_id=train_id,
            occupied_since=now,
            expected_departure=max(expected_departure, now + timedelta(seconds=train.dwell_remaining)),
            occupancy_percentage=min(100, (train.length / platform.max_train_length) * 100),
            platform_section="full"
        )
        train.allocated_platform_id = platform.id
        self.schedules[train_id].stops[train.leg_index].platform_id = platform.id

    def release_platform(self, platform_id: str, station_id: str):
        """Release a platform when train departs"""
        if station_id not in self.stations:
            return
        
        station = self.stations[station_id]
        for platform in station.platforms:
            if platform.id == platform_id:
                if platform.current_occupancy:
                    occ_train = self.trains.get(platform.current_occupancy.train_id)
                    if occ_train and occ_train.allocated_platform_id == platform_id:
                        occ_train.allocated_platform_id = None
                platform.current_occupancy = None
                logger.info(f"Released platform {platform_id} at station {station_id}")
                break

    def release_platform_for_train(self, train_id: str, station_id: Optional[str] = None):
        """Release any platform currently occupied by the given train."""
        stations = [self.stations[station_id]] if station_id and station_id in self.stations else self.stations.values()
        for station in stations:
            for platform in station.platforms:
                if platform.current_occupancy and platform.current_occupancy.train_id == train_id:
                    platform.current_occupancy = None
        train = self.trains.get(train_id)
        if train:
            train.allocated_platform_id = None
    
    def update_train_speed(self, train_id: str, speed: float) -> bool:
        train = self.trains.get(train_id)
        if not train or not 0 <= speed <= train.max_speed:
            return False
        if speed == 0:
            self.stop_train(train)
        else:
            train.target_speed = speed
        return True

    def stop_train(self, train, emergency=False):
        if train.status == TrainStatus.ARRIVED:
            return
        train.status = TrainStatus.EMERGENCY_STOP if emergency else TrainStatus.STOPPED
        train.speed = 0.0
        train.apply_brakes(emergency)
        state = self.world.physics.get_or_create_state(train.id)
        state.velocity = state.acceleration = state.power_output = state.throttle = 0.0

    def start_train(self, train):
        if train.status in (TrainStatus.RUNNING, TrainStatus.ARRIVED):
            return False
        train.status = TrainStatus.RUNNING
        train.release_brakes()
        if not train.current_track_id and not train.dwell_remaining:
            self._depart(train)
        return True

    def _depart(self, train):
        if train.leg_index == 0 and self.world.clock.current_time < self.schedules[train.id].stops[0].planned_departure:
            return
        if self.dispatch_holds.get(train.id, 0.0) > 0.0:
            return
        edge = self.pathfinder.graph.edges[train.current_station_id][train.next_station_id]
        track = self.tracks[edge["track_id"]]
        # The demo models shared blocks, so opposing services wait at the station.
        if any(t.current_track_id == track.id and t.next_station_id != train.next_station_id
               for t in self.trains.values()):
            return
        forward = train.current_station_id == track.start_station_id
        first = track.block_sections[0 if forward else -1]
        if first.occupying_train_id != train.id and not first.occupy(train.id):
            return
        # Clear consumed departure hold so it never carries to a later station.
        self.dispatch_holds.pop(train.id, None)
        origin_station_id = train.current_station_id
        self.release_platform_for_train(train.id, origin_station_id)
        retained_tail_ids = (
            list(getattr(train, "occupied_block_ids", []) or [])
            if getattr(train, "tail_overhang_m", 0.0) > 0.0
            else []
        )
        train.current_block_section_id = first.id
        train.occupied_block_ids = list(dict.fromkeys(retained_tail_ids + [first.id]))
        self._update_signals_for_block(first)
        stop = self.schedules[train.id].stops[train.leg_index]
        next_stop = self.schedules[train.id].stops[train.leg_index + 1]
        stop.actual_departure = self.world.clock.current_time
        sched_dur_min = max(0.0, (next_stop.planned_arrival - stop.planned_departure).total_seconds() / 60.0)
        dep_delay_min = max(
            0.0,
            float(getattr(train, "delay_minutes", 0.0)),
            (stop.actual_departure - stop.planned_departure).total_seconds() / 60.0,
        )
        closure_active = any(b.is_occupied and b.occupying_train_id is None for b in self.block_sections.values())
        weather_restricted = self.weather.speed_restriction_factor < 0.9
        disruption_at_dep = "closure" if closure_active else ("weather" if weather_restricted else "normal")

        train.current_track_id = track.id
        train.current_station_id = None
        train.progress_on_track = 0.0 if forward else 1.0
        train.distance_to_next_station = track.length
        self.emit_event(
            "prediction_snapshot",
            train.id,
            {
                "run_id": self.run_id,
                "train_id": train.id,
                "leg_index": train.leg_index,
                "station_id": origin_station_id,
                "next_station_id": train.next_station_id,
                "prediction_time": self.world.clock.current_time.isoformat(),
                "prior_delay_minutes": round(dep_delay_min, 3),
                "priority": float(train.priority),
                "scheduled_duration_min": round(sched_dur_min, 3),
                "disruption_type": disruption_at_dep,
                "weather_restricted": weather_restricted,
                "closure_active": closure_active,
                "hour_of_day": self.world.clock.current_time.hour,
            },
        )
        self.emit_event(
            "train_departed",
            train.id,
            {
                "run_id": self.run_id,
                "train_id": train.id,
                "leg_index": train.leg_index,
                "station_id": origin_station_id,
                "track_id": track.id,
                "block_id": first.id,
                "position_m": self.stations[origin_station_id].position * 1000.0,
            },
        )

    def release_block(self, train):
        block_ids = list(dict.fromkeys(list(getattr(train, "occupied_block_ids", [])) + (
            [train.current_block_section_id] if train.current_block_section_id else []
        )))
        for bid in block_ids:
            block = self.block_sections.get(bid)
            if block and block.occupying_train_id == train.id:
                block.release()
                self._update_signals_for_block(block)
                self.emit_event("block_released", train.id, {"block_id": block.id, "track_id": block.track_id})
        train.current_block_section_id = None
        train.occupied_block_ids = []
        train.tail_overhang_m = 0.0
        train.tail_arrival_track_id = None

    def _spanned_blocks_for_position(self, track: Track, position: float, train_length: float, forward: bool) -> List[BlockSection]:
        """Return all block sections overlapped by [tail, head] along track."""
        if not track.block_sections:
            return []
        tail_pos = max(0.0, position - train_length) if forward else min(track.length, position + train_length)
        span_low = min(position, tail_pos)
        span_high = max(position, tail_pos)
        spanned: List[BlockSection] = []
        cursor = 0.0
        for idx, blk in enumerate(track.block_sections):
            blk_end = track.length if idx == len(track.block_sections) - 1 else (cursor + blk.length)
            if span_low == span_high:
                in_span = cursor <= span_low <= blk_end
                if idx < len(track.block_sections) - 1 and span_low == blk_end:
                    in_span = False
            else:
                in_span = blk_end > span_low + 1e-6 and span_high > cursor + 1e-6
            if in_span:
                spanned.append(blk)
            cursor = blk_end
        if not spanned:
            spanned.append(track.block_sections[-1 if position >= track.length else 0])
        return spanned

    def _arrive(self, train):
        arrival_track = self.tracks.get(train.current_track_id) if train.current_track_id else None
        arrival_forward = (
            train.next_station_id == arrival_track.end_station_id
            if arrival_track else True
        )
        train.current_station_id = train.next_station_id
        train.current_track_id = None
        train.progress_on_track = train.speed = train.distance_to_next_station = 0.0
        state = self.world.physics.states[train.id]
        state.velocity = state.acceleration = state.power_output = state.throttle = 0.0
        train.leg_index += 1
        stops = self.schedules[train.id].stops
        stop = stops[train.leg_index]
        stop.actual_arrival = self.world.clock.current_time
        train.delay_minutes = max(0, round((stop.actual_arrival - stop.planned_arrival).total_seconds() / 60))
        train.dwell_remaining = stop.dwell_time
        if train.leg_index == len(stops) - 1:
            train.next_station_id = None
            train.status = TrainStatus.ARRIVED
            self.release_platform_for_train(train.id)
        else:
            train.next_station_id = stops[train.leg_index + 1].station_id
            self.allocate_platform_for_train(train.id, train.current_station_id)

        station = self.stations.get(train.current_station_id)
        is_terminal = train.status == TrainStatus.ARRIVED
        overhang = (
            station.tail_overhang_for_train(
                train.length,
                train.allocated_platform_id,
                is_terminal=is_terminal,
            )
            if station else 0.0
        )
        if overhang > 1e-6 and arrival_track is not None:
            tail_blocks = self._spanned_blocks_for_position(
                arrival_track,
                arrival_track.length if arrival_forward else 0.0,
                overhang,
                arrival_forward,
            )
            retained_ids = [b.id for b in tail_blocks]
            prev_ids = list(dict.fromkeys(list(getattr(train, "occupied_block_ids", []) or []) + (
                [train.current_block_section_id] if train.current_block_section_id else []
            )))
            for bid in prev_ids:
                if bid not in retained_ids:
                    blk = self.block_sections.get(bid)
                    if blk and blk.occupying_train_id == train.id:
                        blk.release()
                        self._update_signals_for_block(blk)
                        self.emit_event("block_released", train.id, {"block_id": blk.id, "track_id": blk.track_id})
            for blk in tail_blocks:
                if blk.occupying_train_id != train.id and not blk.is_occupied:
                    blk.occupy(train.id)
                self._update_signals_for_block(blk)
            train.occupied_block_ids = retained_ids
            train.current_block_section_id = retained_ids[-1 if arrival_forward else 0] if retained_ids else None
            train.tail_overhang_m = overhang
            train.tail_arrival_track_id = arrival_track.id
            train.tail_arrival_forward = arrival_forward
        else:
            self.release_block(train)

        self.emit_event(
            "train_arrived",
            train.id,
            {
                "run_id": self.run_id,
                "train_id": train.id,
                "leg_index": max(0, train.leg_index - 1),
                "station_id": train.current_station_id,
                "delay_minutes": train.delay_minutes,
                "status": train.status.value,
                "position_m": self.stations[train.current_station_id].position * 1000.0,
            },
        )

    def apply_reroute(self, train_id: str, station_sequence: List[str]):
        """Update remaining route from current station while preserving traversed stops."""
        from .trains import build_default_rolling_stock_catalog, reconcile_rolling_stock_for_train
        from .simulation import TrainSimulator

        train = self.trains.get(train_id)
        schedule = self.schedules.get(train_id)
        if not train or not schedule or train.current_track_id is not None or len(station_sequence) < 2:
            raise ValueError(f"Train {train_id} is not eligible for rerouting")
        if station_sequence[0] != train.current_station_id:
            raise ValueError(f"Reroute must start at current station {train.current_station_id}")

        rs = reconcile_rolling_stock_for_train(train, build_default_rolling_stock_catalog())
        sim = TrainSimulator()
        preserved = list(schedule.stops[:train.leg_index + 1])
        now = max(self.world.clock.current_time, preserved[-1].planned_departure)
        preserved[-1].planned_departure = now
        new_stops = list(preserved)
        total_dist = sum(
            self.pathfinder.graph.edges[a.station_id][b.station_id]["length"]
            for a, b in zip(preserved, preserved[1:])
            if b.station_id in self.pathfinder.graph.edges.get(a.station_id, {})
        )

        for idx, (u, v) in enumerate(zip(station_sequence, station_sequence[1:])):
            res = self.pathfinder.find_path(u, v, rolling_stock=rs)
            if not res.path:
                raise ValueError(f"No route segment between {u} and {v}")
            total_dist += res.total_distance
            seg_sim = sim.simulate(res.path, rs)
            leg_s = seg_sim.final.times[-1] if seg_sim.final.times else res.estimated_time
            arrival = now + timedelta(seconds=leg_s)
            dwell = 0 if idx == len(station_sequence) - 2 else 60
            now = arrival + timedelta(seconds=dwell)
            new_stops.append(ScheduleStop(v, arrival, now, dwell_time=dwell))

        schedule.stops = new_stops
        schedule.via_station_id = None
        schedule.scheduled_distance = total_dist
        schedule.route_name = f"{new_stops[0].station_id} to {new_stops[-1].station_id}"
        train.next_station_id = station_sequence[1]
        self.emit_event(
            "route_changed",
            train_id,
            {"station_sequence": station_sequence, "schedule": schedule.to_dict()},
        )

    def simulate_realistic_movement(self, delta_time: float = 1.0):
        for train in self.trains.values():
            if train.status != TrainStatus.RUNNING:
                continue
            if train.dwell_remaining > 0:
                train.dwell_remaining = max(0, train.dwell_remaining - delta_time)
                continue
            if not train.current_track_id:
                hold = self.dispatch_holds.get(train.id, 0.0)
                if hold > 0.0:
                    remaining_hold = max(0.0, hold - delta_time)
                    if remaining_hold > 0.0:
                        self.dispatch_holds[train.id] = remaining_hold
                        continue
                    self.dispatch_holds.pop(train.id, None)
                self._depart(train)
                if not train.current_track_id:
                    continue
            track = self.tracks[train.current_track_id]
            forward = train.next_station_id == track.end_station_id
            limit = min(train.max_speed, track.get_effective_max_speed(
                train.train_type.value, self.weather.speed_restriction_factor))
            if limit <= 0:
                self.stop_train(train)
                continue
            state = self.world.physics.get_or_create_state(train.id)
            previous = state.position
            self.world.simulate_train(
                train.id, train.mass, train.power, min(train.target_speed or limit, limit),
                limit, track.gradient if forward else -track.gradient, track.curvature,
                delta_time, train.brake_type == "regenerative")
            distance = min(state.position - previous, train.distance_to_next_station)
            remaining = train.distance_to_next_station - distance
            position = track.length - remaining if forward else remaining
            moved_from_dep = position if forward else (track.length - position)

            spanned = self._spanned_blocks_for_position(track, position, train.length, forward)
            head_block = spanned[-1] if forward else spanned[0]
            tail_blocks: List[BlockSection] = []
            tail_cleared_now = False
            if getattr(train, "tail_overhang_m", 0.0) > 0.0 and getattr(train, "tail_arrival_track_id", None):
                rem_overhang = max(0.0, train.tail_overhang_m - moved_from_dep)
                prev_trk = self.tracks.get(train.tail_arrival_track_id)
                if rem_overhang > 1e-6 and prev_trk is not None:
                    tail_blocks = self._spanned_blocks_for_position(
                        prev_trk,
                        prev_trk.length if train.tail_arrival_forward else 0.0,
                        rem_overhang,
                        train.tail_arrival_forward,
                    )
                else:
                    tail_cleared_now = True

            combined_spanned: List[BlockSection] = []
            seen_blk_ids = set()
            for blk in tail_blocks + spanned:
                if blk.id not in seen_blk_ids:
                    seen_blk_ids.add(blk.id)
                    combined_spanned.append(blk)
            spanned_ids = [b.id for b in combined_spanned]
            prev_ids = list(getattr(train, "occupied_block_ids", []) or (
                [train.current_block_section_id] if train.current_block_section_id else []
            ))

            # Occupy any newly entered blocks before releasing cleared tail blocks.
            entered: List[BlockSection] = []
            blocked_entry = False
            for blk in combined_spanned:
                if blk.id not in prev_ids:
                    if not blk.occupy(train.id):
                        blocked_entry = True
                        break
                    entered.append(blk)

            if blocked_entry:
                for blk in entered:
                    blk.release()
                    self._update_signals_for_block(blk)
                state.position = previous
                state.velocity = train.speed = 0.0
                continue

            if tail_cleared_now:
                train.tail_overhang_m = 0.0
                train.tail_arrival_track_id = None

            for old_id in prev_ids:
                if old_id not in spanned_ids:
                    old_blk = self.block_sections.get(old_id)
                    if old_blk and old_blk.occupying_train_id == train.id:
                        old_blk.release()
                        self._update_signals_for_block(old_blk)
                        self.emit_event("block_released", train.id, {"block_id": old_blk.id, "track_id": old_blk.track_id})

            for blk in entered:
                self._update_signals_for_block(blk)
                self.emit_event(
                    "block_entered",
                    train.id,
                    {"track_id": track.id, "block_id": blk.id, "position_m": previous + distance},
                )

            train.occupied_block_ids = spanned_ids
            train.current_block_section_id = head_block.id
            state.position = previous + distance
            train.speed = state.velocity * 3.6
            train.energy_consumption = state.energy_consumed
            train.distance_to_next_station = remaining
            train.progress_on_track = position / track.length
            if train.crew:
                train.crew.hours_on_duty += delta_time / 3600
                if train.crew.hours_on_duty >= train.crew.max_duty_hours:
                    train.crew.is_fit_for_duty = False
            if remaining <= 0:
                self._arrive(train)

    def _update_signals_for_block(self, block: BlockSection):
        # Recompute the whole track so the previous signal also clears.
        track = self.tracks[block.track_id]
        for signal in track.signals:
            controlled = self.block_sections.get(signal.controls_block_section)
            if not controlled:
                continue
            following = self.block_sections.get(controlled.next_block_section_id)
            if controlled.is_occupied:
                signal.aspect = "red"
            elif following and following.is_occupied:
                signal.aspect = "yellow"
            else:
                signal.aspect = "green"

    def refresh_statistics(self):
        completed = [t for t in self.trains.values() if t.status == TrainStatus.ARRIVED]
        self.world.total_passengers_transported = sum(t.current_passengers for t in completed)
        self.world.total_cargo_transported = sum(t.cargo_weight for t in completed)
        self.world.total_energy_consumed = sum(t.energy_consumption for t in self.trains.values())
        self.world.total_delays_minutes = sum(t.delay_minutes for t in self.trains.values())

    def reserve_route_for_train(self, train_id: str, block_sections_ahead: List[str]) -> bool:
        """Reserve a route (series of block sections) for a train"""
        train = self.trains.get(train_id)
        if not train:
            return False
        
        # Try to reserve all blocks in the route
        reserved = []
        for block_id in block_sections_ahead:
            block = self.block_sections.get(block_id)
            if block and block.reserve(train_id):
                reserved.append(block_id)
                self._update_signals_for_block(block)
            else:
                # Reservation failed - release all previously reserved
                for reserved_id in reserved:
                    reserved_block = self.block_sections.get(reserved_id)
                    if reserved_block:
                        reserved_block.reserved_for_train_id = None
                return False
        
        logger.info(f"Route reserved for train {train_id}: {reserved}")
        return True
    
    def update_weather(self, weather: WeatherConditions):
        """Update weather conditions affecting operations"""
        self.weather = weather
        logger.info(f"Weather updated: {weather.precipitation}, temp={weather.temperature}°C, factor={weather.speed_restriction_factor}")
        
        # Update adhesion factor for all trains
        adhesion_map = {
            "dry": 1.0,
            "wet": 0.85,
            "icy": 0.6,
            "slippery": 0.7
        }
        adhesion = adhesion_map.get(weather.track_conditions, 0.9)
        
        for train in self.trains.values():
            train.adhesion_factor = adhesion
    
    def detect_conflicts(self) -> List[Dict]:
        """Detect potential train conflicts with advanced logic"""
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
            station = self.stations.get(station_id)
            if not station:
                continue
                
            # Check if station has enough platforms for trains not yet berthed
            available_platforms = sum(
                1 for p in station.platforms if p.is_available(self.world.clock.current_time)
            )
            unberthed = [t for t in trains if not t.allocated_platform_id]
            if len(unberthed) > available_platforms:
                total_passengers = sum(getattr(t, 'current_passengers', 0) for t in trains)
                conflict = Conflict(
                    id=f"conflict_platform_{station_id}_{int(datetime.now().timestamp())}",
                    type=ConflictType.PLATFORM_CONFLICT,
                    description=f"Insufficient platforms at {station.name} - {len(trains)} trains need {available_platforms} available platforms",
                    trains_involved=[t.id for t in trains],
                    severity="high" if len(trains) - available_platforms > 1 else "medium",
                    estimated_time=datetime.now(),
                    resolution_options=[
                        f"Delay lower priority train ({min(trains, key=lambda t: t.priority).name})",
                        "Reroute to alternative station",
                        "Use emergency platform allocation",
                        "Stagger arrival times"
                    ],
                    auto_resolution_possible=True,
                    estimated_delay_impact=5 * (len(trains) - available_platforms),
                    affected_passengers=total_passengers,
                    financial_impact=total_passengers * 50.0  # Estimated cost per passenger
                )
                conflicts.append(conflict.to_dict())
        
        # Check for block section conflicts
        block_occupancy = {}
        for train in trains_list:
            if train.current_block_section_id:
                if train.current_block_section_id not in block_occupancy:
                    block_occupancy[train.current_block_section_id] = []
                block_occupancy[train.current_block_section_id].append(train)
        
        for block_id, trains in block_occupancy.items():
            block = self.block_sections.get(block_id)
            if block and len(trains) > block.max_trains_allowed:
                conflict = Conflict(
                    id=f"conflict_block_{block_id}_{int(datetime.now().timestamp())}",
                    type=ConflictType.BLOCK_SECTION_CONFLICT,
                    description=f"Block section {block.name} occupied by {len(trains)} trains (max: {block.max_trains_allowed})",
                    trains_involved=[t.id for t in trains],
                    severity="critical",
                    estimated_time=datetime.now(),
                    resolution_options=[
                        "Apply emergency brakes to trailing train",
                        "Activate ATP system",
                        "Manual signal override"
                    ],
                    auto_resolution_possible=block.has_atp,
                    estimated_delay_impact=10,
                    affected_passengers=sum(getattr(t, 'current_passengers', 0) for t in trains),
                    financial_impact=100000.0  # Safety critical
                )
                conflicts.append(conflict.to_dict())
        
        # Check for crew fatigue
        for train in trains_list:
            if train.crew and not train.crew.is_fit_for_duty:
                conflict = Conflict(
                    id=f"conflict_crew_{train.id}_{int(datetime.now().timestamp())}",
                    type=ConflictType.CREW_FATIGUE,
                    description=f"Crew of {train.name} has exceeded duty hours ({train.crew.hours_on_duty:.1f}/{train.crew.max_duty_hours} hrs)",
                    trains_involved=[train.id],
                    severity="high",
                    estimated_time=datetime.now(),
                    resolution_options=[
                        "Arrange relief crew at next station",
                        "Terminate journey at nearest station",
                        "Request emergency duty extension"
                    ],
                    auto_resolution_possible=False,
                    estimated_delay_impact=30,
                    affected_passengers=getattr(train, 'current_passengers', 0),
                    financial_impact=getattr(train, 'current_passengers', 0) * 100.0
                )
                conflicts.append(conflict.to_dict())
        
        # Check for weather-related speed conflicts
        if self.weather.speed_restriction_factor < 0.8:
            for train in trains_list:
                if train.speed > 0:
                    track = self.tracks.get(train.current_track_id) if train.current_track_id else None
                    if track:
                        safe_speed = track.get_effective_max_speed(train.train_type.value, self.weather.speed_restriction_factor)
                        if train.speed > safe_speed:
                            conflict = Conflict(
                                id=f"conflict_speed_{train.id}_{int(datetime.now().timestamp())}",
                                type=ConflictType.SPEED_CONFLICT,
                                description=f"{train.name} exceeding safe speed due to weather ({train.speed} km/h > {safe_speed} km/h)",
                                trains_involved=[train.id],
                                severity="medium",
                                estimated_time=datetime.now(),
                                resolution_options=[
                                    f"Reduce speed to {safe_speed} km/h",
                                    "Apply cautionary braking",
                                    "Activate automatic speed control"
                                ],
                                auto_resolution_possible=train.has_atp,
                                estimated_delay_impact=3,
                                affected_passengers=getattr(train, 'current_passengers', 0),
                                financial_impact=1000.0
                            )
                            conflicts.append(conflict.to_dict())
        
        return conflicts
    
    def get_recommendations(self) -> List[Dict]:
        """Generate rule-based recommendations for traffic optimization"""
        recommendations = []
        conflicts = self.detect_conflicts()
        
        # Platform allocation optimization
        for station in self.stations.values():
            utilization = station.get_current_platform_utilization()
            if utilization > 80:
                rec = Recommendation(
                    id=f"rec_platform_{station.id}",
                    type="platform_allocation",
                    description=f"High platform utilization at {station.name} ({utilization:.1f}%). Implement dynamic platform allocation.",
                    implementation_steps=[
                        "Enable dynamic allocation algorithm",
                        "Prioritize express trains for longer platforms",
                        "Use bay platforms for terminating trains",
                        "Coordinate with adjacent stations"
                    ],
                    auto_implementable=True
                )
                recommendations.append(rec.to_dict())
        
        # Speed optimization based on weather
        if self.weather.speed_restriction_factor < 1.0:
            for train in self.trains.values():
                if train.current_track_id:
                    track = self.tracks.get(train.current_track_id)
                    if track:
                        optimal_speed = track.get_effective_max_speed(
                            train.train_type.value,
                            self.weather.speed_restriction_factor
                        )
                        if train.speed > optimal_speed * 0.9:
                            rec = Recommendation(
                                id=f"rec_speed_{train.id}",
                                type="speed_advisory",
                                description=f"Reduce speed of {train.name} to {int(optimal_speed * 0.85)} km/h for weather conditions",
                                implementation_steps=[
                                    f"Gradual deceleration to {int(optimal_speed * 0.85)} km/h",
                                    "Monitor adhesion conditions",
                                    "Alert driver of optimal speed"
                                ],
                                auto_implementable=train.has_atp
                            )
                            recommendations.append(rec.to_dict())
        
        # Conflict-based recommendations
        for conflict in conflicts:
            if conflict["type"] == ConflictType.PLATFORM_CONFLICT:
                rec = Recommendation(
                    id=f"rec_conflict_{conflict['id']}",
                    type="platform_allocation",
                    description=f"Resolve platform conflict: {conflict['description']}",
                    related_conflict=conflict["id"],
                    implementation_steps=conflict["resolution_options"],
                    auto_implementable=conflict.get("auto_resolution_possible", False)
                )
                recommendations.append(rec.to_dict())
        
        # Route optimization for freight trains
        freight_trains = [t for t in self.trains.values() if t.train_type == TrainType.FREIGHT]
        for train in freight_trains:
            if train.priority < 5:  # Low priority freight
                rec = Recommendation(
                    id=f"rec_route_{train.id}",
                    type="route_optimization",
                    description=f"Reroute {train.name} via goods line to avoid passenger train conflicts",
                    implementation_steps=[
                        "Check goods line availability",
                        "Calculate alternate route timings",
                        "Coordinate with junction points",
                        "Update train schedule"
                    ],
                    auto_implementable=False
                )
                recommendations.append(rec.to_dict())
        
        # Crew management recommendations
        for train in self.trains.values():
            if train.crew and train.crew.hours_on_duty > train.crew.max_duty_hours * 0.8:
                rec = Recommendation(
                    id=f"rec_crew_{train.id}",
                    type="crew_scheduling",
                    description=f"Arrange relief crew for {train.name} - driver {train.crew.driver_name} approaching duty limit",
                    implementation_steps=[
                        f"Contact relief crew at next major station",
                        "Prepare handover documentation",
                        "Brief relief crew on current status",
                        "Arrange crew transportation"
                    ],
                    auto_implementable=False
                )
                recommendations.append(rec.to_dict())
        
        # Energy optimization
        express_trains = [t for t in self.trains.values() if t.train_type in [TrainType.EXPRESS, TrainType.SUPERFAST]]
        for train in express_trains:
            if train.traction_type in [TractionType.ELECTRIC_AC, TractionType.ELECTRIC_DC]:
                rec = Recommendation(
                    id=f"rec_energy_{train.id}",
                    type="route_optimization",
                    description=f"Enable regenerative braking for {train.name} on downhill sections",
                    implementation_steps=[
                        "Identify upcoming gradient sections",
                        "Activate regenerative mode before descent",
                        "Monitor power feedback to grid",
                        "Optimize coasting sections"
                    ],
                    auto_implementable=train.brake_type == "regenerative"
                )
                recommendations.append(rec.to_dict())
        
        # Read cached dispatch comparison without running the solver inside WebSocket updates.
        for prop in reversed(list(self.dispatch_proposals.values())):
            if prop.get("provenance") == "v2" and prop.get("target") == "live_state":
                cmp_res = prop.get("comparison") or {}
                diff = cmp_res.get("measured_diff_cpsat_vs_fcfs") or {}
                cpsat_info = cmp_res.get("cpsat") or {}
                if cpsat_info.get("is_executable") and (
                    diff.get("weighted_delay_delta_seconds", 0) < 0 or diff.get("conflicts_resolved", 0) > 0
                ):
                    recommendations.append(
                        Recommendation(
                            id="rec_dispatch_cpsat",
                            type="dispatch_optimization",
                            description=(
                                f"Latest {cpsat_info.get('executed_method', 'cpsat')} ({cpsat_info.get('status', 'feasible')}) "
                                "improves live schedule over FCFS baseline (requires human approval)."
                            ),
                            implementation_steps=[
                                "Review What-If Dispatch comparison",
                                "Inspect per-train holds and routes",
                                "Approve or reject proposal manually",
                            ],
                            auto_implementable=False,
                            expected_improvement=(
                                f"Measured vs FCFS: {diff['weighted_delay_delta_seconds']:+.1f}s weighted delay, "
                                f"{diff['conflicts_resolved']} conflicts resolved"
                            ),
                        ).to_dict()
                    )
                break

        return recommendations
