import React, { useState } from 'react';
import { Train, Conflict, WorldState, TimeScale, WeatherType } from '../types';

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
  onRunWhatIf?: () => void;
  onCancelWhatIf?: () => void;
  whatIfJob?: any;
  onApproveProposal?: (proposalId: string) => void;
  onRejectProposal?: (proposalId: string) => void;
  activeProposal?: any;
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
  onRunWhatIf,
  onCancelWhatIf,
  whatIfJob,
  onApproveProposal,
  onRejectProposal,
  activeProposal,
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
                  {train.status === 'arrived' ? <span>Arrived</span> : train.status !== 'running' ? (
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
                  Rule-based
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

      {/* Dispatch What-If & Human Approval */}
      {onRunWhatIf && (
        <div className="dispatch-whatif">
          <h4>⚖️ Dispatch What-If</h4>
          <button
            className="control-button primary"
            onClick={onRunWhatIf}
            disabled={!isConnected || trains.length === 0 || Boolean(whatIfJob)}
            style={{ width: '100%' }}
          >
            {whatIfJob
              ? `Optimizing (${Math.round((whatIfJob.progress || 0) * 100)}%)...`
              : 'Compare FCFS vs Priority vs CP-SAT'}
          </button>
          {whatIfJob && onCancelWhatIf && (
            <button
              className="control-button warning"
              onClick={onCancelWhatIf}
              style={{ width: '100%', marginTop: '0.35rem' }}
            >
              Cancel Optimization
            </button>
          )}
          {activeProposal && (
            <div className="proposal-card">
              <div className="proposal-meta">
                <span>
                  Status: <strong>{activeProposal.status}</strong> | Solver:{' '}
                  <strong>{activeProposal.executed_method || activeProposal.recommended_method}</strong>{' '}
                  ({activeProposal.solver_status || 'unknown'})
                </span>
                {activeProposal.comparison?.cpsat?.fallback_reason && (
                  <span className="muted-note">{activeProposal.comparison.cpsat.fallback_reason}</span>
                )}
                <span>
                  FCFS: {activeProposal.comparison?.fcfs?.metrics?.weighted_delay_seconds}s
                  {' | '}Priority: {activeProposal.comparison?.priority?.metrics?.weighted_delay_seconds}s
                  {' | '}CP-SAT: {activeProposal.comparison?.cpsat?.metrics?.weighted_delay_seconds}s
                </span>
                <span>
                  Delta vs FCFS: {activeProposal.comparison?.measured_diff_cpsat_vs_fcfs?.weighted_delay_delta_seconds}s
                  {' '}(conflicts: {activeProposal.comparison?.cpsat?.metrics?.conflicts_count})
                </span>
                {activeProposal.per_train_changes && (
                  <div className="per-train-changes">
                    {Object.entries(activeProposal.per_train_changes).map(([tid, ch]: [string, any]) => (
                      <div key={tid}>
                        <small>
                          {tid}: hold {ch.hold_seconds}s
                          {ch.route_changed ? `, reroute (${ch.route_description})` : ''}
                        </small>
                      </div>
                    ))}
                  </div>
                )}
                {!activeProposal.is_executable && (
                  <span style={{ color: '#dc2626', fontWeight: 600 }}>
                    Not executable ({(activeProposal.comparison?.[activeProposal.recommended_method]?.infeasibility_reasons || []).join('; ') || 'infeasible or stale'})
                  </span>
                )}
              </div>
              {activeProposal.status === 'pending_approval' && onApproveProposal && onRejectProposal && (
                <div className="proposal-actions">
                  <button
                    className="btn-small btn-success"
                    disabled={!activeProposal.is_executable}
                    onClick={() => onApproveProposal(activeProposal.proposal_id)}
                  >
                    Approve
                  </button>
                  <button
                    className="btn-small btn-danger"
                    onClick={() => onRejectProposal(activeProposal.proposal_id)}
                  >
                    Reject
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ControlPanel;

interface WorldControlsProps {
  worldState: WorldState | null;
  onTimeScaleChange: (scale: TimeScale) => void;
  onWeatherChange: (weather: WeatherType) => void;
  onPause: () => void;
  onResume: () => void;
}

const weatherIcons: Record<WeatherType, string> = {
  clear: '☀️',
  cloudy: '⛅',
  rain: '🌧️',
  heavy_rain: '⛈️',
  fog: '🌫️',
  dense_fog: '🌁',
  snow: '❄️',
  heavy_snow: '🌨️',
  storm: '⚡',
};

const timeScaleLabels: Record<TimeScale, string> = {
  PAUSED: '⏸ Paused',
  NORMAL: '▶ 1x',
  FAST: '⏩ 4x',
  FASTER: '⏩⏩ 16x',
  ULTRA: '🚀 64x',
};

export const WorldControls: React.FC<WorldControlsProps> = ({
  worldState,
  onTimeScaleChange,
  onWeatherChange,
  onPause,
  onResume,
}) => {
  const [showWeatherMenu, setShowWeatherMenu] = useState(false);

  if (!worldState) {
    return (
      <div className="world-controls loading">
        <div className="loading-spinner" />
        <span>Connecting to simulation...</span>
      </div>
    );
  }

  const { clock, weather, statistics } = worldState;
  const currentTime = new Date(clock.current_time);

  const formatTime = (date: Date) => {
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  };

  const formatDate = (date: Date) => {
    return date.toLocaleDateString('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
    });
  };

  const togglePause = () => {
    if (clock.is_paused) {
      onResume();
    } else {
      onPause();
    }
  };

  return (
    <div className="world-controls">
      <div className="world-time-display">
        <div className="time-main">
          <span className="time-icon">{clock.is_daytime ? '🌞' : '🌙'}</span>
          <span className="time-value">{formatTime(currentTime)}</span>
        </div>
        <div className="time-date">{formatDate(currentTime)}</div>
        {clock.is_rush_hour && <div className="rush-hour-badge">🚦 Rush Hour</div>}
      </div>

      <div className="time-scale-controls">
        <button
          className={`time-btn pause-btn ${clock.is_paused ? 'active' : ''}`}
          onClick={togglePause}
          title={clock.is_paused ? 'Resume' : 'Pause'}
        >
          {clock.is_paused ? '▶' : '⏸'}
        </button>
        {(['NORMAL', 'FAST', 'FASTER', 'ULTRA'] as TimeScale[]).map((scale) => (
          <button
            key={scale}
            className={`time-btn ${clock.time_scale === scale && !clock.is_paused ? 'active' : ''}`}
            onClick={() => onTimeScaleChange(scale)}
            disabled={clock.is_paused}
          >
            {timeScaleLabels[scale].split(' ')[1]}
          </button>
        ))}
      </div>

      <div className="weather-display" onClick={() => setShowWeatherMenu(!showWeatherMenu)}>
        <div className="weather-icon">{weatherIcons[weather.weather as WeatherType]}</div>
        <div className="weather-details">
          <div className="weather-temp">{Math.round(weather.temperature)}°C</div>
          <div className="weather-condition">{weather.weather.replace('_', ' ')}</div>
        </div>
        <div className="weather-effects">
          <span className="effect-badge" title="Speed Restriction">
            🚄 {Math.round(weather.speed_restriction * 100)}%
          </span>
          <span className="effect-badge" title="Adhesion Factor">
            🛤️ {Math.round(weather.adhesion * 100)}%
          </span>
        </div>

        {showWeatherMenu && (
          <div className="weather-menu">
            {Object.entries(weatherIcons).map(([type, icon]) => (
              <button
                key={type}
                className={`weather-option ${weather.weather === type ? 'active' : ''}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onWeatherChange(type as WeatherType);
                  setShowWeatherMenu(false);
                }}
              >
                <span>{icon}</span>
                <span>{type.replace('_', ' ')}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="world-stats">
        <div className="stat-item">
          <span className="stat-icon">👥</span>
          <span className="stat-value">{statistics.passengers_transported.toLocaleString()}</span>
          <span className="stat-label">Passengers</span>
        </div>
        <div className="stat-item">
          <span className="stat-icon">⚡</span>
          <span className="stat-value">{Math.round(statistics.energy_consumed_kwh)} kWh</span>
          <span className="stat-label">Energy</span>
        </div>
        <div className="stat-item">
          <span className="stat-icon">⏱️</span>
          <span className="stat-value">{Math.round(statistics.total_delays_minutes)} min</span>
          <span className="stat-label">Delays</span>
        </div>
      </div>
    </div>
  );
};
