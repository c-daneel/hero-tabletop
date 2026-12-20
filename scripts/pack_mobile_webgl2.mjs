import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');
const MOBILE_DIR = path.join(PROJECT_ROOT, 'blender', 'mobile_meshes');
const TEMPLATE_PATH = path.join(PROJECT_ROOT, 'mobile_webgl2_template.html');
const OUT_PATH = path.join(PROJECT_ROOT, 'mobile_webgl2_packed.html');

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
  'clix_base',
  'action_token',
  'terrain_elevated',
  'terrain_blocking_pillar',
  'terrain_blocking_van',
  'terrain_hindering_rubble',
];

const meshes = MESH_NAMES.map((name) => {
  const fp = path.join(MOBILE_DIR, `${name}.json`);
  const data = JSON.parse(fs.readFileSync(fp, 'utf8'));
  const vCount = data.vCount;
  const iCount = data.idx.length;
  if (vCount > 65535) throw new Error(`${name} exceeds Uint16 vCount: ${vCount}`);
  if (data.pos.length !== vCount * 3) throw new Error(`${name} pos mismatch`);
  if (data.norm.length !== vCount * 3) throw new Error(`${name} norm mismatch`);
  if (data.col.length !== vCount * 4) throw new Error(`${name} col mismatch`);
  return { name, vCount, iCount, ...data };
});

// Compute exact byte size (little-endian tightly packed)
let totalBytes = 2; // Uint16 meshCount
for (const m of meshes) {
  totalBytes += 1 + m.name.length; // nameLen + ASCII bytes
  totalBytes += 4 + 4;             // vCount + iCount
  totalBytes += m.vCount * 3 * 2;  // Int16 pos
  totalBytes += m.vCount * 3 * 1;  // Int8 norm
  totalBytes += m.vCount * 4 * 1;  // Uint8 rgba
  totalBytes += m.iCount * 2;      // Uint16 indices
}

const buf = Buffer.allocUnsafe(totalBytes);
const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
let off = 0;

dv.setUint16(off, meshes.length, true);
off += 2;

for (const m of meshes) {
  dv.setUint8(off, m.name.length);
  off += 1;
  for (let i = 0; i < m.name.length; i++) {
    dv.setUint8(off++, m.name.charCodeAt(i));
  }
  dv.setUint32(off, m.vCount, true); off += 4;
  dv.setUint32(off, m.iCount, true); off += 4;

  for (let i = 0; i < m.pos.length; i++) {
    dv.setInt16(off, Math.max(-32767, Math.min(32767, m.pos[i])), true);
    off += 2;
  }
  for (let i = 0; i < m.norm.length; i++) {
    dv.setInt8(off, Math.max(-127, Math.min(127, m.norm[i])));
    off += 1;
  }
  for (let i = 0; i < m.col.length; i++) {
    dv.setUint8(off, Math.max(0, Math.min(255, m.col[i])));
    off += 1;
  }
  for (let i = 0; i < m.idx.length; i++) {
    dv.setUint16(off, m.idx[i], true);
    off += 2;
  }
}

if (off !== totalBytes) throw new Error(`Byte offset mismatch: ${off} !== ${totalBytes}`);

const b64 = buf.toString('base64');
const tpl = fs.readFileSync(TEMPLATE_PATH, 'utf8');
const token = '"__BAKED_MESHES_B64__"';
if (!tpl.includes(token)) throw new Error('Placeholder token not found in template!');
const packed = tpl.replace(token, JSON.stringify(b64));
fs.writeFileSync(OUT_PATH, packed, 'utf8');

// Verify syntax of packed inline JS
const scriptMatch = packed.match(/<script>([\s\S]*?)<\/script>/);
if (!scriptMatch) throw new Error('Inline script tag missing!');
new Function(scriptMatch[1]);

console.log(
  `PACK_OK: ${meshes.length} real Blender meshes | raw=${(totalBytes / 1024).toFixed(1)} KB | b64=${(b64.length / 1024).toFixed(1)} KB | finalHTML=${(Buffer.byteLength(packed) / 1024).toFixed(1)} KB`,
);
for (const m of meshes) {
  console.log(`  - ${m.name}: ${m.vCount} verts, ${m.iCount / 3} tris`);
}
