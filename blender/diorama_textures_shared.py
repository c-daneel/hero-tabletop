"""
Shared 512x512 Museum-Grade Weathered Seamless PBR Material Library for Hero Tabletop Dioramas.

Generates 14 deeply weathered, rich-contrast seamless PBR suites (albedo + OpenGL normal + roughness)
in `blender/diorama_tex/shared_*` so EVERY 3D architectural wall, brick building, cliff face,
gothic castle rampart, dark mahogany bookcase, steel bulkhead, marble dais, ruined colonnade,
and tabletop plinth renders with photoreal miniature detail rather than flat solid colors!
"""
import os
import sys
import time
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from diorama_textures import (
    TEX_DIR,
    tileable_fbm,
    directional_brushed_noise,
    voronoi_periodic,
    ashlar_flagstones,
    height_to_normal,
    rgb_from_hex,
    lerp_rgb,
    save_rgb_jpg,
    save_gray_jpg,
    save_normal_png,
)


def _save_suite(prefix, albedo, height, rough, out_dir=TEX_DIR, normal_strength=3.6):
    save_rgb_jpg(np.clip(albedo, 0.0, 1.0), os.path.join(out_dir, f"{prefix}_albedo.jpg"), 88)
    save_normal_png(height_to_normal(height, normal_strength, True), os.path.join(out_dir, f"{prefix}_normal.png"))
    save_gray_jpg(np.clip(rough, 0.08, 0.96), os.path.join(out_dir, f"{prefix}_rough.jpg"), 84)


def generate_shared_pbr_library(out_dir=TEX_DIR):
    os.makedirs(out_dir, exist_ok=True)
    S = 512
    t0 = time.time()

    # 1. shared_walnut_plinth — Rich dark beveled walnut wood display plinth (Alleyway & Subway)
    g1 = directional_brushed_noise(S, S, horiz=True, seed=5001)
    n1 = tileable_fbm(S, S, 6, 16, octaves=4, seed=5002)
    alb = lerp_rgb(rgb_from_hex("#22130b"), rgb_from_hex("#472a18"), np.clip(g1 * 0.65 + n1 * 0.35, 0.0, 1.0))
    alb *= (0.86 + 0.24 * n1)[..., None]
    _save_suite("shared_walnut_plinth", alb, 0.45 + g1 * 0.22, 0.42 + (1.0 - g1) * 0.16, out_dir, 2.2)

    # 2. shared_black_marble — Veined dark charcoal-black collector marble (Manhattan & Sanctum rims)
    nm = tileable_fbm(S, S, 8, 8, octaves=5, seed=5010)
    nf = tileable_fbm(S, S, 24, 24, octaves=4, seed=5011)
    vein = np.clip(1.0 - np.abs(nm * 0.72 + nf * 0.28 - 0.5) * 16.0, 0.0, 1.0)
    vein2 = np.clip(1.0 - np.abs(nf - 0.5) * 22.0, 0.0, 1.0) * 0.55
    alb = lerp_rgb(rgb_from_hex("#14171d"), rgb_from_hex("#262b34"), nm)
    alb = lerp_rgb(alb, rgb_from_hex("#8d8372"), np.clip(vein * 0.65 + vein2 * 0.35, 0.0, 0.75))
    _save_suite("shared_black_marble", alb, 0.50 - vein * 0.06, 0.26 + vein * 0.16, out_dir, 1.6)

    # 3. shared_brick_alley — Deep weathered Hell's Kitchen dark red-brown soot-stained brick
    bh, mort, bid = ashlar_flagstones(S, S, 16, 8, warp_amt=0.022, mortar_w=0.068, seed=5020)
    wn = tileable_fbm(S, S, 10, 10, octaves=4, seed=5021)
    wfine = tileable_fbm(S, S, 42, 42, octaves=3, seed=5022)
    alb = lerp_rgb(rgb_from_hex("#461e19"), rgb_from_hex("#7c362a"), np.clip(bid * 0.62 + wn * 0.38, 0.0, 1.0))
    alb = lerp_rgb(alb, rgb_from_hex("#2d1816"), np.clip((0.42 - wn) * 2.4, 0.0, 0.55))
    alb *= (0.86 + 0.22 * wfine)[..., None]
    alb = lerp_rgb(alb, rgb_from_hex("#292322"), mort * 0.88)
    _save_suite("shared_brick_alley", alb, 0.32 + bh * 0.55 + (wfine - 0.5) * 0.08, 0.80 + mort * 0.14, out_dir, 4.0)

    # 4. shared_brick_brownstone — Warm classic NYC weathered brownstone masonry brick
    bh, mort, bid = ashlar_flagstones(S, S, 14, 7, warp_amt=0.018, mortar_w=0.058, seed=5030)
    wn = tileable_fbm(S, S, 8, 8, octaves=4, seed=5031)
    wfine = tileable_fbm(S, S, 36, 36, octaves=3, seed=5032)
    alb = lerp_rgb(rgb_from_hex("#552d22"), rgb_from_hex("#874a37"), np.clip(bid * 0.58 + wn * 0.42, 0.0, 1.0))
    alb *= (0.86 + 0.22 * wfine)[..., None]
    alb = lerp_rgb(alb, rgb_from_hex("#3a322c"), mort * 0.84)
    _save_suite("shared_brick_brownstone", alb, 0.34 + bh * 0.52 + (wfine - 0.5) * 0.07, 0.80 + mort * 0.14, out_dir, 3.8)

    # 5. shared_limestone_artdeco — Carved warm weathered cream-taupe limestone & marble blocks
    bh, mort, bid = ashlar_flagstones(S, S, 10, 5, warp_amt=0.014, mortar_w=0.042, seed=5040)
    wn = tileable_fbm(S, S, 8, 8, octaves=4, seed=5041)
    wfine = tileable_fbm(S, S, 32, 32, octaves=3, seed=5042)
    vein = np.clip(1.0 - np.abs(wn - 0.5) * 14.0, 0.0, 0.45)
    alb = lerp_rgb(rgb_from_hex("#9b9180"), rgb_from_hex("#c2b8a4"), np.clip(bid * 0.45 + wn * 0.55, 0.0, 1.0))
    alb = lerp_rgb(alb, rgb_from_hex("#766c5d"), vein * 0.55)
    alb *= (0.90 + 0.16 * wfine)[..., None]
    alb = lerp_rgb(alb, rgb_from_hex("#524a3f"), mort * 0.78)
    _save_suite("shared_limestone_artdeco", alb, 0.38 + bh * 0.44 + (wfine - 0.5) * 0.06, 0.68 + mort * 0.18, out_dir, 3.2)

    # 6. shared_gothic_stone — Dark weathered moss-kissed medieval castle ashlar (Castle Doom)
    bh, mort, bid = ashlar_flagstones(S, S, 12, 6, warp_amt=0.036, mortar_w=0.062, seed=5050)
    wn = tileable_fbm(S, S, 8, 8, octaves=4, seed=5051)
    wfine = tileable_fbm(S, S, 36, 36, octaves=4, seed=5052)
    alb = lerp_rgb(rgb_from_hex("#22282f"), rgb_from_hex("#414953"), np.clip(bid * 0.56 + wn * 0.44, 0.0, 1.0))
    moss = np.clip((wn * 0.65 + mort * 0.72 - 0.66) * 2.2, 0.0, 0.45)
    alb = lerp_rgb(alb, rgb_from_hex("#223a2c"), moss)
    alb *= (0.84 + 0.24 * wfine)[..., None]
    alb = lerp_rgb(alb, rgb_from_hex("#101419"), mort * 0.90)
    _save_suite("shared_gothic_stone", alb, 0.30 + bh * 0.58 + (wfine - 0.5) * 0.10, 0.80 + mort * 0.14, out_dir, 4.2)

    # 7. shared_mahogany_wood — Rich dark antique carved mahogany paneling (Grand Sanctum Nexus)
    g = directional_brushed_noise(S, S, horiz=False, seed=5060)
    bh, mort, bid = ashlar_flagstones(S, S, 6, 4, warp_amt=0.0, mortar_w=0.038, seed=5061)
    wn = tileable_fbm(S, S, 10, 10, octaves=4, seed=5062)
    alb = lerp_rgb(rgb_from_hex("#2e180d"), rgb_from_hex("#5a321c"), np.clip(g * 0.62 + wn * 0.38, 0.0, 1.0))
    alb = lerp_rgb(alb, rgb_from_hex("#1c0e07"), mort * 0.78)
    _save_suite("shared_mahogany_wood", alb, 0.44 + bh * 0.34 + (g - 0.5) * 0.10, 0.44 + mort * 0.22, out_dir, 2.8)

    # 8. shared_gunmetal_armor — Gritty weathered riveted battleship/industrial steel (Helicarrier & Danger Room)
    wb = directional_brushed_noise(S, S, horiz=True, seed=5070)
    bh, mort, bid = ashlar_flagstones(S, S, 6, 4, warp_amt=0.0, mortar_w=0.036, seed=5071)
    wn = tileable_fbm(S, S, 12, 12, octaves=4, seed=5072)
    wfine = tileable_fbm(S, S, 44, 44, octaves=3, seed=5073)
    # Corner rivets inside each panel!
    pu = (np.linspace(0, 4, S, endpoint=False)[None, :] % 1.0)
    pv = (np.linspace(0, 6, S, endpoint=False)[:, None] % 1.0)
    ru = np.minimum(np.abs(pu - 0.09), np.abs(pu - 0.91))
    rv = np.minimum(np.abs(pv - 0.10), np.abs(pv - 0.90))
    rivet = (np.sqrt(ru * ru + rv * rv) < 0.030).astype(np.float32)
    alb = lerp_rgb(rgb_from_hex("#242a32"), rgb_from_hex("#454e5a"), np.clip(bid * 0.42 + wb * 0.38 + wn * 0.20, 0.0, 1.0))
    # Subtle warm rust/oil grime wash in seams
    grime = np.clip((0.44 - wn) * 2.2, 0.0, 0.38)
    alb = lerp_rgb(alb, rgb_from_hex("#352c26"), grime)
    alb = lerp_rgb(alb, rgb_from_hex("#6a7482"), rivet * 0.55)
    alb *= (0.88 + 0.18 * wfine)[..., None]
    alb = lerp_rgb(alb, rgb_from_hex("#11151b"), mort * 0.90)
    _save_suite("shared_gunmetal_armor", alb, 0.44 + bh * 0.34 + rivet * 0.18, 0.44 + grime * 0.32 + mort * 0.24, out_dir, 3.6)

    # 9. shared_titanium_dark — Sleek brushed architectural dark-silver titanium (Stark Tower)
    wb = directional_brushed_noise(S, S, horiz=True, seed=5080)
    bh, mort, bid = ashlar_flagstones(S, S, 8, 4, warp_amt=0.0, mortar_w=0.026, seed=5081)
    wn = tileable_fbm(S, S, 10, 10, octaves=3, seed=5082)
    alb = lerp_rgb(rgb_from_hex("#3c4450"), rgb_from_hex("#626d7c"), np.clip(wb * 0.65 + bid * 0.25 + wn * 0.10, 0.0, 1.0))
    alb = lerp_rgb(alb, rgb_from_hex("#1e242c"), mort * 0.82)
    _save_suite("shared_titanium_dark", alb, 0.48 + bh * 0.24 + (wb - 0.5) * 0.06, 0.34 + mort * 0.22, out_dir, 2.4)

    # 10. shared_wakanda_cliff — Stratified weathered red-ochre African canyon sandstone w/ dark fissures & subtle violet veins
    wn = tileable_fbm(S, S, 6, 6, octaves=4, seed=5090)
    wfine = tileable_fbm(S, S, 36, 36, octaves=4, seed=5091)
    _, ve, vid = voronoi_periodic(S, S, 8, 8, jitter=0.84, seed=5092)
    v_y = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    strata = 0.5 + 0.5 * np.sin((v_y * 14.0 + wn * 2.8) * np.pi)
    alb = lerp_rgb(rgb_from_hex("#6c3520"), rgb_from_hex("#a85934"), np.clip(strata * 0.50 + vid * 0.30 + wn * 0.20, 0.0, 1.0))
    alb = lerp_rgb(alb, rgb_from_hex("#bc7b4b"), np.clip((strata - 0.62) * 2.5, 0.0, 0.55))
    crack = np.clip((0.048 - ve) / 0.048, 0.0, 1.0)
    alb = lerp_rgb(alb, rgb_from_hex("#361b12"), crack * 0.72)
    # Subtle glowing purple Vibranium veins inside deep cracks
    v_vein = crack * np.clip((wn - 0.52) * 4.0, 0.0, 1.0)
    alb = lerp_rgb(alb, rgb_from_hex("#b06bff"), v_vein * 0.85)
    alb *= (0.86 + 0.22 * wfine)[..., None]
    _save_suite("shared_wakanda_cliff", alb, 0.28 + strata * 0.35 + vid * 0.28 - crack * 0.25, 0.84 - v_vein * 0.35, out_dir, 4.4)

    # 11. shared_titan_ruin — Weathered cracked dark charcoal-brown ancient alien temple stone (Titan plateaus & arches)
    bh, mort, bid = ashlar_flagstones(S, S, 10, 5, warp_amt=0.042, mortar_w=0.058, seed=5100)
    wn = tileable_fbm(S, S, 8, 8, octaves=4, seed=5101)
    _, ve, vid = voronoi_periodic(S, S, 10, 10, jitter=0.85, seed=5102)
    wfine = tileable_fbm(S, S, 40, 40, octaves=3, seed=5103)
    alb = lerp_rgb(rgb_from_hex("#352c28"), rgb_from_hex("#5d4d44"), np.clip(bid * 0.50 + wn * 0.50, 0.0, 1.0))
    # Rusty Martian dust settled in mortar cracks
    dust = np.clip(mort * 0.7 + np.clip((0.45 - wn) * 2.0, 0.0, 0.4), 0.0, 1.0)
    alb = lerp_rgb(alb, rgb_from_hex("#7a3e25"), dust * 0.48)
    crack = np.clip((0.042 - ve) / 0.042, 0.0, 1.0)
    alb = lerp_rgb(alb, rgb_from_hex("#1b1412"), np.clip(mort * 0.6 + crack * 0.7, 0.0, 0.88))
    alb *= (0.86 + 0.22 * wfine)[..., None]
    _save_suite("shared_titan_ruin", alb, 0.30 + bh * 0.50 - crack * 0.22, 0.84 + mort * 0.10, out_dir, 4.2)

    # 12. shared_titan_rock — Deep burnt-terracotta fractured Martian alien cliff rock (Titan ridges & boulders)
    wn = tileable_fbm(S, S, 7, 7, octaves=4, seed=5110)
    _, ve, vid = voronoi_periodic(S, S, 9, 9, jitter=0.86, seed=5111)
    wfine = tileable_fbm(S, S, 38, 38, octaves=3, seed=5112)
    v_y = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    strata = 0.5 + 0.5 * np.sin((v_y * 12.0 + wn * 2.4) * np.pi)
    alb = lerp_rgb(rgb_from_hex("#5a2717"), rgb_from_hex("#954626"), np.clip(vid * 0.45 + strata * 0.35 + wn * 0.20, 0.0, 1.0))
    crack = np.clip((0.052 - ve) / 0.052, 0.0, 1.0)
    alb = lerp_rgb(alb, rgb_from_hex("#26110c"), crack * 0.80)
    alb *= (0.86 + 0.22 * wfine)[..., None]
    _save_suite("shared_titan_rock", alb, 0.26 + vid * 0.42 + strata * 0.22 - crack * 0.26, 0.88 - vid * 0.08, out_dir, 4.4)

    # 13. shared_subway_tile — Gritty stained NYC white ceramic subway wall tile w/ dark-green mosaic border & rust grime
    bh, mort, bid = ashlar_flagstones(S, S, 16, 8, warp_amt=0.015, mortar_w=0.048, seed=5120)
    wn = tileable_fbm(S, S, 8, 8, octaves=4, seed=5121)
    wfine = tileable_fbm(S, S, 36, 36, octaves=3, seed=5122)
    v_w = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    green_band = ((v_w > 0.72) & (v_w < 0.84)).astype(np.float32)
    alb = lerp_rgb(rgb_from_hex("#958f7d"), rgb_from_hex("#bab39f"), np.clip(bid * 0.45 + wn * 0.55, 0.0, 1.0))
    alb = lerp_rgb(alb, rgb_from_hex("#1e4633"), green_band * 0.90)
    grime = np.clip((0.44 - wn) * 2.4, 0.0, 0.50)
    alb = lerp_rgb(alb, rgb_from_hex("#4c4334"), grime)
    alb = lerp_rgb(alb, rgb_from_hex("#322e26"), mort * 0.84)
    alb *= (0.88 + 0.18 * wfine)[..., None]
    _save_suite("shared_subway_tile", alb, 0.34 + bh * 0.50, 0.38 + mort * 0.46 + grime * 0.30, out_dir, 3.6)

    # 14. shared_subway_concrete — Weathered cracked dark-taupe NYC concrete bunker/breach wall
    wn = tileable_fbm(S, S, 8, 8, octaves=4, seed=5130)
    wfine = tileable_fbm(S, S, 42, 42, octaves=3, seed=5131)
    _, ve, vid = voronoi_periodic(S, S, 10, 10, jitter=0.84, seed=5132)
    alb = lerp_rgb(rgb_from_hex("#49463f"), rgb_from_hex("#736e63"), np.clip(wn * 0.65 + vid * 0.35, 0.0, 1.0))
    crack = np.clip((0.036 - ve) / 0.036, 0.0, 1.0)
    alb = lerp_rgb(alb, rgb_from_hex("#23211e"), crack * 0.68)
    alb *= (0.86 + 0.22 * wfine)[..., None]
    _save_suite("shared_subway_concrete", alb, 0.38 + (wn - 0.5) * 0.32 - crack * 0.22, 0.84 + crack * 0.10, out_dir, 3.8)

    print(f"[SHARED_PBR] Generated all 14 seamless weathered PBR suites in {time.time() - t0:.1f}s!")


if __name__ == "__main__":
    generate_shared_pbr_library()
