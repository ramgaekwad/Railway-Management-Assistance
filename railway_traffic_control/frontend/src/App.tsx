import React, { useState, useEffect, useCallback, useRef } from 'react';
import './App.css';
import './workspace.css';
import './theme.css';
import './journey.css';
import TrackVisualization from './components/TrackVisualization';
import OperationsInsights from './components/OperationsInsights';
import TrainList, { ConflictAlerts } from './components/TrainList';
import { WorldControls } from './components/ControlPanel';
import Dispatch from './components/Dispatch';
import { useDispatch } from './services/useDispatch';
import type { Advisory } from './services/dispatch';
import AddTrainModal, { type EditJourney } from './components/AddTrainModal';
import { TrainDraft, Train, Infrastructure, Conflict, WorldState, TimeScale, WeatherType } from './types';
import { RailwayAPI, SOCKET_URL, extractApiError } from './services/api';

import { mergeInfrastructure, type LiveStatus } from './services/connection';

const views = { diagram: 'Network', trains: 'Trains', dispatch: 'Dispatch', infra: 'Infrastructure', replay: 'Replay' };

const icons = {
  diagram: 'M5 8v8m14-8v8M8 5h8M8 19h8M2 2h6v6H2zM16 2h6v6h-6zM2 16h6v6H2zM16 16h6v6h-6z',
  trains: 'M5 16V5Q5 2 12 2t7 3v11q0 2-2 2H7q-2 0-2-2ZM5 11h14M12 3v8M8 15h1m6 0h1M8 18l-3 4m11-4 3 4',
  dispatch: 'M3 6h14m-4-4 4 4-4 4m8 8H7m4-4-4 4 4 4',
  infra: 'M4 4h16M4 12h16M4 20h16M8 2v4m8 4v4m-6 4v4',
  replay: 'M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v6l4 2',
};

const App: React.FC = () => {
  const [dark, setDark] = useState(() => {
    try { return localStorage.getItem('railway-theme') === 'dark'; }
    catch { return false; }
  });
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    try { localStorage.setItem('railway-theme', dark ? 'dark' : 'light'); }
    catch { /* A private browser may disable persistent storage. */ }
  }, [dark]);
  const [infrastructure, setInfrastructure] = useState<Infrastructure | null>(null);
  const [trains, setTrains] = useState<Train[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [recommendations, setRecommendations] = useState<Advisory[]>([]);
  const [worldState, setWorldState] = useState<WorldState | null>(null);
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [planner, setPlanner] = useState<EditJourney | 'new' | null>(null);
  const [scheduleVersion, setScheduleVersion] = useState(0);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [centerTab, setCenterTab] = useState<keyof typeof views>('diagram');

  const [syncError, setSyncError] = useState<string | null>(null);
  const pending = useRef<AbortController | null>(null);
  const latestStatus = useRef<LiveStatus | null>(null);

  const enabled = isConnected && !syncError;
  const applied = useCallback(() => setScheduleVersion(version => version + 1), []);
  const dispatch = useDispatch(centerTab === 'dispatch', enabled, applied);
  const resetDispatch = dispatch.reset;

  const loadInitialData = useCallback(async () => {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const { signal } = controller;
    const before = latestStatus.current;
    setSyncError(null);
    try {
      const [infra, fleet, alerts, advice, world] = await Promise.all([
        RailwayAPI.getInfrastructure(signal),
        RailwayAPI.getTrains(signal),
        RailwayAPI.getConflicts(signal),
        RailwayAPI.getRecommendations(signal),
        RailwayAPI.getWorldState(signal),
      ]);
      if (signal.aborted) return;
      // A full stream update may arrive while the HTTP requests are in flight.
      const live = latestStatus.current !== before ? latestStatus.current : null;
      setInfrastructure(mergeInfrastructure(infra, live));
      if (!live) {
        setTrains(fleet);
        setConflicts(alerts);
        setRecommendations(advice);
        setWorldState(world);
      }
    } catch (error) {
      if (signal.aborted) return;
      controller.abort();
      setSyncError(extractApiError(error, 'Unable to load simulator data.'));
    }
  }, []);

  useEffect(() => {
    let reconnecting = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let watchdog: ReturnType<typeof setTimeout> | undefined;
    let disposed = false;
    let ws: WebSocket;
    const connect = () => {
      ws = new WebSocket(SOCKET_URL);

      ws.onopen = () => {
        watchdog = setTimeout(() => ws.close(), 10000);
        if (reconnecting) loadInitialData();
      };

      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);

        if (data.type === 'status_update') {
          clearTimeout(watchdog);
          watchdog = setTimeout(() => ws.close(), 10000);
          latestStatus.current = data;
          setIsConnected(true);
          setTrains(data.trains);
          setConflicts(data.conflicts);
          if (data.recommendations) setRecommendations(data.recommendations);
          if (data.world) setWorldState(data.world);

          setInfrastructure(prev => prev && mergeInfrastructure(prev, data));
        } else if (data.type === 'train_position_update') {
          setTrains(prev => prev.map(train =>
            train.id === data.train_id
              ? { ...train, ...data.position }
              : train
          ));
        } else if (data.type === 'schedule_changed') {
          setScheduleVersion(version => version + 1);
        } else if (data.type === 'infrastructure_changed') {
          loadInitialData();
        } else if (data.type === 'simulation_reset') {
          setPlanner(null);
          setScheduleVersion(version => version + 1);
          resetDispatch();
          setSelectedTrain(null);
          loadInitialData();
        }
      };

      ws.onclose = () => {
        clearTimeout(watchdog);
        reconnecting = true;
        setIsConnected(false);
        if (!disposed) retry = setTimeout(connect, 3000);
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
      };
    };
    // Defer startup past the development StrictMode setup/cleanup cycle.
    const start = setTimeout(() => {
      loadInitialData();
      connect();
    }, 0);
    return () => {
      disposed = true;
      clearTimeout(watchdog);
      clearTimeout(start);
      clearTimeout(retry);
      pending.current?.abort();
      if (!ws) return;
      ws.onopen = null;
      ws.onmessage = null;
      ws.onclose = null;
      ws.onerror = null;
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      }
    };
  }, [loadInitialData, resetDispatch]);

  useEffect(() => {
    if (selectedTrain && !trains.some(t => t.id === selectedTrain)) setSelectedTrain(null);
  }, [trains, selectedTrain]);

  const handleTrainSelect = (trainId: string) => {
    setSelectedTrain(selectedTrain === trainId ? null : trainId);
  };

  const handleSpeedChange = async (trainId: string, speed: number) => {
    try {
      await RailwayAPI.updateTrainSpeed(trainId, speed);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to update train speed.'));
    }
  };

  const saveJourney = async (draft: TrainDraft) => {
    if (planner === 'new') {
      const {train} = await RailwayAPI.addTrain(draft);
      // Keep the new selection valid while the first full fleet refresh is pending.
      setTrains(fleet => fleet.some(t => t.id === train.id) ? fleet : [...fleet,train]);
    } else {
      await RailwayAPI.updateSchedule(draft.id, draft);
    }
    setSelectedTrain(draft.id);
    setCenterTab('trains');
    setScheduleVersion(version => version + 1);
    setErrorBanner(null);
    await loadInitialData();
  };

  const handleStartAllTrains = async () => {
    try {
      await RailwayAPI.startAllTrains();
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to start all trains.'));
    }
  };

  const handleStopAllTrains = async () => {
    try {
      await RailwayAPI.stopAllTrains();
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to stop all trains.'));
    }
  };

  const handleEmergencyStop = async () => {
    if (window.confirm('EMERGENCY STOP: This will immediately stop all trains. Continue?')) {
      try {
        await RailwayAPI.emergencyStop();
        setErrorBanner(null);
      } catch (error) {
        setErrorBanner(extractApiError(error, 'Failed to activate emergency stop.'));
      }
    }
  };

  const handleResetSimulation = async () => {
    if (window.confirm('Reset simulation? This will clear all trains and restart from initial state.')) {
      try {
        await RailwayAPI.resetSimulation();
        resetDispatch();
        setSelectedTrain(null);
        await loadInitialData();
      } catch (error) {
        setErrorBanner(extractApiError(error, 'Failed to reset simulation.'));
      }
    }
  };

  const handleStartTrain = async (trainId: string) => {
    try {
      await RailwayAPI.startTrain(trainId);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, `Failed to start train ${trainId}.`));
    }
  };

  const handleStopTrain = async (trainId: string) => {
    try {
      await RailwayAPI.stopTrain(trainId);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, `Failed to stop train ${trainId}.`));
    }
  };

  const handleDeleteTrain = async (trainId: string) => {
    try {
      await RailwayAPI.deleteTrain(trainId);
      if (selectedTrain === trainId) setSelectedTrain(null);
      setErrorBanner(null);
      await loadInitialData();
    } catch (error) {
      setErrorBanner(extractApiError(error, `Failed to delete train ${trainId}.`));
    }
  };

  const handleTimeScaleChange = async (scale: TimeScale) => {
    try {
      await RailwayAPI.setTimeScale(scale);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to set time scale.'));
    }
  };

  const handlePauseSimulation = async () => {
    try {
      await RailwayAPI.pauseSimulation();
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to pause simulation.'));
    }
  };

  const handleResumeSimulation = async () => {
    try {
      await RailwayAPI.resumeSimulation();
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to resume simulation.'));
    }
  };

  const handleWeatherChange = async (weather: WeatherType) => {
    try {
      await RailwayAPI.setWeather(weather);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to set weather.'));
    }
  };

  const retryNotice = syncError && (
    <div className="sync-error" role="alert">
      <div>
        <strong>{infrastructure ? 'Simulator data may be outdated' : 'Could not load the simulator'}</strong>
        <p>{syncError}</p>
      </div>
      <button className="btn-primary" onClick={loadInitialData}>Retry</button>
    </div>
  );

  if (!infrastructure) {
    return (
      <div className="app loading">
        {retryNotice || <div className="startup-status" role="status">Loading simulator...</div>}
      </div>
    );
  }

  const stats = worldState?.statistics;
  const roster = <TrainList trains={trains} infrastructure={infrastructure} enabled={enabled}
    selectedTrain={selectedTrain} onTrainSelect={handleTrainSelect} onSpeedChange={handleSpeedChange}
    simulationTime={worldState?.clock.current_time} edit={setPlanner} scheduleVersion={scheduleVersion} start={handleStartTrain} stop={handleStopTrain} remove={handleDeleteTrain} />;
  const alerts = <ConflictAlerts conflicts={conflicts} />;
  const replay = centerTab === 'replay';

  return (
    <div className="app">
      <header className="mast">
        <h1><svg viewBox="0 0 36 36" width="36" aria-hidden="true">
          <rect width="36" height="36" rx="10" fill="#55e0bf"/>
          <path d="M12 28l4-20m8 20L20 8M9 25h18M11 18h14M13 12h10" stroke="#10263e" strokeWidth="2.5"/>
        </svg>Railway Control</h1>
        <fieldset disabled={!enabled || replay}>
          <WorldControls worldState={worldState} onTimeScaleChange={handleTimeScaleChange}
            onWeatherChange={handleWeatherChange} onPause={handlePauseSimulation} onResume={handleResumeSimulation}/>
        </fieldset>
        <div className="mast-actions">
          <button aria-label="Dark mode" aria-pressed={dark} onClick={() => setDark(!dark)}>
            {dark ? '☀ Light' : '☾ Dark'}
          </button>
          <span role="status" className={enabled ? 'online' : 'offline'}>{enabled ? '● Connected' : '● Data may be stale'}</span>
        </div>
      </header>
      <nav aria-label="Workspace">
        {(Object.keys(views) as Array<keyof typeof views>).map(key =>
          <button key={key} aria-current={key === centerTab ? 'page' : undefined} onClick={() => setCenterTab(key)}>
            <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={icons[key]}/></svg>
            {views[key]}{key === 'dispatch' && conflicts.length > 0 && <b> {conflicts.length}</b>}
          </button>)}
      </nav>
      {retryNotice}
      {errorBanner && <div className="error-banner" role="alert">{errorBanner}
        <button onClick={() => setErrorBanner(null)} aria-label="Dismiss error">×</button>
      </div>}
      <main className="workspace">
        <div className="workspace-heading">
          <div><small>{replay ? 'HISTORICAL · READ ONLY' : 'SIMULATION'}</small>
            <h2>{centerTab === 'diagram' ? 'Network overview' : views[centerTab]}</h2>
          </div>
          {!replay && <fieldset className="tools" disabled={!enabled}>
            <button onClick={handleStartAllTrains} disabled={!trains.length}>▷ Start all</button>
            <button onClick={handleStopAllTrains} disabled={!trains.length}>Stop all</button>
            <button onClick={handleResetSimulation}>Reset</button>
            <button className="danger" onClick={handleEmergencyStop}>Emergency stop</button>
            <button className="add" onClick={() => setPlanner('new')}>+ Add train</button>
          </fieldset>}
        </div>
        {!replay && <div className="metrics sheet">
          <div>On track<strong>{trains.filter(t => t.status === 'running' && t.current_track_id).length} / {trains.length}</strong></div>
          <div>Mean speed<strong>{Math.round(trains.reduce((n,t) => n+t.speed,0)/(trains.length || 1))} km/h</strong></div>
          <div>Passengers<strong>{stats?.passengers_transported.toLocaleString()}</strong></div>
          <div>Energy<strong>{Math.round(stats?.energy_consumed_kwh || 0)} kWh</strong></div>
          <div>Total delay<strong>{Math.round(stats?.total_delays_minutes || 0)} min</strong></div>
          <button className={conflicts.length ? 'danger' : ''} onClick={() => setCenterTab('dispatch')}>Conflicts<strong>{conflicts.length}</strong></button>
        </div>}
        {centerTab === 'diagram' && <div className="layout">
          <TrackVisualization infrastructure={infrastructure} trains={trains} selectedTrain={selectedTrain} onTrainSelect={handleTrainSelect}/>
          {roster}{alerts}
        </div>}
        {centerTab === 'trains' && <div className="layout fleet">{roster}{alerts}</div>}
        {centerTab === 'dispatch' && <Dispatch review={dispatch} enabled={enabled} trains={trains}
          stations={infrastructure.stations} conflicts={conflicts} advice={recommendations}
          inspect={id => { setSelectedTrain(id); setCenterTab('trains'); }}/>}
        {(centerTab === 'infra' || centerTab === 'replay') && <fieldset className="sheet" disabled={!enabled && !replay}>
          <OperationsInsights mode={centerTab} infrastructure={infrastructure}
            trains={trains} onInfrastructureUpdated={loadInitialData} onError={setErrorBanner}/>
        </fieldset>}
      </main>

      {planner && enabled && <AddTrainModal
        edit={planner === 'new' ? undefined : planner}
        onClose={() => setPlanner(null)} onSave={saveJourney}
        stations={infrastructure.stations} trains={trains}
      />}
    </div>
  );
};

export default App;
