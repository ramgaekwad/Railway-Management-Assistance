import React, { useState, useEffect } from 'react';
import './App.css';
import TrackVisualization from './components/TrackVisualization';
import TrainList from './components/TrainList';
import ConflictAlerts from './components/ConflictAlerts';
import ControlPanel from './components/ControlPanel';
import AddTrainModal from './components/AddTrainModal';
import WorldControls from './components/WorldControls';
import { Train, Infrastructure, Conflict, WorldState, TimeScale, WeatherType } from './types';
import { RailwayAPI } from './services/api';

const App: React.FC = () => {
  const [infrastructure, setInfrastructure] = useState<Infrastructure | null>(null);
  const [trains, setTrains] = useState<Train[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [worldState, setWorldState] = useState<WorldState | null>(null);
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [isAddTrainModalOpen, setIsAddTrainModalOpen] = useState(false);

  useEffect(() => {
    loadInitialData();
    setupWebSocket();
  }, []);

  const loadInitialData = async () => {
    try {
      const [infraData, trainsData, conflictsData, recsData] = await Promise.all([
        RailwayAPI.getInfrastructure(),
        RailwayAPI.getTrains(),
        RailwayAPI.getConflicts(),
        RailwayAPI.getRecommendations()
      ]);
      
      setInfrastructure(infraData);
      setTrains(trainsData);
      setConflicts(conflictsData);
      setRecommendations(recsData);
    } catch (error) {
      console.error('Failed to load initial data:', error);
    }
  };

  const setupWebSocket = () => {
    const ws = new WebSocket('ws://localhost:8000/ws');
    
    ws.onopen = () => {
      console.log('WebSocket connected');
      setIsConnected(true);
    };
    
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'status_update') {
        setTrains(data.trains);
        setConflicts(data.conflicts);
        
        // Update world state (Transport Fever 2 style simulation)
        if (data.world) {
          setWorldState(data.world);
        }
        
        // Update infrastructure with real-time block sections and signals
        if (data.block_sections && infrastructure) {
          setInfrastructure(prev => {
            if (!prev) return prev;
            
            // Update block sections with live data
            const updatedBlockSections = Object.values(data.block_sections) as typeof prev.block_sections;
            
            // Update tracks with signal data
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
      }
    };
    
    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setIsConnected(false);
      // Attempt to reconnect after 3 seconds
      setTimeout(setupWebSocket, 3000);
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
  };

  const handleTrainSelect = (trainId: string) => {
    setSelectedTrain(selectedTrain === trainId ? null : trainId);
  };

  const handlePositionUpdate = async (trainId: string, stationId: string, progress: number) => {
    try {
      await RailwayAPI.updateTrainPosition(trainId, { 
        current_station: stationId, 
        progress 
      });
    } catch (error) {
      console.error('Failed to update train position:', error);
    }
  };

  const handleAddTrain = async (trainData: any) => {
    try {
      await RailwayAPI.addTrain(trainData);
      console.log('Train added successfully');
    } catch (error) {
      console.error('Failed to add train:', error);
      alert('Failed to add train. Please try again.');
    }
  };

  const handleStartAllTrains = async () => {
    try {
      await RailwayAPI.startAllTrains();
      console.log('All trains started');
    } catch (error) {
      console.error('Failed to start all trains:', error);
      alert('Failed to start all trains');
    }
  };

  const handleStopAllTrains = async () => {
    try {
      await RailwayAPI.stopAllTrains();
      console.log('All trains stopped');
    } catch (error) {
      console.error('Failed to stop all trains:', error);
      alert('Failed to stop all trains');
    }
  };

  const handleEmergencyStop = async () => {
    if (window.confirm('EMERGENCY STOP: This will immediately stop all trains. Continue?')) {
      try {
        await RailwayAPI.emergencyStop();
        console.log('Emergency stop activated');
      } catch (error) {
        console.error('Failed to activate emergency stop:', error);
        alert('Failed to activate emergency stop');
      }
    }
  };

  const handleResetSimulation = async () => {
    if (window.confirm('Reset simulation? This will clear all trains and restart from initial state.')) {
      try {
        await RailwayAPI.resetSimulation();
        await loadInitialData();
        console.log('Simulation reset');
      } catch (error) {
        console.error('Failed to reset simulation:', error);
        alert('Failed to reset simulation');
      }
    }
  };

  const handleStartTrain = async (trainId: string) => {
    try {
      await RailwayAPI.startTrain(trainId);
      console.log(`Train ${trainId} started`);
    } catch (error) {
      console.error(`Failed to start train ${trainId}:`, error);
    }
  };

  const handleStopTrain = async (trainId: string) => {
    try {
      await RailwayAPI.stopTrain(trainId);
      console.log(`Train ${trainId} stopped`);
    } catch (error) {
      console.error(`Failed to stop train ${trainId}:`, error);
    }
  };

  const handleDeleteTrain = async (trainId: string) => {
    try {
      await RailwayAPI.deleteTrain(trainId);
      console.log(`Train ${trainId} deleted`);
    } catch (error) {
      console.error(`Failed to delete train ${trainId}:`, error);
      alert('Failed to delete train');
    }
  };

  // World Simulation Controls (Transport Fever 2 style)
  const handleTimeScaleChange = async (scale: TimeScale) => {
    try {
      await RailwayAPI.setTimeScale(scale);
      console.log(`Time scale set to ${scale}`);
    } catch (error) {
      console.error('Failed to set time scale:', error);
    }
  };

  const handlePauseSimulation = async () => {
    try {
      await RailwayAPI.pauseSimulation();
      console.log('Simulation paused');
    } catch (error) {
      console.error('Failed to pause simulation:', error);
    }
  };

  const handleResumeSimulation = async () => {
    try {
      await RailwayAPI.resumeSimulation();
      console.log('Simulation resumed');
    } catch (error) {
      console.error('Failed to resume simulation:', error);
    }
  };

  const handleWeatherChange = async (weather: WeatherType) => {
    try {
      await RailwayAPI.setWeather(weather);
      console.log(`Weather set to ${weather}`);
    } catch (error) {
      console.error('Failed to set weather:', error);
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

      <main className="app-main">
        <div className="left-panel">
          <TrainList 
            trains={trains}
            selectedTrain={selectedTrain}
            onTrainSelect={handleTrainSelect}
          />
          
          <ConflictAlerts 
            conflicts={conflicts}
            recommendations={recommendations}
          />
        </div>

        <div className="center-panel">
          <TrackVisualization 
            infrastructure={infrastructure}
            trains={trains}
            selectedTrain={selectedTrain}
            onPositionUpdate={handlePositionUpdate}
          />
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
