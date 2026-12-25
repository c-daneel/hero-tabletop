import './style.css';
import { sound } from './audio/sound';
import { buildRandomSquad, chooseAiSquad, chooseNextAiAction } from './game/ai';
import {
  canFigureTakeCostedAction,
  classifyComboReachableTiles,
  coordKey,
  createInitialGameState,
  endTurn,
  finishComboWithoutAttack,
  getBlueprint,
  getCloseReach,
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
  isGiant,
  isIndomitable,
  isPowerOutwitted,
  needsBreakAway,
  resolveAttack,
  resolveMove,
  resolveOutwit,
  resolvePerplex,
  resolvePoison,
  resolveQuake,
  type ComboTilePreview,
} from './game/engine';
import { getMapDefinition, INITIAL_UI_MAP_ID, MAP_LIST } from './game/map';
import { POWERS } from './game/powers';
import {
  ALL_HERO_IDS,
  ALL_ROSTER_IDS,
  ALL_VILLAIN_IDS,
  getCardPowers,
  GUARDIANS_HERO_IDS,
  HERO_SQUAD_IDS,
  ROSTER,
  VILLAIN_SQUAD_IDS,
  WAVE2_HERO_IDS,
  WAVE2_VILLAIN_IDS,
  XMEN_HERO_IDS,
} from './game/roster';
import {
  clampTeamPoints,
  DEFAULT_TEAM_POINTS,
  MAX_TEAM_POINTS,
  MIN_TEAM_POINTS,
  TEAM_POINT_STEP,
  type ActionMode,
  type CombatEvent,
  type ExpertSplit,
  type FigureState,
  type GameMode,
  type GameState,
  type GridCoord,
  type MapId,
  type PowerId,
  type StatKey,
} from './game/types';
import { TabletopScene } from './scene/TabletopScene';

// ---------------------------------------------------------------------------
// DOM References
// ---------------------------------------------------------------------------

const viewportEl = document.getElementById('viewport')!;
const calloutsLayer = document.getElementById('callouts-layer')!;
const topBar = document.getElementById('top-bar')!;
const heroesStrip = document.getElementById('heroes-strip')!;
const villainsStrip = document.getElementById('villains-strip')!;
const turnTitle = document.getElementById('turn-title')!;
const actionPipsEl = document.getElementById('action-pips')!;
const btnEndTurn = document.getElementById('btn-end-turn') as HTMLButtonElement;
const btnTopCards = document.getElementById('btn-top-cards') as HTMLButtonElement;
const btnHudScenery = document.getElementById('btn-hud-scenery') as HTMLButtonElement;
const btnCamMode = document.getElementById('btn-cam-mode') as HTMLButtonElement;
const btnMute = document.getElementById('btn-mute') as HTMLButtonElement;
const btnResetCam = document.getElementById('btn-reset-cam') as HTMLButtonElement;
const btnNewMatch = document.getElementById('btn-new-match') as HTMLButtonElement;

const diceBanner = document.getElementById('dice-banner')!;
const die1El = document.getElementById('die-1')!;
const die2El = document.getElementById('die-2')!;
const diceMathEl = document.getElementById('dice-math')!;
const diceVerdictEl = document.getElementById('dice-verdict')!;

const modeBanner = document.getElementById('mode-banner')!;
const figureCard = document.getElementById('figure-card')!;
const actionDock = document.getElementById('action-dock')!;
const combatLogPanel = document.getElementById('combat-log-panel')!;
const combatLogList = document.getElementById('combat-log-list')!;

const startOverlay = document.getElementById('start-overlay')!;
const loadingStatus = document.getElementById('loading-status')!;
const studioScreenHeroes = document.getElementById('studio-screen-heroes')!;
const studioScreenArena = document.getElementById('studio-screen-arena')!;
const btnStepHeroes = document.getElementById('btn-step-heroes') as HTMLButtonElement;
const btnStepArena = document.getElementById('btn-step-arena') as HTMLButtonElement;
const heroStepPresets = document.getElementById('hero-step-presets')!;
const btnNextArena = document.getElementById('btn-next-arena') as HTMLButtonElement;
const nextArenaSub = document.getElementById('next-arena-sub')!;
const btnBackHeroes = document.getElementById('btn-back-heroes') as HTMLButtonElement;
const mapPickerGrid = document.getElementById('map-picker-grid')!;
const arenaPreviewStage = document.getElementById('arena-preview-stage')!;
const arenaPreviewName = document.getElementById('arena-preview-name')!;
const arenaPreviewSize = document.getElementById('arena-preview-size')!;
const arenaPreviewTiles = document.getElementById('arena-preview-tiles')!;
const selectedMapTagline = document.getElementById('selected-map-tagline')!;
const arenaTerrainPills = document.getElementById('arena-terrain-pills')!;
const arenaBlueprintCanvas = document.getElementById('arena-blueprint-canvas') as HTMLCanvasElement;
const arenaStagePill = document.getElementById('arena-stage-pill')!;
const arenaMatchupSummary = document.getElementById('arena-matchup-summary')!;
const heroDraftPts = document.getElementById('hero-draft-pts')!;
const villainDraftPts = document.getElementById('villain-draft-pts')!;
const trayP1 = document.getElementById('tray-p1')!;
const trayP2 = document.getElementById('tray-p2')!;
const p1SquadSlots = document.getElementById('p1-squad-slots')!;
const p2SquadSlots = document.getElementById('p2-squad-slots')!;
const btnEditP1 = document.getElementById('btn-edit-p1') as HTMLButtonElement;
const btnEditP2 = document.getElementById('btn-edit-p2') as HTMLButtonElement;
const btnP1PtsDec = document.getElementById('btn-p1-pts-dec') as HTMLButtonElement;
const btnP1PtsInc = document.getElementById('btn-p1-pts-inc') as HTMLButtonElement;
const selectP1Pts = document.getElementById('select-p1-pts') as HTMLSelectElement;
const btnSyncBudgets = document.getElementById('btn-sync-budgets') as HTMLButtonElement;
const btnP2PtsDec = document.getElementById('btn-p2-pts-dec') as HTMLButtonElement;
const btnP2PtsInc = document.getElementById('btn-p2-pts-inc') as HTMLButtonElement;
const selectP2Pts = document.getElementById('select-p2-pts') as HTMLSelectElement;
const btnEnemyAiToggle = document.getElementById('btn-enemy-ai-toggle') as HTMLButtonElement;
const btnEnemyReroll = document.getElementById('btn-enemy-reroll') as HTMLButtonElement;
const btnStageHero = document.getElementById('btn-stage-hero') as HTMLButtonElement;
const btnAutoRotate = document.getElementById('btn-autorotate') as HTMLButtonElement;
const btnScenery = document.getElementById('btn-scenery') as HTMLButtonElement;
const studio3dStage = document.getElementById('studio-3d-stage')!;
const studioStagePill = document.getElementById('studio-stage-pill')!;
const cardHandFan = document.getElementById('card-hand-fan')!;
const btnHandPrev = document.getElementById('btn-hand-prev') as HTMLButtonElement;
const btnHandNext = document.getElementById('btn-hand-next') as HTMLButtonElement;
const btnPresetClassic = document.getElementById('btn-preset-classic') as HTMLButtonElement;
const btnPresetWave2 = document.getElementById('btn-preset-wave2') as HTMLButtonElement;
const btnPresetXmen = document.getElementById('btn-preset-xmen') as HTMLButtonElement | null;
const btnPresetGuardians = document.getElementById('btn-preset-guardians') as HTMLButtonElement | null;
const btnPresetRandom = document.getElementById('btn-preset-random') as HTMLButtonElement;
const btnStartAi = document.getElementById('btn-start-ai') as HTMLButtonElement;
const btnStartHotseat = document.getElementById('btn-start-hotseat') as HTMLButtonElement;

const heroCardModal = document.getElementById('hero-card-modal')!;
const hcModalRosterTabs = document.getElementById('hc-modal-roster-tabs')!;
const hcModalCardBody = document.getElementById('hc-modal-card-body')!;
const btnCloseHeroCard = document.getElementById('btn-close-hero-card') as HTMLButtonElement;

const victoryOverlay = document.getElementById('victory-overlay')!;
const victoryTitle = document.getElementById('victory-title')!;
const victorySub = document.getElementById('victory-sub')!;
const btnRematch = document.getElementById('btn-rematch') as HTMLButtonElement;
const btnVictoryMenu = document.getElementById('btn-victory-menu') as HTMLButtonElement;

// ---------------------------------------------------------------------------
// Controller State
// ---------------------------------------------------------------------------

const tabletop = new TabletopScene(viewportEl);
let sceneryEnabled = (() => {
  try {
    return window.localStorage.getItem('ht_scenery') !== '0';
  } catch {
    return true;
  }
})();
tabletop.setSceneryEnabled(sceneryEnabled);
let selectedMapId: MapId = INITIAL_UI_MAP_ID;
let heroPointLimit = DEFAULT_TEAM_POINTS;
let villainPointLimit = DEFAULT_TEAM_POINTS;
let syncTeamBudgets = true;
let selectedHeroes: string[] = [...HERO_SQUAD_IDS];
let selectedVillains: string[] = [...VILLAIN_SQUAD_IDS];
let aiDynamicEnemy = true;
let lastAiEnemyIds: string[] = [];
let enemyStrategyLabel = 'AI Chooses Dynamically';
let editingTeam: 'heroes' | 'villains' = 'heroes';
let focusedCardIdx = 0;
let studioStep: 'heroes' | 'arena' = 'heroes';
let heroCardModalFigId: string | null = null;
let state: GameState = createInitialGameState('vs_ai', selectedMapId, selectedHeroes, selectedVillains);
let assetsLoaded = false;
let selectedFigureId: string | null = null;
let inspectedClickPreview: number | null = null;
let actionMode: ActionMode = 'idle';
let perplexSelection: { stat: StatKey; delta: 1 | -1 } = { stat: 'attack', delta: 1 };
let expertSplit: ExpertSplit = 'balanced';
let selectedMultiTargets: string[] = [];
let comboUseBlades = false;
let comboUseEE = false;
let pendingOutwitTargetId: string | null = null;
let activeReachable = new Map<string, GridCoord[]>();
let comboTilePreviews = new Map<string, ComboTilePreview>();
let validTargetIds = new Set<string>();
let isAnimating = false;
let autoEndingTurn = false;
let autoEndReason: 'done' | 'rest' = 'done';
let consecutiveRestAutoEnds = 0;
let matchStarted = false;
let diceBannerTimer: number | null = null;

function isComboLocked(): boolean {
  return actionMode === 'charge_attack' || actionMode === 'running_shot_attack';
}

// ---------------------------------------------------------------------------
// Floating 3D Callouts & Dice Banner
// ---------------------------------------------------------------------------

tabletop.onFloatingCallout = (callout) => {
  const pt = tabletop.projectToScreen(callout.worldPos);
  const el = document.createElement('div');
  el.className = `floating-callout${callout.big ? ' big' : ''}`;
  el.textContent = callout.text;
  el.style.left = `${pt.x}px`;
  el.style.top = `${pt.y}px`;
  el.style.color = callout.color;
  calloutsLayer.appendChild(el);
  window.setTimeout(() => el.remove(), 1400);
};

function showDiceBannerForEvent(evt: CombatEvent): void {
  if (evt.type === 'move' && evt.breakAwayRoll !== undefined) {
    die1El.textContent = String(evt.breakAwayRoll);
    die2El.textContent = '4+';
    diceMathEl.textContent = 'BREAK AWAY (1d6)';
    if (evt.breakAwayFailed) {
      diceVerdictEl.textContent = 'BREAK AWAY FAILED — STAYED ENGAGED!';
      diceVerdictEl.style.color = '#f87171';
    } else {
      diceVerdictEl.textContent = 'BREAK AWAY SUCCEEDED!';
      diceVerdictEl.style.color = '#4ade80';
    }
    diceBanner.classList.remove('hidden');
    if (diceBannerTimer !== null) window.clearTimeout(diceBannerTimer);
    diceBannerTimer = window.setTimeout(() => {
      diceBanner.classList.add('hidden');
    }, 2200);
    return;
  }

  if (!evt.dice) return;
  const [d1, d2] = evt.dice;
  die1El.textContent = String(d1);
  die2El.textContent = String(d2);

  if (evt.type === 'quake') {
    diceMathEl.textContent = `→ ${evt.attackTotal} QUAKE ATK`;
    if (evt.isCritMiss) {
      diceVerdictEl.textContent = 'CRITICAL MISS! (1 CLICK RECOIL)';
      diceVerdictEl.style.color = '#f87171';
    } else if (evt.isCritHit) {
      diceVerdictEl.textContent = `CRITICAL QUAKE! HIT ${evt.splashHits?.length ?? 0} FOE(S)!`;
      diceVerdictEl.style.color = '#facc15';
    } else {
      diceVerdictEl.textContent = `SHOCKWAVE HIT ${evt.splashHits?.length ?? 0} FOE(S)!`;
      diceVerdictEl.style.color = '#facc15';
    }
  } else if (evt.multiTargetHits && evt.multiTargetHits.length > 1) {
    const bonus = (evt.attackTotal ?? 0) - (d1 + d2);
    const hitsCount = evt.multiTargetHits.filter((m) => m.hit).length;
    const totalClicks = evt.multiTargetHits.reduce((s, m) => s + m.clicksDealt, 0);
    diceMathEl.textContent = `+ ${bonus} ATK = ${evt.attackTotal} (${evt.multiTargetHits.length} TARGETS)`;
    if (evt.isCritMiss) {
      diceVerdictEl.textContent = 'CRITICAL MISS! (1 CLICK RECOIL)';
      diceVerdictEl.style.color = '#f87171';
    } else if (hitsCount > 0) {
      const tag = evt.useEnergyExplosion ? 'ENERGY EXPLOSION' : 'MULTI-BLAST';
      diceVerdictEl.textContent = `${tag}: ${hitsCount}/${evt.multiTargetHits.length} HIT (${totalClicks} CLICKS)`;
      diceVerdictEl.style.color = evt.isCritHit ? '#facc15' : '#4ade80';
    } else {
      diceVerdictEl.textContent = 'ALL SHOTS MISSED';
      diceVerdictEl.style.color = '#94a3b8';
    }
  } else {
    const bonus = (evt.attackTotal ?? 0) - (d1 + d2);
    diceMathEl.textContent = `+ ${bonus} ATK = ${evt.attackTotal} vs ${evt.defenseTotal} DEF`;
    if (evt.isCritHit) {
      diceVerdictEl.textContent = `CRITICAL HIT! (${evt.clicksDealt} CLICKS)`;
      diceVerdictEl.style.color = '#facc15';
    } else if (evt.isCritMiss) {
      diceVerdictEl.textContent = 'CRITICAL MISS! (1 CLICK RECOIL)';
      diceVerdictEl.style.color = '#f87171';
    } else if (evt.evadedBy) {
      diceVerdictEl.textContent = 'EVADED — SUPER SENSES!';
      diceVerdictEl.style.color = '#38bdf8';
    } else if (evt.hit) {
      const modeTag = evt.useEnergyExplosion ? ' [EEX]' : evt.useBlades ? ` [BLADES ${evt.bladesRoll}]` : '';
      diceVerdictEl.textContent = `HIT! ${evt.clicksDealt ?? 0} CLICK${evt.clicksDealt === 1 ? '' : 'S'}${modeTag}`;
      diceVerdictEl.style.color = '#4ade80';
    } else {
      diceVerdictEl.textContent = 'ATTACK MISSED';
      diceVerdictEl.style.color = '#94a3b8';
    }
  }

  diceBanner.classList.remove('hidden');
  if (diceBannerTimer !== null) window.clearTimeout(diceBannerTimer);
  diceBannerTimer = window.setTimeout(() => {
    diceBanner.classList.add('hidden');
  }, 2400);
}

// ---------------------------------------------------------------------------
// Tactical Mode & Highlight Refresh
// ---------------------------------------------------------------------------

function setActionMode(mode: ActionMode): void {
  actionMode = mode;
  selectedMultiTargets = [];
  if (mode !== 'outwit_power') pendingOutwitTargetId = null;
  activeReachable.clear();
  comboTilePreviews.clear();
  validTargetIds.clear();
  tabletop.clearHighlights();
  tabletop.clearLoS();
  tabletop.setTargetHighlights([]);

  const fig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;
  if (!fig || fig.ko) {
    actionMode = 'idle';
    renderHud();
    return;
  }

  const stats = getEffectiveStats(state, fig);

  if (mode === 'move') {
    const reach = getReachableTiles(state, fig);
    activeReachable = reach.paths;
    const coords = Array.from(reach.paths.values()).map((p) => p[p.length - 1]);
    tabletop.showTileHighlights(coords, hasActivePower(state, fig, 'phasing') ? '#c084fc' : '#22d3ee', 0.36);
  } else if (mode === 'charge_move') {
    const half = Math.ceil(stats.speed / 2);
    const reach = getReachableTiles(state, fig, { maxSteps: half });
    activeReachable = reach.paths;
    comboTilePreviews = classifyComboReachableTiles(state, fig, reach.paths, 'charge');
    const colored = Array.from(comboTilePreviews.values()).map((p) => ({
      coord: p.coord,
      color: p.tier === 'clear' ? '#22c55e' : '#38bdf8',
    }));
    tabletop.showColoredTileHighlights(colored, 0.44);
  } else if (mode === 'running_shot_move') {
    const half = Math.ceil(stats.speed / 2);
    const reach = getReachableTiles(state, fig, { maxSteps: half });
    activeReachable = reach.paths;
    comboTilePreviews = classifyComboReachableTiles(state, fig, reach.paths, 'running_shot');
    const colored = Array.from(comboTilePreviews.values()).map((p) => ({
      coord: p.coord,
      color: p.tier === 'clear' ? '#22c55e' : p.tier === 'hindered' ? '#f59e0b' : '#38bdf8',
    }));
    tabletop.showColoredTileHighlights(colored, 0.44);
  } else if (mode === 'close_attack' || mode === 'blades_attack' || mode === 'charge_attack') {
    const targets = getValidCloseTargets(state, fig);
    targets.forEach((t) => validTargetIds.add(t.instanceId));
    const col = mode === 'blades_attack' || (mode === 'charge_attack' && comboUseBlades) ? '#38bdf8' : '#ef4444';
    tabletop.setTargetHighlights(Array.from(validTargetIds), col);
  } else if (mode === 'ranged_attack' || mode === 'energy_explosion_attack' || mode === 'running_shot_attack') {
    const targets = getValidRangedTargets(state, fig);
    targets.forEach(({ target }) => validTargetIds.add(target.instanceId));
    const col = mode === 'energy_explosion_attack' || (mode === 'running_shot_attack' && comboUseEE) ? '#f97316' : '#fb923c';
    tabletop.setTargetHighlights(Array.from(validTargetIds), col);
  } else if (mode === 'perplex_target') {
    const targets = getValidSupportTargets(state, fig, perplexSelection.delta < 0);
    targets.forEach((t) => validTargetIds.add(t.instanceId));
    tabletop.setTargetHighlights(Array.from(validTargetIds), perplexSelection.delta > 0 ? '#84cc16' : '#f97316');
  } else if (mode === 'outwit_target') {
    const targets = getValidOutwitTargets(state, fig);
    targets.forEach((t) => validTargetIds.add(t.instanceId));
    tabletop.setTargetHighlights(Array.from(validTargetIds), '#f43f5e');
  } else if (mode === 'outwit_power' && pendingOutwitTargetId) {
    tabletop.setTargetHighlights([pendingOutwitTargetId], '#f43f5e');
  }

  renderHud();
}

function selectFigure(figureId: string | null): void {
  if (isComboLocked() && figureId !== selectedFigureId) return;
  selectedFigureId = figureId;
  inspectedClickPreview = null;
  tabletop.setSelectedFigure(figureId);
  if (figureId) sound.playUiSelect();
  setActionMode('idle');
}

// ---------------------------------------------------------------------------
// Execute & Animate Actions + AI Turn Choreography
// ---------------------------------------------------------------------------

async function playAndSync(events: CombatEvent[]): Promise<void> {
  if (events.length === 0) return;
  if (events.some((e) => e.type !== 'clear_tokens')) {
    consecutiveRestAutoEnds = 0;
  }
  isAnimating = true;
  tabletop.clearHighlights();
  tabletop.setTargetHighlights([]);
  renderHud();

  for (const evt of events) {
    if (evt.dice || (evt.type === 'move' && evt.breakAwayRoll !== undefined)) showDiceBannerForEvent(evt);
    await tabletop.playEvents(state, [evt]);
  }

  tabletop.syncFiguresFromState(state);
  isAnimating = false;
  renderHud();

  if (state.winner) {
    showVictoryModal();
  }
}

function autoSelectNextHeroIfDone(): void {
  if (isAnimating || !matchStarted || state.winner) return;
  if (state.mode === 'vs_ai' && state.activeTeam === 'villains') return;
  if (isComboLocked()) return;

  const current = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;
  if (current && hasRemainingFigureActions(state, current)) return;

  const nextHero = getNextActionableFigure(state, selectedFigureId);
  if (nextHero && nextHero.instanceId !== selectedFigureId) {
    selectFigure(nextHero.instanceId);
  }
}

async function maybeAutoEndTurn(opts?: { afterFreePower?: boolean; restTurn?: boolean }): Promise<void> {
  if (isAnimating || !matchStarted || state.winner) return;
  if (state.mode === 'vs_ai' && state.activeTeam === 'villains') return;
  if (actionMode === 'charge_attack' || actionMode === 'running_shot_attack') return;

  const checkStillHasMoves = () =>
    opts?.afterFreePower || opts?.restTurn
      ? hasRemainingTeamActions(state)
      : hasRemainingCostedActions(state) || hasTacticalFreeActions(state);

  if (checkStillHasMoves()) {
    autoSelectNextHeroIfDone();
    return;
  }

  if (opts?.restTurn) {
    if (consecutiveRestAutoEnds >= 2) return;
    consecutiveRestAutoEnds += 1;
  }

  autoEndReason = opts?.restTurn ? 'rest' : 'done';
  autoEndingTurn = true;
  isAnimating = true;
  renderHud();
  await new Promise((r) => setTimeout(r, opts?.restTurn ? 950 : 650));
  autoEndingTurn = false;
  isAnimating = false;
  if (!state.winner && !checkStillHasMoves()) {
    await handleEndTurn();
  } else {
    autoSelectNextHeroIfDone();
    renderHud();
  }
}

async function handleEndTurn(): Promise<void> {
  if (isAnimating || state.winner || isComboLocked()) return;
  setActionMode('idle');
  const events = endTurn(state);
  await playAndSync(events);

  // Auto-select first actionable (or living) figure of newly active team
  const firstActive =
    getNextActionableFigure(state, null) ??
    state.figures.find((f) => !f.ko && f.team === state.activeTeam) ??
    null;
  selectFigure(firstActive?.instanceId ?? null);

  // If VS AI and it is now Villains' turn, run AI sequence!
  if (state.mode === 'vs_ai' && state.activeTeam === 'villains' && !state.winner) {
    await runAiTurn();
    return;
  }

  // If all surviving heroes on this human team are resting (2 tokens) with no free powers, auto-clear their turn!
  if (!state.winner && !hasRemainingTeamActions(state)) {
    await maybeAutoEndTurn({ restTurn: true });
  }
}

async function runAiTurn(): Promise<void> {
  isAnimating = true;
  renderHud();

  let safety = 0;
  while (state.activeTeam === 'villains' && !state.winner && safety < 10) {
    safety++;
    await new Promise((r) => setTimeout(r, 420));
    const decision = chooseNextAiAction(state);
    if (!decision) break;
    const events = decision.execute(state);
    if (events.length === 0) break;
    consecutiveRestAutoEnds = 0;

    for (const evt of events) {
      if (evt.dice || (evt.type === 'move' && evt.breakAwayRoll !== undefined)) showDiceBannerForEvent(evt);
      await tabletop.playEvents(state, [evt]);
    }
    tabletop.syncFiguresFromState(state);
    renderHud();
  }

  if (!state.winner && state.activeTeam === 'villains') {
    await new Promise((r) => setTimeout(r, 360));
    const clearEvents = endTurn(state);
    await tabletop.playEvents(state, clearEvents);
    tabletop.syncFiguresFromState(state);
  }

  isAnimating = false;
  if (state.winner) {
    showVictoryModal();
  } else {
    const hero =
      getNextActionableFigure(state, null) ??
      state.figures.find((f) => !f.ko && f.team === 'heroes') ??
      null;
    selectFigure(hero?.instanceId ?? null);
    renderHud();
    if (!hasRemainingTeamActions(state)) {
      await maybeAutoEndTurn({ restTurn: true });
    }
    return;
  }
  renderHud();
}

// ---------------------------------------------------------------------------
// 3D Tabletop Interaction Handlers
// ---------------------------------------------------------------------------

tabletop.onHoverTile = (coord, hoveredFigId) => {
  if (isAnimating || !matchStarted) return;
  const activeFig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;

  // Path breadcrumbs & live Charge / Running Shot attack-range hover preview!
  if (
    coord &&
    (actionMode === 'move' || actionMode === 'charge_move' || actionMode === 'running_shot_move')
  ) {
    const k = coordKey(coord);
    const path = activeReachable.get(k) ?? null;
    const preview = comboTilePreviews.get(k);
    const color = preview
      ? preview.tier === 'clear'
        ? '#22c55e'
        : preview.tier === 'hindered'
        ? '#f59e0b'
        : '#38bdf8'
      : '#38bdf8';
    tabletop.showPathPreview(path, color);

    if (actionMode === 'charge_move' || actionMode === 'running_shot_move') {
      if (preview && preview.targets.length > 0) {
        tabletop.setTargetHighlights(
          preview.targets.map((t) => t.target.instanceId),
          '#facc15',
        );
        tabletop.showPreviewSightlines(
          coord,
          preview.targets.map((t) => ({ targetId: t.target.instanceId, hindered: t.los.hindered })),
        );
      } else {
        tabletop.setTargetHighlights([]);
        tabletop.clearLoS();
      }
      return;
    }
  } else {
    tabletop.clearPathPreview();
    if (actionMode === 'charge_move' || actionMode === 'running_shot_move') {
      tabletop.setTargetHighlights([]);
      tabletop.clearLoS();
      return;
    }
  }

  // Live 3D Line of Sight Laser when aiming ranged/support attacks!
  if (
    activeFig &&
    hoveredFigId &&
    hoveredFigId !== activeFig.instanceId &&
    (actionMode === 'ranged_attack' ||
      actionMode === 'energy_explosion_attack' ||
      actionMode === 'running_shot_attack' ||
      actionMode === 'perplex_target' ||
      actionMode === 'outwit_target')
  ) {
    const losMode = actionMode === 'perplex_target' || actionMode === 'outwit_target' ? 'support' : 'ranged';
    tabletop.showLineOfSight(state, activeFig.instanceId, hoveredFigId, losMode);
  } else {
    tabletop.clearLoS();
  }
};

tabletop.onTileClick = async (coord) => {
  if (isAnimating || !matchStarted || state.winner) return;
  if (state.mode === 'vs_ai' && state.activeTeam === 'villains') return;

  const fig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;
  if (!fig) return;

  const key = coordKey(coord);
  if (!activeReachable.has(key)) return;

  if (actionMode === 'move') {
    const events = resolveMove(state, fig.instanceId, coord);
    setActionMode('idle');
    await playAndSync(events);
    await maybeAutoEndTurn();
  } else if (actionMode === 'charge_move') {
    const half = Math.ceil(getEffectiveStats(state, fig).speed / 2);
    const moveEvts = resolveMove(state, fig.instanceId, coord, { maxSteps: half, skipPushForCombo: true });
    await playAndSync(moveEvts);
    if (moveEvts[0]?.breakAwayFailed) {
      setActionMode('idle');
      tabletop.syncFiguresFromState(state);
      await maybeAutoEndTurn();
      return;
    }
    // Automatically transition to FREE Charge Close Attack (Close / Blades / Quake) if targets exist!
    const closeTargets = getValidCloseTargets(state, fig);
    if (closeTargets.length > 0 && !fig.ko) {
      comboUseBlades = false;
      setActionMode('charge_attack');
    } else {
      const finishEvts = finishComboWithoutAttack(state, fig.instanceId);
      setActionMode('idle');
      await playAndSync(finishEvts);
      tabletop.syncFiguresFromState(state);
      await maybeAutoEndTurn();
    }
  } else if (actionMode === 'running_shot_move') {
    const half = Math.ceil(getEffectiveStats(state, fig).speed / 2);
    const moveEvts = resolveMove(state, fig.instanceId, coord, { maxSteps: half, skipPushForCombo: true });
    await playAndSync(moveEvts);
    if (moveEvts[0]?.breakAwayFailed) {
      setActionMode('idle');
      tabletop.syncFiguresFromState(state);
      await maybeAutoEndTurn();
      return;
    }
    const rangedTargets = getValidRangedTargets(state, fig);
    if (rangedTargets.length > 0 && !fig.ko) {
      comboUseEE = false;
      setActionMode('running_shot_attack');
    } else {
      const finishEvts = finishComboWithoutAttack(state, fig.instanceId);
      setActionMode('idle');
      await playAndSync(finishEvts);
      tabletop.syncFiguresFromState(state);
      await maybeAutoEndTurn();
    }
  }
};

async function fireRangedSelection(activeFig: FigureState, targetIds: string[], isCombo: boolean, useEE: boolean): Promise<void> {
  const evts = resolveAttack(state, activeFig.instanceId, targetIds, {
    isRanged: true,
    isFree: isCombo || undefined,
    fromComboAction: isCombo || undefined,
    useEnergyExplosion: useEE,
    expertSplit,
  });
  setActionMode('idle');
  await playAndSync(evts);
  await maybeAutoEndTurn();
}

tabletop.onFigureClick = async (clickedId) => {
  if (isAnimating || !matchStarted || state.winner) return;
  const activeFig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;

  // If currently targeting an enemy/ally for an attack or power, resolve it!
  if (activeFig && validTargetIds.has(clickedId)) {
    if (actionMode === 'close_attack' || actionMode === 'blades_attack') {
      const evts = resolveAttack(state, activeFig.instanceId, clickedId, {
        isRanged: false,
        useBlades: actionMode === 'blades_attack',
        expertSplit,
      });
      setActionMode('idle');
      await playAndSync(evts);
      await maybeAutoEndTurn();
      return;
    }
    if (actionMode === 'charge_attack') {
      const evts = resolveAttack(state, activeFig.instanceId, clickedId, {
        isRanged: false,
        isFree: true,
        fromComboAction: true,
        useBlades: comboUseBlades,
        expertSplit,
      });
      setActionMode('idle');
      await playAndSync(evts);
      await maybeAutoEndTurn();
      return;
    }
    if (
      actionMode === 'ranged_attack' ||
      actionMode === 'energy_explosion_attack' ||
      actionMode === 'running_shot_attack'
    ) {
      const isCombo = actionMode === 'running_shot_attack';
      const useEE = actionMode === 'energy_explosion_attack' || (isCombo && comboUseEE);
      const maxT = getMaxTargets(activeFig);
      if (maxT >= 2 && validTargetIds.size >= 2) {
        if (selectedMultiTargets.includes(clickedId)) {
          // Clicking already-locked target immediately fires single-target full-damage shot!
          await fireRangedSelection(activeFig, [...selectedMultiTargets], isCombo, useEE);
          return;
        }
        selectedMultiTargets.push(clickedId);
        sound.playUiSelect();
        if (selectedMultiTargets.length < maxT) {
          tabletop.setTargetHighlights(Array.from(validTargetIds), '#facc15');
          renderHud();
          return;
        }
        await fireRangedSelection(activeFig, [...selectedMultiTargets], isCombo, useEE);
        return;
      }
      await fireRangedSelection(activeFig, [clickedId], isCombo, useEE);
      return;
    }
    if (actionMode === 'perplex_target') {
      const evts = resolvePerplex(
        state,
        activeFig.instanceId,
        clickedId,
        perplexSelection.stat,
        perplexSelection.delta,
      );
      setActionMode('idle');
      await playAndSync(evts);
      await maybeAutoEndTurn({ afterFreePower: true });
      return;
    }
    if (actionMode === 'outwit_target') {
      const targetFig = getFigure(state, clickedId);
      const availPowers = targetFig ? getOutwittablePowers(state, targetFig) : [];
      if (availPowers.length >= 2) {
        pendingOutwitTargetId = clickedId;
        sound.playUiSelect();
        setActionMode('outwit_power');
        return;
      }
      const evts = resolveOutwit(state, activeFig.instanceId, clickedId, availPowers[0]);
      setActionMode('idle');
      await playAndSync(evts);
      await maybeAutoEndTurn({ afterFreePower: true });
      return;
    }
  }

  // Otherwise select & inspect the clicked miniature (locked during Charge/Running Shot follow-up)
  if (isComboLocked()) return;
  selectFigure(clickedId);
};

// ---------------------------------------------------------------------------
// HUD Rendering (Squad Strips, Hero-Tabletop Card + Dial Wheel, Action Dock, Log)
// ---------------------------------------------------------------------------

function renderSquadStrip(container: HTMLElement, team: 'heroes' | 'villains'): void {
  const figs = state.figures.filter((f) => f.team === team);
  const compact = figs.length > 5;
  container.classList.toggle('compact', compact);
  container.innerHTML = '';

  for (const fig of figs) {
    const bp = getBlueprint(fig);
    const totalClicks = bp.dial.length;
    const remaining = fig.ko ? 0 : totalClicks - fig.clickIndex;

    const pill = document.createElement('div');
    pill.className = `squad-pill${fig.instanceId === selectedFigureId ? ' selected' : ''}${fig.ko ? ' ko' : ''}`;
    pill.onclick = () => {
      if (!isAnimating && !isComboLocked()) selectFigure(fig.instanceId);
    };

    const pipWidthStyle = totalClicks > 8 ? (compact ? ' style="width:4px"' : ' style="width:5px"') : '';
    const pipsHtml = Array.from({ length: totalClicks }, (_, idx) => {
      const active = idx < remaining;
      const cls = !active ? 'spent' : remaining <= 1 ? 'crit' : remaining <= 2 ? 'warn' : '';
      return `<span class="hp-pip ${cls}"${pipWidthStyle}></span>`;
    }).join('');

    const tokensHtml = Array.from({ length: fig.actionTokens }, (_, idx) => {
      return `<span class="mini-tok${idx === 1 ? ' pushed' : ''}"></span>`;
    }).join('');

    pill.innerHTML = `
      <span class="pill-dot" style="background:${bp.accentColor};box-shadow:inset 0 0 0 1.5px ${bp.secondaryColor}"></span>
      <div class="pill-info">
        <span class="pill-name">${fig.name}</span>
        <div class="pill-pips">${pipsHtml}</div>
      </div>
      <div class="pill-tokens">${tokensHtml}</div>
    `;
    container.appendChild(pill);
  }
}

function renderFigureCard(): void {
  const fig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;
  if (!fig) {
    figureCard.classList.add('hidden');
    return;
  }
  figureCard.classList.remove('hidden');

  const bp = getBlueprint(fig);
  const isOwned = state.mode === 'vs_ai' ? fig.team === 'heroes' : fig.team === state.activeTeam;
  if (!isOwned) inspectedClickPreview = null;
  const displayIdx = isOwned && inspectedClickPreview !== null ? inspectedClickPreview : fig.clickIndex;
  const isPreview = isOwned && inspectedClickPreview !== null && inspectedClickPreview !== fig.clickIndex;
  const click = bp.dial[displayIdx] ?? null;
  const eff = getEffectiveStats(state, fig);

  const indom = isIndomitable(fig);
  const tokenClass = fig.actionTokens >= 2 ? 'max' : fig.actionTokens === 1 ? (indom ? 'indom' : 'warn') : '';
  const tokenText = fig.ko
    ? 'KNOCKED OUT'
    : fig.actionTokens >= 2
    ? '2/2 TOKENS (REST)'
    : fig.actionTokens === 1
    ? indom
      ? '1/2 TOKEN (INDOMITABLE)'
      : '1/2 TOKEN (PUSH RISK)'
    : '0/2 TOKENS (FRESH)';

  const statCells = click
    ? [
        { key: 'SPD', val: isPreview ? click.speed : eff.speed, mod: isPreview ? 0 : eff.modifiers.speed, power: click.speedPower },
        { key: 'ATK', val: isPreview ? click.attack : eff.attack, mod: isPreview ? 0 : eff.modifiers.attack, power: click.attackPower },
        { key: 'DEF', val: isPreview ? click.defense : eff.defense, mod: isPreview ? 0 : eff.modifiers.defense, power: click.defensePower },
        { key: 'DMG', val: isPreview ? click.damage : eff.damage, mod: isPreview ? 0 : eff.modifiers.damage, power: click.damagePower },
      ]
    : [];

  const statsHtml = click
    ? statCells
        .map((c) => {
          const pMeta = c.power ? POWERS[c.power] : null;
          const outwitted = !isPreview && c.power ? isPowerOutwitted(state, fig, c.power) : false;
          const bg = pMeta ? pMeta.color : 'rgba(226,232,240,0.92)';
          const fg = pMeta ? pMeta.textColor : '#0f172a';
          const modBadge = c.mod !== 0 ? ` (${c.mod > 0 ? '+' : ''}${c.mod})` : '';
          return `
            <div class="stat-box${outwitted ? ' outwitted' : ''}" style="background:${bg};color:${fg}" title="${pMeta ? `${pMeta.name}: ${pMeta.description}` : 'Standard stat'}">
              <div class="stat-lbl">${c.key}</div>
              <div class="stat-val">${c.val}${modBadge}</div>
              <div class="stat-tag">${pMeta ? pMeta.shortTag : '—'}</div>
            </div>
          `;
        })
        .join('')
    : `<div style="grid-column:span 4;text-align:center;padding:12px;color:#fca5a5;font-weight:800;">MINIATURE KNOCKED OUT</div>`;

  const activePowers: PowerId[] = click
    ? ([click.speedPower, click.attackPower, click.defensePower, click.damagePower].filter(Boolean) as PowerId[])
    : [];

  const powersHtml = activePowers
    .map((pid) => {
      const m = POWERS[pid];
      const outwitted = !isPreview && isPowerOutwitted(state, fig, pid);
      return `
        <div class="power-row" style="${outwitted ? 'opacity:0.45;text-decoration:line-through;' : ''}">
          <span class="power-chip" style="background:${m.color};color:${m.textColor}">${m.shortTag}</span>
          <span><strong>${m.name}:</strong> ${m.description}</span>
        </div>
      `;
    })
    .join('');

  const dialSlotsHtml =
    (isOwned
      ? bp.dial.map((d, idx) => {
          const isCurrent = !fig.ko && idx === fig.clickIndex;
          const isPast = idx < fig.clickIndex || fig.ko;
          const isPrev = inspectedClickPreview === idx;
          return `<button class="dial-slot${isCurrent ? ' current' : ''}${isPast ? ' past' : ''}${isPrev ? ' previewing' : ''}" data-click-idx="${idx}" title="Peek Click #${d.clickNumber} (read-only)">${d.clickNumber}</button>`;
        })
      : bp.dial.map((d, idx) => {
          const isCurrent = !fig.ko && idx === fig.clickIndex;
          const isPast = idx < fig.clickIndex || fig.ko;
          return `<span class="dial-slot${isCurrent ? ' current' : ''}${isPast ? ' past' : ''}" style="cursor:default;opacity:${isCurrent ? '1' : isPast ? '0.35' : '0.45'}" title="${isCurrent ? `Opponent live Click #${d.clickNumber}` : isPast ? 'Damage taken' : 'Hidden opponent click'}">${isCurrent ? d.clickNumber : isPast ? '×' : '•'}</span>`;
        })
    ).join('') + `<span class="dial-slot ko-slot">KO</span>`;

  const dialLabelLeft = !isOwned
    ? `OPPONENT DIAL (Live Click #${Math.min(bp.dial.length, fig.clickIndex + 1)})`
    : isPreview
    ? `HEALTH DIAL (Peek #${displayIdx + 1} • Live #${Math.min(bp.dial.length, fig.clickIndex + 1)})`
    : `HEALTH DIAL (Live Click #${Math.min(bp.dial.length, fig.clickIndex + 1)})`;
  const dialLabelRight = !isOwned ? 'Read-only (hidden clicks)' : 'Tap # to peek only';

  const symBadges = [
    bp.cosmicEntity ? '✦ Power Cosmic' : '',
    hasFlight(fig) ? '✈ Fly' : '',
    indom ? '🛡 Indom' : '',
    isGiant(fig) ? '👊 Reach 2' : '',
    bp.targets > 1 ? `⚡${bp.targets}` : '',
  ]
    .filter(Boolean)
    .join(' • ');

  figureCard.innerHTML = `
    <div class="card-head">
      <div>
        <div class="card-name" style="color:${fig.team === 'heroes' ? '#93c5fd' : '#fca5a5'}">${fig.name}</div>
        <div class="card-meta">${bp.points}pt • Rng ${bp.range > 0 ? bp.range : 'Melee'}${symBadges ? ` • ${symBadges}` : ''}</div>
      </div>
      <span class="token-badge ${tokenClass}">${tokenText}</span>
    </div>
    <div class="stats-grid">${statsHtml}</div>
    <div class="power-list">${powersHtml || '<div class="power-row">No special powers on this click.</div>'}</div>
    <div class="dial-strip-wrap">
      <div class="dial-strip-label">
        <span>${dialLabelLeft}</span>
        <span>${dialLabelRight}</span>
      </div>
      <div class="dial-strip${bp.dial.length > 8 ? ' compact' : ''}">${dialSlotsHtml}</div>
    </div>
    <button id="btn-open-hero-card" class="btn-card-peek">🃏 Full Hero-Tabletop Card &amp; Abilities</button>
  `;

  const openCardBtn = figureCard.querySelector<HTMLButtonElement>('#btn-open-hero-card');
  if (openCardBtn) {
    openCardBtn.onclick = () => openHeroCardModal(fig.instanceId);
  }

  if (isOwned) {
    figureCard.querySelectorAll<HTMLButtonElement>('[data-click-idx]').forEach((btn) => {
      btn.onclick = () => {
        const idx = Number(btn.dataset.clickIdx);
        sound.playDialClick(false);
        inspectedClickPreview = idx === fig.clickIndex ? null : idx;
        renderFigureCard();
      };
    });
  }
}

function renderActionDock(): void {
  const fig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;
  const isAiTurn = state.mode === 'vs_ai' && state.activeTeam === 'villains';
  if (!fig || fig.ko || fig.team !== state.activeTeam || isAiTurn || state.winner) {
    actionDock.classList.add('hidden');
    return;
  }

  actionDock.classList.remove('hidden');
  actionDock.innerHTML = '';

  const canCosted = canFigureTakeCostedAction(state, fig) && !isAnimating;
  const willPush = fig.actionTokens === 1 && !isIndomitable(fig);
  const baRisk = needsBreakAway(state, fig);
  const stats = getEffectiveStats(state, fig);
  const bp = getBlueprint(fig);
  const closeTargets = getValidCloseTargets(state, fig);
  const adjTargets = getValidCloseTargets(state, fig, { ignoreGiantReach: true });
  const rangedTargets = getValidRangedTargets(state, fig);
  const maxTargets = getMaxTargets(fig);

  const addActionBtn = (opts: {
    label: string;
    sub: string;
    disabled: boolean;
    active?: boolean;
    isFree?: boolean;
    pushRisk?: boolean;
    extraClass?: string;
    onClick: () => void;
  }) => {
    const b = document.createElement('button');
    b.className = `act-btn${opts.active ? ' active' : ''}${opts.isFree ? ' free-power' : ''}${opts.pushRisk && !opts.disabled ? ' push-risk' : ''}${opts.extraClass ? ` ${opts.extraClass}` : ''}`;
    b.disabled = opts.disabled;
    b.innerHTML = `<strong>${opts.label}</strong><span>${opts.sub}</span>`;
    b.onclick = opts.onClick;
    actionDock.appendChild(b);
  };

  const renderExpertSplitSubbar = (kind: 'CCE' | 'RCE') => {
    const bar = document.createElement('div');
    bar.className = 'dock-subbar';
    bar.innerHTML = `<span class="dock-subbar-label">${kind} (+2 Split):</span>`;
    const choices: Array<{ id: ExpertSplit; label: string }> = [
      { id: 'balanced', label: '+1 ATK / +1 DMG' },
      { id: 'atk', label: '+2 ATK' },
      { id: 'dmg', label: '+2 DMG' },
    ];
    for (const ch of choices) {
      const chip = document.createElement('button');
      chip.className = `dock-chip${expertSplit === ch.id ? ' active' : ''}`;
      chip.textContent = ch.label;
      chip.onclick = () => {
        expertSplit = ch.id;
        sound.playUiSelect();
        renderActionDock();
      };
      bar.appendChild(chip);
    }
    actionDock.appendChild(bar);
  };

  // Combo follow-up step lock (Charge Attack: Close / Blades / Quake; Running Shot Attack: Blast / Energy Exp / Multi-Target)
  if (actionMode === 'charge_attack') {
    const hasBlades = hasActivePower(state, fig, 'blades');
    const hasQuake = hasActivePower(state, fig, 'quake');
    const closeTags = [
      hasActivePower(state, fig, 'super_strength') ? 'STR' : '',
      hasActivePower(state, fig, 'exploit_weakness') ? 'EXP' : '',
      hasActivePower(state, fig, 'close_expert') ? 'CCE' : '',
    ].filter(Boolean);
    addActionBtn({
      label: 'Close Strike',
      sub: closeTags.length ? `[${closeTags.join('+')}] Click foe` : 'Click adjacent foe',
      disabled: isAnimating || closeTargets.length === 0,
      active: !comboUseBlades,
      onClick: () => {
        comboUseBlades = false;
        setActionMode('charge_attack');
      },
    });
    if (hasBlades) {
      addActionBtn({
        label: 'Blades (1d6)',
        sub: hasActivePower(state, fig, 'exploit_weakness') ? '1d6 Penetrating' : 'Roll 1d6 Dmg',
        disabled: isAnimating || closeTargets.length === 0,
        active: comboUseBlades,
        extraClass: 'power-bcf',
        onClick: () => {
          comboUseBlades = true;
          setActionMode('charge_attack');
        },
      });
    }
    if (hasQuake && adjTargets.length > 0) {
      addActionBtn({
        label: 'Quake (AoE)',
        sub: `Hit all ${adjTargets.length} adj + KB`,
        disabled: isAnimating,
        extraClass: 'power-qke',
        onClick: async () => {
          const evts = resolveQuake(state, fig.instanceId, undefined, { isFree: true, fromComboAction: true });
          setActionMode('idle');
          await playAndSync(evts);
          await maybeAutoEndTurn();
        },
      });
    }
    addActionBtn({
      label: 'Skip Attack',
      sub: 'Finish Charge',
      disabled: isAnimating,
      onClick: async () => {
        const finishEvts = finishComboWithoutAttack(state, fig.instanceId);
        setActionMode('idle');
        await playAndSync(finishEvts);
        tabletop.syncFiguresFromState(state);
        await maybeAutoEndTurn();
      },
    });
    if (hasActivePower(state, fig, 'close_expert')) {
      renderExpertSplitSubbar('CCE');
    }
    return;
  }

  if (actionMode === 'running_shot_attack') {
    const hasEE = hasActivePower(state, fig, 'energy_explosion');
    const rangedTags = [
      hasActivePower(state, fig, 'psychic_blast') ? 'PSY' : '',
      hasActivePower(state, fig, 'ranged_expert') ? 'RCE' : '',
      maxTargets > 1 ? `⚡${maxTargets}` : '',
    ].filter(Boolean);
    addActionBtn({
      label: 'Ranged Blast',
      sub: rangedTags.length ? `[${rangedTags.join('+')}] Click foe` : 'Click foe in LoS',
      disabled: isAnimating || rangedTargets.length === 0,
      active: !comboUseEE,
      onClick: () => {
        comboUseEE = false;
        setActionMode('running_shot_attack');
      },
    });
    if (hasEE) {
      addActionBtn({
        label: 'Energy Exp',
        sub: '2 Dmg + 2 Adj Splash',
        disabled: isAnimating || rangedTargets.length === 0,
        active: comboUseEE,
        extraClass: 'power-eex',
        onClick: () => {
          comboUseEE = true;
          setActionMode('running_shot_attack');
        },
      });
    }
    if (selectedMultiTargets.length > 0) {
      addActionBtn({
        label: `Fire Now (${selectedMultiTargets.length})`,
        sub: 'Full dmg on locked',
        disabled: isAnimating,
        active: true,
        onClick: async () => {
          await fireRangedSelection(fig, [...selectedMultiTargets], true, comboUseEE);
        },
      });
    }
    addActionBtn({
      label: 'Skip Shot',
      sub: 'Finish Running Shot',
      disabled: isAnimating,
      onClick: async () => {
        const finishEvts = finishComboWithoutAttack(state, fig.instanceId);
        setActionMode('idle');
        await playAndSync(finishEvts);
        tabletop.syncFiguresFromState(state);
        await maybeAutoEndTurn();
      },
    });
    if (!comboUseEE && hasActivePower(state, fig, 'ranged_expert')) {
      renderExpertSplitSubbar('RCE');
    }
    return;
  }

  // Outwit Power Picker (choose exact visible power on enemy dial to shut down!)
  if (actionMode === 'outwit_power' && pendingOutwitTargetId) {
    const tgt = getFigure(state, pendingOutwitTargetId);
    const avail = tgt ? getOutwittablePowers(state, tgt) : [];
    const bar = document.createElement('div');
    bar.className = 'dock-subbar';
    bar.style.borderTop = 'none';
    bar.style.paddingTop = '0';
    bar.style.marginTop = '0';
    bar.innerHTML = `<span class="dock-subbar-label">OUTWIT ON ${tgt ? tgt.name.toUpperCase() : 'FOE'}:</span>`;
    for (const pid of avail) {
      const pm = POWERS[pid];
      const chip = document.createElement('button');
      chip.className = 'dock-chip';
      chip.style.background = pm.color;
      chip.style.color = pm.textColor;
      chip.style.borderColor = 'rgba(255,255,255,0.45)';
      chip.textContent = `${pm.shortTag} ${pm.name}`;
      chip.onclick = async () => {
        const evts = resolveOutwit(state, fig.instanceId, pendingOutwitTargetId!, pid);
        setActionMode('idle');
        await playAndSync(evts);
        await maybeAutoEndTurn({ afterFreePower: true });
      };
      bar.appendChild(chip);
    }
    const cancel = document.createElement('button');
    cancel.className = 'dock-chip';
    cancel.textContent = 'Cancel';
    cancel.onclick = () => setActionMode('outwit_target');
    bar.appendChild(cancel);
    actionDock.appendChild(bar);
    return;
  }

  // 1. Move (Phase / Leap / Fly / Walk + Break Away 4+ & Push indicators)
  const moveLabel = hasActivePower(state, fig, 'phasing')
    ? 'Phase Move'
    : hasActivePower(state, fig, 'leap_climb')
    ? 'Leap Move'
    : hasFlight(fig)
    ? 'Fly Move'
    : 'Move';
  const moveSubParts = [`Spd ${stats.speed}`];
  if (baRisk) moveSubParts.push('Break 4+');
  if (willPush) moveSubParts.push('PUSH!');
  addActionBtn({
    label: moveLabel,
    sub: moveSubParts.join(' • '),
    disabled: !canCosted,
    active: actionMode === 'move',
    pushRisk: willPush,
    onClick: () => setActionMode(actionMode === 'move' ? 'idle' : 'move'),
  });

  // 2. Charge (Move half + Free Close / Blades / Quake!)
  if (hasActivePower(state, fig, 'charge')) {
    const chgExtras = hasActivePower(state, fig, 'quake') ? '+ Strike/Quake' : '+ Strike';
    addActionBtn({
      label: 'Charge',
      sub: `Move ${Math.ceil(stats.speed / 2)} ${chgExtras}${baRisk ? ' • 4+' : ''}`,
      disabled: !canCosted,
      active: actionMode === 'charge_move',
      pushRisk: willPush,
      onClick: () => setActionMode(actionMode === 'charge_move' ? 'idle' : 'charge_move'),
    });
  }

  // 3. Running Shot (Move half + Free Ranged / Energy Explosion!)
  if (hasActivePower(state, fig, 'running_shot') && bp.range > 0) {
    addActionBtn({
      label: 'Running Shot',
      sub: `Move ${Math.ceil(stats.speed / 2)} + Blast${baRisk ? ' • 4+' : ''}`,
      disabled: !canCosted,
      active: actionMode === 'running_shot_move',
      pushRisk: willPush,
      onClick: () => setActionMode(actionMode === 'running_shot_move' ? 'idle' : 'running_shot_move'),
    });
  }

  // 4. Standard Close Attack (shows active STR / EXP / CCE / Giant Reach tags!)
  const closeModTags = [
    hasActivePower(state, fig, 'super_strength') ? 'STR' : '',
    hasActivePower(state, fig, 'exploit_weakness') ? 'EXP' : '',
    hasActivePower(state, fig, 'close_expert') ? 'CCE' : '',
    getCloseReach(fig) > 1 ? 'Rch 2' : '',
  ].filter(Boolean);
  addActionBtn({
    label: 'Close Attack',
    sub:
      closeTargets.length > 0
        ? `${closeModTags.length ? `[${closeModTags.join('+')}] ` : ''}${closeTargets.length} in reach`
        : getCloseReach(fig) > 1
        ? 'No foes ≤2'
        : 'No adj foes',
    disabled: !canCosted || closeTargets.length === 0,
    active: actionMode === 'close_attack',
    pushRisk: willPush,
    onClick: () => setActionMode(actionMode === 'close_attack' ? 'idle' : 'close_attack'),
  });

  // 4b. Blades / Claws / Fangs (Optional 1d6 Close Attack button when on current click!)
  if (hasActivePower(state, fig, 'blades')) {
    const penTag = hasActivePower(state, fig, 'exploit_weakness') ? ' • Pen' : '';
    addActionBtn({
      label: 'Blades (1d6)',
      sub: closeTargets.length > 0 ? `Roll 1d6${penTag}` : 'No adj foes',
      disabled: !canCosted || closeTargets.length === 0,
      active: actionMode === 'blades_attack',
      pushRisk: willPush,
      extraClass: 'power-bcf',
      onClick: () => setActionMode(actionMode === 'blades_attack' ? 'idle' : 'blades_attack'),
    });
  }

  // 5. Standard Ranged Blast (shows active PSY / RCE / Multi-Target tags!)
  if (bp.range > 0) {
    const rangedModTags = [
      hasActivePower(state, fig, 'psychic_blast') ? 'PSY' : '',
      hasActivePower(state, fig, 'ranged_expert') ? 'RCE' : '',
      maxTargets > 1 ? `⚡${maxTargets}` : '',
    ].filter(Boolean);
    addActionBtn({
      label: 'Ranged Blast',
      sub:
        rangedTargets.length > 0
          ? `${rangedModTags.length ? `[${rangedModTags.join('+')}] ` : ''}${rangedTargets.length} in LoS`
          : `Rng ${bp.range}`,
      disabled: !canCosted || rangedTargets.length === 0,
      active: actionMode === 'ranged_attack',
      pushRisk: willPush,
      onClick: () => setActionMode(actionMode === 'ranged_attack' ? 'idle' : 'ranged_attack'),
    });
  }

  // 5b. Energy Explosion (Distinct AoE Ranged Action when on current click!)
  if (bp.range > 0 && hasActivePower(state, fig, 'energy_explosion')) {
    addActionBtn({
      label: 'Energy Exp',
      sub: rangedTargets.length > 0 ? `2 Dmg + 2 Splash${maxTargets > 1 ? ` • ⚡${maxTargets}` : ''}` : `Rng ${bp.range}`,
      disabled: !canCosted || rangedTargets.length === 0,
      active: actionMode === 'energy_explosion_attack',
      pushRisk: willPush,
      extraClass: 'power-eex',
      onClick: () => setActionMode(actionMode === 'energy_explosion_attack' ? 'idle' : 'energy_explosion_attack'),
    });
  }

  // 6. Quake Power Action (adjacent same-elevation foes!)
  if (hasActivePower(state, fig, 'quake')) {
    addActionBtn({
      label: 'Quake',
      sub: adjTargets.length > 0 ? `AoE ${adjTargets.length} adj + KB` : 'No adj foes',
      disabled: !canCosted || adjTargets.length === 0,
      pushRisk: willPush,
      extraClass: 'power-qke',
      onClick: async () => {
        const evts = resolveQuake(state, fig.instanceId);
        setActionMode('idle');
        await playAndSync(evts);
        await maybeAutoEndTurn();
      },
    });
  }

  // 7. Free Powers: Poison, Perplex (full 4-stat picker!), Outwit (power picker!)
  if (hasActivePower(state, fig, 'poison')) {
    addActionBtn({
      label: 'Poison',
      sub: fig.actedThisTurn ? 'Before moving' : 'FREE • 1 Adj Dmg',
      disabled: isAnimating || fig.poisonUsedThisTurn || fig.actedThisTurn || adjTargets.length === 0,
      isFree: true,
      onClick: async () => {
        const evts = resolvePoison(state, fig.instanceId);
        setActionMode('idle');
        await playAndSync(evts);
        await maybeAutoEndTurn({ afterFreePower: true });
      },
    });
  }

  if (hasActivePower(state, fig, 'perplex')) {
    addActionBtn({
      label: 'Perplex',
      sub: fig.freePowerUsedThisTurn ? 'Used' : 'FREE • ±1 Stat',
      disabled: isAnimating || fig.freePowerUsedThisTurn,
      active: actionMode === 'perplex_target',
      isFree: true,
      onClick: () => setActionMode(actionMode === 'perplex_target' ? 'idle' : 'perplex_target'),
    });
  }

  if (hasActivePower(state, fig, 'outwit')) {
    const outwitTargets = getValidOutwitTargets(state, fig);
    addActionBtn({
      label: 'Outwit',
      sub: outwitTargets.length > 0 ? 'FREE • Pick Power' : 'No LoS',
      disabled: isAnimating || fig.freePowerUsedThisTurn || outwitTargets.length === 0,
      active: actionMode === 'outwit_target',
      isFree: true,
      onClick: () => setActionMode(actionMode === 'outwit_target' ? 'idle' : 'outwit_target'),
    });
  }

  // Fire Now button when Multi-Target has 1st target locked
  if (
    selectedMultiTargets.length > 0 &&
    (actionMode === 'ranged_attack' || actionMode === 'energy_explosion_attack')
  ) {
    addActionBtn({
      label: `Fire Now (${selectedMultiTargets.length})`,
      sub: 'Full dmg on locked',
      disabled: isAnimating,
      active: true,
      onClick: async () => {
        await fireRangedSelection(fig, [...selectedMultiTargets], false, actionMode === 'energy_explosion_attack');
      },
    });
  }

  // Inline sub-bars for Perplex (±SPD/ATK/DEF/DMG) and CCE/RCE (+2 split)
  if (actionMode === 'perplex_target') {
    const pEnemyTargets = getValidSupportTargets(state, fig, true);
    const bar = document.createElement('div');
    bar.className = 'dock-subbar';
    bar.innerHTML = `<span class="dock-subbar-label">STAT:</span>`;
    const statsList: StatKey[] = ['speed', 'attack', 'defense', 'damage'];
    const labels: Record<StatKey, string> = { speed: 'SPD', attack: 'ATK', defense: 'DEF', damage: 'DMG' };
    for (const st of statsList) {
      const b = document.createElement('button');
      b.className = `dock-chip buff${perplexSelection.delta > 0 && perplexSelection.stat === st ? ' active' : ''}`;
      b.textContent = `+${labels[st]}`;
      b.onclick = () => {
        perplexSelection = { stat: st, delta: 1 };
        setActionMode('perplex_target');
      };
      bar.appendChild(b);
    }
    for (const st of statsList) {
      const b = document.createElement('button');
      b.className = `dock-chip debuff${perplexSelection.delta < 0 && perplexSelection.stat === st ? ' active' : ''}`;
      b.disabled = pEnemyTargets.length === 0;
      b.style.opacity = b.disabled ? '0.35' : '1';
      b.textContent = `-${labels[st]}`;
      b.onclick = () => {
        perplexSelection = { stat: st, delta: -1 };
        setActionMode('perplex_target');
      };
      bar.appendChild(b);
    }
    actionDock.appendChild(bar);
  } else if (
    (actionMode === 'close_attack' || actionMode === 'blades_attack') &&
    hasActivePower(state, fig, 'close_expert')
  ) {
    renderExpertSplitSubbar('CCE');
  } else if (actionMode === 'ranged_attack' && hasActivePower(state, fig, 'ranged_expert')) {
    renderExpertSplitSubbar('RCE');
  }
}

function renderModeBanner(): void {
  const activeFig = selectedFigureId ? getFigure(state, selectedFigureId) : undefined;
  const baNote = activeFig && needsBreakAway(state, activeFig) ? ' • ENGAGED: Roll 4–6 to Break Away!' : '';
  const multiNote =
    activeFig && getMaxTargets(activeFig) >= 2 && validTargetIds.size >= 2
      ? selectedMultiTargets.length > 0
        ? `TARGET ${selectedMultiTargets.length}/${getMaxTargets(activeFig)} LOCKED — Click 2nd foe to split damage, or click Fire Now!`
        : `Click up to ${getMaxTargets(activeFig)} enemies in LoS (click 1st twice for full single-target damage)!`
      : null;

  const hints: Partial<Record<ActionMode, string>> = {
    move: `Select a glowing square to move${baNote} (Esc to cancel)`,
    charge_move: `CHARGE: Green = Strike/Quake in reach • Blue = Move only${baNote}`,
    charge_attack: comboUseBlades
      ? 'CHARGE BLADES (1d6): Click a pulsing enemy to roll 1d6 damage!'
      : 'CHARGE STRIKE: Click a pulsing enemy for your FREE Close Attack (or choose Blades/Quake below)!',
    running_shot_move: `RUNNING SHOT: Green = Clear Shot • Amber = Hindered (+1 DEF) • Blue = Move only${baNote}`,
    running_shot_attack:
      multiNote ??
      (comboUseEE
        ? 'RUNNING SHOT ENERGY EXPLOSION: Click target in LoS for 2 Dmg + 2 Adj Splash!'
        : 'RUNNING SHOT: Click a target enemy in Line of Sight for your FREE Ranged Blast!'),
    close_attack: 'CLOSE ATTACK: Click a pulsing enemy in reach to clash!',
    blades_attack: 'BLADES / CLAWS / FANGS: Click a pulsing enemy to roll 1d6 damage on hit!',
    ranged_attack: multiNote ?? 'RANGED ATTACK: Hover enemies to check 3D Line of Sight, click to fire!',
    energy_explosion_attack:
      multiNote ?? 'ENERGY EXPLOSION: Click target in LoS — 2 energy dmg + 2 splash to all adjacent enemies!',
    perplex_target:
      perplexSelection.delta > 0
        ? `PERPLEX (+1 ${perplexSelection.stat.toUpperCase()}): Click any ally or self within 6 squares & LoS!`
        : `PERPLEX (-1 ${perplexSelection.stat.toUpperCase()}): Click an enemy within 6 squares & LoS!`,
    outwit_target: 'OUTWIT: Click an enemy within 6 squares & LoS to pick which power to shut down!',
    outwit_power: 'OUTWIT: Choose which active power to shut down in the dock below!',
  };

  const msg = autoEndingTurn
    ? autoEndReason === 'rest'
      ? 'SURVIVING HEROES RESTING — CLEARING TOKENS...'
      : 'ALL MOVES COMPLETE — PASSING TURN...'
    : state.mode === 'vs_ai' && state.activeTeam === 'villains' && !state.winner
    ? 'MASTERS OF DOOM AI IS COMMANDING ITS MINIATURES...'
    : hints[actionMode];

  if (msg) {
    modeBanner.textContent = msg;
    modeBanner.classList.remove('hidden');
  } else {
    modeBanner.classList.add('hidden');
  }
}

function syncTopBarOffset(): void {
  if (topBar.classList.contains('hidden')) return;
  const rect = topBar.getBoundingClientRect();
  if (rect.height > 0) {
    document.documentElement.style.setProperty('--top-bar-bottom', `${Math.ceil(rect.bottom)}px`);
  }
}

if (typeof ResizeObserver !== 'undefined') {
  new ResizeObserver(() => syncTopBarOffset()).observe(topBar);
}

function renderHud(): void {
  if (!matchStarted) return;

  renderSquadStrip(heroesStrip, 'heroes');
  renderSquadStrip(villainsStrip, 'villains');
  syncTopBarOffset();

  const teamLabel =
    state.mode === 'hotseat'
      ? state.activeTeam === 'heroes'
        ? 'PLAYER 1'
        : 'PLAYER 2'
      : state.activeTeam === 'heroes'
      ? 'YOUR SQUAD'
      : 'RIVAL AI';
  turnTitle.textContent = `TURN ${state.turnNumber} • ${teamLabel}`;
  turnTitle.className = `turn-title ${state.activeTeam}`;

  const totalPips = Math.max(state.actionsRemaining, getTeamTurnActionLimit(state));
  if (totalPips <= 6) {
    actionPipsEl.innerHTML =
      '<span>ACTIONS:</span>' +
      Array.from({ length: totalPips }, (_, idx) => {
        return `<span class="act-pip${idx < state.actionsRemaining ? '' : ' used'}"></span>`;
      }).join('');
  } else {
    actionPipsEl.innerHTML = `<span>ACTIONS:</span><span class="act-count-pill">⚡ ${state.actionsRemaining} / ${totalPips}</span>`;
  }

  const isAiTurn = state.mode === 'vs_ai' && state.activeTeam === 'villains';
  btnEndTurn.disabled = isAnimating || isAiTurn || Boolean(state.winner) || isComboLocked();

  renderFigureCard();
  renderActionDock();
  renderModeBanner();

  combatLogList.innerHTML = state.log
    .slice(0, 14)
    .map((line) => `<div class="log-entry">${line}</div>`)
    .join('');
}

function showVictoryModal(): void {
  if (!state.winner) return;
  const heroWin = state.winner === 'heroes';
  victoryTitle.textContent =
    state.mode === 'hotseat'
      ? heroWin
        ? 'PLAYER 1 VICTORIOUS!'
        : 'PLAYER 2 VICTORIOUS!'
      : heroWin
      ? 'VICTORY! YOUR SQUAD WINS!'
      : 'RIVAL AI CONQUERS!';
  victoryTitle.style.color = heroWin ? '#60a5fa' : '#f87171';
  victorySub.textContent = `Decided in Turn ${state.turnNumber}.`;
  btnRematch.innerHTML =
    state.mode === 'hotseat'
      ? '<strong>Rematch 2P Hotseat</strong>'
      : '<strong>Rematch vs AI</strong>';
  victoryOverlay.classList.remove('hidden');
}

function openHeroCardModal(figureId?: string | null): void {
  const targetFig =
    (figureId ? getFigure(state, figureId) : undefined) ??
    (selectedFigureId ? getFigure(state, selectedFigureId) : undefined) ??
    state.figures[0];
  if (!targetFig) return;
  heroCardModalFigId = targetFig.instanceId;
  sound.playUiSelect();
  renderHeroCardModal();
  heroCardModal.classList.remove('hidden');
}

function closeHeroCardModal(): void {
  heroCardModalFigId = null;
  heroCardModal.classList.add('hidden');
}

function renderHeroCardModal(): void {
  if (!heroCardModalFigId) return;
  const fig = getFigure(state, heroCardModalFigId) ?? state.figures[0];
  if (!fig) return;
  const bp = getBlueprint(fig);
  const isOwned = state.mode === 'vs_ai' ? fig.team === 'heroes' : fig.team === state.activeTeam;
  const liveClick = getCurrentClick(fig);
  const eff = getEffectiveStats(state, fig);
  const cardPowers = getCardPowers(bp);
  const livePowerSet = new Set<PowerId>(
    liveClick
      ? ([liveClick.speedPower, liveClick.attackPower, liveClick.defensePower, liveClick.damagePower].filter(
          Boolean,
        ) as PowerId[])
      : [],
  );

  // Quick-switch roster bar for ALL 6 heroes in the match (Your Team + Enemy Team!)
  hcModalRosterTabs.innerHTML = state.figures
    .map((f) => {
      const fbp = getBlueprint(f);
      const isAct = f.instanceId === fig.instanceId;
      const teamColor = f.team === 'heroes' ? '#60a5fa' : '#f87171';
      return `<button class="hc-roster-tab${isAct ? ' active' : ''}${f.ko ? ' ko' : ''}" data-modal-fig="${f.instanceId}">
        <span style="width:7px;height:7px;border-radius:50%;background:${teamColor};display:inline-block"></span>
        <span>${fbp.name}</span>
      </button>`;
    })
    .join('');

  hcModalRosterTabs.querySelectorAll<HTMLButtonElement>('[data-modal-fig]').forEach((btn) => {
    btn.onclick = () => {
      heroCardModalFigId = btn.dataset.modalFig!;
      renderHeroCardModal();
    };
  });

  const statCells = liveClick
    ? [
        { k: 'SPD', val: eff.speed, mod: eff.modifiers.speed, p: liveClick.speedPower },
        { k: 'ATK', val: eff.attack, mod: eff.modifiers.attack, p: liveClick.attackPower },
        { k: 'DEF', val: eff.defense, mod: eff.modifiers.defense, p: liveClick.defensePower },
        { k: 'DMG', val: eff.damage, mod: eff.modifiers.damage, p: liveClick.damagePower },
      ]
    : [];

  const statsRowHtml = liveClick
    ? statCells
        .map((c) => {
          const pm = c.p ? POWERS[c.p] : null;
          const out = c.p ? isPowerOutwitted(state, fig, c.p) : false;
          const modStr = c.mod !== 0 ? ` (${c.mod > 0 ? '+' : ''}${c.mod})` : '';
          return `<div class="hc-card-stat${out ? ' outwitted' : ''}" style="background:${pm ? pm.color : '#e2e8f0'};color:${pm ? pm.textColor : '#0f172a'}">
            <div class="hc-card-stat-l">${c.k}</div>
            <div class="hc-card-stat-v">${c.val}${modStr}</div>
            <div class="hc-card-stat-p">${pm ? pm.shortTag : '—'}</div>
          </div>`;
        })
        .join('')
    : `<div style="grid-column:span 4;text-align:center;padding:12px;color:#fca5a5;font-weight:900">KNOCKED OUT</div>`;

  const abilitiesHtml = cardPowers
    .map(({ powerId, clicks }) => {
      const pm = POWERS[powerId];
      const isLive = !fig.ko && livePowerSet.has(powerId);
      const isOut = isLive && isPowerOutwitted(state, fig, powerId);
      const statusPill = isOut
        ? `<span class="hc-power-status-pill outwitted">OUTWITTED</span>`
        : isLive
        ? `<span class="hc-power-status-pill live">ACTIVE NOW</span>`
        : isOwned
        ? `<span class="hc-power-status-pill other">Click${clicks.length > 1 ? 's' : ''} ${clicks.join(',')}</span>`
        : `<span class="hc-power-status-pill other">CARD ABILITY</span>`;
      return `<div class="hc-ability-item" style="${isOut ? 'opacity:0.55;text-decoration:line-through;' : ''}">
        <span class="power-chip" style="background:${pm.color};color:${pm.textColor}">${pm.shortTag}</span>
        <div style="flex:1"><strong>${pm.name}:</strong> ${pm.description}</div>
        ${statusPill}
      </div>`;
    })
    .join('');

  const dialSectionHtml = isOwned
    ? `<div style="font-size:10px;font-weight:800;letter-spacing:0.08em;color:#94a3b8;margin-bottom:5px">FULL HEALTH DIAL (YOUR SQUAD • LIVE CLICK #${fig.ko ? 'KO' : fig.clickIndex + 1})</div>
       <div class="hc-modal-dial-table">
         ${bp.dial
           .map((d, idx) => {
             const isLive = !fig.ko && idx === fig.clickIndex;
             const isPast = fig.ko || idx < fig.clickIndex;
             return `<div class="hc-modal-click-col${isLive ? ' live' : ''}${isPast ? ' past' : ''}">
               <div style="font-weight:900;color:${isLive ? '#38bdf8' : '#cbd5e1'}">#${d.clickNumber}</div>
               <div style="font-size:10px;margin-top:2px">${d.speed}/${d.attack}/${d.defense}/${d.damage}</div>
             </div>`;
           })
           .join('')}
       </div>`
    : `<div style="font-size:11px;color:#fca5a5;background:rgba(127,29,29,0.22);border:1px solid rgba(248,113,113,0.3);border-radius:10px;padding:8px 10px">
         <strong>ENEMY DIAL (READ-ONLY):</strong> Currently on <strong>${fig.ko ? 'KO' : `Click #${fig.clickIndex + 1}`}</strong> • ${fig.actionTokens}/2 Action Tokens. All card abilities are shown above; future dial clicks remain hidden like tabletop Hero-Tabletop.
       </div>`;

  const ownerBadge = isOwned ? 'YOUR TEAM' : 'ENEMY CARD • READ-ONLY';
  const ownerColor = fig.team === 'heroes' ? '#3b82f6' : '#ef4444';

  hcModalCardBody.innerHTML = `
    <div style="border-radius:14px;overflow:hidden;border:1.5px solid ${bp.accentColor}">
      <div class="hc-card-banner" style="background:linear-gradient(135deg, ${bp.accentColor}dd, ${bp.secondaryColor}99)">
        <div class="hc-card-title-group">
          <div class="hc-card-num">#${bp.collectorNumber} • ${ownerBadge}</div>
          <div class="hc-card-name">${bp.name}</div>
          <div class="hc-card-sub">${bp.title}</div>
        </div>
        <div class="hc-card-pills">
          <span class="hc-pts-badge">${bp.points} PTS</span>
          <span class="hc-rng-badge">RNG ${bp.range > 0 ? `${bp.range} ⚡${bp.targets}` : 'MELEE'} • ${bp.dial.length} CLICKS</span>
        </div>
      </div>
      <div class="hc-card-body" style="background:rgba(11,16,28,0.92)">
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:10.5px;font-weight:800;color:${ownerColor}">
          <span>LIVE COMBAT STATS (CLICK ${fig.ko ? 'KO' : `#${fig.clickIndex + 1}`})</span>
          <span>${fig.actionTokens}/2 ACTION TOKENS</span>
        </div>
        <div class="hc-card-stats-row">${statsRowHtml}</div>
        <div class="hc-card-flavor">"${bp.flavor}"</div>
        <div style="font-size:10px;font-weight:800;letter-spacing:0.08em;color:#94a3b8;margin-top:2px">HERO-TABLETOP POWERS &amp; ABILITIES</div>
        <div class="hc-card-abilities" style="max-height:240px">${abilitiesHtml}</div>
        ${dialSectionHtml}
      </div>
    </div>
  `;
}

function syncAutoRotateButton(): void {
  const on = tabletop.getShowcaseState().autoRotate;
  btnAutoRotate.classList.toggle('active', on);
  btnAutoRotate.textContent = on ? '⟳ Auto' : '⏸ Auto';
}

function syncSceneryButtons(): void {
  btnScenery.classList.toggle('active', sceneryEnabled);
  btnScenery.textContent = sceneryEnabled ? '🕯️ Room' : '🪵 Table';
  btnScenery.title = sceneryEnabled
    ? 'Cozy Library Room Scenery ON (click to switch to clean table only)'
    : 'Cozy Library Room Scenery OFF (click to enable dimly lit library room)';
  btnHudScenery.classList.toggle('active', sceneryEnabled);
  btnHudScenery.title = btnScenery.title;
}

function setSceneryPreference(enabled: boolean): void {
  sceneryEnabled = enabled;
  tabletop.setSceneryEnabled(enabled);
  try {
    window.localStorage.setItem('ht_scenery', enabled ? '1' : '0');
  } catch {
    // ignore storage errors
  }
  syncSceneryButtons();
}
syncSceneryButtons();

function drawArenaBlueprint(mapId: MapId): void {
  const m = getMapDefinition(mapId);
  const ctx = arenaBlueprintCanvas.getContext('2d');
  if (!ctx) return;
  const cw = arenaBlueprintCanvas.width;
  const ch = arenaBlueprintCanvas.height;
  ctx.clearRect(0, 0, cw, ch);

  const bgPalette: Record<MapId, string> = {
    savage_land: '#1e321a',
    sakaar_arena: '#362616',
    the_raft: '#1a232e',
    knowhere_docks: '#17132a',
    atlantis_reef: '#0c2c38',
    jotunheim_spire: '#17293b',
    madripoor_market: '#191329',
    midtown_subway: '#1f2320',
    quantum_realm: '#1d1033',
    cairo_ziggurat: '#3a2b17',
    alley: '#1c1917',
    manhattan: '#1e293b',
    helicarrier: '#0f2438',
    latveria: '#0d261f',
    nexus: '#1e1635',
    stark_plaza: '#132238',
    asgard_bifrost: '#1c1938',
    wakanda_basin: '#211634',
    danger_room: '#1a2230',
    titan_crater: '#2d1617',
  };
  ctx.fillStyle = bgPalette[mapId] ?? '#111827';
  ctx.fillRect(0, 0, cw, ch);

  const pad = 8;
  const cell = Math.min((cw - pad * 2) / m.width, (ch - pad * 2) / m.height);
  const ox = Math.floor((cw - cell * m.width) * 0.5);
  const oy = Math.floor((ch - cell * m.height) * 0.5);

  ctx.fillStyle = 'rgba(239, 68, 68, 0.22)';
  ctx.fillRect(ox, oy, cell * m.width, cell);
  ctx.fillStyle = 'rgba(59, 130, 246, 0.22)';
  ctx.fillRect(ox, oy + cell * (m.height - 1), cell * m.width, cell);

  ctx.strokeStyle = 'rgba(148, 163, 184, 0.22)';
  ctx.lineWidth = 1;
  for (let x = 0; x <= m.width; x++) {
    ctx.beginPath();
    ctx.moveTo(ox + x * cell, oy);
    ctx.lineTo(ox + x * cell, oy + m.height * cell);
    ctx.stroke();
  }
  for (let y = 0; y <= m.height; y++) {
    ctx.beginPath();
    ctx.moveTo(ox, oy + y * cell);
    ctx.lineTo(ox + m.width * cell, oy + y * cell);
    ctx.stroke();
  }

  for (const [x, y] of m.lava ?? []) {
    ctx.fillStyle = m.chasmColor ?? 'rgba(249, 115, 22, 0.92)';
    ctx.fillRect(ox + x * cell + 0.8, oy + y * cell + 0.8, cell - 1.6, cell - 1.6);
  }
  for (const [x, y] of m.hindering) {
    ctx.fillStyle = 'rgba(34, 197, 94, 0.72)';
    ctx.fillRect(ox + x * cell + 1.5, oy + y * cell + 1.5, cell - 3, cell - 3);
  }
  for (const [x, y] of m.elevated) {
    ctx.fillStyle = 'rgba(245, 158, 11, 0.88)';
    ctx.fillRect(ox + x * cell + 1, oy + y * cell + 1, cell - 2, cell - 2);
  }
  for (const [x, y] of m.elevated2 ?? []) {
    ctx.fillStyle = 'rgba(254, 240, 138, 0.96)';
    ctx.fillRect(ox + x * cell + 0.8, oy + y * cell + 0.8, cell - 1.6, cell - 1.6);
  }
  for (const [x, y] of m.blocking) {
    ctx.fillStyle = 'rgba(239, 68, 68, 0.9)';
    ctx.fillRect(ox + x * cell + 1.5, oy + y * cell + 1.5, cell - 3, cell - 3);
  }
  for (const tp of m.teleporters ?? []) {
    ctx.strokeStyle = tp.color ?? '#22d3ee';
    ctx.lineWidth = 2;
    for (const [x, y] of [tp.a, tp.b]) {
      ctx.beginPath();
      ctx.arc(ox + (x + 0.5) * cell, oy + (y + 0.5) * cell, Math.max(2.6, cell * 0.36), 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  for (const sp of m.heroSpawns) {
    ctx.fillStyle = '#60a5fa';
    ctx.beginPath();
    ctx.arc(ox + (sp.x + 0.5) * cell, oy + (sp.y + 0.5) * cell, Math.max(2.6, cell * 0.28), 0, Math.PI * 2);
    ctx.fill();
  }
  for (const sp of m.villainSpawns) {
    ctx.fillStyle = '#f87171';
    ctx.beginPath();
    ctx.arc(ox + (sp.x + 0.5) * cell, oy + (sp.y + 0.5) * cell, Math.max(2.6, cell * 0.28), 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.strokeStyle = m.trimColor;
  ctx.lineWidth = 2;
  ctx.strokeRect(ox, oy, cell * m.width, cell * m.height);
}

function getSquadPoints(ids: readonly string[]): number {
  return ids.reduce((s, id) => s + (ROSTER[id]?.points ?? 0), 0);
}

function isSquadValid(ids: readonly string[], limit: number): boolean {
  return ids.length >= 1 && getSquadPoints(ids) <= limit;
}

function populateBudgetSelect(sel: HTMLSelectElement): void {
  const opts: string[] = [];
  for (let p = MIN_TEAM_POINTS; p <= MAX_TEAM_POINTS; p += TEAM_POINT_STEP) {
    opts.push(`<option value="${p}">${p}pt</option>`);
  }
  sel.innerHTML = opts.join('');
}
populateBudgetSelect(selectP1Pts);
populateBudgetSelect(selectP2Pts);

function refreshAiPreviewSquad(): void {
  const pick = chooseAiSquad(selectedHeroes, {
    targetPoints: villainPointLimit,
    prevEnemyIds: lastAiEnemyIds,
  });
  selectedVillains = pick.ids;
  enemyStrategyLabel = `${pick.strategyLabel} • ${pick.totalPoints}/${villainPointLimit}pt`;
}

function setTeamPointLimit(team: 'heroes' | 'villains', nextLimit: number): void {
  const clamped = clampTeamPoints(nextLimit);
  if (syncTeamBudgets) {
    heroPointLimit = clamped;
    villainPointLimit = clamped;
  } else if (team === 'heroes') {
    heroPointLimit = clamped;
  } else {
    villainPointLimit = clamped;
  }
  if (aiDynamicEnemy) {
    refreshAiPreviewSquad();
  }
  sound.playUiSelect();
  renderSquadDraft();
  if (studioStep === 'arena') {
    renderArenaMatchupSummary();
    refreshPreviewDiorama();
  } else {
    scheduleBackgroundArenaPrewarm(380);
  }
}

function renderArenaMatchupSummary(): void {
  const hPts = getSquadPoints(selectedHeroes);
  const vPts = getSquadPoints(selectedVillains);
  const p1Names = `${selectedHeroes.map((id) => ROSTER[id]?.name ?? id).join(' • ')} (${hPts}/${heroPointLimit}pt)`;
  const p2Text = aiDynamicEnemy
    ? `🤖 Enemy AI (${enemyStrategyLabel})`
    : `${selectedVillains.map((id) => ROSTER[id]?.name ?? id).join(' • ')} (${vPts}/${villainPointLimit}pt)`;
  arenaMatchupSummary.innerHTML = `
    <span class="matchup-team-p1">${p1Names}</span>
    <span class="matchup-vs">VS</span>
    <span class="matchup-team-p2">${p2Text}</span>
  `;
}

function syncStudioViewportFraming(resetArenaDist = false): void {
  if (!assetsLoaded || startOverlay.classList.contains('hidden')) return;
  const vpRect = viewportEl.getBoundingClientRect();
  if (vpRect.width <= 0 || vpRect.height <= 0) return;

  if (studioStep === 'heroes') {
    const r = studio3dStage.getBoundingClientRect();
    if (r.height > 40) {
      const cyRatio = (r.top - vpRect.top + r.height * 0.48) / vpRect.height;
      tabletop.setShowcaseCenterYRatio(cyRatio);
    }
  } else {
    const r = arenaPreviewStage.getBoundingClientRect();
    if (r.width > 120 && r.height > 120) {
      tabletop.setArenaPreviewFraming(
        {
          cx: r.left - vpRect.left + r.width * 0.5,
          cy: r.top - vpRect.top + r.height * 0.57,
          width: r.width,
          height: r.height,
        },
        resetArenaDist,
      );
    }
  }
}

function setStudioStep(step: 'heroes' | 'arena'): void {
  const readyP1 = isSquadValid(selectedHeroes, heroPointLimit);
  const readyP2 = aiDynamicEnemy || isSquadValid(selectedVillains, villainPointLimit);
  if (step === 'arena' && (!readyP1 || !readyP2)) return;

  studioStep = step;
  const isArena = step === 'arena';
  studioScreenHeroes.classList.toggle('hidden', isArena);
  studioScreenArena.classList.toggle('hidden', !isArena);
  startOverlay.classList.toggle('arena-mode', isArena);
  heroStepPresets.classList.toggle('hidden', isArena);

  btnStepHeroes.classList.toggle('active', !isArena);
  btnStepHeroes.classList.toggle('done', isArena);
  btnStepHeroes.setAttribute('aria-selected', String(!isArena));
  btnStepArena.classList.toggle('active', isArena);
  btnStepArena.setAttribute('aria-selected', String(isArena));

  btnStageHero.textContent = isArena ? '🏙️ 3D' : '🧍 3D';
  btnStageHero.title = isArena ? 'Reset 3D Arena camera' : 'Reset 3D Hero angle';
  btnScenery.classList.toggle('hidden', !isArena);
  syncSceneryButtons();

  if (isArena) {
    renderMapPicker();
    renderArenaMatchupSummary();
  }
  updateStudio3DStage(true);
}

let studioStageReqSeq = 0;
let showcaseFetchInFlightBpId: string | null = null;

function setFocusedCardIndex(idx: number): void {
  const count: number = ALL_ROSTER_IDS.length;
  if (!Number.isFinite(idx) || count <= 0) return;
  focusedCardIdx = ((Math.trunc(idx) % count) + count) % count;
}

function focusHeroById(bpId: string | undefined): void {
  if (!bpId) return;
  const idx = ALL_ROSTER_IDS.indexOf(bpId as (typeof ALL_ROSTER_IDS)[number]);
  if (idx >= 0) focusedCardIdx = idx;
}

function updateStudio3DStage(resetArenaDist = false): void {
  if (!assetsLoaded) return;
  const overlayVisible = !startOverlay.classList.contains('hidden');
  syncAutoRotateButton();

  if (!overlayVisible) {
    showcaseFetchInFlightBpId = null;
    tabletop.setArenaPreviewFraming(null);
    tabletop.setShowcaseModel(null);
    return;
  }

  const autoOn = tabletop.getShowcaseState().autoRotate;
  const reqId = ++studioStageReqSeq;

  if (studioStep === 'heroes') {
    tabletop.setArenaPreviewFraming(null);
    const bpId = ALL_ROSTER_IDS[focusedCardIdx];
    const bp = ROSTER[bpId];
    studioStagePill.textContent = `${autoOn ? '⟳' : '✋'} ${bp.name} (#${bp.collectorNumber})`;
    if (tabletop.getShowcaseState().blueprintId === bpId) {
      showcaseFetchInFlightBpId = null;
      return;
    }
    showcaseFetchInFlightBpId = bpId;
    void tabletop
      .ensureHeroLoaded(bpId)
      .then(() => {
        if (showcaseFetchInFlightBpId === bpId) showcaseFetchInFlightBpId = null;
        if (reqId !== studioStageReqSeq || studioStep !== 'heroes' || startOverlay.classList.contains('hidden')) return;
        // Self-heal if focusedCardIdx changed while this hero GLB was downloading
        if (ALL_ROSTER_IDS[focusedCardIdx] !== bpId) {
          updateStudio3DStage();
          return;
        }
        tabletop.setShowcaseModel(bpId);
        requestAnimationFrame(() => syncStudioViewportFraming(false));
      })
      .catch((err) => {
        if (showcaseFetchInFlightBpId === bpId) showcaseFetchInFlightBpId = null;
        console.error('Failed to load showcase hero:', bpId, err);
      });
  } else {
    showcaseFetchInFlightBpId = null;
    tabletop.setShowcaseModel(null);
    const m = getMapDefinition(selectedMapId);
    arenaStagePill.textContent = `${autoOn ? '⟳' : '✋'} ${m.name} (${m.sizeLabel})`;
    void refreshPreviewDiorama(reqId, resetArenaDist);
  }
}

let arenaPrewarmTimer: number | null = null;
function scheduleBackgroundArenaPrewarm(delayMs = 220): void {
  if (!assetsLoaded || studioStep !== 'heroes' || startOverlay.classList.contains('hidden')) return;
  if (arenaPrewarmTimer !== null) window.clearTimeout(arenaPrewarmTimer);
  arenaPrewarmTimer = window.setTimeout(() => {
    arenaPrewarmTimer = null;
    if (!assetsLoaded || studioStep !== 'heroes' || startOverlay.classList.contains('hidden')) return;
    const p1 = selectedHeroes.length >= 1 ? selectedHeroes : [...HERO_SQUAD_IDS];
    const p2 = selectedVillains.length >= 1 ? selectedVillains : [...VILLAIN_SQUAD_IDS];
    const previewState = createInitialGameState(state.mode, selectedMapId, p1, p2, {
      heroPointLimit,
      villainPointLimit,
    });
    void tabletop.prewarmArenaState(previewState);
  }, delayMs);
}

async function refreshPreviewDiorama(reqId?: number, resetArenaDist = false): Promise<void> {
  if (!assetsLoaded) return;
  const p1 = selectedHeroes.length >= 1 ? selectedHeroes : [...HERO_SQUAD_IDS];
  const p2 = selectedVillains.length >= 1 ? selectedVillains : [...VILLAIN_SQUAD_IDS];
  const nextState = createInitialGameState(state.mode, selectedMapId, p1, p2, {
    heroPointLimit,
    villainPointLimit,
  });
  // Synchronous 0ms fast path when Screen 1 already preloaded & built this exact arena + squads!
  if (tabletop.isBoardBuiltFor(nextState)) {
    state = nextState;
    tabletop.buildFromState(state);
    if (studioStep === 'arena') {
      syncStudioViewportFraming(resetArenaDist);
      tabletop.prefetchNeighborArenas(selectedMapId);
    } else {
      tabletop.resetCamera();
    }
    return;
  }
  await tabletop.ensureStateAssetsLoaded(nextState);
  if (reqId !== undefined && reqId !== studioStageReqSeq) return;
  if (startOverlay.classList.contains('hidden')) return;
  state = nextState;
  tabletop.buildFromState(state);
  if (studioStep === 'arena') {
    syncStudioViewportFraming(resetArenaDist);
    tabletop.prefetchNeighborArenas(selectedMapId);
  } else {
    tabletop.resetCamera();
  }
}

function toggleCardInEditingSquad(bpId: string): void {
  const isP1 = editingTeam === 'heroes';
  const list = isP1 ? selectedHeroes : selectedVillains;
  const limit = isP1 ? heroPointLimit : villainPointLimit;
  const idx = list.indexOf(bpId);

  if (idx >= 0) {
    list.splice(idx, 1);
  } else {
    const cost = ROSTER[bpId]?.points ?? 0;
    const spent = getSquadPoints(list);
    if (spent + cost > limit) return;
    list.push(bpId);
  }

  // If player updates squad while AI Dynamic Enemy is on, refresh AI preview avoiding overlaps where possible!
  if (isP1 && aiDynamicEnemy && selectedHeroes.length >= 1) {
    refreshAiPreviewSquad();
  }

  sound.playUiSelect();
  renderSquadDraft();
  if (studioStep === 'arena') {
    renderArenaMatchupSummary();
    refreshPreviewDiorama();
  } else {
    scheduleBackgroundArenaPrewarm(380);
  }
}

function renderCardHand(): void {
  const count = ALL_ROSTER_IDS.length;
  const focusedId = ALL_ROSTER_IDS[focusedCardIdx];
  const bp = ROSTER[focusedId];
  const c1 = bp.dial[0];
  const cardPowers = getCardPowers(bp);

  const inP1 = selectedHeroes.includes(focusedId);
  const inP2 = !aiDynamicEnemy && selectedVillains.includes(focusedId);
  const activeList = editingTeam === 'heroes' ? selectedHeroes : selectedVillains;
  const inEditing = activeList.includes(focusedId);

  const c1Stats = [
    { k: 'SPD', v: c1.speed, p: c1.speedPower },
    { k: 'ATK', v: c1.attack, p: c1.attackPower },
    { k: 'DEF', v: c1.defense, p: c1.defensePower },
    { k: 'DMG', v: c1.damage, p: c1.damagePower },
  ];

  const statsHtml = c1Stats
    .map((s) => {
      const pm = s.p ? POWERS[s.p] : null;
      return `<div class="hc-card-stat" style="background:${pm ? pm.color : '#e2e8f0'};color:${pm ? pm.textColor : '#0f172a'}">
        <div class="hc-card-stat-l">${s.k}</div>
        <div class="hc-card-stat-v">${s.v}</div>
        <div class="hc-card-stat-p">${pm ? pm.shortTag : '—'}</div>
      </div>`;
    })
    .join('');

  const abilitiesHtml = cardPowers
    .map(({ powerId, clicks }) => {
      const pm = POWERS[powerId];
      return `<div class="hc-ability-item">
        <span class="power-chip" style="background:${pm.color};color:${pm.textColor}">${pm.shortTag}</span>
        <div style="flex:1"><strong>${pm.name}:</strong> ${pm.description}</div>
        <span class="hc-ability-clicks">C${clicks.join(',')}</span>
      </div>`;
    })
    .join('');

  const activeLimit = editingTeam === 'heroes' ? heroPointLimit : villainPointLimit;
  const activeSpent = getSquadPoints(activeList);
  const activeRemaining = activeLimit - activeSpent;
  const canAfford = inEditing || activeSpent + bp.points <= activeLimit;

  const draftBtnClass = inEditing
    ? editingTeam === 'heroes'
      ? 'hc-draft-btn drafted'
      : 'hc-draft-btn drafted-enemy'
    : canAfford
    ? 'hc-draft-btn'
    : 'hc-draft-btn over-budget';
  const draftBtnLabel = inEditing
    ? editingTeam === 'heroes'
      ? `✓ In Your Squad (${bp.points}pt) — Click to Remove`
      : `✓ In Enemy Squad (${bp.points}pt) — Click to Remove`
    : !canAfford
    ? `Over Budget — Needs ${bp.points}pt (${Math.max(0, activeRemaining)}pt left of ${activeLimit}pt)`
    : editingTeam === 'heroes'
    ? `+ Draft ${bp.name} (+${bp.points}pt • ${activeRemaining - bp.points}pt left)`
    : `+ Draft ${bp.name} to Enemy (+${bp.points}pt • ${activeRemaining - bp.points}pt left)`;

  // Build fanned wing cards (-4..-1 on left, +1..+4 on right) curving out from center spotlight!
  const wingsHtml: string[] = [];
  for (let offset = -4; offset <= 4; offset++) {
    if (offset === 0) continue;
    const idx = (focusedCardIdx + offset + count) % count;
    const wId = ALL_ROSTER_IDS[idx];
    const wBp = ROSTER[wId];
    const wc1 = wBp.dial[0];
    const sign = Math.sign(offset);
    const absO = Math.abs(offset);
    const tx = sign * (215 + (absO - 1) * 78);
    const ty = absO * 6;
    const rot = offset * 4.2;
    const zIdx = 20 - absO;
    const badge = selectedHeroes.includes(wId)
      ? `<span class="hc-fan-badge p1">YOURS</span>`
      : !aiDynamicEnemy && selectedVillains.includes(wId)
      ? `<span class="hc-fan-badge p2">ENEMY</span>`
      : '';
    const miniStats = [
      [wc1.speed, wc1.speedPower],
      [wc1.attack, wc1.attackPower],
      [wc1.defense, wc1.defensePower],
      [wc1.damage, wc1.damagePower],
    ]
      .map(([val, pid]) => {
        const pm = pid ? POWERS[pid as PowerId] : null;
        return `<span class="hc-fan-stat" style="background:${pm ? pm.color : '#e2e8f0'};color:${pm ? pm.textColor : '#0f172a'}">${val}</span>`;
      })
      .join('');

    wingsHtml.push(`
      <button class="hc-fan-card" data-hand-idx="${idx}" data-card-id="${wId}"
        style="transform:translateX(${tx}px) translateY(${ty}px) rotate(${rot}deg);z-index:${zIdx};border-top:4px solid ${wBp.accentColor}">
        ${badge}
        <div>
          <div class="hc-fan-top">
            <span>#${wBp.collectorNumber}</span>
            <span style="color:#fde047">${wBp.points}pt</span>
          </div>
          <div class="hc-fan-name">${wBp.name}</div>
          <div class="hc-fan-sub">${wBp.title}</div>
        </div>
        <div class="hc-fan-stats">${miniStats}</div>
      </button>
    `);
  }

  const spotlightBadge = inP1 ? ' • IN YOUR SQUAD' : inP2 ? ' • IN ENEMY SQUAD' : '';
  const centerCardHtml = `
    <article class="hc-spotlight-card" id="hc-spotlight-card" data-card-id="${bp.id}">
      <div class="hc-card-banner" style="background:linear-gradient(135deg, ${bp.accentColor}dd, ${bp.secondaryColor}88)">
        <div class="hc-card-title-group">
          <div class="hc-card-num">#${bp.collectorNumber} • ${bp.cosmicEntity ? '✦ COSMIC ENTITY' : bp.team === 'heroes' ? 'HERO' : 'VILLAIN'}${spotlightBadge}</div>
          <div class="hc-card-name">${bp.name}</div>
          <div class="hc-card-sub">${bp.title}</div>
        </div>
        <div class="hc-card-pills">
          <span class="hc-pts-badge">${bp.points} PTS</span>
          <span class="hc-rng-badge">RNG ${bp.range > 0 ? `${bp.range} ⚡${bp.targets}` : 'MELEE'} • ${bp.dial.length} CLICKS</span>
        </div>
      </div>
      <div class="hc-card-body">
        <div class="hc-card-stats-row">${statsHtml}</div>
        <div class="hc-card-abilities">${abilitiesHtml}</div>
        <div class="hc-card-flavor">${bp.flavor}</div>
      </div>
      <div class="hc-card-footer">
        <button id="btn-card-draft-toggle" class="${draftBtnClass}" ${canAfford ? '' : 'disabled'}>${draftBtnLabel}</button>
      </div>
    </article>
  `;

  cardHandFan.innerHTML = wingsHtml.join('') + centerCardHtml;

  cardHandFan.querySelectorAll<HTMLButtonElement>('[data-hand-idx]').forEach((btn) => {
    btn.onclick = () => {
      setFocusedCardIndex(Number(btn.dataset.handIdx));
      renderCardHand();
      updateStudio3DStage();
    };
  });

  const draftBtn = document.getElementById('btn-card-draft-toggle');
  if (draftBtn) {
    draftBtn.onclick = () => toggleCardInEditingSquad(focusedId);
  }

  // Structural invariant: keep the displayed 3D hero & pill strictly in sync with the focused card
  if (
    assetsLoaded &&
    studioStep === 'heroes' &&
    !startOverlay.classList.contains('hidden') &&
    tabletop.getShowcaseState().blueprintId !== focusedId &&
    showcaseFetchInFlightBpId !== focusedId
  ) {
    updateStudio3DStage();
  }
}

function renderSquadDraft(): void {
  const hPts = getSquadPoints(selectedHeroes);
  const vPts = getSquadPoints(selectedVillains);
  const hOver = hPts > heroPointLimit;
  const vOver = !aiDynamicEnemy && vPts > villainPointLimit;
  const cheapestCost = 85;

  heroDraftPts.textContent = hOver
    ? `${hPts}/${heroPointLimit}pt (OVER +${hPts - heroPointLimit}pt)`
    : `${hPts}/${heroPointLimit}pt (${selectedHeroes.length})`;
  heroDraftPts.classList.toggle('over-budget-text', hOver);

  villainDraftPts.textContent = aiDynamicEnemy
    ? `🤖 ${enemyStrategyLabel}`
    : vOver
    ? `${vPts}/${villainPointLimit}pt (OVER +${vPts - villainPointLimit}pt)`
    : `${vPts}/${villainPointLimit}pt (${selectedVillains.length})`;
  villainDraftPts.classList.toggle('over-budget-text', vOver);

  selectP1Pts.value = String(heroPointLimit);
  selectP2Pts.value = String(villainPointLimit);
  btnP1PtsDec.disabled = heroPointLimit <= MIN_TEAM_POINTS;
  btnP1PtsInc.disabled = heroPointLimit >= MAX_TEAM_POINTS;
  btnP2PtsDec.disabled = villainPointLimit <= MIN_TEAM_POINTS;
  btnP2PtsInc.disabled = villainPointLimit >= MAX_TEAM_POINTS;
  btnSyncBudgets.classList.toggle('active', syncTeamBudgets);
  btnSyncBudgets.textContent = syncTeamBudgets ? '🔗' : '🔓';
  btnSyncBudgets.title = syncTeamBudgets
    ? 'Point budgets synced (click to set each team independently)'
    : 'Independent per-team budgets (click to sync both teams)';

  trayP1.classList.toggle('editing-active', editingTeam === 'heroes');
  trayP2.classList.toggle('editing-active', editingTeam === 'villains');
  trayP1.classList.toggle('over-budget', hOver);
  trayP2.classList.toggle('over-budget', vOver);
  btnEnemyAiToggle.classList.toggle('active', aiDynamicEnemy);
  btnEnemyAiToggle.textContent = aiDynamicEnemy ? '🤖 AI Picks' : '✏️ Custom';

  const renderSlots = (
    container: HTMLElement,
    list: string[],
    team: 'heroes' | 'villains',
    limit: number,
    hiddenByAi: boolean,
  ) => {
    if (hiddenByAi) {
      container.innerHTML = list
        .map((id) => {
          const previewBp = ROSTER[id];
          return `<div class="squad-slot-chip" style="border-left:3px solid ${previewBp?.accentColor ?? '#f87171'};opacity:0.88" title="Enemy AI dynamically drafts up to ${limit}pt each match">
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">🤖 ${previewBp ? previewBp.name : 'AI Pick'}</span>
            <span class="slot-pts">${previewBp ? `${previewBp.points}pt` : ''}</span>
          </div>`;
        })
        .join('');
      return;
    }

    const spent = getSquadPoints(list);
    const remaining = limit - spent;
    const chips = list.map((id) => {
      const bp = ROSTER[id];
      if (!bp) return '';
      return `<div class="squad-slot-chip" data-slot-focus="${id}" style="border-left:3px solid ${bp.accentColor}">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${bp.name}</span>
        <span class="slot-pts">${bp.points}</span>
        <span class="slot-rm" data-slot-rm="${team}:${id}" title="Remove from squad">✕</span>
      </div>`;
    });

    if (list.length === 0) {
      chips.push(`<div class="squad-slot-chip empty">+ Draft heroes (up to ${limit}pt)</div>`);
    } else if (remaining >= cheapestCost && list.length < ALL_ROSTER_IDS.length) {
      chips.push(`<div class="squad-slot-chip empty">+ ${remaining}pt left</div>`);
    }

    container.innerHTML = chips.join('');

    container.querySelectorAll<HTMLElement>('[data-slot-focus]').forEach((el) => {
      el.onclick = (e) => {
        const target = e.target as HTMLElement;
        if (target.dataset.slotRm) return;
        const id = el.dataset.slotFocus!;
        const idx = ALL_ROSTER_IDS.indexOf(id as (typeof ALL_ROSTER_IDS)[number]);
        if (idx >= 0) {
          focusedCardIdx = idx;
          renderCardHand();
          updateStudio3DStage();
        }
      };
    });

    container.querySelectorAll<HTMLElement>('[data-slot-rm]').forEach((el) => {
      el.onclick = (e) => {
        e.stopPropagation();
        const [t, id] = el.dataset.slotRm!.split(':');
        const arr = t === 'heroes' ? selectedHeroes : selectedVillains;
        const pos = arr.indexOf(id);
        if (pos >= 0) arr.splice(pos, 1);
        if (t === 'heroes' && aiDynamicEnemy && selectedHeroes.length >= 1) {
          refreshAiPreviewSquad();
        }
        sound.playUiSelect();
        renderSquadDraft();
      };
    });
  };

  renderSlots(p1SquadSlots, selectedHeroes, 'heroes', heroPointLimit, false);
  renderSlots(p2SquadSlots, selectedVillains, 'villains', villainPointLimit, aiDynamicEnemy);

  const readyP1 = isSquadValid(selectedHeroes, heroPointLimit);
  const readyP2 = aiDynamicEnemy || isSquadValid(selectedVillains, villainPointLimit);
  const canAdvance = assetsLoaded && readyP1 && readyP2;
  btnNextArena.disabled = !canAdvance;
  btnStepArena.disabled = !canAdvance;
  const nextArenaErr =
    selectedHeroes.length === 0
      ? `Draft at least 1 hero (up to ${heroPointLimit}pt)`
      : hOver
      ? `Your Squad over by ${hPts - heroPointLimit}pt — remove a hero or raise limit`
      : !aiDynamicEnemy && selectedVillains.length === 0
      ? `Draft at least 1 enemy (up to ${villainPointLimit}pt)`
      : vOver
      ? `Enemy Squad over by ${vPts - villainPointLimit}pt — remove a foe or raise limit`
      : '';
  nextArenaSub.textContent = nextArenaErr;
  nextArenaSub.classList.toggle('hidden', !nextArenaErr);
  if (assetsLoaded) {
    btnStartAi.disabled = !readyP1 || !readyP2;
    btnStartHotseat.disabled = !readyP1 || !isSquadValid(selectedVillains, villainPointLimit);
  }

  renderCardHand();
  renderArenaMatchupSummary();
  if (studioStep === 'heroes') {
    requestAnimationFrame(() => syncStudioViewportFraming(false));
    scheduleBackgroundArenaPrewarm(420);
  }
}

function renderMapPicker(): void {
  const activeMap = getMapDefinition(selectedMapId);
  arenaPreviewName.textContent = activeMap.name;
  arenaPreviewSize.textContent = activeMap.sizeLabel;
  arenaPreviewTiles.textContent = `${activeMap.width * activeMap.height} Tiles`;
  selectedMapTagline.textContent = activeMap.tagline;
  const totalElev = activeMap.elevated.length + (activeMap.elevated2?.length ?? 0);
  const cIcon = activeMap.chasmIcon ?? '🌋';
  const cLabel = activeMap.chasmLabel ?? 'Lava Chasm';
  const cCol = activeMap.chasmColor ?? '#f97316';
  arenaTerrainPills.innerHTML = `
    <span class="arena-stat-chip">▲ ${totalElev} Elevated${activeMap.elevated2?.length ? ' (2-Tier)' : ''}</span>
    <span class="arena-stat-chip">■ ${activeMap.blocking.length} Blocking</span>
    <span class="arena-stat-chip">░ ${activeMap.hindering.length} Cover</span>
    ${activeMap.lava?.length ? `<span class="arena-stat-chip" style="border-color:${cCol};color:#f8fafc">${cIcon} ${activeMap.lava.length} ${cLabel}</span>` : ''}
    ${activeMap.teleporters?.length ? `<span class="arena-stat-chip" style="border-color:#22d3ee;color:#a5f3fc">🌀 ${activeMap.teleporters.length * 2} Warp Pads</span>` : ''}
  `;
  const bpLegend = document.getElementById('arena-blueprint-legend');
  if (bpLegend) {
    bpLegend.innerHTML = `
      <span><i class="lg-dot elev"></i>Elevated</span>
      ${activeMap.elevated2?.length ? `<span><i class="lg-dot" style="background:#fde047"></i>Tier 2</span>` : ''}
      <span><i class="lg-dot block"></i>Blocking</span>
      <span><i class="lg-dot hind"></i>Cover</span>
      ${activeMap.lava?.length ? `<span><i class="lg-dot" style="background:${cCol}"></i>${cLabel.split(' ')[0]}</span>` : ''}
      ${activeMap.teleporters?.length ? `<span><i class="lg-dot" style="background:#22d3ee"></i>Warp</span>` : ''}
    `;
  }
  drawArenaBlueprint(selectedMapId);

  mapPickerGrid.innerHTML = MAP_LIST.map(
    (m) => {
      const mElev = m.elevated.length + (m.elevated2?.length ?? 0);
      const mCIcon = m.chasmIcon ?? '🌋';
      const mCLabel = m.chasmLabel ?? 'Lava Chasm';
      return `
      <button class="arena-list-item${m.id === selectedMapId ? ' selected' : ''}" data-map-id="${m.id}" style="border-left-color:${m.trimColor}">
        <div class="arena-item-top">
          <span class="arena-item-name">${m.name}</span>
          <span class="arena-item-size">${m.sizeLabel}</span>
        </div>
        <div class="arena-item-tagline">${m.tagline}</div>
        <div class="arena-item-stats">
          <span class="arena-stat-chip" title="${mElev} Elevated">▲ ${mElev}</span>
          <span class="arena-stat-chip" title="${m.blocking.length} Blocking">■ ${m.blocking.length}</span>
          <span class="arena-stat-chip" title="${m.hindering.length} Cover">░ ${m.hindering.length}</span>
          ${m.lava?.length ? `<span class="arena-stat-chip" title="${m.lava.length} ${mCLabel}">${mCIcon} ${m.lava.length}</span>` : ''}
          ${m.teleporters?.length ? `<span class="arena-stat-chip" title="${m.teleporters.length * 2} Warp Pads" style="color:#67e8f9">🌀 ${m.teleporters.length * 2}</span>` : ''}
        </div>
      </button>
    `;
    },
  ).join('');

  mapPickerGrid.querySelectorAll<HTMLButtonElement>('[data-map-id]').forEach((btn) => {
    btn.onclick = () => {
      const nextId = btn.dataset.mapId as MapId;
      selectedMapId = nextId;
      sound.playUiSelect();
      renderMapPicker();
      updateStudio3DStage(true);
    };
  });
}

async function startNewMatch(mode: GameMode): Promise<void> {
  if (!isSquadValid(selectedHeroes, heroPointLimit)) return;
  let enemyIds = [...selectedVillains];
  let aiDraftLog: string | null = null;

  if (mode === 'vs_ai' && aiDynamicEnemy) {
    const aiPick = chooseAiSquad(selectedHeroes, {
      targetPoints: villainPointLimit,
      prevEnemyIds: lastAiEnemyIds,
    });
    enemyIds = aiPick.ids;
    selectedVillains = [...aiPick.ids];
    lastAiEnemyIds = [...aiPick.ids];
    enemyStrategyLabel = `${aiPick.strategyLabel} • ${aiPick.totalPoints}/${villainPointLimit}pt`;
    const names = aiPick.ids.map((id) => ROSTER[id].name).join(', ');
    aiDraftLog = `🤖 Enemy AI drafted [${aiPick.strategyLabel} • ${aiPick.totalPoints}/${villainPointLimit}pt]: ${names}!`;
  } else if (!isSquadValid(enemyIds, villainPointLimit)) {
    return;
  }

  const nextState = createInitialGameState(mode, selectedMapId, selectedHeroes, enemyIds, {
    heroPointLimit,
    villainPointLimit,
  });
  if (aiDraftLog) nextState.log.unshift(aiDraftLog);
  await tabletop.ensureStateAssetsLoaded(nextState);

  tabletop.setArenaPreviewFraming(null);
  tabletop.setShowcaseModel(null);
  closeHeroCardModal();
  state = nextState;
  matchStarted = true;
  isAnimating = false;
  autoEndingTurn = false;
  consecutiveRestAutoEnds = 0;
  actionMode = 'idle';
  tabletop.buildFromState(state);
  tabletop.resetCamera();

  startOverlay.classList.add('hidden');
  victoryOverlay.classList.add('hidden');
  topBar.classList.remove('hidden');
  combatLogPanel.classList.remove('hidden');

  const firstHero = state.figures.find((f) => f.team === 'heroes')!;
  selectFigure(firstHero.instanceId);
  renderHud();
}

// ---------------------------------------------------------------------------
// Wire UI Controls & Boot 3D Miniature Pipeline
// ---------------------------------------------------------------------------

btnStartAi.disabled = true;
btnStartHotseat.disabled = true;
btnNextArena.disabled = true;
btnStepArena.disabled = true;

btnStartAi.onclick = () => startNewMatch('vs_ai');
btnStartHotseat.onclick = () => startNewMatch('hotseat');
btnNextArena.onclick = () => {
  sound.playUiSelect();
  setStudioStep('arena');
};
btnBackHeroes.onclick = () => {
  sound.playUiSelect();
  setStudioStep('heroes');
};
btnStepHeroes.onclick = () => {
  if (studioStep !== 'heroes') {
    sound.playUiSelect();
    setStudioStep('heroes');
  }
};
btnStepArena.onclick = () => {
  if (studioStep !== 'arena') {
    sound.playUiSelect();
    setStudioStep('arena');
  }
};
btnRematch.onclick = () => startNewMatch(state.mode);
function returnToStudio(): void {
  matchStarted = false;
  actionMode = 'idle';
  selectedMultiTargets = [];
  pendingOutwitTargetId = null;
  comboUseBlades = false;
  comboUseEE = false;
  activeReachable.clear();
  comboTilePreviews.clear();
  validTargetIds.clear();
  selectedFigureId = null;
  inspectedClickPreview = null;
  if (diceBannerTimer !== null) {
    window.clearTimeout(diceBannerTimer);
    diceBannerTimer = null;
  }
  closeHeroCardModal();
  tabletop.clearHighlights();
  tabletop.clearLoS();
  tabletop.setTargetHighlights([]);
  tabletop.setSelectedFigure(null);

  // Hide EVERY in-game HUD overlay so zero match UI leaks behind the transparent Studio stage!
  topBar.classList.add('hidden');
  figureCard.classList.add('hidden');
  actionDock.classList.add('hidden');
  combatLogPanel.classList.add('hidden');
  modeBanner.classList.add('hidden');
  diceBanner.classList.add('hidden');
  victoryOverlay.classList.add('hidden');
  calloutsLayer.innerHTML = '';

  startOverlay.classList.remove('hidden');
  renderSquadDraft();
  setStudioStep('heroes');
}

btnVictoryMenu.onclick = () => returnToStudio();
btnEndTurn.onclick = () => handleEndTurn();
btnTopCards.onclick = () => {
  if (!matchStarted) return;
  openHeroCardModal(selectedFigureId);
};
btnCloseHeroCard.onclick = () => closeHeroCardModal();
heroCardModal.onclick = (e) => {
  if (e.target === heroCardModal) closeHeroCardModal();
};
btnResetCam.onclick = () => tabletop.resetCamera();
btnNewMatch.onclick = () => {
  if (isAnimating || isComboLocked()) return;
  returnToStudio();
};

btnEditP1.onclick = () => {
  editingTeam = 'heroes';
  sound.playUiSelect();
  renderSquadDraft();
};
btnEditP2.onclick = () => {
  aiDynamicEnemy = false;
  editingTeam = 'villains';
  sound.playUiSelect();
  renderSquadDraft();
};
btnP1PtsDec.onclick = () => setTeamPointLimit('heroes', heroPointLimit - TEAM_POINT_STEP);
btnP1PtsInc.onclick = () => setTeamPointLimit('heroes', heroPointLimit + TEAM_POINT_STEP);
selectP1Pts.onchange = () => setTeamPointLimit('heroes', Number(selectP1Pts.value));
btnP2PtsDec.onclick = () => setTeamPointLimit('villains', villainPointLimit - TEAM_POINT_STEP);
btnP2PtsInc.onclick = () => setTeamPointLimit('villains', villainPointLimit + TEAM_POINT_STEP);
selectP2Pts.onchange = () => setTeamPointLimit('villains', Number(selectP2Pts.value));
btnSyncBudgets.onclick = () => {
  syncTeamBudgets = !syncTeamBudgets;
  if (syncTeamBudgets) {
    villainPointLimit = heroPointLimit;
    if (aiDynamicEnemy) refreshAiPreviewSquad();
  }
  sound.playUiSelect();
  renderSquadDraft();
};

btnEnemyAiToggle.onclick = () => {
  aiDynamicEnemy = !aiDynamicEnemy;
  if (aiDynamicEnemy) {
    editingTeam = 'heroes';
    refreshAiPreviewSquad();
  } else {
    editingTeam = 'villains';
  }
  sound.playUiSelect();
  renderSquadDraft();
  if (studioStep === 'arena') refreshPreviewDiorama();
};
btnEnemyReroll.onclick = () => {
  const pick = chooseAiSquad(selectedHeroes, {
    targetPoints: villainPointLimit,
    prevEnemyIds: selectedVillains,
  });
  selectedVillains = pick.ids;
  enemyStrategyLabel = `${pick.strategyLabel} • ${pick.totalPoints}/${villainPointLimit}pt`;
  sound.playUiSelect();
  renderSquadDraft();
  if (studioStep === 'arena') refreshPreviewDiorama();
};

btnStageHero.onclick = () => {
  sound.playUiSelect();
  tabletop.resetCamera();
};
btnAutoRotate.onclick = () => {
  const next = !tabletop.getShowcaseState().autoRotate;
  tabletop.setShowcaseAutoRotate(next);
  sound.playUiSelect();
  updateStudio3DStage();
};
btnScenery.onclick = () => {
  setSceneryPreference(!sceneryEnabled);
  sound.playUiSelect();
};
btnHudScenery.onclick = () => {
  setSceneryPreference(!sceneryEnabled);
  sound.playUiSelect();
};

btnHandPrev.onclick = () => {
  setFocusedCardIndex(focusedCardIdx - 1);
  renderCardHand();
  updateStudio3DStage();
};
btnHandNext.onclick = () => {
  setFocusedCardIndex(focusedCardIdx + 1);
  renderCardHand();
  updateStudio3DStage();
};

// Drag freely in full 3D on the open Hero Showcase Stage (left-drag/1-finger orbit, middle/right-drag or 2-finger pan + pinch-zoom)
const stagePointers = new Map<number, { x: number; y: number }>();
let stageDragStart: { x: number; y: number } | null = null;
let stageDragButton = 0;
let stagePinchDist: number | null = null;
let stagePinchMid: { x: number; y: number } | null = null;
let stageWasMultiTouch = false;

studio3dStage.addEventListener('mousedown', (e) => {
  if (e.button === 1) e.preventDefault();
});
studio3dStage.addEventListener('auxclick', (e) => {
  if (e.button === 1) e.preventDefault();
});
studio3dStage.addEventListener('contextmenu', (e) => {
  e.preventDefault();
});
studio3dStage.addEventListener('pointerdown', (e) => {
  stagePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (stagePointers.size === 1) {
    stageDragStart = { x: e.clientX, y: e.clientY };
    stageDragButton = e.button;
    stagePinchDist = null;
    stagePinchMid = null;
    stageWasMultiTouch = false;
  } else if (stagePointers.size === 2) {
    const [a, b] = Array.from(stagePointers.values());
    stagePinchDist = Math.hypot(a.x - b.x, a.y - b.y);
    stagePinchMid = { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 };
    stageWasMultiTouch = true;
  }
  try {
    studio3dStage.setPointerCapture(e.pointerId);
  } catch {
    // ignore
  }
});
studio3dStage.addEventListener('pointermove', (e) => {
  if (!stagePointers.has(e.pointerId) || studioStep !== 'heroes') return;
  const prev = stagePointers.get(e.pointerId)!;
  stagePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

  if (stagePointers.size === 2) {
    const [a, b] = Array.from(stagePointers.values());
    const d = Math.hypot(a.x - b.x, a.y - b.y);
    const mid = { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 };
    if (tabletop.getShowcaseState().autoRotate) {
      tabletop.setShowcaseAutoRotate(false);
      updateStudio3DStage();
    }
    if (stagePinchMid) {
      tabletop.panShowcase(mid.x - stagePinchMid.x, mid.y - stagePinchMid.y);
    }
    if (stagePinchDist && d > 8) {
      tabletop.zoomShowcase(-(d - stagePinchDist) * 0.018);
    }
    stagePinchDist = d;
    stagePinchMid = mid;
    return;
  }

  if (stagePointers.size === 1 && !stageWasMultiTouch) {
    const dx = e.clientX - prev.x;
    const dy = e.clientY - prev.y;
    if (stageDragStart && Math.hypot(e.clientX - stageDragStart.x, e.clientY - stageDragStart.y) > 3) {
      if (tabletop.getShowcaseState().autoRotate) {
        tabletop.setShowcaseAutoRotate(false);
        updateStudio3DStage();
      }
    }
    if (stageDragButton === 1 || stageDragButton === 2) {
      tabletop.panShowcase(dx, dy);
    } else {
      tabletop.orbitShowcase(-dx * 0.011, dy * 0.011);
    }
  }
});
const endStagePointer = (e: PointerEvent) => {
  stagePointers.delete(e.pointerId);
  if (stagePointers.size < 2) {
    stagePinchDist = null;
    stagePinchMid = null;
  }
  if (stagePointers.size === 0) {
    stageDragStart = null;
    stageWasMultiTouch = false;
    stageDragButton = 0;
  }
};
studio3dStage.addEventListener('pointerup', endStagePointer);
studio3dStage.addEventListener('pointercancel', endStagePointer);
studio3dStage.addEventListener(
  'wheel',
  (e) => {
    if (studioStep !== 'heroes') return;
    e.preventDefault();
    tabletop.zoomShowcase(e.deltaY * 0.004);
  },
  { passive: false },
);

// Drag freely in full 3D on the Screen 2 Big Arena Preview Stage (left-drag/1-finger orbit, middle/right-drag or 2-finger pan + pinch-zoom)
const arenaPointers = new Map<number, { x: number; y: number }>();
let arenaDragStart: { x: number; y: number } | null = null;
let arenaDragButton = 0;
let arenaPinchDist: number | null = null;
let arenaPinchMid: { x: number; y: number } | null = null;
let arenaWasMultiTouch = false;

arenaPreviewStage.addEventListener('mousedown', (e) => {
  if (e.button === 1) e.preventDefault();
});
arenaPreviewStage.addEventListener('auxclick', (e) => {
  if (e.button === 1) e.preventDefault();
});
arenaPreviewStage.addEventListener('contextmenu', (e) => {
  e.preventDefault();
});
arenaPreviewStage.addEventListener('pointerdown', (e) => {
  arenaPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (arenaPointers.size === 1) {
    arenaDragStart = { x: e.clientX, y: e.clientY };
    arenaDragButton = e.button;
    arenaPinchDist = null;
    arenaPinchMid = null;
    arenaWasMultiTouch = false;
  } else if (arenaPointers.size === 2) {
    const [a, b] = Array.from(arenaPointers.values());
    arenaPinchDist = Math.hypot(a.x - b.x, a.y - b.y);
    arenaPinchMid = { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 };
    arenaWasMultiTouch = true;
  }
  try {
    arenaPreviewStage.setPointerCapture(e.pointerId);
  } catch {
    // ignore
  }
});
arenaPreviewStage.addEventListener('pointermove', (e) => {
  if (!arenaPointers.has(e.pointerId) || studioStep !== 'arena') return;
  const prev = arenaPointers.get(e.pointerId)!;
  arenaPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

  if (arenaPointers.size === 2) {
    const [a, b] = Array.from(arenaPointers.values());
    const d = Math.hypot(a.x - b.x, a.y - b.y);
    const mid = { x: (a.x + b.x) * 0.5, y: (a.y + b.y) * 0.5 };
    if (tabletop.getShowcaseState().autoRotate) {
      tabletop.setShowcaseAutoRotate(false);
      updateStudio3DStage();
    }
    if (arenaPinchMid) {
      tabletop.panArenaPreview(mid.x - arenaPinchMid.x, mid.y - arenaPinchMid.y);
    }
    if (arenaPinchDist && d > 8) {
      tabletop.zoomArenaPreview(-(d - arenaPinchDist) * 0.035);
    }
    arenaPinchDist = d;
    arenaPinchMid = mid;
    return;
  }

  if (arenaPointers.size === 1 && !arenaWasMultiTouch) {
    const dx = e.clientX - prev.x;
    const dy = e.clientY - prev.y;
    if (arenaDragStart && Math.hypot(e.clientX - arenaDragStart.x, e.clientY - arenaDragStart.y) > 3) {
      if (tabletop.getShowcaseState().autoRotate) {
        tabletop.setShowcaseAutoRotate(false);
        updateStudio3DStage();
      }
    }
    if (arenaDragButton === 1 || arenaDragButton === 2) {
      tabletop.panArenaPreview(dx, dy);
    } else {
      tabletop.orbitArenaPreview(-dx * 0.009, dy * 0.008);
    }
  }
});
const endArenaPointer = (e: PointerEvent) => {
  arenaPointers.delete(e.pointerId);
  if (arenaPointers.size < 2) {
    arenaPinchDist = null;
    arenaPinchMid = null;
  }
  if (arenaPointers.size === 0) {
    arenaDragStart = null;
    arenaWasMultiTouch = false;
    arenaDragButton = 0;
  }
};
arenaPreviewStage.addEventListener('pointerup', endArenaPointer);
arenaPreviewStage.addEventListener('pointercancel', endArenaPointer);
arenaPreviewStage.addEventListener(
  'wheel',
  (e) => {
    if (studioStep !== 'arena') return;
    e.preventDefault();
    tabletop.zoomArenaPreview(e.deltaY * 0.01);
  },
  { passive: false },
);

window.addEventListener('resize', () => {
  if (!startOverlay.classList.contains('hidden')) {
    syncStudioViewportFraming(studioStep === 'arena');
  }
});

btnCamMode.onclick = () => {
  tabletop.cinematicCamEnabled = !tabletop.cinematicCamEnabled;
  btnCamMode.classList.toggle('active', tabletop.cinematicCamEnabled);
};

btnMute.onclick = () => {
  sound.muted = !sound.muted;
  btnMute.textContent = sound.muted ? '🔇' : '🔊';
  btnMute.classList.toggle('active', !sound.muted);
};

window.addEventListener('keydown', (e) => {
  if (!heroCardModal.classList.contains('hidden')) {
    if (e.key === 'Escape') closeHeroCardModal();
    return;
  }
  if (!startOverlay.classList.contains('hidden')) {
    if (studioStep === 'heroes') {
      if (e.key === 'ArrowLeft') btnHandPrev.click();
      else if (e.key === 'ArrowRight') btnHandNext.click();
    } else if (studioStep === 'arena') {
      const idx = MAP_LIST.findIndex((m) => m.id === selectedMapId);
      if (e.key === 'ArrowUp' && idx > 0) {
        selectedMapId = MAP_LIST[idx - 1].id;
        renderMapPicker();
        updateStudio3DStage(true);
      } else if (e.key === 'ArrowDown' && idx >= 0 && idx < MAP_LIST.length - 1) {
        selectedMapId = MAP_LIST[idx + 1].id;
        renderMapPicker();
        updateStudio3DStage(true);
      }
    }
    return;
  }
  if (e.key === 'Escape' && !isAnimating && actionMode !== 'idle' && !isComboLocked()) {
    setActionMode('idle');
  }
});

// Read-only QA inspection bridge for automated Playwright E2E & visual verification
(window as unknown as { __CLIX_QA__: unknown }).__CLIX_QA__ = {
  getState: () => ({
    started: matchStarted,
    animating: isAnimating,
    mode: actionMode,
    mapId: state.mapId,
    width: state.width,
    height: state.height,
    selectedId: selectedFigureId,
    previewClick: inspectedClickPreview,
    turn: state.turnNumber,
    activeTeam: state.activeTeam,
    actions: state.actionsRemaining,
    winner: state.winner,
    log: state.log.slice(0, 12),
    reachable: Array.from(activeReachable.keys()),
    targets: Array.from(validTargetIds),
    showcase: tabletop.getShowcaseState(),
    sceneryEnabled,
    studioStep,
    focusedCardId: ALL_ROSTER_IDS[focusedCardIdx],
    aiDynamicEnemy,
    p1Draft: [...selectedHeroes],
    p2Draft: [...selectedVillains],
    heroPointLimit,
    villainPointLimit,
    syncTeamBudgets,
    heroCardModalOpen: !heroCardModal.classList.contains('hidden'),
    heroCardFigureId: heroCardModalFigId,
    figures: state.figures.map((f) => ({
      id: f.instanceId,
      bpId: f.blueprintId,
      name: getBlueprint(f).name,
      team: f.team,
      x: f.pos.x,
      y: f.pos.y,
      click: f.clickIndex,
      tokens: f.actionTokens,
      ko: f.ko,
      acted: f.actedThisTurn,
    })),
  }),
  getViewport: () => tabletop.getQaViewport(),
  getRenderStats: () => tabletop.getRenderStats(),
  getCamera: () => tabletop.getCameraState(),
  tileToClient: (gx: number, gy: number, part: 'top' | 'frontWall' | 'innerWall' = 'top') =>
    tabletop.projectTileToClient({ x: gx, y: gy }, part),
  figureToClient: (figId: string) => tabletop.projectFigureToClient(figId),
  setShowcaseView: (yaw: number, pitch: number, dist: number, pivotY = 1.05, centerYRatio?: number) =>
    tabletop.setShowcaseView(yaw, pitch, dist, pivotY, centerYRatio),
  setSceneryEnabled: (enabled: boolean) => setSceneryPreference(enabled),
  setArenaCamera: (yaw: number, pitch: number, dist: number) => {
    tabletop.orbitArenaPreview(yaw - 0.28, pitch - 0.66);
    tabletop.zoomArenaPreview(dist - 15.2);
  },
  setMatchCamera: (px: number, py: number, pz: number, tx = 0, ty = 0.25, tz = 0) => {
    tabletop.setMatchCameraPosition(px, py, pz, tx, ty, tz);
  },
};

btnPresetClassic.onclick = () => {
  heroPointLimit = DEFAULT_TEAM_POINTS;
  villainPointLimit = DEFAULT_TEAM_POINTS;
  selectedHeroes = [...HERO_SQUAD_IDS];
  selectedVillains = [...VILLAIN_SQUAD_IDS];
  aiDynamicEnemy = false;
  focusHeroById(selectedHeroes[0]);
  sound.playUiSelect();
  renderSquadDraft();
  updateStudio3DStage();
};
btnPresetWave2.onclick = () => {
  heroPointLimit = Math.max(350, heroPointLimit);
  villainPointLimit = Math.max(350, villainPointLimit);
  selectedHeroes = [...WAVE2_HERO_IDS];
  selectedVillains = [...WAVE2_VILLAIN_IDS];
  aiDynamicEnemy = false;
  focusHeroById(selectedHeroes[0]);
  sound.playUiSelect();
  renderSquadDraft();
  updateStudio3DStage();
};
if (btnPresetXmen) {
  btnPresetXmen.onclick = () => {
    heroPointLimit = Math.max(300, heroPointLimit);
    villainPointLimit = Math.max(300, villainPointLimit);
    selectedHeroes = [...XMEN_HERO_IDS];
    selectedVillains = ['villain_magneto', 'villain_mystique', 'villain_doc_ock'];
    aiDynamicEnemy = false;
    focusHeroById(selectedHeroes[0]);
    sound.playUiSelect();
    renderSquadDraft();
    updateStudio3DStage();
  };
}
if (btnPresetGuardians) {
  btnPresetGuardians.onclick = () => {
    heroPointLimit = Math.max(300, heroPointLimit);
    villainPointLimit = Math.max(300, villainPointLimit);
    selectedHeroes = [...GUARDIANS_HERO_IDS];
    selectedVillains = ['villain_thanos', 'villain_loki', 'villain_mystique'];
    aiDynamicEnemy = false;
    focusHeroById(selectedHeroes[0]);
    sound.playUiSelect();
    renderSquadDraft();
    updateStudio3DStage();
  };
}
btnPresetRandom.onclick = () => {
  selectedHeroes = buildRandomSquad(heroPointLimit);
  const aiPick = chooseAiSquad(selectedHeroes, {
    targetPoints: villainPointLimit,
    prevEnemyIds: selectedVillains,
  });
  selectedVillains = aiPick.ids;
  enemyStrategyLabel = `${aiPick.strategyLabel} • ${aiPick.totalPoints}/${villainPointLimit}pt`;
  focusHeroById(selectedHeroes[0]);
  sound.playUiSelect();
  renderSquadDraft();
  updateStudio3DStage();
};

// Seed initial varied AI enemy preview on boot
{
  const initialAi = chooseAiSquad(selectedHeroes, { targetPoints: villainPointLimit });
  selectedVillains = initialAi.ids;
  enemyStrategyLabel = `${initialAi.strategyLabel} • ${initialAi.totalPoints}/${villainPointLimit}pt`;
}

// Fast boot: kick off essential Draco GLB fetch immediately in parallel with initial studio DOM render!
const bootAssetsPromise = tabletop.loadEssentialAssets(ALL_ROSTER_IDS[focusedCardIdx]);

renderMapPicker();
renderSquadDraft();

(async () => {
  try {
    await bootAssetsPromise;
    assetsLoaded = true;
    loadingStatus.textContent = 'Alpha 0.1';
    loadingStatus.style.color = '';
    renderSquadDraft();
    setStudioStep('heroes');
    scheduleBackgroundArenaPrewarm(160);
  } catch (err) {
    loadingStatus.textContent = `Asset load error: ${String(err)}`;
    loadingStatus.style.color = '#f87171';
    console.error(err);
  }
})();
