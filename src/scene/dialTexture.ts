import * as THREE from 'three';
import { POWERS } from '../game/powers';
import type { CharacterBlueprint, DialClick, MapId, PowerId } from '../game/types';

/**
 * Dynamically renders the crisp Hero-Tabletop combat-dial stat strip mounted physically
 * inside the curved front & rear bezels of each miniature's 3D Clix Base.
 */
export class BaseDialWindow {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  public texture: THREE.CanvasTexture;

  constructor() {
    this.canvas = document.createElement('canvas');
    this.canvas.width = 1024;
    this.canvas.height = 192;
    const ctx = this.canvas.getContext('2d');
    if (!ctx) throw new Error('2D canvas unavailable');
    this.ctx = ctx;

    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.texture.anisotropy = 8;
    this.texture.minFilter = THREE.LinearMipmapLinearFilter;
    this.texture.magFilter = THREE.LinearFilter;
    this.texture.generateMipmaps = true;
  }

  private drawStatIcon(ctx: CanvasRenderingContext2D, slot: 'SPD' | 'ATK' | 'DEF' | 'DMG', cx: number, cy: number, r: number, fg: string): void {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.fillStyle = fg;
    ctx.strokeStyle = fg;
    ctx.lineWidth = 2.4;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';

    if (slot === 'SPD') {
      // Classic winged speed chevron / boot silhouette
      ctx.beginPath();
      ctx.moveTo(-r * 0.95, -r * 0.55);
      ctx.lineTo(r * 0.15, -r * 0.55);
      ctx.lineTo(r * 0.95, 0);
      ctx.lineTo(r * 0.15, r * 0.55);
      ctx.lineTo(-r * 0.95, r * 0.55);
      ctx.lineTo(-r * 0.35, 0);
      ctx.closePath();
      ctx.fill();
    } else if (slot === 'ATK') {
      // Classic combat reticle / fist strike icon
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.72, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.28, 0, Math.PI * 2);
      ctx.fill();
      for (let k = 0; k < 4; k++) {
        const a = (k * Math.PI) / 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * r * 0.48, Math.sin(a) * r * 0.48);
        ctx.lineTo(Math.cos(a) * r * 1.02, Math.sin(a) * r * 1.02);
        ctx.stroke();
      }
    } else if (slot === 'DEF') {
      // Classic comic heater shield
      ctx.beginPath();
      ctx.moveTo(0, -r * 0.92);
      ctx.lineTo(r * 0.82, -r * 0.58);
      ctx.lineTo(r * 0.72, r * 0.12);
      ctx.quadraticCurveTo(r * 0.42, r * 0.72, 0, r * 0.96);
      ctx.quadraticCurveTo(-r * 0.42, r * 0.72, -r * 0.72, r * 0.12);
      ctx.lineTo(-r * 0.82, -r * 0.58);
      ctx.closePath();
      ctx.fill();
    } else {
      // Classic 8-point comic damage starburst
      ctx.beginPath();
      for (let i = 0; i < 16; i++) {
        const ang = (i * Math.PI) / 8 - Math.PI / 2;
        const rad = i % 2 === 0 ? r * 0.98 : r * 0.46;
        const px = Math.cos(ang) * rad;
        const py = Math.sin(ang) * rad;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();
  }

  public renderClick(bp: CharacterBlueprint, clickIndex: number, ko: boolean): void {
    const ctx = this.ctx;
    const w = this.canvas.width;
    const h = this.canvas.height;

    // Glossy recessed dial housing background
    ctx.fillStyle = '#070a11';
    ctx.fillRect(0, 0, w, h);

    // Subtle dark chrome inner border
    ctx.strokeStyle = '#334155';
    ctx.lineWidth = 4;
    ctx.strokeRect(2, 2, w - 4, h - 4);

    if (ko || clickIndex >= bp.dial.length) {
      ctx.fillStyle = '#991b1b';
      ctx.beginPath();
      ctx.roundRect(12, 12, w - 24, h - 24, 14);
      ctx.fill();
      ctx.strokeStyle = '#fca5a5';
      ctx.lineWidth = 5;
      ctx.stroke();

      ctx.fillStyle = '#ffffff';
      ctx.font = '900 112px "Segoe UI", system-ui, -apple-system, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('K . O .', w / 2, h / 2 + 4);
      this.texture.needsUpdate = true;
      return;
    }

    const click: DialClick = bp.dial[clickIndex];

    // Left Click-Number Badge (classic green starting-line accent on click #1, amber/crimson near KO!)
    const remaining = bp.dial.length - clickIndex;
    const clickBg = remaining <= 1 ? '#dc2626' : remaining <= 2 ? '#d97706' : '#111827';
    const clickX = 14;
    const clickW = 124;
    const padY = 12;
    const boxH = h - padY * 2;

    ctx.fillStyle = clickBg;
    ctx.beginPath();
    ctx.roundRect(clickX, padY, clickW, boxH, 12);
    ctx.fill();
    ctx.strokeStyle = clickIndex === 0 ? '#22c55e' : '#475569';
    ctx.lineWidth = clickIndex === 0 ? 6 : 3;
    ctx.stroke();

    // Classic green starting-line stripe on Click #1
    if (clickIndex === 0) {
      ctx.fillStyle = '#22c55e';
      ctx.beginPath();
      ctx.roundRect(clickX + 4, padY + 4, 12, boxH - 8, 6);
      ctx.fill();
    }

    ctx.fillStyle = clickIndex === 0 ? '#86efac' : '#cbd5e1';
    ctx.font = '800 24px "Segoe UI", system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    ctx.fillText('CLK', clickX + clickW / 2 + (clickIndex === 0 ? 4 : 0), padY + 12);

    ctx.fillStyle = '#ffffff';
    ctx.font = '900 94px "Segoe UI", system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(click.clickNumber), clickX + clickW / 2 + (clickIndex === 0 ? 4 : 0), padY + boxH * 0.62);

    // 4 Authentic Color-Coded Combat Stat Cells: SPD, ATK, DEF, DMG
    const cells: Array<{ label: 'SPD' | 'ATK' | 'DEF' | 'DMG'; value: number; power?: PowerId }> = [
      { label: 'SPD', value: click.speed, power: click.speedPower },
      { label: 'ATK', value: click.attack, power: click.attackPower },
      { label: 'DEF', value: click.defense, power: click.defensePower },
      { label: 'DMG', value: click.damage, power: click.damagePower },
    ];

    const startX = 150;
    const cellW = 208;
    const gap = 10;

    cells.forEach((cell, idx) => {
      const x = startX + idx * (cellW + gap);
      const powerMeta = cell.power ? POWERS[cell.power] : null;
      const isBlackPower = powerMeta?.color === '#1e293b';
      const bg = powerMeta ? (isBlackPower ? '#0f172a' : powerMeta.color) : '#f8fafc';
      const fg = powerMeta ? powerMeta.textColor : '#090d16';

      ctx.fillStyle = bg;
      ctx.beginPath();
      ctx.roundRect(x, padY, cellW, boxH, 14);
      ctx.fill();

      // Subtle glossy upper sheen inside the printed combat dial card
      const sheen = ctx.createLinearGradient(x, padY, x, padY + boxH * 0.45);
      sheen.addColorStop(0, 'rgba(255, 255, 255, 0.24)');
      sheen.addColorStop(1, 'rgba(255, 255, 255, 0.0)');
      ctx.fillStyle = sheen;
      ctx.beginPath();
      ctx.roundRect(x + 2, padY + 2, cellW - 4, boxH * 0.45, 12);
      ctx.fill();

      // Crisp border (bright white rim for black powers like Stealth/Outwit!)
      ctx.strokeStyle = isBlackPower ? '#f8fafc' : 'rgba(15, 23, 42, 0.35)';
      ctx.lineWidth = isBlackPower ? 5 : 3;
      ctx.beginPath();
      ctx.roundRect(x + 1.5, padY + 1.5, cellW - 3, boxH - 3, 13);
      ctx.stroke();

      // Top Combat Symbol + Stat Label
      ctx.globalAlpha = 0.92;
      this.drawStatIcon(ctx, cell.label, x + cellW * 0.31, padY + 28, 15, fg);
      ctx.fillStyle = fg;
      ctx.font = '900 26px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(cell.label, x + cellW * 0.43, padY + 30);

      // Jumbo Bold Combat Value Numeral
      ctx.globalAlpha = 1.0;
      ctx.font = '900 108px "Segoe UI", system-ui, -apple-system, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      if (fg === '#ffffff' || fg === '#f8fafc') {
        ctx.lineWidth = 6;
        ctx.strokeStyle = 'rgba(0, 0, 0, 0.38)';
        ctx.strokeText(String(cell.value), x + cellW / 2, padY + boxH * 0.65);
      }
      ctx.fillStyle = fg;
      ctx.fillText(String(cell.value), x + cellW / 2, padY + boxH * 0.65);
    });

    this.texture.needsUpdate = true;
  }

  public dispose(): void {
    this.texture.dispose();
  }
}

/**
 * Generates bespoke painted Hero-Tabletop battle mat textures for all 10 custom maps:
 * alley (8x6), manhattan (10x8), helicarrier (12x8), latveria (12x10), nexus (14x10),
 * stark_plaza (16x12), asgard_bifrost (18x12), wakanda_basin (20x14), danger_room (22x14), titan_crater (24x16).
 */
export function createBattleMatTexture(
  width: number,
  height: number,
  theme: MapId = 'manhattan',
): THREE.CanvasTexture {
  const tilePx = Math.max(84, Math.min(180, Math.round(2048 / Math.max(width, height))));
  const canvas = document.createElement('canvas');
  canvas.width = width * tilePx;
  canvas.height = height * tilePx;
  const ctx = canvas.getContext('2d')!;
  const Wpx = canvas.width;
  const Hpx = canvas.height;

  // Deterministic seeded RNG so maps look crisp and identical across reloads
  let seed = 1337 + width * 97 + height * 31 + theme.charCodeAt(0) * 17;
  const rnd = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  if (theme === 'alley') {
    // 1. HELL'S KITCHEN RAIN-SLICKED BACK ALLEY (8x6)
    const grad = ctx.createLinearGradient(0, 0, Wpx, Hpx);
    grad.addColorStop(0, '#221d24');
    grad.addColorStop(0.5, '#2b242c');
    grad.addColorStop(1, '#1d1921');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Wet brick-cobblestone rows
    ctx.strokeStyle = 'rgba(0, 0, 0, 0.22)';
    ctx.lineWidth = 2;
    const bh = tilePx / 4;
    const bw = tilePx / 2;
    for (let row = 0; row * bh < Hpx; row++) {
      const y = row * bh;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(Wpx, y);
      ctx.stroke();
      const off = (row % 2) * (bw * 0.5);
      for (let x = off; x < Wpx; x += bw) {
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x, y + bh);
        ctx.stroke();
      }
    }

    // Rain puddles & wet neon storefront reflections along East/West alley walls
    const neonL = ctx.createLinearGradient(0, 0, tilePx * 1.9, 0);
    neonL.addColorStop(0, 'rgba(245, 158, 11, 0.28)');
    neonL.addColorStop(1, 'rgba(245, 158, 11, 0)');
    ctx.fillStyle = neonL;
    ctx.fillRect(0, tilePx, tilePx * 1.9, Hpx - tilePx * 2);

    const neonR = ctx.createLinearGradient(Wpx, 0, Wpx - tilePx * 1.9, 0);
    neonR.addColorStop(0, 'rgba(236, 72, 153, 0.24)');
    neonR.addColorStop(1, 'rgba(236, 72, 153, 0)');
    ctx.fillStyle = neonR;
    ctx.fillRect(Wpx - tilePx * 1.9, tilePx, tilePx * 1.9, Hpx - tilePx * 2);

    // Central rain-slicked alley lane + yellow loading-zone hazard bars
    ctx.fillStyle = 'rgba(10, 14, 22, 0.42)';
    ctx.fillRect(tilePx * 2, 0, Wpx - tilePx * 4, Hpx);
    ctx.strokeStyle = 'rgba(245, 158, 11, 0.46)';
    ctx.lineWidth = 5;
    ctx.setLineDash([22, 16]);
    ctx.beginPath();
    ctx.moveTo(tilePx * 2, 0);
    ctx.lineTo(tilePx * 2, Hpx);
    ctx.moveTo(Wpx - tilePx * 2, 0);
    ctx.lineTo(Wpx - tilePx * 2, Hpx);
    ctx.stroke();
    ctx.setLineDash([]);

    // Manhole covers & storm drains
    for (const [mx, my] of [
      [Wpx * 0.5, Hpx * 0.5],
      [tilePx * 2.5, tilePx * 1.5],
      [Wpx - tilePx * 2.5, Hpx - tilePx * 1.5],
    ]) {
      ctx.fillStyle = 'rgba(51, 65, 85, 0.55)';
      ctx.beginPath();
      ctx.arc(mx, my, tilePx * 0.22, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.35)';
      ctx.lineWidth = 3;
      ctx.stroke();
    }
  } else if (theme === 'helicarrier') {
    // 2. S.H.I.E.L.D. HELICARRIER FLIGHT DECK (12x8)
    const grad = ctx.createLinearGradient(0, 0, Wpx, Hpx);
    grad.addColorStop(0, '#273242');
    grad.addColorStop(0.5, '#334155');
    grad.addColorStop(1, '#232d3b');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Alternating riveted steel deck plating
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if ((x + y) % 2 === 0) {
          ctx.fillStyle = 'rgba(255, 255, 255, 0.032)';
          ctx.fillRect(x * tilePx, y * tilePx, tilePx, tilePx);
        }
        // Corner rivets
        ctx.fillStyle = 'rgba(148, 163, 184, 0.22)';
        for (const [rx, ry] of [
          [10, 10],
          [tilePx - 10, 10],
          [10, tilePx - 10],
          [tilePx - 10, tilePx - 10],
        ]) {
          ctx.beginPath();
          ctx.arc(x * tilePx + rx, y * tilePx + ry, 2.5, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // 4 Glowing Cyan Turbine Fan Bays embedded into the flight deck!
    for (const [tx, ty] of [
      [2.5, 2.0],
      [width - 2.5, 2.0],
      [2.5, height - 2.0],
      [width - 2.5, height - 2.0],
    ]) {
      const cx = tx * tilePx;
      const cy = ty * tilePx;
      const r = tilePx * 0.88;
      const rg = ctx.createRadialGradient(cx, cy, r * 0.12, cx, cy, r);
      rg.addColorStop(0, 'rgba(56, 189, 248, 0.42)');
      rg.addColorStop(0.65, 'rgba(14, 116, 144, 0.30)');
      rg.addColorStop(1, 'rgba(15, 23, 42, 0.72)');
      ctx.fillStyle = rg;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.45)';
      ctx.lineWidth = 4;
      ctx.stroke();
      // Turbine blades
      ctx.strokeStyle = 'rgba(15, 23, 42, 0.55)';
      ctx.lineWidth = 10;
      for (let k = 0; k < 6; k++) {
        const a = (k * Math.PI) / 3 + 0.25;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(cx + Math.cos(a) * r * 0.92, cy + Math.sin(a) * r * 0.92);
        ctx.stroke();
      }
    }

    // Central Carrier Launch Runway + White/Amber Chevrons
    ctx.fillStyle = 'rgba(15, 23, 42, 0.34)';
    ctx.fillRect(0, (height * 0.5 - 1.2) * tilePx, Wpx, 2.4 * tilePx);
    ctx.strokeStyle = 'rgba(248, 250, 252, 0.38)';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(0, (height * 0.5 - 1.2) * tilePx);
    ctx.lineTo(Wpx, (height * 0.5 - 1.2) * tilePx);
    ctx.moveTo(0, (height * 0.5 + 1.2) * tilePx);
    ctx.lineTo(Wpx, (height * 0.5 + 1.2) * tilePx);
    ctx.stroke();

    ctx.strokeStyle = 'rgba(250, 204, 21, 0.48)';
    ctx.lineWidth = 6;
    ctx.setLineDash([42, 26]);
    ctx.beginPath();
    ctx.moveTo(0, Hpx * 0.5);
    ctx.lineTo(Wpx, Hpx * 0.5);
    ctx.stroke();
    ctx.setLineDash([]);

    // "DECK 64" painted flight stencil
    ctx.save();
    ctx.fillStyle = 'rgba(248, 250, 252, 0.16)';
    ctx.font = `900 ${Math.round(tilePx * 0.62)}px system-ui, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('64', tilePx * 1.5, Hpx * 0.5);
    ctx.fillText('64', Wpx - tilePx * 1.5, Hpx * 0.5);
    ctx.restore();
  } else if (theme === 'latveria') {
    // 3. CASTLE DOOM COURTYARD (12x10)
    const grad = ctx.createRadialGradient(Wpx * 0.5, Hpx * 0.5, tilePx * 0.5, Wpx * 0.5, Hpx * 0.5, Wpx * 0.72);
    grad.addColorStop(0, '#1e2c2a');
    grad.addColorStop(0.55, '#242933');
    grad.addColorStop(1, '#171b22');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Cut castle flagstones
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const shade = (rnd() - 0.5) * 14;
        ctx.fillStyle = shade > 0 ? `rgba(255,255,255,${(shade / 380).toFixed(3)})` : `rgba(0,0,0,${(-shade / 240).toFixed(3)})`;
        ctx.fillRect(x * tilePx + 3, y * tilePx + 3, tilePx - 6, tilePx - 6);
      }
    }

    // Royal Doomstadt carpet runners leading north & south into the dais
    ctx.fillStyle = 'rgba(16, 185, 129, 0.16)';
    ctx.fillRect((width * 0.5 - 1) * tilePx + 14, tilePx, 2 * tilePx - 28, Hpx - tilePx * 2);
    ctx.strokeStyle = 'rgba(234, 179, 8, 0.36)';
    ctx.lineWidth = 4;
    ctx.strokeRect((width * 0.5 - 1) * tilePx + 14, tilePx, 2 * tilePx - 28, Hpx - tilePx * 2);

    // Ornate Glowing Emerald & Gold Latverian Arcane Seal under the Central 2x2 Dais!
    const cx = Wpx * 0.5;
    const cy = Hpx * 0.5;
    const rOuter = tilePx * 2.45;
    const glow = ctx.createRadialGradient(cx, cy, tilePx * 0.3, cx, cy, rOuter * 1.15);
    glow.addColorStop(0, 'rgba(16, 185, 129, 0.34)');
    glow.addColorStop(0.6, 'rgba(16, 185, 129, 0.12)');
    glow.addColorStop(1, 'rgba(16, 185, 129, 0)');
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(cx, cy, rOuter * 1.15, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = 'rgba(52, 211, 153, 0.52)';
    ctx.lineWidth = 4;
    for (const r of [rOuter, rOuter * 0.84, rOuter * 0.56]) {
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    }
    // 8-pointed Latverian arcane star
    ctx.strokeStyle = 'rgba(234, 179, 8, 0.42)';
    ctx.lineWidth = 3;
    for (let k = 0; k < 8; k++) {
      const a = (k * Math.PI) / 4;
      const a2 = a + (3 * Math.PI) / 4;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * rOuter * 0.84, cy + Math.sin(a) * rOuter * 0.84);
      ctx.lineTo(cx + Math.cos(a2) * rOuter * 0.84, cy + Math.sin(a2) * rOuter * 0.84);
      ctx.stroke();
    }
  } else if (theme === 'nexus') {
    // 4. GRAND SANCTUM NEXUS (14x10 XLARGE MULTIVERSE ARENA)
    const grad = ctx.createRadialGradient(Wpx * 0.5, Hpx * 0.5, tilePx * 0.5, Wpx * 0.5, Hpx * 0.5, Wpx * 0.72);
    grad.addColorStop(0, '#232042');
    grad.addColorStop(0.5, '#1b1d36');
    grad.addColorStop(1, '#111325');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Subtle cosmic marble tiles
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if ((x + y) % 2 === 0) {
          ctx.fillStyle = 'rgba(167, 139, 250, 0.045)';
          ctx.fillRect(x * tilePx, y * tilePx, tilePx, tilePx);
        }
      }
    }

    // Golden Sanctum Astral Mandala & Ley-Lines
    const cx = Wpx * 0.5;
    const cy = Hpx * 0.5;
    const rMax = Math.min(Wpx, Hpx) * 0.42;
    const gGlow = ctx.createRadialGradient(cx, cy, tilePx * 0.2, cx, cy, rMax * 1.25);
    gGlow.addColorStop(0, 'rgba(250, 204, 21, 0.28)');
    gGlow.addColorStop(0.55, 'rgba(139, 92, 246, 0.16)');
    gGlow.addColorStop(1, 'rgba(17, 19, 37, 0)');
    ctx.fillStyle = gGlow;
    ctx.beginPath();
    ctx.arc(cx, cy, rMax * 1.25, 0, Math.PI * 2);
    ctx.fill();

    // Diagonal golden ley-lines to corner dimensional rifts
    ctx.strokeStyle = 'rgba(250, 204, 21, 0.30)';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(tilePx, tilePx);
    ctx.lineTo(Wpx - tilePx, Hpx - tilePx);
    ctx.moveTo(Wpx - tilePx, tilePx);
    ctx.lineTo(tilePx, Hpx - tilePx);
    ctx.moveTo(0, cy);
    ctx.lineTo(Wpx, cy);
    ctx.moveTo(cx, 0);
    ctx.lineTo(cx, Hpx);
    ctx.stroke();

    // Concentric Sanctum Rings & 12-Spoke Star
    ctx.strokeStyle = 'rgba(250, 204, 21, 0.48)';
    ctx.lineWidth = 4;
    for (const r of [rMax, rMax * 0.72, rMax * 0.42]) {
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.strokeStyle = 'rgba(192, 132, 252, 0.38)';
    ctx.lineWidth = 3;
    for (let k = 0; k < 12; k++) {
      const a = (k * Math.PI) / 6;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * rMax * 0.42, cy + Math.sin(a) * rMax * 0.42);
      ctx.lineTo(cx + Math.cos(a) * rMax, cy + Math.sin(a) * rMax);
      ctx.stroke();
    }

    // Glowing corner rift sigils
    for (const [rx, ry] of [
      [tilePx * 1.5, tilePx * 1.5],
      [Wpx - tilePx * 1.5, tilePx * 1.5],
      [tilePx * 1.5, Hpx - tilePx * 1.5],
      [Wpx - tilePx * 1.5, Hpx - tilePx * 1.5],
    ]) {
      const rg = ctx.createRadialGradient(rx, ry, 4, rx, ry, tilePx * 0.8);
      rg.addColorStop(0, 'rgba(192, 132, 252, 0.40)');
      rg.addColorStop(1, 'rgba(192, 132, 252, 0)');
      ctx.fillStyle = rg;
      ctx.beginPath();
      ctx.arc(rx, ry, tilePx * 0.8, 0, Math.PI * 2);
      ctx.fill();
    }
  } else if (theme === 'stark_plaza') {
    // 6. STARK TOWER PLAZA (16x12 HUGE)
    const grad = ctx.createLinearGradient(0, 0, Wpx, Hpx);
    grad.addColorStop(0, '#162133');
    grad.addColorStop(0.5, '#1e2d45');
    grad.addColorStop(1, '#131d2d');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Polished titanium plaza slabs
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if ((x + y) % 2 === 0) {
          ctx.fillStyle = 'rgba(56, 189, 248, 0.04)';
          ctx.fillRect(x * tilePx, y * tilePx, tilePx, tilePx);
        }
      }
    }
    // Glowing cyan architectural walkways
    ctx.strokeStyle = 'rgba(14, 165, 233, 0.34)';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(0, Hpx * 0.5); ctx.lineTo(Wpx, Hpx * 0.5);
    ctx.moveTo(Wpx * 0.5, 0); ctx.lineTo(Wpx * 0.5, Hpx);
    ctx.stroke();

    // Central glowing Arc Reactor Emblem beneath the 2x2 terrace
    const cx = Wpx * 0.5;
    const cy = Hpx * 0.5;
    const rArc = tilePx * 2.9;
    const arcGlow = ctx.createRadialGradient(cx, cy, tilePx * 0.3, cx, cy, rArc * 1.2);
    arcGlow.addColorStop(0, 'rgba(56, 189, 248, 0.44)');
    arcGlow.addColorStop(0.55, 'rgba(14, 165, 233, 0.16)');
    arcGlow.addColorStop(1, 'rgba(14, 165, 233, 0)');
    ctx.fillStyle = arcGlow;
    ctx.beginPath(); ctx.arc(cx, cy, rArc * 1.2, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = 'rgba(125, 211, 252, 0.62)';
    ctx.lineWidth = 5;
    for (const r of [rArc, rArc * 0.72, rArc * 0.44]) {
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    }
    for (let k = 0; k < 10; k++) {
      const a = (k * Math.PI) / 5;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * rArc * 0.44, cy + Math.sin(a) * rArc * 0.44);
      ctx.lineTo(cx + Math.cos(a) * rArc, cy + Math.sin(a) * rArc);
      ctx.stroke();
    }

    // Twin West/East Helipad "H" Deck Circles
    for (const hx of [tilePx * 2.2, Wpx - tilePx * 2.2]) {
      ctx.strokeStyle = 'rgba(250, 204, 21, 0.44)';
      ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(hx, cy, tilePx * 1.35, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = 'rgba(248, 250, 252, 0.16)';
      ctx.font = `900 ${Math.round(tilePx * 0.85)}px system-ui, sans-serif`;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('H', hx, cy);
    }
  } else if (theme === 'asgard_bifrost') {
    // 7. ASGARD BIFROST BRIDGE (18x12 HUGE)
    const grad = ctx.createLinearGradient(0, 0, Wpx, Hpx);
    grad.addColorStop(0, '#13162b');
    grad.addColorStop(0.5, '#1d1c38');
    grad.addColorStop(1, '#121528');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Golden Asgardian marble flagstones along flanks
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if ((x + y) % 2 === 0) {
          ctx.fillStyle = 'rgba(250, 204, 21, 0.04)';
          ctx.fillRect(x * tilePx, y * tilePx, tilePx, tilePx);
        }
      }
    }
    // Radiant Prismatic Rainbow Bridge sweeping across the center!
    const rainbow = ctx.createLinearGradient(0, Hpx * 0.22, 0, Hpx * 0.78);
    rainbow.addColorStop(0.0, 'rgba(239, 68, 68, 0.24)');
    rainbow.addColorStop(0.2, 'rgba(245, 158, 11, 0.28)');
    rainbow.addColorStop(0.4, 'rgba(250, 204, 21, 0.30)');
    rainbow.addColorStop(0.55, 'rgba(34, 197, 94, 0.26)');
    rainbow.addColorStop(0.72, 'rgba(56, 189, 248, 0.30)');
    rainbow.addColorStop(1.0, 'rgba(168, 85, 247, 0.26)');
    ctx.fillStyle = rainbow;
    ctx.fillRect(0, tilePx * 3, Wpx, Hpx - tilePx * 6);

    const vRainbow = ctx.createLinearGradient(Wpx * 0.38, 0, Wpx * 0.62, 0);
    vRainbow.addColorStop(0.0, 'rgba(56, 189, 248, 0.24)');
    vRainbow.addColorStop(0.5, 'rgba(250, 204, 21, 0.34)');
    vRainbow.addColorStop(1.0, 'rgba(168, 85, 247, 0.24)');
    ctx.fillStyle = vRainbow;
    ctx.fillRect((width * 0.5 - 2) * tilePx, 0, 4 * tilePx, Hpx);

    // Ornate golden bridge borders & central Bifrost portal seal
    ctx.strokeStyle = 'rgba(245, 158, 11, 0.62)';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(0, tilePx * 3); ctx.lineTo(Wpx, tilePx * 3);
    ctx.moveTo(0, Hpx - tilePx * 3); ctx.lineTo(Wpx, Hpx - tilePx * 3);
    ctx.stroke();

    const cx = Wpx * 0.5, cy = Hpx * 0.5;
    for (const r of [tilePx * 2.6, tilePx * 1.9, tilePx * 1.1]) {
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    }
    for (let k = 0; k < 16; k++) {
      const a = (k * Math.PI) / 8;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * tilePx * 1.1, cy + Math.sin(a) * tilePx * 1.1);
      ctx.lineTo(cx + Math.cos(a) * tilePx * 2.6, cy + Math.sin(a) * tilePx * 2.6);
      ctx.stroke();
    }
  } else if (theme === 'wakanda_basin') {
    // 8. WAKANDA CITADEL BASIN (20x14 MASSIVE)
    const grad = ctx.createRadialGradient(Wpx * 0.5, Hpx * 0.5, tilePx * 0.5, Wpx * 0.5, Hpx * 0.5, Wpx * 0.72);
    grad.addColorStop(0, '#251a38');
    grad.addColorStop(0.55, '#1d1a2c');
    grad.addColorStop(1, '#12131f');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Basalt stonework & violet Vibranium veins
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const shade = (rnd() - 0.5) * 12;
        ctx.fillStyle = shade > 0 ? `rgba(192,132,252,${(shade / 360).toFixed(3)})` : `rgba(0,0,0,${(-shade / 240).toFixed(3)})`;
        ctx.fillRect(x * tilePx + 2, y * tilePx + 2, tilePx - 4, tilePx - 4);
      }
    }
    const cx = Wpx * 0.5, cy = Hpx * 0.5;
    const vGlow = ctx.createRadialGradient(cx, cy, tilePx * 0.4, cx, cy, tilePx * 5.2);
    vGlow.addColorStop(0, 'rgba(168, 85, 247, 0.38)');
    vGlow.addColorStop(0.55, 'rgba(139, 92, 246, 0.14)');
    vGlow.addColorStop(1, 'rgba(168, 85, 247, 0)');
    ctx.fillStyle = vGlow;
    ctx.beginPath(); ctx.arc(cx, cy, tilePx * 5.2, 0, Math.PI * 2); ctx.fill();

    // Glowing Vibranium conduits radiating in 6 directions
    ctx.strokeStyle = 'rgba(192, 132, 252, 0.48)';
    ctx.lineWidth = 4;
    for (let k = 0; k < 6; k++) {
      const a = (k * Math.PI) / 3;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(a) * Wpx * 0.48, cy + Math.sin(a) * Hpx * 0.48);
      ctx.stroke();
    }
    // Concentric royal Wakandan hexagonal seals with gold filigree
    for (const [rad, col] of [[tilePx * 3.6, 'rgba(168,85,247,0.52)'], [tilePx * 2.4, 'rgba(250,204,21,0.44)'], [tilePx * 1.4, 'rgba(192,132,252,0.58)']] as const) {
      ctx.strokeStyle = col;
      ctx.lineWidth = 4;
      ctx.beginPath();
      for (let k = 0; k <= 6; k++) {
        const a = (k * Math.PI) / 3 - Math.PI / 6;
        const px = cx + Math.cos(a) * rad, py = cy + Math.sin(a) * rad;
        if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }
  } else if (theme === 'danger_room') {
    // 9. X-MANSION DANGER GROUNDS (22x14 MASSIVE)
    const grad = ctx.createLinearGradient(0, 0, Wpx, Hpx);
    grad.addColorStop(0, '#18202c');
    grad.addColorStop(0.5, '#202938');
    grad.addColorStop(1, '#141b26');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Holographic simulator grid plates
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.14)';
    ctx.lineWidth = 2;
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if ((x + y) % 2 === 0) {
          ctx.fillStyle = 'rgba(255, 255, 255, 0.025)';
          ctx.fillRect(x * tilePx, y * tilePx, tilePx, tilePx);
        }
        ctx.strokeRect(x * tilePx + 6, y * tilePx + 6, tilePx - 12, tilePx - 12);
      }
    }
    // Crimson/Amber Danger Room Hazard Borders & Central X-Emblem!
    ctx.fillStyle = 'rgba(244, 63, 94, 0.12)';
    ctx.fillRect(tilePx * 3.5, tilePx * 2.5, Wpx - tilePx * 7, Hpx - tilePx * 5);
    ctx.strokeStyle = 'rgba(244, 63, 94, 0.56)';
    ctx.lineWidth = 5;
    ctx.setLineDash([28, 18]);
    ctx.strokeRect(tilePx * 3.5, tilePx * 2.5, Wpx - tilePx * 7, Hpx - tilePx * 5);
    ctx.setLineDash([]);

    const cx = Wpx * 0.5, cy = Hpx * 0.5, rX = tilePx * 3.2;
    ctx.strokeStyle = 'rgba(245, 158, 11, 0.54)';
    ctx.lineWidth = 6;
    ctx.beginPath(); ctx.arc(cx, cy, rX, 0, Math.PI * 2); ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, rX * 0.82, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = 'rgba(244, 63, 94, 0.52)';
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(cx - rX * 0.65, cy - rX * 0.65); ctx.lineTo(cx + rX * 0.65, cy + rX * 0.65);
    ctx.moveTo(cx + rX * 0.65, cy - rX * 0.65); ctx.lineTo(cx - rX * 0.65, cy + rX * 0.65);
    ctx.stroke();
  } else if (theme === 'titan_crater') {
    // 10. TITAN WASTELAND — ENDGAME CRATER (24x16 COLOSSAL)
    const grad = ctx.createRadialGradient(Wpx * 0.5, Hpx * 0.5, tilePx * 0.8, Wpx * 0.5, Hpx * 0.5, Wpx * 0.68);
    grad.addColorStop(0, '#3a1d1c');
    grad.addColorStop(0.45, '#2b1819');
    grad.addColorStop(1, '#1a1114');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    // Scorched red alien soil patches
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const s = (rnd() - 0.5) * 16;
        ctx.fillStyle = s > 0 ? `rgba(251,146,60,${(s / 320).toFixed(3)})` : `rgba(0,0,0,${(-s / 210).toFixed(3)})`;
        ctx.fillRect(x * tilePx, y * tilePx, tilePx, tilePx);
      }
    }
    // Concentric shattered gravity crater rings & glowing magma fissures
    const cx = Wpx * 0.5, cy = Hpx * 0.5;
    const cGlow = ctx.createRadialGradient(cx, cy, tilePx * 0.5, cx, cy, tilePx * 6.5);
    cGlow.addColorStop(0, 'rgba(239, 68, 68, 0.36)');
    cGlow.addColorStop(0.5, 'rgba(249, 115, 22, 0.14)');
    cGlow.addColorStop(1, 'rgba(239, 68, 68, 0)');
    ctx.fillStyle = cGlow;
    ctx.beginPath(); ctx.arc(cx, cy, tilePx * 6.5, 0, Math.PI * 2); ctx.fill();

    ctx.strokeStyle = 'rgba(251, 146, 60, 0.38)';
    ctx.lineWidth = 4;
    for (const r of [tilePx * 6.0, tilePx * 4.2, tilePx * 2.4]) {
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
    }
    // Tectonic ember fissure lines radiating from crater core
    ctx.strokeStyle = 'rgba(239, 68, 68, 0.46)';
    ctx.lineWidth = 3;
    for (let k = 0; k < 10; k++) {
      let a = (k * Math.PI * 2) / 10 + 0.15;
      let px = cx, py = cy;
      ctx.beginPath(); ctx.moveTo(px, py);
      for (let step = 1; step <= 6; step++) {
        a += (rnd() - 0.5) * 0.35;
        px += Math.cos(a) * tilePx * 1.45;
        py += Math.sin(a) * tilePx * 1.15;
        ctx.lineTo(px, py);
      }
      ctx.stroke();
    }
  } else {
    // 5. CLASSIC DOWNTOWN MANHATTAN (10x8)
    const grad = ctx.createLinearGradient(0, 0, Wpx, Hpx);
    grad.addColorStop(0, '#2a303c');
    grad.addColorStop(0.5, '#303744');
    grad.addColorStop(1, '#272d38');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, Wpx, Hpx);

    const midX = Math.floor(width / 2);
    const midY = Math.floor(height / 2);
    ctx.fillStyle = 'rgba(15, 19, 26, 0.38)';
    ctx.fillRect(0, (midY - 1) * tilePx, Wpx, 2 * tilePx);
    ctx.fillRect((midX - 1) * tilePx, 0, 2 * tilePx, Hpx);

    ctx.strokeStyle = 'rgba(148, 163, 184, 0.26)';
    ctx.lineWidth = 6;
    ctx.strokeRect(10, 10, (midX - 1) * tilePx - 20, (midY - 1) * tilePx - 20);
    ctx.strokeRect((midX + 1) * tilePx + 10, 10, (width - midX - 1) * tilePx - 20, (midY - 1) * tilePx - 20);
    ctx.strokeRect(10, (midY + 1) * tilePx + 10, (midX - 1) * tilePx - 20, (height - midY - 1) * tilePx - 20);
    ctx.strokeRect(
      (midX + 1) * tilePx + 10,
      (midY + 1) * tilePx + 10,
      (width - midX - 1) * tilePx - 20,
      (height - midY - 1) * tilePx - 20,
    );

    ctx.strokeStyle = 'rgba(245, 158, 11, 0.38)';
    ctx.lineWidth = 6;
    ctx.setLineDash([34, 28]);
    ctx.beginPath();
    ctx.moveTo(0, midY * tilePx);
    ctx.lineTo((midX - 1) * tilePx - 24, midY * tilePx);
    ctx.moveTo((midX + 1) * tilePx + 24, midY * tilePx);
    ctx.lineTo(Wpx, midY * tilePx);
    ctx.moveTo(midX * tilePx, 0);
    ctx.lineTo(midX * tilePx, (midY - 1) * tilePx - 24);
    ctx.moveTo(midX * tilePx, (midY + 1) * tilePx + 24);
    ctx.lineTo(midX * tilePx, Hpx);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.fillStyle = 'rgba(226, 232, 240, 0.14)';
    for (let i = 0; i < 6; i++) {
      ctx.fillRect((midX - 1) * tilePx + 14 + i * (tilePx * 0.31), (midY - 1) * tilePx - 28, tilePx * 0.16, 20);
      ctx.fillRect((midX - 1) * tilePx + 14 + i * (tilePx * 0.31), (midY + 1) * tilePx + 8, tilePx * 0.16, 20);
    }
  }

  // Subtle tabletop matte speckles & paper/stone grain
  const grainCount = Math.min(4800, width * height * 42);
  for (let i = 0; i < grainCount; i++) {
    const px = rnd() * Wpx;
    const py = rnd() * Hpx;
    const sz = 1 + rnd() * 2.4;
    ctx.fillStyle = rnd() > 0.5 ? 'rgba(255,255,255,0.032)' : 'rgba(0,0,0,0.055)';
    ctx.fillRect(px, py, sz, sz);
  }

  // Classic Hero-Tabletop Start Zone Bands (Row 0 Villains Crimson, Bottom Row Heroes Cobalt)
  ctx.fillStyle = 'rgba(220, 38, 38, 0.15)';
  ctx.fillRect(0, 0, Wpx, tilePx);
  ctx.strokeStyle = 'rgba(248, 113, 113, 0.68)';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(0, tilePx);
  ctx.lineTo(Wpx, tilePx);
  ctx.stroke();

  ctx.fillStyle = 'rgba(37, 99, 235, 0.15)';
  ctx.fillRect(0, (height - 1) * tilePx, Wpx, tilePx);
  ctx.strokeStyle = 'rgba(96, 165, 250, 0.68)';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(0, (height - 1) * tilePx);
  ctx.lineTo(Wpx, (height - 1) * tilePx);
  ctx.stroke();

  // Crisp Hero-Tabletop Printed Grid Lines
  ctx.strokeStyle = 'rgba(226, 232, 240, 0.22)';
  ctx.lineWidth = 2.5;
  for (let x = 0; x <= width; x++) {
    ctx.beginPath();
    ctx.moveTo(x * tilePx, 0);
    ctx.lineTo(x * tilePx, Hpx);
    ctx.stroke();
  }
  for (let y = 0; y <= height; y++) {
    ctx.beginPath();
    ctx.moveTo(0, y * tilePx);
    ctx.lineTo(Wpx, y * tilePx);
    ctx.stroke();
  }

  // Authentic Tabletop Square Coordinate Stamps (A1..N10)
  ctx.fillStyle = 'rgba(203, 213, 225, 0.24)';
  ctx.font = `700 ${Math.round(tilePx * 0.12)}px monospace`;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'top';
  const letters = 'ABCDEFGHIJKLMNOP';
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      ctx.fillText(`${letters[x]}${y + 1}`, x * tilePx + 7, y * tilePx + 6);
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/** Procedural rich walnut tabletop wood texture surrounding the Hero-Tabletop battle mat. */
export function createWoodTableTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext('2d')!;

  ctx.fillStyle = '#2d1c12';
  ctx.fillRect(0, 0, 512, 512);

  for (let y = 0; y < 512; y += 2) {
    const wave = Math.sin(y * 0.045) * 10 + Math.sin(y * 0.13) * 4;
    const tone = 34 + Math.floor(Math.sin((y + wave) * 0.09) * 11);
    ctx.fillStyle = `rgb(${tone + 18}, ${tone}, ${Math.max(10, tone - 12)})`;
    ctx.fillRect(0, y, 512, 2);
  }
  // Fine darker wood grain streaks
  for (let i = 0; i < 140; i++) {
    const y = Math.random() * 512;
    ctx.fillStyle = 'rgba(15, 8, 4, 0.22)';
    ctx.fillRect(0, y, 512, 1 + Math.random() * 2);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(4, 3);
  return tex;
}
