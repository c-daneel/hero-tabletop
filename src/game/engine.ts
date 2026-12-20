import { createArenaTiles, DEFAULT_MAP_ID, getMapDefinition, getTeamSpawnPositions } from './map';
import { POWERS } from './powers';
import { HERO_SQUAD_IDS, ROSTER, VILLAIN_SQUAD_IDS } from './roster';
import {
  clampTeamPoints,
  DEFAULT_TEAM_POINTS,
  type CharacterBlueprint,
  type CombatEvent,
  type DialClick,
  type FigureState,
  type GameMode,
  type GameState,
  type GridCoord,
  type MapId,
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
    getValidCloseTargets(state, fig).length > 0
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

  const fromTile = state.tiles[fromPos.y][fromPos.x];
  const toTile = state.tiles[toPos.y][toPos.x];
  const sameLowElevation = fromTile.elevation === 0 && toTile.elevation === 0;
  const maxElev = Math.max(fromTile.elevation, toTile.elevation);

  let hindered = toTile.terrain === 'hindering';

  const dx = toPos.x - fromPos.x;
  const dy = toPos.y - fromPos.y;
  const steps = Math.max(Math.abs(dx), Math.abs(dy)) * 8;
  const visited = new Set<string>();

  const getTileBlockReason = (tx: number, ty: number): string | null => {
    const tile = state.tiles[ty]?.[tx];
    if (!tile) return null;
    if (tile.terrain === 'blocking') return 'Blocked by terrain';
    if (sameLowElevation && tile.elevation > 0) return 'Blocked by elevated rooftop';
    // Official Hero-Tabletop elevated-rim rule: firing between different elevations cannot cross another elevated tile!
    if (fromTile.elevation !== toTile.elevation && tile.elevation >= maxElev) {
      return 'Blocked by elevated rooftop rim';
    }
    const occ = getFigureAt(state, { x: tx, y: ty });
    if (occ && !ignoreFigureIds.has(occ.instanceId) && tile.elevation >= maxElev) {
      return `Blocked by ${occ.name}`;
    }
    return null;
  };

  for (let i = 1; i < steps; i++) {
    const t = i / steps;
    const fx = fromPos.x + dx * t;
    const fy = fromPos.y + dy * t;

    // Exact grid vertex (diagonal corner): official Hero-Tabletop LoS is only blocked if BOTH flanking squares block
    const nearHalfX = Math.abs(fx - Math.floor(fx) - 0.5) < 1e-6;
    const nearHalfY = Math.abs(fy - Math.floor(fy) - 0.5) < 1e-6;
    if (nearHalfX && nearHalfY) {
      const x0 = Math.floor(fx);
      const x1 = Math.ceil(fx);
      const y0 = Math.floor(fy);
      const y1 = Math.ceil(fy);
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
      continue;
    }

    const sx = Math.round(fx);
    const sy = Math.round(fy);
    if ((sx === fromPos.x && sy === fromPos.y) || (sx === toPos.x && sy === toPos.y)) {
      continue;
    }
    const key = `${sx},${sy}`;
    if (visited.has(key)) continue;
    visited.add(key);

    const tile = state.tiles[sy]?.[sx];
    if (!tile) continue;

    const reason = getTileBlockReason(sx, sy);
    if (reason) {
      return { clear: false, hindered, blockedReason: reason };
    }
    if (tile.terrain === 'hindering' && tile.elevation >= Math.min(fromTile.elevation, toTile.elevation)) {
      hindered = true;
    }
  }

  return { clear: true, hindered };
}

// ---------------------------------------------------------------------------
// Movement & Pathfinding (8-way Hero-Tabletop Grid + Powers)
// ---------------------------------------------------------------------------

export interface ReachableMap {
  paths: Map<string, GridCoord[]>;
  engagedPenalty: boolean;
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
  const engaged = !canPhase && !canLeap && isAdjacentToEnemy(state, fig);

  let budget = opts?.maxSteps ?? stats.speed;
  if (engaged && opts?.maxSteps === undefined) {
    // Break-away pressure slows normal grounded figures to half speed (min 2)
    budget = Math.max(2, Math.ceil(budget / 2));
  }

  const paths = new Map<string, GridCoord[]>();

  // Phasing / Teleport: ignore terrain & figures!
  if (canPhase) {
    for (let y = 0; y < state.height; y++) {
      for (let x = 0; x < state.width; x++) {
        const c = { x, y };
        const dist = gridDistance(fig.pos, c);
        if (dist === 0 || dist > budget) continue;
        if (state.tiles[y][x].terrain === 'blocking') continue;
        if (getFigureAt(state, c)) continue;
        paths.set(coordKey(c), [{ ...fig.pos }, c]);
      }
    }
    return { paths, engagedPenalty: false, effectiveRange: budget };
  }

  // Dijkstra / BFS supporting hindering stop & elevation climb cost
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

      const occ = getFigureAt(state, next);
      // Cannot walk through enemy figures unless leaping
      if (occ && occ.team !== fig.team && !canLeap) continue;

      // Elevation climbing costs +1 extra step for grounded characters; Leap/Climb ignores it
      const elevDiff = Math.abs(nextTile.elevation - curTile.elevation);
      const stepCost = 1 + (!canLeap && elevDiff > 0 ? 1 : 0);
      const newCost = cur.cost + stepCost;
      if (newCost > budget) continue;

      const nKey = coordKey(next);
      const prevBest = bestCost.get(nKey);
      if (prevBest !== undefined && prevBest <= newCost) continue;

      const nextPath = [...cur.path, next];
      bestCost.set(nKey, newCost);

      // Entering hindering terrain ends movement for grounded figures
      const entersHinderingStop = !canLeap && nextTile.terrain === 'hindering';

      if (!occ) {
        paths.set(nKey, nextPath);
      }

      if (!entersHinderingStop && newCost < budget) {
        queue.push({ pos: next, cost: newCost, path: nextPath, stopped: false });
      }
    }
  }

  return { paths, engagedPenalty: engaged, effectiveRange: budget };
}

// ---------------------------------------------------------------------------
// Target Queries (Close, Ranged, Perplex, Outwit)
// ---------------------------------------------------------------------------

export function getValidCloseTargets(state: GameState, fig: FigureState): FigureState[] {
  if (fig.ko) return [];
  return state.figures.filter(
    (other) => !other.ko && other.team !== fig.team && areAdjacentOnBoard(state, fig.pos, other.pos),
  );
}

export function getValidRangedTargets(state: GameState, fig: FigureState): Array<{ target: FigureState; los: LoSResult }> {
  if (fig.ko) return [];
  const bp = getBlueprint(fig);
  if (bp.range <= 0) return [];
  // Classic Hero-Tabletop: cannot make a ranged attack while adjacent to an opposing character!
  if (isAdjacentToEnemy(state, fig)) return [];

  const results: Array<{ target: FigureState; los: LoSResult }> = [];
  const ignore = new Set<string>([fig.instanceId]);

  for (const other of state.figures) {
    if (other.ko || other.team === fig.team) continue;
    const dist = gridDistance(fig.pos, other.pos);
    if (dist === 0 || dist > bp.range) continue;

    // Stealth check: cannot draw LoS to figure with Stealth in hindering terrain
    const targetTile = state.tiles[other.pos.y][other.pos.x];
    if (targetTile.terrain === 'hindering' && hasActivePower(state, other, 'stealth')) {
      continue;
    }

    const los = checkLineOfSight(state, fig.pos, other.pos, ignore);
    if (los.clear) {
      results.push({ target: other, los });
    }
  }
  return results;
}

export function getValidSupportTargets(state: GameState, fig: FigureState, enemiesOnly: boolean): FigureState[] {
  if (fig.ko) return [];
  const ignore = new Set<string>([fig.instanceId]);
  return state.figures.filter((other) => {
    if (other.ko) return false;
    if (enemiesOnly && other.team === fig.team) return false;
    const dist = gridDistance(fig.pos, other.pos);
    if (dist > 6) return false;
    if (dist === 0) return !enemiesOnly;
    // Official Hero-Tabletop rule: Stealth in hindering terrain blocks opposing LoS for Outwit & Perplex!
    if (
      other.team !== fig.team &&
      state.tiles[other.pos.y][other.pos.x].terrain === 'hindering' &&
      hasActivePower(state, other, 'stealth')
    ) {
      return false;
    }
    const los = checkLineOfSight(state, fig.pos, other.pos, ignore);
    return los.clear;
  });
}

export function getFirstOutwittablePower(state: GameState, target: FigureState): PowerId | null {
  const click = getCurrentClick(target);
  if (!click) return null;
  const order: Array<PowerId | undefined> = [
    click.defensePower,
    click.attackPower,
    click.damagePower,
    click.speedPower,
  ];
  for (const pid of order) {
    if (pid && !isPowerOutwitted(state, target, pid)) return pid;
  }
  return null;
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
  actor.actionTokens = Math.min(2, actor.actionTokens + 1);
  state.actionsRemaining = Math.max(0, state.actionsRemaining - 1);

  // Classic Hero-Tabletop Pushing Damage: taking a 2nd action token deals 1 click of pushing damage!
  if (actor.actionTokens === 2 && !actor.ko) {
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
    if (nextTile.terrain === 'blocking' || nextTile.elevation > curTile.elevation) {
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
  opts?: { maxSteps?: number; isFree?: boolean; skipPushForCombo?: boolean },
): CombatEvent[] {
  const actor = getFigure(state, actorId);
  if (!actor || actor.ko) return [];
  const reachable = getReachableTiles(state, actor, { maxSteps: opts?.maxSteps });
  const path = reachable.paths.get(coordKey(destination));
  if (!path || path.length < 2) return [];

  const prev = path[path.length - 2];
  actor.pos = { ...destination };
  actor.facing = faceToward(prev, destination);

  const isTeleport = hasActivePower(state, actor, 'phasing');
  const isLeap = hasActivePower(state, actor, 'leap_climb');

  const verb = isTeleport ? 'phased to' : isLeap ? 'leapt to' : 'moved to';
  const moveEvent: CombatEvent = {
    type: 'move',
    actorId: actor.instanceId,
    path,
    isTeleport,
    isLeap,
    summary: `${actor.name} ${verb} (${destination.x + 1}, ${destination.y + 1}).`,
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
  targetId: string,
  opts: { isRanged: boolean; isFree?: boolean; fromComboAction?: boolean; rng?: () => number },
): CombatEvent[] {
  const rng = opts.rng ?? defaultRng;
  const attacker = getFigure(state, attackerId);
  const defender = getFigure(state, targetId);
  if (!attacker || !defender || attacker.ko || defender.ko) return [];

  attacker.facing = faceToward(attacker.pos, defender.pos);

  const aStats = getEffectiveStats(state, attacker);
  const dStats = getEffectiveStats(state, defender);
  const aTile = state.tiles[attacker.pos.y][attacker.pos.x];
  const dTile = state.tiles[defender.pos.y][defender.pos.x];

  const los = opts.isRanged
    ? checkLineOfSight(state, attacker.pos, defender.pos, new Set([attacker.instanceId]))
    : { clear: true, hindered: false };

  let attackMod = 0;
  let defenseMod = 0;
  let damageBonus = 0;

  if (aTile.elevation > dTile.elevation) attackMod += 1;

  if (opts.isRanged) {
    if (los.hindered) defenseMod += 1;
    if (hasActivePower(state, defender, 'energy_shield')) defenseMod += 2;
    if (hasActivePower(state, attacker, 'ranged_expert')) {
      attackMod += 1;
      damageBonus += 1;
    }
  } else {
    if (hasActivePower(state, defender, 'combat_reflexes')) defenseMod += 2;
    if (hasActivePower(state, attacker, 'close_expert')) {
      attackMod += 1;
      damageBonus += 1;
    }
    if (hasActivePower(state, attacker, 'super_strength')) {
      damageBonus += 1;
    }
  }

  const d1 = rollD6(rng);
  const d2 = rollD6(rng);
  const isCritHit = d1 === 6 && d2 === 6;
  const isCritMiss = d1 === 1 && d2 === 1;
  const isDoubles = d1 === d2;

  const attackTotal = d1 + d2 + aStats.attack + attackMod;
  const defenseTotal = dStats.defense + defenseMod;

  let hit = !isCritMiss && (isCritHit || attackTotal >= defenseTotal);
  let evadedBy: PowerId | undefined;
  let bladesRoll: number | undefined;
  let imperviousRoll: number | undefined;
  let rawDamage = 0;
  let finalDamage = 0;
  let clicksDealt = 0;
  let penetrating = false;
  let knockbackTo: GridCoord | undefined;
  let knockbackWallSlam = false;
  let knockbackFall = false;
  const koTargets: string[] = [];
  const splashHits: Array<{ targetId: string; damage: number; ko: boolean }> = [];

  // Super Senses evasion check on non-crit miss hits
  if (hit && !isCritHit && hasActivePower(state, defender, 'super_senses')) {
    const ssRoll = rollD6(rng);
    if (ssRoll >= 5) {
      hit = false;
      evadedBy = 'super_senses';
    }
  }

  if (hit) {
    rawDamage = aStats.damage + damageBonus + (isCritHit ? 1 : 0);

    // Blades/Claws/Fangs on close hit
    if (!opts.isRanged && hasActivePower(state, attacker, 'blades')) {
      bladesRoll = rollD6(rng);
      rawDamage = Math.max(bladesRoll, 1) + (isCritHit ? 1 : 0);
    }

    penetrating =
      (opts.isRanged && hasActivePower(state, attacker, 'psychic_blast')) ||
      (!opts.isRanged && hasActivePower(state, attacker, 'exploit_weakness'));

    let reduced = rawDamage;
    if (!penetrating) {
      if (hasActivePower(state, defender, 'impervious')) {
        imperviousRoll = rollD6(rng);
        reduced = imperviousRoll >= 5 ? 0 : Math.max(0, rawDamage - 2);
      } else if (hasActivePower(state, defender, 'invulnerability')) {
        reduced = Math.max(0, rawDamage - 2);
      } else if (hasActivePower(state, defender, 'toughness')) {
        reduced = Math.max(0, rawDamage - 1);
      }
    }

    finalDamage = reduced;
    const impactPos = { ...defender.pos };
    const dmgRes = applyDamageClicks(state, defender, finalDamage);
    clicksDealt = dmgRes.clicksDealt;
    if (dmgRes.ko) koTargets.push(defender.instanceId);

    // Knockback check (doubles or Super Strength, unless defender has Combat Reflexes)
    const triggersKb =
      !defender.ko &&
      !hasActivePower(state, defender, 'combat_reflexes') &&
      ((!opts.isRanged && hasActivePower(state, attacker, 'super_strength')) || isDoubles);

    if (triggersKb) {
      const kbDist = !opts.isRanged && hasActivePower(state, attacker, 'super_strength') ? 2 : 1;
      const kb = computeKnockback(state, attacker, defender, kbDist);
      knockbackTo = kb.to;
      knockbackWallSlam = kb.wallSlam;
      knockbackFall = kb.fallDamage;
      const bonusKbDmg = (kb.wallSlam ? 1 : 0) + (kb.fallDamage ? 1 : 0);
      if (bonusKbDmg > 0) {
        const kbDmgRes = applyDamageClicks(state, defender, bonusKbDmg);
        clicksDealt += kbDmgRes.clicksDealt;
        finalDamage += bonusKbDmg;
        if (kbDmgRes.ko && !koTargets.includes(defender.instanceId)) {
          koTargets.push(defender.instanceId);
        }
      }
    }

    // Energy Explosion splash damage on ranged hit around the original impact square (same elevation!)
    if (opts.isRanged && hasActivePower(state, attacker, 'energy_explosion')) {
      const adjacentEnemies = state.figures.filter(
        (other) =>
          !other.ko &&
          other.team !== attacker.team &&
          other.instanceId !== defender.instanceId &&
          areAdjacentOnBoard(state, impactPos, other.pos),
      );
      for (const adj of adjacentEnemies) {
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
        if (sRes.ko) koTargets.push(adj.instanceId);
      }
    }
  } else if (isCritMiss) {
    // Critical Miss: attacker takes 1 unavoidable click of feedback damage
    const missRes = applyDamageClicks(state, attacker, 1);
    if (missRes.ko) koTargets.push(attacker.instanceId);
  }

  let summary: string;
  if (isCritMiss) {
    summary = `${attacker.name} rolled CRIT MISS (1+1) vs ${defender.name} — took 1 click recoil!`;
  } else if (evadedBy) {
    summary = `${defender.name} evaded ${attacker.name}'s attack with ${POWERS[evadedBy].name}!`;
  } else if (!hit) {
    summary = `${attacker.name} rolled ${d1}+${d2} (${attackTotal} vs ${defenseTotal} DEF) — MISSED ${defender.name}.`;
  } else {
    const critTag = isCritHit ? 'CRIT HIT! ' : '';
    const penTag = penetrating ? ' [Penetrating]' : '';
    const kbTag = knockbackWallSlam ? ' + Wall Slam!' : knockbackFall ? ' + Rooftop Fall!' : '';
    const koTag = koTargets.includes(defender.instanceId) ? ' — KO!' : '';
    summary = `${critTag}${attacker.name} hit ${defender.name} (${d1}+${d2} → ${attackTotal} vs ${defenseTotal}) for ${clicksDealt} click${clicksDealt === 1 ? '' : 's'}${penTag}${kbTag}${koTag}`;
  }

  const attackEvent: CombatEvent = {
    type: 'attack',
    actorId: attacker.instanceId,
    targetId: defender.instanceId,
    isRanged: opts.isRanged,
    dice: [d1, d2],
    isCritHit,
    isCritMiss,
    hit,
    evadedBy,
    bladesRoll,
    imperviousRoll,
    attackTotal,
    defenseTotal,
    rawDamage,
    finalDamage,
    clicksDealt,
    penetrating,
    knockbackTo,
    knockbackWallSlam,
    knockbackFall,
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

export function resolveQuake(state: GameState, actorId: string, rng: () => number = defaultRng): CombatEvent[] {
  const actor = getFigure(state, actorId);
  if (!actor || actor.ko || !hasActivePower(state, actor, 'quake')) return [];

  const targets = getValidCloseTargets(state, actor);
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
  applyActionCostAndPush(state, actor, events);
  return events;
}

export function resolvePoison(state: GameState, actorId: string): CombatEvent[] {
  const actor = getFigure(state, actorId);
  // Official Hero-Tabletop timing: Poison triggers before the character has moved/acted this turn
  if (!actor || actor.ko || actor.poisonUsedThisTurn || actor.actedThisTurn || !hasActivePower(state, actor, 'poison')) return [];
  const targets = getValidCloseTargets(state, actor);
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

export function resolveOutwit(state: GameState, actorId: string, targetId: string): CombatEvent[] {
  const actor = getFigure(state, actorId);
  const target = getFigure(state, targetId);
  if (!actor || !target || actor.ko || target.ko || actor.freePowerUsedThisTurn) return [];
  if (!hasActivePower(state, actor, 'outwit')) return [];
  if (!getValidSupportTargets(state, actor, true).some((v) => v.instanceId === target.instanceId)) return [];

  const powerToCancel = getFirstOutwittablePower(state, target);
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
