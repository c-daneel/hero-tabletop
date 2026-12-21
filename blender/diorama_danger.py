"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
X-MANSION DANGER GROUNDS (22x14) — High-Resolution PBR Textured Edition

Museum-grade X-Men Danger Room holographic combat simulator diorama built
strictly to the diorama_core.py 22x14 tactical square grid contract
(TILE_SIZE=1.0, ELEV_H=0.45) and sculpted closely to the approved concept art:

  - Packed PBR brushed titanium-steel Danger Room floor (`danger_board_albedo/
    normal/rough/emissive`, mobile_mat_type=5) with recessed glowing sky-cyan
    holo-emitter grates, crimson target rings, and yellow-black diagonal hazard
    stripes around the central combat dais, Sentinel pits, and spawn lanes!
  - Cutaway Brushed-Steel Danger Room Chamber Walls (`danger_wall_albedo/
    normal/rough`, triplanar box UVs, mobile_mat_type=7) framing North, West,
    and East edges strictly outside playable |bx| > 11.04 / by > 7.04, stepping
    cleanly down toward the low unobstructed South front plinth edge (z <= 0.08m),
    complete with chamfered buttress piers, industrial bronze/steel conduits,
    and angled perimeter spotlight fixtures along the top cornice!
  - Iconic Curved Glowing Cyan-Glass Professor X Control-Room Observation
    Gallery centered on the North outer wall (bx in [-2.65..+2.65], by >= 7.06,
    soaring to z ~ 2.12m) with dramatic curved cantilevered belly overhang,
    sweeping translucent cyan glass panels & mullions, open-top cutaway interior
    curved tactical desk, Professor X hover-chair podium, and 3 glowing cyan
    holographic tactical monitors clearly visible inside!
  - 4 Iconic Circular "X" Armored Blast Doors recessed along the North (2),
    West (1), and East (1) cutaway walls with beveled armored frames, overhead
    cyan status hoods, oversized proud circular embossed "X" medallions, panel
    ribs, and security keypads!
  - Central 2x2 Armored Elevated Combat Dais ((10..11, 6..7)) with chamfered
    steel skirts, glowing cyan corner beacons & 4 steel staircases; Twin 6-Tile
    OPEN-FRAME Yellow-Railed Wing Catwalk Bridges ((4,4..9) & (17,4..9)) over
    the continuous tiled steel floor with H-beam support columns, truss ribs,
    bold safety-yellow railings, and yellow-railed staircases at both ends; and
    4 OPEN-FRAME Corner Steel Sniper Watch-Towers ((1,3..4),(1,9..10),(20,3..4),
    (20,9..10)) on scaffolding columns with X-bracing, railings, inward access
    stairs, and tall corner radar/antenna masts!
  - 4 Giant Emerging Royal-Purple & Magenta Sentinel Mecha Busts ((8,6),(13,7),
    (2,6),(19,7)) towering up to z ~ 1.22m out of hydraulic-piston recessed
    floor pits with broad armored shoulders, glowing amber-crimson inverted
    chest core triangles, domed helmets with sweeping magenta brow crests, and
    blazing optic visors!
  - 10 Sleek Crimson-Glowing Danger Room Laser-Turret Emitter Towers
    ((7,3),(14,3),(7,10),(14,10),(8,7),(13,6),(10,3),(11,10),(5,2),(16,11))
    with bolted octagonal plinths, blazing crimson plasma columns, and 4
    armored cooling fins!
  - 24 Rim-Clustered Hindering Cover Tiles (height <= 0.34m, tile center clear
    r >= 0.28m): 8 glowing translucent crimson holographic energy barricades,
    8 bold yellow-and-black hazard-striped steel pop-up cover shields,
    4 mechanical circular saw-trap floor housings with gleaming serrated blades,
    and 4 bolted gunmetal training crate clusters!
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
    apply_board_planar_uv,
    apply_box_uv,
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
# Exact 22x14 Tactical Grid Contract (matches src/game/map.ts `danger_room`)
# ---------------------------------------------------------------------------
W = 22
H = 14
TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

CENTER_PLAT_TILES = [(10, 6), (11, 6), (10, 7), (11, 7)]
WEST_CATWALK_TILES = [(4, 4), (4, 5), (4, 6), (4, 7), (4, 8), (4, 9)]
EAST_CATWALK_TILES = [(17, 4), (17, 5), (17, 6), (17, 7), (17, 8), (17, 9)]
NW_TOWER_TILES = [(1, 3), (1, 4)]
SW_TOWER_TILES = [(1, 9), (1, 10)]
NE_TOWER_TILES = [(20, 3), (20, 4)]
SE_TOWER_TILES = [(20, 9), (20, 10)]

OPEN_FRAME_ELEV_TILES = set(
    WEST_CATWALK_TILES
    + EAST_CATWALK_TILES
    + NW_TOWER_TILES
    + SW_TOWER_TILES
    + NE_TOWER_TILES
    + SE_TOWER_TILES
)
ELEV_TILES = set(CENTER_PLAT_TILES) | OPEN_FRAME_ELEV_TILES

SENTINEL_TILES = [(8, 6), (13, 7), (2, 6), (19, 7)]
LASER_TILES = [
    (7, 3), (14, 3), (7, 10), (14, 10),
    (8, 7), (13, 6),
    (10, 3), (11, 10),
    (5, 2), (16, 11),
]
BLOCKING_TILES = set(SENTINEL_TILES + LASER_TILES)

# 24 Hindering Cover Tiles split across 4 authentic Danger Room archetypes
HOLO_COVER_TILES = [
    (3, 5), (3, 8), (18, 5), (18, 8),
    (6, 5), (6, 8), (15, 5), (15, 8),
]
SHIELD_COVER_TILES = [
    (9, 4), (10, 4), (12, 4),
    (9, 9), (11, 9), (12, 9),
    (7, 6), (14, 7),
]
SAW_COVER_TILES = [(9, 2), (12, 11), (6, 2), (15, 11)]
CRATE_COVER_TILES = [(2, 11), (19, 2), (5, 11), (16, 2)]

HINDERING_TILES = (
    HOLO_COVER_TILES + SHIELD_COVER_TILES + SAW_COVER_TILES + CRATE_COVER_TILES
)

assert len(ELEV_TILES) == 24
assert len(BLOCKING_TILES) == 14
assert len(HINDERING_TILES) == 24 and len(set(HINDERING_TILES)) == 24
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural & Hard-Surface BMesh Primitives
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append a closed box (optionally 1-seg chamfered) into bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect="EDGES", clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0), bevel=0.0):
    """Extrude a CCW 2D polygon [(x,y), ...] from z_bot..z_top as a closed solid."""
    tmp = bmesh.new()
    bv = [tmp.verts.new(Vector((px, py, z_bot))) for px, py in pts_2d]
    tv = [tmp.verts.new(Vector((px, py, z_top))) for px, py in pts_2d]
    n = len(pts_2d)
    tmp.faces.new(list(reversed(bv)))
    tmp.faces.new(tv)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bv[i], bv[ni], tv[ni], tv[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect="EDGES", clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tapered_prism(bm, pts_bot, pts_top, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Loft a closed tapered prism between matching CCW 2D polygons."""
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


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10, cap_ends=True):
    """Append a closed cylinder/frustum into bm."""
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


def bm_append_ring(bm, center, r_in, r_out, depth, rot_mat3=None, segs=16):
    """Append a closed hollow ring tube centered at local origin along Z (-depth/2..+depth/2)."""
    tmp = bmesh.new()
    hz = depth * 0.5
    rings = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        ca, sa = math.cos(ang), math.sin(ang)
        loop = [
            tmp.verts.new(Vector((r_in * ca, r_in * sa, -hz))),
            tmp.verts.new(Vector((r_out * ca, r_out * sa, -hz))),
            tmp.verts.new(Vector((r_out * ca, r_out * sa, +hz))),
            tmp.verts.new(Vector((r_in * ca, r_in * sa, +hz))),
        ]
        rings.append(loop)
    for s in range(segs):
        ns = (s + 1) % segs
        l0, l1 = rings[s], rings[ns]
        for k in range(4):
            nk = (k + 1) % 4
            tmp.faces.new((l0[k], l1[k], l1[nk], l0[nk]))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_lathe(bm, profile_rz, center, rot_mat3=None, segs=12, scale_xy=(1.0, 1.0)):
    """Append a closed sculpted lathe solid from [(r, z), ...] ordered bottom->top."""
    tmp = bmesh.new()
    sx, sy = scale_xy
    rings = []
    for r, z in profile_rz:
        if r <= 1e-5:
            rings.append([tmp.verts.new(Vector((0.0, 0.0, z)))])
        else:
            loop = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                loop.append(tmp.verts.new(Vector((r * sx * math.cos(ang), r * sy * math.sin(ang), z))))
            rings.append(loop)

    if len(rings[0]) > 1:
        tmp.faces.new(list(reversed(rings[0])))
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        if len(r0) == 1 and len(r1) > 1:
            for s in range(segs):
                ns = (s + 1) % segs
                tmp.faces.new((r0[0], r1[ns], r1[s]))
        elif len(r0) > 1 and len(r1) == 1:
            for s in range(segs):
                ns = (s + 1) % segs
                tmp.faces.new((r0[s], r0[ns], r1[0]))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segs):
                ns = (s + 1) % segs
                tmp.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    if len(rings[-1]) > 1:
        tmp.faces.new(rings[-1])

    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_quad(bm, p0, p1, p2, p3):
    """Append a single crisp quad (for double-sided translucent glass/holo panels)."""
    vs = [bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
    bm.faces.new(vs)


def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    if box_uv_scale is not None:
        apply_box_uv(obj, scale=box_uv_scale)
    return obj


def chamfer_rect_pts(hx, hy, ch):
    """CCW 8-vertex chamfered rectangle centered at (0,0)."""
    return [
        (-hx + ch, -hy), (hx - ch, -hy),
        (hx, -hy + ch), (hx, hy - ch),
        (hx - ch, hy), (-hx + ch, hy),
        (-hx, hy - ch), (-hx, -hy + ch),
    ]


def x_emblem_pts(r=0.295, arm_hw=0.058):
    """Exact 12-vertex non-overlapping CCW 'X' cross polygon centered at (0,0)."""
    s2 = math.sqrt(0.5)
    c = arm_hw / s2
    a = (r - arm_hw) * s2
    b = (r + arm_hw) * s2
    return [
        (0.0, -c),
        (a, -b), (b, -a),
        (c, 0.0),
        (b, a), (a, b),
        (0.0, c),
        (-a, b), (-b, a),
        (-c, 0.0),
        (-b, -a), (-a, -b),
    ]


# ---------------------------------------------------------------------------
# Materials (Desktop PBR + Mobile WebGL2 Tags)
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Board Floor PBR Texture (Albedo + Normal + Roughness + Emissive)
    mats["board"] = make_textured_pbr_mat(
        "Danger_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "danger_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "danger_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "danger_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "danger_board_emissive.jpg"),
        metallic=0.24,
        roughness=0.48,
        normal_strength=0.95,
        emission_strength=0.78,
        mobile_mat_type=5,
        mobile_hex="#7b8594",
    )

    # 2. Cutaway Danger Room Bulkhead Steel Wall PBR Texture (box UVs)
    mats["steel_wall"] = make_textured_pbr_mat(
        "Danger_WallPBR",
        albedo_path=os.path.join(TEX_DIR, "danger_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "danger_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "danger_wall_rough.jpg"),
        metallic=0.38,
        roughness=0.46,
        normal_strength=1.0,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#5e6877",
    )

    # Museum-grade dark charcoal plinth & mortar backing
    mats["plinth"] = make_diorama_mat("Danger_Plinth", "#161a20", roughness=0.78, metallic=0.08, mobile_mat_type=0)
    mats["mortar"] = make_diorama_mat("Danger_Mortar", "#1d222b", roughness=0.86, metallic=0.10, mobile_mat_type=0)

    # Brushed steel & industrial hardware trims
    mats["steel_light"] = make_diorama_mat("Danger_SteelLight", "#a7b1bf", roughness=0.34, metallic=0.56, mobile_mat_type=1)
    mats["steel_mid"] = make_diorama_mat("Danger_SteelMid", "#7a8595", roughness=0.44, metallic=0.40, mobile_mat_type=1)
    mats["dark_steel"] = make_diorama_mat("Danger_DarkSteel", "#323a46", roughness=0.56, metallic=0.36, mobile_mat_type=1)
    mats["conduit_bronze"] = make_diorama_mat("Danger_ConduitBronze", "#966644", roughness=0.42, metallic=0.58, mobile_mat_type=1)

    # Safety-yellow catwalk railings, hazard stripes & dark hazard black
    mats["haz_yellow"] = make_diorama_mat("Danger_HazYellow", "#f0b90b", roughness=0.46, metallic=0.06, mobile_mat_type=0)
    mats["haz_black"] = make_diorama_mat("Danger_HazBlack", "#191e26", roughness=0.82, metallic=0.04, mobile_mat_type=0)

    # Vivid Classic X-Men Sentinel Royal-Purple & Magenta-Rose Armor (pops crisply against steel!)
    mats["sent_purple"] = make_diorama_mat("Danger_SentPurple", "#7d46c4", roughness=0.34, metallic=0.42, mobile_mat_type=1)
    mats["sent_magenta"] = make_diorama_mat("Danger_SentMagenta", "#d24494", roughness=0.36, metallic=0.34, mobile_mat_type=1)
    mats["sent_face"] = make_diorama_mat("Danger_SentFace", "#4e2d6b", roughness=0.44, metallic=0.32, mobile_mat_type=1)

    # Vivid emissives (Laser crimson, Sentinel amber-orange optics, Control-room cyan, Spotlights white)
    mats["glow_crimson"] = make_diorama_mat(
        "Danger_GlowCrimson", "#ff2640", roughness=0.18,
        emission_hex="#ff1e38", emission_strength=4.8, mobile_mat_type=3,
    )
    mats["glow_amber"] = make_diorama_mat(
        "Danger_GlowAmber", "#ffbe26", roughness=0.18,
        emission_hex="#ff841a", emission_strength=4.8, mobile_mat_type=3,
    )
    mats["glow_cyan"] = make_diorama_mat(
        "Danger_GlowCyan", "#38bdf8", roughness=0.20,
        emission_hex="#38bdf8", emission_strength=3.8, mobile_mat_type=3,
    )
    mats["glow_white"] = make_diorama_mat(
        "Danger_GlowWhite", "#f0f9ff", roughness=0.18,
        emission_hex="#e0f4ff", emission_strength=5.2, mobile_mat_type=3,
    )
    mats["glow_green"] = make_diorama_mat(
        "Danger_GlowGreen", "#22c55e", roughness=0.22,
        emission_hex="#22c55e", emission_strength=3.2, mobile_mat_type=3,
    )

    # Translucent double-sided Observation Cyan Glass (clear enough to see interior screens!)
    mats["obs_glass"] = make_diorama_mat(
        "Danger_ObsGlassCyan", "#22d3ee", roughness=0.12, metallic=0.0,
        emission_hex="#0ea5e9", emission_strength=0.38, alpha=0.28, mobile_mat_type=4,
    )
    mats["obs_glass"].use_backface_culling = False

    # Translucent double-sided Crimson Holographic Barricade Force-Field
    # Balanced emission (0.62) + alpha (0.38) keeps the pane richly translucent ruby-red
    # while the 3 horizontal emitter scanlines blaze brightly at emission=4.8!
    mats["holo_red"] = make_diorama_mat(
        "Danger_HoloRed", "#e11d38", roughness=0.14, metallic=0.0,
        emission_hex="#ff1a36", emission_strength=0.62, alpha=0.38, mobile_mat_type=4,
    )
    mats["holo_red"].use_backface_culling = False

    return mats


# ---------------------------------------------------------------------------
# 1. Carved PBR Brushed-Titanium Board Floor & Elevated Decks (22x14)
#    Open-Frame Catwalk & Watch-Tower Decks over Continuous Steel Floor!
# ---------------------------------------------------------------------------

def build_danger_board_floor(mats):
    rng = random.Random(2214)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            is_center = (gx, gy) in CENTER_PLAT_TILES
            is_open_elev = (gx, gy) in OPEN_FRAME_ELEV_TILES
            is_pit = (gx, gy) in SENTINEL_TILES

            if is_center:
                # Central 2x2 Armored Combat Dais sits on a solid beveled pedestal!
                base_hex = "#8792a1"
                delta = rng.uniform(-0.012, 0.016)
                zt = elev_z(1)
                zb = -0.02
            elif is_open_elev:
                # Twin 6-Tile Catwalks & 4 Corner Watch-Towers: sleek elevated steel bridge slab
                # (z_bot = 0.358 .. z_top = 0.442) resting on open steel H-beam legs over the tiled floor!
                base_hex = "#7f8a99"
                delta = rng.uniform(-0.014, 0.014)
                zt = elev_z(1)
                zb = elev_z(1) - 0.084
            else:
                base_hex = "#363c46" if is_pit else "#788290"
                checker = 0.018 if ((gx + gy) % 2 == 0) else -0.016
                delta = checker + rng.uniform(-0.018, 0.018)
                zt = elev_z(0)
                zb = -0.055

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": hex_vary(base_hex, delta=delta),
                "side_srgb": hex_vary("#4c5563", delta=delta * 0.4),
                "bevel_xy": 0.026 if not is_elev else 0.018,
                "bevel_z": 0.016,
                "shrink": 0.008,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_DangerGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["steel_wall"],
        wall_uv_scale=1.5,
    )
    objs.append(floor_obj)

    # Continuous brushed-steel tiled ground floor patches UNDER the open-frame catwalks & watch-towers!
    # Exact board planar UVs so the floor seams flow seamlessly right beneath every bridge & tower!
    bm_under = bmesh.new()
    for (gx, gy) in sorted(OPEN_FRAME_ELEV_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(bm_under, (bx, by, -0.032), (0.992, 0.992, 0.048))
    under_obj = bm_to_obj(bm_under, "Floor_UnderBridgeDeck", mats["board"])
    apply_board_planar_uv(under_obj, W, H)
    objs.append(under_obj)

    # Dark steel soffit underside caps beneath the open-frame elevated decks (closed manifold underside!)
    bm_sof = bmesh.new()
    for cx in (-6.5, +6.5):
        bm_append_box(bm_sof, (cx, 0.0, elev_z(1) - 0.084), (0.97, 5.96, 0.018))
    for tx, ty in ((-9.5, +3.0), (-9.5, -3.0), (+9.5, +3.0), (+9.5, -3.0)):
        bm_append_box(bm_sof, (tx, ty, elev_z(1) - 0.084), (0.97, 1.96, 0.018))
    objs.append(bm_to_obj(bm_sof, "Floor_BridgeSoffits", mats["dark_steel"]))

    # Sealed dark steel mortar plate underneath panel seam grooves
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.056), (W + 0.06, H + 0.06, 0.048))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Museum Plinth Base + Cutaway Brushed-Steel Chamber Walls + Conduits/Spots
# ---------------------------------------------------------------------------

def build_chamber_walls_and_plinth(mats):
    """
    Cutaway Brushed-Steel Danger Room Chamber enclosing North (by > 7.06),
    West (bx < -11.06), and East (bx > +11.06), stepping cleanly down toward
    the low unobstructed South front plinth rim (z <= 0.065m)!
    """
    objs = []
    hw = W * 0.5   # 11.0
    hh = H * 0.5   #  7.0

    # North wall inner face at by = +7.48 gives generous 0.48m depth for the dramatic
    # curved Control-Room Observation Gallery bow overhang while staying 100% > 7.04!
    ox = hw + 0.78      # 11.78
    oy_n = hh + 0.90    # +7.90
    oy_s = hh + 0.34    # -7.34

    # --- A. Sleek Dark-Charcoal Museum Plinth Base ---
    bm_plinth = bmesh.new()
    bm_append_box(
        bm_plinth,
        (0.0, (oy_n - oy_s) * 0.5, (SLAB_BOT_Z - 0.06) * 0.5),
        (ox * 2.0, oy_n + oy_s, -0.06 - SLAB_BOT_Z),
        bevel=0.016,
    )
    # Rear North plinth bump supporting Professor X Control Room (bx in [-2.85..+2.85], by in [7.90..8.82])
    bm_append_box(
        bm_plinth,
        (0.0, 8.36, (SLAB_BOT_Z - 0.06) * 0.5),
        (5.74, 0.94, -0.06 - SLAB_BOT_Z),
        bevel=0.014,
    )
    objs.append(bm_to_obj(bm_plinth, "Frame_MuseumPlinth", mats["plinth"]))

    bm_wall = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_bronze = bmesh.new()
    bm_white = bmesh.new()

    # Brushed-steel perimeter floor apron decks strictly outside |bx| > 11.02 / |by| > 7.02
    bm_append_box(bm_wall, (0.0, -(hh + 0.175), -0.025), (ox * 2.0 - 0.02, 0.33, 0.088), bevel=0.010)
    bm_append_box(bm_wall, (0.0, +(hh + 0.455), -0.025), (ox * 2.0 - 0.02, 0.89, 0.088), bevel=0.010)
    bm_append_box(bm_wall, (-(hw + 0.395), 0.0, -0.025), (0.77, H + 0.02, 0.088), bevel=0.010)
    bm_append_box(bm_wall, (+(hw + 0.395), 0.0, -0.025), (0.77, H + 0.02, 0.088), bevel=0.010)
    # South front chamfered dark-steel lip trim (z_top = +0.048 <= 0.12!)
    bm_append_box(bm_dark, (0.0, -(hh + 0.25), +0.032), (ox * 2.0 - 0.08, 0.11, 0.032))

    # --- B. Cutaway North Chamber Wall (by in [7.48 .. 7.88], height z = 0.01 .. 1.48) ---
    z_w0 = 0.01
    z_w_hi = 1.48
    h_hi = z_w_hi - z_w0
    zc_hi = (z_w0 + z_w_hi) * 0.5

    bm_append_box(bm_wall, (0.0, 7.68, zc_hi), (ox * 2.0 - 0.04, 0.40, h_hi))
    for sx in (-1.0, 1.0):
        # Flanking top cornice outside Control Room (|bx| in 2.66 .. 11.76 -> len 9.10, center 7.21)
        bm_append_box(bm_light, (sx * 7.21, 7.68, z_w_hi + 0.034), (9.10, 0.48, 0.068), bevel=0.008)
        bm_append_box(bm_dark, (sx * 7.21, 7.455, z_w_hi - 0.10), (9.00, 0.06, 0.09))
        bm_append_box(bm_dark, (sx * 7.21, 7.46, 0.10), (9.00, 0.05, 0.17))

    # --- C. Cutaway West & East Chamber Walls (matching stepped concept-art silhouette!) ---
    ew_sections = [
        (-1.80, +7.48, 1.48),
        (-5.30, -1.80, 1.02),
        (-7.18, -5.30, 0.56),
    ]
    for sx in (-1.0, 1.0):
        xw = sx * 11.56
        xw_in = sx * 11.345
        for y0, y1, zt in ew_sections:
            yc = (y0 + y1) * 0.5
            yl = y1 - y0
            zh = zt - z_w0
            zc = (z_w0 + zt) * 0.5
            bm_append_box(bm_wall, (xw, yc, zc), (0.40, yl, zh))
            bm_append_box(bm_light, (xw, yc, zt + 0.034), (0.48, yl - 0.02, 0.068), bevel=0.008)
            if zt >= 0.96:
                bm_append_box(bm_dark, (xw_in, yc, zt - 0.10), (0.06, yl - 0.08, 0.088))
            bm_append_box(bm_dark, (xw_in, yc, 0.10), (0.05, yl - 0.06, 0.17))
        bm_append_box(bm_dark, (xw, -7.22, 0.285), (0.46, 0.10, 0.57))

    # --- D. Structural Steel Buttress Piers along North, West, and East Walls ---
    north_pier_xs = [-11.38, -8.35, -3.55, +3.55, +8.35, +11.38]
    for px in north_pier_xs:
        bm_append_box(bm_wall, (px, 7.64, zc_hi + 0.02), (0.44, 0.58, h_hi + 0.04), bevel=0.012)
        bm_append_box(bm_light, (px, 7.64, z_w_hi + 0.078), (0.50, 0.62, 0.074), bevel=0.008)
        bm_append_box(bm_dark, (px, 7.345, 0.19), (0.48, 0.055, 0.36))

    ew_piers = [(+4.50, 1.48), (-1.80, 1.48), (-5.30, 1.02)]
    for sx in (-1.0, 1.0):
        for py, zt in ew_piers:
            zh = zt - z_w0 + 0.04
            bm_append_box(bm_wall, (sx * 11.52, py, z_w0 + zh * 0.5), (0.58, 0.44, zh), bevel=0.012)
            bm_append_box(bm_light, (sx * 11.52, py, zt + 0.078), (0.62, 0.50, 0.074), bevel=0.008)
            bm_append_box(bm_dark, (sx * 11.225, py, 0.19), (0.055, 0.48, 0.36))

    # --- E. Industrial Bronze/Copper Wall Conduits & Pipe Runs ---
    for sx in (-1.0, 1.0):
        for pz in (0.30, 0.42):
            bm_append_cyl(bm_bronze, (sx * 9.86, 7.43, pz), 0.030, 0.030, 2.50, rot_deg(roll=90.0), segs=8)
        bm_append_cyl(bm_bronze, (sx * 3.04, 7.43, 0.34), 0.030, 0.030, 0.58, rot_deg(roll=90.0), segs=8)
        for dx_off in (-1.24, +1.24):
            bm_append_cyl(bm_bronze, (sx * 5.95 + dx_off, 7.43, 0.68), 0.026, 0.026, 1.20, None, segs=8)
        for pz in (0.30, 0.42):
            bm_append_cyl(bm_bronze, (sx * 11.31, 5.96, pz), 0.030, 0.030, 2.48, rot_deg(pitch=90.0), segs=8)
            bm_append_cyl(bm_bronze, (sx * 11.31, -3.55, pz), 0.028, 0.028, 2.94, rot_deg(pitch=90.0), segs=8)

    # --- F. Angled Perimeter Danger-Room Studio Spotlight Fixtures under Top Cornice ---
    def add_spotlight(pos, yaw_deg):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_dark, pos, (0.075, 0.15, 0.075), rm)
        lamp_off = rm @ Vector((0.0, -0.095, -0.065))
        rm_tilt = rm @ rot_deg(pitch=38.0)
        bm_append_cyl(bm_dark, Vector(pos) + lamp_off, 0.066, 0.050, 0.15, rm_tilt, segs=8)
        lens_off = rm @ Vector((0.0, -0.150, -0.108))
        bm_append_cyl(bm_white, Vector(pos) + lens_off, 0.054, 0.054, 0.028, rm_tilt, segs=8)

    for lx in (-9.9, -7.3, -4.4, +4.4, +7.3, +9.9):
        add_spotlight((lx, 7.42, 1.33), 0.0)
    for ly in (+6.0, +2.8, -0.4):
        add_spotlight((-11.30, ly, 1.33), +90.0)
        add_spotlight((+11.30, ly, 1.33), -90.0)

    objs.append(bm_to_obj(bm_wall, "Walls_ChamberSteel", mats["steel_wall"], box_uv_scale=1.5))
    objs.append(bm_to_obj(bm_light, "Walls_SteelCoping", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "Walls_DarkStructure", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_bronze, "Walls_BronzeConduits", mats["conduit_bronze"]))
    objs.append(bm_to_obj(bm_white, "Walls_SpotlightsGlow", mats["glow_white"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Iconic Curved Glowing Cyan-Glass Professor X Control-Room Observation Gallery
# ---------------------------------------------------------------------------

def build_observation_control_room(mats):
    """
    Dramatic curved North-wall Professor X Control-Room Observation Gallery
    (bx in [-2.65..+2.65], by in [7.08..8.80], soaring to z = 2.12m!):
      - Sweeping 0.56m curved cantilevered balcony overhang projecting boldly
        proud of the North wall (by = 7.48 -> front bow at by = 7.10 > 7.04!)
      - Crystal-clear translucent cyan curved panoramic glass with mullions
      - Visible open-top cutaway control room interior: curved holographic
        console desk, glowing tactical monitors, dark server racks & command chair!
    """
    objs = []
    bm_wall = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_cyan = bmesh.new()
    bm_glass = bmesh.new()

    n_arc = 12
    half_w = 2.56
    y_back_in = 8.46
    y_back_out = 8.78

    def front_arc_pt(t, inset=0.0):
        # Bold stadium-curve sweeping forward 0.54m from North wall (7.64 -> 7.115)!
        # Strictly y >= 7.115 so even proud outer fascia trim stays >= 7.075 > 7.040!
        x = t * (half_w - inset)
        y = (7.115 + inset) + 0.525 * (abs(t) ** 2.3)
        return (x, y)

    arc_ts = [-1.0 + 2.0 * i / n_arc for i in range(n_arc + 1)]
    outer_arc = [front_arc_pt(t, inset=0.0) for t in arc_ts]
    inner_arc = [front_arc_pt(t, inset=0.16) for t in arc_ts]

    # --- A. Cantilevered Balcony Under-Brackets & Recessed Cyan Soffit Glow ---
    for bx_b in (-2.00, -1.00, 0.0, +1.00, +2.00):
        t_b = bx_b / half_w
        _, yf = front_arc_pt(t_b, inset=0.06)
        bm_append_box(
            bm_dark,
            (bx_b, (yf + 7.52) * 0.5, 0.72),
            (0.12, max(0.16, 7.52 - yf), 0.42),
            rot_deg(pitch=-28.0),
        )
    bm_append_box(bm_cyan, (0.0, 7.22, 0.90), (2.50, 0.045, 0.032))

    # --- B. Solid Curved Armored Balcony Belly Deck (z = 0.92 .. 1.18) ---
    deck_poly = list(outer_arc) + [(half_w, y_back_out), (-half_w, y_back_out)]
    bm_append_prism(bm_wall, deck_poly, 0.92, 1.18, bevel=0.015)

    # Curved brushed-steel exterior fascia ribs framing the glass bay (z = 0.96, 1.16, 1.88)
    for i in range(n_arc):
        p0 = Vector((outer_arc[i][0], outer_arc[i][1], 0.0))
        p1 = Vector((outer_arc[i + 1][0], outer_arc[i + 1][1], 0.0))
        d = p1 - p0
        seg_len = d.length + 0.016
        mid = (p0 + p1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        out_n = Vector((d.y, -d.x, 0.0)).normalized()
        for bz, bh in ((0.96, 0.044), (1.16, 0.048), (1.88, 0.056)):
            c = mid + out_n * 0.016
            bm_append_box(bm_light, (c.x, c.y, bz), (seg_len, 0.042, bh), rm)

    # --- C. Sweeping Curved Translucent Cyan Observation Glass + Vertical Mullions ---
    z_g0 = 1.19
    z_g1 = 1.85
    for i in range(n_arc):
        x0, y0 = outer_arc[i]
        x1, y1 = outer_arc[i + 1]
        v0 = Vector((x0, y0, 0.0))
        v1 = Vector((x1, y1, 0.0))
        d = v1 - v0
        in_n = Vector((-d.y, d.x, 0.0)).normalized()
        g0 = v0 + in_n * 0.045
        g1 = v1 + in_n * 0.045
        bm_append_quad(
            bm_glass,
            (g0.x, g0.y, z_g0),
            (g1.x, g1.y, z_g0),
            (g1.x, g1.y, z_g1),
            (g0.x, g0.y, z_g1),
        )
        if i in (0, 2, 4, 6, 8, 10, n_arc):
            bm_append_box(bm_dark, (x0, y0 + 0.026, (z_g0 + z_g1) * 0.5), (0.065, 0.070, z_g1 - z_g0 + 0.04))
    xe, ye = outer_arc[-1]
    bm_append_box(bm_dark, (xe, ye + 0.026, (z_g0 + z_g1) * 0.5), (0.065, 0.070, z_g1 - z_g0 + 0.04))

    # --- D. Open-Top Cutaway Control Room Side & Back Walls (z = 1.18 .. 2.06) ---
    bm_append_box(bm_wall, (0.0, 8.62, 1.62), (half_w * 2.0 + 0.08, 0.32, 0.88))
    bm_append_box(bm_light, (0.0, 8.62, 2.092), (half_w * 2.0 + 0.14, 0.38, 0.068), bevel=0.008)
    # Exterior vertical rear armor buttress ribs on back wall (crisp from TR back 3/4 view!)
    for rx in (-2.0, -0.7, +0.7, +2.0):
        bm_append_box(bm_dark, (rx, 8.80, 1.38), (0.18, 0.07, 1.24))
    for sx in (-1.0, 1.0):
        bm_append_box(bm_wall, (sx * (half_w - 0.12), 8.04, 1.62), (0.30, 0.86, 0.88))
        bm_append_box(bm_light, (sx * (half_w - 0.12), 8.04, 2.092), (0.36, 0.90, 0.068), bevel=0.008)

    # Top curved cornice lintel beam bridging over the cyan window (z = 1.85 .. 2.06)
    for i in range(n_arc):
        p0 = Vector((outer_arc[i][0], outer_arc[i][1], 0.0))
        p1 = Vector((outer_arc[i + 1][0], outer_arc[i + 1][1], 0.0))
        d = p1 - p0
        seg_len = d.length + 0.02
        mid = (p0 + p1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        in_n = Vector((-d.y, d.x, 0.0)).normalized()
        c = mid + in_n * 0.085
        bm_append_box(bm_wall, (c.x, c.y, 1.945), (seg_len, 0.22, 0.19), rm)
        bm_append_box(bm_light, (c.x, c.y, 2.068), (seg_len, 0.26, 0.056), rm)

    # --- E. Visible Rich Interior Control Deck, Curved Tactical Desk & 3 Huge Wall Monitors ---
    bm_append_box(bm_dark, (0.0, 7.90, 1.195), (4.54, 1.08, 0.026))

    # Sweeping curved tactical control desk behind the cyan glass
    for i in range(1, n_arc - 1):
        p0 = Vector((inner_arc[i][0], inner_arc[i][1], 0.0))
        p1 = Vector((inner_arc[i + 1][0], inner_arc[i + 1][1], 0.0))
        d = p1 - p0
        seg_len = d.length + 0.012
        mid = (p0 + p1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        in_n = Vector((-d.y, d.x, 0.0)).normalized()
        desk_c = mid + in_n * 0.18
        bm_append_box(bm_dark, (desk_c.x, desk_c.y, 1.33), (seg_len, 0.25, 0.26), rm)
        scr_c = mid + in_n * 0.165
        bm_append_box(bm_cyan, (scr_c.x, scr_c.y, 1.485), (seg_len * 0.84, 0.16, 0.042), rm @ rot_deg(pitch=-26.0))

    # 3 Huge Glowing Cyan Tactical Wall Monitors mounted prominently on back wall (by = 8.43)
    for mx, mw, mh in ((0.0, 1.62, 0.52), (-1.46, 0.90, 0.44), (+1.46, 0.90, 0.44)):
        bm_append_box(bm_dark, (mx, 8.435, 1.64), (mw + 0.12, 0.055, mh + 0.09))
        bm_append_box(bm_cyan, (mx, 8.398, 1.64), (mw, 0.022, mh))
        bm_append_box(bm_dark, (mx, 8.380, 1.64), (mw * 0.96, 0.014, 0.020))
        bm_append_box(bm_dark, (mx, 8.380, 1.64), (0.020, 0.014, mh * 0.94))

    # Professor X Hover-Chair Command Podium at center interior
    bm_append_cyl(bm_light, (0.0, 7.98, 1.28), 0.21, 0.18, 0.16, None, segs=8)
    bm_append_box(bm_dark, (0.0, 8.00, 1.44), (0.34, 0.24, 0.28))

    objs.append(bm_to_obj(bm_wall, "ObsRoom_ArmorHull", mats["steel_wall"], box_uv_scale=1.4))
    objs.append(bm_to_obj(bm_light, "ObsRoom_SteelTrim", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "ObsRoom_DarkFrames", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_cyan, "ObsRoom_TacticalGlow", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_glass, "ObsRoom_CyanGlass", mats["obs_glass"]))
    return objs


# ---------------------------------------------------------------------------
# 4. 4 Iconic Circular "X" Armored Blast Doors (North x2, West x1, East x1)
# ---------------------------------------------------------------------------

def build_x_blast_doors(mats):
    """
    4 iconic X-Men circular-'X' armored blast doors mounted cleanly proud of
    the North (bx=±5.95), West (by=+1.40), and East (by=+1.40) cutaway walls!
    """
    objs = []
    bm_frame = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_cyan = bmesh.new()
    bm_green = bmesh.new()
    bm_red = bmesh.new()
    bm_hy = bmesh.new()

    x_pts = x_emblem_pts(r=0.295, arm_hw=0.058)

    def add_blast_door(center_xy, face_yaw_deg):
        rm = rot_deg(yaw=face_yaw_deg)
        base_v = Vector((center_xy[0], center_xy[1], 0.0))

        def to_w(lx, ly, lz):
            return base_v + (rm @ Vector((lx, ly, lz)))

        # Outer heavy beveled armored doorway surround frame (width 1.98, height 1.24)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_frame, to_w(sx * 0.90, -0.050, 0.62), (0.22, 0.12, 1.24), rm, bevel=0.012)
        bm_append_box(bm_frame, to_w(0.0, -0.050, 1.16), (2.02, 0.13, 0.19), rm, bevel=0.012)
        bm_append_box(bm_dark, to_w(0.0, -0.105, 1.28), (0.70, 0.095, 0.090), rm)
        bm_append_box(bm_cyan, to_w(0.0, -0.160, 1.28), (0.56, 0.022, 0.048), rm)

        # Recessed dark backing + twin brushed-steel blast door leaves with recessed panel ribs
        bm_append_box(bm_dark, to_w(0.0, -0.014, 0.56), (1.64, 0.024, 1.06), rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_light, to_w(sx * 0.41, -0.040, 0.56), (0.76, 0.032, 1.02), rm, bevel=0.006)
            bm_append_box(bm_dark, to_w(sx * 0.56, -0.062, 0.85), (0.30, 0.014, 0.052), rm)
            bm_append_box(bm_dark, to_w(sx * 0.56, -0.062, 0.27), (0.30, 0.014, 0.052), rm)

        # Oversized Iconic Circular Embossed "X" Medallion centered at z = 0.57!
        rm_disc = rm @ rot_deg(pitch=90.0)
        bm_append_cyl(bm_dark, to_w(0.0, -0.066, 0.57), 0.365, 0.365, 0.024, rm_disc, segs=16)
        bm_append_ring(bm_light, to_w(0.0, -0.082, 0.57), 0.282, 0.372, 0.032, rm_disc, segs=16)
        bm_append_prism(
            bm_light, x_pts, -0.018, +0.018,
            rot_mat3=rm_disc, offset=to_w(0.0, -0.088, 0.57),
        )

        # Side security access keypad panel with glowing green/red status LEDs
        bm_append_box(bm_dark, to_w(-1.14, -0.024, 0.55), (0.15, 0.046, 0.26), rm)
        bm_append_box(bm_green, to_w(-1.14, -0.054, 0.61), (0.075, 0.016, 0.048), rm)
        bm_append_box(bm_red, to_w(-1.14, -0.054, 0.50), (0.075, 0.016, 0.048), rm)

        # Hazard-yellow threshold sill plate
        bm_append_box(bm_hy, to_w(0.0, -0.115, 0.032), (1.72, 0.11, 0.028), rm)

    add_blast_door((-5.95, 7.48), 0.0)
    add_blast_door((+5.95, 7.48), 0.0)
    add_blast_door((-11.36, +1.40), +90.0)
    add_blast_door((+11.36, +1.40), -90.0)

    objs.append(bm_to_obj(bm_frame, "Doors_SteelFrames", mats["steel_wall"], box_uv_scale=1.4))
    objs.append(bm_to_obj(bm_light, "Doors_XEmblems", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "Doors_DarkPanels", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_cyan, "Doors_StatusCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_green, "Doors_KeypadGreen", mats["glow_green"]))
    objs.append(bm_to_obj(bm_red, "Doors_KeypadRed", mats["glow_crimson"]))
    objs.append(bm_to_obj(bm_hy, "Doors_ThresholdYellow", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Central 2x2 Dais + Twin OPEN-FRAME Yellow-Railed Wing Catwalks
#    + 4 OPEN-FRAME Corner Steel Sniper Watch-Towers
# ---------------------------------------------------------------------------

def build_elevated_structures(mats):
    """
    - Central 2x2 Armored Combat Dais ((10..11, 6..7)) with chamfered corner
      armor piers, cyan corner indicators & 4 wide grated steel staircases.
    - Twin 6-Tile OPEN-FRAME Steel Truss Wing Catwalks ((4,4..9) & (17,4..9))
      supported on industrial steel H-beam legs over the tiled floor, lined
      with BOLD safety-yellow steel railings & sloped yellow-railed stairs!
    - 4 OPEN-FRAME Corner Sniper Watch-Towers ((1,3..4),(1,9..10),(20,3..4),
      (20,9..10)) on steel scaffolding legs with diagonal X-bracing, railings,
      inward access stairs, and tall corner sensor/radar antenna masts!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_deck = elev_z(1)  # +0.442

    bm_dark = bmesh.new()
    bm_light = bmesh.new()
    bm_mid = bmesh.new()
    bm_yellow = bmesh.new()
    bm_cyan = bmesh.new()
    bm_white = bmesh.new()

    # =========================================================================
    # A. CENTRAL 2x2 ARMORED COMBAT PLATFORM ((10..11, 6..7))
    # =========================================================================
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, (sx * 0.96, sy * 0.96, 0.21), (0.26, 0.26, 0.42), bevel=0.014)
            bm_append_box(bm_light, (sx * 0.98, sy * 0.98, 0.405), (0.22, 0.22, 0.038))
            bm_append_box(bm_cyan, (sx * 1.055, sy * 0.72, 0.365), (0.024, 0.24, 0.036))
            bm_append_box(bm_cyan, (sx * 0.72, sy * 1.055, 0.365), (0.24, 0.024, 0.036))

    for s in (-1.0, 1.0):
        bm_append_box(bm_mid, (0.0, s * 1.020, 0.394), (1.76, 0.048, 0.058))
        bm_append_box(bm_mid, (s * 1.020, 0.0, 0.394), (0.048, 1.76, 0.058))
        bm_append_box(bm_dark, (0.0, s * 1.035, 0.048), (1.84, 0.072, 0.095))
        bm_append_box(bm_dark, (s * 1.035, 0.0, 0.048), (0.072, 1.84, 0.095))

    objs.extend(build_sculpted_staircase(
        "Elev_CenterStairN", 0.0, +1.18, z_gnd, z_deck, "-Y",
        width=0.80, mat=mats["steel_light"], steps=5, run=0.38, side_curbs=True, curb_mat=mats["dark_steel"],
    ))
    objs.extend(build_sculpted_staircase(
        "Elev_CenterStairS", 0.0, -1.18, z_gnd, z_deck, "+Y",
        width=0.80, mat=mats["steel_light"], steps=5, run=0.38, side_curbs=True, curb_mat=mats["dark_steel"],
    ))
    objs.extend(build_sculpted_staircase(
        "Elev_CenterStairW", -1.18, 0.0, z_gnd, z_deck, "+X",
        width=0.72, mat=mats["steel_light"], steps=5, run=0.38, side_curbs=True, curb_mat=mats["dark_steel"],
    ))
    objs.extend(build_sculpted_staircase(
        "Elev_CenterStairE", +1.18, 0.0, z_gnd, z_deck, "-X",
        width=0.72, mat=mats["steel_light"], steps=5, run=0.38, side_curbs=True, curb_mat=mats["dark_steel"],
    ))

    # =========================================================================
    # B. TWIN 6-TILE OPEN-FRAME YELLOW-RAILED WING CATWALK BRIDGES
    #    ((4,4..9) & (17,4..9) -> bx = ±6.5, by in [-3.0 .. +3.0])
    # =========================================================================
    for side_label, cx in (("West", -6.5), ("East", +6.5)):
        # Open-underneath structural steel bridge support bents (5 transverse pairs of H-legs!)
        for py in (-2.88, -1.44, 0.0, +1.44, +2.88):
            # Transverse steel cross-girder under deck soffit (z = 0.315)
            bm_append_box(bm_dark, (cx, py, 0.315), (0.94, 0.072, 0.068))
            for sx in (-1.0, 1.0):
                lx = cx + sx * 0.445
                # Vertical steel H-beam support leg + bolted floor footplate
                bm_append_box(bm_dark, (lx, py, 0.178), (0.074, 0.074, 0.372))
                bm_append_box(bm_light, (lx, py, 0.012), (0.125, 0.125, 0.036))

        # Longitudinal bridge deck side I-beam girders + BOLD SAFETY-YELLOW RAILINGS!
        for sx in (-1.0, 1.0):
            gx_b = cx + sx * 0.518
            # Upper steel deck I-beam fascia hugging the open bridge slab (z = 0.345..0.432)
            bm_append_box(bm_dark, (gx_b, 0.0, 0.392), (0.048, 5.96, 0.088))
            bm_append_box(bm_light, (gx_b + sx * 0.018, 0.0, 0.422), (0.022, 5.98, 0.024))
            # Open-frame diagonal knee-braces tying legs into the bridge underside!
            for y0, y1 in ((-2.88, -1.44), (-1.44, 0.0), (0.0, +1.44), (+1.44, +2.88)):
                ym = (y0 + y1) * 0.5
                bm_append_box(bm_mid, (cx + sx * 0.445, ym - 0.36, 0.255), (0.032, 0.38, 0.034), rot_deg(pitch=+36.0))
                bm_append_box(bm_mid, (cx + sx * 0.445, ym + 0.36, 0.255), (0.032, 0.38, 0.034), rot_deg(pitch=-36.0))

            # --- ICONIC BOLD SAFETY-YELLOW CATWALK RAILINGS (r >= 0.465m from tile center!) ---
            rx = cx + sx * 0.478
            post_ys = [-2.94, -2.00, -1.00, 0.00, +1.00, +2.00, +2.94]
            for py in post_ys:
                bm_append_box(bm_yellow, (rx, py, z_deck + 0.145), (0.042, 0.042, 0.290))
            for i in range(len(post_ys) - 1):
                ym = (post_ys[i] + post_ys[i + 1]) * 0.5
                seg_l = (post_ys[i + 1] - post_ys[i]) - 0.050
                bm_append_box(bm_yellow, (rx, ym, z_deck + 0.275), (0.036, seg_l, 0.034))
                bm_append_box(bm_yellow, (rx, ym, z_deck + 0.148), (0.026, seg_l, 0.026))
                bm_append_box(bm_yellow, (rx, ym, z_deck + 0.034), (0.024, seg_l, 0.052))

        # Wide Grated Steel Staircases at BOTH North & South ends + Bold Yellow Sloped Handrails!
        objs.extend(build_sculpted_staircase(
            f"Elev_Catwalk{side_label}StairN", cx, +3.28, z_gnd, z_deck, "-Y",
            width=0.78, mat=mats["steel_light"], steps=6, run=0.58, side_curbs=True, curb_mat=mats["dark_steel"],
        ))
        objs.extend(build_sculpted_staircase(
            f"Elev_Catwalk{side_label}StairS", cx, -3.28, z_gnd, z_deck, "+Y",
            width=0.78, mat=mats["steel_light"], steps=6, run=0.58, side_curbs=True, curb_mat=mats["dark_steel"],
        ))
        for sy in (-1.0, 1.0):
            for sx in (-1.0, 1.0):
                rx = cx + sx * 0.455
                bm_append_box(bm_yellow, (rx, sy * 3.26, 0.46), (0.036, 0.74, 0.034), rot_deg(pitch=-37.0 * sy))
                bm_append_box(bm_yellow, (rx, sy * 3.26, 0.35), (0.026, 0.70, 0.024), rot_deg(pitch=-37.0 * sy))
                bm_append_box(bm_yellow, (rx, sy * 3.555, 0.135), (0.042, 0.042, 0.28))

    # =========================================================================
    # C. 4 OPEN-FRAME CORNER STEEL SNIPER WATCH-TOWERS
    #    ((1,3..4),(1,9..10),(20,3..4),(20,9..10))
    # =========================================================================
    tower_defs = [
        ("NW", 1, +3.0, -1.0, -1.0, +1.0),
        ("SW", 1, -3.0, +1.0, -1.0, -1.0),
        ("NE", 20, +3.0, -1.0, +1.0, +1.0),
        ("SE", 20, -3.0, +1.0, +1.0, -1.0),
    ]
    for tname, gx, yc, stair_sy, out_sx, out_sy in tower_defs:
        tx, _ = tile_xy(gx, 0, W, H)

        # Open-Frame Scaffolding Steel Legs (6 sturdy legs under elevated watch-tower slab!)
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 0.0, 1.0):
                ly = yc + sy * 0.945
                lx = tx + sx * 0.465
                w_leg = 0.088 if sy != 0.0 else 0.068
                bm_append_box(bm_dark, (lx, ly, 0.195), (w_leg, w_leg, 0.405))
                bm_append_box(bm_light, (lx, ly, 0.014), (w_leg + 0.045, w_leg + 0.045, 0.036))

        # Horizontal perimeter steel deck fascia + open-air diagonal scaffolding X-bracing!
        for sx in (-1.0, 1.0):
            bm_append_box(bm_mid, (tx + sx * 0.518, yc, 0.394), (0.048, 1.96, 0.088))
            bm_append_box(bm_light, (tx + sx * 0.532, yc, 0.424), (0.022, 1.98, 0.024))
            # Open-air diagonal steel X-braces between corner legs (2nd bar offset 16mm -> zero Z-fighting!)
            for by_seg in (yc - 0.47, yc + 0.47):
                bm_append_box(bm_mid, (tx + sx * 0.465, by_seg, 0.190), (0.026, 0.96, 0.030), rot_deg(pitch=+21.0))
                bm_append_box(bm_mid, (tx + sx * 0.483, by_seg, 0.190), (0.026, 0.96, 0.030), rot_deg(pitch=-21.0))
        for sy in (-1.0, 1.0):
            bm_append_box(bm_mid, (tx, yc + sy * 1.018, 0.394), (0.96, 0.048, 0.088))
            # Transverse end X-brace on the non-stair end!
            if sy != stair_sy:
                bm_append_box(bm_mid, (tx, yc + sy * 0.945, 0.190), (0.94, 0.026, 0.030), rot_deg(roll=+21.0))
                bm_append_box(bm_mid, (tx, yc + sy * 0.963, 0.190), (0.94, 0.026, 0.030), rot_deg(roll=-21.0))

        # Crisp Bright-Steel Perimeter Watch-Tower Safety Railings (r >= 0.47m from tile centers!)
        rail_h = 0.275
        for sx in (-1.0, 1.0):
            rx = tx + sx * 0.478
            for py in (yc - 0.96, yc, yc + 0.96):
                bm_append_box(bm_dark, (rx, py, z_deck + rail_h * 0.52), (0.042, 0.042, rail_h + 0.018))
            for y_seg in (yc - 0.48, yc + 0.48):
                bm_append_box(bm_light, (rx, y_seg, z_deck + rail_h), (0.034, 0.90, 0.030))
                bm_append_box(bm_mid, (rx, y_seg, z_deck + rail_h * 0.52), (0.026, 0.90, 0.024))
        ry_end = yc - stair_sy * 0.96
        bm_append_box(bm_light, (tx, ry_end, z_deck + rail_h), (0.90, 0.034, 0.030))
        bm_append_box(bm_mid, (tx, ry_end, z_deck + rail_h * 0.52), (0.90, 0.026, 0.024))

        # Steep Industrial Access Staircase on stair_sy end
        stair_dir = "-Y" if stair_sy > 0 else "+Y"
        objs.extend(build_sculpted_staircase(
            f"Elev_Tower{tname}Stair", tx, yc + stair_sy * 1.19, z_gnd, z_deck, stair_dir,
            width=0.64, mat=mats["steel_light"], steps=5, run=0.38, side_curbs=True, curb_mat=mats["dark_steel"],
        ))

        # Tall Iconic Corner Radar/Sensor Antenna Mast & Floodlight (strictly at outermost corner!)
        ax = tx + out_sx * 0.478
        ay = yc + out_sy * 0.960
        bm_append_cyl(bm_dark, (ax, ay, z_deck + 0.52), 0.034, 0.020, 0.80, None, segs=8)
        bm_append_cyl(bm_light, (ax, ay, z_deck + 1.04), 0.016, 0.008, 0.28, None, segs=6)
        in_yaw = math.degrees(math.atan2(-ay, -ax))
        rm_ant = rot_deg(yaw=in_yaw)
        bm_append_box(bm_light, (ax, ay, z_deck + 0.84), (0.024, 0.26, 0.024), rm_ant)
        dish_pos = Vector((ax, ay, z_deck + 0.68)) + (rm_ant @ Vector((0.065, 0.0, 0.0)))
        bm_append_cyl(bm_light, dish_pos, 0.095, 0.030, 0.044, rm_ant @ rot_deg(roll=90.0), segs=10)
        lamp_pos = Vector((ax, ay, z_deck + 0.46)) + (rm_ant @ Vector((0.062, 0.0, 0.0)))
        bm_append_box(bm_white, lamp_pos, (0.034, 0.110, 0.060), rm_ant)

    objs.append(bm_to_obj(bm_dark, "Elev_DarkSteelTruss", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_light, "Elev_LightSteelTrim", mats["steel_light"]))
    objs.append(bm_to_obj(bm_mid, "Elev_MidSteelBeams", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_yellow, "Elev_YellowRailings", mats["haz_yellow"]))
    objs.append(bm_to_obj(bm_cyan, "Elev_DeckBeaconsCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_white, "Elev_TowerLampsWhite", mats["glow_white"]))
    return objs


# ---------------------------------------------------------------------------
# 6. 4 Giant Emerging Purple-and-Magenta Sentinel Mecha Busts (`van` slots)
# ---------------------------------------------------------------------------

def build_sentinel_busts(mats):
    """
    4 towering heroic-scale emerging X-Men Sentinel Mecha Busts rising up to
    z ~ 1.22m out of recessed yellow-striped hydraulic floor pits at
    (8,6),(13,7),(2,6),(19,7)! Strictly contained inside <= 0.475m half-extent!
    """
    objs = []
    bm_purple = bmesh.new()
    bm_magenta = bmesh.new()
    bm_face = bmesh.new()
    bm_dark = bmesh.new()
    bm_light = bmesh.new()
    bm_glow = bmesh.new()

    sentinel_specs = [
        (8, 6, +20.0),
        (13, 7, -20.0),
        (2, 6, +26.0),
        (19, 7, -26.0),
    ]

    # Broad imposing heroic Sentinel chest hull (max shoulder span <= 0.46m!)
    torso_bot = [
        (-0.25, -0.16), (+0.25, -0.16),
        (+0.30, -0.04), (+0.27, +0.15),
        (+0.18, +0.21), (-0.18, +0.21),
        (-0.27, +0.15), (-0.30, -0.04),
    ]
    torso_top = [
        (-0.29, -0.19), (+0.29, -0.19),
        (+0.36, -0.04), (+0.31, +0.18),
        (+0.20, +0.24), (-0.20, +0.24),
        (-0.31, +0.18), (-0.36, -0.04),
    ]
    # Prominent inverted chest reactor triangle!
    tri_bezel_pts = [(-0.155, +0.118), (+0.155, +0.118), (0.0, -0.145)]
    tri_core_pts = [(-0.112, +0.088), (+0.112, +0.088), (0.0, -0.105)]

    # Heroic domed Sentinel helmet cranium rising to z = 1.175m!
    helmet_dome_prof = [
        (0.182, 0.905),
        (0.192, 0.978),
        (0.174, 1.062),
        (0.125, 1.126),
        (0.058, 1.164),
        (0.000, 1.176),
    ]
    # Massive rounded armored Sentinel shoulder pauldron domes
    pauldron_prof = [
        (0.128, 0.00),
        (0.156, 0.18),
        (0.162, 0.37),
        (0.138, 0.50),
        (0.084, 0.57),
        (0.000, 0.59),
    ]

    for gx, gy, yaw_deg in sentinel_specs:
        bx, by = tile_xy(gx, gy, W, H)
        base_v = Vector((bx, by, 0.0))
        rm = rot_deg(yaw=yaw_deg)

        def to_w(lx, ly, lz):
            return base_v + (rm @ Vector((lx, ly, lz)))

        # 1. Grid-aligned recessed hydraulic pit coaming collar (leaves yellow-black floor stripes visible!)
        for s in (-1.0, 1.0):
            bm_append_box(bm_dark, (bx, by + s * 0.370, 0.016), (0.81, 0.068, 0.056))
            bm_append_box(bm_dark, (bx + s * 0.370, by, 0.016), (0.068, 0.68, 0.056))
            bm_append_box(bm_light, (bx, by + s * 0.370, 0.048), (0.76, 0.034, 0.014))
            bm_append_box(bm_light, (bx + s * 0.370, by, 0.048), (0.034, 0.66, 0.014))

        # 4 Angled hydraulic lift pistons rising out of the pit into chassis
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                px = bx + sx * 0.285
                py = by + sy * 0.255
                tilt = rot_deg(pitch=-24.0 * sy, roll=24.0 * sx)
                bm_append_cyl(bm_dark, (px, py, 0.095), 0.036, 0.030, 0.21, tilt, segs=6)
                bm_append_cyl(bm_light, (px - sx * 0.045, py - sy * 0.040, 0.19), 0.020, 0.020, 0.16, tilt, segs=6)

        # 2. Towering Sculpted Royal-Purple Torso + Bold Magenta Collar & Glowing Chest Triangle
        bm_append_tapered_prism(bm_purple, torso_bot, torso_top, 0.02, 0.585, rot_mat3=rm, offset=base_v)
        bm_append_box(bm_purple, to_w(0.0, 0.015, 0.605), (0.56, 0.35, 0.095), rm, bevel=0.016)

        for sx in (-1.0, 1.0):
            bm_append_box(
                bm_magenta,
                to_w(sx * 0.175, -0.172, 0.520),
                (0.215, 0.068, 0.095),
                rm @ rot_deg(yaw=sx * 18.0, roll=sx * -16.0),
            )
            bm_append_box(
                bm_purple,
                to_w(sx * 0.185, -0.182, 0.315),
                (0.17, 0.060, 0.22),
                rm @ rot_deg(yaw=sx * 14.0),
            )

        rm_chest = rm @ rot_deg(pitch=96.0)
        bm_append_prism(bm_dark, tri_bezel_pts, -0.022, +0.022, rot_mat3=rm_chest, offset=to_w(0.0, -0.194, 0.370))
        bm_append_prism(bm_glow, tri_core_pts, -0.016, +0.016, rot_mat3=rm_chest, offset=to_w(0.0, -0.218, 0.370))

        # Dorsal armored power-pack & twin exhaust vents
        bm_append_box(bm_magenta, to_w(0.0, +0.225, 0.39), (0.36, 0.10, 0.36), rm, bevel=0.012)
        for sx in (-1.0, 1.0):
            bm_append_cyl(bm_dark, to_w(sx * 0.11, +0.280, 0.45), 0.050, 0.042, 0.09, rm @ rot_deg(pitch=90.0), segs=8)

        # 3. Massive Rounded Shoulder Pauldrons (strictly <= 0.465m half-extent!)
        for sx in (-1.0, 1.0):
            bm_append_lathe(
                bm_purple, pauldron_prof, to_w(sx * 0.305, 0.01, 0.04),
                rot_mat3=rm @ rot_deg(roll=sx * -8.0), segs=10, scale_xy=(0.90, 1.15),
            )
            bm_append_cyl(
                bm_magenta, to_w(sx * 0.320, 0.01, 0.38), 0.156, 0.152, 0.070,
                rm @ rot_deg(roll=sx * -8.0), segs=10,
            )
            bm_append_cyl(bm_dark, to_w(sx * 0.295, 0.01, 0.14), 0.138, 0.138, 0.062, rm, segs=8)

        # 4. Towering Iconic Domed Purple & Magenta Sentinel Helmet + Blazing Visor!
        bm_append_cyl(bm_dark, to_w(0.0, 0.01, 0.685), 0.134, 0.122, 0.145, rm, segs=10)
        bm_append_cyl(bm_magenta, to_w(0.0, 0.01, 0.658), 0.155, 0.148, 0.048, rm, segs=10)

        bm_append_lathe(
            bm_purple, helmet_dome_prof, to_w(0.0, 0.015, 0.0),
            rot_mat3=rm, segs=12, scale_xy=(0.96, 1.08),
        )
        bm_append_box(bm_purple, to_w(0.0, 0.025, 0.825), (0.330, 0.305, 0.195), rm, bevel=0.016)
        bm_append_box(bm_purple, to_w(0.0, -0.115, 0.770), (0.215, 0.125, 0.115), rm, bevel=0.012)
        bm_append_box(bm_purple, to_w(0.0, -0.130, 0.942), (0.295, 0.135, 0.070), rm, bevel=0.010)

        # Robotic faceplate + nose bridge + mouth vent slit
        bm_append_box(bm_face, to_w(0.0, -0.150, 0.855), (0.225, 0.078, 0.175), rm)
        bm_append_box(bm_purple, to_w(0.0, -0.195, 0.858), (0.044, 0.028, 0.105), rm)
        bm_append_box(bm_dark, to_w(0.0, -0.195, 0.790), (0.118, 0.024, 0.030), rm)

        # Blazing glowing golden-amber optic visor eye slits
        for sx in (-1.0, 1.0):
            bm_append_box(
                bm_glow,
                to_w(sx * 0.068, -0.198, 0.896),
                (0.078, 0.026, 0.038),
                rm @ rot_deg(yaw=sx * 10.0),
            )

        # Signature Bold Magenta Sweeping Forehead Brow Band & Towering Crown Crest (peaks at z = 1.22m!)
        bm_append_box(bm_magenta, to_w(0.0, -0.174, 0.958), (0.255, 0.062, 0.056), rm)
        bm_append_box(bm_magenta, to_w(0.0, -0.120, 1.072), (0.078, 0.165, 0.155), rm @ rot_deg(pitch=+34.0))
        bm_append_box(bm_magenta, to_w(0.0, +0.015, 1.164), (0.082, 0.205, 0.115), rm)
        bm_append_box(bm_magenta, to_w(0.0, +0.148, 1.052), (0.078, 0.165, 0.165), rm @ rot_deg(pitch=-38.0))

        # Circular magenta & silver ear-sensor discs
        for sx in (-1.0, 1.0):
            bm_append_cyl(
                bm_magenta, to_w(sx * 0.188, 0.015, 0.895), 0.078, 0.068, 0.044,
                rm @ rot_deg(roll=90.0), segs=10,
            )
            bm_append_cyl(
                bm_light, to_w(sx * 0.212, 0.015, 0.895), 0.034, 0.034, 0.018,
                rm @ rot_deg(roll=90.0), segs=8,
            )

    objs.append(bm_to_obj(bm_purple, "Sentinels_PurpleArmor", mats["sent_purple"], smooth=True))
    objs.append(bm_to_obj(bm_magenta, "Sentinels_MagentaTrim", mats["sent_magenta"], smooth=True))
    objs.append(bm_to_obj(bm_face, "Sentinels_Faceplates", mats["sent_face"]))
    objs.append(bm_to_obj(bm_dark, "Sentinels_PitAndJoints", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_light, "Sentinels_PistonsSilver", mats["steel_light"]))
    objs.append(bm_to_obj(bm_glow, "Sentinels_VisorCoreGlow", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 10 Sleek Crimson-Glowing Danger Room Laser-Turret Emitter Towers (`pillar`)
# ---------------------------------------------------------------------------

def build_laser_emitter_towers(mats):
    """
    10 sleek Danger Room crimson laser-turret emitter towers matching the
    concept art (all strictly <= 0.40m half-extent inside their blocking tiles).
    """
    objs = []
    bm_dark = bmesh.new()
    bm_light = bmesh.new()
    bm_yellow = bmesh.new()
    bm_crimson = bmesh.new()

    plinth_pts = chamfer_rect_pts(0.32, 0.32, 0.095)

    for gx, gy in LASER_TILES:
        bx, by = tile_xy(gx, gy, W, H)

        bm_append_prism(bm_dark, plinth_pts, -0.012, 0.095, offset=(bx, by, 0.0))
        for sy in (-1.0, 1.0):
            bm_append_box(bm_yellow, (bx, by + sy * 0.326, 0.042), (0.28, 0.020, 0.042))
        bm_append_cyl(bm_light, (bx, by, 0.125), 0.215, 0.185, 0.060, None, segs=8)
        bm_append_cyl(bm_crimson, (bx, by, 0.172), 0.165, 0.165, 0.032, None, segs=8)

        bm_append_cyl(bm_crimson, (bx, by, 0.515), 0.118, 0.112, 0.670, None, segs=8)

        for k in range(4):
            ang = math.radians(45.0 + k * 90.0)
            fx = bx + math.cos(ang) * 0.145
            fy = by + math.sin(ang) * 0.145
            rm_f = rot_deg(yaw=45.0 + k * 90.0)
            bm_append_box(bm_dark, (fx, fy, 0.520), (0.072, 0.046, 0.700), rm_f)
            ex = bx + math.cos(ang) * 0.184
            ey = by + math.sin(ang) * 0.184
            bm_append_box(bm_light, (ex, ey, 0.520), (0.018, 0.026, 0.640), rm_f)

        bm_append_cyl(bm_dark, (bx, by, 0.885), 0.188, 0.155, 0.075, None, segs=8)
        bm_append_cyl(bm_light, (bx, by, 0.930), 0.132, 0.100, 0.026, None, segs=8)
        bm_append_cyl(bm_crimson, (bx, by, 0.952), 0.056, 0.042, 0.028, None, segs=8)

    objs.append(bm_to_obj(bm_dark, "Lasers_DarkHousing", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_light, "Lasers_SteelTrim", mats["steel_light"]))
    objs.append(bm_to_obj(bm_yellow, "Lasers_YellowTrim", mats["haz_yellow"]))
    objs.append(bm_to_obj(bm_crimson, "Lasers_CrimsonPlasma", mats["glow_crimson"]))
    return objs


# ---------------------------------------------------------------------------
# 8. 24 Rim-Clustered Hindering Cover Tiles (Height <= 0.34m, Center r >= 0.28m)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    24 authentic Danger Room hindering cover tiles strictly rim-clustered
    (every vertex >= 0.30m from tile center, max height <= 0.335m above floor):
      1. 8 Glowing Translucent Crimson Holographic Barricade Panels between steel posts
      2. 8 Bold Angled Yellow-and-Black Hazard-Striped Steel Pop-Up Cover Shields
      3. 4 Mechanical Circular Saw-Trap Floor Housings with gleaming serrated blades
      4. 4 Bolted Gunmetal Training Equipment Crate Clusters!
    """
    objs = []
    z_gnd = elev_z(0)  # -0.008

    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_light = bmesh.new()
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()
    bm_crimson = bmesh.new()
    bm_cyan = bmesh.new()
    bm_holo = bmesh.new()

    # ---- A. 8 Glowing Translucent Crimson Holographic Barricades ----
    holo_specs = [
        (3, 5, "N"), (3, 8, "S"), (18, 5, "N"), (18, 8, "S"),
        (6, 5, "W"), (6, 8, "W"), (15, 5, "E"), (15, 8, "E"),
    ]
    for gx, gy, edge in holo_specs:
        bx, by = tile_xy(gx, gy, W, H)
        off = 0.405
        if edge == "N":
            cx, cy, yaw = bx, by + off, 0.0
        elif edge == "S":
            cx, cy, yaw = bx, by - off, 180.0
        elif edge == "W":
            cx, cy, yaw = bx - off, by, 90.0
        else:
            cx, cy, yaw = bx + off, by, -90.0

        rm = rot_deg(yaw=yaw)
        cv = Vector((cx, cy, 0.0))

        def hw(lx, ly, lz):
            return cv + (rm @ Vector((lx, ly, lz)))

        bm_append_box(bm_dark, hw(0.0, 0.0, z_gnd + 0.022), (0.76, 0.080, 0.048), rm)
        bm_append_box(bm_crimson, hw(0.0, 0.0, z_gnd + 0.052), (0.64, 0.026, 0.016), rm)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark, hw(sx * 0.36, 0.0, z_gnd + 0.160), (0.090, 0.096, 0.320), rm)
            bm_append_box(bm_light, hw(sx * 0.36, 0.0, z_gnd + 0.324), (0.098, 0.104, 0.020), rm)
            bm_append_box(bm_crimson, hw(sx * 0.308, 0.0, z_gnd + 0.185), (0.018, 0.030, 0.245), rm)

        # Translucent double-sided crimson holographic energy panel (single crisp quad!)
        p0 = hw(-0.300, 0.0, z_gnd + 0.060)
        p1 = hw(+0.300, 0.0, z_gnd + 0.060)
        p2 = hw(+0.300, 0.0, z_gnd + 0.308)
        p3 = hw(-0.300, 0.0, z_gnd + 0.308)
        bm_append_quad(bm_holo, p0, p1, p2, p3)
        for lz in (0.125, 0.215, 0.305):
            bm_append_box(bm_crimson, hw(0.0, 0.0, z_gnd + lz), (0.600, 0.014, 0.011), rm)

    # ---- B. 8 Bold Angled Yellow-and-Black Hazard-Striped Steel Pop-Up Cover Shields ----
    shield_specs = [
        (9, 4, "S"), (10, 4, "S"), (12, 4, "S"),
        (9, 9, "N"), (11, 9, "N"), (12, 9, "N"),
        (7, 6, "W"), (14, 7, "E"),
    ]
    for gx, gy, edge in shield_specs:
        bx, by = tile_xy(gx, gy, W, H)
        off = 0.405
        if edge == "S":
            cx, cy, yaw = bx, by - off, 0.0
        elif edge == "N":
            cx, cy, yaw = bx, by + off, 180.0
        elif edge == "W":
            cx, cy, yaw = bx - off, by, -90.0
        else:
            cx, cy, yaw = bx + off, by, +90.0

        rm = rot_deg(yaw=yaw)
        cv = Vector((cx, cy, 0.0))

        def sw(lx, ly, lz):
            return cv + (rm @ Vector((lx, ly, lz)))

        bm_append_box(bm_dark, sw(0.0, 0.0, z_gnd + 0.018), (0.76, 0.120, 0.042), rm)
        rm_tilt = rm @ rot_deg(pitch=-10.0)
        bm_append_box(bm_mid, sw(0.0, 0.0, z_gnd + 0.162), (0.72, 0.062, 0.300), rm_tilt)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_dark, sw(sx * 0.345, 0.0, z_gnd + 0.160), (0.054, 0.078, 0.290), rm_tilt)
            bm_append_box(bm_light, sw(sx * 0.22, +0.046, z_gnd + 0.110), (0.036, 0.056, 0.19), rm @ rot_deg(pitch=+22.0))

        # Bold taller Yellow-and-Black Hazard Stripe Top Bezel Band (12mm proud step, zero Z-fighting!)
        bm_append_box(bm_hb, sw(0.0, -0.036, z_gnd + 0.256), (0.66, 0.028, 0.080), rm_tilt)
        for k in (-2, -1, 0, 1, 2):
            bm_append_box(bm_hy, sw(k * 0.128, -0.046, z_gnd + 0.256), (0.062, 0.030, 0.056), rm_tilt)

    # ---- C. 4 Mechanical Circular Saw-Trap Floor Housings ----
    saw_specs = [(9, 2, "N"), (12, 11, "S"), (6, 2, "N"), (15, 11, "S")]
    n_teeth = 10
    saw_pts = [(-0.25, 0.0)]
    for i in range(n_teeth):
        a0 = math.pi * (1.0 - i / n_teeth)
        am = math.pi * (1.0 - (i + 0.45) / n_teeth)
        a1 = math.pi * (1.0 - (i + 1.0) / n_teeth)
        r_root = 0.195
        r_tip = 0.254
        saw_pts.append((r_root * math.cos(a0), r_root * math.sin(a0)))
        saw_pts.append((r_tip * math.cos(am), r_tip * math.sin(am)))
        if i == n_teeth - 1:
            saw_pts.append((r_root * math.cos(a1), r_root * math.sin(a1)))
    saw_pts.append((+0.25, 0.0))

    for gx, gy, edge in saw_specs:
        bx, by = tile_xy(gx, gy, W, H)
        sy = +1.0 if edge == "N" else -1.0
        cy = by + sy * 0.395
        bm_append_box(bm_dark, (bx, cy, z_gnd + 0.038), (0.72, 0.140, 0.078))
        for ds in (-1.0, 1.0):
            bm_append_box(bm_hy, (bx, cy + ds * 0.058, z_gnd + 0.080), (0.68, 0.026, 0.018))
        bm_append_prism(
            bm_light, saw_pts, -0.014, +0.014,
            rot_mat3=rot_deg(pitch=90.0), offset=(bx, cy, z_gnd + 0.072),
        )
        bm_append_cyl(bm_dark, (bx, cy, z_gnd + 0.105), 0.056, 0.056, 0.052, rot_deg(pitch=90.0), segs=8)
        for sx in (-1.0, 1.0):
            bm_append_box(bm_mid, (bx + sx * 0.295, cy, z_gnd + 0.100), (0.082, 0.100, 0.070))

    # ---- D. 4 Bolted Gunmetal Training Equipment Crate Clusters ----
    crate_specs = [
        (2, 11, -1.0, -1.0),
        (19, 2, +1.0, +1.0),
        (5, 11, +1.0, -1.0),
        (16, 2, -1.0, +1.0),
    ]
    for gx, gy, cx_s, cy_s in crate_specs:
        bx, by = tile_xy(gx, gy, W, H)
        c1x = bx + cx_s * 0.335
        c1y = by + cy_s * 0.365
        bm_append_box(bm_mid, (c1x, c1y, z_gnd + 0.150), (0.27, 0.20, 0.295), bevel=0.008)
        bm_append_box(bm_dark, (c1x, c1y, z_gnd + 0.285), (0.286, 0.216, 0.038))
        bm_append_box(bm_dark, (c1x, c1y, z_gnd + 0.026), (0.286, 0.216, 0.044))
        bm_append_box(bm_hy, (c1x, c1y, z_gnd + 0.160), (0.284, 0.058, 0.048))
        bm_append_box(bm_light, (c1x, c1y, z_gnd + 0.308), (0.22, 0.14, 0.014))
        bm_append_box(bm_cyan, (c1x - cx_s * 0.145, c1y, z_gnd + 0.212), (0.014, 0.055, 0.028))

        c2x = bx - cx_s * 0.055
        c2y = by + cy_s * 0.408
        bm_append_box(bm_dark, (c2x, c2y, z_gnd + 0.098), (0.22, 0.135, 0.195), rot_deg(yaw=cx_s * 8.0))
        bm_append_box(bm_light, (c2x, c2y, z_gnd + 0.198), (0.18, 0.100, 0.018), rot_deg(yaw=cx_s * 8.0))

    objs.append(bm_to_obj(bm_dark, "Cover_DarkSteel", mats["dark_steel"]))
    objs.append(bm_to_obj(bm_mid, "Cover_GunmetalBody", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_light, "Cover_BrushedBlades", mats["steel_light"]))
    objs.append(bm_to_obj(bm_hy, "Cover_HazardYellow", mats["haz_yellow"]))
    objs.append(bm_to_obj(bm_hb, "Cover_HazardBlack", mats["haz_black"]))
    objs.append(bm_to_obj(bm_crimson, "Cover_CrimsonEmitters", mats["glow_crimson"]))
    objs.append(bm_to_obj(bm_cyan, "Cover_CyanStatus", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_holo, "Cover_HoloBarriers", mats["holo_red"]))
    return objs


# ---------------------------------------------------------------------------
# Strict Automated Grid, Clearance & Camera-View QA Verifier
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    z_gnd = elev_z(0)
    hw, hh = W * 0.5, H * 0.5

    south_rim_max_z = -1e9
    outer_wall_min_margin = 1e9
    obs_min_y = 1e9
    door_min_margin = 1e9
    sentinel_max_off = 0.0
    laser_max_off = 0.0
    hind_max_z = -1e9
    hind_min_r = 1e9
    rail_min_r = 1e9

    elev_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in ELEV_TILES]
    sent_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in SENTINEL_TILES]
    laser_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in LASER_TILES]
    hind_centers = [tile_xy(gx, gy, W, H) for (gx, gy) in HINDERING_TILES]

    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        for p in o.data.polygons:
            pc = mw @ p.center
            if o.name.startswith(("Frame_", "Walls_")) and pc.y < -hh - 0.02 and abs(pc.x) < hw - 0.02:
                south_rim_max_z = max(south_rim_max_z, pc.z)
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith(("Frame_", "Walls_")) and wp.y < -hh - 0.02 and abs(wp.x) < hw - 0.02:
                south_rim_max_z = max(south_rim_max_z, wp.z)
            if o.name.startswith("Walls_") and wp.z > 0.04:
                margin = max(abs(wp.x) - hw, wp.y - hh, -hh - wp.y)
                outer_wall_min_margin = min(outer_wall_min_margin, margin)
            if o.name.startswith("ObsRoom_"):
                obs_min_y = min(obs_min_y, wp.y)
            if o.name.startswith("Doors_"):
                margin = max(abs(wp.x) - hw, wp.y - hh)
                door_min_margin = min(door_min_margin, margin)
            if o.name.startswith("Sentinels_"):
                best = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in sent_centers)
                sentinel_max_off = max(sentinel_max_off, best)
            if o.name.startswith("Lasers_"):
                best = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in laser_centers)
                laser_max_off = max(laser_max_off, best)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in hind_centers)
                hind_min_r = min(hind_min_r, best_r)
            if o.name == "Elev_YellowRailings" and wp.z > elev_z(1) + 0.02:
                best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in elev_centers)
                rail_min_r = min(rail_min_r, best_r)

    print(f"[QA CHECK] South Front Rim max Z = {south_rim_max_z:.3f} (contract <= 0.120)")
    print(f"[QA CHECK] Outer Cutaway Walls min clearance outside grid = {outer_wall_min_margin:.3f} (contract > 0.040)")
    print(f"[QA CHECK] Professor X Observation Gallery min by = {obs_min_y:.3f} (contract > 7.040)")
    print(f"[QA CHECK] Circular X Blast Doors min clearance outside grid = {door_min_margin:.3f} (contract > 0.040)")
    print(f"[QA CHECK] Catwalk Yellow Railings min tile-center r = {rail_min_r:.3f} (contract >= 0.440)")
    print(f"[QA CHECK] Sentinel Busts max tile half-extent = {sentinel_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Laser Emitter Towers max tile half-extent = {laser_max_off:.3f} (contract <= 0.480)")
    print(f"[QA CHECK] Hindering Cover max H = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f} (>= 0.280)")

    assert south_rim_max_z <= 0.120, f"South rim blocks view! max Z = {south_rim_max_z:.3f}"
    assert outer_wall_min_margin > 0.040, f"Walls intrude into playable board! margin = {outer_wall_min_margin:.3f}"
    assert obs_min_y > 7.040, f"Observation gallery overhangs playable board! min_y = {obs_min_y:.3f}"
    assert door_min_margin > 0.040, f"Blast doors intrude into playable board! margin = {door_min_margin:.3f}"
    assert rail_min_r >= 0.440, f"Catwalk railings encroach on tile center! min_r = {rail_min_r:.3f}"
    assert sentinel_max_off <= 0.480, f"Sentinel spills outside blocking tile! max_off = {sentinel_max_off:.3f}"
    assert laser_max_off <= 0.480, f"Laser tower spills outside blocking tile! max_off = {laser_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! H = {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_danger_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_danger_board_floor(mats))
    objs.extend(build_chamber_walls_and_plinth(mats))
    objs.extend(build_observation_control_room(mats))
    objs.extend(build_x_blast_doors(mats))
    objs.extend(build_elevated_structures(mats))
    objs.extend(build_sentinel_busts(mats))
    objs.extend(build_laser_emitter_towers(mats))
    objs.extend(build_hindering_cover(mats))

    verify_tactical_grid(objs)

    mt_counts = {}
    for o in objs:
        if o.type == "MESH" and o.data.materials:
            for m in o.data.materials:
                mt = int(m.get("mobile_mat_type", 0))
                mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[QA MAT_TYPES] {sorted(mt_counts.items())}")

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\danger_audit.png"

    export_diorama_dual(
        "diorama_danger",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Walls_",
            "ObsRoom_",
            "Doors_",
            "Elev_",
            "Sentinels_",
            "Lasers_",
            "Cover_",
        ),
        mobile_max_verts=28000,
    )

    glb_path = os.path.join(models_dir, "diorama_danger.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_danger.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB"
    )

    sample_markers = [
        (10, 13, 0, "#3b82f6"),   # Hero spawn South floor
        (11, 0, 0, "#ef4444"),    # Villain spawn North floor
        (10, 6, 1, "#38bdf8"),    # Central 2x2 Elevated Combat Platform
        (4, 6, 1, "#eab308"),     # West Open-Frame Yellow-Railed Wing Catwalk
        (20, 3, 1, "#22c55e"),    # NE Open-Frame Corner Sniper Watch-Tower
        (6, 5, 0, "#f43f5e"),     # Hindering Holo-Barrier center clearance proof
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_danger_diorama()
