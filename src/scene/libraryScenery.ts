import * as THREE from 'three';

/**
 * HERO-TABLETOP — Cozy Candlelit Library Study Scenery
 *
 * Wraps the antique walnut gaming table inside a warm, dimly lit dark-academia
 * library study inspired by wizarding bookshops & antique candlelit reading rooms:
 *   - Carved walnut table apron, turned antique mahogany legs & H-stretcher rails
 *   - Tabletop props dynamically positioned outside any board size (8x6 .. 24x16):
 *       * Flickering antique-brass candlesticks & dripping ivory pillar candles
 *       * Vintage leather-bound book stacks, open illustrated folio & brass inkwell/quill
 *       * Warm glowing brass & amber/emerald-glass study lamp
 *       * Lush potted trailing tabletop fern & stoneware coffee mug on brass coaster
 *   - 360-degree dimly-lit library enclosure:
 *       * Aged wide-plank hardwood floor + ornate woven crimson-gold Persian rug
 *       * 2 carved tufted dark-espresso leather wingback library armchairs
 *       * Floor-to-ceiling backlit mahogany bookshelves packed with antique books
 *       * Center North arched book-and-ivy doorway opening into a warm reading alcove
 *       * Upper wooden mezzanine gallery railing, rolling wooden library ladder & floor book piles
 *       * Tall leaded-glass twilight arched library window with trailing green vines
 *       * Overhead wrought-iron ring chandelier & hanging warm Edison filament pendant bulbs
 *       * Gently flickering warm candlelight point lights
 */

interface SharedLibraryTextures {
  bookshelfAlbedo: THREE.CanvasTexture;
  floorAlbedo: THREE.CanvasTexture;
  rugAlbedo: THREE.CanvasTexture;
  windowAlbedo: THREE.CanvasTexture;
  windowEmissive: THREE.CanvasTexture;
  alcoveAlbedo: THREE.CanvasTexture;
  openBookAlbedo: THREE.CanvasTexture;
  coffeeAlbedo: THREE.CanvasTexture;
  leafAlbedo: THREE.CanvasTexture;
  tuftedLeatherAlbedo: THREE.CanvasTexture;
  tuftedLeatherBump: THREE.CanvasTexture;
  glowSprite: THREE.CanvasTexture;
}

let cachedLibTex: SharedLibraryTextures | null = null;

function makePrng(seedInit: number): () => number {
  let s = seedInit;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function getSharedLibraryTextures(): SharedLibraryTextures {
  if (cachedLibTex) return cachedLibTex;

  // -------------------------------------------------------------------------
  // 1. 1024x1024 Authentic Antique Mahogany Bookshelf Texture (Pure Books — No Shelf Lights!)
  // -------------------------------------------------------------------------
  const bsSize = 1024;
  const bsCanvas = document.createElement('canvas');
  bsCanvas.width = bsSize;
  bsCanvas.height = bsSize;
  const bctx = bsCanvas.getContext('2d')!;

  const rand = makePrng(71933);
  bctx.fillStyle = '#140c07';
  bctx.fillRect(0, 0, bsSize, bsSize);

  const spinePalette = [
    '#6d2321', '#882c25', '#551d1c', // deep oxblood / crimson leather
    '#254731', '#31593d', '#1d3829', // forest hunter green
    '#243652', '#2d4468', '#1e2a40', // midnight navy
    '#7c522a', '#996633', '#623e21', // warm tan / sienna leather
    '#9e7839', '#b58d45', '#82602c', // antique ochre / gilt ochre
    '#3d2e26', '#2e221d', '#4c3a30', // aged espresso & dark calfskin
    '#aa936f', '#8d795a',            // parchment vellum
  ];

  const shelfRows = 4;
  const rowH = bsSize / shelfRows;
  const bayCols = 2;
  const bayW = bsSize / bayCols;

  for (let r = 0; r < shelfRows; r++) {
    const yTop = Math.round(r * rowH);
    const yBot = Math.round((r + 1) * rowH);
    const shelfThick = 24;
    const innerTop = yTop + 8;
    const innerBot = yBot - shelfThick;
    const innerH = innerBot - innerTop;

    // Dark recessed mahogany back panel + architecturally scaled antique leather volumes (~8-10 per bay)
    for (let c = 0; c < bayCols; c++) {
      const bx0 = Math.round(c * bayW) + 16;
      const bx1 = Math.round((c + 1) * bayW) - 16;
      const bGrad = bctx.createLinearGradient(0, innerTop, 0, innerBot);
      bGrad.addColorStop(0, '#120a06');
      bGrad.addColorStop(0.45, '#1d110a');
      bGrad.addColorStop(1, '#140b06');
      bctx.fillStyle = bGrad;
      bctx.fillRect(bx0, innerTop, bx1 - bx0, innerH);

      // Stock each bay with ~8-10 substantial hardcover volumes (+ occasional neat 3-book horizontal stack)
      let x = bx0 + 8;
      while (x < bx1 - 36) {
        if (rand() < 0.08 && x < bx1 - 134) {
          const stackW = 104 + rand() * 28;
          let sy = innerBot;
          const cnt = 2 + Math.floor(rand() * 2);
          for (let k = 0; k < cnt; k++) {
            const bh = 26 + rand() * 11;
            sy -= bh;
            bctx.fillStyle = spinePalette[Math.floor(rand() * spinePalette.length)];
            bctx.fillRect(x, sy, stackW, bh - 2);
            bctx.fillStyle = 'rgba(218, 178, 96, 0.52)';
            bctx.fillRect(x + 8, sy + bh * 0.45, stackW - 16, 2.5);
            bctx.fillStyle = 'rgba(8, 4, 2, 0.65)';
            bctx.fillRect(x, sy + bh - 2, stackW, 2);
          }
          x += stackW + 10;
          continue;
        }

        const bw = Math.round(34 + rand() * 30);
        const bh = Math.round(innerH * (0.68 + rand() * 0.24));
        if (x + bw > bx1 - 6) break;
        const by = innerBot - bh;
        const col = spinePalette[Math.floor(rand() * spinePalette.length)];

        // Rounded cylindrical leather spine shading
        const sGrad = bctx.createLinearGradient(x, 0, x + bw, 0);
        sGrad.addColorStop(0, 'rgba(0,0,0,0.48)');
        sGrad.addColorStop(0.24, col);
        sGrad.addColorStop(0.68, col);
        sGrad.addColorStop(1, 'rgba(0,0,0,0.56)');
        bctx.fillStyle = col;
        bctx.fillRect(x, by, bw, bh);
        bctx.fillStyle = sGrad;
        bctx.fillRect(x, by, bw, bh);

        // Embossed gold spine bands, raised leather hubs & gilt title label
        if (rand() < 0.78) {
          bctx.fillStyle = 'rgba(222, 180, 92, 0.56)';
          bctx.fillRect(x + 3, by + Math.round(bh * 0.12), bw - 6, 3.5);
          bctx.fillRect(x + 3, by + Math.round(bh * 0.20), bw - 6, 2.5);
          bctx.fillRect(x + 3, by + Math.round(bh * 0.78), bw - 6, 3.5);
          bctx.fillRect(x + 3, by + Math.round(bh * 0.85), bw - 6, 2.5);
          if (bw >= 42 && rand() < 0.60) {
            bctx.fillStyle = 'rgba(205, 165, 88, 0.30)';
            bctx.fillRect(x + 6, by + Math.round(bh * 0.28), bw - 12, Math.round(bh * 0.22));
            bctx.strokeStyle = 'rgba(225, 186, 98, 0.45)';
            bctx.lineWidth = 1.5;
            bctx.strokeRect(x + 6, by + Math.round(bh * 0.28), bw - 12, Math.round(bh * 0.22));
          }
        }
        // Crisp dark shadow seam between adjacent books
        bctx.fillStyle = 'rgba(8, 4, 2, 0.78)';
        bctx.fillRect(x + bw - 3, by, 3, bh);
        x += bw + (rand() < 0.16 ? 5 : 2);
      }

      // Natural dark overhang ambient-occlusion shadow cast by the shelf above
      const aoGrad = bctx.createLinearGradient(0, innerTop, 0, innerTop + 48);
      aoGrad.addColorStop(0, 'rgba(5, 2, 1, 0.80)');
      aoGrad.addColorStop(1, 'rgba(5, 2, 1, 0)');
      bctx.fillStyle = aoGrad;
      bctx.fillRect(bx0, innerTop, bx1 - bx0, 48);
    }

    // Thick carved dark-mahogany horizontal shelf plank
    const shGrad = bctx.createLinearGradient(0, innerBot, 0, yBot);
    shGrad.addColorStop(0, '#623c23');
    shGrad.addColorStop(0.26, '#432716');
    shGrad.addColorStop(1, '#1e1008');
    bctx.fillStyle = shGrad;
    bctx.fillRect(0, innerBot, bsSize, shelfThick);
  }

  // Heavy vertical mahogany bookcase stiles framing the 2 wide bays
  for (let c = 0; c <= bayCols; c++) {
    const px = Math.round(c * bayW);
    const pGrad = bctx.createLinearGradient(px - 17, 0, px + 17, 0);
    pGrad.addColorStop(0, '#201109');
    pGrad.addColorStop(0.5, '#58351e');
    pGrad.addColorStop(1, '#1b0e07');
    bctx.fillStyle = pGrad;
    bctx.fillRect(px - 17, 0, 34, bsSize);
  }

  const bookshelfAlbedo = new THREE.CanvasTexture(bsCanvas);
  bookshelfAlbedo.colorSpace = THREE.SRGBColorSpace;
  bookshelfAlbedo.wrapS = THREE.RepeatWrapping;
  bookshelfAlbedo.wrapT = THREE.RepeatWrapping;
  bookshelfAlbedo.anisotropy = 8;

  // -------------------------------------------------------------------------
  // 2. 512x512 Aged Wide-Plank Library Hardwood Floor
  // -------------------------------------------------------------------------
  const flCanvas = document.createElement('canvas');
  flCanvas.width = 512;
  flCanvas.height = 512;
  const fctx = flCanvas.getContext('2d')!;
  const randF = makePrng(99103);
  fctx.fillStyle = '#2c190e';
  fctx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 8; i++) {
    const y0 = i * 64;
    const tone = 46 + Math.floor((randF() - 0.5) * 18);
    fctx.fillStyle = `rgb(${tone + 18}, ${tone}, ${Math.max(10, tone - 14)})`;
    fctx.fillRect(0, y0, 512, 62);
    for (let g = 0; g < 18; g++) {
      fctx.fillStyle = randF() < 0.65 ? 'rgba(14, 7, 3, 0.22)' : 'rgba(130, 86, 46, 0.14)';
      fctx.fillRect(0, y0 + randF() * 60, 512, 1.5);
    }
    const jx = Math.round(((i * 193 + 90) % 400) + 56);
    fctx.fillStyle = 'rgba(10, 5, 2, 0.82)';
    fctx.fillRect(jx, y0, 2, 64);
    fctx.fillRect(0, y0, 512, 2.5);
  }
  const floorAlbedo = new THREE.CanvasTexture(flCanvas);
  floorAlbedo.colorSpace = THREE.SRGBColorSpace;
  floorAlbedo.wrapS = THREE.RepeatWrapping;
  floorAlbedo.wrapT = THREE.RepeatWrapping;
  floorAlbedo.repeat.set(7, 7);
  floorAlbedo.anisotropy = 8;

  // -------------------------------------------------------------------------
  // 3. 512x512 Ornate Woven Burgundy-Gold Persian Library Rug
  // -------------------------------------------------------------------------
  const rgCanvas = document.createElement('canvas');
  rgCanvas.width = 512;
  rgCanvas.height = 512;
  const rctx = rgCanvas.getContext('2d')!;
  // Outer antique cream fringe border
  rctx.fillStyle = '#bda57c';
  rctx.fillRect(0, 0, 512, 512);
  // Deep navy-gold outer frame
  rctx.fillStyle = '#192234';
  rctx.fillRect(10, 10, 492, 492);
  rctx.strokeStyle = '#c89b44';
  rctx.lineWidth = 5;
  rctx.strokeRect(20, 20, 472, 472);
  // Ornate burgundy border band with golden diamonds
  rctx.fillStyle = '#5c181a';
  rctx.fillRect(32, 32, 448, 448);
  rctx.fillStyle = '#cfa048';
  for (let i = 44; i <= 468; i += 24) {
    for (const edge of [46, 466]) {
      rctx.beginPath();
      rctx.moveTo(i, edge - 6);
      rctx.lineTo(i + 6, edge);
      rctx.lineTo(i, edge + 6);
      rctx.lineTo(i - 6, edge);
      rctx.closePath();
      rctx.fill();
      rctx.beginPath();
      rctx.moveTo(edge, i - 6);
      rctx.lineTo(edge + 6, i);
      rctx.lineTo(edge, i + 6);
      rctx.lineTo(edge - 6, i);
      rctx.closePath();
      rctx.fill();
    }
  }
  // Inner antique crimson carpet field
  rctx.strokeStyle = '#d4aa54';
  rctx.lineWidth = 4;
  rctx.strokeRect(62, 62, 388, 388);
  rctx.fillStyle = '#6c1e1d';
  rctx.fillRect(68, 68, 376, 376);
  // Indigo corner spandrels
  rctx.fillStyle = '#1b263b';
  for (const [cx, cy] of [[68, 68], [444, 68], [68, 444], [444, 444]]) {
    rctx.beginPath();
    rctx.arc(cx, cy, 62, 0, Math.PI * 2);
    rctx.fill();
  }
  // Clip cleanly inside inner field and draw grand central Persian medallion
  rctx.strokeStyle = '#d4a64c';
  rctx.lineWidth = 3;
  rctx.strokeRect(68, 68, 376, 376);
  rctx.fillStyle = '#1c263a';
  rctx.beginPath();
  rctx.moveTo(256, 128);
  rctx.lineTo(352, 256);
  rctx.lineTo(256, 384);
  rctx.lineTo(160, 256);
  rctx.closePath();
  rctx.fill();
  rctx.stroke();
  rctx.fillStyle = '#c8973f';
  rctx.beginPath();
  rctx.arc(256, 256, 48, 0, Math.PI * 2);
  rctx.fill();
  rctx.fillStyle = '#73211e';
  rctx.beginPath();
  rctx.arc(256, 256, 26, 0, Math.PI * 2);
  rctx.fill();
  // Subtle woven fabric texture overlay
  const randR = makePrng(31337);
  for (let y = 0; y < 512; y += 3) {
    rctx.fillStyle = `rgba(0,0,0,${(0.05 + randR() * 0.08).toFixed(2)})`;
    rctx.fillRect(0, y, 512, 1.5);
  }
  const rugAlbedo = new THREE.CanvasTexture(rgCanvas);
  rugAlbedo.colorSpace = THREE.SRGBColorSpace;
  rugAlbedo.anisotropy = 8;

  // -------------------------------------------------------------------------
  // 4. 512x512 Twilight Leaded-Glass Arched Library Window + Emissive
  // -------------------------------------------------------------------------
  const wnCanvas = document.createElement('canvas');
  wnCanvas.width = 512;
  wnCanvas.height = 512;
  const wctx = wnCanvas.getContext('2d')!;
  const wGrad = wctx.createLinearGradient(0, 0, 0, 512);
  wGrad.addColorStop(0, '#0f203b');
  wGrad.addColorStop(0.52, '#1c3b5c');
  wGrad.addColorStop(0.84, '#294959');
  wGrad.addColorStop(1, '#4c3824');
  wctx.fillStyle = wGrad;
  wctx.fillRect(0, 0, 512, 512);

  // Soft moonlit clouds & warm lower lamp reflection
  const moonG = wctx.createRadialGradient(256, 130, 12, 256, 145, 165);
  moonG.addColorStop(0, 'rgba(186, 224, 255, 0.52)');
  moonG.addColorStop(0.5, 'rgba(90, 152, 208, 0.20)');
  moonG.addColorStop(1, 'rgba(0, 0, 0, 0)');
  wctx.fillStyle = moonG;
  wctx.fillRect(0, 0, 512, 512);

  // Dark leaded-glass diamond muntin lattice + heavy wood mullions
  wctx.strokeStyle = '#181310';
  wctx.lineWidth = 4;
  for (let d = -512; d <= 1024; d += 44) {
    wctx.beginPath();
    wctx.moveTo(d, 0);
    wctx.lineTo(d + 512, 512);
    wctx.stroke();
    wctx.beginPath();
    wctx.moveTo(d, 512);
    wctx.lineTo(d + 512, 0);
    wctx.stroke();
  }
  wctx.fillStyle = '#22150e';
  wctx.fillRect(248, 0, 16, 512);
  wctx.fillRect(0, 248, 512, 16);

  const windowAlbedo = new THREE.CanvasTexture(wnCanvas);
  windowAlbedo.colorSpace = THREE.SRGBColorSpace;
  const windowEmissive = windowAlbedo;

  // -------------------------------------------------------------------------
  // 5. 128x128 Radial Golden Glow Sprite (for Candles, Lamps & Dust Motes)
  // -------------------------------------------------------------------------
  const glCanvas = document.createElement('canvas');
  glCanvas.width = 128;
  glCanvas.height = 128;
  const gctx = glCanvas.getContext('2d')!;
  const gg = gctx.createRadialGradient(64, 64, 2, 64, 64, 62);
  gg.addColorStop(0, 'rgba(255, 245, 200, 1.0)');
  gg.addColorStop(0.26, 'rgba(255, 190, 92, 0.72)');
  gg.addColorStop(0.62, 'rgba(245, 130, 38, 0.22)');
  gg.addColorStop(1, 'rgba(0, 0, 0, 0)');
  gctx.fillStyle = gg;
  gctx.fillRect(0, 0, 128, 128);
  const glowSprite = new THREE.CanvasTexture(glCanvas);
  glowSprite.colorSpace = THREE.SRGBColorSpace;

  // -------------------------------------------------------------------------
  // 6. 512x512 Atmospheric Inner Reading Parlor Perspective Backdrop (Behind Archway!)
  // -------------------------------------------------------------------------
  const alCanvas = document.createElement('canvas');
  alCanvas.width = 512;
  alCanvas.height = 512;
  const actx = alCanvas.getContext('2d')!;
  const aBg = actx.createLinearGradient(0, 0, 0, 512);
  aBg.addColorStop(0, '#160d07');
  aBg.addColorStop(0.42, '#2d1a0d');
  aBg.addColorStop(0.76, '#3a2211');
  aBg.addColorStop(1, '#1a0e07');
  actx.fillStyle = aBg;
  actx.fillRect(0, 0, 512, 512);

  // Receding perspective warm wood floorboards & crimson parlor runner rug
  actx.fillStyle = '#24140a';
  actx.beginPath();
  actx.moveTo(0, 512);
  actx.lineTo(155, 368);
  actx.lineTo(357, 368);
  actx.lineTo(512, 512);
  actx.closePath();
  actx.fill();
  actx.fillStyle = '#4e1615';
  actx.beginPath();
  actx.moveTo(118, 512);
  actx.lineTo(205, 372);
  actx.lineTo(307, 372);
  actx.lineTo(394, 512);
  actx.closePath();
  actx.fill();
  actx.strokeStyle = 'rgba(210, 165, 76, 0.55)';
  actx.lineWidth = 3;
  actx.stroke();

  // Perspective recessed side bookcases lining the inner cozy parlor (4 crisp rows matching main wall scale!)
  const aRand = makePrng(40933);
  const drawSideRack = (x0: number, x1: number) => {
    actx.fillStyle = '#1b0f08';
    actx.fillRect(x0, 95, x1 - x0, 295);
    for (let s = 0; s < 4; s++) {
      const sy = 104 + s * 71;
      actx.fillStyle = '#3d2313';
      actx.fillRect(x0, sy + 56, x1 - x0, 8);
      let bx = x0 + 6;
      while (bx < x1 - 14) {
        const bw = Math.round(12 + aRand() * 11);
        const bh = Math.round(38 + aRand() * 16);
        if (bx + bw > x1 - 4) break;
        actx.fillStyle = spinePalette[Math.floor(aRand() * spinePalette.length)];
        actx.fillRect(bx, sy + 56 - bh, bw, bh);
        actx.fillStyle = 'rgba(218, 178, 96, 0.45)';
        actx.fillRect(bx + 2, sy + 56 - bh + 7, bw - 4, 2);
        bx += bw + 2;
      }
    }
  };
  drawSideRack(14, 152);
  drawSideRack(360, 498);

  // Distant recessed parlor window & glowing reading floor lamp + warm golden bokeh fairy lights
  const farLamp = actx.createRadialGradient(256, 255, 8, 256, 265, 160);
  farLamp.addColorStop(0, 'rgba(255, 214, 130, 0.78)');
  farLamp.addColorStop(0.35, 'rgba(235, 146, 54, 0.34)');
  farLamp.addColorStop(1, 'rgba(0, 0, 0, 0)');
  actx.fillStyle = farLamp;
  actx.fillRect(90, 90, 332, 340);

  // Shadowed cozy reading armchair & small glowing table lamp inside inner parlor
  actx.fillStyle = '#20110a';
  actx.fillRect(210, 298, 92, 74);
  actx.fillRect(222, 262, 68, 42);
  actx.fillStyle = '#f6c873';
  actx.beginPath();
  actx.moveTo(318, 278);
  actx.lineTo(342, 278);
  actx.lineTo(348, 300);
  actx.lineTo(312, 300);
  actx.closePath();
  actx.fill();
  actx.fillStyle = '#6c4d24';
  actx.fillRect(327, 300, 6, 48);

  // Soft twinkling hanging warm bokeh bulbs in upper parlor ceiling
  for (const [bx, by, br] of [
    [182, 148, 12], [225, 130, 16], [268, 142, 14], [312, 126, 15], [344, 154, 11],
    [206, 178, 9], [288, 172, 10],
  ]) {
    const bg = actx.createRadialGradient(bx, by, 1, bx, by, br * 2.1);
    bg.addColorStop(0, 'rgba(255, 244, 198, 0.95)');
    bg.addColorStop(0.4, 'rgba(255, 188, 86, 0.45)');
    bg.addColorStop(1, 'rgba(0, 0, 0, 0)');
    actx.fillStyle = bg;
    actx.beginPath();
    actx.arc(bx, by, br * 2.1, 0, Math.PI * 2);
    actx.fill();
  }

  // Deep doorway vignette around arch perimeter so it feels genuinely recessed!
  const vig = actx.createRadialGradient(256, 280, 90, 256, 265, 285);
  vig.addColorStop(0, 'rgba(0,0,0,0)');
  vig.addColorStop(0.75, 'rgba(10,5,2,0.38)');
  vig.addColorStop(1, 'rgba(8,4,2,0.88)');
  actx.fillStyle = vig;
  actx.fillRect(0, 0, 512, 512);

  const alcoveAlbedo = new THREE.CanvasTexture(alCanvas);
  alcoveAlbedo.colorSpace = THREE.SRGBColorSpace;

  // -------------------------------------------------------------------------
  // 7. 512x256 Antique Illuminated Open Folio Page Texture
  // -------------------------------------------------------------------------
  const obCanvas = document.createElement('canvas');
  obCanvas.width = 512;
  obCanvas.height = 256;
  const octx = obCanvas.getContext('2d')!;
  const pGrad = octx.createLinearGradient(0, 0, 512, 0);
  pGrad.addColorStop(0, '#d8c59e');
  pGrad.addColorStop(0.08, '#eadcc0');
  pGrad.addColorStop(0.45, '#e7d7b6');
  pGrad.addColorStop(0.5, '#9d835c');
  pGrad.addColorStop(0.55, '#e7d7b6');
  pGrad.addColorStop(0.92, '#eadcc0');
  pGrad.addColorStop(1, '#d5c19a');
  octx.fillStyle = pGrad;
  octx.fillRect(0, 0, 512, 256);

  // Ornamental parchment margin border on both pages
  octx.strokeStyle = 'rgba(120, 74, 34, 0.42)';
  octx.lineWidth = 2;
  octx.strokeRect(18, 16, 218, 224);
  octx.strokeRect(276, 16, 218, 224);

  // Left page: crimson & gold illuminated drop-cap + sepia manuscript lines
  octx.fillStyle = '#7e2420';
  octx.fillRect(28, 28, 38, 38);
  octx.strokeStyle = '#d4a64a';
  octx.lineWidth = 2;
  octx.strokeRect(30, 30, 34, 34);
  octx.fillStyle = '#f2d388';
  octx.font = 'bold 26px Georgia, serif';
  octx.fillText('H', 37, 56);

  octx.fillStyle = 'rgba(66, 42, 24, 0.65)';
  for (let l = 0; l < 18; l++) {
    const ly = 34 + l * 10.5;
    const lx = l < 4 ? 74 : 28;
    const lw = (l % 5 === 4 ? 110 : 185) - (l < 4 ? 46 : 0);
    octx.fillRect(lx, ly, lw, 2.2);
  }

  // Right page: celestial astrolabe / tactical diagram illustration + captions
  const cx = 385;
  const cy = 104;
  octx.strokeStyle = 'rgba(92, 54, 24, 0.72)';
  octx.lineWidth = 2;
  octx.beginPath();
  octx.arc(cx, cy, 56, 0, Math.PI * 2);
  octx.stroke();
  octx.beginPath();
  octx.arc(cx, cy, 36, 0, Math.PI * 2);
  octx.stroke();
  for (let k = 0; k < 8; k++) {
    const a = (k / 8) * Math.PI * 2;
    octx.beginPath();
    octx.moveTo(cx + Math.cos(a) * 14, cy + Math.sin(a) * 14);
    octx.lineTo(cx + Math.cos(a) * 56, cy + Math.sin(a) * 56);
    octx.stroke();
  }
  octx.fillStyle = 'rgba(182, 134, 48, 0.62)';
  octx.beginPath();
  octx.arc(cx, cy, 12, 0, Math.PI * 2);
  octx.fill();
  octx.fillStyle = 'rgba(66, 42, 24, 0.62)';
  for (let l = 0; l < 5; l++) {
    octx.fillRect(290, 178 + l * 10, 186 - (l === 4 ? 54 : 0), 2.2);
  }

  const openBookAlbedo = new THREE.CanvasTexture(obCanvas);
  openBookAlbedo.colorSpace = THREE.SRGBColorSpace;

  // -------------------------------------------------------------------------
  // 8. 128x128 Rich Espresso & Golden Crema Latte-Swirl Coffee Texture
  // -------------------------------------------------------------------------
  const cfCanvas = document.createElement('canvas');
  cfCanvas.width = 128;
  cfCanvas.height = 128;
  const cctx = cfCanvas.getContext('2d')!;
  const cfGrad = cctx.createRadialGradient(64, 64, 8, 64, 64, 62);
  cfGrad.addColorStop(0.0, '#2a1308');
  cfGrad.addColorStop(0.55, '#3f1e0d');
  cfGrad.addColorStop(0.80, '#78441e');
  cfGrad.addColorStop(0.93, '#b87d3d');
  cfGrad.addColorStop(1.0, '#d29e5e');
  cctx.fillStyle = cfGrad;
  cctx.fillRect(0, 0, 128, 128);
  // Soft organic steamed-milk crema swirl (feathered foam droplets + gentle heart-leaf rosette)
  cctx.save();
  cctx.translate(64, 64);
  const swirlGrad = cctx.createRadialGradient(0, -2, 2, 0, 0, 34);
  swirlGrad.addColorStop(0.0, 'rgba(232, 200, 152, 0.52)');
  swirlGrad.addColorStop(0.45, 'rgba(182, 128, 66, 0.28)');
  swirlGrad.addColorStop(1.0, 'rgba(60, 28, 12, 0.0)');
  cctx.fillStyle = swirlGrad;
  cctx.beginPath();
  cctx.arc(0, 0, 34, 0, Math.PI * 2);
  cctx.fill();
  // Soft creamy feathered latte-art heart & delicate wisps
  cctx.fillStyle = 'rgba(238, 214, 176, 0.44)';
  cctx.beginPath();
  cctx.moveTo(0, 14);
  cctx.bezierCurveTo(-18, 4, -22, -12, -9, -16);
  cctx.bezierCurveTo(-3, -18, 0, -12, 0, -9);
  cctx.bezierCurveTo(0, -12, 3, -18, 9, -16);
  cctx.bezierCurveTo(22, -12, 18, 4, 0, 14);
  cctx.closePath();
  cctx.fill();
  cctx.fillStyle = 'rgba(128, 74, 34, 0.36)';
  cctx.beginPath();
  cctx.ellipse(0, -6, 6, 4, 0, 0, Math.PI * 2);
  cctx.fill();
  // Delicate micro-bubbles tucked organically along the golden crema rim
  const cfRand = makePrng(51721);
  for (let i = 0; i < 36; i++) {
    const a = cfRand() * Math.PI * 2;
    const rad = 46 + cfRand() * 12;
    cctx.fillStyle = i % 3 === 0 ? 'rgba(242, 218, 178, 0.45)' : 'rgba(196, 142, 78, 0.38)';
    cctx.beginPath();
    cctx.arc(Math.cos(a) * rad, Math.sin(a) * rad, 1.0 + cfRand() * 1.6, 0, Math.PI * 2);
    cctx.fill();
  }
  cctx.restore();
  const coffeeAlbedo = new THREE.CanvasTexture(cfCanvas);
  coffeeAlbedo.colorSpace = THREE.SRGBColorSpace;

  // -------------------------------------------------------------------------
  // 9. 128x256 Organic Botanical Leaf Texture (Alpha-Cutout with Veins!)
  // -------------------------------------------------------------------------
  const lfCanvas = document.createElement('canvas');
  lfCanvas.width = 128;
  lfCanvas.height = 256;
  const lctx = lfCanvas.getContext('2d')!;
  lctx.clearRect(0, 0, 128, 256);
  // Stem petiole at bottom + graceful ovate/heart botanical leaf blade
  lctx.fillStyle = '#2a4d22';
  lctx.fillRect(60, 214, 8, 42);
  lctx.beginPath();
  lctx.moveTo(64, 6); // tapered apex tip
  lctx.bezierCurveTo(104, 48, 122, 118, 108, 178);
  lctx.bezierCurveTo(96, 214, 78, 224, 64, 218);
  lctx.bezierCurveTo(50, 224, 32, 214, 20, 178);
  lctx.bezierCurveTo(6, 118, 24, 48, 64, 6);
  lctx.closePath();
  const lfGrad = lctx.createLinearGradient(0, 224, 0, 8);
  lfGrad.addColorStop(0.0, '#224721');
  lfGrad.addColorStop(0.45, '#356a2f');
  lfGrad.addColorStop(0.82, '#4a8138');
  lfGrad.addColorStop(1.0, '#5f9442');
  lctx.fillStyle = lfGrad;
  lctx.fill();
  // Crisp pale-sage central midrib + curved lateral veins (clean natural un-outlined edges!)
  lctx.strokeStyle = 'rgba(154, 198, 108, 0.48)';
  lctx.lineCap = 'round';
  lctx.lineWidth = 3.2;
  lctx.beginPath();
  lctx.moveTo(64, 220);
  lctx.lineTo(64, 22);
  lctx.stroke();
  lctx.lineWidth = 1.8;
  for (let v = 0; v < 5; v++) {
    const vy = 192 - v * 32;
    const span = 42 - Math.abs(v - 1.5) * 9;
    for (const sx of [-1, 1]) {
      lctx.beginPath();
      lctx.moveTo(64, vy);
      lctx.quadraticCurveTo(64 + sx * span * 0.55, vy - 10, 64 + sx * span, vy - 28);
      lctx.stroke();
    }
  }
  const leafAlbedo = new THREE.CanvasTexture(lfCanvas);
  leafAlbedo.colorSpace = THREE.SRGBColorSpace;

  // -------------------------------------------------------------------------
  // 10. 256x256 Victorian Chesterfield Diamond-Tufted Leather Albedo & Bump
  // -------------------------------------------------------------------------
  const tlCanvas = document.createElement('canvas');
  tlCanvas.width = 256;
  tlCanvas.height = 256;
  const tctx = tlCanvas.getContext('2d')!;
  const tbCanvas = document.createElement('canvas');
  tbCanvas.width = 256;
  tbCanvas.height = 256;
  const tbctx = tbCanvas.getContext('2d')!;

  tctx.fillStyle = '#341b11';
  tctx.fillRect(0, 0, 256, 256);
  tbctx.fillStyle = '#b4b4b4';
  tbctx.fillRect(0, 0, 256, 256);

  const cell = 64;
  // Pillowed soft highlights inside every tufted diamond
  for (let gy = -1; gy <= 4; gy++) {
    for (let gx = -1; gx <= 4; gx++) {
      const cx0 = gx * cell + (gy % 2 === 0 ? 0 : cell * 0.5);
      const cy0 = gy * cell * 0.5;
      const cg = tctx.createRadialGradient(cx0, cy0 - 4, 2, cx0, cy0, cell * 0.48);
      cg.addColorStop(0.0, '#4f2b1b');
      cg.addColorStop(0.55, '#3b1f13');
      cg.addColorStop(1.0, '#1e0e08');
      tctx.fillStyle = cg;
      tctx.beginPath();
      tctx.moveTo(cx0, cy0 - cell * 0.5);
      tctx.lineTo(cx0 + cell * 0.5, cy0);
      tctx.lineTo(cx0, cy0 + cell * 0.5);
      tctx.lineTo(cx0 - cell * 0.5, cy0);
      tctx.closePath();
      tctx.fill();

      const bg = tbctx.createRadialGradient(cx0, cy0, 3, cx0, cy0, cell * 0.48);
      bg.addColorStop(0.0, '#f4f4f4');
      bg.addColorStop(0.65, '#b8b8b8');
      bg.addColorStop(1.0, '#363636');
      tbctx.fillStyle = bg;
      tbctx.beginPath();
      tbctx.moveTo(cx0, cy0 - cell * 0.5);
      tbctx.lineTo(cx0 + cell * 0.5, cy0);
      tbctx.lineTo(cx0, cy0 + cell * 0.5);
      tbctx.lineTo(cx0 - cell * 0.5, cy0);
      tbctx.closePath();
      tbctx.fill();
    }
  }
  // Diagonal pleat crease lines + recessed tufted leather buttons at diamond corners
  tctx.strokeStyle = 'rgba(12, 5, 2, 0.72)';
  tctx.lineWidth = 3;
  tbctx.strokeStyle = '#242424';
  tbctx.lineWidth = 3;
  for (let i = -4; i <= 8; i++) {
    tctx.beginPath();
    tctx.moveTo(i * cell, 0);
    tctx.lineTo(i * cell + 256, 256);
    tctx.moveTo(i * cell, 0);
    tctx.lineTo(i * cell - 256, 256);
    tctx.stroke();
    tbctx.beginPath();
    tbctx.moveTo(i * cell, 0);
    tbctx.lineTo(i * cell + 256, 256);
    tbctx.moveTo(i * cell, 0);
    tbctx.lineTo(i * cell - 256, 256);
    tbctx.stroke();
  }
  for (let gy = 0; gy <= 8; gy++) {
    for (let gx = 0; gx <= 4; gx++) {
      const bx = gx * cell + (gy % 2 === 0 ? 0 : cell * 0.5);
      const by = gy * cell * 0.5;
      tctx.fillStyle = '#140905';
      tctx.beginPath();
      tctx.arc(bx, by, 6.2, 0, Math.PI * 2);
      tctx.fill();
      tctx.fillStyle = '#482819';
      tctx.beginPath();
      tctx.arc(bx - 0.8, by - 1.2, 3.6, 0, Math.PI * 2);
      tctx.fill();
      tbctx.fillStyle = '#121212';
      tbctx.beginPath();
      tbctx.arc(bx, by, 6.2, 0, Math.PI * 2);
      tbctx.fill();
      tbctx.fillStyle = '#787878';
      tbctx.beginPath();
      tbctx.arc(bx, by, 3.0, 0, Math.PI * 2);
      tbctx.fill();
    }
  }
  const tuftedLeatherAlbedo = new THREE.CanvasTexture(tlCanvas);
  tuftedLeatherAlbedo.colorSpace = THREE.SRGBColorSpace;
  tuftedLeatherAlbedo.wrapS = THREE.RepeatWrapping;
  tuftedLeatherAlbedo.wrapT = THREE.RepeatWrapping;
  tuftedLeatherAlbedo.repeat.set(0.32, 0.32);

  const tuftedLeatherBump = new THREE.CanvasTexture(tbCanvas);
  tuftedLeatherBump.wrapS = THREE.RepeatWrapping;
  tuftedLeatherBump.wrapT = THREE.RepeatWrapping;
  tuftedLeatherBump.repeat.set(0.32, 0.32);

  cachedLibTex = {
    bookshelfAlbedo,
    floorAlbedo,
    rugAlbedo,
    windowAlbedo,
    windowEmissive,
    alcoveAlbedo,
    openBookAlbedo,
    coffeeAlbedo,
    leafAlbedo,
    tuftedLeatherAlbedo,
    tuftedLeatherBump,
    glowSprite,
  };
  return cachedLibTex;
}

/** Pre-warms all procedural library textures during idle time on Screen 1. */
export function prewarmLibraryTextures(): void {
  getSharedLibraryTextures();
}

interface FlickerFlame {
  mesh: THREE.Mesh;
  halo: THREE.Sprite;
  baseScaleY: number;
  baseHaloScale: number;
  phase: number;
}

export class CozyLibraryScenery {
  public readonly root = new THREE.Group();

  private ownedGeos: THREE.BufferGeometry[] = [];
  private ownedMats: THREE.Material[] = [];
  private ownedTextures: THREE.Texture[] = [];
  private flames: FlickerFlame[] = [];
  private candleLights: Array<{ light: THREE.PointLight; baseIntensity: number; phase: number }> = [];
  private roomSafeMaxDist = 34.0;
  private roomBounds = { halfW: 28.0, halfD: 26.0, minY: 0.4, maxY: 24.0 };

  private builtKey = '';

  constructor() {
    this.root.name = 'CozyLibraryScenery';
    this.root.visible = false;
  }

  public getRoomSafeMaxDist(): number {
    return this.roomSafeMaxDist;
  }

  public getRoomBounds(): { halfW: number; halfD: number; minY: number; maxY: number } {
    return this.roomBounds;
  }

  private trackGeo<T extends THREE.BufferGeometry>(g: T): T {
    this.ownedGeos.push(g);
    return g;
  }

  private trackMat<T extends THREE.Material>(m: T): T {
    this.ownedMats.push(m);
    return m;
  }

  private trackTex<T extends THREE.Texture>(t: T): T {
    this.ownedTextures.push(t);
    return t;
  }

  public disposeContent(): void {
    this.root.clear();
    for (const g of this.ownedGeos) g.dispose();
    this.ownedGeos.length = 0;
    for (const m of this.ownedMats) m.dispose();
    this.ownedMats.length = 0;
    for (const t of this.ownedTextures) t.dispose();
    this.ownedTextures.length = 0;
    this.flames.length = 0;
    this.candleLights.length = 0;
    this.builtKey = '';
  }

  /**
   * Rebuilds the cozy candlelit library & tabletop props cleanly scaled around
   * the active diorama's footprint (W x H) and walnut table bounds (tableW x tableD).
   */
  public rebuildForBoard(
    boardW: number,
    boardH: number,
    tableW: number,
    tableD: number,
    tableTopY: number,
    envMap: THREE.Texture | null,
  ): void {
    const key = `${boardW}x${boardH}_${tableW.toFixed(1)}x${tableD.toFixed(1)}_${tableTopY.toFixed(2)}`;
    if (key === this.builtKey) return;
    this.disposeContent();
    this.builtKey = key;

    const tex = getSharedLibraryTextures();
    const rand = makePrng(boardW * 313 + boardH * 97 + 17);

    // Shared Cozy Materials (clean low-overhead standard/lambert materials!)
    const darkMahoganyMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#2d1a10',
        roughness: 0.56,
        metalness: 0.04,
        envMap,
        envMapIntensity: 0.55,
      }),
    );
    const warmOakMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#4e2e19',
        roughness: 0.58,
        metalness: 0.04,
        envMap,
        envMapIntensity: 0.5,
      }),
    );
    const brassMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#c99c43',
        roughness: 0.30,
        metalness: 0.82,
        envMap,
        envMapIntensity: 0.95,
      }),
    );
    const darkIronMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#1f1d1d',
        roughness: 0.48,
        metalness: 0.72,
        envMap,
        envMapIntensity: 0.7,
      }),
    );
    const waxMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#efe2c6',
        emissive: '#ffb85c',
        emissiveIntensity: 0.22,
        roughness: 0.52,
        metalness: 0.0,
      }),
    );
    const flameMat = this.trackMat(
      new THREE.MeshBasicMaterial({ color: '#ffdf88' }),
    );
    const pageMat = this.trackMat(
      new THREE.MeshLambertMaterial({ color: '#e6d8b8' }),
    );
    const leatherChairMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#3b2015',
        roughness: 0.42,
        metalness: 0.05,
        envMap,
        envMapIntensity: 0.55,
      }),
    );
    const tuftedChairMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        map: tex.tuftedLeatherAlbedo,
        bumpMap: tex.tuftedLeatherBump,
        bumpScale: 0.065,
        roughness: 0.44,
        metalness: 0.05,
        envMap,
        envMapIntensity: 0.55,
      }),
    );
    const terracottaMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#9a5134',
        roughness: 0.86,
        metalness: 0.02,
        envMap,
        envMapIntensity: 0.25,
      }),
    );
    const soilMat = this.trackMat(
      new THREE.MeshLambertMaterial({ color: '#27180f' }),
    );
    const leafMat = this.trackMat(
      new THREE.MeshLambertMaterial({
        map: tex.leafAlbedo,
        alphaTest: 0.45,
        side: THREE.DoubleSide,
      }),
    );
    const ceramicMugMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#324b47',
        roughness: 0.24,
        metalness: 0.04,
        envMap,
        envMapIntensity: 0.72,
      }),
    );
    const ceramicInnerMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#e5d8c0',
        roughness: 0.22,
        metalness: 0.02,
        envMap,
        envMapIntensity: 0.55,
      }),
    );
    const corkMat = this.trackMat(
      new THREE.MeshLambertMaterial({ color: '#6b4728' }),
    );
    const coffeeMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        map: tex.coffeeAlbedo,
        roughness: 0.14,
        metalness: 0.05,
        envMap,
        envMapIntensity: 0.92,
      }),
    );
    const lampShadeMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#0f6a40',
        emissive: '#1e8a52',
        emissiveIntensity: 0.46,
        roughness: 0.16,
        metalness: 0.05,
        envMap,
        envMapIntensity: 0.85,
        side: THREE.FrontSide,
      }),
    );
    const lampInnerMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#fff4d6',
        emissive: '#ffdf9c',
        emissiveIntensity: 0.82,
        roughness: 0.22,
        metalness: 0.0,
        side: THREE.BackSide,
      }),
    );
    const lampCapMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#115e39',
        emissive: '#1d7e4a',
        emissiveIntensity: 0.40,
        roughness: 0.18,
        metalness: 0.05,
        envMap,
        envMapIntensity: 0.75,
        side: THREE.DoubleSide,
      }),
    );
    const warmBulbMat = this.trackMat(
      new THREE.MeshBasicMaterial({ color: '#ffe19c' }),
    );
    const haloMat = this.trackMat(
      new THREE.SpriteMaterial({
        map: tex.glowSprite,
        color: '#ffba5a',
        transparent: true,
        opacity: 0.78,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    const bookMats = ['#6e201f', '#22442e', '#1f3352', '#87572a', '#442b1d', '#9c7834'].map((hex) =>
      this.trackMat(new THREE.MeshLambertMaterial({ color: hex })),
    );

    const floorY = tableTopY - 6.4;
    const ceilY = tableTopY + Math.max(24.5, Math.max(tableW, tableD) * 0.85);
    const roomHalfW = Math.max(28.0, tableW * 0.5 + 16.0);
    const roomHalfD = Math.max(26.0, tableD * 0.5 + 15.0);
    this.roomSafeMaxDist = Math.min(roomHalfW, roomHalfD) * 1.25;
    this.roomBounds = {
      halfW: roomHalfW - 1.6,
      halfD: roomHalfD - 1.6,
      minY: tableTopY + 0.65,
      maxY: ceilY - 1.6,
    };

    const staticMeshes: THREE.Object3D[] = [];
    const addStatic = (obj: THREE.Object3D) => {
      obj.matrixAutoUpdate = false;
      obj.updateMatrix();
      this.root.add(obj);
      staticMeshes.push(obj);
      return obj;
    };

    // =========================================================================
    // 1. CARVED TABLE APRON, TURNED MAHOGANY LEGS & H-STRETCHERS
    // =========================================================================
    const tableBotY = tableTopY - 0.54;
    const apronW = tableW - 1.4;
    const apronD = tableD - 1.4;
    const apronH = 0.85;
    const apronMesh = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(apronW, apronH, apronD)), darkMahoganyMat);
    apronMesh.position.set(0, tableBotY - apronH * 0.5, 0);
    addStatic(apronMesh);

    const legH = tableBotY - floorY;
    const legGeo = this.trackGeo(new THREE.CylinderGeometry(0.46, 0.34, legH, 10));
    const legBulbGeo = this.trackGeo(new THREE.SphereGeometry(0.62, 10, 8));
    const legFootGeo = this.trackGeo(new THREE.CylinderGeometry(0.56, 0.64, 0.42, 10));
    const legOffX = apronW * 0.5 - 0.55;
    const legOffZ = apronD * 0.5 - 0.55;
    for (const sx of [-1, 1]) {
      for (const sz of [-1, 1]) {
        const lx = sx * legOffX;
        const lz = sz * legOffZ;
        const leg = new THREE.Mesh(legGeo, darkMahoganyMat);
        leg.position.set(lx, floorY + legH * 0.5, lz);
        addStatic(leg);
        const bulb = new THREE.Mesh(legBulbGeo, warmOakMat);
        bulb.scale.set(1.0, 1.45, 1.0);
        bulb.position.set(lx, floorY + legH * 0.62, lz);
        addStatic(bulb);
        const foot = new THREE.Mesh(legFootGeo, darkMahoganyMat);
        foot.position.set(lx, floorY + 0.21, lz);
        addStatic(foot);
      }
    }
    // Lower wooden H-stretcher rails connecting table legs
    const railY = floorY + 1.25;
    const railZGeo = this.trackGeo(new THREE.BoxGeometry(0.36, 0.34, legOffZ * 2));
    for (const sx of [-1, 1]) {
      const rz = new THREE.Mesh(railZGeo, darkMahoganyMat);
      rz.position.set(sx * legOffX, railY, 0);
      addStatic(rz);
    }
    const centerRail = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(legOffX * 2, 0.34, 0.42)), darkMahoganyMat);
    centerRail.position.set(0, railY, 0);
    addStatic(centerRail);

    // =========================================================================
    // 2. COZY TABLETOP PROPS (Real-World Proportioned to Board & Miniatures!)
    // =========================================================================
    // Guaranteed safe perimeter outside even wide-cliff dioramas (~1.7m overhang) & well inside walnut molding
    const px = Math.max(boardW * 0.5 + 4.35, tableW * 0.5 - 3.15);
    const pz = Math.max(boardH * 0.5 + 3.65, tableD * 0.5 - 2.65);

    const flameGeo = this.trackGeo(new THREE.ConeGeometry(0.075, 0.27, 7));
    flameGeo.translate(0, 0.135, 0);

    // Single-mesh turned brass candlesticks (LatheGeometry = 1 draw call per holder instead of 3!)
    const addCandlestick = (cx: number, cz: number, stemH: number, candleH: number, candleR = 0.125, withBrassHolder = true) => {
      let baseTopY = tableTopY;
      if (withBrassHolder) {
        const sH = Math.max(0.28, stemH);
        const pts = [
          new THREE.Vector2(0.001, 0),
          new THREE.Vector2(0.38, 0),
          new THREE.Vector2(0.37, 0.045),
          new THREE.Vector2(0.24, 0.095),
          new THREE.Vector2(0.11, 0.145),
          new THREE.Vector2(0.078, 0.145 + sH * 0.34),
          new THREE.Vector2(0.135, 0.145 + sH * 0.52), // decorative turned baluster knop
          new THREE.Vector2(0.068, 0.145 + sH * 0.76),
          new THREE.Vector2(candleR * 0.85, 0.145 + sH),
          new THREE.Vector2(candleR * 1.95, 0.145 + sH + 0.065), // flared bobeche drip dish
          new THREE.Vector2(candleR * 1.45, 0.145 + sH + 0.12),
          new THREE.Vector2(candleR * 1.04, 0.145 + sH + 0.085),
          new THREE.Vector2(0.001, 0.145 + sH + 0.075),
        ];
        const holder = new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(pts, 12)), brassMat);
        holder.position.set(cx, tableTopY, cz);
        addStatic(holder);
        baseTopY = tableTopY + 0.145 + sH + 0.08;
      }
      const candle = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(candleR * 0.92, candleR, candleH, 10)), waxMat);
      candle.position.set(cx, baseTopY + candleH * 0.5, cz);
      addStatic(candle);
      // Small melted-wax lip crown around top of candle
      const waxLip = new THREE.Mesh(this.trackGeo(new THREE.TorusGeometry(candleR * 0.84, candleR * 0.18, 5, 10)), waxMat);
      waxLip.rotation.x = Math.PI * 0.5;
      waxLip.position.set(cx, baseTopY + candleH - 0.015, cz);
      addStatic(waxLip);

      const wickY = baseTopY + candleH;
      const flame = new THREE.Mesh(flameGeo, flameMat);
      flame.position.set(cx, wickY + 0.025, cz);
      this.root.add(flame);

      const halo = new THREE.Sprite(haloMat);
      const hScale = 1.35 + candleR * 4.4;
      halo.position.set(cx, wickY + 0.20, cz);
      halo.scale.set(hScale, hScale, 1);
      this.root.add(halo);

      this.flames.push({
        mesh: flame,
        halo,
        baseScaleY: 1.0,
        baseHaloScale: hScale,
        phase: rand() * Math.PI * 2,
      });
    };

    // Real-world hardcover books matching the open folio's single-cover size (~2.30 x 1.64 x 0.27) with open cream page edges!
    const addBookStack = (sx: number, sz: number, count: number, baseY = tableTopY, scale = 1.0) => {
      let y = baseY;
      for (let i = 0; i < count; i++) {
        const bw = (2.30 - i * 0.11 + (rand() - 0.5) * 0.16) * scale;
        const bd = (1.64 - i * 0.08 + (rand() - 0.5) * 0.12) * scale;
        const bh = (0.24 + rand() * 0.08) * scale;
        const boardT = 0.042 * scale;
        const spineT = 0.085 * scale;
        const yaw = (rand() - 0.5) * 0.32;
        const mat = bookMats[(i * 2 + Math.floor(rand() * bookMats.length)) % bookMats.length];
        const grp = new THREE.Group();
        grp.position.set(sx + (rand() - 0.5) * 0.10 * scale, y + bh * 0.5, sz + (rand() - 0.5) * 0.08 * scale);
        grp.rotation.y = yaw;
        // Overhanging bottom & top leather hardcover boards + rounded spine + exposed cream page block on 3 open sides!
        const botBoard = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(bw, boardT, bd)), mat);
        botBoard.position.y = -bh * 0.5 + boardT * 0.5;
        grp.add(botBoard);
        const topBoard = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(bw, boardT, bd)), mat);
        topBoard.position.y = bh * 0.5 - boardT * 0.5;
        grp.add(topBoard);
        const spine = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(spineT, bh, bd)), mat);
        spine.position.x = -bw * 0.5 + spineT * 0.5;
        grp.add(spine);
        const pagesH = Math.max(0.05 * scale, bh - boardT * 2);
        const pagesW = bw - spineT - 0.07 * scale;
        const pages = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(pagesW, pagesH, bd - 0.12 * scale)), pageMat);
        pages.position.x = -bw * 0.5 + spineT + pagesW * 0.5 - 0.01 * scale;
        grp.add(pages);
        // Twin embossed gold spine bands
        for (const zFrac of [-0.26, 0.26]) {
          const band = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.025 * scale, bh * 0.88, bd * 0.09)), brassMat);
          band.position.set(-bw * 0.5 - 0.01 * scale, 0, bd * zFrac);
          grp.add(band);
        }
        addStatic(grp);
        y += bh;
      }
      return y;
    };

    // A) Back-Left Corner: Authentic Vintage Emerald-Glass Banker's Lamp + Curated Stack of 3 Antique Tomes + Inkwell/Quill!
    {
      const lx = -px - 0.55;
      const lz = -pz + 0.15;
      const lampGrp = new THREE.Group();
      lampGrp.position.set(lx, tableTopY, lz);
      lampGrp.rotation.y = 0.65;
      lampGrp.scale.setScalar(1.34);

      // 1. Turned stepped antique brass base & slender baluster column (single clean LatheGeometry!)
      const lampBasePts = [
        new THREE.Vector2(0.001, 0.0),
        new THREE.Vector2(0.45, 0.0),
        new THREE.Vector2(0.45, 0.045),
        new THREE.Vector2(0.41, 0.09),
        new THREE.Vector2(0.32, 0.12),
        new THREE.Vector2(0.28, 0.18),
        new THREE.Vector2(0.16, 0.22),
        new THREE.Vector2(0.095, 0.27),
        new THREE.Vector2(0.072, 0.62),
        new THREE.Vector2(0.115, 0.68), // decorative central brass ring
        new THREE.Vector2(0.068, 0.74),
        new THREE.Vector2(0.058, 1.14),
        new THREE.Vector2(0.092, 1.19), // upper yoke hub collar
        new THREE.Vector2(0.055, 1.24),
        new THREE.Vector2(0.001, 1.26),
      ];
      const lColumn = new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(lampBasePts, 16)), brassMat);
      lampGrp.add(lColumn);

      // 2. Horizontal curved emerald cased-glass shade (emerald outside + glowing white lining + end caps, zero poking arms!)
      const shadeLen = 0.90;
      const shadeR = 0.255;
      const shadeTilt = 0.26; // tilted cleanly toward the board & books!
      const shadeCenterY = 1.50;
      const shadeCenterZ = 0.30;
      const shadeGrp = new THREE.Group();
      shadeGrp.position.set(0, shadeCenterY, shadeCenterZ);
      shadeGrp.rotation.x = shadeTilt;

      const outerShellGeo = this.trackGeo(
        new THREE.CylinderGeometry(shadeR, shadeR, shadeLen, 14, 1, true, -0.06, Math.PI + 0.12),
      );
      outerShellGeo.rotateZ(Math.PI * 0.5);
      shadeGrp.add(new THREE.Mesh(outerShellGeo, lampShadeMat));

      const innerShellGeo = this.trackGeo(
        new THREE.CylinderGeometry(shadeR - 0.014, shadeR - 0.014, shadeLen - 0.012, 14, 1, true, -0.06, Math.PI + 0.12),
      );
      innerShellGeo.rotateZ(Math.PI * 0.5);
      shadeGrp.add(new THREE.Mesh(innerShellGeo, lampInnerMat));

      // Arched emerald-glass end-caps & side brass pivot thumb-screws
      const capGeo = this.trackGeo(new THREE.CircleGeometry(shadeR, 14, 0, Math.PI));
      const pivotGeo = this.trackGeo(new THREE.CylinderGeometry(0.042, 0.042, 0.07, 10));
      pivotGeo.rotateZ(Math.PI * 0.5);
      for (const sx of [-1, 1]) {
        const cap = new THREE.Mesh(capGeo, lampCapMat);
        cap.position.set(sx * shadeLen * 0.5, 0, 0);
        cap.rotation.y = sx * Math.PI * 0.5;
        shadeGrp.add(cap);
        const pivot = new THREE.Mesh(pivotGeo, brassMat);
        pivot.position.set(sx * (shadeLen * 0.5 + 0.025), 0.11, 0);
        shadeGrp.add(pivot);
      }

      // Interior brass bulb socket + warm glowing Edison bulb tucked cleanly inside the hollow white-lined hood
      const sock = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.055, 0.068, 0.13, 10)), brassMat);
      sock.position.set(0, 0.145, -0.04);
      sock.rotation.x = 0.25;
      shadeGrp.add(sock);
      const bulb = new THREE.Mesh(this.trackGeo(new THREE.SphereGeometry(0.095, 10, 8)), warmBulbMat);
      bulb.scale.set(0.85, 1.18, 0.85);
      bulb.position.set(0, 0.055, -0.01);
      shadeGrp.add(bulb);
      lampGrp.add(shadeGrp);

      // 3. Symmetrical curved brass side yoke arms sweeping OUTSIDE both ends of the shade into the pivot hubs!
      const pivY = shadeCenterY + 0.11 * Math.cos(shadeTilt);
      const pivZ = shadeCenterZ + 0.11 * Math.sin(shadeTilt);
      for (const sx of [-1, 1]) {
        const armCurve = new THREE.CatmullRomCurve3([
          new THREE.Vector3(0, 1.18, 0.0),
          new THREE.Vector3(sx * 0.26, 1.24, 0.04),
          new THREE.Vector3(sx * 0.495, 1.40, 0.16),
          new THREE.Vector3(sx * (shadeLen * 0.5 + 0.042), pivY, pivZ),
        ]);
        const armMesh = new THREE.Mesh(this.trackGeo(new THREE.TubeGeometry(armCurve, 10, 0.024, 7, false)), brassMat);
        lampGrp.add(armMesh);
      }

      // 4. Delicate brass pull-chain with acorn finial dangling beneath the hood + warm glow sprite
      const pullChain = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.008, 0.008, 0.36, 5)), brassMat);
      pullChain.position.set(0.10, shadeCenterY - 0.16, shadeCenterZ - 0.05);
      lampGrp.add(pullChain);
      const pullBead = new THREE.Mesh(this.trackGeo(new THREE.SphereGeometry(0.028, 7, 6)), brassMat);
      pullBead.scale.set(0.85, 1.35, 0.85);
      pullBead.position.set(0.10, shadeCenterY - 0.35, shadeCenterZ - 0.05);
      lampGrp.add(pullBead);

      const lHalo = new THREE.Sprite(haloMat);
      lHalo.position.set(0, shadeCenterY - 0.06, shadeCenterZ + 0.04);
      lHalo.scale.set(2.3, 2.3, 1);
      lampGrp.add(lHalo);
      addStatic(lampGrp);

      // Single curated stack of 3 hardcover volumes + turned brass inkwell & curved feather quill cleanly behind diorama!
      addBookStack(-px + 2.35, -pz - 0.10, 3, tableTopY, 1.0);
      const inkX = -px + 4.30;
      const inkZ = -pz + 0.15;
      const inkBase = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.58, 0.10, 0.50)), darkMahoganyMat);
      inkBase.position.set(inkX, tableTopY + 0.05, inkZ);
      addStatic(inkBase);
      const inkPotPts = [
        new THREE.Vector2(0.001, 0),
        new THREE.Vector2(0.17, 0),
        new THREE.Vector2(0.18, 0.11),
        new THREE.Vector2(0.11, 0.19),
        new THREE.Vector2(0.125, 0.25),
        new THREE.Vector2(0.09, 0.25),
        new THREE.Vector2(0.085, 0.19),
      ];
      const inkPot = new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(inkPotPts, 12)), brassMat);
      inkPot.position.set(inkX, tableTopY + 0.10, inkZ);
      addStatic(inkPot);
      // Graceful curved feather quill stem + tapered vane
      const quillCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(inkX, tableTopY + 0.22, inkZ),
        new THREE.Vector3(inkX + 0.12, tableTopY + 0.65, inkZ - 0.04),
        new THREE.Vector3(inkX + 0.34, tableTopY + 1.18, inkZ - 0.10),
      ]);
      addStatic(new THREE.Mesh(this.trackGeo(new THREE.TubeGeometry(quillCurve, 8, 0.015, 5, false)), pageMat));
      const vane = new THREE.Mesh(this.trackGeo(new THREE.ConeGeometry(0.14, 0.72, 5)), pageMat);
      vane.scale.set(0.22, 1.0, 1.0);
      vane.position.set(inkX + 0.25, tableTopY + 0.94, inkZ - 0.08);
      vane.rotation.z = -0.36;
      addStatic(vane);

      // Pair of substantial turned brass candlesticks along left walnut margin beside banker's lamp
      addCandlestick(-px - 0.65, -pz + 2.35, 0.78, 0.85, 0.115, true);
      addCandlestick(-px - 0.05, -pz + 2.85, 0.46, 0.62, 0.105, true);
    }

    // B) Back-Right Corner: Twin Tall Turned Candlesticks + Lush Potted Tabletop Botanical Plant!
    {
      addCandlestick(px - 0.20, -pz - 0.20, 0.90, 0.92, 0.125, true);
      addCandlestick(px - 1.00, -pz - 0.45, 0.58, 0.68, 0.11, true);
      addCandlestick(px + 0.40, -pz + 0.35, 0.0, 0.48, 0.15, false);

      // Sculpted rimmed terracotta planter + saucer + dark potting soil + arched veined botanical foliage (1 InstancedMesh!)
      const potX = px + 0.35;
      const potZ = -pz + 2.35;
      const potPts = [
        new THREE.Vector2(0.001, 0.0),
        new THREE.Vector2(0.42, 0.0),
        new THREE.Vector2(0.47, 0.075), // flared terracotta drip saucer
        new THREE.Vector2(0.43, 0.09),
        new THREE.Vector2(0.36, 0.055),
        new THREE.Vector2(0.35, 0.08),
        new THREE.Vector2(0.47, 0.58), // tapered pot body
        new THREE.Vector2(0.535, 0.59), // classic thick rolled rim lip
        new THREE.Vector2(0.545, 0.72),
        new THREE.Vector2(0.51, 0.74),
        new THREE.Vector2(0.465, 0.72), // inner hollow rim wall
        new THREE.Vector2(0.45, 0.58),
      ];
      const potMesh = new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(potPts, 16)), terracottaMat);
      potMesh.position.set(potX, tableTopY, potZ);
      addStatic(potMesh);

      // Dark textured potting soil mound nested cleanly inside the hollow terracotta rim
      const soilGeo = this.trackGeo(new THREE.SphereGeometry(0.458, 14, 5, 0, Math.PI * 2, 0, Math.PI * 0.42));
      const soilMesh = new THREE.Mesh(soilGeo, soilMat);
      soilMesh.scale.set(1.0, 0.26, 1.0);
      soilMesh.position.set(potX, tableTopY + 0.58, potZ);
      addStatic(soilMesh);

      // Shared curved botanical leaf blade geometry (arched stem -> midrib V-fold -> graceful drooping tip, 16 tris!)
      const leafGeo = this.trackGeo(new THREE.PlaneGeometry(0.46, 1.18, 2, 4));
      const lPos = leafGeo.attributes.position as THREE.BufferAttribute;
      for (let i = 0; i < lPos.count; i++) {
        const vx = lPos.getX(i); // -0.23..+0.23
        const vy = lPos.getY(i); // -0.59 (stem base) .. +0.59 (leaf tip)
        const t = (vy + 0.59) / 1.18; // 0 at base -> 1 at tip
        // Arc gracefully outward along +Z and arch up then gently droop at tip
        const archY = Math.sin(t * Math.PI * 0.82) * 0.34 - t * t * 0.14;
        const reachZ = t * 1.08;
        // Subtle natural V-fold along center midrib
        const vFold = Math.abs(vx) * 0.22 * Math.sin(t * Math.PI);
        lPos.setXYZ(i, vx, archY + vFold, reachZ);
      }
      leafGeo.computeVertexNormals();

      // 18 organic botanical leaves arranged in 3 concentric tiers (inner upright shoots, lush mid rosette, cascading outer!)
      const leafTiers: Array<{ count: number; rOff: number; yOff: number; pitch: number; scale: number; tint: THREE.Color }> = [
        { count: 5, rOff: 0.04, yOff: 0.65, pitch: -0.68, scale: 0.66, tint: new THREE.Color('#c8e8a8') },
        { count: 7, rOff: 0.12, yOff: 0.64, pitch: -0.34, scale: 0.94, tint: new THREE.Color('#a4d48c') },
        { count: 6, rOff: 0.19, yOff: 0.62, pitch: 0.06, scale: 1.08, tint: new THREE.Color('#86b876') },
      ];
      const totalLeaves = leafTiers.reduce((s, t) => s + t.count, 0);
      const leafInst = new THREE.InstancedMesh(leafGeo, leafMat, totalLeaves);
      const lDummy = new THREE.Object3D();
      let lIdx = 0;
      for (let ti = 0; ti < leafTiers.length; ti++) {
        const tier = leafTiers[ti];
        for (let k = 0; k < tier.count; k++) {
          const az = (k / tier.count) * Math.PI * 2 + ti * 0.55 + (rand() - 0.5) * 0.28;
          const sc = tier.scale * (0.88 + rand() * 0.24);
          lDummy.position.set(
            potX + Math.sin(az) * tier.rOff,
            tableTopY + tier.yOff + (rand() - 0.5) * 0.03,
            potZ + Math.cos(az) * tier.rOff,
          );
          lDummy.rotation.set(tier.pitch + (rand() - 0.5) * 0.16, az, (rand() - 0.5) * 0.18, 'YXZ');
          lDummy.scale.set(sc, sc, sc);
          lDummy.updateMatrix();
          leafInst.setMatrixAt(lIdx, lDummy.matrix);
          leafInst.setColorAt(lIdx, tier.tint);
          lIdx++;
        }
      }
      leafInst.instanceMatrix.needsUpdate = true;
      if (leafInst.instanceColor) leafInst.instanceColor.needsUpdate = true;
      addStatic(leafInst);
    }

    // C) Right Flank: Full-Scale Open Illuminated Antique Folio Tome + Ceramic Tea Mug on Brass Coaster!
    {
      const ox = px + 0.15;
      const oz = 0.75;
      const openGrp = new THREE.Group();
      openGrp.position.set(ox, tableTopY, oz);
      openGrp.rotation.y = -0.32;
      openGrp.scale.setScalar(1.78);
      const lCov = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.92, 0.05, 1.24)), bookMats[0]);
      lCov.position.set(-0.46, 0.035, 0);
      lCov.rotation.z = 0.06;
      openGrp.add(lCov);
      const rCov = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.92, 0.05, 1.24)), bookMats[0]);
      rCov.position.set(0.46, 0.035, 0);
      rCov.rotation.z = -0.06;
      openGrp.add(rCov);
      const lPg = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.84, 0.10, 1.14)), pageMat);
      lPg.position.set(-0.43, 0.09, 0);
      lPg.rotation.z = 0.08;
      openGrp.add(lPg);
      const rPg = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.84, 0.10, 1.14)), pageMat);
      rPg.position.set(0.43, 0.09, 0);
      rPg.rotation.z = -0.08;
      openGrp.add(rPg);
      // Printed illuminated manuscript top sheet cleanly lifted 0.008m above the page block (zero Z-fighting!)
      const spreadMat = this.trackMat(new THREE.MeshLambertMaterial({ map: tex.openBookAlbedo }));
      const spreadGeo = this.trackGeo(new THREE.PlaneGeometry(1.64, 1.10, 8, 1));
      const spPos = spreadGeo.attributes.position as THREE.BufferAttribute;
      for (let i = 0; i < spPos.count; i++) {
        const sx = spPos.getX(i);
        // Natural open-book page arch dipping softly into the center gutter!
        const arch = Math.sin((Math.abs(sx) / 0.82) * Math.PI) * 0.065;
        const slope = Math.abs(sx) * 0.06;
        spPos.setZ(i, arch - slope);
      }
      spreadGeo.computeVertexNormals();
      const spreadMesh = new THREE.Mesh(spreadGeo, spreadMat);
      spreadMesh.rotation.x = -Math.PI * 0.5;
      spreadMesh.position.set(0, 0.148, 0);
      openGrp.add(spreadMesh);
      // Crimson satin bookmark ribbon draped over the bottom spine
      const ribbon = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.055, 0.015, 0.42)), bookMats[0]);
      ribbon.position.set(0.04, 0.08, 0.62);
      ribbon.rotation.y = 0.22;
      openGrp.add(ribbon);
      addStatic(openGrp);

      // Detailed Hollow Glazed Stoneware Coffee Mug with Cream Interior, Glossy Espresso Crema & Recessed Brass/Cork Coaster!
      const mugX = px + 0.05;
      const mugZ = pz - 0.55;
      const mugGrp = new THREE.Group();
      mugGrp.position.set(mugX, tableTopY, mugZ);
      mugGrp.rotation.y = -0.52;

      // Turned beveled antique-brass coaster tray with recessed cork center pad
      const coasterPts = [
        new THREE.Vector2(0.001, 0.0),
        new THREE.Vector2(0.48, 0.0),
        new THREE.Vector2(0.485, 0.045),
        new THREE.Vector2(0.455, 0.068),
        new THREE.Vector2(0.415, 0.068),
        new THREE.Vector2(0.40, 0.036),
        new THREE.Vector2(0.001, 0.036),
      ];
      mugGrp.add(new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(coasterPts, 18)), brassMat));
      const corkPad = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.398, 0.398, 0.012, 16)), corkMat);
      corkPad.position.y = 0.042;
      mugGrp.add(corkPad);

      // Hollow ceramic mug outer shell + smooth rounded lip rim (starts on top of cork coaster at y = 0.048)
      const mugBaseY = 0.048;
      const mugOuterPts = [
        new THREE.Vector2(0.001, 0.0),
        new THREE.Vector2(0.258, 0.0),
        new THREE.Vector2(0.268, 0.038),
        new THREE.Vector2(0.302, 0.16),
        new THREE.Vector2(0.324, 0.40),
        new THREE.Vector2(0.332, 0.57),
        new THREE.Vector2(0.334, 0.612),
        new THREE.Vector2(0.316, 0.635), // smooth rounded drinking rim
        new THREE.Vector2(0.296, 0.620),
      ];
      const mugOuter = new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(mugOuterPts, 20)), ceramicMugMat);
      mugOuter.position.y = mugBaseY;
      mugGrp.add(mugOuter);

      // Warm cream-glazed hollow interior cavity wall (meets outer rim cleanly at 0.296, 0.620 — zero overlap!)
      const mugInnerPts = [
        new THREE.Vector2(0.296, 0.620),
        new THREE.Vector2(0.288, 0.56),
        new THREE.Vector2(0.278, 0.40),
        new THREE.Vector2(0.252, 0.10),
        new THREE.Vector2(0.001, 0.075),
      ];
      const mugInner = new THREE.Mesh(this.trackGeo(new THREE.LatheGeometry(mugInnerPts, 20)), ceramicInnerMat);
      mugInner.position.y = mugBaseY;
      mugGrp.add(mugInner);

      // Rich glossy espresso & golden crema coffee surface recessed naturally below the lip!
      const coffeeMesh = new THREE.Mesh(this.trackGeo(new THREE.CircleGeometry(0.285, 20)), coffeeMat);
      coffeeMesh.rotation.x = -Math.PI * 0.5;
      coffeeMesh.position.y = mugBaseY + 0.495;
      mugGrp.add(coffeeMesh);

      // Sculpted ergonomic C-shaped ceramic ear handle (joins outer wall cleanly — zero interior poke-through!)
      const handleCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.320, mugBaseY + 0.50, 0),
        new THREE.Vector3(0.455, mugBaseY + 0.51, 0),
        new THREE.Vector3(0.505, mugBaseY + 0.36, 0),
        new THREE.Vector3(0.455, mugBaseY + 0.19, 0),
        new THREE.Vector3(0.300, mugBaseY + 0.16, 0),
      ]);
      mugGrp.add(new THREE.Mesh(this.trackGeo(new THREE.TubeGeometry(handleCurve, 12, 0.032, 8, false)), ceramicMugMat));
      addStatic(mugGrp);
    }

    // D) Front-Left Outer Corner: Warm Low Pillar Candle Cluster (open, calm tabletop sightline!)
    {
      addCandlestick(-px - 0.35, pz - 0.65, 0.32, 0.54, 0.125, true);
      addCandlestick(-px + 0.30, pz - 0.20, 0.0, 0.38, 0.135, false);
    }

    // =========================================================================
    // 3. LIBRARY ROOM FLOOR, PERSIAN RUG & TUFTED LEATHER ARMCHAIRS
    // =========================================================================
    const floorMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        map: tex.floorAlbedo,
        roughness: 0.62,
        metalness: 0.02,
        envMap,
        envMapIntensity: 0.35,
      }),
    );
    const floorMesh = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(roomHalfW * 2, roomHalfD * 2)), floorMat);
    floorMesh.rotation.x = -Math.PI * 0.5;
    floorMesh.position.y = floorY;
    addStatic(floorMesh);

    const rugMat = this.trackMat(
      new THREE.MeshLambertMaterial({ map: tex.rugAlbedo }),
    );
    const rugMesh = new THREE.Mesh(
      this.trackGeo(new THREE.PlaneGeometry(tableW + 10.5, tableD + 9.5)),
      rugMat,
    );
    rugMesh.rotation.x = -Math.PI * 0.5;
    rugMesh.position.y = floorY + 0.03;
    addStatic(rugMesh);

    // Sculpted Chesterfield Diamond-Tufted Wingback Library Armchairs (curved camelback, swept wings, rolled arms & turned legs!)
    const chairLegPts = [
      new THREE.Vector2(0.001, 0.0),
      new THREE.Vector2(0.11, 0.0),
      new THREE.Vector2(0.125, 0.24),
      new THREE.Vector2(0.11, 0.45),
      new THREE.Vector2(0.18, 1.05),
      new THREE.Vector2(0.22, 1.48),
      new THREE.Vector2(0.19, 1.78),
    ];
    const chairLegGeo = this.trackGeo(new THREE.LatheGeometry(chairLegPts, 10));
    const ferruleGeo = this.trackGeo(new THREE.CylinderGeometry(0.128, 0.114, 0.24, 10));

    // Rounded pillowed seat cushion (smooth bevelled ExtrudeGeometry, zero sharp edges!)
    const seatShape = new THREE.Shape();
    const sw = 1.24, sd = 1.32, sr = 0.28;
    seatShape.moveTo(-sw + sr, -sd);
    seatShape.lineTo(sw - sr, -sd);
    seatShape.quadraticCurveTo(sw, -sd, sw, -sd + sr);
    seatShape.lineTo(sw, sd - sr);
    seatShape.quadraticCurveTo(sw, sd, sw - sr, sd);
    seatShape.lineTo(-sw + sr, sd);
    seatShape.quadraticCurveTo(-sw, sd, -sw, sd - sr);
    seatShape.lineTo(-sw, -sd + sr);
    seatShape.quadraticCurveTo(-sw, -sd, -sw + sr, -sd);
    const seatCushionGeo = this.trackGeo(
      new THREE.ExtrudeGeometry(seatShape, {
        depth: 0.48,
        bevelEnabled: true,
        bevelThickness: 0.18,
        bevelSize: 0.16,
        bevelSegments: 2,
        curveSegments: 6,
      }),
    );
    seatCushionGeo.rotateX(Math.PI * 0.5);

    // Gracefully arched Victorian camelback tufted backrest
    const backShape = new THREE.Shape();
    backShape.moveTo(-1.38, 0.0);
    backShape.lineTo(1.38, 0.0);
    backShape.bezierCurveTo(1.52, 1.5, 1.56, 3.1, 1.38, 4.15);
    backShape.bezierCurveTo(1.05, 4.95, 0.52, 5.25, 0.0, 5.28);
    backShape.bezierCurveTo(-0.52, 5.25, -1.05, 4.95, -1.38, 4.15);
    backShape.bezierCurveTo(-1.56, 3.1, -1.52, 1.5, -1.38, 0.0);
    const backGeo = this.trackGeo(
      new THREE.ExtrudeGeometry(backShape, {
        depth: 0.54,
        bevelEnabled: true,
        bevelThickness: 0.18,
        bevelSize: 0.15,
        bevelSegments: 2,
        curveSegments: 8,
      }),
    );
    backGeo.translate(0, 0, -0.27);

    // Curved carved mahogany crest rail hugging the camelback top arch
    const crestCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-1.42, 4.22, -0.02),
      new THREE.Vector3(-0.92, 4.98, -0.02),
      new THREE.Vector3(0.0, 5.36, -0.02),
      new THREE.Vector3(0.92, 4.98, -0.02),
      new THREE.Vector3(1.42, 4.22, -0.02),
    ]);
    const crestGeo = this.trackGeo(new THREE.TubeGeometry(crestCurve, 14, 0.15, 7, false));

    // Sculpted S-curved wingback side "ears" (in local X=forward-Z, Y=up plane, then rotated ±90°)
    const wingShape = new THREE.Shape();
    wingShape.moveTo(0.0, 0.0); // bottom rear joining backrest
    wingShape.lineTo(0.95, 0.0); // base sitting atop rolled armrest
    wingShape.bezierCurveTo(0.92, 0.85, 0.72, 1.40, 1.12, 2.30); // classic curved wingback cheek
    wingShape.bezierCurveTo(1.26, 2.85, 0.88, 3.45, 0.0, 3.65); // graceful sweep into headrest arch
    wingShape.closePath();
    const wingGeo = this.trackGeo(
      new THREE.ExtrudeGeometry(wingShape, {
        depth: 0.24,
        bevelEnabled: true,
        bevelThickness: 0.08,
        bevelSize: 0.08,
        bevelSegments: 2,
        curveSegments: 7,
      }),
    );
    wingGeo.translate(0, 0, -0.12);
    wingGeo.rotateY(-Math.PI * 0.5); // shape +X now points along +Z (forward)!

    const armPanelGeo = this.trackGeo(new THREE.BoxGeometry(0.46, 1.12, 2.75));
    const armRollGeo = this.trackGeo(new THREE.CylinderGeometry(0.36, 0.34, 2.92, 12));
    armRollGeo.rotateX(Math.PI * 0.5);
    const armCapGeo = this.trackGeo(new THREE.CylinderGeometry(0.32, 0.34, 0.12, 12));
    armCapGeo.rotateX(Math.PI * 0.5);
    const chairApronGeo = this.trackGeo(new THREE.BoxGeometry(3.26, 0.44, 3.04));

    const addWingbackChair = (cx: number, cz: number, yaw: number) => {
      const grp = new THREE.Group();
      grp.position.set(cx, floorY, cz);
      grp.rotation.y = yaw;

      // 4 turned mahogany legs with antique brass foot ferrules
      for (const sx of [-1.40, 1.40]) {
        for (const sz of [-1.26, 1.26]) {
          const leg = new THREE.Mesh(chairLegGeo, darkMahoganyMat);
          leg.position.set(sx, 0, sz);
          if (sz < 0) leg.rotation.x = 0.07; // gently splayed antique rear legs
          grp.add(leg);
          const fer = new THREE.Mesh(ferruleGeo, brassMat);
          fer.position.set(sx, 0.12, sz);
          grp.add(fer);
        }
      }

      // Carved mahogany lower frame & plump bevelled leather seat cushion
      const apron = new THREE.Mesh(chairApronGeo, darkMahoganyMat);
      apron.position.set(0, 1.94, 0.0);
      grp.add(apron);

      const seat = new THREE.Mesh(seatCushionGeo, leatherChairMat);
      seat.position.set(0, 2.76, 0.10);
      grp.add(seat);

      // Arched diamond-tufted leather backrest + carved mahogany crest arch + flush curved side wings!
      const backGrp = new THREE.Group();
      backGrp.position.set(0, 2.32, -1.26);
      backGrp.rotation.x = -0.11;
      backGrp.add(new THREE.Mesh(backGeo, tuftedChairMat));
      backGrp.add(new THREE.Mesh(crestGeo, darkMahoganyMat));
      for (const sx of [-1, 1]) {
        const wing = new THREE.Mesh(wingGeo, leatherChairMat);
        wing.position.set(sx * 1.44, 1.18, 0.04);
        wing.rotation.y = sx * 0.14; // softly flared welcoming side wings flush with tilted backrest!
        backGrp.add(wing);
      }
      grp.add(backGrp);

      // Smooth cylindrical rolled leather armrests & mahogany front scroll medallions
      for (const sx of [-1, 1]) {
        const panel = new THREE.Mesh(armPanelGeo, leatherChairMat);
        panel.position.set(sx * 1.46, 2.72, -0.02);
        grp.add(panel);
        const roll = new THREE.Mesh(armRollGeo, leatherChairMat);
        roll.position.set(sx * 1.54, 3.44, 0.04);
        grp.add(roll);
        const cap = new THREE.Mesh(armCapGeo, darkMahoganyMat);
        cap.position.set(sx * 1.54, 3.44, 1.50);
        grp.add(cap);
      }

      addStatic(grp);
    };
    addWingbackChair(tableW * 0.5 + 3.2, -tableD * 0.30, -Math.PI * 0.62);
    addWingbackChair(-tableW * 0.5 - 3.4, -tableD * 0.15, Math.PI * 0.58);

    // =========================================================================
    // 4. FLOOR-TO-CEILING ANTIQUE MAHOGANY BOOKCASE WALLS (Lit Naturally by Room Lights!)
    // =========================================================================
    const wallH = ceilY - floorY;
    const wallMidY = (floorY + ceilY) * 0.5;
    const bsMatNS = this.trackMat(
      new THREE.MeshStandardMaterial({
        map: tex.bookshelfAlbedo,
        roughness: 0.84,
        metalness: 0.0,
      }),
    );
    // Cloned repeat textures at constant architectural scale: each shelf = 3.2m tall, each bay = 7.5m (matches pilasters!)
    const wallRowsRep = wallH / 12.8;
    const bsTexNS = this.trackTex(tex.bookshelfAlbedo.clone());
    bsTexNS.needsUpdate = true;
    bsTexNS.repeat.set((roomHalfW * 2) / 15.0, wallRowsRep);
    bsMatNS.map = bsTexNS;

    const bsMatEW = bsMatNS.clone();
    this.trackMat(bsMatEW);
    const bsTexEW = this.trackTex(tex.bookshelfAlbedo.clone());
    bsTexEW.needsUpdate = true;
    bsTexEW.repeat.set((roomHalfD * 2) / 15.0, wallRowsRep);
    bsMatEW.map = bsTexEW;

    // 4 Perimeter Bookcase Walls
    const nWall = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(roomHalfW * 2, wallH)), bsMatNS);
    nWall.position.set(0, wallMidY, -roomHalfD);
    addStatic(nWall);

    const sWall = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(roomHalfW * 2, wallH)), bsMatNS);
    sWall.position.set(0, wallMidY, roomHalfD);
    sWall.rotation.y = Math.PI;
    addStatic(sWall);

    const wWall = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(roomHalfD * 2, wallH)), bsMatEW);
    wWall.position.set(-roomHalfW, wallMidY, 0);
    wWall.rotation.y = Math.PI * 0.5;
    addStatic(wWall);

    const eWall = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(roomHalfD * 2, wallH)), bsMatEW);
    eWall.position.set(roomHalfW, wallMidY, 0);
    eWall.rotation.y = -Math.PI * 0.5;
    addStatic(eWall);

    // 3D Carved Mahogany Pilasters, Base Wainscoting & Stepped Crown Molding along all 4 walls
    const pilGeo = this.trackGeo(new THREE.BoxGeometry(0.95, wallH, 1.15));
    const pilStep = 7.5;
    for (let x = -roomHalfW; x <= roomHalfW + 0.1; x += pilStep) {
      for (const sz of [-1, 1]) {
        if (sz === -1 && Math.abs(x) < 4.5) continue; // Keep North archway clear!
        const p = new THREE.Mesh(pilGeo, darkMahoganyMat);
        p.position.set(x, wallMidY, sz * (roomHalfD - 0.45));
        addStatic(p);
      }
    }
    for (let z = -roomHalfD + pilStep; z <= roomHalfD - pilStep + 0.1; z += pilStep) {
      for (const sx of [-1, 1]) {
        if (sx === -1 && Math.abs(z) < 4.5) continue; // Keep West arched window clear!
        const p = new THREE.Mesh(pilGeo, darkMahoganyMat);
        p.position.set(sx * (roomHalfW - 0.45), wallMidY, z);
        addStatic(p);
      }
    }
    // Lower wainscoting plinth & top crown molding beams around room perimeter (North wall splits cleanly around doorway arch!)
    const baseH = 2.4;
    const archHalfOpen = 3.6;
    for (const sz of [-1, 1]) {
      if (sz === -1) {
        const wingW = Math.max(1, roomHalfW - archHalfOpen);
        for (const sx of [-1, 1]) {
          const wain = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(wingW, baseH, 1.25)), darkMahoganyMat);
          wain.position.set(sx * (archHalfOpen + wingW * 0.5), floorY + baseH * 0.5, -(roomHalfD - 0.55));
          addStatic(wain);
        }
      } else {
        const wain = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(roomHalfW * 2, baseH, 1.25)), darkMahoganyMat);
        wain.position.set(0, floorY + baseH * 0.5, roomHalfD - 0.55);
        addStatic(wain);
      }
      const crown = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(roomHalfW * 2, 1.1, 1.5)), darkMahoganyMat);
      crown.position.set(0, ceilY - 0.55, sz * (roomHalfD - 0.65));
      addStatic(crown);
    }
    for (const sx of [-1, 1]) {
      const wain = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(1.25, baseH, roomHalfD * 2)), darkMahoganyMat);
      wain.position.set(sx * (roomHalfW - 0.55), floorY + baseH * 0.5, 0);
      addStatic(wain);
      const crown = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(1.5, 1.1, roomHalfD * 2)), darkMahoganyMat);
      crown.position.set(sx * (roomHalfW - 0.65), ceilY - 0.55, 0);
      addStatic(crown);
    }

    // =========================================================================
    // 5. NORTH ARCHED BOOK-AND-IVY READING ALCOVE DOORWAY + MEZZANINE GALLERY
    // =========================================================================
    {
      const archZ = -roomHalfD + 0.25;
      const archW = 6.8;
      const archH = 10.2;
      // Warm dimly-lit cozy inner reading parlor backdrop glowing behind the arch (perspective bookshelves, chair & warm lamps!)
      const alcoveMat = this.trackMat(
        new THREE.MeshBasicMaterial({ map: tex.alcoveAlbedo }),
      );
      const alcoveBack = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(archW + 0.2, archH + 0.2)), alcoveMat);
      alcoveBack.position.set(0, floorY + archH * 0.5, archZ + 0.06);
      addStatic(alcoveBack);

      // Subtle warm golden doorway spill halo
      const alcoveHalo = new THREE.Sprite(haloMat);
      alcoveHalo.position.set(0, floorY + 5.6, archZ + 0.55);
      alcoveHalo.scale.set(7.2, 7.2, 1);
      this.root.add(alcoveHalo);

      // Sculpted dark mahogany arched doorway pillars + curved upper arch ring
      for (const sx of [-1, 1]) {
        const jamb = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(1.15, archH - 2.6, 1.55)), darkMahoganyMat);
        jamb.position.set(sx * (archW * 0.5 + 0.4), floorY + (archH - 2.6) * 0.5, archZ + 0.55);
        addStatic(jamb);
      }
      const archRing = new THREE.Mesh(
        this.trackGeo(new THREE.TorusGeometry(archW * 0.5 + 0.35, 0.62, 10, 28, Math.PI)),
        darkMahoganyMat,
      );
      archRing.position.set(0, floorY + archH - 3.1, archZ + 0.55);
      addStatic(archRing);

      // Lush Organic Layered Trailing Ivy Garland & Warm Golden Fairy-Light Bulbs (2 InstancedMeshes = 2 draw calls!)
      const leafGeo = this.trackGeo(new THREE.ConeGeometry(0.22, 0.58, 5));
      const beadGeo = this.trackGeo(new THREE.SphereGeometry(0.085, 6, 6));
      const leafItems: Array<{
        pos: [number, number, number];
        rot: [number, number, number];
        scale: [number, number, number];
        shade: number;
      }> = [];
      const beadPositions: Array<[number, number, number]> = [];
      const archRad = archW * 0.5 + 0.42;
      const archCenterY = floorY + archH - 3.1;

      // Dense delicate organic leaves wrapping the curved arch (3-4 overlapping botanical fronds per cluster!)
      for (let i = 0; i <= 26; i++) {
        const a = (i / 26) * Math.PI;
        const bx = Math.cos(a) * archRad;
        const by = archCenterY + Math.sin(a) * archRad;
        for (let f = 0; f < 3; f++) {
          const jx = (rand() - 0.5) * 0.55;
          const jy = (rand() - 0.5) * 0.48;
          const jz = (rand() - 0.5) * 0.35;
          leafItems.push({
            pos: [bx + jx, by + jy, archZ + 1.02 + jz],
            rot: [(rand() - 0.5) * 0.9, (rand() - 0.5) * 1.2, a - Math.PI * 0.5 + (rand() - 0.5) * 1.1],
            scale: [0.75 + rand() * 0.55, 0.75 + rand() * 0.65, 0.24 + rand() * 0.14],
            shade: rand(),
          });
        }
        if (i % 2 === 1) {
          beadPositions.push([bx + (rand() - 0.5) * 0.25, by - 0.12 + (rand() - 0.5) * 0.2, archZ + 1.28]);
        }
      }
      // Delicate cascading vines draping organically down both doorway pillars
      for (const sx of [-1, 1]) {
        for (let k = 0; k < 14; k++) {
          const vy = archCenterY - 0.35 - k * 0.48;
          const vx = sx * (archRad + 0.08 + Math.sin(k * 0.9) * 0.14);
          for (let f = 0; f < 2; f++) {
            leafItems.push({
              pos: [vx + (rand() - 0.5) * 0.38, vy + (rand() - 0.5) * 0.28, archZ + 1.04 + (rand() - 0.5) * 0.26],
              rot: [0.35 + (rand() - 0.5) * 0.6, (rand() - 0.5) * 1.0, Math.PI + (rand() - 0.5) * 0.8],
              scale: [0.65 + rand() * 0.45, 0.75 + rand() * 0.55, 0.22],
              shade: rand(),
            });
          }
          if (k % 3 === 1) {
            beadPositions.push([vx, vy, archZ + 1.25]);
          }
        }
      }

      const ivyInstMat = this.trackMat(new THREE.MeshLambertMaterial({ color: '#ffffff', side: THREE.DoubleSide }));
      const ivyInst = new THREE.InstancedMesh(leafGeo, ivyInstMat, leafItems.length);
      const dummy = new THREE.Object3D();
      const leafPalette = [new THREE.Color('#1f4222'), new THREE.Color('#2c592a'), new THREE.Color('#3b6f32')];
      leafItems.forEach((tr, idx) => {
        dummy.position.set(tr.pos[0], tr.pos[1], tr.pos[2]);
        dummy.rotation.set(tr.rot[0], tr.rot[1], tr.rot[2]);
        dummy.scale.set(tr.scale[0], tr.scale[1], tr.scale[2]);
        dummy.updateMatrix();
        ivyInst.setMatrixAt(idx, dummy.matrix);
        ivyInst.setColorAt(idx, leafPalette[Math.min(2, Math.floor(tr.shade * 3))]);
      });
      ivyInst.instanceMatrix.needsUpdate = true;
      if (ivyInst.instanceColor) ivyInst.instanceColor.needsUpdate = true;
      addStatic(ivyInst);

      const beadInst = new THREE.InstancedMesh(beadGeo, warmBulbMat, beadPositions.length);
      beadPositions.forEach((bp, idx) => {
        dummy.position.set(bp[0], bp[1], bp[2]);
        dummy.rotation.set(0, 0, 0);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        beadInst.setMatrixAt(idx, dummy.matrix);
      });
      beadInst.instanceMatrix.needsUpdate = true;
      addStatic(beadInst);

      // Upper Wooden Mezzanine Gallery Balcony along North wall (Instanced balusters = 1 draw call!)
      const mezY = tableTopY + 5.2;
      const mezDeck = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(roomHalfW * 1.92, 0.55, 2.8)), darkMahoganyMat);
      mezDeck.position.set(0, mezY, -roomHalfD + 1.4);
      addStatic(mezDeck);
      const mezRailTop = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(roomHalfW * 1.92, 0.22, 0.24)), warmOakMat);
      mezRailTop.position.set(0, mezY + 2.15, -roomHalfD + 2.65);
      addStatic(mezRailTop);
      const balGeo = this.trackGeo(new THREE.CylinderGeometry(0.06, 0.06, 2.0, 6));
      const balXs: number[] = [];
      for (let bx = -roomHalfW + 1.5; bx <= roomHalfW - 1.5; bx += 1.35) balXs.push(bx);
      const balInst = new THREE.InstancedMesh(balGeo, warmOakMat, balXs.length);
      balXs.forEach((bx, idx) => {
        dummy.position.set(bx, mezY + 1.1, -roomHalfD + 2.65);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        balInst.setMatrixAt(idx, dummy.matrix);
      });
      balInst.instanceMatrix.needsUpdate = true;
      addStatic(balInst);
    }

    // =========================================================================
    // 6. WEST LEADED-GLASS TWILIGHT WINDOW + EAST ROLLING LIBRARY LADDER + FLOOR BOOK PILES
    // =========================================================================
    {
      // Tall twilight leaded-glass window on West wall
      const winW = 7.4;
      const winH = 10.5;
      const winMat = this.trackMat(
        new THREE.MeshStandardMaterial({
          map: tex.windowAlbedo,
          emissiveMap: tex.windowEmissive,
          emissive: '#6ea8dc',
          emissiveIntensity: 0.65,
          roughness: 0.22,
          metalness: 0.1,
        }),
      );
      const winMesh = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(winW, winH)), winMat);
      winMesh.position.set(-roomHalfW + 0.18, tableTopY + 2.2, -1.2);
      winMesh.rotation.y = Math.PI * 0.5;
      addStatic(winMesh);
      // Heavy mahogany window frame + sill + cascading green ivy
      const winFrameT = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.95, 0.75, winW + 1.2)), darkMahoganyMat);
      winFrameT.position.set(-roomHalfW + 0.45, tableTopY + 2.2 + winH * 0.5 + 0.2, -1.2);
      addStatic(winFrameT);
      const winSill = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(1.15, 0.55, winW + 1.4)), darkMahoganyMat);
      winSill.position.set(-roomHalfW + 0.55, tableTopY + 2.2 - winH * 0.5 - 0.15, -1.2);
      addStatic(winSill);

      // Leaning Wooden Rolling Library Ladder against East bookcase wall!
      const ladGrp = new THREE.Group();
      ladGrp.position.set(roomHalfW - 2.2, floorY, -3.5);
      ladGrp.rotation.z = -0.17;
      const ladH = 12.2;
      const stileGeo = this.trackGeo(new THREE.BoxGeometry(0.18, ladH, 0.16));
      for (const sz of [-0.75, 0.75]) {
        const st = new THREE.Mesh(stileGeo, warmOakMat);
        st.position.set(0, ladH * 0.5, sz);
        ladGrp.add(st);
      }
      const rungGeo = this.trackGeo(new THREE.CylinderGeometry(0.055, 0.055, 1.5, 6));
      rungGeo.rotateX(Math.PI * 0.5);
      for (let r = 0; r < 12; r++) {
        const rg = new THREE.Mesh(rungGeo, warmOakMat);
        rg.position.set(0, 0.85 + r * 0.96, 0);
        ladGrp.add(rg);
      }
      addStatic(ladGrp);

      // Just 2 tasteful floor stacks of hardcover folios tucked near far bookcase corners
      addBookStack(-roomHalfW + 4.2, -roomHalfD + 4.2, 4, floorY, 1.05);
      addBookStack(roomHalfW - 4.4, -roomHalfD + 4.4, 5, floorY, 1.05);
    }

    // =========================================================================
    // 7. CEILING TIMBER BEAMS + WROUGHT-IRON CHANDELIER & HANGING EDISON GLOBES
    // =========================================================================
    {
      const ceilMesh = new THREE.Mesh(this.trackGeo(new THREE.PlaneGeometry(roomHalfW * 2, roomHalfD * 2)), darkMahoganyMat);
      ceilMesh.rotation.x = Math.PI * 0.5;
      ceilMesh.position.y = ceilY;
      addStatic(ceilMesh);

      // Heavy exposed dark-oak ceiling beams
      const beamGeo = this.trackGeo(new THREE.BoxGeometry(roomHalfW * 2, 0.9, 0.85));
      for (let bz = -roomHalfD + 5; bz <= roomHalfD - 5; bz += 8.5) {
        const bm = new THREE.Mesh(beamGeo, darkMahoganyMat);
        bm.position.set(0, ceilY - 0.45, bz);
        addStatic(bm);
      }

      // Wrought-Iron Wheel Chandelier suspended high above back-center (y = ceilY - 3.2)
      const chanY = ceilY - 3.1;
      const chanZ = -tableD * 0.35;
      const rod = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.07, 0.07, 3.1, 8)), darkIronMat);
      rod.position.set(0, chanY + 1.55, chanZ);
      addStatic(rod);
      const wheel = new THREE.Mesh(this.trackGeo(new THREE.TorusGeometry(2.6, 0.08, 8, 24)), darkIronMat);
      wheel.rotation.x = Math.PI * 0.5;
      wheel.position.set(0, chanY, chanZ);
      addStatic(wheel);
      const globeGeo = this.trackGeo(new THREE.SphereGeometry(0.32, 10, 8));
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2;
        const gx = Math.cos(a) * 2.6;
        const gz = chanZ + Math.sin(a) * 2.6;
        const gl = new THREE.Mesh(globeGeo, warmBulbMat);
        gl.position.set(gx, chanY + 0.34, gz);
        addStatic(gl);
        const gh = new THREE.Sprite(haloMat);
        gh.position.set(gx, chanY + 0.34, gz);
        gh.scale.set(2.8, 2.8, 1);
        this.root.add(gh);
      }

      // 4 Hanging Warm Edison Pendant Bulbs flanking the room perimeter
      const cordGeo = this.trackGeo(new THREE.CylinderGeometry(0.03, 0.03, 4.2, 6));
      const bulbGeo = this.trackGeo(new THREE.SphereGeometry(0.24, 8, 8));
      for (const [ex, ez] of [
        [-roomHalfW * 0.52, -roomHalfD * 0.55],
        [roomHalfW * 0.52, -roomHalfD * 0.55],
        [-roomHalfW * 0.55, roomHalfD * 0.35],
        [roomHalfW * 0.55, roomHalfD * 0.35],
      ]) {
        const cord = new THREE.Mesh(cordGeo, darkIronMat);
        cord.position.set(ex, ceilY - 2.1, ez);
        addStatic(cord);
        const bulb = new THREE.Mesh(bulbGeo, warmBulbMat);
        bulb.position.set(ex, ceilY - 4.25, ez);
        addStatic(bulb);
        const bh = new THREE.Sprite(haloMat);
        bh.position.set(ex, ceilY - 4.25, ez);
        bh.scale.set(2.5, 2.5, 1);
        this.root.add(bh);
      }
    }

    // =========================================================================
    // 8. WARM FLICKERING CANDLELIGHT POINT LIGHTS (0 Shadow Maps = 60 FPS!)
    // =========================================================================
    const addCandleLight = (lx: number, ly: number, lz: number, color: string, intensity: number, dist: number) => {
      const pl = new THREE.PointLight(color, intensity, dist, 1.55);
      pl.position.set(lx, ly, lz);
      this.root.add(pl);
      this.candleLights.push({ light: pl, baseIntensity: intensity, phase: rand() * Math.PI * 2 });
    };
    addCandleLight(-px - 0.1, tableTopY + 1.8, -pz + 0.6, '#ffad4d', 14.0, 26);
    addCandleLight(px - 0.1, tableTopY + 1.7, -pz + 0.2, '#ffa442', 13.0, 26);
    // Warm soft overhead chandelier wash so bookcases are naturally & smoothly lit without fake shelf puck lights!
    const roomWash = new THREE.PointLight('#ffbe6b', 34.0, 72, 1.28);
    roomWash.position.set(0, ceilY - 4.4, -tableD * 0.22);
    this.root.add(roomWash);
    this.candleLights.push({ light: roomWash, baseIntensity: 34.0, phase: rand() * Math.PI * 2 });
  }

  /** Gentle organic candlelight flicker (~0.01ms/frame). */
  public update(elapsedSec: number): void {
    if (!this.root.visible) return;

    for (const f of this.flames) {
      const flick = Math.sin(elapsedSec * 7.2 + f.phase) * 0.12 + Math.sin(elapsedSec * 13.7 + f.phase * 1.7) * 0.06;
      f.mesh.scale.set(1.0 - flick * 0.25, f.baseScaleY + flick, 1.0 - flick * 0.25);
      const hs = f.baseHaloScale * (1.0 + flick * 0.55);
      f.halo.scale.set(hs, hs, 1);
    }

    for (const cl of this.candleLights) {
      const flick = Math.sin(elapsedSec * 5.8 + cl.phase) * 0.08 + Math.sin(elapsedSec * 11.3 + cl.phase * 1.4) * 0.04;
      cl.light.intensity = cl.baseIntensity * (1.0 + flick);
    }
  }
}
