import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.resolve(__dirname, '..', 'mobile_webgl2_packed.html'), 'utf8');
const m = html.match(/const BAKED_MESHES_B64 = "([^"]+)";/);
if (!m) throw new Error('BAKED_MESHES_B64 not found');

const buf = Buffer.from(m[1], 'base64');
const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
let o = 0;
const n = dv.getUint16(o, true);
o += 2;
console.log(`Mesh count: ${n}, binary size: ${(buf.length / 1024).toFixed(1)} KB`);

for (let i = 0; i < n; i++) {
  const nl = dv.getUint8(o++);
  let name = '';
  for (let j = 0; j < nl; j++) name += String.fromCharCode(dv.getUint8(o++));
  const vc = dv.getUint32(o, true); o += 4;
  const ic = dv.getUint32(o, true); o += 4;
  let minY = 1e9, maxY = -1e9;
  for (let v = 0; v < vc; v++) {
    const y = dv.getInt16(o + 2, true) / 1000;
    o += 6;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  o += vc * 3; // normals
  const matCounts = [0, 0, 0, 0, 0];
  for (let v = 0; v < vc; v++) {
    const mt = dv.getUint8(o + 3);
    if (mt <= 4) matCounts[mt]++;
    o += 4;
  }
  for (let k = 0; k < ic; k++) {
    const idx = dv.getUint16(o, true);
    o += 2;
    if (idx >= vc) throw new Error(`OOB index ${idx} >= ${vc} in ${name}`);
  }
  console.log(`  ${name.padEnd(26)} verts=${String(vc).padStart(4)} tris=${String(ic/3).padStart(5)} Y=[${minY.toFixed(2)}..${maxY.toFixed(2)}] mats=${matCounts.join('/')}`);
}
if (o !== buf.length) throw new Error(`Trailing bytes: ${o} !== ${buf.length}`);
console.log('BINARY_DECODE_100_PERCENT_VERIFIED');
