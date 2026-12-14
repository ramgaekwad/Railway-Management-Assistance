"""Versioned, crash-safe SQLite storage, migrations, and event history.

Existing legacy application tables (e.g. trains/stations/tracks in root DBs)
are preserved untouched.
"""
from contextlib import closing
from datetime import datetime
import json
import sqlite3
from typing import Any, Callable, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field

from models.infrastructure import (
    BlockSection, Junction, PlatformOccupancy, Station, Track, WeatherConditions,
)
from models.pathfinding import Pathfinder, build_graph_from_controller
from models.trains import Train, TrainSchedule
from models.world_simulation import TrainPhysicsState, WeatherSystem, WorldClock

SCHEMA_VERSION = 2


class InfrastructureSnapshot(BaseModel):
    stations: Dict[str, Station]
    tracks: Dict[str, Track]
    junctions: Dict[str, Junction]


class CheckpointV1(BaseModel):
    version: Literal[1] = 1
    trains: Dict[str, Train]
    schedules: Dict[str, TrainSchedule]
    blocks: Dict[str, BlockSection]
    platforms: Dict[str, PlatformOccupancy]
    clock: WorldClock
    weather: WeatherSystem
    conditions: WeatherConditions
    physics: Dict[str, TrainPhysicsState]


class CheckpointV2(BaseModel):
    version: Literal[2] = 2
    infrastructure: Optional[InfrastructureSnapshot] = None
    trains: Dict[str, Train]
    schedules: Dict[str, TrainSchedule]
    blocks: Dict[str, BlockSection]
    platforms: Dict[str, PlatformOccupancy]
    clock: WorldClock
    weather: WeatherSystem
    conditions: WeatherConditions
    physics: Dict[str, TrainPhysicsState]
    dispatch_holds: Dict[str, float] = Field(default_factory=dict)
    dispatch_proposals: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    state_revision: int = 0
    run_id: int = 1


def platforms(controller):
    for station in controller.stations.values():
        for platform in station.platforms:
            yield f"{station.id}/{platform.id}", platform


def _ensure_schema(db: sqlite3.Connection) -> int:
    """Create versioned tables if missing and migrate v1 schema metadata if needed."""
    has_meta = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_meta'"
    ).fetchone()
    has_checkpoint = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_checkpoint'"
    ).fetchone()

    db.execute(
        "CREATE TABLE IF NOT EXISTS schema_meta "
        "(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS simulation_checkpoint "
        "(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS simulation_events ("
        "seq INTEGER PRIMARY KEY AUTOINCREMENT, "
        "run_id INTEGER NOT NULL DEFAULT 1, "
        "sim_time TEXT NOT NULL, "
        "real_time TEXT NOT NULL, "
        "event_type TEXT NOT NULL, "
        "entity_id TEXT, "
        "payload TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS run_contexts ("
        "run_id INTEGER PRIMARY KEY, "
        "created_at TEXT NOT NULL, "
        "context_json TEXT NOT NULL)"
    )
    cols = {row[1] for row in db.execute("PRAGMA table_info(simulation_events)").fetchall()}
    if "run_id" not in cols:
        db.execute("ALTER TABLE simulation_events ADD COLUMN run_id INTEGER NOT NULL DEFAULT 1")

    if has_meta:
        row = db.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        ).fetchone()
        current_version = int(row[0]) if row else (1 if has_checkpoint else SCHEMA_VERSION)
    else:
        current_version = 1 if has_checkpoint else SCHEMA_VERSION

    if current_version < SCHEMA_VERSION:
        row = db.execute("SELECT payload FROM simulation_checkpoint WHERE id=1").fetchone()
        if row:
            raw = json.loads(row[0])
            if raw.get("version", 1) == 1:
                v1 = CheckpointV1.model_validate(raw)
                v2 = CheckpointV2(
                    infrastructure=None,
                    trains=v1.trains,
                    schedules=v1.schedules,
                    blocks=v1.blocks,
                    platforms=v1.platforms,
                    clock=v1.clock,
                    weather=v1.weather,
                    conditions=v1.conditions,
                    physics=v1.physics,
                )
                db.execute(
                    "INSERT OR REPLACE INTO simulation_checkpoint VALUES (1, ?)",
                    (v2.model_dump_json(),),
                )
        db.execute(
            "INSERT OR REPLACE INTO simulation_events (sim_time, real_time, event_type, entity_id, payload) "
            "VALUES (?, ?, 'schema_migrated', NULL, ?)",
            (
                datetime.now().isoformat(),
                datetime.now().isoformat(),
                json.dumps({"from_version": current_version, "to_version": SCHEMA_VERSION}),
            ),
        )

    db.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    return current_version


def get_schema_version(path) -> int:
    with closing(sqlite3.connect(path)) as db:
        row = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_meta'"
        ).fetchone()
        if not row:
            has_cp = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_checkpoint'"
            ).fetchone()
            return 1 if has_cp else 0
        ver = db.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()
        return int(ver[0]) if ver else 0


def build_checkpoint_payload(controller, dispatch_proposals: Optional[Dict[str, Any]] = None) -> str:
    world = controller.world
    state = CheckpointV2(
        infrastructure=InfrastructureSnapshot(
            stations=controller.stations,
            tracks=controller.tracks,
            junctions=controller.junctions,
        ),
        trains=controller.trains,
        schedules=controller.schedules,
        blocks=controller.block_sections,
        clock=world.clock,
        platforms={
            key: p.current_occupancy
            for key, p in platforms(controller)
            if p.current_occupancy is not None
        },
        weather=world.weather,
        conditions=controller.weather,
        physics=world.physics.states,
        dispatch_holds=getattr(controller, "dispatch_holds", {}),
        dispatch_proposals=dispatch_proposals if dispatch_proposals is not None else getattr(controller, "dispatch_proposals", {}),
        state_revision=getattr(controller, "state_revision", 0),
        run_id=getattr(controller, "run_id", 1),
    )
    return state.model_dump_json()


def save_checkpoint(
    path,
    controller,
    dispatch_proposals: Optional[Dict[str, Any]] = None,
    on_before_events: Optional[Callable[[], None]] = None,
):
    payload = build_checkpoint_payload(controller, dispatch_proposals)
    run_id = getattr(controller, "run_id", 1)
    pending_events = controller.drain_pending_events() if hasattr(controller, "drain_pending_events") else []
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            _ensure_schema(db)
            initial_ctx = getattr(controller, "initial_run_context", None)
            if initial_ctx is not None:
                db.execute(
                    "INSERT OR IGNORE INTO run_contexts (run_id, created_at, context_json) VALUES (?, ?, ?)",
                    (run_id, datetime.now().isoformat(), json.dumps(initial_ctx)),
                )
            db.execute(
                "INSERT OR REPLACE INTO simulation_checkpoint VALUES (1, ?)",
                (payload,),
            )
            if on_before_events is not None:
                on_before_events()
            for evt in pending_events:
                db.execute(
                    "INSERT INTO simulation_events (run_id, sim_time, real_time, event_type, entity_id, payload) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        evt.get("run_id", run_id),
                        evt["sim_time"],
                        evt["real_time"],
                        evt["event_type"],
                        evt.get("entity_id"),
                        json.dumps(evt.get("payload", {})),
                    ),
                )
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            if pending_events and hasattr(controller, "_pending_events"):
                controller._pending_events = pending_events + controller._pending_events
            raise


def record_event(
    path,
    sim_time: datetime,
    event_type: str,
    entity_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
):
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            _ensure_schema(db)
            db.execute(
                "INSERT INTO simulation_events (sim_time, real_time, event_type, entity_id, payload) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    sim_time.isoformat(),
                    datetime.now().isoformat(),
                    event_type,
                    entity_id,
                    json.dumps(payload or {}),
                ),
            )
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise


def load_events(
    path,
    limit: int = 200,
    event_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    run_id: Optional[int] = None,
    offset: Optional[int] = None,
    after_seq: Optional[int] = None,
) -> List[Dict[str, Any]]:
    with closing(sqlite3.connect(path)) as db:
        has_table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_events'"
        ).fetchone()
        if not has_table:
            return []
        cols = {row[1] for row in db.execute("PRAGMA table_info(simulation_events)").fetchall()}
        has_run_id = "run_id" in cols
        clauses = []
        params: List[Any] = []
        if event_type:
            clauses.append("event_type = ?")
            params.append(event_type)
        if entity_id:
            clauses.append("entity_id = ?")
            params.append(entity_id)
        if run_id is not None and has_run_id:
            clauses.append("run_id = ?")
            params.append(run_id)
        if after_seq is not None:
            clauses.append("seq > ?")
            params.append(int(after_seq))
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        run_col = "run_id" if has_run_id else "1"
        if after_seq is not None:
            params.append(limit)
            rows = db.execute(
                f"SELECT seq, {run_col}, sim_time, real_time, event_type, entity_id, payload "
                f"FROM simulation_events {where} ORDER BY seq ASC LIMIT ?",
                params,
            ).fetchall()
        elif offset is None:
            params.append(limit)
            rows = list(
                reversed(
                    db.execute(
                        f"SELECT seq, {run_col}, sim_time, real_time, event_type, entity_id, payload "
                        f"FROM simulation_events {where} ORDER BY seq DESC LIMIT ?",
                        params,
                    ).fetchall()
                )
            )
        else:
            params.extend([limit, max(0, offset)])
            rows = db.execute(
                f"SELECT seq, {run_col}, sim_time, real_time, event_type, entity_id, payload "
                f"FROM simulation_events {where} ORDER BY seq ASC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
    return [
        {
            "seq": row[0],
            "run_id": row[1],
            "sim_time": row[2],
            "real_time": row[3],
            "event_type": row[4],
            "entity_id": row[5],
            "payload": json.loads(row[6]),
        }
        for row in rows
    ]


def load_all_events(
    path,
    run_id: Optional[int] = None,
    after_seq: int = 0,
    page_size: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Return events in ascending sequence order without truncation across runs."""
    with closing(sqlite3.connect(path)) as db:
        has_table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_events'"
        ).fetchone()
        if not has_table:
            return []
        cols = {row[1] for row in db.execute("PRAGMA table_info(simulation_events)").fetchall()}
        has_run_id = "run_id" in cols
        run_col = "run_id" if has_run_id else "1"
        clauses = ["seq > ?"]
        params: List[Any] = [int(after_seq)]
        if run_id is not None and has_run_id:
            clauses.append("run_id = ?")
            params.append(int(run_id))
        where = "WHERE " + " AND ".join(clauses)
        limit_clause = ""
        if page_size is not None:
            limit_clause = " LIMIT ?"
            params.append(int(page_size))
        rows = db.execute(
            f"SELECT seq, {run_col}, sim_time, real_time, event_type, entity_id, payload "
            f"FROM simulation_events {where} ORDER BY seq ASC{limit_clause}",
            params,
        ).fetchall()
    return [
        {
            "seq": row[0],
            "run_id": row[1],
            "sim_time": row[2],
            "real_time": row[3],
            "event_type": row[4],
            "entity_id": row[5],
            "payload": json.loads(row[6]),
        }
        for row in rows
    ]


def count_events(path, run_id: Optional[int] = None) -> int:
    with closing(sqlite3.connect(path)) as db:
        has_table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_events'"
        ).fetchone()
        if not has_table:
            return 0
        cols = {row[1] for row in db.execute("PRAGMA table_info(simulation_events)").fetchall()}
        if run_id is not None and "run_id" in cols:
            row = db.execute("SELECT COUNT(*) FROM simulation_events WHERE run_id = ?", (run_id,)).fetchone()
        else:
            row = db.execute("SELECT COUNT(*) FROM simulation_events").fetchone()
        return int(row[0]) if row else 0


def list_runs(path) -> List[int]:
    with closing(sqlite3.connect(path)) as db:
        has_table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_events'"
        ).fetchone()
        if not has_table:
            return [1]
        cols = {row[1] for row in db.execute("PRAGMA table_info(simulation_events)").fetchall()}
        if "run_id" not in cols:
            return [1]
        has_ctx = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='run_contexts'"
        ).fetchone()
        if has_ctx:
            rows = db.execute(
                "SELECT run_id FROM ("
                "SELECT DISTINCT run_id FROM simulation_events "
                "UNION SELECT DISTINCT run_id FROM run_contexts"
                ") ORDER BY run_id ASC"
            ).fetchall()
        else:
            rows = db.execute("SELECT DISTINCT run_id FROM simulation_events ORDER BY run_id ASC").fetchall()
        return [int(r[0]) for r in rows] or [1]


def load_run_context(path, run_id: int) -> Optional[Dict[str, Any]]:
    """Return stored initial schedule & infrastructure context for run_id, or None if missing."""
    with closing(sqlite3.connect(path)) as db:
        has_ctx = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='run_contexts'"
        ).fetchone()
        if not has_ctx:
            return None
        row = db.execute(
            "SELECT context_json FROM run_contexts WHERE run_id = ?",
            (int(run_id),),
        ).fetchone()
        if not row:
            return None
        return json.loads(row[0])


def clear_events(path):
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            _ensure_schema(db)
            db.execute("DELETE FROM simulation_events")
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise


def restore_checkpoint(path, controller):
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        has_cp = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='simulation_checkpoint'"
        ).fetchone()
        if not has_cp:
            return False
        db.execute("BEGIN IMMEDIATE")
        try:
            _ensure_schema(db)
            row = db.execute("SELECT payload FROM simulation_checkpoint WHERE id=1").fetchone()
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")
            raise
    if not row:
        return False

    raw = json.loads(row[0])
    if raw.get("version", 1) == 1:
        v1 = CheckpointV1.model_validate(raw)
        state = CheckpointV2(
            infrastructure=None,
            trains=v1.trains,
            schedules=v1.schedules,
            blocks=v1.blocks,
            platforms=v1.platforms,
            clock=v1.clock,
            weather=v1.weather,
            conditions=v1.conditions,
            physics=v1.physics,
        )
    else:
        state = CheckpointV2.model_validate(raw)

    if state.infrastructure is not None:
        controller.stations = state.infrastructure.stations
        controller.tracks = state.infrastructure.tracks
        controller.junctions = state.infrastructure.junctions
        # Re-link controller.block_sections to the exact BlockSection instances on tracks.
        controller.block_sections = {}
        for track in controller.tracks.values():
            for block in track.block_sections:
                controller.block_sections[block.id] = block
        controller.pathfinder = Pathfinder(build_graph_from_controller(controller))

    if state.blocks.keys() != controller.block_sections.keys() or state.trains.keys() != state.schedules.keys():
        raise ValueError("Checkpoint does not match the simulator network or schedules")

    controller.trains = state.trains
    controller.schedules = state.schedules
    controller.weather = state.conditions
    controller.world.clock = state.clock
    controller.world.weather = state.weather
    controller.world.physics.states = state.physics
    if hasattr(controller, "dispatch_holds"):
        controller.dispatch_holds = dict(state.dispatch_holds)
    if hasattr(controller, "dispatch_proposals"):
        controller.dispatch_proposals = dict(state.dispatch_proposals)
    if hasattr(controller, "state_revision"):
        controller.state_revision = state.state_revision
    if hasattr(controller, "run_id"):
        controller.run_id = state.run_id
    for key, platform in platforms(controller):
        platform.current_occupancy = state.platforms.get(key)
    # Tracks and the graph share the existing block objects.
    for key, block in controller.block_sections.items():
        saved = state.blocks[key]
        block.is_occupied = saved.is_occupied
        block.occupying_train_id = saved.occupying_train_id
        block.occupation_time = saved.occupation_time
        block.reserved_for_train_id = saved.reserved_for_train_id
    for block in controller.block_sections.values():
        controller._update_signals_for_block(block)
    if hasattr(controller, "initial_run_context"):
        saved_ctx = load_run_context(path, state.run_id)
        if saved_ctx is not None:
            controller.initial_run_context = saved_ctx
    return True
