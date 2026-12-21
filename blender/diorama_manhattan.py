"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
DOWNTOWN MANHATTAN (10x8) — High-Resolution PBR Textured Edition (v2 Sculpted)

Museum-grade golden-hour Midtown NYC intersection diorama sculpted faithfully to
the approved Downtown Manhattan concept art and aligned 100% to the 10x8 tactical
square grid contract (TILE_SIZE = 1.0, ELEV_H = 0.45, WALK_EPS = 0.008):

  - Walkable 10x8 Midtown asphalt intersection with white zebra crosswalks,
    double-yellow centerlines, central manhole, granite corner sidewalks, and
    twin elevated brownstone rooftops (`manhattan_board_albedo/normal/rough`
    with exact planar UVs, `manhattan_wall_albedo/normal/rough` on risers).
  - Museum-grade beveled Dark Veined-Slate Stone & Antique Brushed-Brass Plinth
    Frame hugging tightly around a carved paver outer sidewalk apron, complete
    with stepped brass lower molding, brass inner bezel reveal, and 4 bold
    riveted L-shaped stepped brushed-brass corner clasps.
  - North Outer Rim (`by > +4.06`): Dramatic V-Corner Cutaway Cream Art Deco
    Limestone Corner Building (fluted pilasters, deep recessed bronze storefront
    windows, carved geometric spandrels, crenellated crown cornice & true hollow
    museum cutaway interior) + Iconic Dark-Green Wrought-Iron NYC Subway Stair
    Entrance (descending concrete steps, "SUBWAY" fascia, twin glowing emerald
    globe lamps) + Silver NYC Traffic Light Pole, Street Signs & USPS Mailbox.
  - South Outer Edge (`by < -4.08`): Low Sculpted L-Corner Cutaway Cream
    Limestone Wall (`z <= 0.275m`, keeping default camera view 100% open!) with
    recessed wood/bronze basement door, pilasters & copper utility standpipe.
  - 4 Lush Sculpted Deciduous Street Trees in recessed square dark-iron sidewalk
    grates strictly outside the 10x8 playable grid (branching trunks + 30+
    multi-tone sunlit leafy foliage clusters per tree).
  - Twin Elevated Brownstone Storefront Rooftop Terraces at (1,3..4) & (8,3..4)
    (elev=1, z=0.442) with PBR brick parapets, cream limestone dentil cornices,
    classic green-trimmed recessed storefronts & wooden entry doors, galvanized
    rooftop AC units & hatches (`r >= 0.44m` clear), and exterior black cast-iron
    staircases with pipe handrails linking down to (1,5) & (8,2).
  - 4 Blocking Landmarks (strictly `<= 0.48m` half-extent inside assigned tiles):
      * (4,3): Iconic Classic NYC Yellow Checker Cab (checkered side trim,
        rooftop glowing TAXI sign, chrome bumpers/grille, headlights & taillights)
      * (5,4), (2,2), (7,5): 3 Sculpted Green-Roofed Midtown NYC Newsstands with
        curved ribbed barrel-vault awnings, colorful magazine racks, framed side/
        back ad posters & Ornate Black Cast-Iron Twin-Globe Streetlamps.
  - 8 Hindering Cover Tiles (`z <= 0.34m`, center radius `>= 0.31m` clear):
      * (2,5), (7,2): Red-and-Yellow Striped Umbrella NYC Hot-Dog Vendor Carts
      * (3,5), (4,5), (5,2), (6,2): Concrete Jersey Street Barriers + Red Fire
        Hydrants & NYC Traffic Safety Cones
      * (0,3), (9,4): Classic Blue USPS Mailboxes, Red/Green/Yellow Newspaper
        Dispenser Boxes, Red Fire Hydrants & Street Trash Bins.
"""

import json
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
for p in (SCRIPT_DIR, SCRIPTS_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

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
from optimize_glbs import optimize_one

# ---------------------------------------------------------------------------
# Exact 10x8 Tactical Grid Contract (from src/game/map.ts -> MAPS.manhattan)
# ---------------------------------------------------------------------------
W = 10
H = 8

TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

WEST_ROOF_TILES = [(1, 3), (1, 4)]
EAST_ROOF_TILES = [(8, 3), (8, 4)]
ELEV_TILES = set(WEST_ROOF_TILES + EAST_ROOF_TILES)

TAXI_TILE = (4, 3)
NEWSSTAND_TILES = [(5, 4), (2, 2), (7, 5)]
BLOCKING_TILES = {TAXI_TILE} | set(NEWSSTAND_TILES)

HINDERING_TILES = [(3, 5), (6, 2), (4, 5), (5, 2), (2, 5), (7, 2), (0, 3), (9, 4)]

assert len(ELEV_TILES) == 4
assert len(BLOCKING_TILES) == 4
assert len(set(HINDERING_TILES)) == 8
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))


# ---------------------------------------------------------------------------
# Lean Architectural BMesh Primitives (Zero Bloat, Positive Outward Normals)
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


def bm_append_trap_box(bm, center, size, top_scale_x=0.82, top_scale_y=0.82, rot_mat3=None):
    """Append a tapered trapezoidal box (ideal for taxi cabin, Jersey barriers, plinth bevels)."""
    sx, sy, sz = size
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    tx, ty = hx * top_scale_x, hy * top_scale_y
    pts = [
        Vector((-hx, -hy, -hz)), Vector(( hx, -hy, -hz)), Vector(( hx,  hy, -hz)), Vector((-hx,  hy, -hz)),
        Vector((-tx, -ty,  hz)), Vector(( tx, -ty,  hz)), Vector(( tx,  ty,  hz)), Vector((-tx,  ty,  hz)),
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


def bm_append_extrude_x(bm, yz_pts, x0, x1, rot_mat3=None, offset=(0.0, 0.0, 0.0)):
    """Extrude a 2D (y, z) profile along X from x0..x1 (ideal for curved awnings!)."""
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
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(offset)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10, cap_ends=True):
    """Append a crisp cylinder/cone."""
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


def bm_append_sphere(bm, center, radius, scale_xyz=(1.0, 1.0, 1.0), rot_mat3=None, u_segs=10, v_segs=7):
    """Append an ellipsoid/sphere (ideal for lamp globes & rivets)."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=u_segs, v_segments=v_segs, radius=radius)
    bmesh.ops.scale(tmp, vec=Vector(scale_xyz), verts=tmp.verts)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_ico_clump(bm, center, rx, ry, rz, seed=1, subdivs=1, rot_mat3=None):
    """Append an organic faceted low-poly foliage tuft (icosphere with botanical wobble)."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    for v in tmp.verts:
        jit = rng.uniform(0.80, 1.20)
        v.co.x *= rx * jit
        v.co.y *= ry * jit
        v.co.z *= rz * rng.uniform(0.82, 1.16)
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_tube_path(bm, pts, radii, segs=6):
    """Sweep a tapered low-poly tubular pipe/branch/handrail cleanly along exact 3D points."""
    if len(pts) < 2:
        return
    vecs = [Vector(p) for p in pts]
    if isinstance(radii, (int, float)):
        rads = [float(radii)] * len(vecs)
    else:
        rads = [float(r) for r in radii]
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
        r = rads[i]
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def bm_to_obj(bm, name, mat, smooth=False, box_uv_scale=None):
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
    if box_uv_scale is not None:
        apply_box_uv(obj, scale=box_uv_scale)
    return obj


# ---------------------------------------------------------------------------
# Studio-Grade PBR Textured Materials + Golden-Hour Midtown NYC Palette
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Board Floor (asphalt crosswalks, double-yellow lines, granite sidewalks, brownstone roofs)
    mats["board"] = make_textured_pbr_mat(
        "Manh_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "manhattan_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "manhattan_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "manhattan_board_rough.jpg"),
        metallic=0.02,
        roughness=0.80,
        normal_strength=1.0,
        mobile_mat_type=5,
        mobile_hex="#686a70",
    )

    # 2. Packed PBR Warm Red-Brick Brownstone Wall Suite (box UVs scale=1.25!)
    mats["wall"] = make_textured_pbr_mat(
        "Manh_BrownstoneWallPBR",
        albedo_path=os.path.join(TEX_DIR, "manhattan_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "manhattan_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "manhattan_wall_rough.jpg"),
        metallic=0.02,
        roughness=0.84,
        normal_strength=1.05,
        mobile_mat_type=7,
        mobile_hex="#8f533f",
    )

    # Collector Plinth: Dark Veined Slate Stone & Antique Brushed Brass
    mats["mortar"] = make_diorama_mat("Manh_Mortar", "#252629", roughness=0.90, metallic=0.0, mobile_mat_type=0)
    mats["slate"] = make_diorama_mat("Manh_SlateStone", "#242930", roughness=0.44, metallic=0.12, mobile_mat_type=0)
    mats["slate_vein"] = make_diorama_mat("Manh_SlateVein", "#343b45", roughness=0.40, metallic=0.14, mobile_mat_type=0)
    mats["slate_dark"] = make_diorama_mat("Manh_SlateDark", "#14171c", roughness=0.58, metallic=0.08, mobile_mat_type=0)
    mats["brass"] = make_diorama_mat("Manh_BrushedBrass", "#cfa64e", roughness=0.30, metallic=0.80, mobile_mat_type=1)
    mats["brass_dark"] = make_diorama_mat("Manh_BrassShadow", "#94732e", roughness=0.40, metallic=0.72, mobile_mat_type=1)

    # Architecture: Midtown Granite Sidewalks, Cream Art Deco Limestone & Cutaway Dark
    mats["sidewalk"] = make_diorama_mat("Manh_GraniteSidewalk", "#b5ada0", roughness=0.82, metallic=0.0, mobile_mat_type=0)
    mats["sidewalk_alt"] = make_diorama_mat("Manh_GraniteSidewalkAlt", "#a9a194", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["curb"] = make_diorama_mat("Manh_GraniteCurb", "#8a8377", roughness=0.86, metallic=0.0, mobile_mat_type=0)
    mats["limestone"] = make_diorama_mat("Manh_ArtDecoLimestone", "#d5cbb6", roughness=0.76, metallic=0.0, mobile_mat_type=0)
    mats["limestone_shade"] = make_diorama_mat("Manh_LimestoneShade", "#a69b85", roughness=0.82, metallic=0.0, mobile_mat_type=0)
    mats["limestone_cap"] = make_diorama_mat("Manh_LimestoneCap", "#e5ddc9", roughness=0.70, metallic=0.0, mobile_mat_type=0)
    mats["concrete"] = make_diorama_mat("Manh_Concrete", "#aaa49a", roughness=0.86, metallic=0.0, mobile_mat_type=0)
    mats["concrete_dark"] = make_diorama_mat("Manh_ConcreteDark", "#67635c", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["cutaway_dark"] = make_diorama_mat("Manh_CutawayDark", "#1d2026", roughness=0.84, metallic=0.05, mobile_mat_type=0)
    mats["wood_door"] = make_diorama_mat("Manh_BrownstoneWood", "#5d3925", roughness=0.72, metallic=0.0, mobile_mat_type=0)
    mats["warm_interior"] = make_diorama_mat("Manh_WarmShopInterior", "#5c4a32", roughness=0.70, metallic=0.0, mobile_mat_type=0)

    # NYC Metals: Cast Iron, Chrome, Galvanized Steel & Copper
    mats["iron_black"] = make_diorama_mat("Manh_CastIron", "#1e2228", roughness=0.44, metallic=0.60, mobile_mat_type=1)
    mats["steel_galv"] = make_diorama_mat("Manh_GalvSteel", "#a2abb6", roughness=0.38, metallic=0.62, mobile_mat_type=1)
    mats["steel_pole"] = make_diorama_mat("Manh_SignalPoleSteel", "#8b94a0", roughness=0.36, metallic=0.66, mobile_mat_type=1)
    mats["chrome"] = make_diorama_mat("Manh_Chrome", "#e4eaf0", roughness=0.20, metallic=0.88, mobile_mat_type=1)
    mats["copper"] = make_diorama_mat("Manh_CopperPipe", "#a36642", roughness=0.36, metallic=0.70, mobile_mat_type=1)

    # Iconic NYC Painted Finishes (Taxi, Subway/Newsstand Green, Hydrants, Mailboxes, Umbrellas)
    mats["asphalt_apron"] = make_diorama_mat("Manh_AsphaltApron", "#444952", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["road_yellow"] = make_diorama_mat("Manh_RoadYellowLine", "#e6b62c", roughness=0.72, metallic=0.0, mobile_mat_type=0)
    mats["taxi_yellow"] = make_diorama_mat("Manh_TaxiYellow", "#f5b812", roughness=0.26, metallic=0.10, mobile_mat_type=0)
    mats["taxi_rubber"] = make_diorama_mat("Manh_TireRubber", "#1a1c21", roughness=0.86, metallic=0.0, mobile_mat_type=0)
    mats["glass_dark"] = make_diorama_mat("Manh_WindowGlass", "#18222e", roughness=0.16, metallic=0.24, mobile_mat_type=0)
    mats["nyc_green"] = make_diorama_mat("Manh_NycGreen", "#1f553c", roughness=0.48, metallic=0.16, mobile_mat_type=0)
    mats["nyc_green_roof"] = make_diorama_mat("Manh_NewsstandGreenRoof", "#2f7a53", roughness=0.42, metallic=0.14, mobile_mat_type=0)
    mats["red_paint"] = make_diorama_mat("Manh_NycRed", "#cb2a2a", roughness=0.42, metallic=0.10, mobile_mat_type=0)
    mats["blue_usps"] = make_diorama_mat("Manh_UspsBlue", "#1e4f96", roughness=0.46, metallic=0.14, mobile_mat_type=0)
    mats["yellow_box"] = make_diorama_mat("Manh_SignalYellow", "#e5a91c", roughness=0.42, metallic=0.12, mobile_mat_type=0)
    mats["ivory"] = make_diorama_mat("Manh_SignIvory", "#f1ede2", roughness=0.62, metallic=0.0, mobile_mat_type=0)

    # Botanical Street Trees (Warm Bark + 3 Sunlit Deciduous Greens)
    mats["bark"] = make_diorama_mat("Manh_TreeBark", "#4d3828", roughness=0.88, metallic=0.0, mobile_mat_type=0)
    mats["soil"] = make_diorama_mat("Manh_TreeSoil", "#2f241c", roughness=0.92, metallic=0.0, mobile_mat_type=0)
    mats["leaf_dark"] = make_diorama_mat("Manh_LeafDark", "#2d4c1c", roughness=0.82, metallic=0.0, mobile_mat_type=0)
    mats["leaf_mid"] = make_diorama_mat("Manh_LeafMid", "#4a7829", roughness=0.78, metallic=0.0, mobile_mat_type=0)
    mats["leaf_sun"] = make_diorama_mat("Manh_LeafSun", "#7ba83a", roughness=0.75, metallic=0.0, mobile_mat_type=0)

    # Vivid Emissive Accents (mobile_mat_type=3)
    mats["glow_lamp"] = make_diorama_mat(
        "Manh_GlowWarmLamp", "#fef08a", roughness=0.18,
        emission_hex="#fbbf24", emission_strength=4.5, mobile_mat_type=3,
    )
    mats["glow_headlight"] = make_diorama_mat(
        "Manh_GlowHeadlight", "#fffbeb", roughness=0.16,
        emission_hex="#fef3c7", emission_strength=5.6, mobile_mat_type=3,
    )
    mats["glow_subway_green"] = make_diorama_mat(
        "Manh_GlowSubwayGreen", "#34d399", roughness=0.18,
        emission_hex="#10b981", emission_strength=4.8, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Manh_GlowRed", "#ef4444", roughness=0.20,
        emission_hex="#ef4444", emission_strength=4.5, mobile_mat_type=3,
    )
    return mats


# ---------------------------------------------------------------------------
# 1. Carved 10x8 Manhattan Street, Sidewalk & Brownstone Rooftop Board Surface
# ---------------------------------------------------------------------------

def build_manhattan_board(mats):
    rng = random.Random(108)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            is_elev = (gx, gy) in ELEV_TILES
            is_corner_sw = (gx < 3 or gx > 6) and (gy < 2 or gy > 5)
            is_flank_sw = (gx < 2 or gx > 7)
            is_sidewalk = (is_corner_sw or is_flank_sw) and not is_elev

            if is_elev:
                delta = rng.uniform(-0.015, 0.015)
                top_srgb = hex_vary("#786557", delta=delta, warm_shift=0.01)
                side_srgb = hex_vary("#8e523e", delta=delta * 0.5)
                zt = elev_z(1)
                zb = -0.025
                bxy, bz, sh = 0.024, 0.015, 0.006
            elif is_sidewalk:
                checker = 0.012 if ((gx + gy) % 2 == 0) else -0.010
                delta = checker + rng.uniform(-0.014, 0.014)
                top_srgb = hex_vary("#b8b0a2", delta=delta, warm_shift=0.008)
                side_srgb = hex_vary("#8d867a", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.055
                bxy, bz, sh = 0.024, 0.014, 0.008
            else:
                delta = rng.uniform(-0.014, 0.014)
                top_srgb = hex_vary("#454a53", delta=delta)
                side_srgb = hex_vary("#2e3239", delta=delta * 0.4)
                zt = elev_z(0)
                zb = -0.055
                bxy, bz, sh = 0.016, 0.010, 0.005

            tile_specs[(gx, gy)] = {
                "z_top": zt,
                "z_bot": zb,
                "top_srgb": top_srgb,
                "side_srgb": side_srgb,
                "bevel_xy": bxy,
                "bevel_z": bz,
                "shrink": sh,
            }

    objs = []
    floor_obj = build_carved_board_surface(
        "Floor_ManhattanGrid",
        W,
        H,
        tile_specs,
        mat=mats["board"],
        wall_mat=mats["wall"],
        wall_uv_scale=1.25,
    )
    objs.append(floor_obj)

    # Dark mortar backing plate underneath seam bevels (top at -0.022: 14mm below tile top!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.052), (W + 0.04, H + 0.04, 0.060))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["mortar"]))
    return objs


# ---------------------------------------------------------------------------
# 2. Museum-Grade Dark Veined-Slate Stone & Stepped Brushed-Brass Plinth Frame
# ---------------------------------------------------------------------------

# Tighter, concept-art-proportioned outer sidewalk apron strictly outside [-5..+5] x [-4..+4]:
APRON_W_X = -5.50   # West outer sidewalk strip for street tree
APRON_E_X = +5.50   # East outer sidewalk strip for street tree
APRON_S_Y = -4.50   # South outer sidewalk strip for low cutaway limestone corner wall & avenue continuation
APRON_N_Y = +5.14   # North outer sidewalk strip for V-corner Art Deco building, Subway & 2 trees

# Exact subway stairwell pit bounds in North apron
SUB_PIT_X0 = -4.02
SUB_PIT_X1 = -2.72
SUB_PIT_Y0 =  4.19
SUB_PIT_Y1 =  4.87


def build_slate_and_brass_plinth(mats):
    """
    Signature museum collector plinth hugging the board like the concept art:
      - Carved individual beveled granite sidewalk paver slabs on the outer apron
        + authentic weathered asphalt & double-yellow centerline continuation on
        the South avenue strip (bx in [-2..+2], by in [-4.50..-4.01])!
      - Crisp brushed-brass inner bezel reveal framing the apron
      - Thick beveled dark veined-slate stone border slab
      - Continuous stepped antique brushed-brass lower molding foot
      - 4 prominent L-shaped stepped brushed-brass corner clasps with dome rivets!
    """
    objs = []
    hw = W * 0.5  # 5.0
    hh = H * 0.5  # 4.0

    ax0, ax1 = APRON_W_X, APRON_E_X
    ay0, ay1 = APRON_S_Y, APRON_N_Y
    acx = (ax0 + ax1) * 0.5
    acy = (ay0 + ay1) * 0.5
    aw = ax1 - ax0  # 11.00
    ah = ay1 - ay0  #  9.64

    slate_w = 0.44
    sx0, sx1 = ax0 - slate_w, ax1 + slate_w
    sy0, sy1 = ay0 - slate_w, ay1 + slate_w
    sw = sx1 - sx0  # 11.88
    sh = sy1 - sy0  # 10.52

    bm_sw = bmesh.new()
    bm_sw_alt = bmesh.new()
    bm_asph = bmesh.new()
    bm_yline = bmesh.new()
    bm_mortar = bmesh.new()
    bm_slate = bmesh.new()
    bm_slate_dk = bmesh.new()
    bm_brass = bmesh.new()
    bm_brass_dk = bmesh.new()

    # A. Carved Beveled Individual Granite Sidewalk Paver Slabs along Outer Apron!
    bm_append_box(bm_mortar, (acx, acy, -0.044), (aw - 0.02, ah - 0.02, 0.036))

    paver_h = 0.036
    paver_zc = -0.008 - paver_h * 0.5  # top = -0.008 flush with walkable street!

    def add_paver_strip(x_start, x_end, y_start, y_end, nx, ny, skip_pit=False):
        dx = (x_end - x_start) / nx
        dy = (y_end - y_start) / ny
        for ix in range(nx):
            for iy in range(ny):
                px = x_start + (ix + 0.5) * dx
                py = y_start + (iy + 0.5) * dy
                if skip_pit and (SUB_PIT_X0 - 0.02 < px < SUB_PIT_X1 + 0.02) and (SUB_PIT_Y0 - 0.02 < py < SUB_PIT_Y1 + 0.02):
                    continue
                dst = bm_sw if ((ix + iy) % 2 == 0) else bm_sw_alt
                bm_append_box(dst, (px, py, paver_zc), (dx - 0.014, dy - 0.014, paver_h), bevel=0.006)

    # West & East outer paver columns (strictly |x| > 5.02)
    add_paver_strip(ax0 + 0.01, -hw - 0.01, ay0 + 0.01, ay1 - 0.01, 1, 16)
    add_paver_strip( hw + 0.01, ax1 - 0.01, ay0 + 0.01, ay1 - 0.01, 1, 16)
    # South outer apron: SW & SE granite sidewalk corners + continuous Asphalt Avenue & Double-Yellow Centerline in [-2..+2]!
    add_paver_strip(-hw - 0.005, -2.01, ay0 + 0.01, -hh - 0.01, 6, 1)
    add_paver_strip( 2.01,  hw + 0.005, ay0 + 0.01, -hh - 0.01, 6, 1)
    s_road_cy = (ay0 + 0.01 - hh - 0.01) * 0.5
    s_road_d = (-hh - 0.01) - (ay0 + 0.01)
    bm_append_box(bm_asph, (0.0, s_road_cy, paver_zc), (4.00, s_road_d, paver_h), bevel=0.004)
    # Continuous double-yellow centerline stripes aligned pixel-for-pixel with board texture (bx = ±0.08, 12mm proud!)
    for ylx in (-0.08, +0.08):
        bm_append_box(bm_yline, (ylx, s_road_cy, -0.002), (0.068, s_road_d - 0.02, 0.012))
    # North outer paver apron cleanly framing the subway stairwell pit!
    add_paver_strip(-hw - 0.005, SUB_PIT_X0 - 0.01, hh + 0.01, ay1 - 0.01, 2, 2)
    add_paver_strip(SUB_PIT_X1 + 0.01, hw + 0.005, hh + 0.01, ay1 - 0.01, 14, 2)
    add_paver_strip(SUB_PIT_X0 - 0.01, SUB_PIT_X1 + 0.01, hh + 0.01, SUB_PIT_Y0 - 0.01, 2, 1)
    add_paver_strip(SUB_PIT_X0 - 0.01, SUB_PIT_X1 + 0.01, SUB_PIT_Y1 + 0.01, ay1 - 0.01, 2, 1)

    # B. Solid Structural Under-Plinth Core (z = -0.32 .. -0.068)
    bm_append_box(bm_slate_dk, (acx, acy, -0.194), (sw - 0.16, sh - 0.16, 0.252))

    # C. Continuous Stepped Antique Brushed-Brass Lower Molding Base (z = -0.380 .. -0.275!)
    foot_out = 0.14
    bm_append_box(bm_brass, (acx, acy, -0.348), (sw + foot_out * 2.0, sh + foot_out * 2.0, 0.064), bevel=0.012)
    bm_append_box(bm_brass_dk, (acx, acy, -0.298), (sw + foot_out * 1.10, sh + foot_out * 1.10, 0.036), bevel=0.008)

    # D. Thick Sculpted Beveled Dark Veined-Slate Stone Border Walls (4 sides, z = -0.290 .. +0.024!)
    def add_slate_rail(cx, cy, lx, ly, axis_x=True):
        bm_append_box(bm_slate, (cx, cy, -0.166), (lx, ly, 0.248), bevel=0.016)
        bm_append_trap_box(
            bm_slate,
            (cx, cy, -0.012),
            (lx - (0.0 if axis_x else 0.035), ly - (0.035 if axis_x else 0.0), 0.072),
            top_scale_x=(0.985 if axis_x else 0.84),
            top_scale_y=(0.84 if axis_x else 0.985),
        )

    add_slate_rail(acx, ay1 + slate_w * 0.5, sw, slate_w, axis_x=True)
    add_slate_rail(acx, ay0 - slate_w * 0.5, sw, slate_w, axis_x=True)
    add_slate_rail(ax0 - slate_w * 0.5, acy, slate_w, ah, axis_x=False)
    add_slate_rail(ax1 + slate_w * 0.5, acy, slate_w, ah, axis_x=False)

    # E. Crisp Thin Brushed-Brass Inner Bezel Reveal Framing the Apron (top at z = +0.015!)
    bez_t = 0.056
    bez_h = 0.058
    bez_z = -0.014
    bm_append_box(bm_brass, (acx, ay1 + bez_t * 0.45, bez_z), (aw + bez_t * 1.9, bez_t, bez_h), bevel=0.006)
    bm_append_box(bm_brass, (acx, ay0 - bez_t * 0.45, bez_z), (aw + bez_t * 1.9, bez_t, bez_h), bevel=0.006)
    bm_append_box(bm_brass, (ax0 - bez_t * 0.45, acy, bez_z), (bez_t, ah, bez_h), bevel=0.006)
    bm_append_box(bm_brass, (ax1 + bez_t * 0.45, acy, bez_z), (bez_t, ah, bez_h), bevel=0.006)

    # F. 4 Prominent Stepped Antique Brushed-Brass Corner Clasps with Dome Rivets (Signature Concept Art Detail!)
    clasp_arm = 1.12
    clasp_w = slate_w + 0.14
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx_out = sx1 if sx > 0 else sx0
            cy_out = sy1 if sy > 0 else sy0
            bx_c = cx_out - sx * (slate_w * 0.44)
            by_c = cy_out - sy * (slate_w * 0.44)
            # Corner main brass mitered bolster wrapping outer slate corner
            bm_append_box(
                bm_brass,
                (bx_c + sx * 0.06, by_c + sy * 0.06, -0.152),
                (clasp_w, clasp_w, 0.360),
                bevel=0.018,
            )
            # Stepped upper beveled brass corner cap (+20mm proud of slate top!)
            bm_append_trap_box(
                bm_brass,
                (bx_c + sx * 0.05, by_c + sy * 0.05, 0.018),
                (clasp_w - 0.01, clasp_w - 0.01, 0.044),
                top_scale_x=0.86, top_scale_y=0.86,
            )
            # Extending L-shaped stepped brass collar wings hugging X & Y slate rails
            bm_append_box(
                bm_brass,
                (cx_out - sx * (clasp_arm * 0.5 + 0.28), cy_out - sy * (slate_w * 0.44) + sy * 0.04, -0.152),
                (clasp_arm * 0.56, clasp_w * 0.88, 0.340),
                bevel=0.014,
            )
            bm_append_box(
                bm_brass,
                (cx_out - sx * (slate_w * 0.44) + sx * 0.04, cy_out - sy * (clasp_arm * 0.5 + 0.28), -0.152),
                (clasp_w * 0.88, clasp_arm * 0.56, 0.340),
                bevel=0.014,
            )
            # Crisp raised brass dome rivets on top of each corner bracket!
            for rdx, rdy in ((0.18, 0.64), (0.64, 0.18), (0.20, 0.20)):
                rx_p = cx_out - sx * rdx
                ry_p = cy_out - sy * rdy
                bm_append_cyl(bm_brass_dk, (rx_p, ry_p, 0.046), 0.040, 0.030, 0.022, segs=8)

    objs.append(bm_to_obj(bm_sw, "Frame_SidewalkApronA", mats["sidewalk"]))
    objs.append(bm_to_obj(bm_sw_alt, "Frame_SidewalkApronB", mats["sidewalk_alt"]))
    objs.append(bm_to_obj(bm_asph, "Frame_SouthRoadAsphalt", mats["asphalt_apron"]))
    objs.append(bm_to_obj(bm_yline, "Frame_SouthRoadLines", mats["road_yellow"]))
    objs.append(bm_to_obj(bm_mortar, "Frame_ApronMortar", mats["mortar"]))
    objs.append(bm_to_obj(bm_slate, "Frame_SlateStone", mats["slate"]))
    objs.append(bm_to_obj(bm_slate_dk, "Frame_PlinthCore", mats["slate_dark"]))
    objs.append(bm_to_obj(bm_brass, "Frame_BrassTrim", mats["brass"]))
    objs.append(bm_to_obj(bm_brass_dk, "Frame_BrassRivets", mats["brass_dark"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. Twin Brownstone Storefront Rooftop Terraces ((1,3..4) & (8,3..4)) + Stairs
# ---------------------------------------------------------------------------

def build_brownstone_rooftops_and_stairs(mats):
    """
    Twin Midtown NYC red-brick brownstone storefronts rising to elev=1 (z=0.442):
      - West Brownstone: (1,3) & (1,4) -> bx in [-4.0, -3.0], by in [-1.0, +1.0]
        * Exterior black cast-iron staircase linking South face to (1,5)
      - East Brownstone: (8,3) & (8,4) -> bx in [+3.0, +4.0], by in [-1.0, +1.0]
        * Exterior black cast-iron staircase linking North face to (8,2)
      - PBR brick-textured rooftop parapet walls (`mats["wall"]`, box UV scale=1.25)
        capped with cream limestone coping & dentil cornice bands
      - Classic recessed NYC green-framed ground-floor storefronts, dark reflective
        display glass, mullion grids, warm recessed shop interior, wooden entry
        doorway & subtle projecting green cloth storefront awning valance
      - Compact galvanized steel rooftop AC chiller boxes (with fan ring & side
        louvers) & roof access hatches tucked cleanly at r >= 0.45m from centers!
    """
    objs = []
    z_gnd = elev_z(0)   # -0.008
    z_roof = elev_z(1)  #  0.442

    bm_lime = bmesh.new()
    bm_cap = bmesh.new()
    bm_brick = bmesh.new()
    bm_iron = bmesh.new()
    bm_steel = bmesh.new()
    bm_glass = bmesh.new()
    bm_wood = bmesh.new()
    bm_green = bmesh.new()
    bm_warm = bmesh.new()

    def add_iron_stair_rails(cx, cy, direction, width, run=0.34, steps=5):
        """Add dark iron anti-slip step treads & exact endpoint-swept cast-iron handrails."""
        step_d = run / steps
        step_h = (z_roof - z_gnd) / steps

        def to_w(u, v, z):
            if direction == '+Y':
                return Vector((cx - v, cy + u, z))
            return Vector((cx + v, cy - u, z))  # '-Y'

        for i in range(steps):
            u_f = -run * 0.5 + (i + 0.5) * step_d
            zs = z_gnd + (i + 1) * step_h
            if i == steps - 1:
                zs = min(zs, z_roof - 0.008)
            bm_append_box(bm_steel, to_w(u_f, 0.0, zs + 0.005), (width - 0.02, step_d * 0.86, 0.012))

        hw = width * 0.5 + 0.032
        for side_s in (-1.0, 1.0):
            v = side_s * hw
            p_b_foot = to_w(-run * 0.5 + 0.01, v, z_gnd)
            p_b_top = to_w(-run * 0.5 + 0.01, v, z_gnd + 0.22)
            p_t_top = to_w( run * 0.5 + 0.01, v, z_roof + 0.17)
            p_t_foot = to_w( run * 0.5 + 0.01, v, z_roof - 0.01)
            bm_append_tube_path(bm_iron, [p_b_foot, p_b_top, p_t_top, p_t_foot], 0.014, segs=6)
            p_m_bot = (p_b_foot + p_t_foot) * 0.5
            p_m_top = (p_b_top + p_t_top) * 0.5
            bm_append_tube_path(bm_iron, [p_m_bot, p_m_top], 0.010, segs=5)
            bm_append_tube_path(
                bm_iron,
                [p_b_top - Vector((0, 0, 0.095)), p_t_top - Vector((0, 0, 0.095))],
                0.009, segs=5,
            )

    brownstone_defs = [
        # (tag, cx, street_sign, stair_y, stair_dir, ac_side_sign, hatch_y_sign)
        ("West", -3.5, +1.0, -1.17, '+Y', -1.0, +1.0),
        ("East", +3.5, -1.0, +1.17, '-Y', +1.0, -1.0),
    ]

    for tag, cx, s_sign, st_y, st_dir, out_s, h_ys in brownstone_defs:
        # 1. Cream Limestone Base Watertable & Upper Cornice Band with Dentils (z <= 0.428)
        bm_append_box(bm_lime, (cx, 0.0, z_gnd + 0.028), (1.030, 2.030, 0.056))
        bm_append_box(bm_lime, (cx, 0.0, 0.384), (1.044, 2.044, 0.032))
        bm_append_box(bm_cap,  (cx, 0.0, 0.412), (1.066, 2.066, 0.028), bevel=0.004)
        for dy_d in (-0.84, -0.60, -0.36, -0.12, 0.12, 0.36, 0.60, 0.84):
            bm_append_box(bm_cap, (cx + s_sign * 0.514, dy_d, 0.356), (0.026, 0.068, 0.028))
            bm_append_box(bm_cap, (cx - s_sign * 0.514, dy_d, 0.356), (0.026, 0.068, 0.028))
        for dx_d in (-0.34, -0.12, 0.12, 0.34):
            bm_append_box(bm_cap, (cx + dx_d, +1.014, 0.356), (0.068, 0.026, 0.028))
            bm_append_box(bm_cap, (cx + dx_d, -1.014, 0.356), (0.068, 0.026, 0.028))

        # 2. Classic Street-Facing NYC Brownstone Storefront (refined natural daytime look!)
        fx_wall = cx + s_sign * 0.500
        bm_append_box(bm_green, (fx_wall + s_sign * 0.020, 0.0, 0.312), (0.040, 1.88, 0.050))
        for py in (-0.90, -0.30, +0.30, +0.90):
            bm_append_box(bm_green, (fx_wall + s_sign * 0.018, py, 0.165), (0.036, 0.072, 0.33))
        for wy in (-0.60, +0.60):
            bm_append_box(bm_lime,  (fx_wall + s_sign * 0.018, wy, 0.058), (0.036, 0.52, 0.095))
            bm_append_box(bm_glass, (fx_wall + s_sign * 0.012, wy, 0.195), (0.024, 0.48, 0.185))
            # Subtle warm wood interior valance + classic storefront mullion crossbars
            bm_append_box(bm_warm,  (fx_wall + s_sign * 0.024, wy, 0.252), (0.012, 0.42, 0.036))
            bm_append_box(bm_green, (fx_wall + s_sign * 0.028, wy, 0.228), (0.016, 0.48, 0.018))
            bm_append_box(bm_green, (fx_wall + s_sign * 0.028, wy, 0.195), (0.016, 0.020, 0.185))
            # Subtle angled mini storefront canopy overhang (+0.046m proud)
            bm_append_box(
                bm_green,
                (fx_wall + s_sign * 0.038, wy, 0.292),
                (0.048, 0.50, 0.026),
                rot_deg(roll=s_sign * -18.0),
            )
        # Central wooden storefront entry doorway with transom window & stone threshold
        bm_append_box(bm_wood,  (fx_wall + s_sign * 0.014, 0.0, 0.138), (0.028, 0.38, 0.274))
        bm_append_box(bm_glass, (fx_wall + s_sign * 0.028, 0.0, 0.205), (0.014, 0.22, 0.098))
        bm_append_box(bm_lime,  (fx_wall + s_sign * 0.022, 0.0, 0.008), (0.044, 0.44, 0.028))

        # Back & closed-end brick tenement windows with limestone lintels & sills
        bx_wall = cx - s_sign * 0.500
        for wy in (-0.52, +0.52):
            bm_append_box(bm_lime,  (bx_wall - s_sign * 0.014, wy, 0.115), (0.028, 0.36, 0.026))
            bm_append_box(bm_lime,  (bx_wall - s_sign * 0.014, wy, 0.285), (0.028, 0.36, 0.028))
            bm_append_box(bm_glass, (bx_wall - s_sign * 0.012, wy, 0.200), (0.024, 0.30, 0.145))
        closed_y = +1.000 if st_dir == '+Y' else -1.000
        cs = 1.0 if closed_y > 0 else -1.0
        for wx_o in (-0.24, +0.24):
            bm_append_box(bm_lime,  (cx + wx_o, closed_y + cs * 0.014, 0.115), (0.28, 0.028, 0.026))
            bm_append_box(bm_lime,  (cx + wx_o, closed_y + cs * 0.014, 0.285), (0.28, 0.028, 0.028))
            bm_append_box(bm_glass, (cx + wx_o, closed_y + cs * 0.012, 0.200), (0.22, 0.024, 0.145))

        # 3. Low PBR Brick & Cream Limestone Rooftop Parapet Coping (inner face >= 0.445m from centers!)
        par_t = 0.056
        par_h = 0.088
        par_zc = z_roof + par_h * 0.5
        cap_zc = z_roof + par_h + 0.013
        for sx_p in (-1.0, 1.0):
            bm_append_box(bm_brick, (cx + sx_p * 0.472, 0.0, par_zc), (par_t, 2.00, par_h))
            bm_append_box(bm_cap,   (cx + sx_p * 0.472, 0.0, cap_zc), (par_t + 0.026, 2.02, 0.026), bevel=0.004)
        bm_append_box(bm_brick, (cx, cs * 0.972, par_zc), (1.00, par_t, par_h))
        bm_append_box(bm_cap,   (cx, cs * 0.972, cap_zc), (1.02, par_t + 0.026, 0.026), bevel=0.004)
        open_s = -cs
        for sx_p in (-1.0, 1.0):
            bm_append_box(bm_brick, (cx + sx_p * 0.43, open_s * 0.972, par_zc), (0.14, par_t, par_h))
            bm_append_box(bm_cap,   (cx + sx_p * 0.43, open_s * 0.972, cap_zc), (0.16, par_t + 0.026, 0.026), bevel=0.004)

        # 4. Crisp Rooftop AC Unit & Roof Vent Box (strictly r >= 0.45m from BOTH rooftop centers!)
        ac_x = cx + out_s * 0.39
        bm_append_box(bm_steel, (ac_x, 0.0, z_roof + 0.075), (0.145, 0.23, 0.150), bevel=0.006)
        bm_append_cyl(bm_iron,  (ac_x, 0.0, z_roof + 0.158), 0.060, 0.060, 0.016, segs=10)
        bm_append_cyl(bm_steel, (ac_x, 0.0, z_roof + 0.168), 0.020, 0.016, 0.012, segs=8)
        bm_append_box(bm_iron,  (ac_x - out_s * 0.080, 0.0, z_roof + 0.075), (0.016, 0.16, 0.095))
        hx_p = cx + out_s * 0.40
        hy_p = h_ys * 0.90
        bm_append_box(bm_steel, (hx_p, hy_p, z_roof + 0.036), (0.125, 0.125, 0.072), bevel=0.005)
        bm_append_cyl(bm_iron,  (cx - out_s * 0.41, h_ys * 0.91, z_roof + 0.058), 0.024, 0.020, 0.115, segs=8)

        # 5. Exterior Black Cast-Iron Staircase linking Rooftop down to Adjacent Sidewalk ((1,5) & (8,2))!
        objs.extend(build_sculpted_staircase(
            f"Brownstones_{tag}_IronStairs",
            cx, st_y, z_gnd, z_roof, st_dir,
            width=0.68, mat=mats["iron_black"], steps=5, run=0.34,
            side_curbs=True, curb_mat=mats["iron_black"],
        ))
        add_iron_stair_rails(cx, st_y, st_dir, width=0.68, run=0.34, steps=5)

    objs.append(bm_to_obj(bm_lime, "Brownstones_LimestoneTrim", mats["limestone"]))
    objs.append(bm_to_obj(bm_cap, "Brownstones_LimestoneCap", mats["limestone_cap"]))
    objs.append(bm_to_obj(bm_brick, "Brownstones_ParapetBrick", mats["wall"], box_uv_scale=1.25))
    objs.append(bm_to_obj(bm_iron, "Brownstones_CastIron", mats["iron_black"]))
    objs.append(bm_to_obj(bm_steel, "Brownstones_RooftopAC", mats["steel_galv"]))
    objs.append(bm_to_obj(bm_glass, "Brownstones_StoreGlass", mats["glass_dark"]))
    objs.append(bm_to_obj(bm_wood, "Brownstones_WoodDoors", mats["wood_door"]))
    objs.append(bm_to_obj(bm_green, "Brownstones_StoreTrim", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_warm, "Brownstones_WarmInterior", mats["warm_interior"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 4. North Outer Rim: True V-Corner Cutaway Art Deco Building + Subway + Signal
# ---------------------------------------------------------------------------

def build_north_backdrop_and_subway(mats):
    """
    Signature North Outer Rim strictly outside playable board (`by > +4.06`):
      A. Dramatic V-Corner Cutaway Cream Art Deco Limestone Corner Building
         matching the concept art's open-backed twin-wing corner silhouette!
         - Apex corner pier at (0.0, 4.22), rising 1.48m tall
         - Left & right limestone wings sweeping cleanly back at ±20 deg
           within bx in [-2.18, +2.18], by in [+4.14, +5.10]
         - Deeply recessed 2-story Art Deco window bays (ground-floor bronze
           storefronts + carved spandrels + paired 2nd-story windows), fluted
           limestone pilasters, crenellated stepped Art Deco crown cornice, and
           a clean museum cutaway hollow interior with dark floor & 2nd-floor slab!
      B. Iconic Dark-Green Wrought-Iron NYC Subway Stair Entrance (`bx in [-4.08, -2.66]`,
         `by in [+4.12, +4.90]`):
         - Real descending concrete steps down into recessed shadow stairwell pit
         - Dark-green wrought-iron railings, balusters & "SUBWAY" fascia bar
         - Twin iconic NYC fluted dark-green lamp posts with glowing emerald globes!
      C. NYC Silver Traffic Signal Pole & Mast Arm + Street Signs + Blue USPS
         Mailbox & Yellow/Red Street Boxes on NE North Sidewalk (`bx in [+2.42, +3.72]`).
    """
    objs = []
    z0 = elev_z(0)  # -0.008

    bm_lime = bmesh.new()
    bm_shade = bmesh.new()
    bm_cap = bmesh.new()
    bm_cut = bmesh.new()
    bm_glass = bmesh.new()
    bm_brass = bmesh.new()
    bm_green = bmesh.new()
    bm_iron = bmesh.new()
    bm_conc = bmesh.new()
    bm_pole = bmesh.new()
    bm_ivory = bmesh.new()
    bm_blue = bmesh.new()
    bm_red = bmesh.new()
    bm_yel = bmesh.new()
    bm_warm = bmesh.new()
    bm_glow_w = bmesh.new()
    bm_glow_g = bmesh.new()
    bm_glow_r = bmesh.new()

    # =========================================================================
    # A. Dramatic V-Corner Cutaway Cream Art Deco Limestone Building!
    # =========================================================================
    apex = Vector((0.0, 4.27, z0))
    wing_len = 2.00
    wing_ang = 19.5   # degrees swept back from horizontal -> end at (∓1.88, 4.94)
    b_h = 1.44
    wall_t = 0.22

    # Central Grand Fluted Art Deco Corner Pier at Apex (0.0, 4.27)!
    bm_append_box(bm_lime,  (0.0, 4.33, z0 + b_h * 0.5), (0.34, 0.30, b_h), bevel=0.008)
    bm_append_box(bm_cap,   (0.0, 4.27, z0 + (b_h + 0.08) * 0.5), (0.28, 0.22, b_h + 0.08), bevel=0.008)
    bm_append_box(bm_shade, (0.0, 4.162, z0 + b_h * 0.5), (0.065, 0.022, b_h - 0.16))
    bm_append_box(bm_cap,   (0.0, 4.29, z0 + b_h + 0.085), (0.36, 0.32, 0.055), bevel=0.008)
    bm_append_box(bm_shade, (0.0, 4.31, z0 + 0.055), (0.40, 0.36, 0.11))

    # Build BOTH Left (West) and Right (East) Architectural Art Deco Wings (every box rotated cleanly by rm!)
    for w_sign in (-1.0, 1.0):
        yaw_w = w_sign * wing_ang
        rm = rot_deg(yaw=yaw_w)

        def wxf(u, v, z):
            return apex + rm @ Vector((w_sign * u, v, z))

        # 1. Rear solid structural cutaway wall backing (v = +0.11 .. +0.23, leaves deep recessed bays in front!)
        bm_append_box(bm_lime,  wxf(wing_len * 0.5, +0.16, b_h * 0.5), (wing_len, 0.12, b_h), rm)
        # Base granite plinth course
        bm_append_box(bm_shade, wxf(wing_len * 0.5, +0.08, 0.055), (wing_len + 0.06, 0.28, 0.11), rm)
        # Continuous carved stone horizontal spandrel & upper cornice bands across wing
        bm_append_box(bm_lime,  wxf(wing_len * 0.5, +0.06, 0.74), (wing_len, 0.18, 0.16), rm)
        bm_append_box(bm_cap,   wxf(wing_len * 0.5, +0.06, b_h - 0.045), (wing_len + 0.06, 0.28, 0.095), rm, bevel=0.006)
        # Subtle stepped cutaway end pier at outer wing tip (u = wing_len)
        bm_append_box(bm_lime,  wxf(wing_len, +0.12, b_h * 0.5), (0.20, 0.26, b_h), rm, bevel=0.006)
        bm_append_box(bm_cap,   wxf(wing_len, +0.12, b_h + 0.025), (0.24, 0.30, 0.050), rm, bevel=0.006)

        # 2. 4 Tall Fluted Art Deco Vertical Limestone Pilasters dividing 3 deep storefront bays per wing!
        pil_us = (0.14, 0.75, 1.36, 1.98)
        for pu in pil_us:
            bm_append_box(bm_cap,   wxf(pu, +0.02, b_h * 0.5), (0.16, 0.18, b_h), rm, bevel=0.006)
            bm_append_box(bm_shade, wxf(pu, -0.076, b_h * 0.5), (0.042, 0.020, b_h - 0.18), rm)
            # Crenellated Art Deco stepped pilaster cap rising cleanly above cornice!
            bm_append_box(bm_cap,   wxf(pu, +0.02, b_h + 0.045), (0.18, 0.20, 0.068), rm, bevel=0.005)

        # 3. 3 Deeply Recessed 2-Story Architectural Bays per Wing (real shadow depth!)
        bay_us = (0.445, 1.055, 1.670)
        for bi, bu in enumerate(bay_us):
            bw = 0.45
            bm_append_box(bm_glass, wxf(bu, +0.085, 0.38), (bw, 0.030, 0.54), rm)
            bm_append_box(bm_warm,  wxf(bu, +0.068, 0.56), (bw - 0.06, 0.014, 0.065), rm)
            bm_append_box(bm_brass, wxf(bu, +0.062, 0.51), (bw, 0.024, 0.026), rm)
            bm_append_box(bm_brass, wxf(bu, +0.062, 0.36), (0.024, 0.024, 0.50), rm)
            if bi == 0:
                bm_append_box(bm_brass, wxf(bu, +0.062, 0.14), (bw - 0.04, 0.022, 0.065), rm)
            else:
                bm_append_box(bm_shade, wxf(bu, +0.055, 0.15), (bw, 0.065, 0.11), rm)

            for rx_sp in (-0.12, 0.0, 0.12):
                bm_append_box(bm_cap, wxf(bu + rx_sp, -0.038, 0.74), (0.032, 0.024, 0.115), rm)

            bm_append_box(bm_cap,   wxf(bu, +0.01, 0.845), (bw + 0.02, 0.11, 0.034), rm)
            bm_append_box(bm_glass, wxf(bu, +0.085, 1.07), (bw - 0.04, 0.030, 0.40), rm)
            bm_append_box(bm_lime,  wxf(bu, +0.055, 1.07), (0.048, 0.052, 0.40), rm)
            bm_append_box(bm_brass, wxf(bu, +0.066, 1.07), (bw - 0.04, 0.020, 0.020), rm)

    # Clean Museum Cutaway Interior Triangular Floor Slab & Recessed 2nd-Floor Mezzanine Ledge (strictly flush inside V!)
    cut_pts = [
        ( 0.00, 4.42),
        ( 1.80, 4.92),
        (-1.80, 4.92),
    ]
    bm_append_prism(bm_cut,   cut_pts, z0, z0 + 0.045)
    bm_append_prism(bm_shade, [(0.0, 4.46), (1.56, 4.89), (-1.56, 4.89)], z0 + 0.69, z0 + 0.74)
    # Subtle cutaway interior center column & floor border trim so Back 3/4 cutaway reads like an architectural model!
    bm_append_box(bm_lime, (0.0, 4.74, z0 + 0.37), (0.14, 0.14, 0.70))
    bm_append_box(bm_lime, (0.0, 4.74, z0 + 1.04), (0.12, 0.12, 0.64))

    # =========================================================================
    # B. Iconic Dark-Green Wrought-Iron NYC Subway Stair Entrance (bx in [-4.06, -2.68], by in [4.12, 4.88])
    # =========================================================================
    sub_cx = (SUB_PIT_X0 + SUB_PIT_X1) * 0.5   # -3.37
    sub_cy = (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5   #  4.50
    pit_w = SUB_PIT_X1 - SUB_PIT_X0            #  1.30
    pit_d = SUB_PIT_Y1 - SUB_PIT_Y0            #  0.68

    # Concrete stairwell liner walls & dark shadow pit bottom (z = -0.25 .. 0.01)
    bm_append_box(bm_cut,  (sub_cx, sub_cy, -0.245), (pit_w, pit_d, 0.04))
    bm_append_box(bm_conc, (sub_cx, SUB_PIT_Y1 + 0.03, -0.12), (pit_w + 0.14, 0.065, 0.28))
    bm_append_box(bm_conc, (SUB_PIT_X0 - 0.03, sub_cy, -0.12), (0.065, pit_d + 0.06, 0.28))
    bm_append_box(bm_conc, (SUB_PIT_X1 + 0.03, sub_cy, -0.12), (0.065, pit_d + 0.06, 0.28))

    # Descending concrete subway stairs going down from East (+X) toward West (-X)
    n_sub_steps = 6
    step_dx = (pit_w - 0.22) / n_sub_steps
    for i in range(n_sub_steps):
        sx_s = (SUB_PIT_X1 - 0.11) - (i + 0.5) * step_dx
        zs_top = z0 - 0.025 - i * 0.038
        zs_h = zs_top - (-0.23)
        bm_append_box(bm_conc, (sx_s, sub_cy, -0.23 + zs_h * 0.5), (step_dx + 0.01, pit_d - 0.04, zs_h))
        bm_append_box(bm_iron, (sx_s + step_dx * 0.44, sub_cy, zs_top + 0.005), (0.018, pit_d - 0.06, 0.010))

    x_w = SUB_PIT_X0 - 0.035
    x_e = SUB_PIT_X1 + 0.035
    y_s = SUB_PIT_Y0 - 0.035
    y_n = SUB_PIT_Y1 + 0.035
    curb_h = 0.055
    bm_append_box(bm_green, (sub_cx, y_n, z0 + curb_h * 0.5), (pit_w + 0.14, 0.072, curb_h))
    bm_append_box(bm_green, (sub_cx, y_s, z0 + curb_h * 0.5), (pit_w + 0.14, 0.072, curb_h))
    bm_append_box(bm_green, (x_w, sub_cy, z0 + curb_h * 0.5), (0.072, pit_d + 0.14, curb_h))

    rail_z_top = z0 + 0.36
    rail_z_mid = z0 + 0.28
    rail_z_bot = z0 + 0.09
    for ry_r in (y_s, y_n):
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_top), (pit_w + 0.10, 0.034, 0.028))
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_mid), (pit_w + 0.08, 0.022, 0.018))
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_bot), (pit_w + 0.08, 0.022, 0.018))
        for bi in range(9):
            bx_bal = x_w + 0.08 + bi * ((x_e - x_w - 0.14) / 8.0)
            bm_append_box(bm_green, (bx_bal, ry_r, (rail_z_bot + rail_z_top) * 0.5), (0.018, 0.018, rail_z_top - rail_z_bot))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_top), (0.034, pit_d + 0.10, 0.028))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_mid), (0.022, pit_d + 0.08, 0.018))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_bot), (0.022, pit_d + 0.08, 0.018))
    for by_bal in (4.26, 4.42, 4.58, 4.74):
        bm_append_box(bm_green, (x_w, by_bal, (rail_z_bot + rail_z_top) * 0.5), (0.018, 0.018, rail_z_top - rail_z_bot))

    # South-facing green enamel "SUBWAY" fascia sign plate & crisp white lettering bar
    bm_append_box(bm_green, (sub_cx, y_s - 0.022, z0 + 0.32), (0.76, 0.020, 0.072))
    bm_append_box(bm_ivory, (sub_cx, y_s - 0.036, z0 + 0.32), (0.56, 0.012, 0.028))

    # Twin Iconic NYC Subway Green-Globe Lamp Posts flanking East stair entrance!
    for ly_g in (y_s, y_n):
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.12), 0.056, 0.042, 0.24, segs=8)
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.40), 0.030, 0.024, 0.34, segs=8)
        bm_append_cyl(bm_iron,  (x_e, ly_g, z0 + 0.57), 0.044, 0.034, 0.024, segs=8)
        bm_append_sphere(bm_glow_g, (x_e, ly_g, z0 + 0.64), 0.070, u_segs=10, v_segs=7)
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.718), 0.028, 0.008, 0.034, segs=8)

    # =========================================================================
    # C. NYC Traffic Signal Pole, Street Signs, Blue Mailbox & Utility Boxes (NE North Rim)
    # =========================================================================
    sig_x, sig_y = 2.48, 4.30
    bm_append_cyl(bm_iron, (sig_x, sig_y, z0 + 0.07), 0.066, 0.052, 0.14, segs=8)
    bm_append_cyl(bm_pole, (sig_x, sig_y, z0 + 0.62), 0.036, 0.028, 1.00, segs=8)
    arm_pts = [
        (sig_x, sig_y, z0 + 1.08),
        (sig_x + 0.18, sig_y, z0 + 1.15),
        (sig_x + 0.44, sig_y, z0 + 1.16),
        (sig_x + 0.64, sig_y, z0 + 1.13),
    ]
    bm_append_tube_path(bm_pole, arm_pts, [0.026, 0.024, 0.020, 0.018], segs=6)
    tl_x = sig_x + 0.56
    bm_append_box(bm_yel,    (tl_x, sig_y, z0 + 1.01), (0.095, 0.095, 0.215), bevel=0.006)
    bm_append_box(bm_iron,   (tl_x, sig_y - 0.052, z0 + 1.01), (0.068, 0.014, 0.185))
    bm_append_cyl(bm_glow_r, (tl_x, sig_y - 0.064, z0 + 1.068), 0.020, 0.020, 0.016, rot_deg(pitch=90.0), segs=8)
    bm_append_cyl(bm_glow_w, (tl_x, sig_y - 0.064, z0 + 1.010), 0.020, 0.020, 0.016, rot_deg(pitch=90.0), segs=8)
    bm_append_cyl(bm_glow_g, (tl_x, sig_y - 0.064, z0 + 0.952), 0.020, 0.020, 0.016, rot_deg(pitch=90.0), segs=8)
    bm_append_box(bm_green,  (sig_x, sig_y, z0 + 0.78), (0.28, 0.018, 0.056))
    bm_append_box(bm_green,  (sig_x, sig_y, z0 + 0.84), (0.018, 0.24, 0.056))

    # Blue USPS Mailboxes (NW near subway + NE near signal) + Red/Yellow utility boxes & curb barrier
    for mbx, mby, mb_yaw in ((-4.32, 4.26, 0.0), (2.88, 4.46, -15.0)):
        rm_m = rot_deg(yaw=mb_yaw)
        bm_append_box(bm_blue, (mbx, mby, z0 + 0.115), (0.145, 0.145, 0.190), rm_m, bevel=0.008)
        bm_append_cyl(bm_blue, (mbx, mby, z0 + 0.210), 0.072, 0.072, 0.145, rm_m @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.052, 0.052):
            for ly in (-0.052, 0.052):
                p_leg = Vector((mbx, mby, z0 + 0.018)) + rm_m @ Vector((lx, ly, 0.0))
                bm_append_box(bm_iron, p_leg, (0.022, 0.022, 0.036), rm_m)
    bm_append_box(bm_red,   (3.10, 4.42, z0 + 0.115), (0.13, 0.12, 0.23), bevel=0.006)
    bm_append_box(bm_ivory, (3.10, 4.352, z0 + 0.165), (0.095, 0.014, 0.068))
    bm_append_box(bm_yel,   (3.26, 4.42, z0 + 0.110), (0.13, 0.12, 0.22), bevel=0.006)
    bm_append_box(bm_ivory, (3.26, 4.352, z0 + 0.160), (0.095, 0.014, 0.064))
    bm_append_trap_box(bm_conc, (3.48, 4.74, z0 + 0.115), (0.58, 0.14, 0.23), top_scale_x=0.96, top_scale_y=0.52)

    objs.append(bm_to_obj(bm_lime, "NorthBackdrop_ArtDecoStone", mats["limestone"]))
    objs.append(bm_to_obj(bm_shade, "NorthBackdrop_ArtDecoShade", mats["limestone_shade"]))
    objs.append(bm_to_obj(bm_cap, "NorthBackdrop_ArtDecoCornice", mats["limestone_cap"]))
    objs.append(bm_to_obj(bm_cut, "NorthBackdrop_CutawayDark", mats["cutaway_dark"]))
    objs.append(bm_to_obj(bm_glass, "NorthBackdrop_StoreGlass", mats["glass_dark"]))
    objs.append(bm_to_obj(bm_brass, "NorthBackdrop_BronzeMullions", mats["brass"]))
    objs.append(bm_to_obj(bm_warm, "NorthBackdrop_WarmInterior", mats["warm_interior"]))
    objs.append(bm_to_obj(bm_green, "NorthBackdrop_SubwayIron", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_iron, "NorthBackdrop_DarkIron", mats["iron_black"]))
    objs.append(bm_to_obj(bm_conc, "NorthBackdrop_SubwayConcrete", mats["concrete"]))
    objs.append(bm_to_obj(bm_pole, "NorthBackdrop_SignalPole", mats["steel_pole"]))
    objs.append(bm_to_obj(bm_ivory, "NorthBackdrop_SignsIvory", mats["ivory"]))
    objs.append(bm_to_obj(bm_blue, "NorthBackdrop_UspsMailbox", mats["blue_usps"]))
    objs.append(bm_to_obj(bm_red, "NorthBackdrop_RedNewsBox", mats["red_paint"]))
    objs.append(bm_to_obj(bm_yel, "NorthBackdrop_TrafficYellow", mats["yellow_box"]))
    objs.append(bm_to_obj(bm_glow_w, "NorthBackdrop_SignalAmber", mats["glow_lamp"]))
    objs.append(bm_to_obj(bm_glow_g, "NorthBackdrop_SubwayGlobes", mats["glow_subway_green"], smooth=True))
    objs.append(bm_to_obj(bm_glow_r, "NorthBackdrop_SignalRed", mats["glow_red"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 5. Low Sculpted L-Corner Cutaway Limestone Wall on South Outer Edge (z <= 0.275m!)
# ---------------------------------------------------------------------------

def build_south_low_cutaway_wall(mats):
    """
    Signature foreground cutaway cream limestone L-shaped corner wall from the
    concept art, tucked strictly on the SE South outer sidewalk rim (`by < -4.10`)
    and kept ultra-low (`z <= 0.270m`, strictly <= 0.28m!) so the default Hero
    3/4 camera view over the entire 10x8 playable board stays 100% open!
    """
    objs = []
    z0 = elev_z(0)  # -0.008

    bm_lime = bmesh.new()
    bm_shade = bmesh.new()
    bm_cap = bmesh.new()
    bm_wood = bmesh.new()
    bm_brass = bmesh.new()
    bm_cop = bmesh.new()

    wall_h = 0.246  # cap top at -0.008 + 0.246 + 0.030 = 0.268 <= 0.280!
    # Main South limestone run (bx = 2.25 .. 4.35, by = -4.34)
    bm_append_box(bm_lime,  (3.30, -4.34, z0 + wall_h * 0.5), (2.10, 0.15, wall_h))
    bm_append_box(bm_cap,   (3.30, -4.34, z0 + wall_h + 0.015), (2.16, 0.20, 0.030), bevel=0.005)
    bm_append_box(bm_shade, (3.30, -4.34, z0 + 0.026), (2.16, 0.19, 0.052))
    # Cutaway return wings at BOTH ends (strictly max_y <= -4.11!)
    bm_append_box(bm_lime,  (2.33, -4.23, z0 + wall_h * 0.5), (0.15, 0.22, wall_h))
    bm_append_box(bm_cap,   (2.33, -4.23, z0 + wall_h + 0.015), (0.20, 0.26, 0.030), bevel=0.005)
    bm_append_box(bm_lime,  (4.27, -4.23, z0 + wall_h * 0.5), (0.15, 0.22, wall_h))
    bm_append_box(bm_cap,   (4.27, -4.23, z0 + wall_h + 0.015), (0.20, 0.26, 0.030), bevel=0.005)

    # Sculpted Art Deco limestone pilasters on BOTH South (camera-facing) & North inner faces!
    for px in (2.33, 2.92, 3.66, 4.27):
        bm_append_box(bm_cap, (px, -4.34, z0 + wall_h * 0.5), (0.13, 0.21, wall_h + 0.010), bevel=0.005)

    # Recessed wooden basement doorway with brass knob on BOTH South exterior & North inner face!
    for dy_s in (-1.0, 1.0):
        bm_append_box(bm_shade, (3.29, -4.34 + dy_s * 0.080, z0 + 0.115), (0.38, 0.024, 0.21))
        bm_append_box(bm_wood,  (3.29, -4.34 + dy_s * 0.094, z0 + 0.112), (0.28, 0.018, 0.19))
        bm_append_box(bm_brass, (3.36, -4.34 + dy_s * 0.108, z0 + 0.112), (0.022, 0.014, 0.022))

    # Exterior copper utility standpipe along East bay (visible from Hero 3/4 & Top-Down!)
    bm_append_tube_path(
        bm_cop,
        [(3.86, -4.25, z0 + 0.02), (3.86, -4.25, z0 + 0.18), (4.10, -4.25, z0 + 0.18), (4.10, -4.25, z0 + 0.02)],
        0.016, segs=6,
    )
    bm_append_tube_path(
        bm_cop,
        [(3.86, -4.43, z0 + 0.02), (3.86, -4.43, z0 + 0.18), (4.10, -4.43, z0 + 0.18), (4.10, -4.43, z0 + 0.02)],
        0.016, segs=6,
    )

    objs.append(bm_to_obj(bm_lime, "SouthWall_Limestone", mats["limestone"]))
    objs.append(bm_to_obj(bm_shade, "SouthWall_LimestoneShade", mats["limestone_shade"]))
    objs.append(bm_to_obj(bm_cap, "SouthWall_LimestoneCap", mats["limestone_cap"]))
    objs.append(bm_to_obj(bm_wood, "SouthWall_SideDoor", mats["wood_door"]))
    objs.append(bm_to_obj(bm_brass, "SouthWall_BrassHandle", mats["brass"]))
    objs.append(bm_to_obj(bm_cop, "SouthWall_CopperPipe", mats["copper"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. 4 Lush Sculpted Deciduous Street Trees in Dark-Iron Sidewalk Grates
# ---------------------------------------------------------------------------

def build_perimeter_street_trees(mats):
    """
    4 lush, tall, organically branched Manhattan street trees in recessed square
    dark-iron sidewalk grates positioned strictly outside the 10x8 playable grid:
      1. NW Outer Sidewalk: (-4.68, +4.64)
      2. NE Outer Sidewalk: (+4.42, +4.64)
      3. West Outer Rim:    (-5.26, +2.30)  (canopy subtly biased outward -X!)
      4. East Outer Rim:    (+5.26, -2.18)  (canopy subtly biased outward +X!)
    Every trunk, branch, grate, and leafy cluster stays strictly outside [-5..+5] x [-4..+4]!
    """
    objs = []
    z0 = elev_z(0)

    bm_iron = bmesh.new()
    bm_soil = bmesh.new()
    bm_bark = bmesh.new()
    bm_ld = bmesh.new()
    bm_lm = bmesh.new()
    bm_ls = bmesh.new()

    tree_configs = [
        # (tx, ty, height_scale, yaw_deg, seed, canopy_r, bias_xy)
        (-4.68, +4.64, 1.24,  15.0, 701, 0.44, (-0.06, +0.10)),  # NW outer sidewalk
        (+4.44, +4.64, 1.32, 135.0, 702, 0.46, (+0.04, +0.10)),  # NE outer sidewalk (beside Art Deco!)
        (-5.28, +2.28, 1.20,  68.0, 703, 0.36, (-0.18,  0.00)),  # West outer sidewalk flank
        (+5.28, -2.16, 1.22, 220.0, 704, 0.36, (+0.18,  0.00)),  # East outer sidewalk flank
    ]

    for tx, ty, sc, yaw, seed, cr, (bx_bias, by_bias) in tree_configs:
        rng = random.Random(seed)
        rm = rot_deg(yaw=yaw)

        # Recessed square dark-iron NYC sidewalk tree grate (0.42 x 0.42)
        bm_append_box(bm_soil, (tx, ty, z0 + 0.008), (0.36, 0.36, 0.018))
        for s_g in (-1.0, 1.0):
            bm_append_box(bm_iron, (tx, ty + s_g * 0.19, z0 + 0.016), (0.42, 0.040, 0.022))
            bm_append_box(bm_iron, (tx + s_g * 0.19, ty, z0 + 0.016), (0.040, 0.38, 0.022))
        for g_off in (-0.10, 0.10):
            bm_append_box(bm_iron, (tx + g_off, ty, z0 + 0.015), (0.015, 0.36, 0.016))
            bm_append_box(bm_iron, (tx, ty + g_off, z0 + 0.015), (0.36, 0.015, 0.016))
        bm_append_cyl(bm_iron, (tx, ty, z0 + 0.018), 0.090, 0.090, 0.018, segs=8)

        # Tall organically curved tapered bark trunk + 5 ascending forked limbs!
        trunk_h = 0.62 * sc
        trunk_pts = [
            Vector((tx, ty, z0 + 0.01)),
            Vector((tx + bx_bias * 0.35, ty + by_bias * 0.35, z0 + trunk_h * 0.48)),
            Vector((tx + bx_bias * 0.80, ty + by_bias * 0.80, z0 + trunk_h)),
            Vector((tx + bx_bias * 1.00, ty + by_bias * 1.00, z0 + trunk_h + 0.24 * sc)),
        ]
        bm_append_tube_path(bm_bark, trunk_pts, [0.062, 0.048, 0.038, 0.022], segs=7)

        crown_c = Vector((tx + bx_bias, ty + by_bias, z0 + trunk_h + 0.30 * sc))
        # Clamp helper so EVERY leaf cluster vertex stays strictly outside playable [-5.01..+5.01] x [-4.01..+4.01]!
        def safe_clump_pos(p, r_xy):
            px, py, pz = p.x, p.y, p.z
            if tx < -5.0:
                px = min(px, -5.03 - r_xy * 1.18)
            elif tx > 5.0:
                px = max(px,  5.03 + r_xy * 1.18)
            if ty > 4.0:
                py = max(py,  4.03 + r_xy * 1.18)
            return Vector((px, py, pz))

        for bi in range(5):
            ba = math.radians(yaw + bi * 72.0 + rng.uniform(-14.0, 14.0))
            b_base = Vector((tx + bx_bias * 0.75, ty + by_bias * 0.75, z0 + trunk_h * 0.82))
            b_tip = safe_clump_pos(
                crown_c + Vector((math.cos(ba) * cr * 0.56, math.sin(ba) * cr * 0.56, rng.uniform(-0.02, 0.14) * sc)),
                0.02,
            )
            bm_append_tube_path(bm_bark, [b_base, (b_base + b_tip) * 0.5 + Vector((0, 0, 0.05)), b_tip], [0.025, 0.018, 0.011], segs=5)

        # Rich 28-tuft organic sunlit deciduous canopy (smaller overlapping irregular leafy clusters = museum bonsai look!)
        # 1) 9 Deep shaded lower bough tufts
        for i in range(9):
            ang = math.radians(yaw + i * 40.0 + rng.uniform(-12.0, 12.0))
            dist = cr * rng.uniform(0.32, 0.66)
            r_cl = cr * rng.uniform(0.24, 0.33)
            p = safe_clump_pos(crown_c + Vector((math.cos(ang) * dist, math.sin(ang) * dist, rng.uniform(-0.14, 0.01) * sc)), r_cl)
            bm_append_ico_clump(bm_ld, p, r_cl, r_cl * 0.94, r_cl * 0.82, seed=seed * 31 + i, subdivs=1, rot_mat3=rm)

        # 2) 11 Mid lush olive-green crown tufts
        for i in range(11):
            ang = math.radians(yaw + 18.0 + i * 32.7 + rng.uniform(-12.0, 12.0))
            dist = cr * rng.uniform(0.22, 0.62)
            r_cl = cr * rng.uniform(0.25, 0.34)
            p = safe_clump_pos(crown_c + Vector((math.cos(ang) * dist, math.sin(ang) * dist, rng.uniform(0.02, 0.22) * sc)), r_cl)
            bm_append_ico_clump(bm_lm, p, r_cl, r_cl * 0.96, r_cl * 0.84, seed=seed * 47 + i, subdivs=1, rot_mat3=rm)

        # 3) 8 Sunlit golden-green upper crown tips
        for i in range(8):
            ang = math.radians(yaw + i * 45.0 + rng.uniform(-14.0, 14.0))
            dist = cr * (0.08 if i == 0 else rng.uniform(0.18, 0.44))
            r_cl = cr * rng.uniform(0.22, 0.32)
            pz_off = (0.34 if i == 0 else rng.uniform(0.16, 0.30)) * sc
            p = safe_clump_pos(crown_c + Vector((math.cos(ang) * dist, math.sin(ang) * dist, pz_off)), r_cl)
            bm_append_ico_clump(bm_ls, p, r_cl, r_cl * 0.94, r_cl * 0.82, seed=seed * 61 + i, subdivs=1, rot_mat3=rm)

    objs.append(bm_to_obj(bm_iron, "RimTrees_IronGrates", mats["iron_black"]))
    objs.append(bm_to_obj(bm_soil, "RimTrees_Soil", mats["soil"]))
    objs.append(bm_to_obj(bm_bark, "RimTrees_Trunks", mats["bark"], smooth=True))
    objs.append(bm_to_obj(bm_ld, "RimTrees_FoliageDark", mats["leaf_dark"]))
    objs.append(bm_to_obj(bm_lm, "RimTrees_FoliageMid", mats["leaf_mid"]))
    objs.append(bm_to_obj(bm_ls, "RimTrees_FoliageSun", mats["leaf_sun"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. Blocking Hero Landmark (4,3): Iconic Classic NYC Yellow Checker Cab!
# ---------------------------------------------------------------------------

def build_yellow_checker_cab(mats):
    """
    Showstopper Classic NYC Yellow Checker Cab cleanly inside blocking tile (4,3)
    (bx = -0.5, by = +0.5), angled at -12 deg across the intersection:
      - Golden-yellow sculpted sedan hood, body, trunk & flared wheel wells
      - Alternating black-and-white checkered side trim strip along both doors
      - Tapered greenhouse cabin with yellow pillars & recessed dark glass windows
      - Glowing warm rooftop TAXI medallion light box
      - Bright chrome bumpers, ribbed radiator grille, hubcaps & side mirrors
      - 4 detailed rubber tires seated flush at elev_z(0)
      - Glowing warm headlights & ruby-red taillights!
    Footprint strictly <= 0.475m half-extent from tile (4,3) center!
    """
    objs = []
    bx, by = tile_xy(TAXI_TILE[0], TAXI_TILE[1], W, H)
    z0 = elev_z(0)
    yaw = -12.0
    rm = rot_deg(yaw=yaw)

    def xf(lx, ly, lz):
        return Vector((bx, by, z0)) + rm @ Vector((lx, ly, lz))

    bm_yel = bmesh.new()
    bm_blk = bmesh.new()
    bm_wht = bmesh.new()
    bm_chr = bmesh.new()
    bm_gls = bmesh.new()
    bm_head = bmesh.new()
    bm_tail = bmesh.new()
    bm_sign = bmesh.new()

    # A. Dark Chassis Underbody & Rocker Skirts
    bm_append_box(bm_blk, xf(0.0, 0.0, 0.072), (0.76, 0.35, 0.068), rm)

    # B. Sculpted Golden-Yellow Lower Sedan Body
    bm_append_box(bm_yel, xf(0.0, 0.0, 0.162), (0.81, 0.39, 0.132), rm, bevel=0.016)
    bm_append_trap_box(bm_yel, xf(0.255, 0.0, 0.236), (0.28, 0.36, 0.028), top_scale_x=0.88, top_scale_y=0.88, rot_mat3=rm)
    bm_append_box(bm_yel, xf(0.255, 0.0, 0.254), (0.22, 0.10, 0.012), rm, bevel=0.003)  # Classic hood center ridge
    bm_append_trap_box(bm_yel, xf(-0.295, 0.0, 0.234), (0.20, 0.36, 0.024), top_scale_x=0.88, top_scale_y=0.90, rot_mat3=rm)
    for wx in (-0.255, +0.255):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_yel, xf(wx, sy * 0.194, 0.155), (0.175, 0.024, 0.055), rm, bevel=0.005)

    # C. Tapered Greenhouse Cabin & Recessed Dark-Tinted Windshield / Side / Rear Windows (clean 14mm recess!)
    bm_append_trap_box(bm_gls, xf(-0.025, 0.0, 0.296), (0.42, 0.305, 0.144), top_scale_x=0.74, top_scale_y=0.82, rot_mat3=rm)
    bm_append_trap_box(bm_yel, xf(-0.025, 0.0, 0.378), (0.335, 0.292, 0.036), top_scale_x=0.90, top_scale_y=0.90, rot_mat3=rm)
    for sy in (-1.0, 1.0):
        bm_append_box(bm_yel, xf(-0.015, sy * 0.158, 0.298), (0.036, 0.028, 0.140), rm)
        bm_append_box(bm_yel, xf( 0.148, sy * 0.154, 0.298), (0.028, 0.030, 0.148), rm @ rot_deg(roll=-20.0))
        bm_append_box(bm_yel, xf(-0.196, sy * 0.154, 0.298), (0.044, 0.030, 0.148), rm @ rot_deg(roll=22.0))
        bm_append_box(bm_chr, xf(0.145, sy * 0.214, 0.240), (0.026, 0.036, 0.024), rm)
        bm_append_box(bm_chr, xf(0.030, sy * 0.210, 0.204), (0.038, 0.018, 0.012), rm)
        bm_append_box(bm_chr, xf(-0.105, sy * 0.210, 0.204), (0.038, 0.018, 0.012), rm)

    # D. Iconic Black-and-White Checkered Side Trim Strip along BOTH doors (solid black band + 12mm proud white checkers!)
    n_chk = 7
    chk_w = 0.044
    for sy in (-1.0, 1.0):
        bm_append_box(bm_blk, xf(0.0, sy * 0.198, 0.164), (0.312, 0.022, 0.044), rm)
        for ci in range(n_chk):
            cx_k = -0.132 + ci * chk_w
            z_off = 0.174 if (ci % 2 == 0) else 0.154
            bm_append_box(bm_wht, xf(cx_k, sy * 0.208, z_off), (chk_w - 0.004, 0.022, 0.018), rm)

    # E. Iconic Glowing Rooftop "TAXI" Light Sign (z = 0.392 .. 0.456!)
    bm_append_box(bm_blk,  xf(0.00, 0.0, 0.400), (0.072, 0.165, 0.022), rm)
    bm_append_trap_box(bm_sign, xf(0.00, 0.0, 0.428), (0.062, 0.152, 0.048), top_scale_x=0.76, top_scale_y=0.88, rot_mat3=rm)
    bm_append_box(bm_blk,  xf(0.00, 0.0, 0.455), (0.048, 0.136, 0.014), rm)

    # F. Bright Chrome Bumpers, Ribbed Front Grille, Glowing Headlights & Ruby Taillights
    bm_append_box(bm_chr, xf( 0.416, 0.0, 0.112), (0.042, 0.41, 0.042), rm, bevel=0.006)
    bm_append_box(bm_chr, xf(-0.416, 0.0, 0.112), (0.042, 0.41, 0.042), rm, bevel=0.006)
    for by_b in (-0.11, 0.11):
        bm_append_box(bm_chr, xf( 0.432, by_b, 0.118), (0.024, 0.026, 0.054), rm)
        bm_append_box(bm_chr, xf(-0.432, by_b, 0.118), (0.024, 0.026, 0.054), rm)
    bm_append_box(bm_blk, xf(0.408, 0.0, 0.172), (0.022, 0.21, 0.058), rm)
    for gy_r in (-0.06, -0.02, 0.02, 0.06):
        bm_append_box(bm_chr, xf(0.422, gy_r, 0.172), (0.018, 0.012, 0.050), rm)
    for hy_l in (-0.142, 0.142):
        bm_append_cyl(bm_chr,  xf(0.408, hy_l, 0.176), 0.034, 0.034, 0.026, rm @ rot_deg(roll=90.0), segs=10)
        bm_append_cyl(bm_head, xf(0.424, hy_l, 0.176), 0.026, 0.026, 0.018, rm @ rot_deg(roll=90.0), segs=10)
    bm_append_box(bm_wht, xf(-0.414, 0.0, 0.155), (0.024, 0.092, 0.036), rm)
    for ty_l in (-0.146, 0.146):
        bm_append_box(bm_chr,  xf(-0.410, ty_l, 0.178), (0.020, 0.068, 0.038), rm)
        bm_append_box(bm_tail, xf(-0.424, ty_l, 0.178), (0.016, 0.054, 0.024), rm)

    # G. 4 Rubber Tires + Bright Chrome Hubcaps Seated Flush on Road
    wheel_r = 0.082
    for wx in (-0.255, +0.255):
        bm_append_cyl(bm_blk, xf(wx, 0.0, wheel_r), 0.018, 0.018, 0.34, rm @ rot_deg(pitch=90.0), segs=6)
        for sy in (-1.0, 1.0):
            bm_append_cyl(bm_blk, xf(wx, sy * 0.180, wheel_r), wheel_r, wheel_r, 0.054, rm @ rot_deg(pitch=90.0), segs=14)
            bm_append_cyl(bm_chr, xf(wx, sy * 0.204, wheel_r), wheel_r * 0.56, wheel_r * 0.52, 0.020, rm @ rot_deg(pitch=90.0), segs=10)

    objs.append(bm_to_obj(bm_yel, "Taxi_YellowBody", mats["taxi_yellow"]))
    objs.append(bm_to_obj(bm_blk, "Taxi_TiresAndTrim", mats["taxi_rubber"]))
    objs.append(bm_to_obj(bm_wht, "Taxi_CheckersWhite", mats["ivory"]))
    objs.append(bm_to_obj(bm_chr, "Taxi_Chrome", mats["chrome"]))
    objs.append(bm_to_obj(bm_gls, "Taxi_Windows", mats["glass_dark"]))
    objs.append(bm_to_obj(bm_head, "Taxi_Headlights", mats["glow_headlight"]))
    objs.append(bm_to_obj(bm_tail, "Taxi_Taillights", mats["glow_red"]))
    objs.append(bm_to_obj(bm_sign, "Taxi_RoofSign", mats["glow_lamp"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 8. 3 Blocking Landmarks ((5,4), (2,2), (7,5)): NYC Newsstands + Streetlamps!
# ---------------------------------------------------------------------------

def build_newsstands_and_streetlamps(mats):
    """
    3 Iconic Green-Roofed Midtown NYC Newsstands paired with Ornate Black
    Cast-Iron Streetlamps on blocking tiles (5,4), (2,2), and (7,5):
      - Dark forest-green paneled kiosk body with counter shelf & recessed display bay
      - Curved ribbed green metal canopy awning (extruded true arch profile!)
      - 3 stepped colorful magazine & newspaper rows + colorful framed NYC poster
        ads on back & side panels (looks museum-grade from ALL 360 deg!)
      - Warm recessed interior header light bar
      - Ornate fluted black cast-iron NYC streetlamp with scrolled twin gooseneck
        arm & warm glowing teardrop globe lanterns!
    Each pair stays strictly <= 0.475m half-extent inside its assigned tile!
    """
    objs = []
    z0 = elev_z(0)

    bm_conc = bmesh.new()
    bm_grn = bmesh.new()
    bm_roof = bmesh.new()
    bm_iron = bmesh.new()
    bm_wood = bmesh.new()
    bm_red = bmesh.new()
    bm_blu = bmesh.new()
    bm_yel = bmesh.new()
    bm_ivo = bmesh.new()
    bm_glow = bmesh.new()

    newsstand_configs = [
        (2, 2,   0.0, +1.0),  # NW corner: front faces South toward taxi & Hero camera
        (5, 4,  90.0, -1.0),  # Center-SE: front faces East toward crosswalk & Hero camera
        (7, 5, 180.0, +1.0),  # SE corner: front faces North toward intersection & Back camera
    ]

    arch_yz = []
    n_arc = 7
    y_back_a, y_front_a = 0.27, -0.34
    z_eave = 0.54
    z_crown = 0.70
    for i in range(n_arc + 1):
        t = i / float(n_arc)
        ang = math.pi * t
        py = y_back_a + (y_front_a - y_back_a) * t
        pz = z_eave + math.sin(ang) * (z_crown - z_eave)
        arch_yz.append((py, pz))
    arch_yz.append((y_front_a, z_eave - 0.036))
    arch_yz.append((y_front_a + 0.025, z_eave - 0.036))
    arch_yz.append((y_front_a + 0.025, z_eave - 0.010))
    arch_yz.append((y_back_a, z_eave - 0.010))

    for gx, gy, yaw, l_sign in newsstand_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(yaw=yaw)

        kx_off = -l_sign * 0.105
        ky_off = +0.065

        def xf(lx, ly, lz):
            return Vector((bx, by, z0)) + rm @ Vector((lx + kx_off, ly + ky_off, lz))

        def xf_tile(lx, ly, lz):
            return Vector((bx, by, z0)) + rm @ Vector((lx, ly, lz))

        # 1. Concrete curb base pad
        bm_append_box(bm_conc, xf(0.0, 0.02, 0.018), (0.62, 0.48, 0.036), rm, bevel=0.006)

        # 2. Forest-green paneled newsstand kiosk body
        bm_append_box(bm_grn, xf(0.0, 0.02, 0.145), (0.58, 0.44, 0.220), rm, bevel=0.008)
        bm_append_box(bm_grn, xf(0.0, 0.185, 0.395), (0.58, 0.11, 0.295), rm)
        for sx_w in (-1.0, 1.0):
            bm_append_box(bm_grn, xf(sx_w * 0.258, 0.01, 0.395), (0.064, 0.42, 0.295), rm)
            # Framed NYC sidewalk ad poster box on outer side walls (+14mm dark frame, +12mm poster!)
            bm_append_box(bm_iron, xf(sx_w * 0.298, 0.02, 0.29), (0.014, 0.28, 0.30), rm)
            bm_append_box(bm_ivo,  xf(sx_w * 0.310, 0.02, 0.29), (0.010, 0.22, 0.24), rm)
            bm_append_box(bm_red if sx_w > 0 else bm_blu, xf(sx_w * 0.320, 0.02, 0.33), (0.008, 0.16, 0.09), rm)
        # Rear decorative NYC Broadway/Daily Bugle framed posters so Back/opposite view pops!
        for rx_b, ad_bm in ((-0.14, bm_yel), (0.14, bm_red)):
            bm_append_box(bm_iron, xf(rx_b, 0.248, 0.30), (0.20, 0.014, 0.30), rm)
            bm_append_box(bm_ivo,  xf(rx_b, 0.260, 0.30), (0.15, 0.010, 0.24), rm)
            bm_append_box(ad_bm,   xf(rx_b, 0.270, 0.34), (0.11, 0.008, 0.09), rm)
        bm_append_box(bm_wood, xf(0.0, -0.225, 0.262), (0.60, 0.12, 0.026), rm, bevel=0.005)

        # 3. Recessed Interior Display Bay: Warm Overhead Light + 3 Stepped Rows of Colorful Magazines!
        bm_append_box(bm_glow, xf(0.0, -0.05, 0.515), (0.42, 0.10, 0.022), rm)
        for row_i, (ry_s, rz_s) in enumerate(((0.09, 0.42), (0.01, 0.35), (-0.08, 0.29))):
            bm_append_box(bm_wood, xf(0.0, ry_s, rz_s - 0.014), (0.44, 0.085, 0.014), rm)
            mag_bms = (bm_red, bm_ivo, bm_blu, bm_yel, bm_ivo, bm_red)
            for mi in range(6):
                mx = -0.185 + mi * 0.074
                mbm = mag_bms[(mi + row_i * 2) % len(mag_bms)]
                bm_append_box(mbm, xf(mx, ry_s - 0.015, rz_s + 0.022), (0.054, 0.024, 0.062), rm @ rot_deg(pitch=-18.0))
        bm_append_box(bm_ivo, xf(-0.17, -0.225, 0.292), (0.11, 0.085, 0.034), rm)
        bm_append_box(bm_ivo, xf( 0.15, -0.225, 0.290), (0.10, 0.080, 0.030), rm)

        # 4. Signature Curved Ribbed Green Metal Canopy Awning
        bm_append_extrude_x(
            bm_roof, arch_yz, -0.330, +0.330,
            rot_mat3=rm, offset=xf(0.0, 0.0, 0.0),
        )
        for rx_rib in (-0.295, -0.148, 0.0, 0.148, 0.295):
            for ti in range(4):
                t0 = (ti + 0.5) / 4.0
                ang = math.pi * t0
                py_r = y_back_a + (y_front_a - y_back_a) * t0
                pz_r = z_eave + math.sin(ang) * (z_crown - z_eave) + 0.012
                slope = math.degrees(math.atan2(math.cos(ang) * (z_crown - z_eave) * math.pi, -(y_front_a - y_back_a)))
                bm_append_box(bm_grn, xf(rx_rib, py_r, pz_r), (0.022, 0.145, 0.018), rm @ rot_deg(pitch=-slope * 0.55))

        # 5. Ornate Black Cast-Iron NYC Streetlamp tucked cleanly on front corner of tile!
        lp_x = l_sign * 0.32
        lp_y = -0.31
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.045), 0.068, 0.056, 0.090, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.160), 0.048, 0.032, 0.150, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.600), 0.026, 0.018, 0.740, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.420), 0.034, 0.034, 0.026, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.960), 0.036, 0.028, 0.042, rm, segs=8)
        for arm_s in (-1.0, 1.0):
            arm_p = [
                xf_tile(lp_x, lp_y, 0.965),
                xf_tile(lp_x + arm_s * 0.052, lp_y, 1.032),
                xf_tile(lp_x + arm_s * 0.092, lp_y, 1.018),
                xf_tile(lp_x + arm_s * 0.095, lp_y, 0.968),
            ]
            bm_append_tube_path(bm_iron, arm_p, 0.012, segs=6)
            gl_c = xf_tile(lp_x + arm_s * 0.095, lp_y, 0.922)
            bm_append_cyl(bm_iron, xf_tile(lp_x + arm_s * 0.095, lp_y, 0.962), 0.042, 0.018, 0.028, rm, segs=8)
            bm_append_sphere(bm_glow, gl_c, 0.042, scale_xyz=(1.0, 1.0, 1.18), rot_mat3=rm, u_segs=8, v_segs=6)
            bm_append_cyl(bm_iron, xf_tile(lp_x + arm_s * 0.095, lp_y, 0.870), 0.014, 0.005, 0.022, rm, segs=6)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 1.045), 0.018, 0.004, 0.11, rm, segs=6)

    objs.append(bm_to_obj(bm_conc, "Newsstands_BasePads", mats["concrete"]))
    objs.append(bm_to_obj(bm_grn, "Newsstands_GreenBody", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_roof, "Newsstands_CurvedRoofs", mats["nyc_green_roof"]))
    objs.append(bm_to_obj(bm_iron, "Newsstands_Streetlamps", mats["iron_black"]))
    objs.append(bm_to_obj(bm_wood, "Newsstands_Counters", mats["wood_door"]))
    objs.append(bm_to_obj(bm_red, "Newsstands_MagsRed", mats["red_paint"]))
    objs.append(bm_to_obj(bm_blu, "Newsstands_MagsBlue", mats["blue_usps"]))
    objs.append(bm_to_obj(bm_yel, "Newsstands_MagsYellow", mats["yellow_box"]))
    objs.append(bm_to_obj(bm_ivo, "Newsstands_Newspapers", mats["ivory"]))
    objs.append(bm_to_obj(bm_glow, "Newsstands_LampGlobes", mats["glow_lamp"], smooth=True))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 9. 8 Hindering Cover Tiles (Hot-Dog Carts, Jersey Barriers, Hydrants, Mailboxes!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Exact 8 Hindering Cover tiles:
      [(3,5), (6,2), (4,5), (5,2), (2,5), (7,2), (0,3), (9,4)]
    STRICT CONTRACT:
      - ALL vertices strictly z <= elev_z(0) + 0.340m!
      - ALL props pushed cleanly to tile rims/corners leaving tile center radius
        r >= 0.310m completely clear so miniatures stand flush without clipping!
    """
    objs = []
    z0 = elev_z(0)

    bm_conc = bmesh.new()
    bm_conc_dk = bmesh.new()
    bm_steel = bmesh.new()
    bm_iron = bmesh.new()
    bm_red = bmesh.new()
    bm_yel = bmesh.new()
    bm_blu = bmesh.new()
    bm_grn = bmesh.new()
    bm_ivo = bmesh.new()
    bm_amb = bmesh.new()

    def add_jersey_barrier(cx, cy, yaw_deg, length=0.60, height=0.255):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_trap_box(bm_conc, (cx, cy, z0 + 0.048), (length, 0.135, 0.096), top_scale_x=0.98, top_scale_y=0.64, rot_mat3=rm)
        bm_append_trap_box(bm_conc, (cx, cy, z0 + 0.168), (length - 0.01, 0.088, 0.148), top_scale_x=0.98, top_scale_y=0.64, rot_mat3=rm)
        bm_append_box(bm_conc_dk, (cx, cy, z0 + height), (length + 0.008, 0.060, 0.020), rm)
        for dx_d in (-length * 0.26, length * 0.26):
            p_d = Vector((cx, cy, z0 + 0.022)) + rm @ Vector((dx_d, 0.0, 0.0))
            bm_append_box(bm_iron, p_d, (0.065, 0.145, 0.030), rm)
        for ex in (-length * 0.42, length * 0.42):
            p_e = Vector((cx, cy, z0 + 0.228)) + rm @ Vector((ex, 0.0, 0.0))
            bm_append_box(bm_amb, p_e, (0.040, 0.082, 0.018), rm)

    def add_fire_hydrant(cx, cy):
        bm_append_cyl(bm_conc_dk, (cx, cy, z0 + 0.012), 0.056, 0.050, 0.024, segs=8)
        bm_append_cyl(bm_red, (cx, cy, z0 + 0.098), 0.040, 0.036, 0.150, segs=10)
        bm_append_cyl(bm_red, (cx, cy, z0 + 0.180), 0.046, 0.042, 0.022, segs=10)
        bm_append_sphere(bm_red, (cx, cy, z0 + 0.198), 0.036, scale_xyz=(1.0, 1.0, 0.65), u_segs=8, v_segs=5)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.222), 0.012, 0.010, 0.020, segs=6)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.132), 0.018, 0.018, 0.106, rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.125), 0.022, 0.022, 0.098, rot_deg(roll=90.0), segs=8)

    def add_usps_mailbox(cx, cy, yaw_deg=0.0):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(bm_blu, (cx, cy, z0 + 0.118), (0.125, 0.115, 0.175), rm, bevel=0.006)
        bm_append_cyl(bm_blu, (cx, cy, z0 + 0.205), 0.058, 0.058, 0.125, rm @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.044, 0.044):
            for ly in (-0.040, 0.040):
                p_l = Vector((cx, cy, z0 + 0.016)) + rm @ Vector((lx, ly, 0.0))
                bm_append_box(bm_iron, p_l, (0.018, 0.018, 0.032), rm)
        bm_append_box(bm_ivo, Vector((cx, cy, z0 + 0.172)) + rm @ Vector((0.0, -0.065, 0.0)), (0.072, 0.012, 0.024), rm)

    def add_news_box(cx, cy, color_bm, yaw_deg=0.0):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(color_bm, (cx, cy, z0 + 0.108), (0.112, 0.105, 0.216), rm, bevel=0.005)
        bm_append_box(bm_ivo, Vector((cx, cy, z0 + 0.155)) + rm @ Vector((0.0, -0.058, 0.0)), (0.080, 0.012, 0.064), rm)

    def add_hotdog_cart(cx, cy, yaw_deg):
        """
        Signature NYC Street Hot-Dog Vendor Cart with 8-panel alternating
        Crimson-Red & Golden-Yellow Striped Umbrella!
        Umbrella radius = 0.146m, total height = 0.332m <= 0.34m!
        Tucked at tile corner offset ±0.350m -> min center radius = 0.349m >= 0.31m!
        """
        rm = rot_deg(yaw=yaw_deg)
        def cxf(lx, ly, lz):
            return Vector((cx, cy, z0)) + rm @ Vector((lx, ly, lz))

        bm_append_box(bm_steel, cxf(0.0, 0.0, 0.118), (0.220, 0.138, 0.122), rm, bevel=0.006)
        bm_append_box(bm_yel, cxf(0.0, -0.075, 0.125), (0.160, 0.012, 0.050), rm)
        bm_append_box(bm_red, cxf(0.0, +0.075, 0.125), (0.160, 0.012, 0.050), rm)
        bm_append_box(bm_iron,  cxf(-0.045, 0.0, 0.186), (0.095, 0.105, 0.016), rm)
        bm_append_cyl(bm_yel,   cxf( 0.055, -0.025, 0.194), 0.014, 0.012, 0.028, rm, segs=6)
        bm_append_cyl(bm_red,   cxf( 0.055,  0.025, 0.194), 0.014, 0.012, 0.028, rm, segs=6)
        bm_append_box(bm_iron,  cxf(-0.122, 0.0, 0.165), (0.022, 0.120, 0.014), rm)
        for sy in (-1.0, 1.0):
            bm_append_cyl(bm_iron,  cxf(0.015, sy * 0.078, 0.048), 0.048, 0.048, 0.018, rm @ rot_deg(pitch=90.0), segs=10)
            bm_append_cyl(bm_steel, cxf(0.015, sy * 0.088, 0.048), 0.024, 0.024, 0.010, rm @ rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_iron, cxf(-0.085, 0.0, 0.032), 0.012, 0.012, 0.064, rm, segs=6)

        u_r = 0.144
        z_rim = 0.268
        z_peak = 0.326
        bm_append_cyl(bm_steel, cxf(0.0, 0.0, 0.245), 0.010, 0.010, 0.140, rm, segs=6)
        bm_append_cyl(bm_iron,  cxf(0.0, 0.0, 0.330), 0.012, 0.005, 0.012, rm, segs=6)
        n_pan = 8
        for pi in range(n_pan):
            a0 = 2.0 * math.pi * pi / n_pan
            a1 = 2.0 * math.pi * (pi + 1) / n_pan
            dst = bm_red if (pi % 2 == 0) else bm_yel
            t_th = 0.014
            v_pt = dst.verts.new(cxf(0.0, 0.0, z_peak))
            v_pb = dst.verts.new(cxf(0.0, 0.0, z_peak - t_th))
            v_0t = dst.verts.new(cxf(math.cos(a0) * u_r, math.sin(a0) * u_r, z_rim))
            v_1t = dst.verts.new(cxf(math.cos(a1) * u_r, math.sin(a1) * u_r, z_rim))
            v_0b = dst.verts.new(cxf(math.cos(a0) * u_r, math.sin(a0) * u_r, z_rim - 0.024))
            v_1b = dst.verts.new(cxf(math.cos(a1) * u_r, math.sin(a1) * u_r, z_rim - 0.024))
            dst.faces.new((v_pt, v_0t, v_1t))
            dst.faces.new((v_pb, v_1b, v_0b))
            dst.faces.new((v_0t, v_0b, v_1b, v_1t))
            dst.faces.new((v_pt, v_pb, v_0b, v_0t))
            dst.faces.new((v_pt, v_1t, v_1b, v_pb))

    def add_trash_bin(cx, cy):
        bm_append_cyl(bm_iron,  (cx, cy, z0 + 0.100), 0.048, 0.062, 0.200, segs=8)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.198), 0.064, 0.064, 0.016, segs=8)

    def add_traffic_cone(cx, cy):
        bm_append_box(bm_iron, (cx, cy, z0 + 0.010), (0.095, 0.095, 0.020))
        bm_append_cyl(bm_red,  (cx, cy, z0 + 0.098), 0.040, 0.011, 0.170, segs=8)
        bm_append_cyl(bm_ivo,  (cx, cy, z0 + 0.118), 0.028, 0.022, 0.036, segs=8)

    # 1. Iconic Striped-Umbrella Hot-Dog Vendor Carts on (2,5) [SW curb] & (7,2) [NE curb]!
    bx, by = tile_xy(2, 5, W, H)
    add_hotdog_cart(bx - 0.350, by + 0.350, yaw_deg=-24.0)
    add_usps_mailbox(bx - 0.38, by - 0.38, yaw_deg=0.0)
    add_news_box(bx - 0.22, by - 0.40, bm_red, yaw_deg=0.0)

    bx, by = tile_xy(7, 2, W, H)
    add_hotdog_cart(bx + 0.350, by - 0.350, yaw_deg=156.0)
    add_fire_hydrant(bx + 0.40, by + 0.40)

    # 2. Concrete Jersey Barriers framing the crosswalk lanes on (3,5), (4,5), (5,2), (6,2)!
    bx, by = tile_xy(3, 5, W, H)
    add_jersey_barrier(bx, by - 0.422, yaw_deg=0.0, length=0.60)
    add_fire_hydrant(bx - 0.40, by + 0.40)

    bx, by = tile_xy(4, 5, W, H)
    add_jersey_barrier(bx, by - 0.422, yaw_deg=0.0, length=0.60)
    add_traffic_cone(bx + 0.39, by + 0.39)

    bx, by = tile_xy(5, 2, W, H)
    add_jersey_barrier(bx, by + 0.422, yaw_deg=0.0, length=0.60)
    add_traffic_cone(bx - 0.39, by - 0.39)

    bx, by = tile_xy(6, 2, W, H)
    add_jersey_barrier(bx, by + 0.422, yaw_deg=0.0, length=0.60)
    add_fire_hydrant(bx + 0.40, by - 0.40)

    # 3. Classic NYC Sidewalk Mailbox / Newspaper Box / Hydrant Clusters on (0,3) [West] & (9,4) [East]!
    bx, by = tile_xy(0, 3, W, H)
    add_usps_mailbox(bx - 0.40, by + 0.20, yaw_deg=-90.0)
    add_news_box(bx - 0.40, by + 0.03, bm_grn, yaw_deg=-90.0)
    add_news_box(bx - 0.40, by - 0.13, bm_yel, yaw_deg=-90.0)
    add_fire_hydrant(bx - 0.40, by - 0.38)
    add_trash_bin(bx + 0.39, by + 0.39)

    bx, by = tile_xy(9, 4, W, H)
    add_usps_mailbox(bx + 0.40, by - 0.20, yaw_deg=90.0)
    add_news_box(bx + 0.40, by - 0.03, bm_red, yaw_deg=90.0)
    add_news_box(bx + 0.40, by + 0.13, bm_grn, yaw_deg=90.0)
    add_fire_hydrant(bx + 0.40, by + 0.38)
    add_trash_bin(bx - 0.39, by - 0.39)

    objs.append(bm_to_obj(bm_conc, "Cover_JerseyBarriers", mats["concrete"]))
    objs.append(bm_to_obj(bm_conc_dk, "Cover_ConcreteCaps", mats["concrete_dark"]))
    objs.append(bm_to_obj(bm_steel, "Cover_HotdogCartSteel", mats["steel_galv"]))
    objs.append(bm_to_obj(bm_iron, "Cover_CastIron", mats["iron_black"]))
    objs.append(bm_to_obj(bm_red, "Cover_HydrantsAndUmbrellaRed", mats["red_paint"]))
    objs.append(bm_to_obj(bm_yel, "Cover_UmbrellaAndBoxesYellow", mats["yellow_box"]))
    objs.append(bm_to_obj(bm_blu, "Cover_UspsMailboxes", mats["blue_usps"]))
    objs.append(bm_to_obj(bm_grn, "Cover_NewsBoxesGreen", mats["nyc_green"]))
    objs.append(bm_to_obj(bm_ivo, "Cover_SignFaces", mats["ivory"]))
    objs.append(bm_to_obj(bm_amb, "Cover_BarrierReflectors", mats["glow_lamp"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# Strict Programmatic Tactical Grid, Rim Clearance & Mobile Budget QA Check
# ---------------------------------------------------------------------------

def verify_manhattan_contract(objs):
    z_gnd = elev_z(0)
    z_roof = elev_z(1)

    taxi_max_off = 0.0
    news_max_off = 0.0
    hind_max_z = -1e9
    hind_min_r = 1e9
    roof_min_r = 1e9
    north_min_y = 1e9
    south_wall_max_z = -1e9
    south_wall_max_y = -1e9
    south_frame_max_z = -1e9
    tree_intrusion = 0.0

    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co

            if o.name.startswith("Taxi_"):
                tx, ty = tile_xy(TAXI_TILE[0], TAXI_TILE[1], W, H)
                taxi_max_off = max(taxi_max_off, abs(wp.x - tx), abs(wp.y - ty))

            elif o.name.startswith("Newsstands_"):
                best = min(
                    max(abs(wp.x - tile_xy(gx, gy, W, H)[0]), abs(wp.y - tile_xy(gx, gy, W, H)[1]))
                    for gx, gy in NEWSSTAND_TILES
                )
                news_max_off = max(news_max_off, best)

            elif o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in HINDERING_TILES
                )
                hind_min_r = min(hind_min_r, best_r)

            elif o.name.startswith("Brownstones_") and "IronStairs" not in o.name:
                if wp.z > z_roof + 0.015:
                    best_r = min(
                        math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                        for gx, gy in ELEV_TILES
                    )
                    roof_min_r = min(roof_min_r, best_r)

            elif o.name.startswith("NorthBackdrop_"):
                north_min_y = min(north_min_y, wp.y)

            elif o.name.startswith("SouthWall_"):
                south_wall_max_z = max(south_wall_max_z, wp.z)
                south_wall_max_y = max(south_wall_max_y, wp.y)

            elif o.name.startswith("Frame_"):
                if wp.y < -4.02:
                    south_frame_max_z = max(south_frame_max_z, wp.z)

            elif o.name.startswith("RimTrees_"):
                if abs(wp.x) < 5.00 and abs(wp.y) < 4.00:
                    intr = min(5.00 - abs(wp.x), 4.00 - abs(wp.y))
                    tree_intrusion = max(tree_intrusion, intr)

    print(f"[QA CHECK] Yellow Cab max tile half-extent       = {taxi_max_off:.3f} (<= 0.480)")
    print(f"[QA CHECK] Newsstands+Lamps max tile half-extent = {news_max_off:.3f} (<= 0.480)")
    print(f"[QA CHECK] Hindering Cover max Z above floor     = {hind_max_z - z_gnd:.3f} (<= 0.340), min center r = {hind_min_r:.3f} (>= 0.300)")
    print(f"[QA CHECK] Brownstone Roof Props min center r    = {roof_min_r:.3f} (>= 0.420)")
    print(f"[QA CHECK] North Backdrop min by                 = {north_min_y:.3f} (> 4.060)")
    print(f"[QA CHECK] South Cutaway Wall max by={south_wall_max_y:.3f} (<-4.08), max Z={south_wall_max_z:.3f} (<= 0.280)")
    print(f"[QA CHECK] South Frame Rim max Z                 = {south_frame_max_z:.3f} (<= 0.065)")
    print(f"[QA CHECK] Rim Street Trees playable intrusion   = {tree_intrusion:.4f} (== 0.000)")

    assert taxi_max_off <= 0.480, f"Yellow Cab spills outside tile (4,3): {taxi_max_off:.3f}"
    assert news_max_off <= 0.480, f"Newsstand/lamp spills outside tile: {news_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall: {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.300, f"Hindering cover encroaches tile center: {hind_min_r:.3f}"
    assert roof_min_r >= 0.420, f"Brownstone rooftop prop encroaches center: {roof_min_r:.3f}"
    assert north_min_y > 4.060, f"North backdrop intrudes on playable board: min_y={north_min_y:.3f}"
    assert south_wall_max_y < -4.080, f"South wall intrudes on playable board: max_y={south_wall_max_y:.3f}"
    assert south_wall_max_z <= 0.280, f"South cutaway wall too tall: {south_wall_max_z:.3f}"
    assert south_frame_max_z <= 0.065, f"South plinth frame too tall: {south_frame_max_z:.3f}"
    assert tree_intrusion <= 0.001, f"Street tree overhangs playable grid by {tree_intrusion:.3f}m!"


def report_mobile_stats(json_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    v_cnt = data["vCount"]
    t_cnt = data["tCount"]
    cols = data["col"]
    mt_counts = {}
    for i in range(3, len(cols), 4):
        mt = cols[i]
        mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[MOBILE STATS] vCount={v_cnt} (budget <= 26000), tCount={t_cnt}")
    print(f"[MOBILE MAT_TYPES] {dict(sorted(mt_counts.items()))}")
    assert v_cnt <= 26000, f"Mobile vCount {v_cnt} exceeds 26,000 budget!"
    return v_cnt, t_cnt


# ---------------------------------------------------------------------------
# Main Build + Dual Export + GLB Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_manhattan_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_manhattan_board(mats))
    objs.extend(build_slate_and_brass_plinth(mats))
    objs.extend(build_brownstone_rooftops_and_stairs(mats))
    objs.extend(build_north_backdrop_and_subway(mats))
    objs.extend(build_south_low_cutaway_wall(mats))
    objs.extend(build_perimeter_street_trees(mats))
    objs.extend(build_yellow_checker_cab(mats))
    objs.extend(build_newsstands_and_streetlamps(mats))
    objs.extend(build_hindering_cover(mats))

    verify_manhattan_contract(objs)

    models_dir = os.path.join(PROJECT_DIR, "public", "models")
    mobile_dir = os.path.join(SCRIPT_DIR, "mobile_meshes")
    audit_png = os.path.join(PROJECT_DIR, "qa-artifacts", "diorama_audit", "manhattan_audit.png")

    export_diorama_dual(
        "diorama_manhattan",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Frame_",
            "Brownstones_",
            "NorthBackdrop_",
            "SouthWall_",
            "Taxi_",
            "Newsstands_",
            "Cover_",
        ),
        mobile_max_verts=26000,
    )

    mob_json = os.path.join(mobile_dir, "diorama_manhattan.json")
    report_mobile_stats(mob_json)

    glb_path = os.path.join(models_dir, "diorama_manhattan.glb")
    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPT] diorama_manhattan.glb prims: {p0} -> {p1} | "
        f"size: {b0 / 1024:.1f}KB -> {b1 / 1024:.1f}KB ({b0 / max(1, b1):.1f}x)"
    )

    sample_markers = [
        (4, 7, 0, "#3b82f6"),  # Hero spawn on South avenue
        (5, 0, 0, "#ef4444"),  # Villain spawn on North avenue
        (1, 3, 1, "#f59e0b"),  # West elevated brownstone rooftop
        (8, 4, 1, "#22c55e"),  # East elevated brownstone rooftop
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_manhattan_diorama()
