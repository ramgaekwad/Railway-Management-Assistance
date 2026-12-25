import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { Station, Train, TrainDraft, TrainSchedule } from '../types';
import { RailwayAPI, extractApiError } from '../services/api';
import Timetable from './Timetable';

export interface EditJourney { train: Train; schedule: TrainSchedule }
interface Props {
  edit?: EditJourney;
  onClose: () => void;
  onSave: (draft: TrainDraft) => Promise<void>;
  stations: Station[];
  trains: Train[];
}

export default function AddTrainModal({ edit, onClose, onSave, stations, trains }: Props) {
  const train = edit?.train;
  const stops = edit?.schedule.stops;
  const [draft,setDraft] = useState<TrainDraft>({
    id: train?.id || '', train_number: train?.train_number || train?.id || '', name: train?.name || '',
    train_type: train?.type || 'express', priority: train?.priority ?? 5, max_speed: train?.max_speed ?? 120,
    start_station_id: train?.current_station_id || '', end_station_id: stops?.[stops.length-1].station_id || '',
    via_station_id: edit?.schedule.via_station_id || undefined,
    platform_id: train?.allocated_platform_id || undefined, departure_minutes: 0,
    dwell_seconds: stops && stops.length > 2 ? stops[1].dwell_time : 60,
  });
  const [step,setStep] = useState(edit ? 2 : 1);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [review,setReview] = useState<{train: Train; schedule: TrainSchedule}>();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  useEffect(() => { dialog.current?.scrollTo(0,0); }, [step]);

  function change(values: Partial<TrainDraft>) {
    setDraft(prev => ({...prev,...values}));
    setError('');
  }
  const origin = stations.find(s => s.id === draft.start_station_id);
  const destination = stations.find(s => s.id === draft.end_station_id);
  const options = stations.map(s => <option key={s.id} value={s.id}>{s.name}</option>);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setError('');
    if (step === 1) {
      if (trains.some(t => t.id === draft.id || t.train_number === draft.train_number)) {
        setError('This train number is already in use.');
        return;
      }
      setStep(2);
      return;
    }
    setBusy(true);
    try {
      if (step === 2) {
        setReview(await RailwayAPI.previewJourney(draft,train?.id));
        setStep(3);
      } else {
        await onSave(draft);
        onClose();
      }
    } catch (err) {
      setError(extractApiError(err,'Could not save this journey.'));
    } finally {
      setBusy(false);
    }
  }

  return <dialog ref={dialog} className="planner" aria-labelledby="planner-title"
    onCancel={e => { e.preventDefault(); if (!busy) onClose(); }}>
    <div className="sheet-title">
      <h2 id="planner-title">{train ? 'Edit journey · ' + train.name : 'Add train'}</h2>
      <button aria-label="Close" disabled={busy} onClick={onClose}>×</button>
    </div>
    <form onSubmit={submit}>
      <p className="plan-step">{edit ? step-1 : step} / {edit ? 2 : 3} · {['Train details','Route and timing','Review journey'][step-1]}</p>
      <fieldset disabled={busy} className="plan-grid">
        {step === 1 && <>
          <label>Train number<input autoFocus required pattern="[a-zA-Z0-9_\-]+" title="Letters, digits, hyphens or underscores" value={draft.train_number}
            onChange={e => change({train_number:e.target.value,id:'TRAIN_'+e.target.value})}/></label>
          <label>Train name<input placeholder="Optional" value={draft.name} onChange={e => change({name:e.target.value})}/></label>
          <label>Service type<select value={draft.train_type} onChange={e => change({train_type:e.target.value})}>
            {['express','superfast','local','freight','maintenance','mail_express'].map(type =>
              <option key={type} value={type}>{type.replace('_',' ')}</option>)}
          </select></label>
          <label>Rolling stock<select value={draft.rolling_stock_id || ''} onChange={e => change({rolling_stock_id:e.target.value || undefined})}>
            <option value="">Default for service</option>
            <option value="HST_001">High speed · HST_001</option>
            <option value="COM_001">Commuter · COM_001</option>
            <option value="FRT_001">Freight · FRT_001</option>
          </select></label>
          <label>Max speed (km/h)<input type="number" min="1" max="500" step="any" required value={draft.max_speed || ''}
            onChange={e => change({max_speed:Number(e.target.value)})}/></label>
          <label>Priority (1–10)<input type="number" min="1" max="10" required value={draft.priority || ''}
            onChange={e => change({priority:Number(e.target.value)})}/></label>
        </>}
        {step === 2 && <>
          <label>Origin<select required disabled={!!edit} value={draft.start_station_id}
            onChange={e => change({start_station_id:e.target.value,platform_id:undefined,via_station_id:undefined,
              end_station_id:e.target.value === draft.end_station_id ? '' : draft.end_station_id})}>
            <option value="">Choose origin</option>{options}
          </select></label>
          <label>Destination<select required value={draft.end_station_id}
            onChange={e => change({end_station_id:e.target.value,via_station_id:undefined})}>
            <option value="">Choose destination</option>{options.filter(o => o.key !== origin?.id)}
          </select></label>
          <label>Via station<select value={draft.via_station_id || ''} onChange={e => change({via_station_id:e.target.value || undefined})}>
            <option value="">Automatic route</option>{options.filter(o => o.key !== origin?.id && o.key !== destination?.id)}
          </select></label>
          <label>Origin platform<select disabled={!origin} value={draft.platform_id || ''} onChange={e => change({platform_id:e.target.value || undefined})}>
            <option value="">No assignment</option>
            {origin?.platforms.map(p => {
              const occupied = trains.some(t => t.id !== train?.id && t.allocated_platform_id === p.id && t.current_station_id === origin.id);
              const reason = occupied ? 'occupied' : p.is_operational === false ? 'closed' : !p.can_handle_trains.includes(draft.train_type) ? 'incompatible' : '';
              return <option key={p.id} value={p.id} disabled={!!reason}>Platform {p.platform_number} · {p.length} m {reason}</option>;
            })}
          </select></label>
          <label>Depart after (min)<input type="number" required min="0" max="1440" defaultValue={draft.departure_minutes}
            onChange={e => change({departure_minutes:Number(e.target.value)})}/></label>
          <label>Intermediate dwell (s)<input type="number" required min="0" max="3600" defaultValue={draft.dwell_seconds}
            onChange={e => change({dwell_seconds:Number(e.target.value)})}/></label>
          <p className="plan-note">Times are calculated from the simulation clock when saved. Start the train to release it at or after departure. An assigned origin platform is occupied immediately.</p>
        </>}
        {step === 3 && review && <div className="plan-summary">
          <strong>{review.train.name} · {review.train.max_speed} km/h · {review.train.length} m</strong>
          <p>Departure in {draft.departure_minutes} simulated minutes from save. Preview times may shift as the clock advances.</p>
          <Timetable schedule={review.schedule} stations={stations}/>
        </div>}
      </fieldset>
      {error && <p className="modal-error" role="alert">{error}</p>}
      <div className="plan-footer">
        <button type="button" disabled={busy} onClick={() => {setError(''); if (step === (edit ? 2 : 1)) onClose(); else setStep(step-1);}}>
          {step === (edit ? 2 : 1) ? 'Cancel' : 'Back'}
        </button>
        <button className="primary" type="submit" disabled={busy}>{busy ? 'Working…' : step === 1 ? 'Choose route' : step === 2 ? 'Preview journey' : edit ? 'Save journey' : 'Create train'}</button>
      </div>
    </form>
  </dialog>;
}
