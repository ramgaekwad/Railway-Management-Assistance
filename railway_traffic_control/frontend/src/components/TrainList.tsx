import { useState, useEffect } from 'react';
import { RailwayAPI, extractApiError } from '../services/api';
import Timetable from './Timetable';
import type { EditJourney } from './AddTrainModal';
import type { Conflict, Train, Infrastructure, TrainSchedule } from '../types';

interface Props {
  trains: Train[];
  infrastructure: Infrastructure;
  selectedTrain: string | null;
  onTrainSelect: (id: string) => void;
  onSpeedChange: (id: string, speed: number) => void;
  start: (id: string) => void;
  stop: (id: string) => void;
  remove: (id: string) => void;
  enabled: boolean;
  scheduleVersion: number;
  simulationTime?: string;
  edit: (journey: EditJourney) => void;
}

function Inspector({ train, actions }: { train: Train; actions: Props }) {
  const [target, setTarget] = useState<number | null>(null);
  const [schedule,setSchedule] = useState<TrainSchedule>();
  const [error,setError] = useState('');
  const [retry,setRetry] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    setError('');
    setSchedule(undefined);
    RailwayAPI.getSchedule(train.id, request.signal).then(result => {
      if (!request.signal.aborted) setSchedule(result);
    }).catch(err => {
      if (!request.signal.aborted) setError(extractApiError(err,'Could not load timetable.'));
    });
    return () => request.abort();
  }, [train.id,train.current_station_id,train.current_track_id,train.next_station_id,actions.scheduleVersion,actions.enabled,retry]);
  const running = train.status === 'running';
  const arrived = train.status === 'arrived';
  const first = schedule?.stops[0];
  const beforeDeparture = first && !first.actual_departure && train.current_station_id === first.station_id;
  const remaining = first && actions.simulationTime
    ? Math.ceil((Date.parse(first.planned_departure) - Date.parse(actions.simulationTime))/1000) : 0;
  return <div className="inspector">
    <p>{train.type} · Priority {train.priority} · {train.length} m · Max {train.max_speed} km/h</p>
    {beforeDeparture && remaining > 0 && <p role="status">
      {running ? 'Waiting for departure' : 'Start to enable departure'} · {Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')} remaining
    </p>}
    <form onSubmit={event => {
      event.preventDefault();
      if (target !== null) actions.onSpeedChange(train.id, target);
      setTarget(null);
    }}>
      <label>Speed (km/h)
        <input type="number" min={0} max={train.max_speed} required placeholder={String(Math.round(train.speed))}
          value={target ?? ''} disabled={!actions.enabled || arrived}
          onChange={event => setTarget(event.target.value === '' ? null : Number(event.target.value))} />
      </label>
      <button disabled={!actions.enabled || arrived || target === null}>Set speed</button>
    </form>
    <div className="tools">
      <button disabled={!actions.enabled || arrived} onClick={() => (running ? actions.stop : actions.start)(train.id)}>
        {arrived ? 'Arrived' : running ? 'Stop train' : 'Start train'}
      </button>
      {schedule && beforeDeparture && train.status === 'stopped' &&
        <button disabled={!actions.enabled} onClick={() => actions.edit({train,schedule})}>Edit journey</button>}
      <button className="danger" disabled={!actions.enabled} onClick={() => {
        if (window.confirm('Delete ' + train.name + '?')) actions.remove(train.id);
      }}>Delete</button>
    </div>
    {error && <p role="alert">{error} <button onClick={() => setRetry(retry+1)}>Retry</button></p>}
    {schedule && <Timetable stations={actions.infrastructure.stations} schedule={schedule}/>}
  </div>;
}

export default function TrainList(props: Props) {
  const [query, setQuery] = useState('');
  const { trains, selectedTrain, infrastructure } = props;
  const matches = trains.filter(t => [t.id, t.train_number, t.name, t.type].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
  const selected = trains.find(t => t.id === selectedTrain);
  const rows = selected ? [selected, ...matches.filter(t => t !== selected)] : matches;
  return <section className="sheet roster">
    <div className="sheet-title"><h2>Train roster</h2><span>{trains.length} total</span></div>
    <input type="search" aria-label="Search trains" placeholder="Search by name, number or type" value={query} onChange={e => setQuery(e.target.value)} />
    <div className="rows" key={selectedTrain}>
      {rows.map(t => {
        const active = selectedTrain === t.id;
        const location = infrastructure.stations.find(s => s.id === t.current_station_id)?.name
          || infrastructure.tracks.find(line => line.id === t.current_track_id)?.name || 'Unassigned';
        return <article key={t.id}>
          <button className="train-row" aria-expanded={active} onClick={() => props.onTrainSelect(t.id)}>
            <span><strong>{t.name || t.id}</strong><small>{t.train_number || t.id} · {location}</small></span>
            <span><b>{Math.round(t.speed)} km/h</b><small className={t.status}>{t.status === 'running' && t.current_station_id ? 'Waiting' : t.status.replace(/_/g,' ')}{t.delay_minutes > 0 && ' +' + t.delay_minutes + ' min'}</small></span>
          </button>
          {active && <Inspector train={t} actions={props} />}
        </article>;
      })}
      {!matches.length && <p className="empty">{trains.length ? 'No matching trains' : 'Add a train to get started.'}</p>}
    </div>
  </section>;
}

export function ConflictAlerts({ conflicts }: { conflicts: Conflict[] }) {
  return <section className="sheet alerts">
    <div className="sheet-title"><h2>Conflict monitor</h2><span>{conflicts.length} active</span></div>
    {!conflicts.length && <p className="empty">No conflicts detected in the latest update.</p>}
    {conflicts.map(c => <details key={c.id}>
      <summary>{c.severity} · {c.type.replace(/_/g, ' ')} · {c.trains_involved.join(', ')}</summary>
      <p>{c.description}</p>
      {c.resolution_options?.map(option => <p key={option}>{option}</p>)}
    </details>)}
  </section>;
}
