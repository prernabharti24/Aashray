import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import {
  Box,
  Compass,
  Eye,
  EyeOff,
  Minus,
  Plus,
  RotateCcw,
  Ruler,
  Thermometer,
} from 'lucide-react';
import type { ArchitecturalGeometry, MaterialsDB } from '../../types';
import {
  getWallColor,
  getRoofColor,
  getInsulationColor,
  getProceduralWallTexture,
  getProceduralRoofTexture,
  getProceduralWoodTexture,
} from '../design/shelterGeometryBuilder';

interface ArchitecturalViewer3DProps {
  geometry: ArchitecturalGeometry;
  materials?: MaterialsDB;
  surfaceTemps?: Record<string, number> | null;
  tempRange?: { min_c?: number; max_c?: number } | null;
  title?: string;
  heightClass?: string;
  variant?: 'default' | 'studio';
  onBuildingGroupChange?: (group: THREE.Group | null) => void;
}

type CameraPreset = 'iso' | 'top' | 'front' | 'side';

function createTextSprite(text: string, color = '#064C42'): THREE.Sprite {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = 'rgba(255,255,255,0.92)';
  ctx.strokeStyle = color;
  ctx.lineWidth = 4;
  ctx.roundRect(8, 8, 240, 48, 12);
  ctx.fill();
  ctx.stroke();
  ctx.font = 'bold 26px system-ui, sans-serif';
  ctx.fillStyle = color;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, 128, 33);
  const tex = new THREE.CanvasTexture(canvas);
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(1.5, 0.38, 1);
  return sprite;
}

/**
 * Synchronized Three.js 3D Architectural Viewer built DIRECTLY from the canonical
 * `ArchitecturalGeometry` JSON shared with FloorPlan2D and Elmer FEM meshing.
 * Every wall has true thickness, real pierced openings for doors/windows,
 * exact interior partitions, floor slab, insulation lining, and roof geometry.
 */
export const ArchitecturalViewer3D: React.FC<ArchitecturalViewer3DProps> = ({
  geometry,
  surfaceTemps,
  tempRange,
  title,
  heightClass = 'h-[400px]',
  variant = 'default',
  onBuildingGroupChange,
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const roofGroupRef = useRef<THREE.Group | null>(null);
  const dimGroupRef = useRef<THREE.Group | null>(null);
  const buildingGroupRef = useRef<THREE.Group | null>(null);

  const [showRoof, setShowRoof] = useState(true);
  const [showDimensions, setShowDimensions] = useState(true);
  const [showContours, setShowContours] = useState(Boolean(surfaceTemps && Object.keys(surfaceTemps).length > 0));
  const [cameraPreset, setCameraPreset] = useState<CameraPreset>('iso');

  const env = geometry.envelope;
  const maxSpan = Math.max(env.length_m, env.width_m, env.height_m + 1.5);

  const applyCameraPreset = (preset: CameraPreset) => {
    setCameraPreset(preset);
    const cam = cameraRef.current;
    const ctrl = controlsRef.current;
    if (!cam || !ctrl) return;
    const cy = env.height_m * 0.5 + env.floor_thickness_m;
    const d = Math.max(6.5, maxSpan * 1.65);
    if (preset === 'top') {
      cam.position.set(0.01, d * 1.15, 0.01);
    } else if (preset === 'front') {
      cam.position.set(0, cy + 0.6, d * 1.1);
    } else if (preset === 'side') {
      cam.position.set(d * 1.1, cy + 0.6, 0);
    } else {
      cam.position.set(d * 0.78, d * 0.58, d * 0.85);
    }
    ctrl.target.set(0, cy, 0);
    ctrl.update();
  };

  const handleZoom = (factor: number) => {
    const cam = cameraRef.current;
    const ctrl = controlsRef.current;
    if (!cam || !ctrl) return;
    const offset = cam.position.clone().sub(ctrl.target);
    const nextLen = Math.max(2.2, Math.min(42, offset.length() * factor));
    offset.setLength(nextLen);
    cam.position.copy(ctrl.target.clone().add(offset));
    ctrl.update();
  };

  const showRoofRef = useRef<boolean>(showRoof);
  const showDimensionsRef = useRef<boolean>(showDimensions);

  useEffect(() => {
    showRoofRef.current = showRoof;
    if (roofGroupRef.current) roofGroupRef.current.visible = showRoof;
  }, [showRoof]);

  useEffect(() => {
    showDimensionsRef.current = showDimensions;
    if (dimGroupRef.current) dimGroupRef.current.visible = showDimensions;
  }, [showDimensions]);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const width = mount.clientWidth || 560;
    const height = mount.clientHeight || 400;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf4f2e9);

    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 120);
    const d = Math.max(6.5, maxSpan * 1.65);
    const cy = env.height_m * 0.5 + env.floor_thickness_m;
    camera.position.set(d * 0.78, d * 0.58, d * 0.85);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    while (mount.firstChild) mount.removeChild(mount.firstChild);
    mount.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.07;
    controls.enablePan = true;
    controls.minDistance = 2.2;
    controls.maxDistance = 42;
    controls.target.set(0, cy, 0);
    controlsRef.current = controls;

    // Architectural studio lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.82));
    const sun = new THREE.DirectionalLight(0xfff7e2, 1.35);
    sun.position.set(maxSpan * 1.4, maxSpan * 1.8, maxSpan * 1.2);
    sun.castShadow = true;
    sun.shadow.mapSize.width = 1024;
    sun.shadow.mapSize.height = 1024;
    sun.shadow.camera.left = -12;
    sun.shadow.camera.right = 12;
    sun.shadow.camera.top = 12;
    sun.shadow.camera.bottom = -12;
    scene.add(sun);

    const fill = new THREE.DirectionalLight(0xdcebf7, 0.45);
    fill.position.set(-maxSpan, maxSpan * 0.8, -maxSpan);
    scene.add(fill);

    // Subtle ground & architectural grid
    const gridSize = Math.max(16, Math.ceil(maxSpan * 2.4));
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(gridSize, gridSize),
      new THREE.MeshStandardMaterial({ color: 0xeae6d9, roughness: 0.95 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);

    const grid = new THREE.GridHelper(gridSize, gridSize, 0x0b6257, 0xd4d0c1);
    grid.position.y = 0.005;
    scene.add(grid);

    // Coordinate mapping: shelter origin (0,0,0) -> centered at (-L/2, 0, -W/2)
    const L = env.length_m;
    const W = env.width_m;
    const H = env.height_m;
    const floorT = env.floor_thickness_m;
    const roofT = env.roof_thickness_m;
    const insT = env.insulation_thickness_m || 0;
    const ridgeH = env.roof_ridge_height_m || 0;
    const overhang = env.roof_overhang_m || 0.35;

    const building = new THREE.Group();
    // Apply exact shelter orientation clockwise around Y if desired, keeping front labeled
    building.position.set(-L / 2, 0, -W / 2);

    // Real Elmer thermal color mapping helper
    const tempToColor = (temp: number): THREE.Color => {
      const vals = surfaceTemps ? Object.values(surfaceTemps) : [0, 30];
      const minC = tempRange?.min_c ?? Math.min(...vals);
      const maxC = tempRange?.max_c ?? Math.max(...vals);
      const t = Math.max(0, Math.min(1, (temp - minC) / Math.max(0.5, maxC - minC)));
      const stops = [
        new THREE.Color(0x1d4ed8),
        new THREE.Color(0x06b6d4),
        new THREE.Color(0x22c55e),
        new THREE.Color(0xf59e0b),
        new THREE.Color(0xdc2626),
      ];
      const s = t * (stops.length - 1);
      const i = Math.min(stops.length - 2, Math.floor(s));
      return stops[i].clone().lerp(stops[i + 1], s - i);
    };

    const wallBaseHex = getWallColor(geometry.materials.wall_material_id);
    const roofBaseHex = getRoofColor(geometry.materials.roof_material_id);
    const insBaseHex = getInsulationColor(geometry.materials.insulation_id);

    const makeWallMat = (facade: string, isPartition = false) => {
      const useContour = showContours && surfaceTemps && !isPartition;
      let tVal: number | undefined;
      if (useContour && surfaceTemps) {
        if (facade === 'front') tVal = surfaceTemps.south_wall;
        else if (facade === 'back') tVal = surfaceTemps.north_wall;
        else if (facade === 'left') tVal = surfaceTemps.west_wall;
        else if (facade === 'right') tVal = surfaceTemps.east_wall;
      }
      if (tVal !== undefined) {
        const c = tempToColor(tVal);
        return new THREE.MeshStandardMaterial({
          color: c,
          emissive: c,
          emissiveIntensity: 0.14,
          roughness: 0.7,
        });
      }
      return new THREE.MeshStandardMaterial({
        color: isPartition ? 0xd9d4c7 : wallBaseHex,
        map: isPartition ? undefined : getProceduralWallTexture(geometry.materials.wall_material_id, wallBaseHex),
        roughness: 0.85,
      });
    };

    const roofMat = (() => {
      if (showContours && surfaceTemps?.roof !== undefined) {
        const c = tempToColor(surfaceTemps.roof);
        return new THREE.MeshStandardMaterial({
          color: c,
          emissive: c,
          emissiveIntensity: 0.16,
          roughness: 0.6,
        });
      }
      return new THREE.MeshStandardMaterial({
        color: roofBaseHex,
        map: getProceduralRoofTexture(geometry.materials.roof_material_id, roofBaseHex),
        roughness: 0.68,
        metalness: geometry.materials.roof_material_id === 'cgi_sheet' ? 0.55 : 0.1,
      });
    })();

    const slabMat = new THREE.MeshStandardMaterial({ color: 0x625d54, roughness: 0.92 });
    const insMat = new THREE.MeshStandardMaterial({ color: insBaseHex, roughness: 0.78 });
    const frameMat = new THREE.MeshStandardMaterial({ color: 0x292524, roughness: 0.48, metalness: 0.25 });
    const woodMat = new THREE.MeshStandardMaterial({ map: getProceduralWoodTexture(), roughness: 0.68 });
    const glassMat = new THREE.MeshPhysicalMaterial({
      color: 0x9fd3f2,
      transparent: true,
      opacity: 0.48,
      roughness: 0.08,
      metalness: 0.35,
      clearcoat: 1.0,
    });

    // 1. Floor plinth slab
    const slab = new THREE.Mesh(new THREE.BoxGeometry(L + 0.18, floorT, W + 0.18), slabMat);
    slab.position.set(L / 2, floorT / 2, W / 2);
    slab.receiveShadow = true;
    slab.castShadow = true;
    building.add(slab);

    // 2. Walls extruded WITH REAL PIERCED HOLES for doors & windows!
    const { walls, doors, windows } = geometry;

    for (const wl of walls) {
      if (wl.is_open) {
        // Open front structural colonnade for Transit / Bus Shelter
        const colH = wl.height_m;
        [0.08, 0.5, 0.92].forEach(t => {
          const col = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, colH, 14), frameMat);
          col.position.set(wl.x + wl.length_m * t, floorT + colH / 2, wl.z + wl.thickness_m / 2);
          col.castShadow = true;
          building.add(col);
        });
        continue;
      }

      const isXWall = wl.axis === 'x';
      const span = isXWall ? wl.length_m : wl.thickness_m;
      const thick = isXWall ? wl.thickness_m : wl.length_m;
      const wHeight = wl.height_m;

      const shape = new THREE.Shape();
      shape.moveTo(0, 0);
      shape.lineTo(span, 0);
      shape.lineTo(span, wHeight);
      shape.lineTo(0, wHeight);
      shape.closePath();

      // Carve matching windows from the exact canonical geometry
      if (wl.role !== 'partition') {
        windows
          .filter(win => win.facade === wl.facade)
          .forEach(win => {
            const localPos = isXWall ? win.x - wl.x : win.z - wl.z;
            const hole = new THREE.Path();
            const x0 = Math.max(0.08, localPos);
            const x1 = Math.min(span - 0.08, localPos + win.width_m);
            const y0 = Math.max(0.15, win.sill_height_m);
            const y1 = Math.min(wHeight - 0.12, y0 + win.height_m);
            if (x1 > x0 + 0.1 && y1 > y0 + 0.1) {
              hole.moveTo(x0, y0);
              hole.lineTo(x1, y0);
              hole.lineTo(x1, y1);
              hole.lineTo(x0, y1);
              hole.closePath();
              shape.holes.push(hole);
            }
          });

        doors
          .filter(dr => dr.facade === wl.facade)
          .forEach(dr => {
            const localPos = isXWall ? dr.x - wl.x : dr.z - wl.z;
            const hole = new THREE.Path();
            const x0 = Math.max(0.05, localPos);
            const x1 = Math.min(span - 0.05, localPos + dr.width_m);
            const y1 = Math.min(wHeight - 0.1, dr.height_m);
            if (x1 > x0 + 0.2 && y1 > 0.5) {
              hole.moveTo(x0, 0);
              hole.lineTo(x1, 0);
              hole.lineTo(x1, y1);
              hole.lineTo(x0, y1);
              hole.closePath();
              shape.holes.push(hole);
            }
          });
      }

      const extrudeGeo = new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: false });
      const wallMesh = new THREE.Mesh(extrudeGeo, makeWallMat(wl.facade, wl.role === 'partition'));
      wallMesh.castShadow = true;
      wallMesh.receiveShadow = true;

      if (isXWall) {
        wallMesh.position.set(wl.x, wl.y_bottom_m, wl.z);
      } else {
        // Extrude depth along +X by rotating -PI/2 around Y
        wallMesh.rotation.y = -Math.PI / 2;
        wallMesh.position.set(wl.x + thick, wl.y_bottom_m, wl.z);
      }
      building.add(wallMesh);

      // Visible interior insulation lining band on top edge when roof is hidden
      if (wl.has_insulation && insT > 1e-4 && wl.role === 'exterior') {
        const bandH = 0.03;
        let band: THREE.Mesh;
        if (wl.facade === 'back') {
          band = new THREE.Mesh(new THREE.BoxGeometry(wl.length_m - 0.02, bandH, insT), insMat);
          band.position.set(wl.x + wl.length_m / 2, floorT + H + bandH / 2, wl.z + wl.thickness_m - insT / 2);
        } else if (wl.facade === 'front') {
          band = new THREE.Mesh(new THREE.BoxGeometry(wl.length_m - 0.02, bandH, insT), insMat);
          band.position.set(wl.x + wl.length_m / 2, floorT + H + bandH / 2, wl.z + insT / 2);
        } else if (wl.facade === 'left') {
          band = new THREE.Mesh(new THREE.BoxGeometry(insT, bandH, wl.thickness_m), insMat);
          band.position.set(wl.x + wl.length_m - insT / 2, floorT + H + bandH / 2, wl.z + wl.thickness_m / 2);
        } else {
          band = new THREE.Mesh(new THREE.BoxGeometry(insT, bandH, wl.thickness_m), insMat);
          band.position.set(wl.x + insT / 2, floorT + H + bandH / 2, wl.z + wl.thickness_m / 2);
        }
        building.add(band);
      }
    }

    // 3. Recessed Architectural Windows (frame + glass + mullions + sill)
    const wallTotT = env.total_wall_thickness_m;
    windows.forEach(win => {
      const wg = new THREE.Group();
      const isHoriz = win.facade === 'front' || win.facade === 'back';
      const ww = win.width_m;
      const wh = win.height_m;
      const fThick = 0.055;
      const fDepth = wallTotT * 0.65;

      const pane = new THREE.Mesh(new THREE.PlaneGeometry(ww - 0.04, wh - 0.04), glassMat);
      wg.add(pane);
      const vMul = new THREE.Mesh(new THREE.BoxGeometry(0.03, wh, 0.04), frameMat);
      wg.add(vMul);
      const hMul = new THREE.Mesh(new THREE.BoxGeometry(ww, 0.03, 0.04), frameMat);
      wg.add(hMul);

      // Frame perimeter
      const top = new THREE.Mesh(new THREE.BoxGeometry(ww, fThick, fDepth), frameMat);
      top.position.y = wh / 2 - fThick / 2;
      wg.add(top);
      const bot = new THREE.Mesh(new THREE.BoxGeometry(ww, fThick, fDepth), frameMat);
      bot.position.y = -wh / 2 + fThick / 2;
      wg.add(bot);
      const lf = new THREE.Mesh(new THREE.BoxGeometry(fThick, wh, fDepth), frameMat);
      lf.position.x = -ww / 2 + fThick / 2;
      wg.add(lf);
      const rt = new THREE.Mesh(new THREE.BoxGeometry(fThick, wh, fDepth), frameMat);
      rt.position.x = ww / 2 - fThick / 2;
      wg.add(rt);

      const sill = new THREE.Mesh(new THREE.BoxGeometry(ww + 0.14, 0.04, wallTotT + 0.10), slabMat);
      sill.position.y = -wh / 2 - 0.015;
      wg.add(sill);

      const cyWin = floorT + win.sill_height_m + wh / 2;
      if (isHoriz) {
        wg.position.set(win.x + ww / 2, cyWin, win.z + wallTotT / 2);
      } else {
        wg.rotation.y = Math.PI / 2;
        wg.position.set(win.x + wallTotT / 2, cyWin, win.z + ww / 2);
      }
      building.add(wg);
    });

    // 4. Recessed Doors (frame + solid timber leaf + handle)
    doors.forEach(dr => {
      const dg = new THREE.Group();
      const dw = dr.width_m;
      const dh = dr.height_m;
      const leaf = new THREE.Mesh(new THREE.BoxGeometry(dw - 0.06, dh - 0.04, 0.045), woodMat);
      leaf.castShadow = true;
      dg.add(leaf);
      const handle = new THREE.Mesh(
        new THREE.SphereGeometry(0.032, 10, 10),
        new THREE.MeshStandardMaterial({ color: 0xd4af37, metalness: 0.9, roughness: 0.25 })
      );
      handle.position.set(dr.hinge === 'right' ? -dw * 0.34 : dw * 0.34, -0.05, 0.04);
      dg.add(handle);

      const top = new THREE.Mesh(new THREE.BoxGeometry(dw, 0.07, wallTotT + 0.04), frameMat);
      top.position.y = dh / 2 - 0.035;
      dg.add(top);

      if (dr.facade === 'front' || dr.facade === 'back') {
        dg.position.set(dr.x + dw / 2, floorT + dh / 2, dr.z + wallTotT / 2);
      } else {
        dg.rotation.y = Math.PI / 2;
        dg.position.set(dr.x + wallTotT / 2, floorT + dh / 2, dr.z + dw / 2);
      }
      building.add(dg);
    });

    // Integrated Transit Shelter Bench
    if (geometry.typology === 'transit') {
      const bench = new THREE.Mesh(new THREE.BoxGeometry(L * 0.78, 0.45, 0.48), woodMat);
      bench.position.set(L / 2, floorT + 0.225, wallTotT + 0.28);
      bench.castShadow = true;
      building.add(bench);
    }

    // 5. Roof Group (toggleable!)
    const roofGroup = new THREE.Group();
    const yRoofBase = floorT + H;
    if (env.roof_type === 'gable' && ridgeH > 0.05) {
      const shape = new THREE.Shape();
      shape.moveTo(-W / 2 - overhang, 0);
      shape.lineTo(0, ridgeH);
      shape.lineTo(W / 2 + overhang, 0);
      shape.lineTo(W / 2 + overhang, roofT * 0.75);
      shape.lineTo(0, ridgeH + roofT * 0.85);
      shape.lineTo(-W / 2 - overhang, roofT * 0.75);
      shape.closePath();

      const rGeo = new THREE.ExtrudeGeometry(shape, { depth: L + 2 * overhang, bevelEnabled: false });
      rGeo.center();
      const rMesh = new THREE.Mesh(rGeo, roofMat);
      rMesh.rotation.y = Math.PI / 2;
      rMesh.position.set(L / 2, yRoofBase + (ridgeH + roofT * 0.85) / 2 - 0.04, W / 2);
      rMesh.castShadow = true;
      rMesh.receiveShadow = true;
      roofGroup.add(rMesh);

      // Gable end triangular fill walls
      const triShape = new THREE.Shape();
      triShape.moveTo(-W / 2, 0);
      triShape.lineTo(0, ridgeH);
      triShape.lineTo(W / 2, 0);
      triShape.closePath();
      const triGeo = new THREE.ExtrudeGeometry(triShape, { depth: wallTotT, bevelEnabled: false });
      triGeo.center();
      const gLeft = new THREE.Mesh(triGeo, makeWallMat('left'));
      gLeft.rotation.y = Math.PI / 2;
      gLeft.position.set(wallTotT / 2, yRoofBase + ridgeH / 2, W / 2);
      roofGroup.add(gLeft);
      const gRight = new THREE.Mesh(triGeo, makeWallMat('right'));
      gRight.rotation.y = Math.PI / 2;
      gRight.position.set(L - wallTotT / 2, yRoofBase + ridgeH / 2, W / 2);
      roofGroup.add(gRight);
    } else if (env.roof_type === 'shed') {
      const rMesh = new THREE.Mesh(
        new THREE.BoxGeometry(L + 2 * overhang, Math.max(0.14, roofT), W + 2 * overhang),
        roofMat
      );
      rMesh.position.set(L / 2, yRoofBase + Math.max(0.14, roofT) / 2 + 0.08, W / 2);
      rMesh.rotation.x = 0.09;
      rMesh.castShadow = true;
      rMesh.receiveShadow = true;
      roofGroup.add(rMesh);
    } else {
      const rMesh = new THREE.Mesh(
        new THREE.BoxGeometry(L + 2 * overhang, Math.max(0.12, roofT), W + 2 * overhang),
        roofMat
      );
      rMesh.position.set(L / 2, yRoofBase + Math.max(0.12, roofT) / 2, W / 2);
      rMesh.castShadow = true;
      rMesh.receiveShadow = true;
      roofGroup.add(rMesh);
    }
    roofGroup.visible = showRoofRef.current;
    roofGroupRef.current = roofGroup;
    building.add(roofGroup);

    // 6. Dimension lines & North indicator (toggleable!)
    const dimGroup = new THREE.Group();
    const dimLineMat = new THREE.LineBasicMaterial({ color: 0x064c42 });

    // Length line along front
    const lPts = [new THREE.Vector3(0, 0.05, W + 0.65), new THREE.Vector3(L, 0.05, W + 0.65)];
    dimGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(lPts), dimLineMat));
    const lLabel = createTextSprite(`L = ${L.toFixed(2)} m`);
    lLabel.position.set(L / 2, 0.35, W + 0.72);
    dimGroup.add(lLabel);

    // Width line along right
    const wPts = [new THREE.Vector3(L + 0.65, 0.05, 0), new THREE.Vector3(L + 0.65, 0.05, W)];
    dimGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(wPts), dimLineMat));
    const wLabel = createTextSprite(`W = ${W.toFixed(2)} m`);
    wLabel.position.set(L + 0.9, 0.35, W / 2);
    dimGroup.add(wLabel);

    // Height line at front-left corner
    const hPts = [new THREE.Vector3(-0.45, floorT, W + 0.35), new THREE.Vector3(-0.45, floorT + H, W + 0.35)];
    dimGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(hPts), dimLineMat));
    const hLabel = createTextSprite(`H = ${H.toFixed(2)} m`, '#9A4E16');
    hLabel.position.set(-0.9, floorT + H / 2, W + 0.35);
    dimGroup.add(hLabel);

    // North arrow aligned identically with FloorPlan2D
    const nRad = ((geometry.annotations.north_arrow_rotation_deg || 0) * Math.PI) / 180;
    const nDir = new THREE.Vector3(Math.sin(nRad), 0, -Math.cos(nRad));
    const nArrow = new THREE.ArrowHelper(nDir, new THREE.Vector3(-0.8, 0.12, -0.8), 1.4, 0x9a4e16, 0.35, 0.25);
    dimGroup.add(nArrow);
    const nLabel = createTextSprite('NORTH', '#9A4E16');
    nLabel.position.set(-0.8 + nDir.x * 1.8, 0.32, -0.8 + nDir.z * 1.8);
    nLabel.scale.set(1.0, 0.26, 1);
    dimGroup.add(nLabel);

    dimGroup.visible = showDimensionsRef.current;
    dimGroupRef.current = dimGroup;
    building.add(dimGroup);

    scene.add(building);
    buildingGroupRef.current = building;
    onBuildingGroupChange?.(building);

    let rafId = 0;
    const animate = () => {
      rafId = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    const handleResize = () => {
      if (!mount) return;
      const nw = mount.clientWidth || 560;
      const nh = mount.clientHeight || 400;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      onBuildingGroupChange?.(null);
      buildingGroupRef.current = null;
      window.removeEventListener('resize', handleResize);
      cancelAnimationFrame(rafId);
      controls.dispose();
      renderer.dispose();
      if (mount.contains(renderer.domElement)) mount.removeChild(renderer.domElement);
    };
  }, [geometry, showContours, surfaceTemps, tempRange, maxSpan, env]);

  const hasContours = Boolean(surfaceTemps && Object.keys(surfaceTemps).length > 0);

  const isStudio = variant === 'studio';

  return (
    <div className="bg-white rounded-2xl border border-[#DFDCCE] overflow-hidden shadow-xs flex flex-col h-full">
      {/* Header & View Controls */}
      <div className="px-4 py-2.5 bg-[#064C42] text-white flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center space-x-2">
          <Box className="w-4 h-4 text-[#FFF2A8]" />
          {isStudio ? (
            <span className="text-xs font-bold tracking-wide text-white">3D Preview</span>
          ) : (
            <>
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#FFF2A8]">
                3D Synchronized Model
              </span>
              <span className="text-white/40">•</span>
              <span className="text-xs font-semibold truncate">
                {title || `${geometry.shelter_type} (${geometry.design_version.toUpperCase()})`}
              </span>
            </>
          )}
        </div>

        <div className="flex items-center space-x-1.5">
          {(['iso', 'top', 'front', 'side'] as CameraPreset[]).map(p => (
            <button
              key={p}
              type="button"
              onClick={() => applyCameraPreset(p)}
              className={`px-2.5 py-1 rounded-full text-[11px] font-bold capitalize transition-colors cursor-pointer ${
                cameraPreset === p
                  ? 'bg-white text-[#064C42]'
                  : 'bg-white/10 text-white hover:bg-white/20'
              }`}
            >
              {p}
            </button>
          ))}
          {isStudio && (
            <button
              type="button"
              onClick={() => setShowRoof(v => !v)}
              className="ml-1 inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-white/15 hover:bg-white/25 text-[11px] font-bold text-white cursor-pointer"
              title="Toggle roof visibility"
            >
              <span>Roof</span>
              <span
                className={`w-6 h-3.5 rounded-full p-0.5 transition-colors flex items-center ${
                  showRoof ? 'bg-[#FFF2A8] justify-end' : 'bg-white/30 justify-start'
                }`}
              >
                <span className="w-2.5 h-2.5 rounded-full bg-[#064C42]" />
              </span>
            </button>
          )}
        </div>
      </div>

      {/* Three.js Canvas */}
      <div className={`relative w-full flex-1 ${heightClass} bg-[#F4F2E9]`}>
        <div ref={mountRef} className="w-full h-full" />

        {isStudio && (
          <div className="absolute top-3 left-3 flex flex-col bg-white/95 backdrop-blur-xs border border-[#DFDCCE] rounded-xl shadow-sm overflow-hidden">
            <button
              type="button"
              onClick={() => handleZoom(0.82)}
              className="p-2 text-[#064C42] hover:bg-[#FAF8F2] border-b border-[#ECEAE0] cursor-pointer"
              title="Zoom In"
            >
              <Plus className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => handleZoom(1.22)}
              className="p-2 text-[#064C42] hover:bg-[#FAF8F2] border-b border-[#ECEAE0] cursor-pointer"
              title="Zoom Out"
            >
              <Minus className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => applyCameraPreset('iso')}
              className="p-2 text-[#064C42] hover:bg-[#FAF8F2] cursor-pointer"
              title="Reset Camera"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Subtle interactive hint */}
        <div className="absolute bottom-2 left-2 px-2.5 py-1 rounded-lg bg-white/85 backdrop-blur-xs border border-[#DFDCCE] text-[10px] text-[#064C42] font-semibold pointer-events-none flex items-center space-x-1.5">
          <Compass className="w-3 h-3 text-[#9A4E16]" />
          <span>Drag: Rotate · Scroll: Zoom · Right-drag: Pan</span>
        </div>
      </div>

      {/* Toggles Footer (default variant only; studio puts Roof in header) */}
      {!isStudio && (
        <div className="px-4 py-2 bg-white border-t border-[#ECEAE0] flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowRoof(v => !v)}
              className={`px-2.5 py-1 rounded-lg border font-bold inline-flex items-center space-x-1 cursor-pointer ${
                showRoof
                  ? 'bg-[#E6F2E7] border-[#064C42]/30 text-[#064C42]'
                  : 'bg-[#FAF8F2] border-[#D5D3C5] text-gray-600'
              }`}
            >
              {showRoof ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
              <span>Roof</span>
            </button>

            <button
              type="button"
              onClick={() => setShowDimensions(v => !v)}
              className={`px-2.5 py-1 rounded-lg border font-bold inline-flex items-center space-x-1 cursor-pointer ${
                showDimensions
                  ? 'bg-[#E6F2E7] border-[#064C42]/30 text-[#064C42]'
                  : 'bg-[#FAF8F2] border-[#D5D3C5] text-gray-600'
              }`}
            >
              <Ruler className="w-3 h-3" />
              <span>Dimensions</span>
            </button>

            {hasContours && (
              <button
                type="button"
                onClick={() => setShowContours(v => !v)}
                className={`px-2.5 py-1 rounded-lg border font-bold inline-flex items-center space-x-1 cursor-pointer ${
                  showContours
                    ? 'bg-[#9A4E16] border-[#9A4E16] text-white'
                    : 'bg-[#FAF8F2] border-[#D5D3C5] text-[#9A4E16]'
                }`}
              >
                <Thermometer className="w-3 h-3" />
                <span>Elmer Contours</span>
              </button>
            )}
          </div>

          <span className="text-[10px] font-mono text-gray-500">
            {geometry.rooms.length} zones · {geometry.doors.length} door(s) · {geometry.windows.length} window(s)
          </span>
        </div>
      )}
    </div>
  );
};
