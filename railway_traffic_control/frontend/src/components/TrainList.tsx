import React from 'react';
import { Train, Conflict } from '../types';

interface Props {
  trains: Train[];
  selectedTrain: string | null;
  onTrainSelect: (trainId: string) => void;
  onSpeedChange: (trainId: string, speed: number) => void;
}

const TrainList: React.FC<Props> = ({ trains, selectedTrain, onTrainSelect, onSpeedChange }) => {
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
        {trains.map(train => {
          const isArrived = train.status === 'arrived';
          return (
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
                    disabled={isArrived}
                    onChange={(e) => onSpeedChange(train.id, parseFloat(e.target.value))}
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
                  disabled={isArrived}
                  onClick={(e) => { e.stopPropagation(); onSpeedChange(train.id, 0); }}
                >
                  ⏹ Stop
                </button>
                <button 
                  className="action-btn go"
                  disabled={isArrived}
                  onClick={(e) => { e.stopPropagation(); onSpeedChange(train.id, train.max_speed * 0.8); }}
                >
                  ▶ Go
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default TrainList;

interface ConflictAlertsProps {
  conflicts: Conflict[];
  recommendations: any[];
}

export const ConflictAlerts: React.FC<ConflictAlertsProps> = ({ conflicts }) => {
  return (
    <div className="conflict-alerts">
      <h3>
        ⚠️ Alerts
        {conflicts.length > 0 && (
          <span style={{
            marginLeft: '8px',
            background: '#fee2e2',
            color: '#dc2626',
            padding: '2px 8px',
            borderRadius: '100px',
            fontSize: '0.75rem',
            fontWeight: 600
          }}>
            {conflicts.length}
          </span>
        )}
      </h3>
      <div className="conflict-alerts-content">
        {conflicts.length === 0 ? (
          <div className="no-conflicts">
            <p>All systems operational</p>
            <small style={{ color: '#6b7280' }}>No conflicts detected</small>
          </div>
        ) : (
          conflicts.map(conflict => (
            <div key={conflict.id} className="conflict-item">
              <div className="conflict-header">
                <span className="conflict-type">{conflict.type.replace('_', ' ')}</span>
                <span className={`severity ${conflict.severity}`}>{conflict.severity}</span>
              </div>
              <div className="conflict-description">{conflict.description}</div>
              <div className="trains-involved">
                <strong>Affected:</strong> {conflict.trains_involved.join(', ')}
              </div>
              {conflict.resolution_options && conflict.resolution_options.length > 0 && (
                <details className="resolution-options">
                  <summary>View Solutions</summary>
                  <ul className="resolution-list">
                    {conflict.resolution_options.map((option, index) => (
                      <li key={index}>{option}</li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};
