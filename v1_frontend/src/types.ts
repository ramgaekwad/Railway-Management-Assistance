export interface Station {
  id:  string;
  name: string;
  position: number;
  platforms:  Platform[];
  is_crossing_station:  boolean;
}

export interface Platform {
  id: string;
  length: number;
  track_id: string;
  can_handle_trains: string[];
}

export interface Track {
  id:  string;
  name: string;
  start_station_id: string;
  end_station_id: string;
  length: number;
  track_type:  string;
  max_speed: number;
  signals: Signal[];
}

export interface Signal {
  id: string;
  position: number;
  type: string;
  aspect: string;
}

export interface Junction {
  id:  string;
  name: string;
  station_id: string;
  connected_tracks: string[];
  current_route:  string | null;
}

export interface Infrastructure {
  stations: Station[];
  tracks: Track[];
  junctions: Junction[];
}

export interface Train {
  id: string;
  name: string;
  type: string;
  priority:  number;
  current_station_id:  string | null;
  current_track_id:  string | null;
  progress_on_track: number;
  speed: number;
  status: string;
  delay_minutes: number;
  max_speed: number;
  length: number;
}

export interface Conflict {
  id:  string;
  type: string;
  description:  string;
  trains_involved: string[];
  severity:  string;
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
  dwell_time:  number;
}

export interface TrainSchedule {
  id: string;
  train_id: string;
  route_name: string;
  stops: ScheduleStop[];
}