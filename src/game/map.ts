import type { GridCoord, MapDefinition, MapId, TeamId, TileData } from './types';

export const DEFAULT_MAP_ID: MapId = 'manhattan';

export const MAPS: Record<MapId, MapDefinition> = {
  alley: {
    id: 'alley',
    name: 'Alleyway Ambush',
    sizeLabel: '8×6 • Small',
    sizeTier: 'small',
    tagline: 'Tight Hell’s Kitchen brawl — instant Turn-1 clashes & fire-escape ledges.',
    theme: 'alley',
    trimColor: '#d97706',
    width: 8,
    height: 6,
    elevated: [
      [0, 2], [0, 3],
      [7, 2], [7, 3],
    ],
    blocking: [
      [3, 2, 'van'],
      [4, 3, 'pillar'],
    ],
    hindering: [
      [2, 3], [5, 2], [1, 4], [6, 1], [2, 1], [5, 4],
    ],
    heroSpawns: [
      { x: 3, y: 5 },
      { x: 1, y: 5 },
      { x: 6, y: 5 },
    ],
    villainSpawns: [
      { x: 4, y: 0 },
      { x: 6, y: 0 },
      { x: 1, y: 0 },
    ],
  },

  manhattan: {
    id: 'manhattan',
    name: 'Downtown Manhattan',
    sizeLabel: '10×8 • Standard',
    sizeTier: 'standard',
    tagline: 'Classic Midtown intersection with flanking rooftops & street cover.',
    theme: 'manhattan',
    trimColor: '#b48a3e',
    width: 10,
    height: 8,
    elevated: [
      [1, 3], [1, 4],
      [8, 3], [8, 4],
    ],
    blocking: [
      [4, 3, 'van'],
      [5, 4, 'pillar'],
      [2, 2, 'pillar'],
      [7, 5, 'pillar'],
    ],
    hindering: [
      [3, 5], [6, 2], [4, 5], [5, 2], [2, 5], [7, 2], [0, 3], [9, 4],
    ],
    heroSpawns: [
      { x: 4, y: 7 },
      { x: 2, y: 7 },
      { x: 7, y: 7 },
    ],
    villainSpawns: [
      { x: 5, y: 0 },
      { x: 7, y: 0 },
      { x: 2, y: 0 },
    ],
  },

  helicarrier: {
    id: 'helicarrier',
    name: 'Helicarrier Deck',
    sizeLabel: '12×8 • Wide',
    sizeTier: 'wide',
    tagline: 'S.H.I.E.L.D. flight runway with twin command bridges & long sniper lanes.',
    theme: 'helicarrier',
    trimColor: '#38bdf8',
    width: 12,
    height: 8,
    elevated: [
      [0, 3], [0, 4], [1, 3],
      [10, 4], [11, 3], [11, 4],
    ],
    blocking: [
      [5, 3, 'van'],
      [6, 4, 'van'],
      [3, 2, 'pillar'],
      [8, 5, 'pillar'],
    ],
    hindering: [
      [4, 5], [7, 2], [2, 5], [9, 2], [5, 5], [6, 2], [1, 5], [10, 2],
    ],
    heroSpawns: [
      { x: 5, y: 7 },
      { x: 2, y: 7 },
      { x: 9, y: 7 },
    ],
    villainSpawns: [
      { x: 6, y: 0 },
      { x: 9, y: 0 },
      { x: 2, y: 0 },
    ],
  },

  latveria: {
    id: 'latveria',
    name: 'Castle Doom',
    sizeLabel: '12×10 • Large',
    sizeTier: 'large',
    tagline: 'King-of-the-Hill Latverian courtyard — seize the central 2×2 Arcane Dais!',
    theme: 'latveria',
    trimColor: '#10b981',
    width: 12,
    height: 10,
    elevated: [
      [5, 4], [6, 4], [5, 5], [6, 5],
      [1, 4], [1, 5],
      [10, 4], [10, 5],
    ],
    blocking: [
      [3, 3, 'pillar'],
      [8, 3, 'pillar'],
      [3, 6, 'pillar'],
      [8, 6, 'pillar'],
    ],
    hindering: [
      [4, 2], [7, 2], [4, 7], [7, 7],
      [2, 4], [9, 5], [5, 2], [6, 7],
      [1, 7], [10, 2],
    ],
    heroSpawns: [
      { x: 5, y: 9 },
      { x: 2, y: 9 },
      { x: 9, y: 9 },
    ],
    villainSpawns: [
      { x: 6, y: 0 },
      { x: 9, y: 0 },
      { x: 2, y: 0 },
    ],
  },

  nexus: {
    id: 'nexus',
    name: 'Grand Sanctum Nexus',
    sizeLabel: '14×10 • X-Large',
    sizeTier: 'xlarge',
    tagline: '140-tile multiverse arena with twin sky-bridges & central arcane spires!',
    theme: 'nexus',
    trimColor: '#eab308',
    width: 14,
    height: 10,
    elevated: [
      [2, 3], [2, 4], [2, 5],
      [11, 4], [11, 5], [11, 6],
      [6, 4], [7, 5],
    ],
    blocking: [
      [4, 2, 'pillar'],
      [9, 7, 'pillar'],
      [4, 7, 'pillar'],
      [9, 2, 'pillar'],
      [6, 6, 'pillar'],
      [7, 3, 'pillar'],
    ],
    hindering: [
      [1, 5], [12, 4], [5, 4], [8, 5],
      [3, 6], [10, 3], [6, 2], [7, 7],
      [5, 7], [8, 2], [1, 2], [12, 7],
    ],
    heroSpawns: [
      { x: 6, y: 9 },
      { x: 3, y: 9 },
      { x: 10, y: 9 },
    ],
    villainSpawns: [
      { x: 7, y: 0 },
      { x: 10, y: 0 },
      { x: 3, y: 0 },
    ],
  },

  stark_plaza: {
    id: 'stark_plaza',
    name: 'Stark Tower Plaza',
    sizeLabel: '16×12 • Huge',
    sizeTier: 'huge',
    tagline: '192-tile Avengers corporate plaza — central Arc Reactor terrace, twin helipads & convoy cover.',
    theme: 'stark_plaza',
    trimColor: '#0ea5e9',
    width: 16,
    height: 12,
    elevated: [
      [7, 5], [8, 5], [7, 6], [8, 6],
      [1, 4], [1, 5], [1, 6], [1, 7], [2, 5],
      [14, 4], [14, 5], [14, 6], [14, 7], [13, 6],
    ],
    blocking: [
      [4, 4, 'van'], [11, 7, 'van'], [4, 7, 'van'], [11, 4, 'van'],
      [6, 2, 'pillar'], [9, 9, 'pillar'], [6, 9, 'pillar'], [9, 2, 'pillar'],
    ],
    hindering: [
      [3, 2], [12, 9], [3, 9], [12, 2],
      [5, 5], [10, 6], [5, 6], [10, 5],
      [7, 3], [8, 8], [7, 8], [8, 3],
      [2, 8], [13, 3], [0, 5], [15, 6],
    ],
    heroSpawns: [
      { x: 7, y: 11 },
      { x: 4, y: 11 },
      { x: 11, y: 11 },
    ],
    villainSpawns: [
      { x: 8, y: 0 },
      { x: 11, y: 0 },
      { x: 4, y: 0 },
    ],
  },

  asgard_bifrost: {
    id: 'asgard_bifrost',
    name: 'Asgard Bifrost Bridge',
    sizeLabel: '18×12 • Huge',
    sizeTier: 'huge',
    tagline: '216-tile Rainbow Bridge spanning the cosmos — fortified gate towers & sweeping golden lanes.',
    theme: 'asgard_bifrost',
    trimColor: '#f59e0b',
    width: 18,
    height: 12,
    elevated: [
      [2, 3], [2, 4], [15, 3], [15, 4],
      [2, 7], [2, 8], [15, 7], [15, 8],
      [6, 5], [6, 6], [11, 5], [11, 6],
      [0, 5], [0, 6], [17, 5], [17, 6],
    ],
    blocking: [
      [4, 2, 'pillar'], [13, 2, 'pillar'], [4, 9, 'pillar'], [13, 9, 'pillar'],
      [8, 4, 'pillar'], [9, 7, 'pillar'], [5, 5, 'pillar'], [12, 6, 'pillar'],
      [8, 8, 'pillar'], [9, 3, 'pillar'],
    ],
    hindering: [
      [3, 5], [14, 6], [3, 6], [14, 5],
      [7, 2], [10, 9], [7, 9], [10, 2],
      [7, 5], [10, 6], [7, 6], [10, 5],
      [1, 2], [16, 9], [1, 9], [16, 2],
    ],
    heroSpawns: [
      { x: 8, y: 11 },
      { x: 4, y: 11 },
      { x: 13, y: 11 },
    ],
    villainSpawns: [
      { x: 9, y: 0 },
      { x: 13, y: 0 },
      { x: 4, y: 0 },
    ],
  },

  wakanda_basin: {
    id: 'wakanda_basin',
    name: 'Wakanda Citadel Basin',
    sizeLabel: '20×14 • Massive',
    sizeTier: 'massive',
    tagline: '280-tile Vibranium basin — seize the central Warrior’s Mesa between twin terraced ridges!',
    theme: 'wakanda_basin',
    trimColor: '#a855f7',
    width: 20,
    height: 14,
    elevated: [
      [9, 6], [10, 6], [9, 7], [10, 7], [8, 6], [11, 7],
      [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9], [2, 6],
      [18, 4], [18, 5], [18, 6], [18, 7], [18, 8], [18, 9], [17, 7],
    ],
    blocking: [
      [5, 3, 'pillar'], [14, 3, 'pillar'], [5, 10, 'pillar'], [14, 10, 'pillar'],
      [6, 6, 'pillar'], [13, 7, 'pillar'], [6, 7, 'pillar'], [13, 6, 'pillar'],
      [9, 3, 'van'], [10, 10, 'van'], [3, 2, 'pillar'], [16, 11, 'pillar'],
    ],
    hindering: [
      [4, 5], [15, 8], [4, 8], [15, 5],
      [7, 4], [12, 9], [7, 9], [12, 4],
      [8, 2], [11, 11], [8, 11], [11, 2],
      [3, 7], [16, 6], [3, 10], [16, 3],
      [7, 6], [12, 7], [9, 4], [10, 9],
      [2, 3], [17, 10],
    ],
    heroSpawns: [
      { x: 9, y: 13 },
      { x: 5, y: 13 },
      { x: 14, y: 13 },
    ],
    villainSpawns: [
      { x: 10, y: 0 },
      { x: 14, y: 0 },
      { x: 5, y: 0 },
    ],
  },

  danger_room: {
    id: 'danger_room',
    name: 'X-Mansion Danger Grounds',
    sizeLabel: '22×14 • Massive',
    sizeTier: 'massive',
    tagline: '308-tile holographic combat simulator — long catwalk spans, corner towers & sentinel kill-zones.',
    theme: 'danger_room',
    trimColor: '#f43f5e',
    width: 22,
    height: 14,
    elevated: [
      [10, 6], [11, 6], [10, 7], [11, 7],
      [4, 4], [4, 5], [4, 6], [4, 7], [4, 8], [4, 9],
      [17, 4], [17, 5], [17, 6], [17, 7], [17, 8], [17, 9],
      [1, 3], [1, 4], [1, 9], [1, 10],
      [20, 3], [20, 4], [20, 9], [20, 10],
    ],
    blocking: [
      [7, 3, 'pillar'], [14, 3, 'pillar'], [7, 10, 'pillar'], [14, 10, 'pillar'],
      [8, 6, 'van'], [13, 7, 'van'], [8, 7, 'pillar'], [13, 6, 'pillar'],
      [10, 3, 'pillar'], [11, 10, 'pillar'], [2, 6, 'van'], [19, 7, 'van'],
      [5, 2, 'pillar'], [16, 11, 'pillar'],
    ],
    hindering: [
      [6, 5], [15, 8], [6, 8], [15, 5],
      [9, 4], [12, 9], [9, 9], [12, 4],
      [3, 5], [18, 8], [3, 8], [18, 5],
      [9, 2], [12, 11], [6, 2], [15, 11],
      [10, 4], [11, 9], [7, 6], [14, 7],
      [2, 11], [19, 2], [5, 11], [16, 2],
    ],
    heroSpawns: [
      { x: 10, y: 13 },
      { x: 5, y: 13 },
      { x: 16, y: 13 },
    ],
    villainSpawns: [
      { x: 11, y: 0 },
      { x: 16, y: 0 },
      { x: 5, y: 0 },
    ],
  },

  titan_crater: {
    id: 'titan_crater',
    name: 'Titan Wasteland',
    sizeLabel: '24×16 • Colossal',
    sizeTier: 'colossal',
    tagline: 'Colossal 384-tile alien ruin — multi-ridge sieges, shattered citadel plateau & grand flanking warfare!',
    theme: 'titan_crater',
    trimColor: '#ef4444',
    width: 24,
    height: 16,
    elevated: [
      [11, 7], [12, 7], [11, 8], [12, 8], [10, 7], [13, 8], [11, 6], [12, 9],
      [5, 4], [5, 5], [6, 4], [6, 5],
      [17, 10], [17, 11], [18, 10], [18, 11],
      [17, 4], [17, 5], [18, 4], [18, 5],
      [5, 10], [5, 11], [6, 10], [6, 11],
      [1, 6], [1, 7], [1, 8], [1, 9],
      [22, 6], [22, 7], [22, 8], [22, 9],
    ],
    blocking: [
      [8, 3, 'pillar'], [15, 3, 'pillar'], [8, 12, 'pillar'], [15, 12, 'pillar'],
      [9, 6, 'pillar'], [14, 9, 'pillar'], [9, 9, 'pillar'], [14, 6, 'pillar'],
      [3, 5, 'van'], [20, 10, 'van'], [3, 10, 'van'], [20, 5, 'van'],
      [11, 3, 'van'], [12, 12, 'van'], [7, 7, 'pillar'], [16, 8, 'pillar'],
      [2, 2, 'pillar'], [21, 13, 'pillar'],
    ],
    hindering: [
      [4, 7], [19, 8], [4, 8], [19, 7],
      [8, 5], [15, 10], [8, 10], [15, 5],
      [10, 4], [13, 11], [10, 11], [13, 4],
      [6, 2], [17, 13], [6, 13], [17, 2],
      [10, 9], [13, 6], [7, 8], [16, 7],
      [3, 7], [20, 8], [9, 12], [14, 3],
      [11, 13], [12, 2], [4, 3], [19, 12],
    ],
    heroSpawns: [
      { x: 11, y: 15 },
      { x: 6, y: 15 },
      { x: 17, y: 15 },
    ],
    villainSpawns: [
      { x: 12, y: 0 },
      { x: 17, y: 0 },
      { x: 6, y: 0 },
    ],
  },
};

export const MAP_LIST: MapDefinition[] = [
  MAPS.alley,
  MAPS.manhattan,
  MAPS.helicarrier,
  MAPS.latveria,
  MAPS.nexus,
  MAPS.stark_plaza,
  MAPS.asgard_bifrost,
  MAPS.wakanda_basin,
  MAPS.danger_room,
  MAPS.titan_crater,
];

export function getMapDefinition(mapId: MapId = DEFAULT_MAP_ID): MapDefinition {
  return MAPS[mapId] ?? MAPS[DEFAULT_MAP_ID];
}

// Backwards-compatible default exports
export const BOARD_WIDTH = MAPS.manhattan.width;
export const BOARD_HEIGHT = MAPS.manhattan.height;
export const HERO_SPAWNS: GridCoord[] = MAPS.manhattan.heroSpawns;
export const VILLAIN_SPAWNS: GridCoord[] = MAPS.manhattan.villainSpawns;

export function createArenaTiles(mapId: MapId = DEFAULT_MAP_ID): TileData[][] {
  const map = getMapDefinition(mapId);
  const tiles: TileData[][] = [];
  for (let y = 0; y < map.height; y++) {
    const row: TileData[] = [];
    for (let x = 0; x < map.width; x++) {
      row.push({
        x,
        y,
        terrain: 'clear',
        elevation: 0,
        startZone: y === map.height - 1 ? 'heroes' : y === 0 ? 'villains' : undefined,
      });
    }
    tiles.push(row);
  }

  const setTile = (
    x: number,
    y: number,
    terrain: TileData['terrain'],
    elevation: number,
    propVariant?: string,
  ) => {
    tiles[y][x] = {
      ...tiles[y][x],
      terrain,
      elevation,
      propVariant,
    };
  };

  for (const [x, y] of map.elevated) {
    setTile(x, y, 'elevated', 1, 'elevated');
  }
  for (const [x, y, prop] of map.blocking) {
    setTile(x, y, 'blocking', 1, prop);
  }
  for (const [x, y] of map.hindering) {
    setTile(x, y, 'hindering', 0, 'rubble');
  }

  return tiles;
}

/**
 * Generates up to `count` clean, non-overlapping spawn tiles for a team on any arena size.
 * Uses the map's curated starting spots first (preserving exact 3v3 positions), then expands
 * symmetrically across the starting row and gracefully spills into the next back row for 9-12 figure mega-armies.
 */
export function getTeamSpawnPositions(
  map: MapDefinition,
  tiles: TileData[][],
  team: TeamId,
  count: number,
): GridCoord[] {
  const result: GridCoord[] = [];
  const used = new Set<string>();
  const tryPush = (x: number, y: number, allowElevated = false) => {
    if (result.length >= count) return;
    if (x < 0 || x >= map.width || y < 0 || y >= map.height) return;
    const key = `${x},${y}`;
    if (used.has(key)) return;
    const tile = tiles[y]?.[x];
    if (!tile || tile.terrain === 'blocking') return;
    if (!allowElevated && tile.elevation > 0) return;
    used.add(key);
    result.push({ x, y });
  };

  // 1. Curated primary spawns first
  const curated = team === 'heroes' ? map.heroSpawns : map.villainSpawns;
  for (const c of curated) {
    tryPush(c.x, c.y, false);
  }

  // 2. Expand symmetrically outward from center across back rows (y = height-1, height-2, ... for heroes; 0, 1, ... for villains)
  const midX = (map.width - 1) / 2;
  const colOrder = Array.from({ length: map.width }, (_, x) => x).sort(
    (a, b) => Math.abs(a - midX) - Math.abs(b - midX) || a - b,
  );
  const maxDepth = Math.min(3, Math.floor(map.height / 2));
  for (let pass = 0; pass < 2 && result.length < count; pass++) {
    const allowElevated = pass === 1;
    for (let depth = 0; depth < maxDepth && result.length < count; depth++) {
      const y = team === 'heroes' ? map.height - 1 - depth : depth;
      for (const x of colOrder) {
        tryPush(x, y, allowElevated);
        if (result.length >= count) break;
      }
    }
  }

  return result;
}
