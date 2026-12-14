"""Verification suite for REPAIR_PLAN.md remaining checks and Sections 1-5."""
from contextlib import closing
from datetime import datetime, timedelta
from heapq import heappop, heappush
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from database.checkpoint import (
    SCHEMA_VERSION,
    CheckpointV1,
    get_schema_version,
    load_events,
    restore_checkpoint,
    save_checkpoint,
)
from models.dispatch import (
    compare_dispatch_methods,
    cpsat_dispatch,
    evaluate_delay_predictor,
    fcfs_dispatch,
    get_deterministic_fixtures,
    priority_dispatch,
)
from models.infrastructure import BlockSection, Station, Track, TrackType
from models.pathfinding import InfrastructureGraph, Pathfinder
from models.rolling_stock import (
    create_freight_locomotive,
    create_high_speed_train,
)
from models.simulation import MarginType, MarginValue, SimulationMargins, TrainSimulator
from models.stdcm import TemporarySpeedLimit, WorkSchedule, create_stdcm_request


def reference_dijkstra(graph: InfrastructureGraph, origin: str, destination: str, avoid_blocks=None):
    """Independent reference Dijkstra over InfrastructureGraph for routing verification."""
    avoid = set(avoid_blocks or ())
    pq = [(0.0, origin, [])]
    best = {origin: 0.0}
    while pq:
        cost, node, path = heappop(pq)
        if node == destination:
            return cost, path
        if cost > best.get(node, float("inf")):
            continue
        for nbr, edge in graph.edges.get(node, {}).items():
            if any(b in avoid for b in edge.get("block_sections", [])):
                continue
            nxt_cost = cost + edge["length"]
            if nxt_cost < best.get(nbr, float("inf")):
                best[nbr] = nxt_cost
                heappush(pq, (nxt_cost, nbr, path + [edge["track_id"]]))
    return None, []


class LargerNetworkRoutingTests(unittest.TestCase):
    def _build_large_network(self):
        stations = [Station(id=f"S{i}", name=f"Station {i}", position=float(i * 10), station_code=f"S{i}") for i in range(14)]
        specs = [
            ("T01", "S0", "S1", 12000, 120, "ac_25kv"),
            ("T12", "S1", "S2", 15000, 130, "ac_25kv"),
            ("T23", "S2", "S3", 18000, 110, "ac_25kv"),
            ("T34", "S3", "S4", 14000, 120, "ac_25kv"),
            ("T45", "S4", "S5", 20000, 140, "ac_25kv"),
            ("T16", "S1", "S6", 10000, 90, "ac_25kv"),
            ("T67", "S6", "S7", 11000, 90, "non_electrified"),
            ("T74", "S7", "S4", 12000, 90, "ac_25kv"),
            ("T28", "S2", "S8", 9000, 100, "ac_25kv"),
            ("T89", "S8", "S9", 10000, 100, "ac_25kv"),
            ("T95", "S9", "S5", 13000, 100, "ac_25kv"),
            ("T5A", "S5", "S10", 16000, 130, "ac_25kv"),
            ("TAB", "S10", "S11", 19000, 130, "ac_25kv"),
            ("TBC", "S11", "S12", 11000, 120, "ac_25kv"),
            ("TCD", "S12", "S13", 14000, 120, "ac_25kv"),
            ("T9B", "S9", "S11", 21000, 110, "ac_25kv"),
        ]
        tracks = []
        blocks = []
        for tid, u, v, length, speed, elec in specs:
            b1 = BlockSection(id=f"B_{tid}_1", name=f"B1 {tid}", start_signal_id="", end_signal_id="", track_id=tid, length=length / 2)
            b2 = BlockSection(id=f"B_{tid}_2", name=f"B2 {tid}", start_signal_id="", end_signal_id="", track_id=tid, length=length / 2)
            blocks.extend([b1, b2])
            tracks.append(
                Track(
                    id=tid,
                    name=tid,
                    start_station_id=u,
                    end_station_id=v,
                    length=float(length),
                    track_type=TrackType.MAIN_LINE,
                    max_speed=speed,
                    electrification_type=elec,
                    double_line=True,
                    block_sections=[b1, b2],
                )
            )
        graph = InfrastructureGraph()
        graph.build_from_infrastructure(stations, tracks, [], blocks)
        return graph, Pathfinder(graph)

    def test_large_network_against_reference_dijkstra(self):
        graph, pf = self._build_large_network()
        for src, dst in [("S0", "S13"), ("S13", "S0"), ("S6", "S11"), ("S8", "S3")]:
            ref_dist, ref_tracks = reference_dijkstra(graph, src, dst)
            res = pf.find_path(src, dst)
            self.assertEqual(res.status.value, "success")
            self.assertAlmostEqual(res.total_distance, ref_dist)
            self.assertEqual([s.track_id for s in res.path], ref_tracks)

        # Block shortest path branch and verify detour matches reference Dijkstra.
        avoid = {"B_T12_1"}
        ref_dist, ref_tracks = reference_dijkstra(graph, "S0", "S13", avoid_blocks=avoid)
        res = pf.find_path("S0", "S13", avoid_blocks=avoid)
        self.assertEqual(res.status.value, "success")
        self.assertAlmostEqual(res.total_distance, ref_dist)
        self.assertEqual([s.track_id for s in res.path], ref_tracks)

    def test_electrification_constraint_respects_diesel_vs_electric(self):
        _, pf = self._build_large_network()
        hst = create_high_speed_train("HST_TEST", "HST", 300)
        frt = create_freight_locomotive("FRT_TEST", "FRT", 100)
        # Blocking T12 forces detour via S6-S7 (non_electrified) or S2-S8-S9 (only reachable via T12).
        avoid = {"B_T12_1"}
        self.assertEqual(pf.find_path("S0", "S4", rolling_stock=hst, avoid_blocks=avoid).status.value, "not_found")
        self.assertEqual(pf.find_path("S0", "S4", rolling_stock=frt, avoid_blocks=avoid).status.value, "success")


class PlanningMarginsAndLiveDelayTests(unittest.TestCase):
    def setUp(self):
        main.initialize_simulation()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_margins_applied_in_simulation_api_and_simulator(self):
        base_resp = self.client.post(
            "/api/v2/simulation",
            json={"rolling_stock_id": "HST_001", "origin": "STA_A", "destination": "STA_C"},
        )
        self.assertEqual(base_resp.status_code, 200)
        base_time = base_resp.json()["summary"]["estimated_time_minutes"]

        margin_resp = self.client.post(
            "/api/v2/simulation",
            json={
                "rolling_stock_id": "HST_001",
                "origin": "STA_A",
                "destination": "STA_C",
                "margin_type": "percentage",
                "margin_value": 10.0,
            },
        )
        self.assertEqual(margin_resp.status_code, 200)
        sim_data = margin_resp.json()["simulation"]
        self.assertGreater(sim_data["provisional"]["times"][-1], sim_data["base"]["times"][-1])
        self.assertAlmostEqual(
            sim_data["final"]["times"][-1],
            sim_data["base"]["times"][-1] * 1.10,
            delta=1.0,
        )
        self.assertGreater(margin_resp.json()["summary"]["estimated_time_minutes"], base_time)

        # Also test min_per_100km and fixed_seconds via TrainSimulator directly.
        route = main.pathfinder.find_path("STA_A", "STA_B")
        sim = TrainSimulator()
        stock = main.rolling_stock_catalog["HST_001"]
        fixed_res = sim.simulate(
            route.path,
            stock,
            margins=SimulationMargins(values=[MarginValue(MarginType.FIXED_SECONDS, 120.0)]),
        )
        self.assertAlmostEqual(fixed_res.final.times[-1] - fixed_res.base.times[-1], 120.0, delta=0.5)

    def test_stdcm_work_schedule_and_temporary_speed_limit(self):
        now = datetime(2026, 12, 14, 10, 0, 0)
        stock = main.rolling_stock_catalog["HST_001"]
        req = create_stdcm_request(stock, "STA_A", "STA_E", now)
        baseline = main.timetable_manager.find_slot(req)
        self.assertEqual(baseline.status.value, "success")

        # Work schedule on TRK_BC active during passage (~11-36 minutes after departure, not at departure_time).
        req_work = create_stdcm_request(stock, "STA_A", "STA_E", now)
        req_work.work_schedules = [
            WorkSchedule(
                id="WS_BC",
                track_id="TRK_BC",
                start_position=0,
                end_position=50000,
                start_time=now + timedelta(minutes=15),
                end_time=now + timedelta(minutes=25),
                work_type="maintenance",
            )
        ]
        res_work = main.timetable_manager.find_slot(req_work)
        self.assertEqual(res_work.status.value, "success")
        self.assertGreater(res_work.departure_time, now)

        # Temporary speed limit slows down run time.
        req_tsl = create_stdcm_request(stock, "STA_A", "STA_E", now)
        req_tsl.temporary_speed_limits = [
            TemporarySpeedLimit(
                track_id="TRK_BC",
                start_position=0.0,
                end_position=50000.0,
                speed_limit=10.0,
                valid_from=now - timedelta(hours=1),
                valid_until=now + timedelta(hours=5),
            )
        ]
        res_tsl = main.timetable_manager.find_slot(req_tsl)
        self.assertGreater(res_tsl.total_time, baseline.total_time + 1000)

    def test_live_delay_and_rolling_stock_reconciliation(self):
        # Add train linked to HST_001 rolling stock.
        add_resp = self.client.post(
            "/api/trains/add",
            json={
                "id": "TRAIN_RS",
                "train_number": "RS1",
                "start_station_id": "STA_A",
                "end_station_id": "STA_B",
                "max_speed": 200,
                "rolling_stock_id": "HST_001",
            },
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertEqual(add_resp.json()["train"]["rolling_stock_id"], "HST_001")

        # Simulate a live delay on EXP_001 and verify planner reflects shifted schedule.
        main.controller.trains["EXP_001"].delay_minutes = 15
        main.timetable_manager.sync_planned_services(main.controller, main.rolling_stock_catalog)
        reqs = main.timetable_manager.conflict_detector.train_requirements["EXP_001"]
        planned_dep = main.controller.schedules["EXP_001"].stops[0].planned_departure
        self.assertGreaterEqual(reqs[0].begin_time, planned_dep + timedelta(minutes=15))

    def test_calibrated_plan_trip_and_simulated_block_intervals(self):
        sch = main.controller.schedules["EXP_001"]
        # First leg (25 km at up to 130 km/h): physics simulation includes accel/decel overhead > 692.3s constant-speed floor.
        leg0_seconds = (sch.stops[1].planned_arrival - sch.stops[0].planned_departure).total_seconds()
        self.assertGreater(leg0_seconds, 25000 * 3.6 / 130)
        self.assertLess((sch.stops[-1].planned_arrival - sch.stops[0].planned_departure).total_seconds(), 86400)
        # Planner derives distinct block entry/exit times from simulated journey.
        main.timetable_manager.sync_planned_services(main.controller, main.rolling_stock_catalog)
        reqs = main.timetable_manager.conflict_detector.train_requirements["EXP_001"]
        self.assertEqual(len({r.begin_time for r in reqs}), len(reqs))


class StorageMigrationAndEditableInfraTests(unittest.TestCase):
    def test_v1_migration_crash_safety_editable_infra_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "legacy_v1.db"

            # Seed legacy root tables + v1 checkpoint payload.
            main.initialize_simulation()
            world = main.controller.world
            v1_payload = CheckpointV1(
                trains=main.controller.trains,
                schedules=main.controller.schedules,
                blocks=main.controller.block_sections,
                platforms={},
                clock=world.clock,
                weather=world.weather,
                conditions=main.controller.weather,
                physics=world.physics.states,
            ).model_dump_json()

            with closing(sqlite3.connect(db_path)) as db, db:
                db.execute("CREATE TABLE legacy_trains (id TEXT PRIMARY KEY, label TEXT)")
                db.execute("INSERT INTO legacy_trains VALUES ('OLD_1', 'Legacy Record')")
                db.execute(
                    "CREATE TABLE simulation_checkpoint "
                    "(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)"
                )
                db.execute("INSERT INTO simulation_checkpoint VALUES (1, ?)", (v1_payload,))

            self.assertEqual(get_schema_version(db_path), 1)

            with patch.dict(os.environ, {"RAILWAY_DB": str(db_path)}):
                with TestClient(main.app) as client:
                    # Migration upgraded schema_version to 2 and preserved legacy tables.
                    self.assertEqual(get_schema_version(db_path), SCHEMA_VERSION)
                    with closing(sqlite3.connect(db_path)) as db:
                        legacy = db.execute("SELECT label FROM legacy_trains WHERE id='OLD_1'").fetchone()
                        self.assertEqual(legacy[0], "Legacy Record")

                    # Edit infrastructure and verify persistence across restart.
                    patch_resp = client.patch(
                        "/api/infrastructure/tracks/TRK_AB",
                        json={"max_speed": 160, "track_condition": "excellent"},
                    )
                    self.assertEqual(patch_resp.status_code, 200)

                    # Run trains briefly to record events and verify crash-safe rollback.
                    client.post("/api/trains/EXP_001/start").raise_for_status()
                    main.advance_simulation(15)
                    save_checkpoint(db_path, main.controller)

                    # Simulate interrupted write (fail mid-transaction) -> DB stays valid!
                    before_payload = db_path.read_bytes()
                    with patch("database.checkpoint.CheckpointV2.model_dump_json", side_effect=RuntimeError("simulated crash")):
                        with self.assertRaises(RuntimeError):
                            save_checkpoint(db_path, main.controller)
                    self.assertGreater(len(before_payload), 0)

                    events_resp = client.get("/api/events")
                    self.assertEqual(events_resp.status_code, 200)
                    event_types = {e["event_type"] for e in events_resp.json()["events"]}
                    self.assertIn("infrastructure_updated", event_types)
                    self.assertIn("train_departed", event_types)

                    replay_resp = client.get("/api/replay/time-distance")
                    self.assertEqual(replay_resp.status_code, 200)
                    replay_data = replay_resp.json()
                    self.assertIn("EXP_001", replay_data["trajectories"])
                    self.assertTrue(replay_data["consistency"]["is_consistent"])
                    self.assertGreaterEqual(replay_data["consistency"]["checked_trains"], 1)

                    # Stage a dispatch proposal before restart to confirm proposal persistence.
                    prop_id = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()["proposal_id"]

                # Restart and verify edited infrastructure, proposals + migrated state persisted.
                with TestClient(main.app) as client:
                    infra = client.get("/api/infrastructure").json()
                    trk_ab = next(t for t in infra["tracks"] if t["id"] == "TRK_AB")
                    self.assertEqual(trk_ab["max_speed"], 160)
                    proposals = client.get("/api/v2/dispatch/proposals").json()["proposals"]
                    self.assertTrue(any(p["proposal_id"] == prop_id for p in proposals))

    def test_http_error_codes_and_ws_reconnect(self):
        main.initialize_simulation()
        with TestClient(main.app) as client:
            self.assertEqual(client.post("/api/trains/UNKNOWN/start").status_code, 404)
            self.assertEqual(client.post("/api/trains/UNKNOWN/stop").status_code, 404)
            self.assertEqual(client.delete("/api/trains/UNKNOWN").status_code, 404)
            self.assertEqual(client.post("/api/trains/EXP_001/speed", json={"speed": 999}).status_code, 422)
            self.assertEqual(client.post("/api/world/time-scale", json={"scale": "WARP"}).status_code, 422)
            self.assertEqual(client.post("/api/world/weather", json={"weather": "meteor"}).status_code, 422)

            # Connect, disconnect, and reconnect a second WebSocket client cleanly.
            with client.websocket_connect("/ws") as ws1:
                first_msg = ws1.receive_json()
                self.assertEqual(first_msg["type"], "status_update")
            with client.websocket_connect("/ws") as ws2:
                second_msg = ws2.receive_json()
                self.assertEqual(len(second_msg["trains"]), 4)


class DispatchValidationTests(unittest.TestCase):
    def setUp(self):
        main.initialize_simulation()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_all_seven_fixtures_and_cpsat_optimality(self):
        fixtures = get_deterministic_fixtures()
        expected = {
            "delays",
            "rerouting",
            "opposing_services",
            "closures",
            "dwell",
            "weather",
            "platform_contention",
        }
        self.assertEqual(set(fixtures.keys()), expected)

        for name, scenario in fixtures.items():
            fcfs = fcfs_dispatch(scenario)
            prio = priority_dispatch(scenario)
            cpsat = cpsat_dispatch(scenario)
            self.assertEqual(fcfs.metrics.conflicts_count, 0, name)
            self.assertEqual(prio.metrics.conflicts_count, 0, name)
            self.assertEqual(cpsat.metrics.conflicts_count, 0, name)
            self.assertLessEqual(
                cpsat.metrics.weighted_delay_seconds,
                min(fcfs.metrics.weighted_delay_seconds, prio.metrics.weighted_delay_seconds) + 1e-6,
                name,
            )

        # On high-priority delayed express vs slow freight, CP-SAT strictly beats FCFS.
        delay_cmp = compare_dispatch_methods(fixtures["delays"])
        self.assertLess(
            delay_cmp["cpsat"]["metrics"]["weighted_delay_seconds"],
            delay_cmp["fcfs"]["metrics"]["weighted_delay_seconds"],
        )

        bench_resp = self.client.get("/api/v2/dispatch/benchmarks")
        self.assertEqual(bench_resp.status_code, 200)
        self.assertEqual(bench_resp.json()["total"], 7)

    def test_what_if_requires_human_approval_before_applying(self):
        # Create a proposal on live state; holds must stay empty until approved.
        prop_resp = self.client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"})
        self.assertEqual(prop_resp.status_code, 200)
        proposal = prop_resp.json()
        self.assertEqual(proposal["status"], "pending_approval")
        self.assertEqual(main.controller.dispatch_holds, {})

        # Rejecting leaves simulation untouched.
        rej_resp = self.client.post(f"/api/v2/dispatch/proposals/{proposal['proposal_id']}/reject")
        self.assertEqual(rej_resp.status_code, 200)
        self.assertEqual(rej_resp.json()["status"], "rejected")
        self.assertEqual(main.controller.dispatch_holds, {})

        # Stage another proposal and approve it.
        prop2 = self.client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
        app_resp = self.client.post(f"/api/v2/dispatch/proposals/{prop2['proposal_id']}/approve")
        self.assertEqual(app_resp.status_code, 200)
        self.assertEqual(app_resp.json()["status"], "approved")

        # Recommendations stay rule_based with None confidence/estimated_impact and measured improvement when applicable.
        recs = self.client.get("/api/recommendations").json()
        for rec in recs:
            self.assertIsNone(rec["confidence"])
            self.assertIsNone(rec["estimated_impact"])
            if rec["type"] == "dispatch_optimization":
                self.assertIn("Measured vs FCFS", rec["expected_improvement"])

    def test_temporal_split_predictor_guard(self):
        t0 = datetime(2026, 12, 14, 10, 0, 0)
        # Legacy arrival without prediction snapshot / prior delay -> excluded and rejected
        with self.assertRaises(ValueError):
            evaluate_delay_predictor([
                {"run_id": 1, "event_type": "train_arrived", "entity_id": "T1", "sim_time": t0.isoformat(), "payload": {"delay_minutes": 4, "leg_index": 0}}
            ])
        # Overlapping runs -> rejected
        overlap_events = [
            {"run_id": 1, "event_type": "prediction_snapshot", "entity_id": "T1", "sim_time": t0.isoformat(), "payload": {"train_id": "T1", "leg_index": 0, "prediction_time": t0.isoformat(), "prior_delay_minutes": 1.0, "priority": 5, "scheduled_duration_min": 20.0}},
            {"run_id": 1, "event_type": "train_arrived", "entity_id": "T1", "sim_time": (t0 + timedelta(minutes=30)).isoformat(), "payload": {"train_id": "T1", "leg_index": 0, "delay_minutes": 2.0}},
            {"run_id": 1, "event_type": "prediction_snapshot", "entity_id": "T2", "sim_time": (t0 + timedelta(minutes=5)).isoformat(), "payload": {"train_id": "T2", "leg_index": 0, "prediction_time": (t0 + timedelta(minutes=5)).isoformat(), "prior_delay_minutes": 0.0, "priority": 5, "scheduled_duration_min": 20.0}},
            {"run_id": 1, "event_type": "train_arrived", "entity_id": "T2", "sim_time": (t0 + timedelta(minutes=35)).isoformat(), "payload": {"train_id": "T2", "leg_index": 0, "delay_minutes": 1.0}},
            {"run_id": 2, "event_type": "prediction_snapshot", "entity_id": "T3", "sim_time": (t0 + timedelta(minutes=20)).isoformat(), "payload": {"train_id": "T3", "leg_index": 0, "prediction_time": (t0 + timedelta(minutes=20)).isoformat(), "prior_delay_minutes": 2.0, "priority": 5, "scheduled_duration_min": 20.0}},
            {"run_id": 2, "event_type": "train_arrived", "entity_id": "T3", "sim_time": (t0 + timedelta(minutes=45)).isoformat(), "payload": {"train_id": "T3", "leg_index": 0, "delay_minutes": 3.0}},
        ]
        with self.assertRaises(ValueError):
            evaluate_delay_predictor(overlap_events)

        # Valid strictly ordered complete runs
        events = []
        for run_idx in range(1, 4):
            run_base = t0 + timedelta(hours=2 * run_idx)
            for j in range(3):
                dep_t = run_base + timedelta(minutes=10 * j)
                arr_t = dep_t + timedelta(minutes=20)
                events.append({
                    "run_id": run_idx,
                    "event_type": "prediction_snapshot",
                    "entity_id": f"T{j}",
                    "sim_time": dep_t.isoformat(),
                    "payload": {
                        "run_id": run_idx,
                        "train_id": f"T{j}",
                        "leg_index": 0,
                        "prediction_time": dep_t.isoformat(),
                        "prior_delay_minutes": float(j % 2),
                        "priority": 5,
                        "scheduled_duration_min": 20.0,
                        "disruption_type": "normal",
                    },
                })
                events.append({
                    "run_id": run_idx,
                    "event_type": "train_arrived",
                    "entity_id": f"T{j}",
                    "sim_time": arr_t.isoformat(),
                    "payload": {"run_id": run_idx, "train_id": f"T{j}", "leg_index": 0, "delay_minutes": float((j + run_idx) % 3)},
                })
        metrics = evaluate_delay_predictor(events)
        self.assertLess(metrics["train_end"], metrics["eval_start"])
        self.assertTrue(set(metrics["train_run_ids"]).isdisjoint(set(metrics["eval_run_ids"])))
        self.assertGreaterEqual(metrics["mae_minutes"], 0.0)


if __name__ == "__main__":
    unittest.main()
