import React from 'react';
import { Train } from '../types';

interface Props {
  trains: Train[];
  selectedTrain: string | null;
  onTrainSelect: (trainId: string) => void;
}

const TrainList: React.FC<Props> = ({ trains, selectedTrain, onTrainSelect }) => {
  return (
    <div className="train-list">
      <h3>🚆 Active Trains</h3>
      {trains.map(train => (
        <div 
          key={train.id}
          className={`train-item ${selectedTrain === train.id ? 'selected' : ''}`}
          onClick={() => onTrainSelect(train.id)}
        >
          <div className="train-header">
            <span className="train-name">{train.name}</span>
            <span className={`train-type ${train.type}`}>{train.type}</span>
          </div>
          <div className="train-details">
            <div>Priority: {train.priority}</div>
            <div>Speed: {Math.round(train.speed)} km/h</div>
          </div>
          <div className="train-status">
            <span className={`status-badge ${train.status}`}>
              {train.status.replace('_', ' ').toUpperCase()}
            </span>
            {train.delay_minutes > 0 && (
              <span className="delay-badge">+{train.delay_minutes}min</span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
};

export default TrainList;
