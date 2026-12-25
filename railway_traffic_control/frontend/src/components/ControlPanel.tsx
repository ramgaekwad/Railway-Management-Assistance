import type { WorldState, TimeScale, WeatherType } from '../types';

interface WorldControlsProps {
  worldState: WorldState | null;
  onTimeScaleChange: (scale: TimeScale) => void;
  onWeatherChange: (weather: WeatherType) => void;
  onPause: () => void;
  onResume: () => void;
}

const scales = { NORMAL: '1×', FAST: '4×', FASTER: '16×', ULTRA: '64×' };
const weatherTypes: WeatherType[] = ['clear','cloudy','rain','heavy_rain','fog','dense_fog','snow','heavy_snow','storm'];

export function WorldControls({worldState, onPause, onResume, onTimeScaleChange, onWeatherChange}: WorldControlsProps) {
  if (!worldState) return null;
  const {clock, weather} = worldState;
  const time = new Date(clock.current_time);
  return <>
    <time title={time.toLocaleDateString()}>{time.toLocaleTimeString('en-GB')}{clock.is_rush_hour && ' · Peak'}</time>
    <div className="tempo">
      <button onClick={clock.is_paused ? onResume : onPause}>{clock.is_paused ? 'Resume' : 'Pause'}</button>
      {Object.entries(scales).map(([key, label]) =>
        <button key={key} disabled={clock.is_paused} aria-pressed={clock.time_scale === key && !clock.is_paused}
          onClick={() => onTimeScaleChange(key as TimeScale)}>{label}</button>)}
    </div>
    <select aria-label="Simulation weather" value={weather.weather}
      title={'Speed limit factor ' + Math.round(weather.speed_restriction * 100) + '% · Adhesion ' + Math.round(weather.adhesion * 100) + '%'}
      onChange={e => onWeatherChange(e.target.value as WeatherType)}>
      {weatherTypes.map(w => <option key={w} value={w}>{w.replace('_',' ')}{w === weather.weather && ' · ' + Math.round(weather.temperature) + '°C'}</option>)}
    </select>
  </>;
}
