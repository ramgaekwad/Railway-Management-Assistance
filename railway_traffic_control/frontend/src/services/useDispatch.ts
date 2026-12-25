import { useCallback, useEffect, useRef, useState } from 'react';
import { RailwayAPI, extractApiError } from './api';
import { canApply, type Method, type Proposal, type Evaluation } from './dispatch';

function useJob<T>() {
  const current = useRef<AbortController | null>(null);
  const [progress,setProgress] = useState<number | null>(null);
  const [result,setResult] = useState<T | null>(null);
  const [notice,setNotice] = useState('');
  const [id,setId] = useState('');
  const reset = useCallback(() => {
    current.current?.abort();
    current.current = null;
    setProgress(null);
    setResult(null);
    setId('');
    setNotice('');
  }, []);
  useEffect(() => () => current.current?.abort(), []);

  async function run(submit: () => Promise<{ job_id:string; status:string; progress?:number }>) {
    if (current.current) return;
    reset();
    const control = new AbortController();
    current.current = control;
    setProgress(0);
    try {
      const submitted = await submit();
      if (control.signal.aborted) return;
      setId(submitted.job_id);
      while (!control.signal.aborted) {
        const job = await RailwayAPI.getOptimizationJob(submitted.job_id, control.signal);
        if (control.signal.aborted) return;
        if (job.status === 'completed') {
          setResult(job.result);
          return;
        }
        if (!['queued','running'].includes(job.status)) {
          setNotice(job.error || 'Job ' + job.status);
          return;
        }
        setProgress(Math.round((job.progress || 0)*100));
        await new Promise(resolve => setTimeout(resolve,300));
      }
    } catch (error) {
      if (!control.signal.aborted) setNotice(extractApiError(error,'Unable to check this job.'));
    } finally {
      if (current.current === control) {
        current.current = null;
        setProgress(null);
        setId('');
      }
    }
  }

  async function cancel() {
    const control = current.current;
    if (!id || !control) return;
    try {
      const job = await RailwayAPI.cancelOptimizationJob(id);
      if (control !== current.current) return;
      reset();
      if (job.status === 'completed') setResult(job.result);
      else setNotice(job.error || 'Job ' + job.status);
    } catch (error) {
      if (control === current.current) setNotice(extractApiError(error,'Unable to cancel this job.'));
    }
  }
  return {progress, result, setResult, notice, run, reset, cancel, canCancel: Boolean(id)};
}

export function useDispatch(visible: boolean, enabled: boolean, onApplied: () => void) {
  const plan = useJob<Proposal>();
  const evaluation = useJob<Evaluation>();
  const [method,setMethod] = useState<Method>('cpsat');
  const [pending,setPending] = useState(false);
  const [history,setHistory] = useState<Proposal[] | null>(null);
  const [loadingHistory,setLoadingHistory] = useState(false);
  const [historyError,setHistoryError] = useState('');
  const [verified,setVerified] = useState('');
  const [error,setError] = useState('');
  const [reviewError,setReviewError] = useState('');
  const generation = useRef(0);
  const proposal = plan.result;
  const update = plan.setResult;
  const reset = useCallback(() => {
    generation.current++;
    setHistory(null);
    setLoadingHistory(false);
    setHistoryError('');
    plan.reset();
    evaluation.reset();
    setVerified('');
    setPending(false);
    setError('');
    setReviewError('');
  }, [plan.reset, evaluation.reset]);

  useEffect(() => {
    setVerified('');
    setReviewError('');
    if (!visible || !enabled || !proposal || proposal.status !== 'pending_approval' || pending) return;
    const control = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const check = async () => {
      try {
        const state = await RailwayAPI.reviewProposal(proposal.proposal_id,control.signal);
        if (control.signal.aborted) return;
        setReviewError('');
        if (state.status !== 'pending_approval') {
          update({...proposal,status:state.status,stale_reason:state.reason});
          if (state.status === 'approved') onApplied();
          return;
        }
        setVerified(proposal.proposal_id);
      } catch (err) {
        if (control.signal.aborted) return;
        setVerified('');
        setReviewError(extractApiError(err,'Cannot verify proposal. Retrying…'));
      }
      timer = setTimeout(check,3000);
    };
    check();
    return () => {control.abort();clearTimeout(timer);};
  },[proposal, visible, enabled, pending, update, onApplied]);

  const ready = !!proposal && proposal.proposal_id === verified && enabled && !pending;
  async function decide(approve: boolean) {
    if (!ready || !proposal || (approve && !canApply(proposal))) return;
    const version = generation.current;
    setPending(true);
    setError('');
    try {
      const result = approve ? await RailwayAPI.approveDispatchProposal(proposal.proposal_id)
        : await RailwayAPI.rejectDispatchProposal(proposal.proposal_id);
      if (version !== generation.current) return;
      update(result);
      if (approve) onApplied();
    } catch (err) {
      if (version === generation.current) setError(extractApiError(err,'Could not record this decision.'));
    } finally {
      if (version === generation.current) setPending(false);
    }
  }

  async function loadHistory() {
    const version = generation.current;
    setLoadingHistory(true);
    setHistoryError('');
    try {
      const proposals = await RailwayAPI.recentProposals();
      if (version === generation.current) setHistory(proposals);
    } catch (err) {
      if (version === generation.current) setHistoryError(extractApiError(err,'Could not load recent proposals.'));
    } finally {
      if (version === generation.current) setLoadingHistory(false);
    }
  }

  function reopen(item:Proposal) {
    if (pending || plan.progress !== null) return;
    plan.reset();
    setMethod(item.recommended_method);
    setVerified('');
    setError('');
    update({...item});
  }

  function compare() {
    setError('');
    setVerified('');
    plan.run(() => RailwayAPI.submitWhatIfJob(method));
  }
  return {plan, evaluation, history, loadingHistory, historyError, loadHistory, reopen, method, setMethod, compare, reset, decide, pending, ready, error, reviewError};
}
