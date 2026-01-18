import React, { useRef, useEffect, useState } from 'react';
import { Infrastructure, Train } from '../types';

interface Props {
  infrastructure: Infrastructure;
  trains: Train[];
  selectedTrain: string | null;
  onPositionUpdate: (trainId: string, stationId: string, progress: number) => void;
}

const TrackVisualization: React.FC<Props> = ({
  infrastructure,
  trains,
  selectedTrain,
  onPositionUpdate
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [draggedTrain, setDraggedTrain] = useState<string | null>(null);
  const [hoveredTrain, setHoveredTrain] = useState<string | null>(null);

  useEffect(() => {
    drawVisualization();
  }, [infrastructure, trains, selectedTrain, hoveredTrain]);

  const handleCanvasClick = (event: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    // Check if clicked on a train
    const { tracks } = infrastructure;
    trains.forEach(train => {
      if (!train.current_track_id && !train.current_station_id) return;

      const track = tracks.find(t => 
        t.id === train.current_track_id || 
        t.start_station_id === train.current_station_id ||
        t.end_station_id === train.current_station_id
      );

      if (!track) return;

      const trackIndex = tracks.indexOf(track);
      const trackY = 100 + trackIndex * 80;
      
      let trainX: number;
      if (train.current_station_id) {
        const isAtStart = track.start_station_id === train.current_station_id;
        trainX = isAtStart ? 100 : 1100;
      } else {
        trainX = 100 + (1000 * train.progress_on_track);
      }

      // Check if click is within train bounds
      if (Math.abs(x - trainX) < 20 && Math.abs(y - trackY) < 15) {
        console.log('Clicked train:', train.id);
        // You can add train selection or info popup here
      }
    });
  };

  const handleMouseMove = (event: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    // Check if hovering over a train
    const { tracks } = infrastructure;
    let foundHover = false;
    
    trains.forEach(train => {
      if (!train.current_track_id && !train.current_station_id) return;

      const track = tracks.find(t => 
        t.id === train.current_track_id || 
        t.start_station_id === train.current_station_id ||
        t.end_station_id === train.current_station_id
      );

      if (!track) return;

      const trackIndex = tracks.indexOf(track);
      const trackY = 100 + trackIndex * 80;
      
      let trainX: number;
      if (train.current_station_id) {
        const isAtStart = track.start_station_id === train.current_station_id;
        trainX = isAtStart ? 100 : 1100;
      } else {
        trainX = 100 + (1000 * train.progress_on_track);
      }

      if (Math.abs(x - trainX) < 20 && Math.abs(y - trackY) < 15) {
        setHoveredTrain(train.id);
        foundHover = true;
        canvas.style.cursor = 'pointer';
      }
    });

    if (!foundHover) {
      setHoveredTrain(null);
      canvas.style.cursor = 'default';
    }
  };

  const drawVisualization = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Set canvas size
    canvas.width = 1200;
    canvas.height = 600;

    // Draw track layout
    drawTracks(ctx);
    drawStations(ctx);
    drawTrains(ctx);
  };

  const drawTracks = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;
    
    tracks.forEach((track, index) => {
      const y = 100 + index * 80;
      
      // Main track line
      ctx.strokeStyle = track.track_type === 'main_line' ? '#2c3e50' : '#7f8c8d';
      ctx.lineWidth = track.track_type === 'main_line' ? 4 : 2;
      ctx.beginPath();
      ctx.moveTo(50, y);
      ctx.lineTo(1150, y);
      ctx.stroke();

      // Track name
      ctx.fillStyle = '#34495e';
      ctx.font = '12px Arial';
      ctx.fillText(track.name, 60, y - 10);
      
      // Speed limit indicator
      ctx.fillStyle = '#e74c3c';
      ctx.font = '10px Arial';
      ctx.fillText(`${track.max_speed} km/h`, 1050, y - 10);
    });
  };

  const drawStations = (ctx: CanvasRenderingContext2D) => {
    const { stations, tracks } = infrastructure;
    
    stations.forEach(station => {
      // Find tracks connected to this station
      const connectedTracks = tracks.filter(
        track => track.start_station_id === station.id || track.end_station_id === station.id
      );

      connectedTracks.forEach((track) => {
        const trackY = 100 + tracks.indexOf(track) * 80;
        const isStartStation = track.start_station_id === station.id;
        const x = isStartStation ? 100 : 1100;

        // Station building
        ctx.fillStyle = station.is_crossing_station ? '#e67e22' : '#3498db';
        ctx.fillRect(x - 15, trackY - 25, 30, 20);
        
        // Station name
        ctx.fillStyle = '#2c3e50';
        ctx.font = '14px Arial';
        ctx.textAlign = 'center';
        ctx.fillText(station.name, x, trackY - 30);
        
        // Platform indicators
        station.platforms.forEach((platform, platformIndex) => {
          ctx.fillStyle = '#95a5a6';
          ctx.fillRect(x - 20 + platformIndex * 8, trackY - 5, 6, 10);
        });
      });
    });
  };

  const drawTrains = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;

    trains.forEach(train => {
      if (!train.current_track_id && !train.current_station_id) return;

      const track = tracks.find(t => 
        t.id === train.current_track_id || 
        t.start_station_id === train.current_station_id ||
        t.end_station_id === train.current_station_id
      );

      if (!track) return;

      const trackIndex = tracks.indexOf(track);
      const trackY = 100 + trackIndex * 80;
      
      // Calculate train position
      let x: number;
      if (train.current_station_id) {
        // Train is at a station
        const isAtStart = track.start_station_id === train.current_station_id;
        x = isAtStart ? 100 : 1100;
      } else {
        // Train is on track
        x = 100 + (1000 * train.progress_on_track);
      }

      // Train color based on type and selection
      let trainColor = '#27ae60'; // default green
      if (train.type === 'express') trainColor = '#e74c3c';
      else if (train.type === 'freight') trainColor = '#8e44ad';
      
      if (selectedTrain === train.id) {
        trainColor = '#f39c12'; // highlight selected
      }
      
      if (hoveredTrain === train.id) {
        trainColor = '#3498db'; // highlight hovered
      }

      // Train body
      ctx.fillStyle = trainColor;
      ctx.fillRect(x - 15, trackY - 15, 30, 12);
      
      // Train direction indicator
      ctx.fillStyle = '#ecf0f1';
      ctx.beginPath();
      ctx.moveTo(x + 15, trackY - 9);
      ctx.lineTo(x + 20, trackY - 9);
      ctx.lineTo(x + 18, trackY - 6);
      ctx.closePath();
      ctx.fill();

      // Train ID
      ctx.fillStyle = '#2c3e50';
      ctx.font = '10px Arial';
      ctx.textAlign = 'center';
      ctx.fillText(train.id, x, trackY + 20);
      
      // Speed indicator
      ctx.fillStyle = train.speed > 0 ? '#27ae60' : '#e74c3c';
      ctx.fillText(`${Math.round(train.speed)} km/h`, x, trackY + 32);

      // Status indicator
      if (train.delay_minutes > 0) {
        ctx.fillStyle = '#e74c3c';
        ctx.fillText(`+${train.delay_minutes}min`, x, trackY - 20);
      }
    });
  };

  return (
    <div className="track-visualization">
      <h3>🛤️ Track Layout & Live Train Positions</h3>
      <div className="visualization-controls">
        <div className="legend">
          <div className="legend-item">
            <div className="color-box express"></div>
            <span>Express Trains</span>
          </div>
          <div className="legend-item">
            <div className="color-box local"></div>
            <span>Local Trains</span>
          </div>
          <div className="legend-item">
            <div className="color-box freight"></div>
            <span>Freight Trains</span>
          </div>
          <div className="legend-item">
            <div className="color-box station"></div>
            <span>Stations</span>
          </div>
          <div className="legend-item">
            <div className="color-box junction"></div>
            <span>Junctions</span>
          </div>
        </div>
      </div>
      <canvas
        ref={canvasRef}
        className="track-canvas"
        onClick={handleCanvasClick}
        onMouseMove={handleMouseMove}
        style={{ cursor: hoveredTrain ? 'pointer' : 'default' }}
      />
      {hoveredTrain && (
        <div className="train-tooltip">
          <strong>{trains.find(t => t.id === hoveredTrain)?.name}</strong>
          <br />
          Speed: {Math.round(trains.find(t => t.id === hoveredTrain)?.speed || 0)} km/h
          <br />
          Priority: {trains.find(t => t.id === hoveredTrain)?.priority}
        </div>
      )}
      <div className="canvas-info">
        <p>Live positions update automatically via WebSocket.</p>
      </div>
    </div>
  );
};

export default TrackVisualization;
