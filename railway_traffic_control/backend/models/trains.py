from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from enum import Enum
import math

class TrainType(Enum):
    EXPRESS = "express"
    LOCAL = "local"
    FREIGHT = "freight"
    MAINTENANCE = "maintenance"
    SUPERFAST = "superfast"
    MAIL_EXPRESS = "mail_express"

class TrainStatus(Enum):
    STOPPED = "stopped"
    RUNNING = "running"
    EMERGENCY_STOP = "emergency_stop"
    ARRIVED = "arrived"

class TractionType(Enum):
    DIESEL = "diesel"
    ELECTRIC_AC = "electric_ac"
    ELECTRIC_DC = "electric_dc"
    STEAM = "steam"
    HYBRID = "hybrid"

@dataclass
class TrainCrew:
    driver_id: str
    driver_name: str
    guard_id: Optional[str] = None
    guard_name: Optional[str] = None
    duty_start_time: datetime = field(default_factory=datetime.now)
    duty_end_time: Optional[datetime] = None
    hours_on_duty: float = 0.0
    max_duty_hours: float = 10.0
    is_fit_for_duty: bool = True
    certifications: List[str] = field(default_factory=list)
    
    def update_duty_hours(self):
        """Update hours on duty"""
        if self.duty_end_time:
            self.hours_on_duty = (self.duty_end_time - self.duty_start_time).total_seconds() / 3600
        else:
            self.hours_on_duty = (datetime.now() - self.duty_start_time).total_seconds() / 3600
        
        if self.hours_on_duty >= self.max_duty_hours:
            self.is_fit_for_duty = False
    
    def to_dict(self) -> Dict:
        return {
            "driver_id": self.driver_id,
            "driver_name": self.driver_name,
            "guard_id": self.guard_id,
            "guard_name": self.guard_name,
            "duty_start_time": self.duty_start_time.isoformat(),
            "duty_end_time": self.duty_end_time.isoformat() if self.duty_end_time else None,
            "hours_on_duty": self.hours_on_duty,
            "max_duty_hours": self.max_duty_hours,
            "is_fit_for_duty": self.is_fit_for_duty,
            "certifications": self.certifications
        }

@dataclass
class ScheduleStop:
    station_id: str
    planned_arrival: datetime
    planned_departure: datetime
    actual_arrival: Optional[datetime] = None
    actual_departure: Optional[datetime] = None
    platform_id: Optional[str] = None
    dwell_time: int = 60  # seconds
    is_technical_stop: bool = False
    passenger_count_boarding: int = 0
    passenger_count_alighting: int = 0
    stop_type: str = "scheduled"  # scheduled, conditional, flag_stop, technical
    commercial_stop: bool = True
    
    def to_dict(self) -> Dict:
        return {
            "station_id": self.station_id,
            "planned_arrival": self.planned_arrival.isoformat(),
            "planned_departure": self.planned_departure.isoformat(),
            "actual_arrival": self.actual_arrival.isoformat() if self.actual_arrival else None,
            "actual_departure": self.actual_departure.isoformat() if self.actual_departure else None,
            "platform_id": self.platform_id,
            "dwell_time": self.dwell_time,
            "is_technical_stop": self.is_technical_stop,
            "passenger_count_boarding": self.passenger_count_boarding,
            "passenger_count_alighting": self.passenger_count_alighting,
            "stop_type": self.stop_type,
            "commercial_stop": self.commercial_stop
        }

@dataclass
class AlternateRoute:
    id: str
    name: str
    reason: str  # diversion, maintenance, congestion, emergency
    via_stations: List[str] = field(default_factory=list)
    additional_distance: float = 0.0
    additional_time: int = 0  # minutes
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "reason": self.reason,
            "via_stations": self.via_stations,
            "additional_distance": self.additional_distance,
            "additional_time": self.additional_time
        }

@dataclass
class TrainSchedule:
    id: str
    train_id: str
    route_name: str
    stops: List[ScheduleStop] = field(default_factory=list)
    alternate_routes: List[AlternateRoute] = field(default_factory=list)
    scheduled_distance: float = 0.0
    scheduled_duration: int = 0  # minutes
    days_of_operation: List[str] = field(default_factory=list)
    service_class: str = "mail_express"
    via_station_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "train_id": self.train_id,
            "route_name": self.route_name,
            "via_station_id": self.via_station_id,
            "stops": [stop.to_dict() for stop in self.stops],
            "alternate_routes": [route.to_dict() for route in self.alternate_routes],
            "scheduled_distance": self.scheduled_distance,
            "scheduled_duration": self.scheduled_duration,
            "days_of_operation": self.days_of_operation,
            "service_class": self.service_class
        }

@dataclass
class Train:
    id: str
    name: str
    train_type: TrainType
    priority: int  # 1-10, higher is more priority
    current_station_id: Optional[str] = None
    current_track_id: Optional[str] = None
    current_block_section_id: Optional[str] = None
    occupied_block_ids: List[str] = field(default_factory=list)
    progress_on_track: float = 0.0  # 0.0 to 1.0
    speed: float = 0.0  # km/h
    status: TrainStatus = TrainStatus.STOPPED
    delay_minutes: int = 0
    max_speed: float = 120  # km/h
    length: float = 200.0  # meters
    
    # Realistic physics
    acceleration: float = 0.5  # m/sÂ²
    deceleration: float = 0.8  # m/sÂ²
    mass: float = 800.0  # tonnes
    axle_load: float = 20.0  # tonnes
    power: float = 5000.0  # kW
    
    # Operational details
    crew: Optional[TrainCrew] = None
    fuel_level: float = 100.0  # percentage
    traction_type: TractionType = TractionType.ELECTRIC_AC
    brake_type: str = "air"  # vacuum, air, regenerative
    
    # Capacity
    passenger_capacity: int = 0
    current_passengers: int = 0
    cargo_weight: float = 0.0  # tonnes
    
    # Safety systems
    has_atp: bool = False
    has_aws: bool = True
    cab_signaling: bool = False
    
    # Real-time status
    next_station_id: Optional[str] = None
    eta_next_station: Optional[datetime] = None
    distance_to_next_station: float = 0.0  # meters
    brake_status: str = "released"  # released, applied, emergency
    door_status: str = "closed"  # closed, open_left, open_right, open_both
    headlight_status: bool = True
    
    # Performance metrics
    energy_consumption: float = 0.0  # kWh or liters
    average_speed: float = 0.0
    on_time_performance: float = 95.0  # percentage
    brake_percentage: float = 100.0
    adhesion_factor: float = 1.0  # weather dependent
    
    train_number: Optional[str] = None
    rolling_stock_id: Optional[str] = None
    allocated_platform_id: Optional[str] = None
    leg_index: int = 0
    dwell_remaining: float = 0.0
    target_speed: Optional[float] = None
    tail_overhang_m: float = 0.0
    tail_arrival_track_id: Optional[str] = None
    tail_arrival_forward: bool = True

    def calculate_acceleration(self, gradient: float = 0.0, weather_factor: float = 1.0) -> float:
        """Calculate realistic acceleration considering physics"""
        # F = ma, considering gradient and adhesion
        # Simplified physics model
        gravity = 9.81  # m/sÂ²
        gradient_resistance = self.mass * gravity * (gradient / 100)
        
        # Tractive effort from power
        if self.speed > 0:
            tractive_effort = (self.power * 1000) / (self.speed / 3.6)  # Convert km/h to m/s
        else:
            tractive_effort = self.power * 100  # Starting tractive effort
        
        # Net force
        net_force = tractive_effort - gradient_resistance
        
        # Acceleration = Force / Mass
        calculated_accel = (net_force / (self.mass * 1000)) * self.adhesion_factor * weather_factor
        
        return min(calculated_accel, self.acceleration)
    
    def calculate_braking_distance(self, from_speed: float) -> float:
        """Calculate braking distance in meters"""
        # vÂ² = uÂ² + 2as, where v=0 (stopped)
        # s = uÂ² / (2a)
        speed_ms = from_speed / 3.6  # Convert km/h to m/s
        distance = (speed_ms ** 2) / (2 * self.deceleration)
        return distance
    
    def update_fuel_consumption(self, time_seconds: float):
        """Update fuel/energy consumption based on power usage"""
        if self.traction_type == TractionType.DIESEL:
            # Diesel consumption: roughly 0.2-0.3 liters per kWh
            fuel_used = (self.power * time_seconds / 3600) * 0.25  # liters
            self.fuel_level = max(0, self.fuel_level - (fuel_used / 5000) * 100)  # Assuming 5000L tank
        elif self.traction_type in [TractionType.ELECTRIC_AC, TractionType.ELECTRIC_DC]:
            # Electric consumption in kWh
            energy_used = self.power * time_seconds / 3600
            self.energy_consumption += energy_used
    
    def can_accelerate_to(self, target_speed: float, track_max_speed: int, weather_factor: float = 1.0) -> bool:
        """Check if train can safely accelerate to target speed"""
        effective_max = min(self.max_speed, track_max_speed) * weather_factor
        return target_speed <= effective_max and self.brake_status == "released"
    
    def apply_brakes(self, emergency: bool = False):
        """Apply train brakes"""
        if emergency:
            self.brake_status = "emergency"
            self.deceleration = 1.2  # Higher deceleration for emergency
        else:
            self.brake_status = "applied"
    
    def release_brakes(self):
        """Release train brakes"""
        self.brake_status = "released"
        self.deceleration = 0.8  # Normal deceleration
    
    def update_eta(self, distance_remaining: float):
        """Calculate and update ETA to next station"""
        if self.speed > 0:
            # Account for acceleration/deceleration
            time_hours = distance_remaining / (self.speed * 1000)  # Convert km to m
            self.eta_next_station = datetime.now() + timedelta(hours=time_hours)
        else:
            self.eta_next_station = None
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.train_type.value,
            "train_number": self.train_number,
            "priority": self.priority,
            "current_station_id": self.current_station_id,
            "current_track_id": self.current_track_id,
            "current_block_section_id": self.current_block_section_id,
            "occupied_block_ids": self.occupied_block_ids,
            "progress_on_track": self.progress_on_track,
            "speed": self.speed,
            "status": self.status.value,
            "delay_minutes": self.delay_minutes,
            "max_speed": self.max_speed,
            "length": self.length,
            "acceleration": self.acceleration,
            "deceleration": self.deceleration,
            "mass": self.mass,
            "axle_load": self.axle_load,
            "power": self.power,
            "crew": self.crew.to_dict() if self.crew else None,
            "fuel_level": self.fuel_level,
            "traction_type": self.traction_type.value,
            "brake_type": self.brake_type,
            "passenger_capacity": self.passenger_capacity,
            "current_passengers": self.current_passengers,
            "cargo_weight": self.cargo_weight,
            "has_atp": self.has_atp,
            "has_aws": self.has_aws,
            "cab_signaling": self.cab_signaling,
            "next_station_id": self.next_station_id,
            "eta_next_station": self.eta_next_station.isoformat() if self.eta_next_station else None,
            "distance_to_next_station": self.distance_to_next_station,
            "brake_status": self.brake_status,
            "door_status": self.door_status,
            "headlight_status": self.headlight_status,
            "energy_consumption": self.energy_consumption,
            "average_speed": self.average_speed,
            "on_time_performance": self.on_time_performance,
            "brake_percentage": self.brake_percentage,
            "adhesion_factor": self.adhesion_factor,
            "rolling_stock_id": self.rolling_stock_id,
            "allocated_platform_id": self.allocated_platform_id,
            "tail_overhang_m": self.tail_overhang_m,
            "tail_arrival_track_id": self.tail_arrival_track_id,
        }
    
    def get_current_delay(self, schedule: TrainSchedule) -> int:
        """Calculate current delay based on schedule"""
        # Implementation for delay calculation
        return self.delay_minutes


# --- Consolidated Rolling Stock & Effort Profiles ---

class TractionMode(Enum):
    """Traction modes supported by rolling stock"""
    THERMAL = "thermal"
    ELECTRIC_1500V_DC = "1500V"
    ELECTRIC_25000V_AC = "25000V"
    ELECTRIC_3000V_DC = "3000V"
    DUAL_MODE = "dual_mode"
    BATTERY = "battery"


class ComfortLevel(Enum):
    """Train comfort levels affecting acceleration behavior"""
    STANDARD = "STANDARD"
    AIR_CONDITIONING = "AIR_CONDITIONING"
    HEATING = "HEATING"


class LoadingGaugeType(Enum):
    """Loading gauge types for track compatibility"""
    G1 = "G1"
    GA = "GA"
    GB = "GB"
    GB1 = "GB1"
    GC = "GC"
    FR3_3 = "FR3.3"
    FR3_3_GB_G2 = "FR3.3/GB/G2"
    GLOTT = "GLOTT"


class SignalingSystem(Enum):
    """Supported signaling systems"""
    BAL = "BAL"           # French block system
    BAPR = "BAPR"         # Block Automatique Ã  PermissivitÃ© Restreinte
    TVM300 = "TVM300"     # Transmission Voie-Machine 300
    TVM430 = "TVM430"     # Transmission Voie-Machine 430
    ETCS_LEVEL1 = "ETCS_LEVEL1"
    ETCS_LEVEL2 = "ETCS_LEVEL2"
    AUTOMATIC_BLOCK = "AUTOMATIC_BLOCK"
    ABSOLUTE_BLOCK = "ABSOLUTE_BLOCK"


@dataclass
class EffortCurvePoint:
    """Single point on an effort curve"""
    speed: float           # m/s
    max_effort: float      # Newtons
    
    def to_dict(self) -> Dict:
        return {
            "speed": self.speed,
            "max_effort": self.max_effort
        }


@dataclass
class EffortCurveConditions:
    """Conditions for applying a specific effort curve"""
    comfort: Optional[ComfortLevel] = None
    electrical_profile_level: Optional[str] = None
    power_restriction_code: Optional[str] = None
    
    def matches(self, other: 'EffortCurveConditions') -> bool:
        """Check if conditions match"""
        if self.comfort is not None and other.comfort != self.comfort:
            return False
        if self.electrical_profile_level is not None and other.electrical_profile_level != self.electrical_profile_level:
            return False
        if self.power_restriction_code is not None and other.power_restriction_code != self.power_restriction_code:
            return False
        return True
    
    def to_dict(self) -> Dict:
        return {
            "comfort": self.comfort.value if self.comfort else None,
            "electrical_profile_level": self.electrical_profile_level,
            "power_restriction_code": self.power_restriction_code
        }


@dataclass
class EffortCurve:
    """Effort curve mapping speed to maximum tractive effort"""
    speeds: List[float]           # m/s
    max_efforts: List[float]      # Newtons
    conditions: Optional[EffortCurveConditions] = None
    
    def get_effort_at_speed(self, speed: float) -> float:
        """Interpolate effort at given speed"""
        if speed <= self.speeds[0]:
            return self.max_efforts[0]
        if speed >= self.speeds[-1]:
            return self.max_efforts[-1]
        
        # Linear interpolation
        for i in range(len(self.speeds) - 1):
            if self.speeds[i] <= speed <= self.speeds[i + 1]:
                ratio = (speed - self.speeds[i]) / (self.speeds[i + 1] - self.speeds[i])
                return self.max_efforts[i] + ratio * (self.max_efforts[i + 1] - self.max_efforts[i])
        
        return 0.0
    
    def to_dict(self) -> Dict:
        return {
            "speeds": self.speeds,
            "max_efforts": self.max_efforts,
            "conditions": self.conditions.to_dict() if self.conditions else None
        }


@dataclass
class ModeEffortCurves:
    """Effort curves for a specific traction mode"""
    is_electric: bool
    default_curve: EffortCurve
    conditional_curves: List[EffortCurve] = field(default_factory=list)
    
    def get_curve(self, conditions: EffortCurveConditions) -> EffortCurve:
        """Get the effort curve matching the given conditions"""
        for curve in self.conditional_curves:
            if curve.conditions and curve.conditions.matches(conditions):
                return curve
        return self.default_curve
    
    def to_dict(self) -> Dict:
        return {
            "is_electric": self.is_electric,
            "default_curve": self.default_curve.to_dict(),
            "conditional_curves": [c.to_dict() for c in self.conditional_curves]
        }


@dataclass
class RollingResistance:
    """Davis formula coefficients: F = A + B*v + C*vÂ²"""
    A: float  # Constant term (Newtons)
    B: float  # Linear term (N/(m/s))
    C: float  # Quadratic term (N/(m/s)Â²)
    
    def calculate_resistance(self, speed: float) -> float:
        """Calculate rolling resistance at given speed (m/s)"""
        return self.A + self.B * speed + self.C * speed * speed
    
    def to_dict(self) -> Dict:
        return {
            "A": self.A,
            "B": self.B,
            "C": self.C
        }


@dataclass
class ETCSBrakeParams:
    """ETCS/ERTMS braking parameters"""
    A_brake_emergency: float       # Emergency brake deceleration (m/sÂ²)
    A_brake_service: float         # Service brake deceleration (m/sÂ²)
    A_brake_normal: float          # Normal brake deceleration (m/sÂ²)
    T_brake_emergency: float       # Brake build-up time emergency (s)
    T_brake_service: float         # Brake build-up time service (s)
    gradient_acceleration: float   # Gradient acceleration factor
    
    def to_dict(self) -> Dict:
        return {
            "A_brake_emergency": self.A_brake_emergency,
            "A_brake_service": self.A_brake_service,
            "A_brake_normal": self.A_brake_normal,
            "T_brake_emergency": self.T_brake_emergency,
            "T_brake_service": self.T_brake_service,
            "gradient_acceleration": self.gradient_acceleration
        }


@dataclass
class EnergySource:
    """Energy source for the rolling stock"""
    energy_type: str  # electric, diesel, battery, hydrogen
    efficiency: float  # 0-1
    max_input_power: float  # kW
    max_output_power: float  # kW
    energy_capacity: Optional[float] = None  # kWh for battery/hydrogen
    
    def to_dict(self) -> Dict:
        return {
            "energy_type": self.energy_type,
            "efficiency": self.efficiency,
            "max_input_power": self.max_input_power,
            "max_output_power": self.max_output_power,
            "energy_capacity": self.energy_capacity
        }


@dataclass
class RollingStock:
    """
    Comprehensive rolling stock model inspired by OSRD.
    
    Includes physics parameters, effort curves, power restrictions,
    and electrical profile handling for realistic simulation.
    """
    id: str
    name: str
    
    # Physical dimensions
    length: float              # meters
    mass: float               # kg
    max_speed: float          # m/s
    
    # Rolling resistance (Davis formula)
    rolling_resistance: RollingResistance
    
    # Acceleration parameters
    startup_time: float        # seconds to start accelerating
    startup_acceleration: float  # max acceleration during startup (m/sÂ²)
    comfort_acceleration: float  # max acceleration for comfort (m/sÂ²)
    const_gamma: float         # constant braking deceleration (m/sÂ²)
    
    # Inertia
    inertia_coefficient: float  # typically 1.05-1.1
    
    # Effort curves by traction mode
    effort_curves: Dict[str, ModeEffortCurves] = field(default_factory=dict)
    default_mode: str = "thermal"
    
    # Power
    base_power_class: Optional[str] = None
    power_restrictions: Dict[str, str] = field(default_factory=dict)  # code -> power class
    
    # Electrical parameters
    electrical_power_startup_time: Optional[float] = None  # seconds
    raise_pantograph_time: Optional[float] = None  # seconds
    energy_sources: List[EnergySource] = field(default_factory=list)
    
    # Loading and compatibility
    loading_gauge: LoadingGaugeType = LoadingGaugeType.G1
    supported_signaling_systems: List[SignalingSystem] = field(default_factory=list)
    supported_electrifications: List[str] = field(default_factory=list)
    
    # ETCS parameters
    etcs_brake_params: Optional[ETCSBrakeParams] = None
    
    # Metadata
    category: str = "passenger"  # passenger, freight, high_speed, commuter
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    
    def get_effective_mass(self) -> float:
        """Get effective mass including inertia"""
        return self.mass * self.inertia_coefficient
    
    def get_tractive_effort(self, speed: float, mode: str = None, 
                           conditions: EffortCurveConditions = None) -> float:
        """Get tractive effort at given speed and conditions"""
        use_mode = mode or self.default_mode
        if use_mode not in self.effort_curves:
            return 0.0
        
        mode_curves = self.effort_curves[use_mode]
        if conditions:
            curve = mode_curves.get_curve(conditions)
        else:
            curve = mode_curves.default_curve
        
        return curve.get_effort_at_speed(speed)
    
    def get_max_acceleration(self, speed: float, grade: float = 0.0,
                            mode: str = None, conditions: EffortCurveConditions = None) -> float:
        """
        Calculate maximum acceleration at given speed and grade.
        
        Args:
            speed: Current speed (m/s)
            grade: Track grade (positive = uphill, in â€°)
            mode: Traction mode
            conditions: Effort curve conditions
        """
        # Get tractive effort
        effort = self.get_tractive_effort(speed, mode, conditions)
        
        # Get resistance
        resistance = self.rolling_resistance.calculate_resistance(speed)
        
        # Grade resistance (F = m * g * sin(grade))
        # For small angles, sin(gradeâ€°/1000) â‰ˆ grade/1000
        grade_force = self.mass * 9.81 * (grade / 1000.0)
        
        # Net force and acceleration
        net_force = effort - resistance - grade_force
        acceleration = net_force / self.get_effective_mass()
        
        # Limit by comfort acceleration
        return min(acceleration, self.comfort_acceleration)
    
    def get_braking_distance(self, initial_speed: float, final_speed: float = 0.0,
                            grade: float = 0.0, brake_type: str = "service") -> float:
        """
        Calculate braking distance.
        
        Args:
            initial_speed: Initial speed (m/s)
            final_speed: Target speed (m/s)
            grade: Track grade (â€°)
            brake_type: "emergency", "service", or "normal"
        """
        if self.etcs_brake_params:
            if brake_type == "emergency":
                decel = self.etcs_brake_params.A_brake_emergency
            elif brake_type == "service":
                decel = self.etcs_brake_params.A_brake_service
            else:
                decel = self.etcs_brake_params.A_brake_normal
        else:
            decel = self.const_gamma
        
        # Adjust for grade (downhill increases braking distance)
        grade_accel = 9.81 * (grade / 1000.0)
        effective_decel = decel - grade_accel
        
        if effective_decel <= 0:
            return float('inf')  # Cannot stop on steep downhill
        
        # s = (v1Â² - v2Â²) / (2 * a)
        distance = (initial_speed**2 - final_speed**2) / (2 * effective_decel)
        return distance
    
    def calculate_energy_consumption(self, distance: float, avg_speed: float,
                                    grade_profile: List[Tuple[float, float]] = None) -> float:
        """
        Estimate energy consumption for a journey.
        
        Args:
            distance: Journey distance (m)
            avg_speed: Average speed (m/s)
            grade_profile: List of (distance, grade) tuples
        
        Returns:
            Energy consumption in kWh
        """
        # Simplified calculation
        # Energy = Work done against resistance + potential energy change
        
        resistance = self.rolling_resistance.calculate_resistance(avg_speed)
        resistance_work = resistance * distance
        
        # Add potential energy if grade profile provided
        potential_energy = 0.0
        if grade_profile:
            total_climb = sum(
                max(0, grade / 1000.0) * dist 
                for dist, grade in grade_profile
            )
            potential_energy = self.mass * 9.81 * total_climb
        
        total_joules = resistance_work + potential_energy
        
        # Apply efficiency (assume 75% for electric, 35% for diesel)
        efficiency = 0.75 if self.is_electric() else 0.35
        energy_input_joules = total_joules / efficiency
        
        # Convert to kWh
        return energy_input_joules / 3_600_000
    
    def is_electric(self) -> bool:
        """Check if rolling stock has electric traction"""
        for mode_curves in self.effort_curves.values():
            if mode_curves.is_electric:
                return True
        return False
    
    def supports_electrification(self, electrification_type: str) -> bool:
        """Check if rolling stock supports given electrification"""
        aliases = {
            "ac_25kv": "25000V",
            "25000V": "25000V",
            "dc_1500v": "1500V",
            "1500V": "1500V",
            "dc_3000v": "3000V",
            "3000V": "3000V",
            "non_electrified": "non_electrified",
        }
        normalized = aliases.get(electrification_type, electrification_type)
        if normalized == "non_electrified":
            return "thermal" in self.effort_curves or any(
                not mc.is_electric for mc in self.effort_curves.values()
            )
        supported = {aliases.get(e, e) for e in self.supported_electrifications}
        return normalized in supported
    
    def supports_signaling(self, signaling_system: SignalingSystem) -> bool:
        """Check if rolling stock supports given signaling system"""
        return signaling_system in self.supported_signaling_systems
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "name": self.name,
            "length": self.length,
            "mass": self.mass,
            "max_speed": self.max_speed,
            "rolling_resistance": self.rolling_resistance.to_dict(),
            "startup_time": self.startup_time,
            "startup_acceleration": self.startup_acceleration,
            "comfort_acceleration": self.comfort_acceleration,
            "const_gamma": self.const_gamma,
            "inertia_coefficient": self.inertia_coefficient,
            "effort_curves": {k: v.to_dict() for k, v in self.effort_curves.items()},
            "default_mode": self.default_mode,
            "base_power_class": self.base_power_class,
            "power_restrictions": self.power_restrictions,
            "electrical_power_startup_time": self.electrical_power_startup_time,
            "raise_pantograph_time": self.raise_pantograph_time,
            "energy_sources": [es.to_dict() for es in self.energy_sources],
            "loading_gauge": self.loading_gauge.value,
            "supported_signaling_systems": [s.value for s in self.supported_signaling_systems],
            "supported_electrifications": self.supported_electrifications,
            "etcs_brake_params": self.etcs_brake_params.to_dict() if self.etcs_brake_params else None,
            "category": self.category,
            "manufacturer": self.manufacturer,
            "model": self.model
        }


# Factory functions for common rolling stock types
def create_high_speed_train(
    id: str,
    name: str,
    max_speed_kmh: float = 300
) -> RollingStock:
    """Create a typical high-speed train rolling stock"""
    max_speed = max_speed_kmh / 3.6
    
    # Typical high-speed train effort curve
    default_curve = EffortCurve(
        speeds=[0, 10, 20, 40, 60, 80, max_speed],
        max_efforts=[300000, 300000, 280000, 220000, 170000, 130000, 90000]
    )
    
    return RollingStock(
        id=id,
        name=name,
        length=200.0,
        mass=450000,  # 450 tonnes
        max_speed=max_speed,
        rolling_resistance=RollingResistance(A=2500, B=30, C=0.5),
        startup_time=5.0,
        startup_acceleration=0.4,
        comfort_acceleration=0.5,
        const_gamma=0.8,
        inertia_coefficient=1.05,
        effort_curves={
            "25000V": ModeEffortCurves(
                is_electric=True,
                default_curve=default_curve
            )
        },
        default_mode="25000V",
        loading_gauge=LoadingGaugeType.GB,
        supported_signaling_systems=[
            SignalingSystem.TVM300,
            SignalingSystem.TVM430,
            SignalingSystem.ETCS_LEVEL2
        ],
        supported_electrifications=["25000V"],
        etcs_brake_params=ETCSBrakeParams(
            A_brake_emergency=1.2,
            A_brake_service=0.9,
            A_brake_normal=0.6,
            T_brake_emergency=2.0,
            T_brake_service=3.0,
            gradient_acceleration=0.01
        ),
        category="high_speed"
    )


def create_freight_locomotive(
    id: str,
    name: str,
    max_speed_kmh: float = 100
) -> RollingStock:
    """Create a typical freight locomotive"""
    max_speed = max_speed_kmh / 3.6
    
    default_curve = EffortCurve(
        speeds=[0, 5, 10, 15, 20, max_speed],
        max_efforts=[500000, 480000, 420000, 350000, 280000, 180000]
    )
    
    return RollingStock(
        id=id,
        name=name,
        length=20.0,
        mass=120000,  # 120 tonnes
        max_speed=max_speed,
        rolling_resistance=RollingResistance(A=3000, B=50, C=1.0),
        startup_time=8.0,
        startup_acceleration=0.25,
        comfort_acceleration=0.3,
        const_gamma=0.6,
        inertia_coefficient=1.08,
        effort_curves={
            "25000V": ModeEffortCurves(
                is_electric=True,
                default_curve=default_curve
            ),
            "thermal": ModeEffortCurves(
                is_electric=False,
                default_curve=EffortCurve(
                    speeds=[0, 5, 10, 15, 20, max_speed],
                    max_efforts=[400000, 380000, 330000, 270000, 220000, 140000]
                )
            )
        },
        default_mode="25000V",
        loading_gauge=LoadingGaugeType.GB1,
        supported_signaling_systems=[
            SignalingSystem.BAL,
            SignalingSystem.BAPR,
            SignalingSystem.AUTOMATIC_BLOCK
        ],
        supported_electrifications=["25000V", "1500V"],
        category="freight"
    )


def create_commuter_train(
    id: str,
    name: str,
    max_speed_kmh: float = 140
) -> RollingStock:
    """Create a typical commuter/regional train"""
    max_speed = max_speed_kmh / 3.6
    
    default_curve = EffortCurve(
        speeds=[0, 10, 20, 30, max_speed],
        max_efforts=[200000, 190000, 160000, 120000, 80000]
    )
    
    return RollingStock(
        id=id,
        name=name,
        length=100.0,
        mass=200000,  # 200 tonnes
        max_speed=max_speed,
        rolling_resistance=RollingResistance(A=2000, B=25, C=0.4),
        startup_time=4.0,
        startup_acceleration=0.6,
        comfort_acceleration=0.7,
        const_gamma=0.9,
        inertia_coefficient=1.05,
        effort_curves={
            "25000V": ModeEffortCurves(
                is_electric=True,
                default_curve=default_curve
            )
        },
        default_mode="25000V",
        loading_gauge=LoadingGaugeType.GA,
        supported_signaling_systems=[
            SignalingSystem.BAL,
            SignalingSystem.AUTOMATIC_BLOCK
        ],
        supported_electrifications=["25000V", "1500V"],
        category="commuter"
    )


def build_default_rolling_stock_catalog() -> Dict[str, RollingStock]:
    """Build the shared rolling stock catalog used by both planning and live simulation."""
    return {
        "HST_001": create_high_speed_train("HST_001", "TGV Duplex", 320),
        "FRT_001": create_freight_locomotive("FRT_001", "BB 27000", 100),
        "COM_001": create_commuter_train("COM_001", "Transilien", 140),
    }


def reconcile_rolling_stock_for_train(train, catalog: Dict[str, RollingStock]) -> RollingStock:
    """Return a RollingStock profile reconciled with a live Train's dimensions and speed."""
    rs_id = getattr(train, "rolling_stock_id", None)
    base = catalog.get(rs_id) if rs_id else None
    if base is None:
        train_type = getattr(train.train_type, "value", str(train.train_type))
        if train_type == "freight":
            base = catalog.get("FRT_001") or create_freight_locomotive("FRT_001", "Freight", train.max_speed)
        elif train_type in ("local", "maintenance"):
            base = catalog.get("COM_001") or create_commuter_train("COM_001", "Commuter", train.max_speed)
        else:
            base = catalog.get("HST_001") or create_high_speed_train("HST_001", "Express", train.max_speed)
    max_speed_ms = min(base.max_speed, train.max_speed / 3.6) if train.max_speed > 0 else base.max_speed
    return RollingStock(
        id=base.id,
        name=base.name,
        length=train.length if getattr(train, "length", 0) > 0 else base.length,
        mass=(train.mass * 1000.0) if getattr(train, "mass", 0) > 0 else base.mass,
        max_speed=max_speed_ms,
        rolling_resistance=base.rolling_resistance,
        startup_time=base.startup_time,
        startup_acceleration=min(base.startup_acceleration, getattr(train, "acceleration", base.startup_acceleration)),
        comfort_acceleration=min(base.comfort_acceleration, getattr(train, "acceleration", base.comfort_acceleration)),
        const_gamma=min(base.const_gamma, getattr(train, "deceleration", base.const_gamma)),
        inertia_coefficient=base.inertia_coefficient,
        effort_curves=base.effort_curves,
        default_mode="thermal" if getattr(getattr(train, "traction_type", None), "value", "") == "diesel" and "thermal" in base.effort_curves else base.default_mode,
        loading_gauge=base.loading_gauge,
        supported_signaling_systems=base.supported_signaling_systems,
        supported_electrifications=base.supported_electrifications,
        etcs_brake_params=base.etcs_brake_params,
        category=base.category,
    )
