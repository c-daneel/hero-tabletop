# hero-tabletop

Living 3D tabletop superhero skirmish game featuring painted sculpted miniatures on rotating click-dial bases, inspired by animated wizard's-chess miniature battles.

## Features
- **12 Sculpted 3D Superheroes & Supervillains**: Thor, Iron Man, Spider-Man, Captain America, Wolverine, Hulk, Doctor Doom, Magneto, Venom, Loki, Green Goblin, and Thanos — built procedurally in Blender and rendered in both Three.js (desktop) and pure-JS WebGL2 (standalone mobile).
- **Pre-Game Hand-of-Cards Draft Studio**: Browse collectible character cards fanned in a hand with a live 360° rotating 3D miniature showcase directly above the selected card, mix-and-match any 3-character squad, and face a dynamic AI that drafts fresh rival squads every match (or pass-and-play Local 2P Hotseat).
- **5 Custom 3D Arenas**: Alleyway Ambush (8×6), Downtown Manhattan (10×8), Helicarrier Deck (12×8), Castle Doom (12×10), and Grand Sanctum Nexus (14×10) with elevated rooftops, blocking terrain, and hindering cover.
- **Full Tactical Tabletop Rules**: Rotating health click-dials, action tokens & pushing damage, line-of-sight (blocking, elevated rims, diagonal vertices, hindering cover), Charge, Running Shot, Phasing, Leap/Climb, Stealth, Quake, Poison, Outwit, Perplex, Energy Explosion, Psychic Blast, Blades/Claws/Fangs, Super Strength knockback, wall slams, and rooftop falls.
- **In-Game Character Card Viewer**: Inspect full character cards, live stats, and ability descriptions for any miniature on either team during gameplay while keeping enemy hidden dial clicks read-only.

## Quick Start

```bash
npm install
npm run dev
```

## Scripts

- `npm run dev` — Start the Vite desktop 3D tabletop dev server.
- `npm run build` — Type-check and build the production desktop app into `dist/`.
- `npm test` — Run the Vitest tactical rules and desktop↔mobile parity test suite.
- `npm run pack:mobile` — Pack all 18 Blender mobile meshes into a self-contained single-file `mobile_webgl2_packed.html` and verify binary integrity.
- `npm run test:e2e` — Run the automated Playwright + Pillow headless Chrome E2E & visual QA harness across both desktop and mobile builds.
