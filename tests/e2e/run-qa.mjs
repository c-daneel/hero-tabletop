#!/usr/bin/env node
/**
 * HERO-TABLETOP — Full Automated E2E + Visual QA Testing Harness
 *
 * Drives BOTH the standalone Mobile WebGL2 app (mobile_webgl2_packed.html)
 * AND the Desktop Three.js app (dist/) in real headless Chrome/Edge via
 * playwright-core with hardware/SwiftShader WebGL2 rendering.
 *
 * - Interacts ONLY via real mouse/touch clicks, drags, and DOM buttons
 * - Verifies WebGL2 rendering, zero console/page/GL errors, non-blank frames
 * - Verifies live viewport/canvas aspect sync after dynamic HUD resizes & rotation
 * - Verifies pixel-exact 3D picking on street tiles, elevated rooftop front walls,
 *   and tiles behind tall miniatures
 * - Verifies opponent dial lockout & own-team read-only peek preview
 * - Plays real moves, 3D View turntable orbit, full AI turns, and real combat attacks
 * - Saves full-res screenshots + JSON/HTML report + Pillow visual contact sheet
 */

import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..', '..');
const OUT_DIR = path.join(ROOT, 'qa-artifacts');

const args = new Set(process.argv.slice(2));
const RUN_MOBILE = !args.has('--desktop-only');
const RUN_DESKTOP = !args.has('--mobile-only');
const HEADED = args.has('--headed');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
};

function findBrowserExecutable() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) {
    return process.env.CHROME_PATH;
  }
  const candidates = [
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    path.join(process.env.LOCALAPPDATA || '', 'Google\\Chrome\\Application\\chrome.exe'),
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  for (const c of candidates) {
    if (c && fs.existsSync(c)) return c;
  }
  throw new Error('No Chrome/Edge executable found. Set CHROME_PATH env var.');
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
      if (urlPath === '/favicon.ico') {
        res.writeHead(204);
        res.end();
        return;
      }
      const rel = urlPath === '/' ? 'index.html' : urlPath.replace(/^\/+/, '');
      const fullPath = path.resolve(rootDir, rel);
      if (!fullPath.startsWith(rootDir) || !fs.existsSync(fullPath) || fs.statSync(fullPath).isDirectory()) {
        res.writeHead(404);
        res.end('Not found: ' + urlPath);
        return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

async function waitForIdle(page, timeoutMs = 15000) {
  await page.waitForFunction(
    () => window.__CLIX_QA__ && !window.__CLIX_QA__.getState().animating,
    null,
    { timeout: timeoutMs },
  );
}

async function waitFrames(page, count = 4) {
  await page.evaluate(
    (n) =>
      new Promise((resolve) => {
        let i = 0;
        const step = () => (++i >= n ? resolve() : requestAnimationFrame(step));
        requestAnimationFrame(step);
      }),
    count,
  );
}

// Verify the ACTUAL GPU-composited Playwright PNG screenshot is richly rendered (non-blank!)
// Crops to the exact <canvas> bounding box and checks luminance spread & color richness via Pillow.
async function assertRenderedCanvasNonBlank(page, fullPngPath, selector, label) {
  const box = await page.evaluate((sel) => {
    const el = document.querySelector(sel);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    return {
      x: Math.max(0, Math.round(r.left * dpr)),
      y: Math.max(0, Math.round(r.top * dpr)),
      w: Math.max(1, Math.round(r.width * dpr)),
      h: Math.max(1, Math.round(r.height * dpr)),
    };
  }, selector);
  assert(box, `[${label}] Canvas element ${selector} not found`);

  const py = `
import json, math, sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
x, y, w, h = map(int, sys.argv[2:6])
crop = im.crop((x, y, min(im.width, x + w), min(im.height, y + h))).resize((96, 96))
px = list(crop.getdata())
n = len(px)
lums = [0.299*r + 0.587*g + 0.114*b for (r,g,b) in px]
mean = sum(lums) / n
std = math.sqrt(sum((v - mean)**2 for v in lums) / n)
vivid = sum(1 for (r,g,b) in px if max(r,g,b) - min(r,g,b) > 28) / n * 100.0
non_dark = sum(1 for v in lums if v > 22) / n * 100.0
print(json.dumps({"mean": round(mean,1), "std": round(std,1), "vividPct": round(vivid,1), "nonDarkPct": round(non_dark,1)}))
`;
  const raw = execFileSync('python', ['-c', py, fullPngPath, String(box.x), String(box.y), String(box.w), String(box.h)], {
    encoding: 'utf8',
  }).trim();
  const stats = JSON.parse(raw);
  assert(
    stats.std > 10 && stats.nonDarkPct > 20,
    `[${label}] Rendered WebGL canvas looks blank/flat! ${JSON.stringify(stats)}`,
  );
  return stats;
}

const results = [];
const screenshots = [];

async function runCase(suite, name, fn) {
  const t0 = Date.now();
  try {
    const details = (await fn()) || {};
    const ms = Date.now() - t0;
    results.push({ suite, name, status: 'PASS', ms, details });
    console.log(`  ✓ [${suite}] ${name} (${ms}ms)`);
  } catch (err) {
    const ms = Date.now() - t0;
    results.push({ suite, name, status: 'FAIL', ms, error: String(err?.stack || err) });
    console.error(`  ✗ [${suite}] ${name} (${ms}ms): ${err?.message || err}`);
  }
}

async function capture(page, fileName, caption) {
  const fullPath = path.join(OUT_DIR, fileName);
  await page.screenshot({ path: fullPath, type: 'png' });
  const sizeKb = +(fs.statSync(fullPath).size / 1024).toFixed(1);
  assert(sizeKb > 8, `Screenshot ${fileName} unexpectedly tiny (${sizeKb} KB)`);
  screenshots.push({ fileName, fullPath, caption, sizeKb });
  return { fileName, sizeKb };
}

async function attachErrorCollectors(page) {
  const errors = [];
  page.on('pageerror', (err) => errors.push(`PAGEERROR: ${err.message}`));
  page.on('response', (res) => {
    if (res.status() >= 400 && !res.url().endsWith('/favicon.ico')) {
      errors.push(`HTTP_${res.status()}: ${res.url()}`);
    }
  });
  page.on('requestfailed', (req) => {
    if (!req.url().endsWith('/favicon.ico')) {
      errors.push(`REQ_FAILED: ${req.url()} (${req.failure()?.errorText || 'unknown'})`);
    }
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text();
      if (text.includes('favicon.ico')) return;
      errors.push(`CONSOLE_ERROR: ${text}`);
    }
  });
  return errors;
}

const CACHED_TW_PATH = path.join(__dirname, 'vendor', 'tailwindcss.min.js');
async function installOfflineTailwindRoute(page) {
  if (!fs.existsSync(CACHED_TW_PATH)) return;
  const body = fs.readFileSync(CACHED_TW_PATH);
  await page.route('**/tailwindcss.min.js', (route) => {
    route.fulfill({ status: 200, contentType: 'application/javascript; charset=utf-8', body });
  });
}

// ============================================================================
// SUITE A: MOBILE WEBGL2 STANDALONE APP
// ============================================================================
async function runMobileSuite(browser, baseUrl) {
  console.log('\n=== SUITE A: MOBILE WEBGL2 APP (390x844 DPR 2 + Landscape) ===');
  const packedPath = path.join(ROOT, 'mobile_webgl2_packed.html');
  assert(fs.existsSync(packedPath), 'mobile_webgl2_packed.html missing — run scripts/pack_mobile_webgl2.mjs first');

  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  });
  const page = await context.newPage();
  const errors = await attachErrorCollectors(page);
  await installOfflineTailwindRoute(page);

  // Emulate Antigravity host semantic theme variables in standalone Chrome so visual QA matches the mobile app host
  await page.addInitScript(() => {
    const injectHostTheme = () => {
      if (document.getElementById('qa-host-theme')) return;
      const st = document.createElement('style');
      st.id = 'qa-host-theme';
      st.textContent = `:root {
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
      }`;
      (document.head || document.documentElement).appendChild(st);
    };
    if (document.head) injectHostTheme();
    else document.addEventListener('DOMContentLoaded', injectHostTheme, { once: true });
  });

  await runCase('mobile', '01_boot_and_card_hand_3d_showcase', async () => {
    await page.goto(`${baseUrl}/mobile_webgl2_packed.html`, { waitUntil: 'domcontentloaded', timeout: 25000 });
    await page.waitForFunction(() => Boolean(window.__CLIX_QA__), null, { timeout: 10000 });
    await waitFrames(page, 10);
    const vp = await page.evaluate(() => window.__CLIX_QA__.getViewport());
    assert(vp.meshCount === 73, `Expected 73 baked Blender meshes (31 heroes + 2 tabletop + 40 bespoke map terrain props), got ${vp.meshCount}`);
    assert(vp.glError === 0, `WebGL2 error on boot: ${vp.glError}`);

    // Verify 3D Hero-Tabletop showcase model is displayed above the center card and squad bar sits BELOW the cards!
    const st1 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st1.showcaseBpId === 'hero_thor' && st1.focusedCardId === 'hero_thor' && st1.showcaseAutoRotate === true && st1.studioStep === 'hero', `Expected Thor auto-rotating on Screen 1, got ${JSON.stringify(st1)}`);
    const handBox = await page.locator('#m-card-hand-wrap').boundingBox();
    const teamsBox = await page.locator('#m-teams-bar').boundingBox();
    assert(handBox && teamsBox && teamsBox.y >= handBox.y + handBox.height - 2, `Mobile squad bar must sit below card hand! hand=${JSON.stringify(handBox)} teams=${JSON.stringify(teamsBox)}`);
    assert(await page.locator('#m-screen-arena').evaluate((el) => el.classList.contains('hidden')), 'Arena screen should be hidden on Step 1');
    const shot = await capture(page, '01_mobile_start.png', 'Mobile Screen 1: Card Hand + 3D Thor + Bottom Squad Bar');
    await waitFrames(page, 16);
    const st2 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st2.showcaseAngle > st1.showcaseAngle + 0.05, `3D showcase model did not rotate! angle1=${st1.showcaseAngle}, angle2=${st2.showcaseAngle}`);

    // Drag diagonally across the 3D stage -> verifies free 3D pitch+yaw rotation AND disables auto-rotate!
    const stageBox = await page.locator('#m-3d-stage').boundingBox();
    assert(stageBox, 'Mobile 3D stage bounding box missing');
    const sx = stageBox.x + stageBox.width * 0.5;
    const sy = stageBox.y + stageBox.height * 0.5;
    await page.mouse.move(sx, sy);
    await page.mouse.down();
    await page.mouse.move(sx + 64, sy + 52, { steps: 10 });
    await page.mouse.up();
    await waitFrames(page, 4);
    const stDrag = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stDrag.showcaseAutoRotate === false, 'Dragging 3D showcase must disable auto-rotate!');
    assert(Math.abs(stDrag.showcasePitch - st2.showcasePitch) > 0.25, `Vertical 3D pitch did not rotate freely! pitch ${st2.showcasePitch} -> ${stDrag.showcasePitch}`);
    await waitFrames(page, 14);
    const stStill = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(Math.abs(stStill.showcaseAngle - stDrag.showcaseAngle) < 0.001, `Auto-rotate did not stay paused after drag: ${stDrag.showcaseAngle} -> ${stStill.showcaseAngle}`);
    const shotOrbit = await capture(page, '01c_mobile_free3d_orbit.png', 'Mobile Free 3D Pitched Orbit (Auto-Rotate Paused)');

    // Tap top Auto-Rotate toggle button beside 3D -> re-enables auto-rotate cleanly!
    await page.click('#btn-m-autorotate');
    await waitFrames(page, 14);
    const stAutoOn = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stAutoOn.showcaseAutoRotate === true && stAutoOn.showcaseAngle > stStill.showcaseAngle + 0.04, `Auto-rotate toggle did not resume rotation! ${JSON.stringify(stAutoOn)}`);

    // Tap next Hero-Tabletop card in fanned hand -> 3D rotating miniature & center card abilities swap!
    await page.click('#btn-m-hand-next');
    await waitFrames(page, 10);
    const st3 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st3.focusedCardId === 'hero_ironman' && st3.showcaseBpId === 'hero_ironman', `Expected Iron Man after hand next, got ${JSON.stringify(st3)}`);
    const cardTxt = await page.locator('#m-spotlight-card').innerText();
    assert(cardTxt.includes('Iron Man') && cardTxt.includes('Running Shot') && cardTxt.includes('Energy Explosion'), `Spotlight card missing abilities: ${cardTxt}`);
    const shot2 = await capture(page, '01b_mobile_card_hand_ironman.png', 'Mobile Card Hand — Iron Man + Rotating 3D Model');

    // Verify enemy AI dynamic draft reroll produces valid disjoint 3-hero squad!
    const prevEnemy = [...st3.p2Draft].sort().join(',');
    await page.click('#btn-m-enemy-reroll');
    await waitFrames(page, 4);
    const st4 = await page.evaluate(() => window.__CLIX_QA__.getState());
    const nextEnemy = [...st4.p2Draft].sort().join(',');
    assert(st4.p2Draft.length === 3 && nextEnemy !== prevEnemy, `Enemy reroll did not vary rival squad: ${prevEnemy} vs ${nextEnemy}`);
    assert(st4.p2Draft.every((id) => !st4.p1Draft.includes(id)), 'AI enemy overlapped player heroes!');
    return { renderer: vp.renderer, meshCount: vp.meshCount, pitchDelta: +(stDrag.showcasePitch - st2.showcasePitch).toFixed(2), shot: shot.fileName, shotOrbit: shotOrbit.fileName, shot2: shot2.fileName };
  });

  await runCase('mobile', '02_start_match_dynamic_enemy_and_viewport_sync', async () => {
    // Advance from Screen 1 (Heroes) -> Screen 2 (Arena Selection: vertical list left + big map picture right!)
    await page.click('#btn-m-next-arena');
    await waitFrames(page, 10);
    const stArena = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stArena.studioStep === 'arena' && stArena.showcaseBpId === null, `Expected Mobile Screen 2 arena step, got ${JSON.stringify(stArena)}`);
    const listBox = await page.locator('#m-arena-list-col').boundingBox();
    const prevBox = await page.locator('#m-arena-preview-col').boundingBox();
    assert(listBox && prevBox && listBox.x + listBox.width <= prevBox.x + 2, `Mobile vertical map list must be left of map preview! list=${JSON.stringify(listBox)} prev=${JSON.stringify(prevBox)}`);
    const b0 = await page.locator('#mobile-map-picker [data-map]').nth(0).boundingBox();
    const b1 = await page.locator('#mobile-map-picker [data-map]').nth(1).boundingBox();
    assert(b0 && b1 && b1.y >= b0.y + b0.height - 2, 'Mobile arena list items must stack vertically!');

    // Click Castle Doom in vertical list -> big map picture updates!
    await page.locator('#mobile-map-picker [data-map="latveria"]').click();
    await waitFrames(page, 12);
    assert((await page.locator('#mobile-map-meta').innerText()).includes('Castle Doom'), 'Mobile big map preview title did not update to Castle Doom');
    const shotArena = await capture(page, '01d_mobile_arena_screen.png', 'Mobile Screen 2: Vertical Map List + Big Selected Map Picture');

    // Select Downtown Manhattan and launch battle vs AI!
    await page.locator('#mobile-map-picker [data-map="manhattan"]').click();
    await waitFrames(page, 6);
    await page.click('#btn-play-ai');
    await waitFrames(page, 8);
    const st = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st.showcaseBpId === null, 'Showcase should exit when battle begins');
    const p1Bps = st.figures.filter((f) => f.team === 'heroes').map((f) => f.bpId);
    const p2Bps = st.figures.filter((f) => f.team === 'villains').map((f) => f.bpId);
    assert(p1Bps.length === 3 && p2Bps.length === 3, `Expected 3v3 match, got ${p1Bps.length}v${p2Bps.length}`);
    assert(p2Bps.every((id) => !p1Bps.includes(id)), `Dynamic AI enemy overlapped player squad: ${p1Bps} vs ${p2Bps}`);
    assert(st.log.some((l) => l.includes('Enemy AI drafted')), `Expected dynamic AI draft log entry: ${JSON.stringify(st.log)}`);

    const vp = await page.evaluate(() => window.__CLIX_QA__.getViewport());
    const expectedW = Math.round(vp.rectW * vp.dpr);
    const expectedH = Math.round(vp.rectH * vp.dpr);
    assert(
      Math.abs(vp.canvasW - expectedW) <= 2 && Math.abs(vp.canvasH - expectedH) <= 2,
      `Canvas backing store out of sync with live HUD layout! canvas=${vp.canvasW}x${vp.canvasH}, expected=${expectedW}x${expectedH} (rect=${vp.rectW}x${vp.rectH})`,
    );
    assert(Math.abs(vp.viewH - vp.rectH) <= 1, `viewH (${vp.viewH}) != rectH (${vp.rectH})`);
    const shot = await capture(page, '02_mobile_board.png', 'Mobile Match Start & Live Viewport Sync');
    const px = await assertRenderedCanvasNonBlank(page, path.join(OUT_DIR, shot.fileName), '#arena-canvas', 'mobile_board');
    return { rect: `${Math.round(vp.rectW)}x${Math.round(vp.rectH)}`, canvas: `${vp.canvasW}x${vp.canvasH}`, enemyDrafted: p2Bps, shotArena: shotArena.fileName, px, ...shot };
  });

  await runCase('mobile', '03_move_spiderman_exact_street_tile', async () => {
    // Select Spider-Man via squad pill
    await page.locator('#squad-bar button', { hasText: 'Spidey' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-row button', { hasText: 'Web-Zip' }).click();
    await waitFrames(page, 5);
    const stBefore = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stBefore.mode === 'move', `Expected move mode, got ${stBefore.mode}`);
    assert(stBefore.reachable.includes('6,5'), 'Expected (6,5) reachable by Spider-Man');
    await capture(page, '03_mobile_move_highlights.png', 'Mobile Move Highlights (Web-Zip)');

    const pt = await page.evaluate(() => window.__CLIX_QA__.tileToClient(6, 5, 'top'));
    assert(pt, 'Could not project tile (6,5)');
    await page.mouse.click(pt.clientX, pt.clientY);
    await waitForIdle(page);
    await waitFrames(page, 4);

    const stAfter = await page.evaluate(() => window.__CLIX_QA__.getState());
    const spidey = stAfter.figures.find((f) => f.id === 'hero_spiderman_1');
    assert(spidey.x === 6 && spidey.y === 5, `Spider-Man went to (${spidey.x},${spidey.y}) instead of exact (6,5)!`);
    assert(spidey.tokens === 1 && stAfter.actions === 2, `Expected 1 token & 2 actions left, got tokens=${spidey.tokens}, actions=${stAfter.actions}`);
    return { movedTo: `(${spidey.x},${spidey.y})`, actionsLeft: stAfter.actions };
  });

  await runCase('mobile', '04_move_ironman_onto_elevated_front_wall', async () => {
    await page.locator('#squad-bar button', { hasText: 'Iron Man' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-row button', { hasText: 'Move' }).click();
    await waitFrames(page, 5);
    const stBefore = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stBefore.reachable.includes('1,6'), 'Expected elevated rooftop (1,6) reachable by Iron Man');

    // Physically click the FRONT WALL of raised tile (1,6) (the exact bug reported on phone!)
    const pt = await page.evaluate(() => window.__CLIX_QA__.tileToClient(1, 6, 'frontWall'));
    assert(pt, 'Could not project elevated front wall of (1,6)');
    await page.mouse.click(pt.clientX, pt.clientY);
    await waitForIdle(page);
    await waitFrames(page, 5);

    const stAfter = await page.evaluate(() => window.__CLIX_QA__.getState());
    const im = stAfter.figures.find((f) => f.id === 'hero_ironman_1');
    assert(im.x === 1 && im.y === 6, `Clicking front wall of raised (1,6) moved Iron Man to (${im.x},${im.y}) instead of (1,6)!`);
    const shot = await capture(page, '04_mobile_elevated_rooftop.png', 'Iron Man Perched on Raised Rooftop (1,6)');
    return { movedTo: `(${im.x},${im.y})`, ...shot };
  });

  await runCase('mobile', '05_click_behind_thor_and_auto_end_turn', async () => {
    await page.locator('#squad-bar button', { hasText: 'Thor' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-row button', { hasText: 'Move' }).click();
    await waitFrames(page, 5);
    const pt = await page.evaluate(() => window.__CLIX_QA__.tileToClient(4, 6, 'top'));
    assert(pt, 'Could not project (4,6)');
    await page.mouse.click(pt.clientX, pt.clientY);

    // Wait for Thor's 3rd move (actions 1->0) to finish -> AUTO-END-TURN triggers AI Turn 1 -> Turn 2 Avengers!
    await page.waitForFunction(
      () => {
        const s = window.__CLIX_QA__?.getState();
        return s && s.turn >= 2 && s.activeTeam === 'heroes' && !s.animating;
      },
      null,
      { timeout: 28000 },
    );
    await waitFrames(page, 8);

    const stAfter = await page.evaluate(() => window.__CLIX_QA__.getState());
    const thor = stAfter.figures.find((f) => f.id === 'hero_thor_1');
    const aliveHeroes = stAfter.figures.filter((f) => f.team === 'heroes' && !f.ko).length;
    assert(thor.x === 4 && thor.y === 6, `Thor failed to move to (4,6) behind silhouette; pos=(${thor.x},${thor.y})`);
    assert(stAfter.turn === 2 && stAfter.activeTeam === 'heroes' && stAfter.actions === Math.min(3, aliveHeroes), `Auto-end-turn did not advance cleanly to Turn 2: ${JSON.stringify(stAfter)}`);
    const shot = await capture(page, '08_mobile_after_auto_end_ai_turn.png', 'Auto-End-Turn -> Turn 2 After AI');
    return { movedTo: `(${thor.x},${thor.y})`, autoEndedToTurn: stAfter.turn, ...shot };
  });

  await runCase('mobile', '06_opponent_dial_locked_ally_peek_and_ingame_cards', async () => {
    // Tap the first dynamically drafted opponent in squad bar (index 3)
    await page.locator('#squad-bar button').nth(3).click();
    await waitFrames(page, 4);
    const foeActionBtns = await page.locator('#action-row button').count();
    const foeDialBtns = await page.locator('#unit-panel [data-dial]').count();
    const foeText = await page.locator('#unit-panel').innerText();
    assert(foeActionBtns === 0, `Opponent should have 0 action buttons, got ${foeActionBtns}`);
    assert(foeDialBtns === 0, `Opponent should have 0 clickable dial buttons, got ${foeDialBtns}`);
    assert(foeText.includes('FOE') && foeText.includes('•'), `Expected FOE & hidden pips on opponent panel, got: ${foeText}`);
    const shotFoe = await capture(page, '05_mobile_opponent_locked.png', 'Opponent — Locked Read-Only Dial');

    // Bring up the full In-Game Hero-Tabletop Character Card for this ENEMY hero!
    await page.click('#btn-view-card');
    await waitFrames(page, 4);
    const stModal = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stModal.heroCardModalOpen === true, 'Expected mobile Hero-Tabletop card modal open');
    const modalText = (await page.locator('#m-card-modal-body').innerText()).toUpperCase();
    assert(modalText.includes('ENEMY CARD') && modalText.includes('POWERS & ABILITIES') && modalText.includes('ENEMY DIAL (READ-ONLY)'), `Enemy card modal missing expected sections: ${modalText}`);
    const shotEnemyCard = await capture(page, '05b_mobile_ingame_enemy_card.png', 'Mobile In-Game Full Hero-Tabletop Card (Enemy Read-Only)');

    // Flip to our own hero (Thor) inside the card modal and verify full dial is visible!
    await page.locator('#m-card-modal-tabs button').first().click();
    await waitFrames(page, 3);
    const allyModalText = (await page.locator('#m-card-modal-body').innerText()).toUpperCase();
    assert(allyModalText.includes('YOUR TEAM') && allyModalText.includes('FULL HEALTH DIAL'), `Ally card modal missing full dial: ${allyModalText}`);
    await page.click('#btn-m-close-card');
    await waitFrames(page, 3);

    // Switch to Thor (ally) and peek click #3 (index 2) — verify live click & 3D displayClick stay unchanged!
    await page.locator('#squad-bar button', { hasText: 'Thor' }).click();
    await waitFrames(page, 3);
    const stBeforePeek = await page.evaluate(() => window.__CLIX_QA__.getState());
    const thorBefore = stBeforePeek.figures.find((f) => f.id === 'hero_thor_1');
    const peekIdx = thorBefore.click === 2 ? 4 : 2;
    await page.locator(`#unit-panel [data-dial="${peekIdx}"]`).click();
    await waitFrames(page, 3);
    const allyText = await page.locator('#unit-panel').innerText();
    const st = await page.evaluate(() => window.__CLIX_QA__.getState());
    const thor = st.figures.find((f) => f.id === 'hero_thor_1');
    assert(allyText.includes(`PEEK #${peekIdx + 1}`), `Expected PEEK #${peekIdx + 1} label, got: ${allyText}`);
    assert(thor.click === thorBefore.click && thor.displayClick === thorBefore.click, `Peeking mutated live/3D click!`);
    const shotAlly = await capture(page, '06_mobile_ally_peek.png', `Ally Thor — Read-Only Peek #${peekIdx + 1}`);
    return { foeDialBtns, foeActionBtns, shotFoe: shotFoe.fileName, shotEnemyCard: shotEnemyCard.fileName, shotAlly: shotAlly.fileName };
  });

  await runCase('mobile', '07_3d_view_closeup_turntable', async () => {
    await page.locator('#squad-bar button', { hasText: 'Iron Man' }).click();
    await waitFrames(page, 3);
    await page.click('#btn-3d-view');
    await waitFrames(page, 30);
    await page.mouse.move(195, 320);
    await page.mouse.down();
    await page.mouse.move(285, 305, { steps: 10 });
    await page.mouse.up();
    await waitFrames(page, 18);
    const stInspect = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stInspect.inspectMode === true, 'Expected inspectMode=true');
    const shot = await capture(page, '07_mobile_3d_closeup.png', 'Mobile 3D View Close-Up Turntable (Iron Man)');
    await page.click('#btn-back-board');
    await waitFrames(page, 18);
    const stBack = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stBack.inspectMode === false, 'Expected inspectMode=false after Back to Board');
    return shot;
  });

  await runCase('mobile', '08_custom_maps_and_wave2_heroes_draft', async () => {
    // Draft ALL 6 brand-new Wave 2 Heroes & Villains (Hulk, Cap, Wolverine vs Thanos, Goblin, Loki)
    // across Small (Alley 8x6), Large (Castle Doom 12x10), and XL (Sanctum Nexus 14x10)!
    const mapChecks = [
      { id: 'alley', w: 8, h: 6, wave2: true, file: '09a_mobile_map_alley_wave2.png', cap: 'Wave 2 Heroes on Alleyway Ambush (8×6)' },
      { id: 'wakanda_basin', w: 20, h: 14, wave2: true, file: '09b_mobile_map_wakanda_wave2.png', cap: 'Wave 2 Heroes on Wakanda Citadel Basin (20×14 Massive)' },
      { id: 'titan_crater', w: 24, h: 16, wave2: true, file: '09c_mobile_map_titan_wave2.png', cap: 'Wave 2 Heroes on Titan Wasteland (24×16 Colossal)' },
    ];
    for (const mc of mapChecks) {
      await page.click('#btn-menu');
      await waitFrames(page, 3);
      if (mc.wave2) {
        await page.click('#btn-m-wave2');
        await waitFrames(page, 2);
      }
      await page.click('#btn-m-next-arena');
      await waitFrames(page, 4);
      await page.locator(`#mobile-map-picker [data-map="${mc.id}"]`).click();
      await waitFrames(page, 3);
      await page.click('#btn-play-ai');
      await waitFrames(page, 16);
      const st = await page.evaluate(() => window.__CLIX_QA__.getState());
      assert(st.mapId === mc.id && st.width === mc.w && st.height === mc.h, `Map switch failed for ${mc.id}: ${JSON.stringify(st)}`);
      assert(st.figures.some((f) => f.bpId === 'hero_hulk') && st.figures.some((f) => f.bpId === 'villain_thanos'), 'Wave 2 heroes not spawned!');
      const shot = await capture(page, mc.file, mc.cap);
      await assertRenderedCanvasNonBlank(page, path.join(OUT_DIR, shot.fileName), '#arena-canvas', `mobile_${mc.id}`);
    }
    return { mapsVerified: mapChecks.map((m) => m.id), wave2Verified: true };
  });

  await runCase('mobile', '08b_combo_lock_running_shot_charge_and_combat', async () => {
    // Classic 3v3 on Alleyway Ambush (8x6) for fast Turn-1 Running Shot, Charge, Combo Lock, and real combat!
    await page.click('#btn-menu');
    await waitFrames(page, 3);
    await page.click('#btn-m-classic');
    await waitFrames(page, 2);
    await page.click('#btn-m-next-arena');
    await waitFrames(page, 4);
    await page.locator('#mobile-map-picker [data-map="alley"]').click();
    await waitFrames(page, 3);
    await page.click('#btn-play-ai');
    await waitFrames(page, 12);

    // 1. Iron Man Running Shot -> move half-speed to (2,2), verify mid-combo lock, then fire at Magneto!
    await page.locator('#squad-bar button', { hasText: 'Iron Man' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-row button', { hasText: 'Run Shot' }).click();
    await waitFrames(page, 4);
    const rsBefore = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(rsBefore.mode === 'running_shot_move' && rsBefore.reachable.includes('2,2'), `Expected (2,2) in Running Shot reach: ${JSON.stringify(rsBefore.reachable)}`);

    const pt22 = await page.evaluate(() => window.__CLIX_QA__.tileToClient(2, 2, 'top'));
    await page.mouse.click(pt22.clientX, pt22.clientY);
    await waitForIdle(page);
    await waitFrames(page, 5);

    const rsLocked = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(rsLocked.mode === 'running_shot_attack', `Expected running_shot_attack, got ${rsLocked.mode}`);
    assert(rsLocked.targets.includes('villain_magneto_1'), `Expected Magneto in Running Shot targets: ${JSON.stringify(rsLocked.targets)}`);

    // Anti-exploit check: clicking another squad pill, menu, or End Turn MUST NOT cancel combo lock!
    await page.locator('#squad-bar button', { hasText: 'Thor' }).click();
    await page.click('#btn-menu');
    await waitFrames(page, 3);
    const endTurnDisabled = await page.locator('#btn-end-turn').isDisabled();
    const startModalHidden = await page.locator('#start-modal').evaluate((el) => el.classList.contains('hidden'));
    const stillLocked = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(endTurnDisabled, 'End Turn must be disabled while in running_shot_attack!');
    assert(startModalHidden, 'Menu modal must NOT open while combo-locked!');
    assert(stillLocked.selectedId === 'hero_ironman_1' && stillLocked.mode === 'running_shot_attack', `Combo lock broken! ${JSON.stringify(stillLocked)}`);

    // Now fire Running Shot at Magneto!
    const magPt = await page.evaluate(() => window.__CLIX_QA__.figureToClient('villain_magneto_1'));
    assert(magPt, 'Could not project Magneto');
    await page.mouse.click(magPt.clientX, magPt.clientY);
    await waitForIdle(page);
    await waitFrames(page, 6);

    const afterShot = await page.evaluate(() => window.__CLIX_QA__.getState());
    const imAfter = afterShot.figures.find((f) => f.id === 'hero_ironman_1');
    assert(afterShot.mode === 'idle' && imAfter.tokens === 1 && afterShot.actions === 2, `Running Shot token/action accounting wrong: ${JSON.stringify(imAfter)}, actions=${afterShot.actions}`);

    // 2. Thor Charge -> move to (4,1) adjacent to Venom, verify combo lock, then Skip Attack -> spends 1 token!
    await page.locator('#squad-bar button', { hasText: 'Thor' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-row button', { hasText: 'Charge' }).click();
    await waitFrames(page, 4);
    const pt41 = await page.evaluate(() => window.__CLIX_QA__.tileToClient(4, 1, 'top'));
    await page.mouse.click(pt41.clientX, pt41.clientY);
    await waitForIdle(page);
    await waitFrames(page, 5);

    const chgLocked = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(chgLocked.mode === 'charge_attack' && chgLocked.targets.includes('villain_venom_1'), `Expected charge_attack targeting Venom, got ${JSON.stringify(chgLocked)}`);
    await page.locator('#squad-bar button', { hasText: 'Spidey' }).click();
    await waitFrames(page, 2);
    const stillChg = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stillChg.selectedId === 'hero_thor_1' && stillChg.mode === 'charge_attack', 'Charge combo lock bypassed!');

    await page.locator('#action-row button', { hasText: 'Skip Attack' }).click();
    await waitForIdle(page);
    await waitFrames(page, 4);

    const afterSkip = await page.evaluate(() => window.__CLIX_QA__.getState());
    const thorAfter = afterSkip.figures.find((f) => f.id === 'hero_thor_1');
    assert(afterSkip.mode === 'idle' && thorAfter.tokens === 1 && afterSkip.actions === 1, `Skip Attack failed to spend token: ${JSON.stringify(thorAfter)}, actions=${afterSkip.actions}`);
    const shot = await capture(page, '09d_mobile_combat_combo.png', 'Alleyway Ambush — Post Running Shot & Charge');
    return { ironManTokens: imAfter.tokens, thorTokens: thorAfter.tokens, ...shot };
  });

  await runCase('mobile', '08c_support_powers_and_hud_chrome', async () => {
    // Test Spider-Man free Perplex (full 4-stat picker!) +1 ATK on Thor (Iron Man at (2,2) is blocked by pillar (4,3)!), plus HUD chrome controls
    await page.locator('#squad-bar button', { hasText: 'Spidey' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-row button', { hasText: 'Perplex' }).click();
    await waitFrames(page, 3);
    const subTxt = await page.locator('#action-subrow').innerText();
    assert(subTxt.includes('+SPD') && subTxt.includes('+ATK') && subTxt.includes('+DEF') && subTxt.includes('+DMG'), `Perplex stat picker missing stats: ${subTxt}`);
    const pState = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(!pState.targets.includes('hero_ironman_1'), 'Iron Man behind blocking pillar (4,3) should NOT be in Perplex LoS');
    assert(pState.mode === 'perplex_target' && pState.targets.includes('hero_thor_1'), `Expected Thor in Perplex targets: ${JSON.stringify(pState.targets)}`);
    const thorPt = await page.evaluate(() => window.__CLIX_QA__.figureToClient('hero_thor_1'));
    await page.mouse.click(thorPt.clientX, thorPt.clientY);
    await waitForIdle(page);
    await waitFrames(page, 4);

    const postPerplex = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(postPerplex.log.some((l) => l.includes('Perplex')), `Perplex missing from combat log: ${JSON.stringify(postPerplex.log)}`);
    assert(await page.locator('#action-row button', { hasText: 'Perplex' }).isDisabled(), 'Perplex must disable after use');

    // Toggle Log drawer, Clash Cam, Mute, Zoom In/Out/Reset
    await page.click('#btn-log-toggle');
    await waitFrames(page, 2);
    assert(await page.locator('#log-drawer').isVisible(), 'Combat Log drawer did not open');
    await page.click('#btn-log-close');
    await waitFrames(page, 2);
    assert(!(await page.locator('#log-drawer').isVisible()), 'Combat Log drawer did not close');

    await page.click('#btn-cam-toggle');
    await page.click('#btn-cam-toggle');
    await page.click('#btn-mute');
    assert((await page.locator('#btn-mute').innerText()).includes('🔇'), 'Mute button did not toggle to muted icon');
    await page.click('#btn-mute');
    await page.click('#btn-zoom-in');
    await page.click('#btn-zoom-out');
    await page.click('#btn-cam-reset');
    await waitFrames(page, 4);
    return { perplexVerified: true, chromeVerified: true };
  });

  await runCase('mobile', '08d_hotseat_2p_turn_pass_and_outwit', async () => {
    await page.click('#btn-menu');
    await waitFrames(page, 3);
    await page.click('#btn-m-classic');
    await page.click('#btn-m-next-arena');
    await waitFrames(page, 4);
    await page.locator('#mobile-map-picker [data-map="alley"]').click();
    await waitFrames(page, 3);
    await page.click('#btn-play-2p');
    await waitFrames(page, 10);

    // Turn 1 Heroes: End Turn -> Turn 1 Villains (human-controlled in 2P Hotseat!)
    await page.click('#btn-end-turn');
    await waitForIdle(page);
    await waitFrames(page, 5);
    const vTurn = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(vTurn.activeTeam === 'villains' && vTurn.turn === 1, `Expected Villains Turn 1 in 2P Hotseat, got ${JSON.stringify(vTurn)}`);

    // On Villains' turn: Doctor Doom dial is unlocked, while Thor dial is now locked FOE!
    await page.locator('#squad-bar button', { hasText: 'Dr. Doom' }).click();
    await waitFrames(page, 3);
    const doomDialBtns = await page.locator('#unit-panel [data-dial]').count();
    assert(doomDialBtns === 6, `Doctor Doom should have 6 own-team peek buttons on Villains' 2P turn, got ${doomDialBtns}`);

    // Test Doctor Doom free Outwit power picker against Spider-Man (clear LoS across alley!)
    await page.locator('#action-row button', { hasText: 'Outwit' }).click();
    await waitFrames(page, 3);
    const oSt = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(oSt.mode === 'outwit_target' && oSt.targets.includes('hero_spiderman_1'), `Expected Spidey in Doom Outwit targets: ${JSON.stringify(oSt.targets)}`);
    const spPt = await page.evaluate(() => window.__CLIX_QA__.figureToClient('hero_spiderman_1'));
    await page.mouse.click(spPt.clientX, spPt.clientY);
    await waitFrames(page, 4);
    const oPick = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(oPick.mode === 'outwit_power', `Expected outwit_power picker mode, got ${oPick.mode}`);
    await page.locator('#action-subrow button', { hasText: 'Super Senses' }).click();
    await waitForIdle(page);
    await waitFrames(page, 4);
    const afterOutwit = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(afterOutwit.log.some((l) => l.includes('OUTWITTED') && l.includes('Super Senses')), `Outwit missing from log: ${JSON.stringify(afterOutwit.log)}`);

    // Verify Avengers' Thor is locked FOE on Villains' turn
    await page.locator('#squad-bar button', { hasText: 'Thor' }).click();
    await waitFrames(page, 3);
    assert((await page.locator('#unit-panel [data-dial]').count()) === 0, 'Hero dial must be locked on Villains 2P turn!');
    assert((await page.locator('#action-row button').count()) === 0, 'Hero must have 0 actions on Villains 2P turn!');

    // Pass back to Heroes Turn 2
    await page.click('#btn-end-turn');
    await waitForIdle(page);
    await waitFrames(page, 4);
    const hTurn2 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(hTurn2.activeTeam === 'heroes' && hTurn2.turn === 2, `Expected Heroes Turn 2, got ${JSON.stringify(hTurn2)}`);
    return { hotseatPassed: true, outwitVerified: true };
  });

  await runCase('mobile', '09_landscape_rotation_sync', async () => {
    await page.setViewportSize({ width: 844, height: 390 });
    await waitFrames(page, 8);
    const vp = await page.evaluate(() => window.__CLIX_QA__.getViewport());
    const expectedW = Math.round(vp.rectW * vp.dpr);
    const expectedH = Math.round(vp.rectH * vp.dpr);
    assert(
      Math.abs(vp.canvasW - expectedW) <= 2 && Math.abs(vp.canvasH - expectedH) <= 2,
      `Landscape sync failed: canvas=${vp.canvasW}x${vp.canvasH}, expected=${expectedW}x${expectedH}`,
    );
    assert(vp.glError === 0, `WebGL error after rotation: ${vp.glError}`);
    const shot = await capture(page, '10_mobile_landscape.png', 'Mobile Landscape Rotation Sync (844×390)');
    return { rect: `${Math.round(vp.rectW)}x${Math.round(vp.rectH)}`, ...shot };
  });

  await runCase('mobile', '10_zero_console_and_page_errors', async () => {
    assert(errors.length === 0, `Mobile runtime errors detected:\n${errors.join('\n')}`);
    return { errorCount: 0 };
  });

  await context.close();
}

// ============================================================================
// SUITE B: DESKTOP THREE.JS APP (dist/)
// ============================================================================
async function runDesktopSuite(browser, baseUrl) {
  console.log('\n=== SUITE B: DESKTOP THREE.JS APP (1280x800) ===');
  const distIndex = path.join(ROOT, 'dist', 'index.html');
  assert(fs.existsSync(distIndex), 'dist/index.html missing — run npm run build first');

  const context = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  const errors = await attachErrorCollectors(page);
  await installOfflineTailwindRoute(page);

  // Emulate Antigravity host semantic theme variables in standalone Chrome so visual QA matches the mobile app host
  await page.addInitScript(() => {
    const injectHostTheme = () => {
      if (document.getElementById('qa-host-theme')) return;
      const st = document.createElement('style');
      st.id = 'qa-host-theme';
      st.textContent = `:root {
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
      }`;
      (document.head || document.documentElement).appendChild(st);
    };
    if (document.head) injectHostTheme();
    else document.addEventListener('DOMContentLoaded', injectHostTheme, { once: true });
  });

  await runCase('desktop', '01_boot_12_glb_models_and_card_hand_showcase', async () => {
    await page.goto(`${baseUrl}/dist/index.html`, { waitUntil: 'domcontentloaded', timeout: 25000 });
    await page.waitForFunction(
      () => {
        const btn = document.getElementById('btn-next-arena');
        return btn && !btn.disabled && window.__CLIX_QA__;
      },
      null,
      { timeout: 20000 },
    );
    await waitFrames(page, 10);
    const vp = await page.evaluate(() => window.__CLIX_QA__.getViewport());
    assert(
      (vp.catalogModelCount ?? vp.loadedModelCount) === 64 && vp.loadedModelCount >= 3,
      `Expected 64 catalog GLB models (2 base + 20 dioramas + 42 roster) with lazy boot (>=3 loaded immediately), got catalog=${vp.catalogModelCount}, loaded=${vp.loadedModelCount}`,
    );
    assert(vp.glError === 0, `WebGL error on desktop boot: ${vp.glError}`);

    // Verify Screen 1: 3D rotating showcase above cards + squad bar moved BELOW cards at the bottom!
    const st1 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st1.showcase.blueprintId === 'hero_thor' && st1.focusedCardId === 'hero_thor' && st1.showcase.autoRotate === true && st1.studioStep === 'heroes', `Expected desktop Thor auto-rotating on Screen 1: ${JSON.stringify(st1.showcase)}`);
    const dHandBox = await page.locator('.card-hand-stage').boundingBox();
    const dTeamsBox = await page.locator('.studio-teams-bar').boundingBox();
    assert(dHandBox && dTeamsBox && dTeamsBox.y >= dHandBox.y + dHandBox.height - 2, `Desktop squad bar must sit below card hand! hand=${JSON.stringify(dHandBox)} teams=${JSON.stringify(dTeamsBox)}`);
    assert(await page.locator('#studio-screen-arena').evaluate((el) => el.classList.contains('hidden')), 'Desktop Arena screen must be hidden on Step 1');
    const shotStudio = await capture(page, '10b_desktop_card_hand_studio.png', 'Desktop Screen 1: 3D Thor + Fanned Cards + Bottom Squad Bar');
    await waitFrames(page, 14);
    const st2 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st2.showcase.angle > st1.showcase.angle + 0.04, `Desktop showcase 3D model did not rotate! ${st1.showcase.angle} -> ${st2.showcase.angle}`);

    // Drag diagonally across Desktop 3D showcase -> free 3D pitch + yaw orbit AND disables auto-rotate!
    const dBox = await page.locator('#studio-3d-stage').boundingBox();
    assert(dBox, 'Desktop 3D stage box missing');
    const dsx = dBox.x + dBox.width * 0.5;
    const dsy = dBox.y + dBox.height * 0.5;
    await page.mouse.move(dsx, dsy);
    await page.mouse.down();
    await page.mouse.move(dsx + 80, dsy + 60, { steps: 10 });
    await page.mouse.up();
    await waitFrames(page, 4);
    const stDrag = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stDrag.showcase.autoRotate === false, 'Desktop drag must disable auto-rotate!');
    assert(Math.abs(stDrag.showcase.pitch - st2.showcase.pitch) > 0.25, `Desktop 3D pitch did not rotate freely! ${st2.showcase.pitch} -> ${stDrag.showcase.pitch}`);
    await waitFrames(page, 14);
    const stStill = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(Math.abs(stStill.showcase.angle - stDrag.showcase.angle) < 0.001, 'Desktop auto-rotate did not stay paused after drag!');
    const shotOrbit = await capture(page, '10d_desktop_free3d_orbit.png', 'Desktop Free 3D Pitched Orbit (Auto-Rotate Paused)');

    // Click top Auto-Rotate toggle button beside 3D Hero -> resumes auto-rotate!
    await page.click('#btn-autorotate');
    await waitFrames(page, 14);
    const stAutoOn = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stAutoOn.showcase.autoRotate === true && stAutoOn.showcase.angle > stStill.showcase.angle + 0.03, `Desktop auto-rotate toggle failed! ${JSON.stringify(stAutoOn.showcase)}`);

    // Click another card in the fanned hand -> verify 3D miniature swaps & card abilities update!
    await page.click('#btn-hand-next');
    await waitFrames(page, 10);
    const st3 = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(st3.focusedCardId === 'hero_ironman' && st3.showcase.blueprintId === 'hero_ironman', `Expected Iron Man in desktop showcase, got ${JSON.stringify(st3.showcase)}`);
    const shotSwitch = await capture(page, '10c_desktop_card_hand_ironman.png', 'Desktop Card Hand — Iron Man + Rotating 3D Model');

    // Advance from Screen 1 (Heroes) -> Screen 2 (Arena Selection: vertical map list left + big map picture right!)
    await page.click('#btn-next-arena');
    await waitFrames(page, 12);
    const stArena = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stArena.studioStep === 'arena' && stArena.showcase.blueprintId === null, `Expected Desktop Screen 2 arena step, got ${JSON.stringify(stArena)}`);
    const dListBox = await page.locator('.arena-list-panel').boundingBox();
    const dPrevBox = await page.locator('.arena-preview-panel').boundingBox();
    assert(dListBox && dPrevBox && dListBox.x + dListBox.width <= dPrevBox.x + 2, `Desktop vertical map list must be left of big map preview! list=${JSON.stringify(dListBox)} prev=${JSON.stringify(dPrevBox)}`);
    assert(dPrevBox.width > dListBox.width * 1.6, `Desktop right map preview must be a big showcase (>1.6x list width)! list=${dListBox.width} prev=${dPrevBox.width}`);
    const db0 = await page.locator('#map-picker-grid [data-map-id]').nth(0).boundingBox();
    const db1 = await page.locator('#map-picker-grid [data-map-id]').nth(1).boundingBox();
    assert(db0 && db1 && db1.y >= db0.y + db0.height - 2, 'Desktop arena list items must stack vertically!');

    // Select Castle Doom in vertical list -> verify big map preview updates and capture screenshot!
    await page.locator('#map-picker-grid [data-map-id="latveria"]').click();
    await waitFrames(page, 12);
    assert((await page.locator('#arena-preview-name').innerText()).includes('Castle Doom'), 'Desktop big map preview title did not update to Castle Doom');
    const shotArena = await capture(page, '10e_desktop_arena_screen.png', 'Desktop Screen 2: Vertical Map List + Big 3D Selected Map');

    // Switch back to Downtown Manhattan and start battle vs AI!
    await page.locator('#map-picker-grid [data-map-id="manhattan"]').click();
    await waitFrames(page, 8);
    await page.click('#btn-start-ai');
    await waitFrames(page, 10);
    const stMatch = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stMatch.showcase.blueprintId === null, 'Desktop showcase must close on battle start');
    assert(stMatch.log.some((l) => l.includes('Enemy AI drafted')), `Desktop AI dynamic draft log missing: ${JSON.stringify(stMatch.log)}`);
    const shot = await capture(page, '11_desktop_board.png', 'Desktop 3D Tabletop — Battle Start');
    const px = await assertRenderedCanvasNonBlank(page, path.join(OUT_DIR, shot.fileName), '#viewport canvas', 'desktop_board');
    return { loadedModels: vp.loadedModelCount, pitchDelta: +(stDrag.showcase.pitch - st2.showcase.pitch).toFixed(2), shotStudio: shotStudio.fileName, shotOrbit: shotOrbit.fileName, shotSwitch: shotSwitch.fileName, shotArena: shotArena.fileName, px, ...shot };
  });

  await runCase('desktop', '02_elevated_front_wall_click_opponent_lock_and_cards', async () => {
    // Select Iron Man via hero squad strip
    await page.locator('#heroes-strip .squad-pill', { hasText: 'Iron Man' }).click();
    await waitFrames(page, 4);
    await page.locator('#action-dock button', { hasText: 'Move' }).first().click();
    await waitFrames(page, 5);
    const stBefore = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stBefore.reachable.includes('1,6'), 'Expected elevated (1,6) reachable on desktop');

    // Physically click front wall of raised rooftop (1,6)
    const pt = await page.evaluate(() => window.__CLIX_QA__.tileToClient(1, 6, 'frontWall'));
    assert(pt, 'Could not project desktop (1,6) front wall');
    await page.mouse.click(pt.clientX, pt.clientY);
    await waitForIdle(page);
    await waitFrames(page, 6);

    const stAfter = await page.evaluate(() => window.__CLIX_QA__.getState());
    const im = stAfter.figures.find((f) => f.bpId === 'hero_ironman');
    assert(im && im.x === 1 && im.y === 6, `Desktop front-wall click moved Iron Man to (${im?.x},${im?.y}) instead of (1,6)!`);

    // Select first dynamically drafted enemy via villain squad strip and verify read-only locked dial!
    await page.locator('#villains-strip .squad-pill').first().click();
    await waitFrames(page, 4);
    const foeBtns = await page.locator('#figure-card [data-click-idx]').count();
    const cardText = await page.locator('#figure-card').innerText();
    assert(foeBtns === 0, `Desktop opponent had ${foeBtns} clickable dial buttons!`);
    assert(cardText.includes('OPPONENT DIAL'), `Desktop opponent card missing OPPONENT DIAL header: ${cardText}`);
    const shot = await capture(page, '12_desktop_elevated_foe.png', 'Desktop — Iron Man on Rooftop & Locked Opponent Dial');

    // Open full In-Game Hero-Tabletop Character Card modal for this ENEMY hero!
    await page.click('#btn-open-hero-card');
    await waitFrames(page, 4);
    const stModal = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stModal.heroCardModalOpen === true, 'Desktop hero card modal did not open');
    const modalTxt = await page.locator('#hc-modal-card-body').innerText();
    assert(modalTxt.includes('ENEMY CARD') && modalTxt.includes('HERO-TABLETOP POWERS & ABILITIES') && modalTxt.includes('ENEMY DIAL (READ-ONLY)'), `Desktop enemy card modal missing sections: ${modalTxt}`);
    const shotCard = await capture(page, '12b_desktop_ingame_enemy_card.png', 'Desktop In-Game Hero-Tabletop Card Viewer (Enemy)');

    // Flip to friendly hero inside modal and verify full dial table renders!
    await page.locator('#hc-modal-roster-tabs button').first().click();
    await waitFrames(page, 3);
    const allyModalTxt = await page.locator('#hc-modal-card-body').innerText();
    assert(allyModalTxt.includes('YOUR TEAM') && allyModalTxt.includes('FULL HEALTH DIAL'), `Desktop ally card modal missing full dial: ${allyModalTxt}`);
    await page.click('#btn-close-hero-card');
    await waitFrames(page, 3);

    return { ironManPos: `(${im.x},${im.y})`, foeBtns, shotCard: shotCard.fileName, ...shot };
  });

  await runCase('desktop', '03_desktop_wave2_heroes_and_custom_maps', async () => {
    // Draft ALL 6 brand-new Wave 2 Heroes & Villains on Helicarrier (12x8), Castle Doom (12x10), and Sanctum XL (14x10)!
    const dMaps = [
      { id: 'stark_plaza', w: 16, h: 12, file: '13_desktop_wave2_stark_plaza.png', cap: 'Desktop Wave 2 Heroes — Stark Tower Plaza (16×12 Huge)' },
      { id: 'wakanda_basin', w: 20, h: 14, file: '14_desktop_wave2_wakanda.png', cap: 'Desktop Wave 2 Heroes — Wakanda Citadel Basin (20×14 Massive)' },
      { id: 'titan_crater', w: 24, h: 16, file: '15_desktop_wave2_titan.png', cap: 'Desktop Wave 2 Heroes — Titan Wasteland (24×16 Colossal)' },
    ];
    for (const dm of dMaps) {
      await page.click('#btn-new-match');
      await waitFrames(page, 3);
      await page.click('#btn-preset-wave2');
      await waitFrames(page, 2);
      await page.click('#btn-next-arena');
      await waitFrames(page, 5);
      await page.locator(`#map-picker-grid [data-map-id="${dm.id}"]`).click();
      await waitFrames(page, 4);
      await page.click('#btn-start-ai');
      await waitFrames(page, 12);
      const st = await page.evaluate(() => window.__CLIX_QA__.getState());
      assert(st.mapId === dm.id && st.width === dm.w && st.height === dm.h, `Desktop map switch failed for ${dm.id}`);
      assert(st.figures.some((f) => f.bpId === 'hero_captain_america') && st.figures.some((f) => f.bpId === 'villain_goblin'), 'Desktop Wave 2 heroes not spawned!');
      const shot = await capture(page, dm.file, dm.cap);
      await assertRenderedCanvasNonBlank(page, path.join(OUT_DIR, shot.fileName), '#viewport canvas', `desktop_${dm.id}`);
    }
    return { mapsVerified: dMaps.map((d) => d.id), wave2Verified: true };
  });

  await runCase('desktop', '04_desktop_combo_lock_hotseat_outwit_and_chrome', async () => {
    await page.click('#btn-new-match');
    await waitFrames(page, 3);
    await page.click('#btn-preset-classic');
    await page.click('#btn-next-arena');
    await waitFrames(page, 5);
    await page.locator('#map-picker-grid [data-map-id="alley"]').click();
    await waitFrames(page, 4);
    await page.click('#btn-start-hotseat');
    await waitFrames(page, 10);

    // 1. Iron Man Running Shot -> (2,2) -> verify mid-combo lock blocks Escape, unit switching, and End Turn!
    await page.locator('#heroes-strip .squad-pill', { hasText: 'Iron Man' }).click();
    await waitFrames(page, 3);
    await page.locator('#action-dock button', { hasText: 'Running Shot' }).click();
    await waitFrames(page, 4);
    const pt22 = await page.evaluate(() => window.__CLIX_QA__.tileToClient(2, 2, 'top'));
    await page.mouse.click(pt22.clientX, pt22.clientY);
    await waitForIdle(page);
    await waitFrames(page, 5);

    const locked = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(locked.mode === 'running_shot_attack', `Expected desktop running_shot_attack, got ${locked.mode}`);
    await page.keyboard.press('Escape');
    await page.locator('#heroes-strip .squad-pill', { hasText: 'Thor' }).click();
    await waitFrames(page, 3);
    assert(await page.locator('#btn-end-turn').isDisabled(), 'Desktop End Turn must be disabled during combo lock!');
    const stillLocked = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(stillLocked.selectedId === 'hero_ironman_1' && stillLocked.mode === 'running_shot_attack', `Desktop combo lock broken! ${JSON.stringify(stillLocked)}`);

    // Finish combo cleanly with Skip Shot
    await page.locator('#action-dock button', { hasText: 'Skip Shot' }).click();
    await waitForIdle(page);
    await waitFrames(page, 4);
    const postSkip = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(postSkip.mode === 'idle' && postSkip.actions === 2, `Desktop Skip Shot failed: ${JSON.stringify(postSkip)}`);

    // 2. Toggle desktop chrome controls (Clash Cam, Mute, Reset Cam)
    await page.click('#btn-cam-mode');
    await page.click('#btn-cam-mode');
    await page.click('#btn-mute');
    assert((await page.locator('#btn-mute').innerText()).includes('🔇'), 'Desktop mute toggle failed');
    await page.click('#btn-mute');
    await page.click('#btn-reset-cam');

    // 3. 2P Hotseat turn pass -> Villains turn -> Doctor Doom Outwit Spider-Man + Hero card locked!
    await page.click('#btn-end-turn');
    await waitForIdle(page);
    await waitFrames(page, 5);
    const vSt = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(vSt.activeTeam === 'villains', `Desktop 2P Hotseat did not pass to villains: ${JSON.stringify(vSt)}`);

    await page.locator('#villains-strip .squad-pill', { hasText: 'Doctor Doom' }).click();
    await waitFrames(page, 3);
    assert((await page.locator('#figure-card [data-click-idx]').count()) === 6, 'Desktop Doom dial should be unlocked on Villains 2P turn!');
    await page.locator('#action-dock button', { hasText: 'Outwit' }).click();
    await waitFrames(page, 4);
    const spPt = await page.evaluate(() => window.__CLIX_QA__.figureToClient('hero_spiderman_1'));
    await page.mouse.click(spPt.clientX, spPt.clientY);
    await waitFrames(page, 4);
    await page.locator('#action-dock button', { hasText: 'Super Senses' }).click();
    await waitForIdle(page);
    await waitFrames(page, 4);
    const afterOut = await page.evaluate(() => window.__CLIX_QA__.getState());
    assert(afterOut.log.some((l) => l.includes('OUTWIT') && l.includes('Super Senses')), `Desktop Outwit missing from log: ${JSON.stringify(afterOut.log)}`);

    await page.locator('#heroes-strip .squad-pill', { hasText: 'Thor' }).click();
    await waitFrames(page, 3);
    assert((await page.locator('#figure-card [data-click-idx]').count()) === 0, 'Desktop Hero dial must be locked on Villains 2P turn!');

    assert(errors.length === 0, `Desktop runtime errors detected:\n${errors.join('\n')}`);
    return { errorCount: 0, comboLockVerified: true, hotseatOutwitVerified: true };
  });

  await context.close();
}

function writeHtmlReport(report) {
  const rows = report.results
    .map(
      (r) => `
      <tr style="border-bottom:1px solid #334155">
        <td style="padding:8px;font-weight:700;color:${r.status === 'PASS' ? '#4ade80' : '#f87171'}">${r.status}</td>
        <td style="padding:8px;color:#94a3b8">${r.suite}</td>
        <td style="padding:8px;font-family:monospace">${r.name}</td>
        <td style="padding:8px;color:#cbd5e1">${r.ms}ms</td>
        <td style="padding:8px;font-size:12px;color:#94a3b8;white-space:pre-wrap">${r.error || JSON.stringify(r.details)}</td>
      </tr>`,
    )
    .join('');

  const gallery = report.screenshots
    .map(
      (s) => `
      <figure style="margin:0;background:#1e293b;border:1px solid #334155;border-radius:12px;overflow:hidden">
        <img src="${s.fileName}" style="width:100%;display:block;max-height:420px;object-fit:contain;background:#020617"/>
        <figcaption style="padding:8px 12px;font-size:13px;color:#e2e8f0"><strong>${s.fileName}</strong> — ${s.caption} (${s.sizeKb} KB)</figcaption>
      </figure>`,
    )
    .join('');

  const html = `<!doctype html>
<html><head><meta charset="utf-8"><title>HERO-TABLETOP Visual QA Report</title></head>
<body style="margin:0;padding:24px;background:#0f172a;color:#f8fafc;font-family:system-ui,sans-serif">
  <h1 style="margin:0 0 8px">HERO-TABLETOP — Automated E2E &amp; Visual QA Report</h1>
  <p style="margin:0 0 20px;color:#94a3b8">Passed: <strong style="color:#4ade80">${report.passed}</strong> / ${report.total} • Failed: <strong style="color:${report.failed ? '#f87171' : '#4ade80'}">${report.failed}</strong> • Timestamp: ${report.timestamp}</p>
  <table style="width:100%;border-collapse:collapse;margin-bottom:28px;background:#1e293b;border-radius:10px;overflow:hidden">
    <thead><tr style="background:#020617;text-align:left"><th style="padding:8px">Status</th><th style="padding:8px">Suite</th><th style="padding:8px">Test Case</th><th style="padding:8px">Time</th><th style="padding:8px">Details</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>
  <h2>Visual Screenshots (${report.screenshots.length})</h2>
  <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px">${gallery}</div>
</body></html>`;
  fs.writeFileSync(path.join(OUT_DIR, 'report.html'), html, 'utf8');
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const executablePath = findBrowserExecutable();
  console.log(`HERO-TABLETOP Visual QA Harness\nBrowser: ${executablePath}\nOutput:  ${OUT_DIR}`);

  const { server, baseUrl } = await startStaticServer(ROOT);
  const browser = await chromium.launch({
    executablePath,
    headless: !HEADED,
    args: [
      '--enable-webgl',
      '--ignore-gpu-blocklist',
      '--use-gl=angle',
      '--use-angle=swiftshader-webgl',
      '--enable-unsafe-swiftshader',
      '--no-sandbox',
      '--disable-dev-shm-usage',
    ],
  });

  try {
    if (RUN_MOBILE) await runMobileSuite(browser, baseUrl);
    if (RUN_DESKTOP) await runDesktopSuite(browser, baseUrl);
  } finally {
    await browser.close();
    server.close();
  }

  const passed = results.filter((r) => r.status === 'PASS').length;
  const failed = results.filter((r) => r.status === 'FAIL').length;
  const report = {
    timestamp: new Date().toISOString(),
    browser: executablePath,
    total: results.length,
    passed,
    failed,
    results,
    screenshots,
  };
  fs.writeFileSync(path.join(OUT_DIR, 'report.json'), JSON.stringify(report, null, 2), 'utf8');
  writeHtmlReport(report);

  // Build labeled PNG contact sheet via Python Pillow if available
  const sheetScript = path.join(__dirname, 'make_contact_sheet.py');
  if (fs.existsSync(sheetScript) && screenshots.length > 0) {
    try {
      execFileSync('python', [sheetScript, OUT_DIR], { stdio: 'inherit' });
    } catch (e) {
      console.warn('Contact sheet skipped:', e.message);
    }
  }

  console.log(`\n=== SUMMARY: ${passed}/${results.length} PASSED (${failed} failed) | ${screenshots.length} screenshots saved ===`);
  if (failed > 0) process.exit(1);
}

main().catch((err) => {
  console.error('HARNESS FATAL:', err);
  process.exit(1);
});
