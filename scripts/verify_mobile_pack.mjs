import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const html = fs.readFileSync(path.resolve(__dirname, '..', 'mobile_webgl2_packed.html'), 'utf8');
const m = html.match(/const BAKED_MESHES_B64 = "([^"]+)";/);
if (!m) throw new Error('BAKED_MESHES_B64 not found');

const compressed = Buffer.from(m[1], 'base64');
const isGzip = compressed.length >= 2 && compressed[0] === 0x1f && compressed[1] === 0x8b;
const buf = isGzip ? zlib.gunzipSync(compressed) : compressed;
const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);

const magic = dv.getUint32(0, true);
if (magic !== 0x3248544d) throw new Error(`Unexpected binary magic: 0x${magic.toString(16)}`);
const n = dv.getUint16(4, true);
let o = 8;
console.log(
  `Mesh count: ${n}, raw: ${(buf.length / 1024).toFixed(1)} KB, gzip: ${(compressed.length / 1024).toFixed(1)} KB, html: ${(Buffer.byteLength(html) / 1024).toFixed(1)} KB`,
);

for (let i = 0; i < n; i++) {
  const nl = dv.getUint8(o++);
  let name = '';
  for (let j = 0; j < nl; j++) name += String.fromCharCode(dv.getUint8(o++));
  const vc = dv.getUint32(o, true); o += 4;
  const opCount = dv.getUint32(o, true); o += 4;
  const trCount = dv.getUint32(o, true); o += 4;
  const vOff = dv.getUint32(o, true); o += 4;
  const iOff = dv.getUint32(o, true); o += 4;
  const minY = dv.getFloat32(o, true); o += 4;
  const maxY = dv.getFloat32(o, true); o += 4;
  const maxR = dv.getFloat32(o, true); o += 4;

  if (vOff % 4 !== 0 || iOff % 4 !== 0) throw new Error(`Unaligned offsets in ${name}: vOff=${vOff}, iOff=${iOff}`);
  if (vOff + vc * 16 > buf.length) throw new Error(`Vertex buffer OOB in ${name}`);
  const ic = opCount + trCount;
  if (iOff + ic * 2 > buf.length) throw new Error(`Index buffer OOB in ${name}`);

  const matCounts = [0, 0, 0, 0, 0, 0, 0, 0];
  for (let v = 0; v < vc; v++) {
    const mt = dv.getUint8(vOff + v * 16 + 15);
    if (mt <= 7) matCounts[mt]++;
  }
  for (let k = 0; k < ic; k++) {
    const idx = dv.getUint16(iOff + k * 2, true);
    if (idx >= vc) throw new Error(`OOB index ${idx} >= ${vc} in ${name}`);
  }
  console.log(
    `  ${name.padEnd(26)} verts=${String(vc).padStart(5)} tris=${String(ic / 3).padStart(5)} (op=${opCount / 3},tr=${trCount / 3}) Y=[${minY.toFixed(2)}..${maxY.toFixed(2)}] r=${maxR.toFixed(2)} mats=${matCounts.join('/')}`,
  );
}
console.log('BINARY_DECODE_100_PERCENT_VERIFIED');
