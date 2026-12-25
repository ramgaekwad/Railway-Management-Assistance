import type { Station, Track, Train } from '../types';

type Point = [number, number];

// Keep the main corridor in distance order. Place branch stations beneath
// their connected main-line stations, reserving a separate column per label.
export function layoutNetwork(stations: Station[], tracks: Track[]) {
  const main = new Set<string>();
  const neighbors = new Map<string, string[]>();
  for (const t of tracks) {
    const a = t.start_station_id, b = t.end_station_id;
    if (t.track_type === 'main_line' || !t.track_type) {
      main.add(a);
      main.add(b);
    }
    for (const [from, to] of [[a,b],[b,a]]) {
      if (!neighbors.has(from)) neighbors.set(from, []);
      neighbors.get(from)!.push(to);
    }
  }
  const sorted = [...stations].sort((a,b) => a.position - b.position || a.id.localeCompare(b.id));
  const trunk = sorted.filter(s => !main.size || main.has(s.id));
  const points = new Map<string, Point>();
  trunk.forEach((s,i) => points.set(s.id, [94 + i*203,126]));
  let right = Math.max(94, 94 + (trunk.length-1)*203);
  let lastBranch = -109;
  for (const s of sorted) {
    if (points.has(s.id)) continue;
    const xs = (neighbors.get(s.id) || []).flatMap(id => {
      const point = points.get(id);
      return point ? [point[0]] : [];
    });
    const center = xs.length ? xs.reduce((sum,x) => sum+x,0)/xs.length : 94;
    lastBranch = Math.max(lastBranch+203,center);
    points.set(s.id, [lastBranch,324]);
    right = Math.max(right,lastBranch);
  }
  return { points, width: Math.max(500,right+94), height: trunk.length === sorted.length ? 285 : 420 };
}

export function trainPoint(t: Train, track: Track | undefined, points: Map<string, Point>): Point | undefined {
  if (t.current_station_id && points.has(t.current_station_id)) return points.get(t.current_station_id);
  if (!track) return;
  const a = points.get(track.start_station_id), b = points.get(track.end_station_id);
  if (!a || !b) return;
  const p = Math.max(0, Math.min(1, t.progress_on_track));
  return [a[0]+(b[0]-a[0])*p, a[1]+(b[1]-a[1])*p];
}

export function activeSegment(train: Train | undefined, tracks: Track[]) {
  if (!train) return;
  if (train.current_track_id) return tracks.find(t => t.id === train.current_track_id);
  const connections = tracks.filter(t =>
    (t.start_station_id === train.current_station_id && t.end_station_id === train.next_station_id) ||
    (t.end_station_id === train.current_station_id && t.start_station_id === train.next_station_id));
  // Parallel lines need a confirmed track assignment.
  return connections.length === 1 ? connections[0] : undefined;
}
