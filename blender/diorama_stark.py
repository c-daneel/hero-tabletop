"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
STARK TOWER PLAZA (16x12) — Concept-Exact Textured PBR + Baked AO Edition (V3)

Museum-grade Avengers corporate sky-plaza diorama built strictly to the
diorama_core.py 16x12 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
and sculpted faithfully to the approved concept art:
  - Medium architectural silver-grey granite pavers (`stark_board_albedo/normal/
    rough/emissive`, emission_strength=0.92) with bold glowing electric-cyan grid
    traces, dark charcoal helipad decks with glowing "H" rings, and the central
    glowing Arc Reactor medallion.
  - Sleek Dark Brushed-Titanium Beveled Collector Frame (`shared_titanium_dark`
    PBR + baked AO, SLAB_BOT_Z=-0.38 to z=+0.036, South edge unobstructed <= 0.04m)
    with crisp satin silver-titanium mitered top border rails and deeply recessed
    gunmetal side channels housing long, vivid glowing electric-cyan horizontal
    LED light bars on ALL 4 exterior walls (ACES-calibrated emission 1.60).
  - North Outer Rim Stark Tower Cutaway Lobby Facade & Twin Dark-Teal Reflecting
    Pools (strictly outside playable board at by > +6.04):
      * Heavy fluted brushed dark-titanium structural elevator/vestibule bays
        with open architectural section-cut tops, fluted cylindrical brushed-steel
        columns, recessed dark revolving glass doors, gleaming reflective dark-cyan
        curtain-wall glass with dense vertical silver mullions, 3-step recessed
        granite entrance stair, and lush dark-emerald boxwood planter strips.
      * Twin symmetrical recessed dark-teal water reflecting pools (`#113946`,
        glossy rippled water, cool-granite stone coping, submerged cyan cove glow,
        flanked by NW/NE manicured boxwood corner planters & glowing cyan bollards).
  - Central 2x2 Elevated Arc Reactor Terrace ((7,5),(8,5),(7,6),(8,6) at
    elev_z(1)=0.442) with a sculpted low-profile 3D circular Stark Arc Reactor
    core flush with the center deck (z <= elev_z(1) + 0.008 under hero footprints),
    wide modern dark-titanium staircases on South, West & East, translucent
    cyan-tinted glass balustrades framed in slim brushed-steel posts (>= 0.44m
    from tile centers), and 4 lush dark-emerald manicured boxwood corner planters.
  - Twin Iconic Elevated Dark-Titanium Cantilevered Helipads ((1,4..7),(2,5) &
    (14,4..7),(13,6) at elev_z(1)=0.442) supported on open dark-steel structural
    H-beam truss legs & diagonal X-bracing (`shared_titanium_dark` + AO), sleek
    brushed-steel double-bar aviation safety railings, glowing cyan perimeter
    landing beacon strips, and wide open-tread dark-steel South staircases!
  - 8 Sculpted Hero Blocking Landmarks (EVERY vertex strictly <= 0.48m):
      * (4,4), (11,7), (4,7), (11,4): 4 Sleek Streamlined Stark Tactical Hover-SUVs
        in dark gunmetal-silver metallic AO, wrap-around black tinted glass canopy,
        crimson taillight bar, and vivid glowing cyan hover under-glow thrusters.
      * (6,2), (9,9), (6,9), (9,2): 4 Tall Translucent Holographic Blue Arc-Pylons
        with heavy beveled octagonal dark-titanium armored projector bases projecting
        tall shimmering translucent cyan-blue faceted holographic energy columns
        with crisp internal bright crystal lattice cores.
  - 16 Rim-Clustered Hindering Cover Tiles (H <= 0.34m, center r >= 0.285m clear):
      * Cool-stone planters brimming with layered dark-emerald boxwood greenery
      * Chrome-post security stanchion barrier rails with glowing cyan bars
      * Heavy bolted dark-steel Stark Industries equipment crates (`shared_gunmetal_armor`)
      * Modern cantilevered stone plaza benches with recessed dark-steel legs.
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from sculpt_core import (
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from diorama_core import (
    ELEV_H,
    SLAB_BOT_Z,
    WALK_EPS,
    apply_box_uv_and_ao,
    bake_miniature_ao_vcol,
    build_carved_board_surface,
    elev_z,
    export_diorama_dual,
    hex_vary,
    load_shared_pbr_mat,
    make_diorama_mat,
    make_textured_pbr_mat,
    make_vcol_mat,
    render_diorama_audit_sheet,
    tile_xy,
)
from optimize_glbs import optimize_one

# ---------------------------------------------------------------------------
# Exact 16x12 Tactical Grid Contract (matches src/game/map.ts `stark_plaza`)
# ---------------------------------------------------------------------------
W = 16
H = 12

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

CENTER_TERRACE_TILES = [(7, 5), (8, 5), (7, 6), (8, 6)]
WEST_HELIPAD_TILES = [(1, 4), (1, 5), (1, 6), (1, 7), (2, 5)]
EAST_HELIPAD_TILES = [(14, 4), (14, 5), (14, 6), (14, 7), (13, 6)]
HELIPAD_TILES = set(WEST_HELIPAD_TILES + EAST_HELIPAD_TILES)
ELEV_TILES = set(CENTER_TERRACE_TILES) | HELIPAD_TILES

SUV_TILES = [(4, 4), (11, 7), (4, 7), (11, 4)]
PYLON_TILES = [(6, 2), (9, 9), (6, 9), (9, 2)]
BLOCKING_TILES = set(SUV_TILES + PYLON_TILES)

HINDERING_TILES = [
    (3, 2), (12, 9), (3, 9), (12, 2),
    (5, 5), (10, 6), (5, 6), (10, 5),
    (7, 3), (8, 8), (7, 8), (8, 3),
    (2, 8), (13, 3), (0, 5), (15, 6),
]

assert len(ELEV_TILES) == 14
assert len(BLOCKING_TILES) == 8
assert len(set(HINDERING_TILES)) == 16
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))

# Outer diorama architectural envelope (strictly outside W x H = [-8..+8] x [-6..+6])
SIDE_APRON_W = 0.46    # West/East outer plaza strip (|bx| = 8.01..8.46)
NORTH_APRON_D = 1.62   # North outer lobby & reflecting pool terrace (by = +6.01..+7.62)
FRAME_W = 0.42         # Sleek dark brushed-titanium perimeter diorama frame width
X_APRON = W * 0.5 + SIDE_APRON_W          # 8.46
Y_NORTH_APRON = H * 0.5 + NORTH_APRON_D   # 7.62
Y_SOUTH_BOARD = -H * 0.5                  # -6.00
X_OUT = X_APRON + FRAME_W                 # 8.88
Y_NORTH_OUT = Y_NORTH_APRON + FRAME_W     # 8.04
Y_SOUTH_OUT = Y_SOUTH_BOARD - FRAME_W     # -6.42


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural & Hard-Surface BMesh Helpers
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact transformed closed box (optionally 1-seg chamfered) into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tapered_prism(bm, pts_bot, pts_top, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Loft a closed tapered prism between matching CCW 2D polygons pts_bot and pts_top."""
    tmp = bmesh.new()
    n = len(pts_bot)
    bv = [tmp.verts.new(Vector((px, py, z_bot))) for px, py in pts_bot]
    tv = [tmp.verts.new(Vector((px, py, z_top))) for px, py in pts_top]
    tmp.faces.new(list(reversed(bv)))
    tmp.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12, cap_ends=True):
    """Append a closed cylinder/cone into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(
        tmp, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_ring_tube(bm, center, r_in, r_out, z_bot, z_top, segs=16):
    """Append a closed hollow cylindrical/polygonal ring tube."""
    tmp = bmesh.new()
    cx, cy, cz = center
    prof = [(r_in, z_bot), (r_out, z_bot), (r_out, z_top), (r_in, z_top)]
    rings = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        ca, sa = math.cos(ang), math.sin(ang)
        rings.append([tmp.verts.new(Vector((cx + r * ca, cy + r * sa, cz + z))) for (r, z) in prof])
    for s in range(segs):
        ns = (s + 1) % segs
        l0, l1 = rings[s], rings[ns]
        for k in range(4):
            nk = (k + 1) % 4
            tmp.faces.new((l0[k], l1[k], l1[nk], l0[nk]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_oct_frustum(bm, cx, cy, r_bot, r_top, z_bot, z_top, segs=8):
    """Append a crisp beveled polygonal frustum (octagonal/hexagonal)."""
    pb, pt = [], []
    for i in range(segs):
        ang = (i + 0.5) * (2.0 * math.pi / segs)
        ca, sa = math.cos(ang), math.sin(ang)
        pb.append((cx + r_bot * ca, cy + r_bot * sa))
        pt.append((cx + r_top * ca, cy + r_top * sa))
    bm_append_tapered_prism(bm, pb, pt, z_bot, z_top)


def bm_append_tube_path(bm, pts, radius, segs=6):
    """Sweep a closed tubular handrail/strut cleanly along exact 3D points."""
    if len(pts) < 2:
        return
    vecs = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(vecs):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = ((vecs[i] - vecs[i - 1]).normalized() + (vecs[i + 1] - vecs[i]).normalized()).normalized()
            if t.length < 1e-4:
                t = (vecs[i + 1] - vecs[i]).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * radius))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def bm_append_sloped_glass_quad(bm, p_bl, p_br, p_tr, p_tl, thickness=0.012):
    """Append a thin closed sloped architectural glass panel along a stair balustrade."""
    v_bl, v_br, v_tr, v_tl = Vector(p_bl), Vector(p_br), Vector(p_tr), Vector(p_tl)
    n = (v_br - v_bl).cross(v_tl - v_bl).normalized()
    off = n * (thickness * 0.5)
    f0 = [bm.verts.new(p + off) for p in (v_bl, v_br, v_tr, v_tl)]
    b0 = [bm.verts.new(p - off) for p in (v_bl, v_br, v_tr, v_tl)]
    bm.faces.new((f0[0], f0[1], f0[2], f0[3]))
    bm.faces.new((b0[3], b0[2], b0[1], b0[0]))
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((b0[i], b0[ni], f0[ni], f0[i]))


def bm_append_shrub_cluster(bm_dark, bm_mid, bm_light, cx, cy, z_base, sx, sy, sh, rng):
    """Sculpt dense, organic manicured dark-emerald boxwood hedges inside a planter."""
    n_x = max(2, int(round(sx / 0.175)))
    n_y = max(1, int(round(sy / 0.175)))
    idx = 0
    for ix in range(n_x):
        for iy in range(n_y):
            tx = -0.5 + (ix + 0.5) / n_x
            ty = -0.5 + (iy + 0.5) / n_y
            jx = rng.uniform(-0.016, 0.016)
            jy = rng.uniform(-0.014, 0.014)
            px = cx + tx * (sx * 0.78) + jx
            py = cy + ty * (sy * 0.54) + jy
            rx = min(sx / max(1.5, n_x * 0.72), sy * 0.66) * rng.uniform(0.98, 1.16)
            ry = min(sy * 0.62, rx) * rng.uniform(0.96, 1.12)
            rx = max(0.060, min(rx, sx * 0.44))
            ry = max(0.056, min(ry, sy * 0.60))
            h_clump = sh * 1.14 * rng.uniform(0.88, 1.08)

            tmp = bmesh.new()
            bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
            for v in tmp.verts:
                v.co.x *= rx * rng.uniform(0.90, 1.10)
                v.co.y *= ry * rng.uniform(0.90, 1.10)
                if v.co.z < 0.0:
                    v.co.z *= h_clump * 0.24
                else:
                    v.co.z *= h_clump * 0.80 * rng.uniform(0.92, 1.08)
            rot_m = rot_deg(yaw=rng.uniform(0.0, 360.0)).to_4x4()
            bmesh.ops.transform(
                tmp,
                matrix=Matrix.Translation(Vector((px, py, z_base + h_clump * 0.22))) @ rot_m,
                verts=tmp.verts,
            )
            bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
            dst = bm_dark if (idx % 3 == 0) else (bm_mid if (idx % 3 == 1) else bm_light)
            idx += 1
            vmap = [dst.verts.new(v.co) for v in tmp.verts]
            for f in tmp.faces:
                dst.faces.new([vmap[v.index] for v in f.verts])
            tmp.free()


def bm_to_obj(bm, name, mat, smooth=False):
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


def bm_to_pbr_ao_obj(
    bm,
    name,
    mat,
    scale=2.0,
    ground_z=0.0,
    ao_range=0.38,
    ao_dark=0.34,
    underside_dark=0.28,
    top_lift=0.08,
    tint_srgb=(1.0, 1.0, 1.0),
    smooth=False,
):
    obj = bm_to_obj(bm, name, mat, smooth=smooth)
    apply_box_uv_and_ao(
        obj,
        scale=scale,
        ground_z=ground_z,
        ao_range=ao_range,
        ao_dark=ao_dark,
        underside_dark=underside_dark,
        top_lift=top_lift,
        tint_srgb=tint_srgb,
    )
    return obj


def bm_to_vcol_ao_obj(
    bm,
    name,
    mat,
    base_hex,
    ground_z=0.0,
    ao_range=0.32,
    ao_dark=0.32,
    top_lift=0.10,
    underside_dark=0.26,
    smooth=False,
):
    obj = bm_to_obj(bm, name, mat, smooth=smooth)
    bake_miniature_ao_vcol(
        obj,
        base_hex=base_hex,
        ground_z=ground_z,
        ao_range=ao_range,
        ao_dark=ao_dark,
        top_lift=top_lift,
        underside_dark=underside_dark,
    )
    return obj


# ---------------------------------------------------------------------------
# Studio-Grade Textured PBR + Baked AO Materials (ACES Filmic Calibrated)
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Stark Plaza Floor Surface (medium silver-grey granite pavers, bold cyan grid traces,
    #    dark charcoal helipads with glowing "H" circles & central glowing Arc Reactor medallion)
    mats["board"] = make_textured_pbr_mat(
        "Stark_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "stark_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "stark_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "stark_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "stark_board_emissive.jpg"),
        metallic=0.08,
        roughness=0.50,
        normal_strength=0.95,
        emission_strength=0.92,
        mobile_mat_type=5,
        mobile_hex="#8b95a2",
        use_vcol_ao=False,
    )

    # 2. Dark Brushed-Titanium Architectural PBR + Baked AO (collector rim, helipad legs/trusses/
    #    stairs/fascia, central dais plinth & stairs, lobby elevator bays, pylon armored bases)
    mats["dark_titanium"] = load_shared_pbr_mat(
        "Stark_DarkTitanium",
        "shared_titanium_dark",
        metallic=0.68,
        roughness=0.34,
        normal_strength=0.95,
        mobile_mat_type=1,
        mobile_hex="#46505e",
        use_vcol_ao=True,
    )

    # 3. Riveted Gunmetal Armor PBR + Baked AO (bolted Stark equipment crates, recessed frame
    #    channel, armored machinery rings, pylon collar detailing)
    mats["gunmetal_armor"] = load_shared_pbr_mat(
        "Stark_GunmetalArmor",
        "shared_gunmetal_armor",
        metallic=0.64,
        roughness=0.38,
        normal_strength=1.00,
        mobile_mat_type=1,
        mobile_hex="#3a4350",
        use_vcol_ao=True,
    )

    # 4. Brushed Satin Silver-Titanium PBR + Baked AO (mitered top rim border rails, fluted
    #    lobby drum columns, curtain-wall mullions, cutaway wall coping caps)
    mats["brushed_steel"] = make_textured_pbr_mat(
        "Stark_BrushedSteel",
        albedo_path=os.path.join(TEX_DIR, "stark_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "stark_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "stark_wall_rough.jpg"),
        metallic=0.60,
        roughness=0.22,
        normal_strength=0.86,
        emission_strength=0.0,
        mobile_mat_type=1,
        mobile_hex="#b2c0d0",
        use_vcol_ao=True,
    )

    # 5. Architectural Cool Granite / Limestone Stone PBR + Baked AO (outer plaza aprons,
    #    under-helipad paving, reflecting pool coping, lobby steps, benches & planters)
    mats["granite_stone"] = load_shared_pbr_mat(
        "Stark_GraniteStone",
        "shared_limestone_artdeco",
        metallic=0.04,
        roughness=0.66,
        normal_strength=0.85,
        mobile_mat_type=7,
        mobile_hex="#9aa3ae",
        use_vcol_ao=True,
    )

    # 6. Hand-Painted Miniature AO Vertex-Color Buckets (1 draw call each, rich crevice/ground AO!)
    mats["metal_vcol"] = make_vcol_mat(
        "Stark_MetalAO",
        roughness=0.26,
        metallic=0.66,
        mobile_mat_type=1,
    )
    mats["foliage_vcol"] = make_vcol_mat(
        "Stark_FoliageAO",
        roughness=0.76,
        metallic=0.0,
        mobile_mat_type=0,
    )

    # 7. Glossy Dark-Tinted Canopy Glass & Deep Slate Pool Basin Bed
    mats["tinted_glass"] = make_diorama_mat(
        "Stark_TintedGlass", "#081421", roughness=0.07, metallic=0.26, mobile_mat_type=1,
    )
    mats["pool_bed"] = make_diorama_mat(
        "Stark_PoolBed", "#071a24", roughness=0.62, metallic=0.04, mobile_mat_type=0,
    )

    # 8. ACES-Calibrated Pure Saturated Emissives (strictly 1.15 .. 1.75 -> ZERO white bleaching!)
    mats["glow_cyan"] = make_diorama_mat(
        "Stark_GlowCyan", "#06b6d4", roughness=0.18,
        emission_hex="#06b6d4", emission_strength=1.60, mobile_mat_type=3,
    )
    mats["glow_cyan_core"] = make_diorama_mat(
        "Stark_GlowCyanCore", "#22d3ee", roughness=0.14,
        emission_hex="#22d3ee", emission_strength=1.72, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Stark_GlowRed", "#dc2626", roughness=0.18,
        emission_hex="#ef4444", emission_strength=1.55, mobile_mat_type=3,
    )

    # 9. Translucent Architectural Glass, Dark-Cyan Lobby Curtain Wall, Dark-Teal Water & Holo Shell
    mats["lobby_glass"] = make_diorama_mat(
        "Stark_LobbyGlass", "#143e52", roughness=0.07, metallic=0.24,
        emission_hex="#0a3b4e", emission_strength=0.18, alpha=0.60, mobile_mat_type=4,
    )
    mats["lobby_glass"].use_backface_culling = False

    mats["rail_glass"] = make_diorama_mat(
        "Stark_RailGlass", "#7dd3fc", roughness=0.07, metallic=0.12,
        emission_hex="#06b6d4", emission_strength=0.24, alpha=0.42, mobile_mat_type=4,
    )
    mats["rail_glass"].use_backface_culling = False

    mats["holo_cyan"] = make_diorama_mat(
        "Stark_HoloCyan", "#06b6d4", roughness=0.10, metallic=0.04,
        emission_hex="#22d3ee", emission_strength=1.42, alpha=0.36, mobile_mat_type=4,
    )
    mats["holo_cyan"].use_backface_culling = False

    mats["pool_water"] = make_diorama_mat(
        "Stark_PoolWater", "#154c5e", roughness=0.06, metallic=0.24,
        emission_hex="#0c4f66", emission_strength=0.18, alpha=0.80, mobile_mat_type=4,
    )
    mats["pool_water"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved 16x12 Stark Plaza Surface + Open-Underneath Helipad Ground Paving
# ---------------------------------------------------------------------------

def build_board_surface(mats):
    rng = random.Random(616)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            coord = (gx, gy)
            if coord in HELIPAD_TILES:
                delta = rng.uniform(-0.010, 0.012)
                top_srgb = hex_vary("#2c3440", delta=delta)
                # Neutral bright AO tint so shared_titanium_dark shows true rich dark titanium + vertical AO!
                side_srgb = hex_vary("#dce4ee", delta=delta * 0.3)
                zt = elev_z(1)          # 0.442
                zb = zt - 0.112         # 0.330 -> crisp 11.2cm cantilevered open-underneath helipad slab!
            elif coord in CENTER_TERRACE_TILES:
                delta = rng.uniform(-0.008, 0.010)
                top_srgb = hex_vary("#949eaa", delta=delta)
                side_srgb = hex_vary("#dce4ee", delta=delta * 0.3)
                zt = elev_z(1)          # 0.442
                zb = -0.045             # Solid architectural stepped plinth down to plaza floor
            else:
                checker = 0.010 if ((gx + gy) % 2 == 0) else -0.008
                delta = checker + rng.uniform(-0.008, 0.008)
                top_srgb = hex_vary("#8c96a2", delta=delta)
                side_srgb = hex_vary("#bac4d0", delta=delta * 0.3)
                zt = elev_z(0)          # -0.008
                zb = -0.056

            tile_specs[coord] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.020 if coord not in ELEV_TILES else 0.018,
                "bevel_z": 0.012,
                "shrink": 0.006,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_StarkPlazaGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["dark_titanium"],
        wall_uv_scale=1.6,
    )
    objs.append(floor_obj)

    # Sealed dark mortar sub-slab cleanly 16mm below floor top (zero Z-fighting!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.056), (W + 0.04, H + 0.04, 0.064))
    objs.append(bm_to_vcol_ao_obj(bm_m, "Floor_MortarBack", mats["foliage_vcol"], "#1a2028", ground_z=-0.09))

    # Textured cool silver-grey architectural granite paving underneath the 10 open-frame helipad tiles!
    bm_under = bmesh.new()
    for gx, gy in HELIPAD_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_under, (bx, by, -0.026), (0.986, 0.986, 0.036))
    objs.append(bm_to_pbr_ao_obj(
        bm_under,
        "Floor_UnderHelipadPaving",
        mats["granite_stone"],
        scale=2.0,
        ground_z=-0.045,
        ao_range=0.20,
        ao_dark=0.22,
        tint_srgb=(0.66, 0.71, 0.77),  # Natural cast-shadow tone underneath cantilevered helipads!
    ))

    return objs


# ---------------------------------------------------------------------------
# 2. Sleek Dark Brushed-Titanium Beveled Collector Frame + Recessed Cyan LEDs
# ---------------------------------------------------------------------------

def build_titanium_frame_and_apron(mats):
    """
    Concept-exact dark brushed-titanium beveled collector plinth (`SLAB_BOT_Z=-0.38`
    to `z=+0.036`, South edge strictly <= 0.04m!):
      - Continuous beveled dark brushed-titanium rim (`shared_titanium_dark` + AO)
        with razor-clean mitered corners (no bulky protruding blocks!).
      - Crisp brushed satin silver-titanium mitered top border rails (`z=+0.016..+0.036`).
      - Deep recessed riveted gunmetal perimeter channel (`shared_gunmetal_armor` + AO).
      - Long, vivid glowing electric-cyan horizontal LED strips (`emission=1.60`)
        recessed cleanly inside ALL 4 exterior rim walls!
      - Cool silver-grey textured granite outer aprons matching the 16x12 plaza pavers!
    """
    objs = []
    bm_dark_rim = bmesh.new()
    bm_top_rail = bmesh.new()
    bm_chan = bmesh.new()
    bm_cyan = bmesh.new()
    bm_granite = bmesh.new()

    tot_w = X_OUT * 2.0                         # 17.76
    tot_h = Y_NORTH_OUT - Y_SOUTH_OUT           # 14.46
    yc_all = (Y_NORTH_OUT + Y_SOUTH_OUT) * 0.5  # +0.81

    # 1. Solid gunmetal under-tray & deeply recessed side channel back-core (z = -0.380..-0.056)
    bm_append_box(bm_chan, (0.0, yc_all, -0.340), (tot_w - 0.06, tot_h - 0.06, 0.080))
    bm_append_box(bm_chan, (0.0, yc_all, -0.175), (tot_w - 0.18, tot_h - 0.18, 0.270))

    # 2. Lower continuous beveled dark brushed-titanium base plinth rail (z = -0.380..-0.264)
    z_bot_c = -0.322
    h_bot = 0.116
    bm_append_box(bm_dark_rim, (0.0, Y_SOUTH_OUT + FRAME_W * 0.5, z_bot_c), (tot_w, FRAME_W, h_bot), bevel=0.014)
    bm_append_box(bm_dark_rim, (0.0, Y_NORTH_OUT - FRAME_W * 0.5, z_bot_c), (tot_w, FRAME_W, h_bot), bevel=0.014)
    bm_append_box(bm_dark_rim, (-(X_OUT - FRAME_W * 0.5), yc_all, z_bot_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.02, h_bot), bevel=0.014)
    bm_append_box(bm_dark_rim, ( (X_OUT - FRAME_W * 0.5), yc_all, z_bot_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.02, h_bot), bevel=0.014)

    # 3. Upper continuous beveled dark brushed-titanium rim body (z = -0.072..+0.020)
    z_up_c = -0.026
    h_up = 0.092
    bm_append_box(bm_dark_rim, (0.0, Y_SOUTH_OUT + FRAME_W * 0.5, z_up_c), (tot_w, FRAME_W, h_up), bevel=0.012)
    bm_append_box(bm_dark_rim, (0.0, Y_NORTH_OUT - FRAME_W * 0.5, z_up_c), (tot_w, FRAME_W, h_up), bevel=0.012)
    bm_append_box(bm_dark_rim, (-(X_OUT - FRAME_W * 0.5), yc_all, z_up_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.02, h_up), bevel=0.012)
    bm_append_box(bm_dark_rim, ( (X_OUT - FRAME_W * 0.5), yc_all, z_up_c), (FRAME_W, tot_h - 2.0 * FRAME_W + 0.02, h_up), bevel=0.012)

    # 4. Sleek Flush Mitered Dark-Titanium Corner Stiles & Slim Mid-Span Dividers (framing recessed LED bars!)
    for sx in (-1.0, 1.0):
        for y_c in (Y_SOUTH_OUT + FRAME_W * 0.5, Y_NORTH_OUT - FRAME_W * 0.5):
            bm_append_box(
                bm_dark_rim,
                (sx * (X_OUT - FRAME_W * 0.5), y_c, -0.172),
                (FRAME_W - 0.004, FRAME_W - 0.004, 0.392),
            )
    # Slim center channel bridges framing twin crisp LED light runs along each side (exact concept art detail!)
    for y_face in (Y_SOUTH_OUT + 0.045, Y_NORTH_OUT - 0.045):
        bm_append_box(bm_dark_rim, (0.0, y_face, -0.168), (0.48, 0.09, 0.210))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_dark_rim, (sx * (X_OUT - 0.045), yc_all, -0.168), (0.09, 0.44, 0.210))

    # 5. Crisp Satin Silver-Titanium Mitered Top Border Rails (z = +0.016..+0.036, cleanly proud >= 14mm!)
    # True 45-degree mitered perimeter rail framing the entire tabletop diorama top edge!
    rail_w = 0.36
    rail_in_x = X_APRON + 0.02
    rail_out_x = rail_in_x + rail_w
    rail_in_ys = Y_SOUTH_BOARD - 0.02
    rail_out_ys = rail_in_ys - rail_w
    rail_in_yn = Y_NORTH_APRON + 0.02
    rail_out_yn = rail_in_yn + rail_w

    miter_quads = [
        # South rail
        [(-rail_out_x, rail_out_ys), (rail_out_x, rail_out_ys), (rail_in_x, rail_in_ys), (-rail_in_x, rail_in_ys)],
        # North rail
        [(-rail_in_x, rail_in_yn), (rail_in_x, rail_in_yn), (rail_out_x, rail_out_yn), (-rail_out_x, rail_out_yn)],
        # West rail
        [(-rail_out_x, rail_out_ys), (-rail_in_x, rail_in_ys), (-rail_in_x, rail_in_yn), (-rail_out_x, rail_out_yn)],
        # East rail
        [(rail_in_x, rail_in_ys), (rail_out_x, rail_out_ys), (rail_out_x, rail_out_yn), (rail_in_x, rail_in_yn)],
    ]
    for q in miter_quads:
        bm_append_tapered_prism(bm_top_rail, q, q, 0.008, 0.034)

    # 6. Long, Vivid Recessed Glowing Electric-Cyan Horizontal LED Bars along ALL 4 exterior rim walls!
    led_z = -0.168
    led_h = 0.044
    led_t = 0.036
    # Inset 34mm behind outer rim edge and protruding 56mm cleanly from dark channel core -> ZERO Z-fighting!
    for y_led in (Y_SOUTH_OUT + 0.052, Y_NORTH_OUT - 0.052):
        for seg_cx in (-4.38, 4.38):
            bm_append_box(bm_cyan, (seg_cx, y_led, led_z), (7.55, led_t, led_h))
    for sx in (-1.0, 1.0):
        x_led = sx * (X_OUT - 0.052)
        for seg_cy in (yc_all - 3.60, yc_all + 3.60):
            bm_append_box(bm_cyan, (x_led, seg_cy, led_z), (led_t, 5.95, led_h))

    # 7. Cool Silver-Grey Textured Architectural Granite Outer Aprons (strictly OUTSIDE 16x12 board!)
    ap_z = -0.036
    ap_h = 0.056  # top flush at -0.008
    side_len = Y_NORTH_APRON - Y_SOUTH_BOARD
    side_yc = (Y_NORTH_APRON + Y_SOUTH_BOARD) * 0.5
    for sx in (-1.0, 1.0):
        bm_append_box(bm_granite, (sx * 8.240, side_yc, ap_z), (0.456, side_len + 0.02, ap_h))

    # North outer terrace apron surrounding the twin recessed reflecting pools (pools cut out at bx in ±[4.75..7.55], by in [+6.30..+7.38])
    bm_append_box(bm_granite, (0.0, 6.822, ap_z), (9.50, 1.615, ap_h))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_granite, (sx * 6.38, 6.158, ap_z), (3.28, 0.285, ap_h))
        bm_append_box(bm_granite, (sx * 6.38, 7.505, ap_z), (3.28, 0.250, ap_h))
        bm_append_box(bm_granite, (sx * 7.785, 6.840, ap_z), (0.470, 1.120, ap_h))

    objs.append(bm_to_pbr_ao_obj(
        bm_dark_rim, "Frame_DarkTitaniumRim", mats["dark_titanium"],
        scale=2.2, ground_z=SLAB_BOT_Z, ao_range=0.22, ao_dark=0.34, top_lift=0.06,
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_top_rail, "Frame_SilverMiterRail", mats["brushed_steel"],
        scale=2.4, ground_z=-0.02, ao_range=0.05, ao_dark=0.10, top_lift=0.12,
        tint_srgb=(1.12, 1.15, 1.18),
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_chan, "Frame_GunmetalChannel", mats["gunmetal_armor"],
        scale=1.8, ground_z=SLAB_BOT_Z, ao_range=0.30, ao_dark=0.40,
        tint_srgb=(0.72, 0.76, 0.82),
    ))
    objs.append(bm_to_obj(bm_cyan, "Frame_PerimeterCyanLED", mats["glow_cyan"]))
    objs.append(bm_to_pbr_ao_obj(
        bm_granite, "Frame_OuterPlazaApron", mats["granite_stone"],
        scale=3.8, ground_z=-0.04, ao_range=0.16, ao_dark=0.16, top_lift=0.04,
        tint_srgb=(0.80, 0.85, 0.91),
    ))
    return objs


# ---------------------------------------------------------------------------
# 3. North Stark Tower Lobby Facade + Twin Shimmering Dark-Teal Reflecting Pools
# ---------------------------------------------------------------------------

def build_north_backdrop_and_pools(mats):
    """
    Signature concept-art North backdrop strictly outside the playable grid (by > +6.06):
      - Sleek modern Stark Tower ground-floor cutaway architectural lobby:
          * Heavy fluted brushed dark-titanium structural elevator/vestibule bays
            (`shared_titanium_dark` + AO) with open architectural section-cut hollow
            tops, crisp brushed-steel top coping, gleaming fluted cylindrical columns,
            and recessed dark revolving glass entrance portals.
          * Gleaming reflective dark-cyan curtain-wall glass panels with dense crisp
            vertical silver-titanium mullions and horizontal transoms.
          * Recessed 3-step cool-granite grand entrance staircase & manicured dark-emerald
            boxwood planter strips.
      - Twin symmetrical recessed dark-teal water reflecting pools (`#113946`, glossy
        roughness 0.09, rippled specular highlights, cool-granite stone coping, rimmed
        by lush dark-emerald boxwood hedges & glowing cyan low bollard posts).
    """
    objs = []
    rng = random.Random(709)

    bm_dark_ti = bmesh.new()
    bm_steel = bmesh.new()
    bm_gun = bmesh.new()
    bm_glass = bmesh.new()
    bm_tint = bmesh.new()
    bm_cyan = bmesh.new()
    bm_stone = bmesh.new()
    bm_soil = bmesh.new()
    bm_sd = bmesh.new()
    bm_sm = bmesh.new()
    bm_sl = bmesh.new()
    bm_pool_bed = bmesh.new()
    bm_water = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # --- A. Stark Tower Architectural Lobby Facade (by = +6.48 .. +7.48) ---
    # 1. Wide 3-Step Recessed Granite Entrance Staircase (bx in [-1.42..+1.42], by in [+6.08..+6.48])
    for step_i in range(3):
        sy0 = 6.08 + step_i * 0.132
        sy1 = 6.52
        sz_top = z_gnd + (step_i + 1) * 0.048
        bm_append_box(
            bm_stone,
            (0.0, (sy0 + sy1) * 0.5, (z_gnd + sz_top) * 0.5),
            (2.84 - step_i * 0.04, sy1 - sy0, sz_top - z_gnd),
        )
        bm_append_box(bm_steel, (0.0, sy0 + 0.012, sz_top - 0.002), (2.84 - step_i * 0.04, 0.022, 0.012))

    # Lobby raised granite threshold plinth (bx in [-4.50..+4.50], by in [+6.52..+7.46], top z=+0.136)
    bm_append_box(bm_stone, (0.0, 6.99, 0.064), (8.98, 0.94, 0.144))

    # 2. Twin Heavy Fluted Brushed Dark-Titanium Structural Elevator / Vestibule Bays (bx = ±1.78, H = 1.48m)
    vest_h = 1.48
    for sx in (-1.0, 1.0):
        vx = sx * 1.78
        vy_front = 6.58
        vy_back = 7.42
        vy_mid = (vy_front + vy_back) * 0.5
        wt = 0.14

        # Open-top cutaway heavy structural U-walls (dark brushed titanium!)
        bm_append_box(bm_dark_ti, (vx - 0.54, vy_mid, z_gnd + vest_h * 0.5), (wt, 0.84, vest_h))
        bm_append_box(bm_dark_ti, (vx + 0.54, vy_mid, z_gnd + vest_h * 0.5), (wt, 0.84, vest_h))
        bm_append_box(bm_dark_ti, (vx, vy_back - wt * 0.5, z_gnd + vest_h * 0.5), (1.18, wt, vest_h))
        # Front overhead lintel beam bridging the twin fluted columns (leaving interior section-cut hollow!)
        bm_append_box(bm_dark_ti, (vx, vy_front + 0.07, z_gnd + vest_h - 0.085), (1.12, 0.17, 0.17))

        # Crisp brushed-steel top section-cut coping rims crowning the cutaway elevator bays!
        bm_append_box(bm_steel, (vx - 0.54, vy_mid, z_gnd + vest_h + 0.016), (wt + 0.032, 0.88, 0.034))
        bm_append_box(bm_steel, (vx + 0.54, vy_mid, z_gnd + vest_h + 0.016), (wt + 0.032, 0.88, 0.034))
        bm_append_box(bm_steel, (vx, vy_back - wt * 0.5, z_gnd + vest_h + 0.016), (1.24, wt + 0.032, 0.034))
        bm_append_box(bm_steel, (vx, vy_front + 0.07, z_gnd + vest_h + 0.016), (1.18, 0.20, 0.034))

        # Recessed dark lobby vestibule floor + crisp glowing electric-cyan threshold strip!
        bm_append_box(bm_gun, (vx, vy_mid, z_gnd + 0.156), (0.94, 0.68, 0.042))
        bm_append_box(bm_cyan, (vx, vy_front + 0.28, z_gnd + 0.184), (0.72, 0.044, 0.016))

        # Signature Twin Heavy Fluted Brushed-Steel Cylindrical Drum Columns!
        for c_off in (-0.42, 0.42):
            cx_col = vx + c_off
            bm_append_cyl(bm_steel, (cx_col, vy_front + 0.04, z_gnd + (vest_h - 0.02) * 0.5), 0.198, 0.198, vest_h - 0.02, segs=12)
            # 5 Vertical architectural fluting ribs catching crisp studio metallic highlights!
            for fi in range(5):
                fang = -math.pi * 0.84 + fi * (math.pi * 0.68 / 4.0) - math.pi * 0.16
                bm_append_box(
                    bm_dark_ti,
                    (cx_col + 0.200 * math.cos(fang), vy_front + 0.04 + 0.200 * math.sin(fang), z_gnd + vest_h * 0.5),
                    (0.020, 0.020, vest_h - 0.16),
                )
            bm_append_cyl(bm_gun, (cx_col, vy_front + 0.04, z_gnd + 0.068), 0.216, 0.216, 0.136, segs=12)
            bm_append_cyl(bm_dark_ti, (cx_col, vy_front + 0.04, z_gnd + vest_h * 0.50), 0.212, 0.212, 0.040, segs=12)
            bm_append_cyl(bm_dark_ti, (cx_col, vy_front + 0.04, z_gnd + vest_h - 0.095), 0.216, 0.216, 0.048, segs=12)

        # Recessed glossy dark-tinted lobby entrance doors & crisp vertical brushed-steel door stiles!
        bm_append_box(bm_tint, (vx, vy_front + 0.34, z_gnd + 0.68), (0.64, 0.042, 1.06))
        bm_append_box(bm_steel, (vx, vy_front + 0.30, z_gnd + 0.68), (0.042, 0.064, 1.06))
        bm_append_box(bm_steel, (vx, vy_front + 0.30, z_gnd + 0.98), (0.66, 0.064, 0.042))
        bm_append_box(bm_glass, (vx, vy_front + 0.14, z_gnd + 1.18), (0.60, 0.024, 0.26))

    # 3. Central Reflective Dark-Cyan Curtain Wall Linking Twin Vestibule Bays (bx in [-1.18..+1.18])
    curt_h = 1.26
    bm_append_box(bm_glass, (0.0, 6.96, z_gnd + 0.14 + (curt_h - 0.14) * 0.5), (2.34, 0.026, curt_h - 0.14))
    bm_append_box(bm_dark_ti, (0.0, 6.96, z_gnd + curt_h + 0.032), (2.46, 0.14, 0.072))
    bm_append_box(bm_steel, (0.0, 6.96, z_gnd + curt_h + 0.072), (2.48, 0.15, 0.022))
    bm_append_box(bm_steel, (0.0, 6.92, z_gnd + 0.88), (2.36, 0.070, 0.038))
    bm_append_box(bm_gun, (0.0, 6.96, z_gnd + 0.16), (2.38, 0.095, 0.056))
    # 7 crisp vertical silver-titanium curtain-wall structural fin mullions!
    for k in range(7):
        mx = -0.96 + k * 0.32
        bm_append_box(bm_steel, (mx, 6.92, z_gnd + 0.14 + (curt_h - 0.12) * 0.5), (0.042, 0.096, curt_h - 0.12))

    # 4. Twin Symmetrical Flanking Dark-Cyan Curtain Wings + Heavy L-Shaped Dark-Titanium Cutaway End Piers!
    wing_h = 1.24
    for sx in (-1.0, 1.0):
        x_in = sx * 2.38
        x_out = sx * 4.44
        x_mid = (x_in + x_out) * 0.5
        w_len = abs(x_out - x_in)

        bm_append_box(bm_glass, (x_mid, 7.16, z_gnd + 0.14 + (wing_h - 0.14) * 0.5), (w_len, 0.026, wing_h - 0.14))
        bm_append_box(bm_dark_ti, (x_mid, 7.16, z_gnd + wing_h + 0.032), (w_len + 0.12, 0.14, 0.072))
        bm_append_box(bm_steel, (x_mid, 7.16, z_gnd + wing_h + 0.072), (w_len + 0.14, 0.15, 0.022))
        bm_append_box(bm_steel, (x_mid, 7.12, z_gnd + 0.82), (w_len, 0.068, 0.036))
        bm_append_box(bm_gun, (x_mid, 7.16, z_gnd + 0.15), (w_len + 0.04, 0.100, 0.056))
        # 7 crisp vertical silver-titanium fin mullions per wing!
        for k in range(7):
            fx = x_in + sx * (0.20 + k * 0.30)
            bm_append_box(bm_steel, (fx, 7.12, z_gnd + 0.14 + (wing_h - 0.12) * 0.5), (0.042, 0.106, wing_h - 0.12))

        # Bold L-shaped dark brushed-titanium cutaway architectural end pier wrapping forward!
        bm_append_box(bm_dark_ti, (x_out, 7.05, z_gnd + (wing_h + 0.12) * 0.5), (0.17, 0.64, wing_h + 0.12))
        bm_append_box(bm_dark_ti, (x_out - sx * 0.18, 6.76, z_gnd + (wing_h + 0.08) * 0.5), (0.29, 0.16, wing_h + 0.08))
        bm_append_box(bm_steel, (x_out, 7.05, z_gnd + wing_h + 0.136), (0.20, 0.68, 0.036))
        bm_append_box(bm_steel, (x_out - sx * 0.18, 6.76, z_gnd + wing_h + 0.096), (0.32, 0.19, 0.036))

        # Long lush dark-emerald manicured boxwood planter strip hugging each glass wing (by = +6.76)!
        pl_x = sx * 3.34
        bm_append_box(bm_stone, (pl_x, 6.76, z_gnd + 0.095), (1.76, 0.36, 0.19))
        bm_append_box(bm_soil, (pl_x, 6.76, z_gnd + 0.182), (1.64, 0.26, 0.026))
        bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, pl_x, 6.76, z_gnd + 0.184, 1.62, 0.28, 0.24, rng)

        # Crisp stone planter bed flanking the entrance vestibule columns (by = +6.28)!
        ent_px = sx * 1.98
        bm_append_box(bm_stone, (ent_px, 6.28, z_gnd + 0.085), (0.88, 0.28, 0.17))
        bm_append_box(bm_soil, (ent_px, 6.28, z_gnd + 0.162), (0.78, 0.20, 0.022))
        bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, ent_px, 6.28, z_gnd + 0.164, 0.76, 0.21, 0.19, rng)

    # --- B. Twin Symmetrical Recessed Dark-Teal Reflecting Water Pools (NW & NE, by = +6.30..+7.38) ---
    for sx in (-1.0, 1.0):
        px_c = sx * 6.15     # spans bx in [4.75 .. 7.55] -> 2.80m wide!
        py_c = 6.84          # spans by in [6.30 .. 7.38] -> 1.08m deep!
        pw = 2.80
        pd = 1.08
        z_bed = -0.160
        z_wat = -0.022       # 138mm above basin bed, 46mm below coping top -> ZERO Z-fighting!

        # Deep dark-slate recessed pool basin bed & inner vertical walls
        bm_append_box(bm_pool_bed, (px_c, py_c, z_bed - 0.025), (pw + 0.08, pd + 0.08, 0.050))
        bm_append_box(bm_pool_bed, (px_c, py_c - pd * 0.5 - 0.03, -0.075), (pw + 0.12, 0.06, 0.180))
        bm_append_box(bm_pool_bed, (px_c, py_c + pd * 0.5 + 0.03, -0.075), (pw + 0.12, 0.06, 0.180))
        bm_append_box(bm_pool_bed, (px_c - pw * 0.5 - 0.03, py_c, -0.075), (0.06, pd + 0.06, 0.180))
        bm_append_box(bm_pool_bed, (px_c + pw * 0.5 + 0.03, py_c, -0.075), (0.06, pd + 0.06, 0.180))

        # Crisp architectural stone pool coping surrounding the pool (top at z = +0.024)
        cw = 0.100
        cz = 0.002
        ch = 0.044
        bm_append_box(bm_stone, (px_c, py_c - pd * 0.5 - cw * 0.5, cz), (pw + cw * 2.0, cw, ch))
        bm_append_box(bm_stone, (px_c, py_c + pd * 0.5 + cw * 0.5, cz), (pw + cw * 2.0, cw, ch))
        bm_append_box(bm_stone, (px_c - pw * 0.5 - cw * 0.5, py_c, cz), (cw, pd + 0.02, ch))
        bm_append_box(bm_stone, (px_c + pw * 0.5 + cw * 0.5, py_c, cz), (cw, pd + 0.02, ch))

        # Recessed underwater glowing cyan cove accent strips along N/S inner pool walls (z = -0.095)
        bm_append_box(bm_cyan, (px_c, py_c - pd * 0.5 + 0.026, -0.095), (pw - 0.18, 0.026, 0.024))
        bm_append_box(bm_cyan, (px_c, py_c + pd * 0.5 - 0.026, -0.095), (pw - 0.18, 0.026, 0.024))
        for bx_off in (-0.82, 0.0, 0.82):
            bm_append_box(bm_gun, (px_c + bx_off, py_c, -0.112), (0.14, pd - 0.18, 0.044))

        # Shimmering Rippled Dark-Teal Water Surface (+Z normals, crisp sculptural breeze ripples!)
        nx, ny = 8, 3
        w_hx = pw * 0.5 + 0.004
        w_hy = pd * 0.5 + 0.004
        grid_v = []
        for iy in range(ny + 1):
            row = []
            fy = iy / ny
            wy = py_c - w_hy + fy * (2.0 * w_hy)
            for ix in range(nx + 1):
                fx = ix / nx
                wx = px_c - w_hx + fx * (2.0 * w_hx)
                interior = math.sin(fx * math.pi) * math.sin(fy * math.pi)
                phase = 0.0 if sx < 0 else 1.7
                dz = 0.0085 * interior * (
                    math.sin(fx * 11.0 + fy * 5.0 + phase) * 0.65
                    + math.cos(fx * 6.5 - fy * 8.0 + phase) * 0.35
                )
                row.append(bm_water.verts.new(Vector((wx, wy, z_wat + dz))))
            grid_v.append(row)
        for iy in range(ny):
            for ix in range(nx):
                bm_water.faces.new((
                    grid_v[iy][ix],
                    grid_v[iy][ix + 1],
                    grid_v[iy + 1][ix + 1],
                    grid_v[iy + 1][ix],
                ))

    # --- C. NW & NE Outer Corner Manicured Dark-Emerald Boxwood Planter Strips ---
    for sx in (-1.0, 1.0):
        cx_p = sx * 8.16
        bm_append_box(bm_stone, (cx_p, 6.82, z_gnd + 0.085), (0.44, 1.38, 0.17))
        bm_append_box(bm_soil, (cx_p, 6.82, z_gnd + 0.162), (0.34, 1.26, 0.022))
        bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, cx_p, 6.82, z_gnd + 0.164, 0.34, 1.24, 0.23, rng)

    # --- D. 6 Sleek Dark-Titanium & Glowing Electric-Cyan Architectural Bollard Lights ---
    for sx in (-1.0, 1.0):
        for by_b in (-4.85, 3.35, 5.75):
            bx_b = sx * 8.24
            bm_append_cyl(bm_gun, (bx_b, by_b, z_gnd + 0.022), 0.088, 0.080, 0.044, segs=8)
            bm_append_cyl(bm_dark_ti, (bx_b, by_b, z_gnd + 0.104), 0.062, 0.062, 0.124, segs=8)
            bm_append_cyl(bm_cyan, (bx_b, by_b, z_gnd + 0.252), 0.052, 0.052, 0.176, segs=8)
            for ang_g in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
                bm_append_box(
                    bm_dark_ti,
                    (bx_b + 0.056 * math.cos(ang_g), by_b + 0.056 * math.sin(ang_g), z_gnd + 0.252),
                    (0.016, 0.016, 0.184),
                )
            bm_append_cyl(bm_steel, (bx_b, by_b, z_gnd + 0.354), 0.070, 0.064, 0.030, segs=8)

    objs.append(bm_to_pbr_ao_obj(
        bm_dark_ti, "Backdrop_LobbyDarkTitanium", mats["dark_titanium"],
        scale=1.9, ground_z=z_gnd, ao_range=0.38, ao_dark=0.30, top_lift=0.09,
        tint_srgb=(1.08, 1.11, 1.15),
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_steel, "Backdrop_LobbyBrushedSteel", mats["brushed_steel"],
        scale=1.6, ground_z=z_gnd, ao_range=0.34, ao_dark=0.18, top_lift=0.14,
        tint_srgb=(1.18, 1.22, 1.26),
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_gun, "Backdrop_LobbyGunmetal", mats["gunmetal_armor"],
        scale=1.4, ground_z=z_gnd, ao_range=0.28, ao_dark=0.32,
    ))
    objs.append(bm_to_obj(bm_glass, "Backdrop_LobbyGlass", mats["lobby_glass"]))
    objs.append(bm_to_obj(bm_tint, "Backdrop_LobbyDoors", mats["tinted_glass"]))
    objs.append(bm_to_obj(bm_cyan, "Backdrop_CyanAccents", mats["glow_cyan"]))
    objs.append(bm_to_pbr_ao_obj(
        bm_stone, "Backdrop_StoneCopingPlanters", mats["granite_stone"],
        scale=2.4, ground_z=z_gnd, ao_range=0.20, ao_dark=0.22, top_lift=0.07,
        tint_srgb=(0.90, 0.94, 0.98),
    ))
    objs.append(bm_to_vcol_ao_obj(bm_soil, "Backdrop_PlanterSoil", mats["foliage_vcol"], "#261d16", ground_z=z_gnd + 0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sd, "Backdrop_ShrubsDark", mats["foliage_vcol"], "#1a5c1d", ground_z=z_gnd + 0.16, ao_dark=0.18, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sm, "Backdrop_ShrubsMid", mats["foliage_vcol"], "#2b7d26", ground_z=z_gnd + 0.16, ao_dark=0.18, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sl, "Backdrop_ShrubsLight", mats["foliage_vcol"], "#469931", ground_z=z_gnd + 0.16, ao_dark=0.16, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_obj(bm_pool_bed, "Backdrop_PoolBasins", mats["pool_bed"]))
    objs.append(bm_to_obj(bm_water, "Backdrop_ReflectingWater", mats["pool_water"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 4. Central 2x2 Elevated Arc Reactor Terrace: Sculpted Low-Profile 3D Core,
#    Wide S/W/E Modern Stairs, Cyan-Tinted Glass Balustrades & 4 Corner Planters
# ---------------------------------------------------------------------------

def _append_modern_stair_to_bm(bm_step, bm_curb, bm_nosing, bx, by, z_low, z_high, direction, width, steps=6, run=0.40):
    """Append a crisp textured dark-titanium staircase with bright brushed-silver step nosings."""
    step_d = run / steps
    step_h = (z_high - z_low) / steps
    hw = width * 0.5

    def to_world(u, v, z):
        if direction == '+X':
            return Vector((bx + u, by + v, z))
        if direction == '-X':
            return Vector((bx - u, by - v, z))
        if direction == '+Y':
            return Vector((bx - v, by + u, z))
        return Vector((bx + v, by - u, z))  # '-Y'

    rot_yaw = {'+X': 0.0, '-X': 180.0, '+Y': 90.0, '-Y': -90.0}[direction]
    rm = rot_deg(yaw=rot_yaw)

    hw_s = hw + 0.010
    for i in range(steps):
        u0 = -run * 0.5 + i * step_d
        u1 = -run * 0.5 + (i + 1) * step_d
        zs = z_low + (i + 1) * step_h
        if i == steps - 1:
            zs = min(zs, z_high - 0.006)
        zb = z_low - 0.018
        uc = (u0 + u1) * 0.5
        bm_append_box(
            bm_step,
            to_world(uc, 0.0, (zb + zs) * 0.5),
            (step_d + 0.004, hw_s * 2.0, zs - zb),
            rot_mat3=rm,
        )
        # Bright metallic anti-slip front step nosing cleanly proud at front lip!
        bm_append_box(
            bm_nosing,
            to_world(u0 + 0.011, 0.0, zs - 0.003),
            (0.022, width - 0.012, 0.014),
            rot_mat3=rm,
        )

    # Twin sloped architectural dark-titanium side stringer curbs
    cw = 0.064
    for side_s in (-1.0, 1.0):
        v0 = side_s * (hw + cw * 0.5)
        pts = [
            to_world(-run * 0.5, v0 - cw * 0.5, z_low - 0.018),
            to_world( run * 0.5 + 0.02, v0 - cw * 0.5, z_low - 0.018),
            to_world( run * 0.5 + 0.02, v0 + cw * 0.5, z_low - 0.018),
            to_world(-run * 0.5, v0 + cw * 0.5, z_low - 0.018),
            to_world(-run * 0.5, v0 - cw * 0.5, z_low + 0.095),
            to_world( run * 0.5 + 0.02, v0 - cw * 0.5, z_high + 0.048),
            to_world( run * 0.5 + 0.02, v0 + cw * 0.5, z_high + 0.048),
            to_world(-run * 0.5, v0 + cw * 0.5, z_low + 0.095),
        ]
        vs = [bm_curb.verts.new(p) for p in pts]
        bm_curb.faces.new((vs[4], vs[5], vs[6], vs[7]))
        bm_curb.faces.new((vs[0], vs[3], vs[7], vs[4]))
        bm_curb.faces.new((vs[0], vs[1], vs[5], vs[4]))
        bm_curb.faces.new((vs[2], vs[3], vs[7], vs[6]))
        bm_curb.faces.new((vs[1], vs[2], vs[6], vs[5]))


def build_central_terrace_details(mats):
    """
    Central 2x2 Elevated Arc Reactor Terrace ((7,5),(8,5),(7,6),(8,6), elev_z(1)=0.442):
      - Sculpted low-profile 3D circular Stark Arc Reactor core flush with the center deck:
        10 segmented dark-titanium radial coil fins + machined metallic rings strictly
        <= elev_z(1) + 0.008 under hero footprints, encircling a vivid glowing cyan-ice
        center core medallion (r <= 0.24m, completely outside all 4 hero base footprints!).
      - Wide modern dark-titanium staircases on South, West & East with bright silver
        step nosings and sloped translucent cyan-tinted glass stair balustrades!
      - Sleek translucent cyan-tinted glass corner & North balustrades framed in slim
        brushed-steel posts (>= 0.455m from every tile center!).
      - 4 lush dark-emerald manicured boxwood corner planter beds nestled tightly against
        the 4 dais base corners (SW, SE, NW, NE)!
    """
    objs = []
    rng = random.Random(404)
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_dark_ti = bmesh.new()
    bm_gun = bmesh.new()
    bm_steel_rail = bmesh.new()
    bm_bright_trim = bmesh.new()
    bm_arc_dark = bmesh.new()
    bm_arc_silver = bmesh.new()
    bm_glass = bmesh.new()
    bm_cyan = bmesh.new()
    bm_core = bmesh.new()
    bm_stone = bmesh.new()
    bm_soil = bmesh.new()
    bm_sd = bmesh.new()
    bm_sm = bmesh.new()
    bm_sl = bmesh.new()

    # 1. Sculpted Low-Profile 3D Circular Stark Arc Reactor Core Flush with Center Deck!
    # Embedded down into slab (z_bot = z_plat - 0.016) so ZERO floating edges!
    # Under hero footprints (r >= 0.30m): strictly z_top <= z_plat + 0.008 (= 0.450)!
    # Inside inner core (r <= 0.27m, strictly outside all 4 tile base discs r>=0.297m): crisp 13mm proud!
    bm_append_ring_tube(bm_arc_dark, (0.0, 0.0, 0.0), 0.775, 0.875, z_plat - 0.016, z_plat + 0.007, segs=16)
    bm_append_ring_tube(bm_arc_silver, (0.0, 0.0, 0.0), 0.755, 0.785, z_plat - 0.014, z_plat + 0.008, segs=16)
    bm_append_ring_tube(bm_arc_dark, (0.0, 0.0, 0.0), 0.340, 0.430, z_plat - 0.016, z_plat + 0.007, segs=14)
    bm_append_ring_tube(bm_arc_silver, (0.0, 0.0, 0.0), 0.315, 0.348, z_plat - 0.014, z_plat + 0.008, segs=14)

    # 10 Sculpted Radial Electromagnetic Coil Fins bridging inner & outer rings (flush <= z_plat + 0.008!)
    for k in range(10):
        ang = k * (2.0 * math.pi / 10.0) + math.pi / 10.0
        rm_k = rot_deg(yaw=math.degrees(ang))
        ca, sa = math.cos(ang), math.sin(ang)
        bm_append_box(
            bm_arc_dark,
            (0.595 * ca, 0.595 * sa, z_plat - 0.004),
            (0.370, 0.068, 0.022),  # top at z_plat + 0.007!
            rot_mat3=rm_k,
        )
        bm_append_box(
            bm_arc_silver,
            (0.595 * ca, 0.595 * sa, z_plat - 0.002),
            (0.345, 0.028, 0.020),  # crisp metallic spine top at z_plat + 0.008!
            rot_mat3=rm_k,
        )

    # Vivid Glowing Cyan-Ice Center Arc Reactor Core Medallion (r <= 0.26m, strictly clear of hero bases!)
    bm_append_ring_tube(bm_arc_dark, (0.0, 0.0, 0.0), 0.228, 0.272, z_plat - 0.014, z_plat + 0.013, segs=14)
    bm_append_cyl(bm_core, (0.0, 0.0, z_plat + 0.002), 0.228, 0.214, 0.026, segs=14)

    # 2. Stepped Dark-Titanium Dais Rim Trim & Glowing Cyan Lower Cove Accent on North Plinth Face
    bm_append_box(bm_dark_ti, (0.0, 1.014, z_plat - 0.032), (2.04, 0.030, 0.054))
    bm_append_box(bm_gun, (0.0, 1.012, z_gnd + 0.046), (1.98, 0.026, 0.092))
    bm_append_box(bm_cyan, (0.0, 1.028, z_gnd + 0.056), (1.00, 0.016, 0.020))
    # Subtle silver coping lip around all 4 top edges of the terrace plinth
    for sx in (-1.0, 1.0):
        bm_append_box(bm_dark_ti, (sx * 1.014, 0.0, z_plat - 0.032), (0.030, 2.04, 0.054))
    bm_append_box(bm_dark_ti, (0.0, -1.014, z_plat - 0.032), (2.04, 0.030, 0.054))

    # 3. Translucent Cyan-Tinted Architectural Glass Balustrades with Slim Brushed-Steel Posts
    #    (strictly >= 0.455m from every tile center!)
    def add_glass_railing(p0, p1):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.04:
            return
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(dy, dx)))
        rail_h = 0.228
        bm_append_box(bm_gun, (mx, my, z_plat + 0.016), (length, 0.026, 0.032), rot_mat3=rm)
        bm_append_box(bm_glass, (mx, my, z_plat + 0.122), (max(0.02, length - 0.02), 0.012, 0.176), rot_mat3=rm)
        bm_append_box(bm_bright_trim, (mx, my, z_plat + rail_h), (length + 0.018, 0.028, 0.020), rot_mat3=rm)
        n_posts = max(2, int(round(length / 0.48)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            pw = 0.030 if (i == 0 or i == n_posts - 1) else 0.018
            bm_append_box(bm_steel_rail, (px, py, z_plat + rail_h * 0.5), (pw, pw, rail_h + 0.010))

    # Full North balustrade + sleek corner returns wrapping around South, West, and East staircases!
    terrace_rails = [
        ((-0.97,  0.97), ( 0.97,  0.97)),  # Full North edge glass balustrade
        ((-0.97, -0.97), (-0.48, -0.97)),  # South-West corner return
        (( 0.48, -0.97), ( 0.97, -0.97)),  # South-East corner return
        ((-0.97, -0.97), (-0.97, -0.48)),  # West-South corner return
        ((-0.97,  0.48), (-0.97,  0.97)),  # West-North corner return
        (( 0.97, -0.97), ( 0.97, -0.48)),  # East-South corner return
        (( 0.97,  0.48), ( 0.97,  0.97)),  # East-North corner return
    ]
    for a, b in terrace_rails:
        add_glass_railing(a, b)

    # 4. Wide Modern Dark-Titanium Staircases on South, West & East + Sloped Cyan Glass Balustrades!
    stair_w = 0.84
    stair_run = 0.40
    stair_steps = 6
    stair_defs = [
        ( 0.00, -1.20, '+Y'),  # South main grand stair
        (-1.20,  0.00, '+X'),  # West flanking stair (matches concept art!)
        ( 1.20,  0.00, '-X'),  # East symmetric flanking stair
    ]
    for sx_c, sy_c, sdir in stair_defs:
        _append_modern_stair_to_bm(
            bm_dark_ti, bm_gun, bm_bright_trim,
            sx_c, sy_c, z_gnd, z_plat, sdir,
            width=stair_w, steps=stair_steps, run=stair_run,
        )
        # Sloped brushed-steel handrail & inset translucent cyan-tinted glass stair balustrade!
        def st_pt(u, v, z):
            if sdir == '+X':
                return Vector((sx_c + u, sy_c + v, z))
            if sdir == '-X':
                return Vector((sx_c - u, sy_c - v, z))
            return Vector((sx_c - v, sy_c + u, z))  # '+Y'

        for side_s in (-1.0, 1.0):
            rv = side_s * (stair_w * 0.5 + 0.036)
            u_low = -stair_run * 0.5 + 0.01
            u_high = stair_run * 0.5 + 0.01
            p_b_foot = st_pt(u_low, rv, z_gnd)
            p_b_top = st_pt(u_low, rv, z_gnd + 0.215)
            p_t_top = st_pt(u_high, rv, z_plat + 0.228)
            p_t_foot = st_pt(u_high, rv, z_plat - 0.01)
            bm_append_tube_path(bm_steel_rail, [p_b_foot, p_b_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_steel_rail, [p_t_foot, p_t_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_bright_trim, [p_b_top, p_t_top], radius=0.015, segs=6)
            bm_append_sloped_glass_quad(
                bm_glass,
                st_pt(u_low, rv, z_gnd + 0.065),
                st_pt(u_high, rv, z_plat + 0.035),
                st_pt(u_high, rv, z_plat + 0.208),
                st_pt(u_low, rv, z_gnd + 0.200),
                thickness=0.012,
            )

    # 5. 4 Lush Dark-Emerald Manicured Boxwood Corner Planter Beds Nestled Cleanly Against the Dais Base!
    #    Tucked tightly into the 4 corners (SW, SE, NW, NE) in architectural L-wrap geometry!
    for sy in (-1.0, 1.0):
        for sx in (-1.0, 1.0):
            # Horizontal arm along South/North dais corner face (bx in ±[0.56..1.00], by in ±[1.00..1.18])
            px1 = sx * 0.78
            py1 = sy * 1.095
            bm_append_box(bm_stone, (px1, py1, z_gnd + 0.095), (0.44, 0.18, 0.19))
            bm_append_box(bm_soil, (px1, py1, z_gnd + 0.180), (0.37, 0.125, 0.020))
            bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, px1, py1, z_gnd + 0.182, 0.38, 0.140, 0.165, rng)

            # Vertical corner return arm along West/East dais corner face (bx in ±[1.00..1.18], by in ±[0.56..1.00])
            px2 = sx * 1.095
            py2 = sy * 0.78
            bm_append_box(bm_stone, (px2, py2, z_gnd + 0.095), (0.18, 0.44, 0.19))
            bm_append_box(bm_soil, (px2, py2, z_gnd + 0.180), (0.125, 0.37, 0.020))
            bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, px2, py2, z_gnd + 0.182, 0.140, 0.38, 0.165, rng)

            # Corner miter fill linking both arms seamlessly into a crisp architectural L-bed!
            pxc = sx * 1.090
            pyc = sy * 1.090
            bm_append_box(bm_stone, (pxc, pyc, z_gnd + 0.095), (0.19, 0.19, 0.19))
            bm_append_box(bm_soil, (pxc, pyc, z_gnd + 0.180), (0.13, 0.13, 0.020))
            bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, pxc, pyc, z_gnd + 0.182, 0.14, 0.14, 0.175, rng)

    objs.append(bm_to_pbr_ao_obj(
        bm_dark_ti, "Center_DarkTitaniumStairs", mats["dark_titanium"],
        scale=1.6, ground_z=z_gnd, ao_range=0.32, ao_dark=0.34, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_gun, "Center_GunmetalCurbs", mats["gunmetal_armor"],
        scale=1.4, ground_z=z_gnd, ao_range=0.28, ao_dark=0.36,
    ))
    objs.append(bm_to_vcol_ao_obj(bm_steel_rail, "Center_ChromeRailPosts", mats["metal_vcol"], "#a9b7c6", ground_z=z_plat))
    objs.append(bm_to_vcol_ao_obj(bm_bright_trim, "Center_BrightRails", mats["metal_vcol"], "#cad6e2", ground_z=z_plat))
    objs.append(bm_to_vcol_ao_obj(bm_arc_dark, "Center_ArcReactorCoils", mats["metal_vcol"], "#343e4c", ground_z=z_plat))
    objs.append(bm_to_vcol_ao_obj(bm_arc_silver, "Center_ArcReactorTrim", mats["metal_vcol"], "#96a6b8", ground_z=z_plat))
    objs.append(bm_to_obj(bm_glass, "Center_ArchGlassRails", mats["rail_glass"]))
    objs.append(bm_to_obj(bm_cyan, "Center_CyanCoveTrim", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_core, "Center_ArcReactorCore", mats["glow_cyan_core"]))
    objs.append(bm_to_pbr_ao_obj(
        bm_stone, "Center_FlankPlanters", mats["granite_stone"],
        scale=2.2, ground_z=z_gnd, ao_range=0.20, ao_dark=0.24, top_lift=0.07,
        tint_srgb=(0.90, 0.94, 0.98),
    ))
    objs.append(bm_to_vcol_ao_obj(bm_soil, "Center_PlanterSoil", mats["foliage_vcol"], "#261d16", ground_z=z_gnd + 0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sd, "Center_ShrubsDark", mats["foliage_vcol"], "#1a5c1d", ground_z=z_gnd + 0.16, ao_dark=0.18, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sm, "Center_ShrubsMid", mats["foliage_vcol"], "#2b7d26", ground_z=z_gnd + 0.16, ao_dark=0.18, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sl, "Center_ShrubsLight", mats["foliage_vcol"], "#469931", ground_z=z_gnd + 0.16, ao_dark=0.16, underside_dark=0.16, top_lift=0.15))
    return objs


# ---------------------------------------------------------------------------
# 5. Twin Iconic Elevated Dark-Titanium Cantilevered Helipads, Open H-Beam
#    Steel Support Trusses, Aviation Safety Railings & Open-Tread Steel Stairs
# ---------------------------------------------------------------------------

def build_helipad_decks(mats):
    """
    Twin Iconic Elevated Dark-Titanium Helipads ((1,4..7),(2,5) & (14,4..7),(13,6)):
      - Open underneath over plaza pavers, supported on heavy dark-titanium structural
        H-beam truss legs, diagonal steel X-bracing & angled cantilever wing struts
        (`shared_titanium_dark` + `shared_gunmetal_armor` + baked ground-contact AO)!
      - Stepped dark-titanium cantilevered fascia girders + crisp glowing electric-cyan
        perimeter landing beacon strips (`emission=1.60`) + corner beacon caps!
      - Sleek brushed-steel double-bar aviation safety railings (`>= 0.455m` from tile centers!).
      - Wide OPEN-TREAD dark-steel aviation staircases (twin inclined C-beam stringers +
        7 individual floating horizontal steel treads with bright silver nosings — ZERO
        solid concrete block underneath!) descending cleanly onto (1,8) and (14,8)!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_dark_ti = bmesh.new()
    bm_gun = bmesh.new()
    bm_chrome = bmesh.new()
    bm_bright = bmesh.new()
    bm_cyan = bmesh.new()

    # --- A. Under-Deck Structural Steel Ribbed Soffits & Heavy H-Beam Truss Columns ---
    for gx, gy in HELIPAD_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_gun, (bx, by, 0.318), (0.94, 0.94, 0.028))
        for ry in (-0.32, 0.0, 0.32):
            bm_append_box(bm_dark_ti, (bx, by + ry, 0.288), (0.92, 0.062, 0.038))

    west_cols = [
        (-6.86,  1.86), (-6.14,  1.86),
        (-6.86,  0.00), (-6.14,  0.00),
        (-6.86, -1.86), (-6.14, -1.86),
    ]
    east_cols = [
        ( 6.86,  1.86), ( 6.14,  1.86),
        ( 6.86,  0.00), ( 6.14,  0.00),
        ( 6.86, -1.86), ( 6.14, -1.86),
    ]
    col_h = 0.308
    for cx, cy in (west_cols + east_cols):
        # Bolted armored steel baseplate
        bm_append_box(bm_gun, (cx, cy, z_gnd + 0.020), (0.185, 0.185, 0.040))
        # True architectural H-beam profile (twin heavy flanges + web!)
        bm_append_box(bm_dark_ti, (cx - 0.050, cy, z_gnd + col_h * 0.5), (0.032, 0.128, col_h))
        bm_append_box(bm_dark_ti, (cx + 0.050, cy, z_gnd + col_h * 0.5), (0.032, 0.128, col_h))
        bm_append_box(bm_gun, (cx, cy, z_gnd + col_h * 0.5), (0.076, 0.036, col_h))
        # Upper load-bearing column capital gusset plate
        bm_append_box(bm_gun, (cx, cy, 0.288), (0.175, 0.175, 0.038))

    # Diagonal Steel X-Brace Trusses & Horizontal Tie-Beams between paired helipad legs!
    x_brace_pairs = [
        ((-6.86,  1.86), (-6.14,  1.86)),
        ((-6.86, -1.86), (-6.14, -1.86)),
        ((-6.86,  1.86), (-6.86,  0.00)),
        ((-6.86,  0.00), (-6.86, -1.86)),
        ((-6.14,  1.86), (-6.14,  0.00)),
        ((-6.14,  0.00), (-6.14, -1.86)),
        (( 6.86,  1.86), ( 6.14,  1.86)),
        (( 6.86, -1.86), ( 6.14, -1.86)),
        (( 6.86,  1.86), ( 6.86,  0.00)),
        (( 6.86,  0.00), ( 6.86, -1.86)),
        (( 6.14,  1.86), ( 6.14,  0.00)),
        (( 6.14,  0.00), ( 6.14, -1.86)),
    ]
    for (x0, y0), (x1, y1) in x_brace_pairs:
        p0b, p0t = Vector((x0, y0, z_gnd + 0.042)), Vector((x0, y0, 0.274))
        p1b, p1t = Vector((x1, y1, z_gnd + 0.042)), Vector((x1, y1, 0.274))
        bm_append_tube_path(bm_dark_ti, [p0b, p1t], radius=0.020, segs=4)
        bm_append_tube_path(bm_dark_ti, [p1b, p0t], radius=0.020, segs=4)
        # Upper horizontal truss chord
        bm_append_tube_path(bm_gun, [p0t, p1t], radius=0.022, segs=4)

    # Heavy Angled Cantilever Support Struts cradling projecting (2,5) & (13,6) wings!
    for y_st in (0.16, 0.84):
        bm_append_tube_path(bm_dark_ti, [Vector((-6.14, y_st, z_gnd + 0.045)), Vector((-5.14, y_st, 0.292))], radius=0.032, segs=5)
        bm_append_box(bm_gun, (-5.14, y_st, 0.290), (0.14, 0.14, 0.040))
    for y_st in (-0.84, -0.16):
        bm_append_tube_path(bm_dark_ti, [Vector(( 6.14, y_st, z_gnd + 0.045)), Vector(( 5.14, y_st, 0.292))], radius=0.032, segs=5)
        bm_append_box(bm_gun, ( 5.14, y_st, 0.290), (0.14, 0.14, 0.040))

    # --- B. Stepped Dark-Titanium Deck Fascia Girder + Recessed Cyan Perimeter Landing Strips ---
    def add_fascia_edge(p0, p1):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(dy, dx)))
        # Outward unit normal for cleanly stepping the cyan strip proud without Z-fighting!
        nx, ny = -dy / length, dx / length
        # Top satin-silver coping flange + dark-titanium structural I-beam fascia
        bm_append_box(bm_bright, (mx, my, 0.422), (length + 0.026, 0.034, 0.024), rot_mat3=rm)
        bm_append_box(bm_dark_ti, (mx, my, 0.378), (length + 0.022, 0.032, 0.058), rot_mat3=rm)
        bm_append_box(bm_gun, (mx, my, 0.336), (length + 0.016, 0.026, 0.032), rot_mat3=rm)
        # Crisp glowing electric-cyan aviation perimeter landing strip cleanly offset along outer edge!
        if length >= 0.45:
            bm_append_box(bm_cyan, (mx, my, 0.378), (length - 0.10, 0.044, 0.018), rot_mat3=rm)

    west_fascia = [
        ((-7.016, -2.016), (-7.016,  2.016)),
        ((-7.016,  2.016), (-5.984,  2.016)),
        ((-5.984,  2.016), (-5.984,  1.016)),
        ((-5.984,  1.016), (-4.984,  1.016)),
        ((-4.984,  1.016), (-4.984, -0.016)),
        ((-4.984, -0.016), (-5.984, -0.016)),
        ((-5.984, -0.016), (-5.984, -2.016)),
        ((-5.984, -2.016), (-7.016, -2.016)),
    ]
    east_fascia = [
        (( 7.016, -2.016), ( 7.016,  2.016)),
        (( 7.016,  2.016), ( 5.984,  2.016)),
        (( 5.984,  2.016), ( 5.984,  0.016)),
        (( 5.984,  0.016), ( 4.984,  0.016)),
        (( 4.984,  0.016), ( 4.984, -1.016)),
        (( 4.984, -1.016), ( 5.984, -1.016)),
        (( 5.984, -1.016), ( 5.984, -2.016)),
        (( 5.984, -2.016), ( 7.016, -2.016)),
    ]
    for a, b in (west_fascia + east_fascia):
        add_fascia_edge(a, b)

    # --- C. Open Brushed-Steel Aviation Safety Railings (>= 0.455m from every tile center!) ---
    def add_aviation_railing(p0, p1):
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.04:
            return
        mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        rm = rot_deg(yaw=math.degrees(math.atan2(dy, dx)))
        rail_h = 0.218
        bm_append_box(bm_gun, (mx, my, z_plat + 0.014), (length, 0.026, 0.026), rot_mat3=rm)
        bm_append_box(bm_bright, (mx, my, z_plat + rail_h), (length + 0.018, 0.024, 0.020), rot_mat3=rm)
        bm_append_box(bm_chrome, (mx, my, z_plat + rail_h * 0.54), (length, 0.018, 0.015), rot_mat3=rm)
        n_posts = max(2, int(round(length / 0.50)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            px = x0 + dx * t
            py = y0 + dy * t
            pw = 0.028 if (i == 0 or i == n_posts - 1) else 0.018
            bm_append_box(bm_chrome, (px, py, z_plat + rail_h * 0.5), (pw, pw, rail_h + 0.010))

    west_rails = [
        ((-6.97, -1.97), (-6.97,  1.97)),
        ((-6.97,  1.97), (-6.03,  1.97)),
        ((-6.03,  1.97), (-6.03,  0.97)),
        ((-6.03,  0.97), (-5.03,  0.97)),
        ((-5.03,  0.97), (-5.03,  0.03)),
        ((-5.03,  0.03), (-6.03,  0.03)),
        ((-6.03,  0.03), (-6.03, -1.97)),
        ((-6.97, -1.97), (-6.89, -1.97)),
        ((-6.11, -1.97), (-6.03, -1.97)),
    ]
    east_rails = [
        (( 6.97, -1.97), ( 6.97,  1.97)),
        (( 6.97,  1.97), ( 6.03,  1.97)),
        (( 6.03,  1.97), ( 6.03, -0.03)),
        (( 6.03, -0.03), ( 5.03, -0.03)),
        (( 5.03, -0.03), ( 5.03, -0.97)),
        (( 5.03, -0.97), ( 6.03, -0.97)),
        (( 6.03, -0.97), ( 6.03, -1.97)),
        (( 6.97, -1.97), ( 6.89, -1.97)),
        (( 6.11, -1.97), ( 6.03, -1.97)),
    ]
    for a, b in (west_rails + east_rails):
        add_aviation_railing(a, b)

    # --- D. Wide OPEN-TREAD Dark-Steel South Aviation Staircases onto clear (1,8) & (14,8)! ---
    stair_w = 0.72
    stair_run = 0.46
    stair_steps = 7
    step_d = stair_run / stair_steps
    step_h = (z_plat - z_gnd) / stair_steps
    stair_pitch = math.degrees(math.atan2(z_plat - z_gnd, stair_run))

    for sx_c in (-6.50, 6.50):
        sy_c = -2.23  # spans by = -2.46 .. -2.00 cleanly inside clear tile (1,8)/(14,8), climbing +Y!
        y_bot = sy_c - stair_run * 0.5
        y_top = sy_c + stair_run * 0.5

        # Twin inclined heavy dark-titanium steel side stringer beams (completely open underneath!)
        # Positive +X pitch tilts local +Y upward along +Z to match the +Y stair climb!
        str_len = math.hypot(stair_run, z_plat - z_gnd) + 0.04
        rm_str = rot_deg(pitch=stair_pitch)
        for sx_off in (-(stair_w * 0.5 + 0.028), (stair_w * 0.5 + 0.028)):
            rx = sx_c + sx_off
            bm_append_box(
                bm_dark_ti,
                (rx, sy_c, (z_gnd + z_plat) * 0.5 - 0.014),
                (0.052, str_len, 0.105),
                rot_mat3=rm_str,
            )
            # Bolted steel landing footplate at bottom of each stringer
            bm_append_box(bm_gun, (rx, y_bot + 0.02, z_gnd + 0.016), (0.092, 0.105, 0.032))

        # 7 Individual Floating Horizontal Open-Tread Steel Steps + Bright Anti-Slip Nosing Bars!
        for i in range(stair_steps):
            yc_t = y_bot + (i + 0.5) * step_d
            zs = z_gnd + (i + 1) * step_h
            if i == stair_steps - 1:
                zs = min(zs, z_plat - 0.006)
            bm_append_box(bm_dark_ti, (sx_c, yc_t, zs - 0.014), (stair_w, step_d * 1.18, 0.028))
            bm_append_box(bm_bright, (sx_c, yc_t - step_d * 0.48, zs - 0.002), (stair_w - 0.012, 0.020, 0.012))

        # Twin Sloped Double-Bar Brushed-Steel Aviation Stair Handrails
        for rx_off in (-(stair_w * 0.5 + 0.032), (stair_w * 0.5 + 0.032)):
            rx = sx_c + rx_off
            p_bf = Vector((rx, y_bot + 0.01, z_gnd + 0.02))
            p_bt = Vector((rx, y_bot + 0.01, z_gnd + 0.215))
            p_mf = Vector((rx, sy_c, (z_gnd + z_plat) * 0.5))
            p_mt = Vector((rx, sy_c, (z_gnd + z_plat) * 0.5 + 0.215))
            p_tt = Vector((rx, y_top + 0.01, z_plat + 0.218))
            p_tf = Vector((rx, y_top + 0.01, z_plat - 0.01))
            bm_append_tube_path(bm_chrome, [p_bf, p_bt], radius=0.014, segs=6)
            bm_append_tube_path(bm_chrome, [p_mf, p_mt], radius=0.011, segs=6)
            bm_append_tube_path(bm_chrome, [p_tf, p_tt], radius=0.014, segs=6)
            bm_append_tube_path(bm_bright, [p_bt, p_tt], radius=0.015, segs=6)
            bm_append_tube_path(bm_chrome, [p_bt - Vector((0, 0, 0.095)), p_tt - Vector((0, 0, 0.095))], radius=0.010, segs=5)

    objs.append(bm_to_pbr_ao_obj(
        bm_dark_ti, "Helipads_DarkTitaniumTrusses", mats["dark_titanium"],
        scale=1.6, ground_z=z_gnd, ao_range=0.34, ao_dark=0.36, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_gun, "Helipads_GunmetalPlates", mats["gunmetal_armor"],
        scale=1.4, ground_z=z_gnd, ao_range=0.28, ao_dark=0.38,
    ))
    objs.append(bm_to_vcol_ao_obj(bm_chrome, "Helipads_ChromeRails", mats["metal_vcol"], "#a9b7c6", ground_z=z_plat))
    objs.append(bm_to_vcol_ao_obj(bm_bright, "Helipads_BrightTrim", mats["metal_vcol"], "#cad6e2", ground_z=z_plat))
    objs.append(bm_to_obj(bm_cyan, "Helipads_CyanBeaconLED", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# 6. Hero Blocking Landmarks: 4 Sleek Futuristic Stark Tactical Hover-SUVs
# ---------------------------------------------------------------------------

def build_hover_suvs(mats):
    """
    4 sleek streamlined futuristic Stark Tactical Hover-SUVs on blocking tiles
    (4,4), (11,7), (4,7), (11,4) — EVERY vertex strictly <= 0.475m!
      - Streamlined dark gunmetal-silver sculpted coupe-SUV silhouette
        (`Stark_MetalAO` + `bake_miniature_ao_vcol` in `#475261`, crisp metallic sheen!).
      - Wrap-around glossy black-tinted panoramic glass canopy (`#081421`).
      - Vivid crimson rear taillight bar (`emission=1.55`), icy-cyan LED blade
        headlights (`emission=1.72`), and vivid glowing electric-cyan hover under-glow
        thrusters (`emission=1.60`) visibly hovering slightly above the plaza!
    """
    objs = []
    bm_body = bmesh.new()
    bm_trim = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_cyan = bmesh.new()
    bm_core = bmesh.new()
    bm_red = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    # Dynamic mirrored patrol angles (local +Y = nose forward; rotated ±18 deg stays <= 0.465m!)
    suv_configs = [
        ( 4, 4, -108.0),  # NW facing ESE
        (11, 7,   72.0),  # SE facing WNW
        ( 4, 7,  -72.0),  # SW facing ENE
        (11, 4,  108.0),  # NE facing WSW
    ]

    for gx, gy, yaw_deg in suv_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(yaw=yaw_deg)
        base_o = Vector((bx, by, z_gnd))

        def spos(lx, ly, lz):
            return base_o + (rm @ Vector((lx, ly, lz)))

        # 1. Recessed Dark Stealth Hover Shadow Pedestal (keeps vehicle visibly hovering at z=0.075!)
        bm_append_box(bm_dark, spos(0.0, 0.0, 0.036), (0.18, 0.42, 0.072), rot_mat3=rm)

        # 2. Vivid Glowing Electric-Cyan Hover Repulsor Thrusters & Wraparound Underglow Ring!
        for rx in (-0.158, 0.158):
            for ry in (-0.235, 0.235):
                bm_append_cyl(bm_dark, spos(rx, ry, 0.068), 0.072, 0.078, 0.028, rot_mat3=rm, segs=8)
                bm_append_cyl(bm_cyan, spos(rx, ry, 0.042), 0.076, 0.064, 0.026, rot_mat3=rm, segs=8)
                bm_append_cyl(bm_core, spos(rx, ry, 0.030), 0.042, 0.034, 0.016, rot_mat3=rm, segs=8)
            # Vivid glowing cyan wraparound lower rocker thruster strips!
            bm_append_box(bm_cyan, spos(rx * 1.24, 0.0, 0.074), (0.030, 0.62, 0.024), rot_mat3=rm)
        bm_append_box(bm_cyan, spos(0.0,  0.370, 0.074), (0.27, 0.030, 0.022), rot_mat3=rm)
        bm_append_box(bm_cyan, spos(0.0, -0.372, 0.074), (0.27, 0.030, 0.022), rot_mat3=rm)

        # 3. Sculpted Streamlined Coupe-SUV Lower Aero Body (z = 0.080..0.248, 3-tier lofted crease!)
        hull_bot = [
            ( 0.000,  0.425), ( 0.152,  0.372), ( 0.206,  0.195),
            ( 0.206, -0.235), ( 0.168, -0.398), (-0.168, -0.398),
            (-0.206, -0.235), (-0.206,  0.195), (-0.152,  0.372),
        ]
        hull_mid = [
            ( 0.000,  0.412), ( 0.168,  0.352), ( 0.218,  0.180),
            ( 0.218, -0.240), ( 0.176, -0.392), (-0.176, -0.392),
            (-0.218, -0.240), (-0.218,  0.180), (-0.168,  0.352),
        ]
        hull_top = [
            ( 0.000,  0.368), ( 0.146,  0.312), ( 0.186,  0.145),
            ( 0.188, -0.235), ( 0.154, -0.365), (-0.154, -0.365),
            (-0.188, -0.235), (-0.186,  0.145), (-0.146,  0.312),
        ]
        bm_append_tapered_prism(bm_body, hull_bot, hull_mid, 0.080, 0.164, rot_mat3=rm, offset=base_o)
        bm_append_tapered_prism(bm_body, hull_mid, hull_top, 0.164, 0.244, rot_mat3=rm, offset=base_o)

        # Sculpted Wheelless Hover-Pod Fender Arches + Crisp Silver Aero Character Beltline!
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark, spos(sx * 0.208,  0.205, 0.132), (0.036, 0.205, 0.090), rot_mat3=rm, bevel=0.010)
            bm_append_box(bm_dark, spos(sx * 0.208, -0.215, 0.132), (0.036, 0.205, 0.090), rot_mat3=rm, bevel=0.010)
            bm_append_box(bm_trim, spos(sx * 0.200, -0.005, 0.208), (0.024, 0.56, 0.018), rot_mat3=rm)

        # 4. Sleek Fastback Wrap-Around Black Tinted Glass Greenhouse Canopy (z = 0.238..0.364)
        cab_bot = [
            ( 0.144,  0.205), ( 0.160, -0.010), ( 0.148, -0.305),
            (-0.148, -0.305), (-0.160, -0.010), (-0.144,  0.205),
        ]
        cab_top = [
            ( 0.106,  0.045), ( 0.122, -0.085), ( 0.112, -0.245),
            (-0.112, -0.245), (-0.122, -0.085), (-0.106,  0.045),
        ]
        bm_append_tapered_prism(bm_glass, cab_bot, cab_top, 0.238, 0.360, rot_mat3=rm, offset=base_o)

        # Streamlined Gunmetal-Silver Armored Roof Cap + Aero Roof Rails + Rear Fastback Spoiler Lip!
        roof_bot = [
            ( 0.112,  0.052), ( 0.128, -0.085), ( 0.118, -0.258),
            (-0.118, -0.258), (-0.128, -0.085), (-0.112,  0.052),
        ]
        roof_top = [
            ( 0.096,  0.038), ( 0.112, -0.085), ( 0.102, -0.245),
            (-0.102, -0.245), (-0.112, -0.085), (-0.096,  0.038),
        ]
        bm_append_tapered_prism(bm_body, roof_bot, roof_top, 0.354, 0.382, rot_mat3=rm, offset=base_o)
        # Rear integrated coupe aero spoiler & sculpted hood power crease
        bm_append_box(bm_body, spos(0.0, -0.282, 0.368), (0.24, 0.068, 0.018), rot_mat3=rm)
        bm_append_box(bm_trim, spos(0.0,  0.272, 0.244), (0.14, 0.16, 0.016), rot_mat3=rm)
        for rx in (-0.096, 0.096):
            bm_append_box(bm_trim, spos(rx, -0.10, 0.388), (0.018, 0.27, 0.014), rot_mat3=rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_body, spos(sx * 0.144, -0.05, 0.298), (0.022, 0.036, 0.118), rot_mat3=rm @ rot_deg(roll=-sx * 16.0))
            bm_append_box(bm_body, spos(sx * 0.136, -0.25, 0.298), (0.022, 0.044, 0.118), rot_mat3=rm @ rot_deg(roll=-sx * 16.0))

        # 5. Front Stealth Intake Grille, Icy-Cyan LED Blade Headlights & Vivid Crimson Taillight Bar!
        bm_append_box(bm_dark, spos(0.0,  0.402, 0.156), (0.21, 0.028, 0.058), rot_mat3=rm)
        bm_append_box(bm_core, spos(-0.116, 0.392, 0.200), (0.088, 0.028, 0.020), rot_mat3=rm @ rot_deg(yaw=14.0))
        bm_append_box(bm_core, spos( 0.116, 0.392, 0.200), (0.088, 0.028, 0.020), rot_mat3=rm @ rot_deg(yaw=-14.0))
        bm_append_box(bm_dark, spos(0.0, -0.395, 0.130), (0.26, 0.026, 0.058), rot_mat3=rm)
        bm_append_box(bm_red,  spos(0.0, -0.396, 0.204), (0.296, 0.026, 0.026), rot_mat3=rm)

    objs.append(bm_to_vcol_ao_obj(
        bm_body, "SUVs_GunmetalBody", mats["metal_vcol"], "#677688",
        ground_z=z_gnd + 0.04, ao_range=0.24, ao_dark=0.18, underside_dark=0.20, top_lift=0.15,
    ))
    objs.append(bm_to_vcol_ao_obj(
        bm_trim, "SUVs_SilverTrim", mats["metal_vcol"], "#b0becd",
        ground_z=z_gnd + 0.04, ao_range=0.22, ao_dark=0.18, top_lift=0.12,
    ))
    objs.append(bm_to_vcol_ao_obj(
        bm_dark, "SUVs_DarkFenders", mats["metal_vcol"], "#2a3340",
        ground_z=z_gnd, ao_range=0.20, ao_dark=0.26,
    ))
    objs.append(bm_to_obj(bm_glass, "SUVs_TintedCanopy", mats["tinted_glass"]))
    objs.append(bm_to_obj(bm_cyan, "SUVs_HoverGlowCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_core, "SUVs_HeadlightCore", mats["glow_cyan_core"]))
    objs.append(bm_to_obj(bm_red, "SUVs_TaillightRed", mats["glow_red"]))
    return objs


# ---------------------------------------------------------------------------
# 7. Hero Blocking Landmarks: 4 Tall Translucent Holographic Blue Arc-Pylons
# ---------------------------------------------------------------------------

def build_arc_reactor_pylons(mats):
    """
    4 tall translucent holographic electric-blue Arc-Pylons on blocking tiles
    (6,2), (9,9), (6,9), (9,2) — EVERY vertex strictly <= 0.45m!
      - Heavy beveled octagonal dark-titanium armored projector base (`shared_titanium_dark`
        + `shared_gunmetal_armor` + baked AO) with 8 radial armored claw buttresses &
        twin glowing cyan projector collars (`emission=1.60`).
      - Tall shimmering translucent cyan-blue faceted holographic energy column
        (`alpha=0.56`, `#06b6d4/#22d3ee`, `emission=1.48`) with a crisp internal bright
        holographic crystal lattice spire, 4 delicate floating inner energy rings, and
        vertical luminous holographic facet edges — NO bulky external metal bars hiding
        the pure projected energy beam!
    """
    objs = []
    bm_dark_ti = bmesh.new()
    bm_gun = bmesh.new()
    bm_steel = bmesh.new()
    bm_holo = bmesh.new()
    bm_cyan = bmesh.new()
    bm_core = bmesh.new()

    z_gnd = elev_z(0)  # -0.008

    for gx, gy in PYLON_TILES:
        bx, by = tile_xy(gx, gy, W, H)

        # 1. Heavy Beveled Octagonal Dark-Titanium Armored Projector Base (z = 0.00..0.305m)
        bm_append_oct_frustum(bm_gun, bx, by, 0.415, 0.376, z_gnd, z_gnd + 0.078, segs=8)
        bm_append_oct_frustum(bm_dark_ti, bx, by, 0.348, 0.278, z_gnd + 0.078, z_gnd + 0.224, segs=8)
        bm_append_oct_frustum(bm_gun, bx, by, 0.272, 0.236, z_gnd + 0.224, z_gnd + 0.296, segs=8)

        # 8 Heavy Radial Angled Armored Titanium Buttress Claws gripping the projector plinth!
        for k in range(8):
            ang = k * (math.pi / 4.0)
            ca, sa = math.cos(ang), math.sin(ang)
            rm_f = rot_deg(yaw=math.degrees(ang))
            bm_append_box(
                bm_dark_ti,
                (bx + 0.330 * ca, by + 0.330 * sa, z_gnd + 0.128),
                (0.124, 0.052, 0.214),
                rot_mat3=rm_f @ rot_deg(pitch=-18.0),
            )
            # Crisp machined silver clamp cap on every second claw
            if k % 2 == 0:
                bm_append_box(
                    bm_steel,
                    (bx + 0.238 * ca, by + 0.238 * sa, z_gnd + 0.312),
                    (0.058, 0.044, 0.095),
                    rot_mat3=rm_f @ rot_deg(pitch=-10.0),
                )

        # Twin Vivid Electric-Cyan Projector Base Emitter Rings + Glowing Circular Lens Dish!
        bm_append_ring_tube(bm_cyan, (bx, by, z_gnd), 0.324, 0.362, 0.078, 0.110, segs=10)
        bm_append_ring_tube(bm_cyan, (bx, by, z_gnd), 0.244, 0.278, 0.212, 0.242, segs=10)
        bm_append_cyl(bm_core, (bx, by, z_gnd + 0.296), 0.205, 0.192, 0.024, segs=10)

        # 2. Tall Shimmering Translucent Cyan-Blue Faceted Holographic Energy Column (z = 0.29..1.25m)!
        # Single clean translucent octagonal holographic energy column (alpha=0.36 so internal lattice shines through!)
        bm_append_cyl(bm_holo, (bx, by, z_gnd + 0.770), 0.186, 0.170, 0.960, segs=8)

        # Crisp Internal Bright Holographic Crystal Lattice Core (glowing visibly inside the translucent shell!)
        bm_append_cyl(bm_core, (bx, by, z_gnd + 0.765), 0.042, 0.026, 0.925, segs=6)

        # 4 Delicate Internal Floating Holographic Projection Data Rings
        for rz, rr in ((0.44, 0.162), (0.66, 0.158), (0.88, 0.154), (1.10, 0.150)):
            bm_append_ring_tube(bm_core, (bx, by, z_gnd), rr - 0.014, rr, rz - 0.009, rz + 0.009, segs=8)

        # 8 Ultra-Slim Luminous Cyan Vertical Holographic Facet Edge Filaments
        for k in range(8):
            ang = k * (math.pi / 4.0)
            bm_append_cyl(
                bm_cyan,
                (bx + 0.176 * math.cos(ang), by + 0.176 * math.sin(ang), z_gnd + 0.770),
                0.007, 0.006, 0.945, segs=4,
            )

        # Subtle floating holographic top energy cap prism (no heavy metal lid!)
        bm_append_ring_tube(bm_core, (bx, by, z_gnd), 0.124, 0.164, 1.238, 1.258, segs=8)
        bm_append_cyl(bm_core, (bx, by, z_gnd + 1.255), 0.062, 0.018, 0.028, segs=6)

    objs.append(bm_to_pbr_ao_obj(
        bm_dark_ti, "Pylons_ArmoredBaseDarkTi", mats["dark_titanium"],
        scale=1.2, ground_z=z_gnd, ao_range=0.24, ao_dark=0.32, top_lift=0.10,
        tint_srgb=(1.08, 1.12, 1.16),
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_gun, "Pylons_ArmoredBaseGunmetal", mats["gunmetal_armor"],
        scale=1.0, ground_z=z_gnd, ao_range=0.22, ao_dark=0.32, top_lift=0.08,
        tint_srgb=(1.05, 1.08, 1.12),
    ))
    objs.append(bm_to_vcol_ao_obj(bm_steel, "Pylons_EmitterClamps", mats["metal_vcol"], "#8b9bad", ground_z=z_gnd + 0.20))
    objs.append(bm_to_obj(bm_holo, "Pylons_HoloShell", mats["holo_cyan"]))
    objs.append(bm_to_obj(bm_cyan, "Pylons_CyanEmitterRings", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_core, "Pylons_HoloCrystalCore", mats["glow_cyan_core"]))
    return objs


# ---------------------------------------------------------------------------
# 8. 16 Rim-Clustered Hindering Cover Tiles (H <= 0.34m, Center r >= 0.285m!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    16 rim-clustered Stark Plaza cover tiles strictly <= 0.34m tall with center
    radius >= 0.285m completely clear for hero bases:
      1. Cool-Stone Rectangular Planter Troughs brimming with Dark-Emerald Boxwood (6 tiles)
      2. Brushed-Chrome Security Stanchion Barrier Rails with Glowing Cyan Bars (6 tiles)
      3. Heavy Bolted Dark-Steel Stark Industries Equipment Crates (`shared_gunmetal_armor`) (2 tiles)
      4. Modern Cantilevered Architectural Stone Plaza Benches (2 tiles)
    """
    objs = []
    rng = random.Random(808)
    z_gnd = elev_z(0)  # -0.008

    bm_stone = bmesh.new()
    bm_soil = bmesh.new()
    bm_sd = bmesh.new()
    bm_sm = bmesh.new()
    bm_sl = bmesh.new()
    bm_chrome = bmesh.new()
    bm_bright = bmesh.new()
    bm_dark_ti = bmesh.new()
    bm_crate = bmesh.new()
    bm_cyan = bmesh.new()

    cover_layout = [
        # 6 Architectural Stone Planters with Layered Dark-Emerald Boxwood Shrubs
        (3,  2, "planter", "N"),
        (12, 9, "planter", "S"),
        (3,  9, "planter", "S"),
        (12, 2, "planter", "N"),
        (2,  8, "planter", "S"),
        (13, 3, "planter", "N"),
        # 6 Sleek Chrome-Post Security Stanchion Barrier Rails with Glowing Cyan Bars
        (7,  3, "stanchion", "N"),
        (8,  8, "stanchion", "S"),
        (7,  8, "stanchion", "S"),
        (8,  3, "stanchion", "N"),
        (0,  5, "stanchion", "W"),
        (15, 6, "stanchion", "E"),
        # 2 Heavy Bolted Dark-Steel Stark Industries Tactical Equipment Crates
        (5,  5, "cases", "N"),
        (10, 6, "cases", "S"),
        # 2 Modern Cantilevered Stone Plaza Benches
        (5,  6, "bench", "W"),
        (10, 5, "bench", "E"),
    ]
    assert len(cover_layout) == len(HINDERING_TILES)
    assert {(gx, gy) for gx, gy, _, _ in cover_layout} == set(HINDERING_TILES)

    for gx, gy, kind, rim_dir in cover_layout:
        bx, by = tile_xy(gx, gy, W, H)

        if rim_dir == "N":
            off_x, off_y, yaw = 0.0, 0.386, 0.0
        elif rim_dir == "S":
            off_x, off_y, yaw = 0.0, -0.386, 180.0
        elif rim_dir == "E":
            off_x, off_y, yaw = 0.386, 0.0, -90.0
        else:  # "W"
            off_x, off_y, yaw = -0.386, 0.0, 90.0

        cx, cy = bx + off_x, by + off_y
        rm = rot_deg(yaw=yaw)
        horiz = rim_dir in ("N", "S")

        if kind == "planter":
            # Crisp cool-stone rectangular planter trough (0.76 x 0.168 x 0.156m) + dark-emerald boxwood!
            bm_append_box(bm_stone, (cx, cy, z_gnd + 0.080), (0.76, 0.168, 0.156), rot_mat3=rm)
            bm_append_box(bm_dark_ti, (cx, cy, z_gnd + 0.014), (0.72, 0.140, 0.026), rot_mat3=rm)
            bm_append_box(bm_soil, (cx, cy, z_gnd + 0.150), (0.67, 0.116, 0.020), rot_mat3=rm)
            sx_s, sy_s = (0.66, 0.128) if horiz else (0.128, 0.66)
            bm_append_shrub_cluster(bm_sd, bm_sm, bm_sl, cx, cy, z_gnd + 0.150, sx_s, sy_s, 0.142, rng)

        elif kind == "stanchion":
            # 3 Sleek Chrome-Post Security Stanchions on Dark-Titanium Weighted Bases + Cyan Rail!
            s_cx = bx + (0.0 if horiz else (0.398 if rim_dir == "E" else -0.398))
            s_cy = by + (0.398 if rim_dir == "N" else (-0.398 if rim_dir == "S" else 0.0))
            for u in (-0.35, 0.0, 0.35):
                px = s_cx + (u if horiz else 0.0)
                py = s_cy + (0.0 if horiz else u)
                bm_append_cyl(bm_dark_ti, (px, py, z_gnd + 0.012), 0.058, 0.050, 0.024, segs=8)
                bm_append_cyl(bm_chrome, (px, py, z_gnd + 0.154), 0.022, 0.020, 0.272, segs=6)
                bm_append_cyl(bm_bright, (px, py, z_gnd + 0.296), 0.028, 0.024, 0.022, segs=6)
            bar_sx, bar_sy = (0.72, 0.020) if horiz else (0.020, 0.72)
            bm_append_box(bm_bright, (s_cx, s_cy, z_gnd + 0.256), (bar_sx, bar_sy, 0.020))
            bm_append_box(bm_cyan, (s_cx, s_cy, z_gnd + 0.168), (bar_sx, bar_sy * 0.85, 0.024))

        elif kind == "cases":
            # Heavy Bolted Dark-Steel Stark Industries Tactical Equipment Crates (`shared_gunmetal_armor`!)
            c_o = Vector((cx, cy, z_gnd))

            def cpos(lx, ly, lz):
                return c_o + (rm @ Vector((lx, ly, lz)))

            bm_append_box(bm_crate, cpos(-0.10, 0.0, 0.125), (0.46, 0.166, 0.250), rot_mat3=rm, bevel=0.012)
            bm_append_box(bm_dark_ti, cpos(-0.10, 0.0, 0.254), (0.44, 0.152, 0.030), rot_mat3=rm)
            for rx in (-0.26, -0.10, 0.06):
                bm_append_box(bm_bright, cpos(rx, 0.0, 0.132), (0.032, 0.180, 0.244), rot_mat3=rm)
            bm_append_box(bm_cyan, cpos(-0.10, -0.092, 0.175), (0.15, 0.016, 0.022), rot_mat3=rm)
            # Paired smaller bolted Stark battery/comms case alongside
            bm_append_box(bm_crate, cpos(0.25, 0.0, 0.095), (0.21, 0.160, 0.190), rot_mat3=rm, bevel=0.010)
            bm_append_box(bm_bright, cpos(0.25, 0.0, 0.196), (0.15, 0.044, 0.018), rot_mat3=rm)
            bm_append_box(bm_cyan, cpos(0.25, -0.088, 0.126), (0.09, 0.016, 0.020), rot_mat3=rm)

        else:  # "bench"
            # Modern Cantilevered Cool-Stone Plaza Bench resting on Recessed Dark-Titanium Legs!
            b_o = Vector((cx, cy, z_gnd))

            def bpos(lx, ly, lz):
                return b_o + (rm @ Vector((lx, ly, lz)))

            bm_append_box(bm_stone, bpos(0.0, 0.0, 0.170), (0.76, 0.168, 0.072), rot_mat3=rm)
            for lx in (-0.25, 0.25):
                bm_append_box(bm_dark_ti, bpos(lx, 0.0, 0.068), (0.108, 0.144, 0.136), rot_mat3=rm)
            bm_append_box(bm_bright, bpos(0.0, 0.0, 0.128), (0.64, 0.112, 0.024), rot_mat3=rm)
            bm_append_box(bm_cyan, bpos(0.0, -0.078, 0.128), (0.42, 0.016, 0.018), rot_mat3=rm)

    objs.append(bm_to_pbr_ao_obj(
        bm_stone, "Cover_StonePlantersBenches", mats["granite_stone"],
        scale=2.2, ground_z=z_gnd, ao_range=0.20, ao_dark=0.24, top_lift=0.07,
        tint_srgb=(0.90, 0.94, 0.98),
    ))
    objs.append(bm_to_vcol_ao_obj(bm_soil, "Cover_PlanterSoil", mats["foliage_vcol"], "#261d16", ground_z=z_gnd + 0.13))
    objs.append(bm_to_vcol_ao_obj(bm_sd, "Cover_ShrubsDark", mats["foliage_vcol"], "#1a5c1d", ground_z=z_gnd + 0.14, ao_dark=0.18, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sm, "Cover_ShrubsMid", mats["foliage_vcol"], "#2b7d26", ground_z=z_gnd + 0.14, ao_dark=0.18, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_sl, "Cover_ShrubsLight", mats["foliage_vcol"], "#469931", ground_z=z_gnd + 0.14, ao_dark=0.16, underside_dark=0.16, top_lift=0.15))
    objs.append(bm_to_vcol_ao_obj(bm_chrome, "Cover_ChromeStanchions", mats["metal_vcol"], "#aebbc9", ground_z=z_gnd))
    objs.append(bm_to_vcol_ao_obj(bm_bright, "Cover_BrightRails", mats["metal_vcol"], "#cad6e2", ground_z=z_gnd))
    objs.append(bm_to_pbr_ao_obj(
        bm_dark_ti, "Cover_DarkTitaniumBases", mats["dark_titanium"],
        scale=1.4, ground_z=z_gnd, ao_range=0.20, ao_dark=0.34,
    ))
    objs.append(bm_to_pbr_ao_obj(
        bm_crate, "Cover_BoltedStarkCrates", mats["gunmetal_armor"],
        scale=0.95, ground_z=z_gnd, ao_range=0.22, ao_dark=0.36, top_lift=0.08,
    ))
    objs.append(bm_to_obj(bm_cyan, "Cover_CyanBars", mats["glow_cyan"]))
    return objs


# ---------------------------------------------------------------------------
# Strict Tactical Grid & Visual Quality Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    z_gnd = elev_z(0)
    z_plat = elev_z(1)

    south_edge_max_z = -99.0
    backdrop_min_y = 99.0
    rail_min_r = 99.0
    suv_max_off = 0.0
    pylon_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0
    arc_footprint_max_z = -99.0

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if wp.y < -H * 0.5 - 0.01 and abs(wp.x) <= X_OUT + 0.1:
                south_edge_max_z = max(south_edge_max_z, wp.z)
            if o.name.startswith("Backdrop_") and abs(wp.x) <= W * 0.5 + 0.02:
                backdrop_min_y = min(backdrop_min_y, wp.y)
            if o.name in ("Center_ArchGlassRails", "Center_ChromeRailPosts", "Helipads_ChromeRails", "Helipads_BrightTrim") and wp.z > z_plat + 0.015:
                if abs(wp.y) <= 2.02 and (abs(wp.x) <= 1.02 or abs(wp.x) >= 4.98):
                    # Exclude sloped stair balustrades extending beyond the central 2x2 deck
                    if abs(wp.x) <= 1.44 and abs(wp.y) <= 1.44 and (abs(wp.x) > 1.01 or abs(wp.y) > 1.01):
                        continue
                    best_r = min(
                        math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                        for gx, gy in ELEV_TILES
                    )
                    rail_min_r = min(rail_min_r, best_r)
            if o.name.startswith("Center_ArcReactor"):
                if math.hypot(wp.x, wp.y) > 0.285:
                    arc_footprint_max_z = max(arc_footprint_max_z, wp.z)
            if o.name.startswith("SUVs_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in SUV_TILES
                )
                suv_max_off = max(suv_max_off, best_off)
            if o.name.startswith("Pylons_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in PYLON_TILES
                )
                pylon_max_off = max(pylon_max_off, best_off)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)

    print(f"[QA CHECK] South Open Edge max Z = {south_edge_max_z:.3f} (contract <= 0.050)")
    print(f"[QA CHECK] North Backdrop & Pools min by = {backdrop_min_y:.3f} (contract > 6.040)")
    print(f"[QA CHECK] Elevated Railings min tile-center r = {rail_min_r:.3f} (contract >= 0.440)")
    print(f"[QA CHECK] Arc Reactor hero-footprint max Z = {arc_footprint_max_z:.3f} (contract <= {z_plat + 0.009:.3f})")
    print(f"[QA CHECK] Hover-SUVs max tile half-extent = {suv_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Arc-Reactor Pylons max tile half-extent = {pylon_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering Cover max H = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f} (>= 0.280)")

    assert south_edge_max_z <= 0.050, f"South edge too tall! max Z = {south_edge_max_z:.3f}"
    assert backdrop_min_y > 6.040, f"North backdrop intrudes into playable board! min_y = {backdrop_min_y:.3f}"
    assert rail_min_r >= 0.440, f"Elevated railing encroaches on tile center! min_r = {rail_min_r:.3f}"
    assert arc_footprint_max_z <= z_plat + 0.009, f"Arc reactor protrudes into hero footprint! max_z = {arc_footprint_max_z:.3f}"
    assert suv_max_off <= 0.480, f"Hover-SUV spills outside blocking tile! max_off = {suv_max_off:.3f}"
    assert pylon_max_off <= 0.480, f"Pylon spills outside blocking tile! max_off = {pylon_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! H = {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_stark_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_board_surface(mats))
    objs.extend(build_titanium_frame_and_apron(mats))
    objs.extend(build_north_backdrop_and_pools(mats))
    objs.extend(build_central_terrace_details(mats))
    objs.extend(build_helipad_decks(mats))
    objs.extend(build_hover_suvs(mats))
    objs.extend(build_arc_reactor_pylons(mats))
    objs.extend(build_hindering_cover(mats))

    verify_tactical_grid(objs)

    mt_counts = {}
    for o in objs:
        if o.type == 'MESH' and o.data.materials:
            for m in o.data.materials:
                mt = int(m.get("mobile_mat_type", 0))
                mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[QA MAT_TYPES] {sorted(mt_counts.items())}")

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\stark_audit.png"

    export_diorama_dual(
        "diorama_stark",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Backdrop_Pool",
            "Backdrop_Reflecting",
            "Backdrop_Cyan",
            "Center_Dark",
            "Center_Arc",
            "Center_Arch",
            "Center_Cyan",
            "Helipads_Dark",
            "Helipads_Cyan",
            "SUVs_",
            "Pylons_Holo",
            "Pylons_Cyan",
        ),
        mobile_max_verts=16500,
    )

    glb_path = os.path.join(models_dir, "diorama_stark.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_stark.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (7, 11, 0, "#3b82f6"),   # Hero spawn South plaza
        (8,  0, 0, "#ef4444"),   # Villain spawn North plaza
        (8,  5, 1, "#38bdf8"),   # Central 2x2 Elevated Arc Reactor Terrace
        (1,  4, 1, "#f59e0b"),   # West Elevated Helipad Deck (leaves glowing H clear!)
        (14, 5, 1, "#a855f7"),   # East Elevated Helipad Deck (leaves glowing H clear!)
        (3,  9, 0, "#22c55e"),   # Hindering cover tile center clearance proof!
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_stark_diorama()
