import type { GridCoord, MapDefinition, MapId, TeamId, TileData } from './types';

export const DEFAULT_MAP_ID: MapId = 'manhattan';
export const INITIAL_UI_MAP_ID: MapId = 'alley';

export const MAPS: Record<MapId, MapDefinition> = {
  savage_land: {
    id: 'savage_land',
    name: 'The Savage Land',
    sizeLabel: '14×10 • X-Large',
    sizeTier: 'xlarge',
    tagline: 'Full-3D prehistoric caldera — molten lava river, twin arched stone bridges, Mayan temples & T-Rex fossil!',
    theme: 'savage_land',
    trimColor: '#f97316',
    dioramaModel: 'diorama_savage_land',
    width: 14,
    height: 10,
    elevated: [
      [10, 1], [11, 1], [10, 2], [11, 2],
      [2, 7], [3, 7], [2, 8], [3, 8],
    ],
    blocking: [
      [2, 1, 'van'], [3, 1, 'van'], [4, 1, 'van'],
      [6, 2, 'pillar'], [7, 7, 'pillar'],
      [1, 2, 'pillar'], [12, 7, 'pillar'],
    ],
    hindering: [
      [2, 3], [5, 3], [8, 3], [11, 3],
      [2, 6], [5, 6], [8, 6], [11, 6],
      [6, 7], [7, 2], [0, 7], [13, 2],
    ],
    lava: [
      [0, 4], [1, 4], [2, 4], [0, 5], [1, 5],
      [5, 4], [6, 4], [7, 4], [8, 4], [5, 5], [6, 5], [7, 5], [8, 5],
      [11, 4], [12, 4], [13, 4], [11, 5], [12, 5], [13, 5],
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

  sakaar_arena: {
    id: 'sakaar_arena',
    name: 'Sakaar Grandmaster’s Arena',
    sizeLabel: '14×14 • Huge',
    sizeTier: 'huge',
    tagline: 'Full-3D sandstone colosseum — 2-level stepped stadium tiers, spiked chariots, bronze statues & holo-banners!',
    theme: 'sakaar_arena',
    trimColor: '#14b8a6',
    dioramaModel: 'diorama_sakaar',
    width: 14,
    height: 14,
    elevated: [
      [2, 4], [2, 5], [2, 6], [2, 7], [2, 8], [2, 9],
      [1, 3], [1, 4], [1, 9], [1, 10],
      [11, 4], [11, 5], [11, 6], [11, 7], [11, 8], [11, 9],
      [12, 3], [12, 4], [12, 9], [12, 10],
    ],
    elevated2: [
      [1, 5], [1, 6], [1, 7], [1, 8],
      [12, 5], [12, 6], [12, 7], [12, 8],
    ],
    blocking: [
      [5, 6, 'van'], [8, 7, 'van'],
      [4, 2, 'pillar'], [9, 2, 'pillar'], [4, 11, 'pillar'], [9, 11, 'pillar'],
    ],
    hindering: [
      [6, 4], [7, 4], [6, 9], [7, 9],
      [4, 6], [4, 7], [9, 6], [9, 7],
      [3, 2], [10, 2], [3, 11], [10, 11],
    ],
    heroSpawns: [
      { x: 6, y: 13 },
      { x: 4, y: 13 },
      { x: 9, y: 13 },
    ],
    villainSpawns: [
      { x: 7, y: 0 },
      { x: 9, y: 0 },
      { x: 4, y: 0 },
    ],
  },

  the_raft: {
    id: 'the_raft',
    name: 'The Raft: Super-Prison',
    sizeLabel: '14×10 • X-Large',
    sizeTier: 'xlarge',
    tagline: 'Full-3D cutaway prison cellblock — central armored watchtower, crimson laser cells & overturned riot vans!',
    theme: 'the_raft',
    trimColor: '#ef4444',
    dioramaModel: 'diorama_raft',
    width: 14,
    height: 10,
    elevated: [
      [6, 4], [7, 4], [6, 5], [7, 5],
      [1, 4], [1, 5], [12, 4], [12, 5],
    ],
    blocking: [
      [4, 2, 'pillar'], [5, 2, 'pillar'], [8, 2, 'pillar'], [9, 2, 'pillar'],
      [4, 7, 'pillar'], [5, 7, 'pillar'], [8, 7, 'pillar'], [9, 7, 'pillar'],
      [3, 3, 'pillar'], [10, 6, 'pillar'],
      [3, 5, 'van'], [10, 4, 'van'],
    ],
    hindering: [
      [5, 4], [8, 5], [5, 5], [8, 4],
      [2, 2], [11, 7], [2, 7], [11, 2],
      [6, 1], [7, 8],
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

  knowhere_docks: {
    id: 'knowhere_docks',
    name: 'Knowhere: Celestial Docks',
    sizeLabel: '16×12 • Huge',
    sizeTier: 'huge',
    tagline: 'Full-3D cosmic bone foundry — starry space void, crystal bridges, Celestial ribs & golden flank warps!',
    theme: 'knowhere_docks',
    trimColor: '#f59e0b',
    dioramaModel: 'diorama_knowhere',
    width: 16,
    height: 12,
    chasmLabel: 'Space Void',
    chasmIcon: '🌌',
    chasmColor: '#6366f1',
    elevated: [
      [1, 2], [2, 2], [1, 3], [2, 3],
      [13, 8], [14, 8], [13, 9], [14, 9],
    ],
    blocking: [
      [6, 1, 'van'], [9, 10, 'van'],
      [3, 2, 'pillar'], [12, 9, 'pillar'],
      [0, 3, 'pillar'], [1, 9, 'pillar'], [14, 2, 'pillar'], [15, 8, 'pillar'],
      [10, 2, 'pillar'], [5, 9, 'pillar'],
    ],
    hindering: [
      [4, 3], [7, 3], [11, 3],
      [4, 8], [8, 8], [11, 8],
      [2, 7], [13, 4], [6, 4], [9, 7],
      [1, 1], [14, 10],
    ],
    lava: [
      [0, 5], [1, 5], [2, 5], [0, 6], [1, 6], [2, 6],
      [5, 5], [6, 5], [5, 6], [6, 6],
      [9, 5], [10, 5], [9, 6], [10, 6],
      [13, 5], [14, 5], [15, 5], [13, 6], [14, 6], [15, 6],
    ],
    teleporters: [
      { a: [0, 2], b: [15, 9], color: '#f59e0b' },
      { a: [0, 9], b: [15, 2], color: '#a855f7' },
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

  atlantis_reef: {
    id: 'atlantis_reef',
    name: 'Atlantis Royal Reef',
    sizeLabel: '14×10 • X-Large',
    sizeTier: 'xlarge',
    tagline: 'Full-3D sunken marble reef — abyssal ocean trench, trident terraces, glass domes & bioluminescent kelp!',
    theme: 'atlantis_reef',
    trimColor: '#06b6d4',
    dioramaModel: 'diorama_atlantis',
    width: 14,
    height: 10,
    chasmLabel: 'Abyssal Trench',
    chasmIcon: '🌊',
    chasmColor: '#0284c7',
    elevated: [
      [0, 3], [1, 3], [0, 4], [1, 4], [0, 5], [1, 5],
      [12, 4], [13, 4], [12, 5], [13, 5], [12, 6], [13, 6],
    ],
    blocking: [
      [1, 2, 'pillar'], [12, 7, 'pillar'],
      [3, 3, 'van'], [10, 6, 'van'],
      [2, 7, 'pillar'], [11, 2, 'pillar'],
      [4, 1, 'pillar'], [9, 8, 'pillar'],
    ],
    hindering: [
      [5, 1], [5, 3], [5, 5], [5, 7],
      [8, 2], [8, 4], [8, 6], [8, 8],
      [3, 6], [10, 3], [2, 1], [11, 8],
    ],
    lava: [
      [6, 0], [7, 0], [6, 1], [7, 1],
      [6, 4], [7, 4], [6, 5], [7, 5],
      [6, 8], [7, 8], [6, 9], [7, 9],
    ],
    heroSpawns: [
      { x: 3, y: 9 },
      { x: 10, y: 9 },
      { x: 4, y: 9 },
    ],
    villainSpawns: [
      { x: 10, y: 0 },
      { x: 3, y: 0 },
      { x: 9, y: 0 },
    ],
  },

  jotunheim_spire: {
    id: 'jotunheim_spire',
    name: 'Jotunheim Frozen Spire',
    sizeLabel: '12×10 • Large',
    sizeTier: 'large',
    tagline: 'Full-3D Arctic frost sanctuary — aurora glacier crevasse, crystal ice bridges & frozen Viking longship!',
    theme: 'jotunheim_spire',
    trimColor: '#38bdf8',
    dioramaModel: 'diorama_jotunheim',
    width: 12,
    height: 10,
    chasmLabel: 'Ice Crevasse',
    chasmIcon: '❄️',
    chasmColor: '#38bdf8',
    elevated: [
      [0, 2], [1, 2], [0, 3], [1, 3],
      [10, 6], [11, 6], [10, 7], [11, 7],
    ],
    blocking: [
      [4, 2, 'van'], [5, 2, 'van'],
      [2, 1, 'pillar'], [9, 1, 'pillar'], [2, 8, 'pillar'], [9, 8, 'pillar'],
      [6, 7, 'pillar'],
    ],
    hindering: [
      [3, 3], [7, 3], [4, 6], [8, 6],
      [1, 7], [10, 2], [5, 8], [6, 1],
      [3, 7], [8, 2],
    ],
    lava: [
      [0, 4], [1, 4], [0, 5], [1, 5],
      [4, 4], [5, 4], [6, 4], [7, 4], [4, 5], [5, 5], [6, 5], [7, 5],
      [10, 4], [11, 4], [10, 5], [11, 5],
    ],
    heroSpawns: [
      { x: 5, y: 9 },
      { x: 3, y: 9 },
      { x: 8, y: 9 },
    ],
    villainSpawns: [
      { x: 6, y: 0 },
      { x: 8, y: 0 },
      { x: 3, y: 0 },
    ],
  },

  madripoor_market: {
    id: 'madripoor_market',
    name: 'Madripoor Neon Sky-Market',
    sizeLabel: '12×8 • Wide',
    sizeTier: 'wide',
    tagline: 'Full-3D rain-slick noir rooftops — neon street canyon, steel skybridge, tram gantry & lantern noodle stalls!',
    theme: 'madripoor_market',
    trimColor: '#ec4899',
    dioramaModel: 'diorama_madripoor',
    width: 12,
    height: 8,
    chasmLabel: 'Street Canyon',
    chasmIcon: '🌆',
    chasmColor: '#ec4899',
    elevated: [
      [0, 2], [1, 2], [0, 3], [1, 3],
      [10, 4], [11, 4], [10, 5], [11, 5],
    ],
    blocking: [
      [2, 1, 'pillar'], [9, 6, 'pillar'],
      [3, 3, 'van'], [8, 4, 'van'],
      [1, 6, 'pillar'], [10, 1, 'pillar'],
    ],
    hindering: [
      [3, 1], [4, 2], [4, 5], [3, 6],
      [7, 2], [7, 5], [8, 1], [8, 6],
      [2, 5], [9, 2],
    ],
    lava: [
      [5, 0], [6, 0], [5, 1], [6, 1],
      [5, 3], [6, 3], [5, 4], [6, 4],
      [5, 6], [6, 6], [5, 7], [6, 7],
    ],
    heroSpawns: [
      { x: 2, y: 7 },
      { x: 9, y: 7 },
      { x: 3, y: 7 },
    ],
    villainSpawns: [
      { x: 9, y: 0 },
      { x: 2, y: 0 },
      { x: 8, y: 0 },
    ],
  },

  midtown_subway: {
    id: 'midtown_subway',
    name: 'Midtown Subway & Oscorp Vault',
    sizeLabel: '18×8 • X-Large',
    sizeTier: 'xlarge',
    tagline: 'Full-3D NYC express station — continuous raised platforms, sunken double tracks, twin MTA cars & breached Oscorp vault!',
    theme: 'midtown_subway',
    trimColor: '#22c55e',
    dioramaModel: 'diorama_subway',
    width: 18,
    height: 8,
    elevated: [
      // Continuous full-length North Platform (y=0,1,2) minus blocking columns (4,2),(13,2) & hindering cover
      [0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [5, 0], [6, 0], [7, 0], [8, 0], [9, 0], [10, 0], [11, 0], [12, 0], [13, 0], [14, 0], [15, 0], [16, 0], [17, 0],
      [0, 1], [1, 1], [4, 1], [5, 1], [7, 1], [8, 1], [9, 1], [10, 1], [12, 1], [13, 1], [16, 1], [17, 1],
      [0, 2], [1, 2], [2, 2], [3, 2], [5, 2], [6, 2], [7, 2], [8, 2], [9, 2], [10, 2], [11, 2], [12, 2], [14, 2], [15, 2], [16, 2], [17, 2],
      // Continuous full-length South Platform (y=5,6,7) minus blocking columns (4,5),(13,5) & hindering cover
      [0, 5], [1, 5], [2, 5], [3, 5], [5, 5], [6, 5], [7, 5], [8, 5], [9, 5], [10, 5], [11, 5], [12, 5], [14, 5], [15, 5], [16, 5], [17, 5],
      [0, 6], [1, 6], [3, 6], [4, 6], [6, 6], [7, 6], [10, 6], [11, 6], [13, 6], [14, 6], [16, 6], [17, 6],
      [0, 7], [1, 7], [2, 7], [3, 7], [4, 7], [5, 7], [6, 7], [7, 7], [8, 7], [9, 7], [10, 7], [11, 7], [12, 7], [13, 7], [14, 7], [15, 7], [16, 7], [17, 7],
    ],
    blocking: [
      [5, 3, 'van'], [6, 3, 'van'], [7, 3, 'van'], [8, 3, 'van'],
      [9, 4, 'van'], [10, 4, 'van'], [11, 4, 'van'], [12, 4, 'van'],
      [4, 2, 'pillar'], [13, 2, 'pillar'], [4, 5, 'pillar'], [13, 5, 'pillar'],
    ],
    hindering: [
      [2, 1, 1], [3, 1, 1], [14, 1, 1], [15, 1, 1],
      [6, 1, 1], [11, 1, 1],
      [2, 6, 1], [5, 6, 1], [8, 6, 1], [9, 6, 1], [12, 6, 1], [15, 6, 1],
      [2, 3], [15, 4],
    ],
    heroSpawns: [
      { x: 8, y: 7 },
      { x: 5, y: 7 },
      { x: 12, y: 7 },
    ],
    villainSpawns: [
      { x: 9, y: 0 },
      { x: 12, y: 0 },
      { x: 5, y: 0 },
    ],
  },

  quantum_realm: {
    id: 'quantum_realm',
    name: 'The Quantum Realm',
    sizeLabel: '14×14 • Huge',
    sizeTier: 'huge',
    tagline: 'Full-3D subatomic archipelago — 4 floating crystal islands, energy light-bridges & diagonal Warp Rings!',
    theme: 'quantum_realm',
    trimColor: '#a855f7',
    dioramaModel: 'diorama_quantum',
    width: 14,
    height: 14,
    elevated: [
      // NW Island (3x3 ring around blocking Gyroscope at 3,3)
      [2, 2], [3, 2], [4, 2], [2, 3], [4, 3], [2, 4], [3, 4], [4, 4],
      // NE Island (3x3 ring around blocking Quartz Polyhedron at 10,3)
      [9, 2], [10, 2], [11, 2], [9, 3], [11, 3], [9, 4], [10, 4], [11, 4],
      // SW Island (3x3 ring around blocking Quartz Polyhedron at 3,10)
      [2, 9], [3, 9], [4, 9], [2, 10], [4, 10], [2, 11], [3, 11], [4, 11],
      // SE Island (3x3 ring around blocking Gyroscope at 10,10)
      [9, 9], [10, 9], [11, 9], [9, 10], [11, 10], [9, 11], [10, 11], [11, 11],
      // 4 Glowing Quantum Light-Bridges linking all 4 islands
      [5, 3], [6, 3], [7, 3], [8, 3],
      [5, 10], [6, 10], [7, 10], [8, 10],
      [3, 5], [3, 6], [3, 7], [3, 8],
      [10, 5], [10, 6], [10, 7], [10, 8],
    ],
    blocking: [
      [3, 3, 'pillar'], [10, 10, 'pillar'],
      [10, 3, 'van'], [3, 10, 'van'],
      [1, 6, 'pillar'], [12, 7, 'pillar'],
      [6, 1, 'pillar'], [7, 12, 'pillar'],
    ],
    hindering: [
      [5, 5], [8, 5], [5, 8], [8, 8],
      [6, 6], [7, 7],
      [1, 3], [12, 10],
    ],
    teleporters: [
      { a: [2, 2], b: [11, 11], color: '#22d3ee' },
      { a: [11, 2], b: [2, 11], color: '#e879f9' },
    ],
    heroSpawns: [
      { x: 6, y: 13 },
      { x: 4, y: 13 },
      { x: 9, y: 13 },
    ],
    villainSpawns: [
      { x: 7, y: 0 },
      { x: 9, y: 0 },
      { x: 4, y: 0 },
    ],
  },

  cairo_ziggurat: {
    id: 'cairo_ziggurat',
    name: 'Cairo: Apocalypse Ziggurat',
    sizeLabel: '16×14 • Massive',
    sizeTier: 'massive',
    tagline: 'Full-3D sunlit desert temple — climbable 2-tier Celestial pyramid, obsidian Anubis statues & gilded obelisks!',
    theme: 'cairo_ziggurat',
    trimColor: '#eab308',
    dioramaModel: 'diorama_cairo',
    width: 16,
    height: 14,
    elevated: [
      [6, 4], [7, 4], [8, 4], [9, 4],
      [5, 5], [6, 5], [7, 5], [8, 5], [9, 5], [10, 5],
      [5, 6], [6, 6], [9, 6], [10, 6],
      [5, 7], [6, 7], [9, 7], [10, 7],
      [5, 8], [6, 8], [7, 8], [8, 8], [9, 8], [10, 8],
      [6, 9], [7, 9], [8, 9], [9, 9],
    ],
    elevated2: [
      [7, 6], [8, 6], [7, 7], [8, 7],
    ],
    blocking: [
      [5, 2, 'van'], [10, 2, 'van'],
      [3, 2, 'pillar'], [12, 2, 'pillar'],
      [3, 11, 'pillar'], [12, 11, 'pillar'],
      [1, 6, 'pillar'], [14, 7, 'pillar'],
    ],
    hindering: [
      [2, 5], [2, 8], [13, 5], [13, 8],
      [6, 2], [9, 2], [6, 11], [9, 11],
      [4, 4], [11, 4], [4, 9], [11, 9],
    ],
    heroSpawns: [
      { x: 7, y: 13 },
      { x: 4, y: 13 },
      { x: 11, y: 13 },
    ],
    villainSpawns: [
      { x: 8, y: 0 },
      { x: 11, y: 0 },
      { x: 4, y: 0 },
    ],
  },

  alley: {
    id: 'alley',
    name: 'Alleyway Ambush',
    sizeLabel: '8×6 • Small',
    sizeTier: 'small',
    tagline: 'Full-3D Hell’s Kitchen brick alley — warm cozy streetlights, fire-escape landings, green dumpster & steam stack!',
    theme: 'alley',
    trimColor: '#d97706',
    dioramaModel: 'diorama_alley',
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
    tagline: 'Full-3D Midtown 4-way cross-street — corner brick brownstones, Art-Deco limestone facade, subway entrance, Yellow Cab & newsstands!',
    theme: 'manhattan',
    trimColor: '#b48a3e',
    dioramaModel: 'diorama_manhattan',
    width: 10,
    height: 8,
    elevHeights: [0, 0.72, 1.00],
    elevated: [
      // SW Brownstone Lower Roof Deck (elev=1, y=0.72)
      [1, 6], [1, 7],
      // NE Brownstone Full-Story Corner Rooftop (elev=1, y=0.72)
      [8, 0], [9, 0], [8, 1], [9, 1],
    ],
    elevated2: [
      // SW Brownstone Upper Roof Level (elev=2, y=1.00 — 2-level stepped roof!)
      [0, 6], [0, 7],
    ],
    blocking: [
      // NW Art-Deco Limestone Corner Building + Green Subway Entrance
      [0, 0, 'pillar'], [1, 0, 'pillar'], [1, 1, 'pillar'],
      // Classic Yellow Checker Cab on Westbound EW Avenue approaching crosswalk
      [2, 4, 'van'],
      // 3 Forest-Green NYC Newsstands on SW, NE, and SE sidewalk corners
      [2, 5, 'pillar'], [6, 1, 'pillar'], [6, 6, 'pillar'],
    ],
    hindering: [
      // Street trees, traffic signal, umbrella hot-dog carts, mailboxes & concrete barriers
      [2, 0], [3, 2], [0, 5], [3, 5], [3, 6],
      [8, 2], [7, 2], [7, 5], [8, 5], [9, 5],
    ],
    heroSpawns: [
      { x: 4, y: 7 },
      { x: 5, y: 7 },
      { x: 3, y: 7 },
    ],
    villainSpawns: [
      { x: 5, y: 0 },
      { x: 4, y: 0 },
      { x: 6, y: 0 },
    ],
  },

  helicarrier: {
    id: 'helicarrier',
    name: 'Helicarrier Deck',
    sizeLabel: '12×8 • Wide',
    sizeTier: 'wide',
    tagline: 'Full-3D S.H.I.E.L.D. flight deck — 4 glowing lift turbines, parked Quinjets, twin bridges & CIWS radar turrets!',
    theme: 'helicarrier',
    trimColor: '#38bdf8',
    dioramaModel: 'diorama_helicarrier',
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
    tagline: 'Full-3D gothic Latverian courtyard — central 2×2 Arcane Dais, hooded Doom statues, emerald braziers & castle gate!',
    theme: 'latveria',
    trimColor: '#10b981',
    dioramaModel: 'diorama_latveria',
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
    tagline: 'Full-3D Sanctum Sanctorum hall — jewel-lit Seal of Vishanti rose window, wall-flush oak balconies, stepped white marble daises & sling-ring portals!',
    theme: 'nexus',
    trimColor: '#eab308',
    dioramaModel: 'diorama_nexus',
    width: 14,
    height: 10,
    elevated: [
      // West Carved Oak Library Balcony (flush against West wall x=0)
      [0, 3], [0, 4], [0, 5], [1, 3], [1, 4], [1, 5],
      // East Carved Oak Library Balcony (flush against East wall x=13)
      [12, 3], [12, 4], [12, 5], [13, 3], [13, 4], [13, 5],
      // Twin Stepped White-Marble Arcane Daises flanking North & South of the open golden mandala
      [6, 2], [7, 2], [6, 7], [7, 7],
    ],
    blocking: [
      // 3 Blazing Golden Sling-Ring Portals
      [3, 2, 'van'], [9, 1, 'van'], [10, 6, 'van'],
      // 4 Glowing Violet Astral Crystal Spire Pedestals framing the central mandala
      [4, 3, 'pillar'], [4, 7, 'pillar'], [9, 3, 'pillar'], [9, 6, 'pillar'],
    ],
    hindering: [
      // Glowing velvet-draped orbs, freestanding mahogany bookcases, brass armillaries, chests & lectern
      [4, 5], [8, 2],
      [3, 4], [3, 6], [10, 3], [10, 5],
      [2, 2], [5, 8], [11, 7],
      [4, 1], [10, 7], [8, 1],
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
    tagline: 'Full-3D Avengers rooftop plaza — glowing Arc Reactor terrace, holographic Stark pylons, Quinjet pads & hover-SUVs!',
    theme: 'stark_plaza',
    trimColor: '#0ea5e9',
    dioramaModel: 'diorama_stark',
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
    tagline: 'Full-3D crystalline Rainbow Bridge — cosmic starfield deck, golden winged pillars, eternal braziers & Asgard gate!',
    theme: 'asgard_bifrost',
    trimColor: '#f59e0b',
    dioramaModel: 'diorama_asgard',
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
    tagline: 'Full-3D Vibranium canyon — two-tiered Warrior’s Mesa, boundary-flush cliff terraces, cascading waterfalls, Royal Talons & amethyst crystals!',
    theme: 'wakanda_basin',
    trimColor: '#a855f7',
    dioramaModel: 'diorama_wakanda',
    width: 20,
    height: 14,
    elevated: [
      // Central Warrior's Mesa Tier-1 Rocky Ring surrounding Tier-2 Summit
      [8, 5], [9, 5], [10, 5], [11, 5],
      [8, 6], [11, 6], [8, 7], [11, 7],
      [8, 8], [9, 8], [10, 8], [11, 8],
      // West Boundary-Flush Tier-1 Canyon Cliff Terrace (x=0..2)
      [0, 4], [0, 9], [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9], [2, 5], [2, 6],
      // East Boundary-Flush Tier-1 Canyon Cliff Terrace (x=17..19)
      [19, 4], [19, 9], [18, 4], [18, 5], [18, 6], [18, 7], [18, 8], [18, 9], [17, 7], [17, 8],
    ],
    elevated2: [
      // Central Warrior's Mesa Tier-2 Upper Summit Dais
      [9, 6], [10, 6], [9, 7], [10, 7],
      // West Boundary-Flush Tier-2 Upper Cliff Rim (x=0)
      [0, 5], [0, 6], [0, 7], [0, 8],
      // East Boundary-Flush Tier-2 Upper Cliff Rim (x=19)
      [19, 5], [19, 6], [19, 7], [19, 8],
    ],
    blocking: [
      // 2 Sculpted Royal Talon Hover-Skiffs in NW & SE quadrants
      [6, 2, 'van'], [13, 11, 'van'],
      // 2 Dramatic Glowing Amethyst Crystal Clusters in SW & NE quadrants
      [4, 9, 'pillar'], [15, 4, 'pillar'],
      // 8 Obsidian Wakandan Rune Obelisks
      [6, 5, 'pillar'], [13, 8, 'pillar'], [6, 8, 'pillar'], [13, 5, 'pillar'],
      [9, 2, 'pillar'], [10, 11, 'pillar'], [13, 2, 'pillar'], [6, 11, 'pillar'],
    ],
    hindering: [
      // 4 Glowing Bronze Tribal Fire Braziers flanking the Central Mesa
      [7, 5], [12, 5], [7, 8], [12, 8],
      // 12 Carved Sandstone Wakandan Chevron Cover Walls
      [4, 5], [5, 6], [5, 9], [4, 11], [8, 10], [11, 3],
      [14, 4], [15, 8], [14, 8], [15, 2], [7, 4], [12, 9],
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
    tagline: 'Full-3D X-Mansion combat chamber — hard-light grid, Sentinel mecha busts, yellow catwalks & observation deck!',
    theme: 'danger_room',
    trimColor: '#f43f5e',
    dioramaModel: 'diorama_danger',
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
    tagline: 'Colossal 384-tile alien wasteland — ruined citadel plateau, fallen Q-ship ribs, shattered monoliths & amber dust!',
    theme: 'titan_crater',
    trimColor: '#ef4444',
    dioramaModel: 'diorama_titan',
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
  MAPS.madripoor_market,
  MAPS.latveria,
  MAPS.jotunheim_spire,
  MAPS.nexus,
  MAPS.savage_land,
  MAPS.the_raft,
  MAPS.atlantis_reef,
  MAPS.midtown_subway,
  MAPS.stark_plaza,
  MAPS.knowhere_docks,
  MAPS.sakaar_arena,
  MAPS.quantum_realm,
  MAPS.asgard_bifrost,
  MAPS.cairo_ziggurat,
  MAPS.wakanda_basin,
  MAPS.danger_room,
  MAPS.titan_crater,
];

export const ALL_DIORAMA_MODEL_IDS: string[] = MAP_LIST
  .map((m) => m.dioramaModel)
  .filter((id): id is string => Boolean(id));

export interface MapTerrainProps {
  elev: string;
  blockA: string;
  blockB: string;
  hind: string;
  /** When true, pillar tiles alternate between blockA and blockB so both bespoke obstacles appear across pillar-only maps */
  alternatePillars?: boolean;
  /** Optional subtle yaw angle (radians) for blockA vehicle/feature orientation */
  blockAYaw?: number;
}

export const MAP_TERRAIN_PROPS: Partial<Record<MapId, MapTerrainProps>> = {
  alley: {
    elev: 'terrain_alley_elev',
    blockA: 'terrain_alley_block_a', // Industrial Dumpster
    blockB: 'terrain_alley_block_b', // Brick Chimney & Steam Vent
    hind: 'terrain_alley_hind',
    blockAYaw: 0.14,
  },
  manhattan: {
    elev: 'terrain_manhattan_elev',
    blockA: 'terrain_manhattan_block_a', // Classic NYC Yellow Checker Cab
    blockB: 'terrain_manhattan_block_b', // Midtown Newsstand & Street Lamp
    hind: 'terrain_manhattan_hind',
    blockAYaw: 0.22,
  },
  helicarrier: {
    elev: 'terrain_helicarrier_elev',
    blockA: 'terrain_helicarrier_block_a', // Parked S.H.I.E.L.D. Quinjet
    blockB: 'terrain_helicarrier_block_b', // Carrier Radar & CIWS Turret
    hind: 'terrain_helicarrier_hind',
    blockAYaw: 0.18,
  },
  latveria: {
    elev: 'terrain_latveria_elev',
    blockA: 'terrain_latveria_block_a', // Hooded Iron Doom-Monarch Statue
    blockB: 'terrain_latveria_block_b', // Emerald Arcane Brazier Spire
    hind: 'terrain_latveria_hind',
    alternatePillars: true,
  },
  nexus: {
    elev: 'terrain_nexus_elev',
    blockA: 'terrain_nexus_block_a', // Spinning Golden Multiverse Portal
    blockB: 'terrain_nexus_block_b', // Sanctum Relic & Astral Crystal Spire
    hind: 'terrain_nexus_hind',
    alternatePillars: true,
  },
  stark_plaza: {
    elev: 'terrain_stark_elev',
    blockA: 'terrain_stark_block_a', // Stark Tactical Hover-SUV
    blockB: 'terrain_stark_block_b', // Holographic Arc-Reactor Pylon
    hind: 'terrain_stark_hind',
    blockAYaw: 0.2,
  },
  asgard_bifrost: {
    elev: 'terrain_asgard_elev',
    blockA: 'terrain_asgard_block_a', // Golden Asgardian Winged Gate Pillar
    blockB: 'terrain_asgard_block_b', // Eternal Flame Brazier Monument
    hind: 'terrain_asgard_hind',
    alternatePillars: true,
  },
  wakanda_basin: {
    elev: 'terrain_wakanda_elev',
    blockA: 'terrain_wakanda_block_b', // Royal Talon Hover-Skiff ('van' slot)
    blockB: 'terrain_wakanda_block_a', // Black Panther Vibranium Totem Spire ('pillar' slot)
    hind: 'terrain_wakanda_hind',
    blockAYaw: 0.16,
  },
  danger_room: {
    elev: 'terrain_danger_elev',
    blockA: 'terrain_danger_block_a', // Sentinel Mecha Head & Hydraulic Mount
    blockB: 'terrain_danger_block_b', // Laser-Turret Emitter Tower
    hind: 'terrain_danger_hind',
    blockAYaw: 0.0,
  },
  titan_crater: {
    elev: 'terrain_titan_elev',
    blockA: 'terrain_titan_block_a', // Crashed Alien Q-Ship Rib & Engine Fin
    blockB: 'terrain_titan_block_b', // Gravity-Shattered Alien Monolith
    hind: 'terrain_titan_hind',
    blockAYaw: 0.28,
  },
};

export const ALL_TERRAIN_PROP_IDS: string[] = Array.from(
  new Set(
    Object.values(MAP_TERRAIN_PROPS)
      .filter((p): p is MapTerrainProps => Boolean(p))
      .flatMap((p) => [p.elev, p.blockA, p.blockB, p.hind]),
  ),
);

/** Resolves the bespoke map-tailored mesh ID and subtle yaw rotation for any tile prop. */
export function resolveTilePropMesh(
  mapId: MapId,
  propVariant: string | undefined,
  x: number,
  y: number,
): { meshId: string; rotY: number } | null {
  if (!propVariant) return null;
  if (MAPS[mapId]?.dioramaModel) return null; // Full-3D diorama board already includes all sculpted terrain!
  const theme = MAP_TERRAIN_PROPS[mapId] ?? MAP_TERRAIN_PROPS.manhattan!;
  if (propVariant === 'elevated') {
    return { meshId: theme.elev, rotY: 0 };
  }
  if (propVariant === 'rubble') {
    return { meshId: theme.hind, rotY: ((x * 7 + y * 13) % 4) * (Math.PI / 2) };
  }
  if (propVariant === 'van') {
    const sign = (x + y) % 2 === 0 ? 1 : -1;
    return { meshId: theme.blockA, rotY: (theme.blockAYaw ?? 0) * sign };
  }
  if (propVariant === 'pillar') {
    if (theme.alternatePillars) {
      const useA = (x * 3 + y) % 2 === 0;
      const rot = useA ? ((x % 2 === 0 ? 0 : Math.PI) * 0.25) : ((x + y) % 4) * (Math.PI / 2);
      return { meshId: useA ? theme.blockA : theme.blockB, rotY: useA ? 0 : rot };
    }
    // Give non-directional pillars subtle quarter-turn variation while keeping front-facing kiosks readable
    const rot = mapId === 'manhattan' || mapId === 'alley' ? ((x + y) % 2 === 0 ? 0 : Math.PI * 0.5) : ((x * 5 + y * 3) % 4) * (Math.PI / 2);
    return { meshId: theme.blockB, rotY: rot };
  }
  return null;
}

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
  for (const [x, y] of map.elevated2 ?? []) {
    setTile(x, y, 'elevated', 2, 'elevated2');
  }
  for (const [x, y, prop] of map.blocking) {
    setTile(x, y, 'blocking', 1, prop);
  }
  for (const [x, y, elev] of map.hindering) {
    setTile(x, y, 'hindering', elev ?? 0, 'rubble');
  }
  for (const [x, y] of map.lava ?? []) {
    setTile(x, y, 'lava', 0, 'lava');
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
    if (!tile || tile.terrain === 'blocking' || tile.terrain === 'lava') return;
    if (!allowElevated && tile.elevation > 0) return;
    used.add(key);
    result.push({ x, y });
  };

  // 1. Curated primary spawns first (allow elevated platforms like Midtown Subway!)
  const curated = team === 'heroes' ? map.heroSpawns : map.villainSpawns;
  for (const c of curated) {
    tryPush(c.x, c.y, true);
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
