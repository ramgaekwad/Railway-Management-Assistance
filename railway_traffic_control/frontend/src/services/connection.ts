import type { BlockSection, Infrastructure, Signal } from '../types';

export function endpoints(origin = 'http://localhost:8000') {
  const backend = new URL(origin);
  if (!['http:', 'https:'].includes(backend.protocol)) {
    throw new Error('VITE_BACKEND_ORIGIN must use HTTP or HTTPS');
  }
  const api = backend.origin + '/api';
  backend.protocol = backend.protocol === 'https:' ? 'wss:' : 'ws:';
  return { api, socket: backend.origin + '/ws' };
}

export interface LiveStatus {
  block_sections?: Record<string, BlockSection>;
  signals?: Record<string, Partial<Signal>>;
}

export function mergeInfrastructure(infra: Infrastructure, live: LiveStatus | null): Infrastructure {
  if (!live) return infra;
  return {
    ...infra,
    block_sections: live.block_sections ? Object.values(live.block_sections) : infra.block_sections,
    tracks: live.signals ? infra.tracks.map(track => ({
      ...track,
      signals: track.signals?.map(signal => {
        const update = live.signals?.[signal.id];
        return update ? { ...signal, ...update } : signal;
      }),
    })) : infra.tracks,
  };
}
