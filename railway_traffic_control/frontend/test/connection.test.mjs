import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'vite';

const vite = await createServer({
  configFile: false,
  esbuild: { jsx: 'automatic' },
  server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { disabled: true },
});
after(() => vite.close());
const { endpoints, mergeInfrastructure } = await vite.ssrLoadModule('/src/services/connection.ts');

test('default addresses match the local launcher', () => {
  assert.deepEqual(endpoints(), {
    api: 'http://localhost:8000/api', socket: 'ws://localhost:8000/ws',
  });
});

test('HTTPS uses a secure stream on the same port', () => {
  assert.deepEqual(endpoints('https://example.org:8443/'), {
    api: 'https://example.org:8443/api', socket: 'wss://example.org:8443/ws',
  });
  assert.throws(() => endpoints('ftp://example.org'));
});

test('live occupancy and aspects override a late snapshot without mutating it', () => {
  const infra = {
    tracks: [{ id: 'T1', signals: [{ id: 'S1', aspect: 'green', position: 7 }] }],
    block_sections: [{ id: 'B1', is_occupied: false }],
  };
  const merged = mergeInfrastructure(infra, {
    signals: { S1: { aspect: 'red' } },
    block_sections: { B1: { id: 'B1', is_occupied: true } },
  });
  assert.deepEqual(merged.tracks[0].signals[0], { id: 'S1', aspect: 'red', position: 7 });
  assert.equal(merged.block_sections[0].is_occupied, true);
  assert.equal(infra.tracks[0].signals[0].aspect, 'green');
  assert.equal(mergeInfrastructure(infra, null), infra);
  assert.equal(mergeInfrastructure(infra, {}).block_sections, infra.block_sections);
});

const { createElement } = await import('react');
const { renderToStaticMarkup } = await import('react-dom/server');
const { default: Diagram } = await vite.ssrLoadModule('/src/components/TrackVisualization.tsx');
const { default: Roster } = await vite.ssrLoadModule('/src/components/TrainList.tsx');
const infrastructure = {
  stations: [{ id: 'STA_A', name: 'New Delhi' }, { id: 'STA_B', name: 'Ghaziabad' }],
  tracks: [{ id: 'AB', start_station_id: 'STA_A', end_station_id: 'STA_B', signals: [] }],
};
const train = {
  id: 'EXP_001', name: 'Express', current_track_id: 'AB', next_station_id: 'STA_A',
  progress_on_track: 0.25, speed: 35, status: 'running', max_speed: 120,
};

test('reverse trains use physical track progress without mirroring the position', () => {
  const html = renderToStaticMarkup(createElement(Diagram, { infrastructure, trains: [train] }));
  assert.match(html, /translate\(144.75px,126px\)/);
  assert.match(html, /← EXP_001/);
});

test('the selected train exposes a single inspector with commands disabled offline', () => {
  const html = renderToStaticMarkup(createElement(Roster, {
    infrastructure, trains: [train], selectedTrain: train.id, enabled: false,
  }));
  assert.match(html, /aria-expanded="true"/);
  assert.match(html, /disabled="">Stop train/);
  assert.match(html, /disabled="">Delete/);
});

const { layoutNetwork, activeSegment, trainPoint } = await vite.ssrLoadModule('/src/services/schematic.ts');

test('arbitrary IDs and unordered stations form a distance-ordered corridor with branches', () => {
  const stations = ['west','yard','east','center'].map((id,i) => ({ id, position:[0,10,80,40][i] }));
  const tracks = [
    { id:'a', track_type:'main_line', start_station_id:'west', end_station_id:'center' },
    { id:'b', track_type:'main_line', start_station_id:'center', end_station_id:'east' },
    { id:'c', track_type:'siding', start_station_id:'east', end_station_id:'yard' },
  ];
  const { points } = layoutNetwork(stations, tracks);
  assert.ok(points.get('west')[0] < points.get('center')[0]);
  assert.ok(points.get('center')[0] < points.get('east')[0]);
  assert.ok(points.get('yard')[1] > points.get('east')[1]);
  assert.deepEqual(trainPoint({ current_station_id:'yard' }, undefined, points), points.get('yard'));
  assert.deepEqual(trainPoint({progress_on_track:1.1},tracks[0],points), points.get('center'));
});

test('segment selection respects reverse travel and ambiguous parallel tracks', () => {
  const route = {current_station_id:'STA_B', next_station_id:'STA_A'};
  const tracks = infrastructure.tracks;
  assert.equal(activeSegment(route, tracks).id, 'AB');
  const parallel = [...tracks, {...tracks[0], id:'parallel'}];
  assert.equal(activeSegment(route, parallel), undefined);
  assert.equal(activeSegment({...route,current_track_id:'parallel'},parallel).id,'parallel');
});

const { default: Timetable } = await vite.ssrLoadModule('/src/components/Timetable.tsx');

test('timetable displays platform, actual times and the date after midnight', () => {
  const stations = [{id:'A', name:'Origin', platforms:[{id:'PA',platform_number:'2'}]},
    {id:'B',name:'Terminal',platforms:[]}];
  const schedule = {scheduled_distance:25000, scheduled_duration:20, stops:[
    {station_id:'A', platform_id:'PA', planned_arrival:'2026-12-25T23:55:00', planned_departure:'2026-12-25T23:55:00',
      actual_departure:'2026-12-25T23:56:00'},
    {station_id:'B', planned_arrival:'2026-12-26T00:15:00', planned_departure:'2026-12-26T00:15:00'},
  ]};
  const html = renderToStaticMarkup(createElement(Timetable, { stations, schedule }));
  for (const expected of ['Platform 2','23:56:00','2026-12-26','00:15:00','25.0 km']) assert.ok(html.includes(expected));
});

const { canApply, bestMethods, displaySeconds } = await vite.ssrLoadModule('/src/services/dispatch.ts');
const { Comparison } = await vite.ssrLoadModule('/src/components/Dispatch.tsx');
function proposalFixture() {
  const comparison = {};
  for (const [method,delay] of Object.entries({fcfs: 76, priority: 40, custom_search: 0, cpsat: 40})) {
    comparison[method] = {
      executed_method:method, status:'feasible', is_executable:method !== 'custom_search',
      metrics:{ weighted_delay_seconds:delay, conflicts_count:0, solve_time_ms:2, max_wait_seconds:10 },
      service_timings:{T1:{}}, infeasibility_reasons:[],
    };
  }
  return {comparison, status:'pending_approval', is_executable:true, provenance:'v2',
    target:'live_state', recommended_method:'cpsat', run_id:1, created_at:'2026-12-25T10:00:00'};
}

test('dispatch ranks feasible methods only, preserves ties and labels fallback', () => {
  const proposal = proposalFixture();
  proposal.comparison.cpsat.executed_method = 'priority';
  assert.deepEqual(bestMethods(proposal), ['priority','cpsat']);
  const html = renderToStaticMarkup(createElement(Comparison,{proposal}));
  assert.ok(html.includes('Used Priority'));
  assert.ok(html.includes('36 s less'));
  assert.equal(displaySeconds(undefined), '—');
  assert.equal(displaySeconds(0), '0 s');
});

test('only executable, pending live proposals with services allow approval', () => {
  const p = proposalFixture();
  assert.equal(canApply(p),true);
  for (const change of [{status:'approved'},{status:'rejected'},{status:'stale'},
        {is_executable:false},{target:'fixture'},{provenance:'legacy'}]) {
    assert.equal(canApply({...p,...change}),false);
  }
  p.comparison.cpsat.service_timings = {};
  assert.equal(canApply(p),false);
});
