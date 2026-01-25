import React, { useState, useEffect } from 'react';
import { WorldState, TimeScale, WeatherType } from '../types';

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
      {/* Time Display */}
      <div className="world-time-display">
        <div className="time-main">
          <span className="time-icon">{clock.is_daytime ? '🌞' : '🌙'}</span>
          <span className="time-value">{formatTime(currentTime)}</span>
        </div>
        <div className="time-date">{formatDate(currentTime)}</div>
        {clock.is_rush_hour && <div className="rush-hour-badge">🚦 Rush Hour</div>}
      </div>

      {/* Time Scale Controls */}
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

      {/* Weather Display */}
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

      {/* Statistics */}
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

export default WorldControls;
