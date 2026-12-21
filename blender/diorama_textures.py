"""
Studio-grade procedural PBR texture synthesizer for Hero Tabletop Full-3D Dioramas.
Generates high-resolution (112 px/tile = 1568x1120 / 1568x1568) site-specific Albedo,
Tangent-Space Normal (OpenGL +Y), Roughness, and Emissive maps for:
  - The Savage Land (mossy jungle soil, cracked Mayan limestone flagstones, volcanic lava plasma, cliffs)
  - Sakaar Grandmaster's Arena (wind-rippled gladiator sand pit, pitted travertine blocks, sand drifts, bronze)
  - The Raft: Super-Prison (brushed riveted steel deck plates, diamond tread, hazard corridors, crimson cell light spill)

Also exports compact 784px JPEG textures to `blender/mobile_meshes/diorama_*_mob.jpg`
for full WebGL2 texture parity on the standalone Mobile edition!
"""
import math
import os
import time
import numpy as np
from PIL import Image, ImageFilter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")
MOBILE_DIR = os.path.join(SCRIPT_DIR, "mobile_meshes")


# =============================================================================
# VECTORIZED SEAMLESS NOISE, VORONOI, ASHLAR MASONRY & NORMAL-MAP PRIMITIVES
# =============================================================================

def _fade(t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def value_noise_periodic(h, w, cy, cx, seed=0):
    """Smooth C2 periodic value noise of shape (h, w) with (cy, cx) base lattice cells."""
    rng = np.random.default_rng(seed)
    grid = rng.random((cy, cx), dtype=np.float32)

    ys = np.linspace(0.0, cy, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, cx, w, endpoint=False, dtype=np.float32)

    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = _fade(ys - yi)[:, None]
    xf = _fade(xs - xi)[None, :]

    y0 = yi % cy
    y1 = (y0 + 1) % cy
    x0 = xi % cx
    x1 = (x0 + 1) % cx

    v00 = grid[np.ix_(y0, x0)]
    v10 = grid[np.ix_(y0, x1)]
    v01 = grid[np.ix_(y1, x0)]
    v11 = grid[np.ix_(y1, x1)]

    top = v00 + xf * (v10 - v00)
    bot = v01 + xf * (v11 - v01)
    return top + yf * (bot - top)


def tileable_fbm(h, w, base_y, base_x, octaves=5, persistence=0.52, lacunarity=2.0, seed=0):
    """Multi-octave seamless FBM normalized cleanly into [0, 1]."""
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    amp_sum = 0.0
    cy, cx = float(base_y), float(base_x)
    for oct_i in range(octaves):
        ny = max(2, int(round(cy)))
        nx = max(2, int(round(cx)))
        acc += amp * value_noise_periodic(h, w, ny, nx, seed=seed + oct_i * 97 + 13)
        amp_sum += amp
        amp *= persistence
        cy *= lacunarity
        cx *= lacunarity
    return acc / max(1e-6, amp_sum)


def directional_brushed_noise(h, w, horiz=True, seed=0):
    """Fine anisotropic brushed-metal grain."""
    if horiz:
        n1 = tileable_fbm(h, w, 128, 12, octaves=3, persistence=0.55, seed=seed)
        n2 = tileable_fbm(h, w, 256, 28, octaves=2, persistence=0.5, seed=seed + 51)
    else:
        n1 = tileable_fbm(h, w, 12, 128, octaves=3, persistence=0.55, seed=seed)
        n2 = tileable_fbm(h, w, 28, 256, octaves=2, persistence=0.5, seed=seed + 51)
    return 0.62 * n1 + 0.38 * n2


def voronoi_periodic(h, w, cy, cx, jitter=0.82, seed=0, warp_y=None, warp_x=None):
    """
    Fast vectorized 3x3 periodic Voronoi cellular pattern.
    Returns (f1, edge_dist = f2 - f1, cell_hash in [0,1]).
    """
    rng = np.random.default_rng(seed)
    off_y = 0.5 + (rng.random((cy, cx), dtype=np.float32) - 0.5) * jitter
    off_x = 0.5 + (rng.random((cy, cx), dtype=np.float32) - 0.5) * jitter
    cell_val = rng.random((cy, cx), dtype=np.float32)

    py = np.linspace(0.0, cy, h, endpoint=False, dtype=np.float32)[:, None]
    px = np.linspace(0.0, cx, w, endpoint=False, dtype=np.float32)[None, :]
    if warp_y is not None:
        py = (py + warp_y) % cy
    if warp_x is not None:
        px = (px + warp_x) % cx

    iy = np.floor(py).astype(np.int32)
    ix = np.floor(px).astype(np.int32)

    f1 = np.full((h, w), 1e9, dtype=np.float32)
    f2 = np.full((h, w), 1e9, dtype=np.float32)
    cid = np.zeros((h, w), dtype=np.float32)

    for dy in (-1, 0, 1):
        ny = (iy + dy) % cy
        for dx in (-1, 0, 1):
            nx = (ix + dx) % cx
            cy_pt = (iy + dy) + off_y[ny, nx]
            cx_pt = (ix + dx) + off_x[ny, nx]
            d2 = (cy_pt - py) ** 2 + (cx_pt - px) ** 2
            closer1 = d2 < f1
            closer2 = (~closer1) & (d2 < f2)
            f2 = np.where(closer1, f1, np.where(closer2, d2, f2))
            f1 = np.where(closer1, d2, f1)
            cid = np.where(closer1, cell_val[ny, nx], cid)

    f1 = np.sqrt(np.maximum(0.0, f1))
    f2 = np.sqrt(np.maximum(0.0, f2))
    return f1, (f2 - f1), cid


def ashlar_flagstones(h, w, rows, cols, warp_amt=0.065, mortar_w=0.048, seed=0):
    """
    Crisp hand-chiseled rectangular ashlar masonry/flagstone blocks with subtle organic
    weathered edge chipping (block-local warp, never wiggly!), beveled stone edges,
    recessed mortar joints, and unique per-block tone hash.
    Returns (block_height [0..1], mortar_mask [0..1], block_hash [0..1]).
    """
    wy = (tileable_fbm(h, w, max(8, rows * 2), max(8, cols * 2), octaves=3, seed=seed + 11) - 0.5) * 2.0 * warp_amt
    wx = (tileable_fbm(h, w, max(8, rows * 2), max(8, cols * 2), octaves=3, seed=seed + 29) - 0.5) * 2.0 * warp_amt

    py = (np.linspace(0.0, rows, h, endpoint=False, dtype=np.float32)[:, None] + wy) % rows
    px_base = np.linspace(0.0, cols, w, endpoint=False, dtype=np.float32)[None, :] + wx

    row_id = np.floor(py).astype(np.int32) % rows
    rng = np.random.default_rng(seed)
    row_shift = rng.uniform(0.32, 0.68, size=(rows,)).astype(np.float32)
    row_shift[0::2] = 0.0

    px = (px_base + row_shift[row_id]) % cols
    col_id = np.floor(px).astype(np.int32) % cols

    fy = py - np.floor(py)
    fx = px - np.floor(px)

    dy = np.minimum(fy, 1.0 - fy)
    dx = np.minimum(fx, 1.0 - fx)
    aspect = float(rows) / max(1.0, float(cols))
    edge = np.minimum(dy, dx * min(1.35, max(0.75, aspect)))

    # Crisp beveled stone shoulder + recessed mortar seam
    block_h = np.clip((edge - mortar_w * 0.42) / (mortar_w * 1.65), 0.0, 1.0)
    block_h = block_h * block_h * (3.0 - 2.0 * block_h)
    mortar = 1.0 - np.clip((edge - mortar_w * 0.24) / (mortar_w * 0.68), 0.0, 1.0)

    hash_tbl = rng.random((rows, cols), dtype=np.float32)
    bhash = hash_tbl[row_id, col_id]
    return block_h, mortar, bhash


def blur_2d(arr, radius_px):
    """Fast smooth Gaussian blur on float32 2D array via PIL."""
    if radius_px <= 0.2:
        return arr
    mn, mx = float(arr.min()), float(arr.max())
    if mx - mn < 1e-6:
        return arr.copy()
    norm = np.clip((arr - mn) / (mx - mn) * 255.0, 0.0, 255.0).astype(np.uint8)
    im = Image.fromarray(norm, mode="L").filter(ImageFilter.GaussianBlur(radius=float(radius_px)))
    out = np.asarray(im, dtype=np.float32) / 255.0
    return out * (mx - mn) + mn


def height_to_normal(height, strength=3.2, periodic=False):
    """
    Convert scalar heightfield [0..1] to OpenGL/glTF tangent-space RGB Normal Map uint8 (H, W, 3).
    +X right (R>128), +Y up/North (G>128, since PIL py=0 is North/top), +Z out (B>128).
    """
    h = height.astype(np.float32)
    if periodic:
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    else:
        hp = np.pad(h, 1, mode="edge")
        dx = (hp[1:-1, 2:] - hp[1:-1, :-2]) * 0.5
        dy = (hp[2:, 1:-1] - hp[:-2, 1:-1]) * 0.5

    nx = -dx * strength
    ny = dy * strength  # +dy in PIL rows means slope rising toward North (-py) -> +G
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0.0, 255.0).astype(np.uint8)


def tile_grid_coords(W, H, px_per_tile):
    """Return (img_h, img_w, gx_f, gy_f, fx, fy) where gx_f in [0..W], gy_f in [0..H] (gy=0 is North/top!)."""
    img_w = W * px_per_tile
    img_h = H * px_per_tile
    gx_f = np.linspace(0.0, float(W), img_w, endpoint=False, dtype=np.float32)[None, :] + 0.5 / px_per_tile
    gy_f = np.linspace(0.0, float(H), img_h, endpoint=False, dtype=np.float32)[:, None] + 0.5 / px_per_tile
    fx = gx_f - np.floor(gx_f)
    fy = gy_f - np.floor(gy_f)
    return img_h, img_w, gx_f, gy_f, fx, fy


def make_tile_mask(W, H, px_per_tile, tiles_set, blur_px=0.0):
    """Create a sharp or softly feathered float32 mask for a set of (gx, gy) tiles."""
    m = np.zeros((H, W), dtype=np.float32)
    for gx, gy in tiles_set:
        if 0 <= gx < W and 0 <= gy < H:
            m[gy, gx] = 1.0
    im = Image.fromarray((m * 255.0).astype(np.uint8), mode="L").resize((W * px_per_tile, H * px_per_tile), Image.NEAREST)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    if blur_px > 0.2:
        arr = blur_2d(arr, blur_px)
    return arr


def add_radial_stamp(buf, gx_f, gy_f, cx, cy, rad_x, rad_y, strength):
    d2 = ((gx_f - cx) / max(0.05, rad_x)) ** 2 + ((gy_f - cy) / max(0.05, rad_y)) ** 2
    buf += strength * np.exp(-d2 * 2.2)


def rgb_from_hex(hex_str):
    s = hex_str.lstrip("#")
    return np.array([int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0], dtype=np.float32)


def lerp_rgb(c0, c1, t):
    t3 = np.clip(t, 0.0, 1.0)[..., None]
    return c0 * (1.0 - t3) + c1 * t3


def save_rgb_jpg(arr_01, path, quality=91):
    u8 = np.clip(arr_01 * 255.0, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, format="JPEG", quality=quality, subsampling=0)


def save_gray_jpg(arr_01, path, quality=90):
    u8 = np.clip(arr_01 * 255.0, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(u8, mode="L").save(path, format="JPEG", quality=quality)


def save_normal_png(u8_rgb, path):
    Image.fromarray(u8_rgb, mode="RGB").save(path, format="PNG", optimize=True)


def save_mobile_board_jpg(albedo_01, emissive_01, path, out_w, out_h, emissive_gain=0.95):
    """Combine board albedo + baked emissive glow into a crisp compact JPEG for Mobile WebGL2."""
    comp = np.clip(albedo_01 + emissive_01 * emissive_gain, 0.0, 1.0)
    u8 = np.clip(comp * 255.0, 0.0, 255.0).astype(np.uint8)
    im = Image.fromarray(u8, mode="RGB").resize((out_w, out_h), Image.Resampling.LANCZOS)
    im.save(path, format="JPEG", quality=84, optimize=True)


# =============================================================================
# 1. THE SAVAGE LAND (14x10) — PREHISTORIC JUNGLE, MAYAN STONE & MOLTEN LAVA
# =============================================================================

def generate_savage_land_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(mobile_dir, exist_ok=True)
    W, H, PPT = 14, 10, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    elevated = {(10, 1), (11, 1), (10, 2), (11, 2), (2, 7), (3, 7), (2, 8), (3, 8)}
    bridges = {(3, 4), (4, 4), (3, 5), (4, 5), (9, 4), (10, 4), (9, 5), (10, 5)}
    lava = {
        (0, 4), (1, 4), (2, 4), (0, 5), (1, 5),
        (5, 4), (6, 4), (7, 4), (8, 4), (5, 5), (6, 5), (7, 5), (8, 5),
        (11, 4), (12, 4), (13, 4), (11, 5), (12, 5), (13, 5),
    }
    roads = bridges | elevated | {
        (3, 3), (4, 3), (3, 6), (4, 6), (4, 7), (4, 8), (4, 9), (3, 9),
        (9, 3), (10, 3), (9, 6), (10, 6), (9, 1), (9, 2), (9, 0), (10, 0),
        (5, 3), (6, 3), (7, 3), (8, 3), (5, 6), (6, 6), (7, 6), (8, 6),
        (6, 8), (6, 9), (7, 0), (7, 1), (9, 7), (9, 8), (9, 9), (10, 7), (10, 8), (10, 9),
    }
    trex_bed = {(2, 1), (3, 1), (4, 1)}
    springs = {(1, 2), (12, 7)}
    megaliths = {(6, 2), (7, 7)}

    # Multi-scale organic noises
    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=101)
    n_med = tileable_fbm(img_h, img_w, 22, 30, octaves=4, seed=202)
    n_fine = tileable_fbm(img_h, img_w, 72, 98, octaves=3, seed=303)
    n_micro = tileable_fbm(img_h, img_w, 160, 220, octaves=2, seed=404)

    # ---- A. JUNGLE MOSS, FLOCKED TURF, LOAM SOIL & PEBBLE FLOOR ----
    c_moss_deep = rgb_from_hex("#2f4a1e")
    c_moss_mid = rgb_from_hex("#4d6e2c")
    c_moss_sun = rgb_from_hex("#73923c")
    c_soil = rgb_from_hex("#4e3e28")
    c_soil_dark = rgb_from_hex("#322719")
    c_leaf = rgb_from_hex("#87a446")

    # Crisp high-frequency tabletop diorama flocking grit (eliminates soft airbrush look!)
    rng_grit = np.random.default_rng(144)
    grit_hi = rng_grit.random((img_h, img_w), dtype=np.float32)
    grit_med = tileable_fbm(img_h, img_w, 260, 360, octaves=2, seed=409)

    turf = lerp_rgb(c_moss_deep, c_moss_mid, np.clip(n_macro * 1.12 + (n_med - 0.5) * 0.52, 0.0, 1.0))
    sun_patch = np.clip((n_macro * 0.65 + n_med * 0.55 - 0.40) * 2.2, 0.0, 1.0)
    turf = lerp_rgb(turf, c_moss_sun, sun_patch * 0.78)
    # Damp jungle loam soil patches & natural footpath wear
    soil_m = np.clip((0.50 - n_macro * 0.60 - n_med * 0.45) * 3.2, 0.0, 1.0)
    turf = lerp_rgb(turf, lerp_rgb(c_soil_dark, c_soil, n_fine), soil_m * 0.72)
    # Fine moss clover clumps & crisp flocked grass granules
    clover = np.clip((n_fine * 0.60 + grit_med * 0.55 - 0.60) * 4.8, 0.0, 1.0)
    turf = lerp_rgb(turf, c_leaf, clover * 0.48)
    turf *= (0.86 + 0.24 * grit_med + 0.08 * (grit_hi - 0.5))[..., None]
    # Tiny weathered limestone stepping pebbles scattered in dirt
    _, v_edge_peb, v_id_peb = voronoi_periodic(img_h, img_w, 60, 84, jitter=0.9, seed=111)
    pebble = ((v_id_peb > 0.89) & (v_edge_peb > 0.14)).astype(np.float32)
    pebble = blur_2d(pebble, 0.9)
    turf = lerp_rgb(turf, rgb_from_hex("#9c9278"), pebble * 0.45 * (0.45 + soil_m * 0.55))

    h_turf = 0.44 + n_med * 0.14 + grit_med * 0.18 + clover * 0.09 + pebble * 0.10 - soil_m * 0.06
    r_turf = 0.86 - clover * 0.05 + soil_m * 0.06

    # ---- B. WEATHERED CRACKED MAYAN LIMESTONE FLAGSTONES (Crisp cut ashlar pavers!) ----
    bh, mortar, bhash = ashlar_flagstones(img_h, img_w, H * 3, W * 2, warp_amt=0.055, mortar_w=0.045, seed=505)
    # Subtle rare hairline stone fractures (not dense black spiderwebs!)
    _, crack_e, _ = voronoi_periodic(
        img_h, img_w, H * 2, W * 2, jitter=0.88, seed=606,
        warp_y=(n_fine - 0.5) * 0.35, warp_x=(n_med - 0.5) * 0.35,
    )
    hairline = np.clip((0.022 - crack_e) / 0.022, 0.0, 1.0) * (n_macro > 0.54).astype(np.float32)

    c_stone_lt = rgb_from_hex("#cec3a0")
    c_stone_mid = rgb_from_hex("#b5aa88")
    c_stone_dk = rgb_from_hex("#948a6b")
    c_mortar = rgb_from_hex("#383224")

    stone_tone = np.clip(bhash * 0.58 + n_macro * 0.42 + (n_fine - 0.5) * 0.22, 0.0, 1.0)
    stone = lerp_rgb(c_stone_dk, c_stone_mid, np.clip(stone_tone * 1.4, 0.0, 1.0))
    stone = lerp_rgb(stone, c_stone_lt, np.clip((stone_tone - 0.46) * 1.85, 0.0, 1.0))
    # Crisp fine sandstone grit + subtle dark mineral flecks
    stone *= (0.89 + 0.18 * grit_med + 0.06 * (grit_hi - 0.5))[..., None]
    stone = lerp_rgb(stone, c_mortar, np.clip(mortar * 0.78 + hairline * 0.42, 0.0, 1.0))

    # Creeping emerald jungle moss growing naturally OUT of mortar joints & stone fractures!
    moss_bleed = blur_2d(np.clip(mortar * 1.35 + hairline * 0.65, 0.0, 1.0), 4.0)
    moss_in_cracks = np.clip((moss_bleed * 1.50) * (0.38 + n_med * 0.95) - 0.26, 0.0, 1.0)
    stone = lerp_rgb(stone, lerp_rgb(c_moss_deep, c_moss_sun, grit_med), moss_in_cracks * 0.84)

    h_stone = 0.32 + bh * 0.48 + (grit_med - 0.5) * 0.10 - hairline * 0.16 + moss_in_cracks * 0.06
    r_stone = 0.78 + mortar * 0.14 + hairline * 0.10 - (stone_tone * 0.06)

    # Blend stone causeways & temple/bridge decks seamlessly into jungle turf
    road_mask_soft = make_tile_mask(W, H, PPT, roads, blur_px=10.0)
    road_mask_hard = make_tile_mask(W, H, PPT, elevated | bridges, blur_px=2.0)
    road_blend = np.clip(np.maximum(road_mask_hard, (road_mask_soft - 0.12 + (n_med - 0.5) * 0.36) * 1.95), 0.0, 1.0)

    albedo = lerp_rgb(turf, stone, road_blend)
    height = h_turf * (1.0 - road_blend) + h_stone * road_blend
    rough = r_turf * (1.0 - road_blend) + r_stone * road_blend

    # ---- C. MAYAN TEMPLE DECKS: CARVED INSET STONE BORDER GROOVE ----
    for tx0, ty0 in [(10, 1), (2, 7)]:
        in_t = (gx_f >= tx0 + 0.08) & (gx_f <= tx0 + 1.92) & (gy_f >= ty0 + 0.08) & (gy_f <= ty0 + 1.92)
        in_mid = (gx_f >= tx0 + 0.18) & (gx_f <= tx0 + 1.82) & (gy_f >= ty0 + 0.18) & (gy_f <= ty0 + 1.82)
        in_grv = (gx_f >= tx0 + 0.14) & (gx_f <= tx0 + 1.86) & (gy_f >= ty0 + 0.14) & (gy_f <= ty0 + 1.86)
        border = in_t & ~in_mid
        groove = in_grv & ~in_mid
        albedo = np.where(border[..., None], np.clip(albedo * 1.08, 0.0, 1.0), albedo)
        albedo = np.where(groove[..., None], lerp_rgb(albedo, rgb_from_hex("#4a4331"), np.full((img_h, img_w), 0.52, dtype=np.float32)), albedo)
        height = np.where(groove, height - 0.14, height)

    # ---- D. T-REX EXCAVATION SAND/DUST PIT & THERMAL SPRING WET HALOS ----
    trex_m = make_tile_mask(W, H, PPT, trex_bed, blur_px=24.0)
    trex_dust = lerp_rgb(rgb_from_hex("#8d7956"), rgb_from_hex("#b59f77"), n_fine)
    albedo = lerp_rgb(albedo, trex_dust, np.clip(trex_m * 0.85 * (0.7 + n_med * 0.4), 0.0, 0.88))
    rough = rough * (1.0 - trex_m * 0.15) + 0.90 * (trex_m * 0.15)

    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    for sx, sy in springs:
        d = np.sqrt((gx_f - (sx + 0.5)) ** 2 + (gy_f - (sy + 0.5)) ** 2)
        wet_ring = np.exp(-((d - 0.35) ** 2) / 0.18)
        pool_glow = np.exp(-(d ** 2) / 0.16)
        albedo = lerp_rgb(albedo, rgb_from_hex("#2d3d3b"), np.clip(wet_ring * 0.55, 0.0, 0.65))
        albedo = lerp_rgb(albedo, rgb_from_hex("#22d3ee"), np.clip(pool_glow * 0.68, 0.0, 0.72))
        emissive += rgb_from_hex("#06b6d4")[None, None, :] * (pool_glow * 0.55)[..., None]
        rough = np.minimum(rough, 0.85 - wet_ring * 0.52 - pool_glow * 0.60)

    # ---- E. TACTICAL SQUARE MORTAR SEAMS (Crisp readability without looking flat!) ----
    edge_tile = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    tile_seam = 1.0 - np.clip((edge_tile - 0.012) / 0.022, 0.0, 1.0)
    # Subtle carved tile mortar seams (clean tactical readability!)
    seam_w = tile_seam * (0.44 + 0.46 * road_blend)
    albedo = lerp_rgb(albedo, rgb_from_hex("#262218"), seam_w * 0.58)
    height = height - seam_w * 0.24
    rough = np.clip(rough + seam_w * 0.12, 0.18, 0.98)

    # ---- F. BAKED CONTACT AO & LAVA CANYON WARM GLOW BOUNCE ----
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    for (mx, my) in megaliths:
        add_radial_stamp(ao, gx_f, gy_f, mx + 0.5, my + 0.5, 0.55, 0.55, 0.36)
    for (tx, ty) in trex_bed:
        add_radial_stamp(ao, gx_f, gy_f, tx + 0.5, ty + 0.5, 0.72, 0.52, 0.26)
    # Soft AO around temple footprints & bridges
    for (ex, ey) in elevated:
        add_radial_stamp(ao, gx_f, gy_f, ex + 0.5, ey + 0.5, 0.85, 0.85, 0.12)
    elev_hard = make_tile_mask(W, H, PPT, elevated, blur_px=2.0)
    ao = ao * (1.0 - elev_hard * 0.85)  # keep temple tops bright & sunlit!
    albedo *= (1.0 - np.clip(ao, 0.0, 0.45))[..., None]

    # Warm fiery lava bounce light glowing along canyon rims & bridge undersides!
    lava_mask = make_tile_mask(W, H, PPT, lava, blur_px=0.0)
    lava_rim_glow = blur_2d(lava_mask, 22.0) * (1.0 - lava_mask * 0.5)
    albedo = np.clip(albedo + rgb_from_hex("#ff5a14")[None, None, :] * (lava_rim_glow * 0.28)[..., None], 0.0, 1.0)
    emissive = np.clip(emissive + rgb_from_hex("#ea3c08")[None, None, :] * (lava_rim_glow * 0.24)[..., None], 0.0, 1.0)

    # ---- G. DEDICATED VOLCANIC MOLTEN LAVA CHASM PBR MAPS ----
    # Domain-warped fluid convection magma flowing East-West along the gorge!
    w1 = tileable_fbm(img_h, img_w, 8, 12, octaves=4, seed=701)
    w2 = tileable_fbm(img_h, img_w, 16, 26, octaves=4, seed=702)
    w3 = tileable_fbm(img_h, img_w, 42, 64, octaves=3, seed=703)

    # Flowing molten magma rivers + fractured dark cooling basalt crust islands
    flow = np.sin((gy_f * 2.6 + (w1 - 0.5) * 4.2 + (w2 - 0.5) * 1.8) * math.pi)
    flow_band = 1.0 - np.abs(flow)
    _, crust_edge, crust_id = voronoi_periodic(
        img_h, img_w, 16, 28, jitter=0.92, seed=709,
        warp_y=(w2 - 0.5) * 2.2, warp_x=(w1 - 0.5) * 2.6,
    )
    # Heat field: brightest in braided central currents & between crust fractures, darkest on basalt crust tops
    crust_plate = np.clip((crust_edge - 0.08) * 3.8, 0.0, 1.0) * np.clip((crust_id - 0.28) * 1.9, 0.0, 1.0)
    heat = np.clip(
        0.58 * (flow_band ** 1.35)
        + 0.42 * np.clip(1.0 - crust_edge * 3.2, 0.0, 1.0)
        + 0.28 * w3
        - 0.72 * crust_plate,
        0.0,
        1.0,
    )
    # Bank cooling: darker scorched obsidian near North/South canyon banks (gy near 4.0 and 6.0)
    bank_dist = np.minimum(np.abs(gy_f - 4.0), np.abs(gy_f - 6.0))
    bank_cool = np.clip((bank_dist - 0.06 + (w2 - 0.5) * 0.28) / 0.42, 0.0, 1.0)
    heat = np.clip(heat * (0.28 + 0.78 * bank_cool), 0.0, 1.0)

    c_crust = rgb_from_hex("#191210")
    c_crimson = rgb_from_hex("#7f1204")
    c_orange = rgb_from_hex("#f24508")
    c_gold = rgb_from_hex("#facc15")
    c_white = rgb_from_hex("#fff7cc")

    lava_rgb = lerp_rgb(c_crust, c_crimson, np.clip(heat * 3.2, 0.0, 1.0))
    lava_rgb = lerp_rgb(lava_rgb, c_orange, np.clip((heat - 0.24) * 2.6, 0.0, 1.0))
    lava_rgb = lerp_rgb(lava_rgb, c_gold, np.clip((heat - 0.58) * 3.2, 0.0, 1.0))
    lava_rgb = lerp_rgb(lava_rgb, c_white, np.clip((heat - 0.84) * 5.5, 0.0, 1.0))

    lava_em = np.clip(lava_rgb * np.clip((heat - 0.14) * 1.35, 0.0, 1.15)[..., None], 0.0, 1.0)
    lava_h = 0.25 + crust_plate * 0.55 + (1.0 - heat) * 0.15 + w3 * 0.08

    # Save Desktop Board & Lava PBR textures
    save_rgb_jpg(albedo, os.path.join(out_dir, "savage_board_albedo.jpg"), quality=91)
    save_normal_png(height_to_normal(height, strength=3.6), os.path.join(out_dir, "savage_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "savage_board_rough.jpg"), quality=88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "savage_board_emissive.jpg"), quality=88)

    save_rgb_jpg(lava_rgb, os.path.join(out_dir, "savage_lava_albedo.jpg"), quality=91)
    save_rgb_jpg(lava_em, os.path.join(out_dir, "savage_lava_emissive.jpg"), quality=91)
    save_normal_png(height_to_normal(lava_h, strength=4.0), os.path.join(out_dir, "savage_lava_normal.png"))

    # Mobile unified board JPEG (composite molten lava straight into lava tiles so Mobile lava looks IDENTICAL!)
    mob_alb = lerp_rgb(albedo, lava_rgb, lava_mask)
    mob_em = lerp_rgb(emissive, lava_em * 0.55, lava_mask)
    save_mobile_board_jpg(mob_alb, mob_em, os.path.join(mobile_dir, "diorama_savage_land_mob.jpg"), 784, 560, emissive_gain=0.85)

    # ---- H. SEAMLESS 512x512 MAYAN STONE WALL & SEDIMENTARY CLIFF PBR ----
    S = 512
    wbh, wmort, whash = ashlar_flagstones(S, S, 8, 5, warp_amt=0.055, mortar_w=0.06, seed=811)
    wn1 = tileable_fbm(S, S, 8, 8, octaves=4, seed=812)
    wn2 = tileable_fbm(S, S, 36, 36, octaves=3, seed=813)
    wcol = lerp_rgb(rgb_from_hex("#847b5f"), rgb_from_hex("#bfb593"), np.clip(whash * 0.65 + wn1 * 0.45, 0.0, 1.0))
    wcol *= (0.88 + 0.24 * wn2)[..., None]
    wcol = lerp_rgb(wcol, rgb_from_hex("#2d281d"), wmort * 0.85)
    # Moss draping along masonry crevices
    wmoss = np.clip((blur_2d(wmort, 5.0) * 1.3 + wn1 * 0.55 - 0.58) * 2.8, 0.0, 1.0)
    wcol = lerp_rgb(wcol, lerp_rgb(c_moss_deep, c_moss_sun, wn2), wmoss * 0.72)
    wh = 0.25 + wbh * 0.60 + (wn2 - 0.5) * 0.14
    wr = np.clip(0.80 + wmort * 0.15 - whash * 0.06, 0.55, 0.98)
    save_rgb_jpg(wcol, os.path.join(out_dir, "savage_stone_albedo.jpg"), quality=90)
    save_normal_png(height_to_normal(wh, strength=4.2, periodic=True), os.path.join(out_dir, "savage_stone_normal.png"))
    save_gray_jpg(wr, os.path.join(out_dir, "savage_stone_rough.jpg"), quality=88)

    # Sedimentary stratified cliff rock (512x512)
    cy_coord = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    cn1 = tileable_fbm(S, S, 10, 6, octaves=4, seed=821)
    cn2 = tileable_fbm(S, S, 32, 24, octaves=3, seed=822)
    strata = np.sin((cy_coord * 14.0 + (cn1 - 0.5) * 2.2) * math.pi) * 0.5 + 0.5
    _, cr_e, _ = voronoi_periodic(S, S, 10, 14, jitter=0.9, seed=823, warp_y=(cn2 - 0.5) * 1.4, warp_x=(cn1 - 0.5) * 1.4)
    cfissure = np.clip((0.06 - cr_e) / 0.06, 0.0, 1.0)
    ccol = lerp_rgb(rgb_from_hex("#4a3a2a"), rgb_from_hex("#997c58"), np.clip(strata * 0.72 + cn1 * 0.35, 0.0, 1.0))
    ccol = lerp_rgb(ccol, rgb_from_hex("#221a13"), cfissure * 0.75)
    ch = 0.22 + strata * 0.45 + cn2 * 0.22 - cfissure * 0.35
    save_rgb_jpg(ccol, os.path.join(out_dir, "savage_cliff_albedo.jpg"), quality=90)
    save_normal_png(height_to_normal(ch, strength=4.8, periodic=True), os.path.join(out_dir, "savage_cliff_normal.png"))
    save_gray_jpg(np.clip(0.86 + cfissure * 0.12 - strata * 0.06, 0.65, 0.98), os.path.join(out_dir, "savage_cliff_rough.jpg"), quality=88)

    # Seamless tileable Jungle Moss / Flocked Turf / Loam & Pebble rim texture (512x512, matches inner board 1:1!)
    tn_macro = tileable_fbm(S, S, 3, 3, octaves=4, seed=841)
    tn_med = tileable_fbm(S, S, 10, 10, octaves=4, seed=842)
    tn_fine = tileable_fbm(S, S, 34, 34, octaves=3, seed=843)
    tgrit_med = tileable_fbm(S, S, 96, 96, octaves=2, seed=844)
    tgrit_hi = np.random.default_rng(845).random((S, S), dtype=np.float32)

    rturf = lerp_rgb(c_moss_deep, c_moss_mid, np.clip(tn_macro * 1.12 + (tn_med - 0.5) * 0.52, 0.0, 1.0))
    rsun = np.clip((tn_macro * 0.65 + tn_med * 0.55 - 0.40) * 2.2, 0.0, 1.0)
    rturf = lerp_rgb(rturf, c_moss_sun, rsun * 0.78)
    rsoil = np.clip((0.50 - tn_macro * 0.60 - tn_med * 0.45) * 3.2, 0.0, 1.0)
    rturf = lerp_rgb(rturf, lerp_rgb(c_soil_dark, c_soil, tn_fine), rsoil * 0.72)
    rclover = np.clip((tn_fine * 0.60 + tgrit_med * 0.55 - 0.60) * 4.8, 0.0, 1.0)
    rturf = lerp_rgb(rturf, c_leaf, rclover * 0.48)
    rturf *= (0.86 + 0.24 * tgrit_med + 0.08 * (tgrit_hi - 0.5))[..., None]
    _, rv_edge, rv_id = voronoi_periodic(S, S, 24, 24, jitter=0.9, seed=846)
    rpeb = blur_2d(((rv_id > 0.89) & (rv_edge > 0.14)).astype(np.float32), 0.9)
    rturf = lerp_rgb(rturf, rgb_from_hex("#9c9278"), rpeb * 0.45 * (0.45 + rsoil * 0.55))
    rh = 0.44 + tn_med * 0.14 + tgrit_med * 0.18 + rclover * 0.09 + rpeb * 0.10 - rsoil * 0.06
    rr = np.clip(0.86 - rclover * 0.05 + rsoil * 0.06, 0.60, 0.98)
    save_rgb_jpg(rturf, os.path.join(out_dir, "savage_turf_albedo.jpg"), quality=90)
    save_normal_png(height_to_normal(rh, strength=3.6, periodic=True), os.path.join(out_dir, "savage_turf_normal.png"))
    save_gray_jpg(rr, os.path.join(out_dir, "savage_turf_rough.jpg"), quality=88)
    print("[TEX] Generated Savage Land PBR suite (1568x1120 + 512x512 walls/cliffs/turf + 784x560 mobile)")


# =============================================================================
# 2. SAKAAR GRANDMASTER'S ARENA (14x14) — TRAVERTINE, RIPPLED SAND & BRONZE
# =============================================================================

def generate_sakaar_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(mobile_dir, exist_ok=True)
    W, H, PPT = 14, 14, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    elev1 = {
        (2, 4), (2, 5), (2, 6), (2, 7), (2, 8), (2, 9),
        (1, 3), (1, 4), (1, 9), (1, 10),
        (11, 4), (11, 5), (11, 6), (11, 7), (11, 8), (11, 9),
        (12, 3), (12, 4), (12, 9), (12, 10),
    }
    elev2 = {(1, 5), (1, 6), (1, 7), (1, 8), (12, 5), (12, 6), (12, 7), (12, 8)}
    columns = {(4, 2), (9, 2), (4, 11), (9, 11)}
    chariots = {(5, 6), (8, 7)}
    pit_tiles = {
        (gx, gy) for gy in range(4, 10) for gx in range(4, 10)
        if not ((gx in (4, 9)) and (gy in (4, 9)))
    }

    n_macro = tileable_fbm(img_h, img_w, 7, 7, octaves=4, seed=201)
    n_med = tileable_fbm(img_h, img_w, 26, 26, octaves=4, seed=202)
    n_fine = tileable_fbm(img_h, img_w, 84, 84, octaves=3, seed=203)
    n_micro = tileable_fbm(img_h, img_w, 196, 196, octaves=2, seed=204)

    # ---- A. SUN-BAKED PITTED TRAVERTINE SANDSTONE PAVING (Crisp carved blocks!) ----
    rng_sg = np.random.default_rng(244)
    sand_grit = rng_sg.random((img_h, img_w), dtype=np.float32)
    grit_med = tileable_fbm(img_h, img_w, 280, 280, octaves=2, seed=249)

    bh, mortar, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.042, mortar_w=0.038, seed=210)
    _, crack_e, _ = voronoi_periodic(
        img_h, img_w, H * 2, W * 2, jitter=0.86, seed=215,
        warp_y=(n_fine - 0.5) * 0.28, warp_x=(n_med - 0.5) * 0.28,
    )
    hairline = np.clip((0.018 - crack_e) / 0.018, 0.0, 1.0) * (n_macro > 0.56).astype(np.float32)

    # Travertine pores (tiny wind-eroded horizontal pits)
    pores = np.clip((0.18 - tileable_fbm(img_h, img_w, 160, 72, octaves=2, seed=219)) * 6.5, 0.0, 1.0)

    c_trav_lt = rgb_from_hex("#e2bf84")
    c_trav_mid = rgb_from_hex("#cb9e60")
    c_trav_dk = rgb_from_hex("#ab7d45")
    c_mortar = rgb_from_hex("#5f4224")
    c_sand_lt = rgb_from_hex("#efd7a3")
    c_sand_mid = rgb_from_hex("#d9b574")
    c_sand_dk = rgb_from_hex("#be9353")

    st_t = np.clip(bhash * 0.56 + n_macro * 0.44 + (n_fine - 0.5) * 0.20, 0.0, 1.0)
    stone = lerp_rgb(c_trav_dk, c_trav_mid, np.clip(st_t * 1.42, 0.0, 1.0))
    stone = lerp_rgb(stone, c_trav_lt, np.clip((st_t - 0.46) * 1.85, 0.0, 1.0))
    stone *= (0.90 + 0.16 * grit_med + 0.06 * (sand_grit - 0.5) - 0.11 * pores)[..., None]
    stone = lerp_rgb(stone, c_mortar, np.clip(mortar * 0.72 + hairline * 0.42, 0.0, 1.0))

    # Wind-blown golden sand drifts settling inside mortar joints & corners!
    sand_drift = np.clip((blur_2d(mortar, 4.0) * 1.15 + n_macro * 0.65 - 0.52) * 2.1, 0.0, 1.0)
    stone = lerp_rgb(stone, lerp_rgb(c_sand_mid, c_sand_lt, grit_med), sand_drift * 0.50)

    h_stone = 0.36 + bh * 0.46 - pores * 0.11 - hairline * 0.15 + (grit_med - 0.5) * 0.07
    r_stone = 0.80 + mortar * 0.12 + pores * 0.08 - st_t * 0.05

    # ---- B. OCTAGONAL CENTRAL GLADIATOR SAND PIT (Crisp fine desert sand!) ----
    dx_c = np.abs(gx_f - 7.0)
    dy_c = np.abs(gy_f - 7.0)
    oct_d = np.maximum(np.maximum(dx_c, dy_c), (dx_c + dy_c) * 0.70710678)
    pit_mask = np.clip((2.96 - oct_d) / 0.07, 0.0, 1.0)

    # Subtle sunlit desert ripples + crisp fine sand sparkle + pebbles + chariot wheel ruts!
    ripples = np.sin((gx_f * 3.6 + gy_f * 1.8 + (n_macro - 0.5) * 3.6 + (n_med - 0.5) * 1.2) * math.pi) * 0.5 + 0.5
    rad_c = np.sqrt((gx_f - 7.0) ** 2 + (gy_f - 7.0) ** 2)
    ruts = (
        np.exp(-((rad_c - 1.54) ** 2) / 0.0045)
        + np.exp(-((rad_c - 1.88) ** 2) / 0.0050)
        + 0.60 * np.exp(-((rad_c - 2.38) ** 2) / 0.0065)
    )
    scuffs = np.clip((0.36 - n_med) * 2.8, 0.0, 1.0) * np.clip(1.0 - rad_c / 2.75, 0.0, 1.0)
    _, s_edge, s_id = voronoi_periodic(img_h, img_w, 90, 90, jitter=0.92, seed=228)
    s_peb = ((s_id > 0.92) & (s_edge > 0.14)).astype(np.float32)

    sand = lerp_rgb(c_sand_dk, c_sand_mid, np.clip(0.35 + n_macro * 0.45 + ripples * 0.24, 0.0, 1.0))
    sand = lerp_rgb(sand, c_sand_lt, np.clip(ripples * 0.34 + (n_fine - 0.35) * 0.42, 0.0, 1.0))
    sand *= (0.88 + 0.18 * grit_med + 0.11 * (sand_grit - 0.5))[..., None]
    sand = lerp_rgb(sand, rgb_from_hex("#a87d44"), np.clip(ruts * 0.36 + scuffs * 0.28, 0.0, 0.55))
    sand = lerp_rgb(sand, rgb_from_hex("#9c7848"), s_peb * 0.45)

    h_sand = 0.45 + ripples * 0.10 + (grit_med - 0.5) * 0.14 + (sand_grit - 0.5) * 0.05 + s_peb * 0.12 - ruts * 0.14
    r_sand = 0.88 - ripples * 0.03 + ruts * 0.06

    # Central inlaid antique-bronze Sun-Crest Medallion + 8 radial rays (crisp sharp rings!)
    ring1 = np.exp(-((rad_c - 1.05) ** 2) / 0.0014)
    ring2 = np.exp(-((rad_c - 0.88) ** 2) / 0.0010)
    ring3 = np.exp(-((rad_c - 0.24) ** 2) / 0.0018)
    ang = np.arctan2(gy_f - 7.0, gx_f - 7.0)
    spokes = (np.abs(np.sin(ang * 4.0)) < 0.036).astype(np.float32) * ((rad_c > 0.24) & (rad_c < 1.05)).astype(np.float32)
    medallion = np.clip(ring1 + ring2 + ring3 + spokes * 0.85, 0.0, 1.0)
    c_bronze = rgb_from_hex("#5f4c2c")
    c_verdigris = rgb_from_hex("#2d8a7e")
    sand = lerp_rgb(sand, lerp_rgb(c_bronze, c_verdigris, n_med * 0.35), medallion * 0.82)
    h_sand = h_sand - medallion * 0.16
    r_sand = r_sand - medallion * 0.38

    albedo = lerp_rgb(stone, sand, pit_mask)
    height = h_stone * (1.0 - pit_mask) + h_sand * pit_mask
    rough = r_stone * (1.0 - pit_mask) + r_sand * pit_mask

    # ---- C. ELEVATED TIER 1 & TIER 2 ROYAL BALCONY INLAYS & EMISSIVE ACCENTS ----
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    e1_m = make_tile_mask(W, H, PPT, elev1, blur_px=1.5)
    e2_m = make_tile_mask(W, H, PPT, elev2, blur_px=1.5)
    albedo = np.clip(albedo * (1.0 + 0.07 * e1_m + 0.13 * e2_m)[..., None], 0.0, 1.0)

    # Refined Royal Balcony etched antique-bronze + delicate thin glowing turquoise filigree!
    for rx in (1, 12):
        in_balc = (gx_f >= rx + 0.07) & (gx_f <= rx + 0.93) & (gy_f >= 5.07) & (gy_f <= 8.93)
        in_inner = (gx_f >= rx + 0.14) & (gx_f <= rx + 0.86) & (gy_f >= 5.14) & (gy_f <= 8.86)
        b_trim = in_balc & ~in_inner
        albedo = np.where(b_trim[..., None], lerp_rgb(albedo, rgb_from_hex("#745931"), np.full((img_h, img_w), 0.72, dtype=np.float32)), albedo)
        # Delicate thin diamond-line Sakaar rune inlay in each Royal Balcony tile
        dd = np.abs(fx - 0.5) + np.abs(fy - 0.5)
        rune = e2_m * np.clip((0.024 - np.abs(dd - 0.24)) / 0.012, 0.0, 1.0)
        albedo = lerp_rgb(albedo, rgb_from_hex("#2dd4bf"), rune * 0.82)
        emissive += rgb_from_hex("#14b8a6")[None, None, :] * (rune * 0.70)[..., None]

    # Subtle turquoise center diamond jewel inside Sun-Crest Medallion
    jewel = np.exp(-(rad_c ** 2) / 0.010)
    albedo = lerp_rgb(albedo, rgb_from_hex("#2dd4bf"), jewel * 0.85)
    emissive += rgb_from_hex("#14b8a6")[None, None, :] * (jewel * 0.75)[..., None]

    # ---- D. CRISP TACTICAL GRID CARVED MORTAR SEAMS ----
    edge_tile = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    tile_seam = 1.0 - np.clip((edge_tile - 0.012) / 0.020, 0.0, 1.0)
    seam_w = tile_seam * (0.74 - 0.36 * pit_mask)
    albedo = lerp_rgb(albedo, rgb_from_hex("#4a331a"), seam_w * 0.64)
    height = height - seam_w * 0.26
    rough = np.clip(rough + seam_w * 0.12, 0.25, 0.98)

    # ---- E. BAKED CONTACT AO AROUND COLUMNS, CHARIOTS & OCTAGONAL CURB ----
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    for (cx, cy) in columns:
        add_radial_stamp(ao, gx_f, gy_f, cx + 0.5, cy + 0.5, 0.58, 0.58, 0.34)
    for (cx, cy) in chariots:
        add_radial_stamp(ao, gx_f, gy_f, cx + 0.5, cy + 0.5, 0.62, 0.62, 0.30)
    # Shadow rim just inside octagonal pit wall
    curb_ao = np.exp(-((oct_d - 2.94) ** 2) / 0.032) * 0.24
    ao += curb_ao
    albedo *= (1.0 - np.clip(ao, 0.0, 0.42))[..., None]

    save_rgb_jpg(albedo, os.path.join(out_dir, "sakaar_board_albedo.jpg"), quality=91)
    save_normal_png(height_to_normal(height, strength=3.6), os.path.join(out_dir, "sakaar_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "sakaar_board_rough.jpg"), quality=88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "sakaar_board_emissive.jpg"), quality=88)
    save_mobile_board_jpg(albedo, emissive, os.path.join(mobile_dir, "diorama_sakaar_mob.jpg"), 784, 784, emissive_gain=0.80)

    # ---- F. SEAMLESS 512x512 TRAVERTINE MASONRY & PATINATED BRONZE ----
    S = 512
    wbh, wmort, whash = ashlar_flagstones(S, S, 7, 4, warp_amt=0.04, mortar_w=0.052, seed=250)
    wn1 = tileable_fbm(S, S, 8, 8, octaves=4, seed=251)
    wn2 = tileable_fbm(S, S, 36, 36, octaves=3, seed=252)
    wpores = np.clip((0.22 - tileable_fbm(S, S, 96, 42, octaves=2, seed=253)) * 5.8, 0.0, 1.0)
    wcol = lerp_rgb(c_trav_dk, c_trav_lt, np.clip(whash * 0.62 + wn1 * 0.40, 0.0, 1.0))
    wcol *= (0.90 + 0.18 * wn2 - 0.14 * wpores)[..., None]
    wcol = lerp_rgb(wcol, c_mortar, wmort * 0.84)
    wh = 0.28 + wbh * 0.56 - wpores * 0.16 + (wn2 - 0.5) * 0.10
    save_rgb_jpg(wcol, os.path.join(out_dir, "sakaar_stone_albedo.jpg"), quality=90)
    save_normal_png(height_to_normal(wh, strength=4.2, periodic=True), os.path.join(out_dir, "sakaar_stone_normal.png"))
    save_gray_jpg(np.clip(0.82 + wmort * 0.14 + wpores * 0.08, 0.62, 0.98), os.path.join(out_dir, "sakaar_stone_rough.jpg"), quality=88)

    # Hammered antique bronze with verdigris oxidation (512x512)
    bn1 = tileable_fbm(S, S, 10, 10, octaves=4, seed=261)
    bn2 = tileable_fbm(S, S, 42, 42, octaves=3, seed=262)
    _, bv_e, _ = voronoi_periodic(S, S, 24, 24, jitter=0.85, seed=263)
    verd = np.clip((bn1 * 0.72 + (1.0 - bv_e) * 0.35 - 0.62) * 3.0, 0.0, 1.0)
    bcol = lerp_rgb(rgb_from_hex("#5a4526"), rgb_from_hex("#9c7b43"), np.clip(bn2 * 0.6 + bv_e * 0.5, 0.0, 1.0))
    bcol = lerp_rgb(bcol, rgb_from_hex("#2d8678"), verd * 0.68)
    bh_m = 0.4 + bv_e * 0.35 + bn2 * 0.15
    br_m = np.clip(0.36 + verd * 0.42 + (1.0 - bv_e) * 0.12, 0.25, 0.88)
    save_rgb_jpg(bcol, os.path.join(out_dir, "sakaar_bronze_albedo.jpg"), quality=90)
    save_normal_png(height_to_normal(bh_m, strength=3.0, periodic=True), os.path.join(out_dir, "sakaar_bronze_normal.png"))
    save_gray_jpg(br_m, os.path.join(out_dir, "sakaar_bronze_rough.jpg"), quality=88)
    print("[TEX] Generated Sakaar Arena PBR suite (1568x1568 + 512x512 stone/bronze + 784x784 mobile)")


# =============================================================================
# 3. THE RAFT: SUPER-PRISON (14x10) — BRUSHED STEEL, HAZARD DECK & LASER SPILL
# =============================================================================

def generate_raft_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(mobile_dir, exist_ok=True)
    W, H, PPT = 14, 10, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    watchtower = {(6, 4), (7, 4), (6, 5), (7, 5)}
    overlooks = {(1, 4), (1, 5), (12, 4), (12, 5)}
    bulkheads = {
        (4, 2), (5, 2), (8, 2), (9, 2),
        (4, 7), (5, 7), (8, 7), (9, 7),
        (3, 3), (10, 6),
    }
    vans = {(3, 5), (10, 4)}
    breaches = {(6, 2), (7, 2), (6, 7), (7, 7)}

    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=301)
    n_med = tileable_fbm(img_h, img_w, 22, 30, octaves=4, seed=302)
    n_fine = tileable_fbm(img_h, img_w, 72, 98, octaves=3, seed=303)
    brush_x = directional_brushed_noise(img_h, img_w, horiz=True, seed=304)
    brush_y = directional_brushed_noise(img_h, img_w, horiz=False, seed=305)

    # Alternate brushed steel grain per tile for subtle authentic machined-plate shimmer!
    checker = ((np.floor(gx_f).astype(np.int32) + np.floor(gy_f).astype(np.int32)) % 2).astype(np.float32)
    brush = brush_x * (1.0 - checker) + brush_y * checker

    # ---- A. WEATHERED BRUSHED GUNMETAL ARMORED STEEL DECK PLATES ----
    c_steel_dk = rgb_from_hex("#38424f")
    c_steel_mid = rgb_from_hex("#4f5b6b")
    c_steel_lt = rgb_from_hex("#697789")
    c_rust = rgb_from_hex("#6b3c24")
    c_oil = rgb_from_hex("#1c222a")

    plate_tone = np.clip(0.35 + n_macro * 0.42 + (brush - 0.5) * 0.34 + checker * 0.08, 0.0, 1.0)
    albedo = lerp_rgb(c_steel_dk, c_steel_mid, np.clip(plate_tone * 1.35, 0.0, 1.0))
    albedo = lerp_rgb(albedo, c_steel_lt, np.clip((plate_tone - 0.58) * 2.0, 0.0, 1.0))
    height = 0.52 + (brush - 0.5) * 0.06 + (n_fine - 0.5) * 0.04
    rough = 0.44 + (1.0 - brush) * 0.14 + (1.0 - n_macro) * 0.10

    # Recessed 2x2 sub-panel seam + outer tile expansion groove + 4 recessed corner rivets per tile!
    edge_tile = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    tile_seam = 1.0 - np.clip((edge_tile - 0.012) / 0.020, 0.0, 1.0)
    sub_seam_x = 1.0 - np.clip((np.abs(fx - 0.5) - 0.005) / 0.012, 0.0, 1.0)
    sub_seam_y = 1.0 - np.clip((np.abs(fy - 0.5) - 0.005) / 0.012, 0.0, 1.0)
    sub_seam = np.maximum(sub_seam_x, sub_seam_y)

    # Beveled raised plate lip highlight right inside each tile rim
    rim_hl = np.clip(1.0 - np.abs(edge_tile - 0.045) / 0.018, 0.0, 1.0)

    # 4 corner steel bolt rivets in every deck plate
    rivet = np.zeros((img_h, img_w), dtype=np.float32)
    for rx in (0.10, 0.90):
        for ry in (0.10, 0.90):
            rd = np.sqrt((fx - rx) ** 2 + (fy - ry) ** 2)
            rivet = np.maximum(rivet, np.clip((0.028 - rd) / 0.012, 0.0, 1.0))

    albedo = lerp_rgb(albedo, rgb_from_hex("#1b2129"), np.clip(tile_seam * 0.85 + sub_seam * 0.32, 0.0, 0.92))
    albedo = np.clip(albedo + rim_hl[..., None] * 0.055, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#7b899b"), rivet * 0.55)
    height = height - tile_seam * 0.30 - sub_seam * 0.10 + rivet * 0.16 + rim_hl * 0.05
    rough = np.clip(rough + tile_seam * 0.35 - rivet * 0.14, 0.24, 0.96)

    # ---- B. INDUSTRIAL DIAMOND-TREAD WALKWAY STRIPS ON CORRIDORS & CATWALKS ----
    # Raised diamond tread pattern on elevated catwalks + central N-S & E-W corridors
    in_corridor = (
        ((gx_f >= 5.95) & (gx_f <= 8.05))
        | ((gy_f >= 3.95) & (gy_f <= 6.05))
        | (make_tile_mask(W, H, PPT, overlooks | watchtower) > 0.5)
    )
    dt_u = (gx_f * 14.0) % 1.0
    dt_v = (gy_f * 14.0) % 1.0
    d1 = np.abs(dt_u - 0.5) + np.abs(dt_v - 0.5)
    tread = np.clip((0.24 - d1) / 0.07, 0.0, 1.0) * in_corridor.astype(np.float32) * (edge_tile > 0.06).astype(np.float32)
    height += tread * 0.11
    albedo = np.clip(albedo + tread[..., None] * 0.045, 0.0, 1.0)
    rough = np.clip(rough - tread * 0.08, 0.22, 0.96)

    # ---- C. WEATHERED RUST SEAMS, HYDRAULIC OIL STAINS & BATTLE SCUFFS ----
    rust_m = np.clip((blur_2d(tile_seam, 5.5) * 1.4) * (n_med * 0.9 + n_macro * 0.5 - 0.56) * 2.8, 0.0, 1.0)
    oil_m = np.clip((0.30 - n_med * 0.7 - n_fine * 0.3) * 4.5, 0.0, 1.0) * (n_macro < 0.48).astype(np.float32)
    scratches = np.clip((tileable_fbm(img_h, img_w, 95, 38, octaves=2, seed=319) - 0.76) * 6.0, 0.0, 1.0)
    albedo = lerp_rgb(albedo, c_rust, rust_m * 0.65)
    albedo = lerp_rgb(albedo, c_oil, oil_m * 0.55)
    albedo = lerp_rgb(albedo, rgb_from_hex("#8b99ab"), scratches * 0.32)
    rough = np.clip(rough + rust_m * 0.38 - oil_m * 0.22 - scratches * 0.16, 0.20, 0.96)

    # ---- D. WORN YELLOW & BLACK DIAGONAL SAFETY HAZARD STRIPES ----
    # Perimeter safety strips along North/South corridors + watchtower danger collar
    haz_n = (gy_f >= 0.88) & (gy_f <= 1.02) & (gx_f >= 0.85) & (gx_f <= 13.15)
    haz_s = (gy_f >= 8.98) & (gy_f <= 9.12) & (gx_f >= 0.85) & (gx_f <= 13.15)
    haz_wt = (
        (gx_f >= 5.82) & (gx_f <= 8.18) & (gy_f >= 3.82) & (gy_f <= 6.18)
        & ~((gx_f >= 6.02) & (gx_f <= 7.98) & (gy_f >= 4.02) & (gy_f <= 5.98))
    )
    haz_band = (haz_n | haz_s | haz_wt).astype(np.float32)
    stripe = (((gx_f + gy_f) * 3.8) % 1.0 < 0.52).astype(np.float32)
    # Paint chipping wear on hazard stripes!
    wear = np.clip((n_fine * 0.75 + n_med * 0.45 - 0.26) * 2.4, 0.0, 1.0)
    haz_col = lerp_rgb(rgb_from_hex("#1a1f26"), rgb_from_hex("#eab308"), stripe)
    albedo = lerp_rgb(albedo, haz_col, haz_band * wear * 0.86)
    rough = np.clip(rough + haz_band * 0.12, 0.22, 0.96)

    # ---- E. WATCHTOWER ROOF TACTICAL STENCILS & OCTAGONAL DECK MARKINGS ----
    wt_m = make_tile_mask(W, H, PPT, watchtower, blur_px=1.0)
    rad_wt = np.sqrt((gx_f - 7.0) ** 2 + (gy_f - 5.0) ** 2)
    wt_ring = wt_m * np.clip(1.0 - np.abs(rad_wt - 0.62) / 0.032, 0.0, 1.0)
    wt_cross = wt_m * ((np.abs(gx_f - 7.0) < 0.025) | (np.abs(gy_f - 5.0) < 0.025)).astype(np.float32) * (rad_wt < 0.58).astype(np.float32)
    albedo = lerp_rgb(albedo, rgb_from_hex("#a8c4e0"), np.clip(wt_ring + wt_cross * 0.75, 0.0, 1.0) * 0.55)

    # ---- F. BLAST BREACH SCORCH MARKS & OVERTURNED RIOT VAN SKIDS ----
    scorch = np.zeros((img_h, img_w), dtype=np.float32)
    for (bx, by) in breaches:
        add_radial_stamp(scorch, gx_f, gy_f, bx + 0.5, by + 0.5, 0.62, 0.52, 0.48)
    for (vx, vy) in vans:
        add_radial_stamp(scorch, gx_f, gy_f, vx + 0.5, vy + 0.5, 0.78, 0.68, 0.44)
    scorch = np.clip(scorch * (0.65 + n_med * 0.55), 0.0, 0.68)
    albedo = lerp_rgb(albedo, rgb_from_hex("#14171d"), scorch)
    rough = np.clip(rough + scorch * 0.32, 0.22, 0.98)

    # ---- G. DRAMATIC RUBY-CRIMSON LASER CELL LIGHT SPILL & CYAN TOWER FLOODLIGHT ----
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    # 8 perimeter containment cells: West (x=0 edge) & East (x=14 edge) at gy centers ~1.5, 3.8, 6.2, 8.5!
    cell_y_centers = [1.35, 3.65, 6.35, 8.65]
    red_spill = np.zeros((img_h, img_w), dtype=np.float32)
    for cy_c in cell_y_centers:
        # West wall cells shining East into gx=0..1.8
        d_w = np.exp(-((gx_f / 1.45) ** 1.6)) * np.exp(-(((gy_f - cy_c) / 0.85) ** 2) * 1.4)
        # East wall cells shining West into gx=12.2..14.0
        d_e = np.exp(-(((W - gx_f) / 1.45) ** 1.6)) * np.exp(-(((gy_f - cy_c) / 0.85) ** 2) * 1.4)
        red_spill += d_w + d_e

    # Mask red spill off elevated overlook tops slightly so cells shine strongest on ground floor
    ov_m = make_tile_mask(W, H, PPT, overlooks, blur_px=3.0)
    red_spill = np.clip(red_spill * (1.0 - ov_m * 0.45), 0.0, 1.0)
    c_laser_red = rgb_from_hex("#ef233c")
    albedo = np.clip(albedo + c_laser_red[None, None, :] * (red_spill * 0.42)[..., None], 0.0, 1.0)
    emissive += c_laser_red[None, None, :] * (red_spill * 0.36)[..., None]

    # Cool steel-cyan floodlight glow on central watchtower & flanking overlooks
    cyan_pool = np.zeros((img_h, img_w), dtype=np.float32)
    add_radial_stamp(cyan_pool, gx_f, gy_f, 7.0, 5.0, 1.45, 1.45, 0.42)
    add_radial_stamp(cyan_pool, gx_f, gy_f, 1.5, 5.0, 0.85, 1.15, 0.25)
    add_radial_stamp(cyan_pool, gx_f, gy_f, 12.5, 5.0, 0.85, 1.15, 0.25)
    c_cyan = rgb_from_hex("#38bdf8")
    albedo = np.clip(albedo + c_cyan[None, None, :] * (cyan_pool * 0.22)[..., None], 0.0, 1.0)
    emissive += c_cyan[None, None, :] * (cyan_pool * 0.14)[..., None]

    # ---- H. BAKED CONTACT AO AROUND BULKHEADS & WATCHTOWER ----
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    for (bx, by) in bulkheads:
        add_radial_stamp(ao, gx_f, gy_f, bx + 0.5, by + 0.5, 0.65, 0.62, 0.34)
    albedo *= (1.0 - np.clip(ao * (1.0 - wt_m), 0.0, 0.44))[..., None]

    save_rgb_jpg(albedo, os.path.join(out_dir, "raft_board_albedo.jpg"), quality=91)
    save_normal_png(height_to_normal(height, strength=3.8), os.path.join(out_dir, "raft_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "raft_board_rough.jpg"), quality=88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "raft_board_emissive.jpg"), quality=88)
    save_mobile_board_jpg(albedo, emissive, os.path.join(mobile_dir, "diorama_raft_mob.jpg"), 784, 560, emissive_gain=0.92)

    # ---- I. SEAMLESS 512x512 INDUSTRIAL RIBBED ARMORED STEEL WALL ----
    S = 512
    wb = directional_brushed_noise(S, S, horiz=False, seed=361)
    wn = tileable_fbm(S, S, 12, 12, octaves=4, seed=362)
    u_w = np.linspace(0.0, 4.0, S, endpoint=False, dtype=np.float32)[None, :]
    v_w = np.linspace(0.0, 3.0, S, endpoint=False, dtype=np.float32)[:, None]
    fu, fv = u_w - np.floor(u_w), v_w - np.floor(v_w)
    w_seam = np.maximum(
        1.0 - np.clip((np.minimum(fu, 1.0 - fu) - 0.015) / 0.025, 0.0, 1.0),
        1.0 - np.clip((np.minimum(fv, 1.0 - fv) - 0.015) / 0.025, 0.0, 1.0),
    )
    # Recessed horizontal armor rib + vertical rivet studs
    rib = np.clip(1.0 - np.abs(fv - 0.5) / 0.08, 0.0, 1.0)
    wriv = np.zeros((S, S), dtype=np.float32)
    for rx in (0.12, 0.88):
        for ry in (0.14, 0.86):
            rd = np.sqrt((fu - rx) ** 2 + (fv - ry) ** 2)
            wriv = np.maximum(wriv, np.clip((0.036 - rd) / 0.014, 0.0, 1.0))

    wcol = lerp_rgb(rgb_from_hex("#384352"), rgb_from_hex("#6a798c"), np.clip(wb * 0.58 + wn * 0.42, 0.0, 1.0))
    wcol = lerp_rgb(wcol, rgb_from_hex("#1b212a"), w_seam * 0.85)
    wcol = lerp_rgb(wcol, rgb_from_hex("#6b3c24"), np.clip((blur_2d(w_seam, 5.0) * wn - 0.25) * 2.2, 0.0, 0.55))
    wcol = lerp_rgb(wcol, rgb_from_hex("#8a99ad"), wriv * 0.55)
    wh = 0.52 - w_seam * 0.34 - rib * 0.14 + wriv * 0.22 + (wb - 0.5) * 0.08
    wr = np.clip(0.42 + w_seam * 0.34 + (1.0 - wb) * 0.18 - wriv * 0.14, 0.24, 0.94)
    save_rgb_jpg(wcol, os.path.join(out_dir, "raft_steel_albedo.jpg"), quality=90)
    save_normal_png(height_to_normal(wh, strength=4.2, periodic=True), os.path.join(out_dir, "raft_steel_normal.png"))
    save_gray_jpg(wr, os.path.join(out_dir, "raft_steel_rough.jpg"), quality=88)
    print("[TEX] Generated The Raft PBR suite (1568x1120 + 512x512 steel walls + 784x560 mobile)")


def generate_all():
    t0 = time.time()
    generate_savage_land_textures()
    generate_sakaar_textures()
    generate_raft_textures()
    print(f"[TEX] All 3 Full-3D Diorama PBR texture suites synthesized in {time.time() - t0:.2f}s!")


if __name__ == "__main__":
    generate_all()
