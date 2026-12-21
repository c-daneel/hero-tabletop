import * as THREE from 'three';

const MAGIC_LOD1 = 0x31444f4c; // 'LOD1'

// Exact IEC 61966-2-1 sRGB -> Linear LUT (256 entries) so vertex colors match GLB PBR colors 1:1
const SRGB_TO_LINEAR = new Float32Array(256);
for (let i = 0; i < 256; i++) {
  const c = i / 255;
  SRGB_TO_LINEAR[i] = c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

export interface BoardLodTemplate {
  geometry: THREE.BufferGeometry;
  materials: THREE.Material[];
  maxY: number;
}

/** Shared 5-bucket Studio material palette so ALL 31 heroes on the board compile ZERO extra shaders! */
export function createSharedLodMaterials(envMap: THREE.Texture | null): THREE.Material[] {
  const matteResin = new THREE.MeshPhongMaterial({
    name: 'LOD_MatteResin',
    vertexColors: true,
    specular: new THREE.Color('#202630'),
    shininess: 22,
  });

  const metallicArmor = new THREE.MeshStandardMaterial({
    name: 'LOD_MetallicArmor',
    vertexColors: true,
    metalness: 0.86,
    roughness: 0.24,
    envMap,
    envMapIntensity: 0.92,
  });

  const wetGlossy = new THREE.MeshStandardMaterial({
    name: 'LOD_WetGlossy',
    vertexColors: true,
    metalness: 0.14,
    roughness: 0.14,
    envMap,
    envMapIntensity: 0.85,
  });

  const emissiveGlow = new THREE.MeshBasicMaterial({
    name: 'LOD_EmissiveGlow',
    vertexColors: true,
    toneMapped: false,
  });

  const translucentFx = new THREE.MeshBasicMaterial({
    name: 'LOD_TranslucentFx',
    vertexColors: true,
    transparent: true,
    opacity: 0.56,
    depthWrite: false,
    side: THREE.DoubleSide,
  });

  return [matteResin, metallicArmor, wetGlossy, emissiveGlow, translucentFx];
}

async function gunzipIfNeeded(buf: ArrayBuffer): Promise<ArrayBuffer> {
  const u8 = new Uint8Array(buf);
  if (u8.length >= 2 && u8[0] === 0x1f && u8[1] === 0x8b && typeof DecompressionStream !== 'undefined') {
    const stream = new Response(buf).body!.pipeThrough(new DecompressionStream('gzip'));
    return new Response(stream).arrayBuffer();
  }
  return buf;
}

export async function fetchBoardLod(
  url: string,
  sharedMaterials: THREE.Material[],
): Promise<BoardLodTemplate> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to fetch LOD ${url}: ${res.status}`);
  const rawBuf = await gunzipIfNeeded(await res.arrayBuffer());
  const dv = new DataView(rawBuf);

  const magic = dv.getUint32(0, true);
  if (magic !== MAGIC_LOD1) throw new Error(`Invalid LOD magic in ${url}`);

  const vCount = dv.getUint32(4, true);
  const maxY = dv.getFloat32(8, true);
  const counts = [
    dv.getUint32(12, true),
    dv.getUint32(16, true),
    dv.getUint32(20, true),
    dv.getUint32(24, true),
    dv.getUint32(28, true),
  ];

  const positions = new Float32Array(vCount * 3);
  const normals = new Float32Array(vCount * 3);
  const colors = new Float32Array(vCount * 3);

  let off = 32;
  for (let i = 0; i < vCount; i++) {
    const i3 = i * 3;
    positions[i3] = dv.getInt16(off, true) * 0.001;
    positions[i3 + 1] = dv.getInt16(off + 2, true) * 0.001;
    positions[i3 + 2] = dv.getInt16(off + 4, true) * 0.001;

    normals[i3] = dv.getInt8(off + 8) / 127;
    normals[i3 + 1] = dv.getInt8(off + 9) / 127;
    normals[i3 + 2] = dv.getInt8(off + 10) / 127;

    colors[i3] = SRGB_TO_LINEAR[dv.getUint8(off + 12)];
    colors[i3 + 1] = SRGB_TO_LINEAR[dv.getUint8(off + 13)];
    colors[i3 + 2] = SRGB_TO_LINEAR[dv.getUint8(off + 14)];
    off += 16;
  }

  const totalIdx = counts[0] + counts[1] + counts[2] + counts[3] + counts[4];
  const indices = new Uint16Array(totalIdx);
  for (let k = 0; k < totalIdx; k++) {
    indices[k] = dv.getUint16(off, true);
    off += 2;
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.setIndex(new THREE.BufferAttribute(indices, 1));

  // Add ONLY non-empty material groups so Three.js issues 1-3 draw calls per hero max!
  const usedMaterials: THREE.Material[] = [];
  let start = 0;
  for (let b = 0; b < 5; b++) {
    const c = counts[b];
    if (c > 0) {
      const matIndex = usedMaterials.length;
      usedMaterials.push(sharedMaterials[b]);
      geo.addGroup(start, c, matIndex);
      start += c;
    }
  }
  geo.computeBoundingSphere();

  return { geometry: geo, materials: usedMaterials, maxY };
}

export function instantiateBoardLodMesh(tpl: BoardLodTemplate, figureId: string): THREE.Mesh {
  const mesh = new THREE.Mesh(
    tpl.geometry,
    tpl.materials.length === 1 ? tpl.materials[0] : tpl.materials,
  );
  mesh.castShadow = true;
  mesh.receiveShadow = false;
  mesh.userData.figureId = figureId;
  return mesh;
}
