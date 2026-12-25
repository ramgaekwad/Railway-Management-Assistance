export const methods = {
  fcfs: 'First come, first served',
  priority: 'Priority',
  custom_search: 'Custom search',
  cpsat: 'OR-Tools CP-SAT',
};
export type Method = keyof typeof methods;
export const methodKeys = Object.keys(methods) as Method[];

export interface Timing {
  current_delay_seconds: number;
  projected_delay_seconds: number;
  detour_extra_seconds: number;
  hold_seconds: number;
}

interface Plan {
  is_executable: boolean;
  executed_method: string;
  status: string;
  fallback_reason?: string;
  infeasibility_reasons: string[];
  unscheduled_trains: string[];
  metrics: {
    weighted_delay_seconds: number;
    max_wait_seconds: number;
    conflicts_count: number;
    solve_time_ms: number;
  };
  service_timings: Record<string,Timing>;
  per_train_changes: Record<string,{
    route_changed: boolean;
    station_sequence: string[];
    is_in_progress: boolean;
  }>;
}

export interface Proposal {
  proposal_id: string;
  status: string;
  target: string;
  provenance: string;
  run_id: number;
  requested_method: Method;
  recommended_method: Method;
  created_at: string;
  expires_at: string;
  is_executable: boolean;
  stale_reason?: string;
  comparison: Record<Method, Plan>;
}

export interface Advisory {
  id: string;
  type: string;
  description: string;
  implementation_steps?: string[];
  related_conflict?: string;
}

export interface Evaluation {
  train_count: number;
  eval_count: number;
  excluded_count: number;
  train_run_ids: number[];
  eval_run_ids: number[];
  models: Record<string,{mae_minutes:number; rmse_minutes:number} | null>;
}

export function methodLabel(key: string) {
  return methods[key as Method] || key.replace(/_/g,' ');
}

export function bestMethods(proposal: Proposal) {
  const feasible = methodKeys.filter(key => proposal.comparison[key].is_executable);
  const delay = (key: Method) => proposal.comparison[key].metrics.weighted_delay_seconds;
  const min = Math.min(...feasible.map(delay));
  return feasible.filter(key => delay(key) === min);
}

export function canApply(p: Proposal) {
  return p.status === 'pending_approval' && p.target === 'live_state' && p.provenance === 'v2' &&
    p.is_executable && p.comparison[p.recommended_method].is_executable &&
    Object.keys(p.comparison[p.recommended_method].service_timings).length > 0;
}

export function displaySeconds(seconds: number | undefined) {
  return seconds == null || !Number.isFinite(seconds) ? '—' : seconds.toLocaleString('en-US', {maximumFractionDigits:2}) + ' s';
}
