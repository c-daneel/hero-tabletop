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
 *       * Gently flickering warm candlelight point lights + 70 drifting golden dust motes
 */

interface SharedLibraryTextures {
  bookshelfAlbedo: THREE.CanvasTexture;
  bookshelfEmissive: THREE.CanvasTexture;
  floorAlbedo: THREE.CanvasTexture;
  rugAlbedo: THREE.CanvasTexture;
  windowAlbedo: THREE.CanvasTexture;
  windowEmissive: THREE.CanvasTexture;
  alcoveAlbedo: THREE.CanvasTexture;
  openBookAlbedo: THREE.CanvasTexture;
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
  // 1. 1024x1024 Cozy Backlit Antique Mahogany Bookshelf Texture + Emissive
  // -------------------------------------------------------------------------
  const bsSize = 1024;
  const bsCanvas = document.createElement('canvas');
  bsCanvas.width = bsSize;
  bsCanvas.height = bsSize;
  const bctx = bsCanvas.getContext('2d')!;

  const emCanvas = document.createElement('canvas');
  emCanvas.width = bsSize;
  emCanvas.height = bsSize;
  const ectx = emCanvas.getContext('2d')!;

  const rand = makePrng(71933);
  bctx.fillStyle = '#140c07';
  bctx.fillRect(0, 0, bsSize, bsSize);
  ectx.fillStyle = '#000000';
  ectx.fillRect(0, 0, bsSize, bsSize);

  const spinePalette = [
    '#5e1d1c', '#7a2520', '#4a1818', // deep oxblood / crimson leather
    '#1f3b28', '#294c34', '#172e22', // forest hunter green
    '#1e2c44', '#263957', '#1a2335', // midnight navy
    '#6e4724', '#8b5c2c', '#54351c', // warm tan / sienna leather
    '#8f6b32', '#a8813c', '#735425', // antique ochre / gilt ochre
    '#30241e', '#241b17', '#3f3028', // aged espresso & dark calfskin
    '#9a8462', '#7d6b4f',            // parchment vellum
  ];

  const shelfRows = 7;
  const rowH = bsSize / shelfRows;
  const bayCols = 4;
  const bayW = bsSize / bayCols;

  for (let r = 0; r < shelfRows; r++) {
    const yTop = Math.round(r * rowH);
    const yBot = Math.round((r + 1) * rowH);
    const shelfThick = 15;
    const innerTop = yTop + 6;
    const innerBot = yBot - shelfThick;
    const innerH = innerBot - innerTop;

    // Dark recessed bookshelf back panel with soft warm upper backlight pool per bay
    for (let c = 0; c < bayCols; c++) {
      const bx0 = Math.round(c * bayW) + 10;
      const bx1 = Math.round((c + 1) * bayW) - 10;
      const bGrad = bctx.createLinearGradient(0, innerTop, 0, innerBot);
      bGrad.addColorStop(0, '#2a1a0f');
      bGrad.addColorStop(0.35, '#190f09');
      bGrad.addColorStop(1, '#0e0805');
      bctx.fillStyle = bGrad;
      bctx.fillRect(bx0, innerTop, bx1 - bx0, innerH);

      // Soft warm amber shelf-light glow in selected upper/middle bays
      if ((r + c) % 2 === 0 || r === 2 || r === 4) {
        const cx = (bx0 + bx1) * 0.5;
        const eGrad = ectx.createRadialGradient(cx, innerTop + 14, 4, cx, innerTop + 34, (bx1 - bx0) * 0.58);
        eGrad.addColorStop(0, 'rgba(255, 178, 76, 0.72)');
        eGrad.addColorStop(0.45, 'rgba(215, 122, 38, 0.28)');
        eGrad.addColorStop(1, 'rgba(0, 0, 0, 0)');
        ectx.fillStyle = eGrad;
        ectx.fillRect(bx0, innerTop, bx1 - bx0, innerH);
      }

      // Pack bay with richly varied leather-bound antique books (+ occasional leaning/horizontal stack)
      let x = bx0 + 3;
      const hasCandleNiche = (r === 2 || r === 4) && c === (r % bayCols);
      const nicheX0 = bx0 + (bx1 - bx0) * 0.36;
      const nicheX1 = bx0 + (bx1 - bx0) * 0.64;

      while (x < bx1 - 12) {
        if (hasCandleNiche && x > nicheX0 - 8 && x < nicheX1) {
          // Cozy little glowing candle tucked right inside a book alcove!
          const nx = (nicheX0 + nicheX1) * 0.5;
          bctx.fillStyle = '#a07832';
          bctx.fillRect(nx - 10, innerBot - 7, 20, 7);
          bctx.fillStyle = '#e8d7b4';
          bctx.fillRect(nx - 6, innerBot - 36, 12, 29);
          bctx.fillStyle = '#ffdf85';
          bctx.beginPath();
          bctx.ellipse(nx, innerBot - 44, 4.5, 8.5, 0, 0, Math.PI * 2);
          bctx.fill();
          const cg = ectx.createRadialGradient(nx, innerBot - 44, 2, nx, innerBot - 42, 58);
          cg.addColorStop(0, 'rgba(255, 224, 128, 1.0)');
          cg.addColorStop(0.35, 'rgba(255, 152, 48, 0.65)');
          cg.addColorStop(1, 'rgba(0, 0, 0, 0)');
          ectx.fillStyle = cg;
          ectx.fillRect(bx0, innerTop, bx1 - bx0, innerH);
          x = nicheX1 + 4;
          continue;
        }

        // Occasional horizontal stack of 3-4 books
        if (rand() < 0.08 && x < bx1 - 68) {
          const stackW = 46 + rand() * 18;
          let sy = innerBot;
          const cnt = 3 + Math.floor(rand() * 2);
          for (let k = 0; k < cnt; k++) {
            const bh = 11 + rand() * 5;
            sy -= bh;
            bctx.fillStyle = spinePalette[Math.floor(rand() * spinePalette.length)];
            bctx.fillRect(x, sy, stackW, bh - 1);
            bctx.fillStyle = 'rgba(218, 178, 96, 0.55)';
            bctx.fillRect(x + 4, sy + bh * 0.45, stackW - 8, 1.5);
          }
          x += stackW + 4;
          continue;
        }

        const bw = Math.round(10 + rand() * 14);
        const bh = Math.round(innerH * (0.64 + rand() * 0.30));
        if (x + bw > bx1 - 2) break;
        const by = innerBot - bh;
        const col = spinePalette[Math.floor(rand() * spinePalette.length)];

        // Spine body with rounded cylindrical shading
        const sGrad = bctx.createLinearGradient(x, 0, x + bw, 0);
        sGrad.addColorStop(0, 'rgba(0,0,0,0.45)');
        sGrad.addColorStop(0.28, col);
        sGrad.addColorStop(0.65, col);
        sGrad.addColorStop(1, 'rgba(0,0,0,0.55)');
        bctx.fillStyle = col;
        bctx.fillRect(x, by, bw, bh);
        bctx.fillStyle = sGrad;
        bctx.fillRect(x, by, bw, bh);

        // Embossed gold spine bands & title plates
        if (rand() < 0.72) {
          bctx.fillStyle = 'rgba(222, 180, 92, 0.55)';
          bctx.fillRect(x + 1, by + Math.round(bh * 0.14), bw - 2, 2);
          bctx.fillRect(x + 1, by + Math.round(bh * 0.22), bw - 2, 1.5);
          bctx.fillRect(x + 1, by + Math.round(bh * 0.80), bw - 2, 2);
          if (bw >= 13 && rand() < 0.55) {
            bctx.fillStyle = 'rgba(205, 165, 88, 0.35)';
            bctx.fillRect(x + 3, by + Math.round(bh * 0.30), bw - 6, Math.round(bh * 0.22));
          }
        }
        // Subtle dark crease between adjacent books
        bctx.fillStyle = 'rgba(8, 4, 2, 0.75)';
        bctx.fillRect(x + bw - 1, by, 1.5, bh);
        x += bw + (rand() < 0.14 ? 2 : 0);
      }

      // Soft top ambient-occlusion shadow cast by the shelf above
      const aoGrad = bctx.createLinearGradient(0, innerTop, 0, innerTop + 26);
      aoGrad.addColorStop(0, 'rgba(6, 3, 1, 0.72)');
      aoGrad.addColorStop(1, 'rgba(6, 3, 1, 0)');
      bctx.fillStyle = aoGrad;
      bctx.fillRect(bx0, innerTop, bx1 - bx0, 26);
    }

    // Thick carved dark-mahogany horizontal shelf plank
    const shGrad = bctx.createLinearGradient(0, innerBot, 0, yBot);
    shGrad.addColorStop(0, '#5a361f');
    shGrad.addColorStop(0.28, '#3f2414');
    shGrad.addColorStop(1, '#201109');
    bctx.fillStyle = shGrad;
    bctx.fillRect(0, innerBot, bsSize, shelfThick);
  }

  // Vertical mahogany bookcase stiles framing the 4 bays
  for (let c = 0; c <= bayCols; c++) {
    const px = Math.round(c * bayW);
    const pGrad = bctx.createLinearGradient(px - 10, 0, px + 10, 0);
    pGrad.addColorStop(0, '#22120a');
    pGrad.addColorStop(0.5, '#52311b');
    pGrad.addColorStop(1, '#1d0f08');
    bctx.fillStyle = pGrad;
    bctx.fillRect(px - 10, 0, 20, bsSize);
  }

  const bookshelfAlbedo = new THREE.CanvasTexture(bsCanvas);
  bookshelfAlbedo.colorSpace = THREE.SRGBColorSpace;
  bookshelfAlbedo.wrapS = THREE.RepeatWrapping;
  bookshelfAlbedo.wrapT = THREE.RepeatWrapping;
  bookshelfAlbedo.anisotropy = 8;

  const bookshelfEmissive = new THREE.CanvasTexture(emCanvas);
  bookshelfEmissive.colorSpace = THREE.SRGBColorSpace;
  bookshelfEmissive.wrapS = THREE.RepeatWrapping;
  bookshelfEmissive.wrapT = THREE.RepeatWrapping;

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

  // Perspective recessed side bookcases lining the inner cozy parlor
  const aRand = makePrng(40933);
  const drawSideRack = (x0: number, x1: number) => {
    actx.fillStyle = '#1b0f08';
    actx.fillRect(x0, 95, x1 - x0, 295);
    for (let s = 0; s < 6; s++) {
      const sy = 110 + s * 46;
      actx.fillStyle = '#382012';
      actx.fillRect(x0, sy + 34, x1 - x0, 5);
      let bx = x0 + 4;
      while (bx < x1 - 8) {
        const bw = Math.round(7 + aRand() * 9);
        const bh = Math.round(22 + aRand() * 10);
        actx.fillStyle = spinePalette[Math.floor(aRand() * spinePalette.length)];
        actx.fillRect(bx, sy + 34 - bh, bw, bh);
        bx += bw + 1;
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

  cachedLibTex = {
    bookshelfAlbedo,
    bookshelfEmissive,
    floorAlbedo,
    rugAlbedo,
    windowAlbedo,
    windowEmissive,
    alcoveAlbedo,
    openBookAlbedo,
    glowSprite,
  };
  return cachedLibTex;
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
  private dustPoints: THREE.Points | null = null;
  private dustBasePos: Float32Array | null = null;
  private roomSafeMaxDist = 24.0;

  private builtKey = '';

  constructor() {
    this.root.name = 'CozyLibraryScenery';
    this.root.visible = false;
  }

  public getRoomSafeMaxDist(): number {
    return this.roomSafeMaxDist;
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
    this.dustPoints = null;
    this.dustBasePos = null;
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
        color: '#341c12',
        roughness: 0.44,
        metalness: 0.06,
        envMap,
        envMapIntensity: 0.65,
      }),
    );
    const greenLeafMat = this.trackMat(
      new THREE.MeshLambertMaterial({ color: '#2b5329', side: THREE.DoubleSide }),
    );
    const lightLeafMat = this.trackMat(
      new THREE.MeshLambertMaterial({ color: '#427337', side: THREE.DoubleSide }),
    );
    const terracottaMat = this.trackMat(
      new THREE.MeshLambertMaterial({ color: '#7d442b' }),
    );
    const ceramicMugMat = this.trackMat(
      new THREE.MeshStandardMaterial({ color: '#3b4f4a', roughness: 0.28, metalness: 0.05, envMap, envMapIntensity: 0.6 }),
    );
    const lampShadeMat = this.trackMat(
      new THREE.MeshStandardMaterial({
        color: '#1b6d4a',
        emissive: '#34a86e',
        emissiveIntensity: 0.65,
        roughness: 0.25,
        metalness: 0.05,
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
    const ceilY = tableTopY + Math.max(17.5, Math.max(tableW, tableD) * 0.65);
    const roomHalfW = Math.max(22.5, tableW * 0.5 + 12.0);
    const roomHalfD = Math.max(20.5, tableD * 0.5 + 11.0);
    this.roomSafeMaxDist = Math.min(roomHalfW, roomHalfD) * 0.90;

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
    // 2. COZY TABLETOP PROPS (Dynamically Placed Outside Active Board Bounds!)
    // =========================================================================
    // Safe margin outside the diorama's perimeter frame (diorama frames extend ~0.6m past W/2, H/2)
    const bxEdge = boardW * 0.5 + 2.05;
    const bzEdge = boardH * 0.5 + 1.75;
    const txMax = tableW * 0.5 - 1.15;
    const tzMax = tableD * 0.5 - 1.05;
    const px = Math.min(txMax, bxEdge + 0.75);
    const pz = Math.min(tzMax, bzEdge + 0.65);

    const flameGeo = this.trackGeo(new THREE.ConeGeometry(0.055, 0.20, 7));
    flameGeo.translate(0, 0.10, 0);

    const addCandlestick = (cx: number, cz: number, stemH: number, candleH: number, candleR = 0.09, withBrassHolder = true) => {
      let baseTopY = tableTopY;
      if (withBrassHolder) {
        const base = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.18, 0.28, 0.08, 12)), brassMat);
        base.position.set(cx, tableTopY + 0.04, cz);
        addStatic(base);
        const stem = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.055, 0.09, stemH, 10)), brassMat);
        stem.position.set(cx, tableTopY + 0.08 + stemH * 0.5, cz);
        addStatic(stem);
        const cup = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(candleR * 1.45, candleR * 0.7, 0.09, 10)), brassMat);
        cup.position.set(cx, tableTopY + 0.08 + stemH + 0.04, cz);
        addStatic(cup);
        baseTopY = tableTopY + 0.08 + stemH + 0.08;
      }
      const candle = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(candleR * 0.94, candleR, candleH, 10)), waxMat);
      candle.position.set(cx, baseTopY + candleH * 0.5, cz);
      addStatic(candle);

      const wickY = baseTopY + candleH;
      const flame = new THREE.Mesh(flameGeo, flameMat);
      flame.position.set(cx, wickY + 0.02, cz);
      this.root.add(flame);

      const halo = new THREE.Sprite(haloMat);
      const hScale = 1.05 + candleR * 3.8;
      halo.position.set(cx, wickY + 0.16, cz);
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

    const addBookStack = (sx: number, sz: number, count: number, baseY = tableTopY, scale = 1.0) => {
      let y = baseY;
      for (let i = 0; i < count; i++) {
        const bw = (1.18 - i * 0.04 + (rand() - 0.5) * 0.14) * scale;
        const bd = (0.86 - i * 0.03 + (rand() - 0.5) * 0.10) * scale;
        const bh = (0.14 + rand() * 0.07) * scale;
        const yaw = (rand() - 0.5) * 0.34;
        const mat = bookMats[Math.floor(rand() * bookMats.length)];
        const grp = new THREE.Group();
        grp.position.set(sx + (rand() - 0.5) * 0.08 * scale, y + bh * 0.5, sz + (rand() - 0.5) * 0.08 * scale);
        grp.rotation.y = yaw;
        const cover = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(bw, bh, bd)), mat);
        grp.add(cover);
        // Cream parchment page block inset slightly from cover edges
        const pages = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(bw - 0.05 * scale, bh * 0.74, bd - 0.05 * scale)), pageMat);
        pages.position.x = 0.02 * scale;
        grp.add(pages);
        // Gold spine band
        const band = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.02 * scale, bh * 0.84, bd * 0.16)), brassMat);
        band.position.set(-bw * 0.5 - 0.005, 0, 0);
        grp.add(band);
        addStatic(grp);
        y += bh;
      }
      return y;
    };

    // A) Back-Left Corner: Vintage Brass & Emerald-Glass Banker's Lamp + Tall Book Stack + Inkwell/Quill + Candles!
    {
      const lx = -px - 0.10;
      const lz = -pz + 0.05;
      const lampGrp = new THREE.Group();
      lampGrp.position.set(lx, tableTopY, lz);
      lampGrp.rotation.y = 0.65;
      const lBase = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.36, 0.46, 0.14, 14)), brassMat);
      lBase.position.y = 0.07;
      lampGrp.add(lBase);
      const lStem = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.07, 0.09, 1.55, 10)), brassMat);
      lStem.position.y = 0.85;
      lampGrp.add(lStem);
      const lArm = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.045, 0.05, 0.62, 8)), brassMat);
      lArm.position.set(0.20, 1.62, 0);
      lArm.rotation.z = -0.68;
      lampGrp.add(lArm);
      const lShade = new THREE.Mesh(
        this.trackGeo(new THREE.CylinderGeometry(0.28, 0.52, 0.36, 12, 1, false, 0, Math.PI * 1.45)),
        lampShadeMat,
      );
      lShade.position.set(0.36, 1.56, 0);
      lShade.rotation.z = -0.30;
      lShade.rotation.y = Math.PI * 0.78;
      lampGrp.add(lShade);
      const lBulb = new THREE.Mesh(this.trackGeo(new THREE.SphereGeometry(0.11, 8, 8)), warmBulbMat);
      lBulb.position.set(0.36, 1.46, 0);
      lampGrp.add(lBulb);
      const lHalo = new THREE.Sprite(haloMat);
      lHalo.position.set(0.36, 1.44, 0);
      lHalo.scale.set(2.4, 2.4, 1);
      lampGrp.add(lHalo);
      addStatic(lampGrp);

      // Tall antique leather book stack + brass inkwell & curved feather quill!
      addBookStack(-px + 1.25, -pz - 0.10, 5, tableTopY, 1.05);
      const inkX = -px + 2.35;
      const inkZ = -pz + 0.18;
      const inkBase = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.38, 0.08, 0.32)), darkMahoganyMat);
      inkBase.position.set(inkX, tableTopY + 0.04, inkZ);
      addStatic(inkBase);
      const inkPot = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.09, 0.11, 0.16, 10)), brassMat);
      inkPot.position.set(inkX, tableTopY + 0.14, inkZ);
      addStatic(inkPot);
      const quill = new THREE.Mesh(this.trackGeo(new THREE.ConeGeometry(0.09, 0.78, 5)), pageMat);
      quill.scale.set(0.28, 1.0, 1.0);
      quill.position.set(inkX + 0.12, tableTopY + 0.54, inkZ - 0.04);
      quill.rotation.z = -0.34;
      addStatic(quill);

      // Pair of tall brass candlesticks beside back-left books
      addCandlestick(-px - 0.25, -pz + 1.35, 0.58, 0.62, 0.085, true);
      addCandlestick(-px + 0.32, -pz + 1.70, 0.34, 0.44, 0.075, true);
    }

    // B) Back-Right Corner: Twin Tall Brass Candlesticks + Potted Tabletop Trailing Fern + Stacked Tomes!
    {
      addCandlestick(px - 0.10, -pz - 0.15, 0.66, 0.68, 0.09, true);
      addCandlestick(px - 0.65, -pz - 0.40, 0.42, 0.48, 0.08, true);
      addCandlestick(px + 0.28, -pz + 0.28, 0.0, 0.34, 0.11, false);
      addBookStack(px - 1.85, -pz - 0.22, 4, tableTopY, 1.0);

      // Lush Potted Tabletop Fern in terracotta pot
      const potX = px + 0.15;
      const potZ = -pz + 1.45;
      const pot = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.38, 0.26, 0.52, 10)), terracottaMat);
      pot.position.set(potX, tableTopY + 0.26, potZ);
      addStatic(pot);
      const frondGeo = this.trackGeo(new THREE.ConeGeometry(0.18, 0.92, 4));
      for (let f = 0; f < 11; f++) {
        const ang = (f / 11) * Math.PI * 2 + rand() * 0.25;
        const frond = new THREE.Mesh(frondGeo, f % 2 === 0 ? greenLeafMat : lightLeafMat);
        frond.scale.set(0.8, 1.0, 0.25);
        frond.position.set(potX + Math.cos(ang) * 0.34, tableTopY + 0.58 + (f % 3) * 0.10, potZ + Math.sin(ang) * 0.34);
        frond.rotation.y = -ang;
        frond.rotation.z = -0.82 - rand() * 0.35;
        addStatic(frond);
      }
    }

    // C) Right Flank: Open Illuminated Antique Folio Tome (with printed calligraphy & celestial map!) + Tea Mug!
    {
      const ox = px + 0.05;
      const oz = 0.65;
      const openGrp = new THREE.Group();
      openGrp.position.set(ox, tableTopY, oz);
      openGrp.rotation.y = -0.42;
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

      // Cozy Ceramic Tea Mug on Brass Coaster at front-right corner
      const mugX = px - 0.25;
      const mugZ = pz - 0.55;
      const coaster = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.28, 0.30, 0.03, 12)), brassMat);
      coaster.position.set(mugX, tableTopY + 0.015, mugZ);
      addStatic(coaster);
      const mug = new THREE.Mesh(this.trackGeo(new THREE.CylinderGeometry(0.20, 0.18, 0.38, 12)), ceramicMugMat);
      mug.position.set(mugX, tableTopY + 0.21, mugZ);
      addStatic(mug);
      const handle = new THREE.Mesh(this.trackGeo(new THREE.TorusGeometry(0.11, 0.028, 6, 10, Math.PI)), ceramicMugMat);
      handle.position.set(mugX + 0.18, tableTopY + 0.21, mugZ);
      handle.rotation.z = -Math.PI * 0.5;
      addStatic(handle);
    }

    // D) Front-Left Outer Corner: Short Pillar Candle Cluster & Small Stacked Notebooks (kept low so sightlines stay open!)
    {
      addCandlestick(-px - 0.20, pz - 0.50, 0.22, 0.38, 0.09, true);
      addCandlestick(-px + 0.24, pz - 0.18, 0.0, 0.26, 0.095, false);
      addBookStack(-px - 0.10, 0.55, 3, tableTopY, 0.92);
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

    // Carved Tufted Dark-Leather Wingback Library Armchairs (straight from dark-academia inspiration!)
    const addWingbackChair = (cx: number, cz: number, yaw: number) => {
      const grp = new THREE.Group();
      grp.position.set(cx, floorY, cz);
      grp.rotation.y = yaw;
      // 4 carved wooden chair legs
      const cLegGeo = this.trackGeo(new THREE.CylinderGeometry(0.18, 0.12, 1.9, 8));
      for (const sx of [-1.45, 1.45]) {
        for (const sz of [-1.35, 1.35]) {
          const cl = new THREE.Mesh(cLegGeo, darkMahoganyMat);
          cl.position.set(sx, 0.95, sz);
          grp.add(cl);
        }
      }
      // Deep seat cushion & mahogany apron
      const seat = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(3.4, 1.15, 3.3)), leatherChairMat);
      seat.position.set(0, 2.35, 0);
      grp.add(seat);
      // High tufted backrest + mahogany carved crest
      const back = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(3.4, 4.9, 0.95)), leatherChairMat);
      back.position.set(0, 4.95, -1.28);
      back.rotation.x = -0.09;
      grp.add(back);
      const crest = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(3.65, 0.55, 0.45)), darkMahoganyMat);
      crest.position.set(0, 7.55, -1.48);
      grp.add(crest);
      // Rolled leather armrests & curved side wings
      for (const sx of [-1, 1]) {
        const arm = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.68, 1.55, 3.2)), leatherChairMat);
        arm.position.set(sx * 1.55, 3.25, -0.05);
        grp.add(arm);
        const wing = new THREE.Mesh(this.trackGeo(new THREE.BoxGeometry(0.45, 3.1, 1.25)), leatherChairMat);
        wing.position.set(sx * 1.56, 5.45, -0.82);
        grp.add(wing);
      }
      addStatic(grp);
    };
    addWingbackChair(tableW * 0.5 + 3.2, -tableD * 0.30, -Math.PI * 0.62);
    addWingbackChair(-tableW * 0.5 - 3.4, -tableD * 0.15, Math.PI * 0.58);

    // =========================================================================
    // 4. FLOOR-TO-CEILING BACKLIT MAHOGANY BOOKCASE WALLS (360° STUDY!)
    // =========================================================================
    const wallH = ceilY - floorY;
    const wallMidY = (floorY + ceilY) * 0.5;
    const bsMatNS = this.trackMat(
      new THREE.MeshStandardMaterial({
        map: tex.bookshelfAlbedo,
        emissiveMap: tex.bookshelfEmissive,
        emissive: '#ffb85c',
        emissiveIntensity: 0.72,
        roughness: 0.76,
        metalness: 0.02,
      }),
    );
    // Cloned repeat textures for crisp proportional bookshelves on all 4 walls (tracked for zero-leak disposal!)
    const wallRowsRep = Math.max(2, Math.round(wallH / 10.5));
    const bsTexNS = this.trackTex(tex.bookshelfAlbedo.clone());
    bsTexNS.needsUpdate = true;
    bsTexNS.repeat.set(Math.max(3, Math.round((roomHalfW * 2) / 10)), wallRowsRep);
    const bsEmNS = this.trackTex(tex.bookshelfEmissive.clone());
    bsEmNS.needsUpdate = true;
    bsEmNS.repeat.copy(bsTexNS.repeat);
    bsMatNS.map = bsTexNS;
    bsMatNS.emissiveMap = bsEmNS;

    const bsMatEW = bsMatNS.clone();
    this.trackMat(bsMatEW);
    const bsTexEW = this.trackTex(tex.bookshelfAlbedo.clone());
    bsTexEW.needsUpdate = true;
    bsTexEW.repeat.set(Math.max(3, Math.round((roomHalfD * 2) / 10)), wallRowsRep);
    const bsEmEW = this.trackTex(tex.bookshelfEmissive.clone());
    bsEmEW.needsUpdate = true;
    bsEmEW.repeat.copy(bsTexEW.repeat);
    bsMatEW.map = bsTexEW;
    bsMatEW.emissiveMap = bsEmEW;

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

      // Cozy Floor Piles of Antique Books stacked near bookshelves (wizarding bookshop charm!)
      addBookStack(-roomHalfW + 2.8, -roomHalfD + 3.2, 8, floorY, 1.55);
      addBookStack(-roomHalfW + 4.4, -roomHalfD + 2.4, 6, floorY, 1.45);
      addBookStack(roomHalfW - 3.2, -roomHalfD + 3.5, 9, floorY, 1.60);
      addBookStack(roomHalfW - 3.0, 4.5, 7, floorY, 1.50);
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
    addCandleLight(0, tableTopY + 6.5, -roomHalfD + 5.0, '#ffae4f', 18.0, 38);

    // =========================================================================
    // 9. DRIFTING GOLDEN LIBRARY DUST MOTES (1 Single Points Draw Call!)
    // =========================================================================
    const moteCount = 72;
    const pos = new Float32Array(moteCount * 3);
    const basePos = new Float32Array(moteCount * 3);
    for (let i = 0; i < moteCount; i++) {
      const mx = (rand() - 0.5) * (tableW + 10);
      const my = tableTopY + 0.8 + rand() * 8.5;
      const mz = (rand() - 0.5) * (tableD + 10);
      pos[i * 3] = mx;
      pos[i * 3 + 1] = my;
      pos[i * 3 + 2] = mz;
      basePos[i * 3] = mx;
      basePos[i * 3 + 1] = my;
      basePos[i * 3 + 2] = mz;
    }
    const dustGeo = this.trackGeo(new THREE.BufferGeometry());
    dustGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const dustMat = this.trackMat(
      new THREE.PointsMaterial({
        map: tex.glowSprite,
        color: '#ffd98a',
        size: 0.26,
        transparent: true,
        opacity: 0.42,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    const dust = new THREE.Points(dustGeo, dustMat);
    this.root.add(dust);
    this.dustPoints = dust;
    this.dustBasePos = basePos;
  }

  /** Gentle organic candlelight flicker & lazily drifting dust motes (~0.02ms/frame). */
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

    if (this.dustPoints && this.dustBasePos) {
      const attr = this.dustPoints.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const count = arr.length / 3;
      for (let i = 0; i < count; i++) {
        const bx = this.dustBasePos[i * 3];
        const by = this.dustBasePos[i * 3 + 1];
        const bz = this.dustBasePos[i * 3 + 2];
        const p = i * 0.73;
        arr[i * 3] = bx + Math.sin(elapsedSec * 0.22 + p) * 0.55;
        arr[i * 3 + 1] = by + Math.sin(elapsedSec * 0.31 + p * 1.3) * 0.35;
        arr[i * 3 + 2] = bz + Math.cos(elapsedSec * 0.19 + p * 0.9) * 0.55;
      }
      attr.needsUpdate = true;
    }
  }
}
