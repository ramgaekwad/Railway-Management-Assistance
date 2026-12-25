import React, { useEffect, useRef, useState } from 'react';
import axios from 'axios';
import { Infrastructure, Train } from '../types';
import { RailwayAPI, extractApiError } from '../services/api';

interface Props {
  mode: 'replay' | 'infra';
  infrastructure: Infrastructure;
  trains: Train[];
  onInfrastructureUpdated: () => Promise<void>;
  onError: (msg: string) => void;
}

const COLORS = ['#2563eb', '#dc2626', '#059669', '#d97706', '#7c3aed', '#0891b2'];

const OperationsInsights: React.FC<Props> = ({
  mode,
  infrastructure,
  trains,
  onInfrastructureUpdated,
  onError,
}) => {
  const [pendingPlatform,setPendingPlatform] = useState<string | null>(null);
  async function togglePlatform(stationId: string, platformId: string, operational: boolean) {
    setPendingPlatform(platformId);
    try {
      await RailwayAPI.setPlatformStatus(stationId, platformId, operational);
      await onInfrastructureUpdated();
    } catch (err) {
      onError(extractApiError(err, 'Could not update platform.'));
    } finally {
      setPendingPlatform(null);
    }
  }
  const [events, setEvents] = useState<any[]>([]);
  const [replay, setReplay] = useState<any | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<number | undefined>(undefined);
  const [replayCursor, setReplayCursor] = useState<number>(0);
  const [benchmarks, setBenchmarks] = useState<any[]>([]);
  const [trackSpeeds, setTrackSpeeds] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const replayAbortRef = useRef<AbortController | null>(null);

  const loadReplay = async (runId?: number) => {
    replayAbortRef.current?.abort();
    const controller = new AbortController();
    replayAbortRef.current = controller;
    setLoading(true);
    try {
      const repData = await RailwayAPI.getTimeDistanceReplay(runId, undefined, controller.signal);
      const activeRun = repData.run_id;
      const seenSeq = new Set<number>();
      const allEvents: any[] = [];
      let cursorSeq: number | undefined = 0;
      let hasMore = true;
      while (hasMore) {
        const evData = await RailwayAPI.getEvents(500, activeRun, undefined, cursorSeq, controller.signal);
        const page: any[] = evData.events || [];
        for (const ev of page) {
          const seqVal = Number(ev.seq);
          if (!Number.isNaN(seqVal)) {
            if (seenSeq.has(seqVal)) continue;
            seenSeq.add(seqVal);
          }
          allEvents.push(ev);
        }
        hasMore = Boolean(evData.has_more) && page.length > 0 && evData.next_after_seq !== cursorSeq;
        cursorSeq = evData.next_after_seq;
      }
      if (controller.signal.aborted) return;
      setReplay(repData);
      setEvents(allEvents);
      setSelectedRunId(activeRun);
      setReplayCursor(allEvents.length);
    } catch (error) {
      if (axios.isCancel(error) || controller.signal.aborted) return;
      onError(extractApiError(error, 'Failed to load replay and event history.'));
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  };

  const loadBenchmarks = async () => {
    const controller = new AbortController();
    replayAbortRef.current?.abort();
    replayAbortRef.current = controller;
    setLoading(true);
    try {
      const submitted = await RailwayAPI.submitBenchmarksJob();
      let job = submitted;
      while (!controller.signal.aborted && (job.status === 'queued' || job.status === 'running')) {
        await new Promise((resolve) => setTimeout(resolve, 150));
        if (controller.signal.aborted) return;
        job = await RailwayAPI.getOptimizationJob(submitted.job_id, controller.signal);
      }
      if (controller.signal.aborted) return;
      if (job.status === 'completed' && job.result) {
        setBenchmarks(job.result.benchmarks || []);
      } else if (job.error) {
        onError(job.error);
      }
    } catch (error) {
      if (axios.isCancel(error) || controller.signal.aborted) return;
      onError(extractApiError(error, 'Failed to load dispatch benchmarks.'));
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  };

  useEffect(() => {
    if (mode === 'replay') {
      loadReplay(selectedRunId);
    } else {
      replayAbortRef.current?.abort();
      setLoading(false);
    }
    return () => {
      replayAbortRef.current?.abort();
    };
  }, [mode]);

  const handleSaveTrackSpeed = async (trackId: string, defaultSpeed: number) => {
    const raw = trackSpeeds[trackId] ?? String(defaultSpeed);
    const parsed = parseInt(raw, 10);
    if (Number.isNaN(parsed) || parsed < 10 || parsed > 500) {
      onError('Track max speed must be between 10 and 500 km/h.');
      return;
    }
    try {
      await RailwayAPI.updateTrackInfrastructure(trackId, { max_speed: parsed });
      await onInfrastructureUpdated();
    } catch (error) {
      onError(extractApiError(error, `Failed to update track ${trackId}.`));
    }
  };

  const handleToggleBlock = async (blockId: string, currentlyOccupied: boolean) => {
    try {
      await RailwayAPI.toggleBlockClosure(blockId, !currentlyOccupied);
      await onInfrastructureUpdated();
    } catch (error) {
      onError(extractApiError(error, `Failed to toggle block ${blockId}.`));
    }
  };

  if (mode === 'replay') {
    const trajectories: Record<string, any[]> = replay?.trajectories || {};
    const consistency = replay?.consistency;
    const runs: number[] = replay?.runs || [1];
    const visibleEvents = events.slice(0, replayCursor);
    const maxSeq = visibleEvents.length > 0 ? visibleEvents[visibleEvents.length - 1].seq : 0;

    // Filter trajectory points by read-only replay cursor.
    const allTimes: number[] = [];
    const filteredTraj: Record<string, any[]> = {};
    Object.entries(trajectories).forEach(([tid, pts]) => {
      const sub = pts.filter((p) => (p.seq || 0) <= maxSeq);
      if (sub.length > 0) {
        filteredTraj[tid] = sub;
        sub.forEach((p) => {
          const ts = new Date(p.sim_time).getTime();
          if (!Number.isNaN(ts)) allTimes.push(ts);
        });
      }
    });

    const minT = allTimes.length ? Math.min(...allTimes) : 0;
    const maxT = allTimes.length ? Math.max(...allTimes) : 1;
    const spanT = Math.max(1000, maxT - minT);
    const historicalStations = Object.values(replay?.infrastructure?.stations || {}) as any[];
    const coordStations = historicalStations.length > 0 ? historicalStations : infrastructure.stations;
    const maxPosKm = Math.max(175, ...coordStations.map((s) => Number(s.position) || 0));

    return (
      <div className="insights-panel">
        <div className="insights-header">
          <h3>📈 Time–Distance Replay & Event History (Read-Only)</h3>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <label htmlFor="run_select">Run:</label>
            <select
              id="run_select"
              value={selectedRunId ?? runs[runs.length - 1]}
              onChange={(e) => loadReplay(parseInt(e.target.value, 10))}
            >
              {runs.map((r) => (
                <option key={r} value={r}>Run #{r}</option>
              ))}
            </select>
            <button className="btn-small btn-primary" onClick={() => loadReplay(selectedRunId)} disabled={loading}>
              {loading ? 'Refreshing...' : '↻ Refresh'}
            </button>
          </div>
        </div>

        {consistency && (
          <div className={`consistency-badge ${consistency.is_consistent ? 'ok' : 'warn'}`}>
            {consistency.is_consistent
              ? `✓ Consistent across ${consistency.checked_trains} train trajectories (${replay?.event_count || 0} events in Run #${replay?.run_id || 1})`
              : `⚠ Issues: ${(consistency.issues || []).join('; ')}`}
          </div>
        )}

        <div className="insights-section">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <h4>Time–Distance Chart (Events 1..{replayCursor} of {events.length})</h4>
            {events.length > 0 && (
              <input
                type="range"
                min={0}
                max={events.length}
                value={replayCursor}
                onChange={(e) => setReplayCursor(parseInt(e.target.value, 10))}
                aria-label="Replay event cursor"
                style={{ width: '220px' }}
              />
            )}
          </div>
          {Object.keys(filteredTraj).length === 0 ? (
            <p className="muted-note">Start trains to record departure, block entry, and arrival events.</p>
          ) : (
            <svg viewBox="0 0 700 240" className="time-distance-svg">
              {infrastructure.stations.map((st) => {
                const y = 210 - (st.position / maxPosKm) * 180;
                return (
                  <g key={st.id}>
                    <line x1={65} y1={y} x2={680} y2={y} stroke="#e4e4e7" strokeDasharray="3 3" />
                    <text x={8} y={y + 4} fontSize="10" fill="#52525b">{st.station_code || st.id}</text>
                  </g>
                );
              })}
              {Object.entries(filteredTraj).map(([tid, pts], idx) => {
                const color = COLORS[idx % COLORS.length];
                const coords = pts
                  .filter((p) => p.position_m != null)
                  .map((p) => {
                    const x = 65 + ((new Date(p.sim_time).getTime() - minT) / spanT) * 605;
                    const y = 210 - ((p.position_m / 1000.0) / maxPosKm) * 180;
                    return `${x.toFixed(1)},${y.toFixed(1)}`;
                  })
                  .join(' ');
                return (
                  <g key={tid}>
                    <polyline fill="none" stroke={color} strokeWidth="2.2" points={coords} />
                    {pts.filter((p) => p.position_m != null).map((p, pIdx) => {
                      const cx = 65 + ((new Date(p.sim_time).getTime() - minT) / spanT) * 605;
                      const cy = 210 - ((p.position_m / 1000.0) / maxPosKm) * 180;
                      return (
                        <circle key={pIdx} cx={cx} cy={cy} r="3" fill={color}>
                          <title>{`${tid} | ${p.event_type} | ${(p.position_m / 1000).toFixed(1)} km`}</title>
                        </circle>
                      );
                    })}
                  </g>
                );
              })}
            </svg>
          )}
        </div>

        <div className="insights-section">
          <h4>Recent Simulation Events (showing {visibleEvents.length} of {events.length})</h4>
          <div className="insights-table-wrap">
            <table className="insights-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Sim Time</th>
                  <th>Event</th>
                  <th>Entity</th>
                </tr>
              </thead>
              <tbody>
                {[...visibleEvents].reverse().slice(0, 30).map((ev) => (
                  <tr key={ev.seq}>
                    <td>{ev.seq}</td>
                    <td>{new Date(ev.sim_time).toLocaleTimeString()}</td>
                    <td>{ev.event_type}</td>
                    <td>{ev.entity_id || 'system'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="insights-panel">
      <div className="insights-header">
        <h3>🛠️ Editable Infrastructure & Dispatch Benchmarks</h3>
        <button className="btn-small btn-primary" onClick={loadBenchmarks} disabled={loading}>
          {loading ? 'Running...' : benchmarks.length ? 'Run again' : 'Run benchmarks'}
        </button>
      </div>

      <div className="insights-section">
        <h4>Track Speed Limits & Block Closures</h4>
        <div className="insights-table-wrap">
          <table className="insights-table">
            <thead>
              <tr>
                <th>Track</th>
                <th>Length</th>
                <th>Max Speed (km/h)</th>
                <th>Blocks (click to close/open)</th>
              </tr>
            </thead>
            <tbody>
              {infrastructure.tracks.map((trk) => (
                <tr key={trk.id}>
                  <td><strong>{trk.id}</strong><br /><small>{trk.name}</small></td>
                  <td>{(trk.length / 1000).toFixed(0)} km</td>
                  <td>
                    <div className="inline-speed-edit">
                      <input
                        type="number"
                        min={10}
                        max={500}
                        value={trackSpeeds[trk.id] ?? String(trk.max_speed)}
                        onChange={(e) => setTrackSpeeds({ ...trackSpeeds, [trk.id]: e.target.value })}
                      />
                      <button
                        className="btn-small btn-success"
                        onClick={() => handleSaveTrackSpeed(trk.id, trk.max_speed)}
                      >
                        Save
                      </button>
                    </div>
                  </td>
                  <td>
                    <div className="block-chips">
                      {(infrastructure.block_sections || [])
                        .filter((b: any) => b.track_id === trk.id)
                        .map((blk: any) => (
                          <button
                            key={blk.id}
                            className={`block-chip ${blk.is_occupied ? 'closed' : 'open'}`}
                            disabled={Boolean(blk.occupying_train_id)}
                            onClick={() => handleToggleBlock(blk.id, blk.is_occupied)}
                            title={blk.occupying_train_id ? `Occupied by ${blk.occupying_train_id}` : 'Toggle closure'}
                          >
                            {blk.id} {blk.is_occupied ? '🔒' : '✓'}
                          </button>
                        ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="insights-section">
        <h4>Platform availability</h4>
        <div className="platform-grid">
          {infrastructure.stations.map(station => <section key={station.id}>
            <strong>{station.name}</strong>
            {station.platforms.map(platform => {
              const occupant = trains.find(t => t.current_station_id === station.id && t.allocated_platform_id === platform.id);
              const open = platform.is_operational !== false;
              return <div key={platform.id}>
                <span>Platform {platform.platform_number} · {platform.length} m</span>
                <button disabled={!!occupant || !!pendingPlatform}
                  aria-label={(open ? 'Close ' : 'Reopen ') + station.name + ' platform ' + platform.platform_number}
                  onClick={() => togglePlatform(station.id,platform.id,!open)}>
                  {occupant?.id || (pendingPlatform === platform.id ? 'Saving…' : open ? 'Close' : 'Reopen')}
                </button>
              </div>;
            })}
          </section>)}
        </div>
      </div>
      <div className="insights-section">
        <h4>Deterministic Dispatch Benchmarks (FCFS vs Priority vs Custom Search vs OR-Tools CP-SAT)</h4>
        <div className="insights-table-wrap">
          <table className="insights-table">
            <thead>
              <tr>
                <th>Fixture</th>
                <th>FCFS</th>
                <th>Priority</th>
                <th>Custom Search</th>
                <th>CP-SAT</th>
                <th>Status</th>
                <th>Bound</th>
                <th>Solve (ms)</th>
              </tr>
            </thead>
            <tbody>
              {benchmarks.map((b) => (
                <tr key={b.scenario}>
                  <td><strong>{b.scenario}</strong></td>
                  <td>{b.fcfs.metrics.weighted_delay_seconds}s</td>
                  <td>{b.priority.metrics.weighted_delay_seconds}s</td>
                  <td>{b.custom_search?.metrics?.weighted_delay_seconds ?? '—'}s</td>
                  <td><strong>{b.cpsat.metrics.weighted_delay_seconds}s</strong></td>
                  <td>{b.cpsat.status}</td>
                  <td>{b.cpsat.metrics.best_bound ?? '—'}</td>
                  <td>{b.cpsat.metrics.solve_time_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default OperationsInsights;
