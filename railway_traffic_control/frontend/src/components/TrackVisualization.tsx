import React, { useRef, useEffect, useState } from 'react';
import { Infrastructure, Train } from '../types';

interface Props {
  infrastructure: Infrastructure;
  trains: Train[];
  selectedTrain: string | null;
  onPositionUpdate: (trainId: string, stationId: string, progress: number) => void;
}

interface BlockSectionStatus {
  id: string;
  is_occupied: boolean;
  occupying_train_id?: string;
  reserved_for_train_id?: string;
}

interface SignalStatus {
  id: string;
  aspect: string;
  position: number;
}

const TrackVisualization: React.FC<Props> = ({
  infrastructure,
  trains,
  selectedTrain,
  onPositionUpdate
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [hoveredTrain, setHoveredTrain] = useState<string | null>(null);
  const [blockSections, setBlockSections] = useState<Record<string, BlockSectionStatus>>({});
  const [signals, setSignals] = useState<Record<string, SignalStatus>>({});

  // Update block sections and signals from WebSocket data
  useEffect(() => {
    if (infrastructure.block_sections) {
      const blockMap: Record<string, BlockSectionStatus> = {};
      infrastructure.block_sections.forEach((block: any) => {
        blockMap[block.id] = {
          id: block.id,
          is_occupied: block.is_occupied,
          occupying_train_id: block.occupying_train_id,
          reserved_for_train_id: block.reserved_for_train_id
        };
      });
      setBlockSections(blockMap);
    }
  }, [infrastructure]);

  useEffect(() => {
    drawVisualization();
  }, [infrastructure, trains, selectedTrain, hoveredTrain, blockSections, signals]);

  const drawVisualization = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Set canvas size
    canvas.width = 1400;
    canvas.height = 800;

    // Draw title
    ctx.fillStyle = '#2c3e50';
    ctx.font = 'bold 20px Arial';
    ctx.fillText('Railway Track Diagram - Double Line Section', 20, 30);

    // Draw legend
    drawLegend(ctx);

    // Draw track layout with double lines
    drawDoubleTracks(ctx);
    drawStations(ctx);
    drawBlockSections(ctx);
    drawSignals(ctx);
    drawTrains(ctx);
  };

  const drawLegend = (ctx: CanvasRenderingContext2D) => {
    const legendX = 1100;
    const legendY = 50;
    
    ctx.font = '14px Arial';
    ctx.fillStyle = '#2c3e50';
    ctx.fillText('Legend:', legendX, legendY);
    
    // Signal aspects
    const signals = [
      { color: '#27ae60', text: 'Green - Clear' },
      { color: '#f39c12', text: 'Yellow - Caution' },
      { color: '#e74c3c', text: 'Red - Stop' }
    ];
    
    signals.forEach((sig, i) => {
      ctx.fillStyle = sig.color;
      ctx.fillRect(legendX, legendY + 20 + i * 25, 15, 15);
      ctx.fillStyle = '#2c3e50';
      ctx.font = '12px Arial';
      ctx.fillText(sig.text, legendX + 20, legendY + 32 + i * 25);
    });
    
    // Block section status
    ctx.fillStyle = '#3498db';
    ctx.globalAlpha = 0.2;
    ctx.fillRect(legendX, legendY + 100, 15, 15);
    ctx.globalAlpha = 1.0;
    ctx.fillStyle = '#2c3e50';
    ctx.fillText('Block Clear', legendX + 20, legendY + 112);
    
    ctx.fillStyle = '#e74c3c';
    ctx.globalAlpha = 0.3;
    ctx.fillRect(legendX, legendY + 125, 15, 15);
    ctx.globalAlpha = 1.0;
    ctx.fillStyle = '#2c3e50';
    ctx.fillText('Block Occupied', legendX + 20, legendY + 137);
  };

  const drawDoubleTracks = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;
    
    tracks.forEach((track, index) => {
      if (track.track_type === 'siding' || track.track_type === 'goods_line') {
        // Draw single line for sidings
        const y = 600 + index * 40;
        drawSingleTrack(ctx, track, y);
      } else {
        // Draw double line - UP and DOWN
        const baseY = 100 + index * 120;
        
        // UP line (top)
        drawTrackLine(ctx, track, baseY, 'UP', track.direction === 'up');
        
        // DOWN line (bottom) 
        drawTrackLine(ctx, track, baseY + 40, 'DOWN', track.direction === 'down');
        
        // Track label
        ctx.fillStyle = '#34495e';
        ctx.font = 'bold 14px Arial';
        ctx.fillText(track.name, 50, baseY + 20);
        
        // Speed limit
        ctx.fillStyle = '#e74c3c';
        ctx.font = 'bold 12px Arial';
        ctx.fillText(`${track.max_speed} km/h`, 50, baseY + 35);
      }
    });
  };

  const drawTrackLine = (ctx: CanvasRenderingContext2D, track: any, y: number, direction: string, isActive: boolean) => {
    // Main track line
    ctx.strokeStyle = isActive ? '#2c3e50' : '#95a5a6';
    ctx.lineWidth = isActive ? 4 : 2;
    ctx.beginPath();
    ctx.moveTo(200, y);
    ctx.lineTo(1050, y);
    ctx.stroke();
    
    // Rails (for double line effect)
    ctx.strokeStyle = isActive ? '#34495e' : '#bdc3c7';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(200, y - 3);
    ctx.lineTo(1050, y - 3);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(200, y + 3);
    ctx.lineTo(1050, y + 3);
    ctx.stroke();
    
    // Direction indicator
    ctx.fillStyle = isActive ? '#3498db' : '#95a5a6';
    ctx.font = '10px Arial';
    ctx.fillText(direction, 1060, y + 4);
    
    // Draw sleepers for realism
    for (let x = 200; x <= 1050; x += 30) {
      ctx.strokeStyle = '#7f8c8d';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, y - 8);
      ctx.lineTo(x, y + 8);
      ctx.stroke();
    }
  };

  const drawSingleTrack = (ctx: CanvasRenderingContext2D, track: any, y: number) => {
    ctx.strokeStyle = '#7f8c8d';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(200, y);
    ctx.lineTo(1050, y);
    ctx.stroke();
    
    ctx.fillStyle = '#7f8c8d';
    ctx.font = '11px Arial';
    ctx.fillText(track.name, 50, y + 4);
  };

  const drawStations = (ctx: CanvasRenderingContext2D) => {
    const { stations, tracks } = infrastructure;
    
    stations.forEach(station => {
      // Find main line tracks connected to this station
      const connectedMainTracks = tracks.filter(
        track => (track.start_station_id === station.id || track.end_station_id === station.id) &&
                 track.track_type === 'main_line'
      );

      connectedMainTracks.forEach((track) => {
        const trackIndex = tracks.indexOf(track);
        const baseY = 100 + trackIndex * 120;
        const isStartStation = track.start_station_id === station.id;
        const x = isStartStation ? 200 : 1050;

        // Station building (larger and more detailed)
        const stationColor = station.is_crossing_station ? '#e67e22' : 
                           station.is_junction ? '#9b59b6' : '#3498db';
        
        ctx.fillStyle = stationColor;
        ctx.fillRect(x - 25, baseY - 35, 50, 30);
        
        // Roof
        ctx.fillStyle = '#c0392b';
        ctx.beginPath();
        ctx.moveTo(x - 30, baseY - 35);
        ctx.lineTo(x, baseY - 50);
        ctx.lineTo(x + 30, baseY - 35);
        ctx.closePath();
        ctx.fill();
        
        // Station name
        ctx.fillStyle = '#2c3e50';
        ctx.font = 'bold 13px Arial';
        ctx.textAlign = 'center';
        ctx.fillText(station.name, x, baseY - 55);
        
        // Station code
        ctx.font = '10px Arial';
        ctx.fillStyle = '#7f8c8d';
        ctx.fillText(station.station_code || '', x, baseY - 42);
        
        // Platform indicators
        ctx.fillStyle = '#95a5a6';
        ctx.fillRect(x - 20, baseY, 40, 4);
        ctx.fillRect(x - 20, baseY + 40, 40, 4);
        
        // Platform numbers
        ctx.font = '8px Arial';
        ctx.fillStyle = '#34495e';
        ctx.fillText('P1', x - 30, baseY + 3);
        ctx.fillText('P2', x - 30, baseY + 43);
      });
    });
  };

  const drawBlockSections = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;
    
    tracks.forEach((track, trackIndex) => {
      if (!track.block_sections || track.block_sections.length === 0) return;
      
      const baseY = track.track_type === 'main_line' ? 100 + trackIndex * 120 : 600 + trackIndex * 40;
      const trackLength = 850; // Visual length on canvas
      let accumulatedDistance = 0;
      const totalTrackLength = track.length;
      
      track.block_sections.forEach((block: any, blockIndex: number) => {
        const blockStartX = 200 + (accumulatedDistance / totalTrackLength) * trackLength;
        const blockWidth = (block.length / totalTrackLength) * trackLength;
        
        // Get block status
        const blockStatus = blockSections[block.id];
        const isOccupied = blockStatus?.is_occupied || false;
        const isReserved = blockStatus?.reserved_for_train_id !== undefined && blockStatus?.reserved_for_train_id !== null;
        
        // Draw block section background
        if (isOccupied) {
          ctx.fillStyle = '#e74c3c';
          ctx.globalAlpha = 0.3;
        } else if (isReserved) {
          ctx.fillStyle = '#f39c12';
          ctx.globalAlpha = 0.2;
        } else {
          ctx.fillStyle = '#3498db';
          ctx.globalAlpha = 0.2;
        }
        
        // Draw for both UP and DOWN lines if main line
        if (track.track_type === 'main_line') {
          ctx.fillRect(blockStartX, baseY - 15, blockWidth, 30);
          ctx.fillRect(blockStartX, baseY + 25, blockWidth, 30);
        } else {
          ctx.fillRect(blockStartX, baseY - 15, blockWidth, 30);
        }
        ctx.globalAlpha = 1.0;
        
        // Block section boundary
        ctx.strokeStyle = '#7f8c8d';
        ctx.lineWidth = 1;
        ctx.setLineDash([5, 3]);
        ctx.beginPath();
        ctx.moveTo(blockStartX, baseY - 20);
        ctx.lineTo(blockStartX, baseY + 60);
        ctx.stroke();
        ctx.setLineDash([]);
        
        // Block name
        ctx.fillStyle = '#34495e';
        ctx.font = '9px Arial';
        ctx.textAlign = 'center';
        ctx.fillText(block.name, blockStartX + blockWidth / 2, baseY - 18);
        
        // Occupation status
        if (isOccupied && blockStatus?.occupying_train_id) {
          ctx.fillStyle = '#e74c3c';
          ctx.font = 'bold 8px Arial';
          ctx.fillText(`🚂 ${blockStatus.occupying_train_id}`, blockStartX + blockWidth / 2, baseY + 70);
        }
        
        accumulatedDistance += block.length;
      });
    });
  };

  const drawSignals = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;
    
    tracks.forEach((track, trackIndex) => {
      if (!track.signals || track.signals.length === 0) return;
      
      const baseY = track.track_type === 'main_line' ? 100 + trackIndex * 120 : 600 + trackIndex * 40;
      const trackLength = 850;
      const totalTrackLength = track.length;
      
      track.signals.forEach((signal: any) => {
        const signalX = 200 + (signal.position / totalTrackLength) * trackLength;
        
        // Signal post
        ctx.strokeStyle = '#2c3e50';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(signalX, baseY - 25);
        ctx.lineTo(signalX, baseY - 45);
        ctx.stroke();
        
        // Signal aspect (light)
        const aspectColor = signal.aspect === 'green' ? '#27ae60' :
                          signal.aspect === 'yellow' ? '#f39c12' :
                          signal.aspect === 'double_yellow' ? '#f39c12' :
                          signal.aspect === 'red' ? '#e74c3c' : '#95a5a6';
        
        ctx.fillStyle = aspectColor;
        ctx.beginPath();
        ctx.arc(signalX, baseY - 45, 6, 0, 2 * Math.PI);
        ctx.fill();
        
        // Signal glow effect
        ctx.fillStyle = aspectColor;
        ctx.globalAlpha = 0.3;
        ctx.beginPath();
        ctx.arc(signalX, baseY - 45, 10, 0, 2 * Math.PI);
        ctx.fill();
        ctx.globalAlpha = 1.0;
        
        // Signal ID
        ctx.fillStyle = '#34495e';
        ctx.font = '8px Arial';
        ctx.textAlign = 'center';
        ctx.fillText(signal.id.substring(4), signalX, baseY - 50);
      });
    });
  };

  const drawTrains = (ctx: CanvasRenderingContext2D) => {
    const { tracks } = infrastructure;

    trains.forEach(train => {
      if (!train.current_track_id && !train.current_station_id) return;

      let track = tracks.find(t => t.id === train.current_track_id);
      
      // If train is at station, find a track connected to that station
      if (!track && train.current_station_id) {
        track = tracks.find(t => 
          t.start_station_id === train.current_station_id ||
          t.end_station_id === train.current_station_id
        );
      }

      if (!track) return;

      const trackIndex = tracks.indexOf(track);
      const baseY = track.track_type === 'main_line' ? 100 + trackIndex * 120 : 600 + trackIndex * 40;
      
      let trainX: number;
      if (train.current_station_id) {
        const isAtStart = track.start_station_id === train.current_station_id;
        trainX = isAtStart ? 200 : 1050;
      } else {
        trainX = 200 + (850 * train.progress_on_track);
      }

      // Determine which line (UP or DOWN) - for now use UP line
      const trainY = baseY;

      // Draw train locomotive
      const isSelected = train.id === selectedTrain;
      const isHovered = train.id === hoveredTrain;
      
      // Train body
      const trainColor = train.type === 'express' ? '#e74c3c' :
                        train.type === 'superfast' ? '#9b59b6' :
                        train.type === 'local' ? '#3498db' :
                        train.type === 'freight' ? '#95a5a6' : '#34495e';
      
      ctx.fillStyle = trainColor;
      if (isSelected || isHovered) {
        ctx.shadowColor = trainColor;
        ctx.shadowBlur = 15;
      }
      
      // Locomotive
      ctx.fillRect(trainX - 20, trainY - 12, 40, 24);
      
      // Wheels
      ctx.fillStyle = '#2c3e50';
      ctx.beginPath();
      ctx.arc(trainX - 12, trainY + 12, 4, 0, 2 * Math.PI);
      ctx.fill();
      ctx.beginPath();
      ctx.arc(trainX + 12, trainY + 12, 4, 0, 2 * Math.PI);
      ctx.fill();
      
      // Windows
      ctx.fillStyle = '#ecf0f1';
      ctx.fillRect(trainX - 15, trainY - 8, 10, 8);
      ctx.fillRect(trainX + 5, trainY - 8, 10, 8);
      
      // Headlight
      if (train.headlight_status) {
        ctx.fillStyle = '#f1c40f';
        ctx.beginPath();
        ctx.arc(trainX + 20, trainY, 3, 0, 2 * Math.PI);
        ctx.fill();
      }
      
      ctx.shadowBlur = 0;
      
      // Train ID and speed
      ctx.fillStyle = '#2c3e50';
      ctx.font = 'bold 10px Arial';
      ctx.textAlign = 'center';
      ctx.fillText(train.id, trainX, trainY - 18);
      
      ctx.font = '9px Arial';
      ctx.fillStyle = train.speed > 0 ? '#27ae60' : '#e74c3c';
      ctx.fillText(`${Math.round(train.speed)} km/h`, trainX, trainY + 25);
      
      // Brake status indicator
      if (train.brake_status === 'emergency' || train.brake_status === 'applied') {
        ctx.fillStyle = '#e74c3c';
        ctx.font = 'bold 8px Arial';
        ctx.fillText('🛑 BRAKE', trainX, trainY + 35);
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

      let track = tracks.find(t => t.id === train.current_track_id);
      if (!track && train.current_station_id) {
        track = tracks.find(t => 
          t.start_station_id === train.current_station_id ||
          t.end_station_id === train.current_station_id
        );
      }

      if (!track) return;

      const trackIndex = tracks.indexOf(track);
      const baseY = track.track_type === 'main_line' ? 100 + trackIndex * 120 : 600 + trackIndex * 40;
      
      let trainX: number;
      if (train.current_station_id) {
        const isAtStart = track.start_station_id === train.current_station_id;
        trainX = isAtStart ? 200 : 1050;
      } else {
        trainX = 200 + (850 * train.progress_on_track);
      }

      if (Math.abs(x - trainX) < 25 && Math.abs(y - baseY) < 20) {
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

  return (
    <div className="track-visualization">
      <canvas 
        ref={canvasRef}
        width={1400}
        height={800}
        onMouseMove={handleMouseMove}
        style={{ 
          border: '2px solid #bdc3c7', 
          borderRadius: '8px',
          backgroundColor: '#f8f9fa',
          boxShadow: '0 4px 6px rgba(0,0,0,0.1)'
        }}
      />
      {hoveredTrain && (
        <div style={{
          position: 'absolute',
          top: '10px',
          right: '10px',
          background: 'rgba(44, 62, 80, 0.95)',
          color: 'white',
          padding: '12px',
          borderRadius: '6px',
          fontSize: '12px',
          maxWidth: '200px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.2)'
        }}>
          <strong>Train: {trains.find(t => t.id === hoveredTrain)?.name}</strong>
          <br />
          Speed: {trains.find(t => t.id === hoveredTrain)?.speed} km/h
          <br />
          Status: {trains.find(t => t.id === hoveredTrain)?.status}
        </div>
      )}
    </div>
  );
};

export default TrackVisualization;
