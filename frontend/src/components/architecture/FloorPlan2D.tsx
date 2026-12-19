import React from 'react';
import type { ArchitecturalGeometry, MaterialsDB } from '../../types';

interface FloorPlan2DProps {
  geometry: ArchitecturalGeometry;
  materials?: MaterialsDB;
  title?: string;
  compact?: boolean;
}

const ROOM_FILL: Record<string, string> = {
  communal: '#EAE6D7',
  sleeping: '#E6EFE8',
  bedroom: '#E6EFE8',
  living: '#E8F1EC',
  dining: '#F2ECE1',
  kitchen: '#F4E6D8',
  bathroom: '#E1EEF2',
  circulation: '#F6F3EA',
  service: '#EAE2D2',
  storage: '#ECE5D6',
  vestibule: '#E0ECE8',
  utility: '#E9E2D4',
  waiting: '#EFECE3',
  seating: '#DED6C1',
  custom: '#EAE6D7',
};

export const FloorPlan2D: React.FC<FloorPlan2DProps> = ({
  geometry,
  materials,
  title,
  compact = false,
}) => {
  const { envelope, walls, doors, windows, rooms, annotations } = geometry;
  const L = Math.max(1.5, envelope.length_m);
  const W = Math.max(1.5, envelope.width_m);
  const wallT = envelope.wall_thickness_m;
  const insT = envelope.insulation_thickness_m || 0;
  const totWallT = wallT + insT;

  const scale = compact ? 52 : 66; // pixels per meter
  const padL = 78;
  const padR = 94;
  const padT = 68;
  const padB = 78;

  const svgW = Math.max(420, L * scale + padL + padR);
  const svgH = Math.max(320, W * scale + padT + padB);

  const px = (x: number) => padL + x * scale;
  const py = (z: number) => padT + z * scale;

  const wallMatName =
    materials?.wall_materials.find(m => m.id === geometry.materials.wall_material_id)?.name ||
    geometry.materials.wall_material_id;
  const roofMatName =
    materials?.roof_materials.find(m => m.id === geometry.materials.roof_material_id)?.name ||
    geometry.materials.roof_material_id;
  const insMatName =
    geometry.materials.insulation_id === 'none'
      ? 'None'
      : materials?.insulation_materials.find(m => m.id === geometry.materials.insulation_id)?.name ||
        geometry.materials.insulation_id;

  const northCx = svgW - 46;
  const northCy = 46;
  const northRot = annotations.north_arrow_rotation_deg ?? (envelope.orientation_deg - 180 + 360) % 360;
  const scaleBarM = annotations.scale_bar_m || 1;

  return (
    <div className="bg-white rounded-2xl border border-[#DFDCCE] overflow-hidden shadow-xs flex flex-col">
      {/* Header strip */}
      <div className="px-4 py-2.5 bg-[#064C42] text-white flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center space-x-2">
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#FFF2A8]">
            2D Architectural Plan
          </span>
          <span className="text-white/40">•</span>
          <span className="text-xs font-semibold truncate">
            {title || `${geometry.shelter_type} (${geometry.design_version.toUpperCase()})`}
          </span>
        </div>
        <div className="flex items-center space-x-2 text-[10px] font-mono text-[#D1FAE5]">
          <span>{L.toFixed(2)}m × {W.toFixed(2)}m</span>
          <span>•</span>
          <span>ID: {geometry.fingerprint}</span>
        </div>
      </div>

      {/* CAD SVG Drawing */}
      <div className="bg-[#FAF8F2] p-2 sm:p-3 overflow-x-auto flex justify-center">
        <svg
          viewBox={`0 0 ${svgW} ${svgH}`}
          className="w-full h-auto max-h-[440px] select-none"
          role="img"
          aria-label={`Architectural 2D floor plan ${L}m by ${W}m`}
        >
          <defs>
            <pattern id={`hatch-${geometry.fingerprint}`} width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
              <line x1="0" y1="0" x2="0" y2="8" stroke="#2D3632" strokeWidth="1.2" strokeOpacity="0.28" />
            </pattern>
            <pattern id={`grid-${geometry.fingerprint}`} width={scale / 2} height={scale / 2} patternUnits="userSpaceOnUse">
              <path d={`M ${scale / 2} 0 L 0 0 0 ${scale / 2}`} fill="none" stroke="#E5E1D4" strokeWidth="0.6" />
            </pattern>
          </defs>

          {/* Architectural grid */}
          <rect x="0" y="0" width={svgW} height={svgH} fill={`url(#grid-${geometry.fingerprint})`} />

          {/* Floor slab outline */}
          <rect
            x={px(0)}
            y={py(0)}
            width={L * scale}
            height={W * scale}
            fill="#F4F1E6"
            stroke="#9A9686"
            strokeWidth="1"
          />

          {/* Typology Rooms & Labels */}
          {rooms.map(rm => {
            const rw = rm.width_m * scale;
            const rd = rm.depth_m * scale;
            const rx = px(rm.x);
            const rz = py(rm.z);
            return (
              <g key={rm.id}>
                <rect
                  x={rx}
                  y={rz}
                  width={rw}
                  height={rd}
                  fill={ROOM_FILL[rm.purpose] || '#EAE6D7'}
                  stroke="#B8B3A2"
                  strokeWidth="0.8"
                  strokeDasharray={rm.is_open ? '5,4' : undefined}
                />
                {rw >= 46 && rd >= 28 && (
                  <>
                    <text
                      x={rx + rw / 2}
                      y={rz + rd / 2 - 4}
                      textAnchor="middle"
                      fontSize={rw < 82 ? 8.5 : 10.5}
                      fontWeight="700"
                      fill="#1A2E2B"
                    >
                      {rm.label}
                    </text>
                    <text
                      x={rx + rw / 2}
                      y={rz + rd / 2 + 10}
                      textAnchor="middle"
                      fontSize={rw < 82 ? 7.5 : 9}
                      fill="#4B5E58"
                      fontFamily="monospace"
                    >
                      {rm.width_m.toFixed(1)}×{rm.depth_m.toFixed(1)}m · {rm.area_m2.toFixed(1)}m²
                    </text>
                  </>
                )}
              </g>
            );
          })}

          {/* Structural Exterior Walls, Wing Walls & Partitions */}
          {walls.map(wl => {
            const x = px(wl.x);
            const y = py(wl.z);
            const w = wl.length_m * scale;
            const h = wl.thickness_m * scale;

            if (wl.is_open) {
              // Transit Shelter open front colonnade
              return (
                <g key={wl.id}>
                  <line
                    x1={x}
                    y1={y + h / 2}
                    x2={x + w}
                    y2={y + h / 2}
                    stroke="#0B6257"
                    strokeWidth="1.5"
                    strokeDasharray="6,5"
                  />
                  {[0.08, 0.5, 0.92].map((t, i) => (
                    <circle
                      key={i}
                      cx={x + w * t}
                      cy={y + h / 2}
                      r={6}
                      fill="#064C42"
                      stroke="#FFFFFF"
                      strokeWidth="1.5"
                    />
                  ))}
                  <text
                    x={x + w / 2}
                    y={y + h / 2 + 16}
                    textAnchor="middle"
                    fontSize="8.5"
                    fontWeight="700"
                    fill="#0B6257"
                  >
                    OPEN FRONT WAITING BAY
                  </text>
                </g>
              );
            }

            const fill = wl.role === 'partition' ? '#7D8682' : '#434C48';
            return (
              <g key={wl.id}>
                <rect
                  x={x}
                  y={y}
                  width={w}
                  height={h}
                  fill={fill}
                  stroke="#1C2420"
                  strokeWidth={wl.role === 'partition' ? '0.9' : '1.3'}
                />
                <rect
                  x={x}
                  y={y}
                  width={w}
                  height={h}
                  fill={`url(#hatch-${geometry.fingerprint})`}
                />
                {/* Insulation lining indicator strip on interior face */}
                {wl.has_insulation && insT > 1e-4 && (
                  <>
                    {wl.facade === 'back' && (
                      <rect x={x} y={y + h - insT * scale} width={w} height={Math.max(2.5, insT * scale)} fill="#F59E0B" />
                    )}
                    {wl.facade === 'front' && (
                      <rect x={x} y={y} width={w} height={Math.max(2.5, insT * scale)} fill="#F59E0B" />
                    )}
                    {wl.facade === 'left' && (
                      <rect x={x + w - insT * scale} y={y} width={Math.max(2.5, insT * scale)} height={h} fill="#F59E0B" />
                    )}
                    {wl.facade === 'right' && (
                      <rect x={x} y={y} width={Math.max(2.5, insT * scale)} height={h} fill="#F59E0B" />
                    )}
                  </>
                )}
              </g>
            );
          })}

          {/* Windows (cutout + double glazing line + tag) */}
          {windows.map(win => {
            const isHoriz = win.facade === 'front' || win.facade === 'back';
            const wx = px(win.x);
            const wy = py(win.z);
            const ww = isHoriz ? win.width_m * scale : totWallT * scale;
            const wh = isHoriz ? totWallT * scale : win.width_m * scale;
            return (
              <g key={win.id}>
                <rect
                  x={wx}
                  y={wy}
                  width={ww}
                  height={wh}
                  fill="#E0F2FE"
                  stroke="#0284C7"
                  strokeWidth="1.2"
                />
                {isHoriz ? (
                  <>
                    <line x1={wx} y1={wy + wh * 0.38} x2={wx + ww} y2={wy + wh * 0.38} stroke="#0284C7" strokeWidth="1.2" />
                    <line x1={wx} y1={wy + wh * 0.62} x2={wx + ww} y2={wy + wh * 0.62} stroke="#0284C7" strokeWidth="1.2" />
                    <text
                      x={wx + ww / 2}
                      y={win.facade === 'front' ? wy + wh + 13 : wy - 5}
                      textAnchor="middle"
                      fontSize="8.5"
                      fontWeight="700"
                      fill="#0369A1"
                    >
                      {win.label} ({win.width_m.toFixed(2)}m)
                    </text>
                  </>
                ) : (
                  <>
                    <line x1={wx + ww * 0.38} y1={wy} x2={wx + ww * 0.38} y2={wy + wh} stroke="#0284C7" strokeWidth="1.2" />
                    <line x1={wx + ww * 0.62} y1={wy} x2={wx + ww * 0.62} y2={wy + wh} stroke="#0284C7" strokeWidth="1.2" />
                    <text
                      x={win.facade === 'left' ? wx - 16 : wx + ww + 16}
                      y={wy + wh / 2 + 3}
                      textAnchor="middle"
                      fontSize="8.5"
                      fontWeight="700"
                      fill="#0369A1"
                    >
                      {win.label}
                    </text>
                  </>
                )}
              </g>
            );
          })}

          {/* Doors with accurate opening swing arcs */}
          {doors.map(dr => {
            const dx = px(dr.x);
            const dy = py(dr.z);
            const dw = dr.width_m * scale;
            const wt = totWallT * scale;
            const out = dr.swing === 'outward';

            if (dr.facade === 'front') {
              const hingeX = dr.hinge === 'right' ? dx + dw : dx;
              const hingeY = out ? dy + wt : dy;
              const leafEndY = out ? hingeY + dw : hingeY - dw;
              const arcEndX = dr.hinge === 'right' ? hingeX - dw : hingeX + dw;
              const sweep = out
                ? dr.hinge === 'right' ? 1 : 0
                : dr.hinge === 'right' ? 0 : 1;
              return (
                <g key={dr.id}>
                  <rect x={dx} y={dy} width={dw} height={wt} fill="#FAF8F2" stroke="#9A4E16" strokeWidth="1.2" />
                  <line x1={hingeX} y1={hingeY} x2={hingeX} y2={leafEndY} stroke="#9A4E16" strokeWidth="2.4" />
                  <path
                    d={`M ${hingeX} ${leafEndY} A ${dw} ${dw} 0 0 ${sweep} ${arcEndX} ${hingeY}`}
                    fill="none"
                    stroke="#9A4E16"
                    strokeWidth="1.1"
                    strokeDasharray="4,3"
                  />
                  <text x={dx + dw / 2} y={dy + wt / 2 + 3} textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#9A4E16">
                    {dr.label}
                  </text>
                </g>
              );
            }

            // Left / Right end door (e.g. Worker / Army Barrack)
            const isRight = dr.facade === 'right';
            const hingeX = (isRight && out) || (!isRight && !out) ? dx + wt : dx;
            const hingeY = dy;
            const leafEndX = (isRight && out) || (!isRight && !out) ? hingeX + dw : hingeX - dw;
            const sweep = (isRight && out) || (!isRight && !out) ? 1 : 0;
            return (
              <g key={dr.id}>
                <rect x={dx} y={dy} width={wt} height={dw} fill="#FAF8F2" stroke="#9A4E16" strokeWidth="1.2" />
                <line x1={hingeX} y1={hingeY} x2={leafEndX} y2={hingeY} stroke="#9A4E16" strokeWidth="2.4" />
                <path
                  d={`M ${leafEndX} ${hingeY} A ${dw} ${dw} 0 0 ${sweep} ${hingeX} ${hingeY + dw}`}
                  fill="none"
                  stroke="#9A4E16"
                  strokeWidth="1.1"
                  strokeDasharray="4,3"
                />
                <text x={dx + wt / 2} y={dy + dw / 2 + 3} textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#9A4E16">
                  {dr.label}
                </text>
              </g>
            );
          })}

          {/* External Dimension Lines */}
          {/* Top Length */}
          <g stroke="#064C42" fill="#064C42">
            <line x1={px(0)} y1={py(0) - 6} x2={px(0)} y2={py(0) - 34} strokeWidth="0.8" strokeDasharray="2,2" />
            <line x1={px(L)} y1={py(0) - 6} x2={px(L)} y2={py(0) - 34} strokeWidth="0.8" strokeDasharray="2,2" />
            <line x1={px(0)} y1={py(0) - 26} x2={px(L)} y2={py(0) - 26} strokeWidth="1.3" />
            <line x1={px(0) - 4} y1={py(0) - 22} x2={px(0) + 4} y2={py(0) - 30} strokeWidth="1.6" />
            <line x1={px(L) - 4} y1={py(0) - 22} x2={px(L) + 4} y2={py(0) - 30} strokeWidth="1.6" />
            <text x={px(L / 2)} y={py(0) - 32} textAnchor="middle" fontSize="10.5" fontWeight="800" stroke="none">
              Length: {L.toFixed(2)} m
            </text>
            <text x={px(L / 2)} y={py(0) - 10} textAnchor="middle" fontSize="8" fill="#5A6660" stroke="none">
              Rear: {annotations.back_facade_direction}
            </text>
          </g>

          {/* Left Width */}
          <g stroke="#064C42" fill="#064C42">
            <line x1={px(0) - 6} y1={py(0)} x2={px(0) - 38} y2={py(0)} strokeWidth="0.8" strokeDasharray="2,2" />
            <line x1={px(0) - 6} y1={py(W)} x2={px(0) - 38} y2={py(W)} strokeWidth="0.8" strokeDasharray="2,2" />
            <line x1={px(0) - 30} y1={py(0)} x2={px(0) - 30} y2={py(W)} strokeWidth="1.3" />
            <line x1={px(0) - 34} y1={py(0) + 4} x2={px(0) - 26} y2={py(0) - 4} strokeWidth="1.6" />
            <line x1={px(0) - 34} y1={py(W) + 4} x2={px(0) - 26} y2={py(W) - 4} strokeWidth="1.6" />
            <text
              x={px(0) - 42}
              y={py(W / 2)}
              textAnchor="middle"
              fontSize="10.5"
              fontWeight="800"
              stroke="none"
              transform={`rotate(-90 ${px(0) - 42} ${py(W / 2)})`}
            >
              Width: {W.toFixed(2)} m
            </text>
          </g>

          {/* Bottom Facade Orientation Label */}
          <text
            x={px(L / 2)}
            y={py(W) + 32}
            textAnchor="middle"
            fontSize="9.5"
            fontWeight="700"
            fill="#0B6257"
          >
            Primary Front Facade → {annotations.front_facade_direction} ({envelope.orientation_deg}°)
          </text>

          {/* Scale Bar (Bottom-left) */}
          <g transform={`translate(${px(0)}, ${svgH - 22})`}>
            <line x1="0" y1="0" x2={scaleBarM * scale} y2="0" stroke="#064C42" strokeWidth="3" />
            <line x1="0" y1="-5" x2="0" y2="5" stroke="#064C42" strokeWidth="1.6" />
            <line x1={scaleBarM * scale} y1="-5" x2={scaleBarM * scale} y2="5" stroke="#064C42" strokeWidth="1.6" />
            <text x={(scaleBarM * scale) / 2} y="-8" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#064C42">
              {scaleBarM} m
            </text>
            <text x={scaleBarM * scale + 12} y="3" fontSize="8.2" fill="#4B5563" fontWeight="600">
              Wall: {(wallT * 1000).toFixed(0)} mm{insT > 1e-4 ? ` + ${(insT * 1000).toFixed(0)} mm insul.` : ''}
            </text>
          </g>

          {/* North Compass Rose (Top-right) */}
          <g transform={`translate(${northCx}, ${northCy})`}>
            <circle cx="0" cy="0" r="22" fill="#FFFFFF" stroke="#064C42" strokeWidth="1.3" />
            <g transform={`rotate(${northRot})`}>
              <polygon points="0,-16 5,2 0,-2 -5,2" fill="#9A4E16" />
              <polygon points="0,14 4,0 0,3 -4,0" fill="#9CA3AF" />
            </g>
            <text x="0" y="34" textAnchor="middle" fontSize="9.5" fontWeight="800" fill="#064C42">
              N
            </text>
          </g>
        </svg>
      </div>

      {/* Legend & Material Callout Footer */}
      <div className="px-4 py-2.5 bg-white border-t border-[#ECEAE0] flex flex-wrap items-center justify-between gap-2 text-[10.5px] text-gray-700">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center space-x-1">
            <span className="w-3 h-2 bg-[#434C48] border border-gray-800 inline-block" />
            <span><strong>Wall:</strong> {wallMatName} ({(wallT * 1000).toFixed(0)}mm)</span>
          </span>
          <span className="inline-flex items-center space-x-1">
            <span className="w-3 h-2 bg-[#F59E0B] inline-block" />
            <span><strong>Insul:</strong> {insMatName} ({(insT * 1000).toFixed(0)}mm)</span>
          </span>
          <span className="inline-flex items-center space-x-1">
            <span className="w-3 h-2 bg-[#E0F2FE] border border-[#0284C7] inline-block" />
            <span><strong>Glazing:</strong> {windows.length} win (WWR {envelope.wwr_percent}%)</span>
          </span>
        </div>
        <span className="font-semibold text-[#064C42]">
          Roof: {roofMatName} ({envelope.roof_type}, {envelope.roof_pitch_deg}°)
        </span>
      </div>
    </div>
  );
};
