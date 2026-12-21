"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
THE RAFT: SUPER-PRISON (14x10)

Museum-grade industrial cutaway super-prison diorama built strictly to the
diorama_core.py 14x10 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45):
  - Weathered brushed-steel carved industrial prison floor with riveted panel
    grooves, warm rust/patina variation, crimson cell-door floor bounce, and
    crisp diagonal hazard-yellow & charcoal perimeter security walkways.
  - Central Elevated Octagonal Armored Guard Watchtower (2x2 elev=1 at
    (6,4),(7,4),(6,5),(7,5)) with flat walkable top deck (z=0.442), armored
    octagonal bunker core, glowing observation slits, cantilevered octagonal
    steel catwalk railings, corner floodlight turret pods, and North/South
    grated steel staircases with handrails.
  - West & East Elevated Security Catwalk Overlooks (elev=1 at (1,4),(1,5)
    and (12,4),(12,5)) with steel truss understructures, safety railings,
    guard security lamps, and inward grated steel staircases with handrails.
  - Contiguous North & South Interior Cutaway Steel Bulkhead Walls
    ((4,2)-(5,2), (8,2)-(9,2), (4,7)-(5,7), (8,7)-(9,7)) forming a breached
    central prison wing with battle-scarred torn-steel doorway jambs, recessed
    X-braced armored vault doors, flanking corner blast bulkheads ((3,3),(10,6)),
    and 2 hero-scale overturned SWAT armored security riot vans ((3,5),(10,4)).
  - 10 Hindering Tactical Cover tiles ((5,4),(8,5),(5,5),(8,4),(2,2),(11,7),
    (2,7),(11,2),(6,1),(7,8)) with rim-clustered chunky angled riot-shield
    barricades and stacked hazard containment crates (z <= 0.32, center clear).
  - Heavy chamfered gunmetal armored diorama slab with alternating electric-cyan
    and alert-red perimeter LED bars, yellow/black diagonal hazard accents,
    and 8 cutaway supervillain containment cells along the West (bx < -7.02)
    and East (bx > +7.02) perimeter rims with vivid glowing translucent crimson
    laser force-field doors revealing detailed crimson-lit interiors inside!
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
    make_vcol_mat,
    render_diorama_audit_sheet,
    srgb_to_lin_rgb,
    tile_xy,
)

# ---------------------------------------------------------------------------
# Exact 14x10 Tactical Grid Contract
# ---------------------------------------------------------------------------
W = 14
H = 10

WATCHTOWER_TILES = [(6, 4), (7, 4), (6, 5), (7, 5)]
WEST_OVERLOOK_TILES = [(1, 4), (1, 5)]
EAST_OVERLOOK_TILES = [(12, 4), (12, 5)]
ELEV_TILES = set(WATCHTOWER_TILES + WEST_OVERLOOK_TILES + EAST_OVERLOOK_TILES)

NORTH_WALL_WEST = [(4, 2), (5, 2)]
NORTH_WALL_EAST = [(8, 2), (9, 2)]
SOUTH_WALL_WEST = [(4, 7), (5, 7)]
SOUTH_WALL_EAST = [(8, 7), (9, 7)]
FLANK_BULKHEADS = [(3, 3), (10, 6)]
RIOT_VAN_TILES = [(3, 5), (10, 4)]
BLOCKING_TILES = set(
    NORTH_WALL_WEST + NORTH_WALL_EAST + SOUTH_WALL_WEST + SOUTH_WALL_EAST
    + FLANK_BULKHEADS + RIOT_VAN_TILES
)

HINDERING_TILES = [
    (5, 4), (8, 5), (5, 5), (8, 4),
    (2, 2), (11, 7), (2, 7), (11, 2),
    (6, 1), (7, 8),
]

assert len(ELEV_TILES) == 8
assert len(BLOCKING_TILES) == 12
assert len(set(HINDERING_TILES)) == 10
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural BMesh Builders (Crisp, Zero Bloat, Zero Plastic)
# ---------------------------------------------------------------------------

def _lin_col(srgb):
    return (*srgb_to_lin_rgb(srgb[0], srgb[1], srgb[2]), 1.0)


def _hex_lin(h, delta=0.0, warm=0.0):
    return _lin_col(hex_vary(h, delta=delta, warm_shift=warm))


def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0, col_layer=None, top_rgba=None, side_rgba=None, bot_rgba=None):
    """Add an exact transformed box (optionally 1-segment chamfered) with vertical AO vertex colors."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(center)) @ rm
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)

    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    z_min = min(v.co.z for v in tmp.verts)
    z_max = max(v.co.z for v in tmp.verts)
    z_span = max(1e-4, z_max - z_min)

    for f in tmp.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        if col_layer is not None:
            fn = f.normal
            for l in nf.loops:
                if top_rgba is not None and fn.z > 0.65:
                    l[col_layer] = top_rgba
                elif bot_rgba is not None and side_rgba is not None:
                    t = max(0.0, min(1.0, (l.vert.co.z - z_min) / z_span))
                    l[col_layer] = (
                        bot_rgba[0] + (side_rgba[0] - bot_rgba[0]) * t,
                        bot_rgba[1] + (side_rgba[1] - bot_rgba[1]) * t,
                        bot_rgba[2] + (side_rgba[2] - bot_rgba[2]) * t,
                        1.0,
                    )
                elif side_rgba is not None:
                    l[col_layer] = side_rgba
                elif top_rgba is not None:
                    l[col_layer] = top_rgba
    tmp.free()


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0, 0, 0), bevel=0.0, col_layer=None, top_rgba=None, side_rgba=None, bot_rgba=None):
    """Extrude a 2D polygon [(x,y), ...] from z_bot..z_top with optional chamfer & vertical vcol AO."""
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
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    xf = Matrix.Translation(Vector(offset)) @ rm
    bmesh.ops.transform(tmp, matrix=xf, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)

    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    z_min = min(v.co.z for v in tmp.verts)
    z_max = max(v.co.z for v in tmp.verts)
    z_span = max(1e-4, z_max - z_min)
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        if col_layer is not None:
            fn = f.normal
            for l in nf.loops:
                if top_rgba is not None and fn.z > 0.65:
                    l[col_layer] = top_rgba
                elif bot_rgba is not None and side_rgba is not None:
                    t = max(0.0, min(1.0, (l.vert.co.z - z_min) / z_span))
                    l[col_layer] = (
                        bot_rgba[0] + (side_rgba[0] - bot_rgba[0]) * t,
                        bot_rgba[1] + (side_rgba[1] - bot_rgba[1]) * t,
                        bot_rgba[2] + (side_rgba[2] - bot_rgba[2]) * t,
                        1.0,
                    )
                elif side_rgba is not None:
                    l[col_layer] = side_rgba
                elif top_rgba is not None:
                    l[col_layer] = top_rgba
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12, col_layer=None, rgba=None):
    """Add a clean faceted cylinder/cone into an existing BMesh."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        if col_layer is not None and rgba is not None:
            for l in nf.loops:
                l[col_layer] = rgba
    tmp.free()


def bm_append_quad(bm, p0, p1, p2, p3):
    """Add a single crisp quad (used with double-sided translucent laser glass — zero stacked alpha!)."""
    vs = [bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
    bm.faces.new(vs)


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


def chamfer_rect_pts(hx, hy, ch):
    """8-vertex chamfered rectangle (octagonal corners) centered at (0,0)."""
    return [
        (-hx + ch, -hy), (hx - ch, -hy),
        (hx, -hy + ch), (hx, hy - ch),
        (hx - ch, hy), (-hx + ch, hy),
        (-hx, hy - ch), (-hx, -hy + ch),
    ]


# ---------------------------------------------------------------------------
# Materials Palette — Authentic Weathered Brushed Gunmetal + Vivid Sci-Fi Glow
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}
    # Weathered brushed industrial steel floor (calibrated diffuse value so steel panels read rich, NOT charcoal!)
    mats["floor_vcol"] = make_vcol_mat("Raft_FloorSteel", roughness=0.72, metallic=0.10, mobile_mat_type=0)
    # Heavy architectural weathered gunmetal steel (frame, walls, watchtower, containment cells)
    mats["armor_vcol"] = make_vcol_mat("Raft_ArmorSteel", roughness=0.58, metallic=0.20, mobile_mat_type=1)
    # Recessed dark steel mortar backing
    mats["mortar"] = make_diorama_mat("Raft_Mortar", "#252b33", roughness=0.88, metallic=0.08, mobile_mat_type=0)
    # Crisp architectural brushed & machined steel trims
    mats["steel_mid"] = make_diorama_mat("Raft_SteelMid", "#8b96a3", roughness=0.50, metallic=0.34, mobile_mat_type=1)
    mats["steel_light"] = make_diorama_mat("Raft_SteelLight", "#b0bac6", roughness=0.40, metallic=0.48, mobile_mat_type=1)
    mats["dark_iron"] = make_diorama_mat("Raft_DarkIron", "#343c47", roughness=0.68, metallic=0.28, mobile_mat_type=1)
    # Matte concrete / riot barricade & tactical containment crates (zero plastic shine!)
    mats["concrete"] = make_diorama_mat("Raft_Concrete", "#9198a0", roughness=0.84, metallic=0.04, mobile_mat_type=0)
    mats["crate_steel"] = make_diorama_mat("Raft_CrateSteel", "#687584", roughness=0.72, metallic=0.16, mobile_mat_type=0)
    # Overturned SWAT armored riot van materials (readable medium tactical slate + bright steel undercarriage!)
    mats["van_hull"] = make_diorama_mat("Raft_VanHull", "#6a7786", roughness=0.54, metallic=0.30, mobile_mat_type=1)
    mats["van_glass"] = make_diorama_mat("Raft_VanGlass", "#1c2734", roughness=0.34, metallic=0.18, mobile_mat_type=0)
    mats["rubber"] = make_diorama_mat("Raft_Rubber", "#22262b", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    # Hazard stripe paints (crisp matte industrial safety paint)
    mats["haz_yellow"] = make_diorama_mat("Raft_HazYellow", "#eab520", roughness=0.72, metallic=0.04, mobile_mat_type=0)
    mats["haz_black"] = make_diorama_mat("Raft_HazBlack", "#1d2229", roughness=0.84, metallic=0.04, mobile_mat_type=0)
    # Vivid emissive LEDs & lamps
    mats["glow_cyan"] = make_diorama_mat("Raft_GlowCyan", "#38bdf8", roughness=0.22, emission_hex="#38bdf8", emission_strength=3.6, mobile_mat_type=3)
    mats["glow_red"] = make_diorama_mat("Raft_GlowRed", "#ef4444", roughness=0.22, emission_hex="#ff2e2e", emission_strength=4.0, mobile_mat_type=3)
    mats["glow_blue"] = make_diorama_mat("Raft_GlowBlue", "#3b82f6", roughness=0.22, emission_hex="#3b82f6", emission_strength=4.6, mobile_mat_type=3)
    mats["glow_white"] = make_diorama_mat("Raft_GlowWhite", "#f0f9ff", roughness=0.18, emission_hex="#e0f4ff", emission_strength=5.2, mobile_mat_type=3)
    mats["glow_amber"] = make_diorama_mat("Raft_GlowAmber", "#f59e0b", roughness=0.22, emission_hex="#fbbf24", emission_strength=3.2, mobile_mat_type=3)

    # Translucent glowing crimson laser force-field doors!
    # IMPORTANT PBR PHYSICS: In glTF/EEVEE BLEND mode, emission adds directly over background without
    # multiplying by alpha. Keeping emission_strength=0.32 with alpha=0.46 + double-sided single quad
    # gives genuine transparent ruby-crimson laser glass where interior cell bunks/vents shine clearly through!
    mats["laser_field"] = make_diorama_mat(
        "Raft_LaserField",
        "#ef4444",
        roughness=0.18,
        metallic=0.0,
        emission_hex="#ff2636",
        emission_strength=0.42,
        alpha=0.46,
        mobile_mat_type=4,
    )
    mats["laser_field"].use_backface_culling = False

    # Brighter translucent inner border aura right next to the crimson emitter jambs!
    mats["laser_edge"] = make_diorama_mat(
        "Raft_LaserEdge",
        "#ff3b4a",
        roughness=0.18,
        metallic=0.0,
        emission_hex="#ff3040",
        emission_strength=0.95,
        alpha=0.58,
        mobile_mat_type=4,
    )
    mats["laser_edge"].use_backface_culling = False
    return mats


# ---------------------------------------------------------------------------
# 1. Carved Brushed-Steel Prison Floor + Elevated Decks (14x10 Exact Grid)
# ---------------------------------------------------------------------------

def build_prison_floor(mats):
    rng = random.Random(105)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            is_watch = (gx, gy) in WATCHTOWER_TILES
            is_overlook = (gx, gy) in (WEST_OVERLOOK_TILES + EAST_OVERLOOK_TILES)
            is_outer_corridor = (gy in (0, H - 1)) or (gx in (0, W - 1))
            is_cell_corridor = (gx in (0, W - 1))
            is_inner_yard = (3 <= gx <= 10 and 3 <= gy <= 6)
            is_near_van = (gx, gy) in ((3, 5), (4, 5), (3, 4), (10, 4), (9, 4), (10, 5))
            is_breach = (gx, gy) in ((6, 2), (7, 2), (6, 7), (7, 7))

            if is_watch:
                # Central Watchtower top deck: crisp lighter brushed gunmetal tactical deck!
                base_hex = "#a0aab6"
                delta = rng.uniform(-0.02, 0.025)
                warm = rng.uniform(-0.01, 0.018)
                top_srgb = hex_vary(base_hex, delta=delta, warm_shift=warm)
                side_srgb = hex_vary("#646f7c", delta=delta * 0.5)
                zt = elev_z(1)
                zb = -0.02
            elif is_overlook:
                # Flanking West/East security catwalk overlooks
                base_hex = "#98a3b0"
                delta = rng.uniform(-0.02, 0.02)
                top_srgb = hex_vary(base_hex, delta=delta, warm_shift=-0.012)
                side_srgb = hex_vary("#5f6a77", delta=delta * 0.5)
                zt = elev_z(1)
                zb = -0.02
            else:
                # Weathered brushed-steel prison deck matching concept art's sunlit industrial palette!
                if is_cell_corridor and (1 <= gy <= 8):
                    # Crisp subtle crimson-steel laser reflection bounce (pure ruby tint, NOT brownish!)
                    base_hex = "#9a828b"
                    warm = 0.0
                elif is_cell_corridor:
                    # Cool cyan corner glow bounce at NW/SW/NE/SE corridor corners
                    base_hex = "#879bb0"
                    warm = -0.024
                elif is_outer_corridor:
                    # Lighter brushed steel perimeter security walkway
                    base_hex = "#97a0ab"
                    warm = rng.uniform(-0.010, 0.014)
                elif is_near_van or is_breach:
                    # Subtle weathered oil/rust patina around overturned vans & breached doorways
                    base_hex = "#8c8986"
                    warm = rng.uniform(0.014, 0.032)
                elif is_inner_yard:
                    # Weathered riot courtyard steel panels with subtle rust/grime patina
                    base_hex = "#9199a3"
                    warm = rng.uniform(0.0, 0.024)
                else:
                    base_hex = "#8f98a2"
                    warm = rng.uniform(-0.012, 0.018)

                checker = 0.026 if ((gx + gy) % 2 == 0) else -0.022
                delta = checker + rng.uniform(-0.030, 0.030)
                top_srgb = hex_vary(base_hex, delta=delta, warm_shift=warm)
                side_srgb = hex_vary("#56606b", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.055

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.034 if not is_elev else 0.028,
                "bevel_z": 0.020,
                "shrink": 0.013,
            }

    objs = []
    floor_obj = build_carved_board_surface("Floor_SteelGrid", W, H, tile_specs, mats["floor_vcol"])
    objs.append(floor_obj)

    # Solid dark steel mortar under-deck so panel seam grooves read crisp & dark
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.045), (W + 0.06, H + 0.06, 0.055))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Museum-Grade Armored Diorama Slab Frame + Cyan/Red LEDs + Hazard Stripes
# ---------------------------------------------------------------------------

def build_armored_frame(mats):
    """
    Chamfered octagonal-corner gunmetal armored diorama slab surrounding 14x10:
      - West & East cellblock wing rim: |x| = 7.00 .. 7.96 (rim_w_ew = 0.96)
      - North & South walkway rim:      |y| = 5.00 .. 5.44 (rim_w_ns = 0.44)
      - Crisp diagonal yellow/black hazard walkway borders along North & South corridors
        plus diagonal hazard accents on outer side bevels
      - Alternating electric-cyan & alert-red recessed LED bars along all 4 outer rims
    """
    objs = []
    hw = W * 0.5  # 7.0
    hh = H * 0.5  # 5.0
    rim_ew = 0.96
    rim_ns = 0.44
    ox = hw + rim_ew  # 7.96
    oy = hh + rim_ns  # 5.44
    ch = 0.52

    bm_armor = bmesh.new()
    col_a = bm_armor.loops.layers.color.new("Col")
    c_top = _hex_lin("#8c96a2")
    c_side = _hex_lin("#727d8a")
    c_bot = _hex_lin("#49525e")
    c_trim = _hex_lin("#9da7b4")
    c_rust_trim = _hex_lin("#8f7e75")

    # Main chamfered monolithic armored plinth base (z = -0.38 .. -0.06)
    pts_outer = chamfer_rect_pts(ox, oy, ch)
    bm_append_prism(
        bm_armor, pts_outer, SLAB_BOT_Z, -0.065,
        bevel=0.020, col_layer=col_a, top_rgba=c_side, side_rgba=c_side, bot_rgba=c_bot,
    )

    # Raised upper beveled perimeter armor deck surrounding the 14x10 playable floor
    bm_append_box(
        bm_armor, (0.0, hh + rim_ns * 0.48, -0.03),
        (2.0 * (ox - ch * 0.62), rim_ns * 0.96, 0.11),
        bevel=0.016, col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
    )
    bm_append_box(
        bm_armor, (0.0, -(hh + rim_ns * 0.48), -0.03),
        (2.0 * (ox - ch * 0.62), rim_ns * 0.96, 0.11),
        bevel=0.016, col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
    )
    bm_append_box(
        bm_armor, (-(hw + rim_ew * 0.49), 0.0, -0.03),
        (rim_ew * 0.98, 2.0 * (oy - ch * 0.62), 0.11),
        bevel=0.016, col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
    )
    bm_append_box(
        bm_armor, (hw + rim_ew * 0.49, 0.0, -0.03),
        (rim_ew * 0.98, 2.0 * (oy - ch * 0.62), 0.11),
        bevel=0.016, col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
    )

    # 4 heavy chamfered armored corner bolsters with weathered rust-steel patina!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (ox - ch * 0.60)
            cy = sy * (oy - ch * 0.60)
            yaw = 45.0 if (sx * sy < 0) else -45.0
            bm_append_box(
                bm_armor, (cx, cy, -0.022),
                (0.72, 0.40, 0.145),
                rot_deg(yaw=yaw), bevel=0.018,
                col_layer=col_a, top_rgba=c_trim, side_rgba=c_rust_trim, bot_rgba=c_bot,
            )

    # Structural armor bolster ribs along all 4 outer frame rails
    for side_y in (-1.0, 1.0):
        for rx in (-5.0, -2.75, 0.0, 2.75, 5.0):
            bm_append_box(
                bm_armor, (rx, side_y * (oy - 0.14), 0.018),
                (0.15, 0.25, 0.056), bevel=0.008,
                col_layer=col_a, top_rgba=c_trim, side_rgba=c_side, bot_rgba=c_bot,
            )
    for side_x in (-1.0, 1.0):
        for ry in (-3.6, -1.2, 1.2, 3.6):
            bm_append_box(
                bm_armor, (side_x * (ox - 0.14), ry, 0.018),
                (0.25, 0.15, 0.056), bevel=0.008,
                col_layer=col_a, top_rgba=c_trim, side_rgba=c_side, bot_rgba=c_bot,
            )

    objs.append(bm_to_obj(bm_armor, "Frame_ArmorSlab", mats["armor_vcol"]))

    # --- Recessed Dark LED Channels + Alternating Electric-Cyan & Alert-Red LED Bars ---
    bm_chan = bmesh.new()
    bm_cyan = bmesh.new()
    bm_red = bmesh.new()

    ns_segments = [
        (-5.78, 1.66, "cyan"),
        (-3.75, 0.72, "red"),
        (-1.72, 1.56, "cyan"),
        (0.00, 0.72, "red"),
        (1.72, 1.56, "cyan"),
        (3.75, 0.72, "red"),
        (5.78, 1.66, "cyan"),
    ]
    for sy in (-1.0, 1.0):
        ly = sy * (oy - 0.125)
        bm_append_box(bm_chan, (0.0, ly, 0.024), (2.0 * (ox - ch - 0.14), 0.105, 0.026))
        for cx, length, kind in ns_segments:
            target = bm_cyan if kind == "cyan" else bm_red
            bm_append_box(target, (cx, ly, 0.039), (length, 0.066, 0.024), bevel=0.006)
            bm_append_box(target, (cx, sy * (oy - 0.012), -0.14), (length * 0.92, 0.026, 0.044))

    ew_segments = [
        (-3.55, 1.48, "cyan"),
        (-1.65, 0.68, "red"),
        (0.00, 1.28, "cyan"),
        (1.65, 0.68, "red"),
        (3.55, 1.48, "cyan"),
    ]
    for sx in (-1.0, 1.0):
        lx = sx * (ox - 0.13)
        bm_append_box(bm_chan, (lx, 0.0, 0.024), (0.105, 2.0 * (oy - ch - 0.14), 0.026))
        for cy, length, kind in ew_segments:
            target = bm_cyan if kind == "cyan" else bm_red
            bm_append_box(target, (lx, cy, 0.039), (0.066, length, 0.024), bevel=0.006)
            bm_append_box(target, (sx * (ox - 0.012), cy, -0.14), (0.026, length * 0.92, 0.044))

    # Corner alert-red indicator pods on the 4 chamfered bolsters
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (ox - ch * 0.54)
            cy = sy * (oy - ch * 0.54)
            yaw = 45.0 if (sx * sy < 0) else -45.0
            bm_append_box(bm_chan, (cx, cy, 0.046), (0.35, 0.115, 0.024), rot_deg(yaw=yaw))
            bm_append_box(bm_red, (cx, cy, 0.058), (0.27, 0.066, 0.020), rot_deg(yaw=yaw), bevel=0.005)

    objs.append(bm_to_obj(bm_chan, "Frame_LedChannels", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_cyan, "Frame_LedCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_red, "Frame_LedRed", mats["glow_red"]))

    # --- Crisp Yellow & Black Diagonal Hazard Walkway Stripes ---
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()

    stripe_pitch = 0.28
    n_stripes = int((W - 0.2) / stripe_pitch)
    start_x = -(n_stripes - 1) * stripe_pitch * 0.5
    for sy in (-1.0, 1.0):
        hy_c = sy * (hh + 0.095)
        bm_append_box(bm_hb, (0.0, hy_c, 0.016), (W + 0.04, 0.165, 0.020))
        for i in range(n_stripes):
            sx_c = start_x + i * stripe_pitch
            w_bar = 0.125
            skew = 0.068
            pts = [
                (sx_c - w_bar * 0.5 - skew, hy_c - 0.075),
                (sx_c + w_bar * 0.5 - skew, hy_c - 0.075),
                (sx_c + w_bar * 0.5 + skew, hy_c + 0.075),
                (sx_c - w_bar * 0.5 + skew, hy_c + 0.075),
            ]
            bm_append_prism(bm_hy, pts, 0.025, 0.032)

    # Outer side-bevel diagonal hazard plates near corners
    for sy in (-1.0, 1.0):
        for bx_patch in (-5.5, 5.5):
            bm_append_box(bm_hb, (bx_patch, sy * (oy - 0.008), -0.265), (1.36, 0.024, 0.095))
            for k in range(-2, 3):
                px = bx_patch + k * 0.24
                bm_append_box(bm_hy, (px, sy * (oy + 0.004), -0.265), (0.105, 0.018, 0.090), rot_deg(roll=28.0 * sy))
    for sx in (-1.0, 1.0):
        for by_patch in (-3.2, 3.2):
            bm_append_box(bm_hb, (sx * (ox - 0.008), by_patch, -0.265), (0.024, 1.36, 0.095))
            for k in range(-2, 3):
                py = by_patch + k * 0.24
                bm_append_box(bm_hy, (sx * (ox + 0.004), py, -0.265), (0.018, 0.105, 0.090), rot_deg(pitch=28.0 * sx))

    objs.append(bm_to_obj(bm_hb, "Frame_HazardBlack", mats["haz_black"]))
    objs.append(bm_to_obj(bm_hy, "Frame_HazardYellow", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# 3. 8 Cutaway Supervillain Containment Cells (West & East Perimeter Rims)
# ---------------------------------------------------------------------------

def build_containment_cells(mats):
    """
    4 cutaway supervillain containment cells along West rim (bx < -7.02) and
    4 along East rim (bx > +7.02):
      - Weathered gunmetal steel exterior with cool steel-blue cyan-lit end walls
        and bright warm crimson-bounce interior walls so you see clearly INSIDE!
      - Detailed cell interiors: recessed steel ventilation grates, wall pipe
        conduits, cantilevered steel prison bunks, and interior floor panels.
      - Genuine double-sided translucent glowing ruby-crimson laser force-field
        doors framed by bright glowing crimson emitter rails + horizontal laser
        scanlines so cell bunks & vents shine vividly through the red energy glass!
    """
    objs = []
    bm_wall = bmesh.new()
    col_w = bm_wall.loops.layers.color.new("Col")
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_emit = bmesh.new()
    bm_laser = bmesh.new()
    bm_ledge = bmesh.new()
    bm_cyan_dot = bmesh.new()

    z_base = 0.015
    z_top = 0.98
    h_wall = z_top - z_base
    z_mid = (z_base + z_top) * 0.5

    div_ys = [-4.80, -2.40, 0.00, 2.40, 4.80]
    cell_ys = [-3.60, -1.20, 1.20, 3.60]

    for side_sign in (-1.0, 1.0):
        # Strictly outside playable |x| = 7.00 (innermost trim/keypad stays >= 7.035!)
        x_front = side_sign * 7.11
        x_laser = side_sign * 7.125
        x_back = side_sign * 7.68
        x_mid = (x_front + x_back) * 0.5
        cell_depth = abs(x_back - x_front)  # 0.57

        c_ext_top = _hex_lin("#9ca6b2")
        c_ext_side = _hex_lin("#808b98")
        c_ext_bot = _hex_lin("#525b66")
        c_cool_side = _hex_lin("#7496b4")    # cool cyan bounce at outer end walls (like concept art!)
        c_cool_bot = _hex_lin("#4c647c")
        c_red_in_side = _hex_lin("#b86b70")  # rich warm crimson bounce on interior cell walls!
        c_red_in_bot = _hex_lin("#7a4248")

        # Continuous armored back wall spanning all 4 cells
        bm_append_box(
            bm_wall, (x_back, 0.0, z_mid),
            (0.13, 9.76, h_wall), bevel=0.012,
            col_layer=col_w, top_rgba=c_ext_top, side_rgba=c_red_in_side, bot_rgba=c_red_in_bot,
        )
        bm_append_box(bm_light, (x_back, 0.0, z_top + 0.022), (0.175, 9.80, 0.048), bevel=0.008)

        # Exterior vertical structural armor ribs along back wall
        for ry in [-4.80, -3.60, -2.40, -1.20, 0.0, 1.20, 2.40, 3.60, 4.80]:
            bm_append_box(
                bm_wall, (x_back + side_sign * 0.072, ry, z_mid),
                (0.06, 0.14, h_wall - 0.02), bevel=0.008,
                col_layer=col_w, top_rgba=c_ext_top, side_rgba=c_ext_side, bot_rgba=c_ext_bot,
            )

        # 5 Divider bulkheads (outermost 2 tinted cool steel-blue like concept art!)
        for di, dy in enumerate(div_ys):
            is_end = (di == 0 or di == len(div_ys) - 1)
            s_col = c_cool_side if is_end else c_red_in_side
            b_col = c_cool_bot if is_end else c_red_in_bot
            bm_append_box(
                bm_wall, (x_mid, dy, z_mid),
                (cell_depth + 0.11, 0.155, h_wall), bevel=0.012,
                col_layer=col_w, top_rgba=c_ext_top, side_rgba=s_col, bot_rgba=b_col,
            )
            bm_append_box(bm_light, (x_mid, dy, z_top + 0.022), (cell_depth + 0.13, 0.195, 0.048), bevel=0.008)
            if is_end:
                end_dir = -1.0 if di == 0 else 1.0
                bm_append_box(
                    bm_wall, (x_mid, dy + end_dir * 0.082, z_mid),
                    (0.14, 0.055, h_wall - 0.04), bevel=0.006,
                    col_layer=col_w, top_rgba=c_ext_top, side_rgba=c_cool_side, bot_rgba=c_cool_bot,
                )

        # 4 Individual Containment Cells
        for cy in cell_ys:
            # Crimson-lit interior cell floor slab
            bm_append_box(
                bm_wall, (x_mid, cy, z_base + 0.016),
                (cell_depth - 0.06, 2.24, 0.032),
                col_layer=col_w, top_rgba=c_red_in_side, side_rgba=c_red_in_bot, bot_rgba=c_red_in_bot,
            )
            # Recessed interior back wall vent grille with bright steel louvers (visible right through laser glass!)
            x_in_back = x_back - side_sign * 0.072
            bm_append_box(bm_dark, (x_in_back, cy, z_base + 0.20), (0.036, 1.12, 0.26))
            for sl in (-0.38, -0.19, 0.0, 0.19, 0.38):
                bm_append_box(bm_light, (x_in_back - side_sign * 0.015, cy + sl, z_base + 0.20), (0.020, 0.038, 0.22))
            # Interior structural wall rail & power conduit pipe
            bm_append_box(bm_light, (x_in_back - side_sign * 0.012, cy, z_base + 0.58), (0.034, 2.18, 0.06))
            # Cantilevered brushed-steel prison bench along North divider inside cell
            bm_append_box(bm_light, (x_mid + side_sign * 0.04, cy + 0.88, z_base + 0.26), (0.38, 0.30, 0.06), bevel=0.006)
            bm_append_box(bm_dark, (x_mid + side_sign * 0.04, cy + 0.92, z_base + 0.13), (0.28, 0.11, 0.20))

            # Front inward-facing armored doorway pilasters (leaving 1.48-wide laser portal!)
            for py_sign in (-1.0, 1.0):
                py = cy + py_sign * 0.93
                bm_append_box(
                    bm_wall, (x_front, py, z_mid),
                    (0.10, 0.36, h_wall), bevel=0.010,
                    col_layer=col_w, top_rgba=c_ext_top, side_rgba=c_ext_side, bot_rgba=c_ext_bot,
                )
                bm_append_box(bm_light, (x_front, py, z_top + 0.022), (0.135, 0.39, 0.048), bevel=0.006)
                ey = cy + py_sign * 0.742
                bm_append_box(bm_dark, (x_laser, ey, z_mid), (0.052, 0.044, h_wall - 0.04))
                bm_append_box(bm_emit, (x_laser - side_sign * 0.010, ey - py_sign * 0.020, z_mid), (0.024, 0.024, h_wall - 0.06))

            # Glowing security lock keypad panel on South pilaster facing into arena
            bm_append_box(bm_dark, (x_front - side_sign * 0.054, cy - 0.93, 0.56), (0.024, 0.13, 0.22))
            bm_append_box(bm_emit, (x_front - side_sign * 0.065, cy - 0.93, 0.62), (0.012, 0.075, 0.045))
            bm_append_box(bm_cyan_dot, (x_front - side_sign * 0.065, cy - 0.93, 0.51), (0.012, 0.075, 0.060))

            # Bottom threshold emitter bar + top glowing crimson laser beam
            bm_append_box(bm_dark, (x_laser, cy, z_base + 0.025), (0.065, 1.50, 0.045))
            bm_append_box(bm_emit, (x_laser, cy, z_base + 0.054), (0.026, 1.46, 0.024))
            bm_append_box(bm_emit, (x_laser, cy, z_top - 0.024), (0.024, 1.46, 0.026))

            # 3 crisp fine horizontal crimson laser filaments inside the translucent force-field
            for lz in (0.28, 0.52, 0.76):
                bm_append_box(bm_emit, (x_laser, cy, lz), (0.007, 1.44, 0.007))

            # Translucent double-sided ruby-crimson laser glass sheet (interiors shine clearly through!)
            y0, y1 = cy - 0.73, cy + 0.73
            z0, z1 = z_base + 0.06, z_top - 0.03
            if side_sign < 0:
                bm_append_quad(bm_laser, (x_laser, y0, z0), (x_laser, y1, z0), (x_laser, y1, z1), (x_laser, y0, z1))
            else:
                bm_append_quad(bm_laser, (x_laser, y1, z0), (x_laser, y0, z0), (x_laser, y0, z1), (x_laser, y1, z1))

            # Translucent glowing energy halo rim strips along vertical emitter edges & threshold!
            x_h = x_laser - side_sign * 0.006
            for ey_s in (-1.0, 1.0):
                ya = cy + ey_s * 0.67
                yb = cy + ey_s * 0.73
                if ya > yb:
                    ya, yb = yb, ya
                bm_append_quad(bm_ledge, (x_h, ya, z0), (x_h, yb, z0), (x_h, yb, z1), (x_h, ya, z1))
            bm_append_quad(bm_ledge, (x_h, y0, z0), (x_h, y1, z0), (x_h, y1, z0 + 0.075), (x_h, y0, z0 + 0.075))

    objs.append(bm_to_obj(bm_wall, "Cells_ArmorWalls", mats["armor_vcol"]))
    objs.append(bm_to_obj(bm_light, "Cells_SteelCoping", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "Cells_DarkDetails", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_emit, "Cells_CrimsonEmitters", mats["glow_red"]))
    objs.append(bm_to_obj(bm_cyan_dot, "Cells_KeypadsCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_laser, "Cells_LaserForceFields", mats["laser_field"]))
    objs.append(bm_to_obj(bm_ledge, "Cells_LaserEdgeHalo", mats["laser_edge"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Central Octagonal Armored Guard Watchtower + Flanking Security Overlooks
# ---------------------------------------------------------------------------

def build_watchtower_and_overlooks(mats):
    """
    - Central Elevated Octagonal Guard Watchtower (2x2 elev=1: (6,4),(7,4),(6,5),(7,5)):
        * Completely flat unobstructed walkable top deck at z = 0.442!
        * Heavily sculpted octagonal armored bunker core with 8 beveled ribs,
          glowing cyan & amber control-room slits, angled corner buttresses & struts
        * Crisp octagonal riveted catwalk railings + twin-head corner floodlights
        * North & South steel grated staircases with inclined handrails
    - West & East Elevated Security Catwalk Overlooks ((1,4),(1,5) & (12,4),(12,5)):
        * Steel I-beam trusses, hazard skirtings, safety railings, guard beacons & stairs
    """
    objs = []
    z_deck = elev_z(1)     # 0.442
    z_gnd = elev_z(0)      # -0.008

    bm_armor = bmesh.new()
    col_a = bm_armor.loops.layers.color.new("Col")
    bm_rail = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_lamp = bmesh.new()
    bm_cyan = bmesh.new()
    bm_amber = bmesh.new()
    bm_hy = bmesh.new()

    c_top = _hex_lin("#9ca6b2")
    c_side = _hex_lin("#808a96")
    c_bot = _hex_lin("#505964")

    # ---- A. CENTRAL OCTAGONAL WATCHTOWER UNDERSTRUCTURE ----
    oct_base = chamfer_rect_pts(1.04, 1.04, 0.28)
    oct_core = chamfer_rect_pts(0.97, 0.97, 0.25)
    bm_append_prism(bm_armor, oct_base, z_gnd, 0.11, bevel=0.012, col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot)
    bm_append_prism(bm_armor, oct_core, 0.09, z_deck - 0.04, bevel=0.010, col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot)

    # Cantilevered octagonal upper deck fascia collar (strictly flush below z_deck = 0.442!)
    oct_lip = chamfer_rect_pts(1.055, 1.055, 0.27)
    bm_append_prism(bm_armor, oct_lip, z_deck - 0.072, z_deck - 0.006, bevel=0.010, col_layer=col_a, top_rgba=c_top, side_rgba=c_top, bot_rgba=c_side)
    oct_trim = chamfer_rect_pts(1.070, 1.070, 0.275)
    bm_append_prism(bm_light, oct_trim, z_deck - 0.032, z_deck - 0.008)

    # Heavy angled corner armor buttresses + cantilevered underside diagonal struts
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bx_c = sx * 0.89
            by_c = sy * 0.89
            yaw = 45.0 if (sx * sy < 0) else -45.0
            bm_append_box(
                bm_armor, (bx_c, by_c, 0.20),
                (0.35, 0.155, 0.42), rot_deg(yaw=yaw), bevel=0.010,
                col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
            )
            bm_append_box(bm_light, (sx * 0.935, sy * 0.935, 0.34), (0.085, 0.17, 0.13), rot_deg(pitch=28.0 * sy, yaw=yaw))

    # Recessed horizontal armored observation slit windows + bright steel bunker ribs
    for sx in (-1.0, 1.0):
        bm_append_box(bm_dark, (sx * 0.985, 0.0, 0.255), (0.045, 1.18, 0.125))
        bm_append_box(bm_cyan, (sx * 0.992, 0.0, 0.255), (0.022, 1.08, 0.052))
        for my in (-0.36, 0.0, 0.36):
            bm_append_box(bm_light, (sx * 1.006, my, 0.255), (0.042, 0.048, 0.135))
        for ry in (-0.58, 0.0, 0.58):
            bm_append_box(bm_rail, (sx * 1.015, ry, 0.185), (0.055, 0.082, 0.37), bevel=0.006)
        bm_append_box(bm_hy, (sx * 1.045, 0.0, 0.055), (0.016, 1.18, 0.045))

    for sy in (-1.0, 1.0):
        for rx in (-0.65, -0.44, 0.44, 0.65):
            bm_append_box(bm_rail, (rx, sy * 1.015, 0.185), (0.075, 0.055, 0.37), bevel=0.006)
        for rx in (-0.54, 0.54):
            bm_append_box(bm_dark, (rx, sy * 0.985, 0.255), (0.19, 0.04, 0.10))
            bm_append_box(bm_amber, (rx, sy * 0.992, 0.255), (0.13, 0.02, 0.044))

    # ---- B. OCTAGONAL CATWALK PERIMETER RAILINGS & CORNER FLOODLIGHT PODS ----
    def add_rail_segment(p0, p1, z0=z_deck, h=0.23):
        v0 = Vector((p0[0], p0[1], 0.0))
        v1 = Vector((p1[0], p1[1], 0.0))
        d = v1 - v0
        length = d.length
        if length < 0.02:
            return
        mid = (v0 + v1) * 0.5
        yaw = math.degrees(math.atan2(d.y, d.x))
        rm = rot_deg(yaw=yaw)
        bm_append_box(bm_rail, (mid.x, mid.y, z0 + 0.052), (length, 0.050, 0.105), rm, bevel=0.005)
        bm_append_box(bm_light, (mid.x, mid.y, z0 + h * 0.66), (length, 0.024, 0.022), rm)
        bm_append_box(bm_light, (mid.x, mid.y, z0 + h), (length + 0.024, 0.040, 0.032), rm, bevel=0.004)
        n_posts = max(2, int(round(length / 0.38)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            pt = v0.lerp(v1, t)
            bm_append_box(bm_dark, (pt.x, pt.y, z0 + h * 0.5), (0.046, 0.046, h + 0.025))

    wt_rails = [
        ((-1.015, -0.765), (-1.015, 0.765)),
        ((1.015, -0.765), (1.015, 0.765)),
        ((-1.015, 0.765), (-0.765, 1.015)),
        ((0.765, 1.015), (1.015, 0.765)),
        ((-1.015, -0.765), (-0.765, -1.015)),
        ((0.765, -1.015), (1.015, -0.765)),
        ((-0.765, 1.015), (-0.33, 1.015)),
        ((0.33, 1.015), (0.765, 1.015)),
        ((-0.765, -1.015), (-0.33, -1.015)),
        ((0.33, -1.015), (0.765, -1.015)),
    ]
    for p0, p1 in wt_rails:
        add_rail_segment(p0, p1, z0=z_deck, h=0.23)

    # 4 Armored Corner Floodlight Turret Pods on the octagonal chamfers (vivid cool-white spotlights!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            fx = sx * 0.915
            fy = sy * 0.915
            yaw = math.degrees(math.atan2(sy, sx))
            bm_append_box(bm_dark, (fx, fy, z_deck + 0.16), (0.092, 0.092, 0.32))
            bm_append_box(bm_light, (fx + sx * 0.03, fy + sy * 0.03, z_deck + 0.32), (0.17, 0.24, 0.13), rot_deg(roll=18.0, yaw=yaw), bevel=0.008)
            bm_append_box(bm_lamp, (fx + sx * 0.088, fy + sy * 0.088, z_deck + 0.315), (0.044, 0.19, 0.088), rot_deg(roll=18.0, yaw=yaw))

    # North & South Watchtower Steel Grated Staircases + Sloped Handrails
    objs.extend(build_sculpted_staircase(
        "Watchtower_StairsN", 0.0, 1.17, z_gnd, z_deck, '-Y',
        width=0.56, mat=mats["steel_light"], steps=5, run=0.40, side_curbs=True, curb_mat=mats["dark_iron"],
    ))
    objs.extend(build_sculpted_staircase(
        "Watchtower_StairsS", 0.0, -1.17, z_gnd, z_deck, '+Y',
        width=0.56, mat=mats["steel_light"], steps=5, run=0.40, side_curbs=True, curb_mat=mats["dark_iron"],
    ))
    for sy in (-1.0, 1.0):
        bm_append_box(bm_hy, (0.0, sy * 0.97, z_deck + 0.004), (0.56, 0.060, 0.008))
        for rx in (-0.315, 0.315):
            bm_append_box(bm_light, (rx, sy * 1.18, 0.34), (0.028, 0.48, 0.028), rot_deg(pitch=-44.0 * sy))
            bm_append_box(bm_dark, (rx, sy * 1.36, 0.10), (0.034, 0.034, 0.22))

    # ---- C. WEST & EAST SECURITY CATWALK OVERLOOKS ((1,4)-(1,5) & (12,4)-(12,5)) ----
    for side_label, gx, inward_sign in [("West", 1, 1.0), ("East", 12, -1.0)]:
        bx, _ = tile_xy(gx, 4, W, H)
        bm_append_box(
            bm_armor, (bx, 0.0, 0.21),
            (0.92, 1.92, 0.42), bevel=0.012,
            col_layer=col_a, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
        )
        bm_append_box(bm_light, (bx, 0.0, z_deck - 0.022), (0.985, 1.985, 0.034))
        for sx in (-0.465, 0.465):
            for sy in (-0.94, 0.0, 0.94):
                bm_append_box(bm_dark, (bx + sx, sy, 0.21), (0.095, 0.095, 0.43))
        for sx in (-0.478, 0.478):
            bm_append_box(bm_hy, (bx + sx, 0.0, 0.062), (0.018, 1.68, 0.050))
            bm_append_box(bm_dark, (bx + sx, 0.0, 0.26), (0.025, 1.56, 0.14))
            bm_append_box(bm_light, (bx + sx + (0.012 if sx > 0 else -0.012), 0.0, 0.26), (0.014, 1.44, 0.038))

        x_out = bx - inward_sign * 0.485
        x_in = bx + inward_sign * 0.485
        add_rail_segment((x_out, -0.985), (x_out, 0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_out, 0.985), (x_in, 0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_out, -0.985), (x_in, -0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_in, 0.28), (x_in, 0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_in, -0.985), (x_in, -0.28), z0=z_deck, h=0.21)

        # Compact corner security floodlights overlooking the cellblock corridor & courtyard
        for sy in (-0.96, 0.96):
            bm_append_box(bm_dark, (x_out, sy, z_deck + 0.26), (0.085, 0.085, 0.09))
            bm_append_box(bm_lamp, (x_out + inward_sign * 0.038, sy, z_deck + 0.26), (0.030, 0.068, 0.056))

        stair_dir = '-X' if inward_sign > 0 else '+X'
        stair_x = bx + inward_sign * 0.66
        objs.extend(build_sculpted_staircase(
            f"Overlook_{side_label}_Stairs", stair_x, 0.0, z_gnd, z_deck, stair_dir,
            width=0.46, mat=mats["steel_light"], steps=5, run=0.36, side_curbs=True, curb_mat=mats["dark_iron"],
        ))
        bm_append_box(bm_hy, (bx + inward_sign * 0.47, 0.0, z_deck + 0.004), (0.055, 0.46, 0.008))
        for ry in (-0.265, 0.265):
            bm_append_box(bm_light, (stair_x, ry, 0.34), (0.44, 0.026, 0.026), rot_deg(roll=46.0 * inward_sign))
            bm_append_box(bm_dark, (bx + inward_sign * 0.83, ry, 0.10), (0.032, 0.032, 0.21))

    objs.append(bm_to_obj(bm_armor, "Watchtower_ArmorCore", mats["armor_vcol"]))
    objs.append(bm_to_obj(bm_rail, "Watchtower_SteelRails", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_light, "Watchtower_Handrails", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "Watchtower_DarkTruss", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_lamp, "Watchtower_Floodlights", mats["glow_white"]))
    objs.append(bm_to_obj(bm_cyan, "Watchtower_WindowGlow", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_amber, "Watchtower_AmberGlow", mats["glow_amber"]))
    objs.append(bm_to_obj(bm_hy, "Watchtower_HazardTrim", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Interior Cutaway Steel Bulkhead Walls + Flanking Blast Bulkheads
# ---------------------------------------------------------------------------

def build_interior_bulkheads(mats):
    """
    - North Interior Security Bulkhead Wall: contiguous 2-tile beams (4,2)-(5,2)
      and (8,2)-(9,2), forming a breached central doorway at x=6..7!
    - South Interior Security Bulkhead Wall: contiguous 2-tile beams (4,7)-(5,7)
      and (8,7)-(9,7), matching central doorway at x=6..7!
    - Flanking Blast Bulkheads: heavy L-shaped reinforced steel security corner
      bastions at (3,3) and (10,6)!
    """
    objs = []
    bm_wall = bmesh.new()
    col_w = bm_wall.loops.layers.color.new("Col")
    bm_trim = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_amber = bmesh.new()
    bm_red = bmesh.new()
    bm_hy = bmesh.new()

    z_gnd = elev_z(0)
    z_top = 0.96
    h_w = z_top - z_gnd
    z_mid = (z_top + z_gnd) * 0.5

    # Weathered bright industrial gunmetal + warm rusted breach patina!
    c_top = _hex_lin("#9ea8b4")
    c_side = _hex_lin("#828c98")
    c_bot = _hex_lin("#525b66")
    c_rust = _hex_lin("#8e7466")
    c_rust_bot = _hex_lin("#5c4a42")

    wall_spans = [
        ((4, 2), (5, 2), +1.0, "NW"),
        ((8, 2), (9, 2), -1.0, "NE"),
        ((4, 7), (5, 7), +1.0, "SW"),
        ((8, 7), (9, 7), -1.0, "SE"),
    ]

    for (gxa, gya), (gxb, gyb), breach_sign, tag in wall_spans:
        xa, ya = tile_xy(gxa, gya, W, H)
        xb, yb = tile_xy(gxb, gyb, W, H)
        cx = (xa + xb) * 0.5
        cy = (ya + yb) * 0.5
        beam_len = 1.92
        wall_t = 0.36

        bm_append_box(
            bm_wall, (cx, cy, z_gnd + 0.085),
            (beam_len, wall_t + 0.14, 0.17), bevel=0.012,
            col_layer=col_w, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
        )
        bm_append_box(
            bm_wall, (cx, cy, z_mid),
            (beam_len - 0.04, wall_t, h_w - 0.04), bevel=0.012,
            col_layer=col_w, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
        )
        bm_append_box(bm_light, (cx - breach_sign * 0.08, cy, z_top + 0.018), (beam_len - 0.18, wall_t + 0.09, 0.058), bevel=0.008)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_trim, (cx, cy + sy * (wall_t * 0.5 + 0.012), 0.74), (beam_len - 0.14, 0.032, 0.06))

        # Heavy vertical structural I-beam buttresses along both North & South faces
        for rx_off in (-0.86, -0.32, 0.32, 0.86):
            bm_append_box(
                bm_wall, (cx + rx_off, cy, z_mid),
                (0.135, wall_t + 0.155, h_w - 0.01), bevel=0.010,
                col_layer=col_w, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
            )
            bm_append_box(bm_light, (cx + rx_off, cy, z_top + 0.024), (0.155, wall_t + 0.175, 0.046), bevel=0.006)

        # Recessed Armored Security Vault Door in outer bay (crisp bright steel X-brace!)
        door_x = cx - breach_sign * 0.59
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.015), 0.42), (0.46, 0.045, 0.68))
            bm_append_box(bm_light, (door_x, cy + sy * (wall_t * 0.5 + 0.032), 0.42), (0.37, 0.024, 0.58), bevel=0.006)
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.045), 0.42), (0.32, 0.016, 0.042), rot_deg(roll=42.0))
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.045), 0.42), (0.32, 0.016, 0.042), rot_deg(roll=-42.0))
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.028), 0.82), (0.16, 0.045, 0.06))
            bm_append_box(bm_amber, (door_x, cy + sy * (wall_t * 0.5 + 0.050), 0.82), (0.10, 0.018, 0.034))

        # Inner bay recessed louver grille + hazard warning base stripe
        inner_x = cx + breach_sign * 0.02
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, (inner_x, cy + sy * (wall_t * 0.5 + 0.014), 0.44), (0.44, 0.035, 0.34))
            for lz in (0.34, 0.44, 0.54):
                bm_append_box(bm_light, (inner_x, cy + sy * (wall_t * 0.5 + 0.028), lz), (0.40, 0.018, 0.036))
            bm_append_box(bm_hy, (inner_x, cy + sy * (wall_t * 0.5 + 0.072), 0.068), (0.58, 0.018, 0.054))

        # --- BATTLE-SCARRED BREACHED DOORWAY END (facing central doorway x=6..7) ---
        bx_end = cx + breach_sign * (beam_len * 0.5 - 0.02)
        bm_append_box(bm_dark, (bx_end, cy, 0.45), (0.09, wall_t + 0.16, 0.88))
        # Blown-out broken upper doorway lintel stub (cinematic jagged silhouette!)
        bm_append_box(
            bm_wall, (bx_end + breach_sign * 0.05, cy, 0.87),
            (0.14, wall_t + 0.08, 0.14), rot_deg(roll=12.0 * breach_sign),
            col_layer=col_w, top_rgba=c_rust, side_rgba=c_rust, bot_rgba=c_rust_bot,
        )
        for sy in (-1.0, 1.0):
            bm_append_box(bm_red, (bx_end - breach_sign * 0.10, cy + sy * (wall_t * 0.5 + 0.058), 0.83), (0.080, 0.034, 0.050))
        for dz, dy, pitch_a, yaw_a in [
            (0.20, -0.10, 16.0, 20.0),
            (0.48,  0.09, -18.0, -24.0),
            (0.74, -0.06, 12.0, 16.0),
        ]:
            bm_append_box(
                bm_wall, (bx_end + breach_sign * 0.04, cy + dy, dz),
                (0.11, 0.13, 0.17), rot_deg(pitch=pitch_a, yaw=yaw_a * breach_sign),
                col_layer=col_w, top_rgba=c_rust, side_rgba=c_rust, bot_rgba=c_rust_bot,
            )
        for dx_d, dy_d, sz in [(-0.08, -0.27, 0.10), (-0.18, 0.26, 0.085), (-0.02, 0.23, 0.075), (-0.25, -0.25, 0.07)]:
            bm_append_box(
                bm_wall, (bx_end + breach_sign * dx_d, cy + dy_d, z_gnd + sz * 0.45),
                (sz * 1.25, sz * 0.92, sz * 0.78), rot_deg(yaw=38.0 * (dx_d * 10)),
                col_layer=col_w, top_rgba=c_rust, side_rgba=c_rust, bot_rgba=c_rust_bot,
            )

    # --- FLANKING BLAST BULKHEADS at (3,3) and (10,6) ---
    flank_defs = [
        (3, 3, 1.0, -1.0),
        (10, 6, -1.0, 1.0),
    ]
    for gx, gy, sx_dir, sy_dir in flank_defs:
        bx, by = tile_xy(gx, gy, W, H)
        bm_append_box(
            bm_wall, (bx - sx_dir * 0.15, by, z_mid - 0.02),
            (0.34, 0.88, h_w - 0.04), bevel=0.012,
            col_layer=col_w, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
        )
        bm_append_box(
            bm_wall, (bx + sx_dir * 0.10, by - sy_dir * 0.15, z_mid - 0.02),
            (0.66, 0.34, h_w - 0.04), bevel=0.012,
            col_layer=col_w, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
        )
        bm_append_box(bm_light, (bx - sx_dir * 0.15, by, z_top - 0.006), (0.39, 0.92, 0.056), bevel=0.008)
        bm_append_box(bm_light, (bx + sx_dir * 0.10, by - sy_dir * 0.15, z_top - 0.006), (0.70, 0.39, 0.056), bevel=0.008)
        bm_append_box(
            bm_wall, (bx - sx_dir * 0.15, by - sy_dir * 0.15, z_mid - 0.02),
            (0.45, 0.45, h_w - 0.02), bevel=0.014,
            col_layer=col_w, top_rgba=c_top, side_rgba=c_side, bot_rgba=c_bot,
        )
        bm_append_box(bm_dark, (bx - sx_dir * 0.33, by + sy_dir * 0.10, 0.44), (0.042, 0.38, 0.46))
        for lz in (0.30, 0.44, 0.58):
            bm_append_box(bm_light, (bx - sx_dir * 0.345, by + sy_dir * 0.10, lz), (0.018, 0.34, 0.042))
        bm_append_box(bm_red, (bx - sx_dir * 0.345, by + sy_dir * 0.10, 0.79), (0.028, 0.25, 0.046))
        # Matching armored shutter vent + vertical steel ribs + amber lock light on the orthogonal outer face!
        bm_append_box(bm_dark, (bx + sx_dir * 0.14, by - sy_dir * 0.33, 0.44), (0.36, 0.042, 0.44))
        for lz in (0.31, 0.44, 0.57):
            bm_append_box(bm_light, (bx + sx_dir * 0.14, by - sy_dir * 0.345, lz), (0.32, 0.018, 0.040))
        bm_append_box(bm_amber, (bx + sx_dir * 0.14, by - sy_dir * 0.345, 0.78), (0.20, 0.026, 0.044))
        bm_append_box(bm_trim, (bx - sx_dir * 0.15, by + sy_dir * 0.44, z_mid - 0.02), (0.38, 0.06, h_w - 0.04))
        bm_append_box(bm_trim, (bx + sx_dir * 0.44, by - sy_dir * 0.15, z_mid - 0.02), (0.06, 0.38, h_w - 0.04))
        bm_append_box(bm_hy, (bx - sx_dir * 0.335, by, 0.068), (0.024, 0.80, 0.056))
        bm_append_box(bm_hy, (bx + sx_dir * 0.10, by - sy_dir * 0.335, 0.068), (0.60, 0.024, 0.056))

    objs.append(bm_to_obj(bm_wall, "Bulkheads_ArmorWalls", mats["armor_vcol"]))
    objs.append(bm_to_obj(bm_trim, "Bulkheads_SteelTrim", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_light, "Bulkheads_SteelCoping", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "Bulkheads_DarkDetails", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_amber, "Bulkheads_AmberLights", mats["glow_amber"]))
    objs.append(bm_to_obj(bm_red, "Bulkheads_RedBeacons", mats["glow_red"]))
    objs.append(bm_to_obj(bm_hy, "Bulkheads_HazardTrim", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# 6. 2 Hero-Scale Overturned Armored Security Riot Vans ((3,5) and (10,4))
# ---------------------------------------------------------------------------

def build_overturned_riot_vans(mats):
    """
    2 hero-scale chunky overturned SWAT armored prison transport vans on
    blocking tiles (3,5) (tipped dramatically onto its side) and (10,4)
    (flipped onto its roof with 4 massive rubber tires & bright steel chassis
    rails/axles/differential facing skyward!).
    Centered cleanly around their own centroid BEFORE rotation so zero
    accidental shrink occurs — bold, massive silhouette filling each 1x1 tile!
    """
    objs = []
    bm_hull = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_steel = bmesh.new()
    bm_tire = bmesh.new()
    bm_red = bmesh.new()
    bm_blue = bmesh.new()
    bm_white = bmesh.new()
    bm_hy = bmesh.new()

    z_gnd = elev_z(0)

    # Remember rot_deg(pitch, roll, yaw): pitch rotates around +X (van's lengthwise axis -> rolls van onto side/roof!),
    # roll rotates around +Y (nose up/down tilt), yaw rotates around +Z (compass heading in XY plane)!
    van_configs = [
        # West van at (3,5): rolled 82 deg onto its side around lengthwise X, yawed 14 deg (concept art left van!)
        (3, 5,   14.0,  82.0,  4.0),
        # East van at (10,4): flipped 168 deg upside-down onto roof around lengthwise X, yawed -76 deg (concept art right van!)
        (10, 4, -76.0, 168.0, -5.0),
    ]

    for gx, gy, yaw_d, side_roll_d, nose_tilt_d in van_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rot_van = rot_deg(pitch=side_roll_d, roll=nose_tilt_d, yaw=yaw_d)

        local_parts = [
            (bm_hull, bmesh.new()),
            (bm_dark, bmesh.new()),
            (bm_glass, bmesh.new()),
            (bm_steel, bmesh.new()),
            (bm_tire, bmesh.new()),
            (bm_red, bmesh.new()),
            (bm_blue, bmesh.new()),
            (bm_white, bmesh.new()),
            (bm_hy, bmesh.new()),
        ]
        lhull, ldark, lglass, lsteel, ltire, lred, lblue, lwhite, lhy = [p[1] for p in local_parts]

        # Massive armored SWAT prison transport body (length 0.92, width 0.48, height 0.52)
        bm_append_box(lhull, (-0.11, 0.0, 0.315), (0.64, 0.46, 0.36), bevel=0.022)
        bm_append_box(lhull, (0.24, 0.0, 0.325), (0.20, 0.44, 0.32), bevel=0.018)
        bm_append_box(lhull, (0.37, 0.0, 0.242), (0.19, 0.42, 0.19), bevel=0.015)

        # Side armor rub-rails, roof tactical rails & armored fender flares
        for sy in (-1.0, 1.0):
            bm_append_box(ldark, (-0.06, sy * 0.238, 0.225), (0.76, 0.030, 0.058))
            bm_append_box(lsteel, (-0.10, sy * 0.242, 0.455), (0.58, 0.024, 0.030))
            for wx in (-0.26, 0.26):
                bm_append_box(ldark, (wx, sy * 0.244, 0.20), (0.26, 0.044, 0.072))
        bm_append_box(ldark, (-0.18, 0.0, 0.500), (0.26, 0.26, 0.034))
        bm_append_box(lsteel, (-0.18, 0.0, 0.520), (0.21, 0.21, 0.020))

        # Heavy bright-steel front bullbar bumper + hazard stripe + radiator grille + headlights
        bm_append_box(lsteel, (0.475, 0.0, 0.18), (0.056, 0.45, 0.090), bevel=0.008)
        bm_append_box(lhy, (0.502, 0.0, 0.18), (0.018, 0.35, 0.042))
        bm_append_box(ldark, (0.468, 0.0, 0.265), (0.034, 0.26, 0.088))
        for sy in (-0.15, 0.15):
            bm_append_box(lwhite, (0.468, sy, 0.265), (0.026, 0.066, 0.050))

        # Recessed armored windshield + steel cage bars
        bm_append_box(lglass, (0.315, 0.0, 0.392), (0.055, 0.36, 0.13), rot_deg(roll=18.0))
        for wy in (-0.11, 0.0, 0.11):
            bm_append_box(lsteel, (0.342, wy, 0.392), (0.018, 0.018, 0.135), rot_deg(roll=18.0))

        # Side armored gun-port slits & cab windows
        for sy in (-1.0, 1.0):
            bm_append_box(lglass, (0.22, sy * 0.224, 0.382), (0.14, 0.024, 0.105))
            for px in (-0.27, -0.05):
                bm_append_box(lglass, (px, sy * 0.234, 0.388), (0.14, 0.024, 0.068))
                bm_append_box(lsteel, (px, sy * 0.244, 0.388), (0.14, 0.014, 0.016))

        # Rear double armored doors + heavy lock bar + red tail lights
        bm_append_box(ldark, (-0.435, 0.0, 0.315), (0.028, 0.39, 0.30))
        bm_append_box(lsteel, (-0.448, 0.0, 0.315), (0.018, 0.024, 0.28))
        for sy in (-0.18, 0.18):
            bm_append_box(lred, (-0.444, sy, 0.215), (0.024, 0.054, 0.062))

        # Detailed Bright Steel Underside Chassis Frame (super readable when flipped!)
        for sy in (-0.128, 0.128):
            bm_append_box(lsteel, (0.0, sy, 0.122), (0.84, 0.048, 0.056))
        for cx_bar in (-0.26, 0.0, 0.26):
            bm_append_box(ldark, (cx_bar, 0.0, 0.124), (0.058, 0.29, 0.046))
        bm_append_box(lsteel, (0.0, 0.0, 0.110), (0.56, 0.034, 0.034))
        bm_append_cyl(lsteel, (-0.26, 0.0, 0.118), 0.055, 0.055, 0.095, rot_deg(pitch=90.0), segs=10)
        bm_append_cyl(lsteel, (-0.06, -0.070, 0.104), 0.036, 0.036, 0.27, rot_deg(roll=90.0), segs=8)

        # Front & Rear Steel Axles + 4 HUGE Chunky Rubber SWAT Tires & Bright Steel Rims
        for wx in (-0.26, 0.26):
            bm_append_cyl(lsteel, (wx, 0.0, 0.122), 0.030, 0.030, 0.48, rot_deg(pitch=90.0), segs=8)
            for sy in (-1.0, 1.0):
                wy = sy * 0.232
                bm_append_cyl(ltire, (wx, wy, 0.122), 0.122, 0.122, 0.098, rot_deg(pitch=90.0), segs=14)
                bm_append_cyl(lsteel, (wx, wy + sy * 0.012, 0.122), 0.066, 0.066, 0.088, rot_deg(pitch=90.0), segs=10)

        # Vivid Emergency Police Roof Lightbar (glowing Red + Blue flashers!)
        bm_append_box(ldark, (0.16, 0.0, 0.510), (0.095, 0.34, 0.040))
        bm_append_box(lred, (0.16, -0.10, 0.538), (0.086, 0.142, 0.044), bevel=0.006)
        bm_append_box(lblue, (0.16, 0.10, 0.538), (0.086, 0.142, 0.044), bevel=0.006)

        # CRITICAL: Center van around its own bounding-box midpoint BEFORE rotating so
        # flipping onto side/roof keeps it dead-centered with ZERO unwanted shrinking!
        xs = [v.co.x for _, lbm in local_parts for v in lbm.verts]
        ys = [v.co.y for _, lbm in local_parts for v in lbm.verts]
        zs = [v.co.z for _, lbm in local_parts for v in lbm.verts]
        mid_local = Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5))

        xf_rot = rot_van.to_4x4() @ Matrix.Translation(-mid_local)
        min_z = 1e9
        max_abs_x = 0.0
        max_abs_y = 0.0
        for _, lbm in local_parts:
            bmesh.ops.transform(lbm, matrix=xf_rot, verts=lbm.verts)
            for v in lbm.verts:
                if v.co.z < min_z:
                    min_z = v.co.z
                if abs(v.co.x) > max_abs_x:
                    max_abs_x = abs(v.co.x)
                if abs(v.co.y) > max_abs_y:
                    max_abs_y = abs(v.co.y)

        max_xy = max(max_abs_x, max_abs_y)
        sc = min(1.0, 0.478 / max_xy) if max_xy > 0.478 else 1.0
        shift = Vector((bx, by, z_gnd - min_z * sc))
        xf_final = Matrix.Translation(shift) @ Matrix.Diagonal((sc, sc, sc, 1.0))

        for dst_bm, lbm in local_parts:
            bmesh.ops.transform(lbm, matrix=xf_final, verts=lbm.verts)
            vmap = [dst_bm.verts.new(v.co) for v in lbm.verts]
            for f in lbm.faces:
                dst_bm.faces.new([vmap[v.index] for v in f.verts])
            lbm.free()

    objs.append(bm_to_obj(bm_hull, "RiotVans_Hull", mats["van_hull"]))
    objs.append(bm_to_obj(bm_dark, "RiotVans_ArmorTrim", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_glass, "RiotVans_Windshields", mats["van_glass"]))
    objs.append(bm_to_obj(bm_steel, "RiotVans_Chassis", mats["steel_light"]))
    objs.append(bm_to_obj(bm_tire, "RiotVans_Tires", mats["rubber"], smooth=True))
    objs.append(bm_to_obj(bm_red, "RiotVans_FlasherRed", mats["glow_red"]))
    objs.append(bm_to_obj(bm_blue, "RiotVans_FlasherBlue", mats["glow_blue"]))
    objs.append(bm_to_obj(bm_white, "RiotVans_Headlights", mats["glow_white"]))
    objs.append(bm_to_obj(bm_hy, "RiotVans_HazardTrim", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 10 Hindering Cover Tiles (Chunky Rim-Clustered Riot Shields & Crates)
# ---------------------------------------------------------------------------

def build_hindering_barricades(mats):
    """
    All 10 hindering tiles:
      [(5,4),(8,5),(5,5),(8,4),(2,2),(11,7),(2,7),(11,2),(6,1),(7,8)]
    Chunky weathered-concrete & steel angled riot-shield barricades + twin
    stacked hazard-striped containment crates clustered strictly on the outer
    rim & corners (z <= 0.32 above floor, keeping tile center cleanly open for minis!).
    """
    objs = []
    bm_conc = bmesh.new()
    bm_steel = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_crate = bmesh.new()
    bm_hy = bmesh.new()

    z_gnd = elev_z(0)

    def add_riot_barricade(cx, cy, yaw_deg, length=0.66, height=0.31):
        """Chunky heavy sloped armored riot-shield barricade (local +Y = outward front)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_conc, (cx, cy, z_gnd + 0.048), (length, 0.14, 0.095), rm, bevel=0.010)
        p_mid = Vector((cx, cy, z_gnd + height * 0.56)) + rm @ Vector((0.0, -0.008, 0.0))
        bm_append_box(bm_conc, p_mid, (length - 0.02, 0.082, height - 0.045), rm @ rot_deg(pitch=-14.0), bevel=0.010)
        p_top = Vector((cx, cy, z_gnd + height)) + rm @ Vector((0.0, -0.034, 0.0))
        bm_append_box(bm_light, p_top, (length - 0.01, 0.086, 0.034), rm, bevel=0.006)
        p_slit = Vector((cx, cy, z_gnd + height * 0.72)) + rm @ Vector((0.0, 0.016, 0.0))
        bm_append_box(bm_dark, p_slit, (length * 0.46, 0.048, 0.048), rm @ rot_deg(pitch=-14.0))
        for rx in (-length * 0.32, length * 0.32):
            p_rib = Vector((cx, cy, z_gnd + height * 0.44)) + rm @ Vector((rx, -0.046, 0.0))
            bm_append_box(bm_steel, p_rib, (0.052, 0.082, height * 0.78), rm)
        p_hz = Vector((cx, cy, z_gnd + 0.105)) + rm @ Vector((0.0, 0.042, 0.0))
        bm_append_box(bm_hy, p_hz, (length * 0.80, 0.018, 0.052), rm @ rot_deg(pitch=-14.0))

    def add_hazard_crate_cluster(cx, cy, yaw_deg, stacked=True):
        """Chunky armored containment crate (+ smaller ammo case stacked neatly on top, z<=0.29!)."""
        rm = rot_deg(yaw=yaw_deg)
        sx, sy, sz = 0.19, 0.16, 0.185
        bm_append_box(bm_crate, (cx, cy, z_gnd + sz * 0.5), (sx, sy, sz), rm, bevel=0.009)
        bm_append_box(bm_light, (cx, cy, z_gnd + sz + 0.010), (sx * 1.04, sy * 1.04, 0.026), rm, bevel=0.005)
        bm_append_box(bm_hy, (cx, cy, z_gnd + sz * 0.55), (sx * 1.03, sy * 1.03, 0.042), rm)
        if stacked:
            rm2 = rot_deg(yaw=yaw_deg + 16.0)
            bm_append_box(bm_dark, (cx, cy, z_gnd + sz + 0.062), (0.122, 0.102, 0.082), rm2, bevel=0.006)
            bm_append_box(bm_hy, (cx, cy, z_gnd + sz + 0.068), (0.128, 0.042, 0.022), rm2)

    hind_layouts = [
        # Inner watchtower defensive barricade ring
        (5, 4, -0.435, -0.04,  90.0, -0.38,  0.38,  16.0, True),
        (5, 5, -0.435,  0.04,  90.0, -0.38, -0.38, -14.0, True),
        (8, 4,  0.435, -0.04, -90.0,  0.38,  0.38, -16.0, True),
        (8, 5,  0.435,  0.04, -90.0,  0.38, -0.38,  14.0, True),
        # Outer corridor tactical cover positions
        (2, 2, -0.435,  0.02,  90.0,  0.38,  0.38,  24.0, True),
        (11, 2, 0.435,  0.02, -90.0, -0.38,  0.38, -24.0, True),
        (2, 7, -0.435, -0.02,  90.0,  0.38, -0.38, -22.0, True),
        (11, 7, 0.435, -0.02, -90.0, -0.38, -0.38,  22.0, True),
        # North & South central doorway approach cover
        (6, 1,  0.02,  0.435,   0.0, -0.38, -0.38,  12.0, True),
        (7, 8, -0.02, -0.435, 180.0,  0.38,  0.38, -12.0, True),
    ]

    for gx, gy, bdx, bdy, byaw, cdx, cdy, cyaw, stacked in hind_layouts:
        bx, by = tile_xy(gx, gy, W, H)
        add_riot_barricade(bx + bdx, by + bdy, byaw, length=0.60, height=0.305)
        add_hazard_crate_cluster(bx + cdx, by + cdy, cyaw, stacked=stacked)

    # Secondary angled wing shields curving neatly along the North/South outer edges of the watchtower ring!
    corner_wings = [
        (5, 4,  0.24,  0.440,  14.0),
        (5, 5,  0.24, -0.440, 166.0),
        (8, 4, -0.24,  0.440, -14.0),
        (8, 5, -0.24, -0.440, -166.0),
    ]
    for gx, gy, wx, wy, wyaw in corner_wings:
        bx, by = tile_xy(gx, gy, W, H)
        add_riot_barricade(bx + wx, by + wy, wyaw, length=0.34, height=0.285)

    objs.append(bm_to_obj(bm_conc, "Cover_RiotBarricades", mats["concrete"]))
    objs.append(bm_to_obj(bm_steel, "Cover_BarricadeRibs", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_light, "Cover_BarricadeCaps", mats["steel_light"]))
    objs.append(bm_to_obj(bm_dark, "Cover_BarricadeDark", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_crate, "Cover_ContainmentCrates", mats["crate_steel"]))
    objs.append(bm_to_obj(bm_hy, "Cover_HazardStripes", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# Programmatic Grid Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """Verify containment cells outside grid, hindering cover <= 0.34 & rim-clustered, vans contained."""
    z_gnd = elev_z(0)
    cell_min_x = 1e9
    hind_max_z = -1e9
    hind_min_r = 1e9
    van_max_off = 0.0
    van_max_z = -1e9

    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        if o.name.startswith("Cells_"):
            for v in o.data.vertices:
                wp = mw @ v.co
                cell_min_x = min(cell_min_x, abs(wp.x))
        if o.name.startswith("Cover_"):
            for v in o.data.vertices:
                wp = mw @ v.co
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)
        if o.name.startswith("RiotVans_"):
            for v in o.data.vertices:
                wp = mw @ v.co
                van_max_z = max(van_max_z, wp.z)
                best = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in RIOT_VAN_TILES
                )
                van_max_off = max(van_max_off, best)

    print(f"[QA CHECK] Cells min |bx| = {cell_min_x:.3f} (contract > 7.020)")
    print(f"[QA CHECK] Hindering cover max Z = {hind_max_z - z_gnd:.3f} (<= 0.340), min center radius = {hind_min_r:.3f}")
    print(f"[QA CHECK] Riot vans max tile half-extent = {van_max_off:.3f} (<= 0.490), max Z = {van_max_z - z_gnd:.3f}")
    assert cell_min_x > 7.020, f"Cells intrude into playable board! min |bx| = {cell_min_x:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.330, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"
    assert van_max_off <= 0.490, f"Riot van spills outside blocking tile! {van_max_off:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_raft_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_prison_floor(mats))
    objs.extend(build_armored_frame(mats))
    objs.extend(build_containment_cells(mats))
    objs.extend(build_watchtower_and_overlooks(mats))
    objs.extend(build_interior_bulkheads(mats))
    objs.extend(build_overturned_riot_vans(mats))
    objs.extend(build_hindering_barricades(mats))

    verify_tactical_grid(objs)

    models_dir = r"D:\heroclix\public\models"
    mobile_dir = r"D:\heroclix\blender\mobile_meshes"
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\the_raft_audit.png"

    export_diorama_dual(
        "diorama_raft",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Cells_",
            "Watchtower_",
            "Overlook_",
            "Bulkheads_",
            "Cover_",
            "RiotVans_",
        ),
        mobile_max_verts=32000,
    )

    glb_path = os.path.join(models_dir, "diorama_raft.glb")
    sample_markers = [
        (6, 9, 0, "#3b82f6"),  # South corridor
        (6, 4, 1, "#f59e0b"),  # Central Watchtower top!
        (1, 4, 1, "#22c55e"),  # West security deck
        (7, 0, 0, "#ef4444"),  # North corridor
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_raft_diorama()
