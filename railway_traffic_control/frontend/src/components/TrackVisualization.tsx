import { useRef, useState } from 'react';
import { activeSegment, layoutNetwork, trainPoint } from '../services/schematic';
import type { Infrastructure, Train } from '../types';

interface Props {
  infrastructure: Infrastructure;
  trains: Train[];
  selectedTrain: string | null;
  onTrainSelect: (id: string) => void;
}

const home = { x: 0, y: 0, zoom: 1 };

export default function TrackVisualization({infrastructure, trains, selectedTrain, onTrainSelect}: Props) {
  const [view, setView] = useState(home);
  const [fitted, setFitted] = useState(false);
  const viewport = useRef<HTMLDivElement>(null);
  const drag = useRef<{x:number; y:number} | null>(null);
  const zoom = (factor: number) => setView(v => {
    const next = Math.max(1, Math.min(4, v.zoom * factor));
    return next === 1 ? home : { x: v.x * next/v.zoom, y: v.y * next/v.zoom, zoom: next };
  });
  const { stations, tracks, block_sections = [] } = infrastructure;
  const [stationId, setStationId] = useState<string | null>(null);
  const station = stations.find(s => s.id === stationId);
  const { points, width: mapWidth, height: mapHeight } = layoutNetwork(stations,tracks);
  const cx = mapWidth/2, cy = mapHeight/2;
  const pan = (dx:number, dy:number) => setView(v => ({
    ...v,
    x: Math.min(cx*(v.zoom-1), Math.max(-cx*(v.zoom-1), v.x+dx)),
    y: Math.min(cy*(v.zoom-1), Math.max(-cy*(v.zoom-1), v.y+dy)),
  }));
  const selected = trains.find(t => t.id === selectedTrain);
  const segment = activeSegment(selected, tracks);
  const byTrack = new Map(tracks.map(t => [t.id,t]));
  const markers = new Map<string, Train[]>();
  for (const t of trains) {
    const point = trainPoint(t, byTrack.get(t.current_track_id || ''), points);
    if (!point) continue;
    const key = point.join(',');
    const group = markers.get(key) || [];
    group.push(t);
    markers.set(key, group);
  }

  const labels: Array<[number, number]> = [];
  return <section className="sheet map">
    <div className="sheet-title">
      <h2>Track diagram</h2>
      <select aria-label="Inspect station" value={station?.id || ''} onChange={e => setStationId(e.target.value || null)}>
        <option value="">Inspect station</option>
        {stations.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select>
      <div className="tools">
        <button aria-label="Zoom out" disabled={view.zoom === 1} onClick={() => zoom(0.8)}>−</button>
        <button onClick={() => {
          setView(home);
          setFitted(!(fitted && view.zoom === 1));
          viewport.current?.scrollTo(0,0);
        }}>{fitted && view.zoom === 1 ? 'Actual' : 'Fit'}</button>
        <button aria-label="Zoom in" disabled={view.zoom === 4} onClick={() => zoom(1.25)}>+</button>
      </div>
    </div>
    {station && <div className="station-detail">
      <strong>{station.name} · {station.platforms.length} platforms</strong>
      <div className="platforms">
        {station.platforms.map(p => {
          const assignments = trains.filter(t => t.current_station_id === station.id && t.allocated_platform_id === p.id);
          return <div key={p.id}><b>Platform {p.platform_number || p.id}</b> · {p.length} m
            <small>{p.is_operational === false ? 'Out of service' : assignments.map(t => t.id).join(', ') || 'No train assigned'}</small>
          </div>;
        })}
      </div>
    </div>}
    {selected && <p className="segment">{selected.name} · {segment ? segment.name + ' · ' + segment.max_speed + ' km/h limit' : 'No confirmed segment'}</p>}
    <div className={fitted ? 'map-scroll fitted' : 'map-scroll'} ref={viewport} tabIndex={0}
      role="region" aria-label="Track diagram. Use arrow keys to pan while zoomed."
      onKeyDown={event => {
        if (view.zoom === 1) return;
        const directions: Record<string,[number,number]> = {
          ArrowRight: [-50,0], ArrowLeft: [50,0], ArrowUp: [0,50], ArrowDown: [0,-50],
        };
        const delta = directions[event.key];
        if (delta) {
          event.preventDefault();
          pan(...delta);
        }
      }}>
      <svg viewBox={'0 0 '+mapWidth+' '+mapHeight} aria-label="Rail network schematic" style={{cursor:view.zoom > 1 ? 'grab' : 'default',touchAction:view.zoom > 1 ? 'none' : 'auto'}}
        onPointerDown={e => {
          if (view.zoom === 1 || (e.target as Element).closest('[data-train]')) return;
          e.currentTarget.setPointerCapture(e.pointerId);
          drag.current = {x:e.clientX, y:e.clientY};
        }}
        onPointerMove={e => {
          if (!drag.current) return;
          const scale = e.currentTarget.getScreenCTM()?.a || 1;
          const dx = (e.clientX-drag.current.x)/scale, dy = (e.clientY-drag.current.y)/scale;
          drag.current = {x:e.clientX, y:e.clientY};
          pan(dx,dy);
        }}
        onPointerUp={() => { drag.current = null; }}
        onLostPointerCapture={() => { drag.current = null; }}>
        <g transform={'translate(' + (cx+view.x) + ' ' + (cy+view.y) + ') scale(' + view.zoom + ') translate(' + (-cx) + ' ' + (-cy) + ')'}>
          {tracks.map(track => {
            const a = points.get(track.start_station_id), b = points.get(track.end_station_id);
            if (!a || !b) return null;
            const dx = b[0]-a[0], dy = b[1]-a[1], width = Math.hypot(dx,dy);
            const blocks = block_sections.filter(bl => bl.track_id === track.id);
            const length = blocks.reduce((n, bl) => n+bl.length,0);
            let start = 0;
            const signals = track.signals || [];
            return <g key={track.id} transform={'translate('+a.join(' ')+') rotate('+Math.atan2(dy,dx)*180/Math.PI+')'}>
              <title>{track.name + ' · ' + track.max_speed + ' km/h'}</title>
              {track.id === segment?.id && <path d={'M0 0 H'+width} stroke="var(--highlight)" strokeWidth="21" strokeLinecap="round"/>}
              <path d={'M0 0 H'+width} stroke={track.double_line ? 'var(--rail)' : 'var(--branch)'} strokeWidth={track.double_line ? 10 : 5}/>
              {track.double_line && <path d={'M0 0 H'+width} stroke="white" strokeWidth="3"/>}
              {blocks.map(bl => {
                const x = start;
                start += length ? width*bl.length/length : width/blocks.length;
                const state = bl.is_occupied ? 'Occupied' : bl.reserved_for_train_id ? 'Reserved' : 'Clear';
                return <g key={bl.id}>
                  <title>{[bl.id,state,bl.occupying_train_id || bl.reserved_for_train_id].filter(Boolean).join(' · ')}</title>
                  <path d={'M'+x+' 0 H'+start} stroke={bl.is_occupied ? '#db591c' : bl.reserved_for_train_id ? '#8657cf' : 'transparent'}
                    strokeDasharray={state === 'Reserved' ? '8 3' : undefined} strokeWidth="12"/>
                  <path d={'M'+x+' -8 v16'} stroke="var(--ink)" strokeWidth="2"/>
                </g>;
              })}
              {signals.map((s,i) => <g key={s.id} transform={'translate('+(18+(width-36)*i/Math.max(1,signals.length-1))+' -19)'}>
                <title>{s.id + ' · ' + s.aspect + ' · ' + s.position + ' m'}</title>
                <path d="M0 0v12" stroke="var(--muted)" strokeWidth="2"/>
                <circle r="6" stroke="var(--ink)" strokeWidth="2" fill={s.aspect === 'green' ? '#40e6aa' : s.aspect === 'red' ? '#ff6767' : '#ffca57'}/>
              </g>)}
            </g>;
          })}
          {stations.map(s => {
            const [x,y] = points.get(s.id)!;
            const branch = y > 126;
            const offset = branch ? (x+226 < mapWidth ? 135 : -135) : 0;
            const name = s.name.replace(' Junction','');
            return <g key={s.id} className="station" transform={'translate('+x+' '+y+')'}
              onClick={() => setStationId(stationId === s.id ? null : s.id)}>
              <title>{s.name + ' · Inspect platforms'}</title>
              <circle r="12" fill="white" stroke={s.id === stationId ? '#0eaa87' : '#163959'} strokeWidth="5"/>
              <circle r="4" fill="#109686"/>
              <text x={offset} y={branch ? 0 : -58} fontSize="17" fontWeight="700">{name.length > 18 ? name.slice(0,16)+'…' : name}</text>
              <text x={offset} y={branch ? 20 : -37} fontSize="13" fill="var(--muted)">{s.station_code || s.id}</text>
            </g>;
          })}
          {[...markers].map(([point,group]) => {
            const t = group.find(row => row.id === selectedTrain) || group[0];
            const track = byTrack.get(t.current_track_id || '');
            const [x,y] = point.split(',').map(Number);
            const branch = tracks.find(l => l.track_type !== 'main_line' &&
              (l.start_station_id === t.current_station_id || l.end_station_id === t.current_station_id));
            const other = branch && points.get(branch.start_station_id === t.current_station_id ? branch.end_station_id : branch.start_station_id);
            const labelX = other && y === 126 ? Math.max(60-x, Math.min(mapWidth-60-x, other[0] > x ? -65 : 65)) : 0;
            let labelY = 28;
            while (labels.some(([lx,ly]) => Math.abs(lx-x-labelX) < 110 && Math.abs(ly-y-labelY) < 32)) {
              labelY += 34;
              if (labelY + y > mapHeight-35) { labelY = 28; break; }
            }
            labels.push([x + labelX, y + labelY]);
            const direction = track && t.next_station_id ? (t.next_station_id === track.start_station_id ? '← ' : '→ ') : '';
            return <g key={t.id} className="train-marker" data-train={t.id} style={{transform:'translate('+x+'px,'+y+'px)'}}
              onClick={() => onTrainSelect(selectedTrain === t.id ? group[(group.indexOf(t)+1)%group.length].id : t.id)}>
              <title>{group.map(row => row.name + ' · ' + Math.round(row.speed) + ' km/h').join(', ')}</title>
              {track && <circle r="6" fill="#1559af" stroke="white" strokeWidth="2"/>}
              <path d={'M0 8L'+labelX+' '+(labelY+7)} stroke="#1260bd" strokeWidth="2" />
              <rect x={labelX-54} y={labelY} width="108" height="30" rx="7" fill={selectedTrain === t.id ? '#007b6c' : '#1559af'} stroke="white" strokeWidth="2"/>
              <text x={labelX} y={labelY+20} fontSize="14" fontWeight="700" fill="white">{direction}{t.id.slice(0,9)}{group.length > 1 && ' +' + (group.length-1)}</text>
            </g>;
          })}
        </g>
      </svg>
    </div>
    <div className="legend"><span>━━ Main line</span><span>─ Freight / siding</span><span>▰ Occupied</span><span>┅ Reserved</span><span>○ Signal</span>{segment && <span>━ Selected segment</span>}</div>
  </section>;
}
