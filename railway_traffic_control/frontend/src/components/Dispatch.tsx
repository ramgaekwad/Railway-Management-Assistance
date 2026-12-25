import { useState } from 'react';
import type { Conflict, Station, Train } from '../types';
import { RailwayAPI } from '../services/api';
import { bestMethods, canApply, displaySeconds, methodKeys, methodLabel, methods,
  type Advisory, type Method, type Proposal } from '../services/dispatch';
import type { useDispatch } from '../services/useDispatch';
import './Dispatch.css';

type Review = ReturnType<typeof useDispatch>;
interface Props {
  review: Review;
  enabled: boolean;
  trains: Train[];
  stations: Station[];
  conflicts: Conflict[];
  advice: Advisory[];
  inspect: (id:string) => void;
}

function JobState({job}: {job: Review['plan'] | Review['evaluation']}) {
  return <>
    {job.progress !== null && <div className="tools job-status">
      <progress max="100" value={job.progress} aria-label="Calculation progress"/>
      <span role="status">{job.progress}%</span>
      <button onClick={job.cancel} disabled={!job.canCancel}>Cancel</button>
    </div>}
    {job.notice && <p className="decision-note" role="status">{job.notice}</p>}
  </>;
}

function Accuracy({job, enabled}: {job: Review['evaluation']; enabled:boolean}) {
  const data = job.result;
  return <section className="sheet dispatch-card">
    <h3>Delay model accuracy</h3>
    <p>Test predictions on later simulation runs. Lower errors are better. Requires at least two non-overlapping runs with recorded departures and arrivals.</p>
    <button disabled={!enabled || job.progress !== null} onClick={() => job.run(RailwayAPI.submitEvaluation)}>Evaluate history</button>
    <JobState job={job}/>
    {data && <>
      <p>Training runs {data.train_run_ids.join(', ')} · {data.train_count} observations<br/>
        Test runs {data.eval_run_ids.join(', ')} · {data.eval_count} observations<br/>{data.excluded_count} excluded</p>
      <div className="dispatch-scroll"><table>
        <thead><tr><th>Model</th><th title="Mean absolute error in minutes">MAE (min)</th><th title="Root mean squared error in minutes">RMSE (min)</th></tr></thead>
        <tbody>{Object.entries(data.models).map(([name,metrics]) => <tr key={name}>
          <td>{name === 'xgboost' ? 'XGBoost' : name.replace(/_/g,' ')}</td>
          <td>{metrics?.mae_minutes ?? 'Unavailable'}</td><td>{metrics?.rmse_minutes ?? '—'}</td>
        </tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}

export function Comparison({proposal}: {proposal: Proposal}) {
  const best = bestMethods(proposal);
  const key = proposal.recommended_method;
  const selected = proposal.comparison[key];
  const baseline = proposal.comparison.fcfs;
  const delta = selected.metrics.weighted_delay_seconds - baseline.metrics.weighted_delay_seconds;
  return <>
    <div className="dispatch-scroll"><table>
      <caption>Comparison for simulation run #{proposal.run_id} · {proposal.created_at.slice(11,19)}</caption>
      <thead><tr><th>Method</th><th>Solver status</th><th>Weighted delay</th><th>Max wait</th><th>Conflicts</th><th>Solve time</th></tr></thead>
      <tbody>{methodKeys.map(method => {
        const plan = proposal.comparison[method];
        const metrics = plan.metrics;
        return <tr key={method} className={method === key ? 'review-row' : ''}>
          <td><strong>{methods[method]}</strong>{method === key && <small>For review</small>}</td>
          <td>{plan.status}{!plan.is_executable && <small>Unavailable</small>}
            {plan.executed_method !== method && <small>Used {methodLabel(plan.executed_method)}</small>}</td>
          <td>{plan.is_executable ? displaySeconds(metrics.weighted_delay_seconds) : '—'}</td>
          <td>{plan.is_executable ? displaySeconds(metrics.max_wait_seconds) : '—'}</td>
          <td>{metrics.conflicts_count}</td><td>{metrics.solve_time_ms} ms</td>
        </tr>;
      })}</tbody>
    </table></div>
    <p>{best.length ? 'Lowest feasible weighted delay · ' + best.map(methodLabel).join(' / ') : 'No feasible method in this comparison.'}
      {selected.is_executable && baseline.is_executable && key !== 'fcfs' &&
        <><br/>{methods[key]} · {delta === 0 ? 'Same weighted delay as first come, first served.' :
          displaySeconds(Math.abs(delta)) + (delta < 0 ? ' less' : ' more') + ' weighted delay than first come, first served.'}</>}
    </p>
    <details><summary>How to read these results</summary>
      <p>Weighted delay adds each train’s projected delay multiplied by its priority. Maximum wait is the largest hold plus extra detour time for any one train. Conflict counts refer to the modeled plan.</p>
      {methodKeys.map(method => {
        const plan = proposal.comparison[method];
        return <div key={method}><b>{methods[method]}</b> · {plan.fallback_reason || plan.infeasibility_reasons.join(' · ') || plan.status}</div>;
      })}
    </details>
  </>;
}

function Decision({review, proposal}: {review:Review; proposal:Proposal}) {
  const [confirm,setConfirm] = useState(false);
  const plan = proposal.comparison[proposal.recommended_method];
  const waiting = proposal.status === 'pending_approval';
  return <div className="decision">
    <h4>{methodLabel(plan.executed_method)} · {proposal.status.replace(/_/g,' ')}</h4>
    <small>{proposal.proposal_id}</small>
    {plan.fallback_reason && <p>Fallback · {plan.fallback_reason}</p>}
    {proposal.stale_reason && <p role="alert">{proposal.stale_reason} Run a fresh comparison.</p>}
    {waiting && !canApply(proposal) && <p role="alert">Cannot apply this plan. {plan.infeasibility_reasons.join(' · ') || 'No executable changes available.'}</p>}
    {waiting && <p>Expires at {proposal.expires_at.slice(11,19)} simulation time. Approval replaces existing holds, including clearing holds shown as zero.</p>}
    {(review.error || review.reviewError) && <p role="alert">{review.error || review.reviewError}</p>}
    {waiting && proposal.recommended_method === review.method && <div className="tools">
      {confirm && canApply(proposal) ? <>
        <strong>Apply these holds and routes to the simulation?</strong>
        <button className="primary" disabled={!review.ready} onClick={() => review.decide(true)}>Confirm approval</button>
        <button disabled={review.pending} onClick={() => setConfirm(false)}>Back</button>
      </> : <>
        <button className="primary" disabled={!review.ready || !canApply(proposal)} onClick={() => setConfirm(true)}>Approve plan</button>
        <button className="danger" disabled={!review.ready} onClick={() => review.decide(false)}>Reject plan</button>
      </>}
    </div>}
  </div>;
}

export default function Dispatch({review, enabled, trains, stations, conflicts, advice, inspect}: Props) {
  const {plan, method} = review;
  const proposal = plan.result;
  const result = proposal?.comparison[proposal.recommended_method];
  const locked = review.pending || plan.progress !== null;
  const services = trains.filter(t => t.status !== 'arrived');
  const name = (id:string) => trains.find(t => t.id === id)?.name || id;
  return <div className="layout dispatch-layout">
    <section className="sheet dispatch-card">
      <h3>Compare dispatch plans</h3>
      <p>Choose a method to review. All four methods run on the same snapshot of {services.length} unfinished services. Only an approved plan changes the simulation.</p>
      <div className="tools">
        <select aria-label="Method to review" disabled={plan.progress !== null || review.pending}
          value={method} onChange={e => review.setMethod(e.target.value as Method)}>
          {methodKeys.map(key => <option key={key} value={key}>{methods[key]}</option>)}
        </select>
        <button className="primary" disabled={!enabled || !services.length || plan.progress !== null || review.pending}
          onClick={review.compare}>{proposal ? 'Compare again' : 'Run comparison'}</button>
      </div>
      <div className="tools proposal-history">
        <button disabled={locked || review.loadingHistory || !enabled} onClick={review.loadHistory}>
          {review.loadingHistory ? 'Loading…' : review.history ? 'Refresh history' : 'Recent proposals'}
        </button>
        {review.history && (review.history.length ?
          <select aria-label="Reopen recent proposal" value="" disabled={locked} onChange={event => {
            const choice = review.history?.find(p => p.proposal_id === event.target.value);
            if (choice) review.reopen(choice);
          }}>
            <option value="">Reopen a plan</option>
            {review.history.map(p => <option value={p.proposal_id} key={p.proposal_id}>
              {p.created_at.slice(11,19)} · {methods[p.recommended_method]} · {(proposal?.proposal_id === p.proposal_id ? proposal.status : p.status).replace(/_/g,' ')} · {p.proposal_id}
            </option>)}
          </select> : <span>No live plans in this run.</span>)}
      </div>
      {review.historyError && <p role="alert">{review.historyError}</p>}
      <JobState job={plan}/>
      {proposal && result && <>
        {method !== proposal.recommended_method && <p className="decision-note">Run Compare again to review {methods[method]}. The results below still refer to {methods[proposal.recommended_method]}.</p>}
        <Comparison proposal={proposal}/>
        <h3>Train impacts · {methods[proposal.recommended_method]}</h3>
        <p>Projected delay combines current delay, proposed hold and additional detour time. These are estimates from this simulation snapshot.</p>
        <div className="dispatch-scroll"><table>
          <thead><tr><th>Service</th><th>Current delay</th><th>Hold</th><th>Detour</th><th>Projected delay</th><th>Route</th></tr></thead>
          <tbody>{Object.entries(result.per_train_changes).map(([id,change]) => {
            const timing = result.service_timings[id];
            return <tr key={id}>
              <td><button className="inspect" disabled={!trains.some(t => t.id === id)} onClick={() => inspect(id)}>{name(id)}</button><small>{id}</small></td>
              <td>{displaySeconds(timing?.current_delay_seconds)}</td><td>{displaySeconds(timing?.hold_seconds)}</td>
              <td>{displaySeconds(timing?.detour_extra_seconds)}</td><td>{displaySeconds(timing?.projected_delay_seconds)}</td>
              <td>{!timing ? 'Unscheduled' : change.is_in_progress ? 'In progress' : change.route_changed ? 'Reroute' : 'Unchanged'}
                <small>{change.station_sequence.map(s => stations.find(st => st.id === s)?.station_code || s).join(' → ')}</small></td>
            </tr>;
          })}</tbody>
        </table></div>
        <Decision key={proposal.proposal_id} proposal={proposal} review={review}/>
      </>}
    </section>
    <aside className="dispatch-side">
      <section className="sheet dispatch-card">
        <h3>Live conflicts · {conflicts.length}</h3>
        {!conflicts.length && <p>{enabled ? 'No conflicts detected in the latest update.' : 'Waiting for live simulator data.'}</p>}
        {conflicts.map(c => <article key={c.id}>
          <h4>{c.severity} · {c.type.replace(/_/g,' ')}</h4><p>{c.description}</p>
          <div className="tools">{c.trains_involved.map(id => <button key={id} disabled={!trains.some(t => t.id === id)}
            onClick={() => inspect(id)}>{name(id)}</button>)}</div>
          <ul>{c.resolution_options?.map(option => <li key={option}>{option}</li>)}</ul>
        </article>)}
        <h4>Rule-based suggestions</h4>
        {!advice.length && <p>No current suggestions.</p>}
        {advice.map(item => <details key={item.id}>
          <summary>{item.description}</summary>
          <ol>{item.implementation_steps?.map(step => <li key={step}>{step}</li>)}</ol>
        </details>)}
      </section>
      <Accuracy job={review.evaluation} enabled={enabled}/>
    </aside>
  </div>;
}
