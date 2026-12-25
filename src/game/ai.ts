import {
  areAdjacentOnBoard,
  canFigureTakeCostedAction,
  checkLineOfSight,
  getBlueprint,
  getEffectiveStats,
  getLoSIgnoreFigureIds,
  getMaxTargets,
  getReachableTiles,
  getValidCloseTargets,
  getValidOutwitTargets,
  getValidRangedTargets,
  getValidSupportTargets,
  gridDistance,
  hasActivePower,
  isGiant,
  isIndomitable,
  needsBreakAway,
  resolveAttack,
  resolveMove,
  resolveOutwit,
  resolvePerplex,
  resolvePoison,
  resolveQuake,
} from './engine';
import { ALL_ROSTER_IDS, ROSTER } from './roster';
import {
  clampTeamPoints,
  type CombatEvent,
  type ExpertSplit,
  type FigureState,
  type GameState,
  type GridCoord,
} from './types';

export interface AiSquadChoice {
  ids: string[];
  totalPoints: number;
  strategyLabel: string;
}

/**
 * Randomly builds a legal variable-size squad that fits cleanly within `pointLimit` (100..1000pt)
 * without exceeding the budget, filling until no additional unique roster character fits.
 */
export function buildRandomSquad(
  pointLimit: number,
  opts?: { excludeIds?: readonly string[]; rng?: () => number },
): string[] {
  const limit = clampTeamPoints(pointLimit);
  const rng = opts?.rng ?? Math.random;
  const exclude = new Set(opts?.excludeIds ?? []);
  const primary = ALL_ROSTER_IDS.filter((id) => !exclude.has(id));
  const fallback = ALL_ROSTER_IDS.filter((id) => exclude.has(id));

  const shuffle = (arr: string[]) => {
    const out = [...arr];
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rng() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  };

  const ordered = [...shuffle(primary), ...shuffle(fallback)];
  const chosen: string[] = [];
  let spent = 0;
  for (const id of ordered) {
    const cost = ROSTER[id].points;
    if (spent + cost <= limit) {
      chosen.push(id);
      spent += cost;
    }
  }
  if (chosen.length === 0) {
    // Fallback to cheapest character in roster (Spider-Man 85pt always fits >= 100pt!)
    const cheapest = [...ALL_ROSTER_IDS].sort((a, b) => ROSTER[a].points - ROSTER[b].points)[0];
    chosen.push(cheapest);
  }
  return chosen;
}

/**
 * Dynamically drafts a balanced, tactically varied Rival AI squad of ANY size that strictly fits
 * within `targetPoints` (100pt..1000pt). Prefers characters not drafted by the player whenever
 * the disjoint pool can fill >= 80% of the budget, expanding cleanly for 700pt-1000pt mega-battles.
 */
export function chooseAiSquad(
  playerSquadIds: readonly string[],
  opts?: { targetPoints?: number; prevEnemyIds?: readonly string[]; rng?: () => number },
): AiSquadChoice {
  const rng = opts?.rng ?? Math.random;
  const taken = new Set(playerSquadIds);
  const playerPts = playerSquadIds.reduce((s, id) => s + (ROSTER[id]?.points ?? 100), 0) || 300;
  const budget = clampTeamPoints(opts?.targetPoints ?? Math.max(100, playerPts));
  const prevKey = opts?.prevEnemyIds ? [...opts.prevEnemyIds].sort().join('|') : '';

  const disjointPool = ALL_ROSTER_IDS.filter((id) => !taken.has(id));
  const disjointSum = disjointPool.reduce((s, id) => s + ROSTER[id].points, 0);
  const disjointHasFit = disjointPool.some((id) => ROSTER[id].points <= budget);
  const useDisjointOnly = disjointHasFit && disjointSum >= Math.min(budget, Math.max(85, budget * 0.8));
  const pool = useDisjointOnly ? disjointPool : [...ALL_ROSTER_IDS];

  const isBrawler = (id: string) => {
    const bp = ROSTER[id];
    const c1 = bp.dial[0];
    return bp.range <= 4 || c1.speedPower === 'charge' || c1.attackPower === 'super_strength' || c1.attackPower === 'blades';
  };
  const isBlaster = (id: string) => ROSTER[id].range >= 5;
  const isSupport = (id: string) =>
    ROSTER[id].dial.slice(0, 2).some((c) => c.damagePower === 'outwit' || c.damagePower === 'perplex');

  const candidateMap = new Map<string, { ids: string[]; totalPoints: number }>();
  const addCandidate = (ids: string[]) => {
    if (ids.length === 0) return;
    const totalPoints = ids.reduce((s, id) => s + ROSTER[id].points, 0);
    if (totalPoints > budget) return;
    const key = [...ids].sort().join('|');
    if (!candidateMap.has(key)) {
      candidateMap.set(key, { ids: [...ids], totalPoints });
    }
  };

  // For smaller/standard budgets (<= 350pt), enumerate exact 1-, 2-, and 3-hero combinations for maximal variety!
  if (budget <= 360) {
    for (let i = 0; i < pool.length; i++) {
      const ci = ROSTER[pool[i]].points;
      if (ci <= budget) addCandidate([pool[i]]);
      for (let j = i + 1; j < pool.length; j++) {
        const cij = ci + ROSTER[pool[j]].points;
        if (cij > budget) continue;
        addCandidate([pool[i], pool[j]]);
        for (let k = j + 1; k < pool.length; k++) {
          if (cij + ROSTER[pool[k]].points <= budget) {
            addCandidate([pool[i], pool[j], pool[k]]);
          }
        }
      }
    }
  }

  // Randomized greedy budget-filling sampler handles ANY budget from 100pt up to 1000pt (1..10 figures!)
  for (let trial = 0; trial < 90; trial++) {
    // Prioritize non-overlapping characters first when drawing from full roster
    const shuffled = [...pool].sort((a, b) => {
      const overlapDiff = (taken.has(a) ? 1 : 0) - (taken.has(b) ? 1 : 0);
      if (!useDisjointOnly && overlapDiff !== 0 && trial < 65) return overlapDiff;
      return rng() - 0.5;
    });
    const picked: string[] = [];
    let spent = 0;
    for (const id of shuffled) {
      const cost = ROSTER[id].points;
      if (spent + cost <= budget) {
        picked.push(id);
        spent += cost;
      }
    }
    if (picked.length > 0) addCandidate(picked);
  }

  const scored = Array.from(candidateMap.values()).map(({ ids, totalPoints }) => {
    const unusedPts = budget - totalPoints;
    const brawlers = ids.filter(isBrawler).length;
    const blasters = ids.filter(isBlaster).length;
    const supports = ids.filter(isSupport).length;
    const villainCount = ids.filter((id) => ROSTER[id].team === 'villains').length;
    const overlapCount = ids.filter((id) => taken.has(id)).length;

    let score = 100 - unusedPts * 1.45 - overlapCount * 14;
    const isSoloCosmic = ids.length === 1 && Boolean(ROSTER[ids[0]].cosmicEntity);
    if (isSoloCosmic) score += 16;
    if (ids.length >= 2 && brawlers >= 1 && blasters >= 1) score += 20;
    if (supports >= 1) score += 10;
    if (villainCount >= Math.ceil(ids.length * 0.5)) score += 6;
    const comboKey = [...ids].sort().join('|');
    if (prevKey && comboKey === prevKey) score -= 50;
    score += rng() * 26;
    return { ids, totalPoints, score };
  });

  scored.sort((a, b) => b.score - a.score);
  const pick = scored[0] ?? {
    ids: buildRandomSquad(budget, { excludeIds: playerSquadIds, rng }),
    totalPoints: 0,
  };
  if (pick.totalPoints === 0) {
    pick.totalPoints = pick.ids.reduce((s, id) => s + ROSTER[id].points, 0);
  }

  // Shuffle spawn-slot order so positioning varies too
  const shuffled = [...pick.ids];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const r = Math.floor(rng() * (i + 1));
    [shuffled[i], shuffled[r]] = [shuffled[r], shuffled[i]];
  }

  const brawlers = shuffled.filter(isBrawler).length;
  const blasters = shuffled.filter(isBlaster).length;
  const supports = shuffled.filter(isSupport).length;
  const strategyLabel =
    shuffled.length === 1 && ROSTER[shuffled[0]]?.cosmicEntity
      ? 'Cosmic Entity Boss'
      : shuffled.length === 1
      ? 'Solo Champion'
      : shuffled.length >= 7
      ? 'Mega-Force Legion'
      : brawlers >= Math.max(2, Math.ceil(shuffled.length * 0.7))
      ? 'Heavy Brawler Blitz'
      : blasters >= Math.max(2, Math.ceil(shuffled.length * 0.7))
      ? 'Long-Range Barrage'
      : supports >= Math.max(2, Math.ceil(shuffled.length * 0.45))
      ? 'Mastermind Tacticians'
      : pick.totalPoints >= 500
      ? 'Cosmic Heavyweights'
      : 'Balanced Strike Force';

  return { ids: shuffled, totalPoints: pick.totalPoints, strategyLabel };
}

export interface AiDecision {
  description: string;
  execute: (state: GameState) => CombatEvent[];
}

function isNearKo(fig: FigureState): boolean {
  const bp = getBlueprint(fig);
  return fig.clickIndex >= bp.dial.length - 1;
}

function scoreTarget(state: GameState, target: FigureState): number {
  const bp = getBlueprint(target);
  const remaining = bp.dial.length - target.clickIndex;
  let score = 40 - remaining * 5;
  // Prioritize wounded targets or dangerous blasters
  if (remaining <= 2) score += 28;
  if (bp.range > 0) score += 8;
  if (hasActivePower(state, target, 'impervious')) score -= 12;
  if (hasActivePower(state, target, 'invulnerability')) score -= 7;
  return score;
}

/**
 * Compute the next best single tactical action for the AI team (or null to end turn).
 * Returning one step at a time lets the 3D scene animate every move, clash, and dial-click dramatically!
 */
export function chooseNextAiAction(state: GameState): AiDecision | null {
  if (state.winner) return null;
  const team = state.activeTeam;
  const allies = state.figures.filter((f) => !f.ko && f.team === team);
  const enemies = state.figures.filter((f) => !f.ko && f.team !== team);
  if (allies.length === 0 || enemies.length === 0) return null;

  // 1. FREE POWERS FIRST: Poison, Outwit, Perplex
  for (const fig of allies) {
    if (!fig.poisonUsedThisTurn && !fig.actedThisTurn && hasActivePower(state, fig, 'poison')) {
      const adj = getValidCloseTargets(state, fig, { ignoreGiantReach: true });
      if (adj.length > 0) {
        return {
          description: `${fig.name} triggers Poison`,
          execute: (s) => resolvePoison(s, fig.instanceId),
        };
      }
    }

    if (!fig.freePowerUsedThisTurn && hasActivePower(state, fig, 'outwit')) {
      const targets = getValidOutwitTargets(state, fig);
      if (targets.length > 0) {
        targets.sort((a, b) => scoreTarget(state, b) - scoreTarget(state, a));
        const pick = targets[0];
        return {
          description: `${fig.name} Outwits ${pick.name}`,
          execute: (s) => resolveOutwit(s, fig.instanceId, pick.instanceId),
        };
      }
    }

    if (!fig.freePowerUsedThisTurn && hasActivePower(state, fig, 'perplex')) {
      const targets = getValidSupportTargets(state, fig, false);
      const enemyTargets = targets.filter((t) => t.team !== team);
      if (enemyTargets.length > 0) {
        enemyTargets.sort((a, b) => scoreTarget(state, b) - scoreTarget(state, a));
        const pick = enemyTargets[0];
        return {
          description: `${fig.name} Perplexes ${pick.name} (-1 DEF)`,
          execute: (s) => resolvePerplex(s, fig.instanceId, pick.instanceId, 'defense', -1),
        };
      }
    }
  }

  // 2. COSTED ACTIONS (evaluate all eligible figures and pick highest-value tactical play)
  if (state.actionsRemaining <= 0) return null;

  interface Candidate {
    score: number;
    decision: AiDecision;
  }

  const candidates: Candidate[] = [];

  const pickExpertSplit = (atk: number, targetDef: number): ExpertSplit => {
    const needed = targetDef - atk;
    if (needed >= 9) return 'atk';
    if (needed <= 5) return 'dmg';
    return 'balanced';
  };

  for (const fig of allies) {
    if (!canFigureTakeCostedAction(state, fig)) continue;

    // Indomitable characters suffer ZERO pushing damage on their 2nd token!
    const pushPenalty =
      fig.actionTokens === 1 && !isIndomitable(fig) ? (isNearKo(fig) ? 75 : 22) : 0;
    const bp = getBlueprint(fig);
    const stats = getEffectiveStats(state, fig);
    const hasBlades = hasActivePower(state, fig, 'blades');
    const hasEE = hasActivePower(state, fig, 'energy_explosion');
    const hasCCE = hasActivePower(state, fig, 'close_expert');
    const hasSS = hasActivePower(state, fig, 'super_strength');
    const normalCloseDmg = stats.damage + (hasSS ? 1 : 0) + (hasCCE ? 1 : 0);
    const shouldUseBlades = hasBlades && normalCloseDmg <= 3;
    const breakAwayRiskPenalty = needsBreakAway(state, fig) ? 18 : 0;

    const isCloseSpecialist =
      bp.range === 0 ||
      (!hasActivePower(state, fig, 'running_shot') &&
        (hasActivePower(state, fig, 'charge') ||
          hasBlades ||
          hasActivePower(state, fig, 'poison') ||
          hasSS));

    // 2a. Quake if adjacent (same elevation) to 2+ enemies
    if (hasActivePower(state, fig, 'quake')) {
      const adj = getValidCloseTargets(state, fig, { ignoreGiantReach: true });
      if (adj.length >= 2) {
        candidates.push({
          score: 85 + adj.length * 18 - pushPenalty,
          decision: {
            description: `${fig.name} Quakes adjacent foes`,
            execute: (s) => resolveQuake(s, fig.instanceId),
          },
        });
      }
    }

    // 2b. Direct Close Attack (supports Giant Reach 2, optional Blades, and CCE split!)
    const closeTargets = getValidCloseTargets(state, fig);
    for (const target of closeTargets) {
      const tStats = getEffectiveStats(state, target);
      const split = pickExpertSplit(stats.attack, tStats.defense + (hasActivePower(state, target, 'combat_reflexes') ? 2 : 0));
      const bonus = isCloseSpecialist ? 24 : 6;
      const lethalBonus = getBlueprint(target).dial.length - target.clickIndex <= normalCloseDmg ? 45 : 0;
      candidates.push({
        score: 58 + bonus + scoreTarget(state, target) + lethalBonus - pushPenalty,
        decision: {
          description: `${fig.name} strikes ${target.name}`,
          execute: (s) =>
            resolveAttack(s, fig.instanceId, target.instanceId, {
              isRanged: false,
              useBlades: shouldUseBlades,
              expertSplit: split,
            }),
        },
      });
    }

    // 2c. Direct Ranged Attack (normal blast, distinct Energy Explosion AoE, and Multi-Target!)
    const rangedTargets = getValidRangedTargets(state, fig);
    for (const { target, los } of rangedTargets) {
      const tStats = getEffectiveStats(state, target);
      const tDef = tStats.defense + (los.hindered ? 1 : 0) + (hasActivePower(state, target, 'energy_shield') ? 2 : 0);
      const split = pickExpertSplit(stats.attack, tDef);
      const lethalBonus = getBlueprint(target).dial.length - target.clickIndex <= stats.damage ? 45 : 0;
      const hinderPenalty = los.hindered ? 8 : 0;
      const highGroundBonus =
        state.tiles[fig.pos.y][fig.pos.x].elevation > state.tiles[target.pos.y][target.pos.x].elevation ? 12 : 0;
      candidates.push({
        score: 62 + scoreTarget(state, target) + lethalBonus + highGroundBonus - hinderPenalty - pushPenalty,
        decision: {
          description: `${fig.name} fires at ${target.name}`,
          execute: (s) =>
            resolveAttack(s, fig.instanceId, target.instanceId, {
              isRanged: true,
              expertSplit: split,
            }),
        },
      });

      // Distinct Energy Explosion if enemies are clustered adjacent to target
      if (hasEE) {
        const adjSplash = enemies.filter(
          (e) => e.instanceId !== target.instanceId && areAdjacentOnBoard(state, target.pos, e.pos),
        ).length;
        if (adjSplash >= 1) {
          candidates.push({
            score: 66 + adjSplash * 22 + scoreTarget(state, target) + highGroundBonus - hinderPenalty - pushPenalty,
            decision: {
              description: `${fig.name} Energy Explosions ${target.name}`,
              execute: (s) =>
                resolveAttack(s, fig.instanceId, target.instanceId, {
                  isRanged: true,
                  useEnergyExplosion: true,
                }),
            },
          });
        }
      }
    }

    // Multi-Target Ranged Blast (2 or 3 targets when bp.targets >= 2!)
    const maxRangedT = getMaxTargets(fig);
    if (maxRangedT >= 2 && rangedTargets.length >= 2) {
      const sortedR = [...rangedTargets].sort((a, b) => scoreTarget(state, b.target) - scoreTarget(state, a.target));
      const picked = sortedR.slice(0, Math.min(maxRangedT, sortedR.length));
      const useEeMulti = hasEE && (stats.damage <= 2 || picked.length >= 3);
      const sumTargetScore = picked.reduce((acc, item) => acc + scoreTarget(state, item.target), 0);
      const multiScore =
        (useEeMulti ? 76 : 68) +
        sumTargetScore * (picked.length >= 3 ? 0.52 : 0.62) -
        pushPenalty;
      candidates.push({
        score: multiScore,
        decision: {
          description: `${fig.name} Multi-Blasts ${picked.map((p) => p.target.name).join(' & ')}`,
          execute: (s) =>
            resolveAttack(
              s,
              fig.instanceId,
              picked.map((p) => p.target.instanceId),
              {
                isRanged: true,
                useEnergyExplosion: useEeMulti,
              },
            ),
        },
      });
    }

    // 2d. CHARGE (move half speed + free Close Attack, Blades, OR Quake! Handles Break Away failure!)
    if (hasActivePower(state, fig, 'charge') && closeTargets.length === 0) {
      const halfSpeed = Math.ceil(stats.speed / 2);
      const reach = getReachableTiles(state, fig, { maxSteps: halfSpeed });
      const giantReach = isGiant(fig);
      const hasQuake = hasActivePower(state, fig, 'quake');

      for (const path of reach.paths.values()) {
        const dest = path[path.length - 1];

        // Charge -> Quake into 2+ adjacent enemies!
        if (hasQuake) {
          const adjEnemies = enemies.filter((e) => areAdjacentOnBoard(state, dest, e.pos));
          if (adjEnemies.length >= 2) {
            candidates.push({
              score: 92 + adjEnemies.length * 18 - pushPenalty - breakAwayRiskPenalty,
              decision: {
                description: `${fig.name} Charges + Quakes ${adjEnemies.length} foes`,
                execute: (s) => {
                  const evts = resolveMove(s, fig.instanceId, dest, { maxSteps: halfSpeed, skipPushForCombo: true });
                  if (evts[0]?.breakAwayFailed) return evts;
                  const qEvts = resolveQuake(s, fig.instanceId, undefined, { isFree: true, fromComboAction: true });
                  return [...evts, ...qEvts];
                },
              },
            });
          }
        }

        for (const enemy of enemies) {
          const inReach = giantReach
            ? gridDistance(dest, enemy.pos) <= 2 &&
              (areAdjacentOnBoard(state, dest, enemy.pos) ||
                checkLineOfSight(state, dest, enemy.pos, getLoSIgnoreFigureIds(state, fig, enemy)).clear)
            : areAdjacentOnBoard(state, dest, enemy.pos);
          if (!inReach) continue;
          const lethalBonus = getBlueprint(enemy).dial.length - enemy.clickIndex <= normalCloseDmg ? 45 : 0;
          candidates.push({
            score: 78 + scoreTarget(state, enemy) + lethalBonus - pushPenalty - breakAwayRiskPenalty,
            decision: {
              description: `${fig.name} Charges ${enemy.name}`,
              execute: (s) => {
                const evts = resolveMove(s, fig.instanceId, dest, { maxSteps: halfSpeed, skipPushForCombo: true });
                if (evts[0]?.breakAwayFailed) return evts;
                const atkEvts = resolveAttack(s, fig.instanceId, enemy.instanceId, {
                  isRanged: false,
                  isFree: true,
                  fromComboAction: true,
                  useBlades: shouldUseBlades,
                });
                return [...evts, ...atkEvts];
              },
            },
          });
        }
      }
    }

    // 2e. RUNNING SHOT (move half speed + free Ranged Attack or Energy Explosion! Handles Break Away failure!)
    if (hasActivePower(state, fig, 'running_shot') && bp.range > 0) {
      const halfSpeed = Math.ceil(stats.speed / 2);
      const reach = getReachableTiles(state, fig, { maxSteps: halfSpeed });
      for (const path of reach.paths.values()) {
        const dest = path[path.length - 1];
        if (enemies.some((e) => areAdjacentOnBoard(state, dest, e.pos))) continue; // don't run into same-level melee!
        const tile = state.tiles[dest.y][dest.x];
        for (const enemy of enemies) {
          const dist = gridDistance(dest, enemy.pos);
          if (dist === 0 || dist > bp.range) continue;
          const enemyTile = state.tiles[enemy.pos.y][enemy.pos.x];
          if (enemyTile.terrain === 'hindering' && hasActivePower(state, enemy, 'stealth')) continue;
          const los = checkLineOfSight(state, dest, enemy.pos, getLoSIgnoreFigureIds(state, fig, enemy));
          if (!los.clear) continue;

          const adjSplash = hasEE
            ? enemies.filter((e) => e.instanceId !== enemy.instanceId && areAdjacentOnBoard(state, enemy.pos, e.pos)).length
            : 0;
          const useEe = hasEE && adjSplash >= 1;
          const elevBonus = tile.elevation > enemyTile.elevation ? 16 : 0;
          const coverBonus = tile.terrain === 'hindering' ? 8 : 0;
          const distBonus = Math.min(dist, 5) * 2;
          candidates.push({
            score:
              74 +
              (useEe ? adjSplash * 20 : 0) +
              scoreTarget(state, enemy) +
              elevBonus +
              coverBonus +
              distBonus -
              (los.hindered ? 8 : 0) -
              pushPenalty -
              breakAwayRiskPenalty,
            decision: {
              description: `${fig.name} Running Shots ${enemy.name}`,
              execute: (s) => {
                const evts = resolveMove(s, fig.instanceId, dest, { maxSteps: halfSpeed, skipPushForCombo: true });
                if (evts[0]?.breakAwayFailed) return evts;
                const atkEvts = resolveAttack(s, fig.instanceId, enemy.instanceId, {
                  isRanged: true,
                  isFree: true,
                  fromComboAction: true,
                  useEnergyExplosion: useEe,
                });
                return [...evts, ...atkEvts];
              },
            },
          });
        }
      }
    }

    // 2f. Tactical Repositioning (act if 0 tokens, OR Indomitable with 1 token and no attack yet!)
    if (fig.actionTokens === 0 || (fig.actionTokens === 1 && isIndomitable(fig))) {
      const reach = getReachableTiles(state, fig);
      let bestTile: GridCoord | null = null;
      let bestTileScore = -999;

      for (const path of reach.paths.values()) {
        const dest = path[path.length - 1];
        const tile = state.tiles[dest.y][dest.x];
        const minEnemyDist = Math.min(...enemies.map((e) => gridDistance(dest, e.pos)));
        const curEnemyDist = Math.min(...enemies.map((e) => gridDistance(fig.pos, e.pos)));

        let s = 25 - breakAwayRiskPenalty;
        if (isCloseSpecialist) {
          s += (curEnemyDist - minEnemyDist) * 9;
          if (minEnemyDist === 1 || (isGiant(fig) && minEnemyDist === 2)) s += 16;
          if (minEnemyDist <= 4) s += 8;
          if (tile.terrain === 'hindering' && hasActivePower(state, fig, 'stealth')) s += 14;
        } else {
          const ideal = Math.max(3, bp.range - 1);
          s += (Math.abs(curEnemyDist - ideal) - Math.abs(minEnemyDist - ideal)) * 6;
          if (tile.elevation > 0) s += 18;
          if (tile.terrain === 'hindering') s += hasActivePower(state, fig, 'stealth') ? 22 : 10;
          if (minEnemyDist === 1) s -= 18;
        }

        if (s > bestTileScore) {
          bestTileScore = s;
          bestTile = dest;
        }
      }

      if (bestTile && bestTileScore > 28) {
        const chosen = bestTile;
        candidates.push({
          score: bestTileScore,
          decision: {
            description: `${fig.name} advances tactically`,
            execute: (s) => resolveMove(s, fig.instanceId, chosen),
          },
        });
      }
    }
  }

  if (candidates.length === 0) return null;
  candidates.sort((a, b) => b.score - a.score);
  // If best remaining action is negative (e.g., bad push), better to rest & clear tokens!
  if (candidates[0].score < 12) return null;
  return candidates[0].decision;
}
