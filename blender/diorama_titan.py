"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
TITAN WASTELAND (24x16 Colossal) — High-Resolution PBR Textured Edition (v2 Sculpted)

Museum-grade sculpted alien ruin diorama built strictly to the diorama_core.py
24x16 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45, WALK_EPS=0.008,
SLAB_BOT_Z=-0.380) and sculpted closely to the approved Titan Wasteland concept art:

  - Carved 24x16 Martian/Titan floor surface (`titan_board_albedo/normal/rough/emissive`,
    mobile_mat_type=5, emission_strength=0.72; `titan_wall_albedo/normal/rough`,
    mobile_mat_type=7 on cliff/ruin risers) featuring burnt-sienna volcanic dust,
    weathered central stone promenade with North & South circular alien medallions
    and glowing magma-amber fissure veins, 4 impact craters, Grand Central Shattered
    Citadel Plateau (8 tiles), 4 Symmetric Quadrant Bunker Plateaus (4 tiles each),
    and Twin Flank Canyon Cliff Overlooks (4 tiles each).
  - Thick Fractured Burnt-Sienna Volcanic Rim & Jagged Layered Canyon Crags over a
    crisp Matte-Black Collector Diorama Plinth Skirt (`SLAB_BOT_Z = -0.38`), keeping
    the South central sightline low (`z <= 0.135m`) while framing North, West, East,
    and outer corners with bold rust-orange volcanic strata & boulder outcrops.
  - 7 Monumental Ruined Multi-Arch Alien Stone Aqueduct Segments standing cleanly
    along the outer North (NW, NE), West (2 segments), East (1 grand 3-arch +
    south ruin pier), and far SW/SE South-corner ruined stubs (`|bx| > 12.10` or
    `|by| > 8.10`, leaving South center `|bx| <= 7.35` 100% open & low!).
  - 4 Signature Gravity-Defying Tilted Black-Obsidian Shards hovering atop Crystal-
    Clear Translucent Acrylic Tabletop Flight Stands (`mobile_mat_type=4`, circular
    discs + slender vertical pegs) perched boldly in the 4 outer corners (NW, NE,
    SW, SE strictly outside the playable grid!).
  - 19 Sculpted Ancient Stone Staircases linking the Central Citadel, all 4
    Quadrant Bunkers, and both Flank Cliff Overlooks smoothly onto verified clear
    ground tiles, plus weathered stone bastion pilasters, crumbled bunker corner
    rubble, organic Martian canyon cliff buttresses, and 4 iconic broken fluted
    temple column stubs strictly on the outer corners of the Central Citadel
    (`r >= 0.44m` clear!).
  - 18 Blocking Landmarks (strictly `<= 0.488m` half-extent per assigned tile):
      * 3 Massive Broken Half-Buried Circular Alien Q-Ship Hull Rings soaring to
        ~1.04m at (11,3),(12,12),(20,5)
      * 3 Dramatic Steeply-Tilted Ribbed Gunmetal Alien Starship Engine Nacelles
        rising ~0.92m out of blast craters at (3,5),(3,10),(20,10)
      * 12 Towering Gravity-Shattered Black-Obsidian Monolith Spires (1.15m..1.46m)
        with razor-thin glowing ember-crimson rift fissures at (8,3),(15,3),(8,12),
        (15,12),(9,6),(14,9),(9,9),(14,6),(7,7),(16,8),(2,2),(21,13)
  - 28 Rim-Clustered Hindering Cover Tiles (`z <= 0.34m`, tile center `r >= 0.28m`
    clear): chunky toppled fluted ancient temple column drums, twisted dark-gunmetal
    alien hull debris plates, and jagged rust-orange volcanic boulders!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_titan.glb  (Draco-optimized)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_titan.json  (<= 28,000 verts, Uint16-safe!)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\titan_audit.png
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
SCRIPTS_DIR = os.path.join(PROJECT_DIR, "scripts")
for _p in (SCRIPT_DIR, SCRIPTS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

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
    build_carved_board_surface,
    build_sculpted_staircase,
    elev_z,
    export_diorama_dual,
    hex_vary,
    make_diorama_mat,
    make_textured_pbr_mat,
    render_diorama_audit_sheet,
    tile_xy,
)
from optimize_glbs import optimize_one


# ---------------------------------------------------------------------------
# Exact 24x16 Tactical Grid Contract (from src/game/map.ts -> MAPS.titan_crater)
# ---------------------------------------------------------------------------
W = 24
H = 16

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

CITADEL_TILES = {
    (11, 7), (12, 7), (11, 8), (12, 8),
    (10, 7), (13, 8), (11, 6), (12, 9),
}
NW_BUNKER_TILES = {(5, 4), (5, 5), (6, 4), (6, 5)}
NE_BUNKER_TILES = {(17, 4), (17, 5), (18, 4), (18, 5)}
SW_BUNKER_TILES = {(5, 10), (5, 11), (6, 10), (6, 11)}
SE_BUNKER_TILES = {(17, 10), (17, 11), (18, 10), (18, 11)}
BUNKER_TILES = NW_BUNKER_TILES | NE_BUNKER_TILES | SW_BUNKER_TILES | SE_BUNKER_TILES

WEST_CLIFF_TILES = {(1, 6), (1, 7), (1, 8), (1, 9)}
EAST_CLIFF_TILES = {(22, 6), (22, 7), (22, 8), (22, 9)}
FLANK_CLIFF_TILES = WEST_CLIFF_TILES | EAST_CLIFF_TILES

ELEV_TILES = CITADEL_TILES | BUNKER_TILES | FLANK_CLIFF_TILES

# 6 Massive Crashed Alien Q-Ship Rings & Engine Nacelles (`van` slots)
QSHIP_RING_TILES = [(11, 3), (12, 12), (20, 5)]
NACELLE_TILES = [(3, 5), (3, 10), (20, 10)]

# 12 Towering Gravity-Shattered Black-Obsidian Monolith Spires (`pillar` slots)
MONOLITH_TILES = [
    (8, 3), (15, 3), (8, 12), (15, 12),
    (9, 6), (14, 9), (9, 9), (14, 6),
    (7, 7), (16, 8), (2, 2), (21, 13),
]
BLOCKING_TILES = set(QSHIP_RING_TILES) | set(NACELLE_TILES) | set(MONOLITH_TILES)

HINDERING_TILES = [
    (4, 7), (19, 8), (4, 8), (19, 7),
    (8, 5), (15, 10), (8, 10), (15, 5),
    (10, 4), (13, 11), (10, 11), (13, 4),
    (6, 2), (17, 13), (6, 13), (17, 2),
    (10, 9), (13, 6), (7, 8), (16, 7),
    (3, 7), (20, 8), (9, 12), (14, 3),
    (11, 13), (12, 2), (4, 3), (19, 12),
]

assert len(ELEV_TILES) == 32
assert len(BLOCKING_TILES) == 18
assert len(set(HINDERING_TILES)) == 28
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Ultra-Lean BMesh Sculpting Primitives (Uint16-Safe & Positive Outward Normals)
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append a transformed solid box (optional 1-segment chamfer) into bm."""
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


def bm_append_trap_box(bm, center, size, top_scale_x=0.78, top_scale_y=0.78, rot_mat3=None, top_shift=(0.0, 0.0)):
    """Append a tapered trapezoidal block (crisp architectural plinths, ruins, crags)."""
    sx, sy, sz = size
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    tx, ty = hx * top_scale_x, hy * top_scale_y
    dx, dy = top_shift
    pts = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)), Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-tx + dx, -ty + dy, hz)), Vector((tx + dx, -ty + dy, hz)),
        Vector((tx + dx, ty + dy, hz)), Vector((-tx + dx, ty + dy, hz)),
    ]
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(center)) @ rm
    tmp = bmesh.new()
    vs = [tmp.verts.new(xf @ p) for p in pts]
    tmp.faces.new((vs[3], vs[2], vs[1], vs[0]))
    tmp.faces.new((vs[4], vs[5], vs[6], vs[7]))
    tmp.faces.new((vs[0], vs[1], vs[5], vs[4]))
    tmp.faces.new((vs[1], vs[2], vs[6], vs[5]))
    tmp.faces.new((vs[2], vs[3], vs[7], vs[6]))
    tmp.faces.new((vs[3], vs[0], vs[4], vs[7]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=8, cap_ends=True):
    """Append a crisp lean cylinder/frustum/cone into bm."""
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


def bm_append_fluted_column(bm, center, r_base, r_top, depth, rot_mat3=None, flutes=8, flute_depth=0.14):
    """Append a crisp fluted ancient stone column drum or shaft (lean 16-pt star ring)."""
    n_pts = flutes * 2
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    hz = depth * 0.5
    tmp = bmesh.new()
    bot = []
    top = []
    for k in range(n_pts):
        a = 2.0 * math.pi * k / n_pts
        f_mul = 1.0 if (k % 2 == 0) else (1.0 - flute_depth)
        ca, sa = math.cos(a), math.sin(a)
        bot.append(tmp.verts.new(c + (rm @ Vector((ca * r_base * f_mul, sa * r_base * f_mul, -hz)))))
        top.append(tmp.verts.new(c + (rm @ Vector((ca * r_top * f_mul, sa * r_top * f_mul, +hz)))))
    tmp.faces.new(list(reversed(bot)))
    tmp.faces.new(top)
    for k in range(n_pts):
        nk = (k + 1) % n_pts
        tmp.faces.new((bot[k], bot[nk], top[nk], top[k]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_faceted_rock(bm, center, radii, seed=1, rot_mat3=None, z_floor=None, z_cap=None, sub=1):
    """Append an angular chiseled low-poly Martian/Titan boulder (12 verts at sub=1!)."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
    rx, ry, rz = radii
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    for v in tmp.verts:
        k = 0.75 + 0.46 * rng.random()
        p = Vector((v.co.x * rx * k, v.co.y * ry * k, v.co.z * rz * k))
        p = rm @ p + c
        if z_floor is not None and p.z < z_floor:
            p.z = z_floor
        if z_cap is not None and p.z > z_cap:
            p.z = z_cap
        v.co = p
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_faceted_shard(bm, base_center, radii_xy, height, rot_mat3=None, sides=6,
                            tip_ratio=0.28, seed=1, skew=(0.0, 0.0), bottom_taper=0.0):
    """
    Append a dramatic angular obsidian spire or floating gravity-defying volcanic shard.
    If bottom_taper > 0, tapers underside to a faceted point (for floating corner shards!).
    """
    rng = random.Random(seed)
    rx, ry = radii_xy
    sx, sy = skew
    tmp = bmesh.new()
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    bc = Vector(base_center)

    def _xform(p):
        return bc + (rm @ p)

    z_sh = height * (1.0 - tip_ratio)
    z_lo = height * bottom_taper if bottom_taper > 0.0 else 0.0
    z_mid = z_lo + (z_sh - z_lo) * 0.48

    angles = [2.0 * math.pi * i / sides + rng.uniform(-0.14, 0.14) for i in range(sides)]
    rad_j = [0.80 + 0.36 * rng.random() for _ in range(sides)]

    r_lo = [tmp.verts.new(_xform(Vector((
        math.cos(angles[i]) * rx * rad_j[i] * (0.72 if bottom_taper > 0 else 1.0),
        math.sin(angles[i]) * ry * rad_j[i] * (0.72 if bottom_taper > 0 else 1.0),
        z_lo,
    )))) for i in range(sides)]

    r_mid = [tmp.verts.new(_xform(Vector((
        math.cos(angles[i]) * rx * rad_j[i] * (1.12 if bottom_taper > 0 else 0.88) + sx * 0.45,
        math.sin(angles[i]) * ry * rad_j[i] * (1.12 if bottom_taper > 0 else 0.88) + sy * 0.45,
        z_mid + rng.uniform(-0.04, 0.04) * height,
    )))) for i in range(sides)]

    r_sh = [tmp.verts.new(_xform(Vector((
        math.cos(angles[i]) * rx * rad_j[i] * 0.68 + sx * 0.85,
        math.sin(angles[i]) * ry * rad_j[i] * 0.68 + sy * 0.85,
        z_sh + rng.uniform(-0.05, 0.05) * height,
    )))) for i in range(sides)]

    tip_v = tmp.verts.new(_xform(Vector((sx, sy, height))))

    if bottom_taper > 0.0:
        bot_tip = tmp.verts.new(_xform(Vector((-sx * 0.35, -sy * 0.35, 0.0))))
        for i in range(sides):
            ni = (i + 1) % sides
            tmp.faces.new((bot_tip, r_lo[ni], r_lo[i]))
    else:
        tmp.faces.new(list(reversed(r_lo)))

    for i in range(sides):
        ni = (i + 1) % sides
        tmp.faces.new((r_lo[i], r_lo[ni], r_mid[ni], r_mid[i]))
        tmp.faces.new((r_mid[i], r_mid[ni], r_sh[ni], r_sh[i]))
        tmp.faces.new((r_sh[i], r_sh[ni], tip_v))

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_ring_arc_shell(bm, center, r_in, r_out, half_depth, start_deg, end_deg,
                             segs=9, rot_mat3=None, bevel_outer=0.018, z_stretch=1.0):
    """
    Sweep a crisp chamfered rectangular-section circular/oval alien Q-Ship hull arc
    in the local XZ plane (extruded along local Y in [-half_depth..+half_depth]).
    """
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    hd = half_depth
    bo = min(bevel_outer, half_depth * 0.45, (r_out - r_in) * 0.35)
    prof = [
        (r_in, -hd * 0.84),
        (r_in, +hd * 0.84),
        (r_out - bo, +hd),
        (r_out, +hd - bo),
        (r_out, -(hd - bo)),
        (r_out - bo, -hd),
    ]
    n_p = len(prof)
    tmp = bmesh.new()
    rings = []
    for i in range(segs + 1):
        t = i / float(segs)
        ang = math.radians(start_deg + t * (end_deg - start_deg))
        ca, sa = math.cos(ang), math.sin(ang)
        ring = []
        for rad, yy in prof:
            lp = Vector((ca * rad, yy, sa * rad * z_stretch))
            ring.append(tmp.verts.new(c + (rm @ lp)))
        rings.append(ring)

    tmp.faces.new(list(reversed(rings[0])))
    tmp.faces.new(rings[-1])
    for i in range(segs):
        ra, rb = rings[i], rings[i + 1]
        for k in range(n_p):
            nk = (k + 1) % n_p
            tmp.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_to_obj(name, bm, mat, smooth=False):
    """Finalize a BMesh into a linked Blender Mesh Object."""
    if len(bm.faces) == 0:
        bm.free()
        return None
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


# ---------------------------------------------------------------------------
# Full High-Resolution PBR Material Suite (Desktop PBR + Mobile WebGL2 Tags)
# ---------------------------------------------------------------------------

def build_materials():
    p = lambda fn: os.path.join(TEX_DIR, fn)

    mat_board = make_textured_pbr_mat(
        "TitanBoardPBR",
        albedo_path=p("titan_board_albedo.jpg"),
        normal_path=p("titan_board_normal.png"),
        rough_path=p("titan_board_rough.jpg"),
        emissive_path=p("titan_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.86,
        normal_strength=1.0,
        emission_strength=0.72,
        mobile_mat_type=5,
        mobile_hex="#b85b2f",
    )

    mat_wall = make_textured_pbr_mat(
        "TitanWallPBR",
        albedo_path=p("titan_wall_albedo.jpg"),
        normal_path=p("titan_wall_normal.png"),
        rough_path=p("titan_wall_rough.jpg"),
        metallic=0.0,
        roughness=0.88,
        normal_strength=1.05,
        mobile_mat_type=7,
        mobile_hex="#9c4824",
    )

    return {
        "board": mat_board,
        "wall": mat_wall,

        # Collector Plinth & Titan Volcanic Canyon Rock Palette (seamlessly matched to board albedo!)
        "plinth_black": make_diorama_mat("TitanPlinthBlack", "#121316", roughness=0.72, metallic=0.06),
        "rust_rock": make_diorama_mat("TitanRustRock", "#bf592a", roughness=0.88, metallic=0.0),
        "rust_rock_dark": make_diorama_mat("TitanRustRockDark", "#7a3317", roughness=0.90, metallic=0.0),
        "rust_dust": make_diorama_mat("TitanRustDust", "#d67741", roughness=0.92, metallic=0.0),

        # Ancient Titan Ruin Stone (Aqueducts, Citadel, Bunkers, Stairs, Columns)
        "ruin_stone": make_diorama_mat("TitanRuinStone", "#76695d", roughness=0.86, metallic=0.0),
        "ruin_stone_light": make_diorama_mat("TitanRuinStoneLight", "#a3917e", roughness=0.80, metallic=0.0),
        "ruin_stone_dark": make_diorama_mat("TitanRuinStoneDark", "#4a4038", roughness=0.90, metallic=0.0),

        # Gravity-Shattered Volcanic Black-Obsidian (keeps glossy volcanic specular in optimize_glbs!)
        "obsidian": make_diorama_mat("TitanObsidian", "#1b1e26", roughness=0.26, metallic=0.16),
        "obsidian_edge": make_diorama_mat("TitanObsidianEdge", "#383f4e", roughness=0.28, metallic=0.58),

        # Crashed Alien Q-Ship & Starship Engine Nacelle Gunmetal Alloys
        "gunmetal": make_diorama_mat("TitanGunmetal", "#2e343e", roughness=0.42, metallic=0.80),
        "gunmetal_light": make_diorama_mat("TitanGunmetalLight", "#5d6778", roughness=0.32, metallic=0.88),
        "gunmetal_burnt": make_diorama_mat("TitanGunmetalBurnt", "#573829", roughness=0.56, metallic=0.56),

        # Subtle Glowing Ember-Crimson Gravity Rift Veins & Smoldering Engine Cores
        "ember_glow": make_diorama_mat(
            "TitanEmberGlow", "#ea580c", roughness=0.30, metallic=0.0,
            emission_hex="#ea580c", emission_strength=1.55, mobile_mat_type=3,
        ),
        "crimson_rift": make_diorama_mat(
            "TitanCrimsonRift", "#dc2626", roughness=0.28, metallic=0.0,
            emission_hex="#c81e1e", emission_strength=1.35, mobile_mat_type=3,
        ),

        # Crystal-Clear Translucent Acrylic Tabletop Flight Stands (NW/NE/SW/SE Floating Shards)
        "acrylic_clear": make_diorama_mat(
            "TitanFlightStandAcrylic", "#c8dce8", roughness=0.06, metallic=0.04,
            alpha=0.24, mobile_mat_type=4,
        ),
    }


# ---------------------------------------------------------------------------
# 1. Carved 24x16 Titan Wasteland Board Surface (Exact Planar & Wall PBR UVs)
# ---------------------------------------------------------------------------

def build_titan_board(mats):
    objs = []
    rng = random.Random(202607)
    tile_specs = {}
    crater_tiles = set(NACELLE_TILES) | {(20, 5)}

    for gy in range(H):
        for gx in range(W):
            d_var = rng.uniform(-0.022, 0.022)
            w_var = rng.uniform(-0.012, 0.012)
            is_promenade = (10 <= gx <= 13)

            if (gx, gy) in CITADEL_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#7d7064", d_var * 0.85, w_var),
                    "side_srgb": hex_vary("#5b4c42", d_var * 0.5, 0.0),
                    "bevel_xy": 0.028,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            elif (gx, gy) in BUNKER_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#796c60", d_var * 0.85, w_var),
                    "side_srgb": hex_vary("#59493f", d_var * 0.5, 0.0),
                    "bevel_xy": 0.028,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            elif (gx, gy) in FLANK_CLIFF_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#857364", d_var * 0.85, w_var),
                    "side_srgb": hex_vary("#8f3f1e", d_var * 0.6, 0.01),
                    "bevel_xy": 0.026,
                    "bevel_z": 0.016,
                    "shrink": 0.008,
                }
            elif (gx, gy) in crater_tiles:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#7c3b20", d_var * 0.7, w_var),
                    "side_srgb": hex_vary("#602b16", d_var * 0.4, 0.0),
                    "bevel_xy": 0.016,
                    "bevel_z": 0.010,
                    "shrink": 0.004,
                }
            elif is_promenade:
                center_weight = 1.0 if gx in (11, 12) else 0.55
                base_hex = "#87624c" if center_weight > 0.8 else "#a35a36"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(base_hex, d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#6b3b24", d_var * 0.5, 0.0),
                    "bevel_xy": 0.022,
                    "bevel_z": 0.014,
                    "shrink": 0.006,
                }
            else:
                checker = 0.010 if (gx + gy) % 2 == 0 else -0.010
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#c16130", d_var * 0.85 + checker, w_var),
                    "side_srgb": hex_vary("#8c3f1d", d_var * 0.5, 0.0),
                    "bevel_xy": 0.018,
                    "bevel_z": 0.010,
                    "shrink": 0.005,
                }

    board_obj = build_carved_board_surface(
        "Floor_TitanGrid",
        W, H,
        tile_specs,
        mat=mats["board"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["wall"],
        wall_uv_scale=1.45,
    )
    objs.append(board_obj)

    # Solid recessed sub-groove backing strictly below tile bevels (zero Z-fighting!)
    bm_back = bmesh.new()
    bm_append_box(bm_back, (0.0, 0.0, -0.062), (W + 0.02, H + 0.02, 0.056))
    objs.append(bm_to_obj("Floor_GrooveBacking", bm_back, mats["rust_rock_dark"]))

    return objs


# ---------------------------------------------------------------------------
# 2. Matte-Black Collector Plinth Skirt & Jagged Layered Volcanic Canyon Rim
# ---------------------------------------------------------------------------

def build_plinth_and_canyon_rim(mats):
    objs = []
    bm_plinth = bmesh.new()
    bm_rust = bmesh.new()
    bm_rust_dark = bmesh.new()
    bm_dust = bmesh.new()
    bm_stone_dk = bmesh.new()

    hw, hh = W * 0.5, H * 0.5  # 12.0, 8.0
    rim_x = 1.48   # Outer edge bx = +-13.48
    rim_y = 1.32   # Outer edge by = +-9.32
    ow = W + rim_x * 2.0  # 26.96
    oh = H + rim_y * 2.0  # 18.64

    # A. Crisp Matte-Black Museum Collector Plinth Skirt (SLAB_BOT_Z = -0.380 .. -0.048)
    skirt_bot = SLAB_BOT_Z
    skirt_top = -0.048
    skirt_h = skirt_top - skirt_bot
    skirt_zc = 0.5 * (skirt_bot + skirt_top)

    # Solid under-tray + subtle stepped museum base foot
    bm_append_box(bm_plinth, (0.0, 0.0, skirt_bot + 0.038), (ow + 0.08, oh + 0.08, 0.076))
    bm_append_box(bm_plinth, (0.0, +(hh + rim_y * 0.5 + 0.02), skirt_zc), (ow, rim_y - 0.04, skirt_h))
    bm_append_box(bm_plinth, (0.0, -(hh + rim_y * 0.5 + 0.02), skirt_zc), (ow, rim_y - 0.04, skirt_h))
    bm_append_box(bm_plinth, (-(hw + rim_x * 0.5 + 0.02), 0.0, skirt_zc), (rim_x - 0.04, H + 0.08, skirt_h))
    bm_append_box(bm_plinth, (+(hw + rim_x * 0.5 + 0.02), 0.0, skirt_zc), (rim_x - 0.04, H + 0.08, skirt_h))

    # B. Fractured Rust-Orange Volcanic Rim Apron Crust atop the Plinth Skirt
    #    Strictly outside |bx| >= 12.05 or |by| >= 8.05!
    apron_z_bot = -0.056
    apron_z_top = +0.024
    apron_h = apron_z_top - apron_z_bot
    apron_zc = 0.5 * (apron_z_bot + apron_z_top)

    bm_append_box(bm_rust, (0.0, +(hh + 0.05 + (rim_y - 0.03) * 0.5), apron_zc), (ow + 0.04, rim_y - 0.03, apron_h))
    bm_append_box(bm_rust, (0.0, -(hh + 0.05 + (rim_y - 0.03) * 0.5), apron_zc), (ow + 0.04, rim_y - 0.03, apron_h))
    bm_append_box(bm_rust, (-(hw + 0.05 + (rim_x - 0.03) * 0.5), 0.0, apron_zc), (rim_x - 0.03, H + 0.12, apron_h))
    bm_append_box(bm_rust, (+(hw + 0.05 + (rim_x - 0.03) * 0.5), 0.0, apron_zc), (rim_x - 0.03, H + 0.12, apron_h))

    rng = random.Random(7702)

    # C. Sculpted Multi-Tier Jagged Volcanic Canyon Rim Terraces & Crags (matching concept art!)
    # 1. North Rim Craggy Terraces (by in [+8.16..+9.30])
    for ix in range(22):
        tx = -11.6 + ix * (23.2 / 21.0)
        in_nw_aq = (-7.9 <= tx <= -4.0)
        in_ne_aq = (+4.2 <= tx <= +8.1)
        if in_nw_aq or in_ne_aq:
            # Stepped rocky foundation shelf beneath North aqueducts + back canyon rim lip
            bm_append_trap_box(
                bm_dust, (tx, +8.74, apron_z_top + 0.055),
                (1.22, 1.06, 0.11), 0.88, 0.84,
            )
            bm_append_trap_box(
                bm_rust_dark, (tx, +9.14, apron_z_top + 0.14),
                (1.14, 0.34, 0.28), 0.68, 0.60, rot_deg(0, 0, rng.uniform(-8, 8)),
            )
            continue
        if abs(tx) < 1.65:
            # Weathered fractured stone promenade spill + orange dust crags (organic, non-boxy!)
            bm_append_trap_box(
                bm_dust, (tx, +8.68, apron_z_top + 0.042),
                (1.16, 0.96, 0.084), 0.84, 0.80, rot_deg(0, 0, rng.uniform(-9, 9)),
            )
            bm_append_box(
                bm_stone_dk,
                (tx * 0.92, +8.44 + rng.uniform(-0.08, 0.08), apron_z_top + 0.096),
                (rng.uniform(0.54, 0.78), rng.uniform(0.42, 0.58), 0.044),
                rot_deg(rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-14, 14)),
            )
            bm_append_faceted_rock(
                bm_rust_dark, (tx + rng.uniform(-0.2, 0.2), +9.06, apron_z_top + 0.12),
                (0.42, 0.24, 0.14), seed=780 + ix, z_floor=apron_z_top - 0.01, sub=1,
            )
            continue
        # Tall jagged burnt-sienna volcanic canyon crag ridges framing North wasteland!
        h_crag = rng.uniform(0.24, 0.44)
        bm_append_trap_box(
            bm_rust_dark if ix % 2 == 0 else bm_rust,
            (tx, +8.78 + rng.uniform(-0.12, 0.14), apron_z_top + h_crag * 0.5 - 0.01),
            (rng.uniform(1.10, 1.48), rng.uniform(0.84, 1.04), h_crag),
            0.66, 0.62, rot_deg(0, 0, rng.uniform(-14, 14)),
        )
        # Upper stepped volcanic cap rock
        bm_append_trap_box(
            bm_dust if ix % 3 == 0 else bm_rust,
            (tx + rng.uniform(-0.15, 0.15), +8.96, apron_z_top + h_crag + 0.07),
            (rng.uniform(0.68, 0.96), rng.uniform(0.46, 0.64), rng.uniform(0.14, 0.22)),
            0.60, 0.58, rot_deg(0, 0, rng.uniform(-18, 18)),
        )

    # Signature Large Tilted Rust-Orange Boulder Outcrops flanking North central promenade (concept art!)
    north_boulders = [
        (-2.55, +8.72, (0.78, 0.46, 0.62), rot_deg(14, -22, 24), 101, bm_rust),
        (-3.42, +8.58, (0.48, 0.34, 0.36), rot_deg(-8, 14, -16), 102, bm_rust_dark),
        (-2.05, +8.92, (0.38, 0.28, 0.32), rot_deg(10, -10, 12), 107, bm_dust),
        (+2.75, +8.74, (0.82, 0.48, 0.66), rot_deg(12, 24, -26), 103, bm_rust),
        (+3.68, +8.58, (0.48, 0.34, 0.36), rot_deg(6, -16, 20), 104, bm_rust_dark),
        (+2.10, +8.94, (0.40, 0.28, 0.34), rot_deg(-8, 12, -15), 108, bm_dust),
        (-10.10, +8.74, (0.72, 0.46, 0.50), rot_deg(10, -16, 18), 105, bm_rust),
        (+10.10, +8.74, (0.72, 0.46, 0.50), rot_deg(-8, 18, -20), 106, bm_rust),
    ]
    for bx_r, by_r, rads, rm_r, sd, target_bm in north_boulders:
        bm_append_faceted_rock(
            target_bm, (bx_r, by_r, apron_z_top + rads[2] * 0.48),
            rads, seed=sd, rot_mat3=rm_r, z_floor=apron_z_top - 0.02, sub=1,
        )

    # 2. West & East Dramatic Layered Jagged Martian Canyon Cliff Rims (|bx| in [12.16..13.44])
    for side_sign in (-1.0, 1.0):
        for iy in range(16):
            ty = -7.2 + iy * (14.4 / 15.0)
            near_cliff = abs(ty) <= 3.0
            h_crag = rng.uniform(0.28, 0.48) if near_cliff else rng.uniform(0.16, 0.30)
            cx_r = side_sign * (hw + 0.78 + rng.uniform(-0.10, 0.14))
            bm_append_trap_box(
                bm_rust_dark if iy % 2 == 0 else bm_rust,
                (cx_r, ty, apron_z_top + h_crag * 0.5 - 0.01),
                (rng.uniform(0.98, 1.24), rng.uniform(0.96, 1.24), h_crag),
                0.70, 0.72, rot_deg(0, 0, rng.uniform(-10, 10)),
            )
            # Outer jagged cliff-edge strata blocks
            bm_append_trap_box(
                bm_dust if iy % 3 == 0 else bm_rust,
                (side_sign * (hw + 1.12), ty + rng.uniform(-0.14, 0.14), apron_z_top + h_crag + 0.06),
                (rng.uniform(0.46, 0.62), rng.uniform(0.70, 0.96), rng.uniform(0.12, 0.22)),
                0.64, 0.68, rot_deg(0, 0, rng.uniform(-12, 12)),
            )
            # Sculpted dark volcanic crag outcrops & weathered basalt rocks along flanks
            if iy in (1, 4, 7, 10, 13):
                bm_append_faceted_rock(
                    bm_rust if iy % 2 == 0 else bm_stone_dk,
                    (side_sign * 13.06, ty + rng.uniform(-0.2, 0.2), apron_z_top + h_crag + 0.12),
                    (0.38, 0.48, 0.32), seed=210 + iy + (50 if side_sign > 0 else 0),
                    rot_mat3=rot_deg(rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 90)),
                    z_floor=apron_z_top, sub=1,
                )

    # 3. South Front Rim (by in [-9.30..-8.12]):
    #    STRICT CONTRACT: Central South front (|bx| <= 7.35) stays <= 0.135m tall
    #    so default & low tabletop camera views are NEVER blocked!
    for ix in range(18):
        tx = -11.2 + ix * (22.4 / 17.0)
        if abs(tx) <= 7.30:
            # Organic fractured stepped burnt-sienna volcanic ledges (z_top <= 0.115m!)
            h_low = rng.uniform(0.036, 0.078)
            bm_append_trap_box(
                bm_dust if ix % 3 == 0 else (bm_rust_dark if ix % 4 == 1 else bm_rust),
                (tx, -8.68 + rng.uniform(-0.12, 0.10), apron_z_top + h_low * 0.5 - 0.01),
                (rng.uniform(1.16, 1.48), rng.uniform(0.84, 1.06), h_low),
                0.78, 0.74, rot_deg(0, 0, rng.uniform(-8, 8)),
            )
        else:
            # Stepped rocky foundation pads for the SW & SE ruined South-corner aqueducts
            bm_append_trap_box(
                bm_dust, (tx, -8.74, apron_z_top + 0.042),
                (1.42, 1.06, 0.084), 0.88, 0.85,
            )

    # Sculpted low fractured rust boulders along South front (strictly capped <= 0.128m!)
    south_rocks = [
        (-6.2, -8.68, (0.54, 0.34, 0.092), 301, bm_rust),
        (-5.4, -8.84, (0.42, 0.28, 0.086), 302, bm_rust_dark),
        (-3.6, -8.72, (0.48, 0.30, 0.082), 303, bm_rust),
        (+3.8, -8.74, (0.50, 0.32, 0.084), 304, bm_rust_dark),
        (+5.5, -8.68, (0.56, 0.34, 0.094), 305, bm_rust),
        (+6.3, -8.86, (0.40, 0.26, 0.086), 306, bm_dust),
    ]
    for sx_b, sy_b, rads, sd, t_bm in south_rocks:
        bm_append_faceted_rock(
            t_bm, (sx_b, sy_b, apron_z_top + 0.042),
            rads, seed=sd, rot_mat3=rot_deg(0, 0, rng.uniform(-30, 30)),
            z_floor=apron_z_top - 0.01, z_cap=0.128, sub=1,
        )

    # 4. 4 Flat Outer-Corner Shelf Pads for the Crystal-Clear Flight Stands (NW/NE/SW/SE)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx_c = sx * 12.60
            cy_c = sy * 8.58
            bm_append_trap_box(
                bm_dust, (cx_c, cy_c, apron_z_top + 0.032),
                (1.18, 1.10, 0.074), 0.90, 0.90,
            )

    objs.append(bm_to_obj("Frame_PlinthBlack", bm_plinth, mats["plinth_black"]))
    objs.append(bm_to_obj("Rim_VolcanicRust", bm_rust, mats["rust_rock"]))
    objs.append(bm_to_obj("Rim_VolcanicDark", bm_rust_dark, mats["rust_rock_dark"]))
    objs.append(bm_to_obj("Rim_VolcanicDust", bm_dust, mats["rust_dust"]))
    objs.append(bm_to_obj("Rim_BasaltCrags", bm_stone_dk, mats["ruin_stone_dark"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. 7 Monumental Ruined Multi-Arch Alien Stone Aqueduct Segments Along Rim
# ---------------------------------------------------------------------------

def _append_aqueduct_segment(bm_stone, bm_light, bm_dark, center_xy, z_base, yaw_deg,
                             n_arches=3, arch_span=1.04, pier_w=0.28, depth=0.40,
                             pier_h=0.56, arch_r=0.35, broken_end=1, low_stub=False, seed=1):
    """
    Append a bold monumental ruined multi-arch stone aqueduct with thick piers,
    stepped footings, overhanging capitals, true hollow 5-voussoir arches, bold
    keystones, and weathered broken top aqueduct trough channels!
    """
    rng = random.Random(seed)
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((center_xy[0], center_xy[1], z_base))

    def lp(u, v, z):
        return orig + (rm @ Vector((u, v, z)))

    n_piers = n_arches + 1
    total_len = n_arches * arch_span
    u_start = -total_len * 0.5

    # Piers (stepped footing + heavy shaft + overhanging capital)
    for pi in range(n_piers):
        u_p = u_start + pi * arch_span
        is_end_broken = (broken_end > 0 and pi == n_piers - 1) or (broken_end < 0 and pi == 0)
        ph = pier_h * (0.76 if is_end_broken and low_stub else 1.0)
        bm_append_box(bm_dark, lp(u_p, 0.0, 0.062), (pier_w + 0.10, depth + 0.10, 0.125), rm)
        bm_append_box(bm_stone, lp(u_p, 0.0, 0.11 + ph * 0.5), (pier_w, depth, ph), rm)
        bm_append_box(bm_light, lp(u_p, 0.0, 0.11 + ph + 0.036), (pier_w + 0.08, depth + 0.07, 0.074), rm)

    spring_z = 0.11 + pier_h + 0.02
    crown_z = spring_z + arch_r
    lintel_z = crown_z + (0.108 if not low_stub else 0.082)

    for ai in range(n_arches):
        u_mid = u_start + (ai + 0.5) * arch_span
        is_crumbled_arch = low_stub and ((broken_end > 0 and ai == n_arches - 1) or (broken_end < 0 and ai == 0))

        # 5 thick stone voussoirs forming a true hollow semicircular arch!
        n_v = 5
        for vi in range(n_v):
            if is_crumbled_arch and vi in (3, 4):
                continue
            a0 = math.pi * (vi / float(n_v))
            a1 = math.pi * ((vi + 1) / float(n_v))
            am = 0.5 * (a0 + a1)
            r_mid = arch_r + 0.064
            vu = u_mid - math.cos(am) * r_mid
            vz = spring_z + math.sin(am) * r_mid
            ang_deg = math.degrees(am) - 90.0
            is_key = (vi == 2)
            v_thick = 0.135 if is_key else 0.108
            v_len = (math.pi * r_mid / n_v) + 0.032
            v_dep = depth + (0.044 if is_key else 0.010)
            target = bm_light if is_key else bm_stone
            bm_append_box(target, lp(vu, 0.0, vz), (v_len, v_dep, v_thick), rm @ rot_deg(0, -ang_deg, 0))

        if is_crumbled_arch:
            continue

        # Recessed spandrel masonry haunches above arch shoulders
        for su in (-1.0, 1.0):
            bm_append_box(
                bm_dark,
                lp(u_mid + su * (arch_span * 0.34), 0.0, spring_z + arch_r * 0.64),
                (arch_span * 0.30, depth - 0.032, arch_r * 0.72),
                rm,
            )

        # Heavy overhanging stone entablature slab
        seg_w = arch_span + (0.05 if ai < n_arches - 1 else -0.02)
        bm_append_box(
            bm_light,
            lp(u_mid, 0.0, lintel_z),
            (seg_w, depth + 0.07, 0.080),
            rm,
        )

        # Ruined open top aqueduct channel parapet curbs (jagged uneven broken skyline!)
        for sv in (-1.0, 1.0):
            if ai == n_arches - 1 and sv > 0:
                continue
            curb_h = rng.uniform(0.055, 0.085) if low_stub else rng.uniform(0.10, 0.16)
            curb_len = seg_w * (0.64 if ai == n_arches - 1 else 0.94)
            curb_u = u_mid - (seg_w * 0.14 if ai == n_arches - 1 else 0.0)
            bm_append_box(
                bm_stone,
                lp(curb_u, sv * (depth * 0.44), lintel_z + 0.036 + curb_h * 0.5),
                (curb_len, 0.085, curb_h),
                rm,
            )

    # Fallen weathered masonry debris around pier feet
    for bi in range(2):
        fu = rng.uniform(-total_len * 0.42, total_len * 0.42)
        fv = rng.choice([-1.0, 1.0]) * (depth * 0.5 + 0.10)
        bm_append_box(
            bm_dark if bi % 2 == 0 else bm_stone,
            lp(fu, fv, 0.055),
            (rng.uniform(0.16, 0.24), rng.uniform(0.14, 0.20), rng.uniform(0.09, 0.14)),
            rm @ rot_deg(0, 0, rng.uniform(-35, 35)),
        )


def build_ruined_aqueducts(mats):
    objs = []
    bm_stone = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()

    z_rim = 0.076  # Seated solidly into rim foundation terrace

    # 1. North-West Grand 3-Arch Aqueduct (top-left of concept art, height ~1.18m!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-6.00, +8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=1.06, pier_w=0.29, depth=0.42,
        pier_h=0.52, arch_r=0.35, broken_end=1, low_stub=False, seed=401,
    )
    # 2. North-East Grand 3-Arch Aqueduct (top-right of concept art, height ~1.16m!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(+6.15, +8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=1.06, pier_w=0.29, depth=0.42,
        pier_h=0.50, arch_r=0.35, broken_end=-1, low_stub=False, seed=402,
    )
    # 3. West-South Grand 3-Arch Aqueduct (left-mid of concept art!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-12.76, -1.75), z_base=z_rim + 0.08, yaw_deg=90.0,
        n_arches=3, arch_span=1.04, pier_w=0.28, depth=0.40,
        pier_h=0.48, arch_r=0.34, broken_end=1, low_stub=False, seed=403,
    )
    # 4. West-North Ruined 2-Arch Aqueduct Stub (upper-left of concept art!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-12.76, +4.95), z_base=z_rim + 0.06, yaw_deg=90.0,
        n_arches=2, arch_span=1.02, pier_w=0.28, depth=0.40,
        pier_h=0.42, arch_r=0.32, broken_end=-1, low_stub=False, seed=404,
    )
    # 5. East Grand 3-Arch Aqueduct (right rim balancing the colossal 24x16 board!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(+12.76, +1.05), z_base=z_rim + 0.08, yaw_deg=90.0,
        n_arches=3, arch_span=1.04, pier_w=0.28, depth=0.40,
        pier_h=0.48, arch_r=0.34, broken_end=-1, low_stub=False, seed=405,
    )
    # 6. South-West Ruined 3-Arch Aqueduct Stub (far outer SW corner — unmistakable arch silhouette,
    #    leaves entire South center |bx| <= 7.35 100% open & low!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-9.45, -8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=0.96, pier_w=0.25, depth=0.36,
        pier_h=0.26, arch_r=0.24, broken_end=1, low_stub=True, seed=406,
    )
    # 7. South-East Ruined 3-Arch Aqueduct Stub (far outer SE corner — matching concept art!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(+9.45, -8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=0.96, pier_w=0.25, depth=0.36,
        pier_h=0.26, arch_r=0.24, broken_end=-1, low_stub=True, seed=407,
    )

    objs.append(bm_to_obj("Aqueduct_Stone", bm_stone, mats["ruin_stone"]))
    objs.append(bm_to_obj("Aqueduct_StoneLight", bm_light, mats["ruin_stone_light"]))
    objs.append(bm_to_obj("Aqueduct_StoneDark", bm_dark, mats["ruin_stone_dark"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 4. 4 Signature Floating Black-Obsidian Shards on Crystal-Clear Flight Stands
# ---------------------------------------------------------------------------

def build_corner_floating_shards(mats):
    objs = []
    bm_acrylic = bmesh.new()
    bm_obs = bmesh.new()
    bm_obs_edge = bmesh.new()

    # Bold iconic hovering obsidian shards perched cleanly in all 4 outer corners!
    # Strictly outside [-12.06..+12.06] x [-8.06..+8.06] (disc r=0.44 at 12.60/8.58 -> min edge 12.16/8.14!)
    corner_specs = [
        # (cx, cy, peg_h, shard_h, shard_r, tilt_eul_deg, seed)
        (-12.60, +8.58, 0.72, 1.34, (0.33, 0.27), (-10, +13, +24), 501),  # NW
        (+12.60, +8.58, 0.74, 1.36, (0.34, 0.28), (-10, -14, -30), 502),  # NE
        (-12.60, -8.58, 0.58, 1.12, (0.30, 0.25), (+11, +12, -22), 503),  # SW
        (+12.60, -8.58, 0.58, 1.14, (0.31, 0.26), (+10, -13, +28), 504),  # SE
    ]
    z_pad_top = 0.094

    for cx, cy, peg_h, sh_h, sh_r, tilt, sd in corner_specs:
        # Crystal-Clear Circular Acrylic Tabletop Flight-Stand Disc (+14mm above pad -> ZERO Z-fighting!)
        disc_z0 = z_pad_top + 0.014
        disc_thick = 0.018
        bm_append_cyl(
            bm_acrylic, (cx, cy, disc_z0 + disc_thick * 0.5),
            0.44, 0.43, disc_thick, None, segs=18,
        )
        # Subtle stepped center acrylic peg collar
        collar_z0 = disc_z0 + disc_thick
        bm_append_cyl(
            bm_acrylic, (cx, cy, collar_z0 + 0.022),
            0.082, 0.056, 0.044, None, segs=10,
        )
        # Slender vertical clear acrylic flight rod
        peg_z0 = collar_z0 + 0.040
        bm_append_cyl(
            bm_acrylic, (cx, cy, peg_z0 + peg_h * 0.5),
            0.026, 0.024, peg_h, None, segs=8,
        )

        # Dramatic Gravity-Defying Faceted Black-Obsidian Volcanic Rock Shard hovering above!
        rm_sh = rot_deg(*tilt)
        shard_base = Vector((cx, cy, peg_z0 + peg_h - 0.14))
        bm_append_faceted_shard(
            bm_obs, shard_base, sh_r, sh_h,
            rot_mat3=rm_sh, sides=6, tip_ratio=0.30, seed=sd,
            skew=(0.06, -0.04), bottom_taper=0.26,
        )
        # Sculpted flanking cleaved obsidian crystal ridges catching crisp specular highlights!
        bm_append_faceted_shard(
            bm_obs_edge, shard_base + (rm_sh @ Vector((sh_r[0] * 0.44, 0.03, sh_h * 0.22))),
            (sh_r[0] * 0.54, sh_r[1] * 0.48), sh_h * 0.62,
            rot_mat3=rm_sh @ rot_deg(6, 10, 42), sides=5, tip_ratio=0.34, seed=sd + 10,
            bottom_taper=0.28,
        )
        bm_append_faceted_shard(
            bm_obs, shard_base + (rm_sh @ Vector((-sh_r[0] * 0.36, -0.04, sh_h * 0.16))),
            (sh_r[0] * 0.46, sh_r[1] * 0.42), sh_h * 0.50,
            rot_mat3=rm_sh @ rot_deg(-8, -12, -36), sides=5, tip_ratio=0.36, seed=sd + 20,
            bottom_taper=0.25,
        )

    objs.append(bm_to_obj("Stand_AcrylicFlight", bm_acrylic, mats["acrylic_clear"], smooth=True))
    objs.append(bm_to_obj("Stand_ObsidianShard", bm_obs, mats["obsidian"]))
    objs.append(bm_to_obj("Stand_ObsidianRidge", bm_obs_edge, mats["obsidian_edge"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 5. Citadel, 4 Quadrant Bunkers & Flank Cliff Architecture
# ---------------------------------------------------------------------------

def build_elevated_ruin_architecture(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    # A. 19 Sculpted Ancient Stone Staircases (EVERY landing tile verified 100% CLEAR!)
    stair_defs = [
        # Grand Central Shattered Citadel (5 grand stone stairs matching concept art!)
        ("Citadel_N", 11, 6, "-Y", 0.78, 0.40),   # lands on clear (11,5)
        ("Citadel_S", 12, 9, "+Y", 0.78, 0.40),   # lands on clear (12,10)
        ("Citadel_SC", 11, 8, "+Y", 0.78, 0.40),  # lands on clear (11,9)
        ("Citadel_W", 10, 7, "+X", 0.78, 0.40),   # lands on clear (9,7)
        ("Citadel_E", 13, 8, "-X", 0.78, 0.40),   # lands on clear (14,8)

        # 4 Symmetric Quadrant Bunkers (2 stone staircases each!)
        ("NW_S", 5, 5, "+Y", 0.74, 0.38),         # lands on clear (5,6)
        ("NW_E", 6, 4, "-X", 0.74, 0.38),         # lands on clear (7,4)
        ("NE_S", 18, 5, "+Y", 0.74, 0.38),        # lands on clear (18,6)
        ("NE_W", 17, 4, "+X", 0.74, 0.38),        # lands on clear (16,4)
        ("SW_N", 5, 10, "-Y", 0.74, 0.38),        # lands on clear (5,9)
        ("SW_E", 6, 11, "-X", 0.74, 0.38),        # lands on clear (7,11)
        ("SE_N", 18, 10, "-Y", 0.74, 0.38),       # lands on clear (18,9)
        ("SE_W", 17, 11, "+X", 0.74, 0.38),       # lands on clear (16,11)

        # Twin Flank Canyon Cliff Overlooks (3 stairs each!)
        ("WCliff_N", 1, 6, "-Y", 0.70, 0.36),     # lands on clear (1,5)
        ("WCliff_S", 1, 9, "+Y", 0.70, 0.36),     # lands on clear (1,10)
        ("WCliff_E", 1, 7, "-X", 0.70, 0.36),     # lands on clear (2,7)
        ("ECliff_N", 22, 6, "-Y", 0.70, 0.36),    # lands on clear (22,5)
        ("ECliff_S", 22, 9, "+Y", 0.70, 0.36),    # lands on clear (22,10)
        ("ECliff_W", 22, 8, "+X", 0.70, 0.36),    # lands on clear (21,8)
    ]

    stair_edges = set()
    for tag, gx, gy, d, w_st, run in stair_defs:
        tx, ty = tile_xy(gx, gy, W, H)
        half = run * 0.5
        if d == "+X":
            cx, cy = tx - 0.5 - half, ty
            stair_edges.add((gx, gy, "-X"))
            land = (gx - 1, gy)
        elif d == "-X":
            cx, cy = tx + 0.5 + half, ty
            stair_edges.add((gx, gy, "+X"))
            land = (gx + 1, gy)
        elif d == "+Y":
            cx, cy = tx, ty - 0.5 - half
            stair_edges.add((gx, gy, "-Y"))
            land = (gx, gy + 1)
        else:
            cx, cy = tx, ty + 0.5 + half
            stair_edges.add((gx, gy, "+Y"))
            land = (gx, gy - 1)

        assert land not in ELEV_TILES, f"Stair {tag} lands on elevated {land}!"
        assert land not in BLOCKING_TILES, f"Stair {tag} lands on blocking {land}!"
        assert land not in set(HINDERING_TILES), f"Stair {tag} lands on hindering {land}!"

        st_objs = build_sculpted_staircase(
            f"Stairs_{tag}", cx, cy, z0, z1, d, w_st,
            mats["ruin_stone"], steps=5, run=run,
            side_curbs=True, curb_mat=mats["ruin_stone_dark"],
        )
        objs.extend(st_objs)

    # B. Weathered Ancient Stone Bastion Facades, Cornices, Pilasters & Crumbled Corner Rubble
    bm_stone = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_cliff = bmesh.new()
    bm_cliff_dk = bmesh.new()
    bm_cliff_dust = bmesh.new()

    rng = random.Random(607)
    ruin_elev = CITADEL_TILES | BUNKER_TILES

    for gx, gy in sorted(ruin_elev):
        tx, ty = tile_xy(gx, gy, W, H)
        neighbors = [
            ("+X", (gx + 1, gy), +1.0, 0.0),
            ("-X", (gx - 1, gy), -1.0, 0.0),
            ("+Y", (gx, gy - 1), 0.0, +1.0),
            ("-Y", (gx, gy + 1), 0.0, -1.0),
        ]
        for etag, nb, nx, ny in neighbors:
            if nb in ELEV_TILES or (gx, gy, etag) in stair_edges:
                continue
            is_x = (abs(nx) > 0.5)
            wx = tx + nx * 0.526
            wy = ty + ny * 0.526
            sz_panel = (0.044, 0.94, 0.39) if is_x else (0.94, 0.044, 0.39)
            bm_append_box(bm_stone, (wx, wy, z0 + 0.215), sz_panel)
            wx_f = tx + nx * 0.548
            wy_f = ty + ny * 0.548
            sz_foot = (0.052, 0.96, 0.095) if is_x else (0.96, 0.052, 0.095)
            bm_append_box(bm_dark, (wx_f, wy_f, z0 + 0.047), sz_foot)
            wx_c = tx + nx * 0.546
            wy_c = ty + ny * 0.546
            sz_corn = (0.050, 0.96, 0.058) if is_x else (0.96, 0.050, 0.058)
            bm_append_box(bm_light, (wx_c, wy_c, z1 - 0.052), sz_corn)
            for p_off in (-0.36, +0.36):
                px = tx + nx * 0.558 + (0.0 if is_x else p_off)
                py = ty + ny * 0.558 + (p_off if is_x else 0.0)
                sz_pil = (0.054, 0.14, 0.35) if is_x else (0.14, 0.054, 0.35)
                bm_append_box(bm_dark, (px, py, z0 + 0.22), sz_pil)

    # Crumbled masonry rubble piles tucked right up against non-stair bunker outer corners
    bunker_rubble_spots = [
        (-7.09, +4.09, 611), (-4.91, +1.91, 612),
        (+7.09, +4.09, 613), (+4.91, +1.91, 614),
        (-7.09, -4.09, 615), (-4.91, -1.91, 616),
        (+7.09, -4.09, 617), (+4.91, -1.91, 618),
    ]
    for rx, ry, sd in bunker_rubble_spots:
        r_loc = random.Random(sd)
        for k in range(3):
            ox = r_loc.uniform(-0.09, 0.09)
            oy = r_loc.uniform(-0.09, 0.09)
            bh = r_loc.uniform(0.08, 0.20)
            bm_append_box(
                bm_dark if k == 0 else (bm_light if k == 2 else bm_stone),
                (rx + ox, ry + oy, z0 + bh * 0.5),
                (r_loc.uniform(0.11, 0.18), r_loc.uniform(0.10, 0.16), bh),
                rot_deg(r_loc.uniform(-12, 12), r_loc.uniform(-12, 12), r_loc.uniform(0, 80)),
            )

    # C. 4 Iconic Broken Ancient Fluted Stone Column Stubs Strictly on Central Citadel Corners!
    #    Positioned at (+-0.91, +-1.91 / +-0.91): center is 0.580m from tile center,
    #    outer radius = 0.092m -> min vertex radius = 0.488m >= 0.440m!
    citadel_cols = [
        (-0.91, +1.91, 0.54, 18.0),
        (+0.91, +0.91, 0.66, -22.0),
        (-0.91, -0.91, 0.58, 16.0),
        (+0.91, -1.91, 0.44, -20.0),
    ]
    for cx_c, cy_c, ch, tilt_y in citadel_cols:
        bm_append_box(bm_dark, (cx_c, cy_c, z1 + 0.038), (0.168, 0.168, 0.076))
        bm_append_box(bm_light, (cx_c, cy_c, z1 + 0.088), (0.146, 0.146, 0.028))
        shaft_h = ch - 0.14
        bm_append_fluted_column(
            bm_stone, (cx_c, cy_c, z1 + 0.100 + shaft_h * 0.5),
            0.084, 0.076, shaft_h, None, flutes=6, flute_depth=0.14,
        )
        bm_append_cyl(
            bm_light, (cx_c, cy_c, z1 + 0.100 + shaft_h + 0.018),
            0.074, 0.056, 0.048, rot_deg(tilt_y, 9.0, 0.0), segs=8,
        )

    # D. Organic Layered Martian Canyon Cliff Strata along Twin Flank Overlooks (1,6..9) & (22,6..9)
    #    Varied craggy rock buttresses (strictly <= 0.13m proud of cliff face -> walkable neighbors!)
    for gx, gy in sorted(FLANK_CLIFF_TILES):
        tx, ty = tile_xy(gx, gy, W, H)
        for etag, nb, nx, ny in [("+X", (gx + 1, gy), +1.0, 0.0), ("-X", (gx - 1, gy), -1.0, 0.0)]:
            if nb in ELEV_TILES or (gx, gy, etag) in stair_edges:
                continue
            # Full-height rocky cliff ledge face hugging vertical wall + varied organic boulders
            bm_append_trap_box(
                bm_cliff_dk,
                (tx + nx * 0.532, ty, z0 + 0.205),
                (0.068, 0.94, 0.41), 0.72, 0.92,
            )
            # Varied irregular horizontal strata outcrops (non-repetitive!)
            for k in range(2):
                yo = (-0.28 + k * 0.54) + rng.uniform(-0.08, 0.08)
                h_st = rng.uniform(0.18, 0.36)
                w_st = rng.uniform(0.30, 0.48)
                bm_append_trap_box(
                    bm_cliff if (gy + k) % 2 == 0 else bm_cliff_dust,
                    (tx + nx * 0.562, ty + yo, z0 + h_st * 0.5),
                    (0.095, w_st, h_st), 0.55, 0.68,
                )

    objs.append(bm_to_obj("Ruins_StoneWall", bm_stone, mats["ruin_stone"]))
    objs.append(bm_to_obj("Ruins_StoneLight", bm_light, mats["ruin_stone_light"]))
    objs.append(bm_to_obj("Ruins_StoneDark", bm_dark, mats["ruin_stone_dark"]))
    objs.append(bm_to_obj("Ruins_CliffRust", bm_cliff, mats["rust_rock"]))
    objs.append(bm_to_obj("Ruins_CliffDark", bm_cliff_dk, mats["rust_rock_dark"]))
    objs.append(bm_to_obj("Ruins_CliffDust", bm_cliff_dust, mats["rust_dust"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. 18 Hero Blocking Landmarks:
#    - 3 Massive Broken Half-Buried Circular Alien Q-Ship Hull Rings (~1.05m tall!)
#    - 3 Steeply-Tilted Ribbed Gunmetal Alien Starship Engine Nacelles (~0.92m!)
#    - 12 Towering Faceted Black-Obsidian Monolith Spires w/ Subtle Crimson Rifts
# ---------------------------------------------------------------------------

def _append_qship_ring(bm_gm, bm_gml, bm_gmb, bm_ember, bm_dust, cx, cy, z0, yaw_deg, lean_deg, seed):
    """
    Build a dramatic, towering half-buried broken circular alien Q-Ship hull ring
    strictly inside <= 0.48m half-extent of its tile, soaring ~1.04m above the dust
    with bold segmented gunmetal armor ribs and an iconic shattered crown gap!
    """
    rm = rot_deg(0, 0, yaw_deg) @ rot_deg(lean_deg, 0, 0)
    z_stretch = 1.28  # Dramatic tall circular-arch presence while staying strictly inside 1-tile XY!
    r_out = 0.460
    r_in = 0.318
    hd = 0.096
    ring_c = Vector((cx, cy, z0 + 0.44))  # Top apex reaches z0 + 0.44 + 0.46*1.28 = +1.03m!

    # Twin shattered curved hull arcs with iconic broken crown gap (76..104 deg)!
    bm_append_ring_arc_shell(
        bm_gm, ring_c, r_in, r_out, hd, -26.0, +76.0,
        segs=8, rot_mat3=rm, bevel_outer=0.020, z_stretch=z_stretch,
    )
    bm_append_ring_arc_shell(
        bm_gm, ring_c, r_in, r_out, hd, +104.0, +206.0,
        segs=8, rot_mat3=rm, bevel_outer=0.020, z_stretch=z_stretch,
    )

    # Inner recessed dark burnt structural track ring (narrower in Y & inset in R -> ZERO Z-fighting!)
    bm_append_ring_arc_shell(
        bm_gmb, ring_c, r_in - 0.026, r_in + 0.008, hd * 0.46, -20.0, +74.0,
        segs=7, rot_mat3=rm, bevel_outer=0.006, z_stretch=z_stretch,
    )
    bm_append_ring_arc_shell(
        bm_gmb, ring_c, r_in - 0.026, r_in + 0.008, hd * 0.46, +106.0, +200.0,
        segs=7, rot_mat3=rm, bevel_outer=0.006, z_stretch=z_stretch,
    )

    # 8 Heavy Raised Alien Armor Rib Collars clamped radially around both curved ring halves!
    rib_angles = [-6.0, 18.0, 42.0, 66.0, 114.0, 138.0, 162.0, 186.0]
    r_mid = 0.5 * (r_in + r_out)
    for ang_d in rib_angles:
        ang = math.radians(ang_d)
        lp = Vector((math.cos(ang) * r_mid, 0.0, math.sin(ang) * r_mid * z_stretch))
        # Local tangent direction along stretched ellipse
        tx_e = -math.sin(ang)
        tz_e = math.cos(ang) * z_stretch
        tang_deg = math.degrees(math.atan2(tz_e, tx_e))
        rib_rm = rm @ rot_deg(0, -tang_deg, 0)
        bm_append_box(
            bm_gml,
            ring_c + (rm @ lp),
            (0.056, hd * 2.34, (r_out - r_in) + 0.044),
            rib_rm,
        )

    # Sheared jagged structural beams & subtle smoldering fracture ember inside crown gap!
    for ang_tip, dir_s in [(76.0, +1.0), (104.0, -1.0)]:
        ang = math.radians(ang_tip)
        pt_t = Vector((math.cos(ang) * r_mid, 0.0, math.sin(ang) * r_mid * z_stretch))
        tang = Vector((-math.sin(ang) * dir_s, 0.0, math.cos(ang) * z_stretch * dir_s)).normalized()
        g_rm = rm @ rot_deg(0, -(ang_tip - 90.0), 0)
        bm_append_box(bm_gml, ring_c + (rm @ (pt_t + tang * 0.050)), (0.105, 0.062, 0.058), g_rm)
        bm_append_box(bm_ember, ring_c + (rm @ (pt_t + tang * 0.016)), (0.028, 0.052, 0.052), g_rm)

    # Low sculpted impact dirt collars banking both buried ring legs (tight <= 0.465m!)
    for sx in (-1.0, 1.0):
        foot_p = Vector((cx, cy, z0)) + (rot_deg(0, 0, yaw_deg) @ Vector((sx * 0.34, 0.0, 0.045)))
        bm_append_faceted_rock(
            bm_dust, foot_p, (0.125, 0.165, 0.072),
            seed=seed + (1 if sx > 0 else 2), z_floor=z0 - 0.01, sub=1,
        )


def _append_crashed_nacelle(bm_gm, bm_gml, bm_gmb, bm_ember, bm_dust, cx, cy, z0, yaw_deg, seed):
    """
    Build a dramatic angled ribbed dark-gunmetal alien starship engine nacelle
    skidding nose-first into a Martian impact crater berm (strictly <= 0.48m half-extent!).
    """
    rm_yaw = rot_deg(0, 0, yaw_deg)
    # Iconic 33-deg dramatic alien starship crash pitch -> unmistakable hull silhouette from ALL angles!
    rm = rm_yaw @ rot_deg(33.0, 0.0, 0.0)
    hull_c = Vector((cx, cy, z0 + 0.30))

    def wp(lx, ly, lz):
        return hull_c + (rm @ Vector((lx, ly, lz)))

    # Main heavy ribbed alien starship engine fuselage (len = 0.86m)
    bm_append_cyl(bm_gm, hull_c, 0.145, 0.192, 0.86, rm @ rot_deg(90, 0, 0), segs=8)

    # Armored dorsal keel & ventral spine plates
    bm_append_box(bm_gml, wp(0.0, 0.04, +0.180), (0.14, 0.72, 0.055), rm)
    bm_append_box(bm_gmb, wp(0.0, -0.04, -0.155), (0.16, 0.64, 0.048), rm)

    # 5 Heavy Raised Alien Armored Hull Rib Bands along fuselage
    for ly, rad_r in [(-0.28, 0.168), (-0.11, 0.178), (+0.06, 0.190), (+0.23, 0.200), (+0.37, 0.208)]:
        bm_append_cyl(bm_gml, wp(0.0, ly, 0.0), rad_r, rad_r, 0.042, rm @ rot_deg(90, 0, 0), segs=8)

    # Twin Armored Lateral Intake Cowlings & Swept Alien Dorsal Stabilizer Wings
    for sx in (-1.0, 1.0):
        bm_append_box(bm_gmb, wp(sx * 0.195, 0.05, 0.0), (0.085, 0.56, 0.16), rm)
        bm_append_box(
            bm_gm, wp(sx * 0.228, +0.16, +0.135),
            (0.042, 0.42, 0.21), rm @ rot_deg(0, sx * 28.0, 0),
        )
        bm_append_box(
            bm_gml, wp(sx * 0.244, +0.16, +0.228),
            (0.048, 0.34, 0.040), rm @ rot_deg(0, sx * 28.0, 0),
        )

    # Heavy Dark Thruster Exhaust Bell + Subtle Deep Recessed Smoldering Core
    bm_append_cyl(bm_gmb, wp(0.0, +0.425, 0.0), 0.174, 0.146, 0.088, rm @ rot_deg(90, 0, 0), segs=8)
    bm_append_cyl(bm_gm, wp(0.0, +0.452, 0.0), 0.120, 0.114, 0.040, rm @ rot_deg(90, 0, 0), segs=8)
    bm_append_cyl(bm_ember, wp(0.0, +0.464, 0.0), 0.052, 0.048, 0.026, rm @ rot_deg(90, 0, 0), segs=8)

    # Sculpted Crescent Impact Crater Dirt Berm around buried nose (<= 0.455m!)
    for ang_d, dist, rads, k in [
        (-145, 0.25, (0.15, 0.13, 0.10), 1),
        (-90,  0.28, (0.17, 0.14, 0.12), 2),
        (-35,  0.25, (0.15, 0.13, 0.10), 3),
    ]:
        a = math.radians(ang_d)
        bp = Vector((cx, cy, z0)) + (rm_yaw @ Vector((math.cos(a) * dist, math.sin(a) * dist, 0.050)))
        bm_append_faceted_rock(bm_dust, bp, rads, seed=seed + k, z_floor=z0 - 0.01, sub=1)


def _append_obsidian_monolith(bm_obs, bm_obs_edge, bm_rift, bm_rust_dk, cx, cy, z0,
                              height, yaw_deg, lean_x, lean_y, seed):
    """
    Build a menacing towering Gravity-Shattered Black-Obsidian Alien Monolith Spire
    with bold faceted charcoal-obsidian obelisk mass and a RAZOR-THIN subtle recessed
    glowing ember-crimson gravity rift fissure — 100% faithful to the concept art!
    """
    rm = rot_deg(0, 0, yaw_deg) @ rot_deg(lean_x, lean_y, 0.0)
    orig = Vector((cx, cy, z0))

    def wp(lx, ly, lz):
        return orig + (rm @ Vector((lx, ly, lz)))

    # 1. Stepped angular dark-obsidian & volcanic crater plinth (r <= 0.38m)
    bm_append_trap_box(bm_rust_dk, (cx, cy, z0 + 0.050), (0.58, 0.54, 0.100), 0.78, 0.76, rot_deg(0, 0, yaw_deg + 15))
    bm_append_trap_box(bm_obs, (cx, cy, z0 + 0.128), (0.46, 0.42, 0.136), 0.76, 0.74, rot_deg(0, 0, yaw_deg))

    # 2. Razor-Thin Recessed Crimson-Ember Gravity Rift Core (narrow 30mm hairline crack!)
    core_h = height * 0.66
    bm_append_trap_box(
        bm_rift, wp(0.0, 0.0, 0.14 + core_h * 0.5),
        (0.032, 0.245, core_h), 0.50, 0.50, rm,
    )

    # 3. Bold Twin Towering Faceted Black-Obsidian Obelisk Armor Blades
    #    Close tightly around the 30mm crimson seam (leaving ONLY a subtle hairline rift glow!)
    for sx in (-1.0, 1.0):
        bm_append_trap_box(
            bm_obs,
            wp(sx * 0.096, 0.0, 0.10 + (height * 0.80) * 0.5),
            (0.166, 0.285, height * 0.80),
            0.54, 0.50, rm, top_shift=(-sx * 0.036, 0.0),
        )
        # Sharp specular-catching obsidian bevel ridge along outer flank
        bm_append_trap_box(
            bm_obs_edge,
            wp(sx * 0.172, 0.0, 0.14 + (height * 0.66) * 0.5),
            (0.056, 0.150, height * 0.66),
            0.44, 0.46, rm, top_shift=(-sx * 0.044, 0.0),
        )

    # 4. Fractured Angled Obsidian Obelisk Crown Spire (sharp chiseled apex!)
    bm_append_faceted_shard(
        bm_obs, wp(0.0, 0.0, 0.10 + height * 0.70),
        (0.148, 0.138), height * 0.36,
        rot_mat3=rm, sides=5, tip_ratio=0.66, seed=seed, skew=(0.025, -0.015),
    )

    # 5. Secondary Cleaved Obsidian Splinter Shard wedged tightly at base flank
    bm_append_faceted_shard(
        bm_obs_edge, orig + (rot_deg(0, 0, yaw_deg) @ Vector((0.24, 0.12, 0.02))),
        (0.088, 0.075), height * 0.35,
        rot_mat3=rot_deg(0, 0, yaw_deg) @ rot_deg(12, 18, 25),
        sides=5, tip_ratio=0.45, seed=seed + 30,
    )


def build_blocking_landmarks(mats):
    objs = []
    z0 = elev_z(0)

    bm_gm = bmesh.new()
    bm_gml = bmesh.new()
    bm_gmb = bmesh.new()
    bm_ember = bmesh.new()
    bm_dust = bmesh.new()
    bm_obs = bmesh.new()
    bm_obs_edge = bmesh.new()
    bm_rift = bmesh.new()
    bm_rust_dk = bmesh.new()

    # A. 3 Massive Broken Half-Buried Circular Alien Q-Ship Hull Rings
    qship_specs = [
        ((11, 3), -26.0, +7.0, 701),
        ((12, 12), +28.0, -7.0, 702),
        ((20, 5), -52.0, +8.0, 703),
    ]
    for (gx, gy), yaw, lean, sd in qship_specs:
        tx, ty = tile_xy(gx, gy, W, H)
        _append_qship_ring(bm_gm, bm_gml, bm_gmb, bm_ember, bm_dust, tx, ty, z0, yaw, lean, sd)

    # B. 3 Dramatically-Angled Ribbed Gunmetal Alien Starship Engine Nacelles in Craters
    nacelle_specs = [
        ((3, 5), +36.0, 711),
        ((3, 10), -54.0, 712),
        ((20, 10), +126.0, 713),
    ]
    for (gx, gy), yaw, sd in nacelle_specs:
        tx, ty = tile_xy(gx, gy, W, H)
        _append_crashed_nacelle(bm_gm, bm_gml, bm_gmb, bm_ember, bm_dust, tx, ty, z0, yaw, sd)

    # C. 12 Towering Gravity-Shattered Black-Obsidian Alien Monolith Spires
    rng = random.Random(720)
    inner_guard = {(9, 6), (14, 9), (9, 9), (14, 6)}
    far_corners = {(2, 2), (21, 13)}

    for idx, (gx, gy) in enumerate(MONOLITH_TILES):
        tx, ty = tile_xy(gx, gy, W, H)
        if (gx, gy) in inner_guard:
            mh = rng.uniform(1.34, 1.46)
        elif (gx, gy) in far_corners:
            mh = rng.uniform(1.14, 1.24)
        else:
            mh = rng.uniform(1.22, 1.36)
        yaw = math.degrees(math.atan2(-ty, -tx)) + rng.uniform(-18.0, 18.0)
        lean_x = rng.uniform(-5.0, 5.0)
        lean_y = rng.uniform(-5.0, 5.0)
        _append_obsidian_monolith(
            bm_obs, bm_obs_edge, bm_rift, bm_rust_dk,
            tx, ty, z0, mh, yaw, lean_x, lean_y, seed=730 + idx,
        )

    objs.append(bm_to_obj("Landmarks_QShipGunmetal", bm_gm, mats["gunmetal"]))
    objs.append(bm_to_obj("Landmarks_QShipSteelRibs", bm_gml, mats["gunmetal_light"]))
    objs.append(bm_to_obj("Landmarks_QShipBurnt", bm_gmb, mats["gunmetal_burnt"]))
    objs.append(bm_to_obj("Landmarks_QShipEmber", bm_ember, mats["ember_glow"]))
    objs.append(bm_to_obj("Landmarks_CraterDust", bm_dust, mats["rust_dust"]))
    objs.append(bm_to_obj("Landmarks_MonolithObsidian", bm_obs, mats["obsidian"]))
    objs.append(bm_to_obj("Landmarks_MonolithEdge", bm_obs_edge, mats["obsidian_edge"]))
    objs.append(bm_to_obj("Landmarks_MonolithRift", bm_rift, mats["crimson_rift"]))
    objs.append(bm_to_obj("Landmarks_MonolithBaseRock", bm_rust_dk, mats["rust_rock_dark"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. 28 Rim-Clustered Hindering Cover Tiles (z <= 0.34m, Center r >= 0.28m Clear!)
#    Chunky, Unmistakable Tabletop Cover matching Concept Art!
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    objs = []
    z0 = elev_z(0)
    z_max_cap = z0 + 0.328  # Strict headroom under 0.340m!

    bm_rust = bmesh.new()
    bm_rust_dk = bmesh.new()
    bm_stone = bmesh.new()
    bm_stone_lt = bmesh.new()
    bm_gm = bmesh.new()
    bm_gml = bmesh.new()

    column_drum_tiles = {
        (10, 9), (13, 6), (10, 4), (13, 11), (10, 11), (13, 4),
        (8, 5), (15, 10), (8, 10), (15, 5),
    }
    hull_debris_tiles = {
        (4, 7), (19, 8), (4, 8), (19, 7), (3, 7), (20, 8),
        (4, 3), (19, 12), (7, 8), (16, 7),
    }

    for idx, (gx, gy) in enumerate(HINDERING_TILES):
        tx, ty = tile_xy(gx, gy, W, H)
        rng = random.Random(900 + idx * 17)
        side_x = -1.0 if ((gx + gy) % 2 == 0) else 1.0
        side_y = -1.0 if ((idx % 3) == 0) else 1.0

        if (gx, gy) in column_drum_tiles:
            # Archetype B: Chunky Toppled Ancient Fluted Temple Column Drum tucked along tile edge
            # Center at edge_off=0.392, r=0.088 -> inner reach=0.304m >= 0.28m, outer=0.480 <= 0.485!
            horiz = (idx % 2 == 0)
            drum_r = 0.086
            drum_len = 0.44
            if horiz:
                cx_d, cy_d = tx + side_x * 0.04, ty + side_y * 0.388
                rm_d = rot_deg(0, 90, 0)
            else:
                cx_d, cy_d = tx + side_x * 0.388, ty + side_y * 0.04
                rm_d = rot_deg(90, 0, 0)
            bm_append_fluted_column(bm_stone, (cx_d, cy_d, z0 + drum_r), drum_r, drum_r * 0.96, drum_len, rm_d, flutes=6, flute_depth=0.14)
            bm_append_cyl(bm_stone_lt, (cx_d, cy_d, z0 + drum_r), drum_r + 0.008, drum_r + 0.008, 0.056, rm_d, segs=8)

            # Companion broken square stone capital block & orange rock in opposite corners
            bx_c, by_c = tx - side_x * 0.355, ty - side_y * 0.355
            bm_append_box(
                bm_stone_lt, (bx_c, by_c, z0 + 0.115),
                (0.17, 0.15, 0.23), rot_deg(0, 0, rng.uniform(-14, 14)),
            )
            bm_append_faceted_rock(
                bm_rust, (tx + side_x * 0.358, ty - side_y * 0.356, z0 + 0.105),
                (0.088, 0.084, 0.165), seed=910 + idx, z_floor=z0, z_cap=z_max_cap, sub=1,
            )

        elif (gx, gy) in hull_debris_tiles:
            # Archetype C: Bold Twisted Dark-Gunmetal Alien Hull Debris Plate + Jagged Rust Boulders
            px_h, py_h = tx + side_x * 0.356, ty + side_y * 0.356
            yaw_h = math.degrees(math.atan2(-side_y, -side_x)) + 45.0
            rm_h = rot_deg(0, 0, yaw_h) @ rot_deg(22.0, -8.0, 0.0)
            bm_append_box(bm_gm, (px_h, py_h, z0 + 0.145), (0.20, 0.050, 0.28), rm_h)
            bm_append_box(bm_gml, (px_h, py_h, z0 + 0.155), (0.052, 0.070, 0.27), rm_h)

            # Chunky companion volcanic boulders in adjacent rim corners
            bm_append_faceted_rock(
                bm_rust, (tx - side_x * 0.352, ty + side_y * 0.352, z0 + 0.145),
                (0.098, 0.094, 0.225), seed=950 + idx, z_floor=z0, z_cap=z_max_cap, sub=1,
            )
            bm_append_faceted_rock(
                bm_rust_dk, (tx + side_x * 0.358, ty - side_y * 0.356, z0 + 0.095),
                (0.084, 0.080, 0.145), seed=980 + idx, z_floor=z0, z_cap=z_max_cap, sub=1,
            )

        else:
            # Archetype A: Chunky Jagged Rust-Orange Alien Volcanic Boulder Cluster + Ruin Stone Slab
            corners = [
                (side_x * 0.352, side_y * 0.352, (0.098, 0.094, 0.255), bm_rust),
                (-side_x * 0.355, side_y * 0.355, (0.092, 0.088, 0.195), bm_rust_dk),
                (side_x * 0.356, -side_y * 0.356, (0.086, 0.082, 0.160), bm_stone),
            ]
            for ci, (ox, oy, rads, t_bm) in enumerate(corners):
                bm_append_faceted_rock(
                    t_bm, (tx + ox, ty + oy, z0 + rads[2] * 0.56),
                    rads, seed=1010 + idx * 5 + ci,
                    rot_mat3=rot_deg(rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(0, 90)),
                    z_floor=z0, z_cap=z_max_cap, sub=1,
                )

    objs.append(bm_to_obj("Cover_RustBoulder", bm_rust, mats["rust_rock"]))
    objs.append(bm_to_obj("Cover_RustDark", bm_rust_dk, mats["rust_rock_dark"]))
    objs.append(bm_to_obj("Cover_RuinStone", bm_stone, mats["ruin_stone"]))
    objs.append(bm_to_obj("Cover_RuinLight", bm_stone_lt, mats["ruin_stone_light"]))
    objs.append(bm_to_obj("Cover_HullGunmetal", bm_gm, mats["gunmetal"]))
    objs.append(bm_to_obj("Cover_HullSteel", bm_gml, mats["gunmetal_light"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# Strict Automated Tactical Grid & Contract QA Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    bpy.context.view_layer.update()
    z_gnd = elev_z(0)
    z_elv = elev_z(1)

    south_center_max_z = -99.0
    rim_intrusion = False
    block_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0
    hind_max_off = 0.0
    citadel_col_min_r = 99.0

    block_centers = [tile_xy(gx, gy, W, H) for gx, gy in BLOCKING_TILES]
    hind_centers = [tile_xy(gx, gy, W, H) for gx, gy in HINDERING_TILES]
    cit_centers = [tile_xy(gx, gy, W, H) for gx, gy in CITADEL_TILES]

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        is_outer = o.name.startswith(("Frame_", "Rim_", "Aqueduct_", "Stand_"))
        is_block = o.name.startswith("Landmarks_")
        is_hind = o.name.startswith("Cover_")
        is_ruin = o.name.startswith("Ruins_")

        for v in o.data.vertices:
            wp = mw @ v.co
            if is_outer:
                if abs(wp.x) < W * 0.5 - 0.005 and abs(wp.y) < H * 0.5 - 0.005 and wp.z > SLAB_BOT_Z + 0.09:
                    rim_intrusion = True
                if wp.y < -H * 0.5 - 0.04 and abs(wp.x) <= 7.35:
                    south_center_max_z = max(south_center_max_z, wp.z)
            if is_block:
                best_off = min(max(abs(wp.x - tx), abs(wp.y - ty)) for tx, ty in block_centers)
                block_max_off = max(block_max_off, best_off)
            if is_hind:
                hind_max_z = max(hind_max_z, wp.z)
                best_r = 99.0
                best_off = 99.0
                for tx, ty in hind_centers:
                    r = math.hypot(wp.x - tx, wp.y - ty)
                    off = max(abs(wp.x - tx), abs(wp.y - ty))
                    if r < best_r:
                        best_r = r
                        best_off = off
                hind_min_r = min(hind_min_r, best_r)
                hind_max_off = max(hind_max_off, best_off)
            if is_ruin and wp.z > z_elv + 0.02:
                for tx, ty in cit_centers:
                    if abs(wp.x - tx) < 0.52 and abs(wp.y - ty) < 0.52:
                        citadel_col_min_r = min(citadel_col_min_r, math.hypot(wp.x - tx, wp.y - ty))

    print(f"[QA CHECK] South center rim (|bx|<=7.35) max Z = {south_center_max_z:.3f} (contract <= 0.140)")
    print(f"[QA CHECK] Outer rim/aqueduct/stand intrudes into 24x16 playable board? {rim_intrusion} (contract False)")
    print(f"[QA CHECK] Blocking landmarks max tile half-extent = {block_max_off:.3f} (contract <= 0.490)")
    print(f"[QA CHECK] Hindering cover max height above floor = {hind_max_z - z_gnd:.3f} (contract <= 0.340)")
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.280), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Citadel corner column stubs min center radius = {citadel_col_min_r:.3f} (contract >= 0.440)")

    assert south_center_max_z <= 0.140, f"South center rim too tall: {south_center_max_z:.3f}"
    assert not rim_intrusion, "Outer rim/aqueduct/stand intrudes into playable 24x16 board!"
    assert block_max_off <= 0.490, f"Blocking landmark spills outside tile: {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall: {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center: {hind_min_r:.3f}"
    assert hind_max_off <= 0.490, f"Hindering cover spills outside tile: {hind_max_off:.3f}"
    assert citadel_col_min_r >= 0.440, f"Citadel corner column encroaches on walkable center: {citadel_col_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + GLB Draco Optimization + 4-Panel Studio Audit
# ---------------------------------------------------------------------------

def build_titan_diorama():
    clear_scene()
    mats = build_materials()

    sections = {
        "board": build_titan_board(mats),
        "rim_plinth": build_plinth_and_canyon_rim(mats),
        "aqueducts": build_ruined_aqueducts(mats),
        "corner_stands": build_corner_floating_shards(mats),
        "elev_ruins": build_elevated_ruin_architecture(mats),
        "landmarks": build_blocking_landmarks(mats),
        "hindering": build_hindering_cover(mats),
    }

    objs = []
    tot_raw = 0
    for sname, sobjs in sections.items():
        nv = sum(len(o.data.vertices) for o in sobjs if o and o.type == 'MESH')
        tot_raw += nv
        print(f"  [BUDGET] {sname:15s}: {nv:6d} raw verts ({len(sobjs):3d} objs)")
        objs.extend(sobjs)
    print(f"  [BUDGET] TOTAL RAW      : {tot_raw:6d} raw verts ({len(objs):3d} objs)")

    verify_tactical_grid(objs)

    mt_counts = {}
    for o in objs:
        if o and o.type == 'MESH' and o.data.materials:
            for m in o.data.materials:
                mt = int(m.get("mobile_mat_type", 0))
                mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[QA MAT_TYPES] {sorted(mt_counts.items())}")

    models_dir = os.path.join(PROJECT_DIR, "public", "models")
    mobile_dir = os.path.join(SCRIPT_DIR, "mobile_meshes")
    audit_png = os.path.join(PROJECT_DIR, "qa-artifacts", "diorama_audit", "titan_audit.png")

    export_diorama_dual(
        "diorama_titan",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Rim_",
            "Aqueduct_",
            "Stand_",
            "Stairs_",
            "Ruins_",
            "Landmarks_",
            "Cover_",
        ),
        mobile_max_verts=28000,
    )

    glb_path = os.path.join(models_dir, "diorama_titan.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT DIORAMA] diorama_titan.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB ({b0 / max(1, b1):.1f}x)"
    )

    sample_markers = [
        (11, 15, 0, "#3b82f6"),  # Hero South Spawn on central promenade
        (11, 7, 1, "#f59e0b"),   # Grand Central Shattered Citadel Plateau
        (5, 4, 1, "#22c55e"),    # NW Quadrant Bunker Plateau
        (22, 7, 1, "#ef4444"),   # East Flank Canyon Cliff Overlook
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_titan_diorama()
