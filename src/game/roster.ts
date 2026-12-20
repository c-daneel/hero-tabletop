import type { CharacterBlueprint, PowerId } from './types';

export const ROSTER: Record<string, CharacterBlueprint> = {
  hero_thor: {
    id: 'hero_thor',
    name: 'Thor',
    title: 'God of Thunder',
    team: 'heroes',
    points: 115,
    range: 4,
    targets: 1,
    modelFile: './models/hero_thor.glb',
    accentColor: '#2563eb',
    secondaryColor: '#94a3b8',
    attackStyle: 'mjolnir_lightning',
    flavor: 'Asgardian thunderer who charges into the fray with Mjolnir, calling lightning from the sky and smashing foes through walls.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 18, damage: 3, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'impervious', damagePower: 'close_expert' },
      { clickNumber: 2, speed: 8, attack: 11, defense: 18, damage: 3, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'invulnerability' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'quake', defensePower: 'invulnerability' },
      { clickNumber: 4, speed: 7, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'quake', defensePower: 'toughness' },
      { clickNumber: 5, speed: 7, attack: 9, defense: 16, damage: 3, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'toughness', damagePower: 'close_expert' },
      { clickNumber: 6, speed: 6, attack: 9, defense: 16, damage: 2, speedPower: 'charge', attackPower: 'quake', defensePower: 'invulnerability' },
    ],
  },

  hero_ironman: {
    id: 'hero_ironman',
    name: 'Iron Man',
    title: 'Armored Avenger',
    team: 'heroes',
    points: 100,
    range: 6,
    targets: 1,
    modelFile: './models/hero_ironman.glb',
    accentColor: '#dc2626',
    secondaryColor: '#facc15',
    attackStyle: 'repulsor_beam',
    flavor: 'Hovering armored tactician who strafes the skyline unleashing explosive repulsor volleys and Unibeam blasts.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'impervious', damagePower: 'ranged_expert' },
      { clickNumber: 2, speed: 8, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'invulnerability', damagePower: 'outwit' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'invulnerability', damagePower: 'ranged_expert' },
      { clickNumber: 4, speed: 7, attack: 10, defense: 16, damage: 2, speedPower: 'running_shot', defensePower: 'toughness', damagePower: 'outwit' },
      { clickNumber: 5, speed: 7, attack: 9, defense: 16, damage: 2, attackPower: 'energy_explosion', defensePower: 'toughness', damagePower: 'ranged_expert' },
      { clickNumber: 6, speed: 6, attack: 9, defense: 15, damage: 2, speedPower: 'running_shot', defensePower: 'energy_shield', damagePower: 'outwit' },
    ],
  },

  hero_spiderman: {
    id: 'hero_spiderman',
    name: 'Spider-Man',
    title: 'Friendly Neighborhood Web-Slinger',
    team: 'heroes',
    points: 85,
    range: 4,
    targets: 1,
    modelFile: './models/hero_spiderman.glb',
    accentColor: '#dc2626',
    secondaryColor: '#2563eb',
    attackStyle: 'web_strike',
    flavor: 'Acrobatic wall-crawler who swings across rooftops with Spider-Sense, outsmarting foes and setting up heroic combos.',
    dial: [
      { clickNumber: 1, speed: 10, attack: 11, defense: 18, damage: 2, speedPower: 'leap_climb', defensePower: 'super_senses', damagePower: 'perplex' },
      { clickNumber: 2, speed: 9, attack: 10, defense: 17, damage: 2, speedPower: 'leap_climb', defensePower: 'super_senses', damagePower: 'outwit' },
      { clickNumber: 3, speed: 9, attack: 10, defense: 17, damage: 2, speedPower: 'leap_climb', defensePower: 'combat_reflexes', damagePower: 'perplex' },
      { clickNumber: 4, speed: 8, attack: 9, defense: 16, damage: 2, speedPower: 'leap_climb', defensePower: 'super_senses', damagePower: 'outwit' },
      { clickNumber: 5, speed: 8, attack: 9, defense: 16, damage: 2, speedPower: 'leap_climb', defensePower: 'combat_reflexes', damagePower: 'perplex' },
    ],
  },

  villain_doom: {
    id: 'villain_doom',
    name: 'Doctor Doom',
    title: 'Monarch of Latveria',
    team: 'villains',
    points: 110,
    range: 6,
    targets: 1,
    modelFile: './models/villain_doom.glb',
    accentColor: '#16a34a',
    secondaryColor: '#94a3b8',
    attackStyle: 'mystic_bolt',
    flavor: 'Armored sorcerer-dictator wielding emerald mystic lightning and genius strategy to dismantle heroes from range.',
    dial: [
      { clickNumber: 1, speed: 8, attack: 11, defense: 18, damage: 3, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'invulnerability', damagePower: 'outwit' },
      { clickNumber: 2, speed: 8, attack: 11, defense: 18, damage: 3, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'impervious', damagePower: 'perplex' },
      { clickNumber: 3, speed: 7, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'invulnerability', damagePower: 'outwit' },
      { clickNumber: 4, speed: 7, attack: 10, defense: 17, damage: 2, speedPower: 'running_shot', defensePower: 'invulnerability', damagePower: 'perplex' },
      { clickNumber: 5, speed: 6, attack: 10, defense: 16, damage: 2, attackPower: 'psychic_blast', defensePower: 'toughness', damagePower: 'outwit' },
      { clickNumber: 6, speed: 6, attack: 9, defense: 16, damage: 2, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'impervious', damagePower: 'perplex' },
    ],
  },

  villain_magneto: {
    id: 'villain_magneto',
    name: 'Magneto',
    title: 'Master of Magnetism',
    team: 'villains',
    points: 100,
    range: 6,
    targets: 1,
    modelFile: './models/villain_magneto.glb',
    accentColor: '#9333ea',
    secondaryColor: '#dc2626',
    attackStyle: 'magnetic_storm',
    flavor: 'Omega-level mutant who levitates on electromagnetic currents, phasing through obstacles to unleash crushing magnetic storms.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 17, damage: 3, speedPower: 'phasing', attackPower: 'energy_explosion', defensePower: 'energy_shield', damagePower: 'perplex' },
      { clickNumber: 2, speed: 9, attack: 10, defense: 17, damage: 3, speedPower: 'phasing', attackPower: 'psychic_blast', defensePower: 'energy_shield', damagePower: 'perplex' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 16, damage: 3, speedPower: 'phasing', attackPower: 'energy_explosion', defensePower: 'energy_shield' },
      { clickNumber: 4, speed: 8, attack: 10, defense: 16, damage: 2, speedPower: 'phasing', attackPower: 'super_strength', defensePower: 'toughness', damagePower: 'perplex' },
      { clickNumber: 5, speed: 7, attack: 9, defense: 16, damage: 2, attackPower: 'psychic_blast', defensePower: 'energy_shield', damagePower: 'perplex' },
      { clickNumber: 6, speed: 7, attack: 9, defense: 15, damage: 2, speedPower: 'phasing', attackPower: 'super_strength', defensePower: 'toughness' },
    ],
  },

  villain_venom: {
    id: 'villain_venom',
    name: 'Venom',
    title: 'Lethal Symbiote',
    team: 'villains',
    points: 90,
    range: 4,
    targets: 1,
    modelFile: './models/villain_venom.glb',
    accentColor: '#111827',
    secondaryColor: '#f8fafc',
    attackStyle: 'symbiote_slash',
    flavor: 'Relentless alien symbiote that stalks through street rubble in Stealth before ambushing foes with savage claws and Poison.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 17, damage: 3, speedPower: 'charge', attackPower: 'blades', defensePower: 'toughness' },
      { clickNumber: 2, speed: 9, attack: 10, defense: 17, damage: 3, speedPower: 'stealth', attackPower: 'blades', defensePower: 'super_senses' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 16, damage: 2, speedPower: 'leap_climb', attackPower: 'poison', defensePower: 'toughness' },
      { clickNumber: 4, speed: 8, attack: 10, defense: 16, damage: 2, speedPower: 'stealth', attackPower: 'blades', defensePower: 'super_senses' },
      { clickNumber: 5, speed: 7, attack: 9, defense: 16, damage: 2, speedPower: 'charge', attackPower: 'poison', defensePower: 'toughness' },
      { clickNumber: 6, speed: 7, attack: 9, defense: 15, damage: 2, speedPower: 'leap_climb', attackPower: 'blades', defensePower: 'super_senses' },
    ],
  },

  hero_captain_america: {
    id: 'hero_captain_america',
    name: 'Captain America',
    title: 'Sentinel of Liberty',
    team: 'heroes',
    points: 95,
    range: 5,
    targets: 1,
    modelFile: './models/hero_captain_america.glb',
    accentColor: '#2563eb',
    secondaryColor: '#dc2626',
    attackStyle: 'shield_ricochet',
    flavor: 'Master tactician who leads the charge with his Vibranium shield, deflecting incoming fire and buffing allies with Perplex.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 18, damage: 3, speedPower: 'charge', attackPower: 'energy_explosion', defensePower: 'energy_shield', damagePower: 'perplex' },
      { clickNumber: 2, speed: 9, attack: 11, defense: 17, damage: 3, speedPower: 'running_shot', defensePower: 'combat_reflexes', damagePower: 'perplex' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 17, damage: 3, speedPower: 'charge', defensePower: 'energy_shield', damagePower: 'close_expert' },
      { clickNumber: 4, speed: 8, attack: 10, defense: 16, damage: 2, speedPower: 'running_shot', defensePower: 'combat_reflexes', damagePower: 'perplex' },
      { clickNumber: 5, speed: 7, attack: 10, defense: 16, damage: 2, speedPower: 'charge', defensePower: 'toughness', damagePower: 'close_expert' },
      { clickNumber: 6, speed: 7, attack: 9, defense: 15, damage: 2, speedPower: 'charge', defensePower: 'combat_reflexes', damagePower: 'perplex' },
    ],
  },

  hero_wolverine: {
    id: 'hero_wolverine',
    name: 'Wolverine',
    title: 'Adamantium Berserker',
    team: 'heroes',
    points: 90,
    range: 0,
    targets: 1,
    modelFile: './models/hero_wolverine.glb',
    accentColor: '#eab308',
    secondaryColor: '#1d4ed8',
    attackStyle: 'adamantium_claws',
    flavor: 'Ferocious mutant brawler who stalks through rubble and unleashes razor-sharp Adamantium Blades/Claws/Fangs.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 17, damage: 3, speedPower: 'charge', attackPower: 'blades', defensePower: 'toughness', damagePower: 'exploit_weakness' },
      { clickNumber: 2, speed: 9, attack: 11, defense: 17, damage: 3, speedPower: 'charge', attackPower: 'blades', defensePower: 'super_senses', damagePower: 'close_expert' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 16, damage: 3, speedPower: 'stealth', attackPower: 'blades', defensePower: 'toughness', damagePower: 'exploit_weakness' },
      { clickNumber: 4, speed: 8, attack: 10, defense: 16, damage: 2, speedPower: 'charge', attackPower: 'blades', defensePower: 'combat_reflexes', damagePower: 'close_expert' },
      { clickNumber: 5, speed: 8, attack: 11, defense: 16, damage: 3, speedPower: 'charge', attackPower: 'blades', defensePower: 'toughness', damagePower: 'exploit_weakness' },
      { clickNumber: 6, speed: 7, attack: 10, defense: 15, damage: 2, speedPower: 'leap_climb', attackPower: 'blades', defensePower: 'super_senses' },
    ],
  },

  hero_hulk: {
    id: 'hero_hulk',
    name: 'Hulk',
    title: 'Incredible Gamma Titan',
    team: 'heroes',
    points: 125,
    range: 0,
    targets: 1,
    modelFile: './models/hero_hulk.glb',
    accentColor: '#16a34a',
    secondaryColor: '#7e22ce',
    attackStyle: 'gamma_smash',
    flavor: 'Unstoppable gamma powerhouse who leaps across rooftops and shatters the earth with Quake and Super Strength.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 11, defense: 18, damage: 4, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'impervious', damagePower: 'close_expert' },
      { clickNumber: 2, speed: 9, attack: 11, defense: 18, damage: 4, speedPower: 'leap_climb', attackPower: 'quake', defensePower: 'impervious' },
      { clickNumber: 3, speed: 8, attack: 11, defense: 17, damage: 4, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'invulnerability' },
      { clickNumber: 4, speed: 8, attack: 12, defense: 17, damage: 4, speedPower: 'charge', attackPower: 'quake', defensePower: 'invulnerability', damagePower: 'close_expert' },
      { clickNumber: 5, speed: 8, attack: 12, defense: 16, damage: 4, speedPower: 'leap_climb', attackPower: 'super_strength', defensePower: 'toughness' },
      { clickNumber: 6, speed: 7, attack: 11, defense: 16, damage: 3, speedPower: 'charge', attackPower: 'quake', defensePower: 'invulnerability' },
      { clickNumber: 7, speed: 7, attack: 11, defense: 15, damage: 3, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'toughness' },
    ],
  },

  villain_loki: {
    id: 'villain_loki',
    name: 'Loki',
    title: 'God of Mischief',
    team: 'villains',
    points: 95,
    range: 6,
    targets: 1,
    modelFile: './models/villain_loki.glb',
    accentColor: '#10b981',
    secondaryColor: '#eab308',
    attackStyle: 'illusion_bolt',
    flavor: 'Cunning Asgardian illusionist who phases through terrain, stripping enemy defenses with Outwit and twisting fate with Perplex.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 10, defense: 18, damage: 3, speedPower: 'phasing', attackPower: 'psychic_blast', defensePower: 'super_senses', damagePower: 'outwit' },
      { clickNumber: 2, speed: 9, attack: 10, defense: 17, damage: 3, speedPower: 'stealth', attackPower: 'psychic_blast', defensePower: 'energy_shield', damagePower: 'perplex' },
      { clickNumber: 3, speed: 8, attack: 10, defense: 17, damage: 2, speedPower: 'phasing', attackPower: 'psychic_blast', defensePower: 'super_senses', damagePower: 'outwit' },
      { clickNumber: 4, speed: 8, attack: 9, defense: 16, damage: 2, speedPower: 'stealth', attackPower: 'psychic_blast', defensePower: 'energy_shield', damagePower: 'perplex' },
      { clickNumber: 5, speed: 7, attack: 9, defense: 16, damage: 2, speedPower: 'phasing', defensePower: 'super_senses', damagePower: 'outwit' },
      { clickNumber: 6, speed: 7, attack: 9, defense: 15, damage: 2, speedPower: 'stealth', attackPower: 'psychic_blast', defensePower: 'toughness', damagePower: 'perplex' },
    ],
  },

  villain_goblin: {
    id: 'villain_goblin',
    name: 'Green Goblin',
    title: 'Cackling Glider Menace',
    team: 'villains',
    points: 95,
    range: 6,
    targets: 1,
    modelFile: './models/villain_goblin.glb',
    accentColor: '#9333ea',
    secondaryColor: '#22c55e',
    attackStyle: 'pumpkin_bomb',
    flavor: 'Aerial maniac swooping across rooftops on his Goblin Glider, bombarding squads with explosive Pumpkin Bombs and Poison gas.',
    dial: [
      { clickNumber: 1, speed: 10, attack: 11, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'super_senses', damagePower: 'ranged_expert' },
      { clickNumber: 2, speed: 9, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'toughness', damagePower: 'outwit' },
      { clickNumber: 3, speed: 9, attack: 10, defense: 16, damage: 2, speedPower: 'leap_climb', attackPower: 'poison', defensePower: 'super_senses', damagePower: 'ranged_expert' },
      { clickNumber: 4, speed: 8, attack: 10, defense: 16, damage: 2, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'toughness' },
      { clickNumber: 5, speed: 8, attack: 9, defense: 16, damage: 2, speedPower: 'leap_climb', attackPower: 'poison', defensePower: 'super_senses' },
      { clickNumber: 6, speed: 7, attack: 9, defense: 15, damage: 2, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'combat_reflexes' },
    ],
  },

  villain_thanos: {
    id: 'villain_thanos',
    name: 'Thanos',
    title: 'Mad Titan of the Infinity Gauntlet',
    team: 'villains',
    points: 125,
    range: 6,
    targets: 1,
    modelFile: './models/villain_thanos.glb',
    accentColor: '#f59e0b',
    secondaryColor: '#7e22ce',
    attackStyle: 'infinity_beam',
    flavor: 'Cosmic conqueror wielding all six Infinity Stones to unleash penetrating cosmic blasts, crushing blows, and absolute dominion.',
    dial: [
      { clickNumber: 1, speed: 9, attack: 12, defense: 18, damage: 4, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'impervious', damagePower: 'outwit' },
      { clickNumber: 2, speed: 9, attack: 11, defense: 18, damage: 4, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'impervious', damagePower: 'perplex' },
      { clickNumber: 3, speed: 8, attack: 11, defense: 18, damage: 3, speedPower: 'running_shot', attackPower: 'energy_explosion', defensePower: 'invulnerability', damagePower: 'outwit' },
      { clickNumber: 4, speed: 8, attack: 11, defense: 17, damage: 3, speedPower: 'charge', attackPower: 'super_strength', defensePower: 'invulnerability', damagePower: 'perplex' },
      { clickNumber: 5, speed: 7, attack: 10, defense: 17, damage: 3, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'invulnerability', damagePower: 'outwit' },
      { clickNumber: 6, speed: 7, attack: 10, defense: 16, damage: 3, speedPower: 'charge', attackPower: 'quake', defensePower: 'toughness' },
      { clickNumber: 7, speed: 7, attack: 10, defense: 16, damage: 2, speedPower: 'running_shot', attackPower: 'psychic_blast', defensePower: 'impervious', damagePower: 'perplex' },
    ],
  },
};

export const HERO_SQUAD_IDS = ['hero_thor', 'hero_ironman', 'hero_spiderman'] as const;
export const VILLAIN_SQUAD_IDS = ['villain_venom', 'villain_doom', 'villain_magneto'] as const;
export const WAVE2_HERO_IDS = ['hero_hulk', 'hero_captain_america', 'hero_wolverine'] as const;
export const WAVE2_VILLAIN_IDS = ['villain_thanos', 'villain_goblin', 'villain_loki'] as const;
export const ALL_HERO_IDS = [
  'hero_thor',
  'hero_ironman',
  'hero_spiderman',
  'hero_captain_america',
  'hero_wolverine',
  'hero_hulk',
] as const;
export const ALL_VILLAIN_IDS = [
  'villain_doom',
  'villain_magneto',
  'villain_venom',
  'villain_loki',
  'villain_goblin',
  'villain_thanos',
] as const;

export const ALL_ROSTER_IDS = [...ALL_HERO_IDS, ...ALL_VILLAIN_IDS] as const;

export interface CardPowerEntry {
  powerId: PowerId;
  clicks: number[];
}

/** Collects every unique power printed across a Hero-Tabletop character's dial (ordered by first appearance). */
export function getCardPowers(bp: CharacterBlueprint): CardPowerEntry[] {
  const map = new Map<PowerId, number[]>();
  for (const click of bp.dial) {
    for (const pid of [click.speedPower, click.attackPower, click.defensePower, click.damagePower]) {
      if (!pid) continue;
      let list = map.get(pid);
      if (!list) {
        list = [];
        map.set(pid, list);
      }
      list.push(click.clickNumber);
    }
  }
  return Array.from(map.entries()).map(([powerId, clicks]) => ({ powerId, clicks }));
}
