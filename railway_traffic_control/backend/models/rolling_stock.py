"""
Rolling Stock Module - Inspired by OSRD (Open Source Railway Designer)
https://github.com/OpenRailAssociation/osrd

This module provides comprehensive rolling stock modeling including:
- Effort curves (speed vs tractive effort)
- Power restrictions and electrical profiles
- Physics parameters for realistic simulation
- Multiple traction modes support
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import math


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
    BAPR = "BAPR"         # Block Automatique à Permissivité Restreinte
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
    """Davis formula coefficients: F = A + B*v + C*v²"""
    A: float  # Constant term (Newtons)
    B: float  # Linear term (N/(m/s))
    C: float  # Quadratic term (N/(m/s)²)
    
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
    A_brake_emergency: float       # Emergency brake deceleration (m/s²)
    A_brake_service: float         # Service brake deceleration (m/s²)
    A_brake_normal: float          # Normal brake deceleration (m/s²)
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
    startup_acceleration: float  # max acceleration during startup (m/s²)
    comfort_acceleration: float  # max acceleration for comfort (m/s²)
    const_gamma: float         # constant braking deceleration (m/s²)
    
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
            grade: Track grade (positive = uphill, in ‰)
            mode: Traction mode
            conditions: Effort curve conditions
        """
        # Get tractive effort
        effort = self.get_tractive_effort(speed, mode, conditions)
        
        # Get resistance
        resistance = self.rolling_resistance.calculate_resistance(speed)
        
        # Grade resistance (F = m * g * sin(grade))
        # For small angles, sin(grade‰/1000) ≈ grade/1000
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
            grade: Track grade (‰)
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
        
        # s = (v1² - v2²) / (2 * a)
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
