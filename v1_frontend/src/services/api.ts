import axios from 'axios';
import { Infrastructure, Train, Conflict } from '../types';

const API_BASE = 'http://localhost:8000/api';

export class RailwayAPI {
  static async getInfrastructure(): Promise<Infrastructure> {
    const response = await axios. get(`${API_BASE}/infrastructure`);
    return response.data;
  }

  static async getTrains(): Promise<Train[]> {
    const response = await axios.get(`${API_BASE}/trains`);
    return response.data;
  }

  static async getConflicts(): Promise<Conflict[]> {
    const response = await axios.get(`${API_BASE}/conflicts`);
    return response.data;
  }

  static async getRecommendations(): Promise<any[]> {
    const response = await axios.get(`${API_BASE}/recommendations`);
    return response.data;
  }

  static async updateTrainPosition(trainId: string, position: any): Promise<void> {
    await axios.post(`${API_BASE}/trains/${trainId}/update_position`, position);
  }

  static async getSchedules(): Promise<any[]> {
    const response = await axios.get(`${API_BASE}/schedules`);
    return response.data;
  }
}