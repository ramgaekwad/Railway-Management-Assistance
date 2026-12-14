import sqlite3
from datetime import datetime, timedelta
from typing import List, Tuple

from models.infrastructure import (
    Station, Track, Junction, Platform, TrackType, BlockSection,
    StationFacilities, PlatformFacilities, InterlockingSystem,
    InterlockingType, StationCategory, Point, RouteOption, Signal, SignalType
)
from models.trains import Train, TrainType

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

def get_sample_data() -> Tuple[List[Station], List[Track], List[Junction], List[BlockSection]]:
    """Get sample infrastructure data with dynamic platforms and complex features"""
    
    # Create stations with dynamic platforms
    stations = [
        Station(
            id="STA_A",
            name="New Delhi Junction",
            position=0.0,
            station_code="NDLS",
            platforms=[
                Platform(
                    id="PF_A1", 
                    platform_number="1",
                    length=450, 
                    track_id="TRK_AB", 
                    can_handle_trains=["express", "superfast", "local"],
                    facilities=PlatformFacilities(
                        has_waiting_room=True,
                        has_refreshments=True,
                        wheelchair_accessible=True,
                        has_digital_displays=True,
                        has_announcement_system=True,
                        parking_capacity=200
                    ),
                    platform_type="island",
                    electrification="ac",
                    height=840,
                    max_train_length=450,
                    has_cover=True
                ),
                Platform(
                    id="PF_A2", 
                    platform_number="2",
                    length=400, 
                    track_id="TRK_AB", 
                    can_handle_trains=["express", "local"],
                    facilities=PlatformFacilities(
                        has_waiting_room=True,
                        has_digital_displays=True,
                        has_announcement_system=True,
                        wheelchair_accessible=True
                    ),
                    platform_type="side",
                    electrification="ac",
                    max_train_length=400,
                    has_cover=True
                ),
                Platform(
                    id="PF_A3", 
                    platform_number="3",
                    length=300, 
                    track_id="TRK_AF", 
                    can_handle_trains=["local", "freight"],
                    facilities=PlatformFacilities(
                        has_digital_displays=True,
                        wheelchair_accessible=False
                    ),
                    platform_type="side",
                    electrification="ac",
                    max_train_length=300
                ),
                Platform(
                    id="PF_A4", 
                    platform_number="4",
                    length=200, 
                    track_id="TRK_LOOP", 
                    can_handle_trains=["local"],
                    platform_type="bay",
                    electrification="ac",
                    max_train_length=200
                )
            ],
            is_crossing_station=True,
            is_junction=True,
            station_category=StationCategory.MAJOR_TERMINAL,
            annual_passengers=50000000,
            staff_count=500,
            facilities=StationFacilities(
                ticket_counters=20,
                waiting_rooms=5,
                refreshment_rooms=8,
                parking_slots=500,
                wifi_enabled=True,
                atm_count=10,
                medical_facility=True,
                police_station=True,
                control_room=True
            ),
            platform_allocation_strategy="priority_based",
            maximum_platform_capacity=4,
            waiting_area_capacity=2000,
            has_yard=True,
            yard_capacity=50,
            interlocking_system=InterlockingSystem(
                system_type=InterlockingType.COMPUTER_BASED,
                is_operational=True,
                route_locking_enabled=True,
                automatic_signaling=True,
                centralized_control=True
            )
        ),
        Station(
            id="STA_B",
            name="Ghaziabad",
            position=25.0,
            station_code="GZB",
            platforms=[
                Platform(
                    id="PF_B1", 
                    platform_number="1",
                    length=350, 
                    track_id="TRK_AB", 
                    can_handle_trains=["express", "superfast", "local"],
                    facilities=PlatformFacilities(
                        has_waiting_room=True,
                        has_digital_displays=True,
                        has_announcement_system=True,
                        wheelchair_accessible=True,
                        parking_capacity=100
                    ),
                    platform_type="island",
                    electrification="ac",
                    max_train_length=350,
                    has_cover=True
                ),
                Platform(
                    id="PF_B2", 
                    platform_number="2",
                    length=300, 
                    track_id="TRK_BC", 
                    can_handle_trains=["local", "express"],
                    facilities=PlatformFacilities(
                        has_digital_displays=True,
                        wheelchair_accessible=True
                    ),
                    platform_type="side",
                    electrification="ac",
                    max_train_length=300
                ),
                Platform(
                    id="PF_B3", 
                    platform_number="3",
                    length=250, 
                    track_id="TRK_BC", 
                    can_handle_trains=["local"],
                    platform_type="side",
                    electrification="ac",
                    max_train_length=250
                )
            ],
            station_category=StationCategory.JUNCTION,
            annual_passengers=15000000,
            staff_count=150,
            facilities=StationFacilities(
                ticket_counters=8,
                waiting_rooms=3,
                refreshment_rooms=4,
                parking_slots=200,
                wifi_enabled=True,
                atm_count=4,
                medical_facility=True,
                control_room=True
            ),
            platform_allocation_strategy="dynamic",
            maximum_platform_capacity=3,
            waiting_area_capacity=800,
            interlocking_system=InterlockingSystem(
                system_type=InterlockingType.ELECTRONIC,
                automatic_signaling=True
            )
        ),
        Station(
            id="STA_C",
            name="Moradabad Junction",
            position=75.0,
            station_code="MB",
            platforms=[
                Platform(
                    id="PF_C1", 
                    platform_number="1",
                    length=400, 
                    track_id="TRK_BC", 
                    can_handle_trains=["express", "superfast", "local"],
                    facilities=PlatformFacilities(
                        has_waiting_room=True,
                        has_refreshments=True,
                        has_digital_displays=True,
                        has_announcement_system=True,
                        wheelchair_accessible=True,
                        parking_capacity=150
                    ),
                    platform_type="island",
                    electrification="ac",
                    max_train_length=400,
                    has_cover=True
                ),
                Platform(
                    id="PF_C2", 
                    platform_number="2",
                    length=550, 
                    track_id="TRK_CF", 
                    can_handle_trains=["freight"],
                    facilities=PlatformFacilities(),
                    platform_type="side",
                    electrification="ac",
                    max_train_length=800
                ),
                Platform(
                    id="PF_C3", 
                    platform_number="3",
                    length=300, 
                    track_id="TRK_CD", 
                    can_handle_trains=["local", "express"],
                    platform_type="side",
                    electrification="ac",
                    max_train_length=300
                )
            ],
            is_crossing_station=True,
            is_junction=True,
            station_category=StationCategory.JUNCTION,
            annual_passengers=8000000,
            staff_count=120,
            facilities=StationFacilities(
                ticket_counters=6,
                waiting_rooms=2,
                refreshment_rooms=3,
                parking_slots=150,
                wifi_enabled=True,
                atm_count=3,
                medical_facility=True,
                control_room=True
            ),
            platform_allocation_strategy="dynamic",
            maximum_platform_capacity=3,
            waiting_area_capacity=600,
            has_yard=True,
            yard_capacity=30,
            interlocking_system=InterlockingSystem(
                system_type=InterlockingType.ELECTRONIC,
                route_locking_enabled=True,
                automatic_signaling=True
            )
        ),
        Station(
            id="STA_D",
            name="Bareilly",
            position=125.0,
            station_code="BE",
            platforms=[
                Platform(
                    id="PF_D1", 
                    platform_number="1",
                    length=400, 
                    track_id="TRK_CD", 
                    can_handle_trains=["express", "local"],
                    facilities=PlatformFacilities(
                        has_waiting_room=True,
                        has_digital_displays=True,
                        wheelchair_accessible=True
                    ),
                    platform_type="island",
                    electrification="ac",
                    max_train_length=400
                ),
                Platform(
                    id="PF_D2", 
                    platform_number="2",
                    length=250, 
                    track_id="TRK_DE", 
                    can_handle_trains=["local"],
                    platform_type="side",
                    electrification="ac",
                    max_train_length=250
                )
            ],
            station_category=StationCategory.INTERMEDIATE,
            annual_passengers=3000000,
            staff_count=80,
            facilities=StationFacilities(
                ticket_counters=4,
                waiting_rooms=2,
                refreshment_rooms=2,
                parking_slots=100,
                wifi_enabled=False,
                atm_count=2,
                medical_facility=False,
                control_room=False
            ),
            platform_allocation_strategy="fixed",
            maximum_platform_capacity=2,
            waiting_area_capacity=400,
            interlocking_system=InterlockingSystem(
                system_type=InterlockingType.ELECTRICAL
            )
        ),
        Station(
            id="STA_E",
            name="Lucknow",
            position=175.0,
            station_code="LKO",
            platforms=[
                Platform(
                    id="PF_E1", 
                    platform_number="1",
                    length=450, 
                    track_id="TRK_DE", 
                    can_handle_trains=["express", "superfast", "local"],
                    facilities=PlatformFacilities(
                        has_waiting_room=True,
                        has_refreshments=True,
                        has_digital_displays=True,
                        has_announcement_system=True,
                        wheelchair_accessible=True,
                        parking_capacity=300
                    ),
                    platform_type="terminal",
                    electrification="ac",
                    max_train_length=450,
                    has_cover=True
                ),
                Platform(
                    id="PF_E2", 
                    platform_number="2",
                    length=350, 
                    track_id="TRK_DE", 
                    can_handle_trains=["local", "express"],
                    facilities=PlatformFacilities(
                        has_digital_displays=True,
                        wheelchair_accessible=True
                    ),
                    platform_type="side",
                    electrification="ac",
                    max_train_length=350,
                    has_cover=True
                )
            ],
            is_junction=True,
            station_category=StationCategory.MAJOR_TERMINAL,
            annual_passengers=20000000,
            staff_count=250,
            facilities=StationFacilities(
                ticket_counters=12,
                waiting_rooms=4,
                refreshment_rooms=5,
                parking_slots=350,
                wifi_enabled=True,
                atm_count=6,
                medical_facility=True,
                police_station=True,
                control_room=True
            ),
            platform_allocation_strategy="priority_based",
            maximum_platform_capacity=2,
            waiting_area_capacity=1200,
            interlocking_system=InterlockingSystem(
                system_type=InterlockingType.COMPUTER_BASED,
                route_locking_enabled=True,
                automatic_signaling=True,
                centralized_control=True
            )
        ),
        Station(
            id="STA_F",
            name="Central Goods Yard",
            position=45.0,
            station_code="CGY",
            platforms=[
                Platform(
                    id="PF_F1", 
                    platform_number="F1",
                    length=1000, 
                    track_id="TRK_AF", 
                    can_handle_trains=["freight"],
                    platform_type="side",
                    electrification="ac",
                    max_train_length=1000
                ),
                Platform(
                    id="PF_F2", 
                    platform_number="F2",
                    length=800, 
                    track_id="TRK_CF", 
                    can_handle_trains=["freight"],
                    platform_type="side",
                    electrification="ac",
                    max_train_length=800
                )
            ],
            station_category=StationCategory.GOODS_YARD,
            staff_count=50,
            facilities=StationFacilities(
                control_room=True
            ),
            platform_allocation_strategy="fixed",
            maximum_platform_capacity=2,
            has_yard=True,
            yard_capacity=100,
            interlocking_system=InterlockingSystem(
                system_type=InterlockingType.ELECTRICAL
            )
        )
    ]
    
    # Create tracks connecting stations with block sections and signals
    tracks = [
        Track(
            id="TRK_AB",
            name="New Delhi - Ghaziabad Main Line",
            start_station_id="STA_A",
            end_station_id="STA_B",
            length=25000,  # 25 km in meters
            track_type=TrackType.MAIN_LINE,
            max_speed=130,
            gradient=0.5,  # Slight uphill
            curvature=5000,  # Gentle curves
            track_condition="excellent",
            electrification_type="ac_25kv",
            gauge="broad_gauge",
            double_line=True,
            axle_load_limit=22.9,
            signals=[
                Signal(id="SIG_A_HOME", position=0, signal_type=SignalType.HOME, is_automatic=False),
                Signal(id="SIG_A_STARTER", position=500, signal_type=SignalType.STARTER, is_automatic=False),
                Signal(id="SIG_AB_1", position=8000, signal_type=SignalType.DISTANT, is_automatic=True, aspect="green"),
                Signal(id="SIG_AB_2", position=17000, signal_type=SignalType.DISTANT, is_automatic=True, aspect="green"),
                Signal(id="SIG_B_DIST", position=23000, signal_type=SignalType.DISTANT, is_automatic=True)
            ],
            block_sections=[
                BlockSection(id="BLK_AB_1", name="ND-GZB Block 1", start_signal_id="SIG_A_STARTER", 
                            end_signal_id="SIG_AB_1", track_id="TRK_AB", length=7500, 
                            block_type="automatic", has_atp=True),
                BlockSection(id="BLK_AB_2", name="ND-GZB Block 2", start_signal_id="SIG_AB_1", 
                            end_signal_id="SIG_AB_2", track_id="TRK_AB", length=9000,
                            block_type="automatic", has_atp=True),
                BlockSection(id="BLK_AB_3", name="ND-GZB Block 3", start_signal_id="SIG_AB_2", 
                            end_signal_id="SIG_B_DIST", track_id="TRK_AB", length=6000,
                            block_type="automatic", has_atp=True)
            ]
        ),
        Track(
            id="TRK_BC",
            name="Ghaziabad - Moradabad Main Line",
            start_station_id="STA_B",
            end_station_id="STA_C",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=120,
            gradient=-0.3,  # Slight downhill
            curvature=3000,
            track_condition="good",
            electrification_type="ac_25kv",
            gauge="broad_gauge",
            double_line=True,
            axle_load_limit=22.9,
            signals=[
                Signal(id="SIG_B_HOME", position=0, signal_type=SignalType.HOME, is_automatic=False),
                Signal(id="SIG_BC_1", position=16000, signal_type=SignalType.DISTANT, is_automatic=True),
                Signal(id="SIG_BC_2", position=33000, signal_type=SignalType.DISTANT, is_automatic=True),
                Signal(id="SIG_C_DIST", position=48000, signal_type=SignalType.DISTANT, is_automatic=True)
            ],
            block_sections=[
                BlockSection(id="BLK_BC_1", name="GZB-MB Block 1", start_signal_id="SIG_B_HOME", 
                            end_signal_id="SIG_BC_1", track_id="TRK_BC", length=16000,
                            block_type="automatic", has_atp=True),
                BlockSection(id="BLK_BC_2", name="GZB-MB Block 2", start_signal_id="SIG_BC_1", 
                            end_signal_id="SIG_BC_2", track_id="TRK_BC", length=17000,
                            block_type="automatic", has_atp=True),
                BlockSection(id="BLK_BC_3", name="GZB-MB Block 3", start_signal_id="SIG_BC_2", 
                            end_signal_id="SIG_C_DIST", track_id="TRK_BC", length=15000,
                            block_type="automatic", has_atp=True)
            ]
        ),
        Track(
            id="TRK_CD",
            name="Moradabad - Bareilly Main Line",
            start_station_id="STA_C",
            end_station_id="STA_D",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=110,
            gradient=1.2,  # Uphill climb
            curvature=2500,  # Tighter curves
            track_condition="good",
            electrification_type="ac_25kv",
            gauge="broad_gauge",
            double_line=True,
            signals=[
                Signal(id="SIG_C_HOME", position=0, signal_type=SignalType.HOME),
                Signal(id="SIG_CD_1", position=20000, signal_type=SignalType.DISTANT, is_automatic=True),
                Signal(id="SIG_D_DIST", position=48000, signal_type=SignalType.DISTANT, is_automatic=True)
            ],
            block_sections=[
                BlockSection(id="BLK_CD_1", name="MB-BE Block 1", start_signal_id="SIG_C_HOME", 
                            end_signal_id="SIG_CD_1", track_id="TRK_CD", length=20000,
                            block_type="automatic", has_atp=False),
                BlockSection(id="BLK_CD_2", name="MB-BE Block 2", start_signal_id="SIG_CD_1", 
                            end_signal_id="SIG_D_DIST", track_id="TRK_CD", length=28000,
                            block_type="automatic", has_atp=False)
            ]
        ),
        Track(
            id="TRK_DE",
            name="Bareilly - Lucknow Main Line",
            start_station_id="STA_D",
            end_station_id="STA_E",
            length=50000,  # 50 km
            track_type=TrackType.MAIN_LINE,
            max_speed=120,
            gradient=-0.5,
            curvature=4000,
            track_condition="excellent",
            electrification_type="ac_25kv",
            gauge="broad_gauge",
            double_line=True,
            signals=[
                Signal(id="SIG_D_HOME", position=0, signal_type=SignalType.HOME),
                Signal(id="SIG_DE_1", position=25000, signal_type=SignalType.DISTANT, is_automatic=True),
                Signal(id="SIG_E_DIST", position=48000, signal_type=SignalType.DISTANT, is_automatic=True)
            ],
            block_sections=[
                BlockSection(id="BLK_DE_1", name="BE-LKO Block 1", start_signal_id="SIG_D_HOME", 
                            end_signal_id="SIG_DE_1", track_id="TRK_DE", length=25000,
                            block_type="automatic", has_atp=True),
                BlockSection(id="BLK_DE_2", name="BE-LKO Block 2", start_signal_id="SIG_DE_1", 
                            end_signal_id="SIG_E_DIST", track_id="TRK_DE", length=23000,
                            block_type="automatic", has_atp=True)
            ]
        ),
        Track(
            id="TRK_AF",
            name="New Delhi - Goods Yard Siding",
            start_station_id="STA_A",
            end_station_id="STA_F",
            length=20000,  # 20 km
            track_type=TrackType.SIDING,
            max_speed=75,
            gradient=0.0,
            curvature=1500,
            track_condition="fair",
            electrification_type="ac_25kv",
            gauge="broad_gauge",
            double_line=False,
            direction="bidirectional",
            axle_load_limit=25.0,  # Higher for freight
            signals=[
                Signal(id="SIG_AF_1", position=0, signal_type=SignalType.SHUNT),
                Signal(id="SIG_AF_2", position=10000, signal_type=SignalType.DISTANT, is_automatic=False)
            ],
            block_sections=[
                BlockSection(id="BLK_AF_1", name="ND-CGY Block", start_signal_id="SIG_AF_1", 
                            end_signal_id="SIG_AF_2", track_id="TRK_AF", length=20000,
                            block_type="absolute", has_atp=False)
            ]
        ),
        Track(
            id="TRK_CF",
            name="Moradabad - Goods Yard Freight Line",
            start_station_id="STA_C",
            end_station_id="STA_F",
            length=30000,  # 30 km
            track_type=TrackType.GOODS_LINE,
            max_speed=60,
            gradient=0.8,
            curvature=2000,
            track_condition="fair",
            electrification_type="ac_25kv",
            gauge="broad_gauge",
            double_line=False,
            axle_load_limit=25.0,
            signals=[
                Signal(id="SIG_CF_1", position=0, signal_type=SignalType.SHUNT),
                Signal(id="SIG_CF_2", position=15000, signal_type=SignalType.DISTANT, is_automatic=False)
            ],
            block_sections=[
                BlockSection(id="BLK_CF_1", name="MB-CGY Block", start_signal_id="SIG_CF_1", 
                            end_signal_id="SIG_CF_2", track_id="TRK_CF", length=30000,
                            block_type="permissive", max_trains_allowed=2, has_atp=False)
            ]
        )
    ]
    
    # Create junctions with interlocking and route options
    junctions = [
        Junction(
            id="JCT_A",
            name="New Delhi Junction",
            station_id="STA_A",
            connected_tracks=["TRK_AB", "TRK_AF"],
            current_route="TRK_AB",
            points=[
                Point(id="PT_A1", position="normal", point_machine_type="electric"),
                Point(id="PT_A2", position="normal", point_machine_type="electric")
            ],
            route_options=[
                RouteOption(
                    id="ROUTE_A_MAIN",
                    from_track="APPROACH",
                    to_track="TRK_AB",
                    points_required=[{"point_id": "PT_A1", "position": "normal"}],
                    conflicting_routes=["ROUTE_A_GOODS"]
                ),
                RouteOption(
                    id="ROUTE_A_GOODS",
                    from_track="APPROACH",
                    to_track="TRK_AF",
                    points_required=[{"point_id": "PT_A1", "position": "reverse"}],
                    conflicting_routes=["ROUTE_A_MAIN"]
                )
            ]
        ),
        Junction(
            id="JCT_C",
            name="Moradabad Junction",
            station_id="STA_C",
            connected_tracks=["TRK_BC", "TRK_CD", "TRK_CF"],
            current_route="TRK_BC",
            points=[
                Point(id="PT_C1", position="normal", point_machine_type="electric"),
                Point(id="PT_C2", position="normal", point_machine_type="electric"),
                Point(id="PT_C3", position="normal", point_machine_type="hydraulic")
            ],
            route_options=[
                RouteOption(
                    id="ROUTE_C_THROUGH",
                    from_track="TRK_BC",
                    to_track="TRK_CD",
                    points_required=[
                        {"point_id": "PT_C1", "position": "normal"},
                        {"point_id": "PT_C2", "position": "normal"}
                    ],
                    conflicting_routes=["ROUTE_C_GOODS", "ROUTE_C_REVERSE"]
                ),
                RouteOption(
                    id="ROUTE_C_GOODS",
                    from_track="TRK_BC",
                    to_track="TRK_CF",
                    points_required=[
                        {"point_id": "PT_C1", "position": "reverse"},
                        {"point_id": "PT_C3", "position": "normal"}
                    ],
                    conflicting_routes=["ROUTE_C_THROUGH"]
                ),
                RouteOption(
                    id="ROUTE_C_REVERSE",
                    from_track="TRK_CD",
                    to_track="TRK_BC",
                    points_required=[
                        {"point_id": "PT_C2", "position": "reverse"}
                    ],
                    conflicting_routes=["ROUTE_C_THROUGH"]
                )
            ]
        )
    ]
    
    # Collect all block sections from tracks
    block_sections = []
    for track in tracks:
        block_sections.extend(track.block_sections)
    
    # Link block sections in sequence (set next/previous)
    # TRK_AB blocks
    tracks[0].block_sections[0].next_block_section_id = "BLK_AB_2"
    tracks[0].block_sections[0].controls_block_section = "BLK_AB_1"
    tracks[0].block_sections[1].previous_block_section_id = "BLK_AB_1"
    tracks[0].block_sections[1].next_block_section_id = "BLK_AB_3"
    tracks[0].block_sections[2].previous_block_section_id = "BLK_AB_2"
    
    # TRK_BC blocks
    tracks[1].block_sections[0].next_block_section_id = "BLK_BC_2"
    tracks[1].block_sections[1].previous_block_section_id = "BLK_BC_1"
    tracks[1].block_sections[1].next_block_section_id = "BLK_BC_3"
    tracks[1].block_sections[2].previous_block_section_id = "BLK_BC_2"
    
    # TRK_CD blocks
    tracks[2].block_sections[0].next_block_section_id = "BLK_CD_2"
    tracks[2].block_sections[1].previous_block_section_id = "BLK_CD_1"
    
    # TRK_DE blocks
    tracks[3].block_sections[0].next_block_section_id = "BLK_DE_2"
    tracks[3].block_sections[1].previous_block_section_id = "BLK_DE_1"
    
    # Link signals to their controlling block sections
    tracks[0].signals[1].controls_block_section = "BLK_AB_1"  # SIG_A_STARTER controls BLK_AB_1
    tracks[0].signals[2].controls_block_section = "BLK_AB_2"  # SIG_AB_1 controls BLK_AB_2
    tracks[0].signals[3].controls_block_section = "BLK_AB_3"  # SIG_AB_2 controls BLK_AB_3
    
    tracks[1].signals[0].controls_block_section = "BLK_BC_1"  # SIG_B_HOME controls BLK_BC_1
    tracks[1].signals[1].controls_block_section = "BLK_BC_2"  # SIG_BC_1 controls BLK_BC_2
    tracks[1].signals[2].controls_block_section = "BLK_BC_3"  # SIG_BC_2 controls BLK_BC_3
    
    tracks[2].signals[0].controls_block_section = "BLK_CD_1"  # SIG_C_HOME controls BLK_CD_1
    tracks[2].signals[1].controls_block_section = "BLK_CD_2"  # SIG_CD_1 controls BLK_CD_2
    
    tracks[3].signals[0].controls_block_section = "BLK_DE_1"  # SIG_D_HOME controls BLK_DE_1
    tracks[3].signals[1].controls_block_section = "BLK_DE_2"  # SIG_DE_1 controls BLK_DE_2
    
    # Set track direction for double-line sections
    tracks[0].direction = "up"  # TRK_AB UP line
    tracks[1].direction = "up"  # TRK_BC UP line
    tracks[2].direction = "up"  # TRK_CD UP line
    tracks[3].direction = "up"  # TRK_DE UP line
    
    # Update stations with their block sections
    for station in stations:
        if station.id == "STA_A":
            station.block_sections = ["BLK_AB_1", "BLK_AF_1"]
        elif station.id == "STA_B":
            station.block_sections = ["BLK_AB_3", "BLK_BC_1"]
        elif station.id == "STA_C":
            station.block_sections = ["BLK_BC_3", "BLK_CD_1", "BLK_CF_1"]
        elif station.id == "STA_D":
            station.block_sections = ["BLK_CD_2", "BLK_DE_1"]
        elif station.id == "STA_E":
            station.block_sections = ["BLK_DE_2"]
        elif station.id == "STA_F":
            station.block_sections = ["BLK_AF_1", "BLK_CF_1"]
    
    return stations, tracks, junctions, block_sections
