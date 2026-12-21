"""
Wave 2 Studio-Grade Procedural PBR Texture Synthesizer for Hero Tabletop's 7 New Full-3D Dioramas:
  1. knowhere   (16x12) — Celestial Mining Docks (skull-rock, steel grates, starry space void, golden warps)
  2. atlantis   (14x10) — Atlantis Royal Reef (caustic turquoise marble, pearl terraces, abyssal trench)
  3. jotunheim  (12x10) — Jotunheim Frozen Spire (frosted glacier slate, snowdrifts, aurora ice crevasse)
  4. madripoor  (12x8)  — Madripoor Neon Sky-Market (rain-slick rooftops, neon puddles, deep street canyon)
  5. subway     (18x8)  — Midtown Subway & Oscorp Vault (gravel rails, gritty cream tile, emerald lab spill)
  6. quantum    (14x14) — The Quantum Realm (iridescent crystal islands, light-bridges, starry cosmic nebula)
  7. cairo      (16x14) — Cairo: Apocalypse Ziggurat (sunlit sandstone, desert sand drifts, cyan Celestial summit)

Exports Desktop PBR maps (Albedo, OpenGL Normal, Roughness, Emissive + 512px seamless wall suites)
to `blender/diorama_tex/` and compact 784px Mobile WebGL2 JPEGs to `blender/mobile_meshes/diorama_*_mob.jpg`.
"""
import math
import os
import sys
import time
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from diorama_textures import (
    TEX_DIR,
    MOBILE_DIR,
    tileable_fbm,
    directional_brushed_noise,
    voronoi_periodic,
    ashlar_flagstones,
    blur_2d,
    height_to_normal,
    tile_grid_coords,
    make_tile_mask,
    add_radial_stamp,
    rgb_from_hex,
    lerp_rgb,
    save_rgb_jpg,
    save_gray_jpg,
    save_normal_png,
    save_mobile_board_jpg,
)


def _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, px, py, col_hex, ring_hex="#fff7d6"):
    """Paint a razor-crisp ornate circular glowing holographic Teleporter / Warp Pad centered at tile (px, py)."""
    d = np.sqrt((gx_f - (px + 0.5)) ** 2 + (gy_f - (py + 0.5)) ** 2)
    ang = np.arctan2(gy_f - (py + 0.5), gx_f - (px + 0.5))
    c_glow = rgb_from_hex(col_hex)
    c_core = rgb_from_hex(ring_hex)
    base_plate = np.clip((0.46 - d) / 0.03, 0.0, 1.0)
    r_out = np.exp(-((d - 0.39) ** 2) / 0.0012)
    r_mid = np.exp(-((d - 0.27) ** 2) / 0.0010)
    r_in = np.exp(-((d - 0.14) ** 2) / 0.0014)
    ticks = (np.abs(np.sin(ang * 6.0)) < 0.14).astype(np.float32) * ((d > 0.27) & (d < 0.39)).astype(np.float32)
    halo = np.exp(-(d ** 2) / 0.16)

    albedo = lerp_rgb(albedo, rgb_from_hex("#23202a"), base_plate * 0.65)
    glow = np.clip(r_out + r_mid * 0.9 + r_in * 0.8 + ticks * 0.7, 0.0, 1.0)
    albedo = np.clip(albedo + c_glow[None, None, :] * (halo * 0.42)[..., None], 0.0, 1.0)
    albedo = lerp_rgb(albedo, c_core, glow * 0.90)
    emissive = np.clip(emissive + c_glow[None, None, :] * (halo * 0.45 + glow * 0.85)[..., None] + c_core[None, None, :] * (glow * 0.35)[..., None], 0.0, 1.0)
    height = height + base_plate * 0.06 - r_out * 0.08
    rough = rough * (1.0 - base_plate * 0.35) + 0.32 * (base_plate * 0.35)
    return albedo, emissive, height, rough


def _starfield_nebula(img_h, img_w, seed=900, col_bg="#080716", col_neb1="#3b1d6b", col_neb2="#1c3e6b", col_neb3="#7c2d6e"):
    """Synthesize a crisp luminous deep-space starfield & nebula texture."""
    n1 = tileable_fbm(img_h, img_w, 5, 7, octaves=4, seed=seed + 1)
    n2 = tileable_fbm(img_h, img_w, 12, 16, octaves=4, seed=seed + 2)
    n3 = tileable_fbm(img_h, img_w, 28, 36, octaves=3, seed=seed + 3)

    bg = np.broadcast_to(rgb_from_hex(col_bg)[None, None, :], (img_h, img_w, 3)).copy()
    bg = lerp_rgb(bg, rgb_from_hex(col_neb1), np.clip((n1 * 0.85 + n2 * 0.4 - 0.35) * 1.6, 0.0, 0.85))
    bg = lerp_rgb(bg, rgb_from_hex(col_neb2), np.clip((n2 * 0.9 + n3 * 0.35 - 0.48) * 1.8, 0.0, 0.72))
    bg = lerp_rgb(bg, rgb_from_hex(col_neb3), np.clip((n1 * n3 * 2.2 - 0.45) * 2.1, 0.0, 0.60))

    # Crisp pinpoint stars + a few glowing larger stars
    rng = np.random.default_rng(seed + 77)
    s_raw = rng.random((img_h, img_w), dtype=np.float32)
    stars_sm = np.clip((s_raw - 0.9968) / 0.0032, 0.0, 1.0)
    stars_lg = blur_2d((s_raw > 0.9994).astype(np.float32), 2.0) * 3.8
    star_tint = lerp_rgb(rgb_from_hex("#bae6fd"), rgb_from_hex("#fef08a"), rng.random((img_h, img_w), dtype=np.float32))
    bg = np.clip(bg + star_tint * np.clip(stars_sm + stars_lg, 0.0, 1.4)[..., None], 0.0, 1.0)
    return bg


# =============================================================================
# 1. KNOWHERE: CELESTIAL MINING DOCKS (16x12)
# =============================================================================

def generate_knowhere_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 16, 12, 96
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    elev = {(1, 2), (2, 2), (1, 3), (2, 3), (13, 8), (14, 8), (13, 9), (14, 9)}
    void = {
        (0, 5), (1, 5), (2, 5), (0, 6), (1, 6), (2, 6),
        (5, 5), (6, 5), (5, 6), (6, 6),
        (9, 5), (10, 5), (9, 6), (10, 6),
        (13, 5), (14, 5), (15, 5), (13, 6), (14, 6), (15, 6),
    }
    steel_bridge = {(3, 5), (4, 5), (3, 6), (4, 6)}
    crys_bridges = {(7, 5), (8, 5), (7, 6), (8, 6), (11, 5), (12, 5), (11, 6), (12, 6)}
    grate_zones = elev | steel_bridge | {(3, 4), (4, 4), (3, 7), (4, 7), (7, 4), (8, 4), (7, 7), (8, 7), (11, 4), (12, 4), (11, 7), (12, 7)}
    vats = {(3, 2), (12, 9)}
    tugs = {(6, 1), (9, 10)}

    n_macro = tileable_fbm(img_h, img_w, 7, 9, octaves=4, seed=1101)
    n_med = tileable_fbm(img_h, img_w, 24, 32, octaves=4, seed=1102)
    n_fine = tileable_fbm(img_h, img_w, 84, 112, octaves=3, seed=1103)
    grit = np.random.default_rng(1104).random((img_h, img_w), dtype=np.float32)

    # Celestial mineral skull-slate rock floor + bolted industrial panels
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.04, mortar_w=0.04, seed=1105)
    c_rk_dk = rgb_from_hex("#2d2a38")
    c_rk_mid = rgb_from_hex("#45404f")
    c_rk_lt = rgb_from_hex("#645d68")
    albedo = lerp_rgb(c_rk_dk, c_rk_mid, np.clip(bhash * 0.55 + n_macro * 0.45, 0.0, 1.0))
    albedo = lerp_rgb(albedo, c_rk_lt, np.clip((n_med * 0.7 + n_fine * 0.4 - 0.5) * 1.7, 0.0, 0.65))
    albedo *= (0.88 + 0.18 * n_fine + 0.08 * (grit - 0.5))[..., None]
    albedo = lerp_rgb(albedo, rgb_from_hex("#181520"), mort * 0.78)
    height = 0.38 + bh * 0.40 + (n_fine - 0.5) * 0.10
    rough = 0.76 + mort * 0.16 - bhash * 0.08

    # Industrial perforated steel mining grating on docks & bridges
    gr_m = make_tile_mask(W, H, PPT, grate_zones, blur_px=2.5)
    gu = (gx_f * 8.0) % 1.0
    gv = (gy_f * 8.0) % 1.0
    hole = ((gu > 0.22) & (gu < 0.78) & (gv > 0.22) & (gv < 0.78)).astype(np.float32)
    grate_col = lerp_rgb(rgb_from_hex("#544b48"), rgb_from_hex("#76685d"), n_med)
    grate_col = lerp_rgb(grate_col, rgb_from_hex("#1a171c"), hole * 0.78)
    albedo = lerp_rgb(albedo, grate_col, gr_m * 0.90)
    height = height * (1.0 - gr_m) + (0.58 - hole * 0.34) * gr_m
    rough = rough * (1.0 - gr_m) + (0.48 + hole * 0.42) * gr_m

    # Translucent-look crystalline energy walkway decking on the two crystal bridges!
    cb_m = make_tile_mask(W, H, PPT, crys_bridges, blur_px=1.5)
    _, cv_e, cv_id = voronoi_periodic(img_h, img_w, 28, 38, jitter=0.85, seed=1110)
    crys_col = lerp_rgb(rgb_from_hex("#2589bd"), rgb_from_hex("#7c6fd6"), np.clip(cv_id * 0.65 + n_med * 0.4, 0.0, 1.0))
    crys_col = lerp_rgb(crys_col, rgb_from_hex("#bae6fd"), np.clip((0.08 - cv_e) / 0.08, 0.0, 1.0) * 0.80)
    albedo = lerp_rgb(albedo, crys_col, cb_m)
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    emissive += crys_col * (cb_m * 0.28)[..., None]
    rough = rough * (1.0 - cb_m) + 0.24 * cb_m

    # Crisp tactical grid grooves
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = 1.0 - np.clip((edge_t - 0.012) / 0.022, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#14121c"), seam * 0.65)
    height -= seam * 0.24

    # 4 Glowing Circular Teleporter Warp Pads!
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 0, 2, "#f59e0b")
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 15, 9, "#f59e0b")
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 0, 9, "#a855f7")
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 15, 2, "#a855f7")

    # Warm golden neural-fluid vat floor glow & contact AO under mining tugs
    for vx, vy in vats:
        d = np.sqrt((gx_f - (vx + 0.5)) ** 2 + (gy_f - (vy + 0.5)) ** 2)
        g = np.exp(-(d ** 2) / 0.55)
        albedo = np.clip(albedo + rgb_from_hex("#f59e0b")[None, None, :] * (g * 0.34)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + rgb_from_hex("#f59e0b")[None, None, :] * (g * 0.28)[..., None], 0.0, 1.0)
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    for tx, ty in tugs:
        add_radial_stamp(ao, gx_f, gy_f, tx + 0.5, ty + 0.5, 0.68, 0.62, 0.34)
    albedo *= (1.0 - np.clip(ao, 0.0, 0.4))[..., None]

    # Deep-Space Starfield Nebula Void (Chasm floor!)
    void_rgb = _starfield_nebula(img_h, img_w, seed=1150, col_bg="#070615", col_neb1="#31175e", col_neb2="#173866", col_neb3="#6b2166")
    # Faint cosmic grid lines floating in the space void (just like concept_03!)
    void_grid = seam * 0.22
    void_rgb = np.clip(void_rgb + rgb_from_hex("#60a5fa")[None, None, :] * void_grid[..., None], 0.0, 1.0)
    void_m = make_tile_mask(W, H, PPT, void, blur_px=0.0)

    save_rgb_jpg(albedo, os.path.join(out_dir, "knowhere_board_albedo.jpg"), 90)
    save_normal_png(height_to_normal(height, 3.6), os.path.join(out_dir, "knowhere_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "knowhere_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "knowhere_board_emissive.jpg"), 88)
    save_rgb_jpg(void_rgb, os.path.join(out_dir, "knowhere_void_albedo.jpg"), 91)
    save_rgb_jpg(void_rgb, os.path.join(out_dir, "knowhere_void_emissive.jpg"), 91)

    mob_alb = lerp_rgb(albedo, void_rgb, void_m)
    mob_em = lerp_rgb(emissive, void_rgb * 0.55, void_m)
    save_mobile_board_jpg(mob_alb, mob_em, os.path.join(mobile_dir, "diorama_knowhere_mob.jpg"), 768, 576, 0.85)

    # Seamless 512px Celestial Bone & Industrial Mining Metal
    S = 512
    bn1 = tileable_fbm(S, S, 16, 6, octaves=4, seed=1160)
    bn2 = tileable_fbm(S, S, 64, 18, octaves=3, seed=1161)
    bcol = lerp_rgb(rgb_from_hex("#877a68"), rgb_from_hex("#cdc0a6"), np.clip(bn1 * 0.65 + bn2 * 0.4, 0.0, 1.0))
    bcol = lerp_rgb(bcol, rgb_from_hex("#5a4d5c"), np.clip((0.36 - bn1) * 2.4, 0.0, 0.45))
    save_rgb_jpg(bcol, os.path.join(out_dir, "knowhere_bone_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.4 + bn1 * 0.35 + bn2 * 0.25, 3.8, True), os.path.join(out_dir, "knowhere_bone_normal.png"))
    save_gray_jpg(np.clip(0.76 + (1.0 - bn2) * 0.16, 0.55, 0.96), os.path.join(out_dir, "knowhere_bone_rough.jpg"), 88)

    mb = directional_brushed_noise(S, S, horiz=True, seed=1170)
    mn = tileable_fbm(S, S, 10, 10, octaves=4, seed=1171)
    mcol = lerp_rgb(rgb_from_hex("#35303b"), rgb_from_hex("#6a584a"), np.clip(mb * 0.55 + mn * 0.45, 0.0, 1.0))
    save_rgb_jpg(mcol, os.path.join(out_dir, "knowhere_metal_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.45 + mb * 0.3 + mn * 0.2, 3.6, True), os.path.join(out_dir, "knowhere_metal_normal.png"))
    save_gray_jpg(np.clip(0.52 + (1.0 - mb) * 0.28, 0.30, 0.92), os.path.join(out_dir, "knowhere_metal_rough.jpg"), 88)
    print("[TEX] Generated Knowhere PBR suite")


# =============================================================================
# 2. ATLANTIS ROYAL REEF (14x10)
# =============================================================================

def generate_atlantis_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 14, 10, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    elev = {(0, 3), (1, 3), (0, 4), (1, 4), (0, 5), (1, 5), (12, 4), (13, 4), (12, 5), (13, 5), (12, 6), (13, 6)}
    trench = {(6, 0), (7, 0), (6, 1), (7, 1), (6, 4), (7, 4), (6, 5), (7, 5), (6, 8), (7, 8), (6, 9), (7, 9)}
    bridges = {(6, 2), (7, 2), (6, 3), (7, 3), (6, 6), (7, 6), (6, 7), (7, 7)}
    domes = {(3, 3), (10, 6)}

    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=1201)
    n_med = tileable_fbm(img_h, img_w, 22, 30, octaves=4, seed=1202)
    n_fine = tileable_fbm(img_h, img_w, 72, 96, octaves=3, seed=1203)
    grit = np.random.default_rng(1204).random((img_h, img_w), dtype=np.float32)

    # Underwater sunlit turquoise Atlantean marble flagstones + shimmering caustic web!
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.04, mortar_w=0.042, seed=1205)
    _, caust_e, _ = voronoi_periodic(
        img_h, img_w, 16, 22, jitter=0.9, seed=1208,
        warp_y=(n_med - 0.5) * 1.4, warp_x=(n_macro - 0.5) * 1.4,
    )
    caustics = np.clip((0.11 - caust_e) / 0.11, 0.0, 1.0) ** 1.6

    c_sea_dk = rgb_from_hex("#1e6478")
    c_sea_mid = rgb_from_hex("#3896ab")
    c_sea_lt = rgb_from_hex("#69c5d4")
    albedo = lerp_rgb(c_sea_dk, c_sea_mid, np.clip(bhash * 0.55 + n_macro * 0.45, 0.0, 1.0))
    albedo = lerp_rgb(albedo, c_sea_lt, np.clip((n_med * 0.6 + bhash * 0.5 - 0.45) * 1.7, 0.0, 0.72))
    albedo *= (0.90 + 0.16 * n_fine + 0.05 * (grit - 0.5))[..., None]
    albedo = lerp_rgb(albedo, rgb_from_hex("#103c4a"), mort * 0.75)

    # Elevated sunlit pearl-cream royal Atlantean marble terraces & bridge decks!
    elev_m = make_tile_mask(W, H, PPT, elev, blur_px=2.0)
    br_m = make_tile_mask(W, H, PPT, bridges, blur_px=2.0)
    marble = lerp_rgb(rgb_from_hex("#b8cbc6"), rgb_from_hex("#e7efe9"), np.clip(bhash * 0.55 + n_fine * 0.45, 0.0, 1.0))
    marble = lerp_rgb(marble, rgb_from_hex("#668b8a"), mort * 0.65)
    albedo = lerp_rgb(albedo, marble, np.clip(elev_m + br_m * 0.78, 0.0, 1.0))

    # Add shimmering aquatic sunlight caustics across the entire underwater diorama!
    c_caust = rgb_from_hex("#a5f3fc")
    albedo = np.clip(albedo + c_caust[None, None, :] * (caustics * (0.28 - 0.10 * elev_m))[..., None], 0.0, 1.0)
    emissive = c_caust[None, None, :] * (caustics * 0.22)[..., None]

    # Warm bioluminescent golden-aqua glow around the 2 Atlantean biodome pods
    for dx, dy in domes:
        d = np.sqrt((gx_f - (dx + 0.5)) ** 2 + (gy_f - (dy + 0.5)) ** 2)
        g = np.exp(-(d ** 2) / 0.45)
        albedo = np.clip(albedo + rgb_from_hex("#fde68a")[None, None, :] * (g * 0.28)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + rgb_from_hex("#38bdf8")[None, None, :] * (g * 0.30)[..., None], 0.0, 1.0)

    # Crisp tactical grid seams
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = 1.0 - np.clip((edge_t - 0.012) / 0.022, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#0d3644"), seam * 0.62)
    height = 0.36 + bh * 0.46 + (n_fine - 0.5) * 0.08 - seam * 0.24
    rough = np.clip(0.38 + mort * 0.28 + seam * 0.20 - caustics * 0.12, 0.20, 0.88)

    # Deep Abyssal Sapphire Ocean Trench floor!
    trench_rgb = lerp_rgb(rgb_from_hex("#051b33"), rgb_from_hex("#0c4a6e"), np.clip(n_macro * 0.7 + n_med * 0.4, 0.0, 1.0))
    trench_rgb = np.clip(trench_rgb + rgb_from_hex("#22d3ee")[None, None, :] * (caustics * 0.55)[..., None], 0.0, 1.0)
    trench_em = np.clip(trench_rgb * 0.65, 0.0, 1.0)
    trench_m = make_tile_mask(W, H, PPT, trench, blur_px=0.0)

    save_rgb_jpg(albedo, os.path.join(out_dir, "atlantis_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.4), os.path.join(out_dir, "atlantis_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "atlantis_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "atlantis_board_emissive.jpg"), 88)
    save_rgb_jpg(trench_rgb, os.path.join(out_dir, "atlantis_trench_albedo.jpg"), 90)
    save_rgb_jpg(trench_em, os.path.join(out_dir, "atlantis_trench_emissive.jpg"), 90)

    mob_alb = lerp_rgb(albedo, trench_rgb, trench_m)
    mob_em = lerp_rgb(emissive, trench_em * 0.55, trench_m)
    save_mobile_board_jpg(mob_alb, mob_em, os.path.join(mobile_dir, "diorama_atlantis_mob.jpg"), 784, 560, 0.85)

    # Seamless 512px Pearl-Turquoise Atlantean Marble Masonry
    S = 512
    wbh, wmort, whash = ashlar_flagstones(S, S, 7, 4, warp_amt=0.038, mortar_w=0.048, seed=1250)
    wn = tileable_fbm(S, S, 10, 10, octaves=4, seed=1251)
    wcol = lerp_rgb(rgb_from_hex("#9cbab6"), rgb_from_hex("#dce8e2"), np.clip(whash * 0.6 + wn * 0.4, 0.0, 1.0))
    wcol = lerp_rgb(wcol, rgb_from_hex("#2a646e"), wmort * 0.80)
    save_rgb_jpg(wcol, os.path.join(out_dir, "atlantis_marble_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.3 + wbh * 0.58 + (wn - 0.5) * 0.1, 4.0, True), os.path.join(out_dir, "atlantis_marble_normal.png"))
    save_gray_jpg(np.clip(0.45 + wmort * 0.35, 0.28, 0.90), os.path.join(out_dir, "atlantis_marble_rough.jpg"), 88)
    print("[TEX] Generated Atlantis PBR suite")


# =============================================================================
# 3. JOTUNHEIM FROZEN SPIRE (12x10)
# =============================================================================

def generate_jotunheim_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 12, 10, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    elev = {(0, 2), (1, 2), (0, 3), (1, 3), (10, 6), (11, 6), (10, 7), (11, 7)}
    crevasse = {
        (0, 4), (1, 4), (0, 5), (1, 5),
        (4, 4), (5, 4), (6, 4), (7, 4), (4, 5), (5, 5), (6, 5), (7, 5),
        (10, 4), (11, 4), (10, 5), (11, 5),
    }
    bridges = {(2, 4), (3, 4), (2, 5), (3, 5), (8, 4), (9, 4), (8, 5), (9, 5)}
    spires = {(2, 1), (9, 1), (2, 8), (9, 8)}
    ship = {(4, 2), (5, 2)}

    n_macro = tileable_fbm(img_h, img_w, 6, 7, octaves=4, seed=1301)
    n_med = tileable_fbm(img_h, img_w, 22, 26, octaves=4, seed=1302)
    n_fine = tileable_fbm(img_h, img_w, 78, 92, octaves=3, seed=1303)
    grit = np.random.default_rng(1304).random((img_h, img_w), dtype=np.float32)

    # Frosted glacial ice flagstones & wind-blown crisp Arctic snowdrifts
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.045, mortar_w=0.042, seed=1305)
    _, ice_cr, _ = voronoi_periodic(img_h, img_w, 24, 28, jitter=0.88, seed=1309, warp_y=(n_fine - 0.5) * 0.4, warp_x=(n_med - 0.5) * 0.4)
    cracks = np.clip((0.024 - ice_cr) / 0.024, 0.0, 1.0)

    c_ice_dk = rgb_from_hex("#7ea8c4")
    c_ice_mid = rgb_from_hex("#b7d8eb")
    c_snow = rgb_from_hex("#ebf5fc")

    albedo = lerp_rgb(c_ice_dk, c_ice_mid, np.clip(bhash * 0.52 + n_macro * 0.48, 0.0, 1.0))
    albedo = lerp_rgb(albedo, rgb_from_hex("#456d8c"), np.clip(mort * 0.72 + cracks * 0.55, 0.0, 1.0))
    # Fluffy wind-swept Arctic snowdrifts across cliffs, ship bed, and stone corners
    elev_m = make_tile_mask(W, H, PPT, elev, blur_px=12.0)
    ship_m = make_tile_mask(W, H, PPT, ship, blur_px=18.0)
    snow_m = np.clip(np.maximum(elev_m * 0.85, (n_macro * 0.72 + n_med * 0.42 - 0.42) * 2.2) + ship_m * 0.6, 0.0, 1.0)
    albedo = lerp_rgb(albedo, c_snow, snow_m * 0.84)
    albedo *= (0.93 + 0.12 * n_fine + 0.05 * (grit - 0.5))[..., None]

    # Translucent crystalline blue ice bridge decking
    br_m = make_tile_mask(W, H, PPT, bridges, blur_px=1.5)
    ice_br = lerp_rgb(rgb_from_hex("#38bdf8"), rgb_from_hex("#e0f2fe"), np.clip(0.35 + n_med * 0.5 + cracks * 0.6, 0.0, 1.0))
    albedo = lerp_rgb(albedo, ice_br, br_m * 0.88)

    # Ethereal glowing aurora-cyan & violet glow around the 4 towering frost spires
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    emissive += rgb_from_hex("#38bdf8")[None, None, :] * (br_m * 0.25)[..., None]
    for sx, sy in spires:
        d = np.sqrt((gx_f - (sx + 0.5)) ** 2 + (gy_f - (sy + 0.5)) ** 2)
        g = np.exp(-(d ** 2) / 0.50)
        albedo = np.clip(albedo + rgb_from_hex("#38bdf8")[None, None, :] * (g * 0.25)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + rgb_from_hex("#22d3ee")[None, None, :] * (g * 0.35)[..., None] + rgb_from_hex("#a855f7")[None, None, :] * (g * 0.15)[..., None], 0.0, 1.0)

    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = 1.0 - np.clip((edge_t - 0.012) / 0.022, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#466c88"), seam * 0.55)
    height = 0.38 + bh * 0.38 * (1.0 - snow_m * 0.55) + snow_m * 0.16 + (n_fine - 0.5) * 0.09 - seam * 0.22
    rough = np.clip(0.28 + snow_m * 0.56 + mort * 0.18 - br_m * 0.14, 0.16, 0.92)

    # Aurora-lit glacial ice crevasse abyss!
    aur = np.sin((gx_f * 1.4 + (n_macro - 0.5) * 3.8) * math.pi) * 0.5 + 0.5
    crev_rgb = lerp_rgb(rgb_from_hex("#082038"), rgb_from_hex("#0ea5e9"), np.clip(n_med * 0.7 + cracks * 0.4, 0.0, 1.0))
    crev_rgb = lerp_rgb(crev_rgb, rgb_from_hex("#2dd4bf"), np.clip(aur * 0.72, 0.0, 0.75))
    crev_rgb = lerp_rgb(crev_rgb, rgb_from_hex("#a855f7"), np.clip((1.0 - aur) * n_macro * 0.55, 0.0, 0.45))
    crev_em = np.clip(crev_rgb * 0.85, 0.0, 1.0)
    crev_m = make_tile_mask(W, H, PPT, crevasse, blur_px=0.0)

    save_rgb_jpg(albedo, os.path.join(out_dir, "jotunheim_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.4), os.path.join(out_dir, "jotunheim_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "jotunheim_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "jotunheim_board_emissive.jpg"), 88)
    save_rgb_jpg(crev_rgb, os.path.join(out_dir, "jotunheim_crevasse_albedo.jpg"), 90)
    save_rgb_jpg(crev_em, os.path.join(out_dir, "jotunheim_crevasse_emissive.jpg"), 90)

    mob_alb = lerp_rgb(albedo, crev_rgb, crev_m)
    mob_em = lerp_rgb(emissive, crev_em * 0.60, crev_m)
    save_mobile_board_jpg(mob_alb, mob_em, os.path.join(mobile_dir, "diorama_jotunheim_mob.jpg"), 768, 640, 0.85)

    # Seamless 512px Faceted Glacial Ice & Frosted Cliff Rock
    S = 512
    _, iv_e, iv_id = voronoi_periodic(S, S, 12, 10, jitter=0.88, seed=1360)
    in1 = tileable_fbm(S, S, 12, 12, octaves=4, seed=1361)
    icol = lerp_rgb(rgb_from_hex("#4b80a6"), rgb_from_hex("#c7e7fa"), np.clip(iv_id * 0.55 + in1 * 0.5, 0.0, 1.0))
    icol = lerp_rgb(icol, rgb_from_hex("#f0f9ff"), np.clip((0.06 - iv_e) / 0.06, 0.0, 1.0) * 0.65)
    save_rgb_jpg(icol, os.path.join(out_dir, "jotunheim_ice_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.35 + iv_e * 0.45 + in1 * 0.20, 4.2, True), os.path.join(out_dir, "jotunheim_ice_normal.png"))
    save_gray_jpg(np.clip(0.24 + in1 * 0.34, 0.16, 0.72), os.path.join(out_dir, "jotunheim_ice_rough.jpg"), 88)
    print("[TEX] Generated Jotunheim PBR suite")


# =============================================================================
# 4. MADRIPOOR NEON SKY-MARKET (12x8)
# =============================================================================

def generate_madripoor_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 12, 8, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    canyon = {(5, 0), (6, 0), (5, 1), (6, 1), (5, 3), (6, 3), (5, 4), (6, 4), (5, 6), (6, 6), (5, 7), (6, 7)}
    bridges = {(5, 2), (6, 2), (5, 5), (6, 5)}
    billboards = {(2, 1), (9, 6)}
    kiosks = {(3, 3), (8, 4)}

    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=1401)
    n_med = tileable_fbm(img_h, img_w, 22, 30, octaves=4, seed=1402)
    n_fine = tileable_fbm(img_h, img_w, 72, 96, octaves=3, seed=1403)
    grit = np.random.default_rng(1404).random((img_h, img_w), dtype=np.float32)

    # Rain-slick midnight indigo-slate concrete rooftop slabs + glossy rainwater puddles!
    c_roof_dk = rgb_from_hex("#222536")
    c_roof_mid = rgb_from_hex("#353a50")
    c_roof_lt = rgb_from_hex("#4b526b")
    albedo = lerp_rgb(c_roof_dk, c_roof_mid, np.clip(n_macro * 0.6 + n_med * 0.4, 0.0, 1.0))
    albedo = lerp_rgb(albedo, c_roof_lt, np.clip((n_fine - 0.42) * 1.6, 0.0, 0.45))
    albedo *= (0.90 + 0.16 * n_fine + 0.06 * (grit - 0.5))[..., None]

    # Glossy rain puddles (mirroring neon lights!)
    puddle = np.clip((n_macro * 0.65 + n_med * 0.45 - 0.54) * 5.2, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#1a2238"), puddle * 0.35)
    height = 0.50 + (n_fine - 0.5) * 0.10 * (1.0 - puddle) - puddle * 0.06
    rough = np.clip(0.76 * (1.0 - puddle) + 0.14 * puddle, 0.12, 0.88)

    # Steel grated skybridge & tram walkway texture
    br_m = make_tile_mask(W, H, PPT, bridges, blur_px=1.5)
    gu = (gx_f * 10.0) % 1.0
    gv = (gy_f * 10.0) % 1.0
    tread = ((np.abs(gu - 0.5) + np.abs(gv - 0.5)) < 0.25).astype(np.float32)
    albedo = lerp_rgb(albedo, rgb_from_hex("#485266") + tread[..., None] * 0.08, br_m * 0.88)

    # Tarred rooftop concrete tile grid seams
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = 1.0 - np.clip((edge_t - 0.012) / 0.022, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#121420"), seam * 0.78)
    height -= seam * 0.26

    # Dramatic Cyberpunk Neon Reflections (Magenta/Cyan from billboards + warm golden lanterns from noodle stalls!)
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    refl_boost = 0.55 + puddle * 0.85
    for bx, by in billboards:
        d = np.sqrt((gx_f - (bx + 0.5)) ** 2 + (gy_f - (by + 0.5)) ** 2)
        g_mag = np.exp(-(d ** 2) / 1.45) * refl_boost
        g_cya = np.exp(-((gx_f - (bx + 0.9)) ** 2 + (gy_f - (by + 0.7)) ** 2) / 1.35) * refl_boost
        albedo = np.clip(albedo + rgb_from_hex("#ec4899")[None, None, :] * (g_mag * 0.34)[..., None] + rgb_from_hex("#22d3ee")[None, None, :] * (g_cya * 0.30)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + rgb_from_hex("#ec4899")[None, None, :] * (g_mag * 0.32)[..., None] + rgb_from_hex("#22d3ee")[None, None, :] * (g_cya * 0.26)[..., None], 0.0, 1.0)
    for kx, ky in kiosks:
        d = np.sqrt((gx_f - (kx + 0.5)) ** 2 + (gy_f - (ky + 0.5)) ** 2)
        g_gold = np.exp(-(d ** 2) / 0.95) * refl_boost
        albedo = np.clip(albedo + rgb_from_hex("#f59e0b")[None, None, :] * (g_gold * 0.42)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + rgb_from_hex("#f59e0b")[None, None, :] * (g_gold * 0.36)[..., None], 0.0, 1.0)

    # Deep Neon Street Canyon Asphalt Road below!
    road_rgb = lerp_rgb(rgb_from_hex("#141521"), rgb_from_hex("#242738"), n_fine)
    # Dashed yellow center road lane stripe down x = 6.0!
    lane = (np.abs(gx_f - 6.0) < 0.065).astype(np.float32) * (((gy_f * 1.6) % 1.0) < 0.55).astype(np.float32)
    road_rgb = lerp_rgb(road_rgb, rgb_from_hex("#eab308"), lane * 0.80)
    # Wet neon reflections on the street below
    st_pink = np.exp(-((gx_f - 5.3) ** 2) / 0.22) * (0.5 + 0.5 * np.sin(gy_f * 2.4))
    st_cyan = np.exp(-((gx_f - 6.7) ** 2) / 0.22) * (0.5 + 0.5 * np.cos(gy_f * 2.1))
    road_rgb = np.clip(road_rgb + rgb_from_hex("#ec4899")[None, None, :] * (st_pink * 0.48)[..., None] + rgb_from_hex("#22d3ee")[None, None, :] * (st_cyan * 0.45)[..., None], 0.0, 1.0)
    road_em = np.clip(rgb_from_hex("#ec4899")[None, None, :] * (st_pink * 0.45)[..., None] + rgb_from_hex("#22d3ee")[None, None, :] * (st_cyan * 0.42)[..., None] + rgb_from_hex("#eab308")[None, None, :] * (lane * 0.25)[..., None], 0.0, 1.0)
    can_m = make_tile_mask(W, H, PPT, canyon, blur_px=0.0)

    save_rgb_jpg(albedo, os.path.join(out_dir, "madripoor_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.6), os.path.join(out_dir, "madripoor_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "madripoor_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "madripoor_board_emissive.jpg"), 88)
    save_rgb_jpg(road_rgb, os.path.join(out_dir, "madripoor_canyon_albedo.jpg"), 90)
    save_rgb_jpg(road_em, os.path.join(out_dir, "madripoor_canyon_emissive.jpg"), 90)

    mob_alb = lerp_rgb(albedo, road_rgb, can_m)
    mob_em = lerp_rgb(emissive, road_em * 0.65, can_m)
    save_mobile_board_jpg(mob_alb, mob_em, os.path.join(mobile_dir, "diorama_madripoor_mob.jpg"), 768, 512, 0.90)

    # Seamless 512px Wet Noir Concrete & Skyscraper Paneling
    S = 512
    wbh, wmort, whash = ashlar_flagstones(S, S, 6, 4, warp_amt=0.025, mortar_w=0.036, seed=1450)
    wstreak = directional_brushed_noise(S, S, horiz=False, seed=1451)
    wcol = lerp_rgb(rgb_from_hex("#242838"), rgb_from_hex("#454c64"), np.clip(whash * 0.5 + wstreak * 0.5, 0.0, 1.0))
    wcol = lerp_rgb(wcol, rgb_from_hex("#12141e"), wmort * 0.80)
    save_rgb_jpg(wcol, os.path.join(out_dir, "madripoor_wall_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.35 + wbh * 0.52 + (wstreak - 0.5) * 0.1, 3.8, True), os.path.join(out_dir, "madripoor_wall_normal.png"))
    save_gray_jpg(np.clip(0.45 + wmort * 0.35 - wstreak * 0.14, 0.22, 0.90), os.path.join(out_dir, "madripoor_wall_rough.jpg"), 88)
    print("[TEX] Generated Madripoor PBR suite")


# =============================================================================
# 5. MIDTOWN SUBWAY & OSCORP VAULT (18x8)
# =============================================================================

def generate_subway_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 18, 8, 96
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    platforms = {
        (x, y) for x in [2, 3, 4, 13, 14, 15] for y in [1, 2, 5, 6]
    }
    tracks = {(x, y) for x in range(W) for y in (3, 4)}
    vats = {(7, 1), (10, 1)}

    n_macro = tileable_fbm(img_h, img_w, 6, 12, octaves=4, seed=1501)
    n_med = tileable_fbm(img_h, img_w, 20, 44, octaves=4, seed=1502)
    n_fine = tileable_fbm(img_h, img_w, 64, 144, octaves=3, seed=1503)
    grit = np.random.default_rng(1504).random((img_h, img_w), dtype=np.float32)

    # Gritty weathered NYC cream-taupe concrete station tiles
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.032, mortar_w=0.04, seed=1505)
    c_tile_dk = rgb_from_hex("#877f6d")
    c_tile_mid = rgb_from_hex("#aba28e")
    c_tile_lt = rgb_from_hex("#c7beaa")
    albedo = lerp_rgb(c_tile_dk, c_tile_mid, np.clip(bhash * 0.55 + n_macro * 0.45, 0.0, 1.0))
    albedo = lerp_rgb(albedo, c_tile_lt, np.clip((bhash - 0.52) * 1.8, 0.0, 0.65))
    albedo *= (0.86 + 0.20 * n_fine + 0.08 * (grit - 0.5))[..., None]
    albedo = lerp_rgb(albedo, rgb_from_hex("#3f3a31"), mort * 0.75)
    # Grimy concrete wear & dirt patches
    grime = np.clip((0.40 - n_med) * 2.5, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#4d483e"), grime * 0.42)
    height = 0.40 + bh * 0.42 + (n_fine - 0.5) * 0.08
    rough = 0.78 + mort * 0.14 - bhash * 0.06

    # Iconic bumpy YELLOW NYC tactile platform safety edges facing the tracks (y=2.82..3.00 and y=5.00..5.18)!
    plat_m = make_tile_mask(W, H, PPT, platforms, blur_px=1.0)
    tact_edge = plat_m * (((gy_f > 2.80) & (gy_f < 2.98)) | ((gy_f > 5.02) & (gy_f < 5.20))).astype(np.float32)
    bump_dots = (((gx_f * 16.0) % 1.0 - 0.5) ** 2 + ((gy_f * 16.0) % 1.0 - 0.5) ** 2 < 0.08).astype(np.float32)
    albedo = lerp_rgb(albedo, rgb_from_hex("#eab308"), tact_edge * (0.72 + 0.22 * bump_dots))
    height += tact_edge * bump_dots * 0.14

    # Central Sunken Double-Track Railway Ballast, Timber Crossties & Brushed Steel Rails (y in 3..5)!
    trk_m = make_tile_mask(W, H, PPT, tracks, blur_px=1.0)
    ballast = lerp_rgb(rgb_from_hex("#2a292b"), rgb_from_hex("#575452"), np.clip(n_fine * 0.65 + grit * 0.45, 0.0, 1.0))
    # Timber sleepers every 0.35 tiles along X
    tie = ((((gx_f * 3.0) % 1.0) < 0.42) & (((gy_f > 3.12) & (gy_f < 3.88)) | ((gy_f > 4.12) & (gy_f < 4.88)))).astype(np.float32)
    tie_col = lerp_rgb(rgb_from_hex("#382b22"), rgb_from_hex("#524032"), n_fine)
    trk_col = lerp_rgb(ballast, tie_col, tie * 0.90)
    # 4 Gleaming twin brushed-steel train rails (2 per track!)
    rail = (
        (np.abs(gy_f - 3.28) < 0.042) | (np.abs(gy_f - 3.72) < 0.042)
        | (np.abs(gy_f - 4.28) < 0.042) | (np.abs(gy_f - 4.72) < 0.042)
    ).astype(np.float32)
    trk_col = lerp_rgb(trk_col, rgb_from_hex("#b8c2cc"), rail * 0.92)
    albedo = lerp_rgb(albedo, trk_col, trk_m)
    height = height * (1.0 - trk_m) + (0.28 + grit * 0.14 + tie * 0.18 + rail * 0.32) * trk_m
    rough = rough * (1.0 - trk_m) + (0.90 - rail * 0.62) * trk_m

    # Breached Oscorp Bio-Lab Toxic Emerald Serum Spill & Radiant Green Lighting (x=6..11, y=0..2)!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    oscorp_glow = np.exp(-(((gx_f - 9.0) / 3.2) ** 2)) * np.exp(-(((gy_f - 0.6) / 1.8) ** 2))
    for vx, vy in vats:
        d = np.sqrt((gx_f - (vx + 0.5)) ** 2 + (gy_f - (vy + 0.5)) ** 2)
        oscorp_glow += 0.65 * np.exp(-(d ** 2) / 0.55)
    oscorp_glow = np.clip(oscorp_glow, 0.0, 1.0)
    c_oscorp = rgb_from_hex("#22c55e")
    albedo = np.clip(albedo + c_oscorp[None, None, :] * (oscorp_glow * 0.45)[..., None], 0.0, 1.0)
    emissive = np.clip(emissive + c_oscorp[None, None, :] * (oscorp_glow * 0.42)[..., None], 0.0, 1.0)

    # Crisp tactical grid seams
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = 1.0 - np.clip((edge_t - 0.012) / 0.022, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#24221e"), seam * (0.58 - 0.25 * trk_m))
    height -= seam * 0.22 * (1.0 - trk_m * 0.5)

    save_rgb_jpg(albedo, os.path.join(out_dir, "subway_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.8), os.path.join(out_dir, "subway_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "subway_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "subway_board_emissive.jpg"), 88)
    save_mobile_board_jpg(albedo, emissive, os.path.join(mobile_dir, "diorama_subway_mob.jpg"), 864, 384, 0.88)

    # Seamless 512px Grimy NYC Cream Ceramic Subway Brick Wall Tile w/ Green Mosaic Band!
    S = 512
    wbh, wmort, whash = ashlar_flagstones(S, S, 14, 7, warp_amt=0.018, mortar_w=0.045, seed=1550)
    wn = tileable_fbm(S, S, 10, 10, octaves=4, seed=1551)
    v_w = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    green_band = ((v_w > 0.24) & (v_w < 0.34)).astype(np.float32)
    wcol = lerp_rgb(rgb_from_hex("#b5ae9a"), rgb_from_hex("#ddd7c5"), np.clip(whash * 0.5 + wn * 0.5, 0.0, 1.0))
    wcol = lerp_rgb(wcol, rgb_from_hex("#23533a"), green_band * 0.88)
    wcol = lerp_rgb(wcol, rgb_from_hex("#423d33"), wmort * 0.80)
    wcol *= (0.85 + 0.20 * wn)[..., None]
    save_rgb_jpg(wcol, os.path.join(out_dir, "subway_tile_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.32 + wbh * 0.55, 3.6, True), os.path.join(out_dir, "subway_tile_normal.png"))
    save_gray_jpg(np.clip(0.36 + wmort * 0.50 + (1.0 - wn) * 0.16, 0.22, 0.94), os.path.join(out_dir, "subway_tile_rough.jpg"), 88)
    print("[TEX] Generated Midtown Subway PBR suite")


# =============================================================================
# 6. THE QUANTUM REALM (14x14)
# =============================================================================

def generate_quantum_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 14, 14, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    islands = (
        {(x, y) for x in (2, 3, 4) for y in (2, 3, 4)}
        | {(x, y) for x in (9, 10, 11) for y in (2, 3, 4)}
        | {(x, y) for x in (2, 3, 4) for y in (9, 10, 11)}
        | {(x, y) for x in (9, 10, 11) for y in (9, 10, 11)}
    )
    lbridges = (
        {(x, 3) for x in (5, 6, 7, 8)} | {(x, 10) for x in (5, 6, 7, 8)}
        | {(3, y) for y in (5, 6, 7, 8)} | {(10, y) for y in (5, 6, 7, 8)}
    )

    n_macro = tileable_fbm(img_h, img_w, 7, 7, octaves=4, seed=1601)
    n_med = tileable_fbm(img_h, img_w, 24, 24, octaves=4, seed=1602)
    n_fine = tileable_fbm(img_h, img_w, 76, 76, octaves=3, seed=1603)

    # Cosmic Starry Subatomic Nebula Floor (`elev = 0`) with Delicate Glowing Holographic Tile Grid!
    neb = _starfield_nebula(img_h, img_w, seed=1610, col_bg="#070514", col_neb1="#3b1261", col_neb2="#0b4f6c", col_neb3="#7d144a")
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    holo_grid = np.clip((0.022 - edge_t) / 0.015, 0.0, 1.0)
    grid_col = lerp_rgb(rgb_from_hex("#06b6d4"), rgb_from_hex("#d946ef"), np.clip(gx_f / W * 0.65 + gy_f / H * 0.35, 0.0, 1.0))
    grid_col = lerp_rgb(grid_col, rgb_from_hex("#eab308"), np.exp(-((gx_f - 7.0) ** 2 + (gy_f - 7.0) ** 2) / 14.0) * 0.65)
    albedo = np.clip(neb + grid_col * (holo_grid * 0.55)[..., None], 0.0, 1.0)
    emissive = np.clip(neb * 0.38 + grid_col * (holo_grid * 0.62)[..., None], 0.0, 1.0)
    height = 0.42 + holo_grid * 0.10 + (n_fine - 0.5) * 0.06
    rough = np.clip(0.32 - holo_grid * 0.10, 0.16, 0.72)

    # 4 Floating Iridescent Crystalline Islands (`elev = 1`)
    isl_m = make_tile_mask(W, H, PPT, islands, blur_px=1.5)
    _, qv_e, qv_id = voronoi_periodic(img_h, img_w, 28, 28, jitter=0.86, seed=1620)
    isl_col = lerp_rgb(rgb_from_hex("#1e1b38"), rgb_from_hex("#354166"), np.clip(qv_id * 0.55 + n_med * 0.45, 0.0, 1.0))
    isl_col = lerp_rgb(isl_col, rgb_from_hex("#8b3fd9"), np.clip((n_macro - 0.48) * 1.8, 0.0, 0.45))
    isl_col = lerp_rgb(isl_col, rgb_from_hex("#2dd4bf"), np.clip((0.045 - qv_e) / 0.045, 0.0, 1.0) * 0.45)
    # Crisp antique-gold & dark tile seams on floating island decks
    isl_seam = 1.0 - np.clip((edge_t - 0.012) / 0.020, 0.0, 1.0)
    isl_col = lerp_rgb(isl_col, rgb_from_hex("#c29b52"), isl_seam * 0.72)
    albedo = lerp_rgb(albedo, isl_col, isl_m)
    emissive = lerp_rgb(emissive, rgb_from_hex("#2dd4bf")[None, None, :] * (np.clip((0.045 - qv_e) / 0.045, 0.0, 1.0) * 0.25)[..., None], isl_m)
    height = height * (1.0 - isl_m) + (0.48 + qv_e * 0.22 - isl_seam * 0.20) * isl_m
    rough = rough * (1.0 - isl_m) + (0.42 - isl_seam * 0.12) * isl_m

    # 4 Glowing Plasma Energy Light-Bridges (rich magenta-to-cyan energy streams!)
    lb_m = make_tile_mask(W, H, PPT, lbridges, blur_px=1.5)
    is_horiz_br = ((gy_f < 4.5) | (gy_f > 9.5)).astype(np.float32)
    grad_along = np.clip((gx_f - 5.0) / 4.0, 0.0, 1.0) * is_horiz_br + np.clip((gy_f - 5.0) / 4.0, 0.0, 1.0) * (1.0 - is_horiz_br)
    stream = np.sin((fy * 4.0 * is_horiz_br + fx * 4.0 * (1.0 - is_horiz_br) + n_med * 2.2) * math.pi) * 0.5 + 0.5
    lb_col = lerp_rgb(rgb_from_hex("#0891b2"), rgb_from_hex("#c026d3"), grad_along)
    lb_col = lerp_rgb(lb_col, rgb_from_hex("#a5f3fc"), stream * 0.42)
    albedo = lerp_rgb(albedo, lb_col, lb_m)
    emissive = lerp_rgb(emissive, lb_col * 0.62, lb_m)
    rough = rough * (1.0 - lb_m) + 0.20 * lb_m

    # 4 Paired Corner Quantum Warp Rings!
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 2, 2, "#22d3ee")
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 11, 11, "#22d3ee")
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 11, 2, "#e879f9")
    albedo, emissive, height, rough = _add_warp_pad(albedo, emissive, height, rough, gx_f, gy_f, 2, 11, "#e879f9")

    save_rgb_jpg(albedo, os.path.join(out_dir, "quantum_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.2), os.path.join(out_dir, "quantum_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "quantum_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "quantum_board_emissive.jpg"), 90)
    save_mobile_board_jpg(albedo, emissive, os.path.join(mobile_dir, "diorama_quantum_mob.jpg"), 784, 784, 0.85)

    # Seamless 512px Faceted Iridescent Quantum Crystal Rock
    S = 512
    _, qc_e, qc_id = voronoi_periodic(S, S, 10, 10, jitter=0.90, seed=1660)
    qn = tileable_fbm(S, S, 10, 10, octaves=4, seed=1661)
    qcol = lerp_rgb(rgb_from_hex("#2d1b54"), rgb_from_hex("#0f766e"), np.clip(qc_id * 0.65 + qn * 0.4, 0.0, 1.0))
    qcol = lerp_rgb(qcol, rgb_from_hex("#d946ef"), np.clip((0.06 - qc_e) / 0.06, 0.0, 1.0) * 0.62)
    save_rgb_jpg(qcol, os.path.join(out_dir, "quantum_crystal_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.30 + qc_e * 0.55 + qn * 0.15, 4.4, True), os.path.join(out_dir, "quantum_crystal_normal.png"))
    save_gray_jpg(np.clip(0.26 + qn * 0.30, 0.16, 0.70), os.path.join(out_dir, "quantum_crystal_rough.jpg"), 88)
    print("[TEX] Generated Quantum Realm PBR suite")


# =============================================================================
# 7. CAIRO: APOCALYPSE'S SOLAR ZIGGURAT (16x14)
# =============================================================================

def generate_cairo_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 16, 14, 96
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    elev1 = {
        (6, 4), (7, 4), (8, 4), (9, 4),
        (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (10, 5),
        (5, 6), (6, 6), (9, 6), (10, 6),
        (5, 7), (6, 7), (9, 7), (10, 7),
        (5, 8), (6, 8), (7, 8), (8, 8), (9, 8), (10, 8),
        (6, 9), (7, 9), (8, 9), (9, 9),
    }
    elev2 = {(7, 6), (8, 6), (7, 7), (8, 7)}
    monuments = {(5, 2), (10, 2), (3, 2), (12, 2), (3, 11), (12, 11), (1, 6), (14, 7)}

    n_macro = tileable_fbm(img_h, img_w, 7, 8, octaves=4, seed=1701)
    n_med = tileable_fbm(img_h, img_w, 26, 30, octaves=4, seed=1702)
    n_fine = tileable_fbm(img_h, img_w, 84, 96, octaves=3, seed=1703)
    grit = np.random.default_rng(1704).random((img_h, img_w), dtype=np.float32)

    # Sun-baked Egyptian golden limestone temple paving + wind-blown desert sand drifts!
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.04, mortar_w=0.04, seed=1705)
    c_egy_dk = rgb_from_hex("#b59058")
    c_egy_mid = rgb_from_hex("#d6b57c")
    c_egy_lt = rgb_from_hex("#ebd09c")
    c_sand = rgb_from_hex("#e8cc93")

    st = lerp_rgb(c_egy_dk, c_egy_mid, np.clip(bhash * 0.56 + n_macro * 0.44, 0.0, 1.0))
    st = lerp_rgb(st, c_egy_lt, np.clip((bhash - 0.50) * 1.8, 0.0, 0.65))
    st *= (0.90 + 0.16 * n_fine + 0.06 * (grit - 0.5))[..., None]
    st = lerp_rgb(st, rgb_from_hex("#694d28"), mort * 0.72)

    # Organic wind-blown desert sand drifts sweeping across courtyard corners!
    e1_m = make_tile_mask(W, H, PPT, elev1, blur_px=2.0)
    e2_m = make_tile_mask(W, H, PPT, elev2, blur_px=1.5)
    zigg_m = np.clip(e1_m + e2_m, 0.0, 1.0)
    rip = np.sin((gx_f * 3.8 + gy_f * 2.1 + n_macro * 3.8) * math.pi) * 0.5 + 0.5
    sand_drift = np.clip((n_macro * 0.78 + n_med * 0.35 - 0.48) * 2.4, 0.0, 1.0) * (1.0 - zigg_m * 0.85)
    sand_col = lerp_rgb(rgb_from_hex("#d4af70"), c_sand, rip * 0.55 + n_fine * 0.45) * (0.91 + 0.12 * grit)[..., None]
    albedo = lerp_rgb(st, sand_col, sand_drift * 0.78)

    # Brighten sunlit Ziggurat terraces + paint ornate turquoise Celestial border inlays!
    albedo = np.clip(albedo * (1.0 + 0.06 * e1_m + 0.12 * e2_m)[..., None], 0.0, 1.0)
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)

    # Radiant Celestial Summit Energy Portal Ring centered at (8.0, 7.0) on Level 2!
    rc = np.sqrt((gx_f - 8.0) ** 2 + (gy_f - 7.0) ** 2)
    ang = np.arctan2(gy_f - 7.0, gx_f - 8.0)
    sum_ring1 = e2_m * np.exp(-((rc - 0.76) ** 2) / 0.0022)
    sum_ring2 = e2_m * np.exp(-((rc - 0.46) ** 2) / 0.0018)
    sum_core = e2_m * np.exp(-(rc ** 2) / 0.14)
    sum_rays = e2_m * (np.abs(np.sin(ang * 4.0)) < 0.055).astype(np.float32) * (rc < 0.78).astype(np.float32)
    c_cel = rgb_from_hex("#38bdf8")
    c_cel_hi = rgb_from_hex("#e0f2fe")
    albedo = lerp_rgb(albedo, rgb_from_hex("#1e2430"), e2_m * np.clip((0.86 - rc) / 0.08, 0.0, 0.45))
    sum_glow = np.clip(sum_ring1 + sum_ring2 * 0.9 + sum_rays * 0.75 + sum_core * 0.85, 0.0, 1.0)
    albedo = lerp_rgb(albedo, c_cel_hi, sum_glow * 0.88)
    emissive += c_cel[None, None, :] * (sum_glow * 0.90 + sum_core * 0.45)[..., None]

    # Subtle etched turquoise Celestial hieroglyph frame around Level-1 outer ziggurat edge
    zig_edge = e1_m * (
        (np.abs(gx_f - 5.12) < 0.04) | (np.abs(gx_f - 10.88) < 0.04)
        | (np.abs(gy_f - 4.12) < 0.04) | (np.abs(gy_f - 9.88) < 0.04)
    ).astype(np.float32)
    albedo = lerp_rgb(albedo, rgb_from_hex("#14b8a6"), zig_edge * 0.75)
    emissive += rgb_from_hex("#14b8a6")[None, None, :] * (zig_edge * 0.55)[..., None]

    # Crisp tactical grid seams + baked AO around obelisks & Anubis guardian statues
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    seam = 1.0 - np.clip((edge_t - 0.012) / 0.022, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#5a4020"), seam * (0.64 - 0.30 * sand_drift))
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    for mx, my in monuments:
        add_radial_stamp(ao, gx_f, gy_f, mx + 0.5, my + 0.5, 0.65, 0.65, 0.32)
    albedo *= (1.0 - np.clip(ao, 0.0, 0.38))[..., None]

    height = 0.38 + bh * 0.44 * (1.0 - sand_drift * 0.6) + sand_drift * rip * 0.14 - seam * 0.24
    rough = np.clip(0.80 + mort * 0.12 + sand_drift * 0.08 - sum_glow * 0.45, 0.22, 0.96)

    save_rgb_jpg(albedo, os.path.join(out_dir, "cairo_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.6), os.path.join(out_dir, "cairo_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "cairo_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "cairo_board_emissive.jpg"), 88)
    save_mobile_board_jpg(albedo, emissive, os.path.join(mobile_dir, "diorama_cairo_mob.jpg"), 768, 672, 0.85)

    # Seamless 512px Egyptian Dressed Sandstone + Turquoise Hieroglyph Frieze Band
    S = 512
    wbh, wmort, whash = ashlar_flagstones(S, S, 8, 4, warp_amt=0.036, mortar_w=0.048, seed=1750)
    wn = tileable_fbm(S, S, 10, 10, octaves=4, seed=1751)
    v_w = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    u_w = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    frieze = ((v_w > 0.12) & (v_w < 0.20)).astype(np.float32) * (((u_w * 24.0) % 1.0) < 0.62).astype(np.float32)
    wcol = lerp_rgb(c_egy_dk, c_egy_lt, np.clip(whash * 0.58 + wn * 0.42, 0.0, 1.0))
    wcol = lerp_rgb(wcol, rgb_from_hex("#5a4020"), wmort * 0.82)
    wcol = lerp_rgb(wcol, rgb_from_hex("#1d8a80"), frieze * 0.72)
    save_rgb_jpg(wcol, os.path.join(out_dir, "cairo_stone_albedo.jpg"), 90)
    save_normal_png(height_to_normal(0.3 + wbh * 0.56 - frieze * 0.14, 4.2, True), os.path.join(out_dir, "cairo_stone_normal.png"))
    save_gray_jpg(np.clip(0.82 + wmort * 0.14, 0.62, 0.98), os.path.join(out_dir, "cairo_stone_rough.jpg"), 88)
    print("[TEX] Generated Cairo Ziggurat PBR suite")


def generate_wave2_all():
    t0 = time.time()
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(MOBILE_DIR, exist_ok=True)
    generate_knowhere_textures()
    generate_atlantis_textures()
    generate_jotunheim_textures()
    generate_madripoor_textures()
    generate_subway_textures()
    generate_quantum_textures()
    generate_cairo_textures()
    print(f"[TEX WAVE 2] All 7 new Full-3D Diorama PBR texture suites synthesized in {time.time() - t0:.2f}s!")


if __name__ == "__main__":
    generate_wave2_all()
