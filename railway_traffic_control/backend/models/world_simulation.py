"""
World Simulation Engine - Inspired by Transport Fever 2 & OSRD
===============================================================

This module provides a realistic world simulation with:
- Real-time clock and time acceleration
- Physics-based train movement (acceleration curves, gradients, curves)
- Weather system affecting operations
- Passenger/cargo demand simulation
- Station operations (dwell times, platform allocation)
- Signal interlocking and route setting
- Energy consumption and regenerative braking
- Crew fatigue and shift management
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Callable
from enum import Enum
from datetime import datetime, timedelta
import math
import random
import logging

logger = logging.getLogger(__name__)


# ============================================
# Time Management (Transport Fever 2 style)
# ============================================

class TimeScale(Enum):
    """Time acceleration levels"""
    PAUSED = 0
    NORMAL = 1        # 1 second = 1 second
    FAST = 4          # 1 second = 4 seconds  
    FASTER = 16       # 1 second = 16 seconds
    ULTRA = 64        # 1 second = 1 minute


@dataclass
class WorldClock:
    """Manages simulation time with acceleration support"""
    start_time: datetime = field(default_factory=datetime.now)
    current_time: datetime = field(default_factory=datetime.now)
    time_scale: TimeScale = TimeScale.NORMAL
    is_paused: bool = False
    
    # Time of day affects operations
    dawn_hour: int = 6
    dusk_hour: int = 18
    
    def tick(self, real_delta_seconds: float) -> float:
        """Advance simulation time, returns simulation seconds elapsed"""
        if self.is_paused or self.time_scale == TimeScale.PAUSED:
            return 0.0
        
        sim_seconds = real_delta_seconds * self.time_scale.value
        self.current_time += timedelta(seconds=sim_seconds)
        return sim_seconds
    
    def is_daytime(self) -> bool:
        return self.dawn_hour <= self.current_time.hour < self.dusk_hour
    
    def is_rush_hour(self) -> bool:
        """Morning 7-9, Evening 17-19"""
        hour = self.current_time.hour
        return (7 <= hour <= 9) or (17 <= hour <= 19)
    
    def is_night(self) -> bool:
        hour = self.current_time.hour
        return hour >= 22 or hour < 5
    
    def get_time_of_day_factor(self) -> float:
        """Factor affecting passenger demand (0.3 - 1.5)"""
        if self.is_rush_hour():
            return 1.5
        elif self.is_night():
            return 0.3
        elif self.is_daytime():
            return 1.0
        else:
            return 0.7
    
    def to_dict(self) -> Dict:
        return {
            "current_time": self.current_time.isoformat(),
            "time_scale": self.time_scale.name,
            "is_paused": self.is_paused,
            "is_daytime": self.is_daytime(),
            "is_rush_hour": self.is_rush_hour()
        }


# ============================================
# Weather System
# ============================================

class WeatherType(Enum):
    CLEAR = "clear"
    CLOUDY = "cloudy"
    RAIN = "rain"
    HEAVY_RAIN = "heavy_rain"
    FOG = "fog"
    DENSE_FOG = "dense_fog"
    SNOW = "snow"
    HEAVY_SNOW = "heavy_snow"
    STORM = "storm"


@dataclass
class WeatherSystem:
    """Dynamic weather affecting train operations"""
    current_weather: WeatherType = WeatherType.CLEAR
    temperature: float = 25.0  # Celsius
    humidity: float = 50.0  # Percentage
    wind_speed: float = 10.0  # km/h
    wind_direction: float = 0.0  # degrees
    visibility: float = 10000.0  # meters
    precipitation_rate: float = 0.0  # mm/hour
    rail_temperature: float = 25.0  # Affects rail expansion
    
    # Weather change tracking
    weather_duration: float = 0.0  # seconds since weather change
    min_weather_duration: float = 1800.0  # 30 minutes minimum
    
    def get_speed_restriction_factor(self) -> float:
        """Get speed restriction based on weather (0.4 - 1.0)"""
        factors = {
            WeatherType.CLEAR: 1.0,
            WeatherType.CLOUDY: 1.0,
            WeatherType.RAIN: 0.9,
            WeatherType.HEAVY_RAIN: 0.75,
            WeatherType.FOG: 0.7,
            WeatherType.DENSE_FOG: 0.5,
            WeatherType.SNOW: 0.6,
            WeatherType.HEAVY_SNOW: 0.4,
            WeatherType.STORM: 0.5
        }
        return factors.get(self.current_weather, 1.0)
    
    def get_adhesion_factor(self) -> float:
        """Wheel-rail adhesion factor (affects acceleration/braking)"""
        factors = {
            WeatherType.CLEAR: 1.0,
            WeatherType.CLOUDY: 1.0,
            WeatherType.RAIN: 0.7,
            WeatherType.HEAVY_RAIN: 0.5,
            WeatherType.FOG: 0.9,
            WeatherType.DENSE_FOG: 0.85,
            WeatherType.SNOW: 0.4,
            WeatherType.HEAVY_SNOW: 0.25,
            WeatherType.STORM: 0.4
        }
        return factors.get(self.current_weather, 1.0)
    
    def get_visibility_factor(self) -> float:
        """Visibility affecting driver sighting distance"""
        if self.visibility >= 5000:
            return 1.0
        elif self.visibility >= 1000:
            return 0.8
        elif self.visibility >= 500:
            return 0.6
        elif self.visibility >= 200:
            return 0.4
        else:
            return 0.2
    
    def get_energy_consumption_factor(self) -> float:
        """Weather affects energy consumption"""
        base = 1.0
        # Wind resistance
        if self.wind_speed > 30:
            base += 0.15
        elif self.wind_speed > 50:
            base += 0.25
        # Temperature (AC/heating)
        if self.temperature > 35 or self.temperature < 10:
            base += 0.1
        return base
    
    def update(self, delta_seconds: float):
        """Update weather with potential changes"""
        self.weather_duration += delta_seconds
        
        # Update rail temperature (gradual change toward air temp)
        self.rail_temperature += (self.temperature - self.rail_temperature) * 0.001 * delta_seconds
        
        # Random weather change after minimum duration
        if self.weather_duration > self.min_weather_duration:
            if random.random() < 0.001 * delta_seconds:  # ~0.1% chance per second
                self._change_weather()
    
    def _change_weather(self):
        """Randomly change weather with realistic transitions"""
        transitions = {
            WeatherType.CLEAR: [WeatherType.CLOUDY, WeatherType.FOG],
            WeatherType.CLOUDY: [WeatherType.CLEAR, WeatherType.RAIN, WeatherType.FOG],
            WeatherType.RAIN: [WeatherType.CLOUDY, WeatherType.HEAVY_RAIN, WeatherType.STORM],
            WeatherType.HEAVY_RAIN: [WeatherType.RAIN, WeatherType.STORM],
            WeatherType.FOG: [WeatherType.CLEAR, WeatherType.DENSE_FOG, WeatherType.CLOUDY],
            WeatherType.DENSE_FOG: [WeatherType.FOG, WeatherType.CLOUDY],
            WeatherType.SNOW: [WeatherType.CLOUDY, WeatherType.HEAVY_SNOW],
            WeatherType.HEAVY_SNOW: [WeatherType.SNOW, WeatherType.CLOUDY],
            WeatherType.STORM: [WeatherType.HEAVY_RAIN, WeatherType.RAIN]
        }
        
        possible = transitions.get(self.current_weather, [WeatherType.CLEAR])
        self.current_weather = random.choice(possible)
        self.weather_duration = 0.0
        self._update_weather_effects()
        logger.info(f"Weather changed to {self.current_weather.value}")
    
    def _update_weather_effects(self):
        """Update weather-specific values"""
        if self.current_weather in [WeatherType.RAIN, WeatherType.HEAVY_RAIN, WeatherType.STORM]:
            self.precipitation_rate = random.uniform(5, 50)
            self.visibility = random.uniform(1000, 5000)
        elif self.current_weather in [WeatherType.FOG, WeatherType.DENSE_FOG]:
            self.precipitation_rate = 0
            self.visibility = random.uniform(100, 1000)
        elif self.current_weather in [WeatherType.SNOW, WeatherType.HEAVY_SNOW]:
            self.precipitation_rate = random.uniform(2, 20)
            self.visibility = random.uniform(500, 2000)
        else:
            self.precipitation_rate = 0
            self.visibility = 10000
    
    def to_dict(self) -> Dict:
        return {
            "weather": self.current_weather.value,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "wind_speed": self.wind_speed,
            "visibility": self.visibility,
            "precipitation_rate": self.precipitation_rate,
            "rail_temperature": self.rail_temperature,
            "speed_restriction": self.get_speed_restriction_factor(),
            "adhesion": self.get_adhesion_factor()
        }


# ============================================
# Train Physics Engine (Transport Fever 2 style)
# ============================================

@dataclass
class TrainPhysicsState:
    """Complete physics state of a train"""
    position: float = 0.0  # meters from origin
    velocity: float = 0.0  # m/s
    acceleration: float = 0.0  # m/s²
    throttle: float = 0.0  # 0.0 - 1.0
    brake: float = 0.0  # 0.0 - 1.0
    
    # Energy
    power_output: float = 0.0  # kW
    energy_consumed: float = 0.0  # kWh
    energy_regenerated: float = 0.0  # kWh
    
    # Forces (for debugging/display)
    tractive_force: float = 0.0  # N
    braking_force: float = 0.0  # N
    resistance_force: float = 0.0  # N
    gradient_force: float = 0.0  # N
    curve_resistance: float = 0.0  # N
    
    def to_dict(self) -> Dict:
        return {
            "position_m": self.position,
            "velocity_ms": self.velocity,
            "velocity_kmh": self.velocity * 3.6,
            "acceleration_ms2": self.acceleration,
            "throttle": self.throttle,
            "brake": self.brake,
            "power_kw": self.power_output,
            "energy_consumed_kwh": self.energy_consumed,
            "energy_regenerated_kwh": self.energy_regenerated
        }


class TrainPhysicsEngine:
    """
    Realistic train physics simulation
    Based on Davis equation and real locomotive characteristics
    """
    
    # Physical constants
    GRAVITY = 9.81  # m/s²
    AIR_DENSITY = 1.225  # kg/m³
    
    def __init__(self):
        self.states: Dict[str, TrainPhysicsState] = {}
    
    def get_or_create_state(self, train_id: str) -> TrainPhysicsState:
        if train_id not in self.states:
            self.states[train_id] = TrainPhysicsState()
        return self.states[train_id]
    
    def calculate_tractive_effort(
        self,
        train_mass: float,  # tonnes
        max_power: float,  # kW
        velocity: float,  # m/s
        throttle: float,  # 0-1
        adhesion: float = 1.0
    ) -> float:
        """Calculate tractive effort in Newtons"""
        if velocity < 0.1:
            velocity = 0.1  # Avoid division by zero
        
        # Power-limited tractive effort: F = P/v
        power_effort = (max_power * 1000 * throttle) / velocity
        
        # Adhesion-limited tractive effort: F = μ * m * g
        adhesion_limit = adhesion * 0.35 * train_mass * 1000 * self.GRAVITY
        
        # Return the minimum (limiting factor)
        return min(power_effort, adhesion_limit)
    
    def calculate_davis_resistance(
        self,
        train_mass: float,  # tonnes
        velocity: float,  # m/s
        frontal_area: float = 10.0,  # m²
        num_axles: int = 16,
        streamlined: bool = False
    ) -> float:
        """
        Davis equation for train resistance
        R = A + B*v + C*v²
        """
        m_kg = train_mass * 1000
        v_kmh = velocity * 3.6
        
        # Coefficients (empirical for typical trains)
        A = 6.4 * m_kg / 1000  # Journal resistance
        B = 0.13 * m_kg / 1000  # Flanging/track resistance
        
        # Aerodynamic coefficient
        Cd = 0.5 if streamlined else 0.8
        C = 0.5 * self.AIR_DENSITY * Cd * frontal_area * (1/3.6)**2
        
        # Total resistance in Newtons
        R = A + B * v_kmh + C * (v_kmh ** 2)
        return R * 9.81  # Convert to Newtons
    
    def calculate_gradient_force(
        self,
        train_mass: float,  # tonnes
        gradient: float  # percentage (e.g., 2.0 for 2%)
    ) -> float:
        """Force due to gradient (positive = uphill resistance)"""
        # For small angles, sin(θ) ≈ gradient/100
        return train_mass * 1000 * self.GRAVITY * (gradient / 100)
    
    def calculate_curve_resistance(
        self,
        train_mass: float,  # tonnes
        curve_radius: float  # meters (0 = straight)
    ) -> float:
        """Additional resistance on curves"""
        if curve_radius <= 0 or curve_radius > 10000:
            return 0.0
        
        # Röckl formula: R = 650/r (N/tonne)
        specific_resistance = 650 / curve_radius
        return train_mass * specific_resistance
    
    def calculate_braking_force(
        self,
        train_mass: float,  # tonnes
        brake_percentage: float,  # 0-1
        velocity: float,  # m/s
        adhesion: float = 1.0,
        regenerative: bool = False
    ) -> Tuple[float, float]:
        """
        Calculate braking force and regenerated energy
        Returns: (braking_force_N, power_regenerated_kW)
        """
        # Maximum braking deceleration (typically 1.0-1.3 m/s² for comfort)
        max_decel = 1.2 * adhesion
        max_brake_force = train_mass * 1000 * max_decel
        
        brake_force = max_brake_force * brake_percentage
        
        # Regenerative braking recovers ~30% of kinetic energy
        regen_power = 0.0
        if regenerative and velocity > 5:  # Only effective above 5 m/s
            regen_efficiency = 0.3
            regen_power = brake_force * velocity * regen_efficiency / 1000  # kW
        
        return brake_force, regen_power
    
    def simulate_step(
        self,
        train_id: str,
        train_mass: float,
        max_power: float,
        delta_time: float,
        gradient: float = 0.0,
        curve_radius: float = 0.0,
        target_speed: float = None,
        max_speed: float = 200.0,
        adhesion: float = 1.0,
        has_regenerative_braking: bool = False
    ) -> TrainPhysicsState:
        """
        Simulate one physics step for a train
        Uses automatic throttle/brake control to reach target speed
        """
        state = self.get_or_create_state(train_id)
        
        # Auto-control to reach target speed
        if target_speed is not None:
            speed_diff = target_speed / 3.6 - state.velocity  # Convert to m/s
            
            if speed_diff > 0.5:  # Need to accelerate
                state.throttle = min(1.0, speed_diff / 5.0)
                state.brake = 0.0
            elif speed_diff < -0.5:  # Need to brake
                state.throttle = 0.0
                state.brake = min(1.0, abs(speed_diff) / 5.0)
            else:  # Maintain speed
                state.throttle = 0.3
                state.brake = 0.0
        
        # Calculate forces
        tractive = self.calculate_tractive_effort(
            train_mass, max_power, state.velocity, state.throttle, adhesion
        )
        
        resistance = self.calculate_davis_resistance(
            train_mass, state.velocity
        )
        
        gradient_f = self.calculate_gradient_force(train_mass, gradient)
        curve_f = self.calculate_curve_resistance(train_mass, curve_radius)
        
        brake_f, regen_power = self.calculate_braking_force(
            train_mass, state.brake, state.velocity, adhesion, has_regenerative_braking
        )
        
        # Net force
        net_force = tractive - resistance - gradient_f - curve_f - brake_f
        
        # Acceleration (F = ma)
        state.acceleration = net_force / (train_mass * 1000)
        
        # Update velocity
        new_velocity = state.velocity + state.acceleration * delta_time
        new_velocity = max(0, min(new_velocity, max_speed / 3.6))
        
        # Update position
        avg_velocity = (state.velocity + new_velocity) / 2
        state.position += avg_velocity * delta_time
        state.velocity = new_velocity
        
        # Energy calculations
        if state.throttle > 0:
            state.power_output = max_power * state.throttle * (state.velocity / (max_speed / 3.6))
            energy_used = state.power_output * delta_time / 3600  # kWh
            state.energy_consumed += energy_used
        else:
            state.power_output = 0
        
        if regen_power > 0:
            state.energy_regenerated += regen_power * delta_time / 3600
        
        # Store forces for display
        state.tractive_force = tractive
        state.braking_force = brake_f
        state.resistance_force = resistance
        state.gradient_force = gradient_f
        state.curve_resistance = curve_f
        
        return state


# ============================================
# Station Operations
# ============================================

@dataclass
class PassengerDemand:
    """Passenger demand between stations"""
    origin_id: str
    destination_id: str
    passengers_per_hour: float
    cargo_tonnes_per_hour: float = 0.0


@dataclass
class StationOperations:
    """Manages station-specific operations"""
    station_id: str
    passengers_waiting: int = 0
    cargo_waiting: float = 0.0  # tonnes
    
    # Platform status
    platform_occupancy: Dict[int, Optional[str]] = field(default_factory=dict)  # platform -> train_id
    
    # Timing
    min_dwell_time: float = 30.0  # seconds
    passenger_boarding_rate: float = 2.0  # passengers per second per door
    cargo_loading_rate: float = 0.5  # tonnes per second
    
    def calculate_dwell_time(
        self,
        passengers_boarding: int,
        passengers_alighting: int,
        cargo_loading: float,
        cargo_unloading: float,
        num_doors: int = 8
    ) -> float:
        """Calculate required dwell time at station"""
        # Passenger time (boarding and alighting can happen simultaneously)
        passenger_time = max(
            passengers_boarding / (self.passenger_boarding_rate * num_doors),
            passengers_alighting / (self.passenger_boarding_rate * num_doors)
        )
        
        # Cargo time
        cargo_time = (cargo_loading + cargo_unloading) / self.cargo_loading_rate
        
        # Total dwell time (parallel operations)
        total = max(passenger_time, cargo_time, self.min_dwell_time)
        
        # Add safety margin and door closing time
        return total + 15.0
    
    def allocate_platform(self, train_id: str, preferred: int = None) -> Optional[int]:
        """Allocate a platform for incoming train"""
        if preferred is not None and preferred not in self.platform_occupancy:
            self.platform_occupancy[preferred] = train_id
            return preferred
        
        # Find first available platform
        for platform, occupant in self.platform_occupancy.items():
            if occupant is None:
                self.platform_occupancy[platform] = train_id
                return platform
        
        return None
    
    def release_platform(self, train_id: str):
        """Release platform when train departs"""
        for platform, occupant in self.platform_occupancy.items():
            if occupant == train_id:
                self.platform_occupancy[platform] = None
                return


# ============================================
# Main World Simulator
# ============================================

class WorldSimulator:
    """
    Main simulation coordinator
    Combines all subsystems for realistic railway simulation
    """
    
    def __init__(self):
        self.clock = WorldClock()
        self.weather = WeatherSystem()
        self.physics = TrainPhysicsEngine()
        self.station_ops: Dict[str, StationOperations] = {}
        
        # Callbacks for integration with controller
        self.on_train_arrived: Optional[Callable] = None
        self.on_signal_change: Optional[Callable] = None
        self.on_conflict_detected: Optional[Callable] = None
        
        # Statistics
        self.total_passengers_transported: int = 0
        self.total_cargo_transported: float = 0.0
        self.total_energy_consumed: float = 0.0
        self.total_delays_minutes: float = 0.0
    
    def set_time_scale(self, scale: TimeScale):
        """Set simulation time scale"""
        self.clock.time_scale = scale
        logger.info(f"Time scale set to {scale.name}")
    
    def pause(self):
        """Pause simulation"""
        self.clock.is_paused = True
    
    def resume(self):
        """Resume simulation"""
        self.clock.is_paused = False
    
    def tick(self, real_delta_seconds: float) -> Dict:
        """
        Main simulation tick
        Returns simulation state for frontend
        """
        # Advance time
        sim_seconds = self.clock.tick(real_delta_seconds)
        
        if sim_seconds <= 0:
            return self.get_state()
        
        # Update weather
        self.weather.update(sim_seconds)
        
        return self.get_state()
    
    def simulate_train(
        self,
        train_id: str,
        train_mass: float,
        max_power: float,
        target_speed: float,
        max_speed: float,
        gradient: float,
        curve_radius: float,
        delta_time: float,
        has_regen_braking: bool = False
    ) -> TrainPhysicsState:
        """Simulate physics for a specific train"""
        return self.physics.simulate_step(
            train_id=train_id,
            train_mass=train_mass,
            max_power=max_power,
            delta_time=delta_time,
            gradient=gradient,
            curve_radius=curve_radius,
            target_speed=target_speed,
            max_speed=max_speed,
            adhesion=self.weather.get_adhesion_factor(),
            has_regenerative_braking=has_regen_braking
        )
    
    def get_state(self) -> Dict:
        """Get complete simulation state"""
        return {
            "clock": self.clock.to_dict(),
            "weather": self.weather.to_dict(),
            "statistics": {
                "passengers_transported": self.total_passengers_transported,
                "cargo_transported_tonnes": self.total_cargo_transported,
                "energy_consumed_kwh": self.total_energy_consumed,
                "total_delays_minutes": self.total_delays_minutes
            }
        }
    
    def get_train_physics(self, train_id: str) -> Optional[Dict]:
        """Get physics state for a train"""
        state = self.physics.states.get(train_id)
        return state.to_dict() if state else None


# ============================================
# Factory Functions
# ============================================

def create_world_simulator() -> WorldSimulator:
    """Create and initialize a world simulator"""
    sim = WorldSimulator()
    
    # Set initial weather based on random chance
    if random.random() < 0.7:
        sim.weather.current_weather = WeatherType.CLEAR
    elif random.random() < 0.5:
        sim.weather.current_weather = WeatherType.CLOUDY
    else:
        sim.weather.current_weather = WeatherType.RAIN
    
    sim.weather._update_weather_effects()
    
    return sim
