# HERO TABLETOP

A living 3D superhero tabletop skirmish game inspired by animated wizard's-chess miniature battles—featuring 12 procedurally sculpted Blender superheroes & supervillains mounted on rotating click-dial bases, a two-screen Hand-of-Cards draft studio and Arena selector with free-3D inspection, 10 tactical 3D arenas (from compact `8×6` alleys up to colossal `24×16` grand battlefields), and full tabletop combat rules.

---

## Play Online (GitHub Pages)

HERO TABLETOP deploys automatically to GitHub Pages on every push to `main` via [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml) in **two synced editions**:

- **Desktop 3D Edition (Three.js + GLB Models):** https://c-daneel.github.io/hero-tabletop/
- **Mobile Touch Edition (Self-Contained WebGL2):** https://c-daneel.github.io/hero-tabletop/mobile.html

> **One-time GitHub Pages setup:** In your GitHub repository, open **Settings → Pages → Build and deployment** and set **Source** to **GitHub Actions**. Every push to `main` (or manual run from the **Actions** tab) runs the Vitest rules suite, builds both editions via `npm run build:pages`, and publishes `dist/` live.

---

## Key Features

- **12 Sculpted 3D Superheroes & Supervillains**: Thor, Iron Man, Spider-Man, Captain America, Wolverine, Hulk, Doctor Doom, Magneto, Venom, Loki, Green Goblin, and Thanos—sculpted in Blender and animated with character-specific poses, projectiles, sky-lightning, repulsor beams, vibranium shield ricochets, web-lines, adamantium claw slashes, pumpkin bombs, Infinity Gauntlet beams, physical dial-click twists, and shatter-and-topple KOs.
- **Two-Screen Draft Studio & Arena Selector**:
  - **Screen 1 (Choose Squad)**: Browse collectible character cards fanned in a hand with full stats and ability descriptions, inspect the selected miniature in full free-3D (360° yaw + vertical pitch + zoom; drag auto-pauses spin with a top **Auto** toggle beside **3D**), and manage your 3-hero squad + dynamic AI rival in the bottom squad bar directly below the cards.
  - **Screen 2 (Choose Arena)**: Browse all **10 custom 3D arenas** in a vertical list on the left while inspecting a large live interactive 3D preview and overhead tactical layout blueprint of the selected map on the right, then launch **Battle vs AI** (dynamic AI drafts a fresh, balanced rival squad every match without repeating the previous trio) or **2P Hotseat**.
- **In-Game Character Card Viewer**: Open the full character card for any friendly or enemy miniature at any time during a match to review stats and power descriptions (enemy hidden dial clicks remain masked while friendly clicks support read-only peek preview).
- **Wizard's Chess Clash Camera & Auto-End Turn**: Dynamic clash camera zooms in on combat exchanges (toggleable in the HUD), and turns automatically advance once all remaining costed actions are spent.

---

## Controls

### Pre-Game Draft Studio
| Action | Desktop | Mobile |
| :--- | :--- | :--- |
| **Free 3D Camera Orbit** | Click + drag anywhere on the 3D stage (yaw + pitch; auto-pauses spin) | 1-finger drag on the 3D stage (yaw + pitch; auto-pauses spin) |
| **Zoom 3D Showcase** | Mouse wheel on the 3D stage | 2-finger pinch (or wheel) on the 3D stage |
| **Toggle Auto-Rotate** | Click **⟳ Auto** beside **🧍 3D Hero** | Tap **⟳ Auto** beside **3D** |
| **Hero / Arena Preview** | Click **🧍 3D Hero** or **🏙️ 3D Arena** | Tap **3D** or **Map** |
| **Browse Card Hand** | Click cards, **◀ / ▶**, or press `←` / `→` | Tap cards or **◀ / ▶** |
| **Draft / Remove Character** | Click the spotlight card's draft button or `✕` in squad trays | Tap the spotlight card's draft button or `✕` in squad slots |

### In-Game Tabletop
| Action | Desktop | Mobile |
| :--- | :--- | :--- |
| **Select Miniature / Tile / Target** | Left-click | Tap |
| **Orbit Tabletop Camera** | Left-drag on board | 1-finger drag |
| **Pan / Zoom Tabletop** | Right-drag to pan • Scroll to zoom • `R` to reset | 2-finger pinch to zoom • `+` / `−` / `↺` buttons |
| **3D Closeup Turntable** | Zoom freely with OrbitControls | Tap **3D** button on the selected miniature |
| **Inspect Character Cards** | Click **🃏** in top bar or **View Card** on the unit panel | Tap **🃏 Card** on the unit panel |
| **Toggle Clash Cam / Audio / Log** | Top-right utility buttons (`🎥`, `🔊`) & bottom-right Combat Log | Top HUD buttons (`Cam`, `🔊`, `Log`) |

---

## Complete Game Rules

### 1. Squad Building & Victory
- Each side fields **3 miniatures** (mix and match freely from all 12 heroes and villains).
- In **Battle vs AI** with **AI Picks** enabled, the AI evaluates every 3-character combination from the remaining pool to match your squad's point total, balance front-line brawlers, ranged blasters, and support powers (`Outwit`/`Perplex`), and avoid repeating the prior match's trio—labeling its pick by archetype (*Heavy Brawler Blitz*, *Long-Range Barrage*, *Mastermind Tacticians*, *Cosmic Heavyweights*, or *Balanced Strike Force*).
- **Victory Condition**: Knock out (KO) all 3 opposing miniatures.

### 2. Rotating Click-Dials & Stats
Every miniature sits on a rotating combat dial with **5 to 7 health clicks** (Click 1 at full strength, shifting stats and powers as damage clicks turn the dial):
- **SPD (Speed)**: Maximum squares the miniature can move per action.
- **ATK (Attack)**: Added to `2d6` when rolling to hit.
- **DEF (Defense)**: Target number attackers must meet or beat to hit.
- **DMG (Damage)**: Clicks of damage dealt on a hit before modifiers and reducers.
- **RNG (Range)**: Maximum squares for ranged attacks (`0` = melee-only).
- **Knockout (KO)**: Taking enough clicks to rotate past the final click KOs the miniature and removes it from the board.
- **Hidden Information**: Only an opposing miniature's *current* active click is visible on its card and dial; your own miniatures allow read-only click peeking to plan pushing and positioning.

### 3. Turn Structure, Action Tokens & Pushing Damage
- **3 Actions Per Turn**: Each turn grants **3 costed actions** (Move, Close Attack, Ranged Attack, Charge, Running Shot, or Quake).
- **One Costed Action Per Miniature**: Each miniature may take at most **1 costed action per turn**.
- **Action Tokens, Indomitable & Pushing**:
  - Taking a costed action places **1 Action Token** on that miniature.
  - Taking a costed action while already holding **1 Action Token** **Pushes** the miniature: it receives a 2nd token and suffers **1 unavoidable click of Pushing Damage** immediately after resolving the action (which can KO a figure on its last click!) — **UNLESS** the figure has the **Indomitable** (double-shield) defense symbol, in which case it suffers **0 pushing damage**!
  - A miniature holding **2 Action Tokens** is exhausted and **cannot** take costed actions until it rests.
- **Clearing Tokens**: At the end of your turn, every friendly miniature that did **not** act during that turn clears all of its Action Tokens.
- **Free Actions**: `Poison`, `Perplex`, and `Outwit` do not cost team actions or add Action Tokens (each usable once per turn per eligible miniature).
- **Auto-End Turn**: Once your team has no remaining eligible costed actions or tactical free powers (`Poison`/`Outwit`/active-combat `Perplex`), your turn ends automatically (never interrupting a mid-combo `Charge` or `Running Shot` follow-up attack).

### 4. Movement, Combat Symbols, Elevation & Break Away
- **8-Way Grid Distance**: Movement, range, and adjacency use Chebyshev grid distance (orthogonal and diagonal steps both cost **1 square**).
- **Same-Elevation Adjacency**: Two miniatures are adjacent only when within 1 square **and** on the **same elevation level** (a figure on a street tile is not adjacent to a figure on an elevated rooftop).
- **Break Away (`1d6`)**: Starting a move (`Move`, `Charge`, or `Running Shot`) adjacent to an opposing miniature requires a **Break Away roll (`1d6`)**: **`4–6`** succeeds at full Speed; **`1–3`** fails (the miniature stays engaged and still spends its action token). `Leap / Climb` and `Phasing / Teleport` automatically break away without rolling.
- **Combat Symbols (Base & Card)**:
  - **Flight (`✈ Wing`)**: Ignores hindering terrain stops, elevation climb penalties, and characters along the flight path (still blocked by blocking terrain and must roll Break Away if engaged).
  - **Indomitable (`🛡 Double-Shield`)**: Immune to pushing damage when taking a 2nd action token.
  - **Giant (`👊 Giant Reach: 2`)**: May make Close Attacks against targets up to **2 squares away** with clear LoS (seeing over standard-sized figures) and ignores hindering/elevation movement penalties (`Quake` and `Poison` still require distance-1 adjacency).
  - **Multi-Target (`⚡2`)**: May target up to 2 enemies in LoS with a single Ranged Attack or `Energy Explosion`, splitting damage across all hit targets (or dealing full damage if only 1 hits).
- **Terrain Movement**:
  - **Clear**: Standard movement (1 step).
  - **Hindering (Rubble)**: Entering hindering terrain immediately **stops** standard grounded movement for that action (ignored by `Flight`, `Giant`, `Leap / Climb`, and `Phasing / Teleport`).
  - **Elevated (Rooftops, Elevation 1)**: Climbing onto or dropping off an elevated tile costs **+1 extra movement step** for standard grounded figures (ignored by `Flight`, `Giant`, `Leap / Climb`, and `Phasing / Teleport`).
  - **Blocking (Pillars & Vans)**: Impassable and cannot be occupied. Only `Phasing / Teleport` can pass *through* blocking terrain.
  - Standard grounded figures cannot move through enemy-occupied squares (`Flight`, `Leap / Climb`, and `Phasing / Teleport` pass over them).

### 5. Line of Sight (LoS) & Cover
- Ranged attacks, `Perplex`, and `Outwit` trace a center-to-center Line of Sight ray:
  - **Blocked by**: Blocking terrain, characters on the same or higher elevation, Elevated rooftops when firing ground-to-ground, and **Elevated Rooftop Rims** when firing between different elevations across another elevated tile.
  - **Diagonal Vertex Rule**: If a ray passes cleanly through a diagonal corner between two squares, LoS is blocked **only if both flanking squares block LoS**.
  - **Hindering Cover (+1 DEF)**: Firing into or through Hindering terrain grants the target **+1 Defense**.
  - **High Ground (+1 ATK)**: Attacking from a higher elevation down to a lower elevation grants **+1 Attack**.
  - **Stealth**: A miniature with `Stealth` standing in Hindering terrain cannot be targeted by opposing ranged attacks, `Outwit`, or `Perplex`.

### 6. Combat Resolution, Criticals & Knockback
- **Close Attack**: Targets any adjacent enemy on the same elevation.
- **Ranged Attack**: Requires `RNG > 0`, distance ≤ `RNG`, clear LoS, and the attacker must **not** be adjacent to an opposing miniature.
- **Attack Roll**: Roll `2d6 + ATK + Modifiers` vs `DEF + Modifiers`. Meeting or exceeding Defense hits.
  - **Critical Hit (6 + 6)**: Automatic hit (cannot be evaded by `Super Senses`) and **+1 Damage**.
  - **Critical Miss (1 + 1)**: Automatic miss and the attacker takes **1 unavoidable click of recoil damage**.
- **Evasion & Damage Reducers**:
  - `Super Senses` (on non-critical hits) evades on `5–6` on `1d6`.
  - Standard damage is reduced by `Toughness` (−1), `Invulnerability` (−2), or `Impervious` (`1d6`: `5–6` reduces damage to 0, otherwise −2).
  - **Penetrating Damage** (`Psychic Blast`, `Exploit Weakness`, `Poison`, Pushing, Critical Miss, Wall Slam, Rooftop Fall) ignores all damage reducers.
- **Knockback, Wall Slams & Rooftop Falls**:
  - Rolling **doubles** on a hitting attack knocks the target back **1 square**; `Super Strength` close attacks and `Quake` knock targets back **2 squares** (ignored if the defender has `Combat Reflexes`).
  - Knocking a miniature into the **board edge**, **blocking terrain**, **higher elevation**, or **another miniature** stops movement and deals **+1 Wall Slam damage**.
  - Knocking a miniature off an **elevated rooftop** down to ground level deals **+1 Rooftop Fall damage**.
- **Combo Actions (`Charge` & `Running Shot`)**: Move up to half Speed (rounded up; must succeed on Break Away if engaged), then immediately make a FREE Close action (`Charge`: `Close Attack`, `Blades`, or `Quake`) or Ranged action (`Running Shot`: `Ranged Blast`, Multi-Target, or `Energy Explosion`). Once the move succeeds, the miniature is combo-locked until you resolve the attack or choose **Skip Attack** (which still spends the action token).
- **Support Timing (`Poison`, `Perplex`, `Outwit`)**:
  - `Poison` can only be triggered **before** the miniature has moved or acted this turn.
  - `Perplex` (`±1` to **any** stat: `SPD`, `ATK`, `DEF`, or `DMG`) and `Outwit` (pick **any** active power on an opposing miniature to cancel) have Range 6 + clear LoS and last until the start of the caster's next turn.

---

## Complete Powers Reference (22 Powers)

### Speed Powers
| Tag | Power | Effect |
| :--- | :--- | :--- |
| `CHG` | **Charge** | Move up to half Speed (rounded up), then make a FREE Close Attack. |
| `RUN` | **Running Shot** | Move up to half Speed (rounded up), then make a FREE Ranged Attack. |
| `PHS` | **Phasing / Teleport** | Move full Speed ignoring blocking terrain, hindering terrain, elevation, and characters. |
| `LEP` | **Leap / Climb** | Move full Speed ignoring elevation step costs, hindering stops, and break-away pressure. |
| `STL` | **Stealth** | While in Hindering terrain, cannot be targeted by opposing ranged attacks, `Outwit`, or `Perplex`. |

### Attack Powers
| Tag | Power | Effect |
| :--- | :--- | :--- |
| `BCF` | **Blades / Claws / Fangs** | Optional CLOSE strike: on hit, roll `1d6` and deal that result as damage instead of printed Damage. |
| `EEX` | **Energy Explosion** | Special RANGE action: deals 2 energy damage to each hit target and splashes 2 damage to all other enemies adjacent to each hit impact square (same elevation). |
| `PSY` | **Psychic Blast** | Ranged attacks deal **penetrating** damage, bypassing `Toughness`, `Invulnerability`, and `Impervious`. |
| `QKE` | **Quake** | CLOSE action (standalone or after `Charge`): hit **all** adjacent enemies simultaneously for 2 damage + 2-square knockback. |
| `STR` | **Super Strength** | Close attacks deal **+1 damage** and automatically knock targets back **2 squares**. |
| `PSN` | **Poison** | FREE action (before moving/acting): deal **1 penetrating click** to every adjacent enemy. |

### Defense Powers
| Tag | Power | Effect |
| :--- | :--- | :--- |
| `TGH` | **Toughness** | Reduce non-penetrating damage taken by **1**. |
| `INV` | **Invulnerability** | Reduce non-penetrating damage taken by **2**. |
| `IMP` | **Impervious** | Roll `1d6` when hit: on `5–6` take **0 damage**; otherwise reduce non-penetrating damage by **2**. |
| `SNS` | **Super Senses** | When hit (except Critical Hit), roll `1d6`: on `5–6` evade the attack completely. |
| `ESD` | **Energy Shield / Deflection** | **+2 Defense** against ranged attacks. |
| `CRX` | **Combat Reflexes** | **+2 Defense** against close attacks and **immune to knockback**. |

### Damage Powers
| Tag | Power | Effect |
| :--- | :--- | :--- |
| `PPX` | **Perplex** | FREE action (Range 6, LoS): modify any stat (`SPD`, `ATK`, `DEF`, or `DMG`) of an ally (`+1`) or enemy (`−1`) until your next turn. |
| `EXP` | **Exploit Weakness** | Close attacks deal **penetrating** damage, bypassing damage reducers. |
| `RCE` | **Ranged Combat Expert** | On standard Ranged Attacks, allocate `+2` between Attack and Damage (`+1/+1`, `+2 ATK`, or `+2 DMG`). |
| `CCE` | **Close Combat Expert** | On Close Attacks, allocate `+2` between Attack and Damage (`+1/+1`, `+2 ATK`, or `+2 DMG`). |
| `OUT` | **Outwit** | FREE action (Range 6, LoS): choose and shut down any active power on an opposing miniature until your next turn. |

---

## Full Character Roster (12 Sculpted Miniatures)

| # | Character | Alignment | Pts | RNG | Clicks | Click 1 (`SPD / ATK / DEF / DMG`) | Signature Powers Across Dial |
| :-: | :--- | :--- | :-: | :-: | :-: | :-: | :--- |
| 01 | **Thor** — *God of Thunder* | Hero | 115 | 4 | 6 | `9 / 11 / 18 / 3` | Charge, Running Shot, Super Strength, Quake, Impervious, Invulnerability, Toughness, Close Combat Expert |
| 02 | **Iron Man** — *Armored Avenger* | Hero | 100 | 6 | 6 | `9 / 11 / 17 / 3` | Running Shot, Energy Explosion, Impervious, Invulnerability, Toughness, Energy Shield, Ranged Combat Expert, Outwit |
| 03 | **Spider-Man** — *Friendly Neighborhood Web-Slinger* | Hero | 85 | 4 | 5 | `10 / 11 / 18 / 2` | Leap/Climb, Super Senses, Combat Reflexes, Perplex, Outwit |
| 04 | **Captain America** — *Sentinel of Liberty* | Hero | 95 | 5 | 6 | `9 / 11 / 18 / 3` | Charge, Running Shot, Energy Explosion, Energy Shield, Combat Reflexes, Toughness, Perplex, Close Combat Expert |
| 05 | **Wolverine** — *Adamantium Berserker* | Hero | 90 | 0 | 6 | `9 / 11 / 17 / 3` | Charge, Stealth, Leap/Climb, Blades/Claws/Fangs, Toughness, Super Senses, Combat Reflexes, Exploit Weakness, Close Combat Expert |
| 06 | **Hulk** — *Incredible Gamma Titan* | Hero | 125 | 0 | 7 | `9 / 11 / 18 / 4` | Charge, Leap/Climb, Super Strength, Quake, Impervious, Invulnerability, Toughness, Close Combat Expert |
| 07 | **Doctor Doom** — *Monarch of Latveria* | Villain | 110 | 6 | 6 | `8 / 11 / 18 / 3` | Running Shot, Psychic Blast, Invulnerability, Impervious, Toughness, Outwit, Perplex |
| 08 | **Magneto** — *Master of Magnetism* | Villain | 100 | 6 | 6 | `9 / 11 / 17 / 3` | Phasing/Teleport, Energy Explosion, Psychic Blast, Super Strength, Energy Shield, Toughness, Perplex |
| 09 | **Venom** — *Lethal Symbiote* | Villain | 90 | 4 | 6 | `9 / 11 / 17 / 3` | Charge, Stealth, Leap/Climb, Blades/Claws/Fangs, Poison, Toughness, Super Senses |
| 10 | **Loki** — *God of Mischief* | Villain | 95 | 6 | 6 | `9 / 10 / 18 / 3` | Phasing/Teleport, Stealth, Psychic Blast, Super Senses, Energy Shield, Toughness, Outwit, Perplex |
| 11 | **Green Goblin** — *Cackling Glider Menace* | Villain | 95 | 6 | 6 | `10 / 11 / 17 / 3` | Running Shot, Leap/Climb, Energy Explosion, Poison, Super Senses, Toughness, Combat Reflexes, Ranged Combat Expert, Outwit |
| 12 | **Thanos** — *Mad Titan of the Infinity Gauntlet* | Villain | 125 | 6 | 7 | `9 / 12 / 18 / 4` | Running Shot, Charge, Psychic Blast, Super Strength, Energy Explosion, Quake, Impervious, Invulnerability, Toughness, Outwit, Perplex |

---

## Custom 3D Arenas (10 Boards — Small to Colossal)

| Arena | Size | Tiles | Tier | Terrain (Elev / Block / Hind) | Tactical Layout |
| :--- | :-: | :-: | :-: | :-: | :--- |
| **Alleyway Ambush** | `8×6` | 48 | Small | 4 / 2 / 6 | Tight Hell's Kitchen brawl with fire-escape ledges and instant Turn-1 clashes. |
| **Downtown Manhattan** | `10×8` | 80 | Standard | 4 / 4 / 8 | Classic Midtown intersection with flanking rooftops, central van cover, and rubble alleys. |
| **Helicarrier Deck** | `12×8` | 96 | Wide | 6 / 4 / 8 | S.H.I.E.L.D. flight runway with twin elevated command bridges and wide sniper lanes. |
| **Castle Doom** | `12×10` | 120 | Large | 8 / 4 / 10 | King-of-the-Hill Latverian courtyard centered on a contested `2×2` Arcane Dais. |
| **Grand Sanctum Nexus** | `14×10` | 140 | X-Large | 8 / 6 / 12 | Multiverse sanctum arena with twin sky-bridges and six central arcane spires. |
| **Stark Tower Plaza** | `16×12` | 192 | Huge | 14 / 8 / 16 | Midtown Avengers plaza with a glowing central Arc Reactor terrace, twin helipads, and armored convoy vans. |
| **Asgard Bifrost Bridge** | `18×12` | 216 | Huge | 16 / 10 / 16 | Radiant Rainbow Bridge spanning the cosmos with four gatehouse towers, central bastions, and sweeping lanes. |
| **Wakanda Citadel Basin** | `20×14` | 280 | Massive | 20 / 12 / 22 | Vibranium-veined royal courtyard anchored by a 6-tile Warrior's Mesa between twin 7-tile terraced ridges. |
| **X-Mansion Danger Grounds** | `22×14` | 308 | Massive | 24 / 14 / 24 | Holographic combat simulator featuring long elevated catwalk bridges, corner overlook towers, and sentinel kill-zones. |
| **Titan Wasteland** | `24×16` | 384 | Colossal | 32 / 18 / 28 | Grand 384-tile alien crater with an 8-tile shattered citadel plateau, four inner fortress ridges, and twin canyon mesas. |

---

## Local Development & Scripts

```bash
npm install
npm run dev
```

| Command | Description |
| :--- | :--- |
| `npm run dev` | Start the Vite desktop 3D tabletop dev server at `http://127.0.0.1:5173/`. |
| `npm run build` | Type-check (`tsc`) and build the production Desktop Three.js bundle into `dist/`. |
| `npm run pack:mobile` | Pack all 18 Blender mobile meshes into self-contained `mobile_webgl2_packed.html` and verify binary decode integrity. |
| `npm run build:pages` | Build the complete GitHub Pages bundle (`dist/index.html`, `dist/mobile.html`, local Tailwind vendor bundle, 18 `.glb` models, `.nojekyll`). |
| `npm run preview` | Preview the built `dist/` bundle locally at `http://127.0.0.1:4173/`. |
| `npm test` | Run the 22-test Vitest tactical rules and desktop↔mobile parity suite. |
| `npm run test:e2e` | Run the full 17-case Playwright + Pillow headless Chrome E2E & Visual QA harness across both mobile and desktop editions. |
| `npm run test:all` | Run unit tests, pack mobile, build desktop, and execute the full E2E suite. |
| `npm run assets` | Re-export procedural Blender 3D miniature `.glb` and mobile mesh JSON assets via `scripts/build-assets.ps1`. |

## Project Architecture

```text
hero-tabletop/
├── .github/workflows/deploy-pages.yml   # Automated CI test + GitHub Pages deployment
├── index.html                           # Desktop Three.js UI shell & Hand-of-Cards studio
├── mobile_webgl2_template.html          # Pure-JS WebGL2 touch-first mobile engine & UI
├── public/models/                       # 18 Blender-sculpted GLB miniatures & terrain props
├── blender/                             # Procedural Blender sculpt scripts & mobile mesh JSONs
├── scripts/
│   ├── pack_mobile_webgl2.mjs           # Quantizes & packs 18 meshes into single-file HTML
│   ├── verify_mobile_pack.mjs           # Verifies binary mesh decode integrity
│   └── build_pages.mjs                  # Assembles dist/ for GitHub Pages (Desktop + Mobile)
├── src/
│   ├── main.ts                          # Desktop UI state, studio draft, cards & input loop
│   ├── audio/sound.ts                   # Procedural Web Audio combat SFX & dial *clacks*
│   ├── game/                            # Pure TypeScript rules engine, AI, roster, maps, powers
│   └── scene/                           # Three.js TabletopScene, MiniatureRig, VFX & textures
└── tests/
    ├── engine.test.ts                   # Vitest rules & desktop↔mobile parity suite (22 tests)
    └── e2e/run-qa.mjs                   # Headless Chrome Playwright visual & functional QA (17 suites)
```
