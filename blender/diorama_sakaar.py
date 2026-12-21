"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                Sakaar Grandmaster's Arena (14x14)

Museum-grade multi-tier alien colosseum tabletop diorama aligned 100.000% to the
14x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45) with full packed
high-resolution PBR texture maps (Albedo + Normal + Roughness + Emissive):
  - Elev 0 (z = -0.008): Central Octagonal Gladiator Sand Pit (32 tiles) with
    rippled desert sand & painted bronze/turquoise Sun-Crest Medallion + sculpted
    octagonal stone-and-bronze pit curb + travertine arena promenade.
  - Elev 1 (z = +0.442): 20 Stepped Stadium Mid-Tier terrace tiles (West & East wings)
    with chiseled PBR sandstone staircases, hammered bronze curbs & gladiator gates.
  - Elev 2 (z = +0.892): 8 Royal Grandmaster Viewing Balcony tiles with glowing
    etched turquoise diamond runes (via board emissive map) & stone stair approaches.
  - Blocking (6 tiles): 2 Spiked Alien Gladiator Battle Chariots at (5,6),(8,7) +
    4 Fluted Weathered Sandstone Arena Columns at (4,2),(9,2),(4,11),(9,11).
  - Hindering (12 tiles): Low rim-clustered riveted iron-and-stone gladiator
    barricades & crossed steel/bronze weapon racks (z <= 0.34, clear tile centers!).
  - Non-Playable Perimeter Rim (|bx|, |by| > 7.02): Heavy beveled hammered-bronze
    & travertine colosseum frame with segmented turquoise Sakaar circuit inlays,
    4 corner turquoise gems, 3 grand chiseled voussoir triumphal archways (N/W/E),
    open South Grand Ceremonial Entry Gate (twin sculpted pylons at bx=+/-1.05
    leaving bx in [-0.75,+0.75] wide open for clear South spawn camera sightline!),
    8 monumental hammered-bronze alien champion statues, and 8 glowing translucent
    teal holographic arena banners!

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
    apply_board_planar_uv,
    apply_box_uv,
    build_carved_board_surface,
    build_diorama_metallic_frame,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    make_diorama_mat,
    make_textured_pbr_mat,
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
    (6, 13, 0, "#3b82f6"),  # South deck (now clear sightline through open South entry gate!)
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
# Full High-Resolution PBR Material Suite (Packed Albedo/Normal/Rough/Emissive)
# ---------------------------------------------------------------------------

def create_sakaar_materials():
    tex_dir = os.path.join(BLENDER_DIR, "diorama_tex")
    p = lambda fn: os.path.join(tex_dir, fn)

    mat_board = make_textured_pbr_mat(
        "SakaarBoardPBR",
        albedo_path=p("sakaar_board_albedo.jpg"),
        normal_path=p("sakaar_board_normal.png"),
        rough_path=p("sakaar_board_rough.jpg"),
        emissive_path=p("sakaar_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.0,
        emission_strength=1.2,
        mobile_mat_type=5,
        mobile_hex="#c99c5e",
    )

    mat_stone_wall = make_textured_pbr_mat(
        "SakaarStoneWallPBR",
        albedo_path=p("sakaar_stone_albedo.jpg"),
        normal_path=p("sakaar_stone_normal.png"),
        rough_path=p("sakaar_stone_rough.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.05,
        mobile_mat_type=7,
        mobile_hex="#c6995b",
    )

    mat_bronze = make_textured_pbr_mat(
        "SakaarBronzePBR",
        albedo_path=p("sakaar_bronze_albedo.jpg"),
        normal_path=p("sakaar_bronze_normal.png"),
        rough_path=p("sakaar_bronze_rough.jpg"),
        metallic=0.72,
        roughness=0.38,
        normal_strength=0.80,
        mobile_mat_type=1,
        mobile_hex="#8b6d3c",
    )

    return {
        # High-resolution packed PBR textures
        "board": mat_board,
        "stone_wall": mat_stone_wall,
        "bronze": mat_bronze,

        # Supporting specialty materials (mortar, shadow void, bright accent metals, steel, teal glow, holo)
        "mortar": make_diorama_mat("SakaarMortar", "#4a321d", roughness=0.92, metallic=0.0),
        "portal_shadow": make_diorama_mat("SakaarPortalVoid", "#16120f", roughness=0.95, metallic=0.0),
        "bronze_gold": make_diorama_mat("SakaarBronzeGold", "#c49b56", roughness=0.30, metallic=0.84),
        "iron_dark": make_diorama_mat("SakaarIronDark", "#3f444c", roughness=0.44, metallic=0.74),
        "iron_steel": make_diorama_mat("SakaarIronSteel", "#98a2ae", roughness=0.30, metallic=0.85),

        # Sakaar Turquoise-Teal Rune Circuits & Translucent Holograms
        "teal_glow": make_diorama_mat(
            "SakaarTealGlow", "#2dd4bf", roughness=0.25, metallic=0.0,
            emission_hex="#14b8a6", emission_strength=2.2, mobile_mat_type=3,
        ),
        "teal_bright": make_diorama_mat(
            "SakaarTealBright", "#5eead4", roughness=0.20, metallic=0.0,
            emission_hex="#2dd4bf", emission_strength=3.1, mobile_mat_type=3,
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
# 1. Carved 14x14 Multi-Tier Colosseum Board Surface (Full PBR Planar + Wall UVs)
# ---------------------------------------------------------------------------

def build_sakaar_board_surface(mats):
    objs = []
    rng = random.Random(202603)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            bx, by = tile_xy(gx, gy, W, H)
            d_var = rng.uniform(-0.024, 0.024)
            w_var = rng.uniform(-0.014, 0.014)

            if (gx, gy) in LEVEL2_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(2),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#ebd099", d_var * 0.7, w_var),
                    "side_srgb": hex_vary("#a97d48", d_var * 0.5, 0.0),
                    "bevel_xy": 0.036,
                    "bevel_z": 0.024,
                    "shrink": 0.012,
                }
            elif (gx, gy) in LEVEL1_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#e1be85", d_var * 0.85, w_var),
                    "side_srgb": hex_vary("#9f7340", d_var * 0.55, 0.0),
                    "bevel_xy": 0.035,
                    "bevel_z": 0.023,
                    "shrink": 0.012,
                }
            elif (gx, gy) in SAND_PIT_TILES:
                dist = math.hypot(bx, by)
                rad_bright = max(-0.020, 0.046 - dist * 0.018)
                sand_hex = "#f5dba4" if dist < 1.9 else "#e9c887"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(sand_hex, d_var * 0.60 + rad_bright, w_var + 0.015),
                    "side_srgb": hex_vary("#b88b52", d_var * 0.45, 0.0),
                    "bevel_xy": 0.016,
                    "bevel_z": 0.009,
                    "shrink": 0.003,
                }
            elif (gx, gy) in PIT_CORNERS:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#e1bc83", d_var * 0.65, w_var),
                    "side_srgb": hex_vary("#a07442", d_var * 0.5, 0.0),
                    "bevel_xy": 0.030,
                    "bevel_z": 0.018,
                    "shrink": 0.010,
                }
            elif gy in (0, H - 1):
                checker = 0.014 if (gx + gy) % 2 == 0 else -0.014
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#d2a86e", d_var * 0.65 + checker, w_var),
                    "side_srgb": hex_vary("#916739", d_var * 0.5, 0.0),
                    "bevel_xy": 0.036,
                    "bevel_z": 0.024,
                    "shrink": 0.013,
                }
            else:
                checker = 0.013 if (gx + gy) % 2 == 0 else -0.013
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#deb87f", d_var * 0.85 + checker, w_var),
                    "side_srgb": hex_vary("#9a6f40", d_var * 0.5, 0.0),
                    "bevel_xy": 0.035,
                    "bevel_z": 0.023,
                    "shrink": 0.012,
                }

    # Slot 0 = mat_board (exact top-down planar board UVs); Slot 1 = mat_stone_wall (box UVs scale=1.6)!
    board_obj = build_carved_board_surface(
        "Board_SakaarGrid",
        W, H,
        tile_specs,
        mat=mats["board"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["stone_wall"],
        wall_uv_scale=1.6,
    )
    objs.append(board_obj)

    objs.append(add_box(
        "Board_MortarBacking",
        Vector((0.0, 0.0, -0.045)),
        (W + 0.02, H + 0.02, 0.042),
        None, mats["mortar"],
    ))

    # Subtle antique-bronze deployment threshold inlays right along y=0/1 & y=12/13 tile grooves
    for by_line, tag in [(5.998, "N"), (-5.998, "S")]:
        objs.append(add_box(
            f"PitTrim_Deploy_{tag}",
            Vector((0.0, by_line, -0.010)),
            (13.86, 0.048, 0.010),
            None, mats["bronze"],
        ))

    # Hammered antique-bronze cornice coping rails framing Level 1 & Level 2 outer edges
    # Recessed 16mm below walkable tile tops (z1/z2 - 0.016) & split around staircases/gates so zero Z-fighting!
    z1, z2 = elev_z(1), elev_z(2)
    for sx, stag in [(-1.0, "W"), (1.0, "E")]:
        objs.append(add_box(
            f"TierTrim_L2_Out_{stag}",
            Vector((sx * 5.998, 0.0, z2 - 0.034)),
            (0.044, 3.96, 0.036), None, mats["bronze"],
        ))
        for y0, y1, ytag in [(-2.98, -2.02, "S"), (-1.02, -0.68, "MS"), (0.68, 1.02, "MN"), (2.02, 2.98, "N")]:
            objs.append(add_box(
                f"TierTrim_L1_In_{stag}_{ytag}",
                Vector((sx * 4.006, 0.5 * (y0 + y1), z1 - 0.034)),
                (0.036, y1 - y0, 0.036), None, mats["bronze"],
            ))

    return objs


# ---------------------------------------------------------------------------
# 2. Octagonal Gladiator Sand Pit Sculpted Curb (Zero Z-Fighting Over Painted Medallion!)
# ---------------------------------------------------------------------------

def build_octagonal_pit_border(mats):
    """
    Sculpted stone-and-bronze octagonal curb framing the 32-tile sand pit perimeter.
    The interior sand floor & inlaid Sun-Crest Medallion are painted directly in
    sakaar_board_albedo.jpg + sakaar_board_emissive.jpg, so zero flat 3D decals
    are placed over the center sand!
    """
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
            # Ultra-low crisp inlaid bronze seam bead crossing corner tiles (4,4),(9,4),(4,9),(9,9):
            # sits cleanly at z_top = +0.004 (12mm above -0.008 -> zero Z-fighting, low for bases!)
            objs.append(add_box(
                f"PitRing_Bronze_{i}", Vector((mid.x, mid.y, -0.004)),
                (length + 0.02, 0.095, 0.016), rot_deg(0, 0, yaw), mats["bronze"],
            ))
        else:
            # Bold sculpted PBR sandstone & hammered bronze pit curb along straight tile seams!
            # Clear vertical tiers: Stone top=0.028, Bronze top=0.040 (+12mm), Rib top=0.053 (+13mm)
            objs.append(add_box(
                f"PitRing_Stone_{i}", Vector((mid.x, mid.y, 0.005)),
                (length + 0.08, 0.28, 0.046), rot_deg(0, 0, yaw), mats["stone_wall"], bevel=0.006,
            ))
            objs.append(add_box(
                f"PitRing_Bronze_{i}", Vector((mid.x, mid.y, 0.028)),
                (length + 0.02, 0.125, 0.024), rot_deg(0, 0, yaw), mats["bronze"], bevel=0.004,
            ))
            for off in (-1.0, 0.0, 1.0):
                u_dir = seg.normalized()
                rp = mid + u_dir * off
                objs.append(add_box(
                    f"PitRing_Rib_{i}_{off:+.0f}", Vector((rp.x, rp.y, 0.038)),
                    (0.11, 0.30, 0.030), rot_deg(0, 0, yaw), mats["bronze_gold"],
                ))

    # 8 Chunky Octagonal Hammered-Bronze Corner Bollards on the 8 tile-corner vertices!
    for i, (vx, vy) in enumerate(oct_pts):
        objs.append(add_cyl(
            f"PitVertex_Base_{i}", Vector((vx, vy, 0.024)),
            0.145, 0.122, 0.068, None, mats["bronze"], segs=8, bevel=0.005,
        ))
        objs.append(add_cyl(
            f"PitVertex_Cap_{i}", Vector((vx, vy, 0.066)),
            0.105, 0.080, 0.024, None, mats["bronze_gold"], segs=8,
        ))
        objs.append(add_cyl(
            f"PitVertex_Rune_{i}", Vector((vx, vy, 0.085)),
            0.048, 0.040, 0.014, None, mats["teal_glow"], segs=8,
        ))

    return objs


# ---------------------------------------------------------------------------
# 3. Chiseled PBR Sandstone Colosseum Staircases & Tier Riser Gate Archways
# ---------------------------------------------------------------------------

def _chiseled_stair_from_boundary(name, bx_edge, by_edge, z_low, z_high, direction, width, run, mats, steps=4):
    """
    Chiseled PBR travertine staircase built via diorama_core.build_sculpted_staircase
    with hammered-bronze side curbs, overhanging travertine bullnose treads, and thin
    antique-bronze tread-lip strips so every step pops crisply under any sun angle!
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

    objs = build_sculpted_staircase(
        name, cx, cy, z_low, z_high, direction, width, mats["stone_wall"],
        steps=steps, run=run, side_curbs=False,
    )

    step_d = run / steps
    step_h = (z_high - z_low) / steps
    tread_thick = 0.028

    def to_world(u, v, z):
        if direction == "+X":
            return Vector((cx + u, cy + v, z))
        if direction == "-X":
            return Vector((cx - u, cy - v, z))
        if direction == "+Y":
            return Vector((cx - v, cy + u, z))
        return Vector((cx + v, cy - u, z))

    # Custom sculpted hammered-bronze side curbs extending 28mm proud in front & overlapping 16mm inward
    # (zero coplanarity with base stone step front or side faces!)
    hw_st = width * 0.5
    for side_s in (-1.0, 1.0):
        bm_c = bmesh.new()
        va = side_s * (hw_st - 0.016)
        vb = side_s * (hw_st + 0.054)
        v_lo, v_hi = (va, vb) if va < vb else (vb, va)
        u0_c, u1_c = -half - 0.028, half + 0.020
        pts_c = [
            to_world(u0_c, v_lo, z_low - 0.02),
            to_world(u1_c, v_lo, z_low - 0.02),
            to_world(u1_c, v_hi, z_low - 0.02),
            to_world(u0_c, v_hi, z_low - 0.02),
            to_world(u0_c, v_lo, z_low + 0.09),
            to_world(u1_c, v_lo, z_high + 0.05),
            to_world(u1_c, v_hi, z_high + 0.05),
            to_world(u0_c, v_hi, z_low + 0.09),
        ]
        vs_c = [bm_c.verts.new(p) for p in pts_c]
        bm_c.faces.new((vs_c[4], vs_c[5], vs_c[6], vs_c[7]))
        bm_c.faces.new((vs_c[0], vs_c[3], vs_c[7], vs_c[4]))
        bm_c.faces.new((vs_c[0], vs_c[1], vs_c[5], vs_c[4]))
        bm_c.faces.new((vs_c[2], vs_c[3], vs_c[7], vs_c[6]))
        bm_c.faces.new((vs_c[1], vs_c[2], vs_c[6], vs_c[5]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        mc = bpy.data.meshes.new(f"{name}_Curb_{'R' if side_s > 0 else 'L'}")
        bm_c.to_mesh(mc)
        bm_c.free()
        oc = bpy.data.objects.new(mc.name, mc)
        link_obj(oc)
        oc.data.materials.append(mats["bronze"])
        objs.append(oc)

    rm_t = rot_deg(0, 0, 0 if direction in ("+X", "-X") else 90)
    # Non-overlapping overhanging stone tread slabs + projecting bronze bullnose strips (>=14mm clear of base steps & curbs!)
    for i in range(steps):
        u_base = -half + i * step_d
        u_back = -half + (i + 1) * step_d + 0.004
        if i < steps - 1:
            z_top = z_low + (i + 1) * step_h + 0.014  # 14mm proud of base step top
            # Stone tread sits strictly behind bronze bullnose strip (zero XY overlap with Lip!)
            u_t0 = u_base + 0.004
            u_t_mid = 0.5 * (u_t0 + u_back)
            t_len = max(0.016, u_back - u_t0)
            center = to_world(u_t_mid, 0.0, z_top - tread_thick * 0.5)
            objs.append(add_box(f"{name}_Tread_{i}", center, (t_len, width + 0.036, tread_thick), rm_t, mats["stone_wall"]))
            # Bronze bullnose nosing strictly in front of stone tread (u in [u_base - 0.018, u_base + 0.002])
            lip_c = to_world(u_base - 0.008, 0.0, z_top - 0.011)
            objs.append(add_box(f"{name}_Lip_{i}", lip_c, (0.020, width + 0.036, 0.022), rm_t, mats["bronze"]))
        else:
            # Top step: base step already sits cleanly at z_high - 0.008; add front bronze nosing strictly ahead of u_base!
            z_top_last = z_high - 0.014  # 14mm below upper deck, 6mm below base step top (no XY overlap!)
            lip_c = to_world(u_base - 0.010, 0.0, z_top_last - 0.011)
            objs.append(add_box(f"{name}_Lip_{i}", lip_c, (0.018, width + 0.036, 0.022), rm_t, mats["bronze"]))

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

        objs.append(add_box(f"RiserGate_L1_Back_{stag}", Vector((gx_wall + inward * 0.016, 0.0, z0 + 0.20)), (0.056, 0.90, 0.38), None, mats["portal_shadow"]))
        for ky in (-0.30, -0.15, 0.0, 0.15, 0.30):
            objs.append(add_box(f"RiserGate_L1_Bar_{stag}_{ky:+.2f}", Vector((gx_wall + inward * 0.056, ky, z0 + 0.19)), (0.022, 0.026, 0.35), None, mats["iron_dark"]))
        for sy in (-0.54, 0.54):
            objs.append(add_box(f"RiserGate_L1_Pier_{stag}_{'N' if sy > 0 else 'S'}", Vector((gx_wall + inward * 0.042, sy, z0 + 0.22)), (0.084, 0.18, 0.43), None, mats["stone_wall"], bevel=0.006))
        objs.append(add_box(f"RiserGate_L1_Lintel_{stag}", Vector((gx_wall + inward * 0.056, 0.0, z1 - 0.045)), (0.084, 1.30, 0.080), None, mats["bronze"], bevel=0.006))
        objs.append(add_box(f"RiserGate_L1_Keystone_{stag}", Vector((gx_wall + inward * 0.088, 0.0, z1 - 0.048)), (0.052, 0.13, 0.11), None, mats["teal_glow"]))

        # L1-to-L2 Royal Balcony front riser relief (layered >=14mm step clearances on both front & back faces!)
        gx2 = side_sign * 4.985
        objs.append(add_box(f"RiserBalcony_L2_Panel_{stag}", Vector((gx2 + inward * 0.014, 0.0, z1 + 0.22)), (0.040, 1.80, 0.36), None, mats["bronze"], bevel=0.005))
        objs.append(add_box(f"RiserBalcony_L2_Cornice_{stag}", Vector((gx2 + inward * 0.041, 0.0, z2 - 0.030)), (0.062, 1.94, 0.055), None, mats["bronze_gold"]))
        for ky_r in (-0.65, 0.0, 0.65):
            objs.append(add_box(f"RiserBalcony_L2_Rib_{stag}_{ky_r:+.2f}", Vector((gx2 + inward * 0.032, ky_r, z1 + 0.22)), (0.036, 0.09, 0.34), None, mats["bronze_gold"]))
        objs.append(add_box(f"RiserBalcony_L2_RuneBar_{stag}", Vector((gx2 + inward * 0.046, 0.0, z1 + 0.22)), (0.036, 1.44, 0.038), None, mats["teal_glow"]))
        objs.append(add_box(f"RiserBalcony_L2_Diamond_{stag}", Vector((gx2 + inward * 0.062, 0.0, z1 + 0.22)), (0.032, 0.14, 0.14), rot_deg(45, 0, 0), mats["teal_bright"]))

        # Outer rear buttress pilasters behind Level 2 (<= 0.06m proud, clear outer walkway x=0/13!)
        gx_out = side_sign * 5.985
        outward = side_sign
        for by_p in (-1.5, -0.5, 0.5, 1.5):
            objs.append(add_box(f"RiserRear_Buttress_{stag}_{by_p:+.1f}", Vector((gx_out + outward * 0.030, by_p, z0 + 0.44)), (0.06, 0.22, 0.86), None, mats["stone_wall"], bevel=0.005))
        objs.append(add_box(f"RiserRear_RuneStrip_{stag}", Vector((gx_out + outward * 0.038, 0.0, z1 + 0.22)), (0.022, 3.60, 0.036), None, mats["teal_glow"]))

        # Recessed hammered-bronze wall sconces on exposed Level 1 wing inner walls (Glow 14mm proud of Frame!)
        for by_s, r_x, tag_s in [(+2.5, 3.99, "N1"), (-2.5, 3.99, "S1"), (+3.5, 4.99, "N2"), (-3.5, 4.99, "S2")]:
            wx_s = side_sign * r_x + inward * 0.028
            objs.append(add_box(f"RiserSconce_Frame_{stag}_{tag_s}", Vector((wx_s, by_s, z0 + 0.22)), (0.052, 0.28, 0.30), None, mats["bronze"]))
            objs.append(add_box(f"RiserSconce_Glow_{stag}_{tag_s}", Vector((wx_s + inward * 0.029, by_s, z0 + 0.22)), (0.022, 0.08, 0.16), None, mats["teal_glow"]))

    return objs


# ---------------------------------------------------------------------------
# 4. Heroic Blocking Landmarks: 2 Spiked Gladiator Battle Chariots & 4 Columns
# ---------------------------------------------------------------------------

def build_gladiator_chariot(name, cx, cy, z_base, yaw_deg, mats):
    """
    Spiked Alien Gladiator Battle Chariot with hammered antique-bronze armor prows,
    forged-iron spoked war wheels, scythed steel hub-blades, and 5 ramming tusks.
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx, ly, lz))

    objs.append(add_box(f"{name}_Chassis", wp(0.0, 0.0, 0.22), (0.48, 0.64, 0.12), rm, mats["iron_dark"], bevel=0.008))
    objs.append(add_cyl(f"{name}_Axle", wp(0.0, -0.02, 0.25), 0.048, 0.048, 0.78, rm @ rot_deg(0, 90, 0), mats["iron_steel"], segs=8))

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
            mats["bronze"], major_seg=10, minor_seg=5,
        ))
        objs.append(add_cyl(
            f"{name}_WheelHub_{stag}", wp(wx + sx * 0.026, -0.02, wheel_r),
            0.078, 0.046, 0.116, rm @ rot_deg(0, sx * 90, 0), mats["bronze_gold"], segs=8,
        ))
        # 3 full-diameter spokes (0/60/120 deg = 6 radial spokes) with staggered X-thicknesses so zero hub coplanarity!
        for si, sp_thick in enumerate((0.020, 0.026, 0.032)):
            spoke_m = rm @ rot_deg(si * 60.0, 0, 0)
            objs.append(add_box(
                f"{name}_Spoke_{stag}_{si}", wp(wx, -0.02, wheel_r),
                (sp_thick, 0.030, (wheel_r - 0.038) * 2.0), spoke_m, mats["bronze"],
            ))
        for bi in range(3):
            blade_m = rm @ rot_deg(bi * 120.0 + 20.0, 0, 0) @ rot_deg(0, sx * 76, 0)
            objs.append(add_prism_shard(
                f"{name}_ScytheBlade_{stag}_{bi}", wp(wx + sx * 0.06, -0.02, wheel_r),
                0.032, 0.145, blade_m, mats["iron_steel"], sides=4, tip_ratio=0.55,
            ))

    # Hammered Antique-Bronze Armored Prow Cowl + Burnished Shield Crest + Glowing Core
    prow_pts = [
        (-0.26, 0.14), (-0.20, 0.34), (0.0, 0.41), (0.20, 0.34), (0.26, 0.14),
        (0.18, 0.12), (0.13, 0.26), (0.0, 0.31), (-0.13, 0.26), (-0.18, 0.12),
    ]
    objs.append(add_extruded_poly(
        f"{name}_ProwArmor", prow_pts, 0.24, 0.66,
        mats["bronze"], rot_mat3=rm, offset=orig, bevel=0.008,
    ))
    objs.append(add_box(f"{name}_ProwShield", wp(0.0, 0.37, 0.56), (0.30, 0.095, 0.20), rm @ rot_deg(-16, 0, 0), mats["bronze"], bevel=0.008))
    objs.append(add_box(f"{name}_ProwCore", wp(0.0, 0.422, 0.49), (0.095, 0.035, 0.11), rm @ rot_deg(-16, 0, 0), mats["teal_glow"]))

    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_SideWall_{stag}", wp(sx * 0.235, -0.05, 0.47), (0.062, 0.52, 0.42), rm @ rot_deg(0, sx * 11, 0), mats["iron_dark"], bevel=0.006))
        objs.append(add_box(f"{name}_SidePlate_{stag}", wp(sx * 0.262, -0.05, 0.49), (0.032, 0.44, 0.24), rm @ rot_deg(0, sx * 11, 0), mats["bronze"], bevel=0.004))
        for k, (sy, sh, tilt) in enumerate([(0.18, 0.26, -18), (-0.02, 0.30, 0), (-0.22, 0.23, 20)]):
            objs.append(add_prism_shard(
                f"{name}_CrestSpike_{stag}_{k}", wp(sx * 0.258, sy, 0.61),
                0.034, sh, rm @ rot_deg(tilt, sx * 22, 0), mats["iron_steel"], sides=4, tip_ratio=0.58,
            ))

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

    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_Shaft_{stag}", wp(sx * 0.16, 0.38, 0.14), (0.036, 0.30, 0.036), rm @ rot_deg(26, 0, sx * 6), mats["bronze"]))
    objs.append(add_box(f"{name}_RearStep", wp(0.0, -0.34, 0.18), (0.42, 0.09, 0.055), rm, mats["bronze"]))
    objs.append(add_cyl(f"{name}_RearBannerPole", wp(0.0, -0.30, 0.50), 0.018, 0.015, 0.62, rm @ rot_deg(12, 0, 0), mats["bronze_gold"], segs=6))
    objs.append(add_box(f"{name}_RearBannerCrest", wp(0.0, -0.35, 0.72), (0.20, 0.022, 0.14), rm @ rot_deg(12, 0, 0), mats["bronze"]))
    objs.append(add_prism_shard(f"{name}_RearBannerTip", wp(0.0, -0.36, 0.78), 0.026, 0.10, rm @ rot_deg(12, 0, 0), mats["iron_steel"], sides=4, tip_ratio=0.6))

    return objs


def build_fluted_sandstone_column(name, cx, cy, z_base, mats, battle_scar=False):
    """Weathered PBR Travertine Fluted Column with Hammered Antique-Bronze Collar Rings."""
    objs = []
    objs.append(add_box(f"{name}_BaseLow", Vector((cx, cy, z_base + 0.060)), (0.74, 0.74, 0.12), None, mats["stone_wall"], bevel=0.012))
    objs.append(add_box(f"{name}_BaseMid", Vector((cx, cy, z_base + 0.145)), (0.60, 0.60, 0.080), None, mats["stone_wall"], bevel=0.010))
    objs.append(add_cyl(f"{name}_BronzeBase", Vector((cx, cy, z_base + 0.205)), 0.285, 0.255, 0.068, None, mats["bronze"], segs=12, bevel=0.005))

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
    o_sh.data.materials.append(mats["stone_wall"])
    objs.append(o_sh)

    # Hammered Antique-Bronze Mid-Collar Cage with Vertical Turquoise Rune Slits
    objs.append(add_cyl(f"{name}_MidDrum", Vector((cx, cy, z_base + 0.670)), 0.234, 0.234, 0.115, None, mats["bronze"], segs=12))
    objs.append(add_cyl(f"{name}_MidCollarBot", Vector((cx, cy, z_base + 0.610)), 0.256, 0.256, 0.032, None, mats["bronze_gold"], segs=12))
    objs.append(add_cyl(f"{name}_MidCollarTop", Vector((cx, cy, z_base + 0.730)), 0.256, 0.256, 0.032, None, mats["bronze_gold"], segs=12))
    for k in range(8):
        ang = k * 45.0
        a = math.radians(ang)
        mat_r = mats["teal_glow"] if k % 2 == 0 else mats["bronze_gold"]
        w_r = 0.034 if k % 2 == 0 else 0.056
        objs.append(add_box(
            f"{name}_MidDetail_{k}",
            Vector((cx + math.cos(a) * 0.236, cy + math.sin(a) * 0.236, z_base + 0.670)),
            (0.028, w_r, 0.088), rot_deg(0, 0, ang), mat_r,
        ))

    # Sculpted Classical-Sakaar Flared Bronze Capital & Travertine Abacus Crown (z_top = z_base + 1.35)
    objs.append(add_cyl(f"{name}_CapNeck", Vector((cx, cy, z_base + 1.185)), 0.220, 0.295, 0.092, None, mats["bronze"], segs=12, bevel=0.005))
    objs.append(add_box(f"{name}_CapAbacus", Vector((cx, cy, z_base + 1.275)), (0.64, 0.64, 0.095), None, mats["stone_wall"], bevel=0.012))
    objs.append(add_box(f"{name}_CapCrown", Vector((cx, cy, z_base + 1.335)), (0.52, 0.52, 0.040), None, mats["bronze"], bevel=0.006))

    return objs


# ---------------------------------------------------------------------------
# 5. Hindering Gladiator Cover (12 Tiles, z <= 0.34, Rim-Clustered!)
# ---------------------------------------------------------------------------

def build_hindering_gladiator_cover(name, gx, gy, z_base, mats):
    """
    Riveted iron-and-travertine gladiator breastwork barricade with PBR stone end-piers,
    hammered bronze cross-bracing, & crossed steel/bronze weapon rack (z <= 0.33!).
    """
    objs = []
    bx, by = tile_xy(gx, gy, W, H)

    if (gx, gy) in ((6, 4), (7, 4)):
        edge_off, yaw, rack_side = Vector((0.0, +0.355, 0.0)), (0.4 if gx == 6 else -0.4), (-1.0 if gx == 6 else 1.0)
    elif (gx, gy) in ((6, 9), (7, 9)):
        edge_off, yaw, rack_side = Vector((0.0, -0.355, 0.0)), (180.4 if gx == 6 else 179.6), (-1.0 if gx == 6 else 1.0)
    elif (gx, gy) in ((4, 6), (4, 7)):
        edge_off, yaw, rack_side = Vector((-0.355, 0.0, 0.0)), (90.4 if gy == 6 else 89.6), (-1.0 if gy == 6 else 1.0)
    elif (gx, gy) in ((9, 6), (9, 7)):
        edge_off, yaw, rack_side = Vector((+0.355, 0.0, 0.0)), (-89.6 if gy == 6 else -90.4), (-1.0 if gy == 6 else 1.0)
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

    objs.append(add_box(f"{name}_StoneBase", wp(0.0, 0.0, 0.055), (0.82, 0.165, 0.11), rm, mats["stone_wall"], bevel=0.008))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_EndPier_{stag}", wp(sx * 0.355, 0.0, 0.155), (0.145, 0.180, 0.30), rm, mats["stone_wall"], bevel=0.008))
        objs.append(add_box(f"{name}_EndCap_{stag}", wp(sx * 0.355, 0.0, 0.318), (0.174, 0.208, 0.030), rm, mats["bronze"]))

    objs.append(add_box(f"{name}_IronWall", wp(0.0, 0.0, 0.180), (0.58, 0.105, 0.18), rm, mats["iron_dark"], bevel=0.006))
    objs.append(add_box(f"{name}_TopRail", wp(0.0, 0.0, 0.270), (0.60, 0.125, 0.032), rm, mats["bronze"]))
    objs.append(add_box(f"{name}_BraceA", wp(0.0, 0.052, 0.195), (0.28, 0.022, 0.036), rm @ rot_deg(0, 28, 0), mats["bronze_gold"]))
    objs.append(add_box(f"{name}_BraceB", wp(0.0, 0.052, 0.195), (0.28, 0.022, 0.036), rm @ rot_deg(0, -28, 0), mats["bronze_gold"]))
    objs.append(add_box(f"{name}_CenterBoss", wp(0.0, 0.062, 0.195), (0.075, 0.026, 0.075), rm @ rot_deg(0, 45, 0), mats["bronze_gold"]))

    wx = rack_side * 0.20
    objs.append(add_cyl(
        f"{name}_Buckler", wp(wx, 0.088, 0.180), 0.120, 0.102, 0.030,
        rm @ rot_deg(76, 0, rack_side * 14), mats["bronze"], segs=10,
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
# 6. Perimeter Rim Spectacle: Hammered-Bronze Statues, Holo-Banners, Archways & South Gate
# ---------------------------------------------------------------------------

def build_sakaar_champion_statue(name, cx, cy, z_base, yaw_deg, mats, pose_variant=0):
    """
    Monumental Hammered Verdigris-Patina Bronze Alien Champion Statue atop a
    travertine plinth (using full PBR mat_bronze with crisp polished bronze_gold trim!).
    """
    objs = []
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((cx, cy, z_base))
    sc = 1.12

    def wp(lx, ly, lz):
        return orig + rm @ Vector((lx * sc, ly * sc, lz * sc))

    def sz(sx, sy, sz_):
        return (sx * sc, sy * sc, sz_ * sc)

    b_pbr = mats["bronze"]
    b_gold = mats["bronze_gold"]
    glow = mats["teal_glow"]

    # Travertine Pedestal Plinth with Hammered Bronze Collar Trim
    objs.append(add_box(f"{name}_PlinthBot", orig + rm @ Vector((0.0, 0.0, 0.09)), (0.58, 0.58, 0.18), rm, mats["stone_wall"], bevel=0.012))
    objs.append(add_box(f"{name}_PlinthMid", orig + rm @ Vector((0.0, 0.0, 0.23)), (0.50, 0.50, 0.12), rm, mats["stone_wall"], bevel=0.010))
    objs.append(add_box(f"{name}_PlinthTrim", orig + rm @ Vector((0.0, 0.0, 0.315)), (0.53, 0.53, 0.055), rm, b_pbr, bevel=0.006))
    objs.append(add_box(f"{name}_PlinthRune", orig + rm @ Vector((0.0, 0.262, 0.22)), (0.13, 0.028, 0.072), rm, glow))

    z0 = 0.34 / sc

    # Hammered Bronze Boots, Greaves, Knees & Thighs
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        lx = sx * 0.105
        objs.append(add_box(f"{name}_Foot_{stag}", wp(lx, 0.035, z0 + 0.05), sz(0.115, 0.20, 0.095), rm @ rot_deg(0, 0, -sx * 8), b_pbr, bevel=0.008))
        objs.append(add_cyl(f"{name}_Greave_{stag}", wp(lx, 0.0, z0 + 0.24), 0.068 * sc, 0.084 * sc, 0.34 * sc, rm @ rot_deg(4, sx * 3, 0), b_pbr, segs=8))
        objs.append(add_box(f"{name}_Knee_{stag}", wp(lx, 0.058, z0 + 0.41), sz(0.098, 0.075, 0.10), rm @ rot_deg(-8, 0, 0), b_gold))
        objs.append(add_cyl(f"{name}_Thigh_{stag}", wp(lx * 0.94, -0.005, z0 + 0.56), 0.078 * sc, 0.095 * sc, 0.31 * sc, rm @ rot_deg(-3, -sx * 4, 0), b_pbr, segs=8))

    # Belt & Armored Gladiator Tasset Kilt
    objs.append(add_box(f"{name}_Pelvis", wp(0.0, 0.0, z0 + 0.72), sz(0.28, 0.19, 0.13), rm, b_pbr, bevel=0.010))
    for tx, ty, yaw_t, tag_t in [
        (-0.12, 0.08, 18, "FL"), (0.12, 0.08, -18, "FR"),
        (0.0, 0.10, 0, "FC"), (-0.14, -0.02, 82, "SL"), (0.14, -0.02, -82, "SR"),
    ]:
        objs.append(add_box(f"{name}_Tasset_{tag_t}", wp(tx, ty, z0 + 0.62), sz(0.105, 0.036, 0.20), rm @ rot_deg(-8, 0, yaw_t), b_pbr))
    objs.append(add_box(f"{name}_BeltBuckle", wp(0.0, 0.122, z0 + 0.73), sz(0.135, 0.038, 0.092), rm, b_gold))

    # Sculpted 3-Tier Tapered Hammered-Bronze Back-Mantle & Cloak
    objs.append(add_box(f"{name}_BackMantle", wp(0.0, -0.115, z0 + 1.02), sz(0.36, 0.065, 0.24), rm @ rot_deg(6, 0, 0), b_pbr, bevel=0.010))
    objs.append(add_box(f"{name}_BackCloakMid", wp(0.0, -0.145, z0 + 0.70), sz(0.30, 0.048, 0.44), rm @ rot_deg(9, 0, 0), b_pbr, bevel=0.008))
    objs.append(add_box(f"{name}_BackCloakHem", wp(0.0, -0.182, z0 + 0.38), sz(0.36, 0.042, 0.32), rm @ rot_deg(13, 0, 0), b_pbr, bevel=0.008))
    objs.append(add_box(f"{name}_BackSpine", wp(0.0, -0.168, z0 + 0.74), sz(0.075, 0.032, 0.66), rm @ rot_deg(9, 0, 0), b_gold))

    # Heroic V-Tapered Hammered-Bronze Cuirass
    objs.append(add_cyl(f"{name}_Abdomen", wp(0.0, 0.0, z0 + 0.85), 0.125 * sc, 0.160 * sc, 0.22 * sc, rm, b_pbr, segs=8))
    objs.append(add_box(f"{name}_Cuirass", wp(0.0, 0.015, z0 + 1.03), sz(0.38, 0.22, 0.26), rm @ rot_deg(-5, 0, 0), b_pbr, bevel=0.016))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_box(f"{name}_Pec_{stag}", wp(sx * 0.095, 0.110, z0 + 1.06), sz(0.150, 0.058, 0.130), rm @ rot_deg(-8, sx * 6, -sx * 10), b_gold, bevel=0.008))
    objs.append(add_box(f"{name}_ChestGem", wp(0.0, 0.135, z0 + 1.06), sz(0.050, 0.024, 0.070), rm, glow))

    # Massive Layered Alien Gladiator Pauldrons
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        sa = 1.14 if sx < 0 else 1.0
        objs.append(add_sphere_ornament(
            f"{name}_PauldronBase_{stag}", wp(sx * 0.25, 0.0, z0 + 1.10),
            (0.12 * sa * sc, 0.13 * sa * sc, 0.11 * sa * sc), rm @ rot_deg(0, sx * 18, 0),
            b_pbr, u_segs=8, v_segs=6, smooth=False,
        ))
        objs.append(add_box(f"{name}_PauldronFin_{stag}", wp(sx * 0.27, 0.0, z0 + 1.19), sz(0.125 * sa, 0.048, 0.10), rm @ rot_deg(0, sx * 32, 0), b_gold))

    # Arms & Heroic Weapons
    if pose_variant == 0:
        for sx, stag in [(-1.0, "L"), (1.0, "R")]:
            objs.append(add_cyl(f"{name}_UArm_{stag}", wp(sx * 0.25, 0.035, z0 + 0.94), 0.058 * sc, 0.070 * sc, 0.24 * sc, rm @ rot_deg(-14, -sx * 12, 0), b_pbr, segs=7))
            objs.append(add_cyl(f"{name}_FArm_{stag}", wp(sx * 0.135, 0.148, z0 + 0.83), 0.054 * sc, 0.064 * sc, 0.24 * sc, rm @ rot_deg(-54, sx * 52, 0), b_pbr, segs=7))
        objs.append(add_box(f"{name}_SwordBlade", wp(0.0, 0.20, z0 + 0.39), sz(0.095, 0.028, 0.74), rm, mats["iron_steel"]))
        objs.append(add_box(f"{name}_SwordGuard", wp(0.0, 0.20, z0 + 0.76), sz(0.30, 0.058, 0.050), rm, b_gold))
        objs.append(add_cyl(f"{name}_SwordHilt", wp(0.0, 0.20, z0 + 0.87), 0.030 * sc, 0.030 * sc, 0.20 * sc, rm, b_pbr, segs=7))
        objs.append(add_sphere_ornament(f"{name}_SwordPommel", wp(0.0, 0.20, z0 + 0.98), 0.046 * sc, rm, b_gold, u_segs=6, v_segs=5, smooth=False))
    else:
        objs.append(add_cyl(f"{name}_UArm_L", wp(-0.255, 0.02, z0 + 0.94), 0.058 * sc, 0.070 * sc, 0.25 * sc, rm @ rot_deg(-8, 12, 0), b_pbr, segs=7))
        objs.append(add_cyl(f"{name}_FArm_L", wp(-0.245, 0.10, z0 + 0.78), 0.055 * sc, 0.065 * sc, 0.23 * sc, rm @ rot_deg(-42, 8, 0), b_pbr, segs=7))
        objs.append(add_cyl(f"{name}_ArmShield", wp(-0.29, 0.155, z0 + 0.77), 0.185 * sc, 0.160 * sc, 0.040 * sc, rm @ rot_deg(82, 0, 26), b_pbr, segs=8))
        objs.append(add_cyl(f"{name}_UArm_R", wp(0.255, 0.04, z0 + 0.96), 0.058 * sc, 0.070 * sc, 0.24 * sc, rm @ rot_deg(-22, -16, 0), b_pbr, segs=7))
        objs.append(add_cyl(f"{name}_FArm_R", wp(0.265, 0.16, z0 + 0.90), 0.055 * sc, 0.065 * sc, 0.23 * sc, rm @ rot_deg(-78, -6, 0), b_pbr, segs=7))
        objs.append(add_cyl(f"{name}_SpearShaft", wp(0.265, 0.23, z0 + 0.72), 0.024 * sc, 0.024 * sc, 1.44 * sc, rm, b_pbr, segs=6))
        objs.append(add_prism_shard(f"{name}_SpearTip", wp(0.265, 0.23, z0 + 1.42), 0.062 * sc, 0.30 * sc, rm, mats["iron_steel"], sides=4, tip_ratio=0.68))

    # Crested Alien Gladiator Helmet
    objs.append(add_cyl(f"{name}_Neck", wp(0.0, 0.0, z0 + 1.19), 0.074 * sc, 0.070 * sc, 0.10 * sc, rm, b_pbr, segs=7))
    objs.append(add_sphere_ornament(f"{name}_HelmDome", wp(0.0, 0.01, z0 + 1.31), (0.102 * sc, 0.118 * sc, 0.125 * sc), rm, b_pbr, u_segs=8, v_segs=6, smooth=False))
    objs.append(add_box(f"{name}_HelmJaw", wp(0.0, 0.080, z0 + 1.265), sz(0.130, 0.078, 0.085), rm, b_pbr))
    objs.append(add_box(f"{name}_HelmVisor", wp(0.0, 0.115, z0 + 1.32), sz(0.110, 0.024, 0.026), rm, glow))
    objs.append(add_box(f"{name}_HelmCrest", wp(0.0, -0.015, z0 + 1.45), sz(0.034, 0.21, 0.155), rm @ rot_deg(-16, 0, 0), b_gold))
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

    objs.append(add_cyl(f"{name}_PedBase", wp(0.0, 0.0, 0.065), 0.255, 0.225, 0.13, rm, mats["bronze"], segs=10, bevel=0.006))
    objs.append(add_cyl(f"{name}_PedCollar", wp(0.0, 0.0, 0.155), 0.205, 0.180, 0.065, rm, mats["bronze_gold"], segs=10))
    for k in range(4):
        a = math.radians(k * 90.0 + 45.0)
        objs.append(add_box(
            f"{name}_Claw_{k}",
            wp(math.cos(a) * 0.20, math.sin(a) * 0.20, 0.175),
            (0.052, 0.044, 0.12), rm @ rot_deg(0, 0, k * 90.0 + 45.0), mats["bronze"],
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

    for sy_s, stag in [(+0.022, "F"), (-0.022, "B")]:
        objs.append(add_box(f"{name}_SigilDiamond_{stag}", wp(0.0, sy_s, 0.92), (0.175, 0.014, 0.175), rm @ rot_deg(0, 45, 0), mats["holo_sigil"]))
        objs.append(add_box(f"{name}_SigilBar_{stag}", wp(0.0, sy_s, 0.92), (0.044, 0.008, 0.44), rm, mats["holo_sigil"]))
        objs.append(add_box(f"{name}_SigilTop_{stag}", wp(0.0, sy_s, 1.24), (0.32, 0.008, 0.032), rm, mats["holo_sigil"]))
        objs.append(add_box(f"{name}_SigilBot_{stag}", wp(0.0, sy_s, 0.60), (0.26, 0.008, 0.032), rm, mats["holo_sigil"]))

    objs.append(add_cyl(f"{name}_Crossbar", wp(0.0, 0.0, 1.40), 0.026, 0.026, 0.56, rm @ rot_deg(0, 90, 0), mats["bronze_gold"], segs=8))
    objs.append(add_box(f"{name}_CrestCap", wp(0.0, 0.0, 1.445), (0.14, 0.055, 0.075), rm, mats["bronze"]))
    for sx, stag in [(-1.0, "L"), (1.0, "R")]:
        objs.append(add_sphere_ornament(f"{name}_Finial_{stag}", wp(sx * 0.295, 0.0, 1.40), 0.042, rm, mats["teal_bright"], u_segs=6, v_segs=5, smooth=True))

    return objs


def build_triumphal_archway(name, cx, cy, z_base, yaw_deg, mats, arch_h=1.26):
    """
    Chiseled PBR Travertine 9-Voussoir Triumphal Colosseum Archway (North, West, East)
    with hammered-bronze trim, arched portcullis grille, and turquoise keystone gem!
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
        objs.append(add_box(f"{name}_PierShoe_{stag}", wp(px, 0.0, 0.06), (0.38, 0.42, 0.12), rm, mats["bronze"], bevel=0.006))
        objs.append(add_box(f"{name}_PierShaft_{stag}", wp(px, 0.0, 0.12 + pier_h * 0.5), (0.32, 0.34, pier_h), rm, mats["stone_wall"], bevel=0.010))
        objs.append(add_box(f"{name}_PierCap_{stag}", wp(px, 0.0, 0.12 + pier_h + 0.045), (0.40, 0.40, 0.09), rm, mats["bronze"], bevel=0.006))
        objs.append(add_box(f"{name}_PierRune_{stag}", wp(px, 0.175, 0.12 + pier_h * 0.5), (0.040, 0.020, pier_h * 0.60), rm, mats["teal_glow"]))

    arch_cz = 0.12 + pier_h
    n_vous = 9
    r_mid = span_r + 0.145
    r_out = span_r + 0.270
    for i in range(n_vous):
        ang_deg = 12.0 + i * (156.0 / (n_vous - 1))
        a = math.radians(ang_deg)
        vx, vz = math.cos(a) * r_mid, arch_cz + math.sin(a) * r_mid
        tilt = rot_deg(0, 90.0 - ang_deg, 0)
        is_key = (i == n_vous // 2)
        objs.append(add_box(
            f"{name}_Voussoir_{i}", wp(vx, 0.0, vz),
            (0.18 if not is_key else 0.24, 0.34 if not is_key else 0.416, 0.24 if not is_key else 0.285),
            rm @ tilt, mats["stone_wall"], bevel=0.007,
        ))
        bx_o, bz_o = math.cos(a) * r_out, arch_cz + math.sin(a) * r_out
        objs.append(add_box(
            f"{name}_ArchTrim_{i}", wp(bx_o, 0.0, bz_o),
            (0.20, 0.38, 0.075),
            rm @ tilt, mats["bronze"],
        ))

    crown_z = arch_cz + r_mid + 0.03
    for sy_k, ktag in [(+0.214, "F"), (-0.214, "B")]:
        objs.append(add_box(
            f"{name}_KeystoneGem_{ktag}", wp(0.0, sy_k, crown_z),
            (0.14, 0.038, 0.14), rm @ rot_deg(0, 45, 0), mats["teal_bright"],
        ))

    # Arched shadow portal backing strictly on OUTER side (local y = -0.14..-0.07)
    arch_portal_2d = [(-span_r, 0.0), (span_r, 0.0)]
    for k in range(9):
        a = math.radians(k * 22.5)
        arch_portal_2d.append((math.cos(a) * span_r, arch_cz + math.sin(a) * span_r))
    objs.append(add_extruded_poly(
        f"{name}_TunnelBack", arch_portal_2d, +0.07, +0.14,
        mats["portal_shadow"], rot_mat3=rm @ rot_deg(90, 0, 0), offset=orig, bevel=0.0,
    ))
    objs.append(add_box(f"{name}_OuterCross", wp(0.0, -0.145, arch_cz * 0.55), (span_r * 1.85, 0.024, 0.065), rm, mats["bronze"]))
    objs.append(add_box(f"{name}_OuterCrest", wp(0.0, -0.162, arch_cz * 0.55), (0.14, 0.024, 0.14), rm @ rot_deg(0, 45, 0), mats["bronze_gold"]))

    for bx_bar in (-0.28, -0.14, 0.0, 0.14, 0.28):
        top_z = arch_cz + math.sqrt(max(0.01, span_r * span_r - bx_bar * bx_bar)) - 0.04
        objs.append(add_box(
            f"{name}_PortBar_{bx_bar:+.2f}", wp(bx_bar, 0.03, top_z * 0.5),
            (0.028, 0.028, top_z), rm, mats["iron_dark"],
        ))
    objs.append(add_box(f"{name}_PortCross", wp(0.0, 0.03, arch_cz * 0.52), (span_r * 1.92, 0.032, 0.040), rm, mats["bronze"]))

    return objs


def build_south_ceremonial_entry_gate(name, cy, z_base, mats):
    """
    Open South Grand Ceremonial Entry Gate (replaces solid South arch for 100% clear
    default gameplay camera sightline onto South center spawn tile (6, 13)!):
      - Twin sculpted flanking travertine-and-bronze gate pylons at bx = +/-1.05
        topped with hammered-bronze braziers & glowing turquoise beacon jewels
      - Low carved sandstone & bronze threshold curb across the open gateway
        keeping the entire central span bx in [-0.75, +0.75] wide open!
    """
    objs = []

    # 1. Low Carved Ceremonial Threshold Curb spanning the open center (z_top = z_base + 0.065)
    objs.append(add_box(
        f"{name}_ThreshStone",
        Vector((0.0, cy, z_base + 0.028)),
        (1.86, 0.42, 0.056), None, mats["stone_wall"], bevel=0.008,
    ))
    objs.append(add_box(
        f"{name}_ThreshBronze",
        Vector((0.0, cy, z_base + 0.060)),
        (1.66, 0.18, 0.020), None, mats["bronze"], bevel=0.003,
    ))
    # Subtle glowing turquoise Sakaar entry-threshold chevron at center (0, cy)
    objs.append(add_box(
        f"{name}_ThreshRune",
        Vector((0.0, cy, z_base + 0.072)),
        (0.24, 0.14, 0.014), rot_deg(0, 0, 45), mats["teal_glow"],
    ))

    # 2. Twin Sculpted Flanking Sandstone-and-Bronze Gate Pylons at bx = -1.05 & +1.05
    # Inner face of each pylon sits at +/-0.82 -> leaves bx in [-0.75, +0.75] 100% OPEN!
    for sx, stag in [(-1.0, "W"), (1.0, "E")]:
        px = sx * 1.05
        # Stepped hammered-bronze base shoe
        objs.append(add_box(
            f"{name}_PylonShoe_{stag}",
            Vector((px, cy, z_base + 0.065)),
            (0.46, 0.48, 0.13), None, mats["bronze"], bevel=0.008,
        ))
        # Tapered chiseled travertine stone gate obelisk pier (lower + upper tier)
        objs.append(add_box(
            f"{name}_PylonLower_{stag}",
            Vector((px, cy, z_base + 0.34)),
            (0.40, 0.42, 0.44), None, mats["stone_wall"], bevel=0.010,
        ))
        objs.append(add_box(
            f"{name}_PylonBand_{stag}",
            Vector((px, cy, z_base + 0.58)),
            (0.44, 0.45, 0.065), None, mats["bronze_gold"], bevel=0.006,
        ))
        objs.append(add_box(
            f"{name}_PylonUpper_{stag}",
            Vector((px, cy, z_base + 0.77)),
            (0.34, 0.36, 0.34), None, mats["stone_wall"], bevel=0.010,
        ))
        # Vertical glowing turquoise rune slits on inward (+Y) and outward (-Y) faces
        for sy_r, rtag in [(+0.212, "In"), (-0.212, "Out")]:
            objs.append(add_box(
                f"{name}_PylonRune_{stag}_{rtag}",
                Vector((px, cy + sy_r, z_base + 0.34)),
                (0.045, 0.022, 0.32), None, mats["teal_glow"],
            ))
        # Flared hammered-bronze cornice capital & brazier bowl
        objs.append(add_box(
            f"{name}_PylonCap_{stag}",
            Vector((px, cy, z_base + 0.97)),
            (0.44, 0.44, 0.085), None, mats["bronze"], bevel=0.008,
        ))
        objs.append(add_cyl(
            f"{name}_BrazierBowl_{stag}",
            Vector((px, cy, z_base + 1.075)),
            0.155, 0.215, 0.135, None, mats["bronze_gold"], segs=8, bevel=0.005,
        ))
        # Glowing faceted turquoise Sakaar brazier beacon jewel!
        objs.append(add_prism_shard(
            f"{name}_BrazierJewel_{stag}",
            Vector((px, cy, z_base + 1.12)),
            0.105, 0.32, None, mats["teal_bright"], sides=6, tip_ratio=0.48,
        ))

    return objs


# ---------------------------------------------------------------------------
# 7. Museum-Grade Perimeter Colosseum Frame, Rim Gallery & Etched Circuits
# ---------------------------------------------------------------------------

def build_perimeter_colosseum_frame_and_rim(mats):
    objs = []
    W_OUT, H_OUT, RIM_W = 15.24, 15.24, 0.42
    FRAME_TOP_Z = 0.16

    # Hammered Verdigris-Patina Antique Bronze Outer Frame!
    objs.extend(build_diorama_metallic_frame(
        "Frame_SakaarBronze",
        W_OUT, H_OUT,
        frame_mat=mats["bronze"],
        glow_mat=mats["teal_glow"],
        accent_mat=mats["bronze"],
        z_bot=SLAB_BOT_Z,
        z_top=FRAME_TOP_Z,
        rim_w=RIM_W,
        led_z=-0.10,
        led_h=0.042,
    ))

    hw_out, hh_out = W_OUT * 0.5, H_OUT * 0.5
    rail_mid = hw_out + RIM_W * 0.5

    for side_s, tag in [(1.0, "N"), (-1.0, "S")]:
        for off_y, ltag in [(-0.14, "In"), (+0.14, "Out")]:
            objs.append(add_box(
                f"Frame_Molding_{tag}_{ltag}",
                Vector((0.0, side_s * (rail_mid + off_y), FRAME_TOP_Z + 0.012)),
                (W_OUT - 0.16, 0.055, 0.024), None, mats["bronze_gold"],
            ))
        for seg_x in (-6.1, -4.1, -2.0, 0.0, 2.0, 4.1, 6.1):
            objs.append(add_box(
                f"Frame_Circuit_{tag}_{seg_x:+.1f}",
                Vector((seg_x, side_s * rail_mid, FRAME_TOP_Z + 0.008)),
                (1.38, 0.032, 0.012), None, mats["teal_glow"],
            ))
        for nx in (-5.1, -3.05, -1.0, 1.0, 3.05, 5.1):
            objs.append(add_box(f"Frame_Node_{tag}_{nx:+.2f}", Vector((nx, side_s * rail_mid, FRAME_TOP_Z + 0.014)), (0.20, 0.14, 0.022), rot_deg(0, 0, 45.3), mats["bronze_gold"]))
            objs.append(add_box(f"Frame_NodeGlow_{tag}_{nx:+.2f}", Vector((nx, side_s * rail_mid, FRAME_TOP_Z + 0.031)), (0.085, 0.085, 0.014), rot_deg(0, 0, 45.3), mats["teal_bright"]))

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
            objs.append(add_box(f"Frame_Node_{tag}_{ny:+.2f}", Vector((side_s * rail_mid, ny, FRAME_TOP_Z + 0.014)), (0.14, 0.20, 0.022), rot_deg(0, 0, 45.3), mats["bronze_gold"]))
            objs.append(add_box(f"Frame_NodeGlow_{tag}_{ny:+.2f}", Vector((side_s * rail_mid, ny, FRAME_TOP_Z + 0.031)), (0.085, 0.085, 0.014), rot_deg(0, 0, 45.3), mats["teal_bright"]))

    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx_c = sx * (hw_out + RIM_W * 0.52)
            cy_c = sy * (hh_out + RIM_W * 0.52)
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            objs.append(add_box(f"Frame_CornerCrown_{ctag}", Vector((cx_c, cy_c, FRAME_TOP_Z + 0.045)), (0.54, 0.54, 0.068), rot_deg(0, 0, 45.3), mats["bronze_gold"], bevel=0.010))
            objs.append(add_box(f"Frame_CornerGem_{ctag}", Vector((cx_c, cy_c, FRAME_TOP_Z + 0.086)), (0.24, 0.24, 0.046), rot_deg(0, 0, 45.3), mats["teal_bright"], bevel=0.006))

    # Sculpted PBR Travertine Perimeter Colosseum Rim Gallery (7.02 .. 7.62 strictly outside 14x14!)
    gal_mid, gal_w = 7.32, 0.60
    gal_top_ns, gal_top_ew = 0.22, 0.26

    # North Rim Gallery + Parapets
    objs.append(add_box("Rim_Gallery_N", Vector((0.0, +gal_mid, (gal_top_ns + SLAB_BOT_Z) * 0.5)), (W_OUT, gal_w, gal_top_ns - SLAB_BOT_Z), None, mats["stone_wall"], bevel=0.014))
    objs.append(add_box("Rim_Coping_N", Vector((0.0, +7.055, gal_top_ns + 0.014)), (14.10, 0.085, 0.042), None, mats["bronze"]))
    for bx_m in (-4.25, -1.65, 1.65, 4.25):
        objs.append(add_box(f"Rim_Parapet_N_{bx_m:+.2f}", Vector((bx_m, +7.46, gal_top_ns + 0.14)), (0.88, 0.24, 0.28), None, mats["stone_wall"], bevel=0.008))

    # South Rim Gallery + Parapets (nudged cleanly outside South ceremonial entry pylons at +/-1.05!)
    objs.append(add_box("Rim_Gallery_S", Vector((0.0, -gal_mid, (gal_top_ns + SLAB_BOT_Z) * 0.5)), (W_OUT, gal_w, gal_top_ns - SLAB_BOT_Z), None, mats["stone_wall"], bevel=0.014))
    objs.append(add_box("Rim_Coping_S", Vector((0.0, -7.055, gal_top_ns + 0.014)), (14.10, 0.085, 0.042), None, mats["bronze"]))
    for bx_m, pw in [(-4.25, 0.88), (-1.92, 0.62), (1.92, 0.62), (4.25, 0.88)]:
        objs.append(add_box(f"Rim_Parapet_S_{bx_m:+.2f}", Vector((bx_m, -7.46, gal_top_ns + 0.14)), (pw, 0.24, 0.28), None, mats["stone_wall"], bevel=0.008))

    # East & West Rim Galleries + Elevated Royal Colosseum Backdrop Walls
    for sx, tag in [(1.0, "E"), (-1.0, "W")]:
        objs.append(add_box(f"Rim_Gallery_{tag}", Vector((sx * gal_mid, 0.0, (gal_top_ew + SLAB_BOT_Z) * 0.5)), (gal_w, H_OUT - gal_w * 2.0 + 0.06, gal_top_ew - SLAB_BOT_Z), None, mats["stone_wall"], bevel=0.014))
        objs.append(add_box(f"Rim_Coping_{tag}", Vector((sx * 7.055, 0.0, gal_top_ew + 0.014)), (0.085, 14.06, 0.042), None, mats["bronze"]))
        objs.append(add_box(f"Rim_RoyalWall_{tag}", Vector((sx * gal_mid, 0.0, gal_top_ew + 0.24)), (gal_w - 0.04, 7.50, 0.48), None, mats["stone_wall"], bevel=0.014))
        objs.append(add_box(f"Rim_RoyalCornice_{tag}", Vector((sx * gal_mid, 0.0, gal_top_ew + 0.495)), (gal_w + 0.02, 7.58, 0.055), None, mats["bronze"]))
        for by_m in (-6.05, -4.15, 4.15, 6.05):
            objs.append(add_box(f"Rim_Parapet_{tag}_{by_m:+.2f}", Vector((sx * 7.46, by_m, gal_top_ew + 0.16)), (0.24, 0.78, 0.32), None, mats["stone_wall"], bevel=0.008))

    # 4 Carved Travertine & Hammered-Bronze Corner Braziers
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ctag = f"{'E' if sx > 0 else 'W'}{'N' if sy > 0 else 'S'}"
            cx_b, cy_b = sx * 7.32, sy * 7.32
            objs.append(add_box(f"Rim_CornerPlinth_{ctag}", Vector((cx_b, cy_b, gal_top_ns + 0.12)), (0.52, 0.52, 0.24), None, mats["stone_wall"], bevel=0.010))
            objs.append(add_cyl(f"Rim_CornerBrazier_{ctag}", Vector((cx_b, cy_b, gal_top_ns + 0.30)), 0.19, 0.23, 0.14, None, mats["bronze"], segs=8))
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

    # Full Monumental Triumphal Archways on North, West, and East
    arch_specs = [
        ("Arch_North", 0.0, +7.34, gal_top_ns, 180.0, 1.24),
        ("Arch_West", -7.334, 0.0, ew_royal_top, -90.0, 1.32),
        ("Arch_East", +7.334, 0.0, ew_royal_top, +90.0, 1.32),
    ]
    for aname, ax_p, ay_p, az_p, ayaw, ah in arch_specs:
        objs.extend(build_triumphal_archway(aname, ax_p, ay_p, az_p, ayaw, mats, arch_h=ah))

    # Open South Grand Ceremonial Entry Gate (clear camera sightline onto South center spawn!)
    objs.extend(build_south_ceremonial_entry_gate("Gate_SouthEntry", -7.34, gal_top_ns, mats))

    return objs


# ---------------------------------------------------------------------------
# Main Diorama Assembly, World-Space Box UVs, Dual Export & 4-Panel Audit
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

    # Apply crisp seamless world-space triplanar PBR UVs to all batched stone & bronze meshes!
    bpy.context.view_layer.update()
    for o in objs:
        if o is None or o.type != 'MESH' or not o.data.materials:
            continue
        mname = o.data.materials[0].name
        if mname == "SakaarStoneWallPBR":
            apply_box_uv(o, scale=1.6)
        elif mname == "SakaarBronzePBR":
            apply_box_uv(o, scale=1.3)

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
