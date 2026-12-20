import type { GridCoord, MapDefinition, MapId, TileData } from './types';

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
};

export const MAP_LIST: MapDefinition[] = [
  MAPS.alley,
  MAPS.manhattan,
  MAPS.helicarrier,
  MAPS.latveria,
  MAPS.nexus,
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
