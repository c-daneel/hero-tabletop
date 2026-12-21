import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');
const MOBILE_DIR = path.join(PROJECT_ROOT, 'blender', 'mobile_meshes');
const TEMPLATE_PATH = path.join(PROJECT_ROOT, 'mobile_webgl2_template.html');
const OUT_PATH = path.join(PROJECT_ROOT, 'mobile_webgl2_packed.html');

const MAGIC_MTH2 = 0x3248544d; // 'MTH2'

const MESH_NAMES = [
  'hero_spiderman',
  'hero_ironman',
  'hero_thor',
  'hero_captain_america',
  'hero_wolverine',
  'hero_hulk',
  'villain_doom',
  'villain_magneto',
  'villain_venom',
  'villain_loki',
  'villain_goblin',
  'villain_thanos',
  // Wave 3: 19 new sculpted Studio heroes & villains (#013..#031)
  'hero_professor_x',
  'hero_cyclops',
  'hero_jean_grey',
  'hero_nightcrawler',
  'hero_gambit',
  'hero_beast',
  'villain_doc_ock',
  'villain_mystique',
  'hero_storm',
  'hero_hawkeye',
  'hero_scarlet_witch',
  'hero_vision',
  'hero_starlord',
  'hero_rocket',
  'hero_groot',
  'hero_silver_surfer',
  'hero_captain_marvel',
  'hero_black_panther',
  'hero_deadpool',
  // Wave 4: 8 new sculpted heroes/villains + 3 Colossal 300pt Cosmic Entities (#032..#042)
  'villain_juggernaut',
  'hero_she_hulk',
  'hero_thing',
  'hero_quicksilver',
  'hero_valkyrie',
  'hero_war_machine',
  'villain_sandman',
  'hero_mantis',
  'villain_celestial',
  'villain_galactus',
  'villain_ego',
  'clix_base',
  'action_token',
  // 40 bespoke map-tailored terrain props (4 per arena across all 10 arenas!)
  'terrain_alley_elev', 'terrain_alley_block_a', 'terrain_alley_block_b', 'terrain_alley_hind',
  'terrain_manhattan_elev', 'terrain_manhattan_block_a', 'terrain_manhattan_block_b', 'terrain_manhattan_hind',
  'terrain_helicarrier_elev', 'terrain_helicarrier_block_a', 'terrain_helicarrier_block_b', 'terrain_helicarrier_hind',
  'terrain_latveria_elev', 'terrain_latveria_block_a', 'terrain_latveria_block_b', 'terrain_latveria_hind',
  'terrain_nexus_elev', 'terrain_nexus_block_a', 'terrain_nexus_block_b', 'terrain_nexus_hind',
  'terrain_stark_elev', 'terrain_stark_block_a', 'terrain_stark_block_b', 'terrain_stark_hind',
  'terrain_asgard_elev', 'terrain_asgard_block_a', 'terrain_asgard_block_b', 'terrain_asgard_hind',
  'terrain_wakanda_elev', 'terrain_wakanda_block_a', 'terrain_wakanda_block_b', 'terrain_wakanda_hind',
  'terrain_danger_elev', 'terrain_danger_block_a', 'terrain_danger_block_b', 'terrain_danger_hind',
  'terrain_titan_elev', 'terrain_titan_block_a', 'terrain_titan_block_b', 'terrain_titan_hind',
  // 10 Full-3D Sculpted Diorama Arenas (Wave 1 + Wave 2)
  'diorama_savage_land',
  'diorama_sakaar',
  'diorama_raft',
  'diorama_knowhere',
  'diorama_atlantis',
  'diorama_jotunheim',
  'diorama_madripoor',
  'diorama_subway',
  'diorama_quantum',
  'diorama_cairo',
];

const align4 = (n) => (n + 3) & ~3;

// Pre-bake plinth centering/scaling, unit normals, opaque/translucent sort & bounds at pack time!
const prepared = MESH_NAMES.map((name) => {
  const fp = path.join(MOBILE_DIR, `${name}.json`);
  const data = JSON.parse(fs.readFileSync(fp, 'utf8'));
  const vCount = data.vCount;
  const iCount = data.idx.length;
  if (vCount > 65535) throw new Error(`${name} exceeds Uint16 vCount: ${vCount}`);
  if (data.pos.length !== vCount * 3) throw new Error(`${name} pos mismatch`);
  if (data.norm.length !== vCount * 3) throw new Error(`${name} norm mismatch`);
  if (data.col.length !== vCount * 4) throw new Error(`${name} col mismatch`);

  // 1. Dequantize positions & pre-bake exact hero/villain plinth centering + radius fit (r <= 0.344)
  const posF = new Float32Array(vCount * 3);
  for (let i = 0; i < vCount * 3; i++) posF[i] = data.pos[i] / 1000.0;

  if (name.startsWith('hero_') || name.startsWith('villain_')) {
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (let i = 0; i < vCount; i++) {
      const x = posF[i * 3], y = posF[i * 3 + 1], z = posF[i * 3 + 2];
      if (y < 0.14) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (z < minZ) minZ = z;
        if (z > maxZ) maxZ = z;
      }
    }
    if (Number.isFinite(minX)) {
      const cx = (minX + maxX) * 0.5;
      const cz = (minZ + maxZ) * 0.5;
      let rLow = 0;
      for (let i = 0; i < vCount; i++) {
        if (posF[i * 3 + 1] < 0.14) {
          const r = Math.hypot(posF[i * 3] - cx, posF[i * 3 + 2] - cz);
          if (r > rLow) rLow = r;
        }
      }
      const fitScale = rLow > 0.344 ? (0.344 / rLow) : 1.0;
      for (let i = 0; i < vCount; i++) {
        posF[i * 3]     = (posF[i * 3] - cx) * fitScale;
        posF[i * 3 + 1] = posF[i * 3 + 1] * fitScale;
        posF[i * 3 + 2] = (posF[i * 3 + 2] - cz) * fitScale;
      }
    }
  }

  let minY = Infinity, maxY = -Infinity, maxR = 0;
  for (let i = 0; i < vCount; i++) {
    const x = posF[i * 3], y = posF[i * 3 + 1], z = posF[i * 3 + 2];
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
    const r = Math.hypot(x, z);
    if (r > maxR) maxR = r;
  }

  // 2. Pre-partition indices into opaque (matType 0..3) and translucent (matType 4)
  const opIdx = [];
  const trIdx = [];
  for (let t = 0; t + 2 < iCount; t += 3) {
    const i0 = data.idx[t], i1 = data.idx[t + 1], i2 = data.idx[t + 2];
    const m0 = data.col[i0 * 4 + 3];
    const m1 = data.col[i1 * 4 + 3];
    const m2 = data.col[i2 * 4 + 3];
    if (m0 === 4 || m1 === 4 || m2 === 4) trIdx.push(i0, i1, i2);
    else opIdx.push(i0, i1, i2);
  }
  const sortedIdx = new Uint16Array(opIdx.length + trIdx.length);
  sortedIdx.set(opIdx, 0);
  sortedIdx.set(trIdx, opIdx.length);

  // 3. Build 16-byte GPU-interleaved vertex buffer:
  //    [0..5] Int16 pos*1000 | [6..7] pad | [8..10] Int8 unit norm*127 | [11] pad | [12..15] Uint8 rgba
  const vertBuf = Buffer.allocUnsafe(vCount * 16);
  const vdv = new DataView(vertBuf.buffer, vertBuf.byteOffset, vertBuf.byteLength);
  for (let i = 0; i < vCount; i++) {
    const o = i * 16;
    vdv.setInt16(o,     Math.max(-32767, Math.min(32767, Math.round(posF[i * 3] * 1000))), true);
    vdv.setInt16(o + 2, Math.max(-32767, Math.min(32767, Math.round(posF[i * 3 + 1] * 1000))), true);
    vdv.setInt16(o + 4, Math.max(-32767, Math.min(32767, Math.round(posF[i * 3 + 2] * 1000))), true);
    vdv.setInt16(o + 6, 0, true);

    let nx = data.norm[i * 3] / 127.0;
    let ny = data.norm[i * 3 + 1] / 127.0;
    let nz = data.norm[i * 3 + 2] / 127.0;
    const nl = Math.hypot(nx, ny, nz);
    if (nl > 1e-4) { nx /= nl; ny /= nl; nz /= nl; } else { nx = 0; ny = 1; nz = 0; }
    vdv.setInt8(o + 8,  Math.max(-127, Math.min(127, Math.round(nx * 127))));
    vdv.setInt8(o + 9,  Math.max(-127, Math.min(127, Math.round(ny * 127))));
    vdv.setInt8(o + 10, Math.max(-127, Math.min(127, Math.round(nz * 127))));
    vdv.setUint8(o + 11, 0);

    vdv.setUint8(o + 12, Math.max(0, Math.min(255, data.col[i * 4])));
    vdv.setUint8(o + 13, Math.max(0, Math.min(255, data.col[i * 4 + 1])));
    vdv.setUint8(o + 14, Math.max(0, Math.min(255, data.col[i * 4 + 2])));
    vdv.setUint8(o + 15, Math.max(0, Math.min(255, data.col[i * 4 + 3])));
  }

  return {
    name,
    vCount,
    opaqueCount: opIdx.length,
    transCount: trIdx.length,
    minY: Number.isFinite(minY) ? minY : 0,
    maxY: Number.isFinite(maxY) ? maxY : 1.0,
    maxR: maxR || 0.4,
    vertBuf,
    sortedIdx,
  };
});

// Compute TOC + 4-byte-aligned payload offsets
let tocBytes = 8; // magic(4) + meshCount(2) + flags(2)
for (const m of prepared) {
  tocBytes += 1 + m.name.length + 5 * 4 + 3 * 4; // nameLen + name + 5 Uint32 + 3 Float32
}
let dataCursor = align4(tocBytes);
for (const m of prepared) {
  m.vertByteOff = dataCursor;
  dataCursor = align4(dataCursor + m.vertBuf.length);
  m.idxByteOff = dataCursor;
  dataCursor = align4(dataCursor + m.sortedIdx.byteLength);
}
const totalBytes = dataCursor;

const buf = Buffer.alloc(totalBytes);
const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
let off = 0;

dv.setUint32(off, MAGIC_MTH2, true); off += 4;
dv.setUint16(off, prepared.length, true); off += 2;
dv.setUint16(off, 0, true); off += 2;

for (const m of prepared) {
  dv.setUint8(off++, m.name.length);
  for (let i = 0; i < m.name.length; i++) dv.setUint8(off++, m.name.charCodeAt(i));
  dv.setUint32(off, m.vCount, true); off += 4;
  dv.setUint32(off, m.opaqueCount, true); off += 4;
  dv.setUint32(off, m.transCount, true); off += 4;
  dv.setUint32(off, m.vertByteOff, true); off += 4;
  dv.setUint32(off, m.idxByteOff, true); off += 4;
  dv.setFloat32(off, m.minY, true); off += 4;
  dv.setFloat32(off, m.maxY, true); off += 4;
  dv.setFloat32(off, m.maxR, true); off += 4;
}

for (const m of prepared) {
  m.vertBuf.copy(buf, m.vertByteOff);
  Buffer.from(m.sortedIdx.buffer, m.sortedIdx.byteOffset, m.sortedIdx.byteLength).copy(buf, m.idxByteOff);
}

const gzBuf = zlib.gzipSync(buf, { level: 9 });
const b64 = gzBuf.toString('base64');

// Pack compact 784px Mobile Diorama Board JPEGs for WebGL2 floor/chasm texture parity!
const DIORAMA_TEX_IDS = [
  'diorama_savage_land',
  'diorama_sakaar',
  'diorama_raft',
  'diorama_knowhere',
  'diorama_atlantis',
  'diorama_jotunheim',
  'diorama_madripoor',
  'diorama_subway',
  'diorama_quantum',
  'diorama_cairo',
];
const dioramaTexMap = {};
let dioramaTexBytes = 0;
for (const did of DIORAMA_TEX_IDS) {
  const jp = path.join(MOBILE_DIR, `${did}_mob.jpg`);
  if (fs.existsSync(jp)) {
    const jb = fs.readFileSync(jp);
    dioramaTexBytes += jb.length;
    dioramaTexMap[did] = `data:image/jpeg;base64,${jb.toString('base64')}`;
  }
}

const tpl = fs.readFileSync(TEMPLATE_PATH, 'utf8');
const token = '"__BAKED_MESHES_B64__"';
if (!tpl.includes(token)) throw new Error('Placeholder token not found in template!');
let packed = tpl.replace(token, JSON.stringify(b64));
const texToken = '"__DIORAMA_TEX_MAP__"';
if (packed.includes(texToken)) {
  packed = packed.replace(texToken, JSON.stringify(dioramaTexMap));
}
fs.writeFileSync(OUT_PATH, packed, 'utf8');

// Verify syntax of packed inline JS
const scriptMatch = packed.match(/<script>([\s\S]*?)<\/script>/);
if (!scriptMatch) throw new Error('Inline script tag missing!');
new Function(scriptMatch[1]);

console.log(
  `PACK_OK (MTH2+GZIP): ${prepared.length} real Blender meshes + ${Object.keys(dioramaTexMap).length} diorama textures (${(dioramaTexBytes / 1024).toFixed(1)} KB) | ` +
  `raw=${(totalBytes / 1024).toFixed(1)} KB | gzip=${(gzBuf.length / 1024).toFixed(1)} KB | finalHTML=${(Buffer.byteLength(packed) / 1024).toFixed(1)} KB`,
);
