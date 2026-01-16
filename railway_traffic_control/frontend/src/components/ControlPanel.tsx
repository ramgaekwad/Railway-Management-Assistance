import React from 'react';
import { Train, Conflict } from '../types';

interface Props {
  trains: Train[];
  conflicts: Conflict[];
  recommendations: any[];
  onAction: () => void;
}

const ControlPanel: React.FC<Props> = ({ trains, conflicts, recommendations, onAction }) => {
  return (
    <div className="control-panel">
      <h3>🎛️ Control Panel</h3>
      
      <div className="recommendations">
        <h4>AI Recommendations</h4>
        {recommendations.map(rec => (
          <div key={rec.id} className="recommendation-item">
            <div className="recommendation-header">
              <span className="recommendation-type">{rec.type}</span>
              <span className="confidence">
                {Math.round(rec.confidence * 100)}% confidence
              </span>
            </div>
            <div className="recommendation-description">{rec.description}</div>
            <div className="expected-improvement">
              💡 {rec.expected_improvement}
            </div>
          </div>
        ))}
      </div>

      <div className="controls">
        <h4>Actions</h4>
        <button className="control-button primary" onClick={onAction}>
          🔄 Refresh Data
        </button>
        <button className="control-button success">
          ✅ Apply Recommendation
        </button>
        <button className="control-button secondary">
          📊 View Analytics
        </button>
        <button className="control-button danger">
          🚨 Emergency Stop
        </button>
      </div>

      <div className="statistics">
        <h4>Statistics</h4>
        <div className="stat-item">
          <span className="stat-label">Total Trains:</span>
          <span className="stat-value">{trains.length}</span>
        </div>
        <div className="stat-item">
          <span className="stat-label">Active Conflicts:</span>
          <span className="stat-value">{conflicts.length}</span>
        </div>
        <div className="stat-item">
          <span className="stat-label">Avg Speed:</span>
          <span className="stat-value">
            {trains.length > 0 
              ? Math.round(trains.reduce((sum, t) => sum + t.speed, 0) / trains.length)
              : 0} km/h
          </span>
        </div>
      </div>
    </div>
  );
};

export default ControlPanel;
