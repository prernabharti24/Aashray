import * as THREE from 'three';
import type { ShelterDesign, MaterialsDB } from '../../types';

export interface SurfaceData {
  id: string;
  name: string;
  normal: THREE.Vector3; // in shelter local space
  area_m2: number;
  mesh: THREE.Mesh;
  baseColor: number;
}

export interface OpeningData {
  id: string;
  type: 'door' | 'window' | 'vent';
  position: THREE.Vector3; // in world space relative to shelter group
  normal: THREE.Vector3; // outward normal vector
  width: number;
  height: number;
  isExposedToRain: boolean;
  mesh: THREE.Mesh;
}

export interface ShelterGeometryResult {
  group: THREE.Group;
  surfaces: SurfaceData[];
  openings: OpeningData[];
  roofHeight: number;
  roofBoundingBox: THREE.Box3;
  waterFlowPaths: THREE.Vector3[][];
  gutterPoints: THREE.Vector3[];
  snowMesh: THREE.Group | null;
  cutawayGroup: THREE.Group | null;
  heatLossMeshGroup: THREE.Group | null;
  drainageRunoffGroup: THREE.Group | null;
}

// ============================================================================
// PROCEDURAL ARCHITECTURAL TEXTURE GENERATORS
// In Three.js, procedural canvas textures provide rich surface micro-detail,
// authentic material character, and work completely offline in all environments.
// ============================================================================

const textureCache = new Map<string, THREE.CanvasTexture>();

/**
 * Generates high-detail procedural canvas textures for wall materials.
 */
export function getProceduralWallTexture(wallId: string, baseHex: number): THREE.CanvasTexture {
  const cacheKey = `wall_${wallId}_${baseHex}`;
  if (textureCache.has(cacheKey)) {
    return textureCache.get(cacheKey)!;
  }

  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d')!;

  // Base fill
  const baseColor = new THREE.Color(baseHex);
  const r = Math.round(baseColor.r * 255);
  const g = Math.round(baseColor.g * 255);
  const b = Math.round(baseColor.b * 255);
  ctx.fillStyle = `rgb(${r},${g},${b})`;
  ctx.fillRect(0, 0, 512, 512);

  if (wallId === 'rammed_earth') {
    // Rammed Earth: Distinct horizontal strata / compaction lift layers
    const layerCount = 18;
    const layerH = 512 / layerCount;
    for (let i = 0; i < layerCount; i++) {
      const y = i * layerH;
      const variation = (Math.sin(i * 1.7) * 0.15 + (Math.random() - 0.5) * 0.1);
      const lr = Math.min(255, Math.max(0, Math.round(r * (1 + variation * 0.8))));
      const lg = Math.min(255, Math.max(0, Math.round(g * (1 + variation * 0.6))));
      const lb = Math.min(255, Math.max(0, Math.round(b * (1 + variation * 0.4))));
      ctx.fillStyle = `rgba(${lr},${lg},${lb}, 0.85)`;
      ctx.fillRect(0, y, 512, layerH);

      // Fine compaction line
      ctx.strokeStyle = `rgba(${Math.round(r * 0.7)},${Math.round(g * 0.7)},${Math.round(b * 0.7)}, 0.4)`;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(0, y + layerH);
      for (let x = 0; x <= 512; x += 16) {
        ctx.lineTo(x, y + layerH + (Math.sin(x * 0.05 + i) * 1.5));
      }
      ctx.stroke();
    }
    // Mineral speckles
    addNoiseSpeckles(ctx, 1200, 512, 512, 0.15);

  } else if (wallId === 'cseb_blocks') {
    // CSEB: Compressed Stabilized Earth Blocks (staggered running bond)
    const blockW = 64;
    const blockH = 32;
    const rows = 512 / blockH;

    for (let row = 0; row < rows; row++) {
      const y = row * blockH;
      const xOffset = (row % 2) * (blockW / 2);
      for (let col = -1; col < (512 / blockW) + 1; col++) {
        const x = col * blockW + xOffset;
        const blockTone = 0.92 + (Math.sin(row * 3 + col * 5) * 0.08);
        ctx.fillStyle = `rgb(${Math.round(r * blockTone)},${Math.round(g * blockTone)},${Math.round(b * blockTone)})`;
        ctx.fillRect(x + 1, y + 1, blockW - 2, blockH - 2);

        // Mortar joint
        ctx.strokeStyle = 'rgba(70, 60, 50, 0.35)';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x, y, blockW, blockH);
      }
    }
    addNoiseSpeckles(ctx, 800, 512, 512, 0.1);

  } else if (wallId === 'local_stone') {
    // Local Rubble / Granite Masonry: Irregular ashlar stone pattern
    const stoneRows = 12;
    const rowH = 512 / stoneRows;
    for (let row = 0; row < stoneRows; row++) {
      const y = row * rowH;
      let currX = 0;
      while (currX < 512) {
        const stoneW = 35 + ((Math.sin(row * 2 + currX) + 1) * 25);
        const stoneTone = 0.85 + (Math.sin(row * 7 + currX * 3) * 0.15);
        ctx.fillStyle = `rgb(${Math.round(r * stoneTone)},${Math.round(g * stoneTone)},${Math.round(b * stoneTone)})`;
        ctx.fillRect(currX + 1.5, y + 1.5, stoneW - 3, rowH - 3);

        ctx.strokeStyle = 'rgba(40, 40, 45, 0.45)';
        ctx.lineWidth = 2.0;
        ctx.strokeRect(currX, y, stoneW, rowH);
        currX += stoneW;
      }
    }
    addNoiseSpeckles(ctx, 1500, 512, 512, 0.2);

  } else if (wallId === 'red_brick') {
    // Red Brick: Traditional modular brick courses with mortar
    const brickW = 48;
    const brickH = 20;
    const rows = 512 / brickH;
    for (let row = 0; row < rows; row++) {
      const y = row * brickH;
      const xOffset = (row % 2) * (brickW / 2);
      for (let col = -1; col < (512 / brickW) + 1; col++) {
        const x = col * brickW + xOffset;
        const bTone = 0.9 + (Math.sin(row * 4 + col * 9) * 0.12);
        ctx.fillStyle = `rgb(${Math.round(r * bTone)},${Math.round(g * bTone)},${Math.round(b * bTone)})`;
        ctx.fillRect(x + 1, y + 1, brickW - 2, brickH - 2);

        ctx.strokeStyle = 'rgba(215, 210, 195, 0.7)'; // Light mortar
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x, y, brickW, brickH);
      }
    }

  } else {
    // Adobe Mud / Plaster: Organic stippling, straw flecks, soft trowel marks
    addNoiseSpeckles(ctx, 3500, 512, 512, 0.15);

    // Organic straw fiber inclusions
    ctx.strokeStyle = 'rgba(215, 175, 105, 0.45)';
    ctx.lineWidth = 1.2;
    for (let f = 0; f < 180; f++) {
      const fx = Math.random() * 512;
      const fy = Math.random() * 512;
      const fl = 8 + Math.random() * 14;
      const fa = Math.random() * Math.PI;
      ctx.beginPath();
      ctx.moveTo(fx, fy);
      ctx.lineTo(fx + Math.cos(fa) * fl, fy + Math.sin(fa) * fl);
      ctx.stroke();
    }
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(2, 2);
  textureCache.set(cacheKey, texture);
  return texture;
}

/**
 * Generates procedural textures for roof coverings.
 */
export function getProceduralRoofTexture(roofId: string, baseHex: number): THREE.CanvasTexture {
  const cacheKey = `roof_${roofId}_${baseHex}`;
  if (textureCache.has(cacheKey)) {
    return textureCache.get(cacheKey)!;
  }

  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d')!;

  const baseColor = new THREE.Color(baseHex);
  const r = Math.round(baseColor.r * 255);
  const g = Math.round(baseColor.g * 255);
  const b = Math.round(baseColor.b * 255);

  ctx.fillStyle = `rgb(${r},${g},${b})`;
  ctx.fillRect(0, 0, 512, 512);

  if (roofId === 'cgi_sheet') {
    // Corrugated Galvanized Iron: Regular alternating flute ridges
    const ridgeW = 16;
    for (let x = 0; x < 512; x += ridgeW) {
      // Highlight side
      const grad = ctx.createLinearGradient(x, 0, x + ridgeW, 0);
      grad.addColorStop(0, `rgb(${Math.min(255, r + 45)},${Math.min(255, g + 45)},${Math.min(255, b + 50)})`);
      grad.addColorStop(0.5, `rgb(${r},${g},${b})`);
      grad.addColorStop(1, `rgb(${Math.max(0, r - 35)},${Math.max(0, g - 35)},${Math.max(0, b - 35)})`);
      ctx.fillStyle = grad;
      ctx.fillRect(x, 0, ridgeW, 512);
    }
  } else if (roofId === 'thatch_bamboo') {
    // Thatch: Dense layered reed and straw fiber lines
    ctx.strokeStyle = 'rgba(180, 140, 70, 0.45)';
    ctx.lineWidth = 1.2;
    for (let y = 0; y < 512; y += 8) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      for (let x = 0; x <= 512; x += 24) {
        ctx.lineTo(x, y + (Math.sin(x * 0.1) * 3));
      }
      ctx.stroke();
    }
    addNoiseSpeckles(ctx, 3000, 512, 512, 0.15);
  } else {
    // Mud straw / RCC concrete: Granular texture with subtle plank/expansion joints
    addNoiseSpeckles(ctx, 2000, 512, 512, 0.12);
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(4, 4);
  textureCache.set(cacheKey, texture);
  return texture;
}

/**
 * Generates natural wood grain texture for timber doors, rafters, and trim.
 */
export function getProceduralWoodTexture(): THREE.CanvasTexture {
  const cacheKey = 'timber_wood';
  if (textureCache.has(cacheKey)) {
    return textureCache.get(cacheKey)!;
  }

  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d')!;

  ctx.fillStyle = '#6E4327'; // Warm teak wood
  ctx.fillRect(0, 0, 256, 256);

  // Directional wood grain rings
  ctx.strokeStyle = 'rgba(60, 32, 16, 0.45)';
  ctx.lineWidth = 1.5;
  for (let y = 0; y < 256; y += 4) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    for (let x = 0; x <= 256; x += 16) {
      const wobble = Math.sin(x * 0.04 + y * 0.02) * 2.5;
      ctx.lineTo(x, y + wobble);
    }
    ctx.stroke();
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  textureCache.set(cacheKey, texture);
  return texture;
}

/**
 * Utility helper to add fine granular speckling to canvas.
 */
function addNoiseSpeckles(ctx: CanvasRenderingContext2D, count: number, w: number, h: number, alpha: number) {
  for (let i = 0; i < count; i++) {
    const x = Math.random() * w;
    const y = Math.random() * h;
    const size = Math.random() * 2 + 0.5;
    const dark = Math.random() > 0.5;
    ctx.fillStyle = dark ? `rgba(20, 15, 10, ${alpha})` : `rgba(255, 250, 240, ${alpha * 0.8})`;
    ctx.fillRect(x, y, size, size);
  }
}

// Material color mapper
export const getWallColor = (wallId: string): number => {
  switch (wallId) {
    case 'adobe_mud': return 0xC89D7C;       // Warm earthen clay
    case 'rammed_earth': return 0xB27A56;     // Terracotta earth
    case 'cseb_blocks': return 0xD6B89A;      // Sandstone earth
    case 'local_stone': return 0x9E9B93;      // Himalayan gray stone
    case 'red_brick': return 0xBF5B45;        // Red brick
    case 'concrete_block': return 0xB0B3B2;   // Concrete gray
    default: return 0xC89D7C;
  }
};

export const getRoofColor = (roofId: string): number => {
  switch (roofId) {
    case 'mud_straw_timber': return 0x8D6E63; // Earthen thatch/timber
    case 'thatch_bamboo': return 0xC5A059;    // Golden straw thatch
    case 'rcc_concrete': return 0x9E9E9E;     // RCC slab
    case 'cgi_sheet': return 0x78909C;        // Galvanized metal
    default: return 0x8D6E63;
  }
};

export const getInsulationColor = (insulId: string): number => {
  switch (insulId) {
    case 'straw_woodwool': return 0xD2B48C; // Natural straw board
    case 'eps_50': return 0xBAE6FD;         // Light blue EPS foam
    case 'xps_100': return 0xFB923C;        // Bright orange XPS board
    default: return 0xCCCCCC;
  }
};

/**
 * Builds the complete 3D shelter with all functional geometries, dynamic typologies,
 * architectural details (doors, windows, frames, sills, overhangs, foundations),
 * drainage paths, snow blankets (only when actual snow conditions exist), and cutaway sections.
 */
export function buildShelterGeometry(
  design: ShelterDesign,
  _materials: MaterialsDB,
  options: {
    showSnow: boolean;
    showCutaway: boolean;
    showHeatLoss: boolean;
    showDrainage: boolean;
  }
): ShelterGeometryResult {
  const group = new THREE.Group();
  const surfaces: SurfaceData[] = [];
  const openings: OpeningData[] = [];
  const waterFlowPaths: THREE.Vector3[][] = [];
  const gutterPoints: THREE.Vector3[] = [];

  const L = Math.max(2.5, design.length_m || 5.0);
  const W = Math.max(2.0, design.width_m || 4.0);
  const H = Math.max(2.2, design.height_m || 2.8);
  const shelterType = design.shelter_type || 'Community Shelter';

  const wallColor = getWallColor(design.wall_material_id);
  const roofColor = getRoofColor(design.roof_material_id);
  const insulColor = getInsulationColor(design.insulation_id);

  // Procedural architectural textures
  const wallTexture = getProceduralWallTexture(design.wall_material_id, wallColor);
  const roofTexture = getProceduralRoofTexture(design.roof_material_id, roofColor);
  const woodTexture = getProceduralWoodTexture();

  // 1. ARCHITECTURAL PLINTH & FOUNDATION
  // Realistic stepped foundation with dressed stone texture and concrete coping
  const plinthHeight = 0.35;
  const subBaseGeo = new THREE.BoxGeometry(L + 0.8, plinthHeight * 0.45, W + 0.8);
  const stoneMat = new THREE.MeshStandardMaterial({
    color: 0x57534E,
    roughness: 0.9,
    metalness: 0.05
  });
  const subBase = new THREE.Mesh(subBaseGeo, stoneMat);
  subBase.position.y = (plinthHeight * 0.45) / 2;
  subBase.receiveShadow = true;
  group.add(subBase);

  const mainPlinthGeo = new THREE.BoxGeometry(L + 0.4, plinthHeight * 0.55, W + 0.4);
  const mainPlinth = new THREE.Mesh(mainPlinthGeo, stoneMat);
  mainPlinth.position.y = plinthHeight * 0.45 + (plinthHeight * 0.55) / 2;
  mainPlinth.receiveShadow = true;
  group.add(mainPlinth);

  // Entrance Step / Threshold
  const stepL = 1.4;
  const stepW = 0.5;
  const stepH = plinthHeight / 2;
  const stepGeo = new THREE.BoxGeometry(stepL, stepH, stepW);
  const stepMesh = new THREE.Mesh(stepGeo, stoneMat);
  stepMesh.position.set(0, stepH / 2, W / 2 + stepW / 2 + 0.15);
  stepMesh.receiveShadow = true;
  stepMesh.castShadow = true;
  group.add(stepMesh);

  // Common Wall Material with procedural micro-texture
  const wallMat = new THREE.MeshStandardMaterial({
    color: wallColor,
    map: wallTexture,
    roughness: 0.85,
    metalness: 0.05
  });

  // Roof Material with procedural texture
  const roofMat = new THREE.MeshStandardMaterial({
    color: roofColor,
    map: roofTexture,
    roughness: 0.65,
    metalness: design.roof_material_id === 'cgi_sheet' ? 0.6 : 0.15
  });

  // Timber trim material for frames, fascias, and rafters
  const timberMat = new THREE.MeshStandardMaterial({
    color: 0x5C3A21,
    map: woodTexture,
    roughness: 0.7,
    metalness: 0.1
  });

  // Window glass material with specular reflection & realistic transparency
  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0xA5D8F3,
    transmission: 0.6,
    opacity: 0.55,
    transparent: true,
    roughness: 0.08,
    metalness: 0.85,
    reflectivity: 0.9,
    clearcoat: 1.0,
    clearcoatRoughness: 0.1
  });

  // Dark aluminum / timber frame material
  const frameMat = new THREE.MeshStandardMaterial({
    color: 0x2A2725,
    roughness: 0.5,
    metalness: 0.3
  });

  let totalRoofApexY = H + plinthHeight + 0.3;

  // Helper to add realistic 3D Window with reveal frame, sill, lintel, and mullions
  const addArchitecturalWindow = (
    winId: string,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    facing: 'south' | 'north' | 'east' | 'west',
    addAwning: boolean = true
  ) => {
    const winGroup = new THREE.Group();
    winGroup.position.set(x, y, z);

    const rotY = facing === 'south' ? 0 : facing === 'north' ? Math.PI : facing === 'east' ? Math.PI / 2 : -Math.PI / 2;
    winGroup.rotation.y = rotY;

    // 1. Outer Frame (box reveal)
    const frameThick = 0.07;
    const frameDepth = 0.12;

    // Top & Bottom frame bars
    const hBarGeo = new THREE.BoxGeometry(w + frameThick * 2, frameThick, frameDepth);
    const topBar = new THREE.Mesh(hBarGeo, frameMat);
    topBar.position.y = h / 2 + frameThick / 2;
    topBar.castShadow = true;
    winGroup.add(topBar);

    const botBar = new THREE.Mesh(hBarGeo, frameMat);
    botBar.position.y = -h / 2 - frameThick / 2;
    botBar.castShadow = true;
    winGroup.add(botBar);

    // Left & Right frame bars
    const vBarGeo = new THREE.BoxGeometry(frameThick, h, frameDepth);
    const leftBar = new THREE.Mesh(vBarGeo, frameMat);
    leftBar.position.x = -w / 2 - frameThick / 2;
    leftBar.castShadow = true;
    winGroup.add(leftBar);

    const rightBar = new THREE.Mesh(vBarGeo, frameMat);
    rightBar.position.x = w / 2 + frameThick / 2;
    rightBar.castShadow = true;
    winGroup.add(rightBar);

    // 2. Projecting Window Sill with drip
    const sillGeo = new THREE.BoxGeometry(w + 0.22, 0.06, 0.18);
    const sill = new THREE.Mesh(sillGeo, stoneMat);
    sill.position.set(0, -h / 2 - frameThick - 0.03, 0.04);
    sill.castShadow = true;
    winGroup.add(sill);

    // 3. Glazing Glass Pane
    const glassGeo = new THREE.PlaneGeometry(w, h);
    const glassMesh = new THREE.Mesh(glassGeo, glassMat);
    glassMesh.position.z = 0.01;
    winGroup.add(glassMesh);

    // 4. Mullions (1 horizontal, 1 vertical center divider)
    const mullionThick = 0.035;
    const vMullionGeo = new THREE.BoxGeometry(mullionThick, h, 0.05);
    const vMullion = new THREE.Mesh(vMullionGeo, frameMat);
    vMullion.position.z = 0.02;
    winGroup.add(vMullion);

    const hMullionGeo = new THREE.BoxGeometry(w, mullionThick, 0.05);
    const hMullion = new THREE.Mesh(hMullionGeo, frameMat);
    hMullion.position.z = 0.02;
    winGroup.add(hMullion);

    // 5. Climate-Responsive Chajja / Window Sunshade (Awning)
    if (addAwning) {
      const awningDepth = 0.35;
      const awningGeo = new THREE.BoxGeometry(w + 0.3, 0.05, awningDepth);
      const awning = new THREE.Mesh(awningGeo, stoneMat);
      awning.position.set(0, h / 2 + frameThick + 0.08, awningDepth / 2);
      awning.rotation.x = 0.1; // slight drainage pitch
      awning.castShadow = true;
      winGroup.add(awning);
    }

    group.add(winGroup);

    // Register opening
    const normal = facing === 'south' ? new THREE.Vector3(0, 0, 1) : facing === 'north' ? new THREE.Vector3(0, 0, -1) : facing === 'east' ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(-1, 0, 0);
    openings.push({
      id: winId,
      type: 'window',
      position: new THREE.Vector3(x, y, z),
      normal,
      width: w,
      height: h,
      isExposedToRain: true,
      mesh: glassMesh
    });
  };

  // Helper to add realistic 3D Door with frame, threshold, handle, and transom
  const addArchitecturalDoor = (
    doorId: string,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    facing: 'south' | 'east'
  ) => {
    const doorGroup = new THREE.Group();
    doorGroup.position.set(x, y, z);
    if (facing === 'east') doorGroup.rotation.y = Math.PI / 2;

    const frameThick = 0.08;
    const frameDepth = 0.14;

    // Door Jambs & Head
    const hHeadGeo = new THREE.BoxGeometry(w + frameThick * 2, frameThick, frameDepth);
    const head = new THREE.Mesh(hHeadGeo, frameMat);
    head.position.y = h / 2 + frameThick / 2;
    head.castShadow = true;
    doorGroup.add(head);

    const vJambGeo = new THREE.BoxGeometry(frameThick, h, frameDepth);
    const leftJamb = new THREE.Mesh(vJambGeo, frameMat);
    leftJamb.position.x = -w / 2 - frameThick / 2;
    leftJamb.castShadow = true;
    doorGroup.add(leftJamb);

    const rightJamb = new THREE.Mesh(vJambGeo, frameMat);
    rightJamb.position.x = w / 2 + frameThick / 2;
    rightJamb.castShadow = true;
    doorGroup.add(rightJamb);

    // Door Leaf (Recessed solid wood panel)
    const leafGeo = new THREE.BoxGeometry(w, h, 0.05);
    const doorLeaf = new THREE.Mesh(leafGeo, timberMat);
    doorLeaf.position.z = 0.01;
    doorLeaf.castShadow = true;
    doorGroup.add(doorLeaf);

    // Brass / Stainless Steel Door Handle
    const handleGeo = new THREE.CylinderGeometry(0.012, 0.012, 0.14, 8);
    const handleMat = new THREE.MeshStandardMaterial({ color: 0xD4AF37, metalness: 0.9, roughness: 0.2 });
    const handle = new THREE.Mesh(handleGeo, handleMat);
    handle.rotation.z = Math.PI / 2;
    handle.position.set(w * 0.35, 0, 0.06);
    doorGroup.add(handle);

    // Over-door protective hood / weather lintel
    const hoodGeo = new THREE.BoxGeometry(w + 0.35, 0.06, 0.32);
    const hood = new THREE.Mesh(hoodGeo, stoneMat);
    hood.position.set(0, h / 2 + frameThick + 0.08, 0.16);
    hood.rotation.x = 0.08;
    hood.castShadow = true;
    doorGroup.add(hood);

    group.add(doorGroup);

    openings.push({
      id: doorId,
      type: 'door',
      position: new THREE.Vector3(x, y, z),
      normal: facing === 'south' ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(1, 0, 0),
      width: w,
      height: h,
      isExposedToRain: false,
      mesh: doorLeaf
    });
  };

  // Helper to add attic gable ventilation louvers (climate recommendation)
  const addGableLouver = (x: number, y: number, z: number, w: number, h: number, facing: 'south' | 'north' | 'east' | 'west') => {
    const louverGroup = new THREE.Group();
    louverGroup.position.set(x, y, z);
    if (facing === 'north') louverGroup.rotation.y = Math.PI;
    if (facing === 'east') louverGroup.rotation.y = Math.PI / 2;
    if (facing === 'west') louverGroup.rotation.y = -Math.PI / 2;

    const frameGeo = new THREE.BoxGeometry(w, h, 0.08);
    const frame = new THREE.Mesh(frameGeo, frameMat);
    louverGroup.add(frame);

    // Louver slats
    const slatCount = 5;
    const slatH = h / (slatCount + 1);
    for (let s = 1; s <= slatCount; s++) {
      const slatGeo = new THREE.BoxGeometry(w - 0.04, 0.02, 0.06);
      const slat = new THREE.Mesh(slatGeo, timberMat);
      slat.position.y = -h / 2 + s * slatH;
      slat.rotation.x = 0.45; // Angled slats shed water while allowing hot air exhaust
      louverGroup.add(slat);
    }
    group.add(louverGroup);

    openings.push({
      id: `louver_${x.toFixed(1)}_${facing}`,
      type: 'vent',
      position: new THREE.Vector3(x, y, z),
      normal: facing === 'south' ? new THREE.Vector3(0, 0, 1) : facing === 'north' ? new THREE.Vector3(0, 0, -1) : facing === 'east' ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(-1, 0, 0),
      width: w,
      height: h,
      isExposedToRain: false,
      mesh: frame
    });
  };

  // --------------------------------------------------------------------------
  // TYPOLOGY SPECIFIC ARCHITECTURAL GENERATORS
  // --------------------------------------------------------------------------

  if (shelterType.includes('Transit') || shelterType.includes('Bus')) {
    // ========================================================================
    // 3. TRANSIT / BUS SHELTER (Modern Semi-Open Pavilion)
    // ========================================================================
    // Rear windbreak wall
    const wallThick = 0.22;
    const backWallGeo = new THREE.BoxGeometry(L, H, wallThick);
    const backWallMesh = new THREE.Mesh(backWallGeo, wallMat);
    backWallMesh.position.set(0, plinthHeight + H / 2, -W / 2 + wallThick / 2);
    backWallMesh.castShadow = true;
    backWallMesh.receiveShadow = true;
    group.add(backWallMesh);

    surfaces.push({
      id: 'back_wall',
      name: 'Rear Windbreak Wall',
      normal: new THREE.Vector3(0, 0, -1),
      area_m2: L * H,
      mesh: backWallMesh,
      baseColor: wallColor
    });

    // Upper viewing clerestory strip in rear wall
    const stripGeo = new THREE.BoxGeometry(L * 0.75, 0.4, wallThick + 0.02);
    const stripMesh = new THREE.Mesh(stripGeo, glassMat);
    stripMesh.position.set(0, plinthHeight + H * 0.75, -W / 2 + wallThick / 2);
    group.add(stripMesh);

    // Left and Right Weather Deflector Wing Walls
    const wingW = W * 0.65;
    const sideWallGeo = new THREE.BoxGeometry(wallThick, H, wingW);
    const leftWallMesh = new THREE.Mesh(sideWallGeo, wallMat);
    leftWallMesh.position.set(-L / 2 + wallThick / 2, plinthHeight + H / 2, -W / 2 + wingW / 2);
    leftWallMesh.castShadow = true;
    group.add(leftWallMesh);

    const rightWallMesh = new THREE.Mesh(sideWallGeo, wallMat);
    rightWallMesh.position.set(L / 2 - wallThick / 2, plinthHeight + H / 2, -W / 2 + wingW / 2);
    rightWallMesh.castShadow = true;
    group.add(rightWallMesh);

    surfaces.push(
      { id: 'left_wall', name: 'West Deflector Wing', normal: new THREE.Vector3(-1, 0, 0), area_m2: wingW * H, mesh: leftWallMesh, baseColor: wallColor },
      { id: 'right_wall', name: 'East Deflector Wing', normal: new THREE.Vector3(1, 0, 0), area_m2: wingW * H, mesh: rightWallMesh, baseColor: wallColor }
    );

    // Front Structural Columns (Steel / Heavy timber)
    const colCount = 3;
    const colStep = (L * 0.85) / (colCount - 1);
    for (let c = 0; c < colCount; c++) {
      const cx = -L * 0.425 + c * colStep;
      const colGeo = new THREE.CylinderGeometry(0.09, 0.09, H, 16);
      const colMesh = new THREE.Mesh(colGeo, frameMat);
      colMesh.position.set(cx, plinthHeight + H / 2, W / 2 - 0.15);
      colMesh.castShadow = true;
      group.add(colMesh);
    }

    // Integrated Passenger Bench
    const benchGeo = new THREE.BoxGeometry(L * 0.75, 0.45, 0.45);
    const benchMesh = new THREE.Mesh(benchGeo, timberMat);
    benchMesh.position.set(0, plinthHeight + 0.25, -W / 2 + 0.55);
    benchMesh.castShadow = true;
    group.add(benchMesh);

    // Cantilevered Sloped Canopy Roof with proper thickness and fascia
    const roofThick = 0.2;
    const overhang = 0.6;
    const roofL = L + overhang * 2;
    const roofW = W + overhang * 2;
    const roofGeo = new THREE.BoxGeometry(roofL, roofThick, roofW);
    const roofMesh = new THREE.Mesh(roofGeo, roofMat);
    roofMesh.position.set(0, plinthHeight + H + roofThick / 2, 0);
    roofMesh.rotation.x = 0.09; // Slopes backwards for rainwater harvesting
    roofMesh.castShadow = true;
    roofMesh.receiveShadow = true;
    group.add(roofMesh);

    // Timber Fascia board around roof perimeter
    const fasciaGeo = new THREE.BoxGeometry(roofL + 0.04, roofThick + 0.04, roofW + 0.04);
    const fasciaMat = new THREE.MeshStandardMaterial({ color: 0x3E2723, roughness: 0.6 });
    const fasciaMesh = new THREE.Mesh(fasciaGeo, fasciaMat);
    fasciaMesh.position.copy(roofMesh.position);
    fasciaMesh.rotation.copy(roofMesh.rotation);
    group.add(fasciaMesh);

    totalRoofApexY = plinthHeight + H + roofThick + 0.2;

    surfaces.push({
      id: 'roof_surface',
      name: 'Sloped Canopy Deck',
      normal: new THREE.Vector3(0, Math.cos(0.09), -Math.sin(0.09)),
      area_m2: roofL * roofW,
      mesh: roofMesh,
      baseColor: roofColor
    });

    // Rear Rainwater Harvesting Gutter
    const gutterGeo = new THREE.BoxGeometry(roofL, 0.1, 0.1);
    const gutterMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.8 });
    const gutter = new THREE.Mesh(gutterGeo, gutterMat);
    gutter.position.set(0, plinthHeight + H - 0.06, -roofW / 2);
    group.add(gutter);

    gutterPoints.push(
      new THREE.Vector3(-roofL / 2, plinthHeight + H - 0.06, -roofW / 2),
      new THREE.Vector3(roofL / 2, plinthHeight + H - 0.06, -roofW / 2)
    );

    for (let i = -0.4; i <= 0.4; i += 0.2) {
      waterFlowPaths.push([
        new THREE.Vector3(roofL * i, plinthHeight + H + 0.15, roofW / 2 - 0.1),
        new THREE.Vector3(roofL * i, plinthHeight + H + 0.04, 0),
        new THREE.Vector3(roofL * i, plinthHeight + H - 0.06, -roofW / 2 + 0.05)
      ]);
    }

  } else if (shelterType.includes('Barrack') || shelterType.includes('Worker')) {
    // ========================================================================
    // 2. WORKER / ARMY BARRACK (Modular Reinforced Longhouse)
    // ========================================================================
    const wallGeo = new THREE.BoxGeometry(L, H, W);
    const wallMesh = new THREE.Mesh(wallGeo, wallMat);
    wallMesh.position.set(0, plinthHeight + H / 2, 0);
    wallMesh.castShadow = true;
    wallMesh.receiveShadow = true;
    group.add(wallMesh);

    surfaces.push(
      { id: 'front_wall', name: 'South Long Facade', normal: new THREE.Vector3(0, 0, 1), area_m2: L * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'back_wall', name: 'North Long Facade', normal: new THREE.Vector3(0, 0, -1), area_m2: L * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'left_wall', name: 'West End Gable', normal: new THREE.Vector3(-1, 0, 0), area_m2: W * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'right_wall', name: 'East End Door Facade', normal: new THREE.Vector3(1, 0, 0), area_m2: W * H, mesh: wallMesh, baseColor: wallColor }
    );

    // End Entry Door (East Side) with architectural frame & canopy
    addArchitecturalDoor('barrack_end_door', L / 2 + 0.02, plinthHeight + 1.05, 0, 0.95, 2.05, 'east');

    // Rhythmic series of ventilation windows with sunshades along South facade
    const winW = 0.9;
    const winH = 0.8;
    const winOffsets = [-L * 0.35, -L * 0.12, L * 0.12, L * 0.35];
    winOffsets.forEach((xPos, idx) => {
      addArchitecturalWindow(`barrack_win_${idx}`, xPos, plinthHeight + H * 0.6, W / 2 + 0.02, winW, winH, 'south', true);
    });

    // Shallow Gable Roof with ribbed CGI appearance & structural overhangs
    const gableHeight = Math.min(1.1, (W / 2) * 0.35);
    const roofOverhang = 0.5;
    const roofShape = new THREE.Shape();
    roofShape.moveTo(-W / 2 - roofOverhang, 0);
    roofShape.lineTo(0, gableHeight);
    roofShape.lineTo(W / 2 + roofOverhang, 0);
    roofShape.closePath();

    const extrudeSettings = { depth: L + roofOverhang * 2, bevelEnabled: false };
    const roofGeo = new THREE.ExtrudeGeometry(roofShape, extrudeSettings);
    roofGeo.center();

    const roofMesh = new THREE.Mesh(roofGeo, roofMat);
    roofMesh.rotation.y = Math.PI / 2;
    roofMesh.position.set(0, plinthHeight + H + gableHeight / 2, 0);
    roofMesh.castShadow = true;
    roofMesh.receiveShadow = true;
    group.add(roofMesh);

    // Prominent Ridge Cap along roof apex
    const ridgeCapGeo = new THREE.BoxGeometry(L + roofOverhang * 2 + 0.1, 0.08, 0.2);
    const ridgeCapMesh = new THREE.Mesh(ridgeCapGeo, frameMat);
    ridgeCapMesh.position.set(0, plinthHeight + H + gableHeight + 0.04, 0);
    ridgeCapMesh.castShadow = true;
    group.add(ridgeCapMesh);

    // Gable End Ventilation Louver (West side)
    addGableLouver(-L / 2 - 0.02, plinthHeight + H + gableHeight * 0.5, 0, 0.7, 0.45, 'west');

    totalRoofApexY = plinthHeight + H + gableHeight + 0.08;

    surfaces.push({
      id: 'roof_gable_south',
      name: 'South Roof Pitch',
      normal: new THREE.Vector3(0, Math.cos(Math.atan2(gableHeight, W / 2)), Math.sin(Math.atan2(gableHeight, W / 2))),
      area_m2: (L + roofOverhang * 2) * Math.sqrt((W / 2) ** 2 + gableHeight ** 2),
      mesh: roofMesh,
      baseColor: roofColor
    });

    // Gutters along long south and north eaves
    const gutterGeo = new THREE.BoxGeometry(L + roofOverhang * 2 + 0.1, 0.08, 0.08);
    const gutterMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.8 });
    const gSouth = new THREE.Mesh(gutterGeo, gutterMat);
    gSouth.position.set(0, plinthHeight + H, W / 2 + roofOverhang);
    group.add(gSouth);

    const gNorth = new THREE.Mesh(gutterGeo, gutterMat);
    gNorth.position.set(0, plinthHeight + H, -W / 2 - roofOverhang);
    group.add(gNorth);

    gutterPoints.push(
      new THREE.Vector3(-L / 2 - roofOverhang, plinthHeight + H, W / 2 + roofOverhang),
      new THREE.Vector3(L / 2 + roofOverhang, plinthHeight + H, W / 2 + roofOverhang),
      new THREE.Vector3(-L / 2 - roofOverhang, plinthHeight + H, -W / 2 - roofOverhang),
      new THREE.Vector3(L / 2 + roofOverhang, plinthHeight + H, -W / 2 - roofOverhang)
    );

    [-0.3, 0, 0.3].forEach(pct => {
      waterFlowPaths.push([
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight, 0),
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight * 0.5, W * 0.25),
        new THREE.Vector3(L * pct, plinthHeight + H, W / 2 + roofOverhang)
      ]);
      waterFlowPaths.push([
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight, 0),
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight * 0.5, -W * 0.25),
        new THREE.Vector3(L * pct, plinthHeight + H, -W / 2 - roofOverhang)
      ]);
    });

  } else if (shelterType.includes('Residence') || shelterType.includes('Residential')) {
    // ========================================================================
    // 4. HIGH-ALTITUDE RESIDENCE (Mountain Vernacular Snow-Shedding Cottage)
    // ========================================================================
    const wallGeo = new THREE.BoxGeometry(L, H, W);
    const wallMesh = new THREE.Mesh(wallGeo, wallMat);
    wallMesh.position.set(0, plinthHeight + H / 2, 0);
    wallMesh.castShadow = true;
    wallMesh.receiveShadow = true;
    group.add(wallMesh);

    surfaces.push(
      { id: 'front_wall', name: 'South Wall (Solar Facade)', normal: new THREE.Vector3(0, 0, 1), area_m2: L * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'back_wall', name: 'North Protected Wall', normal: new THREE.Vector3(0, 0, -1), area_m2: L * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'left_wall', name: 'West Wall', normal: new THREE.Vector3(-1, 0, 0), area_m2: W * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'right_wall', name: 'East Wall', normal: new THREE.Vector3(1, 0, 0), area_m2: W * H, mesh: wallMesh, baseColor: wallColor }
    );

    // Steep High-Pitch Gable Roof (40° snow-shedding angle) with deep eaves
    const gableAngle = 40 * (Math.PI / 180);
    const gableHeight = Math.min(2.2, (W / 2) * Math.tan(gableAngle));
    const roofOverhang = 0.55;

    const roofShape = new THREE.Shape();
    roofShape.moveTo(-W / 2 - roofOverhang, 0);
    roofShape.lineTo(0, gableHeight);
    roofShape.lineTo(W / 2 + roofOverhang, 0);
    roofShape.closePath();

    const extrudeSettings = { depth: L + roofOverhang * 2, bevelEnabled: false };
    const roofGeo = new THREE.ExtrudeGeometry(roofShape, extrudeSettings);
    roofGeo.center();

    const roofMesh = new THREE.Mesh(roofGeo, roofMat);
    roofMesh.rotation.y = Math.PI / 2;
    roofMesh.position.set(0, plinthHeight + H + gableHeight / 2, 0);
    roofMesh.castShadow = true;
    roofMesh.receiveShadow = true;
    group.add(roofMesh);

    // Prominent Ridge Cap along roof apex
    const ridgeCapGeo = new THREE.BoxGeometry(L + roofOverhang * 2 + 0.1, 0.1, 0.25);
    const ridgeCapMesh = new THREE.Mesh(ridgeCapGeo, frameMat);
    ridgeCapMesh.position.set(0, plinthHeight + H + gableHeight + 0.05, 0);
    ridgeCapMesh.castShadow = true;
    group.add(ridgeCapMesh);

    totalRoofApexY = plinthHeight + H + gableHeight + 0.1;

    surfaces.push({
      id: 'steep_roof_south',
      name: 'Steep South Snow Pitch',
      normal: new THREE.Vector3(0, Math.cos(gableAngle), Math.sin(gableAngle)),
      area_m2: (L + roofOverhang * 2) * Math.sqrt((W / 2) ** 2 + gableHeight ** 2),
      mesh: roofMesh,
      baseColor: roofColor
    });

    // Traditional Stone Chimney Stack with Spark Arrestor Cap
    const chimneyGeo = new THREE.BoxGeometry(0.5, 1.25, 0.5);
    const chimney = new THREE.Mesh(chimneyGeo, stoneMat);
    chimney.position.set(L * 0.28, plinthHeight + H + gableHeight + 0.45, 0);
    chimney.castShadow = true;
    group.add(chimney);

    const chimneyCapGeo = new THREE.BoxGeometry(0.65, 0.08, 0.65);
    const chimneyCap = new THREE.Mesh(chimneyCapGeo, frameMat);
    chimneyCap.position.set(L * 0.28, plinthHeight + H + gableHeight + 1.1, 0);
    chimneyCap.castShadow = true;
    group.add(chimneyCap);

    // Mountain Airlock Vestibule (Porch buffer room preventing freezing thermal shock)
    const porchL = 1.4;
    const porchW = 1.0;
    const porchH = Math.min(2.3, H * 0.85);
    const porchGeo = new THREE.BoxGeometry(porchL, porchH, porchW);
    const porchMesh = new THREE.Mesh(porchGeo, wallMat);
    porchMesh.position.set(0, plinthHeight + porchH / 2, W / 2 + porchW / 2);
    porchMesh.castShadow = true;
    group.add(porchMesh);

    // Sloped Porch Shed Roof
    const porchRoofGeo = new THREE.BoxGeometry(porchL + 0.2, 0.1, porchW + 0.25);
    const porchRoof = new THREE.Mesh(porchRoofGeo, roofMat);
    porchRoof.position.set(0, plinthHeight + porchH + 0.05, W / 2 + porchW / 2 + 0.05);
    porchRoof.rotation.x = 0.18;
    porchRoof.castShadow = true;
    group.add(porchRoof);

    // Front Airlock Door with architectural detail
    addArchitecturalDoor('residence_airlock_door', 0, plinthHeight + 1.0, W / 2 + porchW + 0.02, 0.9, 1.95, 'south');

    // South Windows (Large high-performance double-glazed solar heat gain windows)
    [-L * 0.28, L * 0.28].forEach((xPos, idx) => {
      addArchitecturalWindow(`residence_solar_win_${idx}`, xPos, plinthHeight + H * 0.55, W / 2 + 0.02, 1.25, 1.15, 'south', true);
    });

    [-0.3, 0.3].forEach(pct => {
      waterFlowPaths.push([
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight, 0),
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight * 0.45, W * 0.28),
        new THREE.Vector3(L * pct, plinthHeight + H, W / 2 + roofOverhang)
      ]);
      waterFlowPaths.push([
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight, 0),
        new THREE.Vector3(L * pct, plinthHeight + H + gableHeight * 0.45, -W * 0.28),
        new THREE.Vector3(L * pct, plinthHeight + H, -W / 2 - roofOverhang)
      ]);
    });

    gutterPoints.push(
      new THREE.Vector3(-L / 2 - roofOverhang, plinthHeight + H, W / 2 + roofOverhang),
      new THREE.Vector3(L / 2 + roofOverhang, plinthHeight + H, W / 2 + roofOverhang)
    );

  } else {
    // ========================================================================
    // 1. COMMUNITY SHELTER & 5. CUSTOM ARCHITECTURE
    // ========================================================================
    const isCustom = shelterType.includes('Custom');
    const roofOverhang = 0.6;

    // Main enclosed structure
    const wallGeo = new THREE.BoxGeometry(L, H, W);
    const wallMesh = new THREE.Mesh(wallGeo, wallMat);
    wallMesh.position.set(0, plinthHeight + H / 2, 0);
    wallMesh.castShadow = true;
    wallMesh.receiveShadow = true;
    group.add(wallMesh);

    surfaces.push(
      { id: 'front_wall', name: 'South Wall (Front Facade)', normal: new THREE.Vector3(0, 0, 1), area_m2: L * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'back_wall', name: 'North Wall (Rear Facade)', normal: new THREE.Vector3(0, 0, -1), area_m2: L * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'left_wall', name: 'West Wall', normal: new THREE.Vector3(-1, 0, 0), area_m2: W * H, mesh: wallMesh, baseColor: wallColor },
      { id: 'right_wall', name: 'East Wall', normal: new THREE.Vector3(1, 0, 0), area_m2: W * H, mesh: wallMesh, baseColor: wallColor }
    );

    if (!isCustom) {
      // --- COMMUNITY SHELTER: GABLED ROOF WITH TIMBER PORTICO ---
      const gableH = Math.min(1.4, (W / 2) * 0.45);
      const roofShape = new THREE.Shape();
      roofShape.moveTo(-W / 2 - roofOverhang, 0);
      roofShape.lineTo(0, gableH);
      roofShape.lineTo(W / 2 + roofOverhang, 0);
      roofShape.closePath();

      const extrudeSettings = { depth: L + roofOverhang * 2, bevelEnabled: false };
      const roofGeo = new THREE.ExtrudeGeometry(roofShape, extrudeSettings);
      roofGeo.center();

      const roofMesh = new THREE.Mesh(roofGeo, roofMat);
      roofMesh.rotation.y = Math.PI / 2;
      roofMesh.position.set(0, plinthHeight + H + gableH / 2, 0);
      roofMesh.castShadow = true;
      roofMesh.receiveShadow = true;
      group.add(roofMesh);

      // Exposed Timber Rafters / Fascia Board
      const fasciaGeo = new THREE.BoxGeometry(L + roofOverhang * 2 + 0.08, 0.1, 0.12);
      const fSouth = new THREE.Mesh(fasciaGeo, timberMat);
      fSouth.position.set(0, plinthHeight + H, W / 2 + roofOverhang);
      group.add(fSouth);

      const fNorth = new THREE.Mesh(fasciaGeo, timberMat);
      fNorth.position.set(0, plinthHeight + H, -W / 2 - roofOverhang);
      group.add(fNorth);

      // Ridge Cap along apex
      const ridgeCapGeo = new THREE.BoxGeometry(L + roofOverhang * 2 + 0.1, 0.09, 0.22);
      const ridgeCapMesh = new THREE.Mesh(ridgeCapGeo, frameMat);
      ridgeCapMesh.position.set(0, plinthHeight + H + gableH + 0.045, 0);
      ridgeCapMesh.castShadow = true;
      group.add(ridgeCapMesh);

      // Entrance Portico Columns (Pair of dignified timber columns supporting entrance overhang)
      const porticoW = 1.8;
      const porticoD = 0.7;
      const porticoColGeo = new THREE.CylinderGeometry(0.1, 0.12, H * 0.85, 16);
      const pCol1 = new THREE.Mesh(porticoColGeo, timberMat);
      pCol1.position.set(-porticoW / 2, plinthHeight + (H * 0.85) / 2, W / 2 + porticoD);
      pCol1.castShadow = true;
      group.add(pCol1);

      const pCol2 = new THREE.Mesh(porticoColGeo, timberMat);
      pCol2.position.set(porticoW / 2, plinthHeight + (H * 0.85) / 2, W / 2 + porticoD);
      pCol2.castShadow = true;
      group.add(pCol2);

      // Portico Gabled Canopy Header
      const porticoRoofGeo = new THREE.BoxGeometry(porticoW + 0.3, 0.1, porticoD + 0.3);
      const pRoof = new THREE.Mesh(porticoRoofGeo, roofMat);
      pRoof.position.set(0, plinthHeight + H * 0.85 + 0.05, W / 2 + porticoD / 2);
      pRoof.rotation.x = 0.12;
      pRoof.castShadow = true;
      group.add(pRoof);

      // Gable End Triangle Louvers (Passive ventilation)
      addGableLouver(0, plinthHeight + H + gableH * 0.55, W / 2 + 0.02, 0.8, 0.45, 'south');
      addGableLouver(0, plinthHeight + H + gableH * 0.55, -W / 2 - 0.02, 0.8, 0.45, 'north');

      totalRoofApexY = plinthHeight + H + gableH + 0.09;

      surfaces.push({
        id: 'community_roof_south',
        name: 'South Roof Pitch',
        normal: new THREE.Vector3(0, Math.cos(Math.atan2(gableH, W / 2)), Math.sin(Math.atan2(gableH, W / 2))),
        area_m2: (L + roofOverhang * 2) * Math.sqrt((W / 2) ** 2 + gableH ** 2),
        mesh: roofMesh,
        baseColor: roofColor
      });

      [-0.3, 0, 0.3].forEach(pct => {
        waterFlowPaths.push([
          new THREE.Vector3(L * pct, plinthHeight + H + gableH, 0),
          new THREE.Vector3(L * pct, plinthHeight + H + gableH * 0.5, W * 0.25),
          new THREE.Vector3(L * pct, plinthHeight + H, W / 2 + roofOverhang)
        ]);
        waterFlowPaths.push([
          new THREE.Vector3(L * pct, plinthHeight + H + gableH, 0),
          new THREE.Vector3(L * pct, plinthHeight + H + gableH * 0.5, -W * 0.25),
          new THREE.Vector3(L * pct, plinthHeight + H, -W / 2 - roofOverhang)
        ]);
      });

    } else {
      // --- CUSTOM ARCHITECTURE: PARAMETRIC OVERHANG DECK & PERGOLA ---
      const roofThick = 0.25;
      const roofGeo = new THREE.BoxGeometry(L + roofOverhang * 2, roofThick, W + roofOverhang * 2);
      const roofMesh = new THREE.Mesh(roofGeo, roofMat);
      roofMesh.position.set(0, plinthHeight + H + roofThick / 2, 0);
      roofMesh.castShadow = true;
      roofMesh.receiveShadow = true;
      group.add(roofMesh);

      // Modern Timber Brise-Soleil (Shading Trellis / Pergola) on South Facade
      const pergolaDepth = 1.0;
      const slatCount = 6;
      for (let s = 0; s < slatCount; s++) {
        const slatGeo = new THREE.BoxGeometry(L * 0.85, 0.05, 0.12);
        const slat = new THREE.Mesh(slatGeo, timberMat);
        slat.position.set(0, plinthHeight + H - 0.1, W / 2 + (s * (pergolaDepth / slatCount)) + 0.1);
        slat.castShadow = true;
        group.add(slat);
      }

      totalRoofApexY = plinthHeight + H + roofThick;

      surfaces.push({
        id: 'custom_flat_roof',
        name: 'Roof Deck Surface',
        normal: new THREE.Vector3(0, 1, 0),
        area_m2: (L + roofOverhang * 2) * (W + roofOverhang * 2),
        mesh: roofMesh,
        baseColor: roofColor
      });

      [-0.4, 0.4].forEach(x => {
        [-0.4, 0.4].forEach(z => {
          waterFlowPaths.push([
            new THREE.Vector3(0, plinthHeight + H + roofThick, 0),
            new THREE.Vector3(L * x, plinthHeight + H + roofThick, W * z),
            new THREE.Vector3(L * (x > 0 ? 0.52 : -0.52), plinthHeight + H, W * (z > 0 ? 0.52 : -0.52))
          ]);
        });
      });
    }

    // Front Entrance Door (Detailed 3D with frame, handle, and hood)
    const doorW = 1.1;
    const doorH = Math.min(2.3, H * 0.85);
    addArchitecturalDoor('comm_front_door', 0, plinthHeight + doorH / 2, W / 2 + 0.02, doorW, doorH, 'south');

    // Windows based on design.window_count with proper frames, sills, and glazing
    const winWidth = design.window_width_m || 1.2;
    const winHeight = design.window_height_m || 1.0;
    const winCount = design.window_count !== undefined ? design.window_count : 2;

    if (winCount > 0) {
      const step = L / (winCount + 1);
      for (let i = 1; i <= winCount; i++) {
        const xOffset = -L / 2 + step * i;
        if (Math.abs(xOffset) < doorW / 2 + winWidth / 2 + 0.15) continue; // Avoid collision with door
        addArchitecturalWindow(
          `comm_win_${i}`,
          xOffset,
          plinthHeight + H * 0.55,
          W / 2 + 0.02,
          winWidth,
          winHeight,
          'south',
          !isCustom // Community has awnings, custom has pergola
        );
      }
    }

    gutterPoints.push(
      new THREE.Vector3(-L / 2 - roofOverhang, plinthHeight + H, W / 2 + roofOverhang),
      new THREE.Vector3(L / 2 + roofOverhang, plinthHeight + H, W / 2 + roofOverhang),
      new THREE.Vector3(-L / 2 - roofOverhang, plinthHeight + H, -W / 2 - roofOverhang),
      new THREE.Vector3(L / 2 + roofOverhang, plinthHeight + H, -W / 2 - roofOverhang)
    );
  }

  // --------------------------------------------------------------------------
  // DRAINAGE RUNOFF DOWNSPOUTS & CORNER SCUPPERS (Rainy Mode)
  // --------------------------------------------------------------------------
  let drainageRunoffGroup: THREE.Group | null = null;
  if (options.showDrainage) {
    drainageRunoffGroup = new THREE.Group();
    const downspoutGeo = new THREE.CylinderGeometry(0.045, 0.045, H, 12);
    const downspoutMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.8, roughness: 0.3 });

    gutterPoints.forEach(pt => {
      const sp = new THREE.Mesh(downspoutGeo, downspoutMat);
      sp.position.set(pt.x, plinthHeight + H / 2, pt.z);
      sp.castShadow = true;
      drainageRunoffGroup?.add(sp);

      // Splash cistern / drainage collector box at plinth level
      const cisternGeo = new THREE.BoxGeometry(0.25, 0.2, 0.25);
      const cisternMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.7 });
      const cistern = new THREE.Mesh(cisternGeo, cisternMat);
      cistern.position.set(pt.x, plinthHeight + 0.1, pt.z);
      drainageRunoffGroup?.add(cistern);
    });
    group.add(drainageRunoffGroup);
  }

  // --------------------------------------------------------------------------
  // SNOW ACCUMULATION BLANKET (Winter Mode - ONLY when actual conditions support snow!)
  // --------------------------------------------------------------------------
  let snowMesh: THREE.Group | null = null;
  if (options.showSnow) {
    snowMesh = new THREE.Group();
    const snowMat = new THREE.MeshStandardMaterial({
      color: 0xF8FAFC,
      roughness: 0.95,
      metalness: 0.05
    });

    const isGabled = !shelterType.includes('Transit') && !shelterType.includes('Custom');
    const snowThick = 0.12;

    if (isGabled) {
      // Sloped snow layer conforming to roof pitches
      const gableH = shelterType.includes('Residence') ? Math.min(2.2, (W / 2) * Math.tan(40 * Math.PI / 180)) : 1.0;
      const roofOverhang = 0.55;
      const pitchLen = Math.sqrt((W / 2 + roofOverhang) ** 2 + gableH ** 2);
      const pitchAngle = Math.atan2(gableH, W / 2 + roofOverhang);

      const snowPitchGeo = new THREE.BoxGeometry(L + roofOverhang * 2 + 0.1, snowThick, pitchLen);

      // South pitch snow
      const sSnow = new THREE.Mesh(snowPitchGeo, snowMat);
      sSnow.position.set(0, plinthHeight + H + gableH / 2 + snowThick / 2 + 0.02, (W / 2 + roofOverhang) / 2);
      sSnow.rotation.x = pitchAngle;
      snowMesh.add(sSnow);

      // North pitch snow
      const nSnow = new THREE.Mesh(snowPitchGeo, snowMat);
      nSnow.position.set(0, plinthHeight + H + gableH / 2 + snowThick / 2 + 0.02, -(W / 2 + roofOverhang) / 2);
      nSnow.rotation.x = -pitchAngle;
      snowMesh.add(nSnow);
    } else {
      // Flat / low slope snow layer
      const snowGeo = new THREE.BoxGeometry(L + 0.65, snowThick, W + 0.65);
      const snowSlab = new THREE.Mesh(snowGeo, snowMat);
      snowSlab.position.set(0, totalRoofApexY + snowThick / 2, 0);
      snowMesh.add(snowSlab);
    }

    // Snow pillows on window sills
    openings.filter(o => o.type === 'window').forEach(win => {
      const sillSnowGeo = new THREE.BoxGeometry(win.width + 0.08, 0.05, 0.12);
      const sillSnow = new THREE.Mesh(sillSnowGeo, snowMat);
      sillSnow.position.set(win.position.x, win.position.y - win.height / 2 + 0.02, win.position.z + 0.06);
      snowMesh?.add(sillSnow);
    });

    group.add(snowMesh);
  }

  // --------------------------------------------------------------------------
  // CUTAWAY INSULATION LAYER VIEW (Winter Mode)
  // --------------------------------------------------------------------------
  let cutawayGroup: THREE.Group | null = null;
  if (options.showCutaway) {
    cutawayGroup = new THREE.Group();
    const cornerCutX = L / 4;
    const cornerCutH = H * 0.7;
    const cornerCutW = 0.25;

    // 1. Insulation Layer (Core)
    const insulGeo = new THREE.BoxGeometry(cornerCutX * 0.8, cornerCutH, cornerCutW * 0.4);
    const insulMat = new THREE.MeshStandardMaterial({
      color: insulColor,
      roughness: 0.7
    });
    const insulMesh = new THREE.Mesh(insulGeo, insulMat);
    insulMesh.position.set(L * 0.35, plinthHeight + cornerCutH / 2 + 0.2, W / 2 + 0.05);
    cutawayGroup.add(insulMesh);

    // 2. Interior Finish Layer (Wood/Plaster)
    const intGeo = new THREE.BoxGeometry(cornerCutX * 0.7, cornerCutH * 0.9, 0.05);
    const intMat = new THREE.MeshStandardMaterial({ color: 0xFDE68A, roughness: 0.4 });
    const intMesh = new THREE.Mesh(intGeo, intMat);
    intMesh.position.set(L * 0.35, plinthHeight + cornerCutH / 2 + 0.2, W / 2 - 0.02);
    cutawayGroup.add(intMesh);

    const cutEdges = new THREE.EdgesGeometry(insulGeo);
    const cutLine = new THREE.LineSegments(cutEdges, new THREE.LineBasicMaterial({ color: 0xF59E0B }));
    cutLine.position.copy(insulMesh.position);
    cutawayGroup.add(cutLine);

    group.add(cutawayGroup);
  }

  // --------------------------------------------------------------------------
  // HEAT-LOSS HIGHLIGHT AREAS (Winter Mode)
  // --------------------------------------------------------------------------
  let heatLossMeshGroup: THREE.Group | null = null;
  if (options.showHeatLoss) {
    heatLossMeshGroup = new THREE.Group();
    openings.filter(o => o.type === 'window').forEach(win => {
      const hlGeo = new THREE.PlaneGeometry(win.width + 0.08, win.height + 0.08);
      const hlMat = new THREE.MeshBasicMaterial({
        color: 0xEF4444, // Red heat escape
        transparent: true,
        opacity: 0.75,
        side: THREE.DoubleSide
      });
      const hlMesh = new THREE.Mesh(hlGeo, hlMat);
      hlMesh.position.set(win.position.x, win.position.y, win.position.z + 0.03);
      heatLossMeshGroup?.add(hlMesh);
    });

    const roofRingGeo = new THREE.BoxGeometry(L + 0.6, 0.1, W + 0.6);
    const roofRingMat = new THREE.MeshBasicMaterial({
      color: 0xF97316, // Orange thermal bridge
      transparent: true,
      opacity: 0.6
    });
    const roofRing = new THREE.Mesh(roofRingGeo, roofRingMat);
    roofRing.position.set(0, plinthHeight + H, 0);
    heatLossMeshGroup.add(roofRing);

    group.add(heatLossMeshGroup);
  }

  // Bounding box for rain collisions
  const roofBoundingBox = new THREE.Box3(
    new THREE.Vector3(-L / 2 - 0.7, plinthHeight + H - 0.2, -W / 2 - 0.7),
    new THREE.Vector3(L / 2 + 0.7, totalRoofApexY + 0.2, W / 2 + 0.7)
  );

  return {
    group,
    surfaces,
    openings,
    roofHeight: totalRoofApexY,
    roofBoundingBox,
    waterFlowPaths,
    gutterPoints,
    snowMesh,
    cutawayGroup,
    heatLossMeshGroup,
    drainageRunoffGroup
  };
}
