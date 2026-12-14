"""Run from backend with python -m unittest -v test_repairs."""
import os
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from models.pathfinding import RouteRequirement
from models.stdcm import create_stdcm_request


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
