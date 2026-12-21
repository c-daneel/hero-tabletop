import type { AttackStyle } from '../game/types';

/**
 * Procedural Tabletop & Living Miniature Audio Engine (Web Audio API)
 * Synthesizes authentic Hero-Tabletop plastic dial *CLACK*s, resin footsteps,
 * acrylic token drops, 2d6 dice rolls, superhero blasts, thunderbolts, and shattering statue KOs.
 */

class TabletopSoundEngine {
  private ctx: AudioContext | null = null;
  public muted = false;

  private ensureContext(): AudioContext | null {
    if (this.muted) return null;
    if (!this.ctx && typeof window !== 'undefined') {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (AudioCtx) {
        this.ctx = new AudioCtx();
      }
    }
    if (this.ctx && this.ctx.state === 'suspended') {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  private createNoiseBuffer(ctx: AudioContext, duration: number): AudioBuffer {
    const length = Math.floor(ctx.sampleRate * duration);
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < length; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    return buffer;
  }

  /** Iconic physical Hero-Tabletop plastic dial *CLACK* */
  public playDialClick(isKo = false): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    // 1. Sharp plastic ratchet tooth snap
    const noise = ctx.createBufferSource();
    noise.buffer = this.createNoiseBuffer(ctx, 0.045);
    const bp = ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.setValueAtTime(isKo ? 1650 : 2550, now);
    bp.Q.setValueAtTime(4.5, now);

    const nGain = ctx.createGain();
    nGain.gain.setValueAtTime(0.42, now);
    nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.036);

    noise.connect(bp).connect(nGain).connect(ctx.destination);
    noise.start(now);

    // 2. Hollow ABS plastic base casing resonance
    const osc = ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(isKo ? 420 : 690, now);
    osc.frequency.exponentialRampToValueAtTime(isKo ? 140 : 220, now + 0.045);

    const oGain = ctx.createGain();
    oGain.gain.setValueAtTime(0.28, now);
    oGain.gain.exponentialRampToValueAtTime(0.001, now + 0.05);

    osc.connect(oGain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.055);
  }

  /** Crisp miniature boot tap on tabletop board */
  public playFootstep(heavy = false): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    const osc = ctx.createOscillator();
    osc.type = 'sine';
    const baseFreq = heavy ? 155 : 240 + Math.random() * 55;
    osc.frequency.setValueAtTime(baseFreq, now);
    osc.frequency.exponentialRampToValueAtTime(55, now + 0.065);

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(heavy ? 0.24 : 0.13, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.075);

    osc.connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.08);
  }

  /** Tactile acrylic action token dropping onto clix base */
  public playTokenDrop(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    [0, 0.055].forEach((offset, idx) => {
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(idx === 0 ? 1480 : 1920, now + offset);
      osc.frequency.exponentialRampToValueAtTime(idx === 0 ? 920 : 1280, now + offset + 0.04);

      const gain = ctx.createGain();
      gain.gain.setValueAtTime(idx === 0 ? 0.16 : 0.09, now + offset);
      gain.gain.exponentialRampToValueAtTime(0.001, now + offset + 0.045);

      osc.connect(gain).connect(ctx.destination);
      osc.start(now + offset);
      osc.stop(now + offset + 0.05);
    });
  }

  /** Clearing action tokens pop */
  public playTokenClear(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(520, now);
    osc.frequency.exponentialRampToValueAtTime(1040, now + 0.12);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.14, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
    osc.connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.15);
  }

  /** Rolling 2d6 plastic dice across wood tabletop */
  public playDiceRoll(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const taps = [0, 0.055, 0.11, 0.175, 0.25];
    taps.forEach((t, i) => {
      const noise = ctx.createBufferSource();
      noise.buffer = this.createNoiseBuffer(ctx, 0.025);
      const bp = ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.setValueAtTime(1600 + i * 240 + Math.random() * 400, now + t);
      bp.Q.setValueAtTime(3.2, now + t);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.18 * (1 - i * 0.14), now + t);
      g.gain.exponentialRampToValueAtTime(0.001, now + t + 0.024);
      noise.connect(bp).connect(g).connect(ctx.destination);
      noise.start(now + t);
    });
  }

  /** Heavy Wizard's Chess melee crunch + impact thud */
  public playMeleeImpact(heavy = false): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    const osc = ctx.createOscillator();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(heavy ? 135 : 190, now);
    osc.frequency.exponentialRampToValueAtTime(34, now + (heavy ? 0.24 : 0.16));

    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(650, now);

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(heavy ? 0.38 : 0.28, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + (heavy ? 0.26 : 0.18));

    osc.connect(lp).connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.28);

    // Impact crack transient
    const noise = ctx.createBufferSource();
    noise.buffer = this.createNoiseBuffer(ctx, 0.09);
    const hp = ctx.createBiquadFilter();
    hp.type = 'bandpass';
    hp.frequency.setValueAtTime(1200, now);
    const nGain = ctx.createGain();
    nGain.gain.setValueAtTime(0.32, now);
    nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.085);
    noise.connect(hp).connect(nGain).connect(ctx.destination);
    noise.start(now);
  }

  /** Character-specific superhero ranged / signature blast SFX */
  public playEnergyBlast(style: AttackStyle): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    if (style === 'web_strike') {
      // Iconic *THWIP!* pressurized web-shooter snap!
      const noise = ctx.createBufferSource();
      noise.buffer = this.createNoiseBuffer(ctx, 0.14);
      const hp = ctx.createBiquadFilter();
      hp.type = 'bandpass';
      hp.frequency.setValueAtTime(2400, now);
      hp.frequency.exponentialRampToValueAtTime(5200, now + 0.08);
      hp.Q.setValueAtTime(3.2, now);
      const nGain = ctx.createGain();
      nGain.gain.setValueAtTime(0.28, now);
      nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.13);
      noise.connect(hp).connect(nGain).connect(ctx.destination);
      noise.start(now);

      const osc = ctx.createOscillator();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(1450, now);
      osc.frequency.exponentialRampToValueAtTime(420, now + 0.11);
      const oGain = ctx.createGain();
      oGain.gain.setValueAtTime(0.16, now);
      oGain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
      osc.connect(oGain).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.13);
      return;
    }

    if (style === 'repulsor_beam') {
      // Iconic Iron Man repulsor charge whine -> twin cyan-gold plasma blast!
      const whine = ctx.createOscillator();
      whine.type = 'sine';
      whine.frequency.setValueAtTime(620, now);
      whine.frequency.exponentialRampToValueAtTime(2200, now + 0.09);
      whine.frequency.exponentialRampToValueAtTime(340, now + 0.28);
      const wGain = ctx.createGain();
      wGain.gain.setValueAtTime(0.16, now);
      wGain.gain.exponentialRampToValueAtTime(0.001, now + 0.29);
      whine.connect(wGain).connect(ctx.destination);
      whine.start(now);
      whine.stop(now + 0.30);

      const beam = ctx.createOscillator();
      beam.type = 'sawtooth';
      beam.frequency.setValueAtTime(1120, now + 0.05);
      beam.frequency.exponentialRampToValueAtTime(210, now + 0.28);
      const lp = ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.setValueAtTime(2800, now + 0.05);
      const bGain = ctx.createGain();
      bGain.gain.setValueAtTime(0.18, now + 0.05);
      bGain.gain.exponentialRampToValueAtTime(0.001, now + 0.30);
      beam.connect(lp).connect(bGain).connect(ctx.destination);
      beam.start(now + 0.05);
      beam.stop(now + 0.31);
      return;
    }

    if (
      style === 'mjolnir_lightning' ||
      style === 'gamma_smash' ||
      style === 'lightning_tempest' ||
      style === 'vine_smash' ||
      style === 'juggernaut_charge' ||
      style === 'clobberin_slam' ||
      style === 'sand_hammer'
    ) {
      this.playThunderStrike();
      return;
    }

    if (
      style === 'shield_ricochet' ||
      style === 'adamantium_claws' ||
      style === 'vibranium_claws' ||
      style === 'katana_barrage' ||
      style === 'bamf_slash' ||
      style === 'beast_pounce' ||
      style === 'dragonfang_slash' ||
      style === 'sonic_blitz'
    ) {
      // Metallic Vibranium / Adamantium / Katana *SNIKT!* high harmonic chime
      const freqs =
        style === 'shield_ricochet' || style === 'vibranium_claws'
          ? [880, 1320, 2180]
          : [2200, 3450, 4800];
      freqs.forEach((f, idx) => {
        const osc = ctx.createOscillator();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(f, now + idx * 0.015);
        osc.frequency.exponentialRampToValueAtTime(f * 0.72, now + 0.24);
        const g = ctx.createGain();
        g.gain.setValueAtTime(0.14 / (idx + 1), now + idx * 0.015);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.26);
        osc.connect(g).connect(ctx.destination);
        osc.start(now + idx * 0.015);
        osc.stop(now + 0.28);
      });
      return;
    }

    if (
      style === 'pumpkin_bomb' ||
      style === 'heavy_cannon' ||
      style === 'war_machine_barrage' ||
      style === 'kinetic_cards' ||
      style === 'phoenix_fire'
    ) {
      // Whistle / kinetic charge + fiery plasma detonation
      const osc = ctx.createOscillator();
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(style === 'kinetic_cards' ? 1180 : 780, now);
      osc.frequency.exponentialRampToValueAtTime(62, now + 0.34);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.24, now);
      g.gain.exponentialRampToValueAtTime(0.001, now + 0.36);
      osc.connect(g).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.38);
      return;
    }

    if (
      style === 'infinity_beam' ||
      style === 'cosmic_surf' ||
      style === 'photon_blast' ||
      style === 'solar_beam' ||
      style === 'optic_blast' ||
      style === 'celestial_judgment' ||
      style === 'power_cosmic' ||
      style === 'planetary_wrath' ||
      style === 'empath_strike'
    ) {
      // Cosmic / optic / solar harmonic chord + sub-bass surge
      const chord = style === 'optic_blast' ? [180, 360, 720, 1080] : [110, 220, 330, 554, 880];
      chord.forEach((f) => {
        const osc = ctx.createOscillator();
        osc.type = f < 240 ? 'sawtooth' : 'sine';
        osc.frequency.setValueAtTime(f, now);
        osc.frequency.exponentialRampToValueAtTime(f * 1.12, now + 0.36);
        const g = ctx.createGain();
        g.gain.setValueAtTime(0.09, now);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.38);
        osc.connect(g).connect(ctx.destination);
        osc.start(now);
        osc.stop(now + 0.40);
      });
      return;
    }

    if (style === 'magnetic_storm' || style === 'psychic_wave' || style === 'hex_chaos') {
      // Deep electromagnetic / psychic / hex warble + harmonic pulse
      const osc = ctx.createOscillator();
      osc.type = style === 'psychic_wave' ? 'sine' : 'sawtooth';
      osc.frequency.setValueAtTime(style === 'psychic_wave' ? 540 : 260, now);
      osc.frequency.exponentialRampToValueAtTime(style === 'psychic_wave' ? 280 : 92, now + 0.30);
      const lfo = ctx.createOscillator();
      lfo.frequency.setValueAtTime(28, now);
      const lfoGain = ctx.createGain();
      lfoGain.gain.setValueAtTime(48, now);
      lfo.connect(lfoGain).connect(osc.frequency);

      const bp = ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.setValueAtTime(840, now);
      bp.Q.setValueAtTime(2.6, now);

      const gain = ctx.createGain();
      gain.gain.setValueAtTime(0.24, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.32);

      osc.connect(bp).connect(gain).connect(ctx.destination);
      lfo.start(now);
      osc.start(now);
      lfo.stop(now + 0.33);
      osc.stop(now + 0.33);
      return;
    }

    if (style === 'symbiote_slash' || style === 'tentacle_crush') {
      // Savage rapid claw rip + guttural symbiote sweep
      const noise = ctx.createBufferSource();
      noise.buffer = this.createNoiseBuffer(ctx, 0.20);
      const bp = ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.setValueAtTime(1750, now);
      bp.frequency.exponentialRampToValueAtTime(620, now + 0.18);
      bp.Q.setValueAtTime(1.8, now);
      const nGain = ctx.createGain();
      nGain.gain.setValueAtTime(0.28, now);
      nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.20);
      noise.connect(bp).connect(nGain).connect(ctx.destination);
      noise.start(now);

      const osc = ctx.createOscillator();
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(340, now);
      osc.frequency.exponentialRampToValueAtTime(68, now + 0.22);
      const gain = ctx.createGain();
      gain.gain.setValueAtTime(0.22, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.24);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.25);
      return;
    }

    // Default / Doctor Doom 'mystic_bolt': crackling emerald-gold eldritch lightning arc
    const osc = ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(760, now);
    osc.frequency.exponentialRampToValueAtTime(210, now + 0.26);
    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(2500, now);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.21, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
    osc.connect(filter).connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.29);

    const noise = ctx.createBufferSource();
    noise.buffer = this.createNoiseBuffer(ctx, 0.24);
    const bp = ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.setValueAtTime(2200, now);
    const nGain = ctx.createGain();
    nGain.gain.setValueAtTime(0.18, now);
    nGain.gain.exponentialRampToValueAtTime(0.001, now + 0.24);
    noise.connect(bp).connect(nGain).connect(ctx.destination);
    noise.start(now);
  }

  /** Booming sky-to-ground Asgardian thunderbolt strike for Thor! */
  public playThunderStrike(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    // Electric bolt crack
    const crack = ctx.createBufferSource();
    crack.buffer = this.createNoiseBuffer(ctx, 0.22);
    const hp = ctx.createBiquadFilter();
    hp.type = 'bandpass';
    hp.frequency.setValueAtTime(3200, now);
    hp.frequency.exponentialRampToValueAtTime(550, now + 0.22);
    const cGain = ctx.createGain();
    cGain.gain.setValueAtTime(0.36, now);
    cGain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
    crack.connect(hp).connect(cGain).connect(ctx.destination);
    crack.start(now);

    // Deep thunderclap boom
    const boom = ctx.createOscillator();
    boom.type = 'sawtooth';
    boom.frequency.setValueAtTime(140, now);
    boom.frequency.exponentialRampToValueAtTime(32, now + 0.42);
    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(360, now);
    const bGain = ctx.createGain();
    bGain.gain.setValueAtTime(0.34, now);
    bGain.gain.exponentialRampToValueAtTime(0.001, now + 0.45);
    boom.connect(lp).connect(bGain).connect(ctx.destination);
    boom.start(now);
    boom.stop(now + 0.46);
  }

  /** Smooth repulsor/magnetic flight glide whoosh for Iron Man & Magneto */
  public playFlightWhoosh(metallic = false): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    const noise = ctx.createBufferSource();
    noise.buffer = this.createNoiseBuffer(ctx, 0.34);
    const bp = ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.setValueAtTime(metallic ? 680 : 1200, now);
    bp.frequency.exponentialRampToValueAtTime(metallic ? 340 : 540, now + 0.32);
    bp.Q.setValueAtTime(2.4, now);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.14, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.34);
    noise.connect(bp).connect(gain).connect(ctx.destination);
    noise.start(now);
  }

  /** Spectral phasing teleport shimmer */
  public playTeleport(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    [440, 660, 990].forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, now + idx * 0.03);
      osc.frequency.exponentialRampToValueAtTime(freq * 1.55, now + 0.26);
      const gain = ctx.createGain();
      gain.gain.setValueAtTime(0.09, now + idx * 0.03);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now + idx * 0.03);
      osc.stop(now + 0.30);
    });
  }

  /** Dramatic Wizard's Chess shattering resin miniature KO! */
  public playShatterKO(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;

    // 1. Deep shattering impact boom
    const sub = ctx.createOscillator();
    sub.type = 'sine';
    sub.frequency.setValueAtTime(110, now);
    sub.frequency.exponentialRampToValueAtTime(28, now + 0.48);
    const subGain = ctx.createGain();
    subGain.gain.setValueAtTime(0.42, now);
    subGain.gain.exponentialRampToValueAtTime(0.001, now + 0.52);
    sub.connect(subGain).connect(ctx.destination);
    sub.start(now);
    sub.stop(now + 0.55);

    // 2. Cracking burst + cascading ceramic/resin tabletop debris clatter!
    const shardTimes = [0, 0.02, 0.055, 0.11, 0.17, 0.24, 0.32, 0.41];
    shardTimes.forEach((t, idx) => {
      const noise = ctx.createBufferSource();
      noise.buffer = this.createNoiseBuffer(ctx, 0.05);
      const bp = ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.setValueAtTime(1400 + (idx % 4) * 750 + Math.random() * 450, now + t);
      bp.Q.setValueAtTime(5.0, now + t);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.28 * Math.pow(0.84, idx), now + t);
      g.gain.exponentialRampToValueAtTime(0.001, now + t + 0.048);
      noise.connect(bp).connect(g).connect(ctx.destination);
      noise.start(now + t);
    });
  }

  public playPowerCue(isDebuff = false): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(isDebuff ? 520 : 420, now);
    osc.frequency.exponentialRampToValueAtTime(isDebuff ? 240 : 780, now + 0.22);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.15, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
    osc.connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.26);
  }

  public playUiSelect(): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(720, now);
    osc.frequency.exponentialRampToValueAtTime(960, now + 0.04);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.08, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.045);
    osc.connect(gain).connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.05);
  }
}

export const sound = new TabletopSoundEngine();
