export type TeamId = 'heroes' | 'villains';

export type TerrainType = 'clear' | 'hindering' | 'blocking' | 'elevated' | 'lava';

export type PowerSlot = 'speed' | 'attack' | 'defense' | 'damage';

export type PowerId =
  | 'charge'
  | 'running_shot'
  | 'phasing'
  | 'leap_climb'
  | 'stealth'
  | 'blades'
  | 'energy_explosion'
  | 'psychic_blast'
  | 'quake'
  | 'super_strength'
  | 'poison'
  | 'toughness'
  | 'invulnerability'
  | 'impervious'
  | 'super_senses'
  | 'energy_shield'
  | 'combat_reflexes'
  | 'perplex'
  | 'exploit_weakness'
  | 'ranged_expert'
  | 'close_expert'
  | 'outwit';

export interface PowerMeta {
  id: PowerId;
  name: string;
  slot: PowerSlot;
  color: string;
  textColor: string;
  shortTag: string;
  description: string;
}

export interface DialClick {
  clickNumber: number; // 1-indexed
  speed: number;
  attack: number;
  defense: number;
  damage: number;
  speedPower?: PowerId;
  attackPower?: PowerId;
  defensePower?: PowerId;
  damagePower?: PowerId;
}

export type AttackStyle =
  | 'web_strike'
  | 'repulsor_beam'
  | 'mjolnir_lightning'
  | 'mystic_bolt'
  | 'magnetic_storm'
  | 'symbiote_slash'
  | 'shield_ricochet'
  | 'gamma_smash'
  | 'adamantium_claws'
  | 'illusion_bolt'
  | 'pumpkin_bomb'
  | 'infinity_beam'
  | 'psychic_wave'
  | 'optic_blast'
  | 'phoenix_fire'
  | 'bamf_slash'
  | 'kinetic_cards'
  | 'beast_pounce'
  | 'tentacle_crush'
  | 'spy_shot'
  | 'lightning_tempest'
  | 'trick_arrow'
  | 'hex_chaos'
  | 'solar_beam'
  | 'quad_blasters'
  | 'heavy_cannon'
  | 'vine_smash'
  | 'cosmic_surf'
  | 'photon_blast'
  | 'vibranium_claws'
  | 'katana_barrage'
  | 'juggernaut_charge'
  | 'clobberin_slam'
  | 'sonic_blitz'
  | 'dragonfang_slash'
  | 'war_machine_barrage'
  | 'sand_hammer'
  | 'empath_strike'
  | 'celestial_judgment'
  | 'power_cosmic'
  | 'planetary_wrath';

export type FigureRarity = 'common' | 'uncommon' | 'rare' | 'super_rare' | 'chase';

export type FactionId =
  | 'avengers'
  | 'spider'
  | 'xmen'
  | 'latveria'
  | 'brotherhood'
  | 'symbiote'
  | 'asgard'
  | 'sinister'
  | 'cosmic'
  | 'guardians'
  | 'wakanda'
  | 'xforce'
  | 'fantastic4';

export interface CharacterBlueprint {
  id: string;
  collectorNumber: string;
  setCode: string;
  rarity: FigureRarity;
  faction: FactionId;
  factionName: string;
  moveSymbol: 'wing' | 'boot';
  defenseSymbol: 'indomitable' | 'shield';
  damageSymbol: 'giant' | 'starburst';
  cosmicEntity?: boolean;
  name: string;
  title: string;
  team: TeamId;
  points: number;
  range: number;
  targets: number;
  modelFile: string;
  accentColor: string;
  secondaryColor: string;
  attackStyle: AttackStyle;
  flavor: string;
  dial: DialClick[];
}

export interface GridCoord {
  x: number;
  y: number;
}

export interface TileData {
  x: number;
  y: number;
  terrain: TerrainType;
  elevation: number; // 0 for ground, 1 for elevated rooftop
  propVariant?: string;
  startZone?: TeamId;
}

export type StatKey = 'speed' | 'attack' | 'defense' | 'damage';

export type ExpertSplit = 'balanced' | 'atk' | 'dmg';

export interface MultiTargetHit {
  targetId: string;
  attackTotal: number;
  defenseTotal: number;
  hit: boolean;
  evadedBy?: PowerId;
  imperviousRoll?: number;
  rawDamage: number;
  finalDamage: number;
  clicksDealt: number;
  knockbackTo?: GridCoord;
  knockbackWallSlam?: boolean;
  knockbackFall?: boolean;
  ko: boolean;
}

export interface StatModifier {
  id: string;
  sourceId: string;
  targetId: string;
  stat: StatKey;
  delta: number;
  expiresOnTeamTurn: TeamId;
}

export interface OutwitEffect {
  sourceId: string;
  targetId: string;
  powerId: PowerId;
  expiresOnTeamTurn: TeamId;
}

export interface FigureState {
  instanceId: string;
  blueprintId: string;
  name: string;
  team: TeamId;
  pos: GridCoord;
  facing: number; // radians around Y axis
  clickIndex: number; // 0 .. dial.length - 1; >= dial.length means KO
  ko: boolean;
  actionTokens: number; // 0, 1, or 2
  actedThisTurn: boolean;
  freePowerUsedThisTurn: boolean;
  poisonUsedThisTurn: boolean;
}

export type GameMode = 'vs_ai' | 'hotseat';

export type MapId =
  | 'savage_land'
  | 'sakaar_arena'
  | 'the_raft'
  | 'knowhere_docks'
  | 'atlantis_reef'
  | 'jotunheim_spire'
  | 'madripoor_market'
  | 'midtown_subway'
  | 'quantum_realm'
  | 'cairo_ziggurat'
  | 'alley'
  | 'manhattan'
  | 'helicarrier'
  | 'latveria'
  | 'nexus'
  | 'stark_plaza'
  | 'asgard_bifrost'
  | 'wakanda_basin'
  | 'danger_room'
  | 'titan_crater';

export interface TeleporterPair {
  a: [number, number];
  b: [number, number];
  color?: string;
}

export interface MapDefinition {
  id: MapId;
  name: string;
  sizeLabel: string;
  sizeTier: 'small' | 'standard' | 'wide' | 'large' | 'xlarge' | 'huge' | 'massive' | 'colossal';
  tagline: string;
  theme: MapId;
  trimColor: string;
  /** Optional unified Full-3D sculpted Blender diorama board mesh ID (replaces flat mat + 1x1 props!) */
  dioramaModel?: string;
  width: number;
  height: number;
  elevated: Array<[number, number]>;
  /** Optional Level-2 elevated summit tiles (elevation = 2, default y = 0.90) */
  elevated2?: Array<[number, number]>;
  /** Optional custom world-Y heights for elevation levels [0, 1, 2] (defaults to [0, 0.45, 0.90]) */
  elevHeights?: [number, number, number];
  blocking: Array<[number, number, 'van' | 'pillar']>;
  hindering: Array<[number, number, number?]>;
  /** Optional recessed molten lava / void / abyss / crevasse / canyon chasm tiles (impassable to walkers; Flyers/Leap/Phasing cross over!) */
  lava?: Array<[number, number]>;
  /** Optional custom chasm display label, icon & blueprint tint (defaults to 'Lava Chasm', '🌋', '#f97316') */
  chasmLabel?: string;
  chasmIcon?: string;
  chasmColor?: string;
  /** Optional paired Teleporter / Warp Pads: ending a move on pad A warps immediately to unoccupied pad B (and vice versa!) */
  teleporters?: TeleporterPair[];
  heroSpawns: GridCoord[];
  villainSpawns: GridCoord[];
}

export interface CombatEvent {
  type:
    | 'move'
    | 'attack'
    | 'quake'
    | 'poison'
    | 'perplex'
    | 'outwit'
    | 'push_damage'
    | 'clear_tokens'
    | 'ko';
  actorId: string;
  targetId?: string;
  path?: GridCoord[];
  isTeleport?: boolean;
  isLeap?: boolean;
  isFlight?: boolean;
  warpedTo?: GridCoord;
  breakAwayRoll?: number;
  breakAwayFailed?: boolean;
  isRanged?: boolean;
  useBlades?: boolean;
  useEnergyExplosion?: boolean;
  expertSplit?: ExpertSplit;
  indomitableProtected?: boolean;
  outwittedPowerId?: PowerId;
  dice?: [number, number];
  isCritHit?: boolean;
  isCritMiss?: boolean;
  hit?: boolean;
  evadedBy?: PowerId;
  bladesRoll?: number;
  imperviousRoll?: number;
  attackTotal?: number;
  defenseTotal?: number;
  rawDamage?: number;
  finalDamage?: number;
  clicksDealt?: number;
  penetrating?: boolean;
  knockbackTo?: GridCoord;
  knockbackWallSlam?: boolean;
  knockbackFall?: boolean;
  multiTargetHits?: MultiTargetHit[];
  splashHits?: Array<{ targetId: string; damage: number; ko: boolean }>;
  koTargets?: string[];
  summary: string;
}

export const MIN_TEAM_POINTS = 100;
export const MAX_TEAM_POINTS = 1000;
export const DEFAULT_TEAM_POINTS = 300;
export const TEAM_POINT_STEP = 50;

export function clampTeamPoints(points: number): number {
  if (!Number.isFinite(points)) return DEFAULT_TEAM_POINTS;
  return Math.max(MIN_TEAM_POINTS, Math.min(MAX_TEAM_POINTS, Math.round(points)));
}

export interface GameState {
  mapId: MapId;
  width: number;
  height: number;
  tiles: TileData[][]; // [y][x]
  figures: FigureState[];
  activeTeam: TeamId;
  turnNumber: number;
  actionsRemaining: number;
  maxActionsPerTurn: number;
  heroPointLimit: number;
  villainPointLimit: number;
  teamMaxActions: Record<TeamId, number>;
  modifiers: StatModifier[];
  outwits: OutwitEffect[];
  winner: TeamId | null;
  mode: GameMode;
  log: string[];
}

export type ActionMode =
  | 'idle'
  | 'move'
  | 'close_attack'
  | 'blades_attack'
  | 'ranged_attack'
  | 'energy_explosion_attack'
  | 'charge_move'
  | 'charge_attack'
  | 'running_shot_move'
  | 'running_shot_attack'
  | 'perplex_target'
  | 'outwit_target'
  | 'outwit_power';
