import sqlite3
from datetime import datetime, timedelta
from typing import List, Tuple

from ..models.infrastructure import Station, Track, Junction, Platform, TrackType
from ..models.trains import Train, TrainType

def init_database():
    """Initialize SQLite database with tables"""
    conn = sqlite3.connect('railway_control.db')
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trains (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            priority INTEGER,
            current_station_id TEXT,
            current_track_id TEXT,
            progress_on_track REAL,
            speed REAL,
            status TEXT,
            delay_minutes INTEGER
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS stations (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            position REAL,
            is_crossing_station BOOLEAN
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tracks (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            start_station_id TEXT,
            end_station_id TEXT,
            length REAL,
            track_type TEXT,
            max_speed INTEGER
        )
    ''')
    
    conn.commit()
    conn.close()

def get_sample_data() -> Tuple[List[Station], List[Track], List[Junction]]:
    """Get sample infrastructure data for 4-6 stations"""
    
    # Create stations
    stations = [
        Station(
            id="STA_A", 
            name="New Delhi",
            position=0.0,
            platforms=[
                Platform(id="PF_A1", length=400, track_id="TRK_AB", can_handle_trains=["express", "local"]),
                Platform(id="PF_A2", length=200, track_id="TRK_AF", can_handle_trains=["local", "freight"])
            ],
            is_crossing_station=True
        ),
        Station(
            id="STA_B",
            name="Ghaziabad", 
            position=25.0,
            platforms=[
                Platform(id="PF_B1", length=300, track_id="TRK_AB", can_handle_trains=["express", "local"]),
                Platform(id="PF_B2", length=150, track_id="TRK_BC", can_handle_trains=["local"])
            ]
        ),
        Station(
            id="STA_C",
            name="Moradabad",
            position=75.0, 
            platforms=[
                Platform(id="PF_C1", length=350, track_id="TRK_BC", can_handle_trains=["express", "local"]),
                Platform(id="PF_C2", length=500, track_id="TRK_CF", can_handle_trains=["freight"])
            ],
            is_crossing_station=True
        ),
        Station(
            id="STA_D",
            name="Bareilly",
            position=125.0,
            platforms=[
                Platform(id="PF_D1", length=400, track_id="TRK_CD", can_handle_trains=["express", "local"])
            ]
        ),
        Station(
            id="STA_E", 
            name="Lucknow",
            position=175.0,
            platforms=[
                Platform(id="PF_E1", length=450, track_id="TRK_DE", can_handle_trains=["express", "local"])
            ]
        ),
        Station(
            id="STA_F",
            name="Goods Yard",
            position=45.0,
            platforms=[
                Platform(id="PF_F1", length=800, track_id="TRK_AF", can_handle_trains=["freight"])
            ]
        )
    ]
    
    # Create tracks connecting stations  
    tracks = [
        Track(
            id="TRK_AB",
            name="New Delhi - Ghaziabad Main Line",
            start_station_id="STA_A",
            end_station_id="STA_B", 
            length=25000,  # 25 km in meters
            track_type=TrackType. MAIN_LINE,
            max_speed=130
        ),
        Track(
            id="TRK_BC", 
            name="Ghaziabad - Moradabad Main Line",
            start_station_id="STA_B",
            end_station_id="STA_C",
            length=50000,  # 50 km
            track_type=TrackType. MAIN_LINE,
            max_speed=120
        ),
        Track(
            id="TRK_CD",
            name="Moradabad - Bareilly Main Line", 
            start_station_id="STA_C",
            end_station_id="STA_D",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=110
        ),
        Track(
            id="TRK_DE",
            name="Bareilly - Lucknow Main Line",
            start_station_id="STA_D", 
            end_station_id="STA_E",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=120
        ),
        Track(
            id="TRK_AF",
            name="New Delhi - Goods Yard Siding",
            start_station_id="STA_A",
            end_station_id="STA_F",
            length=20000,  # 20 km
            track_type=TrackType.SIDING,
            max_speed=75
        ),
        Track(
            id="TRK_CF",
            name="Moradabad - Goods Yard Freight Line",
            start_station_id="STA_C",
            end_station_id="STA_F", 
            length=30000,  # 30 km
            track_type=TrackType. SIDING,
            max_speed=60
        )
    ]
    
    # Create junctions
    junctions = [
        Junction(
            id="JCT_A",
            name="New Delhi Junction",
            station_id="STA_A",
            connected_tracks=["TRK_AB", "TRK_AF"],
            current_route="TRK_AB"
        ),
        Junction(
            id="JCT_C", 
            name="Moradabad Junction",
            station_id="STA_C",
            connected_tracks=["TRK_BC", "TRK_CD", "TRK_CF"],
            current_route="TRK_BC"
        )
    ]
    
    return stations, tracks, junctions