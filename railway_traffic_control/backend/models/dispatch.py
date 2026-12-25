"""Dispatch evaluation, independent validator, OR-Tools CP-SAT solver,
deterministic & scale fixtures, what-if snapshots, and chronological delay prediction.
"""
import copy
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
import random
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .trains import build_default_rolling_stock_catalog, reconcile_rolling_stock_for_train

TIME_SCALE_TICKS = 10  # 0.1 second integer precision for CP-SAT


@dataclass
class BlockStep:
    block_id: str
    traversal_seconds: float
    station_after: Optional[str] = None
    dwell_seconds: float = 0.0
    opposing_group: Optional[str] = None
    direction_tag: str = "forward"
    track_id: Optional[str] = None


@dataclass
class DispatchService:
    train_id: str
    priority: int
    requested_departure_s: float
    routes: List[List[BlockStep]]
    current_delay_s: float = 0.0
    base_energy_kwh: float = 120.0
    destination_station_id: Optional[str] = None
    turnaround_dwell_s: float = 60.0
    is_in_progress: bool = False
    route_descriptions: List[str] = field(default_factory=list)
    route_station_sequences: List[List[str]] = field(default_factory=list)


@dataclass
class DispatchScenario:
    name: str
    description: str
    reference_time: datetime
    services: List[DispatchService]
    blocked_windows: Dict[str, List[Tuple[float, float]]] = field(default_factory=dict)
    block_capacities: Dict[str, int] = field(default_factory=dict)
    station_platform_capacities: Dict[str, int] = field(default_factory=dict)
    horizon_s: float = 86400.0
    snapshot_signature: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ScheduledSegment:
    train_id: str
    block_id: str
    start_s: float
    end_s: float
    opposing_group: Optional[str] = None
    direction_tag: str = "forward"


@dataclass
class PlatformStay:
    train_id: str
    station_id: str
    start_s: float
    end_s: float


@dataclass
class DispatchMetrics:
    weighted_delay_seconds: float
    max_wait_seconds: float
    throughput: int
    conflicts_count: int
    energy_kwh: float
    solve_time_ms: float
    objective_value: Optional[float] = None
    best_bound: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weighted_delay_seconds": round(self.weighted_delay_seconds, 2),
            "max_wait_seconds": round(self.max_wait_seconds, 2),
            "throughput": self.throughput,
            "conflicts_count": self.conflicts_count,
            "energy_kwh": round(self.energy_kwh, 2),
            "solve_time_ms": round(self.solve_time_ms, 3),
            "objective_value": round(self.objective_value, 2) if self.objective_value is not None else None,
            "best_bound": round(self.best_bound, 2) if self.best_bound is not None else None,
        }


@dataclass
class DispatchPlan:
    method: str
    scenario_name: str
    holds_seconds: Dict[str, float]
    chosen_routes: Dict[str, int]
    service_timings: Dict[str, Dict[str, float]]
    metrics: DispatchMetrics
    requested_method: str = ""
    executed_method: str = ""
    status: str = "feasible"  # optimal, feasible, infeasible, timeout, fallback
    fallback_reason: Optional[str] = None
    is_executable: bool = True
    unscheduled_trains: List[str] = field(default_factory=list)
    infeasibility_reasons: List[str] = field(default_factory=list)
    per_train_changes: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self):
        if not self.requested_method:
            self.requested_method = self.method
        if not self.executed_method:
            self.executed_method = self.method

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method": self.method,
            "requested_method": self.requested_method,
            "executed_method": self.executed_method,
            "status": self.status,
            "fallback_reason": self.fallback_reason,
            "is_executable": self.is_executable,
            "unscheduled_trains": self.unscheduled_trains,
            "infeasibility_reasons": self.infeasibility_reasons,
            "scenario_name": self.scenario_name,
            "holds_seconds": {k: round(v, 2) for k, v in self.holds_seconds.items()},
            "chosen_routes": self.chosen_routes,
            "service_timings": self.service_timings,
            "per_train_changes": self.per_train_changes,
            "metrics": self.metrics.to_dict(),
        }


def _intervals_overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
    """Half-open interval overlap check for [a0, a1) and [b0, b1)."""
    return a1 > b0 + 1e-9 and b1 > a0 + 1e-9


def _peak_concurrency(intervals: List[Tuple[float, float]]) -> int:
    """Exact sweep-line peak concurrency over half-open intervals [start, end)."""
    events: List[Tuple[float, int]] = []
    for start, end in intervals:
        if end <= start:
            continue
        events.append((start, 1))
        events.append((end, -1))
    # Process exits (-1) before entries (+1) at identical timestamps for half-open [start, end).
    events.sort(key=lambda item: (round(item[0], 9), item[1]))
    cur = 0
    peak = 0
    for _, delta in events:
        cur += delta
        if cur > peak:
            peak = cur
    return peak


def _trace_service(
    service: DispatchService, route_idx: int, hold_s: float
) -> Tuple[List[ScheduledSegment], List[PlatformStay], float, float]:
    route = service.routes[route_idx]
    t = service.requested_departure_s + hold_s
    segments: List[ScheduledSegment] = []
    stays: List[PlatformStay] = []
    for idx, step in enumerate(route):
        start_s = t
        end_s = t + step.traversal_seconds
        segments.append(
            ScheduledSegment(
                train_id=service.train_id,
                block_id=step.block_id,
                start_s=start_s,
                end_s=end_s,
                opposing_group=step.opposing_group,
                direction_tag=step.direction_tag,
            )
        )
        t = end_s
        if step.station_after:
            dwell = step.dwell_seconds if idx < len(route) - 1 else service.turnaround_dwell_s
            if dwell > 0:
                stays.append(
                    PlatformStay(
                        train_id=service.train_id,
                        station_id=step.station_after,
                        start_s=t,
                        end_s=t + dwell,
                    )
                )
                t += dwell
    base_duration = sum(s.traversal_seconds + s.dwell_seconds for s in service.routes[0])
    if service.routes[0] and service.routes[0][-1].station_after:
        base_duration += service.turnaround_dwell_s
    actual_duration = t - (service.requested_departure_s + hold_s)
    detour_extra = max(0.0, actual_duration - base_duration)
    return segments, stays, t, detour_extra


def validate_dispatch_plan(
    scenario: DispatchScenario,
    holds_seconds: Dict[str, float],
    chosen_routes: Dict[str, int],
) -> Tuple[bool, int, List[str]]:
    """Independently validate full service coverage, continuity, closures, opposing use, and peak concurrency."""
    reasons: List[str] = []
    conflicts = 0
    block_intervals: Dict[str, List[Tuple[float, float]]] = {}
    platform_intervals: Dict[str, List[Tuple[float, float]]] = {}
    corridor_segments: Dict[str, List[ScheduledSegment]] = {}

    for svc in scenario.services:
        if svc.train_id not in chosen_routes or svc.train_id not in holds_seconds:
            reasons.append(f"Service {svc.train_id} is unscheduled")
            conflicts += 1
            continue
        r_idx = chosen_routes[svc.train_id]
        hold_s = holds_seconds[svc.train_id]
        if hold_s < -1e-6:
            reasons.append(f"Service {svc.train_id} has negative hold {hold_s}")
            conflicts += 1
            continue
        if not (0 <= r_idx < len(svc.routes)) or not svc.routes[r_idx]:
            reasons.append(f"Service {svc.train_id} selected invalid route {r_idx}")
            conflicts += 1
            continue
        if svc.is_in_progress and (hold_s > 1e-6 or r_idx != 0):
            reasons.append(f"In-progress service {svc.train_id} cannot change active route or add departure hold")
            conflicts += 1
            continue

        segs, stays, _, _ = _trace_service(svc, r_idx, hold_s)
        for seg in segs:
            for blk_start, blk_end in scenario.blocked_windows.get(seg.block_id, []):
                if _intervals_overlap(seg.start_s, seg.end_s, blk_start, blk_end):
                    conflicts += 1
                    reasons.append(
                        f"Service {svc.train_id} enters closed block {seg.block_id} during [{blk_start:.0f}, {blk_end:.0f})"
                    )
            block_intervals.setdefault(seg.block_id, []).append((seg.start_s, seg.end_s))
            if seg.opposing_group:
                corridor_segments.setdefault(seg.opposing_group, []).append(seg)
        for stay in stays:
            platform_intervals.setdefault(stay.station_id, []).append((stay.start_s, stay.end_s))

    for block_id, intervals in block_intervals.items():
        cap = scenario.block_capacities.get(block_id, 1)
        peak = _peak_concurrency(intervals)
        if peak > cap:
            conflicts += peak - cap
            reasons.append(f"Block {block_id} peak occupancy {peak} exceeds capacity {cap}")

    for station_id, intervals in platform_intervals.items():
        pcap = scenario.station_platform_capacities.get(station_id, 99)
        peak = _peak_concurrency(intervals)
        if peak > pcap:
            conflicts += peak - pcap
            reasons.append(f"Station {station_id} peak platform occupancy {peak} exceeds capacity {pcap}")

    for group_id, segs in corridor_segments.items():
        for i, seg_a in enumerate(segs):
            for seg_b in segs[i + 1:]:
                if seg_a.direction_tag != seg_b.direction_tag and _intervals_overlap(
                    seg_a.start_s, seg_a.end_s, seg_b.start_s, seg_b.end_s
                ):
                    conflicts += 1
                    reasons.append(
                        f"Opposing movement on corridor {group_id} between {seg_a.train_id} and {seg_b.train_id}"
                    )

    return conflicts == 0 and len(reasons) == 0, conflicts, reasons


def _check_conflicts_for_addition(
    candidate_segs: List[ScheduledSegment],
    candidate_stays: List[PlatformStay],
    existing_segs: List[ScheduledSegment],
    existing_stays: List[PlatformStay],
    scenario: DispatchScenario,
) -> Tuple[int, List[str]]:
    conflicts = 0
    reasons: List[str] = []
    for seg in candidate_segs:
        for blk_start, blk_end in scenario.blocked_windows.get(seg.block_id, []):
            if _intervals_overlap(seg.start_s, seg.end_s, blk_start, blk_end):
                conflicts += 1
                reasons.append(f"Block {seg.block_id} closed")
        cap = scenario.block_capacities.get(seg.block_id, 1)
        if cap <= 0:
            conflicts += 1
            reasons.append(f"Block {seg.block_id} has zero capacity")
        else:
            overlapping = [
                (other.start_s, other.end_s)
                for other in existing_segs
                if other.block_id == seg.block_id
            ] + [(seg.start_s, seg.end_s)]
            if _peak_concurrency(overlapping) > cap:
                conflicts += 1
                reasons.append(f"Block {seg.block_id} at capacity {cap}")
        if seg.opposing_group:
            for other in existing_segs:
                if (
                    other.opposing_group == seg.opposing_group
                    and other.direction_tag != seg.direction_tag
                    and _intervals_overlap(seg.start_s, seg.end_s, other.start_s, other.end_s)
                ):
                    conflicts += 1
                    reasons.append(f"Opposing traffic on {seg.opposing_group}")
    for stay in candidate_stays:
        pcap = scenario.station_platform_capacities.get(stay.station_id, 99)
        if pcap <= 0:
            conflicts += 1
            reasons.append(f"Station {stay.station_id} has zero operational platforms")
        else:
            overlapping = [
                (other.start_s, other.end_s)
                for other in existing_stays
                if other.station_id == stay.station_id
            ] + [(stay.start_s, stay.end_s)]
            if _peak_concurrency(overlapping) > pcap:
                conflicts += 1
                reasons.append(f"Station {stay.station_id} at platform capacity {pcap}")
    return conflicts, reasons


def _build_per_train_changes(
    scenario: DispatchScenario, holds_seconds: Dict[str, float], chosen_routes: Dict[str, int]
) -> Dict[str, Dict[str, Any]]:
    changes: Dict[str, Dict[str, Any]] = {}
    for svc in scenario.services:
        r_idx = chosen_routes.get(svc.train_id, 0)
        hold_s = holds_seconds.get(svc.train_id, 0.0)
        route_desc = svc.route_descriptions[r_idx] if r_idx < len(svc.route_descriptions) else f"route_{r_idx}"
        station_seq = svc.route_station_sequences[r_idx] if r_idx < len(svc.route_station_sequences) else []
        changes[svc.train_id] = {
            "hold_seconds": round(hold_s, 2),
            "route_index": r_idx,
            "route_changed": r_idx != 0,
            "route_description": route_desc,
            "station_sequence": station_seq,
            "is_in_progress": svc.is_in_progress,
        }
    return changes


def evaluate_dispatch_plan(
    scenario: DispatchScenario,
    holds_seconds: Dict[str, float],
    chosen_routes: Dict[str, int],
    requested_method: str,
    executed_method: Optional[str] = None,
    status: str = "feasible",
    fallback_reason: Optional[str] = None,
    solve_time_ms: float = 0.0,
    objective_value: Optional[float] = None,
    best_bound: Optional[float] = None,
    unscheduled_trains: Optional[List[str]] = None,
    infeasibility_reasons: Optional[List[str]] = None,
) -> DispatchPlan:
    service_timings: Dict[str, Dict[str, float]] = {}
    weighted_delay = 0.0
    max_wait = 0.0
    throughput = 0
    total_energy = 0.0
    unscheduled = list(unscheduled_trains or [])

    for svc in scenario.services:
        if svc.train_id not in holds_seconds or svc.train_id not in chosen_routes:
            if svc.train_id not in unscheduled:
                unscheduled.append(svc.train_id)
            continue
        r_idx = chosen_routes[svc.train_id]
        hold_s = max(0.0, holds_seconds[svc.train_id])
        _, _, completion_s, detour_extra = _trace_service(svc, r_idx, hold_s)
        wait_s = hold_s + detour_extra
        total_delay = svc.current_delay_s + wait_s
        weighted_delay += svc.priority * total_delay
        max_wait = max(max_wait, wait_s)
        if completion_s <= scenario.horizon_s:
            throughput += 1
        total_energy += svc.base_energy_kwh + (hold_s / 60.0) * 0.8 + (detour_extra / 60.0) * 1.2
        service_timings[svc.train_id] = {
            "departure_s": round(svc.requested_departure_s + hold_s, 2),
            "arrival_s": round(completion_s, 2),
            "hold_seconds": round(hold_s, 2),
            "detour_extra_seconds": round(detour_extra, 2),
            "current_delay_seconds": round(svc.current_delay_s, 2),
            "projected_delay_seconds": round(total_delay, 2),
            "route_index": r_idx,
        }

    is_valid, conflicts_count, val_reasons = validate_dispatch_plan(
        scenario, holds_seconds, chosen_routes
    )
    all_reasons = list(dict.fromkeys(list(infeasibility_reasons or []) + val_reasons))
    final_status = status
    if not is_valid and final_status in ("optimal", "feasible"):
        final_status = "infeasible"
    is_executable = is_valid and not unscheduled and final_status in ("optimal", "feasible", "fallback")

    return DispatchPlan(
        method=executed_method or requested_method,
        requested_method=requested_method,
        executed_method=executed_method or requested_method,
        status=final_status,
        fallback_reason=fallback_reason,
        is_executable=is_executable,
        unscheduled_trains=unscheduled,
        infeasibility_reasons=all_reasons,
        scenario_name=scenario.name,
        holds_seconds=holds_seconds,
        chosen_routes=chosen_routes,
        service_timings=service_timings,
        per_train_changes=_build_per_train_changes(scenario, holds_seconds, chosen_routes),
        metrics=DispatchMetrics(
            weighted_delay_seconds=weighted_delay,
            max_wait_seconds=max_wait,
            throughput=throughput,
            conflicts_count=conflicts_count,
            energy_kwh=total_energy,
            solve_time_ms=solve_time_ms,
            objective_value=objective_value if objective_value is not None else weighted_delay,
            best_bound=best_bound,
        ),
    )


def _earliest_feasible_for_service(
    svc: DispatchService,
    existing_segs: List[ScheduledSegment],
    existing_stays: List[PlatformStay],
    scenario: DispatchScenario,
) -> Tuple[bool, int, float, List[ScheduledSegment], List[PlatformStay], float, List[str]]:
    """Find earliest feasible (route_idx, hold_s) or explicitly report infeasibility reasons."""
    best: Optional[Tuple[float, int, float, List[ScheduledSegment], List[PlatformStay]]] = None
    failure_reasons: List[str] = []

    route_indices = [0] if svc.is_in_progress else list(range(len(svc.routes)))
    for route_idx in route_indices:
        route = svc.routes[route_idx]
        if not route:
            continue
        if svc.is_in_progress:
            offsets = [0.0]
        else:
            candidate_offsets: Set[float] = {0.0}
            cum = 0.0
            for idx, step in enumerate(route):
                for blk_start, blk_end in scenario.blocked_windows.get(step.block_id, []):
                    if blk_end < scenario.horizon_s - 1e-6:
                        candidate_offsets.add(max(0.0, blk_end - (svc.requested_departure_s + cum)))
                for seg in existing_segs:
                    if seg.block_id == step.block_id or (
                        step.opposing_group
                        and seg.opposing_group == step.opposing_group
                        and seg.direction_tag != step.direction_tag
                    ):
                        candidate_offsets.add(max(0.0, seg.end_s - (svc.requested_departure_s + cum)))
                cum += step.traversal_seconds
                if step.station_after:
                    for stay in existing_stays:
                        if stay.station_id == step.station_after:
                            candidate_offsets.add(max(0.0, stay.end_s - (svc.requested_departure_s + cum)))
                    dwell = step.dwell_seconds if idx < len(route) - 1 else svc.turnaround_dwell_s
                    cum += dwell
            offsets = sorted(candidate_offsets)

        for hold_s in offsets:
            segs, stays, completion_s, detour_extra = _trace_service(svc, route_idx, hold_s)
            if completion_s > scenario.horizon_s:
                failure_reasons.append(f"{svc.train_id} exceeds horizon on route {route_idx}")
                continue
            conf_count, reasons = _check_conflicts_for_addition(
                segs, stays, existing_segs, existing_stays, scenario
            )
            if conf_count == 0:
                total_wait = hold_s + detour_extra
                if best is None or total_wait < best[0]:
                    best = (total_wait, route_idx, hold_s, segs, stays)
                break
            failure_reasons.extend(reasons)

    if best is None:
        return False, 0, 0.0, [], [], 0.0, list(dict.fromkeys(failure_reasons)) or [f"No feasible slot for {svc.train_id}"]
    total_wait, route_idx, hold_s, segs, stays = best
    return True, route_idx, hold_s, segs, stays, total_wait, []


def _greedy_ordered_dispatch(
    scenario: DispatchScenario,
    ordered_services: List[DispatchService],
    requested_method: str,
    executed_method: Optional[str] = None,
    status: str = "feasible",
    fallback_reason: Optional[str] = None,
) -> DispatchPlan:
    t0 = time.perf_counter()
    existing_segs: List[ScheduledSegment] = []
    existing_stays: List[PlatformStay] = []
    holds: Dict[str, float] = {}
    routes: Dict[str, int] = {}
    unscheduled: List[str] = []
    reasons: List[str] = []

    for svc in ordered_services:
        ok, r_idx, hold_s, segs, stays, _, fail_reasons = _earliest_feasible_for_service(
            svc, existing_segs, existing_stays, scenario
        )
        if not ok:
            unscheduled.append(svc.train_id)
            reasons.extend(fail_reasons)
            continue
        holds[svc.train_id] = hold_s
        routes[svc.train_id] = r_idx
        existing_segs.extend(segs)
        existing_stays.extend(stays)

    solve_ms = (time.perf_counter() - t0) * 1000.0
    final_status = "infeasible" if unscheduled else status
    return evaluate_dispatch_plan(
        scenario=scenario,
        holds_seconds=holds,
        chosen_routes=routes,
        requested_method=requested_method,
        executed_method=executed_method or requested_method,
        status=final_status,
        fallback_reason=fallback_reason,
        solve_time_ms=solve_ms,
        unscheduled_trains=unscheduled,
        infeasibility_reasons=reasons,
    )


def fcfs_dispatch(scenario: DispatchScenario) -> DispatchPlan:
    ordered = sorted(
        scenario.services,
        key=lambda s: (0 if s.is_in_progress else 1, s.requested_departure_s, s.train_id),
    )
    return _greedy_ordered_dispatch(scenario, ordered, "fcfs")


def priority_dispatch(scenario: DispatchScenario) -> DispatchPlan:
    ordered = sorted(
        scenario.services,
        key=lambda s: (0 if s.is_in_progress else 1, -s.priority, s.requested_departure_s, s.train_id),
    )
    return _greedy_ordered_dispatch(scenario, ordered, "priority")


def custom_search_dispatch(
    scenario: DispatchScenario, max_exact_services: int = 8, time_budget_seconds: float = 0.5
) -> DispatchPlan:
    """Bounded exact ordering search up to 8 services; explicitly falls back to FCFS/priority above 8."""
    t0 = time.perf_counter()
    fcfs_sol = fcfs_dispatch(scenario)
    prio_sol = priority_dispatch(scenario)

    services = list(scenario.services)
    n = len(services)
    if n > max_exact_services:
        feasible_cands = [s for s in (fcfs_sol, prio_sol) if s.is_executable]
        chosen = (
            min(feasible_cands, key=lambda s: s.metrics.weighted_delay_seconds)
            if feasible_cands
            else fcfs_sol
        )
        solve_ms = (time.perf_counter() - t0) * 1000.0
        return evaluate_dispatch_plan(
            scenario=scenario,
            holds_seconds=chosen.holds_seconds,
            chosen_routes=chosen.chosen_routes,
            requested_method="custom_search",
            executed_method=f"{chosen.executed_method}_fallback",
            status="infeasible" if not chosen.is_executable else "fallback",
            fallback_reason=f"Service count {n} exceeds custom search limit of {max_exact_services}",
            solve_time_ms=solve_ms,
            unscheduled_trains=chosen.unscheduled_trains,
            infeasibility_reasons=chosen.infeasibility_reasons,
        )

    feasible_cands = [s for s in (fcfs_sol, prio_sol) if s.is_executable]
    best_plan = min(feasible_cands, key=lambda s: s.metrics.weighted_delay_seconds) if feasible_cands else None
    best_ub = best_plan.metrics.weighted_delay_seconds if best_plan else float("inf")
    best_holds = dict(best_plan.holds_seconds) if best_plan else {}
    best_routes = dict(best_plan.chosen_routes) if best_plan else {}
    timed_out = False

    def search(
        remaining: List[DispatchService],
        existing_segs: List[ScheduledSegment],
        existing_stays: List[PlatformStay],
        holds: Dict[str, float],
        routes: Dict[str, int],
        acc_weighted_delay: float,
    ):
        nonlocal best_ub, best_holds, best_routes, timed_out
        if timed_out or (time.perf_counter() - t0) > time_budget_seconds:
            timed_out = True
            return
        if acc_weighted_delay >= best_ub - 1e-6:
            return
        if not remaining:
            best_ub = acc_weighted_delay
            best_holds = dict(holds)
            best_routes = dict(routes)
            return

        rem_lb = sum(s.priority * s.current_delay_s for s in remaining)
        if acc_weighted_delay + rem_lb >= best_ub - 1e-6:
            return

        candidates = sorted(
            remaining,
            key=lambda s: (0 if s.is_in_progress else 1, -s.priority, s.requested_departure_s, s.train_id),
        )
        for svc in candidates:
            if timed_out:
                return
            ok, r_idx, hold_s, segs, stays, wait_s, _ = _earliest_feasible_for_service(
                svc, existing_segs, existing_stays, scenario
            )
            if not ok:
                continue
            cost = svc.priority * (svc.current_delay_s + wait_s)
            if acc_weighted_delay + cost >= best_ub - 1e-6:
                continue
            next_rem = [s for s in remaining if s.train_id != svc.train_id]
            holds[svc.train_id] = hold_s
            routes[svc.train_id] = r_idx
            search(
                next_rem,
                existing_segs + segs,
                existing_stays + stays,
                holds,
                routes,
                acc_weighted_delay + cost,
            )
            holds.pop(svc.train_id, None)
            routes.pop(svc.train_id, None)

    search(list(services), [], [], {}, {}, 0.0)
    solve_ms = (time.perf_counter() - t0) * 1000.0
    if not best_holds and services:
        return evaluate_dispatch_plan(
            scenario=scenario,
            holds_seconds={},
            chosen_routes={},
            requested_method="custom_search",
            executed_method="custom_ordering_search",
            status="infeasible",
            solve_time_ms=solve_ms,
            unscheduled_trains=[s.train_id for s in services],
            infeasibility_reasons=list(dict.fromkeys(fcfs_sol.infeasibility_reasons + prio_sol.infeasibility_reasons)),
        )
    return evaluate_dispatch_plan(
        scenario=scenario,
        holds_seconds=best_holds,
        chosen_routes=best_routes,
        requested_method="custom_search",
        executed_method="custom_ordering_search",
        status="feasible" if timed_out else "optimal",
        fallback_reason="Custom search budget reached; returning best feasible ordering found" if timed_out else None,
        solve_time_ms=solve_ms,
        best_bound=None if timed_out else best_ub,
    )


def _import_cp_model():
    from ortools.sat.python import cp_model
    return cp_model


def cpsat_dispatch(scenario: DispatchScenario, time_limit_seconds: float = 5.0) -> DispatchPlan:
    """Real OR-Tools CP-SAT dispatch solver with integer-time interval variables and mandatory resource limits."""
    t0 = time.perf_counter()
    try:
        cp_model = _import_cp_model()
    except ImportError:
        solve_ms = (time.perf_counter() - t0) * 1000.0
        return evaluate_dispatch_plan(
            scenario=scenario,
            holds_seconds={},
            chosen_routes={},
            requested_method="cpsat",
            executed_method="missing_dependency",
            status="fallback",
            fallback_reason="OR-Tools dependency is not installed",
            solve_time_ms=solve_ms,
            unscheduled_trains=[s.train_id for s in scenario.services],
            infeasibility_reasons=["OR-Tools dependency is not installed"],
        )

    if not scenario.services:
        solve_ms = (time.perf_counter() - t0) * 1000.0
        return evaluate_dispatch_plan(
            scenario=scenario,
            holds_seconds={},
            chosen_routes={},
            requested_method="cpsat",
            executed_method="cpsat",
            status="optimal",
            solve_time_ms=solve_ms,
            objective_value=0.0,
            best_bound=0.0,
        )

    all_vals = [scenario.horizon_s] + [
        val
        for svc in scenario.services
        for val in (
            [svc.requested_departure_s, svc.current_delay_s, svc.turnaround_dwell_s]
            + [st.traversal_seconds for r in svc.routes for st in r]
            + [st.dwell_seconds for r in svc.routes for st in r]
        )
    ] + [w for wins in scenario.blocked_windows.values() for pair in wins for w in pair]
    tick_scale = 1 if all(abs(v - round(v)) < 1e-6 for v in all_vals) else TIME_SCALE_TICKS

    model = cp_model.CpModel()
    horizon_ticks = max(1, int(math.ceil(scenario.horizon_s * tick_scale)))
    total_work_s = sum(
        max(
            sum(st.traversal_seconds + st.dwell_seconds for st in r) + svc.turnaround_dwell_s
            for r in svc.routes if r
        )
        for svc in scenario.services
    )
    max_finite_closure_s = max(
        (w_end for wins in scenario.blocked_windows.values() for _, w_end in wins if w_end < scenario.horizon_s - 1e-6),
        default=0.0,
    )
    max_hold_ticks = min(
        horizon_ticks,
        int(math.ceil((total_work_s + max_finite_closure_s + 600.0) * tick_scale)),
    )
    block_intervals: Dict[str, List[Any]] = {}
    platform_intervals: Dict[str, List[Any]] = {}
    corridor_intervals: Dict[str, List[Tuple[str, Any]]] = {}

    hold_vars: Dict[str, Any] = {}
    route_vars: Dict[Tuple[str, int], Any] = {}
    objective_terms: List[Any] = []
    infeasibility_notes: List[str] = []

    for svc in scenario.services:
        if svc.is_in_progress:
            hold_var = model.NewIntVar(0, 0, f"hold_{svc.train_id}")
        else:
            hold_var = model.NewIntVar(0, max_hold_ticks, f"hold_{svc.train_id}")
        hold_vars[svc.train_id] = hold_var

        base_dur_float = sum(st.traversal_seconds for st in svc.routes[0]) + sum(
            (st.dwell_seconds if idx < len(svc.routes[0]) - 1 else svc.turnaround_dwell_s)
            for idx, st in enumerate(svc.routes[0])
            if st.station_after
        )
        base_completion_ticks = int(math.ceil((svc.requested_departure_s + base_dur_float) * tick_scale))

        route_bools: List[Any] = []
        route_indices = [0] if svc.is_in_progress else list(range(len(svc.routes)))
        single_route = len(route_indices) == 1
        max_comp_ticks = max(
            int(math.ceil((svc.requested_departure_s + sum(st.traversal_seconds for st in svc.routes[r]) + sum(
                (st.dwell_seconds if idx < len(svc.routes[r]) - 1 else svc.turnaround_dwell_s)
                for idx, st in enumerate(svc.routes[r]) if st.station_after
            )) * tick_scale))
            for r in route_indices if svc.routes[r]
        ) if any(svc.routes[r] for r in route_indices) else 0
        completion_var = (
            None
            if single_route
            else model.NewIntVar(0, min(horizon_ticks, max_hold_ticks + max_comp_ticks), f"comp_{svc.train_id}")
        )

        for r_idx in route_indices:
            route = svc.routes[r_idx]
            if not route:
                continue
            if single_route:
                r_active = model.NewConstant(1)
            else:
                r_active = model.NewBoolVar(f"route_{svc.train_id}_{r_idx}")
            route_vars[(svc.train_id, r_idx)] = r_active
            route_bools.append(r_active)

            # Use conservative [floor(start), ceil(end)] over the exact float timeline so
            # CP-SAT intervals strictly enclose float traversal intervals.
            cum_float = svc.requested_departure_s
            for s_idx, step in enumerate(route):
                start_offset_ticks = int(math.floor(cum_float * tick_scale))
                cum_float += step.traversal_seconds
                end_offset_ticks = int(math.ceil(cum_float * tick_scale))
                dur_ticks = max(1, end_offset_ticks - start_offset_ticks)
                cap = scenario.block_capacities.get(step.block_id, 1)
                if cap <= 0:
                    if single_route:
                        model.Add(hold_var < 0)
                    else:
                        model.Add(r_active == 0)
                    infeasibility_notes.append(f"Block {step.block_id} has zero capacity")

                start_expr = hold_var + start_offset_ticks
                end_expr = start_expr + dur_ticks
                if single_route:
                    interval = model.NewIntervalVar(
                        start_expr, dur_ticks, end_expr, f"iv_{svc.train_id}_{r_idx}_{s_idx}"
                    )
                else:
                    interval = model.NewOptionalIntervalVar(
                        start_expr, dur_ticks, end_expr, r_active, f"iv_{svc.train_id}_{r_idx}_{s_idx}"
                    )
                block_intervals.setdefault(step.block_id, []).append(interval)

                if step.opposing_group:
                    corridor_intervals.setdefault(step.opposing_group, []).append((step.direction_tag, interval))

                for w_start, w_end in scenario.blocked_windows.get(step.block_id, []):
                    ws_t = int(math.floor(w_start * tick_scale))
                    we_t = int(math.ceil(w_end * tick_scale))
                    if we_t >= horizon_ticks and ws_t <= start_offset_ticks:
                        if single_route:
                            model.Add(hold_var < 0)
                        else:
                            model.Add(r_active == 0)
                        infeasibility_notes.append(f"Block {step.block_id} closed indefinitely")
                    else:
                        before = model.NewBoolVar(f"before_{svc.train_id}_{r_idx}_{s_idx}_{ws_t}")
                        if single_route:
                            model.Add(end_expr <= ws_t).OnlyEnforceIf(before)
                            model.Add(start_expr >= we_t).OnlyEnforceIf(before.Not())
                        else:
                            model.Add(end_expr <= ws_t).OnlyEnforceIf([r_active, before])
                            model.Add(start_expr >= we_t).OnlyEnforceIf([r_active, before.Not()])

                if step.station_after:
                    dwell_s = step.dwell_seconds if s_idx < len(route) - 1 else svc.turnaround_dwell_s
                    if dwell_s > 0:
                        p_start_ticks = int(math.floor(cum_float * tick_scale))
                        cum_float += dwell_s
                        p_end_ticks = int(math.ceil(cum_float * tick_scale))
                        dwell_ticks = max(1, p_end_ticks - p_start_ticks)
                        pcap = scenario.station_platform_capacities.get(step.station_after, 99)
                        if pcap <= 0:
                            if single_route:
                                model.Add(hold_var < 0)
                            else:
                                model.Add(r_active == 0)
                            infeasibility_notes.append(f"Station {step.station_after} has zero operational platforms")
                        p_start_expr = hold_var + p_start_ticks
                        p_end_expr = p_start_expr + dwell_ticks
                        if single_route:
                            p_iv = model.NewIntervalVar(
                                p_start_expr, dwell_ticks, p_end_expr, f"piv_{svc.train_id}_{r_idx}_{s_idx}"
                            )
                        else:
                            p_iv = model.NewOptionalIntervalVar(
                                p_start_expr, dwell_ticks, p_end_expr, r_active, f"piv_{svc.train_id}_{r_idx}_{s_idx}"
                            )
                        platform_intervals.setdefault(step.station_after, []).append(p_iv)

            if not single_route and completion_var is not None:
                comp_offset_ticks = int(math.ceil(cum_float * tick_scale))
                model.Add(completion_var == hold_var + comp_offset_ticks).OnlyEnforceIf(r_active)

        if not route_bools:
            solve_ms = (time.perf_counter() - t0) * 1000.0
            return evaluate_dispatch_plan(
                scenario=scenario,
                holds_seconds={},
                chosen_routes={},
                requested_method="cpsat",
                executed_method="cpsat",
                status="infeasible",
                solve_time_ms=solve_ms,
                unscheduled_trains=[s.train_id for s in scenario.services],
                infeasibility_reasons=[f"Service {svc.train_id} has no routes"],
            )
        if single_route:
            model.Add(route_bools[0] == 1)
            cur_delay_ticks = int(round(svc.current_delay_s * tick_scale))
            objective_terms.append(svc.priority * (cur_delay_ticks + hold_var))
        else:
            model.AddExactlyOne(route_bools)
            cur_delay_ticks = int(round(svc.current_delay_s * tick_scale))
            wait_ticks = model.NewIntVar(0, max_hold_ticks + max_comp_ticks, f"wait_{svc.train_id}")
            model.Add(wait_ticks >= completion_var - base_completion_ticks)
            objective_terms.append(svc.priority * (cur_delay_ticks + wait_ticks))

    for block_id, ivs in block_intervals.items():
        cap = max(0, scenario.block_capacities.get(block_id, 1))
        if cap == 0 or len(ivs) <= cap:
            continue
        elif cap == 1:
            model.AddNoOverlap(ivs)
        else:
            model.AddCumulative(ivs, [1] * len(ivs), cap)

    for station_id, ivs in platform_intervals.items():
        pcap = max(0, scenario.station_platform_capacities.get(station_id, 99))
        if pcap == 0 or len(ivs) <= pcap:
            continue
        elif pcap == 1:
            model.AddNoOverlap(ivs)
        else:
            model.AddCumulative(ivs, [1] * len(ivs), pcap)

    for _, items in corridor_intervals.items():
        for i, (dir_a, iv_a) in enumerate(items):
            for dir_b, iv_b in items[i + 1:]:
                if dir_a != dir_b:
                    model.AddNoOverlap([iv_a, iv_b])

    model.Minimize(sum(objective_terms))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_seconds)
    solver.parameters.num_search_workers = 0

    raw_status = solver.Solve(model)
    solve_ms = (time.perf_counter() - t0) * 1000.0

    if raw_status == cp_model.INFEASIBLE:
        return evaluate_dispatch_plan(
            scenario=scenario,
            holds_seconds={},
            chosen_routes={},
            requested_method="cpsat",
            executed_method="cpsat",
            status="infeasible",
            solve_time_ms=solve_ms,
            unscheduled_trains=[s.train_id for s in scenario.services],
            infeasibility_reasons=list(dict.fromkeys(infeasibility_notes)) or ["No feasible CP-SAT schedule satisfies resource limits"],
        )

    if raw_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return evaluate_dispatch_plan(
            scenario=scenario,
            holds_seconds={},
            chosen_routes={},
            requested_method="cpsat",
            executed_method="cpsat",
            status="timeout",
            fallback_reason=f"CP-SAT exceeded {time_limit_seconds:.2f}s solve budget without a feasible solution",
            solve_time_ms=solve_ms,
            unscheduled_trains=[s.train_id for s in scenario.services],
            infeasibility_reasons=[f"CP-SAT timed out after {time_limit_seconds:.2f}s"],
        )

    holds: Dict[str, float] = {}
    chosen_routes: Dict[str, int] = {}
    for svc in scenario.services:
        holds[svc.train_id] = solver.Value(hold_vars[svc.train_id]) / tick_scale
        for r_idx in range(len(svc.routes)):
            key = (svc.train_id, r_idx)
            if key in route_vars and solver.BooleanValue(route_vars[key]):
                chosen_routes[svc.train_id] = r_idx
                break

    status_label = "optimal" if raw_status == cp_model.OPTIMAL else "feasible"
    return evaluate_dispatch_plan(
        scenario=scenario,
        holds_seconds=holds,
        chosen_routes=chosen_routes,
        requested_method="cpsat",
        executed_method="cpsat",
        status=status_label,
        solve_time_ms=solve_ms,
        objective_value=solver.ObjectiveValue() / tick_scale,
        best_bound=solver.BestObjectiveBound() / tick_scale,
    )


def get_deterministic_fixtures() -> Dict[str, DispatchScenario]:
    """Deterministic fixtures covering delays, rerouting, opposing services, closures, dwell, weather, and platform contention."""
    base = datetime(2026, 12, 14, 10, 0, 0)
    return {
        "delays": DispatchScenario(
            name="delays",
            description="Delayed high-priority express catching a low-priority freight on a shared corridor.",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="FRT_SLOW",
                    priority=2,
                    requested_departure_s=0.0,
                    routes=[[
                        BlockStep("BLK_AB_1", 420.0),
                        BlockStep("BLK_AB_2", 480.0, station_after="STA_B", dwell_seconds=60.0),
                    ]],
                ),
                DispatchService(
                    train_id="EXP_FAST",
                    priority=10,
                    requested_departure_s=30.0,
                    current_delay_s=120.0,
                    routes=[[
                        BlockStep("BLK_AB_1", 180.0),
                        BlockStep("BLK_AB_2", 210.0, station_after="STA_B", dwell_seconds=60.0),
                    ]],
                ),
            ],
            station_platform_capacities={"STA_B": 3},
        ),
        "rerouting": DispatchScenario(
            name="rerouting",
            description="Main line block closed temporarily while an alternate freight/diversion line is open.",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="EXP_DIVERT",
                    priority=8,
                    requested_departure_s=0.0,
                    routes=[
                        [
                            BlockStep("BLK_BC_1", 360.0),
                            BlockStep("BLK_BC_2", 360.0, station_after="STA_C", dwell_seconds=60.0),
                        ],
                        [
                            BlockStep("BLK_AF_1", 420.0, station_after="STA_F", dwell_seconds=30.0),
                            BlockStep("BLK_CF_1", 450.0, station_after="STA_C", dwell_seconds=60.0),
                        ],
                    ],
                ),
                DispatchService(
                    train_id="LOC_FOLLOW",
                    priority=5,
                    requested_departure_s=60.0,
                    routes=[[
                        BlockStep("BLK_BC_1", 400.0),
                        BlockStep("BLK_BC_2", 400.0, station_after="STA_C", dwell_seconds=60.0),
                    ]],
                ),
            ],
            blocked_windows={"BLK_BC_1": [(0.0, 900.0)]},
            station_platform_capacities={"STA_C": 3, "STA_F": 2},
        ),
        "opposing_services": DispatchScenario(
            name="opposing_services",
            description="Opposing trains sharing single-track bidirectional New Delhi - Goods Yard siding.",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="FRT_OUT",
                    priority=3,
                    requested_departure_s=0.0,
                    routes=[[
                        BlockStep("BLK_AF_1", 600.0, station_after="STA_F", dwell_seconds=60.0, opposing_group="TRK_AF", direction_tag="forward"),
                    ]],
                ),
                DispatchService(
                    train_id="EXP_IN",
                    priority=9,
                    requested_departure_s=30.0,
                    routes=[[
                        BlockStep("BLK_AF_1", 360.0, station_after="STA_A", dwell_seconds=60.0, opposing_group="TRK_AF", direction_tag="reverse"),
                    ]],
                ),
            ],
            station_platform_capacities={"STA_A": 4, "STA_F": 2},
        ),
        "closures": DispatchScenario(
            name="closures",
            description="Scheduled maintenance window closing BLK_AB_1 for 600 seconds.",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="EXP_001",
                    priority=9,
                    requested_departure_s=0.0,
                    routes=[[
                        BlockStep("BLK_AB_1", 210.0),
                        BlockStep("BLK_AB_2", 250.0, station_after="STA_B", dwell_seconds=60.0),
                    ]],
                ),
                DispatchService(
                    train_id="LOC_002",
                    priority=5,
                    requested_departure_s=120.0,
                    routes=[[
                        BlockStep("BLK_AB_1", 270.0),
                        BlockStep("BLK_AB_2", 320.0, station_after="STA_B", dwell_seconds=60.0),
                    ]],
                ),
            ],
            blocked_windows={"BLK_AB_1": [(0.0, 600.0)]},
            station_platform_capacities={"STA_B": 3},
        ),
        "dwell": DispatchScenario(
            name="dwell",
            description="Extended intermediate station dwell at STA_B causing catch-up conflict with following train.",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="LOC_DWELL",
                    priority=4,
                    requested_departure_s=0.0,
                    routes=[[
                        BlockStep("BLK_AB_3", 220.0, station_after="STA_B", dwell_seconds=360.0),
                        BlockStep("BLK_BC_1", 480.0, station_after="STA_C", dwell_seconds=60.0),
                    ]],
                ),
                DispatchService(
                    train_id="SF_EXPRESS",
                    priority=10,
                    requested_departure_s=120.0,
                    routes=[[
                        BlockStep("BLK_AB_3", 150.0, station_after="STA_B", dwell_seconds=60.0),
                        BlockStep("BLK_BC_1", 320.0, station_after="STA_C", dwell_seconds=60.0),
                    ]],
                ),
            ],
            station_platform_capacities={"STA_B": 1, "STA_C": 3},
        ),
        "weather": DispatchScenario(
            name="weather",
            description="Dense fog (0.5x speed restriction) doubling block traversal times across three trains.",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="FRT_FOG",
                    priority=3,
                    requested_departure_s=0.0,
                    routes=[[
                        BlockStep("BLK_CD_1", 960.0),
                        BlockStep("BLK_CD_2", 1200.0, station_after="STA_D", dwell_seconds=60.0),
                    ]],
                ),
                DispatchService(
                    train_id="EXP_FOG",
                    priority=9,
                    requested_departure_s=60.0,
                    routes=[[
                        BlockStep("BLK_CD_1", 520.0),
                        BlockStep("BLK_CD_2", 680.0, station_after="STA_D", dwell_seconds=60.0),
                    ]],
                ),
                DispatchService(
                    train_id="LOC_FOG",
                    priority=5,
                    requested_departure_s=120.0,
                    routes=[[
                        BlockStep("BLK_CD_1", 640.0),
                        BlockStep("BLK_CD_2", 800.0, station_after="STA_D", dwell_seconds=60.0),
                    ]],
                ),
            ],
            station_platform_capacities={"STA_D": 2},
        ),
        "platform_contention": DispatchScenario(
            name="platform_contention",
            description="Three converging services competing for two operational platforms at Bareilly (STA_D).",
            reference_time=base,
            services=[
                DispatchService(
                    train_id="TRAIN_LOW",
                    priority=2,
                    requested_departure_s=0.0,
                    routes=[[
                        BlockStep("BLK_CD_2", 300.0, station_after="STA_D", dwell_seconds=240.0),
                    ]],
                    turnaround_dwell_s=240.0,
                ),
                DispatchService(
                    train_id="TRAIN_MED",
                    priority=5,
                    requested_departure_s=20.0,
                    routes=[[
                        BlockStep("BLK_DE_1", 260.0, station_after="STA_D", dwell_seconds=180.0),
                    ]],
                    turnaround_dwell_s=180.0,
                ),
                DispatchService(
                    train_id="TRAIN_HIGH",
                    priority=10,
                    requested_departure_s=40.0,
                    routes=[[
                        BlockStep("BLK_CD_1", 240.0, station_after="STA_D", dwell_seconds=120.0),
                    ]],
                    turnaround_dwell_s=120.0,
                ),
            ],
            station_platform_capacities={"STA_D": 2},
        ),
    }


def _path_segments_to_steps(
    segments,
    controller,
    train,
    weather_factor: float,
    dwell_default: float = 60.0,
) -> Tuple[List[BlockStep], List[str]]:
    steps: List[BlockStep] = []
    stations: List[str] = []
    for seg_idx, seg in enumerate(segments):
        track = controller.tracks[seg.track_id]
        if seg_idx == 0:
            stations.append(track.start_station_id if seg.direction == "forward" else track.end_station_id)
        end_station = track.end_station_id if seg.direction == "forward" else track.start_station_id
        stations.append(end_station)

        blocks = list(track.block_sections)
        lengths = [b.length for b in blocks]
        if lengths:
            lengths[-1] = track.length - sum(lengths[:-1])
        if seg.direction == "reverse":
            blocks.reverse()
            lengths.reverse()
        eff_speed_kmh = max(
            1.0, min(train.max_speed, track.get_effective_max_speed(train.train_type.value, weather_factor))
        )
        eff_speed_ms = eff_speed_kmh / 3.6
        opposing = track.id if not track.double_line or track.direction == "bidirectional" else None
        for b_idx, (block, blk_len) in enumerate(zip(blocks, lengths)):
            is_last_block = b_idx == len(blocks) - 1
            dwell = 0.0 if (is_last_block and seg_idx == len(segments) - 1) else (dwell_default if is_last_block else 0.0)
            steps.append(
                BlockStep(
                    block_id=block.id,
                    traversal_seconds=blk_len / eff_speed_ms,
                    station_after=end_station if is_last_block else None,
                    dwell_seconds=dwell,
                    opposing_group=opposing,
                    direction_tag=seg.direction,
                    track_id=track.id,
                )
            )
    return steps, stations


def scenario_from_controller(controller, include_alternatives: bool = True) -> DispatchScenario:
    """Build a DispatchScenario snapshot from the live SectionController using physical positions and directions."""
    world_now = controller.world.clock.current_time
    weather_factor = max(0.05, controller.weather.speed_restriction_factor)
    catalog = build_default_rolling_stock_catalog()
    horizon_s = 86400.0

    # Indefinite closures (manually closed blocks without an occupying train) & existing reservations.
    blocked_windows: Dict[str, List[Tuple[float, float]]] = {}
    closed_blocks: Set[str] = set()
    for block in controller.block_sections.values():
        if block.is_occupied and block.occupying_train_id is None:
            blocked_windows[block.id] = [(0.0, horizon_s)]
            closed_blocks.add(block.id)
        elif block.reserved_for_train_id is not None:
            blocked_windows.setdefault(block.id, []).append((0.0, 300.0))

    services: List[DispatchService] = []
    for train in controller.trains.values():
        if train.status.value == "arrived":
            continue
        schedule = controller.schedules.get(train.id)
        if not schedule or train.leg_index >= len(schedule.stops) - 1:
            continue

        primary_steps: List[BlockStep] = []
        primary_stations: List[str] = [schedule.stops[train.leg_index].station_id]
        is_in_progress = train.current_track_id is not None

        for idx in range(train.leg_index, len(schedule.stops) - 1):
            start_stop = schedule.stops[idx]
            end_stop = schedule.stops[idx + 1]
            primary_stations.append(end_stop.station_id)
            edge = controller.pathfinder.graph.edges.get(start_stop.station_id, {}).get(end_stop.station_id)
            if not edge:
                continue
            track = controller.tracks[edge["track_id"]]
            forward = start_stop.station_id == track.start_station_id
            direction_tag = "forward" if forward else "reverse"
            opposing = track.id if not track.double_line or track.direction == "bidirectional" else None

            blocks = list(track.block_sections)
            lengths = [b.length for b in blocks]
            if lengths:
                # Extend final physical block to cover station approach.
                lengths[-1] = track.length - sum(lengths[:-1])
            if not forward:
                blocks.reverse()
                lengths.reverse()

            eff_speed_kmh = max(
                1.0, min(train.max_speed, track.get_effective_max_speed(train.train_type.value, weather_factor))
            )
            eff_speed_ms = eff_speed_kmh / 3.6

            if idx == train.leg_index and train.current_track_id == track.id:
                # Compute remaining distance along travel direction, skip cleared blocks, and clip only current block.
                pos_from_start = train.progress_on_track * track.length
                traveled_m = pos_from_start if forward else (track.length - pos_from_start)
                traveled_m = max(0.0, min(track.length, traveled_m))
                cum = 0.0
                for b_idx, (block, blk_len) in enumerate(zip(blocks, lengths)):
                    block_end = cum + blk_len
                    is_last_block = b_idx == len(blocks) - 1
                    if traveled_m >= block_end - 1e-6 and not is_last_block:
                        cum = block_end
                        continue
                    rem_len = max(0.0, block_end - traveled_m)
                    cum = block_end
                    if rem_len <= 1e-6 and not is_last_block:
                        continue
                    primary_steps.append(
                        BlockStep(
                            block_id=block.id,
                            traversal_seconds=rem_len / eff_speed_ms,
                            station_after=end_stop.station_id if is_last_block else None,
                            dwell_seconds=end_stop.dwell_time if is_last_block else 0.0,
                            opposing_group=opposing,
                            direction_tag=direction_tag,
                            track_id=track.id,
                        )
                    )
            else:
                for b_idx, (block, blk_len) in enumerate(zip(blocks, lengths)):
                    is_last_block = b_idx == len(blocks) - 1
                    primary_steps.append(
                        BlockStep(
                            block_id=block.id,
                            traversal_seconds=blk_len / eff_speed_ms,
                            station_after=end_stop.station_id if is_last_block else None,
                            dwell_seconds=end_stop.dwell_time if is_last_block else 0.0,
                            opposing_group=opposing,
                            direction_tag=direction_tag,
                            track_id=track.id,
                        )
                    )

        if not primary_steps:
            continue

        routes: List[List[BlockStep]] = [primary_steps]
        route_descriptions: List[str] = [" -> ".join(primary_stations)]
        route_station_sequences: List[List[str]] = [primary_stations]

        if include_alternatives and not is_in_progress:
            origin = schedule.stops[train.leg_index].station_id
            destination = schedule.stops[-1].station_id
            rs = reconcile_rolling_stock_for_train(train, catalog)
            k_paths = controller.pathfinder.find_k_paths(
                origin, destination, rolling_stock=rs, avoid_blocks=closed_blocks, k=3
            )
            seen_sigs = {tuple(st.block_id for st in primary_steps)}
            for alt in k_paths:
                alt_steps, alt_stations = _path_segments_to_steps(alt.path, controller, train, weather_factor)
                sig = tuple(st.block_id for st in alt_steps)
                if alt_steps and sig not in seen_sigs:
                    seen_sigs.add(sig)
                    routes.append(alt_steps)
                    route_descriptions.append(" -> ".join(alt_stations))
                    route_station_sequences.append(alt_stations)

        if is_in_progress:
            req_s = 0.0
        else:
            first_dep = schedule.stops[train.leg_index].planned_departure
            dwell_rem = max(0.0, getattr(train, "dwell_remaining", 0.0))
            active_hold = max(0.0, controller.dispatch_holds.get(train.id, 0.0))
            req_s = max(0.0, (first_dep - world_now).total_seconds(), dwell_rem, active_hold)

        services.append(
            DispatchService(
                train_id=train.id,
                priority=train.priority,
                requested_departure_s=req_s,
                routes=routes,
                current_delay_s=max(0.0, train.delay_minutes * 60.0),
                destination_station_id=schedule.stops[-1].station_id,
                is_in_progress=is_in_progress,
                route_descriptions=route_descriptions,
                route_station_sequences=route_station_sequences,
            )
        )

    # Preserve 0 operational platforms as 0 capacity.
    station_caps = {
        st.id: sum(1 for p in st.platforms if p.is_operational)
        for st in controller.stations.values()
    }
    block_caps = {b.id: b.max_trains_allowed for b in controller.block_sections.values()}
    sig = compute_scenario_signature(controller)

    return DispatchScenario(
        name="live_state",
        description="Current live network services, closures, weather and platform capacities.",
        reference_time=world_now,
        services=services,
        blocked_windows=blocked_windows,
        block_capacities=block_caps,
        station_platform_capacities=station_caps,
        horizon_s=horizon_s,
        snapshot_signature=sig,
    )


def compute_scenario_signature(controller) -> Dict[str, Any]:
    """Capture material live state for stale-proposal detection (clock ticks alone do not invalidate)."""
    return {
        "closed_blocks": sorted(
            b.id for b in controller.block_sections.values()
            if b.is_occupied and b.occupying_train_id is None
        ),
        "occupied_blocks": sorted(
            f"{b.id}:{b.occupying_train_id}" for b in controller.block_sections.values()
            if b.occupying_train_id is not None
        ),
        "operational_platforms": {
            st.id: sum(1 for p in st.platforms if p.is_operational)
            for st in sorted(controller.stations.values(), key=lambda s: s.id)
        },
        "weather_factor": round(controller.weather.speed_restriction_factor, 4),
        "track_speeds": {tid: trk.max_speed for tid, trk in sorted(controller.tracks.items())},
        "trains": {
            tid: {
                "status": t.status.value,
                "station": t.current_station_id,
                "track": t.current_track_id,
                "leg": t.leg_index,
                "platform": t.allocated_platform_id,
                "timetable": [
                    [s.planned_arrival.isoformat(), s.planned_departure.isoformat(), s.dwell_time]
                    for s in controller.schedules[tid].stops
                ] if tid in controller.schedules else [],
                "stops": [s.station_id for s in controller.schedules[tid].stops]
                if tid in controller.schedules else [],
            }
            for tid, t in sorted(controller.trains.items())
        },
    }


def compare_dispatch_methods(scenario: DispatchScenario, time_limit_seconds: float = 5.0) -> Dict[str, Any]:
    fcfs = fcfs_dispatch(scenario)
    prio = priority_dispatch(scenario)
    custom = custom_search_dispatch(scenario)
    cpsat = cpsat_dispatch(scenario, time_limit_seconds=time_limit_seconds)
    return {
        "scenario": scenario.name,
        "description": scenario.description,
        "fcfs": fcfs.to_dict(),
        "priority": prio.to_dict(),
        "custom_search": custom.to_dict(),
        "cpsat": cpsat.to_dict(),
        "measured_diff_cpsat_vs_fcfs": {
            "weighted_delay_delta_seconds": round(
                cpsat.metrics.weighted_delay_seconds - fcfs.metrics.weighted_delay_seconds, 2
            ),
            "max_wait_delta_seconds": round(
                cpsat.metrics.max_wait_seconds - fcfs.metrics.max_wait_seconds, 2
            ),
            "energy_delta_kwh": round(
                cpsat.metrics.energy_kwh - fcfs.metrics.energy_kwh, 2
            ),
            "conflicts_resolved": max(0, fcfs.metrics.conflicts_count - cpsat.metrics.conflicts_count),
        },
    }


def build_scale_scenario(num_services: int, seed: int = 42) -> DispatchScenario:
    """Reproducible multi-service benchmark fixture with delays, weather, platform limits, and closures."""
    rng = random.Random(seed + num_services)
    base = datetime(2026, 12, 14, 10, 0, 0)
    corridors = [
        ("BLK_AB_1", "BLK_AB_2", "STA_B"),
        ("BLK_BC_1", "BLK_BC_2", "STA_C"),
        ("BLK_CD_1", "BLK_CD_2", "STA_D"),
        ("BLK_DE_1", "BLK_DE_2", "STA_E"),
    ]
    services: List[DispatchService] = []
    for idx in range(num_services):
        b1, b2, dest = corridors[idx % len(corridors)]
        weather_mult = 1.4 if (idx % 5 == 0) else 1.0
        t1 = (180.0 + rng.randint(0, 120)) * weather_mult
        t2 = (200.0 + rng.randint(0, 140)) * weather_mult
        services.append(
            DispatchService(
                train_id=f"BENCH_{idx:03d}",
                priority=rng.randint(1, 10),
                requested_departure_s=float((idx // len(corridors)) * 180 + rng.randint(0, 60)),
                current_delay_s=float(rng.choice([0, 0, 60, 180])),
                routes=[[
                    BlockStep(b1, t1),
                    BlockStep(b2, t2, station_after=dest, dwell_seconds=60.0),
                ]],
            )
        )
    return DispatchScenario(
        name=f"scale_{num_services}",
        description=f"Deterministic {num_services}-service benchmark with closures, weather and platform contention.",
        reference_time=base,
        services=services,
        blocked_windows={"BLK_AB_1": [(120.0, 420.0)]},
        station_platform_capacities={"STA_B": 3, "STA_C": 3, "STA_D": 2, "STA_E": 2},
    )


def run_scale_benchmarks(
    sizes: Tuple[int, ...] = (10, 25, 50, 100),
    seed: int = 42,
    time_limit_seconds: float = 2.0,
) -> Dict[str, Any]:
    rows = []
    for n in sizes:
        scen = build_scale_scenario(n, seed=seed)
        fcfs = fcfs_dispatch(scen)
        prio = priority_dispatch(scen)
        cpsat = cpsat_dispatch(scen, time_limit_seconds=time_limit_seconds)
        rows.append(
            {
                "num_services": n,
                "seed": seed,
                "fcfs": {
                    "status": fcfs.status,
                    "is_executable": fcfs.is_executable,
                    "metrics": fcfs.metrics.to_dict(),
                },
                "priority": {
                    "status": prio.status,
                    "is_executable": prio.is_executable,
                    "metrics": prio.metrics.to_dict(),
                },
                "cpsat": {
                    "status": cpsat.status,
                    "executed_method": cpsat.executed_method,
                    "is_executable": cpsat.is_executable,
                    "metrics": cpsat.metrics.to_dict(),
                },
            }
        )
    return {"benchmarks": rows, "seed": seed, "time_limit_seconds": time_limit_seconds}


def build_time_distance_from_events(
    events: List[Dict[str, Any]],
    controller=None,
    station_positions_m: Optional[Dict[str, float]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Build a time-distance view from recorded simulation events using run-scoped coordinates when supplied."""
    trajectories: Dict[str, List[Dict[str, Any]]] = {}
    if station_positions_m is not None:
        station_pos = dict(station_positions_m)
    elif controller is not None:
        station_pos = {sid: st.position * 1000.0 for sid, st in controller.stations.items()}
    else:
        station_pos = {}
    for evt in events:
        etype = evt.get("event_type")
        train_id = evt.get("entity_id")
        payload = evt.get("payload") or {}
        if etype == "infrastructure_updated" and train_id in station_pos and "position_km" in payload:
            station_pos[train_id] = float(payload["position_km"]) * 1000.0
        if not train_id:
            continue
        if etype in ("train_departed", "block_entered", "train_arrived"):
            pos_m = payload.get("position_m")
            if pos_m is None and payload.get("station_id") in station_pos:
                pos_m = station_pos[payload["station_id"]]
            trajectories.setdefault(train_id, []).append(
                {
                    "seq": evt.get("seq"),
                    "run_id": evt.get("run_id", 1),
                    "sim_time": evt.get("sim_time"),
                    "event_type": etype,
                    "station_id": payload.get("station_id"),
                    "track_id": payload.get("track_id"),
                    "block_id": payload.get("block_id"),
                    "position_m": pos_m,
                }
            )
    return trajectories


def verify_time_distance_consistency(
    trajectories: Dict[str, List[Dict[str, Any]]],
    schedules: Dict[str, Any],
    historical_context_missing: bool = False,
    run_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Cross-check event-derived time-distance trajectories for monotonic time, coordinates, and schedule alignment."""
    issues: List[str] = []
    if historical_context_missing:
        issues.append(
            f"Missing historical schedule and infrastructure context for run {run_id if run_id is not None else '?'}; "
            "refusing to substitute current live state"
        )
    checked_trains = 0
    for train_id, points in trajectories.items():
        checked_trains += 1
        prev_time: Optional[datetime] = None
        for pt in points:
            t = datetime.fromisoformat(pt["sim_time"])
            if prev_time and t < prev_time:
                issues.append(f"{train_id}: non-monotonic event time {t.isoformat()} < {prev_time.isoformat()}")
            if pt.get("position_m") is None:
                issues.append(f"{train_id}: missing position_m on {pt.get('event_type')}")
            prev_time = t
        schedule = schedules.get(train_id)
        if schedule and points:
            arrivals = [pt for pt in points if pt["event_type"] == "train_arrived"]
            stops = schedule.stops if hasattr(schedule, "stops") else schedule.get("stops", [])
            if len(arrivals) > max(0, len(stops) - 1):
                issues.append(f"{train_id}: more arrival events ({len(arrivals)}) than scheduled stops ({len(stops) - 1})")
    return {
        "checked_trains": checked_trains,
        "historical_context_missing": historical_context_missing,
        "is_consistent": len(issues) == 0,
        "issues": issues,
    }


def build_historical_replay_view(
    events: List[Dict[str, Any]],
    run_context: Optional[Dict[str, Any]],
    run_id: int,
    as_of_seq: Optional[int] = None,
) -> Dict[str, Any]:
    """Reconstruct run-isolated trajectories, schedules, and infrastructure versioned by event sequence."""
    ordered_events = sorted(events, key=lambda e: (e.get("seq") is None, e.get("seq") or 0))
    if run_context is None:
        trajectories = build_time_distance_from_events(ordered_events, controller=None, station_positions_m={})
        consistency = verify_time_distance_consistency(
            trajectories,
            {},
            historical_context_missing=True,
            run_id=run_id,
        )
        return {
            "historical_context_available": False,
            "historical_context_missing": True,
            "trajectories": trajectories,
            "schedules": {},
            "initial_schedules": {},
            "schedule_changes": [],
            "infrastructure": {"stations": {}, "tracks": {}},
            "consistency": consistency,
            "event_count": len(ordered_events),
        }

    initial_stations = copy.deepcopy(run_context.get("stations") or {})
    initial_tracks = copy.deepcopy(run_context.get("tracks") or {})
    initial_schedules = copy.deepcopy(run_context.get("schedules") or {})

    stations_state = copy.deepcopy(initial_stations)
    tracks_state = copy.deepcopy(initial_tracks)
    schedules_state = copy.deepcopy(initial_schedules)
    deleted_trains: Dict[str, int] = {}
    schedule_changes: List[Dict[str, Any]] = []

    station_pos_m = {
        sid: float(st.get("position", 0.0)) * 1000.0
        for sid, st in stations_state.items()
    }
    trajectories = build_time_distance_from_events(ordered_events, controller=None, station_positions_m=station_pos_m)

    for evt in ordered_events:
        seq = evt.get("seq")
        if as_of_seq is not None and seq is not None and int(seq) > int(as_of_seq):
            continue
        etype = evt.get("event_type")
        entity_id = evt.get("entity_id")
        payload = evt.get("payload") or {}
        if etype == "train_added" and entity_id and isinstance(payload.get("schedule"), dict):
            schedules_state[entity_id] = copy.deepcopy(payload["schedule"])
            schedule_changes.append({
                "seq": seq,
                "event_type": etype,
                "train_id": entity_id,
                "schedule": copy.deepcopy(payload["schedule"]),
            })
        elif etype == "route_changed" and entity_id and isinstance(payload.get("schedule"), dict):
            schedules_state[entity_id] = copy.deepcopy(payload["schedule"])
            schedule_changes.append({
                "seq": seq,
                "event_type": etype,
                "train_id": entity_id,
                "station_sequence": payload.get("station_sequence"),
                "schedule": copy.deepcopy(payload["schedule"]),
            })
        elif etype == "train_deleted" and entity_id:
            deleted_trains[entity_id] = seq
            schedule_changes.append({
                "seq": seq,
                "event_type": etype,
                "train_id": entity_id,
                "schedule": None,
            })
        elif etype == "infrastructure_updated" and entity_id:
            if isinstance(payload.get("track"), dict):
                tracks_state[entity_id] = copy.deepcopy(payload["track"])
            elif entity_id in tracks_state:
                for key in ("max_speed", "track_condition", "direction"):
                    if key in payload:
                        tracks_state[entity_id][key] = payload[key]
            if isinstance(payload.get("station"), dict):
                stations_state[str(payload.get("station_id") or entity_id)] = copy.deepcopy(payload["station"])

    eval_events = (
        [e for e in ordered_events if e.get("seq") is None or int(e["seq"]) <= int(as_of_seq)]
        if as_of_seq is not None
        else ordered_events
    )
    eval_trajectories = build_time_distance_from_events(eval_events, controller=None, station_positions_m=station_pos_m)
    consistency = verify_time_distance_consistency(
        eval_trajectories,
        schedules_state,
        historical_context_missing=False,
        run_id=run_id,
    )
    return {
        "historical_context_available": True,
        "historical_context_missing": False,
        "trajectories": trajectories,
        "schedules": schedules_state,
        "initial_schedules": initial_schedules,
        "schedule_changes": schedule_changes,
        "deleted_trains": deleted_trains,
        "infrastructure": {"stations": stations_state, "tracks": tracks_state},
        "consistency": consistency,
        "event_count": len(ordered_events),
    }


def _compute_regression_metrics(preds: List[float], targets: List[float]) -> Dict[str, float]:
    errors = [abs(p - y) for p, y in zip(preds, targets)]
    sq_errors = [(p - y) ** 2 for p, y in zip(preds, targets)]
    return {
        "mae_minutes": round(sum(errors) / len(errors), 3),
        "rmse_minutes": round(math.sqrt(sum(sq_errors) / len(sq_errors)), 3),
    }


def _canonical_event_sort_key(evt: Dict[str, Any]) -> Tuple[str, str, str, str, str]:
    payload = evt.get("payload") or {}
    run_id = evt.get("run_id") if evt.get("run_id") is not None else payload.get("run_id")
    train_id = payload.get("train_id") or evt.get("entity_id") or ""
    leg = payload.get("leg_index")
    return (
        str(evt.get("sim_time", "")),
        str(evt.get("event_type", "")),
        str(run_id if run_id is not None else ""),
        str(train_id),
        str(leg if leg is not None else ""),
    )


def extract_prediction_observations(
    events: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Join departure-time prediction snapshots to arrival outcomes without target leakage."""
    exclusions: Dict[str, int] = {}

    def _exclude(reason: str):
        exclusions[reason] = exclusions.get(reason, 0) + 1

    sorted_events = sorted(events, key=_canonical_event_sort_key)
    snapshots: Dict[Tuple[int, str, int], Dict[str, Any]] = {}

    for evt in sorted_events:
        if evt.get("event_type") not in ("prediction_snapshot", "train_departed"):
            continue
        payload = evt.get("payload") or {}
        run_id = evt.get("run_id") if evt.get("run_id") is not None else payload.get("run_id")
        train_id = payload.get("train_id") or evt.get("entity_id")
        leg_index = payload.get("leg_index")
        if run_id is None or train_id is None or leg_index is None:
            continue
        # Require prediction_snapshot fields (or train_departed with explicit prior_delay_minutes)
        key = (int(run_id), str(train_id), int(leg_index))
        if evt.get("event_type") == "prediction_snapshot" or (
            key not in snapshots and "prior_delay_minutes" in payload
        ):
            snapshots[key] = {
                "run_id": int(run_id),
                "train_id": str(train_id),
                "leg_index": int(leg_index),
                "sim_time": evt.get("sim_time"),
                "payload": payload,
            }

    observations: List[Dict[str, Any]] = []
    for evt in sorted_events:
        if evt.get("event_type") != "train_arrived":
            continue
        payload = evt.get("payload") or {}
        if payload.get("delay_minutes") is None:
            _exclude("missing_arrival_delay")
            continue

        run_id = evt.get("run_id") if evt.get("run_id") is not None else payload.get("run_id")
        train_id = payload.get("train_id") or evt.get("entity_id")
        leg_index = payload.get("leg_index")
        if run_id is None or train_id is None or leg_index is None:
            _exclude("missing_join_key_legacy")
            continue

        key = (int(run_id), str(train_id), int(leg_index))
        snap = snapshots.get(key)
        if snap is None:
            _exclude("missing_prediction_snapshot_legacy")
            continue

        sp = snap["payload"]
        # Validate prediction-time inputs exist without reconstructing from target delay_minutes.
        if sp.get("prior_delay_minutes") is None:
            _exclude("missing_prior_delay")
            continue
        if sp.get("priority") is None or sp.get("scheduled_duration_min") is None:
            _exclude("unavailable_prediction_inputs")
            continue

        pred_ts = sp.get("prediction_time") or snap.get("sim_time")
        arr_ts = evt.get("sim_time")
        if not pred_ts or not arr_ts:
            _exclude("missing_timestamps")
            continue
        try:
            pred_dt = datetime.fromisoformat(str(pred_ts))
            arr_dt = datetime.fromisoformat(str(arr_ts))
        except ValueError:
            _exclude("invalid_timestamp")
            continue
        if pred_dt > arr_dt:
            _exclude("prediction_after_arrival")
            continue

        disruption = str(sp.get("disruption_type") or "normal")
        weather_restricted = sp.get("weather_restricted")
        closure_active = sp.get("closure_active")
        hour_of_day = sp.get("hour_of_day")
        feats = {
            "priority": float(sp["priority"]),
            "scheduled_duration_min": float(sp["scheduled_duration_min"]),
            "prior_delay_minutes": float(sp["prior_delay_minutes"]),
            "weather_restricted": 1.0 if (weather_restricted if weather_restricted is not None else disruption == "weather") else 0.0,
            "closure_active": 1.0 if (closure_active if closure_active is not None else disruption == "closure") else 0.0,
            "hour_of_day": float(hour_of_day if hour_of_day is not None else pred_dt.hour),
        }
        observations.append({
            "run_id": int(run_id),
            "train_id": str(train_id),
            "leg_index": int(leg_index),
            "pred_dt": pred_dt,
            "arr_dt": arr_dt,
            "target_delay_minutes": float(payload["delay_minutes"]),
            "features": feats,
            "disruption_type": disruption,
        })

    observations.sort(key=lambda o: (o["pred_dt"], o["arr_dt"], o["run_id"], o["train_id"], o["leg_index"]))
    return observations, exclusions


def evaluate_delay_predictor(
    events: List[Dict[str, Any]],
    train_fraction: float = 0.7,
    seed: int = 42,
) -> Dict[str, Any]:
    """Chronologically evaluate complete runs without target leakage across historical mean, current delay, and XGBoost."""
    observations, exclusions = extract_prediction_observations(events)
    excluded_count = sum(exclusions.values())

    by_run: Dict[int, List[Dict[str, Any]]] = {}
    for obs in observations:
        by_run.setdefault(obs["run_id"], []).append(obs)

    if len(by_run) < 2:
        raise ValueError(
            f"Need at least 2 complete non-overlapping runs with prediction snapshots before evaluating a prediction model "
            f"(found {len(by_run)} eligible runs, {len(observations)} eligible observations, {excluded_count} excluded)"
        )

    runs_meta = []
    for rid, obs_list in by_run.items():
        min_pred = min(o["pred_dt"] for o in obs_list)
        max_arr = max(o["arr_dt"] for o in obs_list)
        runs_meta.append((min_pred, max_arr, rid, obs_list))
    runs_meta.sort(key=lambda r: (r[0], r[1], r[2]))

    # Find valid non-overlapping split index across complete runs closest to train_fraction
    target_split = max(1, min(len(runs_meta) - 1, round(len(runs_meta) * train_fraction)))
    valid_splits = []
    for k in range(1, len(runs_meta)):
        train_runs_k = runs_meta[:k]
        eval_runs_k = runs_meta[k:]
        last_train_obs = max(r[1] for r in train_runs_k)
        first_eval_pred = min(r[0] for r in eval_runs_k)
        train_n = sum(len(r[3]) for r in train_runs_k)
        eval_n = sum(len(r[3]) for r in eval_runs_k)
        if last_train_obs < first_eval_pred and train_n >= 2 and eval_n >= 1:
            valid_splits.append((abs(k - target_split), k, train_runs_k, eval_runs_k))

    if not valid_splits:
        raise ValueError(
            "Run periods overlap chronologically or have insufficient training/evaluation observations: "
            "the last training outcome must strictly precede the first evaluation prediction"
        )

    valid_splits.sort(key=lambda x: (x[0], x[1]))
    _, _, train_runs, eval_runs = valid_splits[0]

    train_set = [o for r in train_runs for o in r[3]]
    eval_set = [o for r in eval_runs for o in r[3]]
    train_run_ids = [r[2] for r in train_runs]
    eval_run_ids = [r[2] for r in eval_runs]
    train_start = min(o["pred_dt"] for o in train_set)
    train_end = max(o["arr_dt"] for o in train_set)
    eval_start = min(o["pred_dt"] for o in eval_set)
    eval_end = max(o["arr_dt"] for o in eval_set)

    y_train = [o["target_delay_minutes"] for o in train_set]
    y_eval = [o["target_delay_minutes"] for o in eval_set]

    mean_delay = sum(y_train) / len(y_train)
    mean_preds = [mean_delay for _ in eval_set]
    cur_delay_preds = [o["features"]["prior_delay_minutes"] for o in eval_set]

    feat_keys = [
        "priority",
        "scheduled_duration_min",
        "prior_delay_minutes",
        "weather_restricted",
        "closure_active",
        "hour_of_day",
    ]
    X_train = [[o["features"][k] for k in feat_keys] for o in train_set]
    X_eval = [[o["features"][k] for k in feat_keys] for o in eval_set]

    xgb_metrics: Optional[Dict[str, Any]] = None
    xgb_preds: Optional[List[float]] = None
    try:
        import xgboost as xgb
        dtrain = xgb.DMatrix(X_train, label=y_train, feature_names=feat_keys)
        deval = xgb.DMatrix(X_eval, feature_names=feat_keys)
        booster = xgb.train(
            {
                "max_depth": 3,
                "eta": 0.15,
                "objective": "reg:squarederror",
                "seed": seed,
            },
            dtrain,
            num_boost_round=25,
        )
        xgb_preds = [float(p) for p in booster.predict(deval)]
        xgb_metrics = _compute_regression_metrics(xgb_preds, y_eval)
    except ImportError:
        xgb_metrics = None

    by_disruption: Dict[str, Dict[str, Any]] = {}
    disruption_types = sorted({o["disruption_type"] for o in eval_set})
    for dtype in disruption_types:
        idxs = [i for i, o in enumerate(eval_set) if o["disruption_type"] == dtype]
        sub_y = [y_eval[i] for i in idxs]
        entry: Dict[str, Any] = {
            "count": len(idxs),
            "historical_mean": _compute_regression_metrics([mean_preds[i] for i in idxs], sub_y),
            "current_delay": _compute_regression_metrics([cur_delay_preds[i] for i in idxs], sub_y),
        }
        if xgb_preds is not None:
            entry["xgboost"] = _compute_regression_metrics([xgb_preds[i] for i in idxs], sub_y)
        by_disruption[dtype] = entry

    return {
        "train_run_ids": train_run_ids,
        "eval_run_ids": eval_run_ids,
        "train_count": len(train_set),
        "eval_count": len(eval_set),
        "excluded_count": excluded_count,
        "exclusions_by_reason": exclusions,
        "train_start": train_start.isoformat(),
        "train_end": train_end.isoformat(),
        "eval_start": eval_start.isoformat(),
        "eval_end": eval_end.isoformat(),
        "seed": seed,
        "model_version": "xgb-r3-complete-runs-v1",
        "advisory_only": True,
        "synthetic_evaluation": True,
        "feature_names": feat_keys,
        "models": {
            "historical_mean": {
                "predicted_mean_minutes": round(mean_delay, 3),
                **_compute_regression_metrics(mean_preds, y_eval),
            },
            "current_delay_baseline": _compute_regression_metrics(cur_delay_preds, y_eval),
            "xgboost": xgb_metrics,
        },
        "by_disruption_type": by_disruption,
        "baseline_predicted_delay_minutes": round(mean_delay, 3),
        **_compute_regression_metrics(mean_preds, y_eval),
    }
