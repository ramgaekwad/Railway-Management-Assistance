from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
import logging
import random

from .trains import Train, TrainSchedule, TrainStatus, TrainType, TrainCrew, TractionType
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
class ImpactMetrics:
    time_saved: float = 0.0  # minutes
    cost_saved: float = 0.0
    energy_saved: float = 0.0  # kWh
    passenger_satisfaction_increase: float = 0.0  # percentage
    safety_improvement: float = 0.0  # 0-1 score
    
    def to_dict(self) -> Dict:
        return {
            "time_saved": self.time_saved,
            "cost_saved": self.cost_saved,
            "energy_saved": self.energy_saved,
            "passenger_satisfaction_increase": self.passenger_satisfaction_increase,
            "safety_improvement": self.safety_improvement
        }

@dataclass
class Recommendation:
    id: str
    type: str  # platform_allocation, route_optimization, speed_advisory, crew_scheduling, maintenance_scheduling
    description: str
    confidence: float  # 0-1
    expected_improvement: str
    related_conflict: Optional[str] = None
    implementation_steps: List[str] = field(default_factory=list)
    estimated_impact: ImpactMetrics = field(default_factory=ImpactMetrics)
    auto_implementable: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "type": self.type,
            "description": self.description,
            "confidence": self.confidence,
            "expected_improvement": self.expected_improvement,
            "related_conflict": self.related_conflict,
            "implementation_steps": self.implementation_steps,
            "estimated_impact": self.estimated_impact.to_dict(),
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
        self._initialize_sample_data()
    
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
        self._create_sample_trains()
    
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
        
        # Create sample schedules
        self._create_sample_schedules()
    
    def _create_sample_schedules(self):
        """Create sample train schedules"""
        # This would typically come from database
        # For now, creating basic schedules
        pass
    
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
        
        # Use station's allocation strategy
        platform = station.allocate_platform(
            train.length,
            train.train_type.value,
            train.priority
        )
        
        if platform:
            # Mark platform as occupied
            platform.current_occupancy = PlatformOccupancy(
                train_id=train_id,
                occupied_since=datetime.now(),
                expected_departure=datetime.now() + timedelta(minutes=5),
                occupancy_percentage=min(100, (train.length / platform.max_train_length) * 100),
                platform_section="full"
            )
            logger.info(f"Allocated platform {platform.id} to train {train_id} at station {station_id}")
        else:
            logger.warning(f"No suitable platform available for train {train_id} at station {station_id}")
        
        return platform
    
    def release_platform(self, platform_id: str, station_id: str):
        """Release a platform when train departs"""
        if station_id not in self.stations:
            return
        
        station = self.stations[station_id]
        for platform in station.platforms:
            if platform.id == platform_id:
                platform.current_occupancy = None
                logger.info(f"Released platform {platform_id} at station {station_id}")
                break
    
    def update_train_position(self, train_id: str, station_id: str, progress: float) -> bool:
        """Update train position"""
        if train_id in self.trains:
            train = self.trains[train_id]
            train.current_station_id = station_id
            train.progress_on_track = progress
            logger.info(f"Updated position for train {train_id}: station={station_id}, progress={progress}")
            return True
        return False
    
    def update_train_speed(self, train_id: str, speed: float) -> bool:
        """Update train speed with physics validation"""
        if train_id in self.trains:
            train = self.trains[train_id]
            
            # Get current track max speed
            track_max = 120
            if train.current_track_id and train.current_track_id in self.tracks:
                track = self.tracks[train.current_track_id]
                track_max = track.get_effective_max_speed(
                    train.train_type.value,
                    self.weather.speed_restriction_factor
                )
            
            # Validate speed is achievable
            if train.can_accelerate_to(speed, track_max, self.weather.speed_restriction_factor):
                train.speed = min(speed, train.max_speed, track_max)
                logger.info(f"Updated speed for train {train_id}: {speed} km/h")
                return True
            else:
                logger.warning(f"Cannot set speed {speed} for train {train_id} - exceeds limits or brakes applied")
                return False
        return False
    
    def simulate_realistic_movement(self, delta_time: float = 1.0):
        """Simulate realistic train movement with physics and automatic block section control"""
        for train in self.trains.values():
            if train.speed > 0 and train.current_track_id:
                track = self.tracks.get(train.current_track_id)
                if not track:
                    continue
                
                # Calculate which block section the train is in
                current_block = self._get_train_block_section(train, track)
                
                # Update block section occupation
                if current_block:
                    if train.current_block_section_id != current_block.id:
                        # Release previous block
                        if train.current_block_section_id:
                            prev_block = self.block_sections.get(train.current_block_section_id)
                            if prev_block:
                                prev_block.release()
                                self._update_signals_for_block(prev_block)
                        
                        # Try to occupy new block
                        if current_block.can_enter(train.id):
                            current_block.occupy(train.id)
                            train.current_block_section_id = current_block.id
                            self._update_signals_for_block(current_block)
                            logger.info(f"Train {train.id} entered block section {current_block.id}")
                        else:
                            # Block occupied - apply ATP
                            self._apply_automatic_train_protection(train, current_block)
                            continue
                
                # Check signal ahead
                signal_ahead = self._get_signal_ahead(train, track)
                if signal_ahead:
                    if signal_ahead.aspect == "red":
                        # Red signal - emergency brake
                        train.apply_brakes(emergency=True)
                        train.speed = max(0, train.speed - (train.deceleration * 3.6 * delta_time))
                        logger.warning(f"Train {train.id} stopping at red signal {signal_ahead.id}")
                        continue
                    elif signal_ahead.aspect == "yellow":
                        # Yellow signal - prepare to stop
                        if train.speed > 60:  # Reduce to cautionary speed
                            train.apply_brakes(emergency=False)
                            train.speed = max(60, train.speed - (train.deceleration * 2.0 * delta_time))
                        train.release_brakes()
                    elif signal_ahead.aspect == "double_yellow":
                        # Advance caution - slight reduction
                        if train.speed > train.max_speed * 0.8:
                            train.speed = train.max_speed * 0.8
                
                # Calculate actual acceleration based on physics
                accel = train.calculate_acceleration(
                    gradient=track.gradient,
                    weather_factor=self.weather.speed_restriction_factor
                )
                
                # Update speed
                new_speed = train.speed + (accel * 3.6 * delta_time)  # Convert m/s² to km/h
                track_max = track.get_effective_max_speed(
                    train.train_type.value,
                    self.weather.speed_restriction_factor
                )
                train.speed = max(0, min(new_speed, train.max_speed, track_max))
                
                # Update position
                distance_traveled = (train.speed / 3.6) * delta_time  # meters
                progress_increment = distance_traveled / track.length
                train.progress_on_track += progress_increment
                
                # Update fuel consumption
                train.update_fuel_consumption(delta_time)
                
                # Update crew duty hours
                if train.crew:
                    train.crew.update_duty_hours()
                
                # Check if train reached end of track
                if train.progress_on_track >= 1.0:
                    # Release current block
                    if train.current_block_section_id:
                        block = self.block_sections.get(train.current_block_section_id)
                        if block:
                            block.release()
                            self._update_signals_for_block(block)
                    
                    train.progress_on_track = 0.0
                    train.current_station_id = track.end_station_id
                    train.current_track_id = None
                    train.current_block_section_id = None
                    train.speed = 0.0
                    logger.info(f"Train {train.id} arrived at station {track.end_station_id}")
    
    def _get_train_block_section(self, train: Train, track: Track) -> Optional[BlockSection]:
        """Determine which block section a train is currently in"""
        position_meters = train.progress_on_track * track.length
        
        accumulated_length = 0
        for block in track.block_sections:
            if accumulated_length <= position_meters < accumulated_length + block.length:
                return block
            accumulated_length += block.length
        
        return None
    
    def _get_signal_ahead(self, train: Train, track: Track) -> Optional[Signal]:
        """Get the next signal ahead of the train"""
        position_meters = train.progress_on_track * track.length
        
        # Find nearest signal ahead
        signals_ahead = [s for s in track.signals if s.position > position_meters]
        if signals_ahead:
            return min(signals_ahead, key=lambda s: s.position)
        return None
    
    def _update_signals_for_block(self, block: BlockSection):
        """Update signal aspects based on block occupation (4-aspect signaling)"""
        # Find track containing this block
        track = self.tracks.get(block.track_id)
        if not track:
            return
        
        # Find signal controlling this block
        controlling_signal = None
        for signal in track.signals:
            if signal.controls_block_section == block.id:
                controlling_signal = signal
                break
        
        if not controlling_signal:
            return
        
        # Update signal aspect based on block occupation
        if block.is_occupied:
            controlling_signal.aspect = "red"
            logger.info(f"Signal {controlling_signal.id} set to RED (block {block.id} occupied)")
        else:
            # Check next block section
            next_block = None
            if block.next_block_section_id:
                next_block = self.block_sections.get(block.next_block_section_id)
            
            if next_block and next_block.is_occupied:
                controlling_signal.aspect = "yellow"
                logger.info(f"Signal {controlling_signal.id} set to YELLOW (next block occupied)")
            else:
                controlling_signal.aspect = "green"
                logger.info(f"Signal {controlling_signal.id} set to GREEN (clear ahead)")
    
    def _apply_automatic_train_protection(self, train: Train, occupied_block: BlockSection):
        """Apply ATP to prevent train from entering occupied block"""
        logger.critical(f"ATP ACTIVATED: Train {train.id} prevented from entering occupied block {occupied_block.id}")
        
        # Emergency braking
        train.apply_brakes(emergency=True)
        
        # Calculate braking distance
        braking_distance = train.calculate_braking_distance(train.speed)
        
        # If braking distance is insufficient, reduce speed immediately
        safe_speed = max(0, train.speed * 0.5)
        train.speed = safe_speed
        
        # Set status
        train.status = TrainStatus.DELAYED
        train.delay_minutes += 5
    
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
                
            # Check if station has enough platforms
            available_platforms = sum(1 for p in station.platforms if p.is_available())
            if len(trains) > available_platforms:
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
        """Generate AI-powered recommendations for traffic optimization"""
        recommendations = []
        conflicts = self.detect_conflicts()
        
        # Platform allocation optimization
        for station in self.stations.values():
            utilization = station.get_current_platform_utilization()
            if utilization > 80:
                impact = ImpactMetrics(
                    time_saved=10.0,
                    cost_saved=5000.0,
                    passenger_satisfaction_increase=15.0,
                    safety_improvement=0.2
                )
                rec = Recommendation(
                    id=f"rec_platform_{station.id}",
                    type="platform_allocation",
                    description=f"High platform utilization at {station.name} ({utilization:.1f}%). Implement dynamic platform allocation.",
                    confidence=0.88,
                    expected_improvement=f"Reduce average waiting time by {impact.time_saved} minutes",
                    implementation_steps=[
                        "Enable dynamic allocation algorithm",
                        "Prioritize express trains for longer platforms",
                        "Use bay platforms for terminating trains",
                        "Coordinate with adjacent stations"
                    ],
                    estimated_impact=impact,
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
                            impact = ImpactMetrics(
                                time_saved=2.0,
                                energy_saved=150.0,
                                safety_improvement=0.4
                            )
                            rec = Recommendation(
                                id=f"rec_speed_{train.id}",
                                type="speed_advisory",
                                description=f"Reduce speed of {train.name} to {int(optimal_speed * 0.85)} km/h for weather conditions",
                                confidence=0.92,
                                expected_improvement=f"Improve safety margin by 40% with minimal delay",
                                implementation_steps=[
                                    f"Gradual deceleration to {int(optimal_speed * 0.85)} km/h",
                                    "Monitor adhesion conditions",
                                    "Alert driver of optimal speed"
                                ],
                                estimated_impact=impact,
                                auto_implementable=train.has_atp
                            )
                            recommendations.append(rec.to_dict())
        
        # Conflict-based recommendations
        for conflict in conflicts:
            if conflict["type"] == ConflictType.PLATFORM_CONFLICT:
                impact = ImpactMetrics(
                    time_saved=5.0,
                    cost_saved=2000.0,
                    passenger_satisfaction_increase=10.0,
                    safety_improvement=0.1
                )
                rec = Recommendation(
                    id=f"rec_conflict_{conflict['id']}",
                    type="platform_allocation",
                    description=f"Resolve platform conflict: {conflict['description']}",
                    confidence=0.85,
                    expected_improvement=f"Eliminate conflict and reduce delay by {conflict['estimated_delay_impact']} minutes",
                    related_conflict=conflict["id"],
                    implementation_steps=conflict["resolution_options"],
                    estimated_impact=impact,
                    auto_implementable=conflict.get("auto_resolution_possible", False)
                )
                recommendations.append(rec.to_dict())
        
        # Route optimization for freight trains
        freight_trains = [t for t in self.trains.values() if t.train_type == TrainType.FREIGHT]
        for train in freight_trains:
            if train.priority < 5:  # Low priority freight
                impact = ImpactMetrics(
                    time_saved=15.0,
                    energy_saved=500.0,
                    cost_saved=8000.0
                )
                rec = Recommendation(
                    id=f"rec_route_{train.id}",
                    type="route_optimization",
                    description=f"Reroute {train.name} via goods line to avoid passenger train conflicts",
                    confidence=0.78,
                    expected_improvement="Improve passenger train punctuality by 12%",
                    implementation_steps=[
                        "Check goods line availability",
                        "Calculate alternate route timings",
                        "Coordinate with junction points",
                        "Update train schedule"
                    ],
                    estimated_impact=impact,
                    auto_implementable=False
                )
                recommendations.append(rec.to_dict())
        
        # Crew management recommendations
        for train in self.trains.values():
            if train.crew and train.crew.hours_on_duty > train.crew.max_duty_hours * 0.8:
                impact = ImpactMetrics(
                    safety_improvement=0.6,
                    cost_saved=15000.0
                )
                rec = Recommendation(
                    id=f"rec_crew_{train.id}",
                    type="crew_scheduling",
                    description=f"Arrange relief crew for {train.name} - driver {train.crew.driver_name} approaching duty limit",
                    confidence=0.95,
                    expected_improvement="Prevent duty hour violation and ensure safety compliance",
                    implementation_steps=[
                        f"Contact relief crew at next major station",
                        "Prepare handover documentation",
                        "Brief relief crew on current status",
                        "Arrange crew transportation"
                    ],
                    estimated_impact=impact,
                    auto_implementable=False
                )
                recommendations.append(rec.to_dict())
        
        # Energy optimization
        express_trains = [t for t in self.trains.values() if t.train_type in [TrainType.EXPRESS, TrainType.SUPERFAST]]
        for train in express_trains:
            if train.traction_type in [TractionType.ELECTRIC_AC, TractionType.ELECTRIC_DC]:
                impact = ImpactMetrics(
                    energy_saved=800.0,
                    cost_saved=4000.0,
                    passenger_satisfaction_increase=5.0
                )
                rec = Recommendation(
                    id=f"rec_energy_{train.id}",
                    type="route_optimization",
                    description=f"Enable regenerative braking for {train.name} on downhill sections",
                    confidence=0.87,
                    expected_improvement="Save 15-20% energy on gradient sections",
                    implementation_steps=[
                        "Identify upcoming gradient sections",
                        "Activate regenerative mode before descent",
                        "Monitor power feedback to grid",
                        "Optimize coasting sections"
                    ],
                    estimated_impact=impact,
                    auto_implementable=train.brake_type == "regenerative"
                )
                recommendations.append(rec.to_dict())
        
        return recommendations
