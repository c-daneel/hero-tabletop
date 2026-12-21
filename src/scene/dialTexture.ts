import * as THREE from 'three';
import { POWERS } from '../game/powers';
import type { CharacterBlueprint, DialClick, FactionId, FigureRarity, MapId, PowerId } from '../game/types';

export interface BaseDialModifiers {
  speedDelta?: number;
  attackDelta?: number;
  defenseDelta?: number;
  damageDelta?: number;
  outwittedPower?: PowerId | null;
}

const RARITY_STYLES: Record<FigureRarity, { label: string; bg: string; fg: string; border: string }> = {
  common: { label: 'COMMON', bg: '#f1f5f9', fg: '#0f172a', border: '#cbd5e1' },
  uncommon: { label: 'UNCOMMON', bg: '#16a34a', fg: '#ffffff', border: '#86efac' },
  rare: { label: 'RARE', bg: '#cbd5e1', fg: '#0f172a', border: '#60a5fa' },
  super_rare: { label: 'SUPER RARE', bg: '#eab308', fg: '#0f172a', border: '#fef08a' },
  chase: { label: 'CHASE', bg: '#c2410c', fg: '#fef3c7', border: '#fb923c' },
};

/**
 * Dynamically renders the full 360° Hero-Tabletop Oreo collector base collar:
 *  - Front & Rear recessed Combat-Dial Windows (CLK #, green Click #1 bar, 4 color-coded stats,
 *    authentic Wing/Boot/Fist/Shield/Indomitable/Starburst/Giant icons, live Perplex & Outwit overlays)
 *  - Left Flank: Team Ability Faction Medallion, Combat Trait icons, Rarity Tab, Set Crest & Collector #
 *  - Right Flank: Bold Character Nameplate, Point Value Medallion, Range & Golden Lightning Bolts
 *  - 180° Front-Arc alignment markers
 */
const DIAL_CACHE_MAX = 96;
const sharedDialTexCache = new Map<string, THREE.CanvasTexture>();

function serializeDialKey(bp: CharacterBlueprint, clickIndex: number, ko: boolean, mods: BaseDialModifiers): string {
  return `${bp.id}|${clickIndex}|${ko ? 1 : 0}|${mods.speedDelta ?? 0},${mods.attackDelta ?? 0},${mods.defenseDelta ?? 0},${mods.damageDelta ?? 0},${mods.outwittedPower ?? ''}`;
}

export class BaseDialWindow {
  public texture: THREE.CanvasTexture | null = null;

  constructor() {
    // Textures are lazily created and cached in sharedDialTexCache on renderClick()
  }

  private drawStatIcon(
    ctx: CanvasRenderingContext2D,
    slot: 'SPD' | 'ATK' | 'DEF' | 'DMG',
    cx: number,
    cy: number,
    r: number,
    fg: string,
    bp: CharacterBlueprint,
  ): void {
    ctx.save();
    ctx.translate(cx, cy);
    // Compensate slight cone aspect (19.38:1 world vs 16:1 canvas) so icons are crisp & round in 3D
    ctx.scale(0.83, 1.0);
    ctx.fillStyle = fg;
    ctx.strokeStyle = fg;
    ctx.lineWidth = Math.max(2.2, r * 0.16);
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';

    if (slot === 'SPD') {
      if (bp.moveSymbol === 'wing') {
        // Classic tabletop Flight Wing icon
        ctx.beginPath();
        ctx.moveTo(-r * 0.95, r * 0.42);
        ctx.quadraticCurveTo(-r * 0.25, -r * 0.88, r * 0.96, -r * 0.72);
        ctx.lineTo(r * 0.34, -r * 0.08);
        ctx.lineTo(r * 0.78, 0.0);
        ctx.lineTo(r * 0.18, r * 0.34);
        ctx.lineTo(r * 0.56, r * 0.48);
        ctx.quadraticCurveTo(-r * 0.20, r * 0.78, -r * 0.95, r * 0.42);
        ctx.closePath();
        ctx.fill();
      } else {
        // Classic winged speed boot / sprint silhouette
        ctx.beginPath();
        ctx.moveTo(-r * 0.85, -r * 0.65);
        ctx.lineTo(-r * 0.12, -r * 0.65);
        ctx.lineTo(0, r * 0.05);
        ctx.lineTo(r * 0.92, r * 0.12);
        ctx.quadraticCurveTo(r * 0.98, r * 0.68, r * 0.45, r * 0.68);
        ctx.lineTo(-r * 0.85, r * 0.68);
        ctx.closePath();
        ctx.fill();
        // Speed motion lines
        ctx.beginPath();
        ctx.moveTo(-r * 1.15, -r * 0.25);
        ctx.lineTo(-r * 0.65, -r * 0.25);
        ctx.moveTo(-r * 1.08, r * 0.18);
        ctx.lineTo(-r * 0.65, r * 0.18);
        ctx.stroke();
      }
    } else if (slot === 'ATK') {
      // Classic combat fist / crosshair emblem
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.70, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.30, 0, Math.PI * 2);
      ctx.fill();
      for (let k = 0; k < 4; k++) {
        const a = (k * Math.PI) / 2;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * r * 0.48, Math.sin(a) * r * 0.48);
        ctx.lineTo(Math.cos(a) * r * 1.02, Math.sin(a) * r * 1.02);
        ctx.stroke();
      }
    } else if (slot === 'DEF') {
      // Classic comic heater shield (with outer Indomitable double-shield rim for heavyweights!)
      const traceShield = (s: number) => {
        ctx.beginPath();
        ctx.moveTo(0, -r * 0.92 * s);
        ctx.lineTo(r * 0.84 * s, -r * 0.56 * s);
        ctx.lineTo(r * 0.74 * s, r * 0.14 * s);
        ctx.quadraticCurveTo(r * 0.42 * s, r * 0.74 * s, 0, r * 0.96 * s);
        ctx.quadraticCurveTo(-r * 0.42 * s, r * 0.74 * s, -r * 0.74 * s, r * 0.14 * s);
        ctx.lineTo(-r * 0.84 * s, -r * 0.56 * s);
        ctx.closePath();
      };
      if (bp.defenseSymbol === 'indomitable') {
        traceShield(1.06);
        ctx.stroke();
        traceShield(0.72);
        ctx.fill();
      } else {
        traceShield(0.95);
        ctx.fill();
      }
    } else if (bp.damageSymbol === 'giant') {
      // Giant heavy-hitter fist starburst
      ctx.beginPath();
      for (let i = 0; i < 12; i++) {
        const ang = (i * Math.PI) / 6 - Math.PI / 2;
        const rad = i % 2 === 0 ? r * 1.02 : r * 0.54;
        if (i === 0) ctx.moveTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
        else ctx.lineTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
      }
      ctx.closePath();
      ctx.fill();
    } else {
      // Classic 8-point comic damage starburst
      ctx.beginPath();
      for (let i = 0; i < 16; i++) {
        const ang = (i * Math.PI) / 8 - Math.PI / 2;
        const rad = i % 2 === 0 ? r * 0.98 : r * 0.46;
        if (i === 0) ctx.moveTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
        else ctx.lineTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
      }
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();
  }

  private drawLightningBolt(ctx: CanvasRenderingContext2D, cx: number, cy: number, h: number, fill = '#facc15'): void {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(0.83, 1.0);
    const s = h * 0.5;
    ctx.fillStyle = fill;
    ctx.strokeStyle = '#713f12';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(s * 0.16, -s);
    ctx.lineTo(-s * 0.56, s * 0.08);
    ctx.lineTo(s * 0.02, s * 0.08);
    ctx.lineTo(-s * 0.22, s);
    ctx.lineTo(s * 0.58, -s * 0.12);
    ctx.lineTo(0.0, -s * 0.12);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  private drawFactionMedallion(ctx: CanvasRenderingContext2D, faction: FactionId, cx: number, cy: number, r: number, accent: string): void {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(0.83, 1.0);

    // Metallic tabletop Team Ability medallion disc
    const grad = ctx.createRadialGradient(-r * 0.25, -r * 0.25, r * 0.12, 0, 0, r);
    grad.addColorStop(0, '#1e293b');
    grad.addColorStop(1, '#090d16');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(0, 0, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = accent;
    ctx.lineWidth = 5;
    ctx.stroke();
    ctx.strokeStyle = 'rgba(255,255,255,0.45)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(0, 0, r * 0.86, 0, Math.PI * 2);
    ctx.stroke();

    ctx.fillStyle = '#f8fafc';
    ctx.strokeStyle = '#f8fafc';
    ctx.lineWidth = 4;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    if (faction === 'avengers') {
      // Iconic circle-A crest
      ctx.font = `900 ${Math.round(r * 1.25)}px "Segoe UI", system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('A', 0, r * 0.06);
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-r * 0.52, r * 0.14);
      ctx.lineTo(r * 0.55, r * 0.14);
      ctx.lineTo(r * 0.36, -r * 0.02);
      ctx.stroke();
    } else if (faction === 'spider') {
      // Spider-Web crest
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 3;
      for (let i = 0; i < 8; i++) {
        const a = (i * Math.PI) / 4;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(Math.cos(a) * r * 0.74, Math.sin(a) * r * 0.74);
        ctx.stroke();
      }
      for (const rr of [0.30, 0.56]) {
        ctx.beginPath();
        ctx.arc(0, 0, r * rr, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.fillStyle = '#f8fafc';
      ctx.beginPath();
      ctx.ellipse(0, 0, r * 0.16, r * 0.24, 0, 0, Math.PI * 2);
      ctx.fill();
    } else if (faction === 'xmen') {
      // Bold X-Gene crest
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.moveTo(-r * 0.48, -r * 0.48);
      ctx.lineTo(r * 0.48, r * 0.48);
      ctx.moveTo(r * 0.48, -r * 0.48);
      ctx.lineTo(-r * 0.48, r * 0.48);
      ctx.stroke();
    } else if (faction === 'latveria') {
      // Latverian iron crown + emerald mystic star
      ctx.fillStyle = '#22c55e';
      ctx.beginPath();
      ctx.moveTo(-r * 0.52, r * 0.36);
      ctx.lineTo(-r * 0.58, -r * 0.28);
      ctx.lineTo(-r * 0.20, r * 0.02);
      ctx.lineTo(0, -r * 0.52);
      ctx.lineTo(r * 0.20, r * 0.02);
      ctx.lineTo(r * 0.58, -r * 0.28);
      ctx.lineTo(r * 0.52, r * 0.36);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 3;
      ctx.stroke();
    } else if (faction === 'brotherhood') {
      // Brotherhood Magnetic Helmet M-crest
      ctx.strokeStyle = '#e879f9';
      ctx.lineWidth = 6.5;
      ctx.beginPath();
      ctx.moveTo(-r * 0.50, r * 0.42);
      ctx.lineTo(-r * 0.50, -r * 0.38);
      ctx.lineTo(0, r * 0.12);
      ctx.lineTo(r * 0.50, -r * 0.38);
      ctx.lineTo(r * 0.50, r * 0.42);
      ctx.stroke();
    } else if (faction === 'symbiote') {
      // Jagged alien white spider/fangs
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.moveTo(0, -r * 0.56);
      ctx.lineTo(r * 0.24, 0);
      ctx.lineTo(0, r * 0.58);
      ctx.lineTo(-r * 0.24, 0);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 3.5;
      for (const sgn of [-1, 1]) {
        for (const dy of [-0.30, 0.0, 0.30]) {
          ctx.beginPath();
          ctx.moveTo(sgn * r * 0.16, r * dy);
          ctx.lineTo(sgn * r * 0.62, r * (dy - 0.18));
          ctx.stroke();
        }
      }
    } else if (faction === 'asgard') {
      // Curved Asgardian golden horns
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 6;
      for (const sgn of [-1, 1]) {
        ctx.beginPath();
        ctx.moveTo(sgn * r * 0.18, r * 0.36);
        ctx.quadraticCurveTo(sgn * r * 0.62, r * 0.05, sgn * r * 0.42, -r * 0.56);
        ctx.stroke();
      }
      ctx.fillStyle = '#34d399';
      ctx.beginPath();
      ctx.arc(0, r * 0.24, r * 0.20, 0, Math.PI * 2);
      ctx.fill();
    } else if (faction === 'sinister') {
      // Glowing Pumpkin Bomb emblem
      ctx.fillStyle = '#f97316';
      ctx.beginPath();
      ctx.arc(0, r * 0.08, r * 0.52, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#22c55e';
      ctx.fillRect(-r * 0.08, -r * 0.62, r * 0.16, r * 0.24);
      ctx.fillStyle = '#fef08a';
      ctx.beginPath();
      ctx.moveTo(-r * 0.28, -r * 0.04);
      ctx.lineTo(-r * 0.08, 0.02);
      ctx.lineTo(-r * 0.22, r * 0.14);
      ctx.moveTo(r * 0.28, -r * 0.04);
      ctx.lineTo(r * 0.08, 0.02);
      ctx.lineTo(r * 0.22, r * 0.14);
      ctx.fill();
    } else if (faction === 'guardians') {
      // Cosmic Star-Crest & Winged Guardians Emblem
      ctx.fillStyle = '#f59e0b';
      ctx.beginPath();
      for (let i = 0; i < 8; i++) {
        const a = (i * Math.PI) / 4 - Math.PI / 2;
        const rad = i % 2 === 0 ? r * 0.62 : r * 0.24;
        if (i === 0) ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad);
        else ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad);
      }
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.68, -Math.PI * 0.8, Math.PI * 0.2);
      ctx.stroke();
    } else if (faction === 'wakanda') {
      // Wakandan Obsidian Panther Mask & Violet Vibranium Arc
      ctx.fillStyle = '#e2e8f0';
      ctx.beginPath();
      ctx.moveTo(-r * 0.42, -r * 0.56);
      ctx.lineTo(-r * 0.14, -r * 0.26);
      ctx.lineTo(r * 0.14, -r * 0.26);
      ctx.lineTo(r * 0.42, -r * 0.56);
      ctx.lineTo(r * 0.46, r * 0.12);
      ctx.lineTo(0, r * 0.58);
      ctx.lineTo(-r * 0.46, r * 0.12);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = '#a855f7';
      ctx.beginPath();
      ctx.moveTo(-r * 0.30, -r * 0.04);
      ctx.lineTo(-r * 0.08, r * 0.04);
      ctx.lineTo(-r * 0.26, r * 0.12);
      ctx.moveTo(r * 0.30, -r * 0.04);
      ctx.lineTo(r * 0.08, r * 0.04);
      ctx.lineTo(r * 0.26, r * 0.12);
      ctx.fill();
    } else if (faction === 'xforce') {
      // Iconic Split Crimson-and-Black Merc Medallion
      ctx.fillStyle = '#dc2626';
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.64, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(-r * 0.10, -r * 0.64, r * 0.20, r * 1.28);
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.moveTo(-r * 0.46, -r * 0.10);
      ctx.lineTo(-r * 0.18, r * 0.04);
      ctx.lineTo(-r * 0.44, r * 0.14);
      ctx.moveTo(r * 0.46, -r * 0.10);
      ctx.lineTo(r * 0.18, r * 0.04);
      ctx.lineTo(r * 0.44, r * 0.14);
      ctx.fill();
    } else if (faction === 'fantastic4') {
      // Iconic Fantastic Four Blue Circle + Crisp White "4"
      ctx.fillStyle = '#1d4ed8';
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.68, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 4;
      ctx.stroke();
      ctx.fillStyle = '#ffffff';
      ctx.font = `900 ${Math.round(r * 1.18)}px "Segoe UI", system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('4', 0, r * 0.05);
    } else {
      // Cosmic 6-Stone Infinity Star
      const stoneCols = ['#a855f7', '#3b82f6', '#ef4444', '#f97316', '#22c55e', '#facc15'];
      for (let i = 0; i < 6; i++) {
        const a = (i * Math.PI) / 3 - Math.PI / 2;
        ctx.fillStyle = stoneCols[i];
        ctx.beginPath();
        ctx.arc(Math.cos(a) * r * 0.46, Math.sin(a) * r * 0.46, r * 0.18, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.fillStyle = '#fef08a';
      ctx.beginPath();
      ctx.arc(0, 0, r * 0.20, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  private drawCombatDialAperture(
    ctx: CanvasRenderingContext2D,
    bp: CharacterBlueprint,
    clickIndex: number,
    ko: boolean,
    mods: BaseDialModifiers,
    winX: number,
    winY: number,
    winW: number,
    winH: number,
  ): void {
    // Deep recessed combat-dial chamber
    ctx.fillStyle = '#060911';
    ctx.fillRect(winX, winY, winW, winH);
    ctx.strokeStyle = '#334155';
    ctx.lineWidth = 3;
    ctx.strokeRect(winX + 1.5, winY + 1.5, winW - 3, winH - 3);

    const padX = 12;
    const padY = 10;
    const innerH = winH - padY * 2;

    if (ko || clickIndex >= bp.dial.length) {
      ctx.fillStyle = '#991b1b';
      ctx.beginPath();
      ctx.roundRect(winX + padX, winY + padY, winW - padX * 2, innerH, 12);
      ctx.fill();
      ctx.strokeStyle = '#fca5a5';
      ctx.lineWidth = 5;
      ctx.stroke();

      ctx.fillStyle = '#ffffff';
      ctx.font = `900 ${Math.round(innerH * 0.62)}px "Segoe UI", system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('K . O .', winX + winW * 0.5, winY + winH * 0.5 + 3);
      return;
    }

    const click: DialClick = bp.dial[clickIndex];

    // 1. Left Click-Number Badge (classic bright green Click #1 starting line!)
    const remaining = bp.dial.length - clickIndex;
    const clickBg = remaining <= 1 ? '#dc2626' : remaining <= 2 ? '#d97706' : '#111827';
    const clickX = winX + padX;
    const clickW = Math.round(winW * 0.125);

    ctx.fillStyle = clickBg;
    ctx.beginPath();
    ctx.roundRect(clickX, winY + padY, clickW, innerH, 11);
    ctx.fill();
    ctx.strokeStyle = clickIndex === 0 ? '#22c55e' : '#475569';
    ctx.lineWidth = clickIndex === 0 ? 5 : 2.5;
    ctx.stroke();

    if (clickIndex === 0) {
      ctx.fillStyle = '#22c55e';
      ctx.beginPath();
      ctx.roundRect(clickX + 4, winY + padY + 4, 12, innerH - 8, 5);
      ctx.fill();
    }

    const clkShift = clickIndex === 0 ? 5 : 0;
    ctx.fillStyle = clickIndex === 0 ? '#86efac' : '#cbd5e1';
    ctx.font = `800 ${Math.round(innerH * 0.14)}px "Segoe UI", system-ui, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    ctx.fillText('CLK', clickX + clickW * 0.5 + clkShift, winY + padY + 9);

    ctx.fillStyle = '#ffffff';
    ctx.font = `900 ${Math.round(innerH * 0.54)}px "Segoe UI", system-ui, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(click.clickNumber), clickX + clickW * 0.5 + clkShift, winY + padY + innerH * 0.62);

    // 2. Four Jumbo Color-Coded Combat Stat Windows (SPD, ATK, DEF, DMG)
    const cells: Array<{
      label: 'SPD' | 'ATK' | 'DEF' | 'DMG';
      baseVal: number;
      delta: number;
      power?: PowerId;
    }> = [
      { label: 'SPD', baseVal: click.speed, delta: mods.speedDelta ?? 0, power: click.speedPower },
      { label: 'ATK', baseVal: click.attack, delta: mods.attackDelta ?? 0, power: click.attackPower },
      { label: 'DEF', baseVal: click.defense, delta: mods.defenseDelta ?? 0, power: click.defensePower },
      { label: 'DMG', baseVal: click.damage, delta: mods.damageDelta ?? 0, power: click.damagePower },
    ];

    const startX = clickX + clickW + 12;
    const gap = 10;
    const availW = winX + winW - padX - startX;
    const cellW = Math.floor((availW - gap * 3) / 4);

    cells.forEach((cell, idx) => {
      const x = startX + idx * (cellW + gap);
      const y = winY + padY;
      const effVal = Math.max(cell.label === 'DMG' ? 1 : 0, cell.baseVal + cell.delta);
      const powerMeta = cell.power ? POWERS[cell.power] : null;
      const isOutwitted = !!(cell.power && mods.outwittedPower && mods.outwittedPower === cell.power);
      const isBlackPower = powerMeta?.color === '#1e293b';
      const bg = powerMeta ? (isBlackPower ? '#0f172a' : powerMeta.color) : '#f8fafc';
      const fg = powerMeta ? powerMeta.textColor : '#090d16';

      ctx.fillStyle = bg;
      ctx.beginPath();
      ctx.roundRect(x, y, cellW, innerH, 12);
      ctx.fill();

      // Subtle glossy tabletop print sheen
      const sheen = ctx.createLinearGradient(x, y, x, y + innerH * 0.44);
      sheen.addColorStop(0, 'rgba(255, 255, 255, 0.24)');
      sheen.addColorStop(1, 'rgba(255, 255, 255, 0.0)');
      ctx.fillStyle = sheen;
      ctx.beginPath();
      ctx.roundRect(x + 2, y + 2, cellW - 4, innerH * 0.44, 10);
      ctx.fill();

      // Crisp border (bright white rim for dark powers like Stealth/Outwit!)
      ctx.strokeStyle = isOutwitted
        ? '#f43f5e'
        : isBlackPower
          ? '#f8fafc'
          : 'rgba(15, 23, 42, 0.38)';
      ctx.lineWidth = isOutwitted || isBlackPower ? 4.5 : 2.5;
      ctx.beginPath();
      ctx.roundRect(x + 1.5, y + 1.5, cellW - 3, innerH - 3, 11);
      ctx.stroke();

      // Top Authentic Combat Symbol + Label
      ctx.globalAlpha = 0.94;
      const iconR = Math.max(12, innerH * 0.088);
      this.drawStatIcon(ctx, cell.label, x + cellW * 0.28, y + innerH * 0.16, iconR, fg, bp);
      ctx.fillStyle = fg;
      ctx.font = `900 ${Math.round(innerH * 0.145)}px "Segoe UI", system-ui, sans-serif`;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(cell.label, x + cellW * 0.41, y + innerH * 0.17);

      // Jumbo Bold Stat Value Numeral
      ctx.globalAlpha = 1.0;
      ctx.font = `900 ${Math.round(innerH * 0.62)}px "Segoe UI", system-ui, -apple-system, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      if (fg === '#ffffff' || fg === '#f8fafc') {
        ctx.lineWidth = 6;
        ctx.strokeStyle = 'rgba(0, 0, 0, 0.42)';
        ctx.strokeText(String(effVal), x + cellW * 0.5, y + innerH * 0.64);
      }
      ctx.fillStyle = fg;
      ctx.fillText(String(effVal), x + cellW * 0.5, y + innerH * 0.64);

      // Live Perplex (+1 / -1) badge in top-right corner of cell
      if (cell.delta !== 0) {
        const badgeW = 54;
        const badgeH = 34;
        const bx = x + cellW - badgeW - 6;
        const by = y + 6;
        ctx.fillStyle = cell.delta > 0 ? '#16a34a' : '#dc2626';
        ctx.beginPath();
        ctx.roundRect(bx, by, badgeW, badgeH, 7);
        ctx.fill();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 2.5;
        ctx.stroke();
        ctx.fillStyle = '#ffffff';
        ctx.font = '900 22px "Segoe UI", system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(cell.delta > 0 ? `+${cell.delta}` : String(cell.delta), bx + badgeW * 0.5, by + badgeH * 0.5 + 1);
      }

      // Live Outwit countered diagonal red strike
      if (isOutwitted) {
        ctx.save();
        ctx.strokeStyle = '#f43f5e';
        ctx.lineWidth = 8;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(x + 14, y + 14);
        ctx.lineTo(x + cellW - 14, y + innerH - 14);
        ctx.moveTo(x + cellW - 14, y + 14);
        ctx.lineTo(x + 14, y + innerH - 14);
        ctx.stroke();
        ctx.restore();
      }
    });
  }

  public renderClick(
    bp: CharacterBlueprint,
    clickIndex: number,
    ko: boolean,
    mods: BaseDialModifiers = {},
  ): THREE.CanvasTexture {
    const key = serializeDialKey(bp, clickIndex, ko, mods);
    const cached = sharedDialTexCache.get(key);
    if (cached) {
      // LRU refresh
      sharedDialTexCache.delete(key);
      sharedDialTexCache.set(key, cached);
      this.texture = cached;
      return cached;
    }

    const canvas = document.createElement('canvas');
    canvas.width = 2048;
    canvas.height = 128;
    const ctx = canvas.getContext('2d')!;
    ctx.setTransform(0.5, 0, 0, 0.5, 0, 0);
    const W = 4096;
    const H = 256;
    const phiToX = (deg: number) => ((deg + 130) / 360) * W;

    // 1. Molded Matte-Black Oreo Collector Base Plastic Surface
    const baseGrad = ctx.createLinearGradient(0, 0, 0, H);
    baseGrad.addColorStop(0, '#141925');
    baseGrad.addColorStop(0.5, '#0b0f18');
    baseGrad.addColorStop(1, '#070a11');
    ctx.fillStyle = baseGrad;
    ctx.fillRect(0, 0, W, H);

    // Subtle upper & lower metallic tabletop rim hairlines around all 360°
    ctx.fillStyle = bp.accentColor;
    ctx.globalAlpha = 0.72;
    ctx.fillRect(0, 14, W, 5);
    ctx.globalAlpha = 1.0;
    ctx.fillStyle = 'rgba(226, 232, 240, 0.35)';
    ctx.fillRect(0, H - 18, W, 3);

    // 2. LEFT FLANK (-130° to -49.5°): Team Ability Medallion + Rarity Tab + Set Crest + Collector #
    {
      // Rear-Left (-126° to -93°): Team Ability Faction Medallion & Traits
      const rlX0 = phiToX(-126);
      const rlX1 = phiToX(-93);
      const medCx = rlX0 + 96;
      const medCy = H * 0.52;
      this.drawFactionMedallion(ctx, bp.faction, medCx, medCy, 74, bp.accentColor);

      const infoX = rlX0 + 188;
      const infoW = rlX1 - infoX - 10;
      ctx.fillStyle = '#94a3b8';
      ctx.font = '800 22px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText('TEAM ABILITY', infoX, 38);

      ctx.fillStyle = '#f8fafc';
      ctx.font = '900 34px "Segoe UI", system-ui, sans-serif';
      ctx.fillText(bp.factionName, infoX, 68, infoW);

      // Combat Archetype Symbol Pills (Flight/Boot + Indomitable/Shield + Giant/Star)
      const pillY = 128;
      const pillH = 70;
      const pillW = 54;
      const symSlots: Array<'SPD' | 'DEF' | 'DMG'> = ['SPD', 'DEF', 'DMG'];
      symSlots.forEach((slot, i) => {
        const px = infoX + i * (pillW + 7);
        if (px + pillW > rlX1 + 6) return;
        ctx.fillStyle = '#141c2c';
        ctx.beginPath();
        ctx.roundRect(px, pillY, pillW, pillH, 10);
        ctx.fill();
        ctx.strokeStyle = 'rgba(148, 163, 184, 0.45)';
        ctx.lineWidth = 2.5;
        ctx.stroke();
        this.drawStatIcon(ctx, slot, px + pillW * 0.5, pillY + pillH * 0.5, 19, '#e2e8f0', bp);
      });

      // Front-Left (-87° to -51.5°): Authentic Rarity Color Tab + Collector # + Set Code
      const flX0 = phiToX(-87);
      const flX1 = phiToX(-51.5);
      const flW = flX1 - flX0;
      const rStyle = RARITY_STYLES[bp.rarity];

      // Rarity Color Foil Banner
      ctx.fillStyle = rStyle.bg;
      ctx.beginPath();
      ctx.roundRect(flX0 + 12, 30, flW - 24, 52, 10);
      ctx.fill();
      ctx.strokeStyle = rStyle.border;
      ctx.lineWidth = 3;
      ctx.stroke();

      ctx.fillStyle = rStyle.fg;
      ctx.font = '900 28px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(rStyle.label, flX0 + flW * 0.5, 57);

      // Set Emblem + Bold Collector Number (#001 .. #012)
      const numRowY = 136;
      // Mini Set Star-Shield Crest
      ctx.save();
      ctx.translate(flX0 + 62, numRowY);
      ctx.scale(0.83, 1.0);
      ctx.fillStyle = '#1e293b';
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(0, -34);
      ctx.lineTo(30, -20);
      ctx.lineTo(26, 12);
      ctx.quadraticCurveTo(0, 36, 0, 38);
      ctx.quadraticCurveTo(0, 36, -26, 12);
      ctx.lineTo(-30, -20);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#facc15';
      ctx.font = '900 22px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('HT', 0, 1);
      ctx.restore();

      ctx.fillStyle = '#ffffff';
      ctx.font = '900 66px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(`#${bp.collectorNumber}`, flX0 + 106, numRowY + 2);

      // Set code + dial length micro-strip
      ctx.fillStyle = '#94a3b8';
      ctx.font = '800 24px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(`${bp.setCode}  •  ${bp.dial.length} CLICKS  •  ${bp.team === 'heroes' ? 'HERO' : 'VILLAIN'}`, flX0 + flW * 0.5, 206);
    }

    // 3. FRONT COMBAT DIAL APERTURE (-46.5° to +46.5°): Framed by 3D Chrome Bezel!
    {
      const fX0 = Math.round(phiToX(-46.5));
      const fX1 = Math.round(phiToX(46.5));
      this.drawCombatDialAperture(ctx, bp, clickIndex, ko, mods, fX0, 18, fX1 - fX0, H - 36);
    }

    // 4. RIGHT FLANK (+49.5° to +130°): Character Nameplate + Point Value + Range & Lightning Bolts
    {
      // Front-Right (+51.5° to +87°): Bold Character Nameplate Banner
      const frX0 = phiToX(51.5);
      const frX1 = phiToX(87);
      const frW = frX1 - frX0;

      // Brushed nameplate housing with hero accent border
      ctx.fillStyle = '#111827';
      ctx.beginPath();
      ctx.roundRect(frX0 + 10, 32, frW - 20, 188, 14);
      ctx.fill();
      ctx.strokeStyle = bp.accentColor;
      ctx.lineWidth = 4;
      ctx.stroke();

      // Top team ribbon
      ctx.fillStyle = bp.accentColor;
      ctx.beginPath();
      ctx.roundRect(frX0 + 14, 36, frW - 28, 30, [10, 10, 0, 0]);
      ctx.fill();
      ctx.fillStyle = '#ffffff';
      ctx.font = '900 19px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(bp.team === 'heroes' ? 'HERO TABLETOP • HERO' : 'HERO TABLETOP • VILLAIN', frX0 + frW * 0.5, 51);

      // Bold Character Name
      ctx.fillStyle = '#ffffff';
      ctx.font = '900 62px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(bp.name.toUpperCase(), frX0 + frW * 0.5, 124, frW - 44);

      // Character Title Subtitle
      ctx.fillStyle = '#cbd5e1';
      ctx.font = '700 24px "Segoe UI", system-ui, sans-serif';
      ctx.fillText(bp.title.toUpperCase(), frX0 + frW * 0.5, 184, frW - 44);

      // Rear-Right (+93° to +126°): Point Value Medallion + Range & Golden Lightning Bolts
      const rrX0 = phiToX(93);
      const rrX1 = phiToX(126);
      const rrW = rrX1 - rrX0;
      const halfW = (rrW - 24) * 0.5;

      // Point Value Pill (Left half of rear-right)
      const ptX = rrX0 + 8;
      ctx.fillStyle = '#111827';
      ctx.beginPath();
      ctx.roundRect(ptX, 34, halfW, 184, 14);
      ctx.fill();
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 4;
      ctx.stroke();

      ctx.fillStyle = '#facc15';
      ctx.font = '900 24px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillText('POINTS', ptX + halfW * 0.5, 48);

      ctx.fillStyle = '#ffffff';
      ctx.font = '900 84px "Segoe UI", system-ui, sans-serif';
      ctx.textBaseline = 'middle';
      ctx.fillText(String(bp.points), ptX + halfW * 0.5, 134);

      ctx.fillStyle = '#94a3b8';
      ctx.font = '800 20px "Segoe UI", system-ui, sans-serif';
      ctx.fillText('FORCE COST', ptX + halfW * 0.5, 196);

      // Range & Golden Lightning Bolt Targets (Right half of rear-right)
      const rngX = ptX + halfW + 10;
      ctx.fillStyle = '#111827';
      ctx.beginPath();
      ctx.roundRect(rngX, 34, halfW, 184, 14);
      ctx.fill();
      ctx.strokeStyle = bp.range > 0 ? '#38bdf8' : '#f97316';
      ctx.lineWidth = 4;
      ctx.stroke();

      ctx.fillStyle = bp.range > 0 ? '#7dd3fc' : '#fdba74';
      ctx.font = '900 24px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillText('RANGE', rngX + halfW * 0.5, 48);

      if (bp.range > 0) {
        ctx.fillStyle = '#ffffff';
        ctx.font = '900 86px "Segoe UI", system-ui, sans-serif';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(bp.range), rngX + halfW * 0.36, 134);
        const bolts = Math.max(1, Math.min(3, bp.targets || 1));
        for (let b = 0; b < bolts; b++) {
          this.drawLightningBolt(ctx, rngX + halfW * 0.72 + b * 22, 132, 66, '#facc15');
        }
        ctx.fillStyle = '#94a3b8';
        ctx.font = '800 20px "Segoe UI", system-ui, sans-serif';
        ctx.fillText(`${bolts} TARGET${bolts > 1 ? 'S' : ''}`, rngX + halfW * 0.5, 196);
      } else {
        ctx.fillStyle = '#ffffff';
        ctx.font = '900 84px "Segoe UI", system-ui, sans-serif';
        ctx.textBaseline = 'middle';
        ctx.fillText('0', rngX + halfW * 0.5, 134);
        ctx.fillStyle = '#fb923c';
        ctx.font = '900 21px "Segoe UI", system-ui, sans-serif';
        ctx.fillText('CLOSE COMBAT', rngX + halfW * 0.5, 196);
      }
    }

    // 5. REAR COMBAT DIAL APERTURE (+133.5° to +226.5°): Compact Name/Pts/Range Header + Full Live Dial!
    {
      const bX0 = Math.round(phiToX(133.5));
      const bX1 = Math.round(phiToX(226.5));
      const bW = bX1 - bX0;

      // Slim collector nameplate strip along the top of the rear window
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(bX0, 18, bW, 42);
      ctx.fillStyle = bp.accentColor;
      ctx.fillRect(bX0, 18, bW, 5);
      ctx.fillStyle = '#f8fafc';
      ctx.font = '900 26px "Segoe UI", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const rngTxt = bp.range > 0 ? `RNG ${bp.range} ⚡` : 'MELEE';
      ctx.fillText(
        `${bp.name.toUpperCase()}   •   #${bp.collectorNumber}   •   ${bp.points} PTS   •   ${rngTxt}`,
        bX0 + bW * 0.5,
        41,
        bW - 24,
      );

      // Full live combat dial right below the rear nameplate strip!
      this.drawCombatDialAperture(ctx, bp, clickIndex, ko, mods, bX0, 60, bW, H - 78);
    }

    // 6. Crisp 180° Front-Arc White Alignment Ticks at -90° and +90°
    for (const arcDeg of [-90, 90]) {
      const ax = Math.round(phiToX(arcDeg));
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(ax - 3, 14, 6, H - 28);
    }

    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = true;
    tex.needsUpdate = true;

    if (sharedDialTexCache.size >= DIAL_CACHE_MAX) {
      const oldestKey = sharedDialTexCache.keys().next().value;
      if (oldestKey !== undefined) {
        sharedDialTexCache.get(oldestKey)?.dispose();
        sharedDialTexCache.delete(oldestKey);
      }
    }
    sharedDialTexCache.set(key, tex);
    this.texture = tex;
    return tex;
  }

  public dispose(): void {
    // Cached dial textures are shared across instances and managed by sharedDialTexCache LRU
  }
}

const battleMatTexCache = new Map<string, THREE.CanvasTexture>();
let cachedWoodTex: THREE.CanvasTexture | null = null;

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
  const cacheKey = `${width}x${height}|${theme}`;
  const cached = battleMatTexCache.get(cacheKey);
  if (cached) return cached;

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
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      ctx.fillText(`${letters[x]}${y + 1}`, x * tilePx + 7, y * tilePx + 6);
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  battleMatTexCache.set(cacheKey, tex);
  return tex;
}

export interface WoodTablePbrMaps {
  albedo: THREE.CanvasTexture;
  bump: THREE.CanvasTexture;
  roughness: THREE.CanvasTexture;
}

let cachedWoodPbr: WoodTablePbrMaps | null = null;

/** High-craftsmanship hand-planed antique walnut plank tabletop PBR texture set (albedo + bump + roughness). */
export function createWoodTablePbrMaps(): WoodTablePbrMaps {
  if (cachedWoodPbr) return cachedWoodPbr;

  const size = 1024;
  const albCanvas = document.createElement('canvas');
  albCanvas.width = size;
  albCanvas.height = size;
  const ctx = albCanvas.getContext('2d')!;

  const bSize = 512;
  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = bSize;
  bumpCanvas.height = bSize;
  const bCtx = bumpCanvas.getContext('2d')!;

  const rghCanvas = document.createElement('canvas');
  rghCanvas.width = bSize;
  rghCanvas.height = bSize;
  const rCtx = rghCanvas.getContext('2d')!;

  // Deterministic PRNG so table wood is richly organic and identical every session
  let seed = 48271;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };

  // Base fill
  ctx.fillStyle = '#311d11';
  ctx.fillRect(0, 0, size, size);
  bCtx.fillStyle = '#888888';
  bCtx.fillRect(0, 0, bSize, bSize);
  rCtx.fillStyle = '#8c8c8c';
  rCtx.fillRect(0, 0, bSize, bSize);

  const plankCount = 8;
  const plankH = size / plankCount;

  // Render 8 distinct hand-planed antique walnut & chestnut boards with staggered butt joints & knots
  for (let p = 0; p < plankCount; p++) {
    const y0 = Math.round(p * plankH);
    const h = Math.round((p + 1) * plankH) - y0;
    const baseR = 58 + Math.floor((rand() - 0.5) * 18);
    const baseG = 35 + Math.floor((rand() - 0.5) * 11);
    const baseB = 20 + Math.floor((rand() - 0.5) * 7);
    const phase = rand() * Math.PI * 2;
    const freq = 0.042 + rand() * 0.024;
    const cathedralX = rand() * size;

    // Smooth plank background gradient
    const pGrad = ctx.createLinearGradient(0, y0, 0, y0 + h);
    pGrad.addColorStop(0, `rgb(${Math.max(18, baseR - 12)}, ${Math.max(10, baseG - 8)}, ${Math.max(6, baseB - 5)})`);
    pGrad.addColorStop(0.14, `rgb(${baseR + 6}, ${baseG + 4}, ${baseB + 2})`);
    pGrad.addColorStop(0.55, `rgb(${baseR}, ${baseG}, ${baseB})`);
    pGrad.addColorStop(0.88, `rgb(${baseR + 4}, ${baseG + 2}, ${baseB + 1})`);
    pGrad.addColorStop(1, `rgb(${Math.max(16, baseR - 14)}, ${Math.max(9, baseG - 9)}, ${Math.max(5, baseB - 6)})`);
    ctx.fillStyle = pGrad;
    ctx.fillRect(0, y0, size, h);

    // Subtle per-plank roughness variation (hand-rubbed beeswax satin sheen)
    const rTone = 112 + Math.floor((rand() - 0.5) * 28);
    rCtx.fillStyle = `rgb(${rTone},${rTone},${rTone})`;
    rCtx.fillRect(0, Math.round(y0 * 0.5), bSize, Math.ceil(h * 0.5));

    // Flowing organic cathedral wood grain ribbons
    for (let g = 0; g < 46; g++) {
      const gy = y0 + 2 + (g / 46) * (h - 4);
      const dark = rand() < 0.62;
      const alpha = dark ? 0.10 + rand() * 0.16 : 0.05 + rand() * 0.09;
      ctx.strokeStyle = dark
        ? `rgba(18, 9, 4, ${alpha.toFixed(3)})`
        : `rgba(126, 82, 46, ${alpha.toFixed(3)})`;
      ctx.lineWidth = 0.8 + rand() * 2.1;
      ctx.beginPath();
      const amp = 1.6 + rand() * 4.5;
      const waveOff = rand() * Math.PI * 2;
      for (let x = 0; x <= size; x += 24) {
        const distK = Math.abs(x - cathedralX);
        const swell = Math.exp(-(distK * distK) / (150 * 150)) * (gy - (y0 + h * 0.5)) * 0.16;
        const wy = gy + Math.sin(x * freq * 0.16 + phase + waveOff) * amp + swell;
        if (x === 0) ctx.moveTo(x, wy);
        else ctx.lineTo(x, wy);
      }
      ctx.stroke();

      // Mirror fine wood grain grooves into bump & roughness maps
      if (g % 2 === 0) {
        bCtx.strokeStyle = dark ? 'rgba(65,65,65,0.22)' : 'rgba(185,185,185,0.16)';
        bCtx.lineWidth = 1;
        bCtx.beginPath();
        bCtx.moveTo(0, gy * 0.5);
        bCtx.lineTo(bSize, (gy + Math.sin(waveOff) * 2) * 0.5);
        bCtx.stroke();
      }
    }

    // Fine wood pores & micro-scratches
    for (let s = 0; s < 90; s++) {
      const sx = rand() * size;
      const sy = y0 + 2 + rand() * (h - 4);
      const sl = 18 + rand() * 68;
      ctx.fillStyle = rand() < 0.7 ? 'rgba(14, 7, 3, 0.24)' : 'rgba(142, 96, 56, 0.12)';
      ctx.fillRect(sx, sy, sl, 1 + rand() * 1.1);
    }

    // Realistic organic wood knot on half the planks
    if (rand() < 0.55) {
      const kx = 90 + rand() * (size - 180);
      const ky = y0 + h * (0.28 + rand() * 0.44);
      const krx = 16 + rand() * 14;
      const kry = 6 + rand() * 5;
      for (let ring = 4; ring >= 1; ring--) {
        ctx.fillStyle = ring === 1 ? 'rgba(16, 8, 4, 0.75)' : `rgba(28, 15, 8, ${(0.18 + (4 - ring) * 0.08).toFixed(2)})`;
        ctx.beginPath();
        ctx.ellipse(kx, ky, krx * (ring / 4), kry * (ring / 4), 0, 0, Math.PI * 2);
        ctx.fill();
      }
      bCtx.fillStyle = 'rgba(42,42,42,0.45)';
      bCtx.beginPath();
      bCtx.ellipse(kx * 0.5, ky * 0.5, krx * 0.35, kry * 0.35, 0, 0, Math.PI * 2);
      bCtx.fill();
    }

    // Staggered vertical plank butt-joint + tiny antique brass/ebony peg dowels
    const jointX = Math.round(((p * 337 + 160) % (size - 160)) + 80);
    ctx.fillStyle = 'rgba(11, 5, 2, 0.72)';
    ctx.fillRect(jointX, y0, 2.5, h);
    ctx.fillStyle = 'rgba(128, 86, 50, 0.22)';
    ctx.fillRect(jointX + 2.5, y0, 2, h);
    bCtx.fillStyle = '#202020';
    bCtx.fillRect(jointX * 0.5, y0 * 0.5, 2, h * 0.5);
    rCtx.fillStyle = '#e0e0e0';
    rCtx.fillRect(jointX * 0.5, y0 * 0.5, 2, h * 0.5);

    // Subtle wooden peg dowels beside butt joint
    for (const dxPeg of [-11, 12]) {
      for (const dyFrac of [0.28, 0.72]) {
        ctx.fillStyle = 'rgba(20, 10, 5, 0.75)';
        ctx.beginPath();
        ctx.arc(jointX + dxPeg, y0 + h * dyFrac, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Crisp horizontal bevel seam between planks
    ctx.fillStyle = 'rgba(10, 5, 2, 0.85)';
    ctx.fillRect(0, y0, size, 3);
    ctx.fillStyle = 'rgba(138, 92, 54, 0.22)';
    ctx.fillRect(0, y0 + 3, size, 2);
    bCtx.fillStyle = '#141414';
    bCtx.fillRect(0, Math.round(y0 * 0.5), bSize, 2);
    bCtx.fillStyle = '#c8c8c8';
    bCtx.fillRect(0, Math.round(y0 * 0.5) + 2, bSize, 1);
    rCtx.fillStyle = '#ececec';
    rCtx.fillRect(0, Math.round(y0 * 0.5), bSize, 2);
  }

  const setupTex = (canvas: HTMLCanvasElement, isSrgb: boolean) => {
    const t = new THREE.CanvasTexture(canvas);
    if (isSrgb) t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = THREE.RepeatWrapping;
    t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(3, 2.5);
    t.anisotropy = 8;
    t.needsUpdate = true;
    return t;
  };

  cachedWoodPbr = {
    albedo: setupTex(albCanvas, true),
    bump: setupTex(bumpCanvas, false),
    roughness: setupTex(rghCanvas, false),
  };
  cachedWoodTex = cachedWoodPbr.albedo;
  return cachedWoodPbr;
}

/** Procedural rich walnut tabletop wood texture surrounding the Hero-Tabletop battle mat. */
export function createWoodTableTexture(): THREE.CanvasTexture {
  return createWoodTablePbrMaps().albedo;
}
