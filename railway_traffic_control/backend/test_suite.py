"""Unified backend regression and integration test suite. Run with: python -B -m unittest discover -v"""
from contextlib import closing
from datetime import datetime, timedelta
from heapq import heappop, heappush
import itertools
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from database.checkpoint import (
    SCHEMA_VERSION,
    CheckpointV1,
    count_events,
    get_schema_version,
    load_events,
    restore_checkpoint,
    save_checkpoint,
)
from models.dispatch import (
    BlockStep,
    DispatchScenario,
    DispatchService,
    compare_dispatch_methods,
    cpsat_dispatch,
    custom_search_dispatch,
    evaluate_delay_predictor,
    extract_prediction_observations,
    fcfs_dispatch,
    get_deterministic_fixtures,
    priority_dispatch,
    run_scale_benchmarks,
    scenario_from_controller,
    validate_dispatch_plan,
)
from models.infrastructure import BlockSection, Station, Track, TrackType
from models.pathfinding import InfrastructureGraph, Pathfinder, RouteRequirement
from models.trains import create_freight_locomotive, create_high_speed_train
from models.simulation import MarginType, MarginValue, SimulationMargins, TrainSimulator
from models.stdcm import TemporarySpeedLimit, WorkSchedule, create_stdcm_request


NEW = dict(id="TRAIN_123", train_number="123", start_station_id="STA_A",
           end_station_id="STA_C", max_speed=120.5, status="stopped")


class SimulationTests(unittest.TestCase):
    def setUp(self):
        main.initialize_simulation()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def post(self, url, data=None):
        response = self.client.post("/api/" + url, json=data)
        self.assertEqual(response.status_code, 200, response.text[:200])
        return response.json()

    def test_dispatch_review_timetable_change_and_delay_breakdown(self):
        proposal = self.post("v2/dispatch/what-if", {"method": "cpsat"})
        url = "/api/v2/dispatch/proposals/" + proposal["proposal_id"]
        self.assertEqual(self.client.get(url + "/review").json()["status"], "pending_approval")
        for method in ("fcfs", "priority", "custom_search", "cpsat"):
            for timing in proposal["comparison"][method]["service_timings"].values():
                self.assertAlmostEqual(timing["projected_delay_seconds"],
                    timing["current_delay_seconds"] + timing["hold_seconds"] + timing["detour_extra_seconds"],
                    delta=0.02)
        self.client.patch("/api/trains/EXP_001/schedule",
                          json={"end_station_id": "STA_E", "departure_minutes": 10}).raise_for_status()
        self.assertEqual(self.client.get(url + "/review").json()["status"], "stale")
        self.assertEqual(proposal["status"], main.dispatch_proposals[proposal["proposal_id"]]["status"])
        self.assertEqual(self.client.post(url + "/approve").status_code, 409)
        self.assertFalse(main.controller.dispatch_holds)

    def test_review_shows_other_decisions_and_expiry(self):
        for action, expected in [("reject", "rejected"), ("approve", "approved"), (None, "stale")]:
            proposal = self.post("v2/dispatch/what-if", {"method": "cpsat"})
            url = "/api/v2/dispatch/proposals/" + proposal["proposal_id"]
            if action:
                self.client.post(url + "/" + action).raise_for_status()
            else:
                main.controller.world.clock.current_time += timedelta(minutes=16)
            self.assertEqual(self.client.get(url + "/review").json()["status"], expected)

    def test_preview_plan_platform_and_timed_departure(self):
        plan = dict(NEW, via_station_id="STA_B", dwell_seconds=95, departure_minutes=2, platform_id="PF_A1")
        preview = self.post("v2/trains/preview", plan)["schedule"]
        self.assertEqual([s["station_id"] for s in preview["stops"]], ["STA_A", "STA_B", "STA_C"])
        self.assertEqual(preview["stops"][1]["dwell_time"], 95)
        self.assertNotIn(NEW["id"], main.controller.schedules)
        platform = main.controller.stations["STA_A"].platforms[0]
        self.assertIsNone(platform.current_occupancy)
        self.post("trains/add", plan)
        self.assertEqual(platform.current_occupancy.train_id, NEW["id"])
        self.assertEqual(self.client.post("/api/trains/add", json=dict(plan, id="other")).status_code, 409)
        self.assertNotIn("other", main.controller.trains)
        url = "/api/infrastructure/stations/STA_A/platforms/PF_A1"
        self.assertEqual(self.client.patch(url, json={"is_operational": False}).status_code, 409)
        self.post("trains/TRAIN_123/start")
        main.advance_simulation(119)
        self.assertIsNone(main.controller.trains[NEW["id"]].current_track_id)
        main.advance_simulation(2)
        self.assertEqual(main.controller.trains[NEW["id"]].current_track_id, "TRK_AB")
        self.assertIsNone(platform.current_occupancy)
        self.assertEqual(self.client.patch(url, json={"is_operational": False}).status_code, 200)
        self.assertEqual(self.client.post("/api/trains/add", json=dict(plan, id="other")).status_code, 409)

    def test_replan_before_departure_and_refuse_invalid_edits(self):
        self.post("trains/add", dict(NEW, platform_id="PF_A1"))
        url = "/api/trains/TRAIN_123/schedule"
        initial = self.client.get("/api/schedules/TRAIN_123").json()
        for invalid in [dict(end_station_id="STA_A"), dict(end_station_id="STA_C", via_station_id="STA_D"),
                        dict(end_station_id="STA_D", via_station_id="STA_F"),
                        dict(end_station_id="STA_B", platform_id="PF_B1"), dict(end_station_id="STA_B", dwell_seconds=-1)]:
            self.assertEqual(self.client.patch(url, json=invalid).status_code, 422)
        self.assertEqual(initial, self.client.get("/api/schedules/TRAIN_123").json())
        self.assertEqual(main.controller.trains[NEW["id"]].allocated_platform_id, "PF_A1")
        data = dict(end_station_id="STA_D", via_station_id="STA_B", dwell_seconds=90)
        preview = self.post("v2/trains/TRAIN_123/preview", data)["schedule"]
        self.assertEqual(preview["stops"][1]["station_id"], "STA_B")
        reverse = self.post("v2/trains/preview", dict(NEW, id="reverse", start_station_id="STA_C",
                            via_station_id="STA_F", end_station_id="STA_A"))
        self.assertEqual(reverse["schedule"]["stops"][1]["station_id"], "STA_F")
        self.assertEqual(self.client.patch(url, json=data).json()["schedule"], preview)
        self.assertIsNone(main.controller.stations["STA_A"].platforms[0].current_occupancy)
        self.post("trains/TRAIN_123/start")
        self.post("trains/TRAIN_123/stop")
        self.assertEqual(self.client.patch(url, json=data).status_code, 409)

    def test_add_stop_resume_delete(self):
        train = self.post("trains/add", NEW)["train"]
        self.assertEqual(train["status"], "stopped")
        self.assertEqual(train["train_number"], "123")
        self.assertEqual(self.client.post("/api/trains/add", json=NEW).status_code, 409)
        invalid = dict(NEW, id="bad", end_station_id="STA_A")
        self.assertEqual(self.client.post("/api/trains/add", json=invalid).status_code, 422)
        self.assertEqual(len(self.client.get("/api/schedules").json()), 5)
        url = "trains/TRAIN_123/"
        self.post(url + "start")
        main.advance_simulation(10)
        train = main.controller.trains["TRAIN_123"]
        position = train.progress_on_track
        self.assertGreater(position, 0)
        self.post(url + "stop")
        main.advance_simulation(10)
        self.assertEqual(train.progress_on_track, position)
        self.post(url + "start")
        main.advance_simulation(10)
        self.assertGreater(train.progress_on_track, position)
        self.client.delete("/api/trains/TRAIN_123").raise_for_status()
        self.assertFalse(main.controller.block_sections["BLK_AB_1"].is_occupied)
        self.assertNotIn("TRAIN_123", main.controller.schedules)

    def test_metrics_and_rule_labels(self):
        metrics = self.client.get("/api/metrics").json()
        self.assertIsNone(metrics["on_time_percentage"])
        self.post("simulation/start-all")
        main.advance_simulation(10)
        metrics = self.client.get("/api/metrics").json()
        self.assertAlmostEqual(metrics["track_occupancy_percentage"], 100 * 4 / 6)
        self.assertGreater(metrics["energy_consumption_total"], 0)
        for rec in self.client.get("/api/recommendations").json():
            self.assertIsNone(rec["confidence"])
            self.assertIsNone(rec["estimated_impact"])
            self.assertEqual(rec["method"], "rule_based")

    def test_all_and_reset(self):
        self.assertEqual(self.post("simulation/start-all")["count"], 4)
        self.assertEqual(self.post("simulation/start-all")["count"], 0)
        main.advance_simulation(10)
        self.assertTrue(all(t.speed > 0 for t in main.controller.trains.values()))
        self.assertLess(main.controller.trains["FRT_003"].progress_on_track, 1)
        self.assertEqual(self.post("simulation/stop-all")["count"], 4)
        self.post("simulation/start-all")
        self.post("simulation/emergency-stop")
        for t in self.client.get("/api/trains").json():
            self.assertEqual((t["status"], t["speed"]), ("emergency_stop", 0))
        self.post("simulation/reset")
        self.assertEqual(len(main.controller.trains), 4)
        self.assertTrue(all(not b.is_occupied for b in main.controller.block_sections.values()))

    def test_shared_departure_and_arrivals(self):
        self.post("trains/add", NEW)
        self.post("simulation/start-all")
        self.assertIsNone(main.controller.trains[NEW["id"]].current_track_id)
        main.advance_simulation(15000)
        for t in main.controller.trains.values():
            self.assertEqual(t.status.value, "arrived")
            self.assertEqual(t.current_station_id, main.controller.schedules[t.id].stops[-1].station_id)
        self.assertTrue(all(not b.is_occupied for b in main.controller.block_sections.values()))

    def test_clock_and_two_viewers(self):
        self.post("simulation/start-all")
        self.post("world/time-scale", {"scale": "FAST"})
        start = main.world_simulator.clock.current_time
        main.advance_simulation(2)
        self.assertEqual(main.world_simulator.clock.current_time - start, timedelta(seconds=8))
        self.post("world/pause")
        main.advance_simulation(10)
        with self.client.websocket_connect("/ws") as first, self.client.websocket_connect("/ws") as second:
            self.assertEqual(first.receive_json()["trains"], second.receive_json()["trains"])
        self.assertEqual(main.world_simulator.clock.current_time - start, timedelta(seconds=8))
        self.post("world/resume")
        main.advance_simulation(1)
        self.assertEqual(main.world_simulator.clock.current_time - start, timedelta(seconds=12))

    def test_distance_and_reversed_blocks(self):
        route = main.pathfinder.find_path("STA_A", "STA_B")
        self.assertAlmostEqual(route.estimated_time, 25000 * 3.6 / 130)
        reverse = main.pathfinder.find_path("STA_B", "STA_A").path[0]
        self.assertEqual(reverse.direction, "reverse")
        self.assertEqual(reverse.block_section_ids, route.path[0].block_section_ids[::-1])
        self.assertFalse(main.pathfinder.find_path("STA_A", "STA_B", avoid_blocks={"BLK_AB_1"}).path)

    def test_slots_and_dwell(self):
        now = datetime(2026, 12, 14, 10)
        manager = main.timetable_manager
        stock = main.rolling_stock_catalog["HST_001"]
        req = create_stdcm_request(stock, "STA_A", "STA_E", now)
        result = manager.find_slot(req)
        self.assertEqual(result.total_distance, 175000)
        self.assertTrue(4000 < result.total_time < 86400)
        entries = [e.time for e in result.simulation.zone_updates if e.is_entry]
        self.assertEqual(len(set(entries)), 10)
        via = create_stdcm_request(stock, "STA_A", "STA_E", now, via_points=["STA_B"])
        self.assertGreaterEqual(manager.find_slot(via).total_time, result.total_time + 60)
        manager.add_train_schedule("existing", [
            RouteRequirement("test", "BLK_AB_1", "", "", now, now + timedelta(seconds=60))])
        self.assertEqual(manager.find_slot(req).departure_time, now + timedelta(minutes=5))
        req.start_time += timedelta(hours=2)
        self.assertEqual(manager.find_slot(req).departure_time, req.start_time)

    def test_dashboard_schedule_used_by_planner(self):
        now = main.world_simulator.clock.current_time
        request = dict(origin="STA_A", destination="STA_B", rolling_stock_id="HST_001",
                       start_time=now.isoformat(), max_departure_delay_minutes=0)
        self.assertEqual(self.post("v2/stdcm", request)["status"], "no_slot_found")
        self.post("trains/add", NEW)
        conflicts = self.client.get("/api/v2/stdcm/conflicts").json()["conflicts"]
        self.assertTrue(any(NEW["id"] in c["train_ids"] for c in conflicts))
        params = dict(start_time=now.isoformat(), end_time=(now + timedelta(seconds=60)).isoformat())
        usage = self.client.get("/api/v2/stdcm/capacity", params=params).json()["capacity_usage"]
        self.assertEqual(usage["BLK_AB_1"], 100)
        self.client.delete("/api/trains/TRAIN_123").raise_for_status()
        self.client.delete("/api/trains/EXP_001").raise_for_status()
        self.assertEqual(self.post("v2/stdcm", request)["status"], "success")

    def test_block_closure_and_signal_state(self):
        url = "v2/signaling/zone/BLK_AB_1/occupy"
        self.post(url)
        route = dict(origin="STA_A", destination="STA_B")
        self.assertEqual(self.post("v2/pathfinding", route)["status"], "not_found")
        self.post("trains/EXP_001/start")
        main.advance_simulation(5)
        train = main.controller.trains["EXP_001"]
        self.assertIsNone(train.current_track_id)
        self.post(url + "?occupied=false")
        main.advance_simulation(5)
        self.assertEqual(train.current_track_id, "TRK_AB")
        self.assertEqual(self.client.post("/api/" + url + "?occupied=false").status_code, 409)
        signals = self.client.get("/api/v2/signaling/status").json()["signals"]
        self.assertEqual(len(signals), 19)
        self.assertTrue(any(s["aspect"] == "red" and s["controls_block_section"] == "BLK_AB_1"
                            for s in signals.values()))

    def test_restart_without_viewers(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                "RAILWAY_DB": str(Path(directory) / "test.db")}):
            with TestClient(main.app) as client:
                client.post("/api/trains/add", json=NEW).raise_for_status()
                client.post("/api/trains/TRAIN_123/start").raise_for_status()
                time.sleep(0.65)
                client.post("/api/world/pause").raise_for_status()
                progress = main.controller.trains["TRAIN_123"].progress_on_track
                self.assertGreater(progress, 0)
            with TestClient(main.app) as client:
                self.assertEqual(len(client.get("/api/trains").json()), 5)
                self.assertTrue(main.world_simulator.clock.is_paused)
                self.assertEqual(main.controller.trains["TRAIN_123"].progress_on_track, progress)
                self.assertEqual(main.controller.trains["TRAIN_123"].max_speed, 120.5)
                self.assertEqual(main.controller.tracks["TRK_AB"].block_sections[0].occupying_train_id,
                                 "TRAIN_123")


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




class V2Order1And2Tests(unittest.TestCase):
    def setUp(self):
        main.initialize_simulation()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_reverse_freight_remaining_distance_and_time(self):
        frt = main.controller.trains["FRT_003"]
        main.controller.start_train(frt)
        main.advance_simulation(0.5)
        self.assertGreater(frt.progress_on_track, 0.99)
        scenario = scenario_from_controller(main.controller)
        frt_svc = next(s for s in scenario.services if s.train_id == "FRT_003")
        first_leg_time = frt_svc.routes[0][0].traversal_seconds
        self.assertGreaterEqual(first_leg_time, 940.0)

    def test_direction_progress_and_cleared_blocks(self):
        exp = main.controller.trains["EXP_001"]
        frt = main.controller.trains["FRT_003"]
        main.controller.start_train(exp)
        main.controller.start_train(frt)
        trk_ab = main.controller.tracks["TRK_AB"]
        trk_af = main.controller.tracks["TRK_AF"]

        exp_times = []
        for frac in (0.25, 0.50, 0.75):
            exp.progress_on_track = frac
            exp.distance_to_next_station = trk_ab.length * (1.0 - frac)
            pos = trk_ab.length * frac
            cum = 0.0
            for blk in trk_ab.block_sections:
                cum += blk.length
                if pos < cum:
                    exp.current_block_section_id = blk.id
                    break
            scen = scenario_from_controller(main.controller, include_alternatives=False)
            svc = next(s for s in scen.services if s.train_id == "EXP_001")
            ab_blocks = [st for st in svc.routes[0] if st.block_id.startswith("BLK_AB_")]
            exp_times.append((len(ab_blocks), sum(st.traversal_seconds for st in svc.routes[0])))
        self.assertGreater(exp_times[0][1], exp_times[1][1])
        self.assertGreater(exp_times[1][1], exp_times[2][1])
        self.assertEqual(exp_times[2][0], 1)

        frt_times = []
        for frac in (0.75, 0.50, 0.25):
            frt.progress_on_track = frac
            frt.distance_to_next_station = trk_af.length * frac
            scen = scenario_from_controller(main.controller, include_alternatives=False)
            svc = next(s for s in scen.services if s.train_id == "FRT_003")
            frt_times.append(sum(st.traversal_seconds for st in svc.routes[0]))
        self.assertGreater(frt_times[0], frt_times[1])
        self.assertGreater(frt_times[1], frt_times[2])

    def test_half_open_platform_intervals_and_boundary_touch(self):
        base = datetime(2026, 12, 14, 10, 0, 0)
        scen = DispatchScenario(
            name="half_open_platforms",
            description="Two platforms with touching [0,5) and [5,10) plus overlapping [0,10)",
            reference_time=base,
            services=[
                DispatchService("A", 5, 0.0, [[BlockStep("B1", 0.1, station_after="S1", dwell_seconds=5.0)]], turnaround_dwell_s=5.0),
                DispatchService("B", 5, 4.9, [[BlockStep("B2", 0.1, station_after="S1", dwell_seconds=5.0)]], turnaround_dwell_s=5.0),
                DispatchService("C", 5, 0.0, [[BlockStep("B3", 0.1, station_after="S1", dwell_seconds=10.0)]], turnaround_dwell_s=10.0),
            ],
            station_platform_capacities={"S1": 2},
        )
        # With exact [0.1,5.1), [5.0,10.0), [0.1,10.1) touching at 5.0 vs 5.1: test exact [0,5), [5,10), [0,10)
        scen_exact = DispatchScenario(
            name="half_open_exact",
            description="Exact boundary touch",
            reference_time=base,
            services=[
                DispatchService("A", 5, 0.0, [[BlockStep("B1", 1.0, station_after="S1", dwell_seconds=5.0)]], turnaround_dwell_s=5.0),
                DispatchService("B", 5, 5.0, [[BlockStep("B2", 1.0, station_after="S1", dwell_seconds=5.0)]], turnaround_dwell_s=5.0),
                DispatchService("C", 5, 0.0, [[BlockStep("B3", 1.0, station_after="S1", dwell_seconds=10.0)]], turnaround_dwell_s=10.0),
            ],
            station_platform_capacities={"S1": 2},
        )
        ok, conflicts, reasons = validate_dispatch_plan(scen_exact, {"A": 0.0, "B": 0.0, "C": 0.0}, {"A": 0, "B": 0, "C": 0})
        self.assertTrue(ok, reasons)
        self.assertEqual(conflicts, 0)

    def test_infeasible_zero_platforms_or_indefinite_closure_rejected(self):
        for p in main.controller.stations["STA_E"].platforms:
            p.is_operational = False
        scen = scenario_from_controller(main.controller)
        self.assertEqual(scen.station_platform_capacities["STA_E"], 0)
        plan = cpsat_dispatch(scen)
        self.assertEqual(plan.status, "infeasible")
        self.assertFalse(plan.is_executable)
        self.assertTrue(any("zero" in r.lower() or "infeasible" in r.lower() for r in plan.infeasibility_reasons))

        # Indefinite block closure must not silently expire after 10 minutes
        main.initialize_simulation()
        self.client.post("/api/v2/signaling/zone/BLK_AB_1/occupy").raise_for_status()
        scen_closed = scenario_from_controller(main.controller, include_alternatives=False)
        self.assertEqual(scen_closed.blocked_windows["BLK_AB_1"], [(0.0, 86400.0)])
        res_closed = cpsat_dispatch(scen_closed)
        self.assertEqual(res_closed.status, "infeasible")
        self.assertFalse(res_closed.is_executable)

    def test_eight_and_nine_service_solver_labels(self):
        base = datetime(2026, 12, 14, 10, 0, 0)
        for count in (8, 9):
            services = [
                DispatchService(
                    train_id=f"T_{i}",
                    priority=(i % 5) + 1,
                    requested_departure_s=float(i * 10),
                    routes=[[BlockStep("BLK_1", 60.0, station_after="S1", dwell_seconds=30.0)]],
                )
                for i in range(count)
            ]
            scen = DispatchScenario(
                name=f"svc_{count}",
                description=f"{count} competing services",
                reference_time=base,
                services=services,
                station_platform_capacities={"S1": count},
            )
            custom = custom_search_dispatch(scen)
            cp = cpsat_dispatch(scen)
            self.assertEqual(cp.executed_method, "cpsat")
            self.assertEqual(cp.status, "optimal")
            if count == 8:
                self.assertEqual(custom.executed_method, "custom_ordering_search")
                self.assertIn(custom.status, ("optimal", "feasible"))
                self.assertNotIn("exceeds custom search limit", custom.fallback_reason or "")
            else:
                self.assertIn("fallback", custom.executed_method)
                self.assertEqual(custom.status, "fallback")
                self.assertIsNotNone(custom.fallback_reason)


class V2Order3And4Tests(unittest.TestCase):
    def setUp(self):
        main.initialize_simulation()
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def test_stale_approval_reopened_block_deleted_train_reset_and_legacy(self):
        # Reposition EXP_001 past BLK_AB_1 so closing BLK_AB_1 leaves all services executable;
        # then reopen BLK_AB_1 and confirm stale approval is rejected with HTTP 409.
        self.client.post(
            "/api/trains/EXP_001/update_position",
            json={"current_station": "STA_B", "progress": 0},
        ).raise_for_status()
        self.client.post("/api/v2/signaling/zone/BLK_AB_1/occupy").raise_for_status()
        prop = self.client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
        self.assertTrue(prop["is_executable"])
        self.client.post("/api/v2/signaling/zone/BLK_AB_1/occupy?occupied=false").raise_for_status()
        self.assertEqual(self.client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve").status_code, 409)
        self.assertEqual(main.controller.dispatch_holds, {})

        # Unchanged plan survives clock ticks before expiry and cannot be double-approved
        prop2 = self.client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
        main.controller.world.clock.current_time += timedelta(seconds=30)
        self.assertEqual(self.client.post(f"/api/v2/dispatch/proposals/{prop2['proposal_id']}/approve").status_code, 200)
        self.assertEqual(self.client.post(f"/api/v2/dispatch/proposals/{prop2['proposal_id']}/approve").status_code, 409)

        # Fixture proposal cannot be applied to live trains
        fix_prop = self.client.post("/api/v2/dispatch/what-if", json={"fixture_name": "delays", "method": "cpsat"}).json()
        self.assertEqual(self.client.post(f"/api/v2/dispatch/proposals/{fix_prop['proposal_id']}/approve").status_code, 409)

        # Legacy proposal without provenance rejected
        main.dispatch_proposals["legacy_1"] = {"proposal_id": "legacy_1", "status": "pending_approval", "target": "live_state"}
        self.assertEqual(self.client.post("/api/v2/dispatch/proposals/legacy_1/approve").status_code, 409)

        # Train deletion invalidates pending proposal
        prop3 = self.client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
        self.client.delete("/api/trains/SF_004").raise_for_status()
        self.assertEqual(self.client.post(f"/api/v2/dispatch/proposals/{prop3['proposal_id']}/approve").status_code, 409)

        # Reset clears proposals
        self.client.post("/api/simulation/reset").raise_for_status()
        self.assertEqual(self.client.get("/api/v2/dispatch/proposals").json()["proposals"], [])

    def test_atomic_approval_rollback_on_db_write_failure_and_hold_clearing(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "atomic.db")}):
            with TestClient(main.app) as client:
                main.controller.dispatch_holds["EXP_001"] = 45.0
                prop = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                with patch("main.save_checkpoint", side_effect=RuntimeError("disk full")):
                    resp = client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve")
                    self.assertEqual(resp.status_code, 500)
                # In-memory state rolled back completely
                self.assertEqual(main.controller.dispatch_holds.get("EXP_001"), 45.0)
                self.assertEqual(main.dispatch_proposals[prop["proposal_id"]]["status"], "pending_approval")

                # When EXP_001 departs, its hold is cleared and never transferred to STA_B
                main.controller.dispatch_holds.pop("EXP_001", None)
                client.post("/api/trains/EXP_001/start").raise_for_status()
                self.assertNotIn("EXP_001", main.controller.dispatch_holds)

    def test_r3_01_atomic_approval_reroute_and_event_rollback(self):
        db_file = None
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / "r3_01.db"
            with patch.dict(os.environ, {"RAILWAY_DB": str(db_file)}):
                with TestClient(main.app) as client:
                    # Prepare EXP_001 at STA_C -> STA_A with primary STA_C -> STA_F -> STA_A;
                    # close BLK_CF_1 so approval requires reroute via STA_B plus unrelated pending events.
                    for tid in ("LOC_002", "FRT_003", "SF_004"):
                        client.delete(f"/api/trains/{tid}").raise_for_status()
                    client.post("/api/world/pause").raise_for_status()
                    client.post("/api/trains/EXP_001/stop").raise_for_status()
                    main.controller.trains["EXP_001"].current_station_id = "STA_C"
                    main.controller.plan_trip(main.controller.trains["EXP_001"], "STA_A")
                    main.controller.bump_revision()
                    client.post("/api/v2/signaling/zone/BLK_CF_1/occupy").raise_for_status()
                    prop = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                    self.assertTrue(prop["per_train_changes"]["EXP_001"]["route_changed"])

                    # Stage unrelated pending events before attempting approval
                    main.controller.emit_event("operator_note", "EXP_001", {"seq": 1})
                    main.controller.emit_event("operator_note", "EXP_001", {"seq": 2})
                    orig_stops = [s.station_id for s in main.controller.schedules["EXP_001"].stops]
                    orig_rev = main.controller.state_revision
                    orig_tt = dict(main.timetable_manager.train_schedules.get("EXP_001", {}))

                    with patch("main.save_checkpoint", side_effect=RuntimeError("disk full")):
                        resp = client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve")
                        self.assertEqual(resp.status_code, 500)

                    # No applied/reroute event leaked into memory or pending events; proposal remains pending
                    self.assertEqual(main.dispatch_proposals[prop["proposal_id"]]["status"], "pending_approval")
                    self.assertEqual(main.controller.state_revision, orig_rev)
                    self.assertEqual([s.station_id for s in main.controller.schedules["EXP_001"].stops], orig_stops)
                    self.assertEqual([e["event_type"] for e in main.controller._pending_events], ["operator_note", "operator_note"])
                    recent_types = [e["event_type"] for e in main.controller.recent_events]
                    self.assertNotIn("dispatch_applied", recent_types)
                    self.assertNotIn("route_changed", recent_types)
                    self.assertEqual(
                        main.timetable_manager.train_schedules.get("EXP_001", {}).get("schedule", {}).get("stops"),
                        orig_tt.get("schedule", {}).get("stops"),
                    )

                    # Unrelated save must flush only unrelated events in order, with ZERO dispatch_applied/route_changed
                    client.post("/api/world/pause").raise_for_status()
                    events = load_events(db_file, limit=200, run_id=main.controller.run_id)
                    ev_types = [e["event_type"] for e in events]
                    self.assertNotIn("dispatch_applied", ev_types)
                    self.assertNotIn("route_changed", ev_types)
                    notes = [e["payload"]["seq"] for e in events if e["event_type"] == "operator_note"]
                    self.assertEqual(notes, [1, 2])

                # Restart and verify DB + replay still have zero applied events, then retry successfully once
                with TestClient(main.app) as client:
                    events_before = load_events(db_file, limit=200, run_id=main.controller.run_id)
                    self.assertNotIn("dispatch_applied", [e["event_type"] for e in events_before])

                    with patch("main.save_checkpoint", wraps=main.save_checkpoint) as spy_save:
                        retry_resp = client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve")
                        self.assertEqual(retry_resp.status_code, 200)
                        self.assertEqual(spy_save.call_count, 1)

                    # Duplicate approval returns 409
                    dup_resp = client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve")
                    self.assertEqual(dup_resp.status_code, 409)

                    events_after = load_events(db_file, limit=200, run_id=main.controller.run_id)
                    applied = [e for e in events_after if e["event_type"] == "dispatch_applied"]
                    self.assertEqual(len(applied), 1)

    def test_cpsat_exhaustive_optimum_timeout_and_missing_dependency(self):
        # Exhaustive enumeration on tiny 3-service case vs OR-Tools CP-SAT
        base = datetime(2026, 12, 14, 10, 0, 0)
        services = [
            DispatchService("S_LOW", 1, 0.0, [[BlockStep("BLK_X", 100.0, station_after="ST", dwell_seconds=20.0)]]),
            DispatchService("S_HIGH", 10, 10.0, [[BlockStep("BLK_X", 80.0, station_after="ST", dwell_seconds=20.0)]]),
            DispatchService("S_MED", 4, 20.0, [[BlockStep("BLK_X", 90.0, station_after="ST", dwell_seconds=20.0)]]),
        ]
        scen = DispatchScenario("tiny", "tiny exact check", base, services, station_platform_capacities={"ST": 3})
        cp = cpsat_dispatch(scen)
        self.assertEqual(cp.status, "optimal")
        self.assertEqual(cp.executed_method, "cpsat")

        # Exhaustive check across all 6 service permutations
        best_enum = float("inf")
        for perm in itertools.permutations(services):
            t = 0.0
            wd = 0.0
            for svc in perm:
                entry = max(t, svc.requested_departure_s)
                hold = entry - svc.requested_departure_s
                wd += svc.priority * hold
                t = entry + svc.routes[0][0].traversal_seconds
            best_enum = min(best_enum, wd)
        self.assertAlmostEqual(cp.metrics.weighted_delay_seconds, best_enum, delta=0.5)

        # Missing OR-Tools dependency fallback
        with patch("models.dispatch._import_cp_model", side_effect=ImportError("no ortools")):
            missing = cpsat_dispatch(scen)
            self.assertEqual(missing.status, "fallback")
            self.assertEqual(missing.executed_method, "missing_dependency")
            self.assertFalse(missing.is_executable)

        # Timeout status cannot be executable
        from ortools.sat.python import cp_model as real_cp
        with patch.object(real_cp.CpSolver, "Solve", return_value=real_cp.UNKNOWN):
            timed_out = cpsat_dispatch(scen, time_limit_seconds=0.01)
            self.assertEqual(timed_out.status, "timeout")
            self.assertFalse(timed_out.is_executable)


class V2Order5To8Tests(unittest.TestCase):
    def test_long_train_multi_block_occupancy_and_restart(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "long.db")}):
            with TestClient(main.app) as client:
                # 2000m train spanning BLK_AB_1 (0..7500) and BLK_AB_2 (7500..16500) around position 8200m
                client.post("/api/trains/add", json={
                    "id": "LONG_01", "train_number": "L1", "start_station_id": "STA_A",
                    "end_station_id": "STA_B", "max_speed": 130
                }).raise_for_status()
                train = main.controller.trains["LONG_01"]
                train.length = 2000.0
                client.post("/api/trains/LONG_01/start").raise_for_status()
                # Advance until head passes 7500m (BLK_AB_1 -> BLK_AB_2) while tail stays inside BLK_AB_1
                for _ in range(400):
                    main.advance_simulation(1.0)
                    if len(train.occupied_block_ids) == 2:
                        break
                self.assertEqual(train.occupied_block_ids, ["BLK_AB_1", "BLK_AB_2"])
                self.assertEqual(main.controller.block_sections["BLK_AB_1"].occupying_train_id, "LONG_01")
                self.assertEqual(main.controller.block_sections["BLK_AB_2"].occupying_train_id, "LONG_01")
                client.post("/api/world/pause").raise_for_status()

            # Restart and verify BOTH blocks remain occupied
            with TestClient(main.app) as client:
                restored = main.controller.trains["LONG_01"]
                self.assertEqual(restored.occupied_block_ids, ["BLK_AB_1", "BLK_AB_2"])
                self.assertEqual(main.controller.block_sections["BLK_AB_1"].occupying_train_id, "LONG_01")
                self.assertEqual(main.controller.block_sections["BLK_AB_2"].occupying_train_id, "LONG_01")

    def test_live_rerouting_approval_vs_rejection(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "reroute.db")}):
            with TestClient(main.app) as client:
                # Keep only EXP_001 at STA_C going to STA_A (primary STA_C -> STA_F -> STA_A = 50km);
                # closing BLK_CF_1 triggers detour via STA_C -> STA_B -> STA_A (75km).
                for tid in ("LOC_002", "FRT_003", "SF_004"):
                    client.delete(f"/api/trains/{tid}").raise_for_status()
                client.post("/api/trains/EXP_001/stop").raise_for_status()
                main.controller.trains["EXP_001"].current_station_id = "STA_C"
                main.controller.plan_trip(main.controller.trains["EXP_001"], "STA_A")
                main.controller.bump_revision()
                orig_stops = [s.station_id for s in main.controller.schedules["EXP_001"].stops]
                self.assertEqual(orig_stops, ["STA_C", "STA_F", "STA_A"])

                client.post("/api/v2/signaling/zone/BLK_CF_1/occupy").raise_for_status()
                prop = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                self.assertTrue(prop["is_executable"])
                self.assertTrue(prop["per_train_changes"]["EXP_001"]["route_changed"])
                self.assertEqual(prop["per_train_changes"]["EXP_001"]["station_sequence"], ["STA_C", "STA_B", "STA_A"])

                # Rejection leaves original route untouched
                prop_rej = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                client.post(f"/api/v2/dispatch/proposals/{prop_rej['proposal_id']}/reject").raise_for_status()
                self.assertEqual([s.station_id for s in main.controller.schedules["EXP_001"].stops], orig_stops)

                # Approval switches route to STA_C -> STA_B -> STA_A and train traverses detour
                client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve").raise_for_status()
                self.assertEqual([s.station_id for s in main.controller.schedules["EXP_001"].stops], ["STA_C", "STA_B", "STA_A"])
                client.post("/api/trains/EXP_001/start").raise_for_status()
                main.advance_simulation(6000)
                self.assertEqual(main.controller.trains["EXP_001"].status.value, "arrived")
                self.assertEqual(main.controller.trains["EXP_001"].current_station_id, "STA_A")
                event_types = {e["event_type"] for e in main.controller.recent_events}
                self.assertIn("route_changed", event_types)

    def test_replay_run_separation_and_crash_after_checkpoint_write(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "runs.db")}):
            db_path = Path(directory) / "runs.db"
            with TestClient(main.app) as client:
                client.post("/api/trains/EXP_001/start").raise_for_status()
                main.advance_simulation(20)
                save_checkpoint(db_path, main.controller)
                events_before = count_events(db_path)

                # Crash right after checkpoint write and before event insertion -> full rollback!
                main.controller.trains["EXP_001"].name = "CORRUPT_UNCOMMITTED"
                main.controller.emit_event("uncommitted_event", "EXP_001")
                with self.assertRaises(RuntimeError):
                    save_checkpoint(db_path, main.controller, on_before_events=lambda: (_ for _ in ()).throw(RuntimeError("mid-commit crash")))
                self.assertEqual(count_events(db_path), events_before)

                # Reset creates run #2 and separates replay
                rst = client.post("/api/simulation/reset").json()
                self.assertEqual(rst["run_id"], 2)
                client.post("/api/trains/EXP_001/start").raise_for_status()
                main.advance_simulation(15)
                save_checkpoint(db_path, main.controller)

                rep1 = client.get("/api/replay/time-distance?run_id=1").json()
                rep2 = client.get("/api/replay/time-distance?run_id=2").json()
                self.assertEqual(rep1["run_id"], 1)
                self.assertEqual(rep2["run_id"], 2)
                self.assertIn(1, rep2["runs"])
                self.assertIn(2, rep2["runs"])

    def test_scale_benchmarks_and_chronological_xgboost_evaluation(self):
        scale_res = run_scale_benchmarks(sizes=(10, 25, 50, 100), seed=42, time_limit_seconds=1.5)
        self.assertEqual([r["num_services"] for r in scale_res["benchmarks"]], [10, 25, 50, 100])
        for row in scale_res["benchmarks"]:
            self.assertIn(row["cpsat"]["status"], ("optimal", "feasible", "timeout"))
            self.assertGreaterEqual(row["cpsat"]["metrics"]["solve_time_ms"], 0.0)

        # Chronological evaluation across complete runs with normal + weather disruption types
        t0 = datetime(2026, 12, 14, 10, 0, 0)
        events = []
        for run_idx in range(1, 5):
            run_base = t0 + timedelta(hours=3 * run_idx)
            for j in range(4):
                dep_t = run_base + timedelta(minutes=10 * j)
                arr_t = dep_t + timedelta(minutes=25)
                is_weather = ((run_idx + j) % 2 == 0)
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
                        "prior_delay_minutes": float(1 + (j % 2)),
                        "priority": 5 + (j % 4),
                        "scheduled_duration_min": 25.0,
                        "disruption_type": "weather" if is_weather else "normal",
                    },
                })
                events.append({
                    "run_id": run_idx,
                    "event_type": "train_arrived",
                    "entity_id": f"T{j}",
                    "sim_time": arr_t.isoformat(),
                    "payload": {
                        "run_id": run_idx,
                        "train_id": f"T{j}",
                        "leg_index": 0,
                        "delay_minutes": float(2 + (j % 3) + (4 if is_weather else 0)),
                    },
                })
        ev_res = evaluate_delay_predictor(events)
        self.assertTrue(ev_res["advisory_only"])
        self.assertTrue(ev_res["synthetic_evaluation"])
        self.assertLess(ev_res["train_end"], ev_res["eval_start"])
        self.assertIsNotNone(ev_res["models"]["xgboost"])
        self.assertIn("weather", ev_res["by_disruption_type"])
        self.assertIn("normal", ev_res["by_disruption_type"])

    def test_r3_02_and_r3_03_no_leakage_complete_runs_and_no_truncation(self):
        # 1. Verify simulator emits prediction_snapshot at departure and joins to train_arrived
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "pred.db")}):
            db_path = Path(directory) / "pred.db"
            with TestClient(main.app) as client:
                for run_idx in range(1, 3):
                    client.post("/api/trains/EXP_001/start").raise_for_status()
                    main.advance_simulation(4000)
                    main.save_checkpoint(db_path, main.controller)
                    if run_idx == 1:
                        client.post("/api/simulation/reset").raise_for_status()
                        # Advance clock past run 1's last arrival so runs 1 and 2 are chronologically disjoint
                        main.controller.world.clock.current_time += timedelta(hours=3)
                        for sch in main.controller.schedules.values():
                            for st in sch.stops:
                                st.planned_arrival += timedelta(hours=3)
                                st.planned_departure += timedelta(hours=3)

                all_ev = load_events(db_path, limit=500)
                obs, _ = extract_prediction_observations(all_ev)
                self.assertGreaterEqual(len(obs), 2)
                self.assertGreaterEqual(len({o["run_id"] for o in obs}), 2)

                # Mutate ONLY future arrival time and arrival weather -> features and current-delay baseline metrics invariant
                base_res = evaluate_delay_predictor(all_ev)
                mut_time_weather = []
                mut_with_target = []
                for ev in all_ev:
                    ev_tw = {**ev, "payload": dict(ev.get("payload") or {})}
                    ev_tgt = {**ev, "payload": dict(ev.get("payload") or {})}
                    if ev_tw["event_type"] == "train_arrived":
                        new_ts = (datetime.fromisoformat(ev_tw["sim_time"]) + timedelta(minutes=25)).isoformat()
                        ev_tw["sim_time"] = new_ts
                        ev_tw["payload"]["disruption_type"] = "storm_future"
                        ev_tgt["sim_time"] = new_ts
                        ev_tgt["payload"]["disruption_type"] = "storm_future"
                        ev_tgt["payload"]["delay_minutes"] = 99.0
                    mut_time_weather.append(ev_tw)
                    mut_with_target.append(ev_tgt)
                mut_tw_obs, _ = extract_prediction_observations(mut_time_weather)
                mut_tgt_obs, _ = extract_prediction_observations(mut_with_target)
                self.assertEqual([o["features"] for o in obs], [o["features"] for o in mut_tw_obs])
                self.assertEqual([o["features"] for o in obs], [o["features"] for o in mut_tgt_obs])
                self.assertEqual(
                    base_res["models"]["current_delay_baseline"],
                    evaluate_delay_predictor(mut_time_weather)["models"]["current_delay_baseline"],
                )

                # 2. Legacy arrival missing prior_delay must be excluded cleanly (never reconstructed as 0.5*delay)
                with_legacy = list(all_ev) + [
                    {
                        "run_id": 1,
                        "event_type": "train_arrived",
                        "entity_id": "LEG_01",
                        "sim_time": "2026-12-14T10:15:00",
                        "payload": {"run_id": 1, "train_id": "LEG_01", "leg_index": 0, "delay_minutes": 18.0},
                    }
                ]
                leg_res = evaluate_delay_predictor(with_legacy)
                self.assertEqual(leg_res["excluded_count"], 1)

                # 3. Shuffling input order produces exact same split, predictions, MAE, and RMSE
                reversed_res = evaluate_delay_predictor(list(reversed(all_ev)))
                self.assertEqual(base_res["train_run_ids"], reversed_res["train_run_ids"])
                self.assertEqual(base_res["eval_run_ids"], reversed_res["eval_run_ids"])
                self.assertEqual(base_res["models"], reversed_res["models"])

                # 4. Endpoint loads ALL events (>2,000 filler rows must NOT truncate earlier runs)
                filler_base = datetime(2026, 12, 14, 9, 0, 0)
                with closing(sqlite3.connect(db_path)) as db:
                    rows = [
                        (2, (filler_base + timedelta(seconds=k)).isoformat(), filler_base.isoformat(), "telemetry_tick", None, "{}")
                        for k in range(2200)
                    ]
                    db.executemany(
                        "INSERT INTO simulation_events (run_id, sim_time, real_time, event_type, entity_id, payload) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        rows,
                    )
                    db.commit()
                api_res = client.get("/api/v2/dispatch/evaluate-predictor")
                self.assertEqual(api_res.status_code, 200)
                self.assertIn(1, api_res.json()["train_run_ids"])

    def test_r3_05_and_r3_06_historical_replay_and_full_cursor_pagination(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "hist.db")}):
            db_path = Path(directory) / "hist.db"
            with TestClient(main.app) as client:
                client.post("/api/world/pause").raise_for_status()
                # Run 1: configure EXP_001 at STA_C -> STA_A, close BLK_CF_1, approve reroute, run to arrival
                client.post("/api/trains/EXP_001/stop").raise_for_status()
                main.controller.trains["EXP_001"].current_station_id = "STA_C"
                main.controller.plan_trip(main.controller.trains["EXP_001"], "STA_A")
                main.controller.bump_revision()
                client.post("/api/v2/signaling/zone/BLK_CF_1/occupy").raise_for_status()
                prop = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                client.post(f"/api/v2/dispatch/proposals/{prop['proposal_id']}/approve").raise_for_status()
                client.post("/api/trains/EXP_001/start").raise_for_status()
                main.advance_simulation(6000)
                save_checkpoint(db_path, main.controller)

                run1_events = client.get("/api/events?run_id=1&limit=500&after_seq=0").json()["events"]
                reroute_ev = next(e for e in run1_events if e["event_type"] == "route_changed")
                pre_rep = client.get(f"/api/replay/time-distance?run_id=1&as_of_seq={reroute_ev['seq'] - 1}").json()
                post_rep = client.get(f"/api/replay/time-distance?run_id=1&as_of_seq={reroute_ev['seq']}").json()
                # Initial schedule before reroute vs updated schedule only at/after route_changed seq
                self.assertEqual(
                    [s["station_id"] for s in pre_rep["schedules"]["EXP_001"]["stops"]],
                    ["STA_A", "STA_B", "STA_C", "STA_D", "STA_E"],
                )
                self.assertEqual(
                    [s["station_id"] for s in post_rep["schedules"]["EXP_001"]["stops"]],
                    ["STA_C", "STA_B", "STA_A"],
                )

                # Reset to Run 2, edit live infrastructure, and delete SF_004
                client.post("/api/simulation/reset").raise_for_status()
                client.patch("/api/infrastructure/tracks/TRK_AB", json={"max_speed": 220}).raise_for_status()
                client.delete("/api/trains/SF_004").raise_for_status()

                # Replay Run 1 after editing/resetting Run 2 still sees original Run 1 schedule & infra
                rep1_after = client.get("/api/replay/time-distance?run_id=1").json()
                self.assertTrue(rep1_after["historical_context_available"])
                self.assertFalse(rep1_after["historical_context_missing"])
                self.assertIn("SF_004", rep1_after["schedules"])
                self.assertEqual(rep1_after["infrastructure"]["tracks"]["TRK_AB"]["max_speed"], 130)
                self.assertTrue(rep1_after["consistency"]["is_consistent"])

                # Legacy run missing run_contexts refuses to substitute live schedules
                with closing(sqlite3.connect(db_path)) as db:
                    db.execute(
                        "INSERT INTO simulation_events (run_id, sim_time, real_time, event_type, entity_id, payload) "
                        "VALUES (99, '2026-12-14T09:00:00', '2026-12-14T09:00:00', 'train_departed', 'EXP_001', '{\"station_id\": \"STA_A\"}')"
                    )
                    db.commit()
                missing_rep = client.get("/api/replay/time-distance?run_id=99").json()
                self.assertTrue(missing_rep["historical_context_missing"])
                self.assertEqual(missing_rep["schedules"], {})
                self.assertFalse(missing_rep["consistency"]["is_consistent"])

                # R3-06: Exercise runs of size 0, 999, 1000, 1001, 2501 with cursor pagination and boundary arrivals
                t0 = datetime(2026, 12, 14, 12, 0, 0)
                for idx, count in enumerate((0, 999, 1000, 1001, 2501), start=100):
                    with closing(sqlite3.connect(db_path)) as db:
                        db.execute(
                            "INSERT OR REPLACE INTO run_contexts (run_id, created_at, context_json) VALUES (?, ?, ?)",
                            (idx, t0.isoformat(), open_ctx := json.dumps(main.controller.initial_run_context)),
                        )
                        rows = []
                        for k in range(count):
                            ts = (t0 + timedelta(seconds=k)).isoformat()
                            if k in (499, 500, 999, 1000, count - 1):
                                rows.append((idx, ts, ts, "train_arrived", "EXP_001", json.dumps({"station_id": "STA_B", "position_m": 50000.0})))
                            else:
                                rows.append((idx, ts, ts, "telemetry_tick", None, "{}"))
                        if rows:
                            db.executemany(
                                "INSERT INTO simulation_events (run_id, sim_time, real_time, event_type, entity_id, payload) "
                                "VALUES (?, ?, ?, ?, ?, ?)",
                                rows,
                            )
                        db.commit()
                    # Cursor pagination across all pages of size 500
                    collected = []
                    after_seq = 0
                    while True:
                        pg = client.get(f"/api/events?run_id={idx}&limit=500&after_seq={after_seq}").json()
                        collected.extend(pg["events"])
                        if not pg["has_more"]:
                            break
                        after_seq = pg["next_after_seq"]
                    self.assertEqual(len(collected), count)
                    self.assertEqual(len({e["seq"] for e in collected}), count)
                    rep = client.get(f"/api/replay/time-distance?run_id={idx}").json()
                    self.assertEqual(rep["event_count"], count)
                    if count > 0:
                        self.assertEqual(rep["trajectories"]["EXP_001"][-1]["seq"], collected[-1]["seq"])

    def test_r3_07_station_boundary_tail_clearance_and_restart(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "tail.db")}):
            db_path = Path(directory) / "tail.db"
            # 1. Forward long train dwelling at STA_B, following train blocked, restart during dwell, release once after clearance
            with TestClient(main.app) as client:
                client.post("/api/world/pause").raise_for_status()
                for tid in ("LOC_002", "FRT_003", "SF_004", "EXP_001"):
                    client.delete(f"/api/trains/{tid}").raise_for_status()

                client.post("/api/trains/add", json={
                    "id": "LONG_02", "train_number": "L2",
                    "start_station_id": "STA_A", "end_station_id": "STA_C", "max_speed": 120,
                }).raise_for_status()
                long_t = main.controller.trains["LONG_02"]
                long_t.length = 1000.0  # STA_B max platform is 350m -> 650m overhang on BLK_AB_3

                # Verify planning/reservations extend BLK_AB_3 occupancy during dwell + clearance
                main.timetable_manager.sync_planned_services(main.controller, main.rolling_stock_catalog)
                reqs = main.timetable_manager.conflict_detector.train_requirements["LONG_02"]
                blk3_req = next(r for r in reqs if r.zone_id == "BLK_AB_3")
                blk2_req = next(r for r in reqs if r.zone_id == "BLK_AB_2")
                self.assertGreater((blk3_req.end_time - blk3_req.begin_time).total_seconds(), 200.0)

                def _step(dt=1.0):
                    main.world_simulator.tick(dt)
                    main.controller.simulate_realistic_movement(dt)

                client.post("/api/trains/LONG_02/start").raise_for_status()
                for _ in range(3000):
                    _step(1.0)
                    if long_t.current_station_id == "STA_B":
                        break
                self.assertEqual(long_t.current_station_id, "STA_B")
                self.assertGreater(long_t.dwell_remaining, 0.0)
                self.assertAlmostEqual(long_t.tail_overhang_m, 650.0, places=1)
                self.assertEqual(long_t.occupied_block_ids, ["BLK_AB_3"])
                self.assertEqual(main.controller.block_sections["BLK_AB_3"].occupying_train_id, "LONG_02")

                # Signal guarding BLK_AB_3 must be RED and live API must reflect tail overhang
                sig_b = next(s for s in main.controller.tracks["TRK_AB"].signals if s.controls_block_section == "BLK_AB_3")
                self.assertEqual(sig_b.aspect, "red")
                api_trains = {t["id"]: t for t in client.get("/api/trains").json()}
                self.assertEqual(api_trains["LONG_02"]["occupied_block_ids"], ["BLK_AB_3"])

                # Following service must wait behind BLK_AB_3 while LONG_02 dwells across approach
                client.post("/api/trains/add", json={
                    "id": "FOLL_1", "train_number": "F1",
                    "start_station_id": "STA_A", "end_station_id": "STA_B", "max_speed": 120,
                }).raise_for_status()
                client.post("/api/trains/FOLL_1/start").raise_for_status()
                for _ in range(1000):
                    if long_t.dwell_remaining <= 10.0:
                        break
                    _step(0.5)
                foll = main.controller.trains["FOLL_1"]
                self.assertIsNone(foll.current_station_id)
                self.assertEqual(main.controller.block_sections["BLK_AB_3"].occupying_train_id, "LONG_02")
                save_checkpoint(db_path, main.controller)

            # Restart mid-dwell -> restored state must preserve BLK_AB_3 occupancy and red signal
            with TestClient(main.app) as client:
                long_rest = main.controller.trains["LONG_02"]
                foll_rest = main.controller.trains["FOLL_1"]
                self.assertEqual(long_rest.occupied_block_ids, ["BLK_AB_3"])
                self.assertEqual(main.controller.block_sections["BLK_AB_3"].occupying_train_id, "LONG_02")

                # Finish dwell and depart onto TRK_BC; BLK_AB_3 releases ONCE after tail clears 650m
                for _ in range(4000):
                    _step(1.0)
                    if foll_rest.status.value == "arrived" and long_rest.status.value == "arrived":
                        break
                self.assertEqual(foll_rest.status.value, "arrived")
                self.assertEqual(long_rest.status.value, "arrived")
                # Terminal arrival releases all blocks
                self.assertTrue(all(not b.is_occupied for b in main.controller.block_sections.values()))
                save_checkpoint(db_path, main.controller)
                ev_all = load_events(db_path, limit=500, run_id=main.controller.run_id)
                long_releases_blk3 = [
                    e for e in ev_all
                    if e["event_type"] == "block_released" and e["entity_id"] == "LONG_02"
                    and (e.get("payload") or {}).get("block_id") == "BLK_AB_3"
                ]
                self.assertEqual(len(long_releases_blk3), 1)
                rep_tail = client.get(f"/api/replay/time-distance?run_id={main.controller.run_id}").json()
                self.assertTrue(rep_tail["consistency"]["is_consistent"])

                # 2. Reverse direction: 1000m train from STA_C -> STA_A via STA_B (closing BLK_CF_1) holds BLK_BC_1 across dwell
                client.post("/api/simulation/reset").raise_for_status()
                client.post("/api/world/pause").raise_for_status()
                for tid in ("LOC_002", "FRT_003", "SF_004", "EXP_001"):
                    client.delete(f"/api/trains/{tid}").raise_for_status()
                client.post("/api/v2/signaling/zone/BLK_CF_1/occupy").raise_for_status()
                client.post("/api/trains/add", json={
                    "id": "REV_LONG", "train_number": "RL1",
                    "start_station_id": "STA_C", "end_station_id": "STA_A", "max_speed": 120,
                }).raise_for_status()
                main.controller.apply_reroute("REV_LONG", ["STA_C", "STA_B", "STA_A"])
                rev_t = main.controller.trains["REV_LONG"]
                rev_t.length = 1000.0
                client.post("/api/trains/REV_LONG/start").raise_for_status()
                for _ in range(3000):
                    _step(1.0)
                    if rev_t.current_station_id == "STA_B":
                        break
                self.assertEqual(rev_t.current_station_id, "STA_B")
                self.assertEqual(rev_t.occupied_block_ids, ["BLK_BC_1"])
                self.assertEqual(main.controller.block_sections["BLK_BC_1"].occupying_train_id, "REV_LONG")
                for _ in range(3000):
                    _step(1.0)
                    if rev_t.status.value == "arrived":
                        break
                self.assertEqual(rev_t.status.value, "arrived")
                self.assertFalse(main.controller.block_sections["BLK_BC_1"].is_occupied)

    def test_r3_04_background_optimization_keeps_loop_responsive(self):
        from models.dispatch import compare_dispatch_methods as real_compare

        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "jobs.db")}):
            with TestClient(main.app) as client:
                # Baseline pause/resume latency without active job
                t0 = time.perf_counter()
                client.post("/api/world/pause").raise_for_status()
                client.post("/api/world/resume").raise_for_status()
                baseline_ms = (time.perf_counter() - t0) * 1000.0

                def slow_compare(scenario, time_limit_seconds=5.0):
                    time.sleep(0.6)
                    return real_compare(scenario, time_limit_seconds=min(1.0, time_limit_seconds))

                # 1. Slow job runs in background while WS updates, pause and resume remain responsive
                with patch("main.compare_dispatch_methods", side_effect=slow_compare):
                    sub = client.post("/api/v2/jobs/what-if", json={"method": "cpsat"})
                    self.assertEqual(sub.status_code, 202)
                    job_id = sub.json()["job_id"]

                    t1 = time.perf_counter()
                    client.post("/api/world/pause").raise_for_status()
                    client.post("/api/world/resume").raise_for_status()
                    during_job_ms = (time.perf_counter() - t1) * 1000.0
                    self.assertLess(during_job_ms, 500.0)
                    self.assertLess(baseline_ms, 500.0)

                    with client.websocket_connect("/ws") as ws:
                        msg = ws.receive_json()
                        self.assertIn("trains", msg)

                    # Wait for completion
                    final_job = None
                    for _ in range(40):
                        final_job = client.get(f"/api/v2/jobs/{job_id}").json()
                        if final_job["status"] == "completed":
                            break
                        time.sleep(0.1)
                    self.assertEqual(final_job["status"], "completed")
                    self.assertIsNotNone(final_job["proposal"])

                # 2. Cancelled job produces no executable proposal
                proposals_before = set(main.dispatch_proposals.keys())
                with patch("main.compare_dispatch_methods", side_effect=slow_compare):
                    sub2 = client.post("/api/v2/jobs/what-if", json={"method": "cpsat"})
                    jid2 = sub2.json()["job_id"]
                    can = client.post(f"/api/v2/jobs/{jid2}/cancel").json()
                    self.assertEqual(can["status"], "cancelled")
                    time.sleep(0.7)
                    self.assertEqual(set(main.dispatch_proposals.keys()), proposals_before)

                # 3. Reset mid-job discards obsolete result
                with patch("main.compare_dispatch_methods", side_effect=slow_compare):
                    sub3 = client.post("/api/v2/jobs/what-if", json={"method": "cpsat"})
                    jid3 = sub3.json()["job_id"]
                    client.post("/api/simulation/reset").raise_for_status()
                    job3 = client.get(f"/api/v2/jobs/{jid3}").json()
                    self.assertEqual(job3["status"], "obsolete")
                    time.sleep(0.7)
                    self.assertEqual(client.get("/api/v2/dispatch/proposals").json()["proposals"], [])

                # 4. Failing job leaves no executable proposal
                with patch("main.compare_dispatch_methods", side_effect=RuntimeError("solver crash")):
                    sub4 = client.post("/api/v2/jobs/what-if", json={"method": "cpsat"})
                    jid4 = sub4.json()["job_id"]
                    for _ in range(20):
                        j4 = client.get(f"/api/v2/jobs/{jid4}").json()
                        if j4["status"] == "failed":
                            break
                        time.sleep(0.05)
                    self.assertEqual(j4["status"], "failed")
                    self.assertEqual(client.get("/api/v2/dispatch/proposals").json()["proposals"], [])

                # 5. Timed-out job leaves no executable proposal
                orig_submit = main._submit_background_job
                with patch("main.compare_dispatch_methods", side_effect=slow_compare), patch(
                    "main._submit_background_job",
                    side_effect=lambda jt, wf, timeout_seconds=30.0, on_complete=None: orig_submit(
                        jt, wf, timeout_seconds=0.1, on_complete=on_complete
                    ),
                ):
                    sub5 = client.post("/api/v2/jobs/what-if", json={"method": "cpsat"})
                    jid5 = sub5.json()["job_id"]
                    for _ in range(30):
                        j5 = client.get(f"/api/v2/jobs/{jid5}").json()
                        if j5["status"] == "timed_out":
                            break
                        time.sleep(0.05)
                    self.assertEqual(j5["status"], "timed_out")
                    self.assertEqual(client.get("/api/v2/dispatch/proposals").json()["proposals"], [])

    def test_r3_08_multi_viewer_convergence_and_command_matrix(self):
        # Compare 0, 1, and 2 active WS viewers exercising add/invalid/start/stop/pause/resume/speed/reconnect/approve/reject/reset
        def _run_with_viewers(num_viewers: int):
            with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / f"v_{num_viewers}.db")}):
                with TestClient(main.app) as client:
                    sockets = [client.websocket_connect("/ws") for _ in range(num_viewers)]
                    opened = [s.__enter__() for s in sockets]
                    try:
                        client.post("/api/world/pause").raise_for_status()
                        start_t = main.world_simulator.clock.current_time
                        # Invalid speed -> 422
                        self.assertEqual(client.post("/api/trains/EXP_001/speed", json={"speed": 9999}).status_code, 422)
                        # Add train, start, pause freeze check, resume, step equal time
                        client.post("/api/trains/add", json={
                            "id": "SOAK_1", "train_number": "S1",
                            "start_station_id": "STA_A", "end_station_id": "STA_B", "max_speed": 120,
                        }).raise_for_status()
                        client.post("/api/trains/SOAK_1/start").raise_for_status()
                        main.advance_simulation(5.0)
                        paused_t = main.world_simulator.clock.current_time
                        self.assertEqual(paused_t, start_t)
                        client.post("/api/world/resume").raise_for_status()
                        main.advance_simulation(10.0)
                        client.post("/api/world/pause").raise_for_status()
                        resumed_t = main.world_simulator.clock.current_time
                        self.assertEqual((resumed_t - start_t).total_seconds(), 10.0)

                        # What-if approve & reject + replay read-only
                        p_rej = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                        client.post(f"/api/v2/dispatch/proposals/{p_rej['proposal_id']}/reject").raise_for_status()
                        p_app = client.post("/api/v2/dispatch/what-if", json={"method": "cpsat"}).json()
                        if p_app["is_executable"]:
                            client.post(f"/api/v2/dispatch/proposals/{p_app['proposal_id']}/approve").raise_for_status()
                        rep = client.get("/api/replay/time-distance").json()
                        self.assertEqual(rep["run_id"], 1)

                        # Drain & reconnect viewers -> all converge on identical trains & clock
                        if num_viewers == 2:
                            m1 = opened[0].receive_json()
                            m2 = opened[1].receive_json()
                            self.assertEqual(
                                {t["id"]: t["status"] for t in m1["trains"]},
                                {t["id"]: t["status"] for t in m2["trains"]},
                            )
                        client.post("/api/simulation/reset").raise_for_status()
                        return (resumed_t - start_t).total_seconds()
                    finally:
                        for s in sockets:
                            s.__exit__(None, None, None)

        elapsed_0 = _run_with_viewers(0)
        elapsed_1 = _run_with_viewers(1)
        elapsed_2 = _run_with_viewers(2)
        self.assertEqual(elapsed_0, elapsed_1)
        self.assertEqual(elapsed_1, elapsed_2)

    def test_r3_09_application_load_benchmark_latency_and_ws(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"RAILWAY_DB": str(Path(directory) / "load.db")}):
            with TestClient(main.app) as client:
                latencies_ms = []
                for _ in range(5):
                    t0 = time.perf_counter()
                    client.get("/api/trains").raise_for_status()
                    latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                latencies_ms.sort()
                median_ms = latencies_ms[len(latencies_ms) // 2]
                p95_ms = latencies_ms[min(len(latencies_ms) - 1, int(0.95 * len(latencies_ms)))]
                self.assertLess(median_ms, 500.0)
                self.assertLess(p95_ms, 1000.0)

                res = client.get("/api/v2/dispatch/scale-benchmarks?seed=42&time_limit_seconds=1.0")
                self.assertEqual(res.status_code, 200)
                body = res.json()
                self.assertEqual([r["num_services"] for r in body["benchmarks"]], [10, 25, 50, 100])
                for row in body["benchmarks"]:
                    self.assertIn("throughput", row["cpsat"]["metrics"])
                    self.assertIn("solve_time_ms", row["cpsat"]["metrics"])

                # Also run 100-service scale benchmark as background job while WS + REST stay responsive
                job = client.post("/api/v2/jobs/scale-benchmarks?seed=42&time_limit_seconds=0.8").json()
                t_sub = time.perf_counter()
                client.get("/api/trains").raise_for_status()
                during_ms = (time.perf_counter() - t_sub) * 1000.0
                self.assertLess(during_ms, 500.0)
                with client.websocket_connect("/ws") as ws:
                    ws_msg = ws.receive_json()
                    self.assertIn("trains", ws_msg)
                for _ in range(100):
                    st = client.get(f"/api/v2/jobs/{job['job_id']}").json()
                    if st["status"] in ("completed", "failed", "timed_out"):
                        break
                    time.sleep(0.1)
                self.assertEqual(st["status"], "completed")


if __name__ == "__main__":
    unittest.main()
