"""
Train Simulation Engine - Inspired by OSRD
https://github.com/OpenRailAssociation/osrd

This module provides physics-based train simulation including:
- MRSP (Most Restrictive Speed Profile) calculation
- Running time calculation with margins
- Energy consumption estimation
- Signal projection and zone updates
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
from datetime import datetime, timedelta
import math
from bisect import bisect_left, bisect_right

from .rolling_stock import RollingStock, EffortCurveConditions, ComfortLevel
from .pathfinding import PathSegment
from .infrastructure import Track, BlockSection


class MarginType(Enum):
    """Types of timing margins"""
    PERCENTAGE = "percentage"           # X% of running time
    MIN_PER_100KM = "min_per_100km"     # X minutes per 100 km
    FIXED_SECONDS = "fixed_seconds"     # Fixed seconds at each stop


class ConstraintDistribution(Enum):
    """How to distribute margins across the journey"""
    STANDARD = "STANDARD"      # Distribute at stops
    MARECO = "MARECO"          # Energy-efficient distribution


class ReceptionSignal(Enum):
    """Signal state at stops"""
    OPEN = "OPEN"                  # Signal is clear
    STOP = "STOP"                  # Signal at danger
    SHORT_SLIP_STOP = "SHORT_SLIP_STOP"  # Short approach


@dataclass
class SpeedLimitValue:
    """A speed limit with its source"""
    speed: float              # m/s
    is_temporary: bool = False
    source: str = "track"     # track, signal, restriction, tag


@dataclass 
class SpeedProfile:
    """Speed limit profile along a path"""
    positions: List[float]    # meters
    speeds: List[float]       # m/s
    sources: List[str] = field(default_factory=list)
    
    def get_speed_at(self, position: float) -> float:
        """Get speed limit at given position"""
        if not self.positions:
            return float('inf')
        
        if position <= self.positions[0]:
            return self.speeds[0]
        if position >= self.positions[-1]:
            return self.speeds[-1]
        
        for i in range(len(self.positions) - 1):
            if self.positions[i] <= position < self.positions[i + 1]:
                return self.speeds[i]
        
        return self.speeds[-1]
    
    def to_dict(self) -> Dict:
        return {
            "positions": self.positions,
            "speeds": self.speeds,
            "sources": self.sources
        }


@dataclass
class SimulationScheduleItem:
    """Schedule item for simulation"""
    position: float          # meters from start
    arrival: Optional[datetime] = None
    stop_duration: Optional[float] = None  # seconds
    reception_signal: ReceptionSignal = ReceptionSignal.OPEN
    
    def to_dict(self) -> Dict:
        return {
            "position": self.position,
            "arrival": self.arrival.isoformat() if self.arrival else None,
            "stop_duration": self.stop_duration,
            "reception_signal": self.reception_signal.value
        }


@dataclass
class MarginValue:
    """Margin specification"""
    margin_type: MarginType
    value: float  # percentage, minutes per 100km, or seconds
    
    def calculate_margin_seconds(self, distance_km: float, running_time_seconds: float) -> float:
        """Calculate margin in seconds for given distance/time"""
        if self.margin_type == MarginType.PERCENTAGE:
            return running_time_seconds * (self.value / 100)
        elif self.margin_type == MarginType.MIN_PER_100KM:
            return (distance_km / 100) * self.value * 60
        else:  # FIXED_SECONDS
            return self.value
    
    def to_dict(self) -> Dict:
        return {
            "margin_type": self.margin_type.value,
            "value": self.value
        }


@dataclass
class SimulationMargins:
    """Margins configuration for simulation"""
    boundaries: List[float] = field(default_factory=list)  # positions
    values: List[MarginValue] = field(default_factory=list)
    
    def get_margin_at(self, position: float) -> Optional[MarginValue]:
        """Get margin value at given position"""
        if not self.values:
            return None
        
        if not self.boundaries:
            return self.values[0] if self.values else None
        
        for i, boundary in enumerate(self.boundaries):
            if position < boundary:
                return self.values[i] if i < len(self.values) else None
        
        return self.values[-1] if self.values else None


@dataclass
class ElectricalProfileValue:
    """Electrical profile at a position"""
    profile: Optional[str] = None
    handled: bool = True
    
    def to_dict(self) -> Dict:
        return {
            "profile": self.profile,
            "handled": self.handled
        }


@dataclass
class PowerRestrictionItem:
    """Power restriction along path"""
    from_position: float     # meters
    to_position: float       # meters
    restriction_code: str
    
    def to_dict(self) -> Dict:
        return {
            "from": self.from_position,
            "to": self.to_position,
            "value": self.restriction_code
        }


@dataclass
class SimulationPoint:
    """Single point in simulation results"""
    time: float              # seconds from start
    position: float          # meters from start
    speed: float             # m/s
    acceleration: float      # m/s²
    effort: float            # Newtons
    energy_consumed: float   # Joules
    
    def to_dict(self) -> Dict:
        return {
            "time": self.time,
            "position": self.position,
            "speed": self.speed,
            "acceleration": self.acceleration,
            "effort": self.effort,
            "energy_consumed": self.energy_consumed
        }


@dataclass
class SignalUpdate:
    """Signal state change during simulation"""
    signal_id: str
    time: float              # seconds from start
    position: float          # meters
    new_state: str           # aspect
    
    def to_dict(self) -> Dict:
        return {
            "signal_id": self.signal_id,
            "time": self.time,
            "position": self.position,
            "state": self.new_state
        }


@dataclass
class ZoneUpdate:
    """Zone occupancy change during simulation"""
    zone_id: str
    time: float              # seconds
    position: float          # meters
    is_entry: bool           # True=entering, False=leaving
    
    def to_dict(self) -> Dict:
        return {
            "zone": self.zone_id,
            "time": self.time,
            "offset": self.position,
            "is_entry": self.is_entry
        }


@dataclass
class ReportTrain:
    """Train report from simulation"""
    positions: List[float]           # meters
    times: List[float]               # seconds
    speeds: List[float]              # m/s
    energy_consumption: float        # kWh
    path_item_times: List[float]     # seconds at each path item
    
    def to_dict(self) -> Dict:
        return {
            "positions": self.positions,
            "times": self.times,
            "speeds": self.speeds,
            "energy_consumption": self.energy_consumption,
            "path_item_times": self.path_item_times
        }


@dataclass
class SimulationResult:
    """Complete simulation results"""
    base: ReportTrain                # Without margins
    provisional: ReportTrain         # With margins, before schedule constraints
    final: ReportTrain               # Final with all constraints
    mrsp: SpeedProfile               # Most Restrictive Speed Profile
    electrical_profiles: Dict[float, ElectricalProfileValue] = field(default_factory=dict)
    signal_updates: List[SignalUpdate] = field(default_factory=list)
    zone_updates: List[ZoneUpdate] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "base": self.base.to_dict(),
            "provisional": self.provisional.to_dict(),
            "final": self.final.to_dict(),
            "mrsp": self.mrsp.to_dict(),
            "electrical_profiles": {str(k): v.to_dict() for k, v in self.electrical_profiles.items()},
            "signal_updates": [su.to_dict() for su in self.signal_updates],
            "zone_updates": [zu.to_dict() for zu in self.zone_updates]
        }


class TrainSimulator:
    """
    Physics-based train simulation engine.
    
    Simulates train movement along a path considering:
    - Rolling stock physics (effort curves, resistance)
    - Speed limits and MRSP
    - Schedule constraints and margins
    - Energy consumption
    """
    
    def __init__(self, time_step: float = 1.0):
        """
        Initialize simulator.
        
        Args:
            time_step: Simulation time step in seconds
        """
        self.time_step = time_step
    
    def compute_mrsp(self, 
                     path: List[PathSegment],
                     rolling_stock: RollingStock,
                     speed_limit_tag: Optional[str] = None,
                     temporary_speed_limits: List[Tuple[float, float, float]] = None,
                     use_safety_ranges: bool = True) -> SpeedProfile:
        """
        Compute Most Restrictive Speed Profile.
        
        The MRSP is the minimum of all applicable speed limits at each position.
        
        Args:
            path: Path segments
            rolling_stock: Train rolling stock
            speed_limit_tag: Speed limit category tag
            temporary_speed_limits: List of (start, end, speed) tuples
            use_safety_ranges: Include safety speed ranges
        """
        positions = []
        speeds = []
        sources = []
        
        current_position = 0.0
        
        for segment in path:
            track_speed = segment.max_speed / 3.6  # Convert km/h to m/s
            rs_speed = rolling_stock.max_speed
            base_speed = min(track_speed, rs_speed)
            seg_end = current_position + segment.length

            # Split segment at any temporary speed limit boundaries that overlap it.
            breakpoints = {current_position, seg_end}
            if temporary_speed_limits:
                for tsl_start, tsl_end, _ in temporary_speed_limits:
                    if tsl_end > current_position and tsl_start < seg_end:
                        breakpoints.add(max(current_position, tsl_start))
                        breakpoints.add(min(seg_end, tsl_end))

            sorted_pts = sorted(breakpoints)
            for start_pt, end_pt in zip(sorted_pts, sorted_pts[1:]):
                mid = (start_pt + end_pt) / 2.0
                seg_speed = base_speed
                source = "track"
                if temporary_speed_limits:
                    for tsl_start, tsl_end, tsl_speed in temporary_speed_limits:
                        if tsl_start <= mid <= tsl_end and tsl_speed < seg_speed:
                            seg_speed = tsl_speed
                            source = "temporary_restriction"
                positions.append(start_pt)
                speeds.append(seg_speed)
                sources.append(source)

            current_position = seg_end
        
        # Add final position
        if positions and current_position != positions[-1]:
            positions.append(current_position)
            speeds.append(speeds[-1] if speeds else 0.0)
            sources.append(sources[-1] if sources else "track")
        
        return SpeedProfile(positions=positions, speeds=speeds, sources=sources)
    
    def simulate(self,
                 path: List[PathSegment],
                 rolling_stock: RollingStock,
                 schedule: List[SimulationScheduleItem] = None,
                 margins: SimulationMargins = None,
                 initial_speed: float = 0.0,
                 comfort: ComfortLevel = ComfortLevel.STANDARD,
                 constraint_distribution: ConstraintDistribution = ConstraintDistribution.STANDARD,
                 power_restrictions: List[PowerRestrictionItem] = None,
                 temporary_speed_limits: List[Tuple[float, float, float]] = None) -> SimulationResult:
        """
        Run full train simulation.
        
        Args:
            path: Path segments to simulate
            rolling_stock: Train rolling stock
            schedule: Schedule items (stops)
            margins: Timing margins
            initial_speed: Initial speed in m/s
            comfort: Comfort level
            constraint_distribution: How to distribute margins
            power_restrictions: Power restriction items
            temporary_speed_limits: Optional list of (start_m, end_m, speed_ms)
        """
        # Calculate total distance
        total_distance = sum(seg.length for seg in path)
        
        # Compute MRSP
        mrsp = self.compute_mrsp(
            path, rolling_stock, temporary_speed_limits=temporary_speed_limits
        )
        
        # Run base simulation (maximum effort, no margins)
        base_result = self._simulate_run(
            total_distance, rolling_stock, mrsp, 
            schedule, initial_speed, comfort, power_restrictions,
            use_margins=False
        )
        
        # Run provisional simulation (with margins)
        if margins and margins.values:
            provisional_result = self._apply_margins(base_result, margins, schedule)
        else:
            provisional_result = ReportTrain(
                positions=list(base_result.positions),
                times=list(base_result.times),
                speeds=list(base_result.speeds),
                energy_consumption=base_result.energy_consumption,
                path_item_times=list(base_result.path_item_times),
            )
        
        # Final simulation (with schedule constraints)
        final_result = provisional_result
        
        # Generate signal and zone updates from the final scheduled journey
        signal_updates = self._generate_signal_updates(path, final_result)
        zone_updates = self._generate_zone_updates(path, final_result, rolling_stock.length)
        
        return SimulationResult(
            base=base_result,
            provisional=provisional_result,
            final=final_result,
            mrsp=mrsp,
            signal_updates=signal_updates,
            zone_updates=zone_updates
        )

    def _apply_margins(
        self,
        base: ReportTrain,
        margins: SimulationMargins,
        schedule: List[SimulationScheduleItem] = None,
    ) -> ReportTrain:
        """Apply requested timing margins to running intervals while preserving stop dwell times."""
        if len(base.times) < 2:
            return base

        # Separate running time from stationary dwell time.
        running_time = 0.0
        for i in range(1, len(base.times)):
            dt = base.times[i] - base.times[i - 1]
            dp = base.positions[i] - base.positions[i - 1]
            if dp > 0:
                running_time += dt

        if running_time <= 0:
            return base

        # Calculate total extra margin seconds across margin zones or single margin value.
        if margins.boundaries and len(margins.values) > 1:
            extra_seconds = 0.0
            total_dist = base.positions[-1]
            zone_bounds = [0.0] + list(margins.boundaries) + [total_dist]
            for idx, (z_start, z_end) in enumerate(zip(zone_bounds, zone_bounds[1:])):
                if z_end <= z_start:
                    continue
                margin_val = margins.values[min(idx, len(margins.values) - 1)]
                zone_run = 0.0
                for i in range(1, len(base.times)):
                    dp = base.positions[i] - base.positions[i - 1]
                    if dp > 0 and z_start <= base.positions[i] <= z_end:
                        zone_run += base.times[i] - base.times[i - 1]
                extra_seconds += max(0.0, margin_val.calculate_margin_seconds(
                    (z_end - z_start) / 1000.0, zone_run
                ))
        else:
            margin_val = margins.values[0]
            extra_seconds = max(0.0, margin_val.calculate_margin_seconds(
                base.positions[-1] / 1000.0, running_time
            ))

        scale = (running_time + extra_seconds) / running_time
        new_times = [base.times[0]]
        new_speeds = [base.speeds[0]]
        for i in range(1, len(base.times)):
            dt = base.times[i] - base.times[i - 1]
            dp = base.positions[i] - base.positions[i - 1]
            if dp > 0:
                new_times.append(new_times[-1] + dt * scale)
                new_speeds.append(base.speeds[i] / scale if base.speeds[i] > 0 else 0.0)
            else:
                new_times.append(new_times[-1] + dt)
                new_speeds.append(base.speeds[i])

        schedule_positions = [item.position for item in (schedule or [])]
        path_item_times = []
        for pos in schedule_positions:
            idx = bisect_left(base.positions, pos)
            idx = min(idx, len(new_times) - 1)
            path_item_times.append(new_times[idx])

        return ReportTrain(
            positions=list(base.positions),
            times=new_times,
            speeds=new_speeds,
            energy_consumption=base.energy_consumption,
            path_item_times=path_item_times,
        )
    
    def _simulate_run(self,
                     total_distance: float,
                     rolling_stock: RollingStock,
                     mrsp: SpeedProfile,
                     schedule: List[SimulationScheduleItem] = None,
                     initial_speed: float = 0.0,
                     comfort: ComfortLevel = ComfortLevel.STANDARD,
                     power_restrictions: List[PowerRestrictionItem] = None,
                     use_margins: bool = False,
                     margins: SimulationMargins = None) -> ReportTrain:
        """
        Run a single simulation pass.
        """
        positions = [0.0]
        times = [0.0]
        speeds = [initial_speed]
        
        current_position = 0.0
        current_speed = initial_speed
        current_time = 0.0
        total_energy = 0.0
        
        schedule_items = list(schedule or [])
        schedule_positions = [item.position for item in schedule_items]
        path_item_times = []
        
        while current_position < total_distance:
            # Get target speed from MRSP
            target_speed = mrsp.get_speed_at(current_position)
            
            stop = next((item for item in schedule_items
                         if item.position > current_position and item.stop_duration), None)
            stop_position = stop.position if stop else total_distance
            stop_distance = stop_position - current_position
            # Keep a small approach speed and land exactly on the stop below.
            target_speed = min(target_speed, math.sqrt(2 * rolling_stock.const_gamma * stop_distance))
            if current_speed > target_speed:
                acceleration = -rolling_stock.const_gamma
            elif current_speed < target_speed:
                # Acceleration phase
                conditions = EffortCurveConditions(comfort=comfort)
                acceleration = rolling_stock.get_max_acceleration(
                    current_speed, 0.0, None, conditions
                )
            else:
                # Cruising
                acceleration = 0.0
            
            # Apply time step
            new_speed = min(target_speed, max(0.0, current_speed + acceleration * self.time_step))
            avg_speed = (current_speed + new_speed) / 2
            
            distance_step = min(stop_distance, avg_speed * self.time_step)
            if distance_step == stop_distance:
                new_speed = 0.0
            current_position += distance_step
            current_time += self.time_step
            current_speed = new_speed
            
            # Energy calculation (simplified)
            if acceleration > 0:
                effort = rolling_stock.get_tractive_effort(current_speed)
                energy_step = effort * distance_step
                total_energy += energy_step
            
            positions.append(current_position)
            times.append(current_time)
            speeds.append(current_speed)
            
            # Check schedule item times
            for idx, pos in enumerate(schedule_positions):
                if len(path_item_times) <= idx and current_position >= pos:
                    path_item_times.append(current_time)
            
            # Handle stops
            for item in schedule_items:
                if (abs(current_position - item.position) < 1.0 and 
                    current_speed < 0.1 and item.stop_duration):
                    # At stop - add dwell time
                    current_time += item.stop_duration
                    times.append(current_time)
                    positions.append(current_position)
                    speeds.append(0.0)
                    schedule_items.remove(item)
                    break
            
            if current_time > 86400 and current_position < total_distance:
                raise ValueError("Journey exceeds the 24-hour simulation limit")

        # Ensure all path items have times
        while len(path_item_times) < len(schedule_positions):
            path_item_times.append(current_time)
        
        return ReportTrain(
            positions=positions,
            times=times,
            speeds=speeds,
            energy_consumption=total_energy / 3_600_000,  # Convert to kWh
            path_item_times=path_item_times
        )
    
    def _generate_signal_updates(self, path: List[PathSegment], 
                                 result: ReportTrain) -> List[SignalUpdate]:
        """Generate signal state changes during simulation"""
        updates = []
        
        for segment in path:
            if segment.entry_signal_id:
                # Find when train reaches signal position
                for i, pos in enumerate(result.positions):
                    if pos >= segment.start_position:
                        updates.append(SignalUpdate(
                            signal_id=segment.entry_signal_id,
                            time=result.times[i],
                            position=pos,
                            new_state="VL"  # Proceed
                        ))
                        break
        
        return updates
    
    def _generate_zone_updates(self, path: List[PathSegment], 
                               result: ReportTrain,
                               train_length: float) -> List[ZoneUpdate]:
        """Generate zone occupancy changes"""
        updates = []
        
        offset = 0.0
        for segment in path:
            lengths = segment.block_lengths
            if not lengths and segment.block_section_ids:
                lengths = [segment.length / len(segment.block_section_ids)] * len(segment.block_section_ids)
            for block_id, length in zip(segment.block_section_ids, lengths):
                # At a dwell boundary the next block is entered on departure.
                entry = max(0, bisect_right(result.positions, offset) - 1)
                if result.positions[entry] < offset:
                    entry += 1
                offset += length
                clear = min(offset + train_length, result.positions[-1])
                exit_index = bisect_left(result.positions, clear)
                updates.append(ZoneUpdate(block_id, result.times[entry], offset - length, True))
                updates.append(ZoneUpdate(block_id, result.times[exit_index], clear, False))
            if not lengths:
                offset += segment.length
        return updates


def create_simulation_request(
    train_id: str,
    rolling_stock: RollingStock,
    path: List[PathSegment],
    start_time: datetime,
    schedule_items: List[Dict] = None,
    comfort: ComfortLevel = ComfortLevel.STANDARD,
    margin: Optional[MarginValue] = None
) -> Dict:
    """
    Create a simulation request similar to OSRD format.
    """
    schedule = []
    if schedule_items:
        for item in schedule_items:
            schedule.append(SimulationScheduleItem(
                position=item.get("position", 0),
                arrival=item.get("arrival"),
                stop_duration=item.get("stop_duration"),
                reception_signal=ReceptionSignal(item.get("reception_signal", "OPEN"))
            ))
    
    margins = None
    if margin:
        margins = SimulationMargins(values=[margin])
    
    return {
        "train_id": train_id,
        "rolling_stock_id": rolling_stock.id,
        "path": [seg.to_dict() for seg in path],
        "start_time": start_time.isoformat(),
        "schedule": [s.to_dict() for s in schedule],
        "comfort": comfort.value,
        "margins": margins,
        "constraint_distribution": ConstraintDistribution.STANDARD.value
    }
