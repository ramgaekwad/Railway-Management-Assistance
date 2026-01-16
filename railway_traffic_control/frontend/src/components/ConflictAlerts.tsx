import React from 'react';
import { Conflict } from '../types';

interface Props {
  conflicts: Conflict[];
  recommendations: any[];
}

const ConflictAlerts: React.FC<Props> = ({ conflicts, recommendations }) => {
  return (
    <div className="conflict-alerts">
      <h3>⚠️ Conflicts & Alerts</h3>
      {conflicts.length === 0 ? (
        <div className="no-conflicts">
          <p>✅ No conflicts detected</p>
        </div>
      ) : (
        conflicts.map(conflict => (
          <div key={conflict.id} className="conflict-item">
            <div className="conflict-header">
              <span className="conflict-type">{conflict.type}</span>
              <span className={`severity ${conflict.severity}`}>{conflict.severity}</span>
            </div>
            <div className="conflict-description">{conflict.description}</div>
            <div className="trains-involved">
              Trains: {conflict.trains_involved.join(', ')}
            </div>
            <details className="resolution-options">
              <summary>Resolution Options</summary>
              <ul className="resolution-list">
                {conflict.resolution_options.map((option, index) => (
                  <li key={index}>{option}</li>
                ))}
              </ul>
            </details>
          </div>
        ))
      )}
    </div>
  );
};

export default ConflictAlerts;
