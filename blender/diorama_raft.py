"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
THE RAFT: SUPER-PRISON (14x10) — High-Resolution PBR Textured Edition

Museum-grade industrial cutaway super-prison diorama built strictly to the
diorama_core.py 14x10 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
with full packed PBR Albedo + Normal + Roughness + Emissive textures:
  - Carved brushed-steel riveted prison floor & elevated decks textured via
    `raft_board_albedo/normal/rough/emissive` (exact top-down board UVs!) with
    raised diamond-tread walkways, worn yellow/black hazard corridors, scorch
    marks under riot vans & breach doorways, watchtower tactical stencils, and
    vivid glowing ruby-crimson laser light spill outside all 8 containment cells!
  - Heavy riveted armored steel walls, octagonal watchtower hull, flanking
    catwalk skirts, cutaway blast bulkheads, riot barricades, containment cell
    walls, and chamfered diorama frame textured via `raft_steel_albedo/normal/rough`
    with seamless world-space triplanar box UVs (`apply_box_uv(..., 1.4)`)!
  - Central Elevated Octagonal Armored Guard Watchtower (2x2 elev=1 at
    (6,4),(7,4),(6,5),(7,5)) with flat walkable top deck (z=0.442), glowing
    observation slits, cantilevered catwalk railings, corner floodlight pods,
    and North/South grated steel staircases with handrails.
  - West & East Elevated Security Catwalk Overlooks (elev=1 at (1,4),(1,5)
    and (12,4),(12,5)) with steel trusses, railings, lamps, and inward stairs.
  - Contiguous North & South Interior Cutaway Steel Bulkhead Walls
    ((4,2)-(5,2), (8,2)-(9,2), (4,7)-(5,7), (8,7)-(9,7)) forming a breached
    central prison wing, flanking corner blast bulkheads ((3,3),(10,6)), and
    2 hero-scale overturned SWAT armored security riot vans ((3,5),(10,4)).
  - 10 Hindering Tactical Cover tiles ((5,4),(8,5),(5,5),(8,4),(2,2),(11,7),
    (2,7),(11,2),(6,1),(7,8)) with rim-clustered angled riot-shield barricades
    and stacked hazard containment crates (z <= 0.32, tile center clear).
  - 8 Cutaway Supervillain Containment Cells along West (bx < -7.02) and East
    (bx > +7.02) rims aligned pixel-for-pixel with the floor crimson light spill
    (`by = ±1.35, ±3.65`), with translucent double-sided ruby-crimson laser
    force-field doors, glowing emitter rails, interior vents & steel bunks!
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

# ---------------------------------------------------------------------------
# Exact 14x10 Tactical Grid Contract
# ---------------------------------------------------------------------------
W = 14
H = 10

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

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
# Clean Low-Poly Architectural BMesh Builders (Crisp, Zero Bloat, UV-Ready)
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Add an exact transformed box (optionally 1-segment chamfered) into an existing BMesh."""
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
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0, 0, 0), bevel=0.0):
    """Extrude a 2D polygon [(x,y), ...] from z_bot..z_top with optional architectural chamfer."""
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
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12):
    """Add a clean faceted cylinder/cone into an existing BMesh."""
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_quad(bm, p0, p1, p2, p3):
    """Add a single crisp quad (used with double-sided translucent laser glass — zero stacked alpha!)."""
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
    """8-vertex chamfered rectangle (octagonal corners) centered at (0,0)."""
    return [
        (-hx + ch, -hy), (hx - ch, -hy),
        (hx, -hy + ch), (hx, hy - ch),
        (hx - ch, hy), (-hx + ch, hy),
        (-hx, hy - ch), (-hx, -hy + ch),
    ]


# ---------------------------------------------------------------------------
# Studio-Grade PBR Textured Materials + Crisp Sci-Fi Accent Materials
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Full high-res PBR textured board floor & elevated decks (Albedo + Normal + Roughness + Emissive!)
    mats["board"] = make_textured_pbr_mat(
        "Raft_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "raft_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "raft_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "raft_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "raft_board_emissive.jpg"),
        metallic=0.26,
        roughness=0.58,
        normal_strength=1.0,
        emission_strength=1.15,
        mobile_mat_type=5,
        mobile_hex="#4f5b6b",
    )

    # 2. Full high-res PBR riveted armored steel wall texture (triplanar box UVs, scale=1.4!)
    mats["steel_wall"] = make_textured_pbr_mat(
        "Raft_SteelWallPBR",
        albedo_path=os.path.join(TEX_DIR, "raft_steel_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "raft_steel_normal.png"),
        rough_path=os.path.join(TEX_DIR, "raft_steel_rough.jpg"),
        metallic=0.45,
        roughness=0.52,
        normal_strength=1.05,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#4c5868",
    )

    # Recessed dark steel mortar backing underneath board seam grooves
    mats["mortar"] = make_diorama_mat("Raft_Mortar", "#1d232b", roughness=0.88, metallic=0.10, mobile_mat_type=0)

    # Crisp machined & structural steel trims (high-contrast bright rails, copings, staircases & grilles!)
    mats["steel_mid"] = make_diorama_mat("Raft_SteelMid", "#7f8b99", roughness=0.48, metallic=0.38, mobile_mat_type=1)
    mats["steel_light"] = make_diorama_mat("Raft_SteelLight", "#aab5c2", roughness=0.38, metallic=0.54, mobile_mat_type=1)
    mats["dark_iron"] = make_diorama_mat("Raft_DarkIron", "#2b323c", roughness=0.68, metallic=0.32, mobile_mat_type=1)

    # Containment cell crimson-lit interior floor liner (pops warmly behind translucent laser doors!)
    mats["cell_floor_red"] = make_diorama_mat(
        "Raft_CellFloorRed",
        "#8f464e",
        roughness=0.70,
        metallic=0.16,
        emission_hex="#991b2b",
        emission_strength=0.22,
        mobile_mat_type=0,
    )

    # Tactical containment crates & riot van materials (matte-satin SWAT armor, zero shiny plastic!)
    mats["crate_steel"] = make_diorama_mat("Raft_CrateSteel", "#5f6d7d", roughness=0.72, metallic=0.18, mobile_mat_type=0)
    mats["van_hull"] = make_diorama_mat("Raft_VanHull", "#637080", roughness=0.52, metallic=0.34, mobile_mat_type=1)
    mats["van_glass"] = make_diorama_mat("Raft_VanGlass", "#192330", roughness=0.32, metallic=0.20, mobile_mat_type=0)
    mats["rubber"] = make_diorama_mat("Raft_Rubber", "#202429", roughness=0.88, metallic=0.0, mobile_mat_type=0)

    # Industrial hazard stripe paints (crisp matte safety paint)
    mats["haz_yellow"] = make_diorama_mat("Raft_HazYellow", "#eab520", roughness=0.72, metallic=0.04, mobile_mat_type=0)
    mats["haz_black"] = make_diorama_mat("Raft_HazBlack", "#1c2128", roughness=0.84, metallic=0.04, mobile_mat_type=0)

    # Vivid emissive LEDs, floodlights & security beacons
    mats["glow_cyan"] = make_diorama_mat("Raft_GlowCyan", "#38bdf8", roughness=0.22, emission_hex="#38bdf8", emission_strength=3.6, mobile_mat_type=3)
    mats["glow_red"] = make_diorama_mat("Raft_GlowRed", "#ef4444", roughness=0.22, emission_hex="#ff2e2e", emission_strength=4.0, mobile_mat_type=3)
    mats["glow_blue"] = make_diorama_mat("Raft_GlowBlue", "#3b82f6", roughness=0.22, emission_hex="#3b82f6", emission_strength=4.6, mobile_mat_type=3)
    mats["glow_white"] = make_diorama_mat("Raft_GlowWhite", "#f0f9ff", roughness=0.18, emission_hex="#e0f4ff", emission_strength=5.2, mobile_mat_type=3)
    mats["glow_amber"] = make_diorama_mat("Raft_GlowAmber", "#f59e0b", roughness=0.22, emission_hex="#fbbf24", emission_strength=3.2, mobile_mat_type=3)

    # Translucent glowing double-sided ruby-crimson laser force-field doors!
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
# 1. Carved PBR Brushed-Steel Prison Floor + Elevated Decks (14x10 Exact Grid)
# ---------------------------------------------------------------------------

def build_prison_floor(mats):
    rng = random.Random(105)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            is_watch = (gx, gy) in WATCHTOWER_TILES
            is_overlook = (gx, gy) in (WEST_OVERLOOK_TILES + EAST_OVERLOOK_TILES)
            is_cell_corridor = (gx in (0, W - 1))
            is_near_van = (gx, gy) in ((3, 5), (10, 4))

            # Vertex colors still feed Mobile WebGL2 smoothly alongside mobile_mat_type=5/7,
            # while Desktop GLB renders full high-res raft_board_* + raft_steel_* PBR maps!
            if is_watch:
                base_hex = "#617082"
                delta = rng.uniform(-0.015, 0.020)
                top_srgb = hex_vary(base_hex, delta=delta)
                side_srgb = hex_vary("#4c5868", delta=delta * 0.5)
                zt = elev_z(1)
                zb = -0.02
            elif is_overlook:
                base_hex = "#5a6879"
                delta = rng.uniform(-0.015, 0.020)
                top_srgb = hex_vary(base_hex, delta=delta)
                side_srgb = hex_vary("#4c5868", delta=delta * 0.5)
                zt = elev_z(1)
                zb = -0.02
            else:
                if is_cell_corridor and (1 <= gy <= 8):
                    base_hex = "#6a525b"
                elif is_near_van:
                    base_hex = "#48515c"
                else:
                    base_hex = "#525f70"
                checker = 0.020 if ((gx + gy) % 2 == 0) else -0.018
                delta = checker + rng.uniform(-0.020, 0.020)
                top_srgb = hex_vary(base_hex, delta=delta)
                side_srgb = hex_vary("#465261", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.055

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.030 if not is_elev else 0.024,
                "bevel_z": 0.018,
                "shrink": 0.010,
            }

    objs = []
    # Slot 0 = mats["board"] (planar board UVs!), Slot 1 = mats["steel_wall"] (triplanar box UVs scale=1.4!)
    floor_obj = build_carved_board_surface(
        "Floor_SteelGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["steel_wall"],
        wall_uv_scale=1.4,
    )
    objs.append(floor_obj)

    # Solid dark steel mortar under-deck so panel seam grooves stay crisp & sealed
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.045), (W + 0.06, H + 0.06, 0.055))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Museum-Grade Chamfered Armored Diorama Frame + Cyan/Red LEDs + Hazard Trim
# ---------------------------------------------------------------------------

def build_armored_frame(mats):
    """
    Chamfered octagonal-corner armored steel diorama slab (`mat_steel_wall` with
    box UVs scale=1.4!) surrounding the 14x10 board, accented with alternating
    electric-cyan & alert-red recessed LED bars and yellow/black diagonal hazard trim.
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

    # Main chamfered monolithic armored plinth base (z = -0.38 .. -0.065)
    pts_outer = chamfer_rect_pts(ox, oy, ch)
    bm_append_prism(bm_armor, pts_outer, SLAB_BOT_Z, -0.065, bevel=0.020)

    # Raised upper beveled perimeter armor decks surrounding the 14x10 playable floor
    # (trim E/W Y-span cleanly to [-hh, +hh] so corners never overlap N/S decks!)
    bm_append_box(bm_armor, (0.0, hh + rim_ns * 0.48, -0.035), (2.0 * (ox - ch * 0.62), rim_ns * 0.96, 0.11), bevel=0.016)
    bm_append_box(bm_armor, (0.0, -(hh + rim_ns * 0.48), -0.035), (2.0 * (ox - ch * 0.62), rim_ns * 0.96, 0.11), bevel=0.016)
    bm_append_box(bm_armor, (-(hw + rim_ew * 0.49), 0.0, -0.035), (rim_ew * 0.98, 2.0 * hh, 0.11), bevel=0.016)
    bm_append_box(bm_armor, (hw + rim_ew * 0.49, 0.0, -0.035), (rim_ew * 0.98, 2.0 * hh, 0.11), bevel=0.016)

    # 4 heavy chamfered armored corner bolsters (top z=+0.044, cleanly separated from deck +0.020 & LEDs +0.054)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (ox - ch * 0.60)
            cy = sy * (oy - ch * 0.60)
            yaw = 45.0 if (sx * sy < 0) else -45.0
            bm_append_box(bm_armor, (cx, cy, -0.026), (0.72, 0.40, 0.140), rot_deg(yaw=yaw), bevel=0.018)

    # Structural armor bolster ribs along all 4 outer frame rails (top z=+0.068, >=14mm proud of LED bars +0.054)
    for side_y in (-1.0, 1.0):
        for rx in (-5.0, -2.75, 0.0, 2.75, 5.0):
            bm_append_box(bm_armor, (rx, side_y * (oy - 0.15), 0.034), (0.15, 0.22, 0.068), bevel=0.008)
    for side_x in (-1.0, 1.0):
        for ry in (-3.65, -1.35, 1.35, 3.65):
            bm_append_box(bm_armor, (side_x * (ox - 0.15), ry, 0.034), (0.22, 0.15, 0.068), bevel=0.008)

    objs.append(bm_to_obj(bm_armor, "Frame_ArmorSlab", mats["steel_wall"], box_uv_scale=1.4))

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
        bm_append_box(bm_chan, (0.0, ly, 0.024), (2.0 * (ox - ch - 0.24), 0.105, 0.024))
        for cx, length, kind in ns_segments:
            target = bm_cyan if kind == "cyan" else bm_red
            bm_append_box(target, (cx, ly, 0.042), (length, 0.066, 0.024), bevel=0.006)
            bm_append_box(target, (cx, sy * (oy + 0.004), -0.14), (length * 0.92, 0.024, 0.044))

    ew_segments = [
        (-3.55, 1.48, "cyan"),
        (-1.65, 0.68, "red"),
        (0.00, 1.28, "cyan"),
        (1.65, 0.68, "red"),
        (3.55, 1.48, "cyan"),
    ]
    for sx in (-1.0, 1.0):
        lx = sx * (ox - 0.13)
        bm_append_box(bm_chan, (lx, 0.0, 0.024), (0.105, 2.0 * (oy - ch - 0.24), 0.024))
        for cy, length, kind in ew_segments:
            target = bm_cyan if kind == "cyan" else bm_red
            bm_append_box(target, (lx, cy, 0.042), (0.066, length, 0.024), bevel=0.006)
            bm_append_box(target, (sx * (ox + 0.004), cy, -0.14), (0.024, length * 0.92, 0.044))

    # Corner alert-red indicator pods on the 4 chamfered bolsters (channel top +0.062, LED top +0.076)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx = sx * (ox - ch * 0.54)
            cy = sy * (oy - ch * 0.54)
            yaw = 45.0 if (sx * sy < 0) else -45.0
            bm_append_box(bm_chan, (cx, cy, 0.050), (0.35, 0.115, 0.024), rot_deg(yaw=yaw))
            bm_append_box(bm_red, (cx, cy, 0.066), (0.27, 0.066, 0.020), rot_deg(yaw=yaw), bevel=0.005)

    objs.append(bm_to_obj(bm_chan, "Frame_LedChannels", mats["dark_iron"]))
    objs.append(bm_to_obj(bm_cyan, "Frame_LedCyan", mats["glow_cyan"]))
    objs.append(bm_to_obj(bm_red, "Frame_LedRed", mats["glow_red"]))

    # --- Crisp Yellow & Black Diagonal Hazard Outer Rim Stripes ---
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()

    stripe_pitch = 0.28
    n_stripes = int((W - 0.2) / stripe_pitch)
    start_x = -(n_stripes - 1) * stripe_pitch * 0.5
    for sy in (-1.0, 1.0):
        hy_c = sy * (hh + 0.095)
        # Black base top +0.034 (14mm proud of Frame_ArmorSlab deck +0.020); yellow stripes top +0.046 (12mm proud of black)
        bm_append_box(bm_hb, (0.0, hy_c, 0.024), (W + 0.04, 0.165, 0.020))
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
            bm_append_prism(bm_hy, pts, 0.030, 0.046)

    # Outer side-bevel diagonal hazard plates near corners (black 16mm proud of plinth, yellow 13mm proud of black)
    for sy in (-1.0, 1.0):
        for bx_patch in (-5.5, 5.5):
            bm_append_box(bm_hb, (bx_patch, sy * (oy + 0.004), -0.265), (1.36, 0.024, 0.095))
            for k in range(-2, 3):
                px = bx_patch + k * 0.24
                bm_append_box(bm_hy, (px, sy * (oy + 0.020), -0.265), (0.105, 0.018, 0.090), rot_deg(roll=28.0 * sy))
    for sx in (-1.0, 1.0):
        for by_patch in (-3.2, 3.2):
            bm_append_box(bm_hb, (sx * (ox + 0.004), by_patch, -0.265), (0.024, 1.36, 0.095))
            for k in range(-2, 3):
                py = by_patch + k * 0.24
                bm_append_box(bm_hy, (sx * (ox + 0.020), py, -0.265), (0.018, 0.105, 0.090), rot_deg(pitch=28.0 * sx))

    objs.append(bm_to_obj(bm_hb, "Frame_HazardBlack", mats["haz_black"]))
    objs.append(bm_to_obj(bm_hy, "Frame_HazardYellow", mats["haz_yellow"]))
    return objs


# ---------------------------------------------------------------------------
# 3. 8 Cutaway Supervillain Containment Cells (Aligned to Board Laser Spill!)
# ---------------------------------------------------------------------------

def build_containment_cells(mats):
    """
    4 cutaway supervillain containment cells along West rim (bx < -7.02) and
    4 along East rim (bx > +7.02), centered at by = [-3.65, -1.35, +1.35, +3.65]
    to align PIXEL-FOR-PIXEL with the glowing ruby-crimson light spill in
    `raft_board_albedo.jpg` & `raft_board_emissive.jpg`!
      - Riveted PBR armored steel walls & dividers (`mat_steel_wall`, box UVs 1.4)
      - Warm crimson-lit interior floor liners + louvered wall vents + steel bunks
      - Double-sided translucent ruby-crimson laser force-field doors framed by
        bright glowing crimson emitter rails & horizontal laser filaments!
    """
    objs = []
    bm_wall = bmesh.new()
    bm_cfloor = bmesh.new()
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

    # Exact cell doorway centers matching diorama_textures.py cell_y_centers=[1.35,3.65,6.35,8.65] -> by=±3.65, ±1.35!
    # 4 equal 2.30-wide cell bays separated by a central heavy armored security pier at by=0.0 (-0.20..+0.20)!
    cell_ys = [-3.65, -1.35, 1.35, 3.65]
    div_specs = [
        (-4.80, 0.16),
        (-2.50, 0.16),
        ( 0.00, 0.40),  # central armored wing pier between South 2 cells & North 2 cells!
        ( 2.50, 0.16),
        ( 4.80, 0.16),
    ]

    for side_sign in (-1.0, 1.0):
        # Strictly outside playable |x| = 7.00 (innermost trim/keypad stays >= 7.035!)
        x_front = side_sign * 7.11
        x_laser = side_sign * 7.130
        x_back = side_sign * 7.68
        x_mid = (x_front + x_back) * 0.5
        cell_depth = abs(x_back - x_front)  # 0.57

        # Continuous PBR riveted armored back wall spanning all 4 cells (|x| in [7.615, 7.745])
        bm_append_box(bm_wall, (x_back, 0.0, z_mid), (0.13, 9.76, h_wall), bevel=0.012)
        bm_append_box(bm_light, (x_back, 0.0, z_top + 0.022), (0.175, 9.80, 0.048), bevel=0.008)

        # Exterior vertical structural armor ribs along back wall
        for ry in [-4.80, -3.65, -2.50, -1.35, 0.0, 1.35, 2.50, 3.65, 4.80]:
            bm_append_box(bm_wall, (x_back + side_sign * 0.072, ry, z_mid), (0.06, 0.14, h_wall - 0.02), bevel=0.008)

        # Divider bulkheads + central security pier (trimmed cleanly to |x| in [7.060, 7.615] — zero overlap with back wall!)
        x_div = side_sign * 7.3375
        x_div_cop = side_sign * 7.3175
        for di, (dy, dt) in enumerate(div_specs):
            is_end = (di == 0 or di == len(div_specs) - 1)
            bm_append_box(bm_wall, (x_div, dy, z_mid), (0.555, dt, h_wall), bevel=0.012)
            bm_append_box(bm_light, (x_div_cop, dy, z_top + 0.022), (0.545, dt + 0.020, 0.048), bevel=0.008)
            if is_end:
                end_dir = -1.0 if di == 0 else 1.0
                bm_append_box(bm_wall, (x_mid, dy + end_dir * (dt * 0.5 + 0.015), z_mid), (0.14, 0.055, h_wall - 0.04), bevel=0.006)
            if abs(dy) < 0.01:
                # Central security pier vertical control console & glowing cyan status bar facing arena
                bm_append_box(bm_dark, (x_front - side_sign * 0.048, 0.0, 0.52), (0.024, 0.24, 0.34))
                bm_append_box(bm_cyan_dot, (x_front - side_sign * 0.064, 0.0, 0.60), (0.020, 0.16, 0.065))
                bm_append_box(bm_emit, (x_front - side_sign * 0.064, 0.0, 0.45), (0.020, 0.16, 0.045))

        # 4 Individual Containment Cells
        for cy in cell_ys:
            # Crimson-lit interior cell floor liner so interior depth shines vividly behind the laser door
            bm_append_box(bm_cfloor, (x_mid, cy, z_base + 0.016), (cell_depth - 0.06, 2.12, 0.032))

            # Recessed interior back wall vent grille with bright steel louvers
            x_in_back = x_back - side_sign * 0.072
            bm_append_box(bm_dark, (x_in_back, cy, z_base + 0.20), (0.036, 1.06, 0.26))
            for sl in (-0.36, -0.18, 0.0, 0.18, 0.36):
                bm_append_box(bm_light, (x_in_back - side_sign * 0.020, cy + sl, z_base + 0.20), (0.020, 0.038, 0.22))
            bm_append_box(bm_light, (x_in_back - side_sign * 0.016, cy, z_base + 0.58), (0.034, 2.08, 0.06))

            # Cantilevered brushed-steel prison bench along North divider inside cell
            bm_append_box(bm_light, (x_mid + side_sign * 0.04, cy + 0.84, z_base + 0.26), (0.38, 0.28, 0.06), bevel=0.006)
            bm_append_box(bm_dark, (x_mid + side_sign * 0.04, cy + 0.88, z_base + 0.13), (0.28, 0.11, 0.20))

            # Front inward-facing armored doorway pilasters (coping stepped 10mm below divider coping — zero overlap!)
            for py_sign in (-1.0, 1.0):
                py = cy + py_sign * 0.90
                bm_append_box(bm_wall, (x_front, py, z_mid - 0.006), (0.10, 0.34, h_wall - 0.012), bevel=0.010)
                bm_append_box(bm_light, (x_front, py, z_top + 0.012), (0.135, 0.32, 0.044), bevel=0.006)
                # Dark emitter jamb strictly between pilaster & crimson emitter rail (zero Y overlap!)
                ey_dark = cy + py_sign * 0.716
                ey_emit = cy + py_sign * 0.692
                bm_append_box(bm_dark, (x_laser, ey_dark, z_mid), (0.056, 0.026, h_wall - 0.04))
                bm_append_box(bm_emit, (x_laser, ey_emit, z_mid), (0.032, 0.022, h_wall - 0.06))

            # Glowing security lock keypad panel on South pilaster facing into arena (14mm proud of dark pad!)
            bm_append_box(bm_dark, (x_front - side_sign * 0.048, cy - 0.90, 0.56), (0.024, 0.13, 0.22))
            bm_append_box(bm_emit, (x_front - side_sign * 0.064, cy - 0.90, 0.62), (0.020, 0.075, 0.045))
            bm_append_box(bm_cyan_dot, (x_front - side_sign * 0.064, cy - 0.90, 0.51), (0.020, 0.075, 0.060))

            # Bottom threshold emitter bar + top glowing crimson laser header beam (16mm proud of laser pane!)
            bm_append_box(bm_dark, (x_laser, cy, z_base + 0.025), (0.065, 1.36, 0.045))
            bm_append_box(bm_emit, (x_laser, cy, z_base + 0.055), (0.032, 1.36, 0.026))
            bm_append_box(bm_emit, (x_laser, cy, z_top - 0.024), (0.032, 1.36, 0.026))

            # 3 fine horizontal crimson laser scanlines (8mm proud of laser pane, strictly inside vertical halo strips!)
            for lz in (0.28, 0.52, 0.76):
                bm_append_box(bm_emit, (x_laser, cy, lz), (0.016, 1.24, 0.008))

            # Translucent double-sided ruby-crimson laser force-field pane (strictly inside emitter rails!)
            y0, y1 = cy - 0.680, cy + 0.680
            z0, z1 = z_base + 0.068, z_top - 0.037
            if side_sign < 0:
                bm_append_quad(bm_laser, (x_laser, y0, z0), (x_laser, y1, z0), (x_laser, y1, z1), (x_laser, y0, z1))
            else:
                bm_append_quad(bm_laser, (x_laser, y1, z0), (x_laser, y0, z0), (x_laser, y0, z1), (x_laser, y1, z1))

            # Translucent glowing energy halo rim strips (10mm inward of laser pane, zero corner overlap!)
            x_h = x_laser - side_sign * 0.010
            for ey_s in (-1.0, 1.0):
                ya = cy + ey_s * 0.625
                yb = cy + ey_s * 0.680
                if ya > yb:
                    ya, yb = yb, ya
                bm_append_quad(bm_ledge, (x_h, ya, z0), (x_h, yb, z0), (x_h, yb, z1), (x_h, ya, z1))
            bm_append_quad(bm_ledge, (x_h, cy - 0.625, z0), (x_h, cy + 0.625, z0), (x_h, cy + 0.625, z0 + 0.075), (x_h, cy - 0.625, z0 + 0.075))

    objs.append(bm_to_obj(bm_wall, "Cells_ArmorWalls", mats["steel_wall"], box_uv_scale=1.4))
    objs.append(bm_to_obj(bm_cfloor, "Cells_InteriorFloors", mats["cell_floor_red"]))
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
        * Completely flat walkable PBR-textured top deck at z = 0.442 displaying the
          diamond-tread deck + tactical circular crosshair stencil!
        * Riveted PBR steel octagonal armored bunker hull (`mat_steel_wall`, box UVs 1.4)
          with corner buttresses, glowing cyan/amber observation slits & cantilever struts
        * Crisp octagonal riveted catwalk railings + 4 glowing cool-white corner floodlights
        * North & South steel grated staircases with inclined handrails
    - West & East Elevated Security Catwalk Overlooks ((1,4),(1,5) & (12,4),(12,5)):
        * Riveted PBR steel skirts, I-beam corner posts, safety railings, guard lamps & stairs
    """
    objs = []
    z_deck = elev_z(1)     # 0.442
    z_gnd = elev_z(0)      # -0.008

    bm_armor = bmesh.new()
    bm_rail = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_lamp = bmesh.new()
    bm_cyan = bmesh.new()
    bm_amber = bmesh.new()
    bm_hy = bmesh.new()

    # ---- A. CENTRAL OCTAGONAL WATCHTOWER UNDERSTRUCTURE ----
    oct_base = chamfer_rect_pts(1.04, 1.04, 0.28)
    oct_core = chamfer_rect_pts(0.97, 0.97, 0.25)
    bm_append_prism(bm_armor, oct_base, z_gnd, 0.11, bevel=0.012)
    bm_append_prism(bm_armor, oct_core, 0.09, z_deck - 0.056, bevel=0.010)

    # Cantilevered octagonal upper deck fascia collar & bright trim ring (strictly >=12mm below stairs 0.434 & deck 0.442!)
    oct_lip = chamfer_rect_pts(1.055, 1.055, 0.27)
    bm_append_prism(bm_armor, oct_lip, z_deck - 0.088, z_deck - 0.034, bevel=0.010)
    oct_trim = chamfer_rect_pts(1.072, 1.072, 0.275)
    bm_append_prism(bm_light, oct_trim, z_deck - 0.044, z_deck - 0.020)

    # Heavy angled corner armor buttresses + cantilevered underside diagonal struts
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bx_c = sx * 0.89
            by_c = sy * 0.89
            yaw = 45.0 if (sx * sy < 0) else -45.0
            bm_append_box(bm_armor, (bx_c, by_c, 0.185), (0.35, 0.155, 0.37), rot_deg(yaw=yaw), bevel=0.010)
            bm_append_box(bm_light, (sx * 0.935, sy * 0.935, 0.34), (0.085, 0.17, 0.13), rot_deg(pitch=28.0 * sy, yaw=yaw))

    # Recessed horizontal armored observation slit windows + bright steel bunker ribs (>=10mm clear of Floor_SteelGrid 0.995!)
    for sx in (-1.0, 1.0):
        bm_append_box(bm_dark, (sx * 1.002, 0.0, 0.245), (0.024, 1.18, 0.120))
        bm_append_box(bm_cyan, (sx * 1.018, 0.0, 0.245), (0.020, 1.08, 0.052))
        for my in (-0.36, 0.0, 0.36):
            bm_append_box(bm_light, (sx * 1.030, my, 0.245), (0.024, 0.048, 0.132))
        for ry in (-0.58, 0.0, 0.58):
            bm_append_box(bm_rail, (sx * 1.018, ry, 0.171), (0.076, 0.082, 0.358), bevel=0.006)
        bm_append_box(bm_hy, (sx * 1.058, 0.0, 0.055), (0.018, 1.18, 0.045))

    for sy in (-1.0, 1.0):
        for rx in (-0.65, -0.44, 0.44, 0.65):
            bm_append_box(bm_rail, (rx, sy * 1.018, 0.171), (0.075, 0.076, 0.358), bevel=0.006)
        for rx in (-0.54, 0.54):
            bm_append_box(bm_dark, (rx, sy * 1.002, 0.245), (0.19, 0.024, 0.10))
            bm_append_box(bm_amber, (rx, sy * 1.018, 0.245), (0.13, 0.020, 0.044))

    # ---- B. OCTAGONAL CATWALK PERIMETER RAILINGS & CORNER FLOODLIGHT PODS ----
    placed_posts = set()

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
        # Span rails cleanly BETWEEN corner posts (width 0.056) with >=12mm recessed clearance from post faces!
        seg_len = max(0.02, length - 0.058)
        bm_append_box(bm_rail, (mid.x, mid.y, z0 + 0.0525), (seg_len, 0.030, 0.105), rm, bevel=0.004)
        bm_append_box(bm_light, (mid.x, mid.y, z0 + h * 0.66), (seg_len, 0.024, 0.022), rm)
        bm_append_box(bm_light, (mid.x, mid.y, z0 + h), (seg_len, 0.032, 0.030), rm, bevel=0.004)
        n_posts = max(2, int(round(length / 0.38)) + 1)
        for i in range(n_posts):
            t = i / (n_posts - 1)
            pt = v0.lerp(v1, t)
            pkey = (round(pt.x, 2), round(pt.y, 2), round(z0, 2))
            if pkey in placed_posts:
                continue
            placed_posts.add(pkey)
            bm_append_box(bm_dark, (pt.x, pt.y, z0 + (h + 0.028) * 0.5), (0.056, 0.056, h + 0.028))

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

    # 4 Armored Corner Floodlight Turret Pods on the octagonal chamfers
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            fx = sx * 0.915
            fy = sy * 0.915
            yaw = math.degrees(math.atan2(sy, sx)) + 3.0
            rad_yaw = math.radians(yaw)
            dx_f, dy_f = math.cos(rad_yaw), math.sin(rad_yaw)
            bm_append_box(bm_dark, (fx, fy, z_deck + 0.16), (0.092, 0.092, 0.32))
            bm_append_box(bm_light, (fx + dx_f * 0.042, fy + dy_f * 0.042, z_deck + 0.32), (0.17, 0.24, 0.13), rot_deg(roll=18.0, yaw=yaw), bevel=0.008)
            bm_append_box(bm_lamp, (fx + dx_f * 0.124, fy + dy_f * 0.124, z_deck + 0.315), (0.044, 0.19, 0.088), rot_deg(roll=18.0, yaw=yaw))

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
        for rx in (-0.315, 0.315):
            bm_append_box(bm_light, (rx, sy * 1.18, 0.34), (0.028, 0.48, 0.028), rot_deg(pitch=-44.0 * sy))
            bm_append_box(bm_dark, (rx, sy * 1.365, 0.10), (0.034, 0.034, 0.22))

    # ---- C. WEST & EAST SECURITY CATWALK OVERLOOKS ((1,4)-(1,5) & (12,4)-(12,5)) ----
    # Note: Floor_SteelGrid skirt walls sit at bx +/- 0.495, y = +/- 0.995 -> all exterior trim clears by >=14mm!
    for side_label, gx, inward_sign in [("West", 1, 1.0), ("East", 12, -1.0)]:
        bx, _ = tile_xy(gx, 4, W, H)
        bm_append_box(bm_armor, (bx, 0.0, 0.20), (0.92, 1.92, 0.40), bevel=0.012)
        bm_append_box(bm_light, (bx, 0.0, z_deck - 0.038), (1.03, 2.03, 0.032))
        for sx in (-0.490, 0.490):
            for sy in (-0.98, 0.0, 0.98):
                bm_append_box(bm_dark, (bx + sx, sy, 0.20), (0.104, 0.104, 0.41))
        for sx in (-0.506, 0.506):
            s_dir = 1.0 if sx > 0 else -1.0
            bm_append_box(bm_hy, (bx + sx, 0.0, 0.062), (0.018, 1.68, 0.050))
            bm_append_box(bm_dark, (bx + s_dir * 0.505, 0.0, 0.25), (0.020, 1.56, 0.14))
            bm_append_box(bm_light, (bx + s_dir * 0.522, 0.0, 0.25), (0.014, 1.44, 0.038))

        x_out = bx - inward_sign * 0.485
        x_in = bx + inward_sign * 0.485
        add_rail_segment((x_out, -0.985), (x_out, 0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_out, 0.985), (x_in, 0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_out, -0.985), (x_in, -0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_in, 0.28), (x_in, 0.985), z0=z_deck, h=0.21)
        add_rail_segment((x_in, -0.985), (x_in, -0.28), z0=z_deck, h=0.21)

        for sy in (-0.96, 0.96):
            bm_append_box(bm_dark, (x_out, sy, z_deck + 0.26), (0.085, 0.085, 0.09))
            bm_append_box(bm_lamp, (x_out + inward_sign * 0.040, sy, z_deck + 0.26), (0.030, 0.068, 0.056))

        stair_dir = '-X' if inward_sign > 0 else '+X'
        stair_x = bx + inward_sign * 0.66
        objs.extend(build_sculpted_staircase(
            f"Overlook_{side_label}_Stairs", stair_x, 0.0, z_gnd, z_deck, stair_dir,
            width=0.46, mat=mats["steel_light"], steps=5, run=0.36, side_curbs=True, curb_mat=mats["dark_iron"],
        ))
        for ry in (-0.265, 0.265):
            bm_append_box(bm_light, (stair_x, ry, 0.34), (0.44, 0.026, 0.026), rot_deg(roll=46.0 * inward_sign))
            bm_append_box(bm_dark, (bx + inward_sign * 0.835, ry, 0.10), (0.032, 0.032, 0.21))

    objs.append(bm_to_obj(bm_armor, "Watchtower_ArmorCore", mats["steel_wall"], box_uv_scale=1.4))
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
    All primary armored bulkhead slabs textured via `mat_steel_wall` + `apply_box_uv(..., 1.4)`!
    """
    objs = []
    bm_wall = bmesh.new()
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

        bm_append_box(bm_wall, (cx, cy, z_gnd + 0.085), (beam_len, wall_t + 0.14, 0.17), bevel=0.012)
        bm_append_box(bm_wall, (cx, cy, z_mid), (beam_len - 0.04, wall_t, h_w - 0.04), bevel=0.012)
        bm_append_box(bm_light, (cx - breach_sign * 0.08, cy, z_top + 0.018), (beam_len - 0.18, wall_t + 0.09, 0.058), bevel=0.008)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_trim, (cx, cy + sy * (wall_t * 0.5 + 0.016), 0.74), (beam_len - 0.14, 0.020, 0.06))

        # Heavy vertical structural I-beam buttresses along both North & South faces (buttress coping 14mm above main!)
        for rx_off in (-0.86, -0.32, 0.32, 0.86):
            bm_append_box(bm_wall, (cx + rx_off, cy, z_mid), (0.135, wall_t + 0.155, h_w - 0.01), bevel=0.010)
            bm_append_box(bm_light, (cx + rx_off, cy, z_top + 0.038), (0.155, wall_t + 0.175, 0.046), bevel=0.006)

        # Recessed Armored Security Vault Door in outer bay (stops cleanly below horizontal trim band z=0.71!)
        door_x = cx - breach_sign * 0.59
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.020), 0.40), (0.46, 0.032, 0.60))
            bm_append_box(bm_light, (door_x, cy + sy * (wall_t * 0.5 + 0.036), 0.40), (0.37, 0.024, 0.52), bevel=0.006)
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.052), 0.40), (0.32, 0.016, 0.042), rot_deg(roll=42.0))
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.056), 0.40), (0.32, 0.016, 0.042), rot_deg(roll=-42.0))
            bm_append_box(bm_dark, (door_x, cy + sy * (wall_t * 0.5 + 0.022), 0.82), (0.16, 0.036, 0.06))
            bm_append_box(bm_amber, (door_x, cy + sy * (wall_t * 0.5 + 0.044), 0.82), (0.10, 0.018, 0.034))

        # Inner bay recessed louver grille + hazard warning base stripe (trimmed cleanly between buttresses!)
        inner_x = cx + breach_sign * 0.02
        for sy in (-1.0, 1.0):
            bm_append_box(bm_dark, (inner_x, cy + sy * (wall_t * 0.5 + 0.018), 0.44), (0.44, 0.032, 0.34))
            for lz in (0.34, 0.44, 0.54):
                bm_append_box(bm_light, (inner_x, cy + sy * (wall_t * 0.5 + 0.038), lz), (0.40, 0.016, 0.036))
            bm_append_box(bm_hy, (inner_x, cy + sy * (wall_t * 0.5 + 0.078), 0.068), (0.46, 0.016, 0.054))

        # Battle-scarred breached doorway end (15mm proud of buttress half-y=0.2575; beacon 22.5mm proud!)
        bx_end = cx + breach_sign * (beam_len * 0.5 - 0.02)
        bm_append_box(bm_dark, (bx_end, cy, 0.45), (0.09, wall_t + 0.185, 0.88))
        bm_append_box(bm_wall, (bx_end + breach_sign * 0.05, cy, 0.87), (0.14, wall_t + 0.08, 0.14), rot_deg(roll=12.0 * breach_sign))
        for sy in (-1.0, 1.0):
            bm_append_box(bm_red, (bx_end - breach_sign * 0.10, cy + sy * (wall_t * 0.5 + 0.088), 0.83), (0.080, 0.024, 0.050))
        for dz, dy, pitch_a, yaw_a in [
            (0.20, -0.10, 16.0, 20.0),
            (0.48,  0.09, -18.0, -24.0),
            (0.74, -0.06, 12.0, 16.0),
        ]:
            bm_append_box(bm_wall, (bx_end + breach_sign * 0.04, cy + dy, dz), (0.11, 0.13, 0.17), rot_deg(pitch=pitch_a, yaw=yaw_a * breach_sign))
        for dx_d, dy_d, sz in [(-0.08, -0.27, 0.10), (-0.18, 0.26, 0.085), (-0.02, 0.23, 0.075), (-0.25, -0.25, 0.07)]:
            bm_append_box(bm_wall, (bx_end + breach_sign * dx_d, cy + dy_d, z_gnd + sz * 0.45), (sz * 1.25, sz * 0.92, sz * 0.78), rot_deg(yaw=38.0 * (dx_d * 10)))

    # --- FLANKING BLAST BULKHEADS at (3,3) and (10,6) ---
    flank_defs = [
        (3, 3, 1.0, -1.0),
        (10, 6, -1.0, 1.0),
    ]
    for gx, gy, sx_dir, sy_dir in flank_defs:
        bx, by = tile_xy(gx, gy, W, H)
        # Trim Leg 2 wall & coping cleanly to butt against Leg 1 (zero L-corner self-overlap!)
        bm_append_box(bm_wall, (bx - sx_dir * 0.15, by, z_mid - 0.02), (0.34, 0.88, h_w - 0.04), bevel=0.012)
        bm_append_box(bm_wall, (bx + sx_dir * 0.225, by - sy_dir * 0.15, z_mid - 0.02), (0.41, 0.34, h_w - 0.04), bevel=0.012)
        bm_append_box(bm_light, (bx - sx_dir * 0.15, by, z_top - 0.006), (0.39, 0.92, 0.056), bevel=0.008)
        bm_append_box(bm_light, (bx + sx_dir * 0.2475, by - sy_dir * 0.15, z_top - 0.006), (0.405, 0.39, 0.056), bevel=0.008)
        bm_append_box(bm_wall, (bx - sx_dir * 0.15, by - sy_dir * 0.15, z_mid - 0.02), (0.45, 0.45, h_w - 0.02), bevel=0.014)

        bm_append_box(bm_dark, (bx - sx_dir * 0.332, by + sy_dir * 0.10, 0.44), (0.036, 0.38, 0.46))
        for lz in (0.30, 0.44, 0.58):
            bm_append_box(bm_light, (bx - sx_dir * 0.354, by + sy_dir * 0.10, lz), (0.018, 0.34, 0.042))
        bm_append_box(bm_red, (bx - sx_dir * 0.345, by + sy_dir * 0.10, 0.79), (0.028, 0.25, 0.046))

        bm_append_box(bm_dark, (bx + sx_dir * 0.14, by - sy_dir * 0.332, 0.44), (0.36, 0.036, 0.44))
        for lz in (0.31, 0.44, 0.57):
            bm_append_box(bm_light, (bx + sx_dir * 0.14, by - sy_dir * 0.354, lz), (0.32, 0.018, 0.040))
        bm_append_box(bm_amber, (bx + sx_dir * 0.14, by - sy_dir * 0.345, 0.78), (0.20, 0.026, 0.044))
        bm_append_box(bm_trim, (bx - sx_dir * 0.15, by + sy_dir * 0.44, z_mid - 0.02), (0.38, 0.06, h_w - 0.07))
        bm_append_box(bm_trim, (bx + sx_dir * 0.44, by - sy_dir * 0.15, z_mid - 0.02), (0.06, 0.38, h_w - 0.07))
        bm_append_box(bm_hy, (bx - sx_dir * 0.335, by, 0.068), (0.024, 0.80, 0.056))
        bm_append_box(bm_hy, (bx + sx_dir * 0.10, by - sy_dir * 0.335, 0.068), (0.60, 0.024, 0.056))

    objs.append(bm_to_obj(bm_wall, "Bulkheads_ArmorWalls", mats["steel_wall"], box_uv_scale=1.4))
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
    blocking tiles (3,5) (tipped onto its side) and (10,4) (flipped upside down
    onto its roof showing chunky rubber tires, bright steel chassis rails,
    axles, differential, caged windshields & glowing red/blue police lightbars!).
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

    van_configs = [
        (3, 5,   14.0,  82.0,  4.0),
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

        bm_append_box(lhull, (-0.11, 0.0, 0.315), (0.64, 0.46, 0.36), bevel=0.022)
        bm_append_box(lhull, (0.24, 0.0, 0.325), (0.20, 0.44, 0.32), bevel=0.018)
        bm_append_box(lhull, (0.37, 0.0, 0.242), (0.19, 0.42, 0.19), bevel=0.015)

        for sy in (-1.0, 1.0):
            bm_append_box(ldark, (-0.06, sy * 0.238, 0.225), (0.76, 0.030, 0.058))
            bm_append_box(lsteel, (-0.10, sy * 0.242, 0.455), (0.58, 0.024, 0.030))
            for wx in (-0.26, 0.26):
                bm_append_box(ldark, (wx, sy * 0.254, 0.20), (0.26, 0.036, 0.072))
        bm_append_box(ldark, (-0.18, 0.0, 0.500), (0.26, 0.26, 0.034))
        bm_append_box(lsteel, (-0.18, 0.0, 0.520), (0.21, 0.21, 0.020))

        bm_append_box(lsteel, (0.475, 0.0, 0.18), (0.056, 0.45, 0.090), bevel=0.008)
        bm_append_box(lhy, (0.507, 0.0, 0.18), (0.018, 0.35, 0.042))
        bm_append_box(ldark, (0.468, 0.0, 0.265), (0.034, 0.26, 0.088))
        for sy in (-0.15, 0.15):
            bm_append_box(lwhite, (0.468, sy, 0.265), (0.026, 0.066, 0.050))

        bm_append_box(lglass, (0.315, 0.0, 0.392), (0.055, 0.36, 0.13), rot_deg(roll=18.0))
        for wy in (-0.11, 0.0, 0.11):
            bm_append_box(lsteel, (0.342, wy, 0.392), (0.018, 0.018, 0.135), rot_deg(roll=18.0))

        for sy in (-1.0, 1.0):
            bm_append_box(lglass, (0.22, sy * 0.224, 0.382), (0.14, 0.024, 0.105))
            for px in (-0.27, -0.05):
                bm_append_box(lglass, (px, sy * 0.234, 0.388), (0.14, 0.024, 0.068))
                bm_append_box(lsteel, (px, sy * 0.250, 0.388), (0.14, 0.014, 0.016))

        bm_append_box(ldark, (-0.435, 0.0, 0.315), (0.028, 0.39, 0.30))
        bm_append_box(lsteel, (-0.448, 0.0, 0.315), (0.018, 0.024, 0.28))
        for sy in (-0.18, 0.18):
            bm_append_box(lred, (-0.444, sy, 0.215), (0.024, 0.054, 0.062))

        for sy in (-0.128, 0.128):
            bm_append_box(lsteel, (0.0, sy, 0.122), (0.84, 0.048, 0.056))
        for cx_bar in (-0.26, 0.0, 0.26):
            bm_append_box(ldark, (cx_bar, 0.0, 0.122), (0.058, 0.29, 0.032))
        bm_append_box(lsteel, (0.0, 0.0, 0.110), (0.56, 0.034, 0.034))
        bm_append_cyl(lsteel, (-0.26, 0.0, 0.118), 0.055, 0.055, 0.095, rot_deg(pitch=90.0), segs=10)
        bm_append_cyl(lsteel, (-0.06, -0.070, 0.104), 0.036, 0.036, 0.27, rot_deg(roll=90.0), segs=8)

        for wx in (-0.26, 0.26):
            bm_append_cyl(lsteel, (wx, 0.0, 0.122), 0.030, 0.030, 0.48, rot_deg(pitch=90.0), segs=8)
            for sy in (-1.0, 1.0):
                wy = sy * 0.232
                bm_append_cyl(ltire, (wx, wy, 0.122), 0.122, 0.122, 0.098, rot_deg(pitch=90.0), segs=14)
                bm_append_cyl(lsteel, (wx, wy + sy * 0.012, 0.122), 0.066, 0.066, 0.088, rot_deg(pitch=90.0), segs=10)

        bm_append_box(ldark, (0.16, 0.0, 0.510), (0.095, 0.34, 0.040))
        bm_append_box(lred, (0.16, -0.10, 0.538), (0.086, 0.142, 0.044), bevel=0.006)
        bm_append_box(lblue, (0.16, 0.10, 0.538), (0.086, 0.142, 0.044), bevel=0.006)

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
# 7. 10 Hindering Cover Tiles (PBR Riveted Steel Riot Shields & Crates)
# ---------------------------------------------------------------------------

def build_hindering_barricades(mats):
    """
    All 10 hindering tiles:
      [(5,4),(8,5),(5,5),(8,4),(2,2),(11,7),(2,7),(11,2),(6,1),(7,8)]
    Chunky PBR riveted armored steel riot-shield barricades (`mat_steel_wall`,
    box UVs 1.4) + stacked hazard-striped containment crates clustered strictly
    on outer rim & corners (z <= 0.32 above floor, leaving tile center clear!).
    """
    objs = []
    bm_shield = bmesh.new()
    bm_steel = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_crate = bmesh.new()
    bm_hy = bmesh.new()

    z_gnd = elev_z(0)

    def add_riot_barricade(cx, cy, yaw_deg, length=0.60, height=0.305):
        """Heavy sloped riveted-steel armored riot-shield barricade (local +Y = front)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_shield, (cx, cy, z_gnd + 0.048), (length, 0.14, 0.095), rm, bevel=0.010)
        p_mid = Vector((cx, cy, z_gnd + height * 0.56)) + rm @ Vector((0.0, -0.008, 0.0))
        bm_append_box(bm_shield, p_mid, (length - 0.02, 0.082, height - 0.045), rm @ rot_deg(pitch=-14.0), bevel=0.010)
        p_top = Vector((cx, cy, z_gnd + height)) + rm @ Vector((0.0, -0.034, 0.0))
        bm_append_box(bm_light, p_top, (length - 0.01, 0.086, 0.034), rm, bevel=0.006)
        p_slit = Vector((cx, cy, z_gnd + height * 0.72)) + rm @ Vector((0.0, 0.044, 0.0))
        bm_append_box(bm_dark, p_slit, (length * 0.46, 0.036, 0.048), rm @ rot_deg(pitch=-14.0))
        for rx in (-length * 0.32, length * 0.32):
            p_rib = Vector((cx, cy, z_gnd + height * 0.44)) + rm @ Vector((rx, -0.046, 0.0))
            bm_append_box(bm_steel, p_rib, (0.052, 0.082, height * 0.78), rm)
        p_hz = Vector((cx, cy, z_gnd + 0.105)) + rm @ Vector((0.0, 0.022, 0.0))
        bm_append_box(bm_hy, p_hz, (length * 0.80, 0.024, 0.052), rm @ rot_deg(pitch=-14.0))

    def add_hazard_crate_cluster(cx, cy, yaw_deg, stacked=True):
        """Chunky armored containment crate (+ smaller ammo case stacked neatly on top, z<=0.29!)."""
        rm = rot_deg(yaw=yaw_deg)
        sx, sy, sz = 0.19, 0.16, 0.185
        bm_append_box(bm_crate, (cx, cy, z_gnd + sz * 0.5), (sx, sy, sz), rm, bevel=0.009)
        bm_append_box(bm_light, (cx, cy, z_gnd + sz + 0.013), (sx + 0.026, sy + 0.026, 0.026), rm, bevel=0.005)
        bm_append_box(bm_hy, (cx, cy, z_gnd + sz * 0.55), (sx + 0.024, sy + 0.024, 0.042), rm)
        if stacked:
            rm2 = rot_deg(yaw=yaw_deg + 16.0)
            bm_append_box(bm_dark, (cx, cy, z_gnd + sz + 0.067), (0.122, 0.102, 0.082), rm2, bevel=0.006)
            bm_append_box(bm_hy, (cx, cy, z_gnd + sz + 0.072), (0.146, 0.042, 0.022), rm2)

    hind_layouts = [
        (5, 4, -0.435, -0.04,  90.0, -0.38,  0.38,  16.0, True),
        (5, 5, -0.435,  0.04,  90.0, -0.38, -0.38, -14.0, True),
        (8, 4,  0.435, -0.04, -90.0,  0.38,  0.38, -16.0, True),
        (8, 5,  0.435,  0.04, -90.0,  0.38, -0.38,  14.0, True),
        (2, 2, -0.435,  0.02,  90.0,  0.38,  0.38,  24.0, True),
        (11, 2, 0.435,  0.02, -90.0, -0.38,  0.38, -24.0, True),
        (2, 7, -0.435, -0.02,  90.0,  0.38, -0.38, -22.0, True),
        (11, 7, 0.435, -0.02, -90.0, -0.38, -0.38,  22.0, True),
        (6, 1,  0.02,  0.435,   0.0, -0.38, -0.38,  12.0, True),
        (7, 8, -0.02, -0.435, 180.0,  0.38,  0.38, -12.0, True),
    ]

    for gx, gy, bdx, bdy, byaw, cdx, cdy, cyaw, stacked in hind_layouts:
        bx, by = tile_xy(gx, gy, W, H)
        add_riot_barricade(bx + bdx, by + bdy, byaw, length=0.60, height=0.305)
        add_hazard_crate_cluster(bx + cdx, by + cdy, cyaw, stacked=stacked)

    corner_wings = [
        (5, 4,  0.24,  0.440,  14.0),
        (5, 5,  0.24, -0.440, 166.0),
        (8, 4, -0.24,  0.440, -14.0),
        (8, 5, -0.24, -0.440, -166.0),
    ]
    for gx, gy, wx, wy, wyaw in corner_wings:
        bx, by = tile_xy(gx, gy, W, H)
        add_riot_barricade(bx + wx, by + wy, wyaw, length=0.34, height=0.285)

    objs.append(bm_to_obj(bm_shield, "Cover_RiotBarricades", mats["steel_wall"], box_uv_scale=1.4))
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
