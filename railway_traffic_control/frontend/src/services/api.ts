import axios from "axios";
import {
  Infrastructure,
  Train,
  Conflict,
  WorldState,
  TimeScale,
  WeatherType,
} from "../types";

const API_BASE = "http://localhost:8000/api";

export function extractApiError(error: any, fallback: string): string {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d: any) => d?.msg || JSON.stringify(d)).join("; ");
  }
  return error?.response?.data?.error || error?.message || fallback;
}

export class RailwayAPI {
  static async getInfrastructure(): Promise<Infrastructure> {
    const response = await axios.get(`${API_BASE}/infrastructure`);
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

  static async updateTrainPosition(
    trainId: string,
    position: any,
  ): Promise<void> {
    await axios.post(`${API_BASE}/trains/${trainId}/update_position`, position);
  }

  static async getSchedules(): Promise<any[]> {
    const response = await axios.get(`${API_BASE}/schedules`);
    return response.data;
  }

  static async addTrain(trainData: any): Promise<any> {
    const response = await axios.post(`${API_BASE}/trains/add`, trainData);
    return response.data;
  }

  static async startTrain(trainId: string): Promise<any> {
    const response = await axios.post(`${API_BASE}/trains/${trainId}/start`);
    return response.data;
  }

  static async stopTrain(trainId: string): Promise<any> {
    const response = await axios.post(`${API_BASE}/trains/${trainId}/stop`);
    return response.data;
  }

  static async deleteTrain(trainId: string): Promise<any> {
    const response = await axios.delete(`${API_BASE}/trains/${trainId}`);
    return response.data;
  }

  static async startAllTrains(): Promise<any> {
    const response = await axios.post(`${API_BASE}/simulation/start-all`);
    return response.data;
  }

  static async stopAllTrains(): Promise<any> {
    const response = await axios.post(`${API_BASE}/simulation/stop-all`);
    return response.data;
  }

  static async emergencyStop(): Promise<any> {
    const response = await axios.post(`${API_BASE}/simulation/emergency-stop`);
    return response.data;
  }

  static async resetSimulation(): Promise<any> {
    const response = await axios.post(`${API_BASE}/simulation/reset`);
    return response.data;
  }

  // ============================================
  // World Simulation API (Transport Fever 2 style)
  // ============================================

  static async getWorldState(): Promise<WorldState> {
    const response = await axios.get(`${API_BASE}/world`);
    return response.data;
  }

  static async setTimeScale(scale: TimeScale): Promise<any> {
    const response = await axios.post(`${API_BASE}/world/time-scale`, {
      scale,
    });
    return response.data;
  }

  static async pauseSimulation(): Promise<any> {
    const response = await axios.post(`${API_BASE}/world/pause`);
    return response.data;
  }

  static async resumeSimulation(): Promise<any> {
    const response = await axios.post(`${API_BASE}/world/resume`);
    return response.data;
  }

  static async setWeather(
    weather: WeatherType,
    temperature?: number,
  ): Promise<any> {
    const response = await axios.post(`${API_BASE}/world/weather`, {
      weather,
      temperature,
    });
    return response.data;
  }

  static async updateTrainSpeed(trainId: string, speed: number): Promise<any> {
    const response = await axios.post(`${API_BASE}/trains/${trainId}/speed`, {
      speed,
    });
    return response.data;
  }

  static async getRollingStock(): Promise<any> {
    const response = await axios.get(`${API_BASE}/v2/rolling-stock`);
    return response.data;
  }

  static async createWhatIfProposal(method = "cpsat", fixtureName?: string): Promise<any> {
    const response = await axios.post(`${API_BASE}/v2/dispatch/what-if`, {
      method,
      fixture_name: fixtureName || null,
    });
    return response.data;
  }

  static async submitWhatIfJob(method = "cpsat", fixtureName?: string): Promise<any> {
    const response = await axios.post(`${API_BASE}/v2/jobs/what-if`, {
      method,
      fixture_name: fixtureName || null,
    });
    return response.data;
  }

  static async submitBenchmarksJob(): Promise<any> {
    const response = await axios.post(`${API_BASE}/v2/jobs/benchmarks`);
    return response.data;
  }

  static async getOptimizationJob(jobId: string, signal?: AbortSignal): Promise<any> {
    const response = await axios.get(`${API_BASE}/v2/jobs/${jobId}`, { signal });
    return response.data;
  }

  static async cancelOptimizationJob(jobId: string): Promise<any> {
    const response = await axios.post(`${API_BASE}/v2/jobs/${jobId}/cancel`);
    return response.data;
  }

  static async approveDispatchProposal(proposalId: string): Promise<any> {
    const response = await axios.post(
      `${API_BASE}/v2/dispatch/proposals/${proposalId}/approve`
    );
    return response.data;
  }

  static async rejectDispatchProposal(proposalId: string): Promise<any> {
    const response = await axios.post(
      `${API_BASE}/v2/dispatch/proposals/${proposalId}/reject`
    );
    return response.data;
  }

  static async getDispatchBenchmarks(): Promise<any> {
    const response = await axios.get(`${API_BASE}/v2/dispatch/benchmarks`);
    return response.data;
  }

  static async getEvents(
    limit = 500,
    runId?: number,
    offset?: number,
    afterSeq?: number,
    signal?: AbortSignal
  ): Promise<any> {
    const params: Record<string, any> = { limit };
    if (runId !== undefined) params.run_id = runId;
    if (offset !== undefined) params.offset = offset;
    if (afterSeq !== undefined) params.after_seq = afterSeq;
    const response = await axios.get(`${API_BASE}/events`, { params, signal });
    return response.data;
  }

  static async getTimeDistanceReplay(runId?: number, asOfSeq?: number, signal?: AbortSignal): Promise<any> {
    const params: Record<string, any> = {};
    if (runId !== undefined) params.run_id = runId;
    if (asOfSeq !== undefined) params.as_of_seq = asOfSeq;
    const response = await axios.get(`${API_BASE}/replay/time-distance`, { params, signal });
    return response.data;
  }

  static async updateTrackInfrastructure(
    trackId: string,
    payload: { max_speed?: number; track_condition?: string; direction?: string }
  ): Promise<any> {
    const response = await axios.patch(
      `${API_BASE}/infrastructure/tracks/${trackId}`,
      payload
    );
    return response.data;
  }

  static async toggleBlockClosure(blockId: string, occupied: boolean): Promise<any> {
    const response = await axios.post(
      `${API_BASE}/v2/signaling/zone/${blockId}/occupy`,
      null,
      { params: { occupied } }
    );
    return response.data;
  }

  static async getTrainPhysics(trainId: string): Promise<any> {
    const response = await axios.get(
      `${API_BASE}/world/train/${trainId}/physics`,
    );
    return response.data;
  }
}
