import React from 'react';
import { Train } from '../types';

interface Props {
  trains: Train[];
  selectedTrain: string | null;
  onTrainSelect: (trainId: string) => void;
}

const TrainList: React.FC<Props> = ({ trains, selectedTrain, onTrainSelect }) => {
  const handleSpeedChange = async (trainId: string, newSpeed: number) => {
    try {
      await fetch(`http://localhost:8000/api/trains/${trainId}/speed`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ speed: newSpeed })
      });
    } catch (error) {
      console.error('Failed to update speed:', error);
    }
  };

  if (trains.length === 0) {
    return (
      <div className="train-list">
        <h3>🚆 Active Trains</h3>
        <div className="train-list-content">
          <div className="no-trains">
            <p>No trains in the system</p>
            <small>Add a train to get started</small>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="train-list">
      <h3>🚆 Active Trains ({trains.length})</h3>
      <div className="train-list-content">
        {trains.map(train => (
          <div 
            key={train.id}
            className={`train-item ${selectedTrain === train.id ? 'selected' : ''} ${train.type}`}
            onClick={() => onTrainSelect(train.id)}
          >
            <div className="train-header">
              <span className="train-name">{train.name || train.train_number}</span>
              <span className={`train-type ${train.type}`}>{train.type}</span>
            </div>
            
            <div className="train-details">
              <div className="detail-row">
                <span>Priority</span>
                <span className="priority-badge">★ {train.priority}</span>
              </div>
              <div className="detail-row">
                <span>Speed</span>
                <span className="speed-value">{Math.round(train.speed)} / {train.max_speed} km/h</span>
              </div>
              
              <div className="speed-control">
                <input 
                  type="range" 
                  min="0" 
                  max={train.max_speed}
                  value={train.speed}
                  onChange={(e) => handleSpeedChange(train.id, parseFloat(e.target.value))}
                  onClick={(e) => e.stopPropagation()}
                  className="speed-slider"
                />
              </div>
            </div>
            
            <div className="train-status">
              <span className={`status-badge ${train.status}`}>
                {train.status === 'running' ? '● Running' :
                 train.status === 'stopped' ? '○ Stopped' :
                 train.status === 'emergency_stop' ? '⚠ Emergency' :
                 train.status.replace('_', ' ')}
              </span>
              {train.delay_minutes > 0 && (
                <span className="delay-badge">+{train.delay_minutes} min</span>
              )}
            </div>
            
            <div className="train-actions">
              <button 
                className="action-btn stop"
                onClick={(e) => { e.stopPropagation(); handleSpeedChange(train.id, 0); }}
              >
                ⏹ Stop
              </button>
              <button 
                className="action-btn go"
                onClick={(e) => { e.stopPropagation(); handleSpeedChange(train.id, train.max_speed * 0.8); }}
              >
                ▶ Go
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export default TrainList;
