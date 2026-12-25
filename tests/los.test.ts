/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest';
import mobileTemplateHtml from '../mobile_webgl2_template.html?raw';
import {
  areAdjacentOnBoard,
  checkLineOfSight,
  classifyComboReachableTiles,
  createInitialGameState,
  evaluateTargetLoS,
  getFigure,
  getLoSIgnoreFigureIds,
  getReachableTiles,
  getValidRangedTargets,
  getValidSupportTargets,
  gridDistance,
  resolveAttack,
} from '../src/game/engine';
import { MAP_LIST } from '../src/game/map';
import type { GameState, GridCoord } from '../src/game/types';

function seqRng(values: number[]): () => number {
  let i = 0;
  return () => values[i++ % values.length];
}

/**
 * Independent dense analytic reference ray-vs-grid LoS checker (supersampled with exact
 * half-integer boundary crossings) to verify zero missed blocking/elevated/rim/hindering tiles.
 */
function referenceExactLoS(
  state: GameState,
  fromPos: GridCoord,
  toPos: GridCoord,
  ignoreFigureIds: Set<string> = new Set(),
): { clear: boolean; hindered: boolean } {
  if (fromPos.x === toPos.x && fromPos.y === toPos.y) return { clear: true, hindered: false };
  const fromTile = state.tiles[fromPos.y][fromPos.x];
  const toTile = state.tiles[toPos.y][toPos.x];
  const sameElev = fromTile.elevation === toTile.elevation;
  const maxElev = Math.max(fromTile.elevation, toTile.elevation);
  const minElev = Math.min(fromTile.elevation, toTile.elevation);
  let hindered = toTile.terrain === 'hindering';

  const blocks = (tx: number, ty: number): boolean => {
    const t = state.tiles[ty]?.[tx];
    if (!t) return false;
    if (t.terrain === 'blocking') return true;
    if (sameElev && t.elevation > maxElev) return true;
    if (!sameElev && t.elevation >= maxElev) return true;
    const occ = state.figures.find((f) => !f.ko && f.pos.x === tx && f.pos.y === ty);
    if (occ && !ignoreFigureIds.has(occ.instanceId) && t.elevation >= maxElev) return true;
    return false;
  };
  const hinders = (tx: number, ty: number): boolean => {
    const t = state.tiles[ty]?.[tx];
    return Boolean(t && t.terrain === 'hindering' && t.elevation >= minElev);
  };

  const dx = toPos.x - fromPos.x;
  const dy = toPos.y - fromPos.y;
  const ts: Array<{ t: number; ax: 'x' | 'y' }> = [];
  if (dx !== 0) {
    for (let x = Math.min(fromPos.x, toPos.x); x < Math.max(fromPos.x, toPos.x); x++) {
      const t = (x + 0.5 - fromPos.x) / dx;
      if (t > 1e-9 && t < 1 - 1e-9) ts.push({ t, ax: 'x' });
    }
  }
  if (dy !== 0) {
    for (let y = Math.min(fromPos.y, toPos.y); y < Math.max(fromPos.y, toPos.y); y++) {
      const t = (y + 0.5 - fromPos.y) / dy;
      if (t > 1e-9 && t < 1 - 1e-9) ts.push({ t, ax: 'y' });
    }
  }
  ts.sort((a, b) => a.t - b.t);
  const events: Array<{ t: number; x: boolean; y: boolean }> = [];
  for (const c of ts) {
    const prev = events[events.length - 1];
    if (prev && Math.abs(c.t - prev.t) < 1e-7) {
      if (c.ax === 'x') prev.x = true;
      else prev.y = true;
    } else {
      events.push({ t: c.t, x: c.ax === 'x', y: c.ax === 'y' });
    }
  }

  let t0 = 0;
  for (let i = 0; i <= events.length; i++) {
    const t1 = i < events.length ? events[i].t : 1;
    const tm = (t0 + t1) * 0.5;
    const cx = Math.floor(fromPos.x + dx * tm + 0.5);
    const cy = Math.floor(fromPos.y + dy * tm + 0.5);
    if (!((cx === fromPos.x && cy === fromPos.y) || (cx === toPos.x && cy === toPos.y))) {
      if (blocks(cx, cy)) return { clear: false, hindered };
      if (hinders(cx, cy)) hindered = true;
    }
    if (i < events.length && events[i].x && events[i].y) {
      const vx = fromPos.x + dx * events[i].t;
      const vy = fromPos.y + dy * events[i].t;
      const x0 = Math.round(vx - 0.5);
      const y0 = Math.round(vy - 0.5);
      const [a, b] = dx * dy > 0 ? [[x0 + 1, y0], [x0, y0 + 1]] : [[x0, y0], [x0 + 1, y0 + 1]];
      const ba = blocks(a[0], a[1]);
      const bb = blocks(b[0], b[1]);
      if (ba && bb) return { clear: false, hindered };
      if ((hinders(a[0], a[1]) || ba) && (hinders(b[0], b[1]) || bb)) hindered = true;
    }
    t0 = t1;
  }
  return { clear: true, hindered };
}

describe('Comprehensive Line of Sight & Ranged Attack Verification (All 20 Maps)', () => {
  it('fixes previously missed blocking-tile & rooftop-rim edge cases on Manhattan and Helicarrier', () => {
    const manhattan = createInitialGameState('hotseat', 'manhattan');
    // Clear figures out of the way so we test pure terrain LoS
    for (const f of manhattan.figures) f.ko = true;

    // Previously skipped elevated rim (8,1)[e1] on t in (0.100, 0.125)
    expect(checkLineOfSight(manhattan, { x: 9, y: 1 }, { x: 4, y: 5 }).clear).toBe(false);
    expect(checkLineOfSight(manhattan, { x: 4, y: 5 }, { x: 9, y: 1 }).clear).toBe(false);

    // Previously shot straight through blocking newsstand (2,5) on t in (0.6875, 0.7000)
    expect(checkLineOfSight(manhattan, { x: 8, y: 2 }, { x: 0, y: 7 }).clear).toBe(false);
    expect(checkLineOfSight(manhattan, { x: 0, y: 7 }, { x: 8, y: 2 }).clear).toBe(false);

    // Helicarrier: previously skipped blocking tile (8,5) on t in (0.900, 0.9167)
    const heli = createInitialGameState('hotseat', 'helicarrier');
    for (const f of heli.figures) f.ko = true;
    expect(checkLineOfSight(heli, { x: 3, y: 0 }, { x: 9, y: 5 }).clear).toBe(false);
    expect(checkLineOfSight(heli, { x: 9, y: 5 }, { x: 3, y: 0 }).clear).toBe(false);
  });

  it('matches exact analytic LoS and guarantees 100% clear-LoS symmetry across ALL 20 maps', () => {
    for (const map of MAP_LIST) {
      const state = createInitialGameState('hotseat', map.id);
      for (const f of state.figures) f.ko = true; // Pure terrain sweep

      const walkable: GridCoord[] = [];
      for (let y = 0; y < state.height; y++) {
        for (let x = 0; x < state.width; x++) {
          const t = state.tiles[y][x];
          if (t.terrain !== 'blocking' && t.terrain !== 'lava') {
            walkable.push({ x, y });
          }
        }
      }

      // Full O(N^2) sweep on <=120-tile arenas, dense stride-2 sweep on larger/colossal arenas
      const step = walkable.length > 120 ? 2 : 1;
      for (let i = 0; i < walkable.length; i += step) {
        const a = walkable[i];
        for (let j = i + 1; j < walkable.length; j += step) {
          const b = walkable[j];
          if (gridDistance(a, b) > 10) continue; // Maximum ranged reach in roster is 10
          const fwd = checkLineOfSight(state, a, b);
          const rev = checkLineOfSight(state, b, a);
          const refFwd = referenceExactLoS(state, a, b);
          const refRev = referenceExactLoS(state, b, a);

          expect(fwd.clear, `${map.id} (${a.x},${a.y})->(${b.x},${b.y}) clear`).toBe(refFwd.clear);
          expect(rev.clear, `${map.id} (${b.x},${b.y})->(${a.x},${a.y}) clear`).toBe(refRev.clear);
          expect(fwd.clear, `${map.id} (${a.x},${a.y})<->(${b.x},${b.y}) symmetry`).toBe(rev.clear);
          if (fwd.clear) {
            expect(fwd.hindered, `${map.id} (${a.x},${a.y})->(${b.x},${b.y}) hindered`).toBe(refFwd.hindered);
          }
          if (rev.clear) {
            expect(rev.hindered, `${map.id} (${b.x},${b.y})->(${a.x},${a.y}) hindered`).toBe(refRev.hindered);
          }
        }
      }
    }
  });

  it('enforces Giant/Colossal LoS over non-Giants while Giants still block each other', () => {
    const state = createInitialGameState(
      'hotseat',
      'manhattan',
      ['hero_ironman', 'hero_spiderman', 'hero_hulk'],
      ['villain_galactus', 'villain_juggernaut', 'villain_venom'],
      { heroPointLimit: 500, villainPointLimit: 500 },
    );
    const ironman = getFigure(state, 'hero_ironman_1')!; // Standard (range 7)
    const spidey = getFigure(state, 'hero_spiderman_1')!; // Standard
    const hulk = getFigure(state, 'hero_hulk_1')!; // Giant
    const galactus = getFigure(state, 'villain_galactus_1')!; // Colossal (Giant, range 10)
    const juggernaut = getFigure(state, 'villain_juggernaut_1')!; // Giant
    const venom = getFigure(state, 'villain_venom_1')!; // Standard

    // Line up along clear column x=4:
    // Iron Man (4,7), Spider-Man (4,5), Venom (4,3), Galactus (4,1), move Hulk & Juggernaut aside
    ironman.pos = { x: 4, y: 7 };
    spidey.pos = { x: 4, y: 5 };
    venom.pos = { x: 4, y: 3 };
    galactus.pos = { x: 4, y: 1 };
    hulk.pos = { x: 0, y: 0 };
    juggernaut.pos = { x: 9, y: 7 };

    // 1. Standard Iron Man CANNOT shoot Standard Venom through Standard Spider-Man!
    expect(evaluateTargetLoS(state, ironman, venom, 'ranged').clear).toBe(false);
    expect(getValidRangedTargets(state, ironman).some((r) => r.target.instanceId === venom.instanceId)).toBe(false);

    // 2. Standard Iron Man CAN shoot Colossal Galactus over Standard Spider-Man & Standard Venom!
    expect(evaluateTargetLoS(state, ironman, galactus, 'ranged').clear).toBe(true);
    expect(getValidRangedTargets(state, ironman).some((r) => r.target.instanceId === galactus.instanceId)).toBe(true);

    // 3. Colossal Galactus CAN shoot Standard Iron Man right over Standard Venom & Standard Spider-Man!
    expect(evaluateTargetLoS(state, galactus, ironman, 'ranged').clear).toBe(true);
    expect(getValidRangedTargets(state, galactus).some((r) => r.target.instanceId === ironman.instanceId)).toBe(true);

    // 4. Put Giant Hulk at (4,4) between Galactus and Iron Man -> Giant STILL blocks Giant!
    hulk.pos = { x: 4, y: 4 };
    expect(evaluateTargetLoS(state, galactus, ironman, 'ranged').clear).toBe(false);
    expect(evaluateTargetLoS(state, ironman, galactus, 'ranged').clear).toBe(false);
    expect(getLoSIgnoreFigureIds(state, galactus, ironman).has(hulk.instanceId)).toBe(false);
  });

  it('enforces Stealth, range, engagement lockout, hindering +1 DEF, and defensive resolveAttack validation', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    const ironman = getFigure(state, 'hero_ironman_1')!; // Range 7, ATK 11 (+1 RCE), DMG 3 (+1 RCE)
    const thor = getFigure(state, 'hero_thor_1')!;
    const spidey = getFigure(state, 'hero_spiderman_1')!;
    const doom = getFigure(state, 'villain_doom_1')!; // DEF 18
    const venom = getFigure(state, 'villain_venom_1')!; // Click 2 = Stealth
    const magneto = getFigure(state, 'villain_magneto_1')!;

    // Park unused figures safely out of the way
    thor.pos = { x: 0, y: 0 };
    spidey.pos = { x: 1, y: 0 };
    magneto.pos = { x: 9, y: 0 };

    // 1. Blocked by solid wall (Yellow Cab at (2,4)): both evaluateTargetLoS AND resolveAttack must refuse!
    ironman.pos = { x: 1, y: 4 };
    doom.pos = { x: 3, y: 4 };
    expect(evaluateTargetLoS(state, ironman, doom, 'ranged').clear).toBe(false);
    expect(resolveAttack(state, ironman.instanceId, doom.instanceId, { isRanged: true })).toHaveLength(0);

    // 2. Out of range (distance 8 > Iron Man range 7): refused!
    ironman.pos = { x: 0, y: 3 };
    doom.pos = { x: 8, y: 3 };
    expect(evaluateTargetLoS(state, ironman, doom, 'ranged').clear).toBe(false);
    expect(resolveAttack(state, ironman.instanceId, doom.instanceId, { isRanged: true })).toHaveLength(0);

    // 3. Stealth in hindering terrain (3,5): refused for both ranged & opposing support!
    ironman.pos = { x: 3, y: 7 };
    venom.pos = { x: 3, y: 5 };
    venom.clickIndex = 1; // Stealth
    expect(evaluateTargetLoS(state, ironman, venom, 'ranged').clear).toBe(false);
    expect(evaluateTargetLoS(state, ironman, venom, 'support').clear).toBe(false);
    expect(resolveAttack(state, ironman.instanceId, venom.instanceId, { isRanged: true })).toHaveLength(0);

    // 4. Engaged in same-elevation melee: ranged attack refused!
    ironman.pos = { x: 4, y: 4 };
    venom.pos = { x: 4, y: 5 };
    doom.pos = { x: 4, y: 1 };
    expect(evaluateTargetLoS(state, ironman, doom, 'ranged').clear).toBe(false);
    expect(resolveAttack(state, ironman.instanceId, doom.instanceId, { isRanged: true })).toHaveLength(0);

    // 5. Elevated vs ground adjacent does NOT lock ranged attacks!
    ironman.pos = { x: 1, y: 6 }; // elevated (1)
    venom.pos = { x: 2, y: 6 }; // ground (0)
    expect(areAdjacentOnBoard(state, ironman.pos, venom.pos)).toBe(false);
    expect(evaluateTargetLoS(state, ironman, venom, 'ranged').clear).toBe(true);

    // 6. Hindering terrain adds +1 DEF on ranged attacks (shoot across hindering (3,5))
    venom.pos = { x: 9, y: 7 };
    ironman.pos = { x: 3, y: 7 }; // ground
    doom.pos = { x: 3, y: 3 }; // ground; crosses hindering (3,5) -> hindered!
    const losH = evaluateTargetLoS(state, ironman, doom, 'ranged');
    expect(losH.clear).toBe(true);
    expect(losH.hindered).toBe(true);
    const evH = resolveAttack(state, ironman.instanceId, doom.instanceId, {
      isRanged: true,
      rng: seqRng([0.55, 0.35]), // d1=4, d2=3 -> 7 + 11 + 1 RCE = 19 vs 18 + 1 hindered = 19 (HIT!)
    });
    expect(evH).toHaveLength(1);
    expect(evH[0].defenseTotal).toBe(19);
    expect(evH[0].hit).toBe(true);
  });

  it('handles elevated hindering tiles on Midtown Subway properly (elevated-to-elevated vs ground-to-elevated)', () => {
    const st = createInitialGameState('hotseat', 'midtown_subway');
    const elevHinderTiles: GridCoord[] = [];
    for (let y = 0; y < st.height; y++) {
      for (let x = 0; x < st.width; x++) {
        const t = st.tiles[y][x];
        if (t.terrain === 'hindering' && t.elevation === 1) {
          elevHinderTiles.push({ x, y });
        }
      }
    }
    expect(elevHinderTiles.length).toBeGreaterThan(0);

    // Every elevated hindering tile must hinder ranged attacks targeting a figure standing on it
    const [hTile] = elevHinderTiles;
    const ironman = getFigure(st, 'hero_ironman_1')!;
    const doom = getFigure(st, 'villain_doom_1')!;
    for (const f of st.figures) {
      if (f.instanceId !== ironman.instanceId && f.instanceId !== doom.instanceId) f.ko = true;
    }
    doom.pos = { ...hTile };
    // Find a clear elevated or ground tile within range 6 that has clear LoS to hTile
    let tested = false;
    for (let y = 0; y < st.height && !tested; y++) {
      for (let x = 0; x < st.width && !tested; x++) {
        const t = st.tiles[y][x];
        if (t.terrain === 'blocking' || t.terrain === 'lava') continue;
        const d = gridDistance({ x, y }, hTile);
        if (d < 2 || d > 6) continue;
        ironman.pos = { x, y };
        const los = evaluateTargetLoS(st, ironman, doom, 'ranged');
        if (los.clear) {
          expect(los.hindered).toBe(true);
          tested = true;
        }
      }
    }
    expect(tested).toBe(true);
  });

  it('executes live ranged attacks (clear, hindered & blocked) cleanly on ALL 20 maps', () => {
    for (const map of MAP_LIST) {
      const state = createInitialGameState('hotseat', map.id);
      const ironman = getFigure(state, 'hero_ironman_1')!; // Range 7
      const doom = getFigure(state, 'villain_doom_1')!;
      // Remove other figures so we can test pure terrain ranged engagements deterministically
      for (const f of state.figures) {
        if (f.instanceId !== ironman.instanceId && f.instanceId !== doom.instanceId) f.ko = true;
      }

      let foundClearShot = false;
      let foundBlockedShot = false;
      const walkable: GridCoord[] = [];
      for (let y = 0; y < state.height; y++) {
        for (let x = 0; x < state.width; x++) {
          const t = state.tiles[y][x];
          if (t.terrain !== 'blocking' && t.terrain !== 'lava') walkable.push({ x, y });
        }
      }

      // 1. Find a guaranteed clear ranged shot and execute resolveAttack
      for (let i = 0; i < walkable.length && !foundClearShot; i++) {
        for (let j = i + 1; j < walkable.length && !foundClearShot; j++) {
          const a = walkable[i];
          const b = walkable[j];
          const d = gridDistance(a, b);
          if (d < 2 || d > 7) continue;
          ironman.pos = { ...a };
          doom.pos = { ...b };
          const valid = getValidRangedTargets(state, ironman);
          if (valid.length === 1) {
            ironman.actedThisTurn = false;
            ironman.actionTokens = 0;
            state.actionsRemaining = 3;
            const prevClick = doom.clickIndex;
            const evts = resolveAttack(state, ironman.instanceId, doom.instanceId, {
              isRanged: true,
              rng: seqRng([0.9, 0.75]), // d1=6, d2=5 -> guaranteed hit
            });
            expect(evts, `${map.id} clear ranged attack`).toHaveLength(1);
            expect(evts[0].hit, `${map.id} clear ranged hit`).toBe(true);
            expect(doom.clickIndex, `${map.id} damage applied`).toBeGreaterThan(prevClick);
            foundClearShot = true;
          }
        }
      }
      expect(foundClearShot, `${map.id} should have at least one valid clear ranged shot`).toBe(true);

      // 2. Find a guaranteed blocked in-range shot (distance 2..7) and verify BOTH getValidRangedTargets & resolveAttack refuse it
      doom.clickIndex = 0;
      doom.ko = false;
      for (let i = 0; i < walkable.length && !foundBlockedShot; i++) {
        for (let j = i + 1; j < walkable.length && !foundBlockedShot; j++) {
          const a = walkable[i];
          const b = walkable[j];
          const d = gridDistance(a, b);
          if (d < 2 || d > 7) continue;
          ironman.pos = { ...a };
          doom.pos = { ...b };
          const los = evaluateTargetLoS(state, ironman, doom, 'ranged');
          if (!los.clear) {
            expect(getValidRangedTargets(state, ironman)).toHaveLength(0);
            expect(resolveAttack(state, ironman.instanceId, doom.instanceId, { isRanged: true })).toHaveLength(0);
            foundBlockedShot = true;
          }
        }
      }
      expect(foundBlockedShot, `${map.id} should have at least one terrain-blocked in-range shot`).toBe(true);
    }
  });

  it('keeps Mobile WebGL2 checkLoS 100% bit-for-bit identical to Desktop checkLineOfSight on ALL 20 maps', () => {
    const fnMatch = mobileTemplateHtml.match(/function checkLoS\(st, from, to, ignoreIds = new Set\(\)\) \{[\s\S]*?\n  \}/);
    expect(fnMatch, 'Mobile checkLoS function should exist').toBeTruthy();

    // Compile Mobile checkLoS with stubbed getFigAt so we can execute it directly against every map!
    const buildMobileCheckLoS = new Function(
      'getFigAt',
      `${fnMatch![0]}\nreturn checkLoS;`,
    ) as (
      getFigAt: (st: { figures: Array<{ id: string; ko: boolean; pos: GridCoord }> }, p: GridCoord) => { id: string } | undefined,
    ) => (st: unknown, from: GridCoord, to: GridCoord, ignoreIds?: Set<string>) => { clear: boolean; hindered: boolean };

    const mobileCheckLoS = buildMobileCheckLoS((st, p) =>
      st.figures.find((f) => !f.ko && f.pos.x === p.x && f.pos.y === p.y),
    );

    // Also confirm Mobile LoS laser supports energy_explosion_attack & evalTargetLoS
    expect(mobileTemplateHtml).toContain("mode === 'energy_explosion_attack'");
    expect(mobileTemplateHtml).toContain('evalTargetLoS(state, a, b,');
    expect(mobileTemplateHtml).toContain('function classifyComboReachable(');

    for (const map of MAP_LIST) {
      const desktopState = createInitialGameState('hotseat', map.id);
      for (const f of desktopState.figures) f.ko = true;
      const mobileState = {
        tiles: desktopState.tiles.map((row) =>
          row.map((t) => ({ x: t.x, y: t.y, terrain: t.terrain, elev: t.elevation })),
        ),
        figures: [] as Array<{ id: string; ko: boolean; pos: GridCoord }>,
      };

      const walkable: GridCoord[] = [];
      for (let y = 0; y < desktopState.height; y++) {
        for (let x = 0; x < desktopState.width; x++) {
          const t = desktopState.tiles[y][x];
          if (t.terrain !== 'blocking' && t.terrain !== 'lava') walkable.push({ x, y });
        }
      }

      const step = walkable.length > 100 ? 3 : 2;
      for (let i = 0; i < walkable.length; i += step) {
        const a = walkable[i];
        for (let j = i + 1; j < walkable.length; j += step) {
          const b = walkable[j];
          if (gridDistance(a, b) > 10) continue;
          const dRes = checkLineOfSight(desktopState, a, b);
          const mRes = mobileCheckLoS(mobileState, a, b);
          expect(mRes.clear, `Mobile vs Desktop ${map.id} (${a.x},${a.y})->(${b.x},${b.y}) clear`).toBe(dRes.clear);
          if (dRes.clear) {
            expect(mRes.hindered, `Mobile vs Desktop ${map.id} (${a.x},${a.y})->(${b.x},${b.y}) hindered`).toBe(
              dRes.hindered,
            );
          }
        }
      }
    }
  });

  it('classifies Running Shot & Charge landing squares into Clear, Hindered, and Move-Only accurately', () => {
    const state = createInitialGameState('hotseat', 'alley');
    const ironman = getFigure(state, 'hero_ironman_1')!; // Running Shot, Rng 6, Fly
    const thor = getFigure(state, 'hero_thor_1')!; // Charge, Fly
    const doom = getFigure(state, 'villain_doom_1')!;
    const venom = getFigure(state, 'villain_venom_1')!;
    const magneto = getFigure(state, 'villain_magneto_1')!;
    const spidey = getFigure(state, 'hero_spiderman_1')!;

    spidey.pos = { x: 0, y: 5 };
    ironman.pos = { x: 1, y: 5 };
    thor.pos = { x: 3, y: 5 };
    doom.pos = { x: 4, y: 0 };
    venom.pos = { x: 2, y: 1 }; // hindering cover + click 2 Stealth!
    venom.clickIndex = 1;
    magneto.pos = { x: 6, y: 2 };

    // 1. Running Shot classification for Iron Man
    const rsReach = getReachableTiles(state, ironman, { maxSteps: 5 });
    const rsMap = classifyComboReachableTiles(state, ironman, rsReach.paths, 'running_shot');
    // (3,1) is adjacent to Venom (2,1) & Doom (4,0) -> melee locked -> move-only!
    expect(rsMap.get('3,1')?.tier).toBe('move');
    expect(rsMap.get('3,1')?.targets).toHaveLength(0);
    // (4,2) has clear LoS straight north to Doom (4,0) -> 'clear'!
    expect(rsMap.get('4,2')?.tier).toBe('clear');
    expect(rsMap.get('4,2')?.targets.some((t) => t.target.instanceId === doom.instanceId)).toBe(true);
    // Venom is in hindering cover with Stealth -> NEVER targetable from any Running Shot square!
    for (const entry of rsMap.values()) {
      expect(entry.targets.some((t) => t.target.instanceId === venom.instanceId)).toBe(false);
    }

    // 2. Charge classification for Thor
    const chgReach = getReachableTiles(state, thor, { maxSteps: 5 });
    const chgMap = classifyComboReachableTiles(state, thor, chgReach.paths, 'charge');
    // (3,1) is adjacent to both Doom (4,0) & Venom (2,1) -> 'clear' with 2 targets!
    expect(chgMap.get('3,1')?.tier).toBe('clear');
    expect(chgMap.get('3,1')?.targets).toHaveLength(2);
    // (1,4) is far from all enemies -> 'move'!
    expect(chgMap.get('1,4')?.tier).toBe('move');
    expect(chgMap.get('1,4')?.targets).toHaveLength(0);
  });
});
