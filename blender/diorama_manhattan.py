"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
DOWNTOWN MANHATTAN (10x8) — Concept-Accurate PBR + Baked AO Edition (v3)

Museum-grade golden-hour Midtown NYC intersection diorama sculpted faithfully to
the approved Downtown Manhattan concept art and aligned 100% to the 10x8 tactical
square grid contract (TILE_SIZE = 1.0, ELEV_H = 0.45, WALK_EPS = 0.008):

  - Walkable 10x8 Midtown asphalt intersection with white zebra crosswalks,
    double-yellow centerlines, central manhole, granite corner sidewalks, and
    twin elevated brownstone rooftops (`manhattan_board_albedo/normal/rough`
    with exact planar UVs, `shared_brick_brownstone` PBR + AO on risers).
  - Signature Beveled Veined Black-Marble Collector Plinth (`shared_black_marble`
    PBR + AO, ~0.50m beveled mitered frame down to SLAB_BOT_Z = -0.38) with
    gleaming antique-brass inner bezel lip, continuous stepped brass lower foot
    molding, and 4 heavy mitered L-shaped antique-brass corner armor plates
    with raised dome rivets!
  - Textured Weathered NYC Brownstone Elevated Buildings at (1,3..4) & (8,3..4)
    (`shared_brick_brownstone` PBR + AO, carved `shared_limestone_artdeco`
    dentil cornices & parapet coping, dark `shared_mahogany_wood` & forest-green
    recessed shopfronts, exterior black wrought-iron fire-escape staircases &
    upper landings, compact `shared_gunmetal_armor` rooftop HVAC AC units).
  - North Outer Rim (`by >= +4.08`): L-Shaped Art-Deco Limestone Corner Building
    (`shared_limestone_artdeco` PBR + AO, fluted pilasters, deeply recessed
    multi-pane storefront & upper windows, stepped Art-Deco crown cornice, clean
    finished museum cutaway rear) + Iconic Forest-Green Wrought-Iron NYC Subway
    Entrance with Overhead Archway, Descending Concrete Steps & Twin Glowing
    Emerald-Green Globe Lamps + Silver NYC Traffic Signal Pole with Overhanging
    Mast Arm & Glowing Yellow Stoplight + Blue Mailboxes & Street Boxes.
  - Foreground South Outer Rim (`by <= -4.10`, `z <= 0.270m`): Low L-Shaped
    Carved Cream-Limestone Corner Ruin Alcove (`shared_limestone_artdeco` + AO,
    recessed `shared_mahogany_wood` basement door & weathered copper standpipe).
  - 4 Lush Organic Branching NYC Street Trees in recessed square dark-iron
    sidewalk grates strictly outside the playable grid (gnarled multi-limb bark
    trunks + 54 irregular layered multi-tone leaf-spray tufts per tree with
    baked miniature AO!).
  - 4 Blocking Hero Landmarks (`<= 0.48m` half-extent):
      * (4,3): Glossy NYC Yellow Checker Cab (baked AO, proud white checkers,
        chrome bumpers/grille/hubcaps, warm glowing TAXI roof sign & lamps)
      * (5,4), (2,2), (7,5): 3 Forest-Green NYC Newsstands (curved ribbed roofs,
        colorful magazine rows, framed posters) + Tall Ornate Black Victorian
        Double-Globe Streetlamps (ACES-calibrated warm-amber globes).
  - 8 Hindering Cover Tiles (`z <= 0.34m`, center radius `>= 0.31m` clear):
      * (2,5), (7,2): Red-and-Yellow Striped Umbrella NYC Hot-Dog Vendor Carts
      * (3,5), (4,5), (5,2), (6,2): Weathered Concrete Jersey Barriers, Crimson
        NYC Fire Hydrants & Safety Cones
      * (0,3), (9,4): Blue USPS Mailboxes, Red/Green/Yellow Newspaper Boxes,
        Crimson Fire Hydrants & Street Trash Bins.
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
    apply_box_uv_and_ao,
    bake_miniature_ao_vcol,
    build_carved_board_surface,
    build_sculpted_staircase,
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
# Exact 10x8 Tactical Grid Contract (MAPS.manhattan)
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
    """Append a tapered trapezoidal box (ideal for taxi cabin, Jersey barriers)."""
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


def bm_append_mitered_frame(bm, x0, x1, y0, y1, profile_dz):
    """
    Sweep a closed 2D cross-section profile_dz = [(d, z), ...] cleanly around
    rectangle [x0, x1] x [y0, y1] with exact 45-degree mitered corners!
    Zero overlapping faces, zero Z-fighting, watertight manifold frame.
    """
    n = len(profile_dz)
    tmp = bmesh.new()
    rings = []
    # 4 corner rings in CCW order: SW, SE, NE, NW
    for corner_i in range(4):
        ring = []
        for d, z in profile_dz:
            if corner_i == 0:
                p = Vector((x0 - d, y0 - d, z))
            elif corner_i == 1:
                p = Vector((x1 + d, y0 - d, z))
            elif corner_i == 2:
                p = Vector((x1 + d, y1 + d, z))
            else:
                p = Vector((x0 - d, y1 + d, z))
            ring.append(tmp.verts.new(p))
        rings.append(ring)
    for c in range(4):
        nc = (c + 1) % 4
        r0, r1 = rings[c], rings[nc]
        for i in range(n):
            ni = (i + 1) % n
            tmp.faces.new((r0[i], r1[i], r1[ni], r0[ni]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_mitered_corner_clasp(bm, x0, x1, y0, y1, sx, sy, arm_len, profile_dz):
    """
    Sweep a heavy L-shaped beveled antique-brass corner armor plate snugly around
    corner (sx in {-1,+1}, sy in {-1,+1}) of [x0,x1]x[y0,y1], extending `arm_len`
    along both X and Y sides with clean closed mitered end caps!
    """
    cx_in = x1 if sx > 0 else x0
    cy_in = y1 if sy > 0 else y0
    n = len(profile_dz)
    tmp = bmesh.new()

    # 3 station rings along the L-path: Y-arm end -> Corner miter -> X-arm end
    r_yend = []
    r_corn = []
    r_xend = []
    for d, z in profile_dz:
        r_yend.append(tmp.verts.new(Vector((cx_in + sx * d, cy_in - sy * arm_len, z))))
        r_corn.append(tmp.verts.new(Vector((cx_in + sx * d, cy_in + sy * d, z))))
        r_xend.append(tmp.verts.new(Vector((cx_in - sx * arm_len, cy_in + sy * d, z))))

    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((r_yend[i], r_corn[i], r_corn[ni], r_yend[ni]))
        tmp.faces.new((r_corn[i], r_xend[i], r_xend[ni], r_corn[ni]))
    tmp.faces.new(list(reversed(r_yend)))
    tmp.faces.new(r_xend)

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


def bm_append_leaf_spray(bm, center, rx, ry, rz, seed=1, rot_mat3=None):
    """
    Append an organic asymmetric faceted leaf-spray tuft (flattened botanical
    bough cluster with crisp lobe irregularity — zero lollipop spheres!).
    """
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
    phase = rng.uniform(0.0, math.tau)
    for v in tmp.verts:
        ang = math.atan2(v.co.y, v.co.x)
        lobe = 1.0 + 0.24 * math.sin(ang * 3.0 + phase) + rng.uniform(-0.14, 0.16)
        v.co.x *= rx * lobe
        v.co.y *= ry * lobe
        # Flatter underside, airy crowned upper tuft
        z_mul = 0.65 if v.co.z < 0.0 else 1.12
        v.co.z *= rz * z_mul * rng.uniform(0.84, 1.15)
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


def bm_to_obj(
    bm,
    name,
    mat,
    smooth=False,
    box_uv_scale=None,
    ao_ground_z=None,
    ao_range=0.38,
    ao_dark=0.34,
    ao_underside=0.28,
    ao_top_lift=0.07,
    ao_tint=(1.0, 1.0, 1.0),
    vcol_hex=None,
):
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
    if vcol_hex is not None:
        bake_miniature_ao_vcol(
            obj,
            vcol_hex,
            ground_z=0.0 if ao_ground_z is None else ao_ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            top_lift=ao_top_lift,
            underside_dark=ao_underside,
        )
    elif box_uv_scale is not None and ao_ground_z is not None:
        apply_box_uv_and_ao(
            obj,
            scale=box_uv_scale,
            ground_z=ao_ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            underside_dark=ao_underside,
            top_lift=ao_top_lift,
            tint_srgb=ao_tint,
        )
    elif box_uv_scale is not None:
        apply_box_uv(obj, scale=box_uv_scale)
    return obj


# ---------------------------------------------------------------------------
# Studio-Grade Shared PBR Textured Suites + Miniature AO Materials + ACES Glow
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
        use_vcol_ao=False,  # Board Col stores per-tile mobile albedo colors
    )

    # 2. Shared Weathered NYC Brownstone Brick PBR + Baked AO
    mats["wall"] = load_shared_pbr_mat(
        "Manh_BrownstoneBrick",
        "shared_brick_brownstone",
        metallic=0.0,
        roughness=0.82,
        normal_strength=1.1,
        mobile_mat_type=7,
        mobile_hex="#734131",
        use_vcol_ao=True,
    )

    # 3. Shared Beveled Veined Black-Marble Collector Plinth PBR + Baked AO
    mats["black_marble"] = load_shared_pbr_mat(
        "Manh_BlackMarble",
        "shared_black_marble",
        metallic=0.04,
        roughness=0.28,
        normal_strength=0.70,
        mobile_mat_type=0,
        mobile_hex="#1c2028",
        use_vcol_ao=True,
    )

    # 4. Shared Weathered Art-Deco Cream Limestone PBR + Baked AO
    mats["limestone"] = load_shared_pbr_mat(
        "Manh_ArtDecoLimestone",
        "shared_limestone_artdeco",
        metallic=0.0,
        roughness=0.70,
        normal_strength=1.0,
        mobile_mat_type=7,
        mobile_hex="#b2a896",
        use_vcol_ao=True,
    )

    # 5. Shared Weathered Concrete / Asphalt PBR + Baked AO
    mats["concrete_pbr"] = load_shared_pbr_mat(
        "Manh_WeatheredConcrete",
        "shared_subway_concrete",
        metallic=0.0,
        roughness=0.86,
        normal_strength=0.90,
        mobile_mat_type=7,
        mobile_hex="#565960",
        use_vcol_ao=True,
    )

    # 6. Shared Weathered Dark Mahogany Wood PBR + Baked AO (Storefront & Alcove Doors, Newsstand Counters)
    mats["wood_pbr"] = load_shared_pbr_mat(
        "Manh_MahoganyWood",
        "shared_mahogany_wood",
        metallic=0.0,
        roughness=0.68,
        normal_strength=0.90,
        mobile_mat_type=7,
        mobile_hex="#563421",
        use_vcol_ao=True,
    )

    # 7. Shared Galvanized Gunmetal Armor PBR + Baked AO (Rooftop HVAC AC Units, Hatches, Stair Treads)
    mats["steel_pbr"] = load_shared_pbr_mat(
        "Manh_RooftopSteelPBR",
        "shared_gunmetal_armor",
        metallic=0.58,
        roughness=0.40,
        normal_strength=0.85,
        mobile_mat_type=1,
        mobile_hex="#7d8692",
        use_vcol_ao=True,
    )

    # 8. Shared Hand-Painted Miniature AO Vertex-Color Materials (Rich Crevice AO & Ground Grime!)
    mats["vcol_brass"] = make_vcol_mat("Manh_AntiqueBrassVCol", roughness=0.28, metallic=0.72, mobile_mat_type=1)
    mats["vcol_iron"] = make_vcol_mat("Manh_CastIronVCol", roughness=0.42, metallic=0.62, mobile_mat_type=1)
    mats["vcol_chrome"] = make_vcol_mat("Manh_ChromeVCol", roughness=0.18, metallic=0.90, mobile_mat_type=1)
    mats["vcol_gloss"] = make_vcol_mat("Manh_PaintedGlossVCol", roughness=0.24, metallic=0.10, mobile_mat_type=0)
    mats["vcol_satin"] = make_vcol_mat("Manh_PaintedSatinVCol", roughness=0.46, metallic=0.14, mobile_mat_type=0)
    mats["vcol_matte"] = make_vcol_mat("Manh_BotanicalMatteVCol", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["vcol_glass"] = make_vcol_mat("Manh_TintedGlassVCol", roughness=0.14, metallic=0.24, mobile_mat_type=0)

    # 9. ACES-Filmic Calibrated Pure Saturated Emissives (1.15 .. 1.75 — ZERO White Bleaching!)
    mats["glow_lamp"] = make_diorama_mat(
        "Manh_GlowWarmLamp", "#f59e0b", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.50, mobile_mat_type=3,
    )
    mats["glow_taxi_sign"] = make_diorama_mat(
        "Manh_GlowTaxiSign", "#fbbf24", roughness=0.22,
        emission_hex="#f59e0b", emission_strength=1.45, mobile_mat_type=3,
    )
    mats["glow_headlight"] = make_diorama_mat(
        "Manh_GlowHeadlight", "#fde047", roughness=0.18,
        emission_hex="#facc15", emission_strength=1.60, mobile_mat_type=3,
    )
    mats["glow_subway_green"] = make_diorama_mat(
        "Manh_GlowSubwayGreen", "#22c55e", roughness=0.18,
        emission_hex="#16a34a", emission_strength=1.50, mobile_mat_type=3,
    )
    mats["glow_red"] = make_diorama_mat(
        "Manh_GlowRed", "#ef4444", roughness=0.20,
        emission_hex="#dc2626", emission_strength=1.45, mobile_mat_type=3,
    )
    mats["glow_signal_yellow"] = make_diorama_mat(
        "Manh_GlowSignalYellow", "#fbbf24", roughness=0.18,
        emission_hex="#f59e0b", emission_strength=1.60, mobile_mat_type=3,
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
                # Bright neutral AO multiplier so shared_brick_brownstone renders rich brick + dark ground AO!
                side_srgb = hex_vary("#f5f0ec", delta=delta * 0.25)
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
        wall_uv_scale=1.50,
    )
    objs.append(floor_obj)

    # Dark mortar backing plate underneath seam bevels (top at -0.022: 14mm below tile top!)
    bm_m = bmesh.new()
    bm_append_box(bm_m, (0.0, 0.0, -0.052), (W + 0.04, H + 0.04, 0.060))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["vcol_matte"], vcol_hex="#232528", ao_ground_z=-0.08))
    return objs


# ---------------------------------------------------------------------------
# 2. Signature Beveled Veined Black-Marble Plinth & Heavy Antique-Brass Clasps
# ---------------------------------------------------------------------------

APRON_W_X = -5.52   # West outer sidewalk strip for street tree
APRON_E_X = +5.52   # East outer sidewalk strip for street tree
APRON_S_Y = -4.56   # South outer sidewalk strip for low L-shaped limestone alcove & South avenue
APRON_N_Y = +5.44   # North outer sidewalk strip for L-corner Art-Deco building, Subway & 2 trees

# Exact subway stairwell pit bounds in North apron
SUB_PIT_X0 = -4.02
SUB_PIT_X1 = -2.62
SUB_PIT_Y0 =  4.22
SUB_PIT_Y1 =  4.92


def build_black_marble_and_brass_plinth(mats):
    """
    Concept-art-exact museum collector plinth framing the 10x8 Manhattan board:
      - Weathered textured granite/concrete sidewalk paver apron (`shared_limestone_artdeco`)
        + textured asphalt South avenue continuation (`shared_subway_concrete`) with
        crisp double-yellow centerlines & raised granite curbs!
      - Gleaming mitered antique-brass inner bezel lip framing the apron (`+12mm` proud!)
      - Thick 0.50m-wide beveled mitered veined Black-Marble perimeter plinth
        (`shared_black_marble` PBR + AO, `scale=2.4`, top `+0.008`, down to `-0.312`)
      - Continuous stepped antique-brass lower plinth molding foot (`z = -0.380 .. -0.308`)
      - 4 Heavy L-shaped mitered antique-brass corner armor plates hugging the beveled
        marble corners (`+16mm` proud, ZERO Z-fighting!) with raised antique-brass dome rivets!
    """
    objs = []
    hw = W * 0.5  # 5.0
    hh = H * 0.5  # 4.0

    ax0, ax1 = APRON_W_X, APRON_E_X
    ay0, ay1 = APRON_S_Y, APRON_N_Y
    acx = (ax0 + ax1) * 0.5
    acy = (ay0 + ay1) * 0.5
    aw = ax1 - ax0  # 11.04
    ah = ay1 - ay0  # 10.00

    bm_sw_a = bmesh.new()
    bm_sw_b = bmesh.new()
    bm_curb = bmesh.new()
    bm_asph = bmesh.new()
    bm_yline = bmesh.new()
    bm_mortar = bmesh.new()
    bm_marble = bmesh.new()
    bm_core = bmesh.new()
    bm_brass = bmesh.new()
    bm_rivet = bmesh.new()

    # A. Recessed Mortar Underlay Split Cleanly Around the Subway Stairwell Pit!
    bm_append_box(bm_mortar, (acx, (ay0 + SUB_PIT_Y0) * 0.5, -0.044), (aw - 0.02, SUB_PIT_Y0 - ay0 - 0.02, 0.036))
    bm_append_box(bm_mortar, (acx, (SUB_PIT_Y1 + ay1) * 0.5, -0.044), (aw - 0.02, ay1 - SUB_PIT_Y1 - 0.02, 0.036))
    bm_append_box(
        bm_mortar,
        ((ax0 + SUB_PIT_X0) * 0.5, (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5, -0.044),
        (SUB_PIT_X0 - ax0 - 0.02, SUB_PIT_Y1 - SUB_PIT_Y0 + 0.02, 0.036),
    )
    bm_append_box(
        bm_mortar,
        ((SUB_PIT_X1 + ax1) * 0.5, (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5, -0.044),
        (ax1 - SUB_PIT_X1 - 0.02, SUB_PIT_Y1 - SUB_PIT_Y0 + 0.02, 0.036),
    )

    paver_h = 0.036
    paver_zc = -0.008 - paver_h * 0.5  # top = -0.008 flush with walkable street!

    def add_paver_strip(x_start, x_end, y_start, y_end, nx, ny):
        dx = (x_end - x_start) / nx
        dy = (y_end - y_start) / ny
        for ix in range(nx):
            for iy in range(ny):
                px = x_start + (ix + 0.5) * dx
                py = y_start + (iy + 0.5) * dy
                dst = bm_sw_a if ((ix + iy) % 2 == 0) else bm_sw_b
                bm_append_box(dst, (px, py, paver_zc), (dx - 0.014, dy - 0.014, paver_h))

    # Clean large-format NYC concrete sidewalk paver slabs matching the concept art!
    add_paver_strip(ax0 + 0.01, -hw - 0.01, ay0 + 0.01, ay1 - 0.01, 1, 12)
    add_paver_strip( hw + 0.01, ax1 - 0.01, ay0 + 0.01, ay1 - 0.01, 1, 12)
    # South apron SW & SE sidewalks + South asphalt avenue continuation
    add_paver_strip(-hw - 0.005, -2.04, ay0 + 0.01, -hh - 0.01, 4, 1)
    add_paver_strip( 2.04,  hw + 0.005, ay0 + 0.01, -hh - 0.01, 4, 1)
    s_road_cy = (ay0 + 0.01 - hh - 0.01) * 0.5
    s_road_d = (-hh - 0.01) - (ay0 + 0.01)
    bm_append_box(bm_asph, (0.0, s_road_cy, paver_zc), (4.00, s_road_d, paver_h))
    # Raised granite avenue curbs flanking South road continuation
    for cx_curb in (-2.01, +2.01):
        bm_append_box(bm_curb, (cx_curb, s_road_cy, -0.016), (0.055, s_road_d, 0.040))
    # Double-yellow centerlines aligned pixel-for-pixel with board texture (bx = ±0.08, 12mm proud!)
    for ylx in (-0.08, +0.08):
        bm_append_box(bm_yline, (ylx, s_road_cy, -0.002), (0.068, s_road_d - 0.02, 0.012))

    # North outer sidewalk plaza framing the subway stairwell pit cleanly
    add_paver_strip(-hw - 0.005, SUB_PIT_X0 - 0.01, hh + 0.01, ay1 - 0.01, 2, 2)
    add_paver_strip(SUB_PIT_X1 + 0.01, hw + 0.005, hh + 0.01, ay1 - 0.01, 10, 2)
    add_paver_strip(SUB_PIT_X0 - 0.01, SUB_PIT_X1 + 0.01, hh + 0.01, SUB_PIT_Y0 - 0.01, 2, 1)
    add_paver_strip(SUB_PIT_X0 - 0.01, SUB_PIT_X1 + 0.01, SUB_PIT_Y1 + 0.01, ay1 - 0.01, 2, 1)
    # Granite North sidewalk curb separating North avenue from the Art-Deco sidewalk plaza
    bm_append_box(bm_curb, (0.0, hh + 0.036, -0.014), (4.06, 0.056, 0.044))

    # B. Solid Structural Under-Plinth Core (strictly below subway pit bottom z = -0.26!)
    bm_append_box(bm_core, (acx, acy, -0.320), (aw + 1.06, ah + 1.06, 0.116))

    # C. Gleaming Mitered Antique-Brass Inner Bezel Lip Framing the Apron (top at z = +0.020, 12mm proud of marble!)
    bezel_prof = [
        (0.000, -0.058),
        (0.068, -0.058),
        (0.068, +0.020),
        (0.010, +0.020),
        (0.000, +0.008),
    ]
    bm_append_mitered_frame(bm_brass, ax0, ax1, ay0, ay1, bezel_prof)

    # D. Thick 0.50m-Wide Beveled Mitered Veined Black-Marble Perimeter Plinth (top z = +0.008 -> -0.312!)
    marble_prof = [
        (0.068, -0.312),
        (0.568, -0.312),
        (0.568, -0.222),
        (0.178, +0.008),
        (0.068, +0.008),
    ]
    bm_append_mitered_frame(bm_marble, ax0, ax1, ay0, ay1, marble_prof)

    # E. Continuous Stepped Antique-Brass Lower Plinth Molding Foot (z = -0.380 .. -0.308)
    foot_prof = [
        (0.068, SLAB_BOT_Z),
        (0.652, SLAB_BOT_Z),
        (0.652, -0.328),
        (0.626, -0.308),
        (0.566, -0.308),
    ]
    bm_append_mitered_frame(bm_brass, ax0, ax1, ay0, ay1, foot_prof)

    # F. 4 Heavy Stepped L-Shaped Mitered Antique-Brass Corner Armor Plates with Dome Rivets!
    # Bold sculpted armor plates stepping +22mm proud of the beveled black marble -> ZERO Z-fighting!
    clasp_prof = [
        (0.062, -0.010),
        (0.062, +0.028),
        (0.194, +0.028),
        (0.594, -0.198),
        (0.594, -0.308),
        (0.678, -0.308),
        (0.678, SLAB_BOT_Z),
        (0.556, SLAB_BOT_Z),
        (0.556, -0.308),
        (0.556, -0.228),
        (0.174, -0.010),
    ]
    arm_len = 1.12
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_mitered_corner_clasp(bm_brass, ax0, ax1, ay0, ay1, sx, sy, arm_len, clasp_prof)

            cx_in = ax1 if sx > 0 else ax0
            cy_in = ay1 if sy > 0 else ay0
            # Crisp raised antique-brass dome rivets on top plateau & mid-bevel of both L-arms!
            rivet_pts = [
                (cx_in + sx * 0.130, cy_in + sy * 0.130, 0.038),
                (cx_in - sx * 0.560, cy_in + sy * 0.130, 0.038),
                (cx_in + sx * 0.130, cy_in - sy * 0.560, 0.038),
                (cx_in - sx * 0.860, cy_in + sy * 0.350, -0.056),
                (cx_in + sx * 0.350, cy_in - sy * 0.860, -0.056),
            ]
            for rx_p, ry_p, rz_p in rivet_pts:
                bm_append_cyl(bm_rivet, (rx_p, ry_p, rz_p), 0.044, 0.032, 0.024, segs=8)

    objs.append(bm_to_obj(
        bm_sw_a, "Frame_SidewalkApronA", mats["limestone"],
        box_uv_scale=1.90, ao_ground_z=-0.04, ao_range=0.06, ao_dark=0.14, ao_tint=(0.91, 0.88, 0.84),
    ))
    objs.append(bm_to_obj(
        bm_sw_b, "Frame_SidewalkApronB", mats["limestone"],
        box_uv_scale=1.90, ao_ground_z=-0.04, ao_range=0.06, ao_dark=0.14, ao_tint=(0.85, 0.82, 0.78),
    ))
    objs.append(bm_to_obj(
        bm_curb, "Frame_GraniteCurbs", mats["limestone"],
        box_uv_scale=1.40, ao_ground_z=-0.04, ao_range=0.06, ao_dark=0.18, ao_tint=(0.76, 0.74, 0.70),
    ))
    objs.append(bm_to_obj(
        bm_asph, "Frame_SouthRoadAsphalt", mats["concrete_pbr"],
        box_uv_scale=1.35, ao_ground_z=-0.04, ao_range=0.05, ao_dark=0.12, ao_tint=(0.62, 0.66, 0.74),
    ))
    objs.append(bm_to_obj(
        bm_yline, "Frame_SouthRoadLines", mats["vcol_satin"],
        vcol_hex="#e5b528", ao_ground_z=-0.02, ao_range=0.04, ao_dark=0.08,
    ))
    objs.append(bm_to_obj(
        bm_mortar, "Frame_ApronMortar", mats["vcol_matte"],
        vcol_hex="#232529", ao_ground_z=-0.08,
    ))
    objs.append(bm_to_obj(
        bm_marble, "Frame_BlackMarblePlinth", mats["black_marble"],
        box_uv_scale=2.05, ao_ground_z=SLAB_BOT_Z, ao_range=0.22, ao_dark=0.22, ao_top_lift=0.07, ao_tint=(0.86, 0.86, 0.88),
    ))
    objs.append(bm_to_obj(
        bm_core, "Frame_PlinthCore", mats["vcol_matte"],
        vcol_hex="#14171c", ao_ground_z=SLAB_BOT_Z,
    ))
    objs.append(bm_to_obj(
        bm_brass, "Frame_BrassTrimAndClasps", mats["vcol_brass"],
        vcol_hex="#e2ba56", ao_ground_z=SLAB_BOT_Z, ao_range=0.18, ao_dark=0.14, ao_top_lift=0.14,
    ))
    objs.append(bm_to_obj(
        bm_rivet, "Frame_BrassRivets", mats["vcol_brass"],
        vcol_hex="#b68c36", ao_ground_z=SLAB_BOT_Z, ao_range=0.14, ao_dark=0.14, ao_top_lift=0.14,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. Textured Weathered NYC Brownstone Elevated Buildings ((1,3..4) & (8,3..4))
# ---------------------------------------------------------------------------

def build_brownstone_rooftops_and_stairs(mats):
    """
    Twin Midtown NYC weathered red-brick brownstone storefronts rising to elev=1 (z=0.442):
      - Lower walls: `Floor_ManhattanGrid` Slot 1 skinned in `shared_brick_brownstone` + AO
      - Rooftop brick parapets & elevated party-wall ridge: `shared_brick_brownstone` + AO
      - Carved weathered limestone cornices, dentil friezes, sills, watertables & parapet
        coping: `shared_limestone_artdeco` PBR + AO
      - Street-level dark mahogany doors (`shared_mahogany_wood`) & forest-green trimmed
        recessed display shopfronts with multi-pane dark glass (all offsets >= 14mm!)
      - Exterior black cast-iron NYC fire-escape staircases with baluster pickets, anti-slip
        galvanized treads & upper rooftop fire-escape landing rails linking down to (1,5) & (8,2)
      - Compact metallic rooftop HVAC AC units (`shared_gunmetal_armor`) & roof hatches tucked
        strictly on outer non-playable edges (`r >= 0.44m` clear from both rooftop centers!).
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

    def add_iron_fire_escape_rails(cx, cy, direction, width, run=0.34, steps=5):
        """Add galvanized steel stair treads + black wrought-iron fire-escape handrails & balusters."""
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
            bm_append_box(bm_steel, to_w(u_f, 0.0, zs + 0.006), (width - 0.02, step_d * 0.84, 0.012))

        hw = width * 0.5 + 0.032
        for side_s in (-1.0, 1.0):
            v = side_s * hw
            p_b_foot = to_w(-run * 0.5 + 0.01, v, z_gnd)
            p_b_top = to_w(-run * 0.5 + 0.01, v, z_gnd + 0.24)
            p_t_top = to_w( run * 0.5 + 0.01, v, z_roof + 0.21)
            p_t_foot = to_w( run * 0.5 + 0.01, v, z_roof - 0.01)
            bm_append_tube_path(bm_iron, [p_b_foot, p_b_top, p_t_top, p_t_foot], 0.014, segs=6)
            # Mid horizontal rail
            bm_append_tube_path(
                bm_iron,
                [p_b_top - Vector((0, 0, 0.105)), p_t_top - Vector((0, 0, 0.105))],
                0.009, segs=5,
            )
            # Crisp fire-escape vertical baluster pickets along stair run
            for bi in range(1, 4):
                t = bi / 4.0
                p_bot = p_b_foot.lerp(p_t_foot, t)
                p_top = p_b_top.lerp(p_t_top, t)
                bm_append_tube_path(bm_iron, [p_bot, p_top], 0.008, segs=5)

    brownstone_defs = [
        # (tag, cx, street_sign, stair_y, stair_dir, ac_side_sign, hatch_y_sign)
        ("West", -3.5, +1.0, -1.17, '+Y', -1.0, +1.0),
        ("East", +3.5, -1.0, +1.17, '-Y', +1.0, -1.0),
    ]

    for tag, cx, s_sign, st_y, st_dir, out_s, h_ys in brownstone_defs:
        # 1. Carved Weathered Limestone Watertable Base & Upper Dentil Cornice (z <= 0.428)
        bm_append_box(bm_lime, (cx, 0.0, z_gnd + 0.030), (1.036, 2.036, 0.060))
        bm_append_box(bm_lime, (cx, 0.0, 0.382), (1.048, 2.048, 0.034))
        bm_append_box(bm_cap,  (cx, 0.0, 0.412), (1.076, 2.076, 0.030), bevel=0.004)
        for dy_d in (-0.84, -0.60, -0.36, -0.12, 0.12, 0.36, 0.60, 0.84):
            bm_append_box(bm_cap, (cx + s_sign * 0.516, dy_d, 0.354), (0.028, 0.068, 0.028))
            bm_append_box(bm_cap, (cx - s_sign * 0.516, dy_d, 0.354), (0.028, 0.068, 0.028))
        for dx_d in (-0.34, -0.12, 0.12, 0.34):
            bm_append_box(bm_cap, (cx + dx_d, +1.016, 0.354), (0.068, 0.028, 0.028))
            bm_append_box(bm_cap, (cx + dx_d, -1.016, 0.354), (0.068, 0.028, 0.028))

        # 2. Classic Street-Facing NYC Storefront (Dark Mahogany Door + Forest-Green Pilasters & Recessed Glass)
        fx_wall = cx + s_sign * 0.500
        bm_append_box(bm_green, (fx_wall + s_sign * 0.024, 0.0, 0.312), (0.048, 1.88, 0.052))
        for py in (-0.90, -0.30, +0.30, +0.90):
            bm_append_box(bm_green, (fx_wall + s_sign * 0.022, py, 0.165), (0.044, 0.076, 0.33))
        for wy in (-0.60, +0.60):
            # Limestone bulkhead kickplate below window
            bm_append_box(bm_lime,  (fx_wall + s_sign * 0.020, wy, 0.058), (0.040, 0.52, 0.095))
            # Dark reflective display window glass (offset >= 14mm from wall & mullions -> ZERO Z-fighting!)
            bm_append_box(bm_glass, (fx_wall + s_sign * 0.014, wy, 0.195), (0.028, 0.48, 0.185))
            # Subtle warm wood interior valance + classic storefront mullion crossbars (+16mm proud of glass!)
            bm_append_box(bm_warm,  (fx_wall + s_sign * 0.028, wy, 0.256), (0.014, 0.42, 0.036))
            bm_append_box(bm_green, (fx_wall + s_sign * 0.036, wy, 0.228), (0.016, 0.48, 0.018))
            bm_append_box(bm_green, (fx_wall + s_sign * 0.036, wy, 0.195), (0.016, 0.020, 0.185))
            # Classic projecting sloped storefront valance hood
            bm_append_box(
                bm_green,
                (fx_wall + s_sign * 0.046, wy, 0.292),
                (0.052, 0.50, 0.026),
                rot_deg(roll=s_sign * -18.0),
            )
        # Central recessed dark mahogany wood storefront entry doorway + transom glass + stone threshold
        bm_append_box(bm_wood,  (fx_wall + s_sign * 0.016, 0.0, 0.138), (0.032, 0.38, 0.274))
        bm_append_box(bm_glass, (fx_wall + s_sign * 0.034, 0.0, 0.205), (0.014, 0.22, 0.098))
        bm_append_box(bm_lime,  (fx_wall + s_sign * 0.024, 0.0, 0.008), (0.048, 0.44, 0.028))

        # Back & closed-end brick tenement windows with limestone lintels & sills
        bx_wall = cx - s_sign * 0.500
        for wy in (-0.52, +0.52):
            bm_append_box(bm_lime,  (bx_wall - s_sign * 0.018, wy, 0.112), (0.036, 0.36, 0.028))
            bm_append_box(bm_lime,  (bx_wall - s_sign * 0.018, wy, 0.288), (0.036, 0.36, 0.030))
            bm_append_box(bm_glass, (bx_wall - s_sign * 0.014, wy, 0.200), (0.028, 0.30, 0.145))
        closed_y = +1.000 if st_dir == '+Y' else -1.000
        cs = 1.0 if closed_y > 0 else -1.0
        for wx_o in (-0.24, +0.24):
            bm_append_box(bm_lime,  (cx + wx_o, closed_y + cs * 0.018, 0.112), (0.28, 0.036, 0.028))
            bm_append_box(bm_lime,  (cx + wx_o, closed_y + cs * 0.018, 0.288), (0.28, 0.036, 0.030))
            bm_append_box(bm_glass, (cx + wx_o, closed_y + cs * 0.014, 0.200), (0.22, 0.028, 0.145))

        # 3. Weathered Brick & Carved Limestone Rooftop Parapet Coping (inner face >= 0.445m from centers!)
        par_t = 0.056
        par_h = 0.096
        par_zc = z_roof + par_h * 0.5
        cap_zc = z_roof + par_h + 0.014
        for sx_p in (-1.0, 1.0):
            # Subtle taller party-wall brick parapet on outer edge just like concept art!
            ph_side = 0.132 if (sx_p == out_s) else par_h
            bm_append_box(bm_brick, (cx + sx_p * 0.472, 0.0, z_roof + ph_side * 0.5), (par_t, 2.00, ph_side))
            bm_append_box(bm_cap,   (cx + sx_p * 0.472, 0.0, z_roof + ph_side + 0.014), (par_t + 0.030, 2.02, 0.028), bevel=0.004)
        bm_append_box(bm_brick, (cx, cs * 0.972, par_zc), (1.00, par_t, par_h))
        bm_append_box(bm_cap,   (cx, cs * 0.972, cap_zc), (1.02, par_t + 0.030, 0.028), bevel=0.004)
        open_s = -cs
        for sx_p in (-1.0, 1.0):
            bm_append_box(bm_brick, (cx + sx_p * 0.43, open_s * 0.972, par_zc), (0.14, par_t, par_h))
            bm_append_box(bm_cap,   (cx + sx_p * 0.43, open_s * 0.972, cap_zc), (0.16, par_t + 0.030, 0.028), bevel=0.004)

        # Signature Black Wrought-Iron Rooftop Fire-Escape Guardrail along Outer/Stair Corner (r >= 0.46m!)
        rail_x = cx + s_sign * 0.468
        y_r0 = open_s * 0.96
        y_r1 = open_s * 0.38
        bm_append_tube_path(
            bm_iron,
            [(rail_x, y_r0, z_roof + 0.08), (rail_x, y_r0, z_roof + 0.24),
             (rail_x, y_r1, z_roof + 0.24), (rail_x, y_r1, z_roof + 0.08)],
            0.012, segs=6,
        )
        bm_append_tube_path(bm_iron, [(rail_x, y_r0, z_roof + 0.165), (rail_x, y_r1, z_roof + 0.165)], 0.008, segs=5)
        for bi in range(1, 4):
            by_p = y_r0 + (y_r1 - y_r0) * (bi / 4.0)
            bm_append_tube_path(bm_iron, [(rail_x, by_p, z_roof + 0.09), (rail_x, by_p, z_roof + 0.24)], 0.007, segs=5)

        # 4. Compact Metallic Rooftop HVAC AC Unit & Vent Hatch (strictly r >= 0.44m from BOTH tile centers!)
        ac_x = cx + out_s * 0.390
        bm_append_box(bm_steel, (ac_x, 0.0, z_roof + 0.082), (0.150, 0.240, 0.164), bevel=0.006)
        bm_append_cyl(bm_iron,  (ac_x, 0.0, z_roof + 0.172), 0.062, 0.062, 0.016, segs=10)
        bm_append_cyl(bm_steel, (ac_x, 0.0, z_roof + 0.182), 0.020, 0.016, 0.012, segs=8)
        bm_append_box(bm_iron,  (ac_x - out_s * 0.084, 0.0, z_roof + 0.082), (0.016, 0.168, 0.100))
        # Compact roof vent box & exhaust stack tucked at far roof corner
        hx_p = cx + out_s * 0.400
        hy_p = h_ys * 0.900
        bm_append_box(bm_steel, (hx_p, hy_p, z_roof + 0.038), (0.126, 0.126, 0.076), bevel=0.005)
        bm_append_cyl(bm_iron,  (cx - out_s * 0.410, h_ys * 0.910, z_roof + 0.060), 0.024, 0.020, 0.120, segs=8)

        # 5. Exterior Black Cast-Iron Fire-Escape Staircase linking Rooftop down to (1,5) & (8,2)
        st_objs = build_sculpted_staircase(
            f"Brownstones_{tag}_IronStairs",
            cx, st_y, z_gnd, z_roof, st_dir,
            width=0.68, mat=mats["vcol_iron"], steps=5, run=0.34,
            side_curbs=True, curb_mat=mats["vcol_iron"],
        )
        for so in st_objs:
            bake_miniature_ao_vcol(so, "#21262e", ground_z=z_gnd, ao_range=0.35, ao_dark=0.32, top_lift=0.09)
        objs.extend(st_objs)
        add_iron_fire_escape_rails(cx, st_y, st_dir, width=0.68, run=0.34, steps=5)

    objs.append(bm_to_obj(
        bm_lime, "Brownstones_LimestoneTrim", mats["limestone"],
        box_uv_scale=1.35, ao_ground_z=0.0, ao_range=0.30, ao_dark=0.24, ao_tint=(1.00, 0.98, 0.93),
    ))
    objs.append(bm_to_obj(
        bm_cap, "Brownstones_LimestoneCap", mats["limestone"],
        box_uv_scale=1.35, ao_ground_z=0.0, ao_range=0.26, ao_dark=0.18, ao_top_lift=0.10, ao_tint=(1.00, 0.99, 0.95),
    ))
    objs.append(bm_to_obj(
        bm_brick, "Brownstones_ParapetBrick", mats["wall"],
        box_uv_scale=1.50, ao_ground_z=z_roof, ao_range=0.12, ao_dark=0.18, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_iron, "Brownstones_CastIron", mats["vcol_iron"],
        vcol_hex="#20252d", ao_ground_z=z_gnd, ao_range=0.34, ao_dark=0.26, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_steel, "Brownstones_RooftopAC", mats["steel_pbr"],
        box_uv_scale=0.85, ao_ground_z=z_roof, ao_range=0.14, ao_dark=0.22, ao_tint=(1.0, 1.0, 1.0),
    ))
    objs.append(bm_to_obj(
        bm_glass, "Brownstones_StoreGlass", mats["vcol_glass"],
        vcol_hex="#223244", ao_ground_z=z_gnd, ao_range=0.24, ao_dark=0.20, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_wood, "Brownstones_WoodDoors", mats["wood_pbr"],
        box_uv_scale=0.95, ao_ground_z=z_gnd, ao_range=0.24, ao_dark=0.26,
    ))
    objs.append(bm_to_obj(
        bm_green, "Brownstones_StoreTrim", mats["vcol_satin"],
        vcol_hex="#226243", ao_ground_z=z_gnd, ao_range=0.28, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_warm, "Brownstones_WarmInterior", mats["vcol_matte"],
        vcol_hex="#685234", ao_ground_z=z_gnd, ao_range=0.20, ao_dark=0.16,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 4. North Outer Rim: Art-Deco Limestone Corner Building + NYC Subway + Signal
# ---------------------------------------------------------------------------

def build_north_backdrop_and_subway(mats):
    """
    Signature North Outer Rim strictly outside playable board (`by >= +4.08`):
      A. L-Shaped Art-Deco Limestone Corner Building (`shared_limestone_artdeco` + AO):
         - Bold fluted corner pier at (0.0, 4.28), rising 1.56m tall
         - Twin deep architectural limestone wings swept at ±24 deg (`wing_len=2.06m`)
           with 4 bold projecting fluted vertical pilasters per wing, 3 deeply recessed
           2-story multi-pane window bays (ground-floor dark bronze storefronts + carved
           fluted spandrels + paired 2nd-story windows, all offsets >= 14mm), crenellated
           stepped Art-Deco crown cornice & clean architectural cutaway rear!
      B. Iconic Forest-Green Wrought-Iron NYC Subway Staircase Entrance:
         - Real descending weathered concrete steps (`shared_subway_concrete` + AO)
           dropping deep into dark recessed shadow pit
         - Dark forest-green iron railings, balusters, "SUBWAY" fascia & signature
           Overhead Wrought-Iron Entrance Archway spanning between the twin posts!
         - Twin fluted dark-green lamp posts crowned with saturated emerald-green
           glowing globes (`#22c55e`, `emission=1.50`)!
      C. Silver NYC Traffic Signal Pole with Curved Overhanging Mast Arm, Twin
         Street Signs & Glowing Yellow Stoplight + Blue Mailboxes, Parking Meter,
         Red/Yellow News Boxes & Weathered Concrete Curb Barrier!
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
    bm_bar = bmesh.new()
    bm_pole = bmesh.new()
    bm_ivory = bmesh.new()
    bm_blue = bmesh.new()
    bm_red = bmesh.new()
    bm_yel = bmesh.new()
    bm_warm = bmesh.new()
    bm_lens_dim = bmesh.new()
    bm_glow_y = bmesh.new()
    bm_glow_g = bmesh.new()

    # =========================================================================
    # A. L-Shaped Art-Deco Cream-Limestone Corner Building!
    # =========================================================================
    apex = Vector((0.0, 4.24, z0))
    wing_len = 2.02
    wing_ang = 30.0   # Bold 120-deg L-corner silhouette strictly inside by in [4.10..5.38]
    b_h = 1.56

    # Central Grand Fluted Art-Deco Corner Pier at Apex (0.0, 4.24)
    bm_append_box(bm_lime,  (0.0, 4.31, z0 + b_h * 0.5), (0.36, 0.32, b_h), bevel=0.008)
    bm_append_box(bm_cap,   (0.0, 4.24, z0 + (b_h + 0.10) * 0.5), (0.28, 0.24, b_h + 0.10), bevel=0.008)
    # Twin deep vertical Art-Deco corner flutes (+16mm clear step!)
    for fx_fl in (-0.055, +0.055):
        bm_append_box(bm_shade, (fx_fl, 4.118, z0 + b_h * 0.5), (0.032, 0.022, b_h - 0.18))
    bm_append_box(bm_cap,   (0.0, 4.26, z0 + b_h + 0.110), (0.38, 0.34, 0.060), bevel=0.008)
    bm_append_box(bm_shade, (0.0, 4.28, z0 + 0.060), (0.42, 0.38, 0.120))

    # Build BOTH Left (West) and Right (East) Architectural Art-Deco Wings
    for w_sign in (-1.0, 1.0):
        yaw_w = w_sign * wing_ang
        rm = rot_deg(yaw=yaw_w)

        def wxf(u, v, z):
            return apex + rm @ Vector((w_sign * u, v, z))

        # 1. Thick structural ashlar stone backing wall (v = +0.12 .. +0.28)
        bm_append_box(bm_lime,  wxf(wing_len * 0.5, +0.20, b_h * 0.5), (wing_len, 0.16, b_h), rm)
        # Base granite/limestone watertable plinth course
        bm_append_box(bm_shade, wxf(wing_len * 0.5, +0.09, 0.060), (wing_len + 0.08, 0.34, 0.12), rm)
        # Continuous carved stone horizontal spandrel & stepped Art-Deco upper cornice
        bm_append_box(bm_lime,  wxf(wing_len * 0.5, +0.07, 0.78), (wing_len, 0.20, 0.17), rm)
        bm_append_box(bm_cap,   wxf(wing_len * 0.5, +0.08, b_h - 0.050), (wing_len + 0.08, 0.34, 0.10), rm, bevel=0.006)
        # Stepped finished cutaway end pier at outer wing tip
        bm_append_box(bm_lime,  wxf(wing_len, +0.16, b_h * 0.5), (0.22, 0.30, b_h), rm, bevel=0.006)
        bm_append_box(bm_cap,   wxf(wing_len, +0.16, b_h + 0.032), (0.26, 0.34, 0.060), rm, bevel=0.006)

        # 2. 4 Bold Fluted Art-Deco Vertical Limestone Pilasters dividing 3 deep storefront bays!
        pil_us = (0.14, 0.77, 1.40, 2.04)
        for pu in pil_us:
            bm_append_box(bm_cap,   wxf(pu, +0.02, b_h * 0.5), (0.17, 0.20, b_h), rm, bevel=0.006)
            bm_append_box(bm_shade, wxf(pu, -0.088, b_h * 0.5), (0.044, 0.022, b_h - 0.20), rm)
            # Crenellated Art-Deco stepped pilaster finial rising cleanly above cornice!
            bm_append_box(bm_cap,   wxf(pu, +0.02, b_h + 0.055), (0.19, 0.22, 0.082), rm, bevel=0.006)

        # 3. 3 Deeply Recessed 2-Story Architectural Bays per Wing (all glass/mullions offset >= 14mm!)
        bay_us = (0.455, 1.085, 1.720)
        for bi, bu in enumerate(bay_us):
            bw = 0.46
            # Ground-floor dark-tinted tall storefront glass (recessed cleanly at v = +0.095)
            bm_append_box(bm_glass, wxf(bu, +0.095, 0.40), (bw, 0.030, 0.58), rm)
            # Subtle warm interior depth strip & antique-bronze mullions (v = +0.064 -> 16mm clear!)
            bm_append_box(bm_warm,  wxf(bu, +0.072, 0.59), (bw - 0.06, 0.014, 0.065), rm)
            bm_append_box(bm_brass, wxf(bu, +0.060, 0.53), (bw, 0.024, 0.026), rm)
            bm_append_box(bm_brass, wxf(bu, +0.060, 0.37), (0.024, 0.024, 0.52), rm)
            if bi == 2 and w_sign < 0:
                # Grand recessed double storefront doorway facing the subway & crosswalk!
                bm_append_box(bm_brass, wxf(bu, +0.060, 0.14), (bw - 0.04, 0.024, 0.065), rm)
            else:
                bm_append_box(bm_shade, wxf(bu, +0.052, 0.15), (bw, 0.070, 0.12), rm)

            # Carved Art-Deco fluted stone spandrel ribs between 1st & 2nd stories
            for rx_sp in (-0.13, 0.0, +0.13):
                bm_append_box(bm_cap, wxf(bu + rx_sp, -0.044, 0.78), (0.034, 0.026, 0.125), rm)

            # 2nd-story projecting stone sill + deeply recessed paired dark multi-pane windows
            bm_append_box(bm_cap,   wxf(bu, +0.005, 0.895), (bw + 0.03, 0.12, 0.036), rm)
            bm_append_box(bm_glass, wxf(bu, +0.095, 1.14), (bw - 0.04, 0.030, 0.44), rm)
            bm_append_box(bm_lime,  wxf(bu, +0.052, 1.14), (0.052, 0.058, 0.44), rm)
            bm_append_box(bm_brass, wxf(bu, +0.066, 1.14), (bw - 0.04, 0.022, 0.022), rm)
            bm_append_box(bm_brass, wxf(bu, +0.066, 1.25), (bw - 0.04, 0.020, 0.018), rm)

    # Clean Finished Architectural Cutaway Interior (flush inside 30-deg corner wings!)
    cut_pts = [
        ( 0.00, 4.46),
        ( 1.66, 5.28),
        (-1.66, 5.28),
    ]
    bm_append_prism(bm_shade, cut_pts, z0, z0 + 0.052)
    bm_append_prism(bm_lime,  [(0.0, 4.52), (1.44, 5.22), (-1.44, 5.22)], z0 + 0.72, z0 + 0.78)
    bm_append_box(bm_lime, (0.0, 4.96, z0 + 0.39), (0.16, 0.16, 0.74))
    bm_append_box(bm_lime, (0.0, 4.96, z0 + 1.10), (0.14, 0.14, 0.68))

    # =========================================================================
    # B. Iconic Forest-Green Wrought-Iron NYC Subway Entrance + Overhead Archway!
    # =========================================================================
    sub_cx = (SUB_PIT_X0 + SUB_PIT_X1) * 0.5   # -3.32
    sub_cy = (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5   #  4.57
    pit_w = SUB_PIT_X1 - SUB_PIT_X0            #  1.40
    pit_d = SUB_PIT_Y1 - SUB_PIT_Y0            #  0.70

    # Deep Concrete Stairwell Liner Walls & Dark Subterranean Shadow Pit (z = -0.255 .. z0)
    bm_append_box(bm_cut,  (sub_cx, sub_cy, -0.252), (pit_w, pit_d, 0.036))
    bm_append_box(bm_conc, (sub_cx, SUB_PIT_Y1 + 0.032, -0.125), (pit_w + 0.14, 0.064, 0.27))
    bm_append_box(bm_conc, (sub_cx, SUB_PIT_Y0 - 0.032, -0.125), (pit_w + 0.14, 0.064, 0.27))
    bm_append_box(bm_conc, (SUB_PIT_X0 - 0.032, sub_cy, -0.125), (0.064, pit_d + 0.06, 0.27))
    bm_append_box(bm_conc, (SUB_PIT_X1 + 0.032, sub_cy, -0.125), (0.064, pit_d + 0.06, 0.27))

    # Real Descending Weathered Concrete Subway Steps (East -> West down into shadow pit)
    n_sub_steps = 6
    step_dx = (pit_w - 0.24) / n_sub_steps
    for i in range(n_sub_steps):
        sx_s = (SUB_PIT_X1 - 0.12) - (i + 0.5) * step_dx
        zs_top = z0 - 0.024 - i * 0.038
        zs_h = zs_top - (-0.236)
        bm_append_box(bm_conc, (sx_s, sub_cy, -0.236 + zs_h * 0.5), (step_dx + 0.01, pit_d - 0.04, zs_h))
        bm_append_box(bm_iron, (sx_s + step_dx * 0.44, sub_cy, zs_top + 0.006), (0.018, pit_d - 0.06, 0.010))

    x_w = SUB_PIT_X0 - 0.036
    x_e = SUB_PIT_X1 + 0.036
    y_s = SUB_PIT_Y0 - 0.036
    y_n = SUB_PIT_Y1 + 0.036
    curb_h = 0.058
    bm_append_box(bm_green, (sub_cx, y_n, z0 + curb_h * 0.5), (pit_w + 0.15, 0.076, curb_h))
    bm_append_box(bm_green, (sub_cx, y_s, z0 + curb_h * 0.5), (pit_w + 0.15, 0.076, curb_h))
    bm_append_box(bm_green, (x_w, sub_cy, z0 + curb_h * 0.5), (0.076, pit_d + 0.15, curb_h))

    # Crisp 3-Sided Forest-Green Wrought-Iron Subway Railings + Vertical Balusters
    rail_z_top = z0 + 0.37
    rail_z_mid = z0 + 0.285
    rail_z_bot = z0 + 0.095
    for ry_r in (y_s, y_n):
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_top), (pit_w + 0.11, 0.036, 0.030))
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_mid), (pit_w + 0.09, 0.024, 0.018))
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_bot), (pit_w + 0.09, 0.024, 0.018))
        for bi in range(10):
            bx_bal = x_w + 0.07 + bi * ((x_e - x_w - 0.14) / 9.0)
            bm_append_box(bm_green, (bx_bal, ry_r, (rail_z_bot + rail_z_top) * 0.5), (0.018, 0.018, rail_z_top - rail_z_bot))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_top), (0.036, pit_d + 0.11, 0.030))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_mid), (0.024, pit_d + 0.09, 0.018))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_bot), (0.024, pit_d + 0.09, 0.018))
    for by_bal in (4.30, 4.46, 4.62, 4.78):
        bm_append_box(bm_green, (x_w, by_bal, (rail_z_bot + rail_z_top) * 0.5), (0.018, 0.018, rail_z_top - rail_z_bot))
    # Back corner newel posts
    for ly_c in (y_s, y_n):
        bm_append_box(bm_green, (x_w, ly_c, z0 + 0.215), (0.054, 0.054, 0.41))
        bm_append_sphere(bm_green, (x_w, ly_c, z0 + 0.435), 0.030, u_segs=8, v_segs=5)

    # South-facing green enamel "SUBWAY" side sign fascia + proud white lettering bar (>= 14mm step!)
    bm_append_box(bm_green, (sub_cx, y_s - 0.026, z0 + 0.328), (0.78, 0.022, 0.074))
    bm_append_box(bm_ivory, (sub_cx, y_s - 0.044, z0 + 0.328), (0.58, 0.014, 0.028))

    # Twin Iconic NYC Fluted Dark-Green Subway Lamp Posts + Glowing Emerald-Green Globes!
    for ly_g in (y_s, y_n):
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.12), 0.058, 0.044, 0.24, segs=8)
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.42), 0.032, 0.026, 0.38, segs=8)
        bm_append_cyl(bm_iron,  (x_e, ly_g, z0 + 0.62), 0.046, 0.036, 0.026, segs=8)
        bm_append_sphere(bm_glow_g, (x_e, ly_g, z0 + 0.695), 0.074, u_segs=10, v_segs=7)
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.778), 0.028, 0.008, 0.036, segs=8)

    # Signature Overhead Forest-Green Wrought-Iron Subway Entrance Archway Portal!
    arch_pts = []
    for ai in range(7):
        t = ai / 6.0
        ay_a = y_s + (y_n - y_s) * t
        az_a = z0 + 0.52 + math.sin(math.pi * t) * 0.12
        arch_pts.append((x_e, ay_a, az_a))
    bm_append_tube_path(bm_green, arch_pts, 0.022, segs=6)
    bm_append_box(bm_green, (x_e, sub_cy, z0 + 0.565), (0.034, pit_d - 0.06, 0.066))
    bm_append_box(bm_ivory, (x_e + 0.024, sub_cy, z0 + 0.565), (0.014, pit_d - 0.22, 0.026))
    bm_append_box(bm_ivory, (x_e - 0.024, sub_cy, z0 + 0.565), (0.014, pit_d - 0.22, 0.026))

    # =========================================================================
    # C. Silver NYC Traffic Signal Pole + Overhanging Mast Arm + Glowing Yellow Stoplight
    # =========================================================================
    sig_x, sig_y = 2.46, 4.30
    bm_append_cyl(bm_iron, (sig_x, sig_y, z0 + 0.075), 0.068, 0.052, 0.15, segs=8)
    bm_append_cyl(bm_pole, (sig_x, sig_y, z0 + 0.66), 0.038, 0.028, 1.08, segs=8)
    arm_pts = [
        (sig_x, sig_y, z0 + 1.14),
        (sig_x + 0.20, sig_y, z0 + 1.22),
        (sig_x + 0.46, sig_y, z0 + 1.23),
        (sig_x + 0.66, sig_y, z0 + 1.19),
    ]
    bm_append_tube_path(bm_pole, arm_pts, [0.028, 0.024, 0.020, 0.018], segs=6)
    # Hanging yellow NYC traffic signal housing with glowing yellow stoplight!
    tl_x = sig_x + 0.58
    bm_append_box(bm_yel,      (tl_x, sig_y, z0 + 1.06), (0.100, 0.100, 0.225), bevel=0.006)
    bm_append_box(bm_iron,     (tl_x, sig_y - 0.056, z0 + 1.06), (0.072, 0.016, 0.195))
    bm_append_cyl(bm_lens_dim, (tl_x, sig_y - 0.072, z0 + 1.122), 0.020, 0.020, 0.018, rot_deg(pitch=90.0), segs=8)
    bm_append_cyl(bm_glow_y,   (tl_x, sig_y - 0.072, z0 + 1.060), 0.024, 0.024, 0.018, rot_deg(pitch=90.0), segs=8)
    bm_append_cyl(bm_lens_dim, (tl_x, sig_y - 0.072, z0 + 0.998), 0.020, 0.020, 0.018, rot_deg(pitch=90.0), segs=8)
    # Twin green NYC street-name sign blades
    bm_append_box(bm_green, (sig_x, sig_y, z0 + 0.82), (0.30, 0.020, 0.058))
    bm_append_box(bm_green, (sig_x, sig_y, z0 + 0.88), (0.020, 0.26, 0.058))

    # NW Mailbox + Silver NYC Parking Meter beside Subway (straight from concept art!)
    for mbx, mby, mb_yaw in ((-4.38, 4.28, 0.0), (2.88, 4.46, -15.0)):
        rm_m = rot_deg(yaw=mb_yaw)
        bm_append_box(bm_blue, (mbx, mby, z0 + 0.115), (0.145, 0.145, 0.190), rm_m, bevel=0.008)
        bm_append_cyl(bm_blue, (mbx, mby, z0 + 0.210), 0.072, 0.072, 0.145, rm_m @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.052, 0.052):
            for ly in (-0.052, 0.052):
                p_leg = Vector((mbx, mby, z0 + 0.018)) + rm_m @ Vector((lx, ly, 0.0))
                bm_append_box(bm_iron, p_leg, (0.022, 0.022, 0.036), rm_m)
    # Classic NYC silver parking meter beside NW mailbox
    bm_append_cyl(bm_pole, ( -4.16, 4.28, z0 + 0.105), 0.014, 0.014, 0.210, segs=6)
    bm_append_box(bm_pole, ( -4.16, 4.28, z0 + 0.235), (0.044, 0.034, 0.072), bevel=0.005)

    # NE Red & Yellow Street Newspaper Boxes + Weathered Precast Concrete Jersey Barrier
    bm_append_box(bm_red,   (3.10, 4.42, z0 + 0.115), (0.13, 0.12, 0.23), bevel=0.006)
    bm_append_box(bm_ivory, (3.10, 4.346, z0 + 0.165), (0.095, 0.014, 0.068))
    bm_append_box(bm_yel,   (3.26, 4.42, z0 + 0.110), (0.13, 0.12, 0.22), bevel=0.006)
    bm_append_box(bm_ivory, (3.26, 4.346, z0 + 0.160), (0.095, 0.014, 0.064))
    bm_append_trap_box(bm_bar, (3.52, 4.78, z0 + 0.118), (0.60, 0.145, 0.236), top_scale_x=0.96, top_scale_y=0.52)

    objs.append(bm_to_obj(
        bm_lime, "NorthBackdrop_ArtDecoStone", mats["limestone"],
        box_uv_scale=1.45, ao_ground_z=z0, ao_range=0.42, ao_dark=0.25, ao_top_lift=0.12, ao_tint=(1.00, 0.98, 0.93),
    ))
    objs.append(bm_to_obj(
        bm_shade, "NorthBackdrop_ArtDecoShade", mats["limestone"],
        box_uv_scale=1.45, ao_ground_z=z0, ao_range=0.40, ao_dark=0.26, ao_tint=(0.86, 0.83, 0.78),
    ))
    objs.append(bm_to_obj(
        bm_cap, "NorthBackdrop_ArtDecoCornice", mats["limestone"],
        box_uv_scale=1.45, ao_ground_z=z0, ao_range=0.36, ao_dark=0.20, ao_top_lift=0.12, ao_tint=(1.00, 0.99, 0.95),
    ))
    objs.append(bm_to_obj(
        bm_cut, "NorthBackdrop_CutawayDark", mats["vcol_matte"],
        vcol_hex="#1c2026", ao_ground_z=z0, ao_range=0.25, ao_dark=0.25,
    ))
    objs.append(bm_to_obj(
        bm_glass, "NorthBackdrop_StoreGlass", mats["vcol_glass"],
        vcol_hex="#233446", ao_ground_z=z0, ao_range=0.30, ao_dark=0.18, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_brass, "NorthBackdrop_BronzeMullions", mats["vcol_brass"],
        vcol_hex="#b48f48", ao_ground_z=z0, ao_range=0.28, ao_dark=0.18, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_warm, "NorthBackdrop_WarmInterior", mats["vcol_matte"],
        vcol_hex="#685234", ao_ground_z=z0, ao_range=0.20, ao_dark=0.16,
    ))
    objs.append(bm_to_obj(
        bm_green, "NorthBackdrop_SubwayIron", mats["vcol_satin"],
        vcol_hex="#226c49", ao_ground_z=z0, ao_range=0.30, ao_dark=0.22, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_iron, "NorthBackdrop_DarkIron", mats["vcol_iron"],
        vcol_hex="#1e232b", ao_ground_z=z0, ao_range=0.28, ao_dark=0.28, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_conc, "NorthBackdrop_SubwayConcrete", mats["concrete_pbr"],
        box_uv_scale=1.20, ao_ground_z=-0.24, ao_range=0.22, ao_dark=0.36, ao_tint=(0.95, 0.93, 0.90),
    ))
    objs.append(bm_to_obj(
        bm_bar, "NorthBackdrop_CurbBarrier", mats["limestone"],
        box_uv_scale=1.25, ao_ground_z=z0, ao_range=0.22, ao_dark=0.34, ao_tint=(0.82, 0.81, 0.78),
    ))
    objs.append(bm_to_obj(
        bm_pole, "NorthBackdrop_SignalPole", mats["vcol_iron"],
        vcol_hex="#959fab", ao_ground_z=z0, ao_range=0.30, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_ivory, "NorthBackdrop_SignsIvory", mats["vcol_satin"],
        vcol_hex="#efeae0", ao_ground_z=z0, ao_range=0.18, ao_dark=0.14,
    ))
    objs.append(bm_to_obj(
        bm_blue, "NorthBackdrop_UspsMailbox", mats["vcol_gloss"],
        vcol_hex="#1e4f96", ao_ground_z=z0, ao_range=0.22, ao_dark=0.28, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_red, "NorthBackdrop_RedNewsBox", mats["vcol_gloss"],
        vcol_hex="#c62828", ao_ground_z=z0, ao_range=0.22, ao_dark=0.28, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_yel, "NorthBackdrop_TrafficYellow", mats["vcol_gloss"],
        vcol_hex="#e6a818", ao_ground_z=z0, ao_range=0.22, ao_dark=0.26, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_lens_dim, "NorthBackdrop_SignalDimLens", mats["vcol_glass"],
        vcol_hex="#261c1c", ao_ground_z=z0,
    ))
    objs.append(bm_to_obj(bm_glow_y, "NorthBackdrop_SignalYellowGlow", mats["glow_signal_yellow"]))
    objs.append(bm_to_obj(bm_glow_g, "NorthBackdrop_SubwayGlobes", mats["glow_subway_green"], smooth=True))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 5. Foreground South Corner Carved Limestone Ruin Wall Alcove (z <= 0.270m!)
# ---------------------------------------------------------------------------

def build_south_low_cutaway_wall(mats):
    """
    Concept art's signature foreground low L-shaped carved cream-limestone corner
    entrance alcove tucked strictly on the SE South outer sidewalk rim (`by <= -4.10`,
    top cap strictly `z <= 0.268m <= 0.280m` so South sightlines stay crystal clear!),
    skinned in `shared_limestone_artdeco` PBR + AO with dark mahogany door & copper pipe!
    """
    objs = []
    z0 = elev_z(0)  # -0.008

    bm_lime = bmesh.new()
    bm_shade = bmesh.new()
    bm_cap = bmesh.new()
    bm_wood = bmesh.new()
    bm_brass = bmesh.new()
    bm_cop = bmesh.new()

    wall_h = 0.244  # cap top at -0.008 + 0.244 + 0.030 = 0.266 <= 0.280!
    # Main South carved limestone alcove run (bx = 2.22 .. 4.38, by = -4.36)
    bm_append_box(bm_lime,  (3.30, -4.36, z0 + wall_h * 0.5), (2.16, 0.16, wall_h))
    bm_append_box(bm_cap,   (3.30, -4.36, z0 + wall_h + 0.015), (2.22, 0.21, 0.030), bevel=0.005)
    bm_append_box(bm_shade, (3.30, -4.36, z0 + 0.028), (2.22, 0.20, 0.056))

    # L-corner cutaway return wings at BOTH ends (strictly max_y <= -4.12!)
    bm_append_box(bm_lime,  (2.30, -4.24, z0 + wall_h * 0.5), (0.16, 0.24, wall_h))
    bm_append_box(bm_cap,   (2.30, -4.24, z0 + wall_h + 0.015), (0.21, 0.27, 0.030), bevel=0.005)
    bm_append_box(bm_lime,  (4.30, -4.24, z0 + wall_h * 0.5), (0.16, 0.24, wall_h))
    bm_append_box(bm_cap,   (4.30, -4.24, z0 + wall_h + 0.015), (0.21, 0.27, 0.030), bevel=0.005)

    # Carved Art-Deco limestone corner pilasters with crisp step relief
    for px in (2.30, 2.90, 3.66, 4.30):
        bm_append_box(bm_cap, (px, -4.36, z0 + wall_h * 0.5), (0.14, 0.22, wall_h + 0.010), bevel=0.005)

    # Recessed dark mahogany basement entry doorway with limestone architrave & brass handle
    for dy_s in (-1.0, 1.0):
        bm_append_box(bm_shade, (3.28, -4.36 + dy_s * 0.088, z0 + 0.118), (0.40, 0.024, 0.214))
        bm_append_box(bm_wood,  (3.28, -4.36 + dy_s * 0.104, z0 + 0.114), (0.28, 0.018, 0.194))
        bm_append_box(bm_brass, (3.35, -4.36 + dy_s * 0.120, z0 + 0.114), (0.022, 0.014, 0.022))

    # Exterior weathered copper utility standpipe along East bay
    for py_pipe in (-4.25, -4.47):
        bm_append_tube_path(
            bm_cop,
            [(3.86, py_pipe, z0 + 0.02), (3.86, py_pipe, z0 + 0.18),
             (4.12, py_pipe, z0 + 0.18), (4.12, py_pipe, z0 + 0.02)],
            0.016, segs=6,
        )

    objs.append(bm_to_obj(
        bm_lime, "SouthWall_Limestone", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.22, ao_dark=0.24, ao_top_lift=0.10, ao_tint=(1.00, 0.98, 0.93),
    ))
    objs.append(bm_to_obj(
        bm_shade, "SouthWall_LimestoneShade", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.20, ao_dark=0.24, ao_tint=(0.86, 0.83, 0.78),
    ))
    objs.append(bm_to_obj(
        bm_cap, "SouthWall_LimestoneCap", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.18, ao_dark=0.18, ao_top_lift=0.10, ao_tint=(1.00, 0.99, 0.95),
    ))
    objs.append(bm_to_obj(
        bm_wood, "SouthWall_SideDoor", mats["wood_pbr"],
        box_uv_scale=0.85, ao_ground_z=z0, ao_range=0.20, ao_dark=0.32,
    ))
    objs.append(bm_to_obj(
        bm_brass, "SouthWall_BrassHandle", mats["vcol_brass"],
        vcol_hex="#cfa34b", ao_ground_z=z0,
    ))
    objs.append(bm_to_obj(
        bm_cop, "SouthWall_CopperPipe", mats["vcol_brass"],
        vcol_hex="#a6643e", ao_ground_z=z0, ao_range=0.18, ao_dark=0.28,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. 4 Lush Organic Branching NYC Street Trees in Recessed Iron Sidewalk Grates
# ---------------------------------------------------------------------------

def build_perimeter_street_trees(mats):
    """
    4 realistic organic branching Midtown NYC street trees planted in recessed
    square dark-iron sidewalk grates strictly outside the 10x8 playable grid:
      - Gnarled tapered dark-brown trunks splitting into 5–6 visible spreading limbs
      - 52 irregular, airy, layered botanical leaf-spray bough tufts per tree
        with hand-painted miniature AO in 3 rich natural olive/forest greens
        (#28451e deep shade, #3a6428 mid canopy, #5b8c38 sunlit crown tips)!
      - Zero lollipops, zero green balls, zero playable grid overhang!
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
        (-4.74, +4.80, 1.36,  18.0, 701, 0.54, (-0.04, +0.12)),  # NW outer sidewalk (left of subway)
        (+4.38, +4.78, 1.44, 138.0, 702, 0.56, (+0.04, +0.12)),  # NE outer sidewalk (beside Art-Deco!)
        (-5.28, +2.32, 1.32,  72.0, 703, 0.44, (-0.18,  0.00)),  # West outer sidewalk flank
        (+5.28, -2.18, 1.36, 224.0, 704, 0.46, (+0.18,  0.00)),  # East outer sidewalk flank (beside East brownstone!)
    ]

    for tx, ty, sc, yaw, seed, cr, (bx_bias, by_bias) in tree_configs:
        rng = random.Random(seed)
        rm = rot_deg(yaw=yaw)

        # Recessed square dark-iron NYC sidewalk tree grate (0.44 x 0.44)
        bm_append_box(bm_soil, (tx, ty, z0 + 0.008), (0.38, 0.38, 0.018))
        for s_g in (-1.0, 1.0):
            bm_append_box(bm_iron, (tx, ty + s_g * 0.20, z0 + 0.016), (0.44, 0.042, 0.022))
            bm_append_box(bm_iron, (tx + s_g * 0.20, ty, z0 + 0.016), (0.042, 0.40, 0.022))
        for g_off in (-0.11, 0.11):
            bm_append_box(bm_iron, (tx + g_off, ty, z0 + 0.015), (0.015, 0.38, 0.016))
            bm_append_box(bm_iron, (tx, ty + g_off, z0 + 0.015), (0.38, 0.015, 0.016))
        bm_append_cyl(bm_iron, (tx, ty, z0 + 0.018), 0.095, 0.095, 0.018, segs=8)

        # Gnarled organic tapered trunk with natural S-curve & root flare
        trunk_h = 0.54 * sc
        trunk_pts = [
            Vector((tx, ty, z0 + 0.01)),
            Vector((tx + bx_bias * 0.25 + rng.uniform(-0.02, 0.02), ty + by_bias * 0.25 + rng.uniform(-0.02, 0.02), z0 + trunk_h * 0.40)),
            Vector((tx + bx_bias * 0.65, ty + by_bias * 0.65, z0 + trunk_h * 0.82)),
            Vector((tx + bx_bias * 0.92, ty + by_bias * 0.92, z0 + trunk_h + 0.22 * sc)),
        ]
        bm_append_tube_path(bm_bark, trunk_pts, [0.068, 0.048, 0.036, 0.020], segs=7)

        crown_c = Vector((tx + bx_bias, ty + by_bias, z0 + trunk_h + 0.28 * sc))

        def safe_clump_pos(p, r_xy):
            px, py, pz = p.x, p.y, p.z
            if tx < -5.0:
                px = min(px, -5.03 - r_xy * 1.24)
            elif tx > 5.0:
                px = max(px,  5.03 + r_xy * 1.24)
            if ty > 4.0:
                py = max(py,  4.03 + r_xy * 1.24)
            return Vector((px, py, pz))

        # 5 Primary Forked Spreading Limbs + Secondary Sub-Branches (visible under airy canopy!)
        limb_tips = []
        n_limbs = 5
        for bi in range(n_limbs):
            ba = math.radians(yaw + bi * (360.0 / n_limbs) + rng.uniform(-16.0, 16.0))
            b_base = Vector((tx + bx_bias * 0.68, ty + by_bias * 0.68, z0 + trunk_h * (0.76 + 0.08 * (bi % 2))))
            limb_r = cr * rng.uniform(0.56, 0.74)
            b_mid = safe_clump_pos(
                b_base.lerp(crown_c + Vector((math.cos(ba) * limb_r, math.sin(ba) * limb_r, rng.uniform(0.02, 0.14) * sc)), 0.52)
                + Vector((0.0, 0.0, 0.04)),
                0.02,
            )
            b_tip = safe_clump_pos(
                crown_c + Vector((math.cos(ba) * limb_r, math.sin(ba) * limb_r, rng.uniform(-0.03, 0.18) * sc)),
                0.02,
            )
            bm_append_tube_path(bm_bark, [b_base, b_mid, b_tip], [0.026, 0.017, 0.009], segs=5)
            limb_tips.append(b_tip)

            # Forked secondary twig off each primary limb
            ba2 = ba + rng.choice((-0.48, 0.48))
            t_tip = safe_clump_pos(
                b_mid + Vector((math.cos(ba2) * cr * 0.34, math.sin(ba2) * cr * 0.34, rng.uniform(0.08, 0.18) * sc)),
                0.02,
            )
            bm_append_tube_path(bm_bark, [b_mid, t_tip], [0.014, 0.008], segs=5)
            limb_tips.append(t_tip)

        # Leader upper branch into crown top
        top_tip = safe_clump_pos(crown_c + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 0.28 * sc)), 0.02)
        bm_append_tube_path(bm_bark, [trunk_pts[-1], top_tip], [0.018, 0.009], segs=5)
        limb_tips.append(top_tip)

        # Layered Airy 58-Spray Organic Sunlit Deciduous Leaf Canopy anchored around branch tips!
        # 1) 18 Deep shaded lower/inner bough sprays (#385e24)
        for i in range(18):
            anchor = limb_tips[i % len(limb_tips)]
            off = Vector((rng.uniform(-0.13, 0.13), rng.uniform(-0.13, 0.13), rng.uniform(-0.09, 0.02)))
            rx = cr * rng.uniform(0.22, 0.30)
            ry = rx * rng.uniform(0.84, 1.14)
            rz = rx * rng.uniform(0.64, 0.82)
            p = safe_clump_pos(anchor + off, max(rx, ry))
            bm_append_leaf_spray(bm_ld, p, rx, ry, rz, seed=seed * 31 + i, rot_mat3=rot_deg(yaw=rng.uniform(0, 360)))

        # 2) 22 Lush mid-canopy olive-green bough sprays (#568830)
        for i in range(22):
            anchor = limb_tips[(i * 3) % len(limb_tips)]
            off = Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), rng.uniform(0.02, 0.16)))
            rx = cr * rng.uniform(0.22, 0.30)
            ry = rx * rng.uniform(0.85, 1.15)
            rz = rx * rng.uniform(0.66, 0.84)
            p = safe_clump_pos(anchor + off, max(rx, ry))
            bm_append_leaf_spray(bm_lm, p, rx, ry, rz, seed=seed * 47 + i, rot_mat3=rot_deg(yaw=rng.uniform(0, 360)))

        # 3) 18 Sunlit golden-olive upper crown leaf-tip sprays (#7ea93e)
        for i in range(18):
            if i < 5:
                anchor = top_tip
                off = Vector((rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14), rng.uniform(0.02, 0.15)))
            else:
                anchor = limb_tips[i % len(limb_tips)]
                off = Vector((rng.uniform(-0.11, 0.11), rng.uniform(-0.11, 0.11), rng.uniform(0.09, 0.22)))
            rx = cr * rng.uniform(0.19, 0.27)
            ry = rx * rng.uniform(0.84, 1.14)
            rz = rx * rng.uniform(0.62, 0.80)
            p = safe_clump_pos(anchor + off, max(rx, ry))
            bm_append_leaf_spray(bm_ls, p, rx, ry, rz, seed=seed * 61 + i, rot_mat3=rot_deg(yaw=rng.uniform(0, 360)))

    objs.append(bm_to_obj(
        bm_iron, "RimTrees_IronGrates", mats["vcol_iron"],
        vcol_hex="#22262e", ao_ground_z=z0, ao_range=0.05, ao_dark=0.25,
    ))
    objs.append(bm_to_obj(
        bm_soil, "RimTrees_Soil", mats["vcol_matte"],
        vcol_hex="#2d2219", ao_ground_z=z0, ao_range=0.04, ao_dark=0.20,
    ))
    objs.append(bm_to_obj(
        bm_bark, "RimTrees_Trunks", mats["vcol_matte"], smooth=True,
        vcol_hex="#553c28", ao_ground_z=z0, ao_range=0.38, ao_dark=0.30, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_ld, "RimTrees_FoliageDark", mats["vcol_matte"],
        vcol_hex="#385e24", ao_ground_z=z0 + 0.55, ao_range=0.40, ao_dark=0.22, ao_underside=0.24, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_lm, "RimTrees_FoliageMid", mats["vcol_matte"],
        vcol_hex="#568830", ao_ground_z=z0 + 0.65, ao_range=0.38, ao_dark=0.16, ao_underside=0.20, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_ls, "RimTrees_FoliageSun", mats["vcol_matte"],
        vcol_hex="#7ea93e", ao_ground_z=z0 + 0.80, ao_range=0.35, ao_dark=0.12, ao_underside=0.16, ao_top_lift=0.16,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. Blocking Hero Landmark (4,3): Iconic Classic NYC Yellow Checker Cab!
# ---------------------------------------------------------------------------

def build_yellow_checker_cab(mats):
    """
    Showstopper Classic NYC Yellow Checker Cab cleanly inside blocking tile (4,3)
    (bx = -0.5, by = +0.5), angled at -12 deg across the intersection:
      - Rich glossy taxi-yellow (`#f2b705`, baked miniature AO)
      - Solid black side band + 13mm proud white checkered trim (ZERO Z-fighting!)
      - Dark tinted greenhouse cabin + yellow pillars
      - Glowing warm-amber rooftop TAXI sign, warm headlights & ruby taillights (ACES safe!)
      - Gleaming chrome bumpers, ribbed radiator grille, side mirrors & hubcaps
      - 4 detailed matte rubber tires seated flush at elev_z(0).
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
    bm_append_box(bm_yel, xf(0.255, 0.0, 0.254), (0.22, 0.10, 0.012), rm, bevel=0.003)
    bm_append_trap_box(bm_yel, xf(-0.295, 0.0, 0.234), (0.20, 0.36, 0.024), top_scale_x=0.88, top_scale_y=0.90, rot_mat3=rm)
    for wx in (-0.255, +0.255):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_yel, xf(wx, sy * 0.194, 0.155), (0.175, 0.024, 0.055), rm, bevel=0.005)

    # C. Tapered Greenhouse Cabin & Recessed Dark-Tinted Windows
    bm_append_trap_box(bm_gls, xf(-0.025, 0.0, 0.296), (0.42, 0.305, 0.144), top_scale_x=0.74, top_scale_y=0.82, rot_mat3=rm)
    bm_append_trap_box(bm_yel, xf(-0.025, 0.0, 0.378), (0.335, 0.292, 0.036), top_scale_x=0.90, top_scale_y=0.90, rot_mat3=rm)
    for sy in (-1.0, 1.0):
        bm_append_box(bm_yel, xf(-0.015, sy * 0.158, 0.298), (0.036, 0.028, 0.140), rm)
        bm_append_box(bm_yel, xf( 0.148, sy * 0.154, 0.298), (0.028, 0.030, 0.148), rm @ rot_deg(roll=-20.0))
        bm_append_box(bm_yel, xf(-0.196, sy * 0.154, 0.298), (0.044, 0.030, 0.148), rm @ rot_deg(roll=22.0))
        bm_append_box(bm_chr, xf(0.145, sy * 0.214, 0.240), (0.026, 0.036, 0.024), rm)
        bm_append_box(bm_chr, xf(0.030, sy * 0.212, 0.204), (0.038, 0.018, 0.012), rm)
        bm_append_box(bm_chr, xf(-0.105, sy * 0.212, 0.204), (0.038, 0.018, 0.012), rm)

    # D. Crisp Black Band + 13mm Proud White Checker Strip along BOTH Doors (ZERO Z-fighting!)
    # Body outer face = 0.195; Black band outer face = 0.210 (+15mm); White checker outer face = 0.224 (+14mm!)
    n_chk = 7
    chk_w = 0.044
    for sy in (-1.0, 1.0):
        bm_append_box(bm_blk, xf(0.0, sy * 0.201, 0.164), (0.314, 0.018, 0.044), rm)
        for ci in range(n_chk):
            cx_k = -0.132 + ci * chk_w
            z_off = 0.174 if (ci % 2 == 0) else 0.154
            bm_append_box(bm_wht, xf(cx_k, sy * 0.216, z_off), (chk_w - 0.004, 0.016, 0.018), rm)

    # E. Iconic Glowing Rooftop "TAXI" Medallion Sign
    bm_append_box(bm_blk,  xf(0.00, 0.0, 0.400), (0.072, 0.165, 0.022), rm)
    bm_append_trap_box(bm_sign, xf(0.00, 0.0, 0.428), (0.062, 0.152, 0.048), top_scale_x=0.76, top_scale_y=0.88, rot_mat3=rm)
    bm_append_box(bm_blk,  xf(0.00, 0.0, 0.455), (0.048, 0.136, 0.014), rm)

    # F. Chrome Bumpers, Ribbed Grille, Glowing Headlights & Ruby Taillights
    bm_append_box(bm_chr, xf( 0.416, 0.0, 0.112), (0.042, 0.41, 0.042), rm, bevel=0.006)
    bm_append_box(bm_chr, xf(-0.416, 0.0, 0.112), (0.042, 0.41, 0.042), rm, bevel=0.006)
    for by_b in (-0.11, 0.11):
        bm_append_box(bm_chr, xf( 0.434, by_b, 0.118), (0.024, 0.026, 0.054), rm)
        bm_append_box(bm_chr, xf(-0.434, by_b, 0.118), (0.024, 0.026, 0.054), rm)
    bm_append_box(bm_blk, xf(0.412, 0.0, 0.172), (0.022, 0.21, 0.058), rm)
    for gy_r in (-0.06, -0.02, 0.02, 0.06):
        bm_append_box(bm_chr, xf(0.428, gy_r, 0.172), (0.016, 0.012, 0.050), rm)
    for hy_l in (-0.142, 0.142):
        bm_append_cyl(bm_chr,  xf(0.410, hy_l, 0.176), 0.034, 0.034, 0.026, rm @ rot_deg(roll=90.0), segs=10)
        bm_append_cyl(bm_head, xf(0.428, hy_l, 0.176), 0.026, 0.026, 0.018, rm @ rot_deg(roll=90.0), segs=10)
    bm_append_box(bm_wht, xf(-0.416, 0.0, 0.155), (0.024, 0.092, 0.036), rm)
    for ty_l in (-0.146, 0.146):
        bm_append_box(bm_chr,  xf(-0.412, ty_l, 0.178), (0.020, 0.068, 0.038), rm)
        bm_append_box(bm_tail, xf(-0.428, ty_l, 0.178), (0.016, 0.054, 0.024), rm)

    # G. 4 Rubber Tires + Gleaming Chrome Hubcaps Seated Flush on Asphalt
    wheel_r = 0.082
    for wx in (-0.255, +0.255):
        bm_append_cyl(bm_blk, xf(wx, 0.0, wheel_r), 0.018, 0.018, 0.34, rm @ rot_deg(pitch=90.0), segs=6)
        for sy in (-1.0, 1.0):
            bm_append_cyl(bm_blk, xf(wx, sy * 0.180, wheel_r), wheel_r, wheel_r, 0.054, rm @ rot_deg(pitch=90.0), segs=14)
            bm_append_cyl(bm_chr, xf(wx, sy * 0.208, wheel_r), wheel_r * 0.56, wheel_r * 0.52, 0.020, rm @ rot_deg(pitch=90.0), segs=10)

    objs.append(bm_to_obj(
        bm_yel, "Taxi_YellowBody", mats["vcol_gloss"],
        vcol_hex="#f2b705", ao_ground_z=z0, ao_range=0.22, ao_dark=0.28, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_blk, "Taxi_TiresAndTrim", mats["vcol_matte"],
        vcol_hex="#1a1c22", ao_ground_z=z0, ao_range=0.14, ao_dark=0.24,
    ))
    objs.append(bm_to_obj(
        bm_wht, "Taxi_CheckersWhite", mats["vcol_satin"],
        vcol_hex="#f2eee4", ao_ground_z=z0, ao_range=0.14, ao_dark=0.14,
    ))
    objs.append(bm_to_obj(
        bm_chr, "Taxi_Chrome", mats["vcol_chrome"],
        vcol_hex="#e2e8f0", ao_ground_z=z0, ao_range=0.16, ao_dark=0.20, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_gls, "Taxi_Windows", mats["vcol_glass"],
        vcol_hex="#15212f", ao_ground_z=z0, ao_range=0.24, ao_dark=0.20, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(bm_head, "Taxi_Headlights", mats["glow_headlight"]))
    objs.append(bm_to_obj(bm_tail, "Taxi_Taillights", mats["glow_red"]))
    objs.append(bm_to_obj(bm_sign, "Taxi_RoofSign", mats["glow_taxi_sign"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 8. 3 Blocking Landmarks ((5,4), (2,2), (7,5)): NYC Newsstands + Streetlamps!
# ---------------------------------------------------------------------------

def build_newsstands_and_streetlamps(mats):
    """
    3 Forest-Green Midtown NYC Newsstands paired with Tall Ornate Black Victorian
    Double-Globe Streetlamps on blocking tiles (5,4), (2,2), and (7,5):
      - Textured concrete curb pads (`shared_limestone_artdeco`), forest-green paneled
        kiosks, curved corrugated barrel-vault green roofs, mahogany counter shelves
        (`shared_mahogany_wood`), 3 stepped colorful magazine rows & clean 14mm-stepped
        framed NYC posters (ZERO Z-fighting!)
      - Tall ornate black cast-iron double-globe Victorian streetlamps with scrolled
        gooseneck arms & ACES-calibrated warm-amber glowing teardrop globes!
    Strictly <= 0.475m half-extent inside each assigned tile!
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

        # 1. Weathered concrete curb base pad
        bm_append_box(bm_conc, xf(0.0, 0.02, 0.018), (0.62, 0.48, 0.036), rm)

        # 2. Forest-green paneled newsstand kiosk body (outer wall at ±0.290, back at +0.240)
        bm_append_box(bm_grn, xf(0.0, 0.02, 0.145), (0.58, 0.44, 0.220), rm)
        bm_append_box(bm_grn, xf(0.0, 0.185, 0.395), (0.58, 0.11, 0.295), rm)
        for sx_w in (-1.0, 1.0):
            bm_append_box(bm_grn, xf(sx_w * 0.258, 0.01, 0.395), (0.064, 0.42, 0.295), rm)
            # Cleanly stepped framed NYC poster boxes (>= 13mm clear step per layer -> ZERO Z-fighting!)
            bm_append_box(bm_iron, xf(sx_w * 0.298, 0.02, 0.29), (0.016, 0.28, 0.30), rm)
            bm_append_box(bm_ivo,  xf(sx_w * 0.312, 0.02, 0.29), (0.014, 0.22, 0.24), rm)
            bm_append_box(bm_red if sx_w > 0 else bm_blu, xf(sx_w * 0.326, 0.02, 0.33), (0.014, 0.16, 0.09), rm)
        # Rear decorative NYC Broadway/Daily Bugle framed posters (>= 13mm clear step!)
        for rx_b, ad_bm in ((-0.14, bm_yel), (0.14, bm_red)):
            bm_append_box(bm_iron, xf(rx_b, 0.248, 0.30), (0.20, 0.016, 0.30), rm)
            bm_append_box(bm_ivo,  xf(rx_b, 0.262, 0.30), (0.15, 0.014, 0.24), rm)
            bm_append_box(ad_bm,   xf(rx_b, 0.276, 0.34), (0.11, 0.014, 0.09), rm)
        bm_append_box(bm_wood, xf(0.0, -0.225, 0.262), (0.60, 0.12, 0.026), rm)

        # 3. Recessed Interior Display Bay: Warm Header Light + 3 Stepped Colorful Magazine Rows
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

        # 4. Signature Curved Corrugated Green Canopy Roof
        bm_append_extrude_x(
            bm_roof, arch_yz, -0.330, +0.330,
            rot_mat3=rm, offset=xf(0.0, 0.0, 0.0),
        )
        for rx_rib in (-0.295, -0.148, 0.0, 0.148, 0.295):
            for ti in range(4):
                t0 = (ti + 0.5) / 4.0
                ang = math.pi * t0
                py_r = y_back_a + (y_front_a - y_back_a) * t0
                pz_r = z_eave + math.sin(ang) * (z_crown - z_eave) + 0.014
                slope = math.degrees(math.atan2(math.cos(ang) * (z_crown - z_eave) * math.pi, -(y_front_a - y_back_a)))
                bm_append_box(bm_grn, xf(rx_rib, py_r, pz_r), (0.022, 0.145, 0.018), rm @ rot_deg(pitch=-slope * 0.55))

        # 5. Tall Ornate Black Cast-Iron Double-Globe Victorian Streetlamp
        lp_x = l_sign * 0.32
        lp_y = -0.31
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.048), 0.070, 0.056, 0.096, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.168), 0.050, 0.032, 0.155, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.630), 0.026, 0.018, 0.790, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 0.440), 0.036, 0.036, 0.028, rm, segs=8)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 1.015), 0.038, 0.028, 0.044, rm, segs=8)
        for arm_s in (-1.0, 1.0):
            arm_p = [
                xf_tile(lp_x, lp_y, 1.020),
                xf_tile(lp_x + arm_s * 0.054, lp_y, 1.088),
                xf_tile(lp_x + arm_s * 0.096, lp_y, 1.072),
                xf_tile(lp_x + arm_s * 0.098, lp_y, 1.022),
            ]
            bm_append_tube_path(bm_iron, arm_p, 0.012, segs=6)
            gl_c = xf_tile(lp_x + arm_s * 0.098, lp_y, 0.974)
            bm_append_cyl(bm_iron, xf_tile(lp_x + arm_s * 0.098, lp_y, 1.016), 0.044, 0.018, 0.030, rm, segs=8)
            bm_append_sphere(bm_glow, gl_c, 0.044, scale_xyz=(1.0, 1.0, 1.18), rot_mat3=rm, u_segs=8, v_segs=6)
            bm_append_cyl(bm_iron, xf_tile(lp_x + arm_s * 0.098, lp_y, 0.920), 0.014, 0.005, 0.022, rm, segs=6)
        bm_append_cyl(bm_iron, xf_tile(lp_x, lp_y, 1.100), 0.018, 0.004, 0.115, rm, segs=6)

    objs.append(bm_to_obj(
        bm_conc, "Newsstands_BasePads", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.06, ao_dark=0.22, ao_tint=(0.82, 0.80, 0.77),
    ))
    objs.append(bm_to_obj(
        bm_grn, "Newsstands_GreenBody", mats["vcol_satin"],
        vcol_hex="#226846", ao_ground_z=z0, ao_range=0.30, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_roof, "Newsstands_CurvedRoofs", mats["vcol_satin"],
        vcol_hex="#348b5e", ao_ground_z=z0 + 0.45, ao_range=0.18, ao_dark=0.18, ao_top_lift=0.14,
    ))
    objs.append(bm_to_obj(
        bm_iron, "Newsstands_Streetlamps", mats["vcol_iron"],
        vcol_hex="#1d2229", ao_ground_z=z0, ao_range=0.32, ao_dark=0.28, ao_top_lift=0.09,
    ))
    objs.append(bm_to_obj(
        bm_wood, "Newsstands_Counters", mats["wood_pbr"],
        box_uv_scale=0.90, ao_ground_z=z0, ao_range=0.25, ao_dark=0.26,
    ))
    objs.append(bm_to_obj(
        bm_red, "Newsstands_MagsRed", mats["vcol_gloss"],
        vcol_hex="#c62828", ao_ground_z=z0, ao_range=0.20, ao_dark=0.22,
    ))
    objs.append(bm_to_obj(
        bm_blu, "Newsstands_MagsBlue", mats["vcol_gloss"],
        vcol_hex="#1e4f96", ao_ground_z=z0, ao_range=0.20, ao_dark=0.22,
    ))
    objs.append(bm_to_obj(
        bm_yel, "Newsstands_MagsYellow", mats["vcol_gloss"],
        vcol_hex="#e6a818", ao_ground_z=z0, ao_range=0.20, ao_dark=0.22,
    ))
    objs.append(bm_to_obj(
        bm_ivo, "Newsstands_Newspapers", mats["vcol_satin"],
        vcol_hex="#f0ece2", ao_ground_z=z0, ao_range=0.20, ao_dark=0.16,
    ))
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
            bm_append_box(bm_iron, p_d, (0.065, 0.148, 0.030), rm)
        for ex in (-length * 0.42, length * 0.42):
            p_e = Vector((cx, cy, z0 + 0.228)) + rm @ Vector((ex, 0.0, 0.0))
            bm_append_box(bm_amb, p_e, (0.040, 0.086, 0.018), rm)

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
        bm_append_box(bm_blu, (cx, cy, z0 + 0.118), (0.125, 0.115, 0.175), rm)
        bm_append_cyl(bm_blu, (cx, cy, z0 + 0.205), 0.058, 0.058, 0.125, rm @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.044, 0.044):
            for ly in (-0.040, 0.040):
                p_l = Vector((cx, cy, z0 + 0.016)) + rm @ Vector((lx, ly, 0.0))
                bm_append_box(bm_iron, p_l, (0.018, 0.018, 0.032), rm)
        bm_append_box(bm_ivo, Vector((cx, cy, z0 + 0.172)) + rm @ Vector((0.0, -0.068, 0.0)), (0.072, 0.014, 0.024), rm)

    def add_news_box(cx, cy, color_bm, yaw_deg=0.0):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(color_bm, (cx, cy, z0 + 0.108), (0.112, 0.105, 0.216), rm)
        bm_append_box(bm_ivo, Vector((cx, cy, z0 + 0.155)) + rm @ Vector((0.0, -0.062, 0.0)), (0.080, 0.014, 0.064), rm)

    def add_hotdog_cart(cx, cy, yaw_deg):
        """
        Signature NYC Hot-Dog Vendor Cart with 8-panel Crimson-Red & Golden-Yellow
        Striped Umbrella! Height = 0.332m <= 0.34m, center r >= 0.349m clear!
        """
        rm = rot_deg(yaw=yaw_deg)
        def cxf(lx, ly, lz):
            return Vector((cx, cy, z0)) + rm @ Vector((lx, ly, lz))

        bm_append_box(bm_steel, cxf(0.0, 0.0, 0.118), (0.220, 0.138, 0.122), rm, bevel=0.006)
        bm_append_box(bm_yel, cxf(0.0, -0.078, 0.125), (0.160, 0.014, 0.050), rm)
        bm_append_box(bm_red, cxf(0.0, +0.078, 0.125), (0.160, 0.014, 0.050), rm)
        bm_append_box(bm_iron,  cxf(-0.045, 0.0, 0.186), (0.095, 0.105, 0.016), rm)
        bm_append_cyl(bm_yel,   cxf( 0.055, -0.025, 0.194), 0.014, 0.012, 0.028, rm, segs=6)
        bm_append_cyl(bm_red,   cxf( 0.055,  0.025, 0.194), 0.014, 0.012, 0.028, rm, segs=6)
        bm_append_box(bm_iron,  cxf(-0.122, 0.0, 0.165), (0.022, 0.120, 0.014), rm)
        for sy in (-1.0, 1.0):
            bm_append_cyl(bm_iron,  cxf(0.015, sy * 0.078, 0.048), 0.048, 0.048, 0.018, rm @ rot_deg(pitch=90.0), segs=10)
            bm_append_cyl(bm_steel, cxf(0.015, sy * 0.090, 0.048), 0.024, 0.024, 0.010, rm @ rot_deg(pitch=90.0), segs=8)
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
        bm_append_cyl(bm_ivo,  (cx, cy, z0 + 0.118), 0.030, 0.024, 0.036, segs=8)

    # 1. Iconic Striped-Umbrella Hot-Dog Vendor Carts on (2,5) [SW curb] & (7,2) [NE curb]
    bx, by = tile_xy(2, 5, W, H)
    add_hotdog_cart(bx - 0.350, by + 0.350, yaw_deg=-24.0)
    add_usps_mailbox(bx - 0.38, by - 0.38, yaw_deg=0.0)
    add_news_box(bx - 0.22, by - 0.40, bm_red, yaw_deg=0.0)

    bx, by = tile_xy(7, 2, W, H)
    add_hotdog_cart(bx + 0.350, by - 0.350, yaw_deg=156.0)
    add_fire_hydrant(bx + 0.40, by + 0.40)

    # 2. Weathered Concrete Jersey Barriers framing the crosswalk lanes on (3,5), (4,5), (5,2), (6,2)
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

    # 3. Classic NYC Sidewalk Mailbox / Newspaper Box / Hydrant Clusters on (0,3) [West] & (9,4) [East]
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

    objs.append(bm_to_obj(
        bm_conc, "Cover_JerseyBarriers", mats["limestone"],
        box_uv_scale=1.20, ao_ground_z=z0, ao_range=0.22, ao_dark=0.38, ao_tint=(0.82, 0.81, 0.79),
    ))
    objs.append(bm_to_obj(
        bm_conc_dk, "Cover_ConcreteCaps", mats["limestone"],
        box_uv_scale=1.20, ao_ground_z=z0, ao_range=0.20, ao_dark=0.32, ao_tint=(0.64, 0.63, 0.61),
    ))
    objs.append(bm_to_obj(
        bm_steel, "Cover_HotdogCartSteel", mats["vcol_iron"],
        vcol_hex="#a5aeb8", ao_ground_z=z0, ao_range=0.20, ao_dark=0.26, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_iron, "Cover_CastIron", mats["vcol_iron"],
        vcol_hex="#1f242c", ao_ground_z=z0, ao_range=0.18, ao_dark=0.28,
    ))
    objs.append(bm_to_obj(
        bm_red, "Cover_HydrantsAndUmbrellaRed", mats["vcol_gloss"],
        vcol_hex="#c8232c", ao_ground_z=z0, ao_range=0.22, ao_dark=0.28, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_yel, "Cover_UmbrellaAndBoxesYellow", mats["vcol_gloss"],
        vcol_hex="#efb212", ao_ground_z=z0, ao_range=0.22, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_blu, "Cover_UspsMailboxes", mats["vcol_gloss"],
        vcol_hex="#1d4f94", ao_ground_z=z0, ao_range=0.20, ao_dark=0.28, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_grn, "Cover_NewsBoxesGreen", mats["vcol_satin"],
        vcol_hex="#1e5a3e", ao_ground_z=z0, ao_range=0.20, ao_dark=0.28, ao_top_lift=0.09,
    ))
    objs.append(bm_to_obj(
        bm_ivo, "Cover_SignFaces", mats["vcol_satin"],
        vcol_hex="#f0ece2", ao_ground_z=z0, ao_range=0.16, ao_dark=0.14,
    ))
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
    print(f"[MOBILE STATS] vCount={v_cnt} (budget < 32000), tCount={t_cnt}")
    print(f"[MOBILE MAT_TYPES] {dict(sorted(mt_counts.items()))}")
    assert v_cnt < 32000, f"Mobile vCount {v_cnt} exceeds 32,000 Uint16-safe budget!"
    return v_cnt, t_cnt


# ---------------------------------------------------------------------------
# Main Build + Dual Export + GLB Optimization + 4-Panel Studio Audit Render
# ---------------------------------------------------------------------------

def build_manhattan_diorama():
    clear_scene()
    mats = build_materials()

    objs = []
    objs.extend(build_manhattan_board(mats))
    objs.extend(build_black_marble_and_brass_plinth(mats))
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
        mobile_max_verts=13800,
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
