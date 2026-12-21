"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
MIDTOWN SUBWAY & OSCORP VAULT (18x8) — High-Resolution PBR Textured Edition

Museum-grade NYC Midtown subway & breached Oscorp bio-lab diorama built strictly
to the diorama_core.py 18x8 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45)
with full packed PBR Albedo + Normal + Roughness + Emissive textures:
  - Walkable sunken double-track railway bed (y=3,4), North/South concourses
    (y=0,7), breached Oscorp lab floor (x=6..11, y=0..2), and 4 elevated NYC
    boarding platforms (24 tiles, elev=1, z=0.442) textured via
    `subway_board_albedo/normal/rough/emissive` (exact top-down board UVs!).
  - Ultra-low-profile sculpted 3D gleaming brushed-steel twin rails (z=-0.004..0.012)
    aligned pixel-for-pixel with the painted track rails along y=3,4, never
    obstructing miniature bases!
  - 4 Elevated NYC Subway Boarding Platforms (NW, NE, SW, SE) with 12 concrete
    sculpted staircases (`build_sculpted_staircase`), dark-steel anti-slip step
    nosing strips, exact endpoint-swept dark-green NYC steel pipe handrails,
    cantilevered platform coping nosings, and 8 corner riveted NYC dark-green
    steel I-beam columns (strictly clear of all tile centers!).
  - 2 Iconic Staggered Silver-Blue NYC Subway Express Train Cars spanning
    (5,3)-(8,3) and (9,4)-(12,4) with gleaming brushed stainless-aluminum fluted
    car bodies, signature MTA cobalt-blue side stripes, recessed dark-tinted
    passenger windows, 3 double sliding doors per side, rounded cab roof brow
    cowlings, glowing warm headlights/ruby taillights, amber route displays &
    MTA route bullets, wheeled bogie trucks seated directly on the 3D rails,
    and louvered roof HVAC pods!
  - 2 Breached Glowing Emerald Oscorp Bio-Lab Containment Vats on blocking tiles
    (7,1) & (10,1) with bolted cast-iron flanges, armored cage struts, blazing
    toxic-emerald serum cores + rising mutagen bubbles, translucent green
    containment glass, severed overhead copper bio-pipes, pressure consoles &
    fractured concrete blast rubble!
  - Cutaway North NYC Tiled Subway Station Back Wall (by > +4.05, textured via
    `subway_tile_albedo/normal/rough`, box UVs scale=1.4) with warm amber wall
    sconces & warm light-wash halos, NYC white-on-black enamel station signs,
    MetroCard/ticket kiosk alcoves, electrical cabinets, asymmetric jagged torn
    concrete & exposed bent-rebar breach walls, and a deep recessed Cutaway
    Breached Oscorp Bio-Lab Chamber housing 5 towering glowing emerald serum
    vats, bolted overhead copper bio-manifolds & glowing emerald computer terminal!
  - 12 Hindering Cover tiles (z <= 0.34, rim-clustered leaving centers clear):
    brushed-steel NYC turnstiles, yellow/black sawhorse barricades with amber
    warning beacons, trapezoidal concrete Jersey barriers, wheeled luggage carts,
    industrial rust/yellow/bio-hazard drums, signal boxes & concrete blast rubble!
  - Sleek dark-charcoal stepped collector diorama plinth with dual glowing
    toxic-emerald (#22c55e) & warm-amber (#f59e0b) recessed perimeter LED strip
    (South edge completely open for unobstructed tabletop visibility!).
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
# Exact 18x8 Tactical Grid Contract
# ---------------------------------------------------------------------------
W = 18
H = 8

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

NW_PLATFORM = [(2, 1), (3, 1), (4, 1), (2, 2), (3, 2), (4, 2)]
NE_PLATFORM = [(13, 1), (14, 1), (15, 1), (13, 2), (14, 2), (15, 2)]
SW_PLATFORM = [(2, 5), (3, 5), (4, 5), (2, 6), (3, 6), (4, 6)]
SE_PLATFORM = [(13, 5), (14, 5), (15, 5), (13, 6), (14, 6), (15, 6)]
ELEV_TILES = set(NW_PLATFORM + NE_PLATFORM + SW_PLATFORM + SE_PLATFORM)

NORTH_TRAIN_TILES = [(5, 3), (6, 3), (7, 3), (8, 3)]
SOUTH_TRAIN_TILES = [(9, 4), (10, 4), (11, 4), (12, 4)]
ARENA_VAT_TILES = [(7, 1), (10, 1)]
BLOCKING_TILES = set(NORTH_TRAIN_TILES + SOUTH_TRAIN_TILES + ARENA_VAT_TILES)

HINDERING_TILES = [
    (3, 3), (14, 4), (6, 2), (11, 2),
    (6, 5), (11, 5), (1, 4), (16, 3),
    (8, 6), (9, 6), (4, 0), (13, 0),
]

assert len(ELEV_TILES) == 24
assert len(BLOCKING_TILES) == 10
assert len(set(HINDERING_TILES)) == 12
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Clean Low-Poly Architectural BMesh Primitives (Zero Bloat, UV-Ready)
# ---------------------------------------------------------------------------

def bm_append_box(bm, center, size, rot_mat3=None, bevel=0.0):
    """Append an exact transformed box (optionally 1-segment chamfered) into bm."""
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


def bm_append_prism(bm, pts_2d, z_bot, z_top, rot_mat3=None, offset=(0.0, 0.0, 0.0), bevel=0.0):
    """Extrude a CCW 2D polygon [(x,y), ...] from z_bot..z_top with optional bevel."""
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
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_extrude_x(bm, yz_pts, x0, x1):
    """Extrude a 2D (y, z) profile linearly along X from x0..x1 (ideal for arched train roofs & barriers!)."""
    tmp = bmesh.new()
    n = len(yz_pts)
    v0 = [tmp.verts.new(Vector((x0, py, pz))) for py, pz in yz_pts]
    v1 = [tmp.verts.new(Vector((x1, py, pz))) for py, pz in yz_pts]
    tmp.faces.new(list(reversed(v0)))
    tmp.faces.new(v1)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((v0[i], v0[ni], v1[ni], v1[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=12, cap_ends=True):
    """Append a crisp cylinder/cone (or open glass sleeve when cap_ends=False)."""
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


def bm_append_oct_prism(bm, cx, cy, r, z_bot, z_top, bevel=0.0):
    """Append an octagonal pedestal/flange centered at (cx, cy)."""
    pts = []
    for i in range(8):
        ang = (i + 0.5) * math.pi / 4.0
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    bm_append_prism(bm, pts, z_bot, z_top, bevel=bevel)


def bm_append_sphere(bm, center, radius, u_segs=8, v_segs=6):
    """Append a low-poly sphere (for glowing serum bubbles / dome accents)."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=u_segs, v_segments=v_segs, radius=radius)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)), verts=tmp.verts)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tube_path(bm, pts, radius, segs=6):
    """Sweep a crisp low-poly tubular pipe/handrail cleanly along exact 3D world points."""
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
            pos = p + (u * math.cos(a) + v * math.sin(a)) * radius
            ring.append(bm.verts.new(pos))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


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


# ---------------------------------------------------------------------------
# Studio-Grade PBR Textured Materials + NYC Subway & Oscorp Accents
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Board Surface (grimy cream NYC tiles, ballast/rails, yellow tactile edges, Oscorp glow)
    mats["board"] = make_textured_pbr_mat(
        "Subway_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "subway_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "subway_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "subway_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "subway_board_emissive.jpg"),
        metallic=0.04,
        roughness=0.78,
        normal_strength=1.0,
        emission_strength=1.1,
        mobile_mat_type=5,
        mobile_hex="#9c9482",
    )

    # 2. Packed PBR Iconic NYC Cream & Green-Stripe Ceramic Subway Wall Tile (triplanar box UV scale=1.4!)
    mats["tile_wall"] = make_textured_pbr_mat(
        "Subway_TileWallPBR",
        albedo_path=os.path.join(TEX_DIR, "subway_tile_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "subway_tile_normal.png"),
        rough_path=os.path.join(TEX_DIR, "subway_tile_rough.jpg"),
        metallic=0.02,
        roughness=0.58,
        normal_strength=1.0,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#c6c0ad",
    )

    # Matte structural stone/concrete/plinth materials (zero shiny plastic!)
    mats["mortar"] = make_diorama_mat("Subway_Mortar", "#24221e", roughness=0.90, metallic=0.0, mobile_mat_type=0)
    mats["plinth"] = make_diorama_mat("Subway_Plinth", "#1b1d22", roughness=0.68, metallic=0.14, mobile_mat_type=0)
    mats["plinth_trim"] = make_diorama_mat("Subway_PlinthTrim", "#2a2e35", roughness=0.58, metallic=0.26, mobile_mat_type=0)
    mats["cutaway_black"] = make_diorama_mat("Subway_CutawayBlack", "#16181c", roughness=0.78, metallic=0.08, mobile_mat_type=0)
    mats["concrete"] = make_diorama_mat("Subway_Concrete", "#928c7e", roughness=0.86, metallic=0.0, mobile_mat_type=0)
    mats["concrete_dark"] = make_diorama_mat("Subway_ConcreteDark", "#545047", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["oscorp_wall"] = make_diorama_mat("Subway_OscorpWall", "#2b3d34", roughness=0.76, metallic=0.16, mobile_mat_type=0)
    mats["oscorp_floor"] = make_diorama_mat(
        "Subway_OscorpFloor", "#3c5949", roughness=0.72, metallic=0.08,
        emission_hex="#16a34a", emission_strength=0.30, mobile_mat_type=0,
    )
    mats["wood_tie"] = make_diorama_mat("Subway_WoodTie", "#4c392a", roughness=0.88, metallic=0.0, mobile_mat_type=0)

    # Authentic NYC MTA painted steel, gleaming brushed stainless train aluminum, dark iron & copper pipes
    mats["nyc_green"] = make_diorama_mat("Subway_NycGreenSteel", "#264e38", roughness=0.54, metallic=0.34, mobile_mat_type=1)
    mats["steel_train"] = make_diorama_mat("Subway_TrainStainless", "#dce3ea", roughness=0.32, metallic=0.56, mobile_mat_type=1)
    mats["steel_roof"] = make_diorama_mat("Subway_TrainRoof", "#b8c1cb", roughness=0.38, metallic=0.46, mobile_mat_type=1)
    mats["steel_bright"] = make_diorama_mat("Subway_SteelBright", "#e2e8f0", roughness=0.26, metallic=0.72, mobile_mat_type=1)
    mats["steel_dark"] = make_diorama_mat("Subway_SteelDark", "#282d35", roughness=0.52, metallic=0.48, mobile_mat_type=1)
    mats["steel_mid"] = make_diorama_mat("Subway_SteelMid", "#737d89", roughness=0.42, metallic=0.46, mobile_mat_type=1)
    mats["copper"] = make_diorama_mat("Subway_CopperPipe", "#9c6442", roughness=0.38, metallic=0.66, mobile_mat_type=1)

    # Train livery, NYC station enamel & matte industrial paints
    mats["mta_blue"] = make_diorama_mat("Subway_MtaBlue", "#1e50d8", roughness=0.42, metallic=0.22, mobile_mat_type=0)
    mats["train_glass"] = make_diorama_mat("Subway_TrainGlass", "#141d29", roughness=0.22, metallic=0.24, mobile_mat_type=0)
    mats["sign_ivory"] = make_diorama_mat("Subway_SignIvory", "#edeae0", roughness=0.64, metallic=0.0, mobile_mat_type=0)
    mats["haz_yellow"] = make_diorama_mat("Subway_HazYellow", "#eab308", roughness=0.72, metallic=0.04, mobile_mat_type=0)
    mats["haz_black"] = make_diorama_mat("Subway_HazBlack", "#1b1e23", roughness=0.86, metallic=0.02, mobile_mat_type=0)
    mats["rust_red"] = make_diorama_mat("Subway_RustRed", "#943e2c", roughness=0.82, metallic=0.10, mobile_mat_type=0)
    mats["kiosk_orange"] = make_diorama_mat("Subway_KioskOrange", "#a34f2c", roughness=0.72, metallic=0.14, mobile_mat_type=0)

    # Vivid emissives (mobile_mat_type=3)
    mats["glow_emerald"] = make_diorama_mat(
        "Subway_GlowEmerald", "#22c55e", roughness=0.22,
        emission_hex="#22c55e", emission_strength=4.6, mobile_mat_type=3,
    )
    mats["glow_emerald_core"] = make_diorama_mat(
        "Subway_GlowEmeraldCore", "#bbf7d0", roughness=0.16,
        emission_hex="#86efac", emission_strength=6.2, mobile_mat_type=3,
    )
    mats["glow_amber"] = make_diorama_mat(
        "Subway_GlowAmber", "#f59e0b", roughness=0.22,
        emission_hex="#fbbf24", emission_strength=4.6, mobile_mat_type=3,
    )
    mats["glow_headlight"] = make_diorama_mat(
        "Subway_GlowHeadlight", "#fef3c7", roughness=0.18,
        emission_hex="#fef3c7", emission_strength=5.8, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Subway_GlowRed", "#ef4444", roughness=0.22,
        emission_hex="#ef4444", emission_strength=4.4, mobile_mat_type=3,
    )

    # Translucent glowing emerald containment glass (mobile_mat_type=4, double-sided!)
    mats["vat_glass"] = make_diorama_mat(
        "Subway_VatGlass", "#34d399", roughness=0.16, metallic=0.05,
        emission_hex="#10b981", emission_strength=0.48, alpha=0.46, mobile_mat_type=4,
    )
    mats["vat_glass"].use_backface_culling = False
    return mats


# ---------------------------------------------------------------------------
# 1. Carved 18x8 Board Surface + Ultra-Low-Profile 3D Brushed-Steel Rails
# ---------------------------------------------------------------------------

def build_subway_board_and_rails(mats):
    rng = random.Random(208)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            is_track = gy in (3, 4)
            is_oscorp = (6 <= gx <= 11) and (gy <= 2)

            if is_elev:
                base_hex = "#b7ae9a"
                delta = rng.uniform(-0.018, 0.022)
                top_srgb = hex_vary(base_hex, delta=delta, warm_shift=0.01)
                side_srgb = hex_vary("#99917e", delta=delta * 0.5)
                zt = elev_z(1)
                zb = -0.025
            elif is_track:
                base_hex = "#3c3a39"
                delta = rng.uniform(-0.016, 0.016)
                top_srgb = hex_vary(base_hex, delta=delta)
                side_srgb = hex_vary("#2b2928", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.06
            elif is_oscorp:
                base_hex = "#87aa8a"
                delta = rng.uniform(-0.018, 0.022)
                top_srgb = hex_vary(base_hex, delta=delta)
                side_srgb = hex_vary("#6e806f", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.06
            else:
                base_hex = "#a49b88"
                checker = 0.016 if ((gx + gy) % 2 == 0) else -0.014
                delta = checker + rng.uniform(-0.016, 0.016)
                top_srgb = hex_vary(base_hex, delta=delta, warm_shift=0.008)
                side_srgb = hex_vary("#827a6a", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.06

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": 0.026 if not is_track else 0.014,
                "bevel_z": 0.016 if not is_track else 0.008,
                "shrink": 0.008 if not is_track else 0.004,
            }

    objs = []
    # Slot 0 = mats["board"] (planar UVs), Slot 1 = mats["tile_wall"] (box UVs scale=1.4!)
    floor_obj = build_carved_board_surface(
        "Floor_SubwayGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["tile_wall"],
        wall_uv_scale=1.4,
    )
    objs.append(floor_obj)

    # Sealed dark mortar sub-slab underneath seam grooves (top at -0.022: 14mm below tile top, 26mm above plinth!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.052), (W + 0.06, H + 0.06, 0.06))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))

    # Ultra-low-profile sculpted 3D gleaming brushed-steel rails along y=3 & y=4!
    # Exact texture rail alignment: gy_f = 3.28, 3.72, 4.28, 4.72 -> by = +0.72, +0.28, -0.28, -0.72
    # Height strictly z <= +0.014 (>=14mm above base plates at z=0.000, ZERO obstruction!)
    bm_rail = bmesh.new()
    bm_third = bmesh.new()
    rail_ys = (0.72, 0.28, -0.28, -0.72)
    for ry in rail_ys:
        bm_append_box(bm_rail, (0.0, ry, 0.005), (W - 0.04, 0.038, 0.018))
        bm_append_box(bm_third, (0.0, ry, -0.004), (W - 0.04, 0.058, 0.008))

    # Central NYC subway protected third-rail conductor strip along exact seam by = 0.0 (14mm clip clearance!)
    bm_append_box(bm_third, (0.0, 0.0, -0.004), (W - 0.08, 0.048, 0.008))
    for rx in range(-8, 9):
        bm_append_box(bm_rail, (rx + 0.5, 0.0, 0.007), (0.09, 0.032, 0.014))

    objs.append(bm_to_obj(bm_rail, "Tracks_SteelRails", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_third, "Tracks_RailBasePlates", mats["steel_dark"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Sleek Dark-Charcoal Stepped Plinth Frame + Dual Emerald & Amber LEDs
# ---------------------------------------------------------------------------

def build_subway_plinth_frame(mats):
    """
    Museum-grade dark-charcoal stepped collector diorama plinth wrapping the 18x8
    board AND extending cleanly behind the central North breach to support the
    recessed Cutaway Oscorp Bio-Lab Chamber (by = +4.10..+5.92).
    South edge stays completely open (z <= 0.035) with seamless dual glowing
    toxic-emerald (#22c55e) & warm-amber (#f59e0b) recessed perimeter LED strip!
    """
    objs = []
    hw = W * 0.5  # 9.0
    hh = H * 0.5  # 4.0
    rim_w = 0.44
    step_out = 0.16
    ox = hw + rim_w  # 9.44
    oy = hh + rim_w  # 4.44

    # Recessed Oscorp Vault North plinth extension (x in [-3.42, +3.42], y in [+4.40, +5.92])
    vx_half = 3.42
    vy_max = 5.92

    bm_plinth = bmesh.new()
    bm_trim = bmesh.new()
    bm_chan = bmesh.new()
    bm_green = bmesh.new()
    bm_amber = bmesh.new()

    # Collector display lower foot bevel (z = -0.38 .. -0.32)
    foot_out = step_out + 0.05
    pts_foot = [
        (-(ox + foot_out), -(oy + foot_out)),
        ( (ox + foot_out), -(oy + foot_out)),
        ( (ox + foot_out),  (oy + foot_out)),
        ( (vx_half + foot_out),  (oy + foot_out)),
        ( (vx_half + foot_out),  (vy_max + foot_out)),
        (-(vx_half + foot_out),  (vy_max + foot_out)),
        (-(vx_half + foot_out),  (oy + foot_out)),
        (-(ox + foot_out),  (oy + foot_out)),
    ]
    bm_append_prism(bm_plinth, pts_foot, SLAB_BOT_Z, -0.32, bevel=0.015)

    # Lower stepped base shelf (z = -0.33 .. -0.215) forming the recessed LED channel ledge
    pts_base = [
        (-(ox + step_out), -(oy + step_out)),
        ( (ox + step_out), -(oy + step_out)),
        ( (ox + step_out),  (oy + step_out)),
        ( (vx_half + step_out),  (oy + step_out)),
        ( (vx_half + step_out),  (vy_max + step_out)),
        (-(vx_half + step_out),  (vy_max + step_out)),
        (-(vx_half + step_out),  (oy + step_out)),
        (-(ox + step_out),  (oy + step_out)),
    ]
    bm_append_prism(bm_plinth, pts_base, -0.33, -0.215, bevel=0.016)

    # Upper main plinth body (z = -0.225 .. -0.048: 26mm safely below Floor_MortarBack top -0.022!)
    pts_upper = [
        (-ox, -oy),
        ( ox, -oy),
        ( ox,  oy),
        ( vx_half,  oy),
        ( vx_half,  vy_max),
        (-vx_half,  vy_max),
        (-vx_half,  oy),
        (-ox,  oy),
    ]
    bm_append_prism(bm_plinth, pts_upper, -0.225, -0.048, bevel=0.016)

    # Sleek beveled upper border rail flush around 18x8 grid (z in [-0.052, +0.029], South stays z <= 0.029!)
    bm_append_box(bm_plinth, (0.0, -(hh + rim_w * 0.50), -0.0115), (2.0 * ox, rim_w * 0.96, 0.081), bevel=0.012)
    bm_append_box(bm_plinth, (-(hw + rim_w * 0.50), 0.0, -0.0115), (rim_w * 0.96, H, 0.081), bevel=0.012)
    bm_append_box(bm_plinth, ( (hw + rim_w * 0.50), 0.0, -0.0115), (rim_w * 0.96, H, 0.081), bevel=0.012)
    bm_append_box(bm_plinth, (-6.28, hh + rim_w * 0.50, -0.0115), (6.32, rim_w * 0.96, 0.081), bevel=0.012)
    bm_append_box(bm_plinth, ( 6.28, hh + rim_w * 0.50, -0.0115), (6.32, rim_w * 0.96, 0.081), bevel=0.012)

    # Subtle satin-gunmetal corner brackets capping the LED reveal corners & color transitions
    led_z = -0.184
    led_h = 0.044
    led_t = 0.048
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_trim, (sx * (ox + 0.045), sy * (oy + 0.045), led_z), (0.09, 0.09, 0.056), bevel=0.006)
        bm_append_box(bm_trim, (sx * 4.68, -(oy + 0.045), led_z), (0.10, 0.068, 0.054), bevel=0.006)
        # Vault projection rear corners & inner step corner collars
        bm_append_box(bm_trim, (sx * (vx_half + 0.045), vy_max + 0.045, led_z), (0.09, 0.09, 0.056), bevel=0.006)
        bm_append_box(bm_trim, (sx * (vx_half + 0.045), oy + 0.045, led_z), (0.09, 0.09, 0.056), bevel=0.006)
        for sy in (-1.0, 1.0):
            bm_append_box(bm_trim, (sx * (ox + 0.045), sy * 1.94, led_z), (0.068, 0.10, 0.054), bevel=0.006)

    def add_led_bar(cx, cy, sx, sy, color_key):
        bm_append_box(bm_chan, (cx, cy, led_z - 0.013), (sx + 0.02, sy + 0.02, 0.020))
        dst = bm_green if color_key == "green" else bm_amber
        bm_append_box(dst, (cx, cy, led_z), (sx, sy, led_h), bevel=0.005)

    # South front edge (trimmed cleanly between corner brackets!)
    y_s = -(oy + 0.045)
    add_led_bar(-7.085, y_s, 4.65, led_t, "green")
    add_led_bar( 0.000, y_s, 9.22, led_t, "amber")
    add_led_bar( 7.085, y_s, 4.65, led_t, "green")

    # West & East side edges (trimmed cleanly between corner brackets!)
    for sx in (-1.0, 1.0):
        x_e = sx * (ox + 0.045)
        add_led_bar(x_e, -3.21, led_t, 2.38, "green")
        add_led_bar(x_e,  0.00, led_t, 3.74, "amber")
        add_led_bar(x_e,  3.21, led_t, 2.38, "green")

    # North outer wings & Oscorp vault recessed perimeter (trimmed cleanly at every corner collar!)
    y_n = oy + 0.045
    add_led_bar(-6.475, y_n, 5.88, led_t, "green")
    add_led_bar( 6.475, y_n, 5.88, led_t, "green")
    for sx in (-1.0, 1.0):
        add_led_bar(sx * (vx_half + 0.045), 5.225, led_t, 1.34, "green")
    add_led_bar(0.0, vy_max + 0.045, 2.0 * vx_half - 0.04, led_t, "green")

    objs.append(bm_to_obj(bm_plinth, "Frame_PlinthBody", mats["plinth"]))
    objs.append(bm_to_obj(bm_trim, "Frame_CornerTrim", mats["plinth_trim"]))
    objs.append(bm_to_obj(bm_chan, "Frame_LedChannels", mats["cutaway_black"]))
    objs.append(bm_to_obj(bm_green, "Frame_LedEmerald", mats["glow_emerald"]))
    objs.append(bm_to_obj(bm_amber, "Frame_LedAmber", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 3. 4 Elevated NYC Subway Boarding Platforms: Stairs, Nosings, Handrails & I-Beams
# ---------------------------------------------------------------------------

def build_platforms_stairs_and_columns(mats):
    """
    Enhances the 4 elevated NYC boarding platforms (NW, NE, SW, SE at elev=1, z=0.442):
      - 12 Concrete sculpted staircases (`build_sculpted_staircase`) with side
        curbs, crisp dark-steel anti-slip step nosing bars on EVERY step, and
        mathematically exact endpoint-swept NYC dark-green steel pipe handrails!
      - Cantilevered trackside concrete platform overhang coping nosing + dark
        recessed girder shadow fascia underneath.
      - 8 Iconic NYC dark-green riveted steel I-beam columns standing strictly at
        the outer trackside corners of the 4 platforms (r >= 0.44m from every tile
        center, zero interference with miniature bases or subway train cars!).
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_plat = elev_z(1)  #  0.442

    bm_coping = bmesh.new()
    bm_coping_dk = bmesh.new()
    bm_rail = bmesh.new()
    bm_nosing = bmesh.new()
    bm_col_green = bmesh.new()
    bm_col_dark = bmesh.new()
    bm_sign_amber = bmesh.new()
    bm_sign_ivory = bmesh.new()

    def add_stair_nosings_and_rails(cx, cy, direction, width, steps=5, run=0.35, rail_offsets=(-0.39, 0.39)):
        """Add dark anti-slip tread nosings on all 5 steps + exact endpoint-swept handrails!"""
        step_d = run / steps
        step_h = (z_plat - z_gnd) / steps

        def to_w(u, v, z):
            # u along climb direction (-run/2..+run/2), v across width
            if direction == '+X':
                return Vector((cx + u, cy + v, z))
            if direction == '-X':
                return Vector((cx - u, cy - v, z))
            if direction == '+Y':
                return Vector((cx - v, cy + u, z))
            return Vector((cx + v, cy - u, z))  # '-Y'

        # Dark-steel anti-slip tread nosing strips wrapping the top & vertical lip of every step!
        for i in range(steps):
            u_front = -run * 0.5 + i * step_d + 0.006
            zs = z_gnd + (i + 1) * step_h
            p_c = to_w(u_front, 0.0, zs - 0.002)
            if direction in ('+X', '-X'):
                bm_append_box(bm_nosing, p_c, (0.028, width - 0.015, 0.020))
            else:
                bm_append_box(bm_nosing, p_c, (width - 0.015, 0.028, 0.020))

        # Exact endpoint-swept tubular NYC green steel handrails (NEVER inverted slope!)
        for rv in rail_offsets:
            p_b_foot = to_w(-run * 0.5 + 0.015, rv, z_gnd)
            p_b_top = to_w(-run * 0.5 + 0.015, rv, z_gnd + 0.22)
            p_t_top = to_w( run * 0.5 + 0.015, rv, z_plat + 0.19)
            p_t_foot = to_w( run * 0.5 + 0.015, rv, z_plat - 0.01)
            # Bottom & top vertical steel stanchions + continuous sloped pipe rail!
            bm_append_tube_path(bm_col_dark, [p_b_foot, p_b_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_col_dark, [p_t_foot, p_t_top], radius=0.014, segs=6)
            bm_append_tube_path(bm_rail, [p_b_top, p_t_top], radius=0.015, segs=6)
            # Lower parallel knee-rail bar
            bm_append_tube_path(
                bm_rail,
                [p_b_top - Vector((0, 0, 0.09)), p_t_top - Vector((0, 0, 0.09))],
                radius=0.010, segs=5,
            )

    plat_defs = [
        ("NW", -7.0, -4.0,  1.0,  3.0,  1.0,  3.0, "-Y"),
        ("NE",  4.0,  7.0,  1.0,  3.0,  1.0,  3.0, "-Y"),
        ("SW", -7.0, -4.0, -3.0, -1.0, -1.0, -3.0, "+Y"),
        ("SE",  4.0,  7.0, -3.0, -1.0, -1.0, -3.0, "+Y"),
    ]

    for tag, x0, x1, y0, y1, trk_y, out_y, out_dir in plat_defs:
        xc = (x0 + x1) * 0.5
        yc = (y0 + y1) * 0.5
        trk_sign = -1.0 if trk_y > 0 else 1.0

        # Cantilevered trackside concrete platform overhang coping (top at z_plat - 0.016 = 0.426, 16mm below platform!)
        bm_append_box(bm_coping, (xc, trk_y + trk_sign * 0.022, z_plat - 0.044), (3.02, 0.095, 0.056), bevel=0.006)
        bm_append_box(bm_coping_dk, (xc, trk_y - trk_sign * 0.012, 0.165), (2.94, 0.042, 0.25))
        # Exposed steel platform under-deck drainage & conduit beam along track face
        bm_append_box(bm_col_dark, (xc, trk_y + trk_sign * 0.010, 0.345), (2.96, 0.045, 0.034))

        # --- 3 Concrete Sculpted Staircases per Platform (12 total!) ---
        # 1) West Staircase (2 tiles wide, ascending +X)
        sx_w = x0 - 0.16
        objs.extend(build_sculpted_staircase(
            f"Platforms_{tag}_StairW", sx_w, yc, z_gnd, z_plat, '+X',
            width=1.44, mat=mats["concrete"], steps=5, run=0.35,
            side_curbs=True, curb_mat=mats["concrete_dark"],
        ))
        add_stair_nosings_and_rails(sx_w, yc, '+X', 1.44, steps=5, run=0.35, rail_offsets=(-0.75, 0.0, 0.75))

        # 2) East Staircase (2 tiles wide, ascending -X)
        sx_e = x1 + 0.16
        objs.extend(build_sculpted_staircase(
            f"Platforms_{tag}_StairE", sx_e, yc, z_gnd, z_plat, '-X',
            width=1.44, mat=mats["concrete"], steps=5, run=0.35,
            side_curbs=True, curb_mat=mats["concrete_dark"],
        ))
        add_stair_nosings_and_rails(sx_e, yc, '-X', 1.44, steps=5, run=0.35, rail_offsets=(-0.75, 0.0, 0.75))

        # 3) Outer North/South Staircase (centered at gx=3 / gx=14, width 0.72)
        out_sign = 1.0 if out_y > 0 else -1.0
        sy_o = out_y + out_sign * 0.16
        objs.extend(build_sculpted_staircase(
            f"Platforms_{tag}_Stair{'N' if out_sign > 0 else 'S'}", xc, sy_o, z_gnd, z_plat, out_dir,
            width=0.72, mat=mats["concrete"], steps=5, run=0.35,
            side_curbs=True, curb_mat=mats["concrete_dark"],
        ))
        add_stair_nosings_and_rails(xc, sy_o, out_dir, 0.72, steps=5, run=0.35, rail_offsets=(-0.39, 0.39))

        # --- 2 Iconic NYC Riveted Dark-Green Steel I-Beam Columns at Platform Trackside Corners ---
        for col_x in (x0 + 0.085, x1 - 0.085):
            col_y = trk_y - trk_sign * 0.085
            col_h = 0.88
            bm_append_box(bm_col_dark, (col_x, col_y, z_plat + 0.022), (0.168, 0.168, 0.048), bevel=0.006)
            bm_append_box(bm_col_green, (col_x, col_y, z_plat + 0.068), (0.142, 0.142, 0.048), bevel=0.005)
            # True sculpted H/I-beam shaft (twin flanges + recessed central web)
            bm_append_box(bm_col_green, (col_x - 0.048, col_y, z_plat + col_h * 0.5 + 0.02), (0.030, 0.130, col_h), bevel=0.003)
            bm_append_box(bm_col_green, (col_x + 0.048, col_y, z_plat + col_h * 0.5 + 0.02), (0.030, 0.130, col_h), bevel=0.003)
            bm_append_box(bm_col_dark, (col_x, col_y, z_plat + col_h * 0.5 + 0.02), (0.072, 0.038, col_h))
            for band_z in (z_plat + 0.28, z_plat + 0.62):
                bm_append_box(bm_col_dark, (col_x, col_y, band_z), (0.154, 0.158, 0.032))
            bm_append_box(bm_col_green, (col_x, col_y, z_plat + col_h + 0.036), (0.168, 0.168, 0.050), bevel=0.006)
            bm_append_box(bm_col_dark, (col_x, col_y, z_plat + col_h + 0.070), (0.184, 0.184, 0.024), bevel=0.004)
            # Classic NYC black-and-white enamel column station sign facing tracks (+16mm steps!)
            bm_append_box(bm_col_dark, (col_x, col_y + trk_sign * 0.073, z_plat + 0.66), (0.118, 0.016, 0.105))
            bm_append_box(bm_sign_ivory, (col_x, col_y + trk_sign * 0.089, z_plat + 0.675), (0.088, 0.016, 0.026))
            bm_append_box(bm_sign_amber, (col_x, col_y + trk_sign * 0.089, z_plat + 0.635), (0.056, 0.016, 0.022))

    objs.append(bm_to_obj(bm_coping, "Platforms_ConcreteCoping", mats["concrete"]))
    objs.append(bm_to_obj(bm_coping_dk, "Platforms_TracksideShadow", mats["concrete_dark"]))
    objs.append(bm_to_obj(bm_nosing, "Platforms_StairNosings", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_rail, "Platforms_StairHandrails", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_col_green, "Platforms_IbeamColumns", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_col_dark, "Platforms_IbeamTrim", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_sign_amber, "Platforms_ColumnPlaques", mats["glow_amber"]))
    objs.append(bm_to_obj(bm_sign_ivory, "Platforms_ColumnSigns", mats["sign_ivory"]))
    return objs


# ---------------------------------------------------------------------------
# 4. 2 Iconic Staggered Silver-Blue NYC Subway Express Train Cars
# ---------------------------------------------------------------------------

def build_subway_express_trains(mats):
    """
    2 staggered 4-tile NYC MTA gleaming brushed stainless-aluminum & cobalt-blue
    express subway cars:
      - North Express Car: (5,3)-(8,3) -> cx=-2.0, cy=+0.5 (heading West -X)
      - South Express Car: (9,4)-(12,4) -> cx=+2.0, cy=-0.5 (heading East +X)
    Dimensions: 3.86m long x 0.86m wide x 0.96m tall (z=-0.008..0.952), seated
    solidly on the 3D steel rails with wheeled bogie trucks, fluted stainless
    skirts, signature MTA cobalt-blue side stripe, recessed dark-tinted passenger
    windows, 3 double sliding doors per side, crowned roof with cab brow cowlings
    & louvered HVAC pods, glowing headlights, ruby taillights & amber route signs!
    """
    objs = []
    bm_body = bmesh.new()
    bm_roof = bmesh.new()
    bm_blue = bmesh.new()
    bm_dark = bmesh.new()
    bm_bright = bmesh.new()
    bm_glass = bmesh.new()
    bm_head = bmesh.new()
    bm_tail = bmesh.new()
    bm_amber = bmesh.new()
    bm_green_b = bmesh.new()

    z_rail_top = 0.012
    train_configs = [
        (-2.0,  0.5, -1.0),  # North Express Car on (5,3)-(8,3)
        ( 2.0, -0.5,  1.0),  # South Express Car on (9,4)-(12,4)
    ]

    car_len = 3.78
    hl = car_len * 0.5  # 1.89
    car_w = 0.80
    hw = car_w * 0.5    # 0.40

    for cx, cy, front_s in train_configs:
        # --- A. Underframe Chassis & 2 Wheeled Bogie Trucks Seated on Exact Rails (local y = ±0.22!) ---
        bm_append_box(bm_dark, (cx, cy, 0.165), (car_len - 0.12, car_w - 0.14, 0.11))
        for ux in (-0.42, 0.0, 0.42):
            bm_append_box(bm_dark, (cx + ux, cy, 0.125), (0.34, car_w - 0.10, 0.12), bevel=0.008)
        for bx_off in (-1.26, 1.26):
            tx = cx + bx_off
            bm_append_box(bm_dark, (tx, cy, 0.115), (0.68, 0.56, 0.085), bevel=0.006)
            for sy in (-1.0, 1.0):
                bm_append_box(bm_dark, (tx, cy + sy * 0.315, 0.108), (0.62, 0.048, 0.095))
                bm_append_cyl(bm_bright, (tx, cy + sy * 0.315, 0.105), 0.032, 0.032, 0.075, segs=8)
            for ax_off in (-0.21, 0.21):
                bm_append_cyl(bm_dark, (tx + ax_off, cy, z_rail_top + 0.082), 0.024, 0.024, 0.58, rot_deg(pitch=90.0), segs=8)
                for wy_s in (-1.0, 1.0):
                    bm_append_cyl(
                        bm_bright, (tx + ax_off, cy + wy_s * 0.22, z_rail_top + 0.082),
                        0.082, 0.082, 0.038, rot_deg(pitch=90.0), segs=12,
                    )

        # Front & rear heavy steel couplers + ribbed anti-climber stainless bumpers (strictly below headlights!)
        for end_s in (-1.0, 1.0):
            bm_append_box(bm_dark, (cx + end_s * (hl + 0.025), cy, 0.14), (0.06, 0.16, 0.065))
            bm_append_box(bm_bright, (cx + end_s * (hl + 0.023), cy, 0.225), (0.046, car_w - 0.04, 0.052), bevel=0.006)

        # --- B. Gleaming Brushed Stainless-Aluminum Fluted Car Body Shell (z = 0.22 .. 0.83) ---
        bm_append_box(bm_body, (cx, cy, 0.525), (car_len, car_w, 0.61), bevel=0.020)

        # --- C & D. Cleanly Segmented Side Bays (Flutes + MTA Blue Stripe + 4 Windows) & 3 Double Doors (>=14mm steps!) ---
        door_xs = (-1.18, 0.0, 1.18)
        win_xs = (-1.62, -0.59, 0.59, 1.62)
        bay_spans = [(-1.85, -1.40), (-0.96, -0.22), (0.22, 0.96), (1.40, 1.85)]

        for sy in (-1.0, 1.0):
            # Layer 1 (14mm proud of body hw=0.400 -> [0.400, 0.414])
            y_l1 = cy + sy * (hw + 0.007)
            # Layer 2 (14mm proud of Layer 1 -> [0.414, 0.428])
            y_l2 = cy + sy * (hw + 0.021)
            # Layer 3 (14mm proud of Layer 2 -> [0.428, 0.442])
            y_l3 = cy + sy * (hw + 0.035)

            # Upper continuous rain-gutter drip eave (z = 0.802..0.824, strictly above doors/windows/lamps!)
            bm_append_box(bm_bright, (cx, cy + sy * (hw + 0.009), 0.813), (car_len - 0.05, 0.018, 0.022))

            # Inter-door body bays: lower stainless flutes + MTA cobalt-blue stripe (ZERO overlap with doors!)
            for bx0, bx1 in bay_spans:
                bxc = cx + 0.5 * (bx0 + bx1)
                blen = bx1 - bx0
                for rz in (0.252, 0.292, 0.332):
                    bm_append_box(bm_bright, (bxc, y_l1, rz), (blen, 0.014, 0.015))
                bm_append_box(bm_blue, (bxc, y_l1, 0.406), (blen, 0.014, 0.084))

            # 3 Pairs of Double Sliding Passenger Doors (strictly between bay_spans!)
            for dx in door_xs:
                bm_append_box(bm_dark, (cx + dx, y_l1, 0.500), (0.42, 0.014, 0.540))
                for leaf_s in (-0.102, 0.102):
                    bm_append_box(bm_body, (cx + dx + leaf_s, y_l2, 0.500), (0.180, 0.014, 0.510))
                    bm_append_box(bm_glass, (cx + dx + leaf_s, y_l3, 0.590), (0.118, 0.014, 0.260))
                    # Continue MTA cobalt-blue livery band cleanly across door leaves below door glass!
                    bm_append_box(bm_blue, (cx + dx + leaf_s, y_l3, 0.406), (0.172, 0.014, 0.084))
                # Center door gasket strictly between the two leaves (gap 0.024 -> width 0.020)
                bm_append_box(bm_dark, (cx + dx, cy + sy * (hw + 0.028), 0.500), (0.020, 0.028, 0.510))
                if abs(dx) < 0.01:
                    # Amber side status lamp strictly above door frame (0.770) & below gutter (0.802)
                    bm_append_box(bm_amber, (cx, cy + sy * (hw + 0.008), 0.786), (0.082, 0.016, 0.020))

            # 4 Recessed Passenger Windows per Side (z = 0.495..0.735, strictly above blue stripe 0.448!)
            for wx in win_xs:
                w_len = 0.28 if abs(wx) > 1.4 else 0.58
                bm_append_box(bm_dark, (cx + wx, y_l1, 0.615), (w_len + 0.044, 0.014, 0.240))
                bm_append_box(bm_glass, (cx + wx, y_l2, 0.615), (w_len, 0.014, 0.198))
                if w_len > 0.40:
                    bm_append_box(bm_bright, (cx + wx, y_l3, 0.615), (0.022, 0.014, 0.198))

        # --- E. Front & Rear Cab Bulkhead Ends (>=16mm cleanly tiered from hl=1.890!) ---
        for end_s in (-1.0, 1.0):
            x_l1 = cx + end_s * (hl + 0.008)  # [1.890, 1.906]
            x_l2 = cx + end_s * (hl + 0.024)  # [1.906, 1.922]
            x_l3 = cx + end_s * (hl + 0.039)  # [1.922, 1.936]
            is_front = (end_s * front_s > 0.0)

            # Lower MTA blue end stripes strictly below dark bulkhead mask (z=0.364..0.448) & outside storm door
            for sy in (-0.27, 0.27):
                bm_append_box(bm_blue, (x_l1, cy + sy, 0.406), (0.016, 0.22, 0.084))

            # Upper dark bulkhead mask (z=0.460..0.785) + lower center door backing (z=0.255..0.460, zero overlap!)
            bm_append_box(bm_dark, (x_l1, cy, 0.6225), (0.016, car_w - 0.08, 0.325))
            bm_append_box(bm_dark, (x_l1, cy, 0.3575), (0.016, 0.25, 0.205))

            # Center bulkhead storm door (z=0.255..0.710) + glass window + vertical chrome grab rails!
            bm_append_box(bm_body, (x_l2, cy, 0.4825), (0.016, 0.23, 0.455))
            bm_append_box(bm_glass, (x_l3, cy, 0.590), (0.014, 0.15, 0.180))
            for sy in (-0.138, 0.138):
                bm_append_box(bm_bright, (x_l2, cy + sy, 0.460), (0.016, 0.014, 0.36))
            for sy in (-0.255, 0.255):
                bm_append_box(bm_glass, (x_l2, cy + sy, 0.595), (0.016, 0.18, 0.200))

            # Glowing warm-amber destination route header sign + circular MTA bullet (strictly above storm door 0.710!)
            bm_append_box(bm_amber, (x_l2, cy - 0.05, 0.745), (0.016, 0.32, 0.048))
            bm_append_cyl(bm_green_b, (x_l2, cy + 0.21, 0.745), 0.032, 0.032, 0.016, rot_deg(roll=90.0), segs=10)

            # Rounded stainless cab brow cowling overhanging top of windshield (strictly above 0.785)
            bm_append_box(bm_roof, (cx + end_s * (hl - 0.005), cy, 0.835), (0.065, car_w - 0.06, 0.048), bevel=0.012)

            # Cylindrical chrome headlight bezels (leading cab) OR ruby-red taillights (z=0.305, strictly below 0.364!)
            lamp_bm = bm_head if is_front else bm_tail
            for sy in (-0.27, 0.27):
                bm_append_cyl(bm_dark, (cx + end_s * (hl + 0.009), cy + sy, 0.305), 0.050, 0.050, 0.018, rot_deg(roll=90.0), segs=10)
                bm_append_cyl(lamp_bm, (cx + end_s * (hl + 0.026), cy + sy, 0.305), 0.034, 0.034, 0.016, rot_deg(roll=90.0), segs=10)

        # --- F. Crowned Arched Stainless Roof + 2 Louvered HVAC Pods (z = 0.82 .. 0.972, >=14mm vertical steps!) ---
        roof_prof = [
            (cy - hw + 0.02, 0.820),
            (cy - hw + 0.11, 0.868),
            (cy - hw + 0.24, 0.892),
            (cy + hw - 0.24, 0.892),
            (cy + hw - 0.11, 0.868),
            (cy + hw - 0.02, 0.820),
        ]
        bm_append_extrude_x(bm_roof, roof_prof, cx - hl + 0.02, cx + hl - 0.02)

        for rx in (-1.45, -0.45, 0.45, 1.45):
            bm_append_box(bm_dark, (cx + rx, cy, 0.899), (0.032, 0.30, 0.016))
        for hx in (-0.98, 0.98):
            bm_append_box(bm_roof, (cx + hx, cy, 0.916), (0.78, 0.46, 0.056), bevel=0.010)
            bm_append_box(bm_dark, (cx + hx, cy, 0.951), (0.64, 0.34, 0.014))
            for lx in (-0.22, -0.07, 0.07, 0.22):
                bm_append_box(bm_bright, (cx + hx + lx, cy, 0.965), (0.040, 0.30, 0.014))

    objs.append(bm_to_obj(bm_body, "SubwayCars_StainlessBody", mats["steel_train"]))
    objs.append(bm_to_obj(bm_roof, "SubwayCars_CrownedRoof", mats["steel_roof"]))
    objs.append(bm_to_obj(bm_blue, "SubwayCars_MtaBlueStripe", mats["mta_blue"]))
    objs.append(bm_to_obj(bm_dark, "SubwayCars_BogiesAndTrim", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_bright, "SubwayCars_WheelsAndFlutes", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_glass, "SubwayCars_TintedWindows", mats["train_glass"]))
    objs.append(bm_to_obj(bm_head, "SubwayCars_Headlights", mats["glow_headlight"]))
    objs.append(bm_to_obj(bm_tail, "SubwayCars_Taillights", mats["glow_red"]))
    objs.append(bm_to_obj(bm_amber, "SubwayCars_RouteSigns", mats["glow_amber"]))
    objs.append(bm_to_obj(bm_green_b, "SubwayCars_RouteBullets", mats["glow_emerald"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Reusable Sculpted Oscorp Glowing Emerald Bio-Containment Vat Builder
# ---------------------------------------------------------------------------

def append_oscorp_vat(
    bm_iron, bm_steel, bm_copper, bm_serum, bm_core, bm_glass, bm_rubble,
    cx, cy, z_base, radius=0.32, height=1.10, pipe_dir_y=1.0, add_rubble=False,
    bm_alert=None, rng=None,
):
    """
    Append a heroic Oscorp emerald serum containment vat centered at (cx, cy):
      - Bolted octagonal dark-iron base pedestal & upper pressure flange
      - 4 heavy vertical armored cage struts & horizontal stabilizer collar
      - Blazing toxic-emerald glowing serum fluid core + bright rising serum bubbles
      - Translucent green containment glass cylinder (mobile_mat_type=4)
      - Curved copper/steel overhead bio-feed pipe, side pressure valve & optional rubble
    """
    r_base = radius * 1.24
    r_flange = radius * 1.10
    r_glass = radius * 0.92
    r_serum = radius * 0.70

    z_b_top = z_base + 0.14
    z_f_low = z_base + 0.21
    z_f_hi = z_base + height - 0.16
    z_top = z_base + height

    bm_append_oct_prism(bm_iron, cx, cy, r_base, z_base, z_b_top, bevel=0.010)
    bm_append_oct_prism(bm_steel, cx, cy, r_flange, z_b_top, z_f_low, bevel=0.008)

    # 4 corner base anchor lugs + vertical armored containment cage struts
    for i in range(4):
        ang = (i + 0.5) * math.pi * 0.5
        dx = math.cos(ang)
        dy = math.sin(ang)
        bm_append_box(
            bm_iron, (cx + dx * r_base * 0.90, cy + dy * r_base * 0.90, z_base + 0.065),
            (0.08, 0.08, 0.13), rot_deg(yaw=math.degrees(ang)), bevel=0.006,
        )
        bm_append_box(
            bm_iron, (cx + dx * (r_glass + 0.030), cy + dy * (r_glass + 0.030), (z_f_low + z_f_hi) * 0.5),
            (0.036, 0.042, z_f_hi - z_f_low + 0.02), rot_deg(yaw=math.degrees(ang)),
        )

    # Upper flange ring + domed industrial pressure cap
    bm_append_oct_prism(bm_steel, cx, cy, r_flange, z_f_hi, z_f_hi + 0.072, bevel=0.008)
    bm_append_cyl(bm_iron, (cx, cy, z_f_hi + 0.106), r_flange * 0.84, r_flange * 0.52, 0.072, segs=12)
    bm_append_cyl(bm_steel, (cx, cy, z_top + 0.012), r_flange * 0.35, r_flange * 0.35, 0.048, segs=10)

    # Side industrial valve wheel + small front breach/pressure console readout
    bm_append_box(bm_copper, (cx + r_flange * 0.85, cy, z_b_top + 0.03), (0.10, 0.055, 0.055))
    bm_append_cyl(bm_iron, (cx + r_flange * 0.95, cy, z_b_top + 0.03), 0.048, 0.048, 0.018, rot_deg(roll=90.0), segs=8)
    if bm_alert is not None:
        bm_append_box(bm_iron, (cx, cy - r_base * 0.90, z_base + 0.12), (0.12, 0.048, 0.10), bevel=0.005)
        bm_append_box(bm_alert, (cx, cy - r_base * 0.96, z_base + 0.13), (0.075, 0.016, 0.042))

    # Blazing Toxic-Emerald Serum Fluid Core + Bright Rising Mutagen Bubbles (mobile_mat_type=3)
    serum_h = (z_f_hi - z_f_low) * 0.93
    serum_zc = (z_f_low + z_f_hi) * 0.5
    bm_append_cyl(bm_serum, (cx, cy, serum_zc), r_serum, r_serum, serum_h, segs=12)
    bm_append_cyl(bm_core, (cx, cy, serum_zc), r_serum * 0.45, r_serum * 0.45, serum_h * 0.96, segs=8)
    for bx_o, by_o, bz_t, br in [
        (-0.07, -0.05, 0.22, 0.052),
        ( 0.07,  0.04, 0.44, 0.060),
        (-0.05,  0.07, 0.66, 0.048),
        ( 0.06, -0.06, 0.84, 0.042),
    ]:
        bz = z_f_low + (z_f_hi - z_f_low) * bz_t
        bm_append_sphere(bm_core, (cx + bx_o, cy + by_o, bz), br, u_segs=6, v_segs=4)

    # Translucent Green Containment Glass Cylinder (open sleeve, clean alpha!)
    bm_append_cyl(bm_glass, (cx, cy, serum_zc), r_glass, r_glass, z_f_hi - z_f_low + 0.01, segs=14, cap_ends=False)

    # Curved overhead copper bio-feed pipe arching cleanly toward pipe_dir_y
    if abs(pipe_dir_y) > 0.01:
        p_pts = [
            (cx, cy, z_top + 0.02),
            (cx, cy, z_top + 0.12),
            (cx, cy + pipe_dir_y * 0.14, z_top + 0.14),
            (cx, cy + pipe_dir_y * 0.28, z_top + 0.08),
        ]
        bm_append_tube_path(bm_copper, p_pts, radius=0.032, segs=6)
        bm_append_cyl(bm_iron, (cx, cy, z_top + 0.05), 0.048, 0.048, 0.024, segs=8)

    if add_rubble and bm_rubble is not None:
        r_gen = rng or random.Random(int((cx + 20) * 100 + cy * 10))
        for ang_d, dist, sz in [(-145, 0.35, 0.115), (-35, 0.36, 0.105), (130, 0.35, 0.095), (45, 0.36, 0.090)]:
            a = math.radians(ang_d)
            rx = cx + math.cos(a) * dist
            ry = cy + math.sin(a) * dist
            bm_append_box(
                bm_rubble, (rx, ry, z_base + sz * 0.38),
                (sz * 1.15, sz * 0.85, sz * 0.72),
                rot_deg(pitch=r_gen.uniform(-12, 12), yaw=ang_d + r_gen.uniform(-20, 20)),
                bevel=0.010,
            )


def build_arena_oscorp_vats(mats):
    """
    2 Breached Glowing Emerald Oscorp Bio-Lab Containment Vats on blocking tiles
    (7,1) & (10,1) — seated squarely inside their 1.0x1.0 footprints!
    """
    objs = []
    bm_iron = bmesh.new()
    bm_steel = bmesh.new()
    bm_copper = bmesh.new()
    bm_serum = bmesh.new()
    bm_core = bmesh.new()
    bm_glass = bmesh.new()
    bm_rubble = bmesh.new()
    bm_alert = bmesh.new()

    z_gnd = elev_z(0)
    rng = random.Random(710)

    for gx, gy in ARENA_VAT_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        append_oscorp_vat(
            bm_iron, bm_steel, bm_copper, bm_serum, bm_core, bm_glass, bm_rubble,
            bx, by, z_gnd, radius=0.32, height=1.14, pipe_dir_y=1.0, add_rubble=True,
            bm_alert=bm_alert, rng=rng,
        )
        bm_append_cyl(bm_serum, (bx, by - 0.07, z_gnd + 0.007), 0.37, 0.37, 0.014, segs=12)

    objs.append(bm_to_obj(bm_iron, "OscorpVats_IronFlanges", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_steel, "OscorpVats_SteelCollars", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_copper, "OscorpVats_CopperPipes", mats["copper"]))
    objs.append(bm_to_obj(bm_serum, "OscorpVats_EmeraldFluid", mats["glow_emerald"], smooth=True))
    objs.append(bm_to_obj(bm_core, "OscorpVats_PlasmaCore", mats["glow_emerald_core"], smooth=True))
    objs.append(bm_to_obj(bm_glass, "OscorpVats_GlassCylinders", mats["vat_glass"], smooth=True))
    objs.append(bm_to_obj(bm_rubble, "OscorpVats_BlastRubble", mats["concrete"]))
    objs.append(bm_to_obj(bm_alert, "OscorpVats_AlertLights", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# 6. Cutaway North NYC Tiled Subway Back Wall & Breached Oscorp Bio-Lab Vault
# ---------------------------------------------------------------------------

def build_north_backdrop_and_oscorp_vault(mats):
    """
    NON-PLAYABLE architectural cutaway backdrop strictly North of the playable
    18x8 grid (ALL geometry strictly by >= +4.06!), leaving the South edge open:
      - West & East Grimy Cream-and-Green-Stripe NYC Tiled Subway Station Walls
        (bx in [-9.06..-2.86] & [+2.86..+9.06], by=+4.18..+4.42, z=0..1.16)
        textured via `mat_tile_wall` + `apply_box_uv(..., 1.4)`!
      - Warm recessed amber wall sconces + translucent amber light-wash halos,
        NYC white-on-black enamel station signs, MetroCard/ticket kiosks,
        electrical cabinets, copper wall conduits & dark-green steel pilasters!
      - Asymmetric jagged torn concrete & exposed bent-rebar breach walls framing
        the center explosion breach (x = -2.95..+2.95)!
      - Deep Recessed Cutaway Breached Oscorp Bio-Lab Chamber (x=-3.00..+3.00,
        by=+4.18..+5.64) housing 5 towering glowing emerald Oscorp serum vats,
        bolted copper bio-manifolds, glowing floor rings & Oscorp computer terminal!
    """
    objs = []
    z_gnd = elev_z(0)

    bm_tile = bmesh.new()       # PBR NYC cream & green-stripe tile wall!
    bm_black = bmesh.new()      # Museum-grade matte-black cutaway architectural casing
    bm_trim = bmesh.new()       # Architectural reveal seam moldings on outer cutaway shell
    bm_conc = bmesh.new()       # Torn raw concrete breach cross-sections & rubble
    bm_conc_dk = bmesh.new()    # Dark concrete base curb & shadows
    bm_oswall = bmesh.new()     # Oscorp dark olive-slate armored interior chamber walls
    bm_osfloor = bmesh.new()    # Emerald-lit Oscorp chamber floor
    bm_green = bmesh.new()      # NYC dark-green steel wall pilasters
    bm_iron = bmesh.new()       # Dark iron rebar, housings, vat flanges, terminal desk
    bm_steel = bmesh.new()      # Brushed steel collars, cabinets, rails
    bm_copper = bmesh.new()     # Industrial copper bio-lab overhead manifolds & conduits
    bm_kiosk = bmesh.new()      # Warm terracotta/rust electrical boxes & kiosks
    bm_ivory = bmesh.new()      # NYC white-on-black enamel station sign lettering bars
    bm_amber = bmesh.new()      # Warm recessed NYC wall sconces & station displays
    bm_serum = bmesh.new()      # Blazing toxic-emerald serum fluid + monitor screen
    bm_core = bmesh.new()       # Bright inner serum core & bubbles
    bm_glass = bmesh.new()      # Translucent containment glass cylinders
    bm_red = bmesh.new()        # Emergency intercom / status indicators

    # ---- A. WEST & EAST CLASSIC NYC TILED SUBWAY STATION WALLS ----
    wall_h = 1.15
    wall_bot = -0.055  # Seats cleanly into lowered plinth top (-0.048)
    wall_top = z_gnd + wall_h
    wall_sz = wall_top - wall_bot
    wall_zc = 0.5 * (wall_bot + wall_top)
    y_wall = 4.220   # Exact front face of tile wall
    y_back = 4.440   # Exact back face of tile wall
    y_mid = 0.5 * (y_wall + y_back)  # 4.330

    for side_s in (-1.0, 1.0):
        x_out = side_s * 9.04
        x_in = side_s * 3.08  # Stops cleanly at Oscorp chamber outer side wall (3.08), zero overlap!
        xc = (x_out + x_in) * 0.5
        wlen = abs(x_out - x_in)  # 5.96

        bm_append_box(bm_tile, (xc, y_mid, wall_zc), (wlen, 0.22, wall_sz))
        # Base curb embedded 20mm into tile wall ([4.190, 4.240]) so its back face never matches 4.220 attachments!
        bm_append_box(bm_conc_dk, (xc, 4.215, z_gnd + 0.055), (wlen - 0.04, 0.050, 0.110))

        # Matte-black museum cutaway coping & exterior back casing (butt-jointed, ZERO corner overlaps!)
        # Back vertical wall: |x| in [3.08, 9.16], y in [4.44, 4.53]
        bx_len = 9.16 - 3.08
        bx_c = side_s * (3.08 + bx_len * 0.5)
        bm_append_box(bm_black, (bx_c, 4.485, wall_zc), (bx_len, 0.09, wall_sz))
        # Trim strictly outside Oscorp side casing (|x| in [3.25, 9.14]) so zero overlap at y=4.53!
        tx_len = 9.14 - 3.25
        tx_c = side_s * (3.25 + tx_len * 0.5)
        bm_append_box(bm_trim, (tx_c, 4.538, 0.56), (tx_len, 0.016, 0.042))
        # Outer end vertical cap: |x| in [9.04, 9.16], y in [4.22, 4.44] (stops cleanly at y=4.44!)
        bm_append_box(bm_black, (side_s * 9.10, y_mid, wall_zc), (0.12, 0.22, wall_sz))
        # Top coping strictly ON TOP (z in [wall_top, wall_top + 0.068]): |x| in [3.23, 9.16], y in [4.22, 4.53]
        cx_len = 9.16 - 3.23
        cx_c = side_s * (3.23 + cx_len * 0.5)
        bm_append_box(bm_black, (cx_c, 4.375, wall_top + 0.034), (cx_len, 0.31, 0.068), bevel=0.008)

        # Dark-green riveted NYC steel wall pilasters (shaft starts strictly above base curb z=0.102!)
        for px in (3.72, 5.95, 8.22):
            wx = side_s * px
            sh_bot = z_gnd + 0.110
            sh_h = wall_top - sh_bot - 0.010
            bm_append_box(bm_green, (wx, 4.195, sh_bot + sh_h * 0.5), (0.14, 0.050, sh_h), bevel=0.005)
            # Iron base strictly in front of base curb ([4.154, 4.190], zero overlap!)
            bm_append_box(bm_iron, (wx, 4.172, z_gnd + 0.055), (0.165, 0.036, 0.110))

        # Warm Recessed Amber Subway Wall Sconces under chamfered dark steel hoods (non-overlapping Z!)
        for sx_off in (4.82, 7.08):
            wx = side_s * sx_off
            bm_append_box(bm_iron, (wx, 4.178, 0.968), (0.76, 0.084, 0.056), bevel=0.007)
            bm_append_box(bm_amber, (wx, 4.186, 0.922), (0.66, 0.068, 0.036))

        # Classic NYC White-on-Black Enamel Station Name Plaques (+24mm black plaque, +16mm ivory text!)
        for sign_x in (4.82, 7.08):
            wx = side_s * sign_x
            bm_append_box(bm_black, (wx, 4.208, 0.745), (0.94, 0.024, 0.135))
            bm_append_box(bm_ivory, (wx, 4.188, 0.778), (0.86, 0.016, 0.012))
            bm_append_box(bm_ivory, (wx, 4.188, 0.712), (0.86, 0.016, 0.012))
            bm_append_box(bm_ivory, (wx - 0.10, 4.188, 0.745), (0.42, 0.016, 0.034))
            bm_append_box(bm_ivory, (wx + 0.25, 4.188, 0.745), (0.18, 0.016, 0.034))

        # Metallic Ticket Kiosks / MetroCard Alcoves & Station Utility Cabinets (by >= 4.078 > 4.050, >=16mm steps!)
        if side_s < 0:
            # West wing: Metallic double-bay ticket booth / MetroCard vending kiosk at x=-4.82 (y in [4.110, 4.220])
            bm_append_box(bm_iron, (-4.82, 4.165, 0.31), (0.82, 0.110, 0.58), bevel=0.008)
            for dx in (-0.19, 0.19):
                bm_append_box(bm_steel, (-4.82 + dx, 4.102, 0.33), (0.30, 0.016, 0.44))
                bm_append_box(bm_amber, (-4.82 + dx, 4.086, 0.45), (0.19, 0.016, 0.095))
            # West wall-mounted NYC subway map glass cabinet at x=-7.08 (strictly above curb!)
            bm_append_box(bm_iron, (-7.08, 4.200, 0.38), (0.84, 0.040, 0.44))
            bm_append_box(bm_ivory, (-7.08, 4.172, 0.38), (0.72, 0.016, 0.34))
        else:
            # East wing: Terracotta/rust NYC ticket/emergency intercom booth + locker (y in [4.110, 4.220])
            bm_append_box(bm_kiosk, (4.82, 4.165, 0.32), (0.46, 0.110, 0.60), bevel=0.008)
            bm_append_box(bm_steel, (4.82, 4.102, 0.40), (0.28, 0.016, 0.24))
            bm_append_box(bm_red, (4.82, 4.102, 0.56), (0.11, 0.016, 0.038))
            bm_append_box(bm_iron, (7.08, 4.165, 0.36), (0.64, 0.110, 0.60), bevel=0.006)
            bm_append_box(bm_steel, (7.08, 4.102, 0.36), (0.54, 0.016, 0.50))

        # Industrial Copper & Iron Wall Conduits flanking the breach!
        for pz in (0.34, 0.62, 0.84):
            bm_append_tube_path(
                bm_copper,
                [(side_s * 3.60, 4.185, pz), (side_s * 3.12, 4.185, pz)],
                radius=0.022, segs=6,
            )
        bm_append_tube_path(
            bm_copper,
            [(side_s * 3.38, 4.185, 0.11), (side_s * 3.38, 4.185, 0.92)],
            radius=0.025, segs=6,
        )

    # ---- B. ASYMMETRIC JAGGED TORN CONCRETE & EXPOSED REBAR BREACH WALLS ----
    # Stepped blast depths (0.24 -> 0.21 -> 0.18 -> 0.15) prevent coplanar overlap between adjacent chunks!
    west_breach = [
        (-2.76, 1.02, 0.34, 0.24,  -5.0),
        (-2.48, 0.72, 0.34, 0.21,   8.0),
        (-2.18, 0.44, 0.36, 0.18, -10.0),
        (-1.86, 0.25, 0.32, 0.15,   6.0),
    ]
    east_breach = [
        ( 2.76, 1.06, 0.34, 0.24,   7.0),
        ( 2.46, 0.80, 0.34, 0.21,  -6.0),
        ( 2.16, 0.52, 0.36, 0.18,   9.0),
        ( 1.84, 0.28, 0.32, 0.15,  -8.0),
    ]
    for side_s, chunks in [(-1.0, west_breach), (1.0, east_breach)]:
        for wx, ch_h, ch_w, ch_d, tilt in chunks:
            bm_append_box(
                bm_conc, (wx, y_mid - 0.01, z_gnd + ch_h * 0.5),
                (ch_w, ch_d, ch_h), rot_deg(roll=tilt), bevel=0.016,
            )
            if ch_h > 0.50:
                # Tile shard mounted 20mm strictly in front of tilted concrete face (zero overlap!)
                y_shard = (y_mid - 0.01) - ch_d * 0.5 - 0.010
                bm_append_box(bm_tile, (wx, y_shard, z_gnd + ch_h * 0.48), (ch_w * 0.82, 0.020, ch_h * 0.76), rot_deg(roll=tilt))

        # Dense tangled exposed rusty rebar lattice jutting into the blast opening!
        for rz, rlen in [(0.88, 0.46), (0.74, 0.56), (0.58, 0.62), (0.42, 0.58), (0.28, 0.48), (0.16, 0.36)]:
            rx_start = side_s * (2.74 - (0.90 - rz) * 0.58)
            rx_end = rx_start - side_s * rlen
            bm_append_tube_path(
                bm_iron,
                [
                    (rx_start, y_mid - 0.02, rz),
                    ((rx_start + rx_end) * 0.5, y_mid - 0.06, rz + 0.03),
                    (rx_end, y_mid - 0.01, rz - 0.05),
                ],
                radius=0.013, segs=5,
            )
        for vx_off, vh in [(2.46, 0.72), (2.22, 0.56), (1.98, 0.42), (1.76, 0.32)]:
            bm_append_tube_path(
                bm_iron,
                [(side_s * vx_off, y_mid - 0.04, 0.06), (side_s * (vx_off - 0.05), y_mid - 0.05, vh)],
                radius=0.011, segs=5,
            )

        # Shattered concrete blast rubble tumbling around the breach walls (strictly by >= 4.10!)
        for dx_r, dy_r, sz, yaw_r in [
            (2.58, 4.24, 0.15,  24.0),
            (2.24, 4.26, 0.17, -32.0),
            (1.90, 4.30, 0.14,  48.0),
            (1.56, 4.34, 0.12, -18.0),
            (2.42, 4.54, 0.16,  15.0),
            (2.04, 4.58, 0.13, -40.0),
            (1.70, 4.64, 0.11,  28.0),
        ]:
            bm_append_box(
                bm_conc, (side_s * dx_r, dy_r, z_gnd + sz * 0.42),
                (sz * 1.35, sz * 0.95, sz * 0.72),
                rot_deg(pitch=12.0, yaw=yaw_r * side_s), bevel=0.012,
            )

    # ---- C. DEEP RECESSED CUTAWAY BREACHED OSCORP BIO-LAB CHAMBER (by = +4.22 .. +5.81) ----
    vx_in = 3.00
    vy_back = 5.58
    ch_h = 1.28
    ch_bot = -0.055  # Seats solidly into lowered plinth top (-0.048)
    ch_top = z_gnd + ch_h
    ch_sz = ch_top - ch_bot
    ch_zc = 0.5 * (ch_bot + ch_top)

    # Emerald-lit Oscorp concrete laboratory floor slab + glowing emerald floor grate lines (>=14mm steps!)
    bm_append_box(bm_osfloor, (0.0, 4.92, z_gnd - 0.025), (vx_in * 2.0 + 0.04, 1.46, 0.05))
    bm_append_box(bm_serum, (0.0, 4.56, z_gnd + 0.008), (5.36, 0.050, 0.016))
    bm_append_box(bm_iron, (0.0, 4.56, z_gnd + 0.023), (5.40, 0.012, 0.014))

    # Oscorp chamber armored interior back & side walls (butt-jointed at y=5.50, ZERO corner overlap!)
    bm_append_box(bm_oswall, (0.0, vy_back, ch_zc), (vx_in * 2.0 + 0.16, 0.16, ch_sz))
    for side_s in (-1.0, 1.0):
        bm_append_box(bm_oswall, (side_s * vx_in, 4.86, ch_zc), (0.16, 1.28, ch_sz))

    # Matte-black museum architectural cutaway outer casing (butt-jointed cleanly, ZERO overlaps!)
    # Back vertical casing: x in [-3.23, +3.23], y in [5.66, 5.81]
    bm_append_box(bm_black, (0.0, 5.735, ch_zc), (vx_in * 2.0 + 0.46, 0.15, ch_sz))
    bm_append_box(bm_trim, (0.0, 5.818, 0.58), (vx_in * 2.0 + 0.42, 0.016, 0.045))
    # Back top coping strictly ON TOP (z in [ch_top, ch_top + 0.068]): x in [-3.23, +3.23], y in [5.50, 5.81]
    bm_append_box(bm_black, (0.0, 5.655, ch_top + 0.034), (vx_in * 2.0 + 0.46, 0.31, 0.068), bevel=0.008)
    for side_s in (-1.0, 1.0):
        # Side vertical casing: |x| in [3.08, 3.23], y in [4.53, 5.66] (stops cleanly at subway back & vault back!)
        bm_append_box(bm_black, (side_s * 3.155, 5.095, ch_zc), (0.15, 1.13, ch_sz))
        bm_append_box(bm_trim, (side_s * 3.238, 5.095, 0.58), (0.016, 1.08, 0.045))
        # Side top coping strictly ON TOP: |x| in [2.92, 3.23], y in [4.22, 5.50] (stops cleanly at back coping!)
        bm_append_box(bm_black, (side_s * 3.075, 4.86, ch_top + 0.034), (0.31, 1.28, 0.068), bevel=0.008)

    # Heavy vertical industrial steel bay dividers & twin horizontal overhead copper bio-manifolds
    for rx in (-2.62, -1.74, -0.80, 0.14, 1.08, 2.02, 2.78):
        bm_append_box(bm_iron, (rx, vy_back - 0.120, z_gnd + ch_h * 0.5), (0.12, 0.080, ch_h - 0.04))
    for pz in (0.98, 1.14):
        bm_append_tube_path(
            bm_copper,
            [(-2.88, vy_back - 0.14, pz), (2.88, vy_back - 0.14, pz)],
            radius=0.034, segs=6,
        )
    bm_append_box(bm_serum, (0.0, vy_back - 0.172, 1.21), (5.52, 0.024, 0.026))

    # --- 5 TOWERING GLOWING EMERALD-GREEN OSCORP SERUM VATS IN CHAMBER ---
    chamber_vat_xs = (-2.20, -1.26, -0.32, 0.62, 1.56)
    for vx in chamber_vat_xs:
        append_oscorp_vat(
            bm_iron, bm_steel, bm_copper, bm_serum, bm_core, bm_glass, None,
            vx, 5.08, z_gnd, radius=0.285, height=1.04, pipe_dir_y=1.0, add_rubble=False,
        )
        # Overhead curved pipe manifold arch tying vat dome straight into back wall pipe
        bm_append_tube_path(
            bm_copper,
            [(vx, 5.32, 1.12), (vx, vy_back - 0.14, 1.14)],
            radius=0.030, segs=6,
        )
        # Radiant emerald floor light-spill halo under each chamber serum vat (14mm proud of floor!)
        bm_append_cyl(bm_serum, (vx, 5.02, z_gnd + 0.007), 0.36, 0.36, 0.014, segs=12)

    # --- GLOWING OSCORP BIO-LAB COMPUTER TERMINAL CONSOLE (right corner of vault, >=16mm screen steps!) ---
    tx, ty = 2.42, 5.10
    bm_append_box(bm_iron, (tx, ty, z_gnd + 0.28), (0.50, 0.46, 0.56), bevel=0.010)
    bm_append_box(bm_steel, (tx, ty - 0.19, z_gnd + 0.52), (0.46, 0.19, 0.05), rot_deg(pitch=18.0))
    bm_append_box(bm_iron, (tx, ty + 0.04, z_gnd + 0.73), (0.48, 0.34, 0.36), bevel=0.010)
    bm_append_box(bm_serum, (tx, ty - 0.138, z_gnd + 0.74), (0.38, 0.016, 0.24))
    bm_append_box(bm_core, (tx - 0.06, ty - 0.154, z_gnd + 0.77), (0.18, 0.016, 0.045))
    bm_append_box(bm_core, (tx + 0.04, ty - 0.154, z_gnd + 0.68), (0.26, 0.016, 0.034))
    bm_append_box(bm_amber, (tx + 0.15, ty - 0.23, z_gnd + 0.545), (0.08, 0.04, 0.018))
    bm_append_box(bm_red, (tx - 0.15, ty - 0.23, z_gnd + 0.545), (0.06, 0.04, 0.018))

    # Secondary industrial server bank on far-West side wall (+16mm proud LEDs!)
    bm_append_box(bm_iron, (-2.84, 4.64, z_gnd + 0.46), (0.16, 0.50, 0.90), bevel=0.008)
    bm_append_box(bm_serum, (-2.752, 4.64, z_gnd + 0.68), (0.016, 0.30, 0.048))
    bm_append_box(bm_amber, (-2.752, 4.64, z_gnd + 0.55), (0.016, 0.30, 0.036))

    objs.append(bm_to_obj(bm_tile, "Backdrop_SubwayTileWalls", mats["tile_wall"], box_uv_scale=1.4))
    objs.append(bm_to_obj(bm_black, "Backdrop_CutawayCasing", mats["cutaway_black"]))
    objs.append(bm_to_obj(bm_trim, "Backdrop_CasingRevealTrim", mats["plinth_trim"]))
    objs.append(bm_to_obj(bm_conc, "Backdrop_BreachConcrete", mats["concrete"]))
    objs.append(bm_to_obj(bm_conc_dk, "Backdrop_WallBaseTrim", mats["concrete_dark"]))
    objs.append(bm_to_obj(bm_oswall, "Backdrop_OscorpWalls", mats["oscorp_wall"]))
    objs.append(bm_to_obj(bm_osfloor, "Backdrop_OscorpFloor", mats["oscorp_floor"]))
    objs.append(bm_to_obj(bm_green, "Backdrop_WallPilasters", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_iron, "Backdrop_IronRebarAndHardware", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_steel, "Backdrop_KioskSteel", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_copper, "Backdrop_CopperConduits", mats["copper"]))
    objs.append(bm_to_obj(bm_kiosk, "Backdrop_StationKiosk", mats["kiosk_orange"]))
    objs.append(bm_to_obj(bm_ivory, "Backdrop_StationSignText", mats["sign_ivory"]))
    objs.append(bm_to_obj(bm_amber, "Backdrop_WallSconcesAmber", mats["glow_amber"]))
    objs.append(bm_to_obj(bm_serum, "Backdrop_VaultVatsEmerald", mats["glow_emerald"], smooth=True))
    objs.append(bm_to_obj(bm_core, "Backdrop_VaultVatsCore", mats["glow_emerald_core"], smooth=True))
    objs.append(bm_to_obj(bm_glass, "Backdrop_VaultVatsGlass", mats["vat_glass"], smooth=True))
    objs.append(bm_to_obj(bm_red, "Backdrop_StatusLightsRed", mats["glow_red"]))
    return objs


# ---------------------------------------------------------------------------
# 7. 12 Hindering Cover Tiles (z <= 0.34, Rim-Clustered, Centers Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    All 12 hindering tiles:
      [(3,3),(14,4),(6,2),(11,2),(6,5),(11,5),(1,4),(16,3),(8,6),(9,6),(4,0),(13,0)]
    Low-profile NYC Subway & Oscorp cover props strictly <= 0.33m above floor
    and clustered along outer tile rims/corners (min_r >= 0.34m from tile center!)
    so miniature bases stand cleanly inside every cover tile:
      - Brushed stainless-steel NYC turnstile gates with dark swipe tops & chrome tripods
      - Bold yellow/black striped sawhorse barricades with glowing amber beacons
      - Flared trapezoidal concrete Jersey blast barriers
      - Wheeled steel subway luggage hand-truck carts with strapped suitcases
      - Ribbed industrial rust-red, hazard-yellow & glowing Oscorp bio-hazard drums
      - Trackside signal relay cabinets, stacked timber ties & concrete blast rubble!
    """
    objs = []
    z_gnd = elev_z(0)

    bm_turn = bmesh.new()
    bm_steel = bmesh.new()
    bm_bright = bmesh.new()
    bm_dark = bmesh.new()
    bm_conc = bmesh.new()
    bm_hy = bmesh.new()
    bm_hb = bmesh.new()
    bm_rust = bmesh.new()
    bm_wood = bmesh.new()
    bm_em = bmesh.new()
    bm_amber = bmesh.new()

    def add_turnstile_row(cx, cy, yaw_deg=0.0):
        """3 brushed-stainless NYC subway turnstile pedestals + chrome tripod bars (h=0.315, depth=0.11)."""
        rm = rot_deg(yaw=yaw_deg)
        for lx in (-0.27, 0.0, 0.27):
            p = Vector((cx, cy, 0.0)) + rm @ Vector((lx, 0.0, 0.0))
            bm_append_box(bm_turn, (p.x, p.y, z_gnd + 0.148), (0.105, 0.110, 0.295), rm, bevel=0.009)
            bm_append_box(bm_dark, (p.x, p.y, z_gnd + 0.304), (0.112, 0.118, 0.024), rm, bevel=0.004)
            # Tiny glowing green entry arrow light on top front (16mm proud of pedestal!)
            p_dot = Vector((cx, cy, z_gnd + 0.255)) + rm @ Vector((lx, -0.063, 0.0))
            bm_append_box(bm_em, p_dot, (0.036, 0.016, 0.024), rm)
            if lx < 0.20:
                p_arm = Vector((cx, cy, 0.0)) + rm @ Vector((lx + 0.11, 0.0, 0.0))
                bm_append_box(bm_bright, (p_arm.x, p_arm.y, z_gnd + 0.225), (0.13, 0.020, 0.020), rm @ rot_deg(roll=18.0))
                bm_append_box(bm_bright, (p_arm.x, p_arm.y, z_gnd + 0.155), (0.12, 0.020, 0.020), rm @ rot_deg(roll=-22.0))

    def add_sawhorse_barricade(cx, cy, yaw_deg=0.0, length=0.54):
        """Bold NYC yellow/black diagonal-striped sawhorse barricade + amber flasher beacon (14mm proud stripes!)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_hy, (cx, cy, z_gnd + 0.248), (length, 0.024, 0.092), rm, bevel=0.004)
        for sx in (-0.18, 0.0, 0.18):
            if abs(sx) < length * 0.42:
                ps = Vector((cx, cy, z_gnd + 0.248)) + rm @ Vector((sx, 0.0, 0.0))
                bm_append_box(bm_hb, ps, (0.072, 0.052, 0.088), rm @ rot_deg(roll=22.0))
        bm_append_box(bm_dark, (cx, cy, z_gnd + 0.11), (length * 0.86, 0.024, 0.032), rm)
        for lx in (-length * 0.38, length * 0.38):
            for ly_s, pitch_a, lx_off in ((-0.026, 12.0, -0.004), (0.026, -12.0, 0.004)):
                pl = Vector((cx, cy, z_gnd + 0.146)) + rm @ Vector((lx + lx_off, ly_s, 0.0))
                bm_append_box(bm_dark, pl, (0.028, 0.024, 0.292), rm @ rot_deg(pitch=pitch_a))
        # Tiny flashing amber barricade warning beacon on corner (top z = 0.320 <= 0.34!)
        pb = Vector((cx, cy, z_gnd + 0.306)) + rm @ Vector((length * 0.32, 0.0, 0.0))
        bm_append_cyl(bm_amber, pb, 0.022, 0.022, 0.026, segs=8)

    def add_luggage_cart(cx, cy, yaw_deg=0.0):
        """Compact NYC wheeled steel subway hand-truck/luggage cart (h=0.295, 14mm proud strap!)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_steel, (cx, cy, z_gnd + 0.066), (0.31, 0.128, 0.026), rm, bevel=0.004)
        for wx in (-0.11, 0.11):
            for wy in (-0.046, 0.046):
                pw = Vector((cx, cy, z_gnd + 0.028)) + rm @ Vector((wx, wy, 0.0))
                bm_append_cyl(bm_hb, pw, 0.028, 0.028, 0.022, rm @ rot_deg(pitch=90.0), segs=8)
        for hy in (-0.052, 0.052):
            ph = Vector((cx, cy, z_gnd + 0.178)) + rm @ Vector((0.140, hy, 0.0))
            bm_append_box(bm_bright, ph, (0.020, 0.020, 0.225), rm)
        ptop = Vector((cx, cy, z_gnd + 0.290)) + rm @ Vector((0.140, 0.0, 0.0))
        bm_append_box(bm_bright, ptop, (0.022, 0.128, 0.022), rm)
        pc = Vector((cx, cy, z_gnd + 0.148)) + rm @ Vector((-0.03, 0.0, 0.0))
        bm_append_box(bm_rust, pc, (0.165, 0.094, 0.125), rm, bevel=0.008)
        bm_append_box(bm_hy, pc, (0.034, 0.122, 0.153), rm)

    def add_jersey_barrier(cx, cy, yaw_deg=0.0, length=0.58):
        """Flared trapezoidal weathered concrete Jersey blast barrier (14mm proud hazard band!)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_conc, (cx, cy, z_gnd + 0.048), (length, 0.128, 0.096), rm, bevel=0.010)
        bm_append_box(bm_conc, (cx, cy, z_gnd + 0.130), (length - 0.01, 0.098, 0.090), rm, bevel=0.008)
        bm_append_box(bm_conc, (cx, cy, z_gnd + 0.235), (length - 0.02, 0.058, 0.140), rm, bevel=0.009)
        bm_append_box(bm_hy, (cx, cy, z_gnd + 0.275), (length * 0.76, 0.086, 0.034), rm)

    def add_industrial_drum(cx, cy, color="rust", tipped=False, yaw_deg=0.0, bio_glow=False):
        """55-gallon industrial barrel (upright h=0.29, 14-16mm proud ribs & bio-glow!)."""
        dst = bm_rust if color == "rust" else (bm_hy if color == "yellow" else bm_dark)
        if not tipped:
            bm_append_cyl(dst, (cx, cy, z_gnd + 0.145), 0.068, 0.068, 0.29, segs=10)
            for rz in (0.08, 0.21):
                bm_append_cyl(bm_dark, (cx, cy, z_gnd + rz), 0.082, 0.082, 0.018, segs=10)
            if bio_glow:
                bm_append_cyl(bm_em, (cx, cy, z_gnd + 0.145), 0.084, 0.084, 0.040, segs=10)
        else:
            rm = rot_deg(roll=90.0, yaw=yaw_deg)
            bm_append_cyl(dst, (cx, cy, z_gnd + 0.074), 0.072, 0.072, 0.24, rm, segs=10)

    def add_rubble_cluster(cx, cy, yaw_deg=0.0, spread=0.12):
        """Angular fractured concrete blast rubble chunks (h <= 0.22)."""
        rm = rot_deg(yaw=yaw_deg)
        for lx, ly, sx, sy, sz, ya in [
            (-spread * 0.65,  0.00, 0.135, 0.092, 0.155,  18.0),
            ( spread * 0.55,  0.01, 0.115, 0.092, 0.125, -26.0),
            ( 0.00,          -0.01, 0.105, 0.082, 0.195,  35.0),
        ]:
            p = Vector((cx, cy, z_gnd + sz * 0.48)) + rm @ Vector((lx, ly, 0.0))
            bm_append_box(bm_conc, p, (sx, sy, sz), rm @ rot_deg(pitch=10.0, yaw=ya), bevel=0.009)

    def add_signal_box(cx, cy, yaw_deg=0.0):
        """Trackside NYC steel signal relay box with glowing amber indicator (16mm proud LED!)."""
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_dark, (cx, cy, z_gnd + 0.15), (0.145, 0.098, 0.30), rm, bevel=0.008)
        bm_append_box(bm_steel, (cx, cy, z_gnd + 0.306), (0.160, 0.114, 0.022), rm, bevel=0.004)
        p_led = Vector((cx, cy, z_gnd + 0.245)) + rm @ Vector((0.0, -0.057, 0.0))
        bm_append_box(bm_amber, p_led, (0.060, 0.016, 0.036), rm)

    # ---- Populate all 12 Hindering Tiles strictly on outer rims/corners (center r < 0.34 CLEAR!) ----

    # 1 & 2. (4,0) and (13,0) — North Concourse Gleaming Brushed-Steel NYC Turnstile Gates!
    for gx, gy, corner_s in [(4, 0, -1.0), (13, 0, 1.0)]:
        bx, by = tile_xy(gx, gy, W, H)
        add_turnstile_row(bx, by + 0.432, yaw_deg=0.0)
        add_rubble_cluster(bx + corner_s * 0.41, by - 0.38, yaw_deg=20.0 * corner_s, spread=0.08)

    # 3 & 4. (6,2) and (11,2) — Breached Oscorp Lab Threshold: Sawhorses, Bio-Drums & Blast Rubble!
    bx, by = tile_xy(6, 2, W, H)
    add_sawhorse_barricade(bx - 0.43, by, yaw_deg=90.0, length=0.52)
    add_rubble_cluster(bx + 0.39, by + 0.41, yaw_deg=12.0, spread=0.10)
    add_industrial_drum(bx - 0.39, by + 0.39, color="dark", bio_glow=True)

    bx, by = tile_xy(11, 2, W, H)
    add_sawhorse_barricade(bx + 0.43, by, yaw_deg=-90.0, length=0.52)
    add_rubble_cluster(bx - 0.39, by + 0.41, yaw_deg=-12.0, spread=0.10)
    add_industrial_drum(bx + 0.39, by + 0.39, color="dark", bio_glow=True)

    # 5 & 6. (6,5) and (11,5) — South Trackside Concourse: Luggage Cart, Sawhorses & Industrial Drums!
    bx, by = tile_xy(6, 5, W, H)
    add_luggage_cart(bx - 0.04, by - 0.42, yaw_deg=0.0)
    add_sawhorse_barricade(bx - 0.43, by + 0.04, yaw_deg=90.0, length=0.46)
    add_rubble_cluster(bx + 0.40, by - 0.40, yaw_deg=25.0, spread=0.07)

    bx, by = tile_xy(11, 5, W, H)
    add_sawhorse_barricade(bx + 0.43, by + 0.04, yaw_deg=-90.0, length=0.46)
    add_industrial_drum(bx + 0.38, by - 0.40, color="rust")
    add_industrial_drum(bx + 0.18, by - 0.42, color="yellow")
    add_industrial_drum(bx - 0.38, by - 0.40, color="rust", tipped=True, yaw_deg=32.0)

    # 7 & 8. (8,6) and (9,6) — South Central Concourse: Jersey Barrier, Luggage Cart, Sawhorse & Bio-Drums!
    bx, by = tile_xy(8, 6, W, H)
    add_jersey_barrier(bx, by - 0.425, yaw_deg=0.0, length=0.58)
    add_luggage_cart(bx - 0.42, by + 0.18, yaw_deg=90.0)

    bx, by = tile_xy(9, 6, W, H)
    add_sawhorse_barricade(bx, by - 0.43, yaw_deg=0.0, length=0.56)
    add_industrial_drum(bx + 0.40, by + 0.38, color="dark", bio_glow=True)
    add_industrial_drum(bx + 0.41, by + 0.19, color="yellow")

    # 9 & 10. (3,3) and (14,4) — Trackside Blast Rubble & Stacked Timber Crossties!
    bx, by = tile_xy(3, 3, W, H)
    add_rubble_cluster(bx, by + 0.425, yaw_deg=0.0, spread=0.14)
    for tz in (0.03, 0.095):
        bm_append_box(bm_wood, (bx - 0.42, by - 0.18, z_gnd + tz), (0.095, 0.34, 0.055), rot_deg(yaw=4.0))

    bx, by = tile_xy(14, 4, W, H)
    add_rubble_cluster(bx, by - 0.425, yaw_deg=180.0, spread=0.14)
    for tz in (0.03, 0.095):
        bm_append_box(bm_wood, (bx + 0.42, by + 0.18, z_gnd + tz), (0.095, 0.34, 0.055), rot_deg(yaw=-4.0))

    # 11 & 12. (1,4) and (16,3) — Outer Track Tunnel Signal Relay Boxes, Drums & Barricades!
    bx, by = tile_xy(1, 4, W, H)
    add_signal_box(bx - 0.42, by - 0.22, yaw_deg=90.0)
    add_industrial_drum(bx - 0.40, by + 0.36, color="rust")
    add_rubble_cluster(bx + 0.10, by - 0.425, yaw_deg=180.0, spread=0.10)

    bx, by = tile_xy(16, 3, W, H)
    add_signal_box(bx + 0.42, by + 0.22, yaw_deg=-90.0)
    add_sawhorse_barricade(bx + 0.43, by - 0.14, yaw_deg=-90.0, length=0.44)
    add_rubble_cluster(bx - 0.10, by + 0.425, yaw_deg=0.0, spread=0.10)

    objs.append(bm_to_obj(bm_turn, "Cover_TurnstilesStainless", mats["steel_train"]))
    objs.append(bm_to_obj(bm_steel, "Cover_CartSteel", mats["steel_mid"]))
    objs.append(bm_to_obj(bm_bright, "Cover_ChromeRails", mats["steel_bright"]))
    objs.append(bm_to_obj(bm_dark, "Cover_IronHardware", mats["steel_dark"]))
    objs.append(bm_to_obj(bm_conc, "Cover_ConcreteRubble", mats["concrete"]))
    objs.append(bm_to_obj(bm_hy, "Cover_HazardYellow", mats["haz_yellow"]))
    objs.append(bm_to_obj(bm_hb, "Cover_HazardBlack", mats["haz_black"]))
    objs.append(bm_to_obj(bm_rust, "Cover_RustDrums", mats["rust_red"]))
    objs.append(bm_to_obj(bm_wood, "Cover_TimberTies", mats["wood_tie"]))
    objs.append(bm_to_obj(bm_em, "Cover_BioHazardGlow", mats["glow_emerald"]))
    objs.append(bm_to_obj(bm_amber, "Cover_BeaconAmber", mats["glow_amber"]))
    return objs


# ---------------------------------------------------------------------------
# Programmatic Tactical Grid & Contract QA Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    """
    Strictly verify:
      - Cutaway North back wall & Oscorp vault stay outside playable grid (min by > 4.05)
      - South edge stays completely open (max z <= 0.045 for by < -4.02)
      - 3D steel rails strictly low-profile (max z <= 0.015)
      - Both Express Subway Cars stay strictly within their 4-tile footprints
      - Both Arena Oscorp Bio-Vats stay strictly within (7,1) & (10,1)
      - All 12 Hindering Cover tiles stay z <= 0.340 above floor & rim-clustered (min_r >= 0.335)
      - All 8 Platform Corner I-Beam Columns stay >= 0.42m clear of every platform tile center
    """
    z_gnd = elev_z(0)
    backdrop_min_y = 1e9
    south_edge_max_z = -1e9
    rail_max_z = -1e9
    hind_max_z = -1e9
    hind_min_r = 1e9
    vat_max_off = 0.0
    col_min_r = 1e9
    train_n_err = 0.0
    train_s_err = 0.0

    for o in objs:
        if o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith("Backdrop_"):
                backdrop_min_y = min(backdrop_min_y, wp.y)
            if wp.y < -4.02:
                south_edge_max_z = max(south_edge_max_z, wp.z)
            if o.name.startswith("Tracks_"):
                rail_max_z = max(rail_max_z, wp.z)
            if o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)
            if o.name.startswith("OscorpVats_"):
                best_off = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in ARENA_VAT_TILES
                )
                vat_max_off = max(vat_max_off, best_off)
            if o.name in ("Platforms_IbeamColumns", "Platforms_IbeamTrim", "Platforms_ColumnPlaques", "Platforms_ColumnSigns"):
                if wp.z > elev_z(1) - 0.01:
                    best_r = min(
                        math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                        for gx, gy in ELEV_TILES
                    )
                    col_min_r = min(col_min_r, best_r)
            if o.name.startswith("SubwayCars_"):
                if wp.y >= 0.0:
                    err_x = max(0.0, -4.0 - wp.x, wp.x - 0.0)
                    err_y = max(0.0, 0.0 - wp.y, wp.y - 1.0)
                    train_n_err = max(train_n_err, err_x, err_y)
                else:
                    err_x = max(0.0, 0.0 - wp.x, wp.x - 4.0)
                    err_y = max(0.0, -1.0 - wp.y, wp.y - 0.0)
                    train_s_err = max(train_s_err, err_x, err_y)

    print(f"[QA CHECK] North Backdrop min by = {backdrop_min_y:.3f} (contract > 4.050)")
    print(f"[QA CHECK] South Open Edge max Z = {south_edge_max_z:.3f} (contract <= 0.045)")
    print(f"[QA CHECK] 3D Steel Rails max Z = {rail_max_z:.3f} (contract <= 0.015)")
    print(f"[QA CHECK] Express Trains footprint overflow: N={train_n_err:.4f}, S={train_s_err:.4f} (<= 0.01)")
    print(f"[QA CHECK] Arena Oscorp Vats max tile half-extent = {vat_max_off:.3f} (<= 0.490)")
    print(f"[QA CHECK] Hindering Cover max Z above floor = {hind_max_z - z_gnd:.3f} (<= 0.340), min center radius = {hind_min_r:.3f}")
    print(f"[QA CHECK] Platform I-Beam Columns min tile-center radius = {col_min_r:.3f} (>= 0.420)")

    assert backdrop_min_y > 4.050, f"Backdrop intrudes into playable board! min by = {backdrop_min_y:.3f}"
    assert south_edge_max_z <= 0.045, f"South edge blocked! max Z = {south_edge_max_z:.3f}"
    assert rail_max_z <= 0.015, f"Steel rails too tall! max Z = {rail_max_z:.3f}"
    assert train_n_err <= 0.010 and train_s_err <= 0.010, f"Subway train spills outside 4-tile footprint! N={train_n_err}, S={train_s_err}"
    assert vat_max_off <= 0.490, f"Arena Oscorp vat spills outside blocking tile! {vat_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall! {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.335, f"Hindering cover encroaches on tile center! min_r = {hind_min_r:.3f}"
    assert col_min_r >= 0.420, f"Platform I-beam column encroaches on walkable center! min_r = {col_min_r:.3f}"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_subway_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_subway_board_and_rails(mats))
    objs.extend(build_subway_plinth_frame(mats))
    objs.extend(build_platforms_stairs_and_columns(mats))
    objs.extend(build_subway_express_trains(mats))
    objs.extend(build_arena_oscorp_vats(mats))
    objs.extend(build_north_backdrop_and_oscorp_vault(mats))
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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\subway_audit.png"

    export_diorama_dual(
        "diorama_subway",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Tracks_",
            "Frame_",
            "Platforms_",
            "SubwayCars_",
            "OscorpVats_",
            "Backdrop_",
            "Cover_",
        ),
        mobile_max_verts=30000,
    )

    glb_path = os.path.join(models_dir, "diorama_subway.glb")
    sample_markers = [
        (8, 7, 0, "#3b82f6"),   # South concourse center
        (2, 3, 0, "#22c55e"),   # North sunken railway track
        (3, 1, 1, "#f59e0b"),   # NW Elevated NYC platform
        (14, 5, 1, "#ef4444"),  # SE Elevated NYC platform
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_subway_diorama()
