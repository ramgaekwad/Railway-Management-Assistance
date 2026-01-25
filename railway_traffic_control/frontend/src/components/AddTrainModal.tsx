import React, { useState } from 'react';
import { Station } from '../types';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onAdd: (trainData: any) => void;
  stations: Station[];
}

const AddTrainModal: React.FC<Props> = ({ isOpen, onClose, onAdd, stations }) => {
  const [formData, setFormData] = useState({
    train_number: '',
    name: '',
    start_station_id: '',
    end_station_id: '',
    max_speed: '120',
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    const trainData = {
      id: `TRAIN_${formData.train_number}`,
      train_number: formData.train_number,
      name: formData.name || `Train ${formData.train_number}`,
      start_station_id: formData.start_station_id,
      end_station_id: formData.end_station_id,
      max_speed: parseFloat(formData.max_speed),
      status: 'stopped'
    };
    
    onAdd(trainData);
    
    // Reset form
    setFormData({
      train_number: '',
      name: '',
      start_station_id: '',
      end_station_id: '',
      max_speed: '120',
    });
    
    onClose();
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
  };

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>🚂 Add New Train</h2>
          <button className="close-button" onClick={onClose}>✕</button>
        </div>
        
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="train_number">Train Number *</label>
            <input
              type="text"
              id="train_number"
              name="train_number"
              value={formData.train_number}
              onChange={handleChange}
              placeholder="e.g., 12345"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="name">Train Name</label>
            <input
              type="text"
              id="name"
              name="name"
              value={formData.name}
              onChange={handleChange}
              placeholder="e.g., Express Special"
            />
          </div>

          <div className="form-group">
            <label htmlFor="start_station_id">Start Station *</label>
            <select
              id="start_station_id"
              name="start_station_id"
              value={formData.start_station_id}
              onChange={handleChange}
              required
            >
              <option value="">Select Start Station</option>
              {stations.map(station => (
                <option key={station.id} value={station.id}>
                  {station.name} ({station.code})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="end_station_id">Destination Station *</label>
            <select
              id="end_station_id"
              name="end_station_id"
              value={formData.end_station_id}
              onChange={handleChange}
              required
            >
              <option value="">Select Destination</option>
              {stations.map(station => (
                <option 
                  key={station.id} 
                  value={station.id}
                  disabled={station.id === formData.start_station_id}
                >
                  {station.name} ({station.code})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="max_speed">Maximum Speed (km/h) *</label>
            <input
              type="number"
              id="max_speed"
              name="max_speed"
              value={formData.max_speed}
              onChange={handleChange}
              min="40"
              max="200"
              step="10"
              required
            />
          </div>

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary">
              Add Train
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AddTrainModal;
