"""
HERO-TABLETOP — Full-3D Sculpted Diorama Board: Sakaar Grandmaster's Arena (14x14)

Museum-grade multi-tier alien colosseum tabletop diorama aligned 100.000% to the
14x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45):
  - Elev 0 (z = -0.008): Central Octagonal Gladiator Sand Pit (32 tiles) + chunky
    inlaid bronze-and-sandstone octagonal border ring + surrounding sandstone promenade.
  - Elev 1 (z = +0.442): 20 Stepped Stadium Mid-Tier terrace tiles (West & East wings)
    with chiseled sandstone staircases, bronze cornice trim & recessed gladiator gates.
  - Elev 2 (z = +0.892): 8 Royal Grandmaster Viewing Balcony tiles rising cleanly
    behind Level 1 with chiseled stone stair approaches & glowing royal relief friezes.
  - Blocking (6 tiles): 2 Spiked Alien Gladiator Battle Chariots at (5,6),(8,7) +
    4 Fluted Weathered Sandstone Arena Columns at (4,2),(9,2),(4,11),(9,11).
  - Hindering (12 tiles): Low rim-clustered riveted iron-and-stone gladiator
    barricades & crossed bronze weapon racks (z <= 0.34, clear tile centers!).
  - Non-Playable Perimeter Rim (|bx|, |by| > 7.04): Heavy beveled antique-bronze
    & sandstone colosseum frame with intricate etched turquoise-teal Sakaar circuit
    inlays, 4 glowing corner turquoise diamond jewels, 4 chiseled voussoir sandstone
    triumphal archways, 8 monumental sculpted bronze alien champion statues, and
    8 glowing translucent teal holographic arena banners!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_sakaar.glb
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_sakaar.json  (<= 32,000 verts)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\sakaar_arena_audit.png
"""

import math
import os
import random
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

from sculpt_core import (
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from terrain_core import (
    add_extruded_poly,
    add_prism_shard,
    add_sphere_ornament,
    add_torus_ring,
)
from diorama_core import (
    SLAB_BOT_Z,
    build_carved_board_surface,
    build_diorama_metallic_frame,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    make_diorama_mat,
    make_vcol_mat,
    render_diorama_audit_sheet,
    tile_xy,
)


# ---------------------------------------------------------------------------
# EXACT 14x14 TACTICAL GRID CONTRACT
# ---------------------------------------------------------------------------

W, H = 14, 14

LEVEL1_TILES = {
    (2, 4), (2, 5), (2, 6), (2, 7), (2, 8), (2, 9),
    (1, 3), (1, 4), (1, 9), (1, 10),
    (11, 4), (11, 5), (11, 6), (11, 7), (11, 8), (11, 9),
    (12, 3), (12, 4), (12, 9), (12, 10),
}

LEVEL2_TILES = {
    (1, 5), (1, 6), (1, 7), (1, 8),
    (12, 5), (12, 6), (12, 7), (12, 8),
}

PIT_CORNERS = {(4, 4), (9, 4), (4, 9), (9, 9)}
SAND_PIT_TILES = {
    (x, y)
    for x in range(4, 10)
    for y in range(4, 10)
    if (x, y) not in PIT_CORNERS
}

BLOCKING_CHARIOTS = [(5, 6), (8, 7)]
BLOCKING_COLUMNS = [(4, 2), (9, 2), (4, 11), (9, 11)]

HINDERING_TILES = [
    (6, 4), (7, 4), (6, 9), (7, 9),
    (4, 6), (4, 7), (9, 6), (9, 7),
    (3, 2), (10, 2), (3, 11), (10, 11),
]

AUDIT_MARKERS = [
    (6, 13, 0, "#3b82f6"),  # South deck
    (6, 6, 0, "#22c55e"),   # Center pit
    (2, 6, 1, "#f59e0b"),   # Level 1 stadium tier
    (1, 6, 2, "#ef4444"),   # Level 2 Royal Balcony
]


def _verify_grid_contract():
    assert len(LEVEL1_TILES) == 20
    assert len(LEVEL2_TILES) == 8
    assert len(SAND_PIT_TILES) == 32
    assert len(BLOCKING_CHARIOTS) == 2
    assert len(BLOCKING_COLUMNS) == 4
    assert len(HINDERING_TILES) == 12
    assert not (LEVEL1_TILES & LEVEL2_TILES)
    assert not ((LEVEL1_TILES | LEVEL2_TILES) & SAND_PIT_TILES)
    blk = set(BLOCKING_CHARIOTS) | set(BLOCKING_COLUMNS)
    hnd = set(HINDERING_TILES)
    assert not (blk & hnd)
    assert not ((LEVEL1_TILES | LEVEL2_TILES) & (blk | hnd))


# ---------------------------------------------------------------------------
# Crisp Low-Poly Architectural Primitives & Material Batching
# ---------------------------------------------------------------------------

def add_box(name, center, size, rot_mat3, mat, bevel=0.0, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def add_cyl(name, center, r1, r2, depth, rot_mat3, mat, segs=10, bevel=0.0, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(
                bm, geom=cap_edges, offset=bevel, segments=1,
                affect='EDGES', clamp_overlap=True,
            )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rm, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def batch_meshes_by_material(objs, keep_separate_prefixes=("Board_",)):
    kept = []
    buckets = {}
    for o in objs:
        if o is None or o.type != 'MESH' or len(o.data.polygons) == 0:
            continue
        if any(o.name.startswith(p) for p in keep_separate_prefixes) or o.data.color_attributes.get("Col") is not None:
            kept.append(o)
            continue
        mat = o.data.materials[0] if o.data.materials else None
        key = mat.name if mat else "__NoMat"
        buckets.setdefault(key, (mat, []))[1].append(o)

    for mat_name, (mat, group) in buckets.items():
        if len(group) == 1:
            kept.append(group[0])
            continue
        bm = bmesh.new()
        for src in group:
            tmp_bm = bmesh.new()
            tmp_bm.from_mesh(src.data)
            if src.matrix_world != Matrix.Identity(4):
                bmesh.ops.transform(tmp_bm, matrix=src.matrix_world, verts=tmp_bm.verts)
            vmap = [bm.verts.new(v.co) for v in tmp_bm.verts]
            for f in tmp_bm.faces:
                nf = bm.faces.new([vmap[v.index] for v in f.verts])
                nf.smooth = f.smooth
            tmp_bm.free()
            bpy.data.objects.remove(src, do_unlink=True)
        mesh = bpy.data.meshes.new(f"Batch_{mat_name}")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"Batch_{mat_name}", mesh)
        link_obj(obj)
        if mat is not None:
            obj.data.materials.append(mat)
        kept.append(obj)

    return kept


# ---------------------------------------------------------------------------
# Material Palette (Sun-Baked Golden Travertine, Verdigris Bronze, Teal Glow)
# ---------------------------------------------------------------------------

def create_sakaar_materials():
    return {
        # Unified board vertex-colored sun-baked desert travertine & golden sand
        "board_vcol": make_vcol_mat("SakaarBoardStone", roughness=0.86, metallic=0.0, mobile_mat_type=0),
        "mortar": make_diorama_mat("SakaarMortar", "#4d341e", roughness=0.92, metallic=0.0),

        # Sun-bleached honey travertine sandstone matching concept render
        "sandstone": make_diorama_mat("SakaarSandstone", "#d7af76", roughness=0.84, metallic=0.0),
        "sandstone_lit": make_diorama_mat("SakaarSandstoneLit", "#e6c48c", roughness=0.82, metallic=0.0),
        "sandstone_dark": make_diorama_mat("SakaarSandstoneDark", "#a47845", roughness=0.87, metallic=0.0),
        "sand_drift": make_diorama_mat("SakaarSandDrift", "#ebd09c", roughness=0.90, metallic=0.0),
        "portal_shadow": make_diorama_mat("SakaarPortalVoid", "#181310", roughness=0.95, metallic=0.0),

        # Warm burnished antique bronze, museum verdigris patina & forged steel
        "bronze_gold": make_diorama_mat("SakaarBronzeGold", "#be9652", roughness=0.32, metallic=0.80),
        "bronze_mid": make_diorama_mat("SakaarBronzeMid", "#926e3a", roughness=0.38, metallic=0.75),
        "bronze_dark": make_diorama_mat("SakaarBronzeDark", "#5a4427", roughness=0.45, metallic=0.68),
        "patina_bronze": make_diorama_mat("SakaarPatinaBronze", "#668372", roughness=0.44, metallic=0.60),
        "patina_deep": make_diorama_mat("SakaarPatinaDeep", "#465c50", roughness=0.50, metallic=0.52),
        "iron_dark": make_diorama_mat("SakaarIronDark", "#434850", roughness=0.44, metallic=0.72),
        "iron_steel": make_diorama_mat("SakaarIronSteel", "#96a0ac", roughness=0.32, metallic=0.84),

        # Refined Sakaar Turquoise-Teal Rune Circuits & Translucent Holograms
        "teal_glow": make_diorama_mat(
            "SakaarTealGlow", "#2dd4bf", roughness=0.26, metallic=0.0,
            emission_hex="#14b8a6", emission_strength=2.1, mobile_mat_type=3,
        ),
        "teal_bright": make_diorama_mat(
            "SakaarTealBright", "#5eead4", roughness=0.22, metallic=0.0,
            emission_hex="#2dd4bf", emission_strength=3.0, mobile_mat_type=3,
        ),
        "holo_banner": make_diorama_mat(
            "SakaarHoloBanner", "#5eead4", roughness=0.22, metallic=0.0,
            emission_hex="#14b8a6", emission_strength=1.05, alpha=0.50, mobile_mat_type=4,
        ),
        "holo_sigil": make_diorama_mat(
            "SakaarHoloSigil", "#fcd34d", roughness=0.26, metallic=0.1,
            emission_hex="#f59e0b", emission_strength=2.1, alpha=0.88, mobile_mat_type=4,
        ),
    }


# ---------------------------------------------------------------------------
# 1. Carved 14x14 Multi-Tier Colosseum Board Surface
# ---------------------------------------------------------------------------

def build_sakaar_board_surface(mats):
    objs = []
    rng = random.Random(202602)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            bx, by = tile_xy(gx, gy, W, H)
            d_var = rng.uniform(-0.025, 0.025)
            w_var = rng.uniform(-0.014, 0.014)

            if (gx, gy) in LEVEL2_TILES:
                # Level 2 Royal Grandmaster Balconies — luminous sunlit carved honey travertine
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(2),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#ebd099", d_var * 0.7, w_var),
                    "side_srgb": hex_vary("#a97d48", d_var * 0.5, 0.0),
                    "bevel_xy": 0.036,
                    "bevel_z": 0.024,
                    "shrink": 0.014,
                }
            elif (gx, gy) in LEVEL1_TILES:
                # Level 1 Stepped Stadium Mid-Tiers — warm golden sandstone blocks
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#e1be85", d_var * 0.85, w_var),
                    "side_srgb": hex_vary("#9f7340", d_var * 0.55, 0.0),
                    "bevel_xy": 0.035,
                    "bevel_z": 0.023,
                    "shrink": 0.013,
                }
            elif (gx, gy) in SAND_PIT_TILES:
                # Central Octagonal Gladiator Sand Pit — sunlit golden desert sand!
                dist = math.hypot(bx, by)
                rad_bright = max(-0.020, 0.046 - dist * 0.018)
                sand_hex = "#f5dba4" if dist < 1.9 else "#e9c887"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(sand_hex, d_var * 0.60 + rad_bright, w_var + 0.015),
                    "side_srgb": hex_vary("#b88b52", d_var * 0.45, 0.0),
                    "bevel_xy": 0.018,
                    "bevel_z": 0.010,
                    "shrink": 0.004,
                }
            elif (gx, gy) in PIT_CORNERS:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#e1bc83", d_var * 0.65, w_var),
                    "side_srgb": hex_vary("#a07442", d_var * 0.5, 0.0),
                    "bevel_xy": 0.032,
                    "bevel_z": 0.020,
                    "shrink": 0.012,
                }
            elif gy in (0, H - 1):
                # North & South Deployment Rows — warm carved sandstone border flagstones
                checker = 0.014 if (gx + gy) % 2 == 0 else -0.014
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#d2a86e", d_var * 0.65 + checker, w_var),
                    "side_srgb": hex_vary("#916739", d_var * 0.5, 0.0),
                    "bevel_xy": 0.036,
                    "bevel_z": 0.024,
                    "shrink": 0.015,
                }
            else:
                # Surrounding Sandstone Arena Promenade Flagstones — sun-drenched travertine!
                checker = 0.013 if (gx + gy) % 2 == 0 else -0.013
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#deb87f", d_var * 0.85 + checker, w_var),
                    "side_srgb": hex_vary("#9a6f40", d_var * 0.5, 0.0),
                    "bevel_xy": 0.035,
                    "bevel_z": 0.023,
                    "shrink": 0.014,
                }

    board_obj = build_carved_board_surface(
        "Board_SakaarGrid", W, H, tile_specs, mats["board_vcol"], slab_bot_z=SLAB_BOT_Z
    )
    objs.append(board_obj)

    objs.append(add_box(
        "Board_MortarBacking",
        Vector((0.0, 0.0, -0.045)),
        (W + 0.02, H + 0.02, 0.042),
        None, mats["mortar"],
    ))

    # Crisp antique-bronze deployment threshold inlays along y=0/1 & y=12/13 seams
    for by_line, tag in [(5.995, "N"), (-5.995, "S")]:
        objs.append(add_box(
            f"PitTrim_Deploy_{tag}",
            Vector((0.0, by_line, -0.008)),
            (13.86, 0.055, 0.012),
            None, mats["bronze_mid"],
        ))

    # Flush antique-bronze cornice coping bands around the exposed tops of Level 1 & Level 2 edges
    z1, z2 = elev_z(1), elev_z(2)
    for sx, stag in [(-1.0, "W"), (1.0, "E")]:
        # Outer rim edge trim on Level 2 outer lip (x = +-5.975, y in -2..+2)
        objs.append(add_box(
            f"TierTrim_L2_Out_{stag}",
            Vector((sx * 5.975, 0.0, z2 - 0.018)),
            (0.055, 3.96, 0.036), None, mats["bronze_gold"],
        ))
        # Inner rim edge trim on Level 2 facing arena (x = +-5.025, y in -2..+2)
        objs.append(add_box(
            f"TierTrim_L2_In_{stag}",
            Vector((sx * 5.025, 0.0, z2 - 0.018)),
            (0.055, 3.96, 0.036), None, mats["bronze_gold"],
        ))
        # Inner rim edge trim on Level 1 facing center pit (x = +-4.025, y in -3..+3)
        objs.append(add_box(
            f"TierTrim_L1_In_{stag}",
            Vector((sx * 4.025, 0.0, z1 - 0.018)),
            (0.055, 5.96, 0.036), None, mats["bronze_mid"],
        ))

    return objs


# ---------------------------------------------------------------------------
# 2. Octagonal Gladiator Sand Pit Sculpted Bronze-and-Sandstone Ring & Sun-Crest
# ---------------------------------------------------------------------------

def build_octagonal_pit_border(mats):
    objs = []
    oct_pts = [
        (-2.0, 3.0), (2.0, 3.0),
        (3.0, 2.0), (3.0, -2.0),
        (2.0, -3.0), (-2.0, -3.0),
        (-3.0, -2.0), (-3.0, 2.0),
    ]

    for i in range(8):
        p0 = Vector((oct_pts[i][0], oct_pts[i][1], 0.0))
        p1 = Vector((oct_pts[(i + 1) % 8][0], oct_pts[(i + 1) % 8][1], 0.0))
        mid = (p0 + p1) * 0.5
        seg = p1 - p0
        length = seg.length
        yaw = math.degrees(math.atan2(seg.y, seg.x))
        is_diag = (i % 2 == 1)

        if is_diag:
            # Flush inlaid stone & bronze chamfer crossing corner tiles (4,4),(9,4),(4,9),(9,9)
            # z_top strictly <= -0.003 so miniature bases sit 100% flat!
            objs.append(add_box(
                f"PitRing_Stone_{i}", Vector((mid.x, mid.y, -0.010)),
                (length + 0.05, 0.24, 0.014), rot_deg(0, 0, yaw), mats["sandstone_dark"],
            ))
            objs.append(add_box(
                f"PitRing_Bronze_{i}", Vector((mid.x, mid.y, -0.007)),
                (length + 0.02, 0.11, 0.010), rot_deg(0, 0, yaw), mats["bronze_gold"],
            ))
        else:
            # Bold sculpted stepped sandstone & bronze arena pit curb along straight tile seams!
            objs.append(add_box(
                f"PitRing_Stone_{i}", Vector((mid.x, mid.y, 0.004)),
                (length + 0.08, 0.28, 0.044), rot_deg(0, 0, yaw), mats["sandstone_dark"], bevel=0.006,
            ))
            objs.append(add_box(
                f"PitRing_Bronze_{i}", Vector((mid.x, mid.y, 0.022)),
                (length + 0.02, 0.125, 0.024), rot_deg(0, 0, yaw), mats["bronze_gold"], bevel=0.004,
            ))
            # Carved dark-bronze transverse masonry ribs dividing the pit rim into bold segments!
            for off in (-1.0, 0.0, 1.0):
                u_dir = seg.normalized()
                rp = mid + u_dir * off
                objs.append(add_box(
                    f"PitRing_Rib_{i}_{off:+.0f}", Vector((rp.x, rp.y, 0.024)),
                    (0.11, 0.30, 0.028), rot_deg(0, 0, yaw), mats["bronze_dark"],
                ))

    # 8 Chunky Octagonal Bronze Corner Bollards right on the 8 tile-corner vertices!
    for i, (vx, vy) in enumerate(oct_pts):
        objs.append(add_cyl(
            f"PitVertex_Base_{i}", Vector((vx, vy, 0.016)),
            0.145, 0.122, 0.056, None, mats["bronze_dark"], segs=8, bevel=0.005,
        ))
        objs.append(add_cyl(
            f"PitVertex_Cap_{i}", Vector((vx, vy, 0.048)),
            0.108, 0.082, 0.024, None, mats["bronze_gold"], segs=8,
        ))
        objs.append(add_cyl(
            f"PitVertex_Rune_{i}", Vector((vx, vy, 0.062)),
            0.050, 0.042, 0.012, None, mats["teal_glow"], segs=8,
        ))

    # Flush central antique-bronze Sakaar Sun-Ring Medallion (z_top = -0.004, 100% flat walkable!)
    bm = bmesh.new()
    segs = 24
    r_in, r_out = 0.80, 0.94
    z_bot, z_top = -0.014, -0.004
    vi_b, vo_b, vi_t, vo_t = [], [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        vi_b.append(bm.verts.new(Vector((ca * r_in, sa * r_in, z_bot))))
        vo_b.append(bm.verts.new(Vector((ca * r_out, sa * r_out, z_bot))))
        vi_t.append(bm.verts.new(Vector((ca * r_in, sa * r_in, z_top))))
        vo_t.append(bm.verts.new(Vector((ca * r_out, sa * r_out, z_top))))
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((vi_t[k], vo_t[k], vo_t[nk], vi_t[nk]))
        bm.faces.new((vo_b[k], vo_b[nk], vo_t[nk], vo_t[k]))
        bm.faces.new((vi_b[nk], vi_b[k], vi_t[k], vi_t[nk]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_ring = bpy.data.meshes.new("PitCenter_SunRing")
    bm.to_mesh(m_ring)
    bm.free()
    o_ring = bpy.data.objects.new("PitCenter_SunRing", m_ring)
    link_obj(o_ring)
    o_ring.data.materials.append(mats["bronze_mid"])
    objs.append(o_ring)

    # 8 flush radial bronze sun-crest rays radiating around the central pit medallion
    for k in range(8):
        ang = k * 45.0
        a = math.radians(ang)
        objs.append(add_box(
            f"PitCenter_Ray_{k}",
            Vector((math.cos(a) * 1.06, math.sin(a) * 1.06, -0.008)),
            (0.24, 0.065, 0.008), rot_deg(0, 0, ang), mats["bronze_gold"],
        ))
    objs.append(add_box("PitCenter_CrossBoss", Vector((0.0, 0.0, -0.008)), (0.30, 0.30, 0.010), rot_deg(0, 0, 45), mats["bronze_dark"]))
    objs.append(add_box("PitCenter_CrossRing", Vector((0.0, 0.0, -0.006)), (0.20, 0.20, 0.009), rot_deg(0, 0, 45), mats["bronze_gold"]))
    objs.append(add_box("PitCenter_CrossGlow", Vector((0.0, 0.0, -0.004)), (0.10, 0.10, 0.008), rot_deg(0, 0, 45), mats["teal_glow"]))

    # Subtle flush inlaid weathered arena floor stone-slabs tucked along outer pit chamfers (z <= -0.004!)
    chamfer_inlays = [
        (-2.15, +2.15, [(-0.28, -0.06), (0.04, -0.14), (0.26, 0.05), (0.08, 0.16), (-0.18, 0.12)], 45),
        (+2.15, -2.15, [(-0.26, -0.07), (0.08, -0.13), (0.28, 0.06), (0.05, 0.15), (-0.16, 0.11)], 45),
        (-2.15, -2.15, [(-0.25, -0.06), (0.06, -0.12), (0.24, 0.05), (0.04, 0.14), (-0.17, 0.10)], -45),
        (+2.15, +2.15, [(-0.27, -0.05), (0.05, -0.14), (0.25, 0.06), (0.06, 0.13), (-0.18, 0.11)], -45),
    ]
    for idx, (dx, dy, pts, yaw) in enumerate(chamfer_inlays):
        objs.append(add_extruded_poly(
            f"PitSand_Slab_{idx}", pts, -0.011, -0.005,
            mats["sand_drift"], rot_mat3=rot_deg(0, 0, yaw), offset=(dx, dy, 0.0), bevel=0.0,
        ))

    return objs


# ---------------------------------------------------------------------------
# 3. Chiseled Multi-Tone Colosseum Staircases & Tier Riser Gate Archways
# ---------------------------------------------------------------------------

def _chiseled_stair_from_boundary(name, bx_edge, by_edge, z_low, z_high, direction, width, run, mats, steps=4):
    """
    Build a crisp chiseled sandstone staircase via diorama_core.build_sculpted_staircase
    with dark sandstone risers + overhanging sunlit travertine bullnose treads + bronze
    step-edge trim so EVERY step reads with razor-sharp shadow contrast from 360 degrees!
    """
    half = run * 0.5
    if direction == "+X":
        cx, cy = bx_edge - half, by_edge
    elif direction == "-X":
        cx, cy = bx_edge + half, by_edge
    elif direction == "+Y":
        cx, cy = bx_edge, by_edge - half
    else:
        cx, cy = bx_edge, by_edge + half

    # Core structural staircase in weathered dark sandstone (provides rich dark vertical risers!)
    objs = build_sculpted_staircase(
        name, cx, cy, z_low, z_high, direction, width, mats["sandstone_dark"],
        steps=steps, run=run, side_curbs=True, curb_mat=mats["bronze_dark"],
    )

    # Overhanging sunlit travertine bullnose treads on each step -> razor-sharp horizontal steps!
    step_d = run / steps
    step_h = (z_high - z_low) / steps
    tread_thick = 0.028
    overhang = 0.016

    def to_world(u, v, z):
        if direction == "+X":
            return Vector((cx + u, cy + v, z))
        if direction == "-X":
            return Vector((cx - u, cy - v, z))
        if direction == "+Y":
            return Vector((cx - v, cy + u, z))
        return Vector((cx + v, cy - u, z))

    rm_t = rot_deg(0, 0, 0 if direction in ("+X", "-X") else 90)
    for i in range(steps):
        u_front = -half + i * step_d - overhang
        u_back = -half + (i + 1) * step_d + 0.008
        u_mid = (u_front + u_back) * 0.5
        d_len = u_back - u_front
        # Top step sits seamlessly flush with z_high; lower steps project crisp bullnose shadows!
        z_top = z_high if i == steps - 1 else (z_low + (i + 1) * step_h + 0.003)
        center = to_world(u_mid, 0.0, z_top - tread_thick * 0.5)
        sz = (d_len, width + 0.012, tread_thick)
        objs.append(add_box(f"{name}_Tread_{i}", center, sz, rm_t, mats["sandstone_lit"]))

    return objs


def build_colosseum_stairs_and_risers(mats):
    objs = []
    z0, z1, z2 = elev_z(0), elev_z(1), elev_z(2)

    # A. Ground -> Level 1 Inner Arena-Facing Staircases
    for gy, tag in [(5, "N"), (8, "S")]:
        _, by = tile_xy(2, gy, W, H)
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L01_W_In_{tag}", -4.0, by, z0, z1, "-X", 0.78, 0.28, mats, steps=4))
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L01_E_In_{tag}", +4.0, by, z0, z1, "+X", 0.78, 0.28, mats, steps=4))

    # B. Ground -> Level 1 North & South Terrace Approaches
    ns_approaches = [
        ("W_N_Inner", 2, +3.0, "-Y"),
        ("W_N_Outer", 1, +4.0, "-Y"),
        ("W_S_Inner", 2, -3.0, "+Y"),
        ("W_S_Outer", 1, -4.0, "+Y"),
        ("E_N_Inner", 11, +3.0, "-Y"),
        ("E_N_Outer", 12, +4.0, "-Y"),
        ("E_S_Inner", 11, -3.0, "+Y"),
        ("E_S_Outer", 12, -4.0, "+Y"),
    ]
    for tag, gx, by_edge, d in ns_approaches:
        bx, _ = tile_xy(gx, 0, W, H)
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L01_{tag}", bx, by_edge, z0, z1, d, 0.76, 0.28, mats, steps=4))

    # C. Level 1 -> Level 2 Royal Balcony Approaches
    for gx, side_tag in [(1, "W"), (12, "E")]:
        bx, _ = tile_xy(gx, 0, W, H)
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L12_{side_tag}_N", bx, +2.0, z1, z2, "-Y", 0.78, 0.28, mats, steps=4))
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L12_{side_tag}_S", bx, -2.0, z1, z2, "+Y", 0.78, 0.28, mats, steps=4))

    for gy, tag in [(5, "N"), (8, "S")]:
        _, by = tile_xy(2, gy, W, H)
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L12_W_In_{tag}", -5.0, by, z1, z2, "-X", 0.74, 0.26, mats, steps=4))
        objs.extend(_chiseled_stair_from_boundary(f"Stair_L12_E_In_{tag}", +5.0, by, z1, z2, "+X", 0.74, 0.26, mats, steps=4))

    # D. Recessed Colosseum Gladiator Gate Portals & Bronze Riser Reliefs
    for side_sign, stag in [(-1.0, "W"), (1.0, "E")]:
        gx_wall = side_sign * 3.985
        inward = -side_sign

        objs.append(add_box(f"RiserGate_L1_Back_{stag}", Vector((gx_wall + inward * 0.025, 0.0, z0 + 0.20)), (0.04, 0.90, 0.38), None, mats["portal_shadow"]))
        for ky in (-0.30, -0.15, 0.0, 0.15, 0.30):
            objs.append(add_box(f"RiserGate_L1_Bar_{stag}_{ky:+.2f}", Vector((gx_wall + inward * 0.048, ky, z0 + 0.19)), (0.022, 0.026, 0.35), None, mats["iron_dark"]))
        for sy in (-0.54, 0.54):
            objs.append(add_box(f"RiserGate_L1_Pier_{stag}_{'N' if sy > 0 else 'S'}", Vector((gx_wall + inward * 0.044, sy, z0 + 0.22)), (0.088, 0.18, 0.43), None, mats["sandstone_dark"], bevel=0.006))
        objs.append(add_box(f"RiserGate_L1_Lintel_{stag}", Vector((gx_wall + inward * 0.050, 0.0, z1 - 0.045)), (0.098, 1.30, 0.080), None, mats["bronze_gold"], bevel=0.006))
        objs.append(add_box(f"RiserGate_L1_Keystone_{stag}", Vector((gx_wall + inward * 0.074, 0.0, z1 - 0.048)), (0.055, 0.13, 0.11), None, mats["teal_glow"]))

        # L1-to-L2 Royal Balcony front riser relief (<= 0.062m proud, full clearance for Marker #3 at (2,6,1)!)
        gx2 = side_sign * 4.985
        objs.append(add_box(f"RiserBalcony_L2_Panel_{stag}", Vector((gx2 + inward * 0.025, 0.0, z1 + 0.22)), (0.048, 1.80, 0.36), None, mats["bronze_dark"], bevel=0.005))
        objs.append(add_box(f"RiserBalcony_L2_Cornice_{stag}", Vector((gx2 + inward * 0.036, 0.0, z2 - 0.030)), (0.064, 1.94, 0.055), None, mats["bronze_gold"]))
        for ky_r in (-0.65, 0.0, 0.65):
            objs.append(add_box(f"RiserBalcony_L2_Rib_{stag}_{ky_r:+.2f}", Vector((gx2 + inward * 0.046, ky_r, z1 + 0.22)), (0.034, 0.09, 0.34), None, mats["bronze_mid"]))
        objs.append(add_box(f"RiserBalcony_L2_RuneBar_{stag}", Vector((gx2 + inward * 0.052, 0.0, z1 + 0.22)), (0.020, 1.44, 0.038), None, mats["teal_glow"]))
        objs.append(add_box(f"RiserBalcony_L2_Diamond_{stag}", Vector((gx2 + inward * 0.054, 0.0, z1 + 0.22)), (0.026, 0.14, 0.14), rot_deg(45, 0, 0), mats["teal_bright"]))

        # Outer rear buttress pilasters behind Level 2 (<= 0.06m proud, clear outer walkway x=0/13!)
        gx_out = side_sign * 5.985
        outward = side_sign
        for by_p in (-1.5, -0.5, 0.5, 1.5):
            objs.append(add_box(f"RiserRear_Buttress_{stag}_{by_p:+.1f}", Vector((gx_out + outward * 0.030, by_p, z0 + 0.44)), (0.06, 0.22, 0.86), None, mats["sandstone_dark"], bevel=0.005))
        objs.append(add_box(f"RiserRear_RuneStrip_{stag}", Vector((gx_out + outward * 0.038, 0.0, z1 + 0.22)), (0.022, 3.60, 0.036), None, mats["teal_glow"]))

        # Carved bronze wall sconces on exposed Level 1 wing inner walls (x=+-4.0 at y=4,9 and x=+-5.0 at y=3,10)
        for by_s, r_x, tag_s in [(+2.5, 3.99, "N1"), (-2.5, 3.99, "S1"), (+3.5, 4.99, "N2"), (-3.5, 4.99, "S2")]:
            wx_s = side_sign * r_x + inward * 0.028
            objs.append(add_box(f"RiserSconce_Frame_{stag}_{tag_s}", Vector((wx_s, by_s, z0 + 0.22)), (0.052, 0.28, 0.30), None, mats["bronze_dark"]))
            objs.append(add_box(f"RiserSconce_Glow_{stag}_{tag_s}", Vector((wx_s + inward * 0.018, by_s, z0 + 0.22)), (0.022, 0.08, 0.16), None, mats["teal_glow"]))

    return objs


# ---------------------------------------------------------------------------
# 4. Heroic Blocking Landmarks: 2 Spiked Gladiator Battle Chariots & 4 Columns
# ---------------------------------------------------------------------------

def build_gladiator_chariot(name, cx, cy, z_base, yaw_deg, mats):
    """
    Chunky, aggressive Spiked Alien Gladiator Battle Chariot seated squarely inside
    its 1.0x1.0 arena pit tile (|dx|, |dy| <= 0.46, z = z_base .. z_base + 0.82)!
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    # Heavy iron war-deck chassis & forged axle
    objs.append(add_box(f"{name}_Chassis", wp(0.0, 0.0, 0.22), (0.48, 0.64, 0.12), rm, mats["iron_dark"], bevel=0.008))
    objs.append(add_cyl(f"{name}_Axle", wp(0.0, -0.02, 0.25), 0.048, 0.048, 0.78, rm @ rot_deg(0, 90, 0), mats["iron_steel"], segs=8))

    # Twin Massive Spoked Gladiator War Wheels + Scythed Steel Hub-Blades
    wheel_r = 0.255
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        wx = sx * 0.32
        objs.append(add_torus_ring(
            f"{name}_WheelRim_{stag}", wp(wx, -0.02, wheel_r),
            wheel_r - 0.032, 0.034, rm @ rot_deg(0, 90, 0),
            mats["iron_dark"], major_seg=12, minor_seg=6,
        ))
        objs.append(add_torus_ring(
            f"{name}_WheelBronze_{stag}", wp(wx, -0.02, wheel_r),
            wheel_r - 0.068, 0.018, rm @ rot_deg(0, 90, 0),
            mats["bronze_gold"], major_seg=10, minor_seg=5,
        ))
        objs.append(add_cyl(
            f"{name}_WheelHub_{stag}", wp(wx + sx * 0.04, -0.02, wheel_r),
            0.078, 0.046, 0.11, rm @ rot_deg(0, sx * 90, 0), mats["bronze_gold"], segs=8,
        ))
        for si in range(6):
            spoke_m = rm @ rot_deg(si * 60.0, 0, 0)
            objs.append(add_box(
                f"{name}_Spoke_{stag}_{si}", wp(wx, -0.02, wheel_r),
                (0.026, 0.030, (wheel_r - 0.038) * 2.0), spoke_m, mats["bronze_mid"],
            ))
        for bi in range(3):
            blade_m = rm @ rot_deg(bi * 120.0 + 20.0, 0, 0) @ rot_deg(0, sx * 76, 0)
            objs.append(add_prism_shard(
                f"{name}_ScytheBlade_{stag}_{bi}", wp(wx + sx * 0.06, -0.02, wheel_r),
                0.032, 0.145, blade_m, mats["iron_steel"], sides=4, tip_ratio=0.55,
            ))

    # Sculpted Curved Burnished Bronze Armored Prow Cowl + Glowing Teal Shock-Core
    prow_pts = [
        (-0.26, 0.14), (-0.20, 0.34), (0.0, 0.41), (0.20, 0.34), (0.26, 0.14),
        (0.18, 0.12), (0.13, 0.26), (0.0, 0.31), (-0.13, 0.26), (-0.18, 0.12),
    ]
    objs.append(add_extruded_poly(
        f"{name}_ProwArmor", prow_pts, 0.24, 0.66,
        mats["bronze_mid"], rot_mat3=rm, offset=orig, bevel=0.008,
    ))
    objs.append(add_box(f"{name}_ProwShield", wp(0.0, 0.37, 0.56), (0.30, 0.095, 0.20), rm @ rot_deg(-16, 0, 0), mats["bronze_gold"], bevel=0.008))
    objs.append(add_box(f"{name}_ProwCore", wp(0.0, 0.422, 0.49), (0.095, 0.035, 0.11), rm @ rot_deg(-16, 0, 0), mats["teal_glow"]))

    # Tall Armored Side Shields with Burnished Bronze Trim & 3 Gleaming Steel War-Fins per Side!
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_SideWall_{stag}", wp(sx * 0.235, -0.05, 0.47), (0.062, 0.52, 0.42), rm @ rot_deg(0, sx * 11, 0), mats["iron_dark"], bevel=0.006))
        objs.append(add_box(f"{name}_SidePlate_{stag}", wp(sx * 0.262, -0.05, 0.49), (0.032, 0.44, 0.24), rm @ rot_deg(0, sx * 11, 0), mats["bronze_gold"], bevel=0.004))
        for k, (sy, sh, tilt) in enumerate([(0.18, 0.26, -18), (-0.02, 0.30, 0), (-0.22, 0.23, 20)]):
            objs.append(add_prism_shard(
                f"{name}_CrestSpike_{stag}_{k}", wp(sx * 0.258, sy, 0.61),
                0.034, sh, rm @ rot_deg(tilt, sx * 22, 0), mats["iron_steel"], sides=4, tip_ratio=0.58,
            ))

    # 5 Gleaming Forward Alien Ramming Prow Tusks
    for i, (px, pz, yaw_sp, pitch_sp, slen) in enumerate([
        (0.0, 0.30, 0.0, -76.0, 0.25),
        (-0.14, 0.32, 18.0, -72.0, 0.23),
        (0.14, 0.32, -18.0, -72.0, 0.23),
        (-0.21, 0.49, 26.0, -56.0, 0.21),
        (0.21, 0.49, -26.0, -56.0, 0.21),
    ]):
        objs.append(add_prism_shard(
            f"{name}_RamSpike_{i}", wp(px, 0.34, pz),
            0.030, slen, rm @ rot_deg(pitch_sp, 0, yaw_sp), mats["iron_steel"], sides=4, tip_ratio=0.60,
        ))

    # Twin Bronze Hitch-Shafts, Rear Cockpit Rail & Spiked Gladiator Trophy Crest
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_Shaft_{stag}", wp(sx * 0.16, 0.38, 0.14), (0.036, 0.30, 0.036), rm @ rot_deg(26, 0, sx * 6), mats["bronze_dark"]))
    objs.append(add_box(f"{name}_RearStep", wp(0.0, -0.34, 0.18), (0.42, 0.09, 0.055), rm, mats["bronze_mid"]))
    objs.append(add_cyl(f"{name}_RearBannerPole", wp(0.0, -0.30, 0.50), 0.018, 0.015, 0.62, rm @ rot_deg(12, 0, 0), mats["bronze_gold"], segs=6))
    objs.append(add_box(f"{name}_RearBannerCrest", wp(0.0, -0.35, 0.72), (0.20, 0.022, 0.14), rm @ rot_deg(12, 0, 0), mats["patina_bronze"]))
    objs.append(add_prism_shard(f"{name}_RearBannerTip", wp(0.0, -0.36, 0.78), 0.026, 0.10, rm @ rot_deg(12, 0, 0), mats["iron_steel"], sides=4, tip_ratio=0.6))

    return objs


def build_fluted_sandstone_column(name, cx, cy, z_base, mats, battle_scar=False):
    objs = []
    objs.append(add_box(f"{name}_BaseLow", Vector((cx, cy, z_base + 0.060)), (0.74, 0.74, 0.12), None, mats["sandstone_dark"], bevel=0.012))
    objs.append(add_box(f"{name}_BaseMid", Vector((cx, cy, z_base + 0.145)), (0.60, 0.60, 0.080), None, mats["sandstone"], bevel=0.010))
    objs.append(add_cyl(f"{name}_BronzeBase", Vector((cx, cy, z_base + 0.205)), 0.285, 0.255, 0.068, None, mats["bronze_mid"], segs=12, bevel=0.005))

    bm = bmesh.new()
    n_flutes = 10
    pts_per_ring = n_flutes * 2
    z_rings = [
        (z_base + 0.23, 0.246, 0.216),
        (z_base + 0.56, 0.236, 0.206),
        (z_base + 0.62, 0.216, 0.194),
        (z_base + 0.72, 0.216, 0.194),
        (z_base + 0.78, 0.228, 0.200),
        (z_base + 1.15, 0.216, 0.188),
    ]
    vrings = []
    for rz, r_hi, r_lo in z_rings:
        ring = []
        for k in range(pts_per_ring):
            a = 2.0 * math.pi * k / pts_per_ring
            rad = r_hi if k % 2 == 0 else r_lo
            if battle_scar and rz > z_base + 1.04 and 2 <= k <= 5:
                rad *= 0.87
            ring.append(bm.verts.new(Vector((cx + math.cos(a) * rad, cy + math.sin(a) * rad, rz))))
        vrings.append(ring)

    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for k in range(pts_per_ring):
            nk = (k + 1) % pts_per_ring
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(vrings[0])))
    bm.faces.new(vrings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_sh = bpy.data.meshes.new(f"{name}_FlutedShaft")
    bm.to_mesh(m_sh)
    bm.free()
    o_sh = bpy.data.objects.new(f"{name}_FlutedShaft", m_sh)
    link_obj(o_sh)
    o_sh.data.materials.append(mats["sandstone_lit"])
    objs.append(o_sh)

    # Refined Antique-Bronze Mid-Collar with Recessed Vertical Turquoise Rune Slits
    objs.append(add_cyl(f"{name}_MidDrum", Vector((cx, cy, z_base + 0.670)), 0.234, 0.234, 0.115, None, mats["bronze_dark"], segs=12))
    objs.append(add_cyl(f"{name}_MidCollarBot", Vector((cx, cy, z_base + 0.610)), 0.256, 0.256, 0.032, None, mats["bronze_gold"], segs=12))
    objs.append(add_cyl(f"{name}_MidCollarTop", Vector((cx, cy, z_base + 0.730)), 0.256, 0.256, 0.032, None, mats["bronze_gold"], segs=12))
    for k in range(8):
        ang = k * 45.0
        a = math.radians(ang)
        mat_r = mats["teal_glow"] if k % 2 == 0 else mats["bronze_mid"]
        w_r = 0.034 if k % 2 == 0 else 0.056
        objs.append(add_box(
            f"{name}_MidDetail_{k}",
            Vector((cx + math.cos(a) * 0.236, cy + math.sin(a) * 0.236, z_base + 0.670)),
            (0.028, w_r, 0.088), rot_deg(0, 0, ang), mat_r,
        ))

    # Sculpted Classical-Sakaar Flared Capital & Stepped Abacus Crown (z_top = z_base + 1.35)
    objs.append(add_cyl(f"{name}_CapNeck", Vector((cx, cy, z_base + 1.185)), 0.220, 0.295, 0.092, None, mats["bronze_mid"], segs=12, bevel=0.005))
    objs.append(add_box(f"{name}_CapAbacus", Vector((cx, cy, z_base + 1.275)), (0.64, 0.64, 0.095), None, mats["sandstone"], bevel=0.012))
    objs.append(add_box(f"{name}_CapCrown", Vector((cx, cy, z_base + 1.335)), (0.52, 0.52, 0.040), None, mats["bronze_gold"], bevel=0.006))

    return objs


# ---------------------------------------------------------------------------
# 5. Hindering Gladiator Cover (12 Tiles, z <= 0.34, Rim-Clustered!)
# ---------------------------------------------------------------------------

def build_hindering_gladiator_cover(name, gx, gy, z_base, mats):
    """
    Riveted iron-and-sandstone gladiator breastwork barricade with carved stone end-piers,
    diagonal bronze bracing, & crossed steel/bronze weapon rack (z <= 0.33, rim-clustered!).
    """
    objs = []
    bx, by = tile_xy(gx, gy, W, H)

    if (gx, gy) in ((6, 4), (7, 4)):
        edge_off, yaw, rack_side = Vector((0.0, +0.355, 0.0)), 0.0, (-1.0 if gx == 6 else 1.0)
    elif (gx, gy) in ((6, 9), (7, 9)):
        edge_off, yaw, rack_side = Vector((0.0, -0.355, 0.0)), 180.0, (-1.0 if gx == 6 else 1.0)
    elif (gx, gy) in ((4, 6), (4, 7)):
        edge_off, yaw, rack_side = Vector((-0.355, 0.0, 0.0)), 90.0, (-1.0 if gy == 6 else 1.0)
    elif (gx, gy) in ((9, 6), (9, 7)):
        edge_off, yaw, rack_side = Vector((+0.355, 0.0, 0.0)), -90.0, (-1.0 if gy == 6 else 1.0)
    elif (gx, gy) == (3, 2):
        edge_off, yaw, rack_side = Vector((-0.24, +0.26, 0.0)), 38.0, 1.0
    elif (gx, gy) == (10, 2):
        edge_off, yaw, rack_side = Vector((+0.24, +0.26, 0.0)), -38.0, -1.0
    elif (gx, gy) == (3, 11):
        edge_off, yaw, rack_side = Vector((-0.24, -0.26, 0.0)), 142.0, -1.0
    else:
        edge_off, yaw, rack_side = Vector((+0.24, -0.26, 0.0)), -142.0, 1.0

    rm = rot_deg(0, 0, yaw)
    orig = Vector((bx, by, z_base)) + edge_off

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    # Carved sandstone base plinth + twin flanking sandstone end-piers (matches concept barricades!)
    objs.append(add_box(f"{name}_StoneBase", wp(0.0, 0.0, 0.055), (0.82, 0.165, 0.11), rm, mats["sandstone_dark"], bevel=0.008))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_EndPier_{stag}", wp(sx * 0.355, 0.0, 0.165), (0.145, 0.185, 0.32), rm, mats["sandstone"], bevel=0.008))
        objs.append(add_box(f"{name}_EndCap_{stag}", wp(sx * 0.355, 0.0, 0.325), (0.160, 0.195, 0.032), rm, mats["bronze_gold"]))

    # Central riveted dark-iron armored shield breastwork + bronze cross-bracing!
    objs.append(add_box(f"{name}_IronWall", wp(0.0, 0.0, 0.195), (0.58, 0.105, 0.21), rm, mats["iron_dark"], bevel=0.006))
    objs.append(add_box(f"{name}_TopRail", wp(0.0, 0.0, 0.305), (0.60, 0.125, 0.036), rm, mats["bronze_gold"]))
    # Diagonal X bronze armor brace across the iron panel
    objs.append(add_box(f"{name}_BraceA", wp(0.0, 0.052, 0.195), (0.28, 0.022, 0.036), rm @ rot_deg(0, 28, 0), mats["bronze_mid"]))
    objs.append(add_box(f"{name}_BraceB", wp(0.0, 0.052, 0.195), (0.28, 0.022, 0.036), rm @ rot_deg(0, -28, 0), mats["bronze_mid"]))
    objs.append(add_box(f"{name}_CenterBoss", wp(0.0, 0.062, 0.195), (0.075, 0.026, 0.075), rm @ rot_deg(0, 45, 0), mats["bronze_gold"]))

    # Prominent Crossed Steel Gladiator Spears & Burnished Bronze Round Buckler Shield!
    wx = rack_side * 0.20
    objs.append(add_cyl(
        f"{name}_Buckler", wp(wx, 0.088, 0.180), 0.120, 0.102, 0.030,
        rm @ rot_deg(76, 0, rack_side * 14), mats["bronze_gold"], segs=10,
    ))
    objs.append(add_cyl(
        f"{name}_BucklerBoss", wp(wx, 0.104, 0.180), 0.042, 0.028, 0.024,
        rm @ rot_deg(76, 0, rack_side * 14), mats["iron_steel"], segs=8,
    ))
    for ang_s, tag_s in [(36.0, "A"), (-36.0, "B")]:
        objs.append(add_box(
            f"{name}_Spear_{tag_s}", wp(wx, 0.064, 0.190),
            (0.028, 0.020, 0.31), rm @ rot_deg(0, ang_s, 0), mats["iron_steel"],
        ))

    return objs


# ---------------------------------------------------------------------------
# 6. Perimeter Rim Spectacle: Bronze Champion Statues, Holo-Banners, Archways
# ---------------------------------------------------------------------------

def build_sakaar_champion_statue(name, cx, cy, z_base, yaw_deg, mats, pose_variant=0):
    """
    Monumental Sculpted Bronze Alien Champion Statue (height ~2.05m above rim plinth!)
    with burnished antique bronze + museum verdigris patina, sculpted back armor cloak,
    crested Sakaar horned helm, and upright broadsword / halberd!
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))
    sc = 1.12  # Monumental hero collector scale!

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx * sc, ly * sc, lz * sc))

    def sz(sx, sy, sz_):
        return (sx * sc, sy * sc, sz_ * sc)

    b_gold = mats["bronze_gold"]
    b_mid = mats["bronze_mid"]
    b_pat = mats["patina_bronze"]
    b_deep = mats["patina_deep"]
    glow = mats["teal_glow"]

    # Pedestal Plinth (fixed 0.56 footprint so strictly inside 7.04..7.62 gallery!)
    objs.append(add_box(f"{name}_PlinthBot", orig + rm @ Vector((0.0, 0.0, 0.09)), (0.58, 0.58, 0.18), rm, mats["sandstone_dark"], bevel=0.012))
    objs.append(add_box(f"{name}_PlinthMid", orig + rm @ Vector((0.0, 0.0, 0.23)), (0.50, 0.50, 0.12), rm, mats["sandstone"], bevel=0.010))
    objs.append(add_box(f"{name}_PlinthTrim", orig + rm @ Vector((0.0, 0.0, 0.315)), (0.53, 0.53, 0.055), rm, b_gold, bevel=0.006))
    objs.append(add_box(f"{name}_PlinthRune", orig + rm @ Vector((0.0, 0.262, 0.22)), (0.13, 0.028, 0.072), rm, glow))

    z0 = 0.34 / sc  # Start right on top of plinth

    # Boots, Greaves, Knees & Thighs
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        lx = sx * 0.105
        objs.append(add_box(f"{name}_Foot_{stag}", wp(lx, 0.035, z0 + 0.05), sz(0.115, 0.20, 0.095), rm @ rot_deg(0, 0, -sx * 8), b_mid, bevel=0.008))
        objs.append(add_cyl(f"{name}_Greave_{stag}", wp(lx, 0.0, z0 + 0.24), 0.068 * sc, 0.084 * sc, 0.34 * sc, rm @ rot_deg(4, sx * 3, 0), b_pat, segs=8))
        objs.append(add_box(f"{name}_Knee_{stag}", wp(lx, 0.058, z0 + 0.41), sz(0.098, 0.075, 0.10), rm @ rot_deg(-8, 0, 0), b_gold))
        objs.append(add_cyl(f"{name}_Thigh_{stag}", wp(lx * 0.94, -0.005, z0 + 0.56), 0.078 * sc, 0.095 * sc, 0.31 * sc, rm @ rot_deg(-3, -sx * 4, 0), b_deep, segs=8))

    # Belt & Armored Gladiator Tasset Kilt
    objs.append(add_box(f"{name}_Pelvis", wp(0.0, 0.0, z0 + 0.72), sz(0.28, 0.19, 0.13), rm, b_mid, bevel=0.010))
    for tx, ty, yaw_t, tag_t in [
        (-0.12, 0.08, 18, "FL"), (0.12, 0.08, -18, "FR"),
        (0.0, 0.10, 0, "FC"), (-0.14, -0.02, 82, "SL"), (0.14, -0.02, -82, "SR"),
    ]:
        objs.append(add_box(f"{name}_Tasset_{tag_t}", wp(tx, ty, z0 + 0.62), sz(0.105, 0.036, 0.20), rm @ rot_deg(-8, 0, yaw_t), b_pat))
    objs.append(add_box(f"{name}_BeltBuckle", wp(0.0, 0.114, z0 + 0.73), sz(0.098, 0.034, 0.088), rm, b_gold))

    # Sculpted Tapered Layered Bronze Gladiator Back-Mantle & Cloak (museum 360-degree sculpt!)
    objs.append(add_box(f"{name}_BackMantle", wp(0.0, -0.115, z0 + 1.02), sz(0.36, 0.065, 0.24), rm @ rot_deg(6, 0, 0), b_gold, bevel=0.010))
    objs.append(add_box(f"{name}_BackCloakMid", wp(0.0, -0.145, z0 + 0.70), sz(0.30, 0.048, 0.44), rm @ rot_deg(9, 0, 0), b_pat, bevel=0.008))
    objs.append(add_box(f"{name}_BackCloakHem", wp(0.0, -0.182, z0 + 0.38), sz(0.36, 0.042, 0.32), rm @ rot_deg(13, 0, 0), b_mid, bevel=0.008))
    objs.append(add_box(f"{name}_BackSpine", wp(0.0, -0.168, z0 + 0.74), sz(0.075, 0.032, 0.66), rm @ rot_deg(9, 0, 0), b_gold))

    # Heroic V-Tapered Cuirass
    objs.append(add_cyl(f"{name}_Abdomen", wp(0.0, 0.0, z0 + 0.85), 0.125 * sc, 0.160 * sc, 0.22 * sc, rm, b_deep, segs=8))
    objs.append(add_box(f"{name}_Cuirass", wp(0.0, 0.015, z0 + 1.03), sz(0.38, 0.22, 0.26), rm @ rot_deg(-5, 0, 0), b_pat, bevel=0.016))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_Pec_{stag}", wp(sx * 0.095, 0.110, z0 + 1.06), sz(0.150, 0.058, 0.130), rm @ rot_deg(-8, sx * 6, -sx * 10), b_gold, bevel=0.008))
    objs.append(add_box(f"{name}_ChestGem", wp(0.0, 0.135, z0 + 1.06), sz(0.050, 0.024, 0.070), rm, glow))

    # Massive Layered Alien Gladiator Pauldrons
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        sa = 1.14 if sx < 0 else 1.0
        objs.append(add_sphere_ornament(
            f"{name}_PauldronBase_{stag}", wp(sx * 0.25, 0.0, z0 + 1.10),
            (0.12 * sa * sc, 0.13 * sa * sc, 0.11 * sa * sc), rm @ rot_deg(0, sx * 18, 0),
            b_gold, u_segs=8, v_segs=6, smooth=False,
        ))
        objs.append(add_box(f"{name}_PauldronFin_{stag}", wp(sx * 0.27, 0.0, z0 + 1.19), sz(0.125 * sa, 0.048, 0.10), rm @ rot_deg(0, sx * 32, 0), b_mid))

    # Arms & Heroic Weapons
    if pose_variant == 0:
        for sx, stag in [(-1.0, "L"), (1.0, "R")]:
            objs.append(add_cyl(f"{name}_UArm_{stag}", wp(sx * 0.25, 0.035, z0 + 0.94), 0.058 * sc, 0.070 * sc, 0.24 * sc, rm @ rot_deg(-14, -sx * 12, 0), b_deep, segs=7))
            objs.append(add_cyl(f"{name}_FArm_{stag}", wp(sx * 0.135, 0.148, z0 + 0.83), 0.054 * sc, 0.064 * sc, 0.24 * sc, rm @ rot_deg(-54, sx * 52, 0), b_gold, segs=7))
        objs.append(add_box(f"{name}_SwordBlade", wp(0.0, 0.20, z0 + 0.39), sz(0.095, 0.028, 0.74), rm, mats["iron_steel"]))
        objs.append(add_box(f"{name}_SwordGuard", wp(0.0, 0.20, z0 + 0.76), sz(0.30, 0.058, 0.050), rm, b_gold))
        objs.append(add_cyl(f"{name}_SwordHilt", wp(0.0, 0.20, z0 + 0.87), 0.030 * sc, 0.030 * sc, 0.20 * sc, rm, b_mid, segs=7))
        objs.append(add_sphere_ornament(f"{name}_SwordPommel", wp(0.0, 0.20, z0 + 0.98), 0.046 * sc, rm, b_gold, u_segs=6, v_segs=5, smooth=False))
    else:
        objs.append(add_cyl(f"{name}_UArm_L", wp(-0.255, 0.02, z0 + 0.94), 0.058 * sc, 0.070 * sc, 0.25 * sc, rm @ rot_deg(-8, 12, 0), b_deep, segs=7))
        objs.append(add_cyl(f"{name}_FArm_L", wp(-0.245, 0.10, z0 + 0.78), 0.055 * sc, 0.065 * sc, 0.23 * sc, rm @ rot_deg(-42, 8, 0), b_gold, segs=7))
        objs.append(add_cyl(f"{name}_ArmShield", wp(-0.29, 0.155, z0 + 0.77), 0.185 * sc, 0.160 * sc, 0.040 * sc, rm @ rot_deg(82, 0, 26), b_pat, segs=8))
        objs.append(add_cyl(f"{name}_UArm_R", wp(0.255, 0.04, z0 + 0.96), 0.058 * sc, 0.070 * sc, 0.24 * sc, rm @ rot_deg(-22, -16, 0), b_deep, segs=7))
        objs.append(add_cyl(f"{name}_FArm_R", wp(0.265, 0.16, z0 + 0.90), 0.055 * sc, 0.065 * sc, 0.23 * sc, rm @ rot_deg(-78, -6, 0), b_gold, segs=7))
        objs.append(add_cyl(f"{name}_SpearShaft", wp(0.265, 0.23, z0 + 0.72), 0.024 * sc, 0.024 * sc, 1.44 * sc, rm, b_mid, segs=6))
        objs.append(add_prism_shard(f"{name}_SpearTip", wp(0.265, 0.23, z0 + 1.42), 0.062 * sc, 0.30 * sc, rm, mats["iron_steel"], sides=4, tip_ratio=0.68))

    # Crested Alien Gladiator Helmet
    objs.append(add_cyl(f"{name}_Neck", wp(0.0, 0.0, z0 + 1.19), 0.074 * sc, 0.070 * sc, 0.10 * sc, rm, b_deep, segs=7))
    objs.append(add_sphere_ornament(f"{name}_HelmDome", wp(0.0, 0.01, z0 + 1.31), (0.102 * sc, 0.118 * sc, 0.125 * sc), rm, b_gold, u_segs=8, v_segs=6, smooth=False))
    objs.append(add_box(f"{name}_HelmJaw", wp(0.0, 0.080, z0 + 1.265), sz(0.130, 0.078, 0.085), rm, b_pat))
    objs.append(add_box(f"{name}_HelmVisor", wp(0.0, 0.115, z0 + 1.32), sz(0.110, 0.024, 0.026), rm, glow))
    objs.append(add_box(f"{name}_HelmCrest", wp(0.0, -0.015, z0 + 1.45), sz(0.034, 0.21, 0.155), rm @ rot_deg(-16, 0, 0), b_mid))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_prism_shard(
            f"{name}_HelmHorn_{stag}", wp(sx * 0.078, 0.01, z0 + 1.38),
            0.030 * sc, 0.175 * sc, rm @ rot_deg(-14, sx * 24, 0), b_gold, sides=4, tip_ratio=0.58,
        ))

    return objs


def build_holo_banner(name, cx, cy, z_base, yaw_deg, mats):
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    objs.append(add_cyl(f"{name}_PedBase", wp(0.0, 0.0, 0.065), 0.255, 0.225, 0.13, rm, mats["bronze_dark"], segs=10, bevel=0.006))
    objs.append(add_cyl(f"{name}_PedCollar", wp(0.0, 0.0, 0.155), 0.205, 0.180, 0.065, rm, mats["bronze_gold"], segs=10))
    for k in range(4):
        a = math.radians(k * 90.0 + 45.0)
        objs.append(add_box(
            f"{name}_Claw_{k}",
            wp(math.cos(a) * 0.20, math.sin(a) * 0.20, 0.175),
            (0.052, 0.044, 0.12), rm @ rot_deg(0, 0, k * 90.0 + 45.0), mats["bronze_mid"],
        ))
    objs.append(add_cyl(f"{name}_EmitterCore", wp(0.0, 0.0, 0.195), 0.150, 0.120, 0.050, rm, mats["teal_bright"], segs=10))
    objs.append(add_cyl(f"{name}_BeamCone", wp(0.0, 0.0, 0.285), 0.115, 0.195, 0.15, rm, mats["holo_banner"], segs=10))

    pennant_2d = [
        (-0.225, 1.38), (0.225, 1.38),
        (0.225, 0.50), (0.0, 0.34), (-0.225, 0.50),
    ]
    objs.append(add_extruded_poly(
        f"{name}_HoloSheet", pennant_2d, -0.011, +0.011,
        mats["holo_banner"], rot_mat3=rm @ rot_deg(90, 0, 0), offset=orig, bevel=0.0,
    ))

    # Embossed Golden-Amber Sakaar Arena Champion Crest on BOTH faces (zero Z-fighting!)
    for sy_s, stag in [(+0.018, "F"), (-0.018, "B")]:
        objs.append(add_box(f"{name}_SigilDiamond_{stag}", wp(0.0, sy_s, 0.92), (0.175, 0.008, 0.175), rm @ rot_deg(0, 45, 0), mats["holo_sigil"]))
        objs.append(add_box(f"{name}_SigilBar_{stag}", wp(0.0, sy_s, 0.92), (0.044, 0.008, 0.44), rm, mats["holo_sigil"]))
        objs.append(add_box(f"{name}_SigilTop_{stag}", wp(0.0, sy_s, 1.24), (0.32, 0.008, 0.032), rm, mats["holo_sigil"]))
        objs.append(add_box(f"{name}_SigilBot_{stag}", wp(0.0, sy_s, 0.60), (0.26, 0.008, 0.032), rm, mats["holo_sigil"]))

    objs.append(add_cyl(f"{name}_Crossbar", wp(0.0, 0.0, 1.40), 0.026, 0.026, 0.56, rm @ rot_deg(0, 90, 0), mats["bronze_gold"], segs=8))
    objs.append(add_box(f"{name}_CrestCap", wp(0.0, 0.0, 1.445), (0.14, 0.055, 0.075), rm, mats["bronze_mid"]))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_sphere_ornament(f"{name}_Finial_{stag}", wp(sx * 0.295, 0.0, 1.40), 0.042, rm, mats["teal_bright"], u_segs=6, v_segs=5, smooth=True))

    return objs


def build_triumphal_archway(name, cx, cy, z_base, yaw_deg, mats, arch_h=1.26):
    """
    True Carved Sandstone Voussoir Triumphal Colosseum Archway with 9 chiseled arch
    stones, stepped bronze architrave, arched shadowed tunnel backing + iron portcullis
    bars, and glowing turquoise diamond keystone!
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    pier_h = arch_h * 0.60
    span_r = 0.46
    pier_x = span_r + 0.17

    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        px = sx * pier_x
        objs.append(add_box(f"{name}_PierShoe_{stag}", wp(px, 0.0, 0.06), (0.38, 0.42, 0.12), rm, mats["bronze_dark"], bevel=0.006))
        objs.append(add_box(f"{name}_PierShaft_{stag}", wp(px, 0.0, 0.12 + pier_h * 0.5), (0.32, 0.34, pier_h), rm, mats["sandstone"], bevel=0.010))
        objs.append(add_box(f"{name}_PierCap_{stag}", wp(px, 0.0, 0.12 + pier_h + 0.045), (0.40, 0.40, 0.09), rm, mats["bronze_gold"], bevel=0.006))
        objs.append(add_box(f"{name}_PierRune_{stag}", wp(px, 0.175, 0.12 + pier_h * 0.5), (0.040, 0.020, pier_h * 0.60), rm, mats["teal_glow"]))

    arch_cz = 0.12 + pier_h
    # 9 Chiseled Faceted Sandstone Voussoir Blocks + Outer Bronze Architrave Wedges!
    n_vous = 9
    r_mid = span_r + 0.145
    r_out = span_r + 0.255
    for i in range(n_vous):
        ang_deg = 12.0 + i * (156.0 / (n_vous - 1))
        a = math.radians(ang_deg)
        vx, vz = math.cos(a) * r_mid, arch_cz + math.sin(a) * r_mid
        tilt = rot_deg(0, 90.0 - ang_deg, 0)
        is_key = (i == n_vous // 2)
        objs.append(add_box(
            f"{name}_Voussoir_{i}", wp(vx, 0.0, vz),
            (0.18 if not is_key else 0.24, 0.34 if not is_key else 0.38, 0.24 if not is_key else 0.29),
            rm @ tilt, mats["sandstone_lit"] if i % 2 == 0 else mats["sandstone"], bevel=0.007,
        ))
        bx_o, bz_o = math.cos(a) * r_out, arch_cz + math.sin(a) * r_out
        objs.append(add_box(
            f"{name}_ArchTrim_{i}", wp(bx_o, 0.0, bz_o),
            (0.20, 0.38, 0.075),
            rm @ tilt, mats["bronze_gold"],
        ))

    # Glowing Turquoise Diamond Keystone Emblem on BOTH faces of the arch crown!
    crown_z = arch_cz + r_mid + 0.03
    for sy_k, ktag in [(+0.195, "F"), (-0.195, "B")]:
        objs.append(add_box(
            f"{name}_KeystoneGem_{ktag}", wp(0.0, sy_k, crown_z),
            (0.14, 0.038, 0.14), rm @ rot_deg(0, 45, 0), mats["teal_bright"],
        ))

    # Curved Arched Shadow Portal Backing strictly on OUTER side (local y = -0.14 .. -0.07!)
    # Note: rot_deg(+90, 0, 0) maps local +Z -> -Y, so z_extrude in (+0.07, +0.14) sits cleanly behind bars!
    arch_portal_2d = [(-span_r, 0.0), (span_r, 0.0)]
    for k in range(9):
        a = math.radians(k * 22.5)
        arch_portal_2d.append((math.cos(a) * span_r, arch_cz + math.sin(a) * span_r))
    objs.append(add_extruded_poly(
        f"{name}_TunnelBack", arch_portal_2d, +0.07, +0.14,
        mats["portal_shadow"], rot_mat3=rm @ rot_deg(90, 0, 0), offset=orig, bevel=0.0,
    ))
    # Ornate rear bronze portal plate on outer back so archways look carved from outside too!
    objs.append(add_box(f"{name}_OuterCross", wp(0.0, -0.145, arch_cz * 0.55), (span_r * 1.85, 0.024, 0.065), rm, mats["bronze_dark"]))
    objs.append(add_box(f"{name}_OuterCrest", wp(0.0, -0.148, arch_cz * 0.55), (0.14, 0.028, 0.14), rm @ rot_deg(0, 45, 0), mats["bronze_gold"]))
    # Dark Iron Colosseum Portcullis Bars centered cleanly IN FRONT OF tunnel shadow (visible from inside arena!)
    for bx_bar in (-0.28, -0.14, 0.0, 0.14, 0.28):
        top_z = arch_cz + math.sqrt(max(0.01, span_r * span_r - bx_bar * bx_bar)) - 0.04
        objs.append(add_box(
            f"{name}_PortBar_{bx_bar:+.2f}", wp(bx_bar, 0.03, top_z * 0.5),
            (0.028, 0.028, top_z), rm, mats["iron_dark"],
        ))
    objs.append(add_box(f"{name}_PortCross", wp(0.0, 0.03, arch_cz * 0.52), (span_r * 1.92, 0.032, 0.040), rm, mats["bronze_mid"]))

    return objs


# ---------------------------------------------------------------------------
# 7. Museum-Grade Perimeter Colosseum Frame, Rim Gallery & Etched Circuits
# ---------------------------------------------------------------------------

def build_perimeter_colosseum_frame_and_rim(mats):
    objs = []
    # Tighter collector-grade proportions: playable [-7, +7], gallery [7.02..7.62], bronze frame [7.62..8.04]
    W_OUT, H_OUT, RIM_W = 15.24, 15.24, 0.42
    FRAME_TOP_Z = 0.16

    objs.extend(build_diorama_metallic_frame(
        "Frame_SakaarBronze",
        W_OUT, H_OUT,
        frame_mat=mats["bronze_dark"],
        glow_mat=mats["teal_glow"],
        accent_mat=mats["bronze_gold"],
        z_bot=SLAB_BOT_Z,
        z_top=FRAME_TOP_Z,
        rim_w=RIM_W,
        led_z=-0.10,
        led_h=0.042,
    ))

    hw_out, hh_out = W_OUT * 0.5, H_OUT * 0.5
    rail_mid = hw_out + RIM_W * 0.5  # 7.83

    # Ornate Raised Antique-Bronze Moldings + Delicate Segmented Sakaar Turquoise Circuit Tracks!
    for side_s, tag in [(1.0, "N"), (-1.0, "S")]:
        # Outer & inner raised antique bronze molding lips framing the recessed turquoise track
        for off_y, ltag in [(-0.14, "In"), (+0.14, "Out")]:
            objs.append(add_box(
                f"Frame_Molding_{tag}_{ltag}",
                Vector((0.0, side_s * (rail_mid + off_y), FRAME_TOP_Z + 0.012)),
                (W_OUT - 0.16, 0.055, 0.024), None, mats["bronze_gold"],
            ))
        # Segmented ancient-alien Sakaar circuit bars (matching concept art's etched bronze rim!)
        for seg_x in (-6.1, -4.1, -2.0, 0.0, 2.0, 4.1, 6.1):
            objs.append(add_box(
                f"Frame_Circuit_{tag}_{seg_x:+.1f}",
                Vector((seg_x, side_s * rail_mid, FRAME_TOP_Z + 0.008)),
                (1.38, 0.032, 0.012), None, mats["teal_glow"],
            ))
        for nx in (-5.1, -3.05, -1.0, 1.0, 3.05, 5.1):
            objs.append(add_box(f"Frame_Node_{tag}_{nx:+.2f}", Vector((nx, side_s * rail_mid, FRAME_TOP_Z + 0.012)), (0.20, 0.14, 0.018), rot_deg(0, 0, 45), mats["bronze_gold"]))
            objs.append(add_box(f"Frame_NodeGlow_{tag}_{nx:+.2f}", Vector((nx, side_s * rail_mid, FRAME_TOP_Z + 0.018)), (0.085, 0.085, 0.012), rot_deg(0, 0, 45), mats["teal_bright"]))

    for side_s, tag in [(1.0, "E"), (-1.0, "W")]:
        for off_x, ltag in [(-0.14, "In"), (+0.14, "Out")]:
            objs.append(add_box(
                f"Frame_Molding_{tag}_{ltag}",
                Vector((side_s * (rail_mid + off_x), 0.0, FRAME_TOP_Z + 0.012)),
                (0.055, H_OUT - 0.16, 0.024), None, mats["bronze_gold"],
            ))
        for seg_y in (-6.1, -4.1, -2.0, 0.0, 2.0, 4.1, 6.1):
            objs.append(add_box(
                f"Frame_Circuit_{tag}_{seg_y:+.1f}",
                Vector((side_s * rail_mid, seg_y, FRAME_TOP_Z + 0.008)),
                (0.032, 1.38, 0.012), None, mats["teal_glow"],
            ))
        for ny in (-5.1, -3.05, -1.0, 1.0, 3.05, 5.1):
            objs.append(add_box(f"Frame_Node_{tag}_{ny:+.2f}", Vector((side_s * rail_mid, ny, FRAME_TOP_Z + 0.012)), (0.14, 0.20, 0.018), rot_deg(0, 0, 45), mats["bronze_gold"]))
            objs.append(add_box(f"Frame_NodeGlow_{tag}_{ny:+.2f}", Vector((side_s * rail_mid, ny, FRAME_TOP_Z + 0.018)), (0.085, 0.085, 0.012), rot_deg(0, 0, 45), mats["teal_bright"]))

    # 4 Iconic Armored Corner Bronze Bolster Caps + Glowing Turquoise Diamond Jewels!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx_c = sx * (hw_out + RIM_W * 0.52)
            cy_c = sy * (hh_out + RIM_W * 0.52)
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            objs.append(add_box(f"Frame_CornerCrown_{ctag}", Vector((cx_c, cy_c, FRAME_TOP_Z + 0.045)), (0.54, 0.54, 0.068), rot_deg(0, 0, 45), mats["bronze_gold"], bevel=0.010))
            objs.append(add_box(f"Frame_CornerGem_{ctag}", Vector((cx_c, cy_c, FRAME_TOP_Z + 0.086)), (0.24, 0.24, 0.046), rot_deg(0, 0, 45), mats["teal_bright"], bevel=0.006))

    # Sculpted Sandstone Perimeter Colosseum Rim Gallery (7.02 .. 7.62 strictly outside 14x14!)
    gal_mid, gal_w = 7.32, 0.60
    gal_top_ns, gal_top_ew = 0.22, 0.26

    for sy, tag in [(1.0, "N"), (-1.0, "S")]:
        objs.append(add_box(f"Rim_Gallery_{tag}", Vector((0.0, sy * gal_mid, (gal_top_ns + SLAB_BOT_Z) * 0.5)), (W_OUT, gal_w, gal_top_ns - SLAB_BOT_Z), None, mats["sandstone"], bevel=0.014))
        objs.append(add_box(f"Rim_Coping_{tag}", Vector((0.0, sy * 7.055, gal_top_ns + 0.014)), (14.10, 0.085, 0.042), None, mats["bronze_mid"]))
        for bx_m in (-4.25, -1.65, 1.65, 4.25):
            objs.append(add_box(f"Rim_Parapet_{tag}_{bx_m:+.2f}", Vector((bx_m, sy * 7.46, gal_top_ns + 0.14)), (0.88, 0.24, 0.28), None, mats["sandstone_dark"], bevel=0.008))

    for sx, tag in [(1.0, "E"), (-1.0, "W")]:
        objs.append(add_box(f"Rim_Gallery_{tag}", Vector((sx * gal_mid, 0.0, (gal_top_ew + SLAB_BOT_Z) * 0.5)), (gal_w, H_OUT - gal_w * 2.0 + 0.06, gal_top_ew - SLAB_BOT_Z), None, mats["sandstone"], bevel=0.014))
        objs.append(add_box(f"Rim_Coping_{tag}", Vector((sx * 7.055, 0.0, gal_top_ew + 0.014)), (0.085, 14.06, 0.042), None, mats["bronze_mid"]))
        objs.append(add_box(f"Rim_RoyalWall_{tag}", Vector((sx * gal_mid, 0.0, gal_top_ew + 0.24)), (gal_w - 0.04, 7.50, 0.48), None, mats["sandstone_lit"], bevel=0.014))
        objs.append(add_box(f"Rim_RoyalCornice_{tag}", Vector((sx * gal_mid, 0.0, gal_top_ew + 0.495)), (gal_w + 0.02, 7.58, 0.055), None, mats["bronze_gold"]))
        for by_m in (-6.05, -4.15, 4.15, 6.05):
            objs.append(add_box(f"Rim_Parapet_{tag}_{by_m:+.2f}", Vector((sx * 7.46, by_m, gal_top_ew + 0.16)), (0.24, 0.78, 0.32), None, mats["sandstone_dark"], bevel=0.008))

    # 4 Sleek Low Carved Bronze Corner Braziers at the inner-gallery corners (+-7.32, +-7.32)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            cx_b, cy_b = sx * 7.32, sy * 7.32
            objs.append(add_box(f"Rim_CornerPlinth_{ctag}", Vector((cx_b, cy_b, gal_top_ns + 0.12)), (0.52, 0.52, 0.24), None, mats["sandstone_dark"], bevel=0.010))
            objs.append(add_cyl(f"Rim_CornerBrazier_{ctag}", Vector((cx_b, cy_b, gal_top_ns + 0.30)), 0.19, 0.23, 0.14, None, mats["bronze_gold"], segs=8))
            objs.append(add_prism_shard(f"Rim_CornerCrystal_{ctag}", Vector((cx_b, cy_b, gal_top_ns + 0.34)), 0.10, 0.30, None, mats["teal_bright"], sides=6, tip_ratio=0.45))

    ew_royal_top = gal_top_ew + 0.52
    statue_specs = [
        ("Statue_NW_N", -5.45, +7.32, gal_top_ns, 180.0, 0),
        ("Statue_NE_N", +5.45, +7.32, gal_top_ns, 180.0, 1),
        ("Statue_SW_S", -5.45, -7.32, gal_top_ns, 0.0, 1),
        ("Statue_SE_S", +5.45, -7.32, gal_top_ns, 0.0, 0),
        ("Statue_W_N", -7.32, +5.10, gal_top_ew, -90.0, 1),
        ("Statue_W_S", -7.32, -5.10, gal_top_ew, -90.0, 0),
        ("Statue_E_N", +7.32, +5.10, gal_top_ew, +90.0, 0),
        ("Statue_E_S", +7.32, -5.10, gal_top_ew, +90.0, 1),
    ]
    for sname, sx_p, sy_p, sz_p, syaw, svar in statue_specs:
        objs.extend(build_sakaar_champion_statue(sname, sx_p, sy_p, sz_p, syaw, mats, pose_variant=svar))

    banner_specs = [
        ("Banner_N_W", -2.95, +7.32, gal_top_ns, 180.0),
        ("Banner_N_E", +2.95, +7.32, gal_top_ns, 180.0),
        ("Banner_S_W", -2.95, -7.32, gal_top_ns, 0.0),
        ("Banner_S_E", +2.95, -7.32, gal_top_ns, 0.0),
        ("Banner_W_N", -7.32, +2.65, ew_royal_top, -90.0),
        ("Banner_W_S", -7.32, -2.65, ew_royal_top, -90.0),
        ("Banner_E_N", +7.32, +2.65, ew_royal_top, +90.0),
        ("Banner_E_S", +7.32, -2.65, ew_royal_top, +90.0),
    ]
    for bname, bx_p, by_p, bz_p, byaw in banner_specs:
        objs.extend(build_holo_banner(bname, bx_p, by_p, bz_p, byaw, mats))

    arch_specs = [
        ("Arch_North", 0.0, +7.34, gal_top_ns, 180.0, 1.24),
        ("Arch_South", 0.0, -7.34, gal_top_ns, 0.0, 1.24),
        ("Arch_West", -7.34, 0.0, ew_royal_top, -90.0, 1.32),
        ("Arch_East", +7.34, 0.0, ew_royal_top, +90.0, 1.32),
    ]
    for aname, ax_p, ay_p, az_p, ayaw, ah in arch_specs:
        objs.extend(build_triumphal_archway(aname, ax_p, ay_p, az_p, ayaw, mats, arch_h=ah))

    return objs


# ---------------------------------------------------------------------------
# Main Diorama Assembly, Vertex Budget Telemetry, Dual Export & 4-Panel Audit
# ---------------------------------------------------------------------------

def build_diorama_sakaar():
    _verify_grid_contract()
    clear_scene()
    mats = create_sakaar_materials()

    sections = {}
    z0 = elev_z(0)

    sections["board"] = build_sakaar_board_surface(mats)
    sections["pit_border"] = build_octagonal_pit_border(mats)
    sections["stairs_risers"] = build_colosseum_stairs_and_risers(mats)

    chariots = []
    for idx, (gx, gy) in enumerate(BLOCKING_CHARIOTS):
        bx, by = tile_xy(gx, gy, W, H)
        chariots.extend(build_gladiator_chariot(f"Chariot_{idx}", bx, by, z0, [34.0, -146.0][idx], mats))
    sections["chariots"] = chariots

    cols = []
    for idx, (gx, gy) in enumerate(BLOCKING_COLUMNS):
        bx, by = tile_xy(gx, gy, W, H)
        cols.extend(build_fluted_sandstone_column(f"Column_{idx}", bx, by, z0, mats, battle_scar=(idx in (1, 2))))
    sections["columns"] = cols

    hinds = []
    for idx, (gx, gy) in enumerate(HINDERING_TILES):
        hinds.extend(build_hindering_gladiator_cover(f"Hind_{idx}_{gx}_{gy}", gx, gy, z0, mats))
    sections["hindering"] = hinds

    sections["perimeter"] = build_perimeter_colosseum_frame_and_rim(mats)

    all_raw = []
    for sec_name, sec_objs in sections.items():
        nv = sum(len(o.data.vertices) for o in sec_objs if o and o.type == 'MESH')
        print(f"  [BUDGET] {sec_name:15s}: {nv:6d} verts ({len(sec_objs):4d} raw parts)")
        all_raw.extend(sec_objs)

    objs = batch_meshes_by_material(all_raw, keep_separate_prefixes=("Board_",))

    root_dir = os.path.dirname(BLENDER_DIR)
    models_dir = os.path.join(root_dir, "public", "models")
    mobile_dir = os.path.join(BLENDER_DIR, "mobile_meshes")
    audit_png = os.path.join(root_dir, "qa-artifacts", "diorama_audit", "sakaar_arena_audit.png")

    keep_exact = ("Board_", "Batch_")
    export_diorama_dual(
        "diorama_sakaar",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=keep_exact,
        mobile_max_verts=31500,
    )

    glb_path = os.path.join(models_dir, "diorama_sakaar.glb")
    render_diorama_audit_sheet(
        glb_path,
        audit_png,
        W,
        H,
        sample_markers=AUDIT_MARKERS,
        models_dir=models_dir,
    )


if __name__ == "__main__":
    build_diorama_sakaar()
