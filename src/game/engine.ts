import { createArenaTiles, DEFAULT_MAP_ID, getMapDefinition, getTeamSpawnPositions } from './map';
import { POWERS } from './powers';
import { HERO_SQUAD_IDS, ROSTER, VILLAIN_SQUAD_IDS } from './roster';
import {
  clampTeamPoints,
  DEFAULT_TEAM_POINTS,
  type CharacterBlueprint,
  type CombatEvent,
  type DialClick,
  type ExpertSplit,
  type FigureState,
  type GameMode,
  type GameState,
  type GridCoord,
  type MapId,
  type MultiTargetHit,
  type PowerId,
  type StatKey,
  type TeamId,
} from './types';

export function coordKey(c: GridCoord): string {
  return `${c.x},${c.y}`;
}

export function gridDistance(a: GridCoord, b: GridCoord): number {
  return Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y));
}

export function isAdjacent(a: GridCoord, b: GridCoord): boolean {
  return gridDistance(a, b) === 1;
}

/** True Hero-Tabletop adjacency: orthogonally or diagonally adjacent on the SAME elevation level! */
export function areAdjacentOnBoard(state: GameState, a: GridCoord, b: GridCoord): boolean {
  if (gridDistance(a, b) !== 1) return false;
  const ta = state.tiles[a.y]?.[a.x];
  const tb = state.tiles[b.y]?.[b.x];
  if (!ta || !tb) return false;
  return ta.elevation === tb.elevation;
}

export function inBounds(state: GameState, c: GridCoord): boolean {
  return c.x >= 0 && c.x < state.width && c.y >= 0 && c.y < state.height;
}

export function getBlueprint(fig: FigureState): CharacterBlueprint {
  const bp = ROSTER[fig.blueprintId];
  if (!bp) throw new Error(`Unknown blueprint: ${fig.blueprintId}`);
  return bp;
}

export function hasFlight(fig: FigureState): boolean {
  return getBlueprint(fig).moveSymbol === 'wing';
}

export function isIndomitable(fig: FigureState): boolean {
  return getBlueprint(fig).defenseSymbol === 'indomitable';
}

export function isGiant(fig: FigureState): boolean {
  return getBlueprint(fig).damageSymbol === 'giant';
}

export function isCosmicEntity(fig: FigureState): boolean {
  return Boolean(getBlueprint(fig).cosmicEntity);
}

export function getCloseReach(fig: FigureState): number {
  return isGiant(fig) ? 2 : 1;
}

export function getMaxTargets(fig: FigureState): number {
  return Math.max(1, getBlueprint(fig).targets);
}

export function needsBreakAway(state: GameState, fig: FigureState): boolean {
  if (fig.ko) return false;
  if (!isAdjacentToEnemy(state, fig)) return false;
  return !hasActivePower(state, fig, 'phasing') && !hasActivePower(state, fig, 'leap_climb');
}

export function getFigure(state: GameState, id: string): FigureState | undefined {
  return state.figures.find((f) => f.instanceId === id);
}

export function getFigureAt(state: GameState, c: GridCoord): FigureState | undefined {
  return state.figures.find((f) => !f.ko && f.pos.x === c.x && f.pos.y === c.y);
}

export function getCurrentClick(fig: FigureState): DialClick | null {
  if (fig.ko) return null;
  const bp = getBlueprint(fig);
  return bp.dial[fig.clickIndex] ?? null;
}

export function getEnemyTeam(team: TeamId): TeamId {
  return team === 'heroes' ? 'villains' : 'heroes';
}

export function isPowerOutwitted(state: GameState, fig: FigureState, powerId: PowerId): boolean {
  return state.outwits.some((o) => o.targetId === fig.instanceId && o.powerId === powerId);
}

export function hasActivePower(state: GameState, fig: FigureState, powerId: PowerId): boolean {
  const click = getCurrentClick(fig);
  if (!click) return false;
  const present =
    click.speedPower === powerId ||
    click.attackPower === powerId ||
    click.defensePower === powerId ||
    click.damagePower === powerId;
  if (!present) return false;
  return !isPowerOutwitted(state, fig, powerId);
}

export function getEffectiveStats(state: GameState, fig: FigureState): {
  speed: number;
  attack: number;
  defense: number;
  damage: number;
  modifiers: Record<StatKey, number>;
} {
  const click = getCurrentClick(fig);
  if (!click) {
    return {
      speed: 0,
      attack: 0,
      defense: 0,
      damage: 0,
      modifiers: { speed: 0, attack: 0, defense: 0, damage: 0 },
    };
  }
  const mods: Record<StatKey, number> = { speed: 0, attack: 0, defense: 0, damage: 0 };
  for (const m of state.modifiers) {
    if (m.targetId === fig.instanceId) {
      mods[m.stat] += m.delta;
    }
  }
  return {
    speed: Math.max(1, click.speed + mods.speed),
    attack: Math.max(4, click.attack + mods.attack),
    defense: Math.max(10, click.defense + mods.defense),
    damage: Math.max(1, click.damage + mods.damage),
    modifiers: mods,
  };
}

export function getActionsForPointBudget(pointLimit: number): number {
  return Math.max(1, Math.floor(clampTeamPoints(pointLimit) / 100));
}

export function getTeamTurnActionLimit(state: GameState, team: TeamId = state.activeTeam): number {
  const surviving = state.figures.filter((f) => !f.ko && f.team === team).length;
  const teamCap = state.teamMaxActions?.[team] ?? state.maxActionsPerTurn;
  return Math.min(teamCap, surviving);
}

export function canFigureTakeCostedAction(state: GameState, fig: FigureState): boolean {
  if (state.winner) return false;
  if (fig.ko) return false;
  if (fig.team !== state.activeTeam) return false;
  if (state.actionsRemaining <= 0) return false;
  if (fig.actedThisTurn) return false;
  if (fig.actionTokens >= 2) return false;
  return true;
}

export function hasUsableCostedAction(state: GameState, fig: FigureState): boolean {
  if (!canFigureTakeCostedAction(state, fig)) return false;
  if (getReachableTiles(state, fig).paths.size > 0) return true;
  if (getValidCloseTargets(state, fig).length > 0) return true;
  if (getValidRangedTargets(state, fig).length > 0) return true;
  return false;
}

export function hasRemainingCostedActions(state: GameState): boolean {
  if (state.winner || state.actionsRemaining <= 0) return false;
  return state.figures.some((f) => hasUsableCostedAction(state, f));
}

export function hasRemainingFigureActions(state: GameState, fig: FigureState): boolean {
  if (state.winner || fig.ko || fig.team !== state.activeTeam) return false;
  if (hasUsableCostedAction(state, fig)) return true;
  if (
    !fig.poisonUsedThisTurn &&
    !fig.actedThisTurn &&
    hasActivePower(state, fig, 'poison') &&
    getValidCloseTargets(state, fig, { ignoreGiantReach: true }).length > 0
  ) {
    return true;
  }
  if (
    !fig.freePowerUsedThisTurn &&
    hasActivePower(state, fig, 'perplex') &&
    getValidSupportTargets(state, fig, false).length > 0
  ) {
    return true;
  }
  if (
    !fig.freePowerUsedThisTurn &&
    hasActivePower(state, fig, 'outwit') &&
    getValidOutwitTargets(state, fig).length > 0
  ) {
    return true;
  }
  return false;
}

export function hasRemainingTeamActions(state: GameState): boolean {
  if (state.winner) return false;
  if (hasRemainingCostedActions(state)) return true;
  return state.figures.some((f) => !f.ko && f.team === state.activeTeam && hasRemainingFigureActions(state, f));
}

/**
 * Checks whether the active team still has any high-impact free power ready after costed actions are spent
 * (Poison next to an enemy, Outwit with a valid target in LoS, or Perplex during active close-quarters combat).
 * Keeps auto-end turn crisp on Turn 1 opening moves while never cutting off free powers in live combat.
 */
export function hasTacticalFreeActions(state: GameState): boolean {
  if (state.winner) return false;
  const allies = state.figures.filter((f) => !f.ko && f.team === state.activeTeam);
  const enemies = state.figures.filter((f) => !f.ko && f.team !== state.activeTeam);
  if (enemies.length === 0) return false;

  const inActiveCombat = allies.some((a) => enemies.some((e) => gridDistance(a.pos, e.pos) <= 3));

  for (const fig of allies) {
    if (
      !fig.poisonUsedThisTurn &&
      !fig.actedThisTurn &&
      hasActivePower(state, fig, 'poison') &&
      getValidCloseTargets(state, fig, { ignoreGiantReach: true }).length > 0
    ) {
      return true;
    }
    if (
      !fig.freePowerUsedThisTurn &&
      hasActivePower(state, fig, 'outwit') &&
      getValidOutwitTargets(state, fig).length > 0
    ) {
      return true;
    }
    if (
      inActiveCombat &&
      !fig.freePowerUsedThisTurn &&
      hasActivePower(state, fig, 'perplex') &&
      getValidSupportTargets(state, fig, false).length > 0
    ) {
      return true;
    }
  }
  return false;
}

export function getNextActionableFigure(
  state: GameState,
  currentFigureId: string | null = null,
): FigureState | null {
  if (state.winner) return null;
  const teamFigures = state.figures.filter((f) => f.team === state.activeTeam);
  if (teamFigures.length === 0) return null;

  const currentIdx = currentFigureId
    ? teamFigures.findIndex((f) => f.instanceId === currentFigureId)
    : -1;
  const startIdx = currentIdx >= 0 ? (currentIdx + 1) % teamFigures.length : 0;
  const count = currentIdx >= 0 ? teamFigures.length - 1 : teamFigures.length;

  for (let i = 0; i < count; i++) {
    const candidate = teamFigures[(startIdx + i) % teamFigures.length];
    if (hasRemainingFigureActions(state, candidate)) {
      return candidate;
    }
  }
  return null;
}

export function isAdjacentToEnemy(state: GameState, fig: FigureState): boolean {
  return state.figures.some(
    (other) => !other.ko && other.team !== fig.team && areAdjacentOnBoard(state, fig.pos, other.pos),
  );
}

export function createInitialGameState(
  mode: GameMode = 'vs_ai',
  mapId: MapId = DEFAULT_MAP_ID,
  heroSquadIds: readonly string[] = HERO_SQUAD_IDS,
  villainSquadIds: readonly string[] = VILLAIN_SQUAD_IDS,
  budgetOpts?: { heroPointLimit?: number; villainPointLimit?: number },
): GameState {
  const map = getMapDefinition(mapId);
  const tiles = createArenaTiles(map.id);
  const figures: FigureState[] = [];
  const usedIds = new Set<string>();
  const nextInstanceId = (bpId: string): string => {
    let n = 1;
    while (usedIds.has(`${bpId}_${n}`)) n++;
    const id = `${bpId}_${n}`;
    usedIds.add(id);
    return id;
  };

  const validHeroes = heroSquadIds.filter((id) => !!ROSTER[id]);
  const validVillains = villainSquadIds.filter((id) => !!ROSTER[id]);
  const heroSpawns = getTeamSpawnPositions(map, tiles, 'heroes', validHeroes.length);
  const villainSpawns = getTeamSpawnPositions(map, tiles, 'villains', validVillains.length);

  validHeroes.forEach((bpId, idx) => {
    const bp = ROSTER[bpId];
    const spawn = heroSpawns[idx];
    if (!bp || !spawn) return;
    figures.push({
      instanceId: nextInstanceId(bpId),
      blueprintId: bpId,
      name: bp.name,
      team: 'heroes',
      pos: { ...spawn },
      facing: Math.PI, // Facing north (-Z in Three.js)
      clickIndex: 0,
      ko: false,
      actionTokens: 0,
      actedThisTurn: false,
      freePowerUsedThisTurn: false,
      poisonUsedThisTurn: false,
    });
  });

  validVillains.forEach((bpId, idx) => {
    const bp = ROSTER[bpId];
    const spawn = villainSpawns[idx];
    if (!bp || !spawn) return;
    figures.push({
      instanceId: nextInstanceId(bpId),
      blueprintId: bpId,
      name: bp.name,
      team: 'villains',
      pos: { ...spawn },
      facing: 0, // Facing south (+Z in Three.js)
      clickIndex: 0,
      ko: false,
      actionTokens: 0,
      actedThisTurn: false,
      freePowerUsedThisTurn: false,
      poisonUsedThisTurn: false,
    });
  });

  const heroSpent = validHeroes.reduce((s, id) => s + ROSTER[id].points, 0);
  const villainSpent = validVillains.reduce((s, id) => s + ROSTER[id].points, 0);
  const heroPointLimit = clampTeamPoints(
    budgetOpts?.heroPointLimit ?? Math.max(DEFAULT_TEAM_POINTS, heroSpent),
  );
  const villainPointLimit = clampTeamPoints(
    budgetOpts?.villainPointLimit ?? Math.max(DEFAULT_TEAM_POINTS, villainSpent),
  );
  const heroCap = getActionsForPointBudget(heroPointLimit);
  const villainCap = getActionsForPointBudget(villainPointLimit);
  const teamMaxActions: Record<TeamId, number> = {
    heroes: heroCap,
    villains: villainCap,
  };
  const initialActions = Math.min(heroCap, figures.filter((f) => f.team === 'heroes').length);

  const p1Names = figures.filter((f) => f.team === 'heroes').map((f) => f.name).join(', ');
  const p2Names = figures.filter((f) => f.team === 'villains').map((f) => f.name).join(', ');

  return {
    mapId: map.id,
    width: map.width,
    height: map.height,
    tiles,
    figures,
    activeTeam: 'heroes',
    turnNumber: 1,
    actionsRemaining: initialActions,
    maxActionsPerTurn: heroCap,
    heroPointLimit,
    villainPointLimit,
    teamMaxActions,
    modifiers: [],
    outwits: [],
    winner: null,
    mode,
    log: [
      `Match on ${map.name} (${map.width}×${map.height}) [${heroSpent}/${heroPointLimit}pt vs ${villainSpent}/${villainPointLimit}pt]: ${p1Names} vs ${p2Names}.`,
      `Team 1 acts first — ${initialActions} action${initialActions === 1 ? '' : 's'} available.`,
    ],
  };
}

// ---------------------------------------------------------------------------
// Line of Sight (Hero-Tabletop-style Center-to-Center Ray Inspection)
// ---------------------------------------------------------------------------

export interface LoSResult {
  clear: boolean;
  hindered: boolean;
  blockedReason?: string;
}

export function checkLineOfSight(
  state: GameState,
  fromPos: GridCoord,
  toPos: GridCoord,
  ignoreFigureIds: Set<string> = new Set(),
): LoSResult {
  if (fromPos.x === toPos.x && fromPos.y === toPos.y) {
    return { clear: true, hindered: false };
  }

  const fromTile = state.tiles[fromPos.y]?.[fromPos.x];
  const toTile = state.tiles[toPos.y]?.[toPos.x];
  if (!fromTile || !toTile) return { clear: false, hindered: false, blockedReason: 'Out of bounds' };

  const sameElevation = fromTile.elevation === toTile.elevation;
  const maxElev = Math.max(fromTile.elevation, toTile.elevation);
  const minElev = Math.min(fromTile.elevation, toTile.elevation);

  let hindered = toTile.terrain === 'hindering';

  const dx = toPos.x - fromPos.x;
  const dy = toPos.y - fromPos.y;

  const getTileBlockReason = (tx: number, ty: number): string | null => {
    const tile = state.tiles[ty]?.[tx];
    if (!tile) return null;
    if (tile.terrain === 'blocking') return 'Blocked by terrain';
    if (sameElevation && tile.elevation > maxElev) return 'Blocked by elevated terrain';
    // Official Hero-Tabletop elevated-rim rule: firing between different elevations cannot cross another tile at or above maxElev!
    if (!sameElevation && tile.elevation >= maxElev) {
      return 'Blocked by elevated rooftop rim';
    }
    const occ = getFigureAt(state, { x: tx, y: ty });
    if (occ && !ignoreFigureIds.has(occ.instanceId) && tile.elevation >= maxElev) {
      return `Blocked by ${occ.name}`;
    }
    return null;
  };

  const isTileHindering = (tx: number, ty: number): boolean => {
    const tile = state.tiles[ty]?.[tx];
    return Boolean(tile && tile.terrain === 'hindering' && tile.elevation >= minElev);
  };

  // Exact analytic ray-vs-grid traversal across every half-integer tile boundary (x = k + 0.5, y = m + 0.5).
  // Guarantees zero skipped blocking/elevated/occupied tiles, exact corner flanking checks, and 100% symmetry.
  const rawCrossings: Array<{ t: number; axis: 'x' | 'y' }> = [];
  if (dx !== 0) {
    const minX = Math.min(fromPos.x, toPos.x);
    const maxX = Math.max(fromPos.x, toPos.x);
    for (let x = minX; x < maxX; x++) {
      const t = (x + 0.5 - fromPos.x) / dx;
      if (t > 1e-9 && t < 1 - 1e-9) rawCrossings.push({ t, axis: 'x' });
    }
  }
  if (dy !== 0) {
    const minY = Math.min(fromPos.y, toPos.y);
    const maxY = Math.max(fromPos.y, toPos.y);
    for (let y = minY; y < maxY; y++) {
      const t = (y + 0.5 - fromPos.y) / dy;
      if (t > 1e-9 && t < 1 - 1e-9) rawCrossings.push({ t, axis: 'y' });
    }
  }
  rawCrossings.sort((a, b) => a.t - b.t);

  const crossings: Array<{ t: number; crossX: boolean; crossY: boolean }> = [];
  for (const c of rawCrossings) {
    const last = crossings[crossings.length - 1];
    if (last && Math.abs(c.t - last.t) < 1e-7) {
      if (c.axis === 'x') last.crossX = true;
      else last.crossY = true;
    } else {
      crossings.push({ t: c.t, crossX: c.axis === 'x', crossY: c.axis === 'y' });
    }
  }

  let prevT = 0;
  for (let i = 0; i <= crossings.length; i++) {
    const nextT = i < crossings.length ? crossings[i].t : 1;
    const midT = (prevT + nextT) * 0.5;
    const sx = Math.floor(fromPos.x + dx * midT + 0.5);
    const sy = Math.floor(fromPos.y + dy * midT + 0.5);

    if (!((sx === fromPos.x && sy === fromPos.y) || (sx === toPos.x && sy === toPos.y))) {
      const reason = getTileBlockReason(sx, sy);
      if (reason) {
        return { clear: false, hindered, blockedReason: reason };
      }
      if (isTileHindering(sx, sy)) {
        hindered = true;
      }
    }

    // Exact grid vertex (diagonal corner): official Hero-Tabletop LoS is only blocked if BOTH flanking squares block,
    // and hindered if BOTH flanking squares hinder (or block+hinder).
    if (i < crossings.length && crossings[i].crossX && crossings[i].crossY) {
      const vx = fromPos.x + dx * crossings[i].t;
      const vy = fromPos.y + dy * crossings[i].t;
      const x0 = Math.round(vx - 0.5);
      const x1 = x0 + 1;
      const y0 = Math.round(vy - 0.5);
      const y1 = y0 + 1;
      const [flankA, flankB] =
        dx * dy > 0
          ? [
              { x: x1, y: y0 },
              { x: x0, y: y1 },
            ]
          : [
              { x: x0, y: y0 },
              { x: x1, y: y1 },
            ];
      const reasonA = getTileBlockReason(flankA.x, flankA.y);
      const reasonB = getTileBlockReason(flankB.x, flankB.y);
      if (reasonA && reasonB) {
        return { clear: false, hindered, blockedReason: reasonA };
      }
      if (
        (isTileHindering(flankA.x, flankA.y) || Boolean(reasonA)) &&
        (isTileHindering(flankB.x, flankB.y) || Boolean(reasonB))
      ) {
        hindered = true;
      }
    }

    prevT = nextT;
  }

  return { clear: true, hindered };
}

/** Returns the set of figure IDs ignored when drawing LoS between attacker and target (Giant/Colossal sees over & is seen over non-Giants). */
export function getLoSIgnoreFigureIds(
  state: GameState,
  attacker: FigureState,
  target?: FigureState,
): Set<string> {
  const ignore = new Set<string>([attacker.instanceId]);
  if (target) ignore.add(target.instanceId);
  if (isGiant(attacker) || (target && isGiant(target))) {
    for (const f of state.figures) {
      if (!f.ko && !isGiant(f)) {
        ignore.add(f.instanceId);
      }
    }
  }
  return ignore;
}

/** Full rules-accurate LoS check for ranged attacks or support powers (range, engagement, Stealth, Giant size & terrain). */
export function evaluateTargetLoS(
  state: GameState,
  attacker: FigureState,
  target: FigureState,
  mode: 'ranged' | 'support' = 'ranged',
): LoSResult {
  if (attacker.ko || target.ko) {
    return { clear: false, hindered: false, blockedReason: 'Knocked out' };
  }
  const dist = gridDistance(attacker.pos, target.pos);
  const targetTile = state.tiles[target.pos.y]?.[target.pos.x];
  if (!targetTile) {
    return { clear: false, hindered: false, blockedReason: 'Out of bounds' };
  }

  if (mode === 'ranged') {
    const bp = getBlueprint(attacker);
    if (bp.range <= 0) {
      return { clear: false, hindered: false, blockedReason: 'No ranged attack' };
    }
    if (isAdjacentToEnemy(state, attacker)) {
      return { clear: false, hindered: false, blockedReason: 'Engaged in close combat' };
    }
    if (dist === 0 || dist > bp.range) {
      return { clear: false, hindered: false, blockedReason: `Out of range (${dist}/${bp.range})` };
    }
    if (target.team !== attacker.team && targetTile.terrain === 'hindering' && hasActivePower(state, target, 'stealth')) {
      return { clear: false, hindered: true, blockedReason: 'Hidden by Stealth' };
    }
  } else {
    if (dist > 6) {
      return { clear: false, hindered: false, blockedReason: `Out of range (${dist}/6)` };
    }
    if (dist === 0) {
      return { clear: true, hindered: false };
    }
    if (target.team !== attacker.team && targetTile.terrain === 'hindering' && hasActivePower(state, target, 'stealth')) {
      return { clear: false, hindered: true, blockedReason: 'Hidden by Stealth' };
    }
  }

  return checkLineOfSight(state, attacker.pos, target.pos, getLoSIgnoreFigureIds(state, attacker, target));
}

// ---------------------------------------------------------------------------
// Movement & Pathfinding (8-way Hero-Tabletop Grid + Powers)
// ---------------------------------------------------------------------------

export interface ReachableMap {
  paths: Map<string, GridCoord[]>;
  engagedPenalty: boolean;
  needsBreakAway: boolean;
  effectiveRange: number;
}

const DIRS_8: GridCoord[] = [
  { x: 0, y: -1 },
  { x: 1, y: -1 },
  { x: 1, y: 0 },
  { x: 1, y: 1 },
  { x: 0, y: 1 },
  { x: -1, y: 1 },
  { x: -1, y: 0 },
  { x: -1, y: -1 },
];

export function getReachableTiles(
  state: GameState,
  fig: FigureState,
  opts?: { maxSteps?: number },
): ReachableMap {
  const stats = getEffectiveStats(state, fig);
  const canPhase = hasActivePower(state, fig, 'phasing');
  const canLeap = hasActivePower(state, fig, 'leap_climb');
  const canFly = hasFlight(fig);
  const giant = isGiant(fig);
  const ignoreElevAndHindering = canLeap || canFly || giant;
  const ignoreEnemyPassThrough = canLeap || canFly;
  const engaged = needsBreakAway(state, fig);

  // Authentic Break Away: engaged figures roll 1d6 (4-6 succeeds at FULL speed; 1-3 fails and stays put)
  const budget = opts?.maxSteps ?? stats.speed;

  const paths = new Map<string, GridCoord[]>();

  // Phasing / Teleport: ignore blocking terrain, lava chasms, hindering terrain, elevation & figures (cannot stop inside blocking or lava)!
  if (canPhase) {
    for (let y = 0; y < state.height; y++) {
      for (let x = 0; x < state.width; x++) {
        const c = { x, y };
        const dist = gridDistance(fig.pos, c);
        if (dist === 0 || dist > budget) continue;
        const terr = state.tiles[y][x].terrain;
        if (terr === 'blocking' || terr === 'lava') continue;
        if (getFigureAt(state, c)) continue;
        paths.set(coordKey(c), [{ ...fig.pos }, c]);
      }
    }
    return { paths, engagedPenalty: false, needsBreakAway: false, effectiveRange: budget };
  }

  // Dijkstra / BFS supporting Flight, Leap/Climb, Giant Stride, hindering stop & elevation climb cost
  interface Node {
    pos: GridCoord;
    cost: number;
    path: GridCoord[];
    stopped: boolean;
  }

  const bestCost = new Map<string, number>();
  const startKey = coordKey(fig.pos);
  bestCost.set(startKey, 0);

  const queue: Node[] = [{ pos: { ...fig.pos }, cost: 0, path: [{ ...fig.pos }], stopped: false }];

  while (queue.length > 0) {
    queue.sort((a, b) => a.cost - b.cost);
    const cur = queue.shift()!;
    if (cur.stopped) continue;

    const curTile = state.tiles[cur.pos.y][cur.pos.x];

    for (const d of DIRS_8) {
      const next: GridCoord = { x: cur.pos.x + d.x, y: cur.pos.y + d.y };
      if (!inBounds(state, next)) continue;
      const nextTile = state.tiles[next.y][next.x];
      if (nextTile.terrain === 'blocking') continue;
      // Molten lava / chasm: grounded walkers must use bridges; Flyers & Leap/Climb cross over mid-move!
      const isLava = nextTile.terrain === 'lava';
      if (isLava && !canFly && !canLeap) continue;

      const occ = getFigureAt(state, next);
      // Grounded figures cannot walk through enemies; Flight & Leap/Climb pass over them
      if (occ && occ.team !== fig.team && !ignoreEnemyPassThrough) continue;

      // Elevation climbing: grounded figures step max 1 level at +1 step cost; Flight, Leap/Climb & Giants ignore it
      const elevDiff = Math.abs(nextTile.elevation - curTile.elevation);
      if (!ignoreElevAndHindering && elevDiff > 1) continue;
      const stepCost = 1 + (!ignoreElevAndHindering && elevDiff > 0 ? 1 : 0);
      const newCost = cur.cost + stepCost;
      if (newCost > budget) continue;

      const nKey = coordKey(next);
      const prevBest = bestCost.get(nKey);
      if (prevBest !== undefined && prevBest <= newCost) continue;

      const nextPath = [...cur.path, next];
      bestCost.set(nKey, newCost);

      // Entering hindering terrain ends movement for standard walkers; Flight, Leap/Climb & Giants ignore it
      const entersHinderingStop = !ignoreElevAndHindering && nextTile.terrain === 'hindering';

      if (!occ && !isLava) {
        paths.set(nKey, nextPath);
      }

      if (!entersHinderingStop && newCost < budget) {
        queue.push({ pos: next, cost: newCost, path: nextPath, stopped: false });
      }
    }
  }

  return { paths, engagedPenalty: engaged, needsBreakAway: engaged, effectiveRange: budget };
}

// ---------------------------------------------------------------------------
// Target Queries (Close + Giant Reach, Ranged, Perplex, Outwit)
// ---------------------------------------------------------------------------

export function getValidCloseTargets(
  state: GameState,
  fig: FigureState,
  opts?: { ignoreGiantReach?: boolean },
): FigureState[] {
  if (fig.ko) return [];
  const giantReach = !opts?.ignoreGiantReach && isGiant(fig);
  if (!giantReach) {
    return state.figures.filter(
      (other) => !other.ko && other.team !== fig.team && areAdjacentOnBoard(state, fig.pos, other.pos),
    );
  }
  // Giant Reach: 2 — strike adjacent foes OR enemies within 2 squares with clear LoS (seeing over non-Giants)
  const ignoreNonGiants = new Set<string>(
    state.figures.filter((f) => f.instanceId === fig.instanceId || !isGiant(f)).map((f) => f.instanceId),
  );
  return state.figures.filter((other) => {
    if (other.ko || other.team === fig.team) return false;
    if (areAdjacentOnBoard(state, fig.pos, other.pos)) return true;
    const dist = gridDistance(fig.pos, other.pos);
    if (dist < 1 || dist > 2) return false;
    return checkLineOfSight(state, fig.pos, other.pos, ignoreNonGiants).clear;
  });
}

export function getValidRangedTargets(state: GameState, fig: FigureState): Array<{ target: FigureState; los: LoSResult }> {
  if (fig.ko) return [];
  const bp = getBlueprint(fig);
  if (bp.range <= 0) return [];
  // Classic Hero-Tabletop: cannot make a ranged attack while adjacent to an opposing character!
  if (isAdjacentToEnemy(state, fig)) return [];

  const results: Array<{ target: FigureState; los: LoSResult }> = [];

  for (const other of state.figures) {
    if (other.ko || other.team === fig.team) continue;
    const los = evaluateTargetLoS(state, fig, other, 'ranged');
    if (los.clear) {
      results.push({ target: other, los });
    }
  }
  return results;
}

export function getValidSupportTargets(state: GameState, fig: FigureState, enemiesOnly: boolean): FigureState[] {
  if (fig.ko) return [];
  return state.figures.filter((other) => {
    if (other.ko) return false;
    if (enemiesOnly && other.team === fig.team) return false;
    if (other.instanceId === fig.instanceId) return !enemiesOnly;
    return evaluateTargetLoS(state, fig, other, 'support').clear;
  });
}

export type ComboTileTier = 'clear' | 'hindered' | 'move';

export interface ComboTilePreview {
  coord: GridCoord;
  tier: ComboTileTier;
  targets: Array<{ target: FigureState; los: LoSResult }>;
}

/**
 * Evaluates which opposing figures will be attackable after moving `fig` to `dest`
 * as part of a Charge (Close / Giant Reach / Quake) or Running Shot (Ranged / Energy Explosion).
 */
export function getComboTargetsFromPos(
  state: GameState,
  fig: FigureState,
  dest: GridCoord,
  comboKind: 'charge' | 'running_shot',
): Array<{ target: FigureState; los: LoSResult }> {
  if (fig.ko) return [];
  const results: Array<{ target: FigureState; los: LoSResult }> = [];

  if (comboKind === 'charge') {
    const giantReach = isGiant(fig);
    for (const other of state.figures) {
      if (other.ko || other.team === fig.team) continue;
      if (areAdjacentOnBoard(state, dest, other.pos)) {
        results.push({ target: other, los: { clear: true, hindered: false } });
        continue;
      }
      if (giantReach) {
        const dist = gridDistance(dest, other.pos);
        if (dist >= 1 && dist <= 2) {
          const los = checkLineOfSight(state, dest, other.pos, getLoSIgnoreFigureIds(state, fig, other));
          if (los.clear) {
            results.push({ target: other, los });
          }
        }
      }
    }
    return results;
  }

  // Running Shot: must have ranged attack and cannot land adjacent (same elevation) to any enemy!
  const bp = getBlueprint(fig);
  if (bp.range <= 0) return [];
  const lockedInMelee = state.figures.some(
    (other) => !other.ko && other.team !== fig.team && areAdjacentOnBoard(state, dest, other.pos),
  );
  if (lockedInMelee) return [];

  for (const other of state.figures) {
    if (other.ko || other.team === fig.team) continue;
    const dist = gridDistance(dest, other.pos);
    if (dist === 0 || dist > bp.range) continue;
    const targetTile = state.tiles[other.pos.y]?.[other.pos.x];
    if (!targetTile) continue;
    if (targetTile.terrain === 'hindering' && hasActivePower(state, other, 'stealth')) continue;
    const los = checkLineOfSight(state, dest, other.pos, getLoSIgnoreFigureIds(state, fig, other));
    if (los.clear) {
      results.push({ target: other, los });
    }
  }
  return results;
}

/**
 * Classifies every reachable Charge or Running Shot landing square by whether an enemy
 * will be attackable from that square (`clear`, `hindered`, or `move`-only).
 */
export function classifyComboReachableTiles(
  state: GameState,
  fig: FigureState,
  reachablePaths: Map<string, GridCoord[]>,
  comboKind: 'charge' | 'running_shot',
): Map<string, ComboTilePreview> {
  const out = new Map<string, ComboTilePreview>();
  for (const [key, path] of reachablePaths.entries()) {
    const dest = path[path.length - 1];
    const targets = getComboTargetsFromPos(state, fig, dest, comboKind);
    let tier: ComboTileTier = 'move';
    if (targets.some((t) => !t.los.hindered)) tier = 'clear';
    else if (targets.length > 0) tier = 'hindered';
    out.set(key, { coord: dest, tier, targets });
  }
  return out;
}

export function getOutwittablePowers(state: GameState, target: FigureState): PowerId[] {
  // Power Cosmic: Colossal Cosmic Entities cannot have their powers countered by Outwit!
  if (isCosmicEntity(target)) return [];
  const click = getCurrentClick(target);
  if (!click) return [];
  const order: Array<PowerId | undefined> = [
    click.defensePower,
    click.attackPower,
    click.damagePower,
    click.speedPower,
  ];
  const out: PowerId[] = [];
  for (const pid of order) {
    if (pid && !isPowerOutwitted(state, target, pid) && !out.includes(pid)) {
      out.push(pid);
    }
  }
  return out;
}

export function getFirstOutwittablePower(state: GameState, target: FigureState): PowerId | null {
  return getOutwittablePowers(state, target)[0] ?? null;
}

export function getValidOutwitTargets(state: GameState, fig: FigureState): FigureState[] {
  return getValidSupportTargets(state, fig, true).filter((t) => getFirstOutwittablePower(state, t) !== null);
}

// ---------------------------------------------------------------------------
// Damage, Knockback, Pushing & Action Token Resolution
// ---------------------------------------------------------------------------

function checkWinner(state: GameState): void {
  const heroesAlive = state.figures.some((f) => f.team === 'heroes' && !f.ko);
  const villainsAlive = state.figures.some((f) => f.team === 'villains' && !f.ko);
  if (!heroesAlive && villainsAlive) state.winner = 'villains';
  else if (!villainsAlive && heroesAlive) state.winner = 'heroes';
}

export function applyDamageClicks(state: GameState, target: FigureState, clicks: number): { clicksDealt: number; ko: boolean } {
  if (target.ko || clicks <= 0) return { clicksDealt: 0, ko: false };
  const bp = getBlueprint(target);
  const before = target.clickIndex;
  target.clickIndex = Math.min(bp.dial.length, target.clickIndex + clicks);
  const dealt = target.clickIndex - before;
  if (target.clickIndex >= bp.dial.length) {
    target.ko = true;
    if (target.team === state.activeTeam) {
      const remainingSurvivors = state.figures.filter(
        (f) => !f.ko && f.team === state.activeTeam && !f.actedThisTurn,
      ).length;
      state.actionsRemaining = Math.min(state.actionsRemaining, remainingSurvivors);
    }
    checkWinner(state);
    return { clicksDealt: dealt, ko: true };
  }
  return { clicksDealt: dealt, ko: false };
}

function applyActionCostAndPush(state: GameState, actor: FigureState, events: CombatEvent[]): void {
  actor.actedThisTurn = true;
  state.actionsRemaining = Math.max(0, state.actionsRemaining - 1);

  // Power Cosmic / Colossal Stamina: 300pt Cosmic Entities never take pushing damage and never lock out at 2 tokens!
  if (isCosmicEntity(actor)) {
    actor.actionTokens = 1;
    return;
  }

  actor.actionTokens = Math.min(2, actor.actionTokens + 1);

  // Tabletop Pushing Damage: 2nd action token deals 1 click UNLESS character has Indomitable!
  if (actor.actionTokens === 2 && !actor.ko) {
    if (isIndomitable(actor)) {
      const indomEvent: CombatEvent = {
        type: 'push_damage',
        actorId: actor.instanceId,
        targetId: actor.instanceId,
        clicksDealt: 0,
        indomitableProtected: true,
        koTargets: [],
        summary: `${actor.name} pushed to 2 tokens — INDOMITABLE (0 pushing damage)!`,
      };
      events.push(indomEvent);
      state.log.unshift(indomEvent.summary);
      return;
    }

    const res = applyDamageClicks(state, actor, 1);
    const pushEvent: CombatEvent = {
      type: 'push_damage',
      actorId: actor.instanceId,
      targetId: actor.instanceId,
      clicksDealt: res.clicksDealt,
      koTargets: res.ko ? [actor.instanceId] : [],
      summary: res.ko
        ? `${actor.name} PUSHED to 2 tokens and collapsed (KO)!`
        : `${actor.name} PUSHED (2nd token) — took 1 click of pushing damage!`,
    };
    events.push(pushEvent);
    state.log.unshift(pushEvent.summary);
  }
}

function computeKnockback(
  state: GameState,
  attacker: FigureState,
  defender: FigureState,
  distance: number,
): { to: GridCoord; wallSlam: boolean; fallDamage: boolean } {
  const stepX = Math.sign(defender.pos.x - attacker.pos.x);
  const stepY = Math.sign(defender.pos.y - attacker.pos.y);
  let cur = { ...defender.pos };
  let wallSlam = false;
  let fallDamage = false;

  for (let i = 0; i < distance; i++) {
    const next = { x: cur.x + stepX, y: cur.y + stepY };
    if (!inBounds(state, next)) {
      wallSlam = true;
      break;
    }
    const curTile = state.tiles[cur.y][cur.x];
    const nextTile = state.tiles[next.y][next.x];
    if (nextTile.terrain === 'blocking' || nextTile.terrain === 'lava' || nextTile.elevation > curTile.elevation) {
      wallSlam = true;
      break;
    }
    const occ = getFigureAt(state, next);
    if (occ && occ.instanceId !== defender.instanceId) {
      wallSlam = true;
      break;
    }
    if (curTile.elevation > nextTile.elevation) {
      fallDamage = true;
    }
    cur = next;
  }

  defender.pos = cur;
  return { to: cur, wallSlam, fallDamage };
}

function defaultRng(): number {
  return Math.random();
}

function rollD6(rng: () => number): number {
  return Math.floor(rng() * 6) + 1;
}

export function faceToward(from: GridCoord, to: GridCoord): number {
  return Math.atan2(to.x - from.x, to.y - from.y);
}

// ---------------------------------------------------------------------------
// Core Action Executors
// ---------------------------------------------------------------------------

export function resolveMove(
  state: GameState,
  actorId: string,
  destination: GridCoord,
  opts?: { maxSteps?: number; isFree?: boolean; skipPushForCombo?: boolean; rng?: () => number },
): CombatEvent[] {
  const actor = getFigure(state, actorId);
  if (!actor || actor.ko) return [];
  const reachable = getReachableTiles(state, actor, { maxSteps: opts?.maxSteps });
  const path = reachable.paths.get(coordKey(destination));
  if (!path || path.length < 2) return [];

  const rng = opts?.rng ?? defaultRng;
  const mustBreakAway = needsBreakAway(state, actor);
  let breakAwayRoll: number | undefined;

  if (mustBreakAway) {
    breakAwayRoll = rollD6(rng);
    if (breakAwayRoll < 4) {
      // Failed Break Away (1–3): stays in place, still spends the action token (and cancels Charge/Running Shot)!
      const failEvent: CombatEvent = {
        type: 'move',
        actorId: actor.instanceId,
        path: [{ ...actor.pos }],
        breakAwayRoll,
        breakAwayFailed: true,
        summary: `${actor.name} rolled ${breakAwayRoll} to Break Away — FAILED (stayed engaged)!`,
      };
      const events: CombatEvent[] = [failEvent];
      state.log.unshift(failEvent.summary);
      if (!opts?.isFree) {
        applyActionCostAndPush(state, actor, events);
      }
      return events;
    }
  }

  const prev = path[path.length - 2];
  let finalDest: GridCoord = { ...destination };
  let warpedTo: GridCoord | undefined;

  // Paired Teleporter / Warp Pad trigger: ending a move on pad A immediately warps to unoccupied pad B (and vice versa!)
  const mapDef = getMapDefinition(state.mapId);
  if (mapDef.teleporters && mapDef.teleporters.length > 0) {
    for (const pair of mapDef.teleporters) {
      let partner: [number, number] | null = null;
      if (finalDest.x === pair.a[0] && finalDest.y === pair.a[1]) partner = pair.b;
      else if (finalDest.x === pair.b[0] && finalDest.y === pair.b[1]) partner = pair.a;
      if (partner) {
        const destCoord: GridCoord = { x: partner[0], y: partner[1] };
        const occ = getFigureAt(state, destCoord);
        if (!occ || occ.instanceId === actor.instanceId) {
          finalDest = destCoord;
          warpedTo = destCoord;
        }
        break;
      }
    }
  }

  actor.pos = { ...finalDest };
  actor.facing = faceToward(prev, destination);

  const isTeleport = hasActivePower(state, actor, 'phasing') || Boolean(warpedTo);
  const isLeap = !warpedTo && hasActivePower(state, actor, 'leap_climb');
  const isFlight = !isTeleport && !isLeap && hasFlight(actor);

  const verb = warpedTo ? 'warped via Teleporter to' : isTeleport ? 'phased to' : isLeap ? 'leapt to' : isFlight ? 'flew to' : 'moved to';
  const baTag = breakAwayRoll !== undefined ? ` (Break Away ${breakAwayRoll}!)` : '';
  const finalPath = warpedTo ? [...path, { ...warpedTo }] : path;
  const moveEvent: CombatEvent = {
    type: 'move',
    actorId: actor.instanceId,
    path: finalPath,
    isTeleport,
    isLeap,
    isFlight,
    warpedTo,
    breakAwayRoll,
    breakAwayFailed: false,
    summary: `${actor.name} ${verb} (${finalDest.x + 1}, ${finalDest.y + 1})${baTag}.`,
  };
  const events: CombatEvent[] = [moveEvent];
  state.log.unshift(moveEvent.summary);

  if (!opts?.isFree && !opts?.skipPushForCombo) {
    applyActionCostAndPush(state, actor, events);
  }
  return events;
}

export function finishComboWithoutAttack(state: GameState, actorId: string): CombatEvent[] {
  const actor = getFigure(state, actorId);
  if (!actor || actor.ko) return [];
  const events: CombatEvent[] = [];
  applyActionCostAndPush(state, actor, events);
  return events;
}

export function resolveAttack(
  state: GameState,
  attackerId: string,
  targetIdOrIds: string | string[],
  opts: {
    isRanged: boolean;
    isFree?: boolean;
    fromComboAction?: boolean;
    useBlades?: boolean;
    useEnergyExplosion?: boolean;
    expertSplit?: ExpertSplit;
    rng?: () => number;
  },
): CombatEvent[] {
  const rng = opts.rng ?? defaultRng;
  const attacker = getFigure(state, attackerId);
  if (!attacker || attacker.ko) return [];

  const maxTargets = opts.isRanged ? getMaxTargets(attacker) : 1;
  const requestedIds = Array.isArray(targetIdOrIds) ? targetIdOrIds : [targetIdOrIds];
  const uniqueDefenders: FigureState[] = [];
  const seenDef = new Set<string>();
  for (const tid of requestedIds) {
    if (seenDef.has(tid) || uniqueDefenders.length >= maxTargets) continue;
    const f = getFigure(state, tid);
    if (!f || f.ko || f.team === attacker.team) continue;
    if (opts.isRanged && !evaluateTargetLoS(state, attacker, f, 'ranged').clear) continue;
    seenDef.add(tid);
    uniqueDefenders.push(f);
  }
  if (uniqueDefenders.length === 0) return [];

  const primaryDefender = uniqueDefenders[0];
  attacker.facing = faceToward(attacker.pos, primaryDefender.pos);

  const aStats = getEffectiveStats(state, attacker);
  const aTile = state.tiles[attacker.pos.y][attacker.pos.x];

  const usingBlades = !opts.isRanged && Boolean(opts.useBlades) && hasActivePower(state, attacker, 'blades');
  const usingEE = opts.isRanged && Boolean(opts.useEnergyExplosion) && hasActivePower(state, attacker, 'energy_explosion');
  const split: ExpertSplit = opts.expertSplit ?? 'balanced';

  let baseAttackMod = 0;
  let baseDamageBonus = 0;

  if (opts.isRanged) {
    // Ranged Combat Expert applies to standard ranged blasts (not Energy Explosion)
    if (!usingEE && hasActivePower(state, attacker, 'ranged_expert')) {
      if (split === 'atk') baseAttackMod += 2;
      else if (split === 'dmg') baseDamageBonus += 2;
      else {
        baseAttackMod += 1;
        baseDamageBonus += 1;
      }
    }
  } else {
    if (hasActivePower(state, attacker, 'close_expert')) {
      if (split === 'atk') baseAttackMod += 2;
      else if (split === 'dmg') baseDamageBonus += 2;
      else {
        baseAttackMod += 1;
        baseDamageBonus += 1;
      }
    }
    if (!usingBlades && hasActivePower(state, attacker, 'super_strength')) {
      baseDamageBonus += 1;
    }
  }

  const d1 = rollD6(rng);
  const d2 = rollD6(rng);
  const isCritHit = d1 === 6 && d2 === 6;
  const isCritMiss = d1 === 1 && d2 === 1;
  const isDoubles = d1 === d2;

  const koTargets: string[] = [];
  const splashHits: Array<{ targetId: string; damage: number; ko: boolean }> = [];
  let bladesRoll: number | undefined;
  const penetrating =
    !usingEE &&
    ((opts.isRanged && hasActivePower(state, attacker, 'psychic_blast')) ||
      (!opts.isRanged && hasActivePower(state, attacker, 'exploit_weakness')));

  interface EvalTarget {
    defender: FigureState;
    attackTotal: number;
    defenseTotal: number;
    hit: boolean;
    evadedBy?: PowerId;
    impactPos: GridCoord;
  }

  const evaluated: EvalTarget[] = uniqueDefenders.map((def) => {
    const dStats = getEffectiveStats(state, def);
    const dTile = state.tiles[def.pos.y][def.pos.x];
    const los = opts.isRanged
      ? checkLineOfSight(state, attacker.pos, def.pos, getLoSIgnoreFigureIds(state, attacker, def))
      : { clear: true, hindered: false };

    let atkMod = baseAttackMod;
    let defMod = 0;
    if (aTile.elevation > dTile.elevation) atkMod += 1;
    if (opts.isRanged) {
      if (los.hindered) defMod += 1;
      if (hasActivePower(state, def, 'energy_shield')) defMod += 2;
    } else {
      if (hasActivePower(state, def, 'combat_reflexes')) defMod += 2;
    }

    const attackTotal = d1 + d2 + aStats.attack + atkMod;
    const defenseTotal = dStats.defense + defMod;
    let hit = !isCritMiss && (isCritHit || attackTotal >= defenseTotal);
    let evadedBy: PowerId | undefined;
    if (hit && !isCritHit && hasActivePower(state, def, 'super_senses')) {
      const ssRoll = rollD6(rng);
      if (ssRoll >= 5) {
        hit = false;
        evadedBy = 'super_senses';
      }
    }
    return { defender: def, attackTotal, defenseTotal, hit, evadedBy, impactPos: { ...def.pos } };
  });

  const hitTargets = evaluated.filter((e) => e.hit);
  const targetResults: MultiTargetHit[] = [];

  if (isCritMiss) {
    const missRes = applyDamageClicks(state, attacker, 1);
    if (missRes.ko) koTargets.push(attacker.instanceId);
    for (const ev of evaluated) {
      targetResults.push({
        targetId: ev.defender.instanceId,
        attackTotal: ev.attackTotal,
        defenseTotal: ev.defenseTotal,
        hit: false,
        rawDamage: 0,
        finalDamage: 0,
        clicksDealt: 0,
        ko: false,
      });
    }
  } else {
    // Compute damage allocation per hit target
    const rawPerHit = new Map<string, number>();
    if (hitTargets.length > 0) {
      if (usingEE) {
        // Authentic Energy Explosion: 2 energy damage to each hit target (+1 on Crit Hit)
        const eeDmg = 2 + (isCritHit ? 1 : 0);
        for (const h of hitTargets) rawPerHit.set(h.defender.instanceId, eeDmg);
      } else if (usingBlades) {
        bladesRoll = rollD6(rng);
        const bDmg = Math.max(1, bladesRoll) + (isCritHit ? 1 : 0);
        rawPerHit.set(hitTargets[0].defender.instanceId, bDmg);
      } else {
        const totalPool = aStats.damage + baseDamageBonus + (isCritHit ? 1 : 0);
        if (hitTargets.length === 1) {
          rawPerHit.set(hitTargets[0].defender.instanceId, totalPool);
        } else {
          // Authentic Multi-Target Damage Split across all hit targets
          const baseShare = Math.floor(totalPool / hitTargets.length);
          let rem = totalPool % hitTargets.length;
          for (const h of hitTargets) {
            const share = baseShare + (rem > 0 ? 1 : 0);
            if (rem > 0) rem--;
            rawPerHit.set(h.defender.instanceId, share);
          }
        }
      }
    }

    const eeImpactSquares: GridCoord[] = [];
    const directHitIds = new Set<string>(hitTargets.map((h) => h.defender.instanceId));

    for (const ev of evaluated) {
      if (!ev.hit) {
        targetResults.push({
          targetId: ev.defender.instanceId,
          attackTotal: ev.attackTotal,
          defenseTotal: ev.defenseTotal,
          hit: false,
          evadedBy: ev.evadedBy,
          rawDamage: 0,
          finalDamage: 0,
          clicksDealt: 0,
          ko: false,
        });
        continue;
      }

      const rawDamage = rawPerHit.get(ev.defender.instanceId) ?? 0;
      let imperviousRoll: number | undefined;
      let reduced = rawDamage;
      if (!penetrating && rawDamage > 0) {
        if (hasActivePower(state, ev.defender, 'impervious')) {
          imperviousRoll = rollD6(rng);
          reduced = imperviousRoll >= 5 ? 0 : Math.max(0, rawDamage - 2);
        } else if (hasActivePower(state, ev.defender, 'invulnerability')) {
          reduced = Math.max(0, rawDamage - 2);
        } else if (hasActivePower(state, ev.defender, 'toughness')) {
          reduced = Math.max(0, rawDamage - 1);
        }
      }

      let finalDamage = reduced;
      const dmgRes = applyDamageClicks(state, ev.defender, finalDamage);
      let clicksDealt = dmgRes.clicksDealt;
      if (dmgRes.ko && !koTargets.includes(ev.defender.instanceId)) {
        koTargets.push(ev.defender.instanceId);
      }

      if (usingEE) {
        eeImpactSquares.push(ev.impactPos);
      }

      let knockbackTo: GridCoord | undefined;
      let knockbackWallSlam = false;
      let knockbackFall = false;

      const triggersKb =
        !ev.defender.ko &&
        !hasActivePower(state, ev.defender, 'combat_reflexes') &&
        ((!opts.isRanged && hasActivePower(state, attacker, 'super_strength')) || isDoubles);

      if (triggersKb) {
        const kbDist = !opts.isRanged && hasActivePower(state, attacker, 'super_strength') ? 2 : 1;
        const kb = computeKnockback(state, attacker, ev.defender, kbDist);
        knockbackTo = kb.to;
        knockbackWallSlam = kb.wallSlam;
        knockbackFall = kb.fallDamage;
        const bonusKbDmg = (kb.wallSlam ? 1 : 0) + (kb.fallDamage ? 1 : 0);
        if (bonusKbDmg > 0) {
          const kbDmgRes = applyDamageClicks(state, ev.defender, bonusKbDmg);
          clicksDealt += kbDmgRes.clicksDealt;
          finalDamage += bonusKbDmg;
          if (kbDmgRes.ko && !koTargets.includes(ev.defender.instanceId)) {
            koTargets.push(ev.defender.instanceId);
          }
        }
      }

      targetResults.push({
        targetId: ev.defender.instanceId,
        attackTotal: ev.attackTotal,
        defenseTotal: ev.defenseTotal,
        hit: true,
        imperviousRoll,
        rawDamage,
        finalDamage,
        clicksDealt,
        knockbackTo,
        knockbackWallSlam,
        knockbackFall,
        ko: ev.defender.ko,
      });
    }

    // Authentic Energy Explosion splash: 2 damage to every other opposing character adjacent to any hit impact square (at most once each)
    if (usingEE && eeImpactSquares.length > 0) {
      const splashed = new Set<string>();
      for (const impactPos of eeImpactSquares) {
        const adjacentEnemies = state.figures.filter(
          (other) =>
            !other.ko &&
            other.team !== attacker.team &&
            !directHitIds.has(other.instanceId) &&
            !splashed.has(other.instanceId) &&
            areAdjacentOnBoard(state, impactPos, other.pos),
        );
        for (const adj of adjacentEnemies) {
          splashed.add(adj.instanceId);
          let splashDmg = 2;
          if (hasActivePower(state, adj, 'impervious')) {
            splashDmg = rollD6(rng) >= 5 ? 0 : Math.max(0, splashDmg - 2);
          } else if (hasActivePower(state, adj, 'invulnerability')) {
            splashDmg = Math.max(0, splashDmg - 2);
          } else if (hasActivePower(state, adj, 'toughness')) {
            splashDmg = Math.max(0, splashDmg - 1);
          }
          const sRes = applyDamageClicks(state, adj, splashDmg);
          splashHits.push({ targetId: adj.instanceId, damage: sRes.clicksDealt, ko: sRes.ko });
          if (sRes.ko && !koTargets.includes(adj.instanceId)) {
            koTargets.push(adj.instanceId);
          }
        }
      }
    }
  }

  const primaryRes = targetResults[0];
  let summary: string;
  if (isCritMiss) {
    summary = `${attacker.name} rolled CRIT MISS (1+1) vs ${primaryDefender.name} — took 1 click recoil!`;
  } else if (targetResults.length > 1) {
    const critTag = isCritHit ? 'CRIT HIT! ' : '';
    const modeTag = usingEE ? 'ENERGY EXPLOSION' : 'MULTI-BLAST';
    const parts = targetResults.map((tr) => {
      const f = getFigure(state, tr.targetId);
      const nm = f?.name ?? tr.targetId;
      if (tr.evadedBy) return `${nm} evaded`;
      if (!tr.hit) return `${nm} missed`;
      return `${nm} -${tr.clicksDealt}${tr.ko ? ' KO!' : ''}`;
    });
    summary = `${critTag}${attacker.name} ${modeTag} (${d1}+${d2} → ${primaryRes.attackTotal}): ${parts.join(' & ')}`;
  } else if (primaryRes.evadedBy) {
    summary = `${primaryDefender.name} evaded ${attacker.name}'s attack with ${POWERS[primaryRes.evadedBy].name}!`;
  } else if (!primaryRes.hit) {
    summary = `${attacker.name} rolled ${d1}+${d2} (${primaryRes.attackTotal} vs ${primaryRes.defenseTotal} DEF) — MISSED ${primaryDefender.name}.`;
  } else {
    const critTag = isCritHit ? 'CRIT HIT! ' : '';
    const modeTag = usingEE ? ' [Energy Exp]' : usingBlades ? ` [Blades ${bladesRoll}]` : '';
    const penTag = penetrating ? ' [Penetrating]' : '';
    const kbTag = primaryRes.knockbackWallSlam
      ? ' + Wall Slam!'
      : primaryRes.knockbackFall
      ? ' + Rooftop Fall!'
      : '';
    const koTag = koTargets.includes(primaryDefender.instanceId) ? ' — KO!' : '';
    summary = `${critTag}${attacker.name} hit ${primaryDefender.name} (${d1}+${d2} → ${primaryRes.attackTotal} vs ${primaryRes.defenseTotal}) for ${primaryRes.clicksDealt} click${primaryRes.clicksDealt === 1 ? '' : 's'}${modeTag}${penTag}${kbTag}${koTag}`;
  }

  const attackEvent: CombatEvent = {
    type: 'attack',
    actorId: attacker.instanceId,
    targetId: primaryDefender.instanceId,
    isRanged: opts.isRanged,
    useBlades: usingBlades || undefined,
    useEnergyExplosion: usingEE || undefined,
    expertSplit: split,
    dice: [d1, d2],
    isCritHit,
    isCritMiss,
    hit: primaryRes.hit,
    evadedBy: primaryRes.evadedBy,
    bladesRoll,
    imperviousRoll: primaryRes.imperviousRoll,
    attackTotal: primaryRes.attackTotal,
    defenseTotal: primaryRes.defenseTotal,
    rawDamage: primaryRes.rawDamage,
    finalDamage: primaryRes.finalDamage,
    clicksDealt: primaryRes.clicksDealt,
    penetrating,
    knockbackTo: primaryRes.knockbackTo,
    knockbackWallSlam: primaryRes.knockbackWallSlam,
    knockbackFall: primaryRes.knockbackFall,
    multiTargetHits: targetResults.length > 1 ? targetResults : undefined,
    splashHits: splashHits.length > 0 ? splashHits : undefined,
    koTargets,
    summary,
  };

  const events: CombatEvent[] = [attackEvent];
  state.log.unshift(summary);

  if (!opts.isFree || opts.fromComboAction) {
    applyActionCostAndPush(state, attacker, events);
  }
  return events;
}

export function resolveQuake(
  state: GameState,
  actorId: string,
  rng: () => number = defaultRng,
  opts?: { isFree?: boolean; fromComboAction?: boolean },
): CombatEvent[] {
  const actor = getFigure(state, actorId);
  if (!actor || actor.ko || !hasActivePower(state, actor, 'quake')) return [];

  const targets = getValidCloseTargets(state, actor, { ignoreGiantReach: true });
  if (targets.length === 0) return [];

  const aStats = getEffectiveStats(state, actor);
  const d1 = rollD6(rng);
  const d2 = rollD6(rng);
  const isCritHit = d1 === 6 && d2 === 6;
  const isCritMiss = d1 === 1 && d2 === 1;
  const attackTotal = d1 + d2 + aStats.attack;
  const splashHits: Array<{ targetId: string; damage: number; ko: boolean }> = [];
  const koTargets: string[] = [];

  if (isCritMiss) {
    const missRes = applyDamageClicks(state, actor, 1);
    if (missRes.ko) koTargets.push(actor.instanceId);
  } else {
    for (const target of targets) {
      const dStats = getEffectiveStats(state, target);
      const defTotal = dStats.defense + (hasActivePower(state, target, 'combat_reflexes') ? 2 : 0);
      let hit = isCritHit || attackTotal >= defTotal;
      if (hit && !isCritHit && hasActivePower(state, target, 'super_senses') && rollD6(rng) >= 5) {
        hit = false;
      }
      if (!hit) continue;

      let dmg = 2 + (isCritHit ? 1 : 0);
      if (hasActivePower(state, target, 'impervious')) {
        dmg = rollD6(rng) >= 5 ? 0 : Math.max(0, dmg - 2);
      } else if (hasActivePower(state, target, 'invulnerability')) {
        dmg = Math.max(0, dmg - 2);
      } else if (hasActivePower(state, target, 'toughness')) {
        dmg = Math.max(0, dmg - 1);
      }
      const res = applyDamageClicks(state, target, dmg);
      let totalDealt = res.clicksDealt;

      if (!target.ko && !hasActivePower(state, target, 'combat_reflexes')) {
        const kb = computeKnockback(state, actor, target, 2);
        const kbBonus = (kb.wallSlam ? 1 : 0) + (kb.fallDamage ? 1 : 0);
        if (kbBonus > 0) {
          const kbRes = applyDamageClicks(state, target, kbBonus);
          totalDealt += kbRes.clicksDealt;
        }
      }
      splashHits.push({ targetId: target.instanceId, damage: totalDealt, ko: target.ko });
      if (target.ko) koTargets.push(target.instanceId);
    }
  }

  const summary = isCritMiss
    ? `${actor.name} rolled CRIT MISS (1+1) on QUAKE — took 1 click recoil!`
    : `${isCritHit ? 'CRIT! ' : ''}${actor.name} unleashed QUAKE (${d1}+${d2} → ${attackTotal}), blasting ${splashHits.length}/${targets.length} adjacent foes!`;
  const evt: CombatEvent = {
    type: 'quake',
    actorId: actor.instanceId,
    dice: [d1, d2],
    isCritHit,
    isCritMiss,
    attackTotal,
    splashHits,
    koTargets,
    summary,
  };
  const events: CombatEvent[] = [evt];
  state.log.unshift(summary);
  if (!opts?.isFree || opts?.fromComboAction) {
    applyActionCostAndPush(state, actor, events);
  }
  return events;
}

export function resolvePoison(state: GameState, actorId: string): CombatEvent[] {
  const actor = getFigure(state, actorId);
  // Official Hero-Tabletop timing: Poison triggers before the character has moved/acted this turn
  if (!actor || actor.ko || actor.poisonUsedThisTurn || actor.actedThisTurn || !hasActivePower(state, actor, 'poison')) return [];
  const targets = getValidCloseTargets(state, actor, { ignoreGiantReach: true });
  if (targets.length === 0) return [];

  actor.poisonUsedThisTurn = true;
  const splashHits: Array<{ targetId: string; damage: number; ko: boolean }> = [];
  const koTargets: string[] = [];

  for (const t of targets) {
    const res = applyDamageClicks(state, t, 1);
    splashHits.push({ targetId: t.instanceId, damage: res.clicksDealt, ko: res.ko });
    if (res.ko) koTargets.push(t.instanceId);
  }

  const summary = `${actor.name} triggered POISON (Free) — 1 penetrating click to ${targets.length} adjacent foe${targets.length === 1 ? '' : 's'}!`;
  const evt: CombatEvent = {
    type: 'poison',
    actorId: actor.instanceId,
    splashHits,
    koTargets,
    penetrating: true,
    summary,
  };
  state.log.unshift(summary);
  return [evt];
}

export function resolvePerplex(
  state: GameState,
  actorId: string,
  targetId: string,
  stat: StatKey,
  delta: 1 | -1,
): CombatEvent[] {
  const actor = getFigure(state, actorId);
  const target = getFigure(state, targetId);
  if (!actor || !target || actor.ko || target.ko || actor.freePowerUsedThisTurn) return [];
  if (!hasActivePower(state, actor, 'perplex')) return [];
  const valid = getValidSupportTargets(state, actor, delta < 0);
  if (!valid.some((v) => v.instanceId === target.instanceId)) return [];

  actor.freePowerUsedThisTurn = true;
  state.modifiers.push({
    id: `ppx_${Date.now()}_${Math.random()}`,
    sourceId: actor.instanceId,
    targetId: target.instanceId,
    stat,
    delta,
    expiresOnTeamTurn: actor.team,
  });

  const sign = delta > 0 ? '+1' : '-1';
  const summary = `${actor.name} used PERPLEX (Free): ${target.name} gets ${sign} ${stat.toUpperCase()}!`;
  const evt: CombatEvent = {
    type: 'perplex',
    actorId: actor.instanceId,
    targetId: target.instanceId,
    summary,
  };
  state.log.unshift(summary);
  return [evt];
}

export function resolveOutwit(
  state: GameState,
  actorId: string,
  targetId: string,
  chosenPowerId?: PowerId,
): CombatEvent[] {
  const actor = getFigure(state, actorId);
  const target = getFigure(state, targetId);
  if (!actor || !target || actor.ko || target.ko || actor.freePowerUsedThisTurn) return [];
  if (!hasActivePower(state, actor, 'outwit')) return [];
  if (!getValidSupportTargets(state, actor, true).some((v) => v.instanceId === target.instanceId)) return [];

  const available = getOutwittablePowers(state, target);
  const powerToCancel = chosenPowerId
    ? available.includes(chosenPowerId)
      ? chosenPowerId
      : null
    : available[0] ?? null;
  if (!powerToCancel) return [];

  actor.freePowerUsedThisTurn = true;
  state.outwits.push({
    sourceId: actor.instanceId,
    targetId: target.instanceId,
    powerId: powerToCancel,
    expiresOnTeamTurn: actor.team,
  });

  const summary = `${actor.name} used OUTWIT (Free): cancelled ${target.name}'s ${POWERS[powerToCancel].name}!`;
  const evt: CombatEvent = {
    type: 'outwit',
    actorId: actor.instanceId,
    targetId: target.instanceId,
    outwittedPowerId: powerToCancel,
    summary,
  };
  state.log.unshift(summary);
  return [evt];
}

export function endTurn(state: GameState): CombatEvent[] {
  if (state.winner) return [];
  const events: CombatEvent[] = [];

  // Clear tokens from active team figures that did NOT act this turn!
  for (const fig of state.figures) {
    if (!fig.ko && fig.team === state.activeTeam) {
      if (!fig.actedThisTurn && fig.actionTokens > 0) {
        fig.actionTokens = 0;
        const clearEvt: CombatEvent = {
          type: 'clear_tokens',
          actorId: fig.instanceId,
          summary: `${fig.name} rested and cleared action tokens.`,
        };
        events.push(clearEvt);
        state.log.unshift(clearEvt.summary);
      }
      fig.actedThisTurn = false;
      fig.freePowerUsedThisTurn = false;
      fig.poisonUsedThisTurn = false;
    }
  }

  state.activeTeam = getEnemyTeam(state.activeTeam);
  if (state.activeTeam === 'heroes') {
    state.turnNumber += 1;
  }
  state.maxActionsPerTurn = state.teamMaxActions?.[state.activeTeam] ?? state.maxActionsPerTurn;
  state.actionsRemaining = getTeamTurnActionLimit(state, state.activeTeam);

  // Expire Perplex & Outwit buffs belonging to the team whose turn just started
  state.modifiers = state.modifiers.filter((m) => m.expiresOnTeamTurn !== state.activeTeam);
  state.outwits = state.outwits.filter((o) => o.expiresOnTeamTurn !== state.activeTeam);

  const label = state.activeTeam === 'heroes' ? 'Avengers' : 'Masters of Doom';
  state.log.unshift(
    `--- Turn ${state.turnNumber}: ${label}'s Turn (${state.actionsRemaining} action${state.actionsRemaining === 1 ? '' : 's'}) ---`,
  );
  return events;
}
