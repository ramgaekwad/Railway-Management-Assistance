export interface Station {
  id: string;
  name: string;
  station_code?: string;
  position: number;
  platforms: Platform[];
  is_crossing_station: boolean;
  is_junction?: boolean;
}

export interface Platform {
  id: string;
  is_operational?: boolean;
  platform_number?: string;
  length: number;
  track_id: string;
  can_handle_trains: string[];
}

export interface BlockSection {
  id: string;
  name: string;
  start_signal_id: string;
  end_signal_id: string;
  track_id: string;
  length: number;
  is_occupied: boolean;
  occupying_train_id?: string;
  reserved_for_train_id?: string;
  block_type: string;
  direction: string;
  next_block_section_id?: string;
  previous_block_section_id?: string;
}

export interface Signal {
  id: string;
  position: number;
  type: string;
  aspect: string;
  controls_block_section?: string;
  is_automatic: boolean;
}

export interface Track {
  id: string;
  name: string;
  start_station_id: string;
  end_station_id: string;
  length: number;
  track_type: string;
  max_speed: number;
  signals?: Signal[];
  block_sections?: BlockSection[];
  double_line: boolean;
  direction?: string;
  parallel_track_id?: string;
}

export interface Junction {
  id: string;
  name: string;
  station_id: string;
  connected_tracks: string[];
  current_route: string | null;
}

export interface Infrastructure {
  stations: Station[];
  tracks: Track[];
  junctions: Junction[];
  block_sections?: BlockSection[];
}

export interface Train {
  train_number?: string | null;
  id: string;
  name: string;
  type: string;
  priority: number;
  current_station_id: string | null;
  allocated_platform_id?: string | null;
  next_station_id?: string | null;
  current_track_id: string | null;
  current_block_section_id?: string | null;
  progress_on_track: number;
  speed: number;
  status: string;
  delay_minutes: number;
  max_speed: number;
  length: number;
  brake_status?: string;
  headlight_status?: boolean;
}

export interface Conflict {
  id: string;
  type: string;
  description: string;
  trains_involved: string[];
  severity: string;
  estimated_time: string;
  resolution_options: string[];
}

export interface ScheduleStop {
  station_id: string;
  planned_arrival: string;
  planned_departure: string;
  actual_arrival?: string;
  actual_departure?: string;
  platform_id?: string;
  dwell_time: number;
}

export interface TrainDraft {
  id: string;
  train_number: string;
  name: string;
  train_type: string;
  priority: number;
  max_speed: number;
  rolling_stock_id?: string;
  start_station_id: string;
  end_station_id: string;
  via_station_id?: string;
  platform_id?: string;
  departure_minutes: number;
  dwell_seconds: number;
}

export interface TrainSchedule {
  via_station_id?: string;
  scheduled_distance: number;
  scheduled_duration: number;
  id: string;
  train_id: string;
  route_name: string;
  stops: ScheduleStop[];
}

// ============================================
// OSRD-Inspired Advanced Features
// ============================================

// Rolling Stock Types
export interface EffortCurvePoint {
  speed: number; // m/s
  max_effort: number; // Newtons
}

export interface EffortCurve {
  speeds: number[];
  max_efforts: number[];
  conditions?: {
    comfort?: string;
    electrical_profile_level?: string;
    power_restriction_code?: string;
  };
}

export interface RollingResistance {
  A: number; // Constant (N)
  B: number; // Linear (N/(m/s))
  C: number; // Quadratic (N/(m/s)²)
}

export interface ETCSBrakeParams {
  A_brake_emergency: number;
  A_brake_service: number;
  A_brake_normal: number;
  T_brake_emergency: number;
  T_brake_service: number;
  gradient_acceleration: number;
}

export interface RollingStock {
  id: string;
  name: string;
  length: number; // meters
  mass: number; // kg
  max_speed: number; // m/s
  rolling_resistance: RollingResistance;
  startup_time: number;
  startup_acceleration: number;
  comfort_acceleration: number;
  const_gamma: number; // braking deceleration
  inertia_coefficient: number;
  effort_curves: {
    [mode: string]: { is_electric: boolean; default_curve: EffortCurve };
  };
  default_mode: string;
  loading_gauge: string;
  supported_signaling_systems: string[];
  supported_electrifications: string[];
  etcs_brake_params?: ETCSBrakeParams;
  category: string;
}

// Simulation Types
export type ComfortLevel = "STANDARD" | "AIR_CONDITIONING" | "HEATING";
export type ConstraintDistribution = "STANDARD" | "MARECO";
export type MarginType = "percentage" | "min_per_100km" | "fixed_seconds";
export type ReceptionSignal = "OPEN" | "STOP" | "SHORT_SLIP_STOP";

export interface MarginValue {
  margin_type: MarginType;
  value: number;
}

export interface SpeedProfile {
  positions: number[]; // meters
  speeds: number[]; // m/s
  sources: string[];
}

export interface SimulationScheduleItem {
  position: number;
  arrival?: string;
  stop_duration?: number;
  reception_signal: ReceptionSignal;
}

export interface ReportTrain {
  positions: number[];
  times: number[];
  speeds: number[];
  energy_consumption: number;
  path_item_times: number[];
}

export interface SignalUpdate {
  signal_id: string;
  time: number;
  position: number;
  state: string;
}

export interface ZoneUpdate {
  zone: string;
  time: number;
  offset: number;
  is_entry: boolean;
}

export interface SimulationResult {
  base: ReportTrain;
  provisional: ReportTrain;
  final: ReportTrain;
  mrsp: SpeedProfile;
  electrical_profiles: {
    [position: string]: { profile: string; handled: boolean };
  };
  signal_updates: SignalUpdate[];
  zone_updates: ZoneUpdate[];
}

// Pathfinding Types
export type PathfindingStatus =
  | "success"
  | "not_found"
  | "blocked"
  | "incompatible_rolling_stock"
  | "electrification_not_supported"
  | "signaling_not_supported"
  | "loading_gauge_exceeded";

export interface PathSegment {
  track_id: string;
  block_section_ids: string[];
  start_position: number;
  end_position: number;
  direction: string;
  entry_signal_id?: string;
  exit_signal_id?: string;
  max_speed: number;
  electrification?: string;
  length: number;
}

export interface PathfindingResult {
  status: PathfindingStatus;
  path: PathSegment[];
  total_distance: number;
  estimated_time: number;
  blocked_sections: string[];
  constraint_violations: string[];
  alternative_paths: PathSegment[][];
}

// Signaling Types
export type ZoneStatus = "CLEAR" | "OCCUPIED" | "INCOMPATIBLE" | "RESERVED";

export interface SignalState {
  aspect: string;
  speed_limit?: number;
  next_signal_distance?: number;
  additional_info?: { [key: string]: any };
}

export interface LogicalSignal {
  id: string;
  signaling_system: string;
  settings: { [key: string]: string };
}

export interface PhysicalSignal {
  id: string;
  name?: string;
  track_id: string;
  position: number;
  direction: string;
  logical_signals: LogicalSignal[];
  sight_distance: number;
}

export interface SignalingBlock {
  id: string;
  entry_signal_id: string;
  exit_signal_id?: string;
  length: number;
  signaling_system: string;
  zones: string[];
}

export interface Route {
  id: string;
  name: string;
  entry_signal_id: string;
  exit_signal_id: string;
  zones: string[];
  switches: { [switchId: string]: string };
}

// STDCM Types
export type STDCMStatus =
  | "success"
  | "no_path_found"
  | "no_slot_found"
  | "timeout"
  | "invalid_request";

export interface STDCMPathItem {
  location_id: string;
  stop_duration?: number;
  arrival_time?: string;
  arrival_tolerance_before?: number;
  arrival_tolerance_after?: number;
}

export interface TemporarySpeedLimit {
  track_id: string;
  start_position: number;
  end_position: number;
  speed_limit: number;
  valid_from: string;
  valid_until: string;
}

export interface WorkSchedule {
  id: string;
  track_id: string;
  start_position: number;
  end_position: number;
  start_time: string;
  end_time: string;
  work_type: string;
}

export interface STDCMConflict {
  conflict_type: string;
  train_id?: string;
  zone_id?: string;
  time_start?: string;
  time_end?: string;
  description: string;
}

export interface STDCMRequest {
  rolling_stock_id: string;
  path_items: STDCMPathItem[];
  start_time: string;
  maximum_departure_delay?: number;
  maximum_run_time?: number;
  time_gap_before?: number;
  time_gap_after?: number;
  comfort?: ComfortLevel;
  margin?: MarginValue;
  speed_limit_tag?: string;
  temporary_speed_limits?: TemporarySpeedLimit[];
  work_schedules?: WorkSchedule[];
}

export interface STDCMResult {
  status: STDCMStatus;
  departure_time?: string;
  arrival_time?: string;
  path: PathSegment[];
  simulation?: SimulationResult;
  conflicts: STDCMConflict[];
  total_distance: number;
  total_time: number;
  delay_from_requested: number;
}

// Capacity and Timetable Types
export interface RouteRequirement {
  route_id: string;
  zone_id: string;
  entry_detector: string;
  exit_detector: string;
  begin_time: string;
  end_time: string;
  switches: { [switchId: string]: string };
}

export interface ConflictInfo {
  conflict_type: string;
  train_ids: string[];
  zone_id: string;
  time_start: string;
  time_end: string;
  description: string;
}

export interface CapacityUsage {
  zone_id: string;
  usage_percentage: number;
  time_range: {
    start: string;
    end: string;
  };
}

// ============================================
// Transport Fever 2 Style World Simulation
// ============================================

export type TimeScale = "PAUSED" | "NORMAL" | "FAST" | "FASTER" | "ULTRA";

export type WeatherType =
  | "clear"
  | "cloudy"
  | "rain"
  | "heavy_rain"
  | "fog"
  | "dense_fog"
  | "snow"
  | "heavy_snow"
  | "storm";

export interface WorldClock {
  current_time: string;
  time_scale: TimeScale;
  is_paused: boolean;
  is_daytime: boolean;
  is_rush_hour: boolean;
}

export interface Weather {
  weather: WeatherType;
  temperature: number;
  humidity: number;
  wind_speed: number;
  visibility: number;
  precipitation_rate: number;
  rail_temperature: number;
  speed_restriction: number;
  adhesion: number;
}

export interface WorldStatistics {
  passengers_transported: number;
  cargo_transported_tonnes: number;
  energy_consumed_kwh: number;
  total_delays_minutes: number;
}

export interface WorldState {
  clock: WorldClock;
  weather: Weather;
  statistics: WorldStatistics;
}

export interface TrainPhysics {
  position_m: number;
  velocity_ms: number;
  velocity_kmh: number;
  acceleration_ms2: number;
  throttle: number;
  brake: number;
  power_kw: number;
  energy_consumed_kwh: number;
  energy_regenerated_kwh: number;
}

export interface TrainWithPhysics extends Train {
  physics?: TrainPhysics;
}

export interface WebSocketStatusUpdate {
  type: "status_update";
  trains: TrainWithPhysics[];
  block_sections: { [id: string]: BlockSection & { signal_aspect: string } };
  signals: { [id: string]: Signal };
  conflicts: Conflict[];
  world: WorldState;
  timestamp: string;
}
