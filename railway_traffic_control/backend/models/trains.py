from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional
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
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "train_id": self.train_id,
            "route_name": self.route_name,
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
    acceleration: float = 0.5  # m/s²
    deceleration: float = 0.8  # m/s²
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
        gravity = 9.81  # m/s²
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
        # v² = u² + 2as, where v=0 (stopped)
        # s = u² / (2a)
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
