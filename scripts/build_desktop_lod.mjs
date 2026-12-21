import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');
const MOBILE_DIR = path.join(PROJECT_ROOT, 'blender', 'mobile_meshes');
const OUT_DIR = path.join(PROJECT_ROOT, 'public', 'models', 'lod');

fs.mkdirSync(OUT_DIR, { recursive: true });

const HERO_FILES = fs
  .readdirSync(MOBILE_DIR)
  .filter((f) => (f.startsWith('hero_') || f.startsWith('villain_')) && f.endsWith('.json'))
  .sort();

const MAGIC_LOD1 = 0x31444f4c; // 'LOD1'

let totalRaw = 0;
let totalGz = 0;
let totalTris = 0;

for (const file of HERO_FILES) {
  const id = file.replace(/\.json$/, '');
  const data = JSON.parse(fs.readFileSync(path.join(MOBILE_DIR, file), 'utf8'));
  const vCount = data.vCount;
  const iCount = data.idx.length;
  if (vCount > 65535) throw new Error(`${id}: vCount ${vCount} exceeds Uint16`);

  // 1. Dequantize positions & apply exact plinth centering + radius clamp (r <= 0.344) matching MiniatureRig.computePlinthFit
  const posF = new Float32Array(vCount * 3);
  for (let i = 0; i < vCount * 3; i++) {
    posF[i] = data.pos[i] / 1000.0;
  }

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
  let cx = 0, cz = 0, fitScale = 1.0;
  if (Number.isFinite(minX)) {
    cx = (minX + maxX) * 0.5;
    cz = (minZ + maxZ) * 0.5;
    let rLow = 0;
    for (let i = 0; i < vCount; i++) {
      if (posF[i * 3 + 1] < 0.14) {
        const r = Math.hypot(posF[i * 3] - cx, posF[i * 3 + 2] - cz);
        if (r > rLow) rLow = r;
      }
    }
    if (rLow > 0.344) fitScale = 0.344 / rLow;
  }

  let maxY = 1.0;
  for (let i = 0; i < vCount; i++) {
    const nx = (posF[i * 3] - cx) * fitScale;
    const ny = posF[i * 3 + 1] * fitScale;
    const nz = (posF[i * 3 + 2] - cz) * fitScale;
    posF[i * 3] = nx;
    posF[i * 3 + 1] = ny;
    posF[i * 3 + 2] = nz;
    if (ny > maxY) maxY = ny;
  }

  // 2. Partition triangles cleanly into 5 material buckets (0=Matte, 1=Metal, 2=Gloss, 3=Emissive, 4=Translucent)
  const buckets = [[], [], [], [], []];
  for (let t = 0; t + 2 < iCount; t += 3) {
    const i0 = data.idx[t], i1 = data.idx[t + 1], i2 = data.idx[t + 2];
    const m0 = data.col[i0 * 4 + 3] ?? 0;
    const m1 = data.col[i1 * 4 + 3] ?? 0;
    const m2 = data.col[i2 * 4 + 3] ?? 0;
    let bucket = m0;
    if (m0 === 4 || m1 === 4 || m2 === 4) bucket = 4;
    else if (m0 === 3 || m1 === 3 || m2 === 3) bucket = 3;
    else if (bucket < 0 || bucket > 4) bucket = 0;
    buckets[bucket].push(i0, i1, i2);
  }

  // 3. Pack header (32B) + 16-byte interleaved vertices + Uint16 sorted indices
  const totalIdx = buckets.reduce((a, b) => a + b.length, 0);
  const rawBytes = 32 + vCount * 16 + totalIdx * 2;
  const buf = Buffer.allocUnsafe(rawBytes);
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);

  dv.setUint32(0, MAGIC_LOD1, true);
  dv.setUint32(4, vCount, true);
  dv.setFloat32(8, maxY, true);
  for (let b = 0; b < 5; b++) {
    dv.setUint32(12 + b * 4, buckets[b].length, true);
  }

  let off = 32;
  for (let i = 0; i < vCount; i++) {
    const px = Math.max(-32767, Math.min(32767, Math.round(posF[i * 3] * 1000)));
    const py = Math.max(-32767, Math.min(32767, Math.round(posF[i * 3 + 1] * 1000)));
    const pz = Math.max(-32767, Math.min(32767, Math.round(posF[i * 3 + 2] * 1000)));
    dv.setInt16(off, px, true);
    dv.setInt16(off + 2, py, true);
    dv.setInt16(off + 4, pz, true);
    dv.setInt16(off + 6, 0, true);

    // Ensure unit normal before quantizing to Int8
    let nx = (data.norm[i * 3] ?? 0) / 127.0;
    let ny = (data.norm[i * 3 + 1] ?? 127) / 127.0;
    let nz = (data.norm[i * 3 + 2] ?? 0) / 127.0;
    const nl = Math.hypot(nx, ny, nz);
    if (nl > 1e-4) { nx /= nl; ny /= nl; nz /= nl; } else { nx = 0; ny = 1; nz = 0; }
    dv.setInt8(off + 8, Math.max(-127, Math.min(127, Math.round(nx * 127))));
    dv.setInt8(off + 9, Math.max(-127, Math.min(127, Math.round(ny * 127))));
    dv.setInt8(off + 10, Math.max(-127, Math.min(127, Math.round(nz * 127))));
    dv.setUint8(off + 11, 0);

    dv.setUint8(off + 12, data.col[i * 4] ?? 200);
    dv.setUint8(off + 13, data.col[i * 4 + 1] ?? 200);
    dv.setUint8(off + 14, data.col[i * 4 + 2] ?? 200);
    dv.setUint8(off + 15, data.col[i * 4 + 3] ?? 0);
    off += 16;
  }

  for (let b = 0; b < 5; b++) {
    const arr = buckets[b];
    for (let k = 0; k < arr.length; k++) {
      dv.setUint16(off, arr[k], true);
      off += 2;
    }
  }

  const gz = zlib.gzipSync(buf, { level: 9 });
  fs.writeFileSync(path.join(OUT_DIR, `${id}.lod`), gz);
  totalRaw += rawBytes;
  totalGz += gz.length;
  totalTris += totalIdx / 3;
}

console.log(
  `LOD_OK: ${HERO_FILES.length} hero board-LODs | avgTris=${Math.round(totalTris / HERO_FILES.length)} | ` +
  `raw=${(totalRaw / 1048576).toFixed(2)}MB -> gz=${(totalGz / 1048576).toFixed(2)}MB (avg ${(totalGz / HERO_FILES.length / 1024).toFixed(1)}KB/hero)`
);
