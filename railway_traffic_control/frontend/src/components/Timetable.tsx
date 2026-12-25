import type { Station, TrainSchedule } from '../types';

function clock(iso?: string) {
  return iso ? iso.slice(11,19) : '—';
}

export default function Timetable({schedule, stations}: {schedule: TrainSchedule; stations: Station[]}) {
  const firstDay = schedule.stops[0].planned_departure.slice(0,10);
  return <section className="journey">
    <h4>Timetable · {(schedule.scheduled_distance / 1000).toFixed(1)} km · {schedule.scheduled_duration} min</h4>
    <small>Simulation time · {firstDay}</small>
    <ol>
      {schedule.stops.map((stop,i) => {
        const station = stations.find(s => s.id === stop.station_id);
        const platform = station?.platforms.find(p => p.id === stop.platform_id);
        const last = i === schedule.stops.length-1;
        const date = stop.planned_arrival.slice(0,10);
        return <li key={i}>
          <strong>{station?.name || stop.station_id}</strong>
          {platform && <span> · Platform {platform.platform_number || platform.id}</span>}
          {date !== firstDay && <small>{date}</small>}
          <small>{i > 0 && 'Arrive ' + clock(stop.planned_arrival)}
            {i > 0 && !last && ' · '}{!last && 'Depart ' + clock(stop.planned_departure)}</small>
          {!!stop.dwell_time && <small>Dwell {stop.dwell_time} s</small>}
          {(stop.actual_arrival || stop.actual_departure) && <small>
            Actual {stop.actual_arrival && 'arrival ' + clock(stop.actual_arrival)}
            {stop.actual_departure && ' departure ' + clock(stop.actual_departure)}
          </small>}
        </li>;
      })}
    </ol>
  </section>;
}
