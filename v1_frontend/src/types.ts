// Weather and Environmental Factors
export interface WeatherConditions {
  temperature: number; // Celsius
  precipitation: 'none' | 'light_rain' | 'heavy_rain' | 'snow' | 'fog';
  visibility: number; // meters
  wind_speed: number; // km/h
  track_conditions: 'dry' | 'wet' | 'icy' | 'slippery';
  speed_restriction_factor: number; // 0.0 to 1.0
}

// Dynamic Platform Management
export interface Platform {
  id: string;
  platform_number: string; // e.g., "1", "2A", "2B"
  length: number;
  track_id: string;
  can_handle_trains: string[];
  current_occupancy: PlatformOccupancy | null;
  facilities: PlatformFacilities;
  maintenance_schedule: MaintenanceWindow[];
  is_operational: boolean;
  platform_type: 'island' | 'side' | 'terminal' | 'bay';
  electrification: 'ac' | 'dc' | 'non_electrified';
  height: number; // platform height in mm for accessibility
  max_train_length: number;
  has_cover: boolean;
}

export interface PlatformOccupancy {
  train_id: string;
  occupied_since: string; // ISO timestamp
  expected_departure: string;
  occupancy_percentage: number; // 0-100
  platform_section: 'full' | 'front' | 'middle' | 'rear';
}

export interface PlatformFacilities {
  has_waiting_room: boolean;
  has_refreshments: boolean;
  wheelchair_accessible: boolean;
  has_digital_displays: boolean;
  has_announcement_system: boolean;
  parking_capacity: number;
}

export interface MaintenanceWindow {
  id: string;
  start_time: string;
  end_time: string;
  maintenance_type: 'routine' | 'repair' | 'upgrade' | 'inspection';
  priority: number;
  blocks_platform: boolean;
}

// Advanced Station Features
export interface Station {
  id: string;
  name: string;
  position: number;
  station_code: string; // Standard railway code
  platforms: Platform[];
  is_crossing_station: boolean;
  is_junction: boolean;
  station_category: 'major_terminal' | 'junction' | 'intermediate' | 'halt' | 'goods_yard';
  annual_passengers: number;
  staff_count: number;
  facilities: StationFacilities;
  platform_allocation_strategy: 'dynamic' | 'fixed' | 'priority_based';
  maximum_platform_capacity: number;
  current_platform_utilization: number; // percentage
  waiting_area_capacity: number;
  has_yard: boolean;
  yard_capacity?: number;
  interlocking_system: InterlockingSystem;
  block_sections: string[]; // IDs of block sections connected to this station
}

export interface StationFacilities {
  ticket_counters: number;
  waiting_rooms: number;
  refreshment_rooms: number;
  parking_slots: number;
  wifi_enabled: boolean;
  atm_count: number;
  medical_facility: boolean;
  police_station: boolean;
  control_room: boolean;
}

export interface InterlockingSystem {
  system_type: 'mechanical' | 'electrical' | 'electronic' | 'computer_based';
  is_operational: boolean;
  route_locking_enabled: boolean;
  automatic_signaling: boolean;
  centralized_control: boolean;
}

// Block Section System (for safety)
export interface BlockSection {
  id: string;
  name: string;
  start_signal_id: string;
  end_signal_id: string;
  track_id: string;
  length: number;
  is_occupied: boolean;
  occupying_train_id: string | null;
  block_type: 'absolute' | 'automatic' | 'permissive';
  max_trains_allowed: number;
  has_atp: boolean; // Automatic Train Protection
}

// Enhanced Track with Block Sections
export interface Track {
  id: string;
  name: string;
  start_station_id: string;
  end_station_id: string;
  length: number;
  track_type: string;
  max_speed: number;
  signals: Signal[];
  block_sections: BlockSection[];
  gradient: number; // percentage (positive = uphill, negative = downhill)
  curvature: number; // radius in meters (0 = straight)
  track_condition: 'excellent' | 'good' | 'fair' | 'poor' | 'under_repair';
  electrification_type: 'ac_25kv' | 'dc_1500v' | 'dc_3000v' | 'non_electrified';
  gauge: 'broad_gauge' | 'meter_gauge' | 'narrow_gauge';
  double_line: boolean;
  axle_load_limit: number; // tonnes
  speed_restrictions: SpeedRestriction[];
}

export interface SpeedRestriction {
  id: string;
  start_km: number;
  end_km: number;
  restricted_speed: number;
  reason: 'curve' | 'bridge' | 'gradient' | 'maintenance' | 'temporary' | 'permanent';
  applies_to: string[]; // train types
  start_date: string;
  end_date?: string;
}

export interface Signal {
  id: string;
  position: number;
  type: string;
  aspect: 'green' | 'double_yellow' | 'yellow' | 'red' | 'flashing_yellow';
  is_automatic: boolean;
  controls_block_section: string | null;
  next_signal_id: string | null;
  approach_locking: boolean;
}

export interface Junction {
  id: string;
  name: string;
  station_id: string;
  connected_tracks: string[];
  current_route: string | null;
  points: Point[];
  route_options: RouteOption[];
  interlocking_table: InterlockingRoute[];
}

export interface Point {
  id: string;
  position: 'normal' | 'reverse';
  is_locked: boolean;
  point_machine_type: 'manual' | 'electric' | 'hydraulic';
}

export interface RouteOption {
  id: string;
  from_track: string;
  to_track: string;
  points_required: { point_id: string; position: 'normal' | 'reverse' }[];
  conflicting_routes: string[];
}

export interface InterlockingRoute {
  route_id: string;
  signal_id: string;
  points_setting: { [key: string]: 'normal' | 'reverse' };
  track_sections_to_clear: string[];
}

export interface Infrastructure {
  stations: Station[];
  tracks: Track[];
  junctions: Junction[];
  block_sections: BlockSection[];
  weather: WeatherConditions;
}

// Enhanced Train with Realistic Physics & Operations
export interface Train {
  id: string;
  name: string;
  type: string;
  priority: number;
  current_station_id: string | null;
  current_track_id: string | null;
  current_block_section_id: string | null;
  progress_on_track: number;
  speed: number;
  status: string;
  delay_minutes: number;
  max_speed: number;
  length: number;
  
  // Realistic physics
  acceleration: number; // m/s²
  deceleration: number; // m/s²
  mass: number; // tonnes
  axle_load: number; // tonnes
  power: number; // kW
  
  // Operational details
  crew: TrainCrew;
  fuel_level: number; // percentage for diesel, or power draw for electric
  traction_type: 'diesel' | 'electric_ac' | 'electric_dc' | 'steam' | 'hybrid';
  brake_type: 'vacuum' | 'air' | 'regenerative';
  
  // Capacity
  passenger_capacity?: number;
  current_passengers?: number;
  cargo_weight?: number; // tonnes for freight
  
  // Safety systems
  has_atp: boolean; // Automatic Train Protection
  has_aws: boolean; // Automatic Warning System
  cab_signaling: boolean;
  
  // Real-time status
  next_station_id: string | null;
  eta_next_station: string | null;
  distance_to_next_station: number; // meters
  brake_status: 'released' | 'applied' | 'emergency';
  door_status: 'closed' | 'open_left' | 'open_right' | 'open_both';
  headlight_status: boolean;
  
  // Performance metrics
  energy_consumption: number; // kWh or liters
  average_speed: number;
  on_time_performance: number; // percentage
  brake_percentage: number; // effective braking power
  adhesion_factor: number; // depends on weather
}

export interface TrainCrew {
  driver_id: string;
  driver_name: string;
  guard_id?: string;
  guard_name?: string;
  duty_start_time: string;
  duty_end_time: string;
  hours_on_duty: number;
  max_duty_hours: number;
  is_fit_for_duty: boolean;
  certifications: string[];
}

export interface Conflict {
  id: string;
  type: string;
  description: string;
  trains_involved: string[];
  severity: string;
  estimated_time: string;
  resolution_options: string[];
  auto_resolution_possible: boolean;
  estimated_delay_impact: number; // minutes
  affected_passengers: number;
  financial_impact: number; // estimated cost
}

export interface ScheduleStop {
  station_id: string;
  platform_id?: string;
  planned_arrival: string;
  planned_departure: string;
  actual_arrival?: string;
  actual_departure?: string;
  dwell_time: number;
  is_technical_stop: boolean; // for crew change, refueling, etc.
  passenger_count_boarding?: number;
  passenger_count_alighting?: number;
  stop_type: 'scheduled' | 'conditional' | 'flag_stop' | 'technical';
  commercial_stop: boolean; // whether passengers can board/alight
}

export interface TrainSchedule {
  id: string;
  train_id: string;
  route_name: string;
  stops: ScheduleStop[];
  alternate_routes: AlternateRoute[];
  scheduled_distance: number;
  scheduled_duration: number; // minutes
  days_of_operation: string[]; // e.g., ['Monday', 'Tuesday', ...]
  service_class: 'mail_express' | 'superfast' | 'passenger' | 'freight' | 'special';
}

export interface AlternateRoute {
  id: string;
  name: string;
  reason: 'diversion' | 'maintenance' | 'congestion' | 'emergency';
  via_stations: string[];
  additional_distance: number;
  additional_time: number;
}

// AI-Powered Recommendations
export interface Recommendation {
  id: string;
  type: 'platform_allocation' | 'route_optimization' | 'speed_advisory' | 'crew_scheduling' | 'maintenance_scheduling';
  description: string;
  confidence: number; // 0-1
  expected_improvement: string;
  related_conflict: string | null;
  implementation_steps: string[];
  estimated_impact: ImpactMetrics;
  auto_implementable: boolean;
}

export interface ImpactMetrics {
  time_saved: number; // minutes
  cost_saved: number;
  energy_saved: number; // kWh
  passenger_satisfaction_increase: number; // percentage
  safety_improvement: number; // 0-1 score
}

// Real-time Analytics
export interface SystemMetrics {
  total_trains_active: number;
  total_platforms_occupied: number;
  total_platforms_available: number;
  average_delay: number;
  on_time_percentage: number;
  conflicts_count: number;
  energy_consumption_total: number;
  passenger_count_current: number;
  track_occupancy_percentage: number;
  signal_failures: number;
  weather_impact_level: 'none' | 'low' | 'medium' | 'high' | 'severe';
}