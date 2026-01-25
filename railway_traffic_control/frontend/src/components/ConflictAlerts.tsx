import React from 'react';
import { Conflict } from '../types';

interface Props {
  conflicts: Conflict[];
  recommendations: any[];
}

const ConflictAlerts: React.FC<Props> = ({ conflicts, recommendations }) => {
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

export default ConflictAlerts;
