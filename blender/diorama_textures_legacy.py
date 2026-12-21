"""
Legacy-to-Diorama Studio PBR Texture Synthesizer for Hero Tabletop's 10 Classic Arenas:
  1. alley       (8x6)   — Alleyway Ambush (cozy wet plum-brick cobblestones, amber lamps, pink bodega neon)
  2. manhattan   (10x8)  — Downtown Manhattan (golden-hour NYC asphalt crosswalks, granite sidewalks, brownstone)
  3. helicarrier (12x8)  — Helicarrier Deck (naval-steel flight deck, cyan S.H.I.E.L.D. emblem, runway stripes)
  4. latveria    (12x10) — Castle Doom (moonlit gothic slate flagstones, emerald & gold Latverian arcane seal)
  5. nexus       (14x10) — Grand Sanctum Nexus (mahogany parquet, cream/obsidian marble, golden Seal of Vishanti)
  6. stark       (16x12) — Stark Tower Plaza (white granite pavers, cyan fiber-optic grid, Arc Reactor & helipads)
  7. asgard      (18x12) — Asgard Bifrost Bridge (prismatic rainbow crystal tiles, gold Nordic seams, cosmic void)
  8. wakanda     (20x14) — Wakanda Citadel Basin (sunlit sandstone, basalt tribal avenues, glowing violet Vibranium)
  9. danger      (22x14) — X-Mansion Danger Grounds (titanium deck, hazard stripes, cyan holo-grates, crimson rings)
 10. titan       (24x16) — Titan Wasteland (burnt-sienna alien dust, cracked basalt plazas, glowing crimson fissures)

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
from diorama_textures_wave2 import _starfield_nebula


def _save_wall_suite(prefix, albedo, height, rough, out_dir=TEX_DIR, normal_strength=3.0):
    save_rgb_jpg(albedo, os.path.join(out_dir, f"{prefix}_albedo.jpg"), 89)
    save_normal_png(height_to_normal(height, normal_strength), os.path.join(out_dir, f"{prefix}_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, f"{prefix}_rough.jpg"), 86)


def _save_mob(albedo, emissive, path, W, H, max_w=784, gain=0.72):
    out_w = max_w
    out_h = max(256, int(round(max_w * H / float(W))))
    em = emissive if emissive is not None else np.zeros_like(albedo)
    save_mobile_board_jpg(albedo, em, path, out_w, out_h, emissive_gain=gain)


def _grid_seam(fx, fy, inner=0.012, fade=0.022):
    edge_t = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    return 1.0 - np.clip((edge_t - inner) / fade, 0.0, 1.0)


def _draw_segment_mask(gx_f, gy_f, x0, y0, x1, y1, half_w):
    """Anti-aliased line-segment mask in tile coordinates."""
    vx, vy = x1 - x0, y1 - y0
    l2 = max(1e-6, vx * vx + vy * vy)
    t = np.clip(((gx_f - x0) * vx + (gy_f - y0) * vy) / l2, 0.0, 1.0)
    px = x0 + t * vx
    py = y0 + t * vy
    d = np.sqrt((gx_f - px) ** 2 + (gy_f - py) ** 2)
    return np.clip((half_w - d) / max(0.012, half_w * 0.35), 0.0, 1.0)


# =============================================================================
# 1. ALLEYWAY AMBUSH (8x6) — Cozy Hell's Kitchen Rain-Slicked Brick Vignette!
# =============================================================================

def generate_alley_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 8, 6, 128
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 4, 6, octaves=4, seed=2101)
    n_med = tileable_fbm(img_h, img_w, 16, 20, octaves=4, seed=2102)
    n_fine = tileable_fbm(img_h, img_w, 64, 80, octaves=3, seed=2103)
    grit = np.random.default_rng(2104).random((img_h, img_w), dtype=np.float32)

    # Rich running-bond Hell's Kitchen wet plum-charcoal brick cobblestones!
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 6, W * 4, warp_amt=0.025, mortar_w=0.055, seed=2105)
    c_dk = rgb_from_hex("#2d242d")
    c_mid = rgb_from_hex("#453640")
    c_warm = rgb_from_hex("#593f3b")
    albedo = lerp_rgb(c_dk, c_mid, np.clip(bhash * 0.65 + n_macro * 0.35, 0.0, 1.0))
    albedo = lerp_rgb(albedo, c_warm, np.clip((bhash - 0.55) * 1.9, 0.0, 0.55))
    albedo *= (0.88 + 0.18 * n_fine + 0.07 * (grit - 0.5))[..., None]
    albedo = lerp_rgb(albedo, rgb_from_hex("#161219"), mort * 0.82)
    height = 0.42 + bh * 0.38 + (n_fine - 0.5) * 0.08
    rough = 0.72 + mort * 0.16 - bhash * 0.08

    # Concrete curb sidewalks along x=0 (West) and x=7 (East) — matching cozy alley concept!
    sw_tiles = {(0, y) for y in range(H)} | {(7, y) for y in range(H)}
    sw_m = make_tile_mask(W, H, PPT, sw_tiles, blur_px=1.5)
    sh_s, sm_s, s_id = ashlar_flagstones(img_h, img_w, H * 2, W, warp_amt=0.015, mortar_w=0.03, seed=2106)
    sw_col = lerp_rgb(rgb_from_hex("#6a6468"), rgb_from_hex("#877f7d"), np.clip(s_id * 0.5 + n_med * 0.5, 0.0, 1.0))
    sw_col = lerp_rgb(sw_col, rgb_from_hex("#2d292d"), sm_s * 0.68)
    albedo = lerp_rgb(albedo, sw_col, sw_m)
    height = height * (1.0 - sw_m) + (0.56 + sh_s * 0.22) * sw_m
    rough = rough * (1.0 - sw_m) + (0.68 + sm_s * 0.14) * sw_m

    # Warm brick-topped fire-escape elevated loading docks at (0,2..3) & (7,2..3)
    elev_m = make_tile_mask(W, H, PPT, {(0, 2), (0, 3), (7, 2), (7, 3)}, blur_px=1.5)
    eb_h, eb_m, eb_id = ashlar_flagstones(img_h, img_w, H * 7, W * 5, warp_amt=0.02, mortar_w=0.06, seed=2107)
    dock_col = lerp_rgb(rgb_from_hex("#7c3a2d"), rgb_from_hex("#a8523d"), np.clip(eb_id * 0.65 + n_med * 0.35, 0.0, 1.0))
    dock_col = lerp_rgb(dock_col, rgb_from_hex("#3a221d"), eb_m * 0.78)
    albedo = lerp_rgb(albedo, dock_col, elev_m)
    height = height * (1.0 - elev_m) + (0.50 + eb_h * 0.32) * elev_m

    # Yellow dashed loading-zone edge stripes along x=1.08 & x=6.92
    dash_y = ((gy_f * 2.2) % 1.0 < 0.58).astype(np.float32)
    y_bar_l = np.clip((0.055 - np.abs(gx_f - 1.08)) / 0.015, 0.0, 1.0) * dash_y
    y_bar_r = np.clip((0.055 - np.abs(gx_f - 6.92)) / 0.015, 0.0, 1.0) * dash_y
    y_bar = np.clip(y_bar_l + y_bar_r, 0.0, 1.0) * (1.0 - sw_m)
    albedo = lerp_rgb(albedo, rgb_from_hex("#e0a626"), y_bar * 0.72)

    # Glossy rain puddles reflecting cozy amber streetlights & soft magenta bodega neon!
    puddle = np.clip((n_macro * 0.72 + n_med * 0.28 - 0.58) / 0.14, 0.0, 1.0) * (1.0 - sw_m)
    # Explicit cozy signature puddle near West lamps (1.85, 2.55) and East neon (6.1, 2.2)
    add_radial_stamp(puddle, gx_f, gy_f, 1.85, 2.60, 0.55, 0.42, 0.95)
    add_radial_stamp(puddle, gx_f, gy_f, 5.95, 2.15, 0.60, 0.50, 0.85)
    puddle = np.clip(puddle, 0.0, 1.0) * (1.0 - sw_m)
    albedo = lerp_rgb(albedo, rgb_from_hex("#1e1a26"), puddle * 0.35)
    rough = rough * (1.0 - puddle * 0.80) + 0.12 * (puddle * 0.80)
    height = height * (1.0 - puddle * 0.75) + 0.36 * (puddle * 0.75)

    # Cast-iron manhole covers at (2.8, 3.0) and (5.3, 3.0)
    for mx, my in ((2.65, 3.0), (5.35, 3.0)):
        dm = np.sqrt((gx_f - mx) ** 2 + (gy_f - my) ** 2)
        mc = np.clip((0.26 - dm) / 0.02, 0.0, 1.0)
        m_ring = np.exp(-((dm - 0.23) ** 2) / 0.0005)
        albedo = lerp_rgb(albedo, rgb_from_hex("#494f59"), mc * 0.82)
        albedo = lerp_rgb(albedo, rgb_from_hex("#767e8c"), m_ring * 0.65)
        height = height * (1.0 - mc) + (0.48 + m_ring * 0.08) * mc
        rough = rough * (1.0 - mc) + 0.42 * mc

    # Warm golden-amber streetlamp light pools on West flank + chimney center lantern + cozy pink bodega glow on East!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    # West streetlamps at (0.7, 1.5) and (0.7, 4.4) + center chimney lantern (4.5, 3.5)
    for lx, ly, rad, strength in ((0.85, 1.7, 1.65, 0.52), (0.85, 4.2, 1.50, 0.44), (4.50, 3.50, 1.15, 0.34)):
        d2 = (gx_f - lx) ** 2 + (gy_f - ly) ** 2
        g = np.exp(-d2 / (rad * rad))
        c_amb = rgb_from_hex("#fbbf24")
        albedo = np.clip(albedo + c_amb[None, None, :] * (g * (strength + puddle * 0.36))[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + c_amb[None, None, :] * (g * (strength * 0.48 + puddle * 0.42))[..., None], 0.0, 1.0)

    # Cozy East bodega/pizza pink-magenta neon reflection spill!
    d2_e = ((gx_f - 7.15) / 1.55) ** 2 + ((gy_f - 1.55) / 1.45) ** 2
    g_e = np.exp(-d2_e)
    c_pink = rgb_from_hex("#f472b6")
    albedo = np.clip(albedo + c_pink[None, None, :] * (g_e * (0.46 + puddle * 0.38))[..., None], 0.0, 1.0)
    emissive = np.clip(emissive + c_pink[None, None, :] * (g_e * (0.36 + puddle * 0.42))[..., None], 0.0, 1.0)

    # Crisp tactical square grid seams
    seam = _grid_seam(fx, fy, 0.011, 0.020)
    albedo = lerp_rgb(albedo, rgb_from_hex("#120f16"), seam * 0.62)
    height -= seam * 0.22

    # Subtle contact AO under central dumpster (3,2) & brick chimney (4,3)
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    add_radial_stamp(ao, gx_f, gy_f, 3.5, 2.5, 0.62, 0.56, 0.34)
    add_radial_stamp(ao, gx_f, gy_f, 4.5, 3.5, 0.52, 0.52, 0.28)
    albedo *= (1.0 - np.clip(ao, 0.0, 0.4))[..., None]

    save_rgb_jpg(albedo, os.path.join(out_dir, "alley_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.5), os.path.join(out_dir, "alley_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "alley_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "alley_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_alley_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Red-Brick Tenement Wall Suite (`alley_wall_*`)
    ws = 512
    wn = tileable_fbm(ws, ws, 10, 10, octaves=4, seed=2120)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 16, 8, warp_amt=0.02, mortar_w=0.065, seed=2121)
    walb = lerp_rgb(rgb_from_hex("#6a2c24"), rgb_from_hex("#9c4435"), np.clip(wbid * 0.65 + wn * 0.35, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#4d3c39"), wmort * 0.85)
    _save_wall_suite("alley_wall", walb, 0.36 + wbh * 0.52, 0.80 + wmort * 0.14, out_dir, 3.6)


# =============================================================================
# 2. DOWNTOWN MANHATTAN (10x8) — Golden-Hour Classic Midtown NYC Intersection!
# =============================================================================

def generate_manhattan_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 10, 8, 112
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 5, 6, octaves=4, seed=2201)
    n_med = tileable_fbm(img_h, img_w, 22, 26, octaves=4, seed=2202)
    n_fine = tileable_fbm(img_h, img_w, 84, 100, octaves=3, seed=2203)
    grit = np.random.default_rng(2204).random((img_h, img_w), dtype=np.float32)

    # Classic weathered Midtown asphalt roadway!
    albedo = lerp_rgb(rgb_from_hex("#3b3f47"), rgb_from_hex("#50555e"), np.clip(n_macro * 0.55 + n_med * 0.45, 0.0, 1.0))
    albedo *= (0.90 + 0.14 * n_fine + 0.08 * (grit - 0.5))[..., None]
    height = 0.44 + (n_fine - 0.5) * 0.10 + (grit - 0.5) * 0.05
    rough = 0.80 + (n_med - 0.5) * 0.12

    # 4 Corner Midtown Granite Sidewalks (outside central crossroad x=3..7, y=2..6)
    sw_mask = (((gx_f < 3.0) | (gx_f > 7.0)) & ((gy_f < 2.0) | (gy_f > 6.0))).astype(np.float32)
    # Also side sidewalks along x=0..2 (y=2..6) & x=8..10 (y=2..6) for brownstone rooftops & newsstands
    elev_mask = make_tile_mask(W, H, PPT, {(1, 3), (1, 4), (8, 3), (8, 4)}, blur_px=1.0)
    side_walk = ((gx_f < 2.15) | (gx_f > 7.85)).astype(np.float32)
    sw_all = np.clip(sw_mask + side_walk, 0.0, 1.0)
    sh, sm, sid = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.01, mortar_w=0.032, seed=2205)
    sw_col = lerp_rgb(rgb_from_hex("#a8a196"), rgb_from_hex("#c7bfb2"), np.clip(sid * 0.45 + n_macro * 0.55, 0.0, 1.0))
    sw_col *= (0.92 + 0.12 * n_fine)[..., None]
    sw_col = lerp_rgb(sw_col, rgb_from_hex("#5c564e"), sm * 0.72)
    albedo = lerp_rgb(albedo, sw_col, sw_all * (1.0 - elev_mask))
    height = height * (1.0 - sw_all) + (0.58 + sh * 0.18) * sw_all
    rough = rough * (1.0 - sw_all) + (0.76 + sm * 0.12) * sw_all

    # Tar-and-gravel Midtown brownstone rooftops on elevated tiles (1,3..4) & (8,3..4)
    roof_col = lerp_rgb(rgb_from_hex("#6a584c"), rgb_from_hex("#877365"), np.clip(n_med * 0.6 + n_fine * 0.4, 0.0, 1.0))
    albedo = lerp_rgb(albedo, roof_col, elev_mask)

    # Crisp NYC Double-Yellow Centerlines (vertical x=5.0 outside intersection & horizontal y=4.0 outside intersection)
    road_only = 1.0 - sw_all
    in_center_box = ((gx_f > 3.15) & (gx_f < 6.85) & (gy_f > 2.15) & (gy_f < 5.85)).astype(np.float32)
    dy_v = ((np.abs(gx_f - 4.92) < 0.045) | (np.abs(gx_f - 5.08) < 0.045)).astype(np.float32) * (1.0 - in_center_box) * road_only
    dy_h = ((np.abs(gy_f - 3.92) < 0.045) | (np.abs(gy_f - 4.08) < 0.045)).astype(np.float32) * (1.0 - in_center_box) * road_only
    albedo = lerp_rgb(albedo, rgb_from_hex("#e8b82e"), np.clip(dy_v + dy_h, 0.0, 1.0) * 0.88)

    # Iconic White Zebra Pedestrian Crosswalks framing the central intersection!
    stripe_x = ((gx_f * 3.0) % 1.0 < 0.52).astype(np.float32)
    stripe_y = ((gy_f * 3.0) % 1.0 < 0.52).astype(np.float32)
    cw_n = ((gy_f > 2.18) & (gy_f < 2.86) & (gx_f > 3.18) & (gx_f < 6.82)).astype(np.float32) * stripe_x
    cw_s = ((gy_f > 5.14) & (gy_f < 5.82) & (gx_f > 3.18) & (gx_f < 6.82)).astype(np.float32) * stripe_x
    cw_w = ((gx_f > 3.08) & (gx_f < 3.74) & (gy_f > 2.25) & (gy_f < 5.75)).astype(np.float32) * stripe_y
    cw_e = ((gx_f > 6.26) & (gx_f < 6.92) & (gy_f > 2.25) & (gy_f < 5.75)).astype(np.float32) * stripe_y
    cw = np.clip(cw_n + cw_s + cw_w + cw_e, 0.0, 1.0) * road_only
    albedo = lerp_rgb(albedo, rgb_from_hex("#e4e6ea"), cw * (0.76 + 0.14 * n_med))

    # Central intersection manhole cover
    dm = np.sqrt((gx_f - 5.0) ** 2 + (gy_f - 4.0) ** 2)
    mc = np.clip((0.24 - dm) / 0.02, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#5e564e"), mc * 0.85)

    # Crisp tactical grid seams + subtle contact AO under Yellow Cab (4,3)
    seam = _grid_seam(fx, fy, 0.011, 0.020)
    albedo = lerp_rgb(albedo, rgb_from_hex("#1e2126"), seam * 0.52)
    height -= seam * 0.18
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    add_radial_stamp(ao, gx_f, gy_f, 4.5, 3.5, 0.62, 0.55, 0.30)
    albedo *= (1.0 - np.clip(ao, 0.0, 0.35))[..., None]

    save_rgb_jpg(albedo, os.path.join(out_dir, "manhattan_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.0), os.path.join(out_dir, "manhattan_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "manhattan_board_rough.jpg"), 88)
    _save_mob(albedo, None, os.path.join(mobile_dir, "diorama_manhattan_mob.jpg"), W, H)

    # 512px Seamless Midtown Warm Brownstone Brick Wall Suite (`manhattan_wall_*`)
    ws = 512
    wn = tileable_fbm(ws, ws, 10, 10, octaves=4, seed=2220)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 14, 7, warp_amt=0.018, mortar_w=0.055, seed=2221)
    walb = lerp_rgb(rgb_from_hex("#7a4432"), rgb_from_hex("#a8624a"), np.clip(wbid * 0.6 + wn * 0.4, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#52453e"), wmort * 0.82)
    _save_wall_suite("manhattan_wall", walb, 0.36 + wbh * 0.50, 0.82 + wmort * 0.12, out_dir, 3.4)


# =============================================================================
# 3. HELICARRIER DECK (12x8) — S.H.I.E.L.D. Airborne Flight Deck!
# =============================================================================

def generate_helicarrier_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 12, 8, 104
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=2301)
    n_med = tileable_fbm(img_h, img_w, 24, 32, octaves=4, seed=2302)
    brush = directional_brushed_noise(img_h, img_w, horiz=True, seed=2303)
    grit = np.random.default_rng(2304).random((img_h, img_w), dtype=np.float32)

    # Dark weathered naval-steel flight deck plating
    albedo = lerp_rgb(rgb_from_hex("#353e4a"), rgb_from_hex("#4e5968"), np.clip(n_macro * 0.5 + brush * 0.5, 0.0, 1.0))
    albedo *= (0.90 + 0.14 * n_med + 0.06 * (grit - 0.5))[..., None]
    height = 0.48 + (brush - 0.5) * 0.12
    rough = 0.56 + (n_med - 0.5) * 0.16

    # White & electric-cyan flight runway lanes running North-South (x=2.2..9.8)
    edge_l = np.clip((0.06 - np.abs(gx_f - 2.25)) / 0.015, 0.0, 1.0)
    edge_r = np.clip((0.06 - np.abs(gx_f - 9.75)) / 0.015, 0.0, 1.0)
    dash_c = ((gy_f * 1.5) % 1.0 < 0.55).astype(np.float32)
    lane_l = np.clip((0.045 - np.abs(gx_f - 4.0)) / 0.014, 0.0, 1.0) * dash_c
    lane_r = np.clip((0.045 - np.abs(gx_f - 8.0)) / 0.014, 0.0, 1.0) * dash_c
    albedo = lerp_rgb(albedo, rgb_from_hex("#d8e6f2"), np.clip(edge_l + edge_r + lane_l + lane_r, 0.0, 1.0) * 0.78)

    # Yellow-and-black diagonal hazard safety borders along N/S flight-deck lips (y < 0.35 or y > 7.65)
    hz_zone = ((gy_f < 0.30) | (gy_f > H - 0.30)).astype(np.float32)
    diag = (((gx_f + gy_f) * 2.8) % 1.0 < 0.50).astype(np.float32)
    albedo = lerp_rgb(albedo, lerp_rgb(rgb_from_hex("#1e232a"), rgb_from_hex("#eab308"), diag), hz_zone * 0.85)

    # Perforated steel grating on elevated command bridges (0,3..4),(1,3),(10,4),(11,3..4)
    elev_m = make_tile_mask(W, H, PPT, {(0, 3), (0, 4), (1, 3), (10, 4), (11, 3), (11, 4)}, blur_px=1.5)
    gu, gv = (gx_f * 8.0) % 1.0, (gy_f * 8.0) % 1.0
    hole = ((gu > 0.22) & (gu < 0.78) & (gv > 0.22) & (gv < 0.78)).astype(np.float32)
    g_col = lerp_rgb(rgb_from_hex("#647080"), rgb_from_hex("#222831"), hole * 0.76)
    albedo = lerp_rgb(albedo, g_col, elev_m * 0.90)
    height = height * (1.0 - elev_m) + (0.60 - hole * 0.30) * elev_m

    # Glowing Cyan S.H.I.E.L.D. Emblem inlaid at center deck (6.0, 4.0)
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    dx, dy = gx_f - 6.0, gy_f - 4.0
    d = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    r_out = np.exp(-((d - 1.15) ** 2) / 0.004)
    r_in = np.exp(-((d - 0.88) ** 2) / 0.003)
    # Stylized eagle wing chevrons inside emblem
    wings = ((np.abs(dy) < 0.55) & (d < 0.85) & (np.abs(np.sin(ang * 4.0)) > 0.35)).astype(np.float32) * np.clip((0.85 - d) / 0.25, 0.0, 1.0)
    emb = np.clip(r_out + r_in * 0.9 + wings * 0.45, 0.0, 1.0)
    c_cyan = rgb_from_hex("#38bdf8")
    albedo = lerp_rgb(albedo, rgb_from_hex("#bae6fd"), emb * 0.85)
    emissive = np.clip(emissive + c_cyan[None, None, :] * (emb * 0.92)[..., None], 0.0, 1.0)

    # Warm amber runway deck lights along x=2.5 and x=9.5
    for ly in (1.0, 3.0, 5.0, 7.0):
        for lx in (2.5, 9.5):
            dl2 = (gx_f - lx) ** 2 + (gy_f - ly) ** 2
            lg = np.exp(-dl2 / 0.025)
            albedo = lerp_rgb(albedo, rgb_from_hex("#fef08a"), lg * 0.95)
            emissive = np.clip(emissive + rgb_from_hex("#f59e0b")[None, None, :] * (lg * 1.1)[..., None], 0.0, 1.0)

    # Crisp bolted steel panel grid seams
    seam = _grid_seam(fx, fy, 0.011, 0.020)
    albedo = lerp_rgb(albedo, rgb_from_hex("#161c24"), seam * 0.72)
    height -= seam * 0.24

    save_rgb_jpg(albedo, os.path.join(out_dir, "helicarrier_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.2), os.path.join(out_dir, "helicarrier_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "helicarrier_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "helicarrier_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_helicarrier_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Armored Naval Steel Hull Wall Suite (`helicarrier_wall_*`)
    ws = 512
    wb = directional_brushed_noise(ws, ws, horiz=True, seed=2320)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 8, 4, warp_amt=0.0, mortar_w=0.035, seed=2321)
    walb = lerp_rgb(rgb_from_hex("#2d3540"), rgb_from_hex("#495464"), np.clip(wbid * 0.4 + wb * 0.6, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#141920"), wmort * 0.85)
    _save_wall_suite("helicarrier_wall", walb, 0.45 + wbh * 0.36, 0.48 + wmort * 0.25, out_dir, 3.0)


# =============================================================================
# 4. CASTLE DOOM (12x10) — Gothic Latverian Citadel Courtyard!
# =============================================================================

def generate_latveria_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 12, 10, 104
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 6, 7, octaves=4, seed=2401)
    n_med = tileable_fbm(img_h, img_w, 22, 26, octaves=4, seed=2402)
    n_fine = tileable_fbm(img_h, img_w, 72, 86, octaves=3, seed=2403)
    grit = np.random.default_rng(2404).random((img_h, img_w), dtype=np.float32)

    # Weathered gothic dark-slate castle flagstones with subtle moss-green crevices
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.04, mortar_w=0.048, seed=2405)
    albedo = lerp_rgb(rgb_from_hex("#313842"), rgb_from_hex("#4f5864"), np.clip(bhash * 0.58 + n_macro * 0.42, 0.0, 1.0))
    moss = np.clip((n_med * 0.7 + mort * 0.6 - 0.62) * 2.2, 0.0, 0.42)
    albedo = lerp_rgb(albedo, rgb_from_hex("#2d4739"), moss)
    albedo *= (0.88 + 0.18 * n_fine + 0.07 * (grit - 0.5))[..., None]
    albedo = lerp_rgb(albedo, rgb_from_hex("#14191e"), mort * 0.80)
    height = 0.40 + bh * 0.42 + (n_fine - 0.5) * 0.10
    rough = 0.78 + mort * 0.14 - bhash * 0.08

    # Iconic Glowing Emerald & Antique-Gold 8-Pointed Latverian Arcane Seal centered at (6.0, 5.0)!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    dx, dy = gx_f - 6.0, gy_f - 5.0
    d = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    ring_outer = np.exp(-((d - 2.15) ** 2) / 0.006)
    ring_inner = np.exp(-((d - 1.72) ** 2) / 0.005)
    ring_dais = np.exp(-((d - 0.78) ** 2) / 0.004)
    # 8-pointed star contour r_star(ang)
    star_r = 1.65 + 0.82 * np.abs(np.cos(ang * 4.0))
    star_line = np.exp(-((d - star_r) ** 2) / 0.006)
    inner_star_r = 0.42 + 0.46 * np.abs(np.cos(ang * 4.0 + math.pi / 4.0))
    inner_star = np.exp(-((d - inner_star_r) ** 2) / 0.004)
    rune_ticks = ((d > 1.78) & (d < 2.10) & (np.abs(np.sin(ang * 24.0)) > 0.62)).astype(np.float32)

    gold_trim = np.clip(ring_outer + star_line * 0.85, 0.0, 1.0)
    em_glow = np.clip(ring_inner + ring_dais + inner_star + rune_ticks * 0.8 + star_line * 0.45, 0.0, 1.0)
    halo = np.exp(-(d * d) / 4.8) * 0.25

    albedo = lerp_rgb(albedo, rgb_from_hex("#d4af37"), gold_trim * 0.82)
    albedo = lerp_rgb(albedo, rgb_from_hex("#6ee7b7"), em_glow * 0.90)
    c_em = rgb_from_hex("#10b981")
    emissive = np.clip(emissive + c_em[None, None, :] * (em_glow * 0.95 + halo)[..., None], 0.0, 1.0)

    # Emerald brazier glow pools at (3,3), (8,3), (3,6), (8,6)
    for bx, by in ((3.5, 3.5), (8.5, 3.5), (3.5, 6.5), (8.5, 6.5)):
        dg = np.exp(-((gx_f - bx) ** 2 + (gy_f - by) ** 2) / 0.85)
        albedo = np.clip(albedo + c_em[None, None, :] * (dg * 0.24)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + c_em[None, None, :] * (dg * 0.28)[..., None], 0.0, 1.0)

    seam = _grid_seam(fx, fy, 0.011, 0.020)
    albedo = lerp_rgb(albedo, rgb_from_hex("#11151b"), seam * 0.65)
    height -= seam * 0.24

    save_rgb_jpg(albedo, os.path.join(out_dir, "latveria_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.6), os.path.join(out_dir, "latveria_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "latveria_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "latveria_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_latveria_mob.jpg"), W, H, gain=0.80)

    # 512px Seamless Gothic Castle Ashlar Wall Suite (`latveria_wall_*`)
    ws = 512
    wn = tileable_fbm(ws, ws, 10, 10, octaves=4, seed=2420)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 12, 6, warp_amt=0.03, mortar_w=0.055, seed=2421)
    walb = lerp_rgb(rgb_from_hex("#2c323b"), rgb_from_hex("#4b535f"), np.clip(wbid * 0.55 + wn * 0.45, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#15191f"), wmort * 0.85)
    _save_wall_suite("latveria_wall", walb, 0.36 + wbh * 0.52, 0.82 + wmort * 0.12, out_dir, 3.6)


# =============================================================================
# 5. GRAND SANCTUM NEXUS (14x10) — Sanctum Sanctorum Multiverse Chamber!
# =============================================================================

def generate_nexus_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 14, 10, 96
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=2501)
    n_med = tileable_fbm(img_h, img_w, 22, 28, octaves=4, seed=2502)
    grain = directional_brushed_noise(img_h, img_w, horiz=True, seed=2503)

    # Rich warm candlelit mahogany parquet wood base
    planks = ((gy_f * 4.0) % 1.0 < 0.05).astype(np.float32)
    albedo = lerp_rgb(rgb_from_hex("#4c2e1d"), rgb_from_hex("#73482d"), np.clip(grain * 0.65 + n_macro * 0.35, 0.0, 1.0))
    albedo = lerp_rgb(albedo, rgb_from_hex("#2b190f"), planks * 0.65)
    height = 0.48 - planks * 0.10 + (grain - 0.5) * 0.08
    rough = 0.48 + (n_med - 0.5) * 0.14

    # Alternating Cream & Veined Obsidian Checkerboard Marble border around outer 2-tile walkway!
    border_m = ((gx_f < 3.0) | (gx_f > W - 3.0) | (gy_f < 2.0) | (gy_f > H - 2.0)).astype(np.float32)
    elev_flank = make_tile_mask(W, H, PPT, {(2, 3), (2, 4), (2, 5), (11, 4), (11, 5), (11, 6)}, blur_px=1.0)
    elev_mid = make_tile_mask(W, H, PPT, {(6, 4), (7, 5)}, blur_px=1.0)
    checker = ((np.floor(gx_f).astype(np.int32) + np.floor(gy_f).astype(np.int32)) % 2).astype(np.float32)
    vein = np.clip(1.0 - np.abs(n_med - 0.5) * 14.0, 0.0, 1.0)
    cream = lerp_rgb(rgb_from_hex("#dfd6c2"), rgb_from_hex("#b5a78f"), vein * 0.55)
    obsid = lerp_rgb(rgb_from_hex("#1e222b"), rgb_from_hex("#5a606e"), vein * 0.40)
    marble = lerp_rgb(obsid, cream, checker)
    albedo = lerp_rgb(albedo, marble, border_m * (1.0 - elev_flank))
    albedo = lerp_rgb(albedo, cream, elev_mid * 0.92)
    rough = rough * (1.0 - border_m * 0.45) + 0.28 * (border_m * 0.45)

    # Grand Glowing Golden Seal of the Vishanti Mandala inlaid at center (7.0, 5.0)!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    dx, dy = gx_f - 7.0, gy_f - 5.0
    d = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    r1 = np.exp(-((d - 2.55) ** 2) / 0.005)
    r2 = np.exp(-((d - 2.20) ** 2) / 0.004)
    r3 = np.exp(-((d - 1.35) ** 2) / 0.004)
    # 4 sweeping Vishanti crescents + radial brass spokes
    spokes = ((d > 0.35) & (d < 2.20) & (np.abs(np.sin(ang * 4.0)) < 0.045)).astype(np.float32)
    arcs = ((d > 0.6) & (d < 2.2) & (np.abs(np.sin(ang * 2.0 + d * 1.3)) < 0.075)).astype(np.float32)
    seal = np.clip(r1 + r2 + r3 + spokes * 0.8 + arcs * 0.75, 0.0, 1.0) * (1.0 - elev_mid)
    halo = np.exp(-(d * d) / 6.5) * 0.26 * (1.0 - elev_mid)

    c_gold = rgb_from_hex("#f59e0b")
    c_bright = rgb_from_hex("#fef08a")
    albedo = lerp_rgb(albedo, c_bright, seal * 0.88)
    emissive = np.clip(emissive + c_gold[None, None, :] * (seal * 0.90 + halo)[..., None], 0.0, 1.0)

    # Warm sling-ring portal & violet crystal floor bounce around blocking tiles
    for px, py, col_h in (
        (4.5, 2.5, "#f59e0b"), (9.5, 7.5, "#f59e0b"), (6.5, 6.5, "#f59e0b"),
        (4.5, 7.5, "#a855f7"), (9.5, 2.5, "#a855f7"), (7.5, 3.5, "#a855f7"),
    ):
        dg = np.exp(-((gx_f - px) ** 2 + (gy_f - py) ** 2) / 0.65)
        cc = rgb_from_hex(col_h)
        albedo = np.clip(albedo + cc[None, None, :] * (dg * 0.28)[..., None], 0.0, 1.0)
        emissive = np.clip(emissive + cc[None, None, :] * (dg * 0.32)[..., None], 0.0, 1.0)

    # Inlaid antique brass tactical grid seams
    seam = _grid_seam(fx, fy, 0.010, 0.018)
    albedo = lerp_rgb(albedo, rgb_from_hex("#7a5c2e"), seam * 0.62)
    height -= seam * 0.16

    save_rgb_jpg(albedo, os.path.join(out_dir, "nexus_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 2.8), os.path.join(out_dir, "nexus_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "nexus_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "nexus_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_nexus_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Sanctum Mahogany & Brass Panel Wall Suite (`nexus_wall_*`)
    ws = 512
    wg = directional_brushed_noise(ws, ws, horiz=False, seed=2520)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 6, 4, warp_amt=0.0, mortar_w=0.04, seed=2521)
    walb = lerp_rgb(rgb_from_hex("#3f2416"), rgb_from_hex("#633b24"), np.clip(wbid * 0.4 + wg * 0.6, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#a8833e"), wmort * 0.72)
    _save_wall_suite("nexus_wall", walb, 0.44 + wbh * 0.36, 0.50 + wmort * 0.15, out_dir, 2.8)


# =============================================================================
# 6. STARK TOWER PLAZA (16x12) — Sleek Avengers Corporate Sky-Plaza!
# =============================================================================

def generate_stark_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 16, 12, 96
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 6, 8, octaves=4, seed=2601)
    n_med = tileable_fbm(img_h, img_w, 28, 36, octaves=4, seed=2602)
    grit = np.random.default_rng(2603).random((img_h, img_w), dtype=np.float32)

    # Sleek sunlit architectural white-granite & pale-slate corporate pavers
    albedo = lerp_rgb(rgb_from_hex("#bcc4ce"), rgb_from_hex("#d8dfe6"), np.clip(n_macro * 0.6 + n_med * 0.4, 0.0, 1.0))
    albedo *= (0.94 + 0.08 * (grit - 0.5))[..., None]
    height = 0.52 + (n_med - 0.5) * 0.06
    rough = 0.42 + (n_med - 0.5) * 0.12

    # Dark brushed-titanium helipad decks on elevated flanks (1,4..7)+(2,5) & (14,4..7)+(13,6)
    pad_w = make_tile_mask(W, H, PPT, {(1, 4), (1, 5), (1, 6), (1, 7), (2, 5)}, blur_px=1.0)
    pad_e = make_tile_mask(W, H, PPT, {(14, 4), (14, 5), (14, 6), (14, 7), (13, 6)}, blur_px=1.0)
    pads = np.clip(pad_w + pad_e, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#46505e"), pads * 0.90)
    rough = rough * (1.0 - pads) + 0.48 * pads

    # Glowing Cyan Fiber-Optic Plaza Grid Lines + Central 2x2 Arc Reactor Terrace Mandala!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    c_cyan = rgb_from_hex("#38bdf8")
    c_ice = rgb_from_hex("#e0f2fe")

    # Crisp dark paver seams + glowing cyan fiber-optic lines along every 2nd tile line!
    seam = _grid_seam(fx, fy, 0.010, 0.018)
    albedo = lerp_rgb(albedo, rgb_from_hex("#5a6573"), seam * 0.55)
    height -= seam * 0.16

    fx2 = (gx_f * 0.5) % 1.0
    fy2 = (gy_f * 0.5) % 1.0
    cyber_line = np.clip(_grid_seam(fx2, fy2, 0.004, 0.012), 0.0, 1.0) * (1.0 - pads)
    albedo = lerp_rgb(albedo, c_ice, cyber_line * 0.72)
    emissive = np.clip(emissive + c_cyan[None, None, :] * (cyber_line * 0.65)[..., None], 0.0, 1.0)

    # Central glowing Arc Reactor Mandala centered at (8.0, 6.0) on central 2x2 elevated terrace!
    dx, dy = gx_f - 8.0, gy_f - 6.0
    d = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    arc_core = np.clip((0.46 - d) / 0.06, 0.0, 1.0)
    arc_ring = np.exp(-((d - 0.80) ** 2) / 0.004)
    arc_seg = ((d > 0.52) & (d < 0.76) & (np.abs(np.sin(ang * 5.0)) > 0.25)).astype(np.float32)
    arc_glow = np.clip(arc_core + arc_ring + arc_seg * 0.85, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#283444"), np.clip((0.92 - d) / 0.04, 0.0, 1.0) * 0.75)
    albedo = lerp_rgb(albedo, c_ice, arc_glow * 0.95)
    emissive = np.clip(emissive + c_cyan[None, None, :] * (arc_glow * 1.15)[..., None], 0.0, 1.0)

    # Crisp Helipad "H" & Glowing Landing Circles on West (1.5, 5.5) and East (14.5, 6.0)
    for hx, hy in ((1.5, 5.5), (14.5, 6.0)):
        dh = np.sqrt((gx_f - hx) ** 2 + (gy_f - hy) ** 2)
        hring = np.exp(-((dh - 0.62) ** 2) / 0.0025) * pads
        h_l = _draw_segment_mask(gx_f, gy_f, hx - 0.22, hy - 0.28, hx - 0.22, hy + 0.28, 0.055) * pads
        h_r = _draw_segment_mask(gx_f, gy_f, hx + 0.22, hy - 0.28, hx + 0.22, hy + 0.28, 0.055) * pads
        h_m = _draw_segment_mask(gx_f, gy_f, hx - 0.22, hy, hx + 0.22, hy, 0.055) * pads
        hm = np.clip(hring + h_l + h_r + h_m, 0.0, 1.0)
        albedo = lerp_rgb(albedo, c_ice, hm * 0.92)
        emissive = np.clip(emissive + c_cyan[None, None, :] * (hm * 0.85)[..., None], 0.0, 1.0)

    save_rgb_jpg(albedo, os.path.join(out_dir, "stark_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 2.6), os.path.join(out_dir, "stark_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "stark_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "stark_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_stark_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Brushed Architectural Titanium Wall Suite (`stark_wall_*`)
    ws = 512
    wb = directional_brushed_noise(ws, ws, horiz=True, seed=2620)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 8, 4, warp_amt=0.0, mortar_w=0.025, seed=2621)
    walb = lerp_rgb(rgb_from_hex("#768292"), rgb_from_hex("#9aa6b5"), np.clip(wbid * 0.35 + wb * 0.65, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#3a4452"), wmort * 0.78)
    _save_wall_suite("stark_wall", walb, 0.48 + wbh * 0.28, 0.36 + wmort * 0.22, out_dir, 2.4)


# =============================================================================
# 7. ASGARD BIFROST BRIDGE (18x12) — Shimmering Prismatic Rainbow Bridge!
# =============================================================================

def generate_asgard_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 18, 12, 88
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 5, 9, octaves=4, seed=2701)
    n_med = tileable_fbm(img_h, img_w, 18, 28, octaves=4, seed=2702)
    _, cv_e, cv_id = voronoi_periodic(img_h, img_w, 24, 36, jitter=0.80, seed=2703)

    # Luminous prismatic iridescent Rainbow Bridge bands running East-West!
    # Smoothly blends soft pastel-gemstone prism bands (Amber -> Gold -> Turquoise -> Sapphire -> Violet -> Rose)
    v_band = (gy_f / H) * 1.15 + (n_macro - 0.5) * 0.28 + (n_med - 0.5) * 0.08
    r_ch = 0.58 + 0.34 * np.cos(2.0 * math.pi * (v_band + 0.00))
    g_ch = 0.58 + 0.34 * np.cos(2.0 * math.pi * (v_band + 0.33))
    b_ch = 0.62 + 0.34 * np.cos(2.0 * math.pi * (v_band + 0.67))
    rainbow = np.stack([r_ch, g_ch, b_ch], axis=-1).astype(np.float32)

    # Blend iridescent rainbow over pale pearlescent crystalline marble facets!
    pearl = lerp_rgb(rgb_from_hex("#e4e2ec"), rgb_from_hex("#f7f4ec"), cv_id)
    albedo = lerp_rgb(pearl, rainbow, np.clip(0.56 + 0.24 * n_med, 0.0, 0.82))
    # Subtle crystalline facet sparkle lines
    facet = np.clip((0.06 - cv_e) / 0.06, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#fffbeb"), facet * 0.30)

    height = 0.50 + cv_id * 0.14 - facet * 0.08
    rough = 0.26 + (n_med - 0.5) * 0.12

    # Elevated gilded white-marble gate bastions & overpass platforms
    elev_set = {
        (2, 3), (2, 4), (15, 3), (15, 4), (2, 7), (2, 8), (15, 7), (15, 8),
        (6, 5), (6, 6), (11, 5), (11, 6), (0, 5), (0, 6), (17, 5), (17, 6),
    }
    elev_m = make_tile_mask(W, H, PPT, elev_set, blur_px=1.0)
    marble_elev = lerp_rgb(rgb_from_hex("#e7dfd1"), rgb_from_hex("#f5efe2"), n_med)
    albedo = lerp_rgb(albedo, marble_elev, elev_m * 0.88)

    # Ornate inlaid Asgardian Gold Nordic Square-Grid Lines!
    seam = _grid_seam(fx, fy, 0.014, 0.022)
    albedo = lerp_rgb(albedo, rgb_from_hex("#d4a030"), seam * 0.85)
    height -= seam * 0.16

    # Soft prismatic emissive luminescence across the Rainbow Bridge floor
    emissive = rainbow * ((1.0 - elev_m) * 0.24)[..., None]

    save_rgb_jpg(albedo, os.path.join(out_dir, "asgard_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 2.5), os.path.join(out_dir, "asgard_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "asgard_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "asgard_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_asgard_mob.jpg"), W, H, gain=0.65)

    # 512px Starry Cosmic Nebula Resin Texture (`asgard_space_*`) for the outer Bifrost void ledges!
    sp = _starfield_nebula(512, 512, seed=2750, col_bg="#070718", col_neb1="#2e1966", col_neb2="#174475", col_neb3="#6b256f")
    save_rgb_jpg(sp, os.path.join(out_dir, "asgard_space_albedo.jpg"), 90)
    save_rgb_jpg(np.clip(sp * 0.72, 0.0, 1.0), os.path.join(out_dir, "asgard_space_emissive.jpg"), 88)

    # 512px Seamless Gilded Asgardian Marble Wall Suite (`asgard_wall_*`)
    ws = 512
    wn = tileable_fbm(ws, ws, 10, 10, octaves=4, seed=2720)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 10, 5, warp_amt=0.012, mortar_w=0.045, seed=2721)
    walb = lerp_rgb(rgb_from_hex("#d8ceb9"), rgb_from_hex("#efe8d8"), np.clip(wbid * 0.5 + wn * 0.5, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#c9982c"), wmort * 0.85)
    _save_wall_suite("asgard_wall", walb, 0.42 + wbh * 0.40, 0.44 + wmort * 0.16, out_dir, 2.8)


# =============================================================================
# 8. WAKANDA CITADEL BASIN (20x14) — Sunlit Afrofuturist Vibranium Valley!
# =============================================================================

def generate_wakanda_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 20, 14, 80
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 7, 10, octaves=4, seed=2801)
    n_med = tileable_fbm(img_h, img_w, 26, 36, octaves=4, seed=2802)
    n_fine = tileable_fbm(img_h, img_w, 80, 110, octaves=3, seed=2803)
    grit = np.random.default_rng(2804).random((img_h, img_w), dtype=np.float32)

    # Sunlit warm ochre-sandstone Wakandan citadel paving
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.025, mortar_w=0.04, seed=2805)
    albedo = lerp_rgb(rgb_from_hex("#c99b68"), rgb_from_hex("#e4be8e"), np.clip(bhash * 0.55 + n_macro * 0.45, 0.0, 1.0))
    albedo *= (0.90 + 0.14 * n_fine + 0.07 * (grit - 0.5))[..., None]
    albedo = lerp_rgb(albedo, rgb_from_hex("#6d4e31"), mort * 0.72)
    height = 0.44 + bh * 0.34 + (n_fine - 0.5) * 0.08
    rough = 0.76 + mort * 0.14 - bhash * 0.06

    # Dark basalt royal cross-avenues leading to the central Warrior's Mesa (x=9..11 and y=6..8)
    ave_ns = ((gx_f > 9.05) & (gx_f < 10.95) & (gy_f > 0.8) & (gy_f < H - 0.8)).astype(np.float32)
    ave_ew = ((gy_f > 6.05) & (gy_f < 7.95) & (gx_f > 2.0) & (gx_f < W - 2.0)).astype(np.float32)
    ave = np.clip(ave_ns + ave_ew, 0.0, 1.0)
    basalt = lerp_rgb(rgb_from_hex("#363744"), rgb_from_hex("#4d4e5e"), n_med)
    albedo = lerp_rgb(albedo, basalt, ave * 0.86)

    # Geometric gold border trim & glowing violet Vibranium conduits down the royal avenues!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    c_vib = rgb_from_hex("#a855f7")
    c_gold = rgb_from_hex("#d9a438")
    v_ns = np.clip((0.065 - np.abs(gx_f - 10.0)) / 0.02, 0.0, 1.0) * ave_ns
    v_ew = np.clip((0.065 - np.abs(gy_f - 7.0)) / 0.02, 0.0, 1.0) * ave_ew
    g_ns = ((np.abs(gx_f - 9.15) < 0.055) | (np.abs(gx_f - 10.85) < 0.055)).astype(np.float32) * ave_ns
    g_ew = ((np.abs(gy_f - 6.15) < 0.055) | (np.abs(gy_f - 7.85) < 0.055)).astype(np.float32) * ave_ew
    albedo = lerp_rgb(albedo, c_gold, np.clip(g_ns + g_ew, 0.0, 1.0) * 0.85)
    vib_line = np.clip(v_ns + v_ew, 0.0, 1.0)
    albedo = lerp_rgb(albedo, rgb_from_hex("#e9d5ff"), vib_line * 0.90)
    emissive = np.clip(emissive + c_vib[None, None, :] * (vib_line * 0.95)[..., None], 0.0, 1.0)

    # Subtle savanna grass tufts near flank cliffs (x < 3 or x > 17)
    flank_m = ((gx_f < 3.0) | (gx_f > W - 3.0)).astype(np.float32)
    grass = np.clip((n_med - 0.56) * 3.0, 0.0, 0.65) * flank_m
    albedo = lerp_rgb(albedo, rgb_from_hex("#55783a"), grass)

    seam = _grid_seam(fx, fy, 0.011, 0.020)
    albedo = lerp_rgb(albedo, rgb_from_hex("#4f3824"), seam * 0.56)
    height -= seam * 0.18

    save_rgb_jpg(albedo, os.path.join(out_dir, "wakanda_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.2), os.path.join(out_dir, "wakanda_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "wakanda_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "wakanda_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_wakanda_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Terracotta Canyon Rock with Glowing Violet Vibranium Veins (`wakanda_wall_*`)
    ws = 512
    wn = tileable_fbm(ws, ws, 8, 8, octaves=4, seed=2820)
    _, ve, vid = voronoi_periodic(ws, ws, 10, 10, jitter=0.82, seed=2821)
    walb = lerp_rgb(rgb_from_hex("#9c5234"), rgb_from_hex("#c9764a"), np.clip(vid * 0.5 + wn * 0.5, 0.0, 1.0))
    vein = np.clip((0.045 - ve) / 0.045, 0.0, 1.0) * (wn > 0.48).astype(np.float32)
    walb = lerp_rgb(walb, rgb_from_hex("#c084fc"), vein * 0.88)
    _save_wall_suite("wakanda_wall", walb, 0.35 + vid * 0.50 - vein * 0.15, 0.84 - vein * 0.40, out_dir, 3.8)


# =============================================================================
# 9. X-MANSION DANGER GROUNDS (22x14) — Classic X-Men Danger Room Simulator!
# =============================================================================

def generate_danger_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 22, 14, 76
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 6, 10, octaves=4, seed=2901)
    brush = directional_brushed_noise(img_h, img_w, horiz=True, seed=2902)
    grit = np.random.default_rng(2903).random((img_h, img_w), dtype=np.float32)

    # Brushed titanium-steel modular Danger Room simulator floor
    albedo = lerp_rgb(rgb_from_hex("#6a7380"), rgb_from_hex("#8b95a3"), np.clip(brush * 0.55 + n_macro * 0.45, 0.0, 1.0))
    albedo *= (0.93 + 0.08 * (grit - 0.5))[..., None]
    height = 0.52 + (brush - 0.5) * 0.08
    rough = 0.44 + (n_macro - 0.5) * 0.14

    # Iconic Black-and-Yellow Diagonal Hazard Stripes around central platform (10..11, 6..7) & Sentinel pits!
    diag = (((gx_f + gy_f) * 3.0) % 1.0 < 0.50).astype(np.float32)
    hz_col = lerp_rgb(rgb_from_hex("#1a1e24"), rgb_from_hex("#eab308"), diag)
    cen_ring = (((gx_f > 9.75) & (gx_f < 12.25) & (gy_f > 5.75) & (gy_f < 8.25)) & ~((gx_f > 10.02) & (gx_f < 11.98) & (gy_f > 6.02) & (gy_f < 7.98))).astype(np.float32)
    pit_tiles = {(8, 6), (13, 7), (2, 6), (19, 7)}
    pit_m = make_tile_mask(W, H, PPT, pit_tiles, blur_px=0.5)
    pit_inner = (((fx > 0.16) & (fx < 0.84) & (fy > 0.16) & (fy < 0.84))).astype(np.float32)
    pit_border = pit_m * (1.0 - pit_inner)
    # Border hazard lane strips along y=1.0 & y=13.0
    lane_hz = ((np.abs(gy_f - 1.0) < 0.10) | (np.abs(gy_f - 13.0) < 0.10)).astype(np.float32)
    hz_all = np.clip(cen_ring + pit_border + lane_hz * 0.85, 0.0, 1.0)
    albedo = lerp_rgb(albedo, hz_col, hz_all * 0.90)
    albedo = lerp_rgb(albedo, rgb_from_hex("#141820"), pit_m * pit_inner * 0.90)

    # Recessed Glowing Cyan Holo-Emitter Floor Grates + Glowing Crimson Target Rings!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    c_cyan = rgb_from_hex("#38bdf8")
    c_red = rgb_from_hex("#f43f5e")

    grate_tiles = {(6, 4), (15, 4), (6, 9), (15, 9), (9, 5), (12, 8), (3, 7), (18, 6)}
    for gx, gy in grate_tiles:
        gm = ((gx_f > gx + 0.14) & (gx_f < gx + 0.86) & (gy_f > gy + 0.14) & (gy_f < gy + 0.86)).astype(np.float32)
        bars = (((gx_f * 7.0) % 1.0 > 0.25) & ((gy_f * 7.0) % 1.0 > 0.25)).astype(np.float32)
        albedo = lerp_rgb(albedo, rgb_from_hex("#223447"), gm * 0.85)
        albedo = lerp_rgb(albedo, rgb_from_hex("#bae6fd"), gm * bars * 0.85)
        emissive = np.clip(emissive + c_cyan[None, None, :] * (gm * (0.28 + bars * 0.72))[..., None], 0.0, 1.0)

    ring_tiles = {(9, 6), (12, 7), (9, 7), (12, 6), (5, 6), (16, 7), (10, 2), (11, 11), (3, 3), (18, 10), (3, 10), (18, 3)}
    for rx, ry in ring_tiles:
        dr = np.sqrt((gx_f - (rx + 0.5)) ** 2 + (gy_f - (ry + 0.5)) ** 2)
        rr = np.exp(-((dr - 0.34) ** 2) / 0.0018)
        albedo = lerp_rgb(albedo, rgb_from_hex("#fda4af"), rr * 0.88)
        emissive = np.clip(emissive + c_red[None, None, :] * (rr * 0.95)[..., None], 0.0, 1.0)

    seam = _grid_seam(fx, fy, 0.011, 0.018)
    albedo = lerp_rgb(albedo, rgb_from_hex("#232933"), seam * 0.75)
    height -= seam * 0.22

    save_rgb_jpg(albedo, os.path.join(out_dir, "danger_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.0), os.path.join(out_dir, "danger_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "danger_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "danger_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_danger_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Danger Room Armored Bulkhead Wall Suite (`danger_wall_*`)
    ws = 512
    wb = directional_brushed_noise(ws, ws, horiz=True, seed=2920)
    wbh, wmort, wbid = ashlar_flagstones(ws, ws, 6, 4, warp_amt=0.0, mortar_w=0.038, seed=2921)
    walb = lerp_rgb(rgb_from_hex("#4a525e"), rgb_from_hex("#697382"), np.clip(wbid * 0.38 + wb * 0.62, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#1e232b"), wmort * 0.85)
    _save_wall_suite("danger_wall", walb, 0.46 + wbh * 0.36, 0.46 + wmort * 0.24, out_dir, 3.0)


# =============================================================================
# 10. TITAN WASTELAND (24x16) — Colossal Ruined Alien Homeworld!
# =============================================================================

def generate_titan_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    W, H, PPT = 24, 16, 68
    img_h, img_w, gx_f, gy_f, fx, fy = tile_grid_coords(W, H, PPT)

    n_macro = tileable_fbm(img_h, img_w, 6, 9, octaves=4, seed=3001)
    n_med = tileable_fbm(img_h, img_w, 24, 36, octaves=4, seed=3002)
    n_fine = tileable_fbm(img_h, img_w, 72, 108, octaves=3, seed=3003)
    _, ve, vid = voronoi_periodic(img_h, img_w, 20, 30, jitter=0.85, seed=3004)
    grit = np.random.default_rng(3005).random((img_h, img_w), dtype=np.float32)

    # Dusty burnt-sienna terracotta alien wasteland sand & cracked alien stone
    albedo = lerp_rgb(rgb_from_hex("#9c4c2a"), rgb_from_hex("#cc6f3f"), np.clip(n_macro * 0.55 + n_med * 0.45, 0.0, 1.0))
    albedo *= (0.90 + 0.16 * n_fine + 0.08 * (grit - 0.5))[..., None]
    height = 0.42 + (n_med - 0.5) * 0.22 + (n_fine - 0.5) * 0.08
    rough = 0.86 + (n_med - 0.5) * 0.10

    # Cracked dark alien temple stone avenue & ancient circular plaza engravings down center (x=9.5..14.5)
    plaza_m = np.clip((3.2 - np.abs(gx_f - 12.0)) / 1.4, 0.0, 1.0)
    elev_set = {
        (11, 7), (12, 7), (11, 8), (12, 8), (10, 7), (13, 8), (11, 6), (12, 9),
        (5, 4), (5, 5), (6, 4), (6, 5), (17, 10), (17, 11), (18, 10), (18, 11),
        (17, 4), (17, 5), (18, 4), (18, 5), (5, 10), (5, 11), (6, 10), (6, 11),
        (1, 6), (1, 7), (1, 8), (1, 9), (22, 6), (22, 7), (22, 8), (22, 9),
    }
    elev_m = make_tile_mask(W, H, PPT, elev_set, blur_px=1.0)
    stone_m = np.clip(plaza_m * 0.72 + elev_m * 0.92, 0.0, 1.0)
    bh, mort, bhash = ashlar_flagstones(img_h, img_w, H * 2, W * 2, warp_amt=0.045, mortar_w=0.048, seed=3006)
    stone_col = lerp_rgb(rgb_from_hex("#544542"), rgb_from_hex("#7a6258"), np.clip(bhash * 0.55 + n_macro * 0.45, 0.0, 1.0))
    stone_col = lerp_rgb(stone_col, rgb_from_hex("#241b1a"), mort * 0.78)
    albedo = lerp_rgb(albedo, stone_col, stone_m)
    height = height * (1.0 - stone_m) + (0.48 + bh * 0.34) * stone_m

    # Ancient circular geometric engravings on north/south temple approaches
    for cx, cy in ((12.0, 3.0), (12.0, 13.0)):
        dc = np.sqrt((gx_f - cx) ** 2 + (gy_f - cy) ** 2)
        cr = np.exp(-((dc - 1.45) ** 2) / 0.005) + np.exp(-((dc - 0.85) ** 2) / 0.004)
        albedo = lerp_rgb(albedo, rgb_from_hex("#2a1e1c"), np.clip(cr, 0.0, 1.0) * 0.62)

    # Glowing Orange-Crimson Tectonic Fissures threading cleanly through volcanic cracks!
    emissive = np.zeros((img_h, img_w, 3), dtype=np.float32)
    fissure = np.clip((0.036 - ve) / 0.036, 0.0, 1.0) * np.clip((plaza_m * 0.9 + (n_macro - 0.45) * 1.4), 0.0, 1.0)
    c_lava = rgb_from_hex("#f97316")
    c_core = rgb_from_hex("#fef08a")
    albedo = lerp_rgb(albedo, c_lava, fissure * 0.85)
    albedo = lerp_rgb(albedo, c_core, np.clip((fissure - 0.55) * 2.2, 0.0, 1.0) * 0.80)
    emissive = np.clip(emissive + c_lava[None, None, :] * (fissure * 0.95)[..., None], 0.0, 1.0)
    height -= fissure * 0.24

    # Scorched crash pits under crashed Q-Ships
    ao = np.zeros((img_h, img_w), dtype=np.float32)
    for qx, qy in ((3.5, 5.5), (20.5, 10.5), (3.5, 10.5), (20.5, 5.5), (11.5, 3.5), (12.5, 12.5)):
        add_radial_stamp(ao, gx_f, gy_f, qx, qy, 0.85, 0.85, 0.36)
    albedo *= (1.0 - np.clip(ao, 0.0, 0.40))[..., None]

    seam = _grid_seam(fx, fy, 0.011, 0.020)
    albedo = lerp_rgb(albedo, rgb_from_hex("#2d1b16"), seam * 0.52)
    height -= seam * 0.16

    save_rgb_jpg(albedo, os.path.join(out_dir, "titan_board_albedo.jpg"), 91)
    save_normal_png(height_to_normal(height, 3.5), os.path.join(out_dir, "titan_board_normal.png"))
    save_gray_jpg(rough, os.path.join(out_dir, "titan_board_rough.jpg"), 88)
    save_rgb_jpg(emissive, os.path.join(out_dir, "titan_board_emissive.jpg"), 88)
    _save_mob(albedo, emissive, os.path.join(mobile_dir, "diorama_titan_mob.jpg"), W, H, gain=0.75)

    # 512px Seamless Fractured Rust-Basalt Alien Canyon Wall Suite (`titan_wall_*`)
    ws = 512
    wn = tileable_fbm(ws, ws, 8, 8, octaves=4, seed=3020)
    _, wve, wvid = voronoi_periodic(ws, ws, 10, 10, jitter=0.84, seed=3021)
    walb = lerp_rgb(rgb_from_hex("#6a3422"), rgb_from_hex("#9c4e2f"), np.clip(wvid * 0.5 + wn * 0.5, 0.0, 1.0))
    walb = lerp_rgb(walb, rgb_from_hex("#2d1812"), np.clip((0.05 - wve) / 0.05, 0.0, 1.0) * 0.75)
    _save_wall_suite("titan_wall", walb, 0.32 + wvid * 0.55, np.clip(0.90 - wvid * 0.10, 0.65, 0.96), out_dir, 4.0)


def generate_all_legacy_textures(out_dir=TEX_DIR, mobile_dir=MOBILE_DIR):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(mobile_dir, exist_ok=True)
    jobs = [
        ("Alleyway Ambush", generate_alley_textures),
        ("Downtown Manhattan", generate_manhattan_textures),
        ("Helicarrier Deck", generate_helicarrier_textures),
        ("Castle Doom", generate_latveria_textures),
        ("Grand Sanctum Nexus", generate_nexus_textures),
        ("Stark Tower Plaza", generate_stark_textures),
        ("Asgard Bifrost Bridge", generate_asgard_textures),
        ("Wakanda Citadel Basin", generate_wakanda_textures),
        ("X-Mansion Danger Grounds", generate_danger_textures),
        ("Titan Wasteland", generate_titan_textures),
    ]
    t0 = time.time()
    for label, fn in jobs:
        ts = time.time()
        fn(out_dir, mobile_dir)
        print(f"[LEGACY_TEX] {label:28s} OK ({time.time() - ts:.1f}s)")
    print(f"[LEGACY_TEX TOTAL] All 10 PBR suites generated in {time.time() - t0:.1f}s!")


if __name__ == "__main__":
    generate_all_legacy_textures()
