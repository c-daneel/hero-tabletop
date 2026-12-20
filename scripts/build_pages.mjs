import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, '..');
const DIST_DIR = path.join(PROJECT_ROOT, 'dist');
const MOBILE_PACKED_PATH = path.join(PROJECT_ROOT, 'mobile_webgl2_packed.html');
const TW_VENDOR_SRC = path.join(PROJECT_ROOT, 'tests', 'e2e', 'vendor', 'tailwindcss.min.js');

if (!fs.existsSync(DIST_DIR) || !fs.existsSync(path.join(DIST_DIR, 'index.html'))) {
  throw new Error('dist/index.html missing — run "npm run build" before build_pages.mjs');
}
if (!fs.existsSync(MOBILE_PACKED_PATH)) {
  throw new Error('mobile_webgl2_packed.html missing — run "npm run pack:mobile" before build_pages.mjs');
}
if (!fs.existsSync(TW_VENDOR_SRC)) {
  throw new Error('tests/e2e/vendor/tailwindcss.min.js missing');
}

// 1. Copy local Tailwind bundle so GitHub Pages mobile edition has zero third-party CDN dependencies
const vendorDir = path.join(DIST_DIR, 'vendor');
fs.mkdirSync(vendorDir, { recursive: true });
fs.copyFileSync(TW_VENDOR_SRC, path.join(vendorDir, 'tailwindcss.min.js'));

// 2. Build standalone GitHub Pages Mobile Edition at dist/mobile.html with built-in dark theme tokens
const standaloneThemeStyle = `  <style id="pages-standalone-theme">
    :root {
      color-scheme: dark;
      --background: #0b1120;
      --foreground: #f8fafc;
      --card: #111827;
      --border: #334155;
      --primary: #3b82f6;
      --primary-foreground: #ffffff;
      --secondary: #1e293b;
      --secondary-foreground: #e2e8f0;
      --muted-foreground: #94a3b8;
      --warning: #f59e0b;
      --error: #ef4444;
    }
  </style>
`;

let mobileHtml = fs.readFileSync(MOBILE_PACKED_PATH, 'utf8');
mobileHtml = mobileHtml.replace(
  'https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js',
  './vendor/tailwindcss.min.js',
);
mobileHtml = mobileHtml.replace(
  /<title>[\s\S]*?<\/title>/,
  '<title>HERO TABLETOP — Mobile 3D Tabletop</title>',
);
if (!mobileHtml.includes('id="pages-standalone-theme"')) {
  mobileHtml = mobileHtml.replace('</head>', `${standaloneThemeStyle}</head>`);
}
fs.writeFileSync(path.join(DIST_DIR, 'mobile.html'), mobileHtml, 'utf8');

// 3. Add a phone-only floating switcher pill to dist/index.html (hidden on desktop > 820px)
const indexPath = path.join(DIST_DIR, 'index.html');
let indexHtml = fs.readFileSync(indexPath, 'utf8');
const phoneSwitchSnippet = `<style id="pages-mobile-switch-css">
  #pages-mobile-switch { display: none; }
  @media (max-width: 820px) {
    #pages-mobile-switch {
      display: inline-flex; align-items: center; gap: 6px;
      position: fixed; top: 8px; right: 8px; z-index: 9999;
      padding: 6px 12px; border-radius: 999px;
      background: #1d4ed8; color: #ffffff; border: 1px solid #60a5fa;
      font: 700 12px/1.2 system-ui, -apple-system, sans-serif;
      text-decoration: none; box-shadow: 0 6px 20px rgba(0,0,0,0.5);
    }
  }
</style>
<a id="pages-mobile-switch" href="./mobile.html">📱 Mobile Edition →</a>`;

if (!indexHtml.includes('id="pages-mobile-switch"')) {
  indexHtml = indexHtml.replace('</body>', `${phoneSwitchSnippet}\n</body>`);
  fs.writeFileSync(indexPath, indexHtml, 'utf8');
}

// 4. Write .nojekyll so GitHub Pages serves every asset directly without Jekyll processing
fs.writeFileSync(path.join(DIST_DIR, '.nojekyll'), '', 'utf8');

const mobileKb = (fs.statSync(path.join(DIST_DIR, 'mobile.html')).size / 1024).toFixed(1);
const modelCount = fs.readdirSync(path.join(DIST_DIR, 'models')).filter((f) => f.endsWith('.glb')).length;
console.log(`PAGES_BUILD_OK: dist/index.html + dist/mobile.html (${mobileKb} KB) + ${modelCount} GLB models + .nojekyll`);
