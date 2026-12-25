/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest';
import mobileTemplateHtml from '../mobile_webgl2_template.html?raw';
import {
  areAdjacentOnBoard,
  checkLineOfSight,
  createInitialGameState,
  endTurn,
  finishComboWithoutAttack,
  getActionsForPointBudget,
  getBlueprint,
  getCurrentClick,
  getEffectiveStats,
  getFigure,
  getMaxTargets,
  getNextActionableFigure,
  getOutwittablePowers,
  getReachableTiles,
  getTeamTurnActionLimit,
  getValidCloseTargets,
  getValidOutwitTargets,
  getValidRangedTargets,
  getValidSupportTargets,
  hasActivePower,
  hasFlight,
  hasRemainingCostedActions,
  hasRemainingFigureActions,
  hasRemainingTeamActions,
  hasTacticalFreeActions,
  isCosmicEntity,
  isGiant,
  isIndomitable,
  needsBreakAway,
  resolveAttack,
  resolveMove,
  resolveOutwit,
  resolvePerplex,
  resolvePoison,
  resolveQuake,
} from '../src/game/engine';
import { INITIAL_UI_MAP_ID, MAP_LIST } from '../src/game/map';
import { POWERS } from '../src/game/powers';
import {
  ALL_HERO_IDS,
  ALL_ROSTER_IDS,
  ALL_VILLAIN_IDS,
  getCardPowers,
  HERO_SQUAD_IDS,
  ROSTER,
  VILLAIN_SQUAD_IDS,
  WAVE2_HERO_IDS,
  WAVE2_VILLAIN_IDS,
} from '../src/game/roster';
import { buildRandomSquad, chooseAiSquad, chooseNextAiAction } from '../src/game/ai';
import { clampTeamPoints, DEFAULT_TEAM_POINTS, MAX_TEAM_POINTS, MIN_TEAM_POINTS } from '../src/game/types';

function sequenceRng(values: number[]): () => number {
  let idx = 0;
  return () => {
    const v = values[idx % values.length];
    idx++;
    return v;
  };
}

describe('HERO-TABLETOP Hero-Tabletop Rules Engine (Avengers vs Masters of Doom)', () => {
  it('initializes balanced 300pt 3v3 Avengers vs Masters of Doom squads with valid dials', () => {
    const state = createInitialGameState('vs_ai');
    expect(state.figures).toHaveLength(6);
    expect(state.activeTeam).toBe('heroes');
    expect(state.actionsRemaining).toBe(3);

    const heroPoints = HERO_SQUAD_IDS.reduce((sum, id) => sum + ROSTER[id].points, 0);
    const villainPoints = VILLAIN_SQUAD_IDS.reduce((sum, id) => sum + ROSTER[id].points, 0);
    expect(heroPoints).toBe(300);
    expect(villainPoints).toBe(300);

    // Validate all 6 iconic characters exist and have valid power slots on every dial click
    for (const fig of state.figures) {
      const bp = getBlueprint(fig);
      expect(getCurrentClick(fig)?.clickNumber).toBe(1);
      for (const click of bp.dial) {
        if (click.speedPower) expect(POWERS[click.speedPower].slot).toBe('speed');
        if (click.attackPower) expect(POWERS[click.attackPower].slot).toBe('attack');
        if (click.defensePower) expect(POWERS[click.defensePower].slot).toBe('defense');
        if (click.damagePower) expect(POWERS[click.damagePower].slot).toBe('damage');
      }
    }

    const thor = getFigure(state, 'hero_thor_1')!;
    const ironman = getFigure(state, 'hero_ironman_1')!;
    const spidey = getFigure(state, 'hero_spiderman_1')!;
    const doom = getFigure(state, 'villain_doom_1')!;
    const magneto = getFigure(state, 'villain_magneto_1')!;
    const venom = getFigure(state, 'villain_venom_1')!;

    expect(getEffectiveStats(state, thor).defense).toBe(18);
    expect(getBlueprint(ironman).dial).toHaveLength(6);
    expect(getBlueprint(spidey).dial).toHaveLength(5);
    expect(getBlueprint(doom).dial).toHaveLength(6);
    expect(getBlueprint(magneto).dial).toHaveLength(6);
    expect(getBlueprint(venom).dial).toHaveLength(6);
  });

  it('enforces Pushing Damage for shield figures, protects Indomitable figures, and clears rested tokens on endTurn', () => {
    const state = createInitialGameState('hotseat');
    const thor = getFigure(state, 'hero_thor_1')!; // defenseSymbol: 'indomitable'
    const spidey = getFigure(state, 'hero_spiderman_1')!; // defenseSymbol: 'shield'
    expect(isIndomitable(thor)).toBe(true);
    expect(isIndomitable(spidey)).toBe(false);

    // Turn 1: Move both Thor & Spider-Man -> 1 token each, no pushing damage
    resolveMove(state, thor.instanceId, { x: 4, y: 6 });
    resolveMove(state, spidey.instanceId, { x: 3, y: 5 });
    expect(thor.actionTokens).toBe(1);
    expect(spidey.actionTokens).toBe(1);
    expect(thor.clickIndex).toBe(0);
    expect(spidey.clickIndex).toBe(0);

    // End Avengers turn -> Masters of Doom turn -> End Villains turn -> Avengers Turn 2
    endTurn(state);
    endTurn(state);
    expect(thor.actionTokens).toBe(1);
    expect(spidey.actionTokens).toBe(1);

    // Turn 2: Push Spider-Man (shield) -> 2 tokens + 1 click pushing damage!
    const spideyPush = resolveMove(state, spidey.instanceId, { x: 3, y: 4 });
    expect(spidey.actionTokens).toBe(2);
    expect(spidey.clickIndex).toBe(1);
    expect(spideyPush.some((e) => e.type === 'push_damage' && e.clicksDealt === 1)).toBe(true);

    // Turn 2: Push Thor (Indomitable!) -> 2 tokens + 0 pushing damage!
    const thorPush = resolveMove(state, thor.instanceId, { x: 4, y: 5 });
    expect(thor.actionTokens).toBe(2);
    expect(thor.clickIndex).toBe(0);
    expect(thorPush.some((e) => e.type === 'push_damage' && e.indomitableProtected && e.clicksDealt === 0)).toBe(true);

    // Turn 3: Don't act with Thor or Spider-Man -> endTurn clears tokens back to 0!
    endTurn(state);
    endTurn(state);
    const clearEvents = endTurn(state);
    expect(thor.actionTokens).toBe(0);
    expect(spidey.actionTokens).toBe(0);
    expect(clearEvents.some((e) => e.type === 'clear_tokens' && e.actorId === thor.instanceId)).toBe(true);
  });

  it('respects Blocking terrain LoS and Venom Hindering Stealth protection', () => {
    const state = createInitialGameState('hotseat');
    // Tile (2,4) is blocking Yellow Cab: LoS from (0,4) to (4,4) must be blocked
    const blocked = checkLineOfSight(state, { x: 0, y: 4 }, { x: 4, y: 4 });
    expect(blocked.clear).toBe(false);

    // Venom on click 2 has Stealth; standing on hindering rubble (3,5) hides from Iron Man at (3,7)
    const ironman = getFigure(state, 'hero_ironman_1')!;
    const venom = getFigure(state, 'villain_venom_1')!;
    ironman.pos = { x: 3, y: 7 };
    venom.pos = { x: 3, y: 5 };
    venom.clickIndex = 1; // Stealth active!
    const hiddenTargets = getValidRangedTargets(state, ironman);
    expect(hiddenTargets.some((t) => t.target.instanceId === venom.instanceId)).toBe(false);

    // Once Venom steps into clear terrain (3,4), Iron Man can target him
    venom.pos = { x: 3, y: 4 };
    const visibleTargets = getValidRangedTargets(state, ironman);
    expect(visibleTargets.some((t) => t.target.instanceId === venom.instanceId)).toBe(true);
  });

  it('handles Doctor Doom Penetrating Psychic Blast vs Thor Impervious and Outwit', () => {
    const state = createInitialGameState('hotseat');
    const thor = getFigure(state, 'hero_thor_1')!; // Click 1: 18 DEF + Impervious
    const doom = getFigure(state, 'villain_doom_1')!; // Click 1: 11 ATK, 3 DMG, Psychic Blast + Outwit
    thor.pos = { x: 3, y: 4 };
    doom.pos = { x: 3, y: 1 };
    state.activeTeam = 'villains';

    // Non-doubles roll: 5 + 4 = 9 -> 9 + 11 = 20 >= 18 HIT! Psychic Blast ignores Impervious -> 3 full clicks!
    const rng = sequenceRng([0.8, 0.6]); // rollD6 -> 5, 4
    const events = resolveAttack(state, doom.instanceId, thor.instanceId, { isRanged: true, rng });
    expect(events[0].hit).toBe(true);
    expect(events[0].penetrating).toBe(true);
    expect(events[0].imperviousRoll).toBeUndefined();
    expect(events[0].clicksDealt).toBe(3);
    expect(thor.clickIndex).toBe(3);

    // Reset Thor to Click 1 and verify Doom's free Outwit strips Thor's Impervious
    thor.clickIndex = 0;
    expect(hasActivePower(state, thor, 'impervious')).toBe(true);
    const outwitEvents = resolveOutwit(state, doom.instanceId, thor.instanceId);
    expect(outwitEvents).toHaveLength(1);
    expect(hasActivePower(state, thor, 'impervious')).toBe(false);
  });

  it('supports Thor Super Strength Knockback Wall Slam against Doctor Doom and Venom', () => {
    const state = createInitialGameState('hotseat');
    const thor = getFigure(state, 'hero_thor_1')!; // Click 1: Super Strength (+1 dmg + 2-sq KB) + CCE (+1 atk/+1 dmg)
    const doom = getFigure(state, 'villain_doom_1')!; // Click 1: 18 DEF, Invulnerability (-2 dmg)
    thor.pos = { x: 4, y: 4 };
    doom.pos = { x: 3, y: 4 }; // Blocking Yellow Cab is right behind Doom at (2,4)!

    // Roll 4+4 (8 + 12 = 20 vs 18 DEF -> HIT!). 5 raw - 2 Invuln = 3 clicks + 1 Wall Slam = 4 clicks!
    const rng = () => 0.55; // rollD6 -> 4
    const doomEvents = resolveAttack(state, thor.instanceId, doom.instanceId, { isRanged: false, rng });
    expect(doomEvents[0].hit).toBe(true);
    expect(doomEvents[0].knockbackWallSlam).toBe(true);
    expect(doomEvents[0].clicksDealt).toBe(4);
    expect(doom.clickIndex).toBe(4);

    // Also test Thor smashing Venom (Toughness -1) into blocking SW Newsstand at (2,5)
    const state2 = createInitialGameState('hotseat');
    const thor2 = getFigure(state2, 'hero_thor_1')!;
    const venom2 = getFigure(state2, 'villain_venom_1')!; // Click 1: 17 DEF, Toughness (-1 dmg)
    thor2.pos = { x: 4, y: 5 };
    venom2.pos = { x: 3, y: 5 }; // Blocking SW Newsstand at (2,5)!

    // 5 raw - 1 Toughness = 4 clicks + 1 Wall Slam = 5 clicks!
    const venomEvents = resolveAttack(state2, thor2.instanceId, venom2.instanceId, { isRanged: false, rng });
    expect(venomEvents[0].hit).toBe(true);
    expect(venomEvents[0].knockbackWallSlam).toBe(true);
    expect(venomEvents[0].clicksDealt).toBe(5);
    expect(venom2.clickIndex).toBe(5);
  });

  it('supports Magneto Phasing over blocking terrain + Perplex and Outwit free powers', () => {
    const state = createInitialGameState('hotseat');
    const magneto = getFigure(state, 'villain_magneto_1')!; // Click 1: Phasing + Perplex
    const doom = getFigure(state, 'villain_doom_1')!;
    const spidey = getFigure(state, 'hero_spiderman_1')!;
    state.activeTeam = 'villains';

    magneto.pos = { x: 3, y: 4 };
    const reach = getReachableTiles(state, magneto);
    // Magneto phases straight past blocking Yellow Cab at (2,4) to (1,4)
    expect(reach.paths.has('1,4')).toBe(true);

    // Magneto Perplexes Doctor Doom (+1 ATK: 11 -> 12)
    doom.pos = { x: 4, y: 5 };
    resolvePerplex(state, magneto.instanceId, doom.instanceId, 'attack', 1);
    expect(getEffectiveStats(state, doom).attack).toBe(12);

    // Spider-Man on Click 2 cannot Outwit through blocking Yellow Cab at (2,4), then moves into clear LoS at (4,4)
    state.activeTeam = 'heroes';
    spidey.pos = { x: 1, y: 4 }; // Blocking Yellow Cab at (2,4) between (1,4) and Magneto at (3,4)
    spidey.clickIndex = 1; // Outwit on click 2
    expect(hasActivePower(state, magneto, 'energy_shield')).toBe(true);
    expect(resolveOutwit(state, spidey.instanceId, magneto.instanceId)).toHaveLength(0);
    spidey.pos = { x: 4, y: 4 }; // Clear LoS to (3,4)
    resolveOutwit(state, spidey.instanceId, magneto.instanceId);
    expect(state.outwits).toHaveLength(1);
    expect(hasActivePower(state, magneto, 'energy_shield')).toBe(false);
  });

  it('supports Spider-Man Super Senses, Iron Man Energy Explosion splash, and Venom Poison', () => {
    const state = createInitialGameState('hotseat');
    const spidey = getFigure(state, 'hero_spiderman_1')!; // Click 1: Super Senses, 18 DEF
    const ironman = getFigure(state, 'hero_ironman_1')!; // Click 1: Energy Explosion + RCE
    const doom = getFigure(state, 'villain_doom_1')!;
    const venom = getFigure(state, 'villain_venom_1')!; // Click 1: Toughness (-1)
    const thor = getFigure(state, 'hero_thor_1')!;

    // 1. Spider-Man evades Doom's attack with Super Senses on roll of 5+
    spidey.pos = { x: 5, y: 5 };
    doom.pos = { x: 5, y: 3 };
    // Roll 5+4 = 9 (+11 = 20 vs 18 HIT), then Super Senses d6 = 5 -> EVADED!
    const ssEvents = resolveAttack(state, doom.instanceId, spidey.instanceId, {
      isRanged: true,
      rng: sequenceRng([0.8, 0.6, 0.8]),
    });
    expect(ssEvents[0].hit).toBe(false);
    expect(ssEvents[0].evadedBy).toBe('super_senses');
    expect(spidey.clickIndex).toBe(0);

    // 2. Iron Man distinct Energy Explosion hits Doom (2 - 2 Invuln = 0) and splashes adjacent Venom (2 - 1 Toughness = 1 click)
    spidey.pos = { x: 7, y: 5 }; // Step out of Iron Man's sightline!
    ironman.pos = { x: 5, y: 6 };
    doom.pos = { x: 5, y: 3 };
    venom.pos = { x: 4, y: 3 };
    const eexEvents = resolveAttack(state, ironman.instanceId, doom.instanceId, {
      isRanged: true,
      useEnergyExplosion: true,
      rng: sequenceRng([0.8, 0.6]), // 5 + 4 + 11 = 20 vs 18 HIT
    });
    expect(eexEvents[0].hit).toBe(true);
    expect(eexEvents[0].useEnergyExplosion).toBe(true);
    expect(eexEvents[0].clicksDealt).toBe(0); // 2 energy dmg reduced to 0 by Doom's Invulnerability
    expect(eexEvents[0].splashHits).toEqual([{ targetId: venom.instanceId, damage: 1, ko: false }]);
    expect(venom.clickIndex).toBe(1);

    // Standard Ranged Blast (useEnergyExplosion=false) deals full printed+RCE damage with NO Energy Explosion splash!
    ironman.actedThisTurn = false;
    ironman.actionTokens = 0;
    const normalBlast = resolveAttack(state, ironman.instanceId, doom.instanceId, {
      isRanged: true,
      rng: sequenceRng([0.8, 0.6]), // 5 + 4 + 12 = 21 vs 18 HIT; 3+1 RCE = 4 - 2 Invuln = 2 clicks!
    });
    expect(normalBlast[0].hit).toBe(true);
    expect(normalBlast[0].clicksDealt).toBe(2);
    expect(normalBlast[0].splashHits).toBeUndefined();

    // 3. Venom Click 3 triggers free Poison on adjacent Thor (1 penetrating click bypassing Impervious)
    venom.clickIndex = 2; // Poison on click 3
    venom.pos = { x: 4, y: 6 };
    thor.pos = { x: 4, y: 7 };
    const poisonEvents = resolvePoison(state, venom.instanceId);
    expect(poisonEvents).toHaveLength(1);
    expect(poisonEvents[0].penetrating).toBe(true);
    expect(thor.clickIndex).toBe(1);
  });

  it('AI selects and executes legal actions for Masters of Doom without crashing', () => {
    const state = createInitialGameState('vs_ai');
    endTurn(state); // Masters of Doom AI turn
    expect(state.activeTeam).toBe('villains');

    let executedCount = 0;
    for (let i = 0; i < 6; i++) {
      const decision = chooseNextAiAction(state);
      if (!decision) break;
      const events = decision.execute(state);
      expect(events.length).toBeGreaterThan(0);
      executedCount++;
    }
    expect(executedCount).toBeGreaterThan(0);
  });

  it('builds all 20 custom Full-3D Diorama arenas (8x6 Small through 24x16 Colossal) with valid non-overlapping spawns and terrain', () => {
    expect(MAP_LIST).toHaveLength(20);
    for (const m of MAP_LIST) {
      expect(m.dioramaModel, `${m.id} should have a Full-3D dioramaModel`).toBeTruthy();
      const st = createInitialGameState('vs_ai', m.id);
      expect(st.mapId).toBe(m.id);
      expect(st.width).toBe(m.width);
      expect(st.height).toBe(m.height);
      expect(st.tiles).toHaveLength(m.height);
      expect(st.tiles[0]).toHaveLength(m.width);

      // Verify zero overlapping terrain coordinates across elevated, elevated2, blocking, hindering, and lava
      const terrainUsed = new Set<string>();
      const claimTerrain = (x: number, y: number, kind: string) => {
        expect(x, `${m.id} ${kind} x`).toBeGreaterThanOrEqual(0);
        expect(x, `${m.id} ${kind} x`).toBeLessThan(m.width);
        expect(y, `${m.id} ${kind} y`).toBeGreaterThanOrEqual(0);
        expect(y, `${m.id} ${kind} y`).toBeLessThan(m.height);
        const key = `${x},${y}`;
        expect(terrainUsed.has(key), `${m.id} duplicate/overlapping terrain at (${key}) for ${kind}`).toBe(false);
        terrainUsed.add(key);
      };
      for (const [ex, ey] of m.elevated) claimTerrain(ex, ey, 'elevated');
      for (const [ex2, ey2] of m.elevated2 ?? []) claimTerrain(ex2, ey2, 'elevated2');
      for (const [bx, by] of m.blocking) claimTerrain(bx, by, 'blocking');
      for (const [hx, hy] of m.hindering) claimTerrain(hx, hy, 'hindering');
      for (const [lx, ly] of m.lava ?? []) claimTerrain(lx, ly, 'lava');

      // Every figure spawns in-bounds on clear walkable start-zone tiles without overlap
      const seen = new Set<string>();
      for (const f of st.figures) {
        expect(f.pos.x).toBeGreaterThanOrEqual(0);
        expect(f.pos.x).toBeLessThan(m.width);
        expect(f.pos.y).toBeGreaterThanOrEqual(0);
        expect(f.pos.y).toBeLessThan(m.height);
        const k = `${f.pos.x},${f.pos.y}`;
        expect(seen.has(k)).toBe(false);
        seen.add(k);
        expect(['clear', 'elevated']).toContain(st.tiles[f.pos.y][f.pos.x].terrain);
        expect(getReachableTiles(st, f).paths.size).toBeGreaterThan(3);
      }

      // Verify elevated, elevated2 & lava coords are applied cleanly
      expect(m.elevated.length).toBeGreaterThanOrEqual(4);
      for (const [ex, ey] of m.elevated) {
        expect(st.tiles[ey][ex].terrain).toBe('elevated');
        expect(st.tiles[ey][ex].elevation).toBe(1);
      }
      for (const [ex2, ey2] of m.elevated2 ?? []) {
        expect(st.tiles[ey2][ex2].terrain).toBe('elevated');
        expect(st.tiles[ey2][ex2].elevation).toBe(2);
      }
      for (const [lx, ly] of m.lava ?? []) {
        expect(st.tiles[ly][lx].terrain).toBe('lava');
      }
    }
  });

  it('tracks remaining costed actions accurately for auto-end-turn', () => {
    const st = createInitialGameState('vs_ai', 'alley');
    expect(hasRemainingCostedActions(st)).toBe(true);
    const [thor, ironman, spidey] = st.figures.filter((f) => f.team === 'heroes');

    resolveMove(st, thor.instanceId, { x: 3, y: 4 });
    expect(hasRemainingCostedActions(st)).toBe(true);
    resolveMove(st, ironman.instanceId, { x: 1, y: 4 });
    expect(hasRemainingCostedActions(st)).toBe(true);
    resolveMove(st, spidey.instanceId, { x: 6, y: 4 });
    expect(st.actionsRemaining).toBe(0);
    expect(hasRemainingCostedActions(st)).toBe(false);
  });

  it('validates all 42 heroes & villains dials, collector numbers, and Wave 2/3/4 squad drafting', () => {
    expect(ALL_HERO_IDS).toHaveLength(29);
    expect(ALL_VILLAIN_IDS).toHaveLength(13);
    expect(Object.keys(ROSTER)).toHaveLength(42);

    const seenCollectors = new Set<string>();
    for (const bp of Object.values(ROSTER)) {
      expect(seenCollectors.has(bp.collectorNumber)).toBe(false);
      seenCollectors.add(bp.collectorNumber);
      expect(bp.dial.length).toBeGreaterThanOrEqual(5);
      for (const click of bp.dial) {
        if (click.speedPower) expect(POWERS[click.speedPower].slot).toBe('speed');
        if (click.attackPower) expect(POWERS[click.attackPower].slot).toBe('attack');
        if (click.defensePower) expect(POWERS[click.defensePower].slot).toBe('defense');
        if (click.damagePower) expect(POWERS[click.damagePower].slot).toBe('damage');
      }
    }

    const wave2 = createInitialGameState('vs_ai', 'latveria', WAVE2_HERO_IDS, WAVE2_VILLAIN_IDS);
    const ids = wave2.figures.map((f) => f.blueprintId);
    expect(ids).toEqual([
      'hero_hulk',
      'hero_captain_america',
      'hero_wolverine',
      'villain_thanos',
      'villain_goblin',
      'villain_loki',
    ]);
    for (const f of wave2.figures) {
      expect(getReachableTiles(wave2, f).paths.size).toBeGreaterThan(4);
    }

    // Verify new Wave 3 heroes & villains spawn and navigate cleanly on Danger Room
    const wave3 = createInitialGameState(
      'vs_ai',
      'danger_room',
      ['hero_professor_x', 'hero_cyclops', 'hero_jean_grey', 'hero_nightcrawler', 'hero_deadpool'],
      ['villain_doc_ock', 'villain_mystique', 'hero_silver_surfer', 'hero_rocket', 'hero_groot'],
      { heroPointLimit: 500, villainPointLimit: 500 },
    );
    expect(wave3.figures).toHaveLength(10);
    for (const f of wave3.figures) {
      expect(getReachableTiles(wave3, f).paths.size).toBeGreaterThan(4);
    }
  });

  it('enforces same-elevation adjacency: rooftop vs street cannot melee, Poison, or lock ranged fire', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    const ironman = getFigure(state, 'hero_ironman_1')!;
    const venom = getFigure(state, 'villain_venom_1')!;
    const doom = getFigure(state, 'villain_doom_1')!;

    // Place Iron Man on elevated SW brownstone rooftop (1,6) [elev=1] and Venom on adjacent sidewalk (2,6) [elev=0]
    ironman.pos = { x: 1, y: 6 };
    venom.pos = { x: 2, y: 6 };
    venom.clickIndex = 2; // Poison on click 3
    doom.pos = { x: 4, y: 6 };
    getFigure(state, 'hero_spiderman_1')!.pos = { x: 5, y: 7 };
    getFigure(state, 'hero_thor_1')!.pos = { x: 4, y: 7 };

    expect(areAdjacentOnBoard(state, ironman.pos, venom.pos)).toBe(false);
    expect(getValidCloseTargets(state, ironman)).toHaveLength(0);
    expect(getValidCloseTargets(state, venom)).toHaveLength(0);
    expect(resolvePoison(state, venom.instanceId)).toHaveLength(0);

    // Iron Man on rooftop is NOT tied up by street Venom and CAN fire down at Venom/Doom with +1 High Ground ATK!
    const ranged = getValidRangedTargets(state, ironman);
    expect(ranged.some((r) => r.target.instanceId === venom.instanceId)).toBe(true);

    // High ground +1 ATK: roll 2+3=5 + 11 ATK + 1 RCE + 1 High Ground = 18 vs 16 DEF -> HIT!
    const evts = resolveAttack(state, ironman.instanceId, venom.instanceId, {
      isRanged: true,
      rng: sequenceRng([0.2, 0.4]), // d1=2, d2=3
    });
    expect(evts[0].attackTotal).toBe(18);
    expect(evts[0].hit).toBe(true);
  });

  it('enforces Hero-Tabletop elevated-rim Line of Sight rules', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    // Manhattan NE brownstone rooftop: (8,0),(9,0),(8,1),(9,1) are elevated (elev=1); SW has 2-tier roof (0,6..7)=elev 2, (1,6..7)=elev 1
    expect(state.tiles[6][0].elevation).toBe(2);
    expect(state.tiles[6][1].elevation).toBe(1);
    // Interior elevated (9,0) shooting West down to street (6,0) crosses elevated (8,0) -> BLOCKED!
    expect(checkLineOfSight(state, { x: 9, y: 0 }, { x: 6, y: 0 }).clear).toBe(false);
    // Rim elevated (8,0) shooting West down to street (6,0) -> CLEAR!
    expect(checkLineOfSight(state, { x: 8, y: 0 }, { x: 6, y: 0 }).clear).toBe(true);
    // Rooftop-to-rooftop (9,0) to (8,0) -> CLEAR!
    expect(checkLineOfSight(state, { x: 9, y: 0 }, { x: 8, y: 0 }).clear).toBe(true);
    // Ground (0,5) shooting SE across elevated (1,6) to ground (2,7) -> BLOCKED!
    expect(checkLineOfSight(state, { x: 0, y: 5 }, { x: 2, y: 7 }).clear).toBe(false);
    // Diagonal vertex LoS: single flanking blocking newsstand at (6,1) with open (5,2) -> CLEAR (symmetric)!
    expect(checkLineOfSight(state, { x: 5, y: 1 }, { x: 6, y: 2 }).clear).toBe(true);
    expect(checkLineOfSight(state, { x: 6, y: 2 }, { x: 5, y: 1 }).clear).toBe(true);
    // Diagonal squeeze on Alleyway Ambush: BOTH flanking corners (3,2) [van] and (4,3) [pillar] blocking -> BLOCKED!
    const alleyState = createInitialGameState('hotseat', 'alley');
    expect(checkLineOfSight(alleyState, { x: 3, y: 3 }, { x: 4, y: 2 }).clear).toBe(false);
  });

  it('enforces Stealth protection against opposing Outwit and Perplex while allowing friendly Perplex', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    const spidey = getFigure(state, 'hero_spiderman_1')!;
    const doom = getFigure(state, 'villain_doom_1')!;
    const magneto = getFigure(state, 'villain_magneto_1')!;
    const venom = getFigure(state, 'villain_venom_1')!;

    // Put Venom (Click 2 = Stealth) in hindering rubble (3,5)
    venom.pos = { x: 3, y: 5 };
    venom.clickIndex = 1; // Stealth active
    spidey.pos = { x: 3, y: 7 }; // Hero with Perplex (click 1) / Outwit (click 2)
    magneto.pos = { x: 3, y: 3 }; // Friendly Villain with Perplex
    doom.pos = { x: 4, y: 0 };

    // Opposing Perplex (-1 DEF) blocked by Stealth!
    expect(getValidSupportTargets(state, spidey, true).some((t) => t.instanceId === venom.instanceId)).toBe(false);
    expect(resolvePerplex(state, spidey.instanceId, venom.instanceId, 'defense', -1)).toHaveLength(0);

    // Opposing Outwit blocked by Stealth!
    spidey.clickIndex = 1; // Outwit
    expect(getValidOutwitTargets(state, spidey).some((t) => t.instanceId === venom.instanceId)).toBe(false);
    expect(resolveOutwit(state, spidey.instanceId, venom.instanceId)).toHaveLength(0);

    // Friendly Perplex (+1 ATK) STILL works on Stealthed ally!
    state.activeTeam = 'villains';
    const buff = resolvePerplex(state, magneto.instanceId, venom.instanceId, 'attack', 1);
    expect(buff).toHaveLength(1);
    expect(getEffectiveStats(state, venom).attack).toBe(11);
  });

  it('Outwit cycles defense -> attack -> damage -> speed without duplicating and expires next turn', () => {
    const state = createInitialGameState('hotseat', 'manhattan', ['hero_thor', 'hero_ironman', 'hero_spiderman'], ['villain_doom', 'villain_loki', 'villain_thanos']);
    const thor = getFigure(state, 'hero_thor_1')!; // Click 1: impervious, super_strength, close_expert, charge
    const doom = getFigure(state, 'villain_doom_1')!; // Outwit
    const loki = getFigure(state, 'villain_loki_1')!; // Outwit
    const thanos = getFigure(state, 'villain_thanos_1')!; // Outwit

    state.activeTeam = 'villains';
    thor.pos = { x: 6, y: 5 };
    doom.pos = { x: 6, y: 3 };
    loki.pos = { x: 5, y: 5 };
    thanos.pos = { x: 7, y: 4 };

    // 1st Outwit -> Impervious (defense)
    expect(resolveOutwit(state, doom.instanceId, thor.instanceId)).toHaveLength(1);
    expect(hasActivePower(state, thor, 'impervious')).toBe(false);
    expect(hasActivePower(state, thor, 'super_strength')).toBe(true);

    // 2nd Outwit -> Super Strength (attack), NOT duplicate Impervious
    expect(resolveOutwit(state, loki.instanceId, thor.instanceId)).toHaveLength(1);
    expect(hasActivePower(state, thor, 'super_strength')).toBe(false);
    expect(hasActivePower(state, thor, 'close_expert')).toBe(true);

    // 3rd Outwit -> Close Combat Expert (damage)
    expect(resolveOutwit(state, thanos.instanceId, thor.instanceId)).toHaveLength(1);
    expect(hasActivePower(state, thor, 'close_expert')).toBe(false);
    expect(hasActivePower(state, thor, 'charge')).toBe(true);

    // Simulate a 4th Outwit -> Charge (speed), then 5th has nothing left to Outwit
    doom.freePowerUsedThisTurn = false;
    expect(resolveOutwit(state, doom.instanceId, thor.instanceId)).toHaveLength(1);
    expect(hasActivePower(state, thor, 'charge')).toBe(false);
    expect(getValidOutwitTargets(state, doom).some((t) => t.instanceId === thor.instanceId)).toBe(false);

    // Advance through Heroes turn -> Villains next turn: all Villain Outwits expire!
    endTurn(state); // heroes
    expect(hasActivePower(state, thor, 'impervious')).toBe(false); // still outwitted during opponent turn!
    endTurn(state); // villains turn 2 -> expires!
    expect(hasActivePower(state, thor, 'impervious')).toBe(true);
    expect(hasActivePower(state, thor, 'close_expert')).toBe(true);
  });

  it('Energy Explosion splashes around original impact square even when doubles knock target back', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    const ironman = getFigure(state, 'hero_ironman_1')!; // Energy Explosion
    const doom = getFigure(state, 'villain_doom_1')!;
    const venom = getFigure(state, 'villain_venom_1')!; // Click 1: Toughness (-1)
    const magneto = getFigure(state, 'villain_magneto_1')!;

    ironman.pos = { x: 5, y: 6 };
    doom.pos = { x: 5, y: 3 }; // On doubles, knocked back north to (5,2)
    venom.pos = { x: 4, y: 3 }; // Clear ground tile adjacent to (5,3), distance 2 from (5,2)!
    magneto.pos = { x: 8, y: 1 }; // Elevated NE brownstone rooftop (elev=1), NOT adjacent on same elevation

    // Roll doubles 4+4 (8 + 11 = 19 vs 18 HIT + 1-sq KB to (5,2))
    const evts = resolveAttack(state, ironman.instanceId, doom.instanceId, {
      isRanged: true,
      useEnergyExplosion: true,
      rng: sequenceRng([0.55, 0.55]), // d1=4, d2=4
    });
    expect(evts[0].hit).toBe(true);
    expect(doom.pos).toEqual({ x: 5, y: 2 });
    // Splash MUST still hit Venom around original impact square (5,3)!
    expect(evts[0].splashHits).toEqual([{ targetId: venom.instanceId, damage: 1, ko: false }]);
    expect(venom.clickIndex).toBe(1);
    expect(magneto.clickIndex).toBe(0);
  });

  it('Quake enforces Combat Reflexes, Super Senses, Crit Hit (+1 dmg), and Crit Miss recoil', () => {
    // 1. Crit Hit (6+6) deals 3 dmg (penetrates Invulnerability for 1 click) + knocks back non-CRX target
    const st1 = createInitialGameState('hotseat', 'manhattan');
    const thor = getFigure(st1, 'hero_thor_1')!;
    const doom = getFigure(st1, 'villain_doom_1')!; // Click 1: Invulnerability (-2)
    thor.clickIndex = 2; // Click 3: Quake (10 ATK)
    thor.pos = { x: 5, y: 5 };
    doom.pos = { x: 5, y: 4 };
    const qCrit = resolveQuake(st1, thor.instanceId, sequenceRng([0.99, 0.99])); // 6+6 Crit Hit!
    expect(qCrit[0].isCritHit).toBe(true);
    expect(qCrit[0].splashHits).toHaveLength(1);
    expect(doom.clickIndex).toBe(1); // 3 dmg - 2 Invuln = 1 click!
    expect(doom.pos).toEqual({ x: 5, y: 2 }); // Knocked back 2 squares!

    // 2. Combat Reflexes (+2 DEF & KB immunity) protects Spider-Man Click 3 from Quake
    const st2 = createInitialGameState('hotseat', 'manhattan');
    const hulk = getFigure(st2, 'hero_thor_1')!; // Quake on click 3 (10 ATK)
    const spidey = getFigure(st2, 'hero_spiderman_1')!; // Click 3: 17 DEF + Combat Reflexes -> 19 DEF!
    hulk.team = 'villains';
    st2.activeTeam = 'villains';
    hulk.clickIndex = 2;
    hulk.pos = { x: 5, y: 5 };
    spidey.clickIndex = 2; // 17 DEF + 2 CRX = 19 DEF
    spidey.pos = { x: 5, y: 6 };
    // Roll 4+4 = 8 + 10 = 18 < 19 DEF -> MISS due to Combat Reflexes!
    const qMissCrx = resolveQuake(st2, hulk.instanceId, sequenceRng([0.55, 0.55]));
    expect(qMissCrx[0].splashHits).toHaveLength(0);
    expect(spidey.pos).toEqual({ x: 5, y: 6 }); // No knockback!

    // 3. Quake Crit Miss (1+1) deals 1 recoil click to attacker and hits 0 targets
    const st3 = createInitialGameState('hotseat', 'manhattan');
    const thor3 = getFigure(st3, 'hero_thor_1')!;
    const venom3 = getFigure(st3, 'villain_venom_1')!;
    thor3.clickIndex = 2; // Quake
    thor3.pos = { x: 6, y: 5 };
    venom3.pos = { x: 6, y: 4 };
    const qCritMiss = resolveQuake(st3, thor3.instanceId, sequenceRng([0.0, 0.0])); // 1+1 Crit Miss!
    expect(qCritMiss[0].isCritMiss).toBe(true);
    expect(qCritMiss[0].splashHits).toHaveLength(0);
    expect(thor3.clickIndex).toBe(3); // Took 1 recoil click!
    expect(venom3.clickIndex).toBe(0);
  });

  it('enforces Poison pre-move timing (cannot trigger after moving/acting this turn)', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    const venom = getFigure(state, 'villain_venom_1')!;
    const thor = getFigure(state, 'hero_thor_1')!;
    state.activeTeam = 'villains';
    venom.clickIndex = 2; // Poison
    venom.pos = { x: 4, y: 5 };
    thor.pos = { x: 4, y: 7 };

    // Move Venom adjacent to Thor -> Venom has now acted this turn
    resolveMove(state, venom.instanceId, { x: 4, y: 6 });
    expect(venom.actedThisTurn).toBe(true);
    // Official Hero-Tabletop rule: cannot trigger Poison AFTER moving!
    expect(resolvePoison(state, venom.instanceId)).toHaveLength(0);
    expect(thor.clickIndex).toBe(0);
  });

  it('supports Wolverine Blades/Claws/Fangs + Exploit Weakness penetrating damage and Crit Miss KO victory', () => {
    const state = createInitialGameState('hotseat', 'manhattan', ['hero_wolverine', 'hero_hulk', 'hero_captain_america'], ['villain_thanos', 'villain_loki', 'villain_goblin']);
    const wolv = getFigure(state, 'hero_wolverine_1')!; // Click 1: blades + exploit_weakness
    const thanos = getFigure(state, 'villain_thanos_1')!; // Click 1: 18 DEF + Impervious
    wolv.pos = { x: 5, y: 5 };
    thanos.pos = { x: 5, y: 4 };

    // Roll 5+4 = 9 (+11 = 20 vs 18 HIT), optional Blades d6 = 5 -> 5 penetrating clicks bypassing Impervious!
    const evts = resolveAttack(state, wolv.instanceId, thanos.instanceId, {
      isRanged: false,
      useBlades: true,
      rng: sequenceRng([0.8, 0.6, 0.8]), // d1=5, d2=4, blades=5
    });
    expect(evts[0].hit).toBe(true);
    expect(evts[0].penetrating).toBe(true);
    expect(evts[0].bladesRoll).toBe(5);
    expect(evts[0].clicksDealt).toBe(5);
    expect(thanos.clickIndex).toBe(5);

    // KO remaining villains -> victory triggers cleanly!
    getFigure(state, 'villain_loki_1')!.ko = true;
    getFigure(state, 'villain_goblin_1')!.ko = true;
    wolv.actedThisTurn = false;
    // Finish off Thanos using GUARANTEED printed damage (useBlades=false -> 3 penetrating clicks, no 1d6 risk!)
    const finishEvts = resolveAttack(state, wolv.instanceId, thanos.instanceId, {
      isRanged: false,
      useBlades: false,
      rng: sequenceRng([0.8, 0.6]),
    });
    expect(finishEvts[0].bladesRoll).toBeUndefined();
    expect(thanos.ko).toBe(true);
    expect(state.winner).toBe('heroes');
  });

  it('applies Rooftop Fall (+1 dmg) on elevated knockback, hindering movement stop, and combo token cost', () => {
    const state = createInitialGameState('hotseat', 'manhattan');
    const thor = getFigure(state, 'hero_thor_1')!; // Super Strength (2-sq KB) + Charge
    const doom = getFigure(state, 'villain_doom_1')!;
    const spidey = getFigure(state, 'hero_spiderman_1')!; // Leap/Climb

    // Thor at (8,0) [elev=1] knocks Doom at (8,1) [elev=1] South off NE brownstone rooftop onto (8,2)/(8,3) [elev=0] -> Rooftop Fall +1!
    thor.pos = { x: 8, y: 0 };
    doom.pos = { x: 8, y: 1 };
    const kbEvts = resolveAttack(state, thor.instanceId, doom.instanceId, {
      isRanged: false,
      rng: sequenceRng([0.55, 0.55]), // 4+4+12=20 vs 18 HIT
    });
    expect(kbEvts[0].knockbackFall).toBe(true);
    expect(doom.pos).toEqual({ x: 8, y: 3 });
    expect(kbEvts[0].clicksDealt).toBe(4); // (3+1+1=5) - 2 Invuln = 3 + 1 Fall = 4!

    // Hindering movement stops grounded walkers (Doctor Doom, boot) but NOT Winged Flyers (Thor) or Leap/Climb (Spidey)!
    // On Manhattan, (7,5),(8,5),(9,5) are hindering cover. Walking from (8,6) straight north to (8,4) in 2 steps must cross hindering:
    const st2 = createInitialGameState('hotseat', 'manhattan');
    const doom2 = getFigure(st2, 'villain_doom_1')!; // moveSymbol: 'boot'
    const thor2 = getFigure(st2, 'hero_thor_1')!; // moveSymbol: 'wing' (Flight!)
    const s2 = getFigure(st2, 'hero_spiderman_1')!; // Leap/Climb
    doom2.pos = { x: 8, y: 6 };
    thor2.pos = { x: 8, y: 6 };
    s2.pos = { x: 8, y: 6 };
    const groundedReach = getReachableTiles(st2, doom2, { maxSteps: 2 });
    expect(groundedReach.paths.has('8,5')).toBe(true); // Can enter hindering
    expect(groundedReach.paths.has('8,4')).toBe(false); // Grounded walker stopped by cover!
    expect(hasFlight(thor2)).toBe(true);
    expect(getReachableTiles(st2, thor2, { maxSteps: 2 }).paths.has('8,4')).toBe(true); // Flight flies right over cover!
    expect(getReachableTiles(st2, s2, { maxSteps: 2 }).paths.has('8,4')).toBe(true); // Leap/Climb ignores hindering stop!

    // Combo move + finishComboWithoutAttack spends exactly 1 action token & 1 team action
    const beforeAct = st2.actionsRemaining;
    resolveMove(st2, thor2.instanceId, { x: 8, y: 5 }, { maxSteps: 5, skipPushForCombo: true });
    expect(thor2.actionTokens).toBe(0);
    expect(st2.actionsRemaining).toBe(beforeAct);
    finishComboWithoutAttack(st2, thor2.instanceId);
    expect(thor2.actionTokens).toBe(1);
    expect(st2.actionsRemaining).toBe(beforeAct - 1);
  });

  it('maintains 100% 1:1 dial & stat parity between Desktop roster and Mobile WebGL2 template', () => {
    const match = mobileTemplateHtml.match(/const ROSTER = (\{[\s\S]*?\n  \});/);
    expect(match).not.toBeNull();
    // Evaluate pure data object literal safely
    const mobileRoster = new Function(`return (${match![1]});`)() as Record<
      string,
      {
        points: number;
        range: number;
        dial: Array<{ n: number; s: number; a: number; d: number; g: number; sp?: string; ap?: string; dp?: string; gp?: string }>;
      }
    >;

    expect(Object.keys(mobileRoster).sort()).toEqual(Object.keys(ROSTER).sort());
    for (const [id, dBp] of Object.entries(ROSTER)) {
      const mBp = mobileRoster[id];
      expect(mBp.points, `${id} points`).toBe(dBp.points);
      expect(mBp.range, `${id} range`).toBe(dBp.range);
      expect(mBp.dial.length, `${id} dial length`).toBe(dBp.dial.length);
      for (let i = 0; i < dBp.dial.length; i++) {
        const dc = dBp.dial[i];
        const mc = mBp.dial[i];
        expect(mc.n, `${id} click ${i + 1} n`).toBe(dc.clickNumber);
        expect(mc.s, `${id} click ${i + 1} speed`).toBe(dc.speed);
        expect(mc.a, `${id} click ${i + 1} attack`).toBe(dc.attack);
        expect(mc.d, `${id} click ${i + 1} defense`).toBe(dc.defense);
        expect(mc.g, `${id} click ${i + 1} damage`).toBe(dc.damage);
        expect(mc.sp, `${id} click ${i + 1} speedPower`).toBe(dc.speedPower);
        expect(mc.ap, `${id} click ${i + 1} attackPower`).toBe(dc.attackPower);
        expect(mc.dp, `${id} click ${i + 1} defensePower`).toBe(dc.defensePower);
        expect(mc.gp, `${id} click ${i + 1} damagePower`).toBe(dc.damagePower);
      }
    }
  });

  it('dynamically drafts varied, non-overlapping AI rival squads and supports mixed/mirror teams + card power lists', () => {
    // 1. Player drafts a wild mixed team (Spider-Man + Doctor Doom + Hulk)
    const mixedPlayer = ['hero_spiderman', 'villain_doom', 'hero_hulk'];
    const pick1 = chooseAiSquad(mixedPlayer, { rng: sequenceRng([0.15, 0.72, 0.41, 0.88, 0.25]) });
    expect(pick1.ids).toHaveLength(3);
    expect(new Set(pick1.ids).size).toBe(3);
    for (const id of pick1.ids) {
      expect(mixedPlayer).not.toContain(id);
      expect(ROSTER[id]).toBeDefined();
    }
    expect(pick1.strategyLabel.length).toBeGreaterThan(4);

    // 2. Subsequent match avoids repeating pick1's exact trio!
    const pick2 = chooseAiSquad(mixedPlayer, { prevEnemyIds: pick1.ids, rng: sequenceRng([0.15, 0.72, 0.41, 0.88, 0.25]) });
    expect([...pick2.ids].sort()).not.toEqual([...pick1.ids].sort());

    // 3. Mixed-team & mirror-match instanceIds stay unique and honor assigned teams
    const mirror = createInitialGameState('hotseat', 'alley', ['hero_thor', 'villain_doom', 'hero_hulk'], ['hero_thor', 'villain_loki', 'hero_spiderman']);
    const ids = mirror.figures.map((f) => f.instanceId);
    expect(new Set(ids).size).toBe(6);
    expect(mirror.figures[1].blueprintId).toBe('villain_doom');
    expect(mirror.figures[1].team).toBe('heroes'); // Doctor Doom properly plays on Team 1!
    expect(mirror.figures[3].blueprintId).toBe('hero_thor');
    expect(mirror.figures[3].team).toBe('villains'); // Mirror Thor plays on Team 2!

    // 4. Every hero card exposes its full unique ability & click list for the Hero-Tabletop card UI
    for (const id of ALL_ROSTER_IDS) {
      const powers = getCardPowers(ROSTER[id]);
      expect(powers.length).toBeGreaterThanOrEqual(4);
      for (const entry of powers) {
        expect(POWERS[entry.powerId]).toBeDefined();
        expect(entry.clicks.length).toBeGreaterThan(0);
      }
    }
  });

  it('maintains 1:1 desktop-to-mobile parity, smallest-to-largest ordering, size-category labels, and Alleyway UI default across all 20 custom arena boards', () => {
    const match = mobileTemplateHtml.match(/const MAPS = (\{[\s\S]*?\n  \});/);
    expect(match).not.toBeNull();
    const mobileMaps = new Function(`return (${match![1]});`)() as Record<
      string,
      {
        width: number;
        height: number;
        sizeLabel: string;
        shortName: string;
        dioramaModel?: string;
        elevated: Array<[number, number]>;
        elevated2?: Array<[number, number]>;
        blocking: Array<[number, number, string]>;
        hindering: Array<[number, number]>;
        lava?: Array<[number, number]>;
      }
    >;

    const mobileListMatch = mobileTemplateHtml.match(/const MAP_LIST = \[([\s\S]*?)\];/);
    expect(mobileListMatch).not.toBeNull();
    const mobileMapOrder = Array.from(mobileListMatch![1].matchAll(/MAPS\.([a-z0-9_]+)/g)).map((m) => m[1]);

    expect(Object.keys(mobileMaps).sort()).toEqual(MAP_LIST.map((m) => m.id).sort());
    expect(mobileMapOrder).toEqual(MAP_LIST.map((m) => m.id));
    expect(MAP_LIST[0].id).toBe('alley');
    expect(MAP_LIST[MAP_LIST.length - 1].id).toBe('titan_crater');
    expect(INITIAL_UI_MAP_ID).toBe('alley');
    expect(mobileTemplateHtml).toContain("let selectedMapId = 'alley';");

    let prevTiles = 0;
    for (const dm of MAP_LIST) {
      const tiles = dm.width * dm.height;
      expect(tiles, `${dm.id} ordered smallest-to-largest`).toBeGreaterThanOrEqual(prevTiles);
      prevTiles = tiles;

      expect(dm.sizeLabel, `${dm.id} desktop sizeLabel`).not.toContain('3D Diorama');
      expect(dm.sizeLabel, `${dm.id} desktop sizeLabel`).not.toContain('✦');
      expect(dm.sizeLabel, `${dm.id} desktop sizeLabel`).toMatch(/^\d+×\d+ • (Small|Standard|Wide|Large|X-Large|Huge|Massive|Colossal)$/);

      const mm = mobileMaps[dm.id];
      expect(mm.sizeLabel, `${dm.id} mobile sizeLabel`).not.toContain('3D');
      expect(mm.sizeLabel, `${dm.id} mobile sizeLabel`).not.toContain('✦');
      expect(mm.shortName, `${dm.id} mobile shortName`).not.toContain('✦');
      expect(mm.width, `${dm.id} width`).toBe(dm.width);
      expect(mm.height, `${dm.id} height`).toBe(dm.height);
      expect(mm.dioramaModel, `${dm.id} dioramaModel`).toBe(dm.dioramaModel);
      expect(mm.elevated, `${dm.id} elevated`).toEqual(dm.elevated);
      expect(mm.elevated2 ?? [], `${dm.id} elevated2`).toEqual(dm.elevated2 ?? []);
      expect(mm.blocking, `${dm.id} blocking`).toEqual(dm.blocking);
      expect(mm.hindering, `${dm.id} hindering`).toEqual(dm.hindering);
      expect(mm.lava ?? [], `${dm.id} lava`).toEqual(dm.lava ?? []);
    }
  });

  it('auto-selects the next actionable hero in team order, skipping resting/KO units and honoring usable free powers', () => {
    const st = createInitialGameState('vs_ai', 'alley');
    const [thor, ironman, spidey] = st.figures.filter((f) => f.team === 'heroes');

    // Start of turn (null currentId): selects first actionable hero cleanly without negative-index issues
    expect(getNextActionableFigure(st, null)?.instanceId).toBe(thor.instanceId);
    expect(hasRemainingFigureActions(st, thor)).toBe(true);
    resolveMove(st, thor.instanceId, { x: 3, y: 4 });
    expect(hasRemainingFigureActions(st, thor)).toBe(false);
    expect(getNextActionableFigure(st, thor.instanceId)?.instanceId).toBe(ironman.instanceId);
    expect(getNextActionableFigure(st, null)?.instanceId).toBe(ironman.instanceId);

    // If Iron Man is resting (2 action tokens) or KO'd, auto-select skips directly to Spider-Man
    ironman.actionTokens = 2;
    expect(hasRemainingFigureActions(st, ironman)).toBe(false);
    expect(getNextActionableFigure(st, thor.instanceId)?.instanceId).toBe(spidey.instanceId);

    // Restore Iron Man and act out-of-order with Spider-Man (who has Perplex on Click 1):
    // Spider-Man stays active until his free Perplex is used, then wraps around to Iron Man!
    ironman.actionTokens = 0;
    resolveMove(st, spidey.instanceId, { x: 6, y: 4 });
    expect(hasRemainingFigureActions(st, spidey)).toBe(true);
    resolvePerplex(st, spidey.instanceId, ironman.instanceId, 'attack', 1);
    expect(hasRemainingFigureActions(st, spidey)).toBe(false);
    expect(getNextActionableFigure(st, spidey.instanceId)?.instanceId).toBe(ironman.instanceId);

    // Free powers (Perplex/Outwit): keep hero active while free power is usable, then advance once spent
    const st2 = createInitialGameState(
      'hotseat',
      'alley',
      ['villain_doom', 'villain_magneto', 'hero_thor'],
      ['hero_ironman', 'hero_spiderman', 'hero_hulk'],
    );
    const [doom, magneto, allyThor] = st2.figures.filter((f) => f.team === 'heroes');
    const [foeIronman] = st2.figures.filter((f) => f.team === 'villains');
    // Column x=2 has clear LoS between (2,4)/(2,3) and (2,1) on Alleyway Ambush (blocking van is at 3,2)
    doom.pos = { x: 2, y: 4 };
    foeIronman.pos = { x: 2, y: 1 };

    resolveMove(st2, doom.instanceId, { x: 2, y: 3 });
    // Doom moved (actedThisTurn=true), but still has free Outwit in LoS -> stays actionable!
    expect(hasRemainingFigureActions(st2, doom)).toBe(true);

    resolveOutwit(st2, doom.instanceId, foeIronman.instanceId);
    // Once Outwit is spent, Doom has no moves left -> advances to Magneto!
    expect(hasRemainingFigureActions(st2, doom)).toBe(false);
    expect(getNextActionableFigure(st2, doom.instanceId)?.instanceId).toBe(magneto.instanceId);

    // Magneto has free Perplex even after moving, and once spent advances to allyThor
    resolveMove(st2, magneto.instanceId, { x: 1, y: 4 });
    expect(hasRemainingFigureActions(st2, magneto)).toBe(true);
    resolvePerplex(st2, magneto.instanceId, allyThor.instanceId, 'attack', 1);
    expect(hasRemainingFigureActions(st2, magneto)).toBe(false);
    expect(getNextActionableFigure(st2, magneto.instanceId)?.instanceId).toBe(allyThor.instanceId);

    // Verify 1:1 mobile template helper parity
    expect(mobileTemplateHtml).toContain('function hasRemainingFigActions(');
    expect(mobileTemplateHtml).toContain('function getNextActionableFig(');
    expect(mobileTemplateHtml).toContain('function autoSelectNextUnitIfDone(');
  });

  it('caps turn actions to surviving heroes when allies are KOed and detects turn end across resting & free-power turns', () => {
    const st = createInitialGameState('hotseat', 'alley');
    const [thor, ironman, spidey] = st.figures.filter((f) => f.team === 'heroes');

    // KO Iron Man -> only 2 surviving Avengers!
    ironman.ko = true;
    expect(getTeamTurnActionLimit(st, 'heroes')).toBe(2);

    // Cycle turns to Heroes -> actionsRemaining must start at 2 (not 3!)
    endTurn(st);
    endTurn(st);
    expect(st.activeTeam).toBe('heroes');
    expect(st.actionsRemaining).toBe(2);
    expect(hasRemainingCostedActions(st)).toBe(true);

    // Move Thor (1st survivor) -> 1 action left, Spidey still actionable
    resolveMove(st, thor.instanceId, { x: 3, y: 4 });
    expect(st.actionsRemaining).toBe(1);
    expect(hasRemainingCostedActions(st)).toBe(true);
    expect(getNextActionableFigure(st, thor.instanceId)?.instanceId).toBe(spidey.instanceId);

    // Move Spider-Man (2nd & last survivor) -> 0 actions left, turn is complete!
    resolveMove(st, spidey.instanceId, { x: 6, y: 4 });
    expect(st.actionsRemaining).toBe(0);
    expect(hasRemainingCostedActions(st)).toBe(false);

    // KO Spider-Man too -> only 1 surviving hero (Thor)!
    spidey.ko = true;
    endTurn(st);
    endTurn(st);
    expect(st.actionsRemaining).toBe(1);
    expect(getTeamTurnActionLimit(st, 'heroes')).toBe(1);

    // If sole survivor Thor has 2 action tokens (resting) and no free powers -> no remaining team actions!
    thor.actionTokens = 2;
    expect(hasRemainingCostedActions(st)).toBe(false);
    expect(hasRemainingTeamActions(st)).toBe(false);

    // If sole survivor has 2 action tokens BUT has free Perplex -> team still has 1 free action, then 0 once spent!
    thor.ko = true;
    spidey.ko = false;
    spidey.clickIndex = 0; // Click 1 has Perplex
    spidey.actionTokens = 2;
    spidey.actedThisTurn = false;
    spidey.freePowerUsedThisTurn = false;
    expect(hasRemainingCostedActions(st)).toBe(false);
    expect(hasRemainingTeamActions(st)).toBe(true);
    resolvePerplex(st, spidey.instanceId, spidey.instanceId, 'attack', 1);
    expect(hasRemainingTeamActions(st)).toBe(false);

    // Verify 1:1 mobile template parity for surviving-hero action limits & rest-turn auto-end
    expect(mobileTemplateHtml).toContain('getTeamActionLimit');
    expect(mobileTemplateHtml).toContain('function hasUsableCosted(');
    expect(mobileTemplateHtml).toContain('function hasRemainingTeamActions(');
  });

  it('supports variable 100pt-1000pt team point budgets, dynamic squad sizes, multi-row spawns, and asymmetric action limits', () => {
    expect(DEFAULT_TEAM_POINTS).toBe(300);
    expect(MIN_TEAM_POINTS).toBe(100);
    expect(MAX_TEAM_POINTS).toBe(1000);
    expect(clampTeamPoints(25)).toBe(100);
    expect(clampTeamPoints(1500)).toBe(1000);
    expect(clampTeamPoints(450)).toBe(450);

    expect(getActionsForPointBudget(100)).toBe(1);
    expect(getActionsForPointBudget(300)).toBe(3);
    expect(getActionsForPointBudget(500)).toBe(5);
    expect(getActionsForPointBudget(1000)).toBe(10);

    // 1. 100pt 1v1 solo skirmish
    const soloHero = ['hero_ironman']; // 100pt
    const soloAi = chooseAiSquad(soloHero, { targetPoints: 100, rng: sequenceRng([0.2, 0.7, 0.4]) });
    expect(soloAi.ids.length).toBe(1);
    expect(soloAi.totalPoints).toBeLessThanOrEqual(100);
    expect(soloAi.ids[0]).not.toBe('hero_ironman');

    const soloState = createInitialGameState('vs_ai', 'manhattan', soloHero, soloAi.ids, {
      heroPointLimit: 100,
      villainPointLimit: 100,
    });
    expect(soloState.figures).toHaveLength(2);
    expect(soloState.actionsRemaining).toBe(1);
    expect(soloState.maxActionsPerTurn).toBe(1);

    // 2. 1000pt mega-battle (9+ vs 9+ figures) even on the smallest 8x6 Alleyway Ambush map!
    const megaHeroes = buildRandomSquad(1000, { rng: sequenceRng([0.1, 0.6, 0.3, 0.8, 0.2, 0.9]) });
    const megaHeroPts = megaHeroes.reduce((s, id) => s + ROSTER[id].points, 0);
    expect(megaHeroes.length).toBeGreaterThanOrEqual(8);
    expect(megaHeroPts).toBeLessThanOrEqual(1000);

    const megaAi = chooseAiSquad(megaHeroes, { targetPoints: 1000, rng: sequenceRng([0.4, 0.1, 0.8, 0.3, 0.6]) });
    expect(megaAi.ids.length).toBeGreaterThanOrEqual(8);
    expect(megaAi.totalPoints).toBeLessThanOrEqual(1000);
    expect(megaAi.totalPoints).toBeGreaterThanOrEqual(880);

    const megaState = createInitialGameState('vs_ai', 'alley', megaHeroes, megaAi.ids, {
      heroPointLimit: 1000,
      villainPointLimit: 1000,
    });
    expect(megaState.figures).toHaveLength(megaHeroes.length + megaAi.ids.length);
    // Verify EVERY single spawned figure is on a unique non-blocking in-bounds tile
    const occupied = new Set<string>();
    for (const fig of megaState.figures) {
      const tile = megaState.tiles[fig.pos.y][fig.pos.x];
      expect(tile).toBeDefined();
      expect(tile.terrain).not.toBe('blocking');
      const key = `${fig.pos.x},${fig.pos.y}`;
      expect(occupied.has(key)).toBe(false);
      occupied.add(key);
    }
    expect(megaState.actionsRemaining).toBe(Math.min(10, megaHeroes.length));

    // 3. Asymmetric per-team budgets (200pt vs 500pt) allocate independent per-team action limits!
    const asymHeroes = ['hero_ironman', 'hero_spiderman']; // 185pt <= 200pt
    const asymVillains = ['villain_doom', 'villain_magneto', 'villain_venom', 'villain_loki', 'villain_goblin']; // 490pt <= 500pt
    const asymState = createInitialGameState('hotseat', 'manhattan', asymHeroes, asymVillains, {
      heroPointLimit: 200,
      villainPointLimit: 500,
    });
    expect(asymState.heroPointLimit).toBe(200);
    expect(asymState.villainPointLimit).toBe(500);
    expect(asymState.actionsRemaining).toBe(2);
    expect(getTeamTurnActionLimit(asymState, 'heroes')).toBe(2);
    expect(getTeamTurnActionLimit(asymState, 'villains')).toBe(5);
    endTurn(asymState);
    expect(asymState.activeTeam).toBe('villains');
    expect(asymState.actionsRemaining).toBe(5);
    expect(asymState.maxActionsPerTurn).toBe(5);

    // 4. Verify random squad builder strictly respects every tier from 100pt to 1000pt
    for (const limit of [100, 200, 300, 500, 750, 1000]) {
      const squad = buildRandomSquad(limit, { rng: sequenceRng([0.3, 0.7, 0.1, 0.9, 0.5]) });
      const pts = squad.reduce((s, id) => s + ROSTER[id].points, 0);
      expect(squad.length).toBeGreaterThanOrEqual(1);
      expect(pts).toBeLessThanOrEqual(limit);
    }

    // 5. Verify 1:1 mobile template parity for variable point budgets & multi-row spawns
    expect(mobileTemplateHtml).toContain('const MIN_TEAM_POINTS = 100;');
    expect(mobileTemplateHtml).toContain('const MAX_TEAM_POINTS = 1000;');
    expect(mobileTemplateHtml).toContain('function getTeamSpawnPositions(');
    expect(mobileTemplateHtml).toContain('select-m-pts');
  });

  it('wires Flight, Giant Reach 2, Multi-Target damage splitting, Break Away 1d6, CCE/RCE split, Charge+Quake, Outwit power picker & tactical free-power safety', () => {
    // 1. Flight ignores elevation climb cost & flies over enemies, while still blocked by blocking terrain
    const stFly = createInitialGameState('hotseat', 'manhattan');
    const ironman = getFigure(stFly, 'hero_ironman_1')!; // moveSymbol: 'wing'
    const doom = getFigure(stFly, 'villain_doom_1')!; // moveSymbol: 'boot'
    ironman.pos = { x: 2, y: 6 }; // ground adjacent to elevated SW brownstone rooftop (1,6)
    doom.pos = { x: 7, y: 1 }; // ground adjacent to elevated NE brownstone rooftop (8,1)
    // With maxSteps=1, Iron Man (Flight) steps right onto elevated rooftop (1,6); Doom (boot) needs 2 steps (+1 climb)!
    expect(getReachableTiles(stFly, ironman, { maxSteps: 1 }).paths.has('1,6')).toBe(true);
    expect(getReachableTiles(stFly, doom, { maxSteps: 1 }).paths.has('8,1')).toBe(false);
    // Blocking Yellow Cab at (2,4) still blocks Flight landing/passing through
    expect(getReachableTiles(stFly, ironman).paths.has('2,4')).toBe(false);

    // 2. Giant Reach 2 (Hulk) strikes enemies 2 squares away (even over a non-Giant!) while Quake stays strictly dist-1 adjacent
    const stGiant = createInitialGameState(
      'hotseat',
      'manhattan',
      ['hero_hulk', 'hero_spiderman'],
      ['villain_venom', 'villain_loki'],
    );
    const hulk = getFigure(stGiant, 'hero_hulk_1')!;
    const spidey = getFigure(stGiant, 'hero_spiderman_1')!;
    const venom = getFigure(stGiant, 'villain_venom_1')!;
    const loki = getFigure(stGiant, 'villain_loki_1')!;
    expect(isGiant(hulk)).toBe(true);
    hulk.pos = { x: 3, y: 6 };
    spidey.pos = { x: 3, y: 5 }; // standing directly between Hulk and Venom
    venom.pos = { x: 3, y: 4 }; // 2 squares away from Hulk!
    loki.pos = { x: 3, y: 2 }; // 4 squares away (out of Giant Reach)
    const hulkClose = getValidCloseTargets(stGiant, hulk);
    expect(hulkClose.map((f) => f.instanceId)).toEqual([venom.instanceId]);
    // Quake ignores Giant Reach -> requires distance-1 adjacency!
    hulk.clickIndex = 1; // Click 2 has Quake
    expect(getValidCloseTargets(stGiant, hulk, { ignoreGiantReach: true })).toHaveLength(0);
    expect(resolveQuake(stGiant, hulk.instanceId)).toHaveLength(0);

    // 3. Multi-Target Ranged Blast (Cyclops targets: 2) splits damage evenly across 2 hit foes & deals FULL damage if only 1 hits!
    const stMulti = createInitialGameState(
      'hotseat',
      'manhattan',
      ['hero_cyclops', 'hero_thor'],
      ['villain_venom', 'villain_loki'],
    );
    const cyc = getFigure(stMulti, 'hero_cyclops_1')!; // Click 1: 11 ATK, 3 DMG, RCE, Energy Explosion, targets: 2
    const vM = getFigure(stMulti, 'villain_venom_1')!; // Click 1: 17 DEF, Toughness (-1)
    const lM = getFigure(stMulti, 'villain_loki_1')!; // Click 1: 18 DEF, Super Senses
    expect(getMaxTargets(cyc)).toBe(2);
    cyc.pos = { x: 5, y: 6 };
    vM.pos = { x: 5, y: 3 };
    lM.pos = { x: 4, y: 3 }; // adjacent to Venom!
    // Roll 5+4 = 9 (+11 +1 RCE = 21 vs both 17 & 18; Loki fails Super Senses d6=1): pool = 3+1 RCE = 4 -> split 2 + 2!
    const multiEvts = resolveAttack(stMulti, cyc.instanceId, [vM.instanceId, lM.instanceId], {
      isRanged: true,
      expertSplit: 'balanced',
      rng: sequenceRng([0.8, 0.6, 0.0]), // d1=5, d2=4, Loki Super Senses=1 (fail)
    });
    expect(multiEvts[0].multiTargetHits).toHaveLength(2);
    expect(multiEvts[0].multiTargetHits![0].rawDamage).toBe(2);
    expect(multiEvts[0].multiTargetHits![1].rawDamage).toBe(2);
    expect(vM.clickIndex).toBe(1); // 2 - 1 Toughness = 1
    expect(lM.clickIndex).toBe(2); // 2 full clicks!

    // 4. CCE/RCE +2 ATK and +2 DMG split modes
    cyc.actedThisTurn = false;
    cyc.actionTokens = 0;
    const atkSplit = resolveAttack(stMulti, cyc.instanceId, vM.instanceId, {
      isRanged: true,
      expertSplit: 'atk',
      rng: sequenceRng([0.55, 0.35]), // d1=4, d2=3 -> 7 + 11 + 2 = 20 ATK, raw 3 dmg
    });
    expect(atkSplit[0].attackTotal).toBe(20);
    expect(atkSplit[0].rawDamage).toBe(3);

    cyc.actedThisTurn = false;
    cyc.actionTokens = 0;
    const dmgSplit = resolveAttack(stMulti, cyc.instanceId, vM.instanceId, {
      isRanged: true,
      expertSplit: 'dmg',
      rng: sequenceRng([0.55, 0.35]), // d1=4, d2=3 -> 7 + 11 + 0 = 18 ATK, raw 3+2 = 5 dmg
    });
    expect(dmgSplit[0].attackTotal).toBe(18);
    expect(dmgSplit[0].rawDamage).toBe(5);

    // 5. Authentic Break Away 1d6: 1-3 fails & stays put (spends token!), 4-6 succeeds at FULL speed; Leap/Climb auto-breaks!
    const stBa = createInitialGameState('hotseat', 'manhattan');
    const thorBa = getFigure(stBa, 'hero_thor_1')!;
    const spideyBa = getFigure(stBa, 'hero_spiderman_1')!;
    const doomBa = getFigure(stBa, 'villain_doom_1')!;
    thorBa.pos = { x: 4, y: 4 };
    doomBa.pos = { x: 4, y: 3 }; // adjacent to Thor
    expect(needsBreakAway(stBa, thorBa)).toBe(true);
    // Roll 2 -> FAIL! Thor stays at (4,4) and spends 1 token
    const baFail = resolveMove(stBa, thorBa.instanceId, { x: 4, y: 6 }, { rng: sequenceRng([0.2]) });
    expect(baFail[0].breakAwayFailed).toBe(true);
    expect(baFail[0].breakAwayRoll).toBe(2);
    expect(thorBa.pos).toEqual({ x: 4, y: 4 });
    expect(thorBa.actionTokens).toBe(1);
    // Roll 5 -> SUCCESS! Thor moves full distance to (4,6)
    thorBa.actedThisTurn = false;
    const baPass = resolveMove(stBa, thorBa.instanceId, { x: 4, y: 6 }, { rng: sequenceRng([0.8]) });
    expect(baPass[0].breakAwayFailed).toBe(false);
    expect(baPass[0].breakAwayRoll).toBe(5);
    expect(thorBa.pos).toEqual({ x: 4, y: 6 });
    // Spider-Man (Leap/Climb) adjacent to Doom auto-breaks without needing a roll!
    spideyBa.pos = { x: 3, y: 3 };
    expect(needsBreakAway(stBa, spideyBa)).toBe(false);

    // 6. Player-chosen Outwit power picker + Charge -> Quake combo + Free-power tactical auto-end guard!
    const stPick = createInitialGameState('hotseat', 'alley');
    const thorP = getFigure(stPick, 'hero_thor_1')!; // Click 1: charge, super_strength, impervious, close_expert
    const doomP = getFigure(stPick, 'villain_doom_1')!;
    thorP.pos = { x: 2, y: 3 };
    doomP.pos = { x: 2, y: 1 };
    stPick.activeTeam = 'villains';
    expect(getOutwittablePowers(stPick, thorP)).toEqual(['impervious', 'super_strength', 'close_expert', 'charge']);
    // Choose specifically to Outwit Thor's CHARGE (leaving Impervious active!)
    const outPick = resolveOutwit(stPick, doomP.instanceId, thorP.instanceId, 'charge');
    expect(outPick[0].outwittedPowerId).toBe('charge');
    expect(hasActivePower(stPick, thorP, 'charge')).toBe(false);
    expect(hasActivePower(stPick, thorP, 'impervious')).toBe(true);

    // Charge -> Quake combo (Thor Click 6 has BOTH Charge and Quake!): spends exactly 1 token total!
    stPick.activeTeam = 'heroes';
    thorP.clickIndex = 5; // Click 6: Charge + Quake
    thorP.pos = { x: 2, y: 3 };
    doomP.pos = { x: 2, y: 1 };
    const mvQ = resolveMove(stPick, thorP.instanceId, { x: 2, y: 2 }, { maxSteps: 3, skipPushForCombo: true });
    expect(mvQ[0].breakAwayFailed).toBe(false);
    expect(thorP.actionTokens).toBe(0);
    const qCombo = resolveQuake(stPick, thorP.instanceId, sequenceRng([0.8, 0.8]), { isFree: true, fromComboAction: true });
    expect(qCombo[0].type).toBe('quake');
    expect(thorP.actionTokens).toBe(1);

    // hasTacticalFreeActions: true when Outwit has a valid enemy target even with 0 costed actions left!
    stPick.activeTeam = 'villains';
    stPick.actionsRemaining = 0;
    doomP.freePowerUsedThisTurn = false;
    expect(hasRemainingCostedActions(stPick)).toBe(false);
    expect(hasTacticalFreeActions(stPick)).toBe(true);

    // Verify Mobile parity for all fixed mechanics
    expect(mobileTemplateHtml).toContain('const hasFlight =');
    expect(mobileTemplateHtml).toContain('const isIndomitable =');
    expect(mobileTemplateHtml).toContain('const isGiant =');
    expect(mobileTemplateHtml).toContain('const isCosmicEntity =');
    expect(mobileTemplateHtml).toContain('const needsBreakAway =');
    expect(mobileTemplateHtml).toContain('function getOutwitPowers(');
    expect(mobileTemplateHtml).toContain('function hasTacticalFreeActions(');
    expect(mobileTemplateHtml).toContain('action-subrow');
  });

  it('supports 300pt Colossal Cosmic Entities (Power Cosmic Outwit immunity, Colossal Stamina, 12-click dials, 3-target volleys) and Wave 4 heroes', () => {
    // 1. All 3 Cosmic Entities cost 300pt, have 12-click dials, cosmicEntity flag, and Giant Reach
    for (const id of ['villain_celestial', 'villain_galactus', 'villain_ego'] as const) {
      const bp = ROSTER[id];
      expect(bp.points).toBe(300);
      expect(bp.cosmicEntity).toBe(true);
      expect(bp.dial).toHaveLength(12);
      expect(bp.moveSymbol).toBe('wing');
      expect(bp.defenseSymbol).toBe('indomitable');
    }
    expect(ROSTER.hero_thing.faction).toBe('fantastic4');

    // 2. Power Cosmic makes Cosmic Entities immune to Outwit (both getOutwittablePowers and resolveOutwit)
    const stBoss = createInitialGameState(
      'hotseat',
      'manhattan',
      ['hero_war_machine', 'hero_valkyrie', 'hero_mantis'],
      ['villain_galactus'],
      { heroPointLimit: 300, villainPointLimit: 300 },
    );
    const galactus = getFigure(stBoss, 'villain_galactus_1')!;
    expect(isCosmicEntity(galactus)).toBe(true);
    expect(getMaxTargets(galactus)).toBe(3);

    const stOut = createInitialGameState(
      'hotseat',
      'alley',
      ['villain_doom', 'hero_she_hulk', 'hero_quicksilver'],
      ['villain_celestial'],
      { heroPointLimit: 300, villainPointLimit: 300 },
    );
    const doom = getFigure(stOut, 'villain_doom_1')!; // Outwit on Click 1
    const arishem = getFigure(stOut, 'villain_celestial_1')!;
    doom.pos = { x: 2, y: 3 };
    arishem.pos = { x: 2, y: 1 };
    expect(getOutwittablePowers(stOut, arishem)).toEqual([]);
    expect(getValidOutwitTargets(stOut, doom).some((t) => t.instanceId === arishem.instanceId)).toBe(false);
    expect(resolveOutwit(stOut, doom.instanceId, arishem.instanceId)).toHaveLength(0);

    // 3. Colossal Stamina: solo 300pt Cosmic Entity acts every single turn without ever reaching 2 action tokens or taking pushing damage!
    stBoss.activeTeam = 'villains';
    stBoss.actionsRemaining = getTeamTurnActionLimit(stBoss, 'villains');
    expect(stBoss.actionsRemaining).toBe(1);
    resolveMove(stBoss, galactus.instanceId, { x: 4, y: 2 });
    expect(galactus.actionTokens).toBe(1);
    expect(galactus.clickIndex).toBe(0);

    // Next villain turn: Galactus acts AGAIN while already having 1 token -> stays at 1 token, 0 pushing damage!
    endTurn(stBoss); // heroes
    endTurn(stBoss); // villains turn 2
    expect(galactus.actionTokens).toBe(1);
    const turn2Evts = resolveMove(stBoss, galactus.instanceId, { x: 4, y: 3 });
    expect(galactus.actionTokens).toBe(1);
    expect(galactus.clickIndex).toBe(0);
    expect(turn2Evts.some((e) => e.type === 'push_damage')).toBe(false);

    // 4. Galactus 3-target Power Cosmic volley splits damage cleanly across 3 hit heroes!
    const [wm, valk, mantis] = stBoss.figures.filter((f) => f.team === 'heroes');
    galactus.pos = { x: 6, y: 2 };
    galactus.actedThisTurn = false;
    stBoss.actionsRemaining = 1;
    wm.pos = { x: 6, y: 5 };
    valk.pos = { x: 7, y: 5 };
    mantis.pos = { x: 5, y: 5 };
    // Roll 6+5 = 11 + 12 ATK = 23 (hits all 3!) -> Click 1 printed 5 dmg split 2/2/1!
    const volley = resolveAttack(stBoss, galactus.instanceId, [wm.instanceId, valk.instanceId, mantis.instanceId], {
      isRanged: true,
      expertSplit: 'balanced',
      rng: sequenceRng([0.9, 0.75, 0.1, 0.1, 0.1]), // d1=6, d2=5, any Impervious/SS rolls fail (1)
    });
    expect(volley[0].multiTargetHits).toHaveLength(3);
    expect(volley[0].multiTargetHits!.every((h) => h.hit)).toBe(true);
    expect(volley[0].multiTargetHits!.map((h) => h.rawDamage)).toEqual([2, 2, 1]);

    // 5. Wave 4 bruisers/elementals (Juggernaut, Thing, Sandman, Ego) spawn & navigate cleanly
    const stWave4 = createInitialGameState(
      'hotseat',
      'titan_crater',
      ['villain_juggernaut', 'hero_thing', 'villain_sandman'],
      ['villain_ego'],
      { heroPointLimit: 350, villainPointLimit: 300 },
    );
    expect(stWave4.figures).toHaveLength(4);
    for (const f of stWave4.figures) {
      expect(getReachableTiles(stWave4, f).paths.size).toBeGreaterThan(3);
    }
  });

  it('enforces Full-3D Diorama Lava Chasms (bridge-only for walkers, Flyer/Leap/Phasing cross over, Lava Knockback hazard) & 2-Level Elevation', () => {
    // 1. Savage Land Lava Chasm: grounded walker cannot cross (6,4)/(6,5) lava directly; Flyer crosses cleanly without stopping on lava!
    const stLava = createInitialGameState(
      'hotseat',
      'savage_land',
      ['hero_captain_america', 'hero_ironman', 'hero_spiderman'],
      ['villain_doom', 'villain_venom', 'villain_magneto'],
    );
    const cap = getFigure(stLava, 'hero_captain_america_1')!; // grounded boot walker
    const iron = getFigure(stLava, 'hero_ironman_1')!; // wing Flyer
    const doom = getFigure(stLava, 'villain_doom_1')!;
    cap.pos = { x: 6, y: 6 }; // right south of center lava tiles (6,5) & (6,4)
    iron.pos = { x: 7, y: 6 }; // right south of center lava tiles (7,5) & (7,4)
    doom.pos = { x: 6, y: 3 }; // across the lava river!
    const capReach = getReachableTiles(stLava, cap, { maxSteps: 3 });
    expect(capReach.paths.has('6,5')).toBe(false); // cannot step into molten lava
    expect(capReach.paths.has('6,3')).toBe(false); // cannot cross lava directly in 3 steps
    const ironReach = getReachableTiles(stLava, iron, { maxSteps: 3 });
    expect(ironReach.paths.has('7,5')).toBe(false); // cannot STOP inside molten lava
    expect(ironReach.paths.has('7,3')).toBe(true); // flies cleanly right across (7,5)->(7,4)->(7,3)!
    // Line of Sight is CLEAR straight across molten lava!
    expect(checkLineOfSight(stLava, { x: 6, y: 6 }, { x: 6, y: 3 }).clear).toBe(true);

    // Knocking an enemy into molten lava triggers hazard wallSlam (+1 dmg) and stops them at the brink!
    const stKb = createInitialGameState('hotseat', 'savage_land', ['hero_thor'], ['villain_venom']);
    const thor = getFigure(stKb, 'hero_thor_1')!; // Super Strength 2-sq KB
    const venom = getFigure(stKb, 'villain_venom_1')!;
    thor.pos = { x: 6, y: 7 };
    venom.pos = { x: 6, y: 6 }; // molten lava immediately north at (6,5)!
    const kbEvts = resolveAttack(stKb, thor.instanceId, venom.instanceId, {
      isRanged: false,
      rng: sequenceRng([0.8, 0.8]), // 5+5+12=22 HIT!
    });
    expect(kbEvts[0].knockbackWallSlam).toBe(true);
    expect(venom.pos).toEqual({ x: 6, y: 6 }); // stopped at brink of lava!

    // 2. Sakaar 2-Level Elevation: grounded figure steps 0 -> 1 -> 2, cannot jump 0 -> 2 in 1 step, and Level-2 has High Ground over Level-1!
    const stSak = createInitialGameState('hotseat', 'sakaar_arena', ['hero_captain_america', 'hero_hawkeye'], ['villain_doom', 'villain_venom']);
    const hawk = getFigure(stSak, 'hero_hawkeye_1')!;
    const vSak = getFigure(stSak, 'villain_venom_1')!;
    expect(stSak.tiles[6][2].elevation).toBe(1); // Level-1 stadium tier
    expect(stSak.tiles[6][1].elevation).toBe(2); // Level-2 Royal Balcony
    hawk.pos = { x: 1, y: 6 }; // Level 2
    vSak.pos = { x: 2, y: 6 }; // Level 1 adjacent
    // Different elevation -> NOT melee-adjacent, so Hawkeye can shoot down with +1 High Ground!
    expect(areAdjacentOnBoard(stSak, hawk.pos, vSak.pos)).toBe(false);
    expect(getValidRangedTargets(stSak, hawk).some((t) => t.target.instanceId === vSak.instanceId)).toBe(true);

    // 3. Knowhere & Quantum Realm Paired Teleporter / Warp Pads + Cairo 2-Level Summit
    const stKw = createInitialGameState('hotseat', 'knowhere_docks', ['hero_captain_america'], ['villain_doom']);
    const capKw = getFigure(stKw, 'hero_captain_america_1')!;
    capKw.pos = { x: 0, y: 1 }; // adjacent to golden Teleporter Pad A at (0,2)
    const warpEvts = resolveMove(stKw, capKw.instanceId, { x: 0, y: 2 });
    expect(warpEvts[0].warpedTo).toEqual({ x: 15, y: 9 });
    expect(capKw.pos).toEqual({ x: 15, y: 9 });

    const stCairo = createInitialGameState('hotseat', 'cairo_ziggurat', ['hero_thor'], ['villain_doom']);
    expect(stCairo.tiles[6][7].elevation).toBe(2); // Level-2 Celestial Summit
    expect(stCairo.tiles[5][7].elevation).toBe(1); // Level-1 Ziggurat Terrace
    expect(stCairo.tiles[3][7].elevation).toBe(0); // Desert Courtyard
  });
});
