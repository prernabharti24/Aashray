import React, { useRef, useState } from 'react';
import {
  DoorOpen,
  Hand,
  LayoutGrid,
  Minus,
  MousePointer2,
  Square,
  Trash2,
} from 'lucide-react';
import type {
  ArchitecturalDoor,
  ArchitecturalGeometry,
  ArchitecturalRoom,
  ArchitecturalWallSegment,
  ArchitecturalWindow,
} from '../../types';

export type CadTool = 'select' | 'wall' | 'door' | 'window' | 'room' | 'pan';

export type SelectedElement =
  | { kind: 'room'; id: string; label: string }
  | { kind: 'partition'; id: string }
  | { kind: 'door'; id: string }
  | { kind: 'window'; id: string }
  | null;

interface InteractiveFloorPlan2DProps {
  geometry: ArchitecturalGeometry;
  activeTool: CadTool;
  onToolChange: (tool: CadTool) => void;
  selected: SelectedElement;
  onSelect: (el: SelectedElement) => void;
  onResizeEnvelope: (lengthM: number, widthM: number) => void;
  onAddPartition: (part: ArchitecturalWallSegment) => void;
  onAddDoor: (door: ArchitecturalDoor) => void;
  onAddWindow: (win: ArchitecturalWindow) => void;
  onAddRoom: (room: ArchitecturalRoom) => void;
  onDeleteSelected: () => void;
}

const ROOM_FILL: Record<string, string> = {
  communal: '#F2EFE2',
  sleeping: '#E9F2EC',
  bedroom: '#E9F2EC',
  living: '#EBF2EE',
  dining: '#F4EFE4',
  kitchen: '#F6EAD9',
  bathroom: '#E4EFF3',
  circulation: '#F6F3EA',
  service: '#ECE4D5',
  storage: '#EFE8D8',
  vestibule: '#E3EEE9',
  utility: '#EDE6D7',
  waiting: '#F2EFE6',
  seating: '#E3DBC7',
  custom: '#F2EFE2',
};

export const InteractiveFloorPlan2D: React.FC<InteractiveFloorPlan2DProps> = ({
  geometry,
  activeTool,
  onToolChange,
  selected,
  onSelect,
  onResizeEnvelope,
  onAddPartition,
  onAddDoor,
  onAddWindow,
  onAddRoom,
  onDeleteSelected,
}) => {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const { envelope, walls, doors, windows, rooms, annotations } = geometry;
  const L = Math.max(1.5, envelope.length_m);
  const W = Math.max(1.5, envelope.width_m);
  const wallT = envelope.wall_thickness_m;
  const insT = envelope.insulation_thickness_m || 0;
  const totWallT = wallT + insT;

  const scale = 54; // px per meter
  const padL = 74;
  const padR = 54;
  const padT = 64;
  const padB = 64;
  const svgW = Math.max(460, L * scale + padL + padR);
  const svgH = Math.max(360, W * scale + padT + padB);

  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [dragState, setDragState] = useState<{
    mode: 'resize' | 'wall' | 'room' | 'pan';
    startX: number;
    startZ: number;
    curX: number;
    curZ: number;
    clientStartX: number;
    clientStartY: number;
    panStartX: number;
    panStartY: number;
  } | null>(null);

  const px = (x: number) => padL + x * scale + pan.x;
  const py = (z: number) => padT + z * scale + pan.y;

  const clientToMeters = (clientX: number, clientY: number): { x: number; z: number } => {
    const svg = svgRef.current;
    if (!svg) return { x: L / 2, z: W / 2 };
    const rect = svg.getBoundingClientRect();
    const vbX = ((clientX - rect.left) / Math.max(1, rect.width)) * svgW;
    const vbY = ((clientY - rect.top) / Math.max(1, rect.height)) * svgH;
    return {
      x: (vbX - padL - pan.x) / scale,
      z: (vbY - padT - pan.y) / scale,
    };
  };

  const snap = (v: number, step = 0.1) => Math.round(v / step) * step;

  const handlePointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    const pt = clientToMeters(e.clientX, e.clientY);
    if (activeTool === 'pan') {
      setDragState({
        mode: 'pan',
        startX: pt.x,
        startZ: pt.z,
        curX: pt.x,
        curZ: pt.z,
        clientStartX: e.clientX,
        clientStartY: e.clientY,
        panStartX: pan.x,
        panStartY: pan.y,
      });
      return;
    }

    if (activeTool === 'wall' || activeTool === 'room') {
      const sx = snap(Math.max(totWallT, Math.min(L - totWallT, pt.x)));
      const sz = snap(Math.max(totWallT, Math.min(W - totWallT, pt.z)));
      setDragState({
        mode: activeTool,
        startX: sx,
        startZ: sz,
        curX: sx,
        curZ: sz,
        clientStartX: e.clientX,
        clientStartY: e.clientY,
        panStartX: pan.x,
        panStartY: pan.y,
      });
      return;
    }

    if (activeTool === 'door' || activeTool === 'window') {
      // Snap to nearest exterior wall
      const dBack = Math.abs(pt.z - 0);
      const dFront = Math.abs(pt.z - W);
      const dLeft = Math.abs(pt.x - 0);
      const dRight = Math.abs(pt.x - L);
      const minD = Math.min(dBack, dFront, dLeft, dRight);
      const facade: 'front' | 'back' | 'left' | 'right' =
        minD === dFront ? 'front' : minD === dBack ? 'back' : minD === dLeft ? 'left' : 'right';

      if (activeTool === 'door') {
        const dw = 0.95;
        const pos =
          facade === 'front' || facade === 'back'
            ? snap(Math.max(totWallT + 0.1, Math.min(L - totWallT - dw - 0.1, pt.x - dw / 2)), 0.05)
            : snap(Math.max(totWallT + 0.1, Math.min(W - totWallT - dw - 0.1, pt.z - dw / 2)), 0.05);
        onAddDoor({
          id: `door_cad_${Date.now().toString(36)}`,
          facade,
          x: facade === 'front' || facade === 'back' ? pos : facade === 'left' ? 0 : Number((L - totWallT).toFixed(4)),
          z: facade === 'left' || facade === 'right' ? pos : facade === 'back' ? 0 : Number((W - totWallT).toFixed(4)),
          y_bottom_m: envelope.floor_thickness_m,
          width_m: dw,
          height_m: Math.min(2.1, envelope.height_m - 0.2),
          swing: 'inward',
          hinge: 'left',
          label: `D${doors.length + 1}`,
        });
      } else {
        const ww = 1.1;
        const pos =
          facade === 'front' || facade === 'back'
            ? snap(Math.max(totWallT + 0.1, Math.min(L - totWallT - ww - 0.1, pt.x - ww / 2)), 0.05)
            : snap(Math.max(totWallT + 0.1, Math.min(W - totWallT - ww - 0.1, pt.z - ww / 2)), 0.05);
        onAddWindow({
          id: `win_cad_${Date.now().toString(36)}`,
          facade,
          x: facade === 'front' || facade === 'back' ? pos : facade === 'left' ? 0 : Number((L - totWallT).toFixed(4)),
          z: facade === 'left' || facade === 'right' ? pos : facade === 'back' ? 0 : Number((W - totWallT).toFixed(4)),
          sill_height_m: 0.9,
          width_m: ww,
          height_m: 1.0,
          glazing_id: geometry.materials.glazing_id,
          label: `W${windows.length + 1}`,
          orientation_deg: envelope.orientation_deg,
        });
      }
      return;
    }

    // Select mode on empty canvas clears selection
    onSelect(null);
  };

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!dragState) return;
    if (dragState.mode === 'pan') {
      const dx = e.clientX - dragState.clientStartX;
      const dy = e.clientY - dragState.clientStartY;
      setPan({ x: dragState.panStartX + dx, y: dragState.panStartY + dy });
      return;
    }
    const pt = clientToMeters(e.clientX, e.clientY);
    if (dragState.mode === 'resize') {
      const newL = Math.max(2.0, Math.min(25.0, snap(pt.x, 0.25)));
      const newW = Math.max(2.0, Math.min(25.0, snap(pt.z, 0.25)));
      setDragState({ ...dragState, curX: newL, curZ: newW });
      return;
    }
    const cx = snap(Math.max(totWallT, Math.min(L - totWallT, pt.x)));
    const cz = snap(Math.max(totWallT, Math.min(W - totWallT, pt.z)));
    setDragState({ ...dragState, curX: cx, curZ: cz });
  };

  const handlePointerUp = () => {
    if (!dragState) return;
    if (dragState.mode === 'resize') {
      onResizeEnvelope(dragState.curX, dragState.curZ);
    } else if (dragState.mode === 'wall') {
      const dx = Math.abs(dragState.curX - dragState.startX);
      const dz = Math.abs(dragState.curZ - dragState.startZ);
      if (Math.max(dx, dz) >= 0.6) {
        const isHoriz = dx >= dz;
        const x0 = Math.min(dragState.startX, dragState.curX);
        const z0 = Math.min(dragState.startZ, dragState.curZ);
        onAddPartition({
          id: `part_cad_${Date.now().toString(36)}`,
          role: 'partition',
          axis: isHoriz ? 'x' : 'z',
          x: Number(x0.toFixed(3)),
          z: Number(z0.toFixed(3)),
          length_m: isHoriz ? Number(dx.toFixed(3)) : 0.12,
          thickness_m: isHoriz ? 0.12 : Number(dz.toFixed(3)),
          height_m: envelope.height_m,
          y_bottom_m: envelope.floor_thickness_m,
          facade: 'interior',
          material_id: geometry.materials.wall_material_id,
          has_insulation: false,
          insulation_thickness_m: 0,
          is_open: false,
        });
      }
    } else if (dragState.mode === 'room') {
      const rx = Math.min(dragState.startX, dragState.curX);
      const rz = Math.min(dragState.startZ, dragState.curZ);
      const rw = Math.abs(dragState.curX - dragState.startX);
      const rd = Math.abs(dragState.curZ - dragState.startZ);
      if (rw >= 0.8 && rd >= 0.8) {
        onAddRoom({
          id: `room_cad_${Date.now().toString(36)}`,
          label: `Room ${rooms.length + 1}`,
          purpose: 'custom',
          x: Number(rx.toFixed(3)),
          z: Number(rz.toFixed(3)),
          width_m: Number(rw.toFixed(3)),
          depth_m: Number(rd.toFixed(3)),
          area_m2: Number((rw * rd).toFixed(2)),
          is_open: false,
        });
      }
    }
    setDragState(null);
  };

  const northCx = padL - 36;
  const northCy = padT - 12;
  const northRot = annotations.north_arrow_rotation_deg ?? (envelope.orientation_deg - 180 + 360) % 360;
  const scaleBarM = Math.min(6, Math.max(2, Math.round(L * 0.75)));

  const toolbarItems: { id: CadTool; label: string; icon: React.ReactNode }[] = [
    { id: 'select', label: 'Select / Resize', icon: <MousePointer2 className="w-4 h-4" /> },
    { id: 'wall', label: 'Draw Partition Wall', icon: <Minus className="w-4 h-4" /> },
    { id: 'door', label: 'Add Door on Wall', icon: <DoorOpen className="w-4 h-4" /> },
    { id: 'window', label: 'Add Window on Wall', icon: <Square className="w-4 h-4" /> },
    { id: 'room', label: 'Add Room Zone', icon: <LayoutGrid className="w-4 h-4" /> },
    { id: 'pan', label: 'Move / Pan Canvas', icon: <Hand className="w-4 h-4" /> },
  ];

  return (
    <div className="relative flex-1 bg-[#FAF8F2] flex overflow-hidden select-none min-h-[430px]">
      {/* Floating Vertical CAD Toolbar */}
      <div className="absolute top-4 left-3 z-10 flex flex-col gap-1 bg-white/95 backdrop-blur-xs border border-[#DFDCCE] rounded-2xl p-1.5 shadow-sm">
        {toolbarItems.map(item => (
          <button
            key={item.id}
            type="button"
            onClick={() => onToolChange(item.id)}
            title={item.label}
            className={`p-2 rounded-xl transition-colors cursor-pointer ${
              activeTool === item.id
                ? 'bg-[#064C42] text-white shadow-2xs'
                : 'text-[#3E504A] hover:bg-[#FAF8F2] hover:text-[#064C42]'
            }`}
          >
            {item.icon}
          </button>
        ))}
        {selected && (
          <button
            type="button"
            onClick={onDeleteSelected}
            title="Delete selected element"
            className="mt-1 p-2 rounded-xl bg-red-50 text-red-700 hover:bg-red-100 border border-red-200 cursor-pointer"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Interactive SVG CAD Canvas */}
      <svg
        ref={svgRef}
        viewBox={`0 0 ${svgW} ${svgH}`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        className={`w-full h-full max-h-[500px] ${
          activeTool === 'pan'
            ? 'cursor-grab active:cursor-grabbing'
            : activeTool === 'select'
            ? 'cursor-default'
            : 'cursor-crosshair'
        }`}
        role="img"
        aria-label={`Interactive 2D CAD floor plan ${L}m by ${W}m`}
      >
        <defs>
          <pattern id={`cad-grid-${geometry.fingerprint}`} width={scale / 2} height={scale / 2} patternUnits="userSpaceOnUse">
            <path d={`M ${scale / 2} 0 L 0 0 0 ${scale / 2}`} fill="none" stroke="#E7E3D6" strokeWidth="0.6" />
          </pattern>
          <pattern id={`cad-hatch-${geometry.fingerprint}`} width="7" height="7" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
            <line x1="0" y1="0" x2="0" y2="7" stroke="#1E2B27" strokeWidth="1.1" strokeOpacity="0.32" />
          </pattern>
        </defs>

        <rect x="0" y="0" width={svgW} height={svgH} fill={`url(#cad-grid-${geometry.fingerprint})`} />

        {/* North Compass Arrow */}
        <g transform={`translate(${northCx}, ${northCy}) rotate(${northRot})`}>
          <circle cx="0" cy="0" r="14" fill="#FFFFFF" stroke="#064C42" strokeWidth="1.2" />
          <polygon points="0,-10 3.5,2 0,-1 -3.5,2" fill="#9A4E16" />
          <polygon points="0,10 3.5,2 0,4 -3.5,2" fill="#064C42" fillOpacity="0.45" />
          <text x="0" y="-17" textAnchor="middle" fontSize="9" fontWeight="800" fill="#064C42">
            N
          </text>
        </g>

        {/* Outer Slab */}
        <rect
          x={px(0)}
          y={py(0)}
          width={L * scale}
          height={W * scale}
          fill="#F6F3EA"
          stroke="#9A9686"
          strokeWidth="1"
        />

        {/* Room Zones */}
        {rooms.map(rm => {
          const isSel = selected?.kind === 'room' && selected.id === rm.id;
          const rw = rm.width_m * scale;
          const rd = rm.depth_m * scale;
          return (
            <g
              key={rm.id}
              onClick={e => {
                if (activeTool !== 'select') return;
                e.stopPropagation();
                onSelect({ kind: 'room', id: rm.id, label: rm.label });
              }}
              className={activeTool === 'select' ? 'cursor-pointer' : undefined}
            >
              <rect
                x={px(rm.x)}
                y={py(rm.z)}
                width={rw}
                height={rd}
                fill={ROOM_FILL[rm.purpose] || '#F2EFE2'}
                stroke={isSel ? '#9A4E16' : '#C7C2B2'}
                strokeWidth={isSel ? '2' : '0.8'}
                strokeDasharray={rm.is_open ? '4,3' : undefined}
              />
              {rw > 48 && rd > 28 && (
                <text
                  x={px(rm.x) + rw / 2}
                  y={py(rm.z) + rd / 2 - 4}
                  textAnchor="middle"
                  fontSize="10.5"
                  fontWeight="700"
                  fill="#064C42"
                >
                  {rm.label}
                </text>
              )}
              {rw > 48 && rd > 42 && (
                <text
                  x={px(rm.x) + rw / 2}
                  y={py(rm.z) + rd / 2 + 11}
                  textAnchor="middle"
                  fontSize="9"
                  fontWeight="600"
                  fill="#5F6D67"
                >
                  ({rm.area_m2.toFixed(1)} m²)
                </text>
              )}
            </g>
          );
        })}

        {/* Walls & Partitions */}
        {walls.map(wl => {
          const isPart = wl.role === 'partition';
          const isSel = isPart && selected?.kind === 'partition' && selected.id === wl.id;
          const wx = px(wl.x);
          const wy = py(wl.z);
          const ww = Math.max(3, wl.length_m * scale);
          const wh = Math.max(3, wl.thickness_m * scale);
          if (wl.is_open) {
            return (
              <g key={wl.id}>
                <line x1={wx} y1={wy + wh / 2} x2={wx + ww} y2={wy + wh / 2} stroke="#064C42" strokeWidth="1.5" strokeDasharray="6,4" />
                {[0.08, 0.5, 0.92].map((t, i) => (
                  <circle key={i} cx={wx + ww * t} cy={wy + wh / 2} r="3.5" fill="#064C42" />
                ))}
              </g>
            );
          }
          return (
            <g
              key={wl.id}
              onClick={e => {
                if (activeTool !== 'select' || !isPart) return;
                e.stopPropagation();
                onSelect({ kind: 'partition', id: wl.id });
              }}
              className={activeTool === 'select' && isPart ? 'cursor-pointer' : undefined}
            >
              <rect
                x={wx}
                y={wy}
                width={ww}
                height={wh}
                fill={isSel ? '#9A4E16' : isPart ? '#3F4B47' : '#2D3632'}
                stroke={isSel ? '#9A4E16' : '#1E2522'}
                strokeWidth={isSel ? '1.8' : '0.8'}
              />
              {!isPart && (
                <rect x={wx} y={wy} width={ww} height={wh} fill={`url(#cad-hatch-${geometry.fingerprint})`} />
              )}
            </g>
          );
        })}

        {/* Doors with Swing Arcs */}
        {doors.map(dr => {
          const isHoriz = dr.facade === 'front' || dr.facade === 'back';
          const isSel = selected?.kind === 'door' && selected.id === dr.id;
          const dw = dr.width_m * scale;
          const wt = totWallT * scale;
          const dx = px(dr.x);
          const dy = py(dr.z);
          const swingY = dr.facade === 'front' ? -dw : dw;
          const sweep = dr.facade === 'front' ? 1 : 0;
          return (
            <g
              key={dr.id}
              onClick={e => {
                if (activeTool !== 'select') return;
                e.stopPropagation();
                onSelect({ kind: 'door', id: dr.id });
              }}
              className={activeTool === 'select' ? 'cursor-pointer' : undefined}
            >
              {isHoriz ? (
                <>
                  <rect x={dx} y={dy - 1} width={dw} height={wt + 2} fill="#FAF8F2" />
                  <line x1={dx} y1={dy + wt / 2} x2={dx} y2={dy + wt / 2 + swingY} stroke={isSel ? '#9A4E16' : '#064C42'} strokeWidth="2" />
                  <path
                    d={`M ${dx} ${dy + wt / 2 + swingY} A ${dw} ${dw} 0 0 ${sweep} ${dx + dw} ${dy + wt / 2}`}
                    fill="none"
                    stroke={isSel ? '#9A4E16' : '#064C42'}
                    strokeWidth="1.1"
                    strokeDasharray="3,2"
                  />
                </>
              ) : (
                <>
                  <rect x={dx - 1} y={dy} width={wt + 2} height={dw} fill="#FAF8F2" />
                  <line
                    x1={dx + wt / 2}
                    y1={dy}
                    x2={dx + wt / 2 + (dr.facade === 'right' ? -dw : dw)}
                    y2={dy}
                    stroke={isSel ? '#9A4E16' : '#064C42'}
                    strokeWidth="2"
                  />
                  <path
                    d={`M ${dx + wt / 2 + (dr.facade === 'right' ? -dw : dw)} ${dy} A ${dw} ${dw} 0 0 ${dr.facade === 'right' ? 0 : 1} ${dx + wt / 2} ${dy + dw}`}
                    fill="none"
                    stroke={isSel ? '#9A4E16' : '#064C42'}
                    strokeWidth="1.1"
                    strokeDasharray="3,2"
                  />
                </>
              )}
            </g>
          );
        })}

        {/* Windows */}
        {windows.map(win => {
          const isHoriz = win.facade === 'front' || win.facade === 'back';
          const isSel = selected?.kind === 'window' && selected.id === win.id;
          const ww = win.width_m * scale;
          const wt = totWallT * scale;
          const wx = px(win.x);
          const wy = py(win.z);
          return (
            <g
              key={win.id}
              onClick={e => {
                if (activeTool !== 'select') return;
                e.stopPropagation();
                onSelect({ kind: 'window', id: win.id });
              }}
              className={activeTool === 'select' ? 'cursor-pointer' : undefined}
            >
              {isHoriz ? (
                <>
                  <rect x={wx} y={wy} width={ww} height={wt} fill="#D9F0FA" stroke={isSel ? '#9A4E16' : '#0B6257'} strokeWidth={isSel ? '2' : '1.2'} />
                  <line x1={wx} y1={wy + wt / 2} x2={wx + ww} y2={wy + wt / 2} stroke="#064C42" strokeWidth="1" />
                </>
              ) : (
                <>
                  <rect x={wx} y={wy} width={wt} height={ww} fill="#D9F0FA" stroke={isSel ? '#9A4E16' : '#0B6257'} strokeWidth={isSel ? '2' : '1.2'} />
                  <line x1={wx + wt / 2} y1={wy} x2={wx + wt / 2} y2={wy + ww} stroke="#064C42" strokeWidth="1" />
                </>
              )}
            </g>
          );
        })}

        {/* Corner Selection Handles (Interactive Resize) */}
        {[
          { cx: px(0), cy: py(0), resizable: false },
          { cx: px(L), cy: py(0), resizable: false },
          { cx: px(0), cy: py(W), resizable: false },
          { cx: px(L), cy: py(W), resizable: true },
        ].map((h, i) => (
          <circle
            key={i}
            cx={h.cx}
            cy={h.cy}
            r="4.5"
            fill="#68B872"
            stroke="#064C42"
            strokeWidth="1.2"
            className={h.resizable && activeTool === 'select' ? 'cursor-nwse-resize' : undefined}
            onPointerDown={
              h.resizable && activeTool === 'select'
                ? e => {
                    e.stopPropagation();
                    setDragState({
                      mode: 'resize',
                      startX: L,
                      startZ: W,
                      curX: L,
                      curZ: W,
                      clientStartX: e.clientX,
                      clientStartY: e.clientY,
                      panStartX: pan.x,
                      panStartY: pan.y,
                    });
                  }
                : undefined
            }
          />
        ))}

        {/* Live Draw / Resize Ghost Preview */}
        {dragState?.mode === 'resize' && (
          <rect
            x={px(0)}
            y={py(0)}
            width={dragState.curX * scale}
            height={dragState.curZ * scale}
            fill="none"
            stroke="#9A4E16"
            strokeWidth="1.8"
            strokeDasharray="5,3"
          />
        )}
        {dragState?.mode === 'wall' && (
          <line
            x1={px(dragState.startX)}
            y1={py(dragState.startZ)}
            x2={px(dragState.curX)}
            y2={py(dragState.curZ)}
            stroke="#9A4E16"
            strokeWidth="4"
            strokeLinecap="round"
          />
        )}
        {dragState?.mode === 'room' && (
          <rect
            x={px(Math.min(dragState.startX, dragState.curX))}
            y={py(Math.min(dragState.startZ, dragState.curZ))}
            width={Math.abs(dragState.curX - dragState.startX) * scale}
            height={Math.abs(dragState.curZ - dragState.startZ) * scale}
            fill="#064C42"
            fillOpacity="0.12"
            stroke="#064C42"
            strokeWidth="1.5"
            strokeDasharray="4,3"
          />
        )}

        {/* Top External Dimension Line */}
        <g>
          <line x1={px(0)} y1={py(0) - 22} x2={px(L)} y2={py(0) - 22} stroke="#064C42" strokeWidth="1.1" />
          <line x1={px(0)} y1={py(0) - 27} x2={px(0)} y2={py(0) - 17} stroke="#064C42" strokeWidth="1.1" />
          <line x1={px(L)} y1={py(0) - 27} x2={px(L)} y2={py(0) - 17} stroke="#064C42" strokeWidth="1.1" />
          <text x={(px(0) + px(L)) / 2} y={py(0) - 28} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#064C42">
            {L.toFixed(2)} m
          </text>
        </g>

        {/* Left External Dimension Line */}
        <g>
          <line x1={px(0) - 22} y1={py(0)} x2={px(0) - 22} y2={py(W)} stroke="#064C42" strokeWidth="1.1" />
          <line x1={px(0) - 27} y1={py(0)} x2={px(0) - 17} y2={py(0)} stroke="#064C42" strokeWidth="1.1" />
          <line x1={px(0) - 27} y1={py(W)} x2={px(0) - 17} y2={py(W)} stroke="#064C42" strokeWidth="1.1" />
          <text
            x={px(0) - 30}
            y={(py(0) + py(W)) / 2}
            textAnchor="middle"
            fontSize="10.5"
            fontWeight="700"
            fill="#064C42"
            transform={`rotate(-90 ${px(0) - 30} ${(py(0) + py(W)) / 2})`}
          >
            {W.toFixed(2)} m
          </text>
        </g>

        {/* Scale Bar */}
        <g transform={`translate(${px(0) + 12}, ${py(W) + 26})`}>
          {Array.from({ length: scaleBarM }).map((_, i) => (
            <rect
              key={i}
              x={i * (scale / 2)}
              y="0"
              width={scale / 2}
              height="5"
              fill={i % 2 === 0 ? '#064C42' : '#FFFFFF'}
              stroke="#064C42"
              strokeWidth="0.8"
            />
          ))}
          <text x="0" y="-4" fontSize="8.5" fontWeight="700" fill="#064C42">0</text>
          <text x={(scaleBarM * scale) / 2} y="-4" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#064C42">
            {scaleBarM} m
          </text>
        </g>
      </svg>
    </div>
  );
};
