import React from 'react';
import { Train, Conflict } from '../types';

interface Props {
  trains: Train[];
  conflicts: Conflict[];
  recommendations: any[];
  onStartAll: () => void;
  onStopAll: () => void;
  onEmergencyStop: () => void;
  onReset: () => void;
  onAddTrain: () => void;
  onStartTrain: (trainId: string) => void;
  onStopTrain: (trainId: string) => void;
  onDeleteTrain: (trainId: string) => void;
  isConnected: boolean;
}

const ControlPanel: React.FC<Props> = ({ 
  trains, 
  conflicts, 
  recommendations, 
  onStartAll,
  onStopAll,
  onEmergencyStop,
  onReset,
  onAddTrain,
  onStartTrain,
  onStopTrain,
  onDeleteTrain,
  isConnected
}) => {
  const runningTrains = trains.filter(t => t.status === 'running').length;
  const avgSpeed = trains.length > 0 
    ? Math.round(trains.reduce((sum, t) => sum + t.speed, 0) / trains.length)
    : 0;

  return (
    <div className="control-panel">
      <h3>🎛️ Control Center</h3>
      
      {/* Connection Status */}
      <div className="connection-status">
        <span className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`}>
          {isConnected ? 'System Online' : 'Disconnected'}
        </span>
      </div>

      {/* Statistics Overview */}
      <div className="statistics">
        <h4>Overview</h4>
        <div className="stat-grid">
          <div className="stat-item">
            <div className="stat-value">{trains.length}</div>
            <div className="stat-label">Total Trains</div>
          </div>
          <div className="stat-item">
            <div className={`stat-value ${runningTrains > 0 ? 'success' : ''}`}>{runningTrains}</div>
            <div className="stat-label">Running</div>
          </div>
          <div className="stat-item">
            <div className={`stat-value ${conflicts.length > 0 ? 'danger' : 'success'}`}>
              {conflicts.length}
            </div>
            <div className="stat-label">Conflicts</div>
          </div>
          <div className="stat-item">
            <div className="stat-value">{avgSpeed}</div>
            <div className="stat-label">Avg km/h</div>
          </div>
        </div>
      </div>

      {/* Main Controls */}
      <div className="controls-section">
        <h4>System Controls</h4>
        <div className="control-buttons-grid">
          <button 
            className="control-button success" 
            onClick={onAddTrain}
            disabled={!isConnected}
          >
            + Add Train
          </button>
          <button 
            className="control-button primary" 
            onClick={onStartAll}
            disabled={!isConnected || trains.length === 0}
          >
            ▶ Start All
          </button>
          <button 
            className="control-button warning" 
            onClick={onStopAll}
            disabled={!isConnected || trains.length === 0}
          >
            ⏸ Stop All
          </button>
          <button 
            className="control-button danger" 
            onClick={onEmergencyStop}
            disabled={!isConnected}
          >
            ⚠ Emergency
          </button>
        </div>
        <button 
          className="control-button secondary" 
          onClick={onReset}
          disabled={!isConnected}
          style={{ width: '100%', marginTop: '0.75rem' }}
        >
          ↺ Reset System
        </button>
      </div>

      {/* Train List Controls */}
      <div className="train-controls-section">
        <h4>Individual Controls</h4>
        <div className="train-controls-list">
          {trains.length === 0 ? (
            <div className="no-trains">No trains in system</div>
          ) : (
            trains.map(train => (
              <div key={train.id} className="train-control-item">
                <div className="train-info">
                  <span className="train-number">{train.train_number || train.name}</span>
                  <span className={`status-badge ${train.status}`}>
                    {train.status === 'running' ? '●' : 
                     train.status === 'stopped' ? '○' : 
                     train.status === 'emergency_stop' ? '⚠' : '○'}
                  </span>
                  <span className="train-speed">{Math.round(train.speed)} km/h</span>
                </div>
                <div className="train-actions">
                  {train.status !== 'running' ? (
                    <button 
                      className="btn-small btn-success"
                      onClick={() => onStartTrain(train.id)}
                      disabled={!isConnected}
                      title="Start train"
                    >
                      ▶
                    </button>
                  ) : (
                    <button 
                      className="btn-small btn-warning"
                      onClick={() => onStopTrain(train.id)}
                      disabled={!isConnected}
                      title="Stop train"
                    >
                      ⏸
                    </button>
                  )}
                  <button 
                    className="btn-small btn-danger"
                    onClick={() => {
                      if (window.confirm(`Delete train ${train.train_number || train.name}?`)) {
                        onDeleteTrain(train.id);
                      }
                    }}
                    disabled={!isConnected}
                    title="Delete train"
                  >
                    ×
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* AI Recommendations */}
      {recommendations.length > 0 && (
        <div className="recommendations">
          <h4>💡 Recommendations</h4>
          {recommendations.slice(0, 3).map(rec => (
            <div key={rec.id} className="recommendation-item">
              <div className="recommendation-header">
                <span className="recommendation-type">{rec.type}</span>
                <span className="confidence">
                  {Math.round(rec.confidence * 100)}%
                </span>
              </div>
              <div className="recommendation-description">{rec.description}</div>
              {rec.expected_improvement && (
                <div className="expected-improvement">
                  → {rec.expected_improvement}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default ControlPanel;
