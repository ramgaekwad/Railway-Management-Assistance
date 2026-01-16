import React, { useState, useEffect } from 'react';
import './App.css';
import TrackVisualization from './components/TrackVisualization';
import ControlPanel from './components/ControlPanel';
import TrainList from './components/TrainList';
import ConflictAlerts from './components/ConflictAlerts';
import { Train, Infrastructure, Conflict } from './types';
import { RailwayAPI } from './services/api';

const App: React. FC = () => {
  const [infrastructure, setInfrastructure] = useState<Infrastructure | null>(null);
  const [trains, setTrains] = useState<Train[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [isConnected, setIsConnected] = useState(false);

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
      
      if (data. type === 'status_update') {
        setTrains(data.trains);
        setConflicts(data. conflicts);
      } else if (data.type === 'train_position_update') {
        setTrains(prev => prev.map(train => 
          train.id === data.train_id 
            ? { ...train, ... data.position }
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
        current_station:  stationId, 
        progress 
      });
    } catch (error) {
      console. error('Failed to update train position:', error);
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
        <div className="connection-status">
          <span className={`status-indicator ${isConnected ?  'connected' :  'disconnected'}`}>
            {isConnected ? '🟢 Connected' :  '🔴 Disconnected'}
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
            onAction={() => loadInitialData()}
          />
        </div>
      </main>
    </div>
  );
};

export default App;