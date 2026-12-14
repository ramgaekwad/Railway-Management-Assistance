import React, { useState } from 'react';
import { Station } from '../types';
import { extractApiError } from '../services/api';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onAdd: (trainData: any) => Promise<void>;
  stations: Station[];
}

const AddTrainModal: React.FC<Props> = ({ isOpen, onClose, onAdd, stations }) => {
  const [formData, setFormData] = useState({
    train_number: '',
    name: '',
    start_station_id: '',
    end_station_id: '',
    max_speed: '120',
    train_type: 'express',
    priority: '5',
    rolling_stock_id: '',
  });
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setSubmitting(true);

    const trainData: Record<string, any> = {
      id: `TRAIN_${formData.train_number.trim()}`,
      train_number: formData.train_number.trim(),
      name: formData.name.trim() || `Train ${formData.train_number.trim()}`,
      start_station_id: formData.start_station_id,
      end_station_id: formData.end_station_id,
      max_speed: parseFloat(formData.max_speed),
      train_type: formData.train_type,
      priority: parseInt(formData.priority, 10),
      status: 'stopped',
    };
    if (formData.rolling_stock_id) {
      trainData.rolling_stock_id = formData.rolling_stock_id;
    }

    try {
      await onAdd(trainData);
      setFormData({
        train_number: '',
        name: '',
        start_station_id: '',
        end_station_id: '',
        max_speed: '120',
        train_type: 'express',
        priority: '5',
        rolling_stock_id: '',
      });
      onClose();
    } catch (error) {
      setErrorMessage(extractApiError(error, 'Failed to add train.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setErrorMessage(null);
    setFormData({
      ...formData,
      [e.target.name]: e.target.value,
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
          {errorMessage && (
            <div className="modal-error" role="alert">
              {errorMessage}
            </div>
          )}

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
            <label htmlFor="train_type">Train Type</label>
            <select
              id="train_type"
              name="train_type"
              value={formData.train_type}
              onChange={handleChange}
            >
              <option value="express">Express</option>
              <option value="superfast">Superfast</option>
              <option value="local">Local</option>
              <option value="freight">Freight</option>
              <option value="maintenance">Maintenance</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="rolling_stock_id">Rolling Stock Profile</label>
            <select
              id="rolling_stock_id"
              name="rolling_stock_id"
              value={formData.rolling_stock_id}
              onChange={handleChange}
            >
              <option value="">Default for Train Type</option>
              <option value="HST_001">HST_001 (TGV Duplex, 320 km/h)</option>
              <option value="COM_001">COM_001 (Transilien, 140 km/h)</option>
              <option value="FRT_001">FRT_001 (BB 27000 Freight, 100 km/h)</option>
            </select>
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
              {stations.map((station) => (
                <option key={station.id} value={station.id}>
                  {station.name} ({station.station_code || station.id})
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
              {stations.map((station) => (
                <option
                  key={station.id}
                  value={station.id}
                  disabled={station.id === formData.start_station_id}
                >
                  {station.name} ({station.station_code || station.id})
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
              min="1"
              max="500"
              step="5"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="priority">Priority (1-10)</label>
            <input
              type="number"
              id="priority"
              name="priority"
              value={formData.priority}
              onChange={handleChange}
              min="1"
              max="10"
            />
          </div>

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose} disabled={submitting}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? 'Adding...' : 'Add Train'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default AddTrainModal;
