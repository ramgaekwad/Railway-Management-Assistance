import React, { useState, useEffect, useCallback, useRef } from 'react';
import './App.css';
import TrackVisualization from './components/TrackVisualization';
import OperationsInsights from './components/OperationsInsights';
import TrainList from './components/TrainList';
import ConflictAlerts from './components/ConflictAlerts';
import ControlPanel from './components/ControlPanel';
import AddTrainModal from './components/AddTrainModal';
import WorldControls from './components/WorldControls';
import { Train, Infrastructure, Conflict, WorldState, TimeScale, WeatherType } from './types';
import { RailwayAPI, extractApiError } from './services/api';

const App: React.FC = () => {
  const [infrastructure, setInfrastructure] = useState<Infrastructure | null>(null);
  const [trains, setTrains] = useState<Train[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [worldState, setWorldState] = useState<WorldState | null>(null);
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [isAddTrainModalOpen, setIsAddTrainModalOpen] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [activeProposal, setActiveProposal] = useState<any | null>(null);
  const [whatIfJob, setWhatIfJob] = useState<any | null>(null);
  const [centerTab, setCenterTab] = useState<'diagram' | 'replay' | 'infra'>('diagram');
  const whatIfAbortRef = useRef<AbortController | null>(null);

  const loadInitialData = useCallback(async () => {
    try {
      const [infraData, trainsData, conflictsData, recsData, worldData] = await Promise.all([
        RailwayAPI.getInfrastructure(),
        RailwayAPI.getTrains(),
        RailwayAPI.getConflicts(),
        RailwayAPI.getRecommendations(),
        RailwayAPI.getWorldState(),
      ]);

      setInfrastructure(infraData);
      setTrains(trainsData);
      setConflicts(conflictsData);
      setRecommendations(recsData);
      setWorldState(worldData);
      setErrorBanner(null);
    } catch (error) {
      console.error('Failed to load initial data:', error);
      setErrorBanner(extractApiError(error, 'Failed to load simulator state from server.'));
    }
  }, []);

  useEffect(() => {
    loadInitialData();
    let retry: ReturnType<typeof setTimeout> | undefined;
    let disposed = false;
    let ws: WebSocket;
    const connect = () => {
      ws = new WebSocket('ws://localhost:8000/ws');

      ws.onopen = () => {
        setIsConnected(true);
        loadInitialData();
      };

      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);

        if (data.type === 'status_update') {
          setTrains(data.trains);
          setConflicts(data.conflicts);
          if (data.recommendations) setRecommendations(data.recommendations);
          if (data.world) setWorldState(data.world);

          if (data.block_sections) {
            setInfrastructure(prev => {
              if (!prev) return prev;
              const updatedBlockSections = Object.values(data.block_sections) as typeof prev.block_sections;
              const updatedTracks = prev.tracks.map(track => ({
                ...track,
                signals: track.signals?.map((signal: any) => {
                  const liveSignal = data.signals?.[signal.id];
                  return liveSignal ? { ...signal, ...liveSignal } : signal;
                }) || []
              }));
              return {
                ...prev,
                tracks: updatedTracks,
                block_sections: updatedBlockSections
              };
            });
          }
        } else if (data.type === 'train_position_update') {
          setTrains(prev => prev.map(train =>
            train.id === data.train_id
              ? { ...train, ...data.position }
              : train
          ));
        } else if (data.type === 'simulation_reset') {
          setActiveProposal(null);
          loadInitialData();
        }
      };

      ws.onclose = () => {
        setIsConnected(false);
        if (!disposed) retry = setTimeout(connect, 3000);
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
      };
    };
    connect();
    return () => {
      disposed = true;
      clearTimeout(retry);
      ws.onopen = null;
      ws.onmessage = null;
      ws.onclose = null;
      ws.onerror = null;
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      }
    };
  }, [loadInitialData]);

  const handleTrainSelect = (trainId: string) => {
    setSelectedTrain(selectedTrain === trainId ? null : trainId);
  };

  const handlePositionUpdate = async (trainId: string, stationId: string, progress: number) => {
    try {
      await RailwayAPI.updateTrainPosition(trainId, {
        current_station: stationId,
        progress
      });
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to update train position.'));
    }
  };

  const handleSpeedChange = async (trainId: string, speed: number) => {
    try {
      await RailwayAPI.updateTrainSpeed(trainId, speed);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to update train speed.'));
    }
  };

  const handleAddTrain = async (trainData: any) => {
    await RailwayAPI.addTrain(trainData);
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
        whatIfAbortRef.current?.abort();
        setWhatIfJob(null);
        await RailwayAPI.resetSimulation();
        setActiveProposal(null);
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

  const handleRunWhatIf = async () => {
    whatIfAbortRef.current?.abort();
    const abortCtrl = new AbortController();
    whatIfAbortRef.current = abortCtrl;
    try {
      const submitted = await RailwayAPI.submitWhatIfJob('cpsat');
      setWhatIfJob(submitted);
      let job = submitted;
      while (!abortCtrl.signal.aborted && (job.status === 'queued' || job.status === 'running')) {
        await new Promise((resolve) => setTimeout(resolve, 150));
        if (abortCtrl.signal.aborted) return;
        job = await RailwayAPI.getOptimizationJob(submitted.job_id, abortCtrl.signal);
        setWhatIfJob(job);
      }
      if (abortCtrl.signal.aborted) return;
      if (job.status === 'completed' && (job.proposal || job.result)) {
        setActiveProposal(job.proposal || job.result);
        setErrorBanner(null);
      } else if (job.status !== 'cancelled' && job.status !== 'obsolete') {
        setErrorBanner(job.error || `Optimization job ended with status: ${job.status}`);
      }
    } catch (error) {
      if (abortCtrl.signal.aborted) return;
      setErrorBanner(extractApiError(error, 'Failed to run dispatch comparison.'));
    } finally {
      if (!abortCtrl.signal.aborted) {
        setWhatIfJob(null);
      }
    }
  };

  const handleCancelWhatIf = async () => {
    if (!whatIfJob?.job_id) return;
    whatIfAbortRef.current?.abort();
    try {
      await RailwayAPI.cancelOptimizationJob(whatIfJob.job_id);
    } catch {
      // ignore cancellation race
    } finally {
      setWhatIfJob(null);
    }
  };

  const handleApproveProposal = async (proposalId: string) => {
    try {
      const updated = await RailwayAPI.approveDispatchProposal(proposalId);
      setActiveProposal(updated);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to approve dispatch proposal.'));
    }
  };

  const handleRejectProposal = async (proposalId: string) => {
    try {
      const updated = await RailwayAPI.rejectDispatchProposal(proposalId);
      setActiveProposal(updated);
      setErrorBanner(null);
    } catch (error) {
      setErrorBanner(extractApiError(error, 'Failed to reject dispatch proposal.'));
    }
  };

  if (!infrastructure) {
    return (
      <div className="app loading">
        <div className="loading-spinner">Loading Railway Control System...</div>
      </div>
    );
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>🚂 Railway Traffic Control System</h1>
        <WorldControls
          worldState={worldState}
          onTimeScaleChange={handleTimeScaleChange}
          onWeatherChange={handleWeatherChange}
          onPause={handlePauseSimulation}
          onResume={handleResumeSimulation}
        />
        <div className="connection-status">
          <span className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`}>
            {isConnected ? '🟢 Connected' : '🔴 Disconnected'}
          </span>
        </div>
      </header>

      {errorBanner && (
        <div className="error-banner" role="alert">
          <span>⚠️ {errorBanner}</span>
          <button onClick={() => setErrorBanner(null)} aria-label="Dismiss error">✕</button>
        </div>
      )}

      <main className="app-main">
        <div className="left-panel">
          <TrainList
            trains={trains}
            selectedTrain={selectedTrain}
            onTrainSelect={handleTrainSelect}
            onSpeedChange={handleSpeedChange}
          />

          <ConflictAlerts
            conflicts={conflicts}
            recommendations={recommendations}
          />
        </div>

        <div className="center-panel">
          <div className="center-tabs">
            <button
              className={`center-tab ${centerTab === 'diagram' ? 'active' : ''}`}
              onClick={() => setCenterTab('diagram')}
            >
              🛤️ Track Diagram
            </button>
            <button
              className={`center-tab ${centerTab === 'replay' ? 'active' : ''}`}
              onClick={() => setCenterTab('replay')}
            >
              📈 Time–Distance & Events
            </button>
            <button
              className={`center-tab ${centerTab === 'infra' ? 'active' : ''}`}
              onClick={() => setCenterTab('infra')}
            >
              🛠️ Infrastructure & Benchmarks
            </button>
          </div>
          {centerTab === 'diagram' ? (
            <TrackVisualization
              infrastructure={infrastructure}
              trains={trains}
              selectedTrain={selectedTrain}
              onPositionUpdate={handlePositionUpdate}
            />
          ) : (
            <OperationsInsights
              mode={centerTab}
              infrastructure={infrastructure}
              onInfrastructureUpdated={loadInitialData}
              onError={setErrorBanner}
            />
          )}
        </div>

        <div className="right-panel">
          <ControlPanel
            trains={trains}
            conflicts={conflicts}
            recommendations={recommendations}
            onStartAll={handleStartAllTrains}
            onStopAll={handleStopAllTrains}
            onEmergencyStop={handleEmergencyStop}
            onReset={handleResetSimulation}
            onAddTrain={() => setIsAddTrainModalOpen(true)}
            onStartTrain={handleStartTrain}
            onStopTrain={handleStopTrain}
            onDeleteTrain={handleDeleteTrain}
            onRunWhatIf={handleRunWhatIf}
            onCancelWhatIf={handleCancelWhatIf}
            whatIfJob={whatIfJob}
            onApproveProposal={handleApproveProposal}
            onRejectProposal={handleRejectProposal}
            activeProposal={activeProposal}
            isConnected={isConnected}
          />
        </div>
      </main>

      <AddTrainModal
        isOpen={isAddTrainModalOpen}
        onClose={() => setIsAddTrainModalOpen(false)}
        onAdd={handleAddTrain}
        stations={infrastructure?.stations || []}
      />
    </div>
  );
};

export default App;
