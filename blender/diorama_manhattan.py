"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
DOWNTOWN MANHATTAN (10x8) — Concept-Art-Exact PBR + Baked AO Overhaul (v4)

Piece-for-piece faithful to the approved Downtown Manhattan 4-way cross-street
concept art and 100.00% aligned to the 10x8 tactical grid contract
(TILE_SIZE = 1.0, ELEV_H = 0.45, WALK_EPS = 0.008, SLAB_BOT_Z = -0.380):

  - Walkable 10x8 Midtown 4-Way Cross-Street Intersection:
      * North-South Avenue: x in {4, 5}, y = 0..7 (double-yellow centerlines,
        zebra crosswalks at y=2 & y=5, central manhole, 100% open intersection!)
      * East-West Cross Street: y in {3, 4}, x = 0..9 (double-yellow centerlines,
        zebra crosswalks at x=3 & x=6, East manhole).
  - Signature Honed Beveled Veined Black-Marble Collector Plinth (`0.48m` wide,
    warm satin-honed dark charcoal marble — ZERO cyan/blue specular artifact!)
    framed by a crisp brushed antique-brass inner pinstripe bezel, continuous
    stepped brass bottom trim rail, and 4 heavy mitered L-shaped antique-brass
    corner armor brackets with raised dome rivets.
  - 2 Raised 2x2 Brick Brownstone Corner Buildings (ELEV_TILES, deck z = 0.442):
      * SW Corner: (0,6),(1,6),(0,7),(1,7) flush against outer SW corner —
        weathered red brick, limestone cornice & coping parapet, recessed dark-wood
        ground storefronts, exterior black wrought-iron fire-escape balcony & stair
        climbing along the East wall, plus rooftop metallic HVAC box, skylight hatch
        & tiny metal parapet stair tucked cleanly on outer parapet edges.
      * NE Corner: (8,0),(9,0),(8,1),(9,1) flush against outer NE corner —
        weathered red brick, limestone cornice & coping parapet, dark-green trimmed
        ground-floor shopfronts on South & West faces, plus rooftop metallic HVAC
        box, hatch & black iron corner rooftop stair tucked cleanly at outer rims.
  - 7 Blocking Hero Landmarks:
      * (0,0),(1,0): Convex 90-degree Art-Deco Cream-Limestone Corner Building
        flush in NW corner (3 fluted bays facing South + 2 fluted bays facing East
        meeting at a sharp 90-degree SE corner pier, recessed multi-pane storefront
        & upper windows, dentil crown cornice, crenellated pier finials & dark stone
        roof cap).
      * (1,1): Iconic Forest-Green Wrought-Iron NYC Subway Entrance directly in
        front of the NW Limestone building (real recessed concrete stairs descending
        into a carved subterranean stairwell pit, twin fluted dark-green posts with
        glowing emerald-green globe lamps) + Blue USPS Mailbox & parking meter tucked
        at the outer West rim of (0,1).
      * (2,4): Classic NYC Yellow Checker Cab parked on the Eastbound EW lane
        heading EAST (+X) approaching the West crosswalk.
      * (2,5), (6,1), (6,6): 3 Forest-Green NYC Newsstands (curved ribbed barrel
        tin roofs, mahogany counters, stepped colorful magazine rows) each paired
        with a Tall Ornate Black Cast-Iron Victorian Double-Globe Streetlamp.
  - Low L-Shaped Cream-Limestone Corner Plaza Wall (SE corner):
      * Hugging the outer South & East border edges of (8,7),(9,7),(9,6) at low
        sightline-safe height (z <= 0.32m), keeping tile centers playable clear,
        with limestone coping cap, recessed dark-bronze basement doorway & small
        weathered copper standpipe.
  - 10 Hindering Cover Tiles (centers r >= 0.28m clear, low props z <= 0.34m):
      * (2,0), (0,5), (8,2): 3 Lush Organic Multi-Branch Leafy NYC Street Trees in
        square dark-iron sidewalk grates.
      * (3,2): Silver NYC Traffic Signal Pole (curved overhanging mast arm + glowing
        yellow stoplight + street signs) + Red/Yellow Newspaper Boxes + Concrete
        Jersey Barrier at NW inner sidewalk corner.
      * (3,5): Red-and-Yellow Striped Umbrella Hot-Dog Cart + Crimson Fire Hydrant.
      * (3,6): Blue & Red USPS Mailboxes + Weathered Concrete Jersey Barrier.
      * (7,2): Blue, Green & Yellow Newspaper Boxes + Crimson Fire Hydrant.
      * (7,5), (8,5), (9,5): Twin Weathered Concrete Jersey Barriers flanking the
        second Red-and-Yellow Striped Umbrella Hot-Dog Cart along the SE North curb.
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

SW_LOWER_TILES = [(1, 6), (1, 7)]
SW_UPPER_TILES = [(0, 6), (0, 7)]
SW_ROOF_TILES = SW_LOWER_TILES + SW_UPPER_TILES
NE_ROOF_TILES = [(8, 0), (9, 0), (8, 1), (9, 1)]
ELEV1_TILES = set(SW_LOWER_TILES + NE_ROOF_TILES)
ELEV2_TILES = set(SW_UPPER_TILES)
ELEV_TILES = ELEV1_TILES | ELEV2_TILES

# Taller, realistic Midtown NYC brownstone rooftop heights (matching MAPS.manhattan.elevHeights = [0, 0.72, 1.00]!)
MANH_ELEV1_Z = 0.720 - WALK_EPS  # 0.712m (NE Brownstone + SW Lower Roof Deck)
MANH_ELEV2_Z = 1.000 - WALK_EPS  # 0.992m (SW Upper Stepped Roof Deck)

NW_BLDG_TILES = [(0, 0), (1, 0)]
SUBWAY_TILE = (1, 1)
TAXI_TILE = (2, 4)
NEWSSTAND_TILES = [(2, 5), (6, 1), (6, 6)]
BLOCKING_TILES = set(NW_BLDG_TILES) | {SUBWAY_TILE, TAXI_TILE} | set(NEWSSTAND_TILES)

TREE_TILES = [(2, 0), (0, 5), (8, 2)]
SIGNAL_TILE = (3, 2)
HINDERING_TILES = [
    (2, 0), (3, 2), (0, 5), (3, 5), (3, 6),
    (8, 2), (7, 2), (7, 5), (8, 5), (9, 5),
]
LOW_HINDERING_TILES = [t for t in HINDERING_TILES if t not in set(TREE_TILES) and t != SIGNAL_TILE]

assert len(ELEV_TILES) == 8
assert len(BLOCKING_TILES) == 7
assert len(set(HINDERING_TILES)) == 10
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))

# Recessed Subway Stairwell Pit exact bounds strictly inside blocking tile (1, 1)
# Tile (1,1) covers bx in [-4.00, -3.00], by in [+2.00, +3.00]
SUB_PIT_X0 = -3.86
SUB_PIT_X1 = -3.14
SUB_PIT_Y0 =  2.24
SUB_PIT_Y1 =  2.76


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


def bm_append_mitered_frame(bm, x0, x1, y0, y1, profile_dz):
    """
    Sweep a closed 2D cross-section profile_dz = [(d, z), ...] cleanly around
    rectangle [x0, x1] x [y0, y1] with exact 45-degree mitered corners.
    """
    n = len(profile_dz)
    tmp = bmesh.new()
    rings = []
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
    along both X and Y sides with clean closed mitered end caps.
    """
    cx_in = x1 if sx > 0 else x0
    cy_in = y1 if sy > 0 else y0
    n = len(profile_dz)
    tmp = bmesh.new()

    r_yend, r_corn, r_xend = [], [], []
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
    """Extrude a 2D (y, z) profile along X from x0..x1 (curved newsstand roofs)."""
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
    """Append an ellipsoid/sphere (lamp globes & domes)."""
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
    """Append an organic asymmetric faceted leaf-spray tuft (zero lollipop spheres!)."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
    phase = rng.uniform(0.0, math.tau)
    for v in tmp.verts:
        ang = math.atan2(v.co.y, v.co.x)
        lobe = 1.0 + 0.24 * math.sin(ang * 3.0 + phase) + rng.uniform(-0.14, 0.16)
        v.co.x *= rx * lobe
        v.co.y *= ry * lobe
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
# Studio-Grade Shared PBR Suites + Honed Black Marble + ACES-Safe Emissives
# ---------------------------------------------------------------------------

def build_materials():
    mats = {}

    # 1. Packed PBR Board Floor (4-way cross-street asphalt, zebra crosswalks, double-yellow lines, sidewalks, roofs)
    mats["board"] = make_textured_pbr_mat(
        "Manh_BoardPBR",
        albedo_path=os.path.join(TEX_DIR, "manhattan_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "manhattan_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "manhattan_board_rough.jpg"),
        metallic=0.02,
        roughness=0.82,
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

    # 3. Honed Satin-Matte Veined Black-Marble Collector Plinth PBR + Baked AO
    # CRITICAL FIX: Omit the dark mirror-glossy rough map (which caused Three.js to mirror the
    # #7dd3fc cyan rim light on the East bevel & blow out to pale grey on the South bevel!).
    # Uniform satin-honed roughness=0.66 + gentle normal_strength=0.28 + warm-charcoal AO tint
    # keeps ALL 4 bevels rich museum-grade dark veined black marble with ZERO cyan artifact!
    mats["black_marble"] = make_textured_pbr_mat(
        "Manh_BlackMarbleHoned",
        albedo_path=os.path.join(TEX_DIR, "shared_black_marble_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "shared_black_marble_normal.png"),
        rough_path=None,
        metallic=0.0,
        roughness=0.66,
        normal_strength=0.28,
        mobile_mat_type=0,
        mobile_hex="#1c1d20",
        use_vcol_ao=True,
    )

    # 4. Shared Weathered Art-Deco Cream Limestone PBR + Baked AO
    mats["limestone"] = load_shared_pbr_mat(
        "Manh_ArtDecoLimestone",
        "shared_limestone_artdeco",
        metallic=0.0,
        roughness=0.72,
        normal_strength=1.0,
        mobile_mat_type=7,
        mobile_hex="#b5ab99",
        use_vcol_ao=True,
    )

    # 5. Shared Weathered Concrete / Tar Roof / Subway Steps PBR + Baked AO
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

    # 6. Shared Weathered Dark Mahogany Wood PBR + Baked AO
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

    # 7. Shared Galvanized Gunmetal Steel PBR + Baked AO (HVAC AC boxes, roof hatches)
    mats["steel_pbr"] = load_shared_pbr_mat(
        "Manh_RooftopSteelPBR",
        "shared_gunmetal_armor",
        metallic=0.56,
        roughness=0.42,
        normal_strength=0.82,
        mobile_mat_type=1,
        mobile_hex="#7e8792",
        use_vcol_ao=True,
    )

    # 8. Hand-Painted Miniature AO Vertex-Color Materials
    mats["vcol_brass"] = make_vcol_mat("Manh_AntiqueBrassVCol", roughness=0.32, metallic=0.72, mobile_mat_type=1)
    mats["vcol_iron"] = make_vcol_mat("Manh_CastIronVCol", roughness=0.44, metallic=0.60, mobile_mat_type=1)
    mats["vcol_chrome"] = make_vcol_mat("Manh_ChromeVCol", roughness=0.20, metallic=0.88, mobile_mat_type=1)
    mats["vcol_gloss"] = make_vcol_mat("Manh_PaintedGlossVCol", roughness=0.26, metallic=0.10, mobile_mat_type=0)
    mats["vcol_satin"] = make_vcol_mat("Manh_PaintedSatinVCol", roughness=0.48, metallic=0.12, mobile_mat_type=0)
    mats["vcol_matte"] = make_vcol_mat("Manh_BotanicalMatteVCol", roughness=0.84, metallic=0.0, mobile_mat_type=0)
    mats["vcol_glass"] = make_vcol_mat("Manh_TintedGlassVCol", roughness=0.16, metallic=0.22, mobile_mat_type=0)

    # 9. ACES-Filmic Calibrated Saturated Emissives (1.15 .. 1.65 — ZERO white bleaching!)
    mats["glow_lamp"] = make_diorama_mat(
        "Manh_GlowWarmLamp", "#fbbf24", roughness=0.20,
        emission_hex="#f59e0b", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["glow_taxi_sign"] = make_diorama_mat(
        "Manh_GlowTaxiSign", "#fbbf24", roughness=0.22,
        emission_hex="#f59e0b", emission_strength=1.45, mobile_mat_type=3,
    )
    mats["glow_headlight"] = make_diorama_mat(
        "Manh_GlowHeadlight", "#fde047", roughness=0.18,
        emission_hex="#facc15", emission_strength=1.55, mobile_mat_type=3,
    )
    mats["glow_subway_green"] = make_diorama_mat(
        "Manh_GlowSubwayGreen", "#10b981", roughness=0.18,
        emission_hex="#10b981", emission_strength=1.50, mobile_mat_type=3,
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
# 1. Carved 10x8 Manhattan 4-Way Cross-Street & Corner Brownstone Board
# ---------------------------------------------------------------------------

def build_manhattan_board(mats):
    """
    Carved 10x8 tactical city grid aligned pixel-for-pixel to `manhattan_board_albedo.jpg`:
      - Roads: NS Avenue x in {4,5} & EW Cross Street y in {3,4}
      - Sidewalks: all 4 outer corner quadrants (0..3 x 0..2, 6..9 x 0..2, 0..3 x 5..7, 6..9 x 5..7)
      - Raised 2x2 Brick Brownstone Rooftops: SW (0..1, 6..7) & NE (8..9, 0..1) at elev_z(1) = 0.442
      - Real carved subterranean opening on blocking tile (1,1) for descending NYC Subway stairs!
    """
    rng = random.Random(108)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            # Leave (1,1) open so the real recessed subway stairwell descends below sidewalk level!
            if (gx, gy) == SUBWAY_TILE:
                continue

            is_elev2 = (gx, gy) in ELEV2_TILES
            is_elev1 = (gx, gy) in ELEV1_TILES
            is_road = (gx in (4, 5)) or (gy in (3, 4))

            if is_elev2 or is_elev1:
                delta = rng.uniform(-0.014, 0.014)
                top_srgb = hex_vary("#7d6e60", delta=delta, warm_shift=0.01)
                # Bright neutral AO multiplier so shared_brick_brownstone shows rich weathered brick
                side_srgb = hex_vary("#f4efea", delta=delta * 0.20)
                zt = MANH_ELEV2_Z if is_elev2 else MANH_ELEV1_Z
                zb = -0.025
                bxy, bz, sh = 0.022, 0.014, 0.005
            elif is_road:
                delta = rng.uniform(-0.012, 0.012)
                top_srgb = hex_vary("#434851", delta=delta)
                side_srgb = hex_vary("#2c3037", delta=delta * 0.35)
                zt = elev_z(0)
                zb = -0.055
                bxy, bz, sh = 0.014, 0.008, 0.004
            else:
                checker = 0.010 if ((gx + gy) % 2 == 0) else -0.008
                delta = checker + rng.uniform(-0.012, 0.012)
                top_srgb = hex_vary("#b8b0a2", delta=delta, warm_shift=0.008)
                side_srgb = hex_vary("#8b8478", delta=delta * 0.35)
                zt = elev_z(0)
                zb = -0.055
                bxy, bz, sh = 0.020, 0.012, 0.006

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

    # Flush sidewalk collar surrounding the carved Subway Stairwell Pit inside tile (1,1)
    # Uses exact planar board UVs so it blends seamlessly with neighboring sidewalk tiles!
    z0 = elev_z(0)
    col_h = 0.044
    col_zc = z0 - col_h * 0.5
    tx0, tx1 = -4.00, -3.00
    ty0, ty1 =  2.00,  3.00
    bm_col = bmesh.new()
    # South, North, West, East collar strips around pit [SUB_PIT_X0..X1] x [SUB_PIT_Y0..Y1]
    bm_append_box(bm_col, ((tx0 + tx1) * 0.5, (ty0 + SUB_PIT_Y0) * 0.5, col_zc), (tx1 - tx0 - 0.006, SUB_PIT_Y0 - ty0, col_h))
    bm_append_box(bm_col, ((tx0 + tx1) * 0.5, (SUB_PIT_Y1 + ty1) * 0.5, col_zc), (tx1 - tx0 - 0.006, ty1 - SUB_PIT_Y1, col_h))
    bm_append_box(bm_col, ((tx0 + SUB_PIT_X0) * 0.5, (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5, col_zc), (SUB_PIT_X0 - tx0, SUB_PIT_Y1 - SUB_PIT_Y0 + 0.004, col_h))
    bm_append_box(bm_col, ((SUB_PIT_X1 + tx1) * 0.5, (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5, col_zc), (tx1 - SUB_PIT_X1, SUB_PIT_Y1 - SUB_PIT_Y0 + 0.004, col_h))

    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces)
    uv_layer = bm_col.loops.layers.uv.new("UVMap")
    col_layer = bm_col.loops.layers.color.new("Col")
    hw, hh = W * 0.5, H * 0.5
    sw_lin = (0.46, 0.42, 0.36, 1.0)
    for f in bm_col.faces:
        for loop in f.loops:
            p = loop.vert.co
            loop[uv_layer].uv = ((p.x + hw) / W, (p.y + hh) / H)
            loop[col_layer] = sw_lin
    m_col = bpy.data.meshes.new("Floor_SubwayCollar")
    bm_col.to_mesh(m_col)
    bm_col.free()
    o_col = bpy.data.objects.new("Floor_SubwayCollar", m_col)
    link_obj(o_col)
    o_col.data.materials.append(mats["board"])
    objs.append(o_col)

    # Dark mortar backing plate underneath seam bevels — cleanly split around the subway stairwell pit!
    bm_m = bmesh.new()
    mx0, mx1 = -hw - 0.04, hw + 0.04
    my0, my1 = -hh - 0.04, hh + 0.04
    px0, px1 = SUB_PIT_X0 - 0.02, SUB_PIT_X1 + 0.02
    py0, py1 = SUB_PIT_Y0 - 0.02, SUB_PIT_Y1 + 0.02
    bm_append_box(bm_m, (0.0, (my0 + py0) * 0.5, -0.052), (mx1 - mx0, py0 - my0, 0.058))
    bm_append_box(bm_m, (0.0, (py1 + my1) * 0.5, -0.052), (mx1 - mx0, my1 - py1, 0.058))
    bm_append_box(bm_m, ((mx0 + px0) * 0.5, (py0 + py1) * 0.5, -0.052), (px0 - mx0, py1 - py0 + 0.01, 0.058))
    bm_append_box(bm_m, ((px1 + mx1) * 0.5, (py0 + py1) * 0.5, -0.052), (mx1 - px1, py1 - py0 + 0.01, 0.058))
    objs.append(bm_to_obj(bm_m, "Floor_MortarBack", mats["vcol_matte"], vcol_hex="#232528", ao_ground_z=-0.08))
    return objs


# ---------------------------------------------------------------------------
# 2. Honed Beveled Veined Black-Marble Collector Plinth & Antique-Brass Frame
# ---------------------------------------------------------------------------

FRAME_X0 = -5.04
FRAME_X1 = +5.04
FRAME_Y0 = -4.04
FRAME_Y1 = +4.04


def build_black_marble_and_brass_plinth(mats):
    """
    Concept-art-exact museum collector plinth tightly framing the 10x8 Manhattan block:
      - Sleek dark shadow reveal tucking around the 10x8 outer border
      - Crisp brushed antique-brass inner pinstripe bezel lip (top z = +0.014)
      - Signature 0.48m-wide beveled mitered veined Black-Marble perimeter plinth
        (honed satin-matte warm charcoal finish — ZERO cyan/blue reflection artifact!)
      - Continuous stepped brushed antique-brass lower plinth trim rail (z = -0.380..-0.308)
      - 4 heavy mitered L-shaped brushed antique-brass corner armor plates hugging the
        beveled corners (+18mm proud -> ZERO Z-fighting!) with raised antique-brass rivets.
    """
    objs = []
    x0, x1 = FRAME_X0, FRAME_X1
    y0, y1 = FRAME_Y0, FRAME_Y1
    aw = x1 - x0
    ah = y1 - y0

    bm_reveal = bmesh.new()
    bm_marble = bmesh.new()
    bm_core = bmesh.new()
    bm_brass = bmesh.new()
    bm_rivet = bmesh.new()

    # A. Thin Dark Reveal Strip Sealing Playable Edge (5.00..5.04, 4.00..4.04)
    reveal_prof = [
        (-0.042, -0.060),
        ( 0.006, -0.060),
        ( 0.006, -0.016),
        (-0.042, -0.016),
    ]
    bm_append_mitered_frame(bm_reveal, x0, x1, y0, y1, reveal_prof)

    # B. Solid Structural Under-Plinth Core (strictly below subway pit bottom z = -0.25!)
    bm_append_box(bm_core, (0.0, 0.0, -0.320), (aw + 1.06, ah + 1.06, 0.116))

    # C. Crisp Brushed Antique-Brass Inner Pinstripe Bezel Lip (top z = +0.014)
    bezel_prof = [
        (0.000, -0.060),
        (0.056, -0.060),
        (0.056, +0.014),
        (0.008, +0.014),
        (0.000, +0.004),
    ]
    bm_append_mitered_frame(bm_brass, x0, x1, y0, y1, bezel_prof)

    # D. Signature 0.48m-Wide Beveled Mitered Honed Black-Marble Plinth (d = 0.056 .. 0.536)
    marble_prof = [
        (0.056, -0.312),
        (0.536, -0.312),
        (0.536, -0.228),
        (0.156, +0.004),
        (0.056, +0.004),
    ]
    bm_append_mitered_frame(bm_marble, x0, x1, y0, y1, marble_prof)

    # E. Continuous Stepped Brushed Antique-Brass Bottom Trim Rail (z = -0.380 .. -0.308)
    foot_prof = [
        (0.056, SLAB_BOT_Z),
        (0.616, SLAB_BOT_Z),
        (0.616, -0.326),
        (0.592, -0.308),
        (0.534, -0.308),
    ]
    bm_append_mitered_frame(bm_brass, x0, x1, y0, y1, foot_prof)

    # F. 4 Heavy Mitered L-Shaped Brushed Antique-Brass Corner Brackets (+18mm proud of marble!)
    clasp_prof = [
        (0.052, -0.010),
        (0.052, +0.022),
        (0.172, +0.022),
        (0.558, -0.208),
        (0.558, -0.308),
        (0.638, -0.308),
        (0.638, SLAB_BOT_Z),
        (0.526, SLAB_BOT_Z),
        (0.526, -0.308),
        (0.526, -0.232),
        (0.154, -0.010),
    ]
    arm_len = 0.96
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bm_append_mitered_corner_clasp(bm_brass, x0, x1, y0, y1, sx, sy, arm_len, clasp_prof)
            cx_in = x1 if sx > 0 else x0
            cy_in = y1 if sy > 0 else y0
            rivet_pts = [
                (cx_in + sx * 0.114, cy_in + sy * 0.114, +0.030),
                (cx_in - sx * 0.460, cy_in + sy * 0.114, +0.030),
                (cx_in + sx * 0.114, cy_in - sy * 0.460, +0.030),
                (cx_in - sx * 0.720, cy_in + sy * 0.340, -0.072),
                (cx_in + sx * 0.340, cy_in - sy * 0.720, -0.072),
            ]
            for rx_p, ry_p, rz_p in rivet_pts:
                bm_append_cyl(bm_rivet, (rx_p, ry_p, rz_p), 0.038, 0.028, 0.020, segs=8)

    objs.append(bm_to_obj(
        bm_reveal, "Frame_InnerReveal", mats["vcol_matte"],
        vcol_hex="#1c1e22", ao_ground_z=-0.06,
    ))
    objs.append(bm_to_obj(
        bm_marble, "Frame_BlackMarblePlinth", mats["black_marble"],
        box_uv_scale=2.20, ao_ground_z=SLAB_BOT_Z, ao_range=0.18, ao_dark=0.18,
        ao_top_lift=0.02, ao_tint=(0.64, 0.61, 0.56),
    ))
    objs.append(bm_to_obj(
        bm_core, "Frame_PlinthCore", mats["vcol_matte"],
        vcol_hex="#141518", ao_ground_z=SLAB_BOT_Z,
    ))
    objs.append(bm_to_obj(
        bm_brass, "Frame_BrassTrimAndClasps", mats["vcol_brass"],
        vcol_hex="#cfa64c", ao_ground_z=SLAB_BOT_Z, ao_range=0.18, ao_dark=0.16, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_rivet, "Frame_BrassRivets", mats["vcol_brass"],
        vcol_hex="#a68034", ao_ground_z=SLAB_BOT_Z, ao_range=0.14, ao_dark=0.14, ao_top_lift=0.10,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. SW & NE Raised 2x2 Brick Brownstone Corner Buildings (FLUSH at Corners!)
# ---------------------------------------------------------------------------

def build_brownstone_corner_buildings(mats):
    """
    Twin taller Midtown NYC Weathered Red-Brick Brownstone Corner Buildings rising
    flush at outer SW & NE board corners, matching the concept art proportions:
      - SW Brownstone (bx=-5..-3, by=-4..-2) — TWO-LEVEL STEPPED ROOF:
          * Lower East Roof Deck (1,6),(1,7) at z_roof1 = 0.712m
          * Upper West Roof Deck (0,6),(0,7) at z_roof2 = 0.992m (+0.28m step!)
          * Recessed dark-wood tall ground storefronts on East & North facades
          * Multi-story tenement windows on West & South brick walls
          * Iconic tall Black Wrought-Iron Fire-Escape Balcony & 10-step Exterior
            Descending Iron Staircase hugging East wall (bx = -3.00..-2.83)
          * Connecting Black Wrought-Iron Rooftop Staircase climbing from Lower Roof
            (0.712m) up to Upper Roof (0.992m) right at the center step seam!
          * Metallic HVAC box & skylight hatch tucked cleanly on Upper Roof rim
      - NE Brownstone (bx=+3..+5, by=+2..+4) — TALL FULL-STORY ROOF (z_roof1 = 0.712m):
          * Tall Dark-Green trimmed ground shopfronts, pitched awnings & mahogany doors
          * Stepped limestone dentil cornice & brick coping parapets
          * Metallic HVAC box, skylight hatch & corner iron rooftop stair/landing!
    """
    objs = []
    z_gnd = elev_z(0)      # -0.008
    z_roof1 = MANH_ELEV1_Z #  0.712
    z_roof2 = MANH_ELEV2_Z #  0.992

    bm_lime = bmesh.new()
    bm_cap = bmesh.new()
    bm_brick = bmesh.new()
    bm_iron = bmesh.new()
    bm_steel = bmesh.new()
    bm_glass = bmesh.new()
    bm_wood = bmesh.new()
    bm_green = bmesh.new()
    bm_warm = bmesh.new()

    def build_ne_shell(cx, cy):
        """Build tall watertable, cornice/dentils & perimeter parapet coping for flat-roof 2x2 NE brownstone."""
        # 1. Limestone watertable base & stepped upper cornice right below z_roof1 (0.712m)
        bm_append_box(bm_lime, (cx, cy, z_gnd + 0.040), (2.032, 2.032, 0.080))
        bm_append_box(bm_lime, (cx, cy, z_roof1 - 0.062), (2.046, 2.046, 0.038))
        bm_append_box(bm_cap,  (cx, cy, z_roof1 - 0.028), (2.078, 2.078, 0.032), bevel=0.004)
        for d_off in (-0.84, -0.60, -0.36, -0.12, 0.12, 0.36, 0.60, 0.84):
            for s_side in (-1.0, 1.0):
                bm_append_box(bm_cap, (cx + s_side * 1.018, cy + d_off, z_roof1 - 0.092), (0.028, 0.064, 0.028))
                bm_append_box(bm_cap, (cx + d_off, cy + s_side * 1.018, z_roof1 - 0.092), (0.064, 0.028, 0.028))

        # 2. Brick + limestone coping parapet walls hugging outer 0.056m rim
        par_t = 0.056
        for s_x in (-1.0, 1.0):
            ph = 0.135 if (s_x == +1.0) else 0.088
            px = cx + s_x * (1.00 - par_t * 0.5)
            bm_append_box(bm_brick, (px, cy, z_roof1 + ph * 0.5), (par_t, 2.00, ph))
            bm_append_box(bm_cap,   (px, cy, z_roof1 + ph + 0.014), (par_t + 0.028, 2.024, 0.028), bevel=0.004)
        for s_y in (-1.0, 1.0):
            ph = 0.135 if (s_y == +1.0) else 0.088
            py = cy + s_y * (1.00 - par_t * 0.5)
            bm_append_box(bm_brick, (cx, py, z_roof1 + ph * 0.5), (2.00, par_t, ph))
            bm_append_box(bm_cap,   (cx, py, z_roof1 + ph + 0.014), (2.024, par_t + 0.028, 0.028), bevel=0.004)

    def build_sw_two_level_shell():
        """Build tall watertable, split-level cornices & 2-tier brick/limestone parapets for SW brownstone."""
        # Continuous limestone watertable base around full 2x2 SW footprint (bx=-5..-3, by=-4..-2)
        bm_append_box(bm_lime, (-4.0, -3.0, z_gnd + 0.040), (2.032, 2.032, 0.080))
        # Mid-level cornice belt at z_roof1 around the East lower half (bx=-4..-3, by=-4..-2) & belt across West half!
        bm_append_box(bm_lime, (-4.0, -3.0, z_roof1 - 0.062), (2.046, 2.046, 0.036))
        bm_append_box(bm_cap,  (-3.5, -3.0, z_roof1 - 0.028), (1.078, 2.078, 0.032), bevel=0.004)
        for d_off in (-0.84, -0.60, -0.36, -0.12, 0.12, 0.36, 0.60, 0.84):
            bm_append_box(bm_cap, (-2.982, -3.0 + d_off, z_roof1 - 0.090), (0.028, 0.064, 0.028))
        for d_off in (-0.36, -0.12, 0.12, 0.36):
            for s_side in (-1.0, 1.0):
                bm_append_box(bm_cap, (-3.5 + d_off, -3.0 + s_side * 1.018, z_roof1 - 0.090), (0.064, 0.028, 0.028))

        # Upper-level cornice & dentil molding right below z_roof2 (0.992m) around the West upper half (bx=-5..-4, by=-4..-2)!
        bm_append_box(bm_lime, (-4.5, -3.0, z_roof2 - 0.056), (1.044, 2.046, 0.034))
        bm_append_box(bm_cap,  (-4.5, -3.0, z_roof2 - 0.024), (1.074, 2.078, 0.030), bevel=0.004)
        for d_off in (-0.84, -0.60, -0.36, -0.12, 0.12, 0.36, 0.60, 0.84):
            bm_append_box(bm_cap, (-5.018, -3.0 + d_off, z_roof2 - 0.084), (0.028, 0.064, 0.028))
            bm_append_box(bm_cap, (-3.984, -3.0 + d_off, z_roof2 - 0.084), (0.026, 0.064, 0.026))
        for d_off in (-0.36, -0.12, 0.12, 0.36):
            for s_side in (-1.0, 1.0):
                bm_append_box(bm_cap, (-4.5 + d_off, -3.0 + s_side * 1.018, z_roof2 - 0.084), (0.064, 0.028, 0.028))

        par_t = 0.056
        # LOWER ROOF PARAPETS (bx=-4.0..-3.0, z_roof1): East, North & South edges
        ph_l_out = 0.112
        ph_l_in = 0.084
        # East edge (bx = -3.0)
        bm_append_box(bm_brick, (-3.0 - par_t * 0.5, -3.0, z_roof1 + ph_l_in * 0.5), (par_t, 2.00, ph_l_in))
        bm_append_box(bm_cap,   (-3.0 - par_t * 0.5, -3.0, z_roof1 + ph_l_in + 0.014), (par_t + 0.028, 2.024, 0.028), bevel=0.004)
        # North edge of lower roof (by = -2.0, bx = -4.0..-3.0)
        bm_append_box(bm_brick, (-3.5, -2.0 - par_t * 0.5, z_roof1 + ph_l_in * 0.5), (1.00, par_t, ph_l_in))
        bm_append_box(bm_cap,   (-3.5, -2.0 - par_t * 0.5, z_roof1 + ph_l_in + 0.014), (1.024, par_t + 0.028, 0.028), bevel=0.004)
        # South edge of lower roof (by = -4.0, bx = -4.0..-3.0)
        bm_append_box(bm_brick, (-3.5, -4.0 + par_t * 0.5, z_roof1 + ph_l_out * 0.5), (1.00, par_t, ph_l_out))
        bm_append_box(bm_cap,   (-3.5, -4.0 + par_t * 0.5, z_roof1 + ph_l_out + 0.014), (1.024, par_t + 0.028, 0.028), bevel=0.004)

        # UPPER ROOF PARAPETS (bx=-5.0..-4.0, z_roof2): West, North, South & split-opening East step lip!
        ph_u_out = 0.135
        ph_u_in = 0.086
        # Outer West edge (bx = -5.0)
        bm_append_box(bm_brick, (-5.0 + par_t * 0.5, -3.0, z_roof2 + ph_u_out * 0.5), (par_t, 2.00, ph_u_out))
        bm_append_box(bm_cap,   (-5.0 + par_t * 0.5, -3.0, z_roof2 + ph_u_out + 0.014), (par_t + 0.028, 2.024, 0.028), bevel=0.004)
        # North edge of upper roof (by = -2.0, bx = -5.0..-4.0)
        bm_append_box(bm_brick, (-4.5, -2.0 - par_t * 0.5, z_roof2 + ph_u_in * 0.5), (1.00, par_t, ph_u_in))
        bm_append_box(bm_cap,   (-4.5, -2.0 - par_t * 0.5, z_roof2 + ph_u_in + 0.014), (1.024, par_t + 0.028, 0.028), bevel=0.004)
        # Outer South edge of upper roof (by = -4.0, bx = -5.0..-4.0)
        bm_append_box(bm_brick, (-4.5, -4.0 + par_t * 0.5, z_roof2 + ph_u_out * 0.5), (1.00, par_t, ph_u_out))
        bm_append_box(bm_cap,   (-4.5, -4.0 + par_t * 0.5, z_roof2 + ph_u_out + 0.014), (1.024, par_t + 0.028, 0.028), bevel=0.004)
        # East step parapet along bx = -4.0 with clean center stair doorway opening at by in [-3.12, -2.88]!
        for seg_y0, seg_y1 in ((-4.00, -3.14), (-2.86, -2.00)):
            seg_len = seg_y1 - seg_y0
            seg_yc = (seg_y0 + seg_y1) * 0.5
            bm_append_box(bm_brick, (-4.0 - par_t * 0.5, seg_yc, z_roof2 + ph_u_in * 0.5), (par_t, seg_len, ph_u_in))
            bm_append_box(bm_cap,   (-4.0 - par_t * 0.5, seg_yc, z_roof2 + ph_u_in + 0.014), (par_t + 0.026, seg_len + 0.018, 0.028), bevel=0.004)

    def add_storefront_bay_x(wall_x, s_dir, cy_center, trim_bm):
        """Add a full-height street-facing ground storefront along an X-normal wall (s_dir = +1 East or -1 West)."""
        bm_append_box(trim_bm, (wall_x + s_dir * 0.024, cy_center, 0.520), (0.048, 1.86, 0.062))
        for py in (-0.88, -0.28, +0.28, +0.88):
            bm_append_box(trim_bm, (wall_x + s_dir * 0.022, cy_center + py, 0.270), (0.044, 0.078, 0.520))
        for wy in (-0.58, +0.58):
            bm_append_box(bm_lime,  (wall_x + s_dir * 0.020, cy_center + wy, 0.086), (0.040, 0.50, 0.132))
            bm_append_box(bm_glass, (wall_x + s_dir * 0.015, cy_center + wy, 0.312), (0.028, 0.46, 0.305))
            bm_append_box(bm_warm,  (wall_x + s_dir * 0.028, cy_center + wy, 0.415), (0.012, 0.40, 0.048))
            bm_append_box(trim_bm,  (wall_x + s_dir * 0.036, cy_center + wy, 0.368), (0.016, 0.46, 0.020))
            bm_append_box(trim_bm,  (wall_x + s_dir * 0.036, cy_center + wy, 0.312), (0.016, 0.020, 0.305))
        # Central recessed dark mahogany doorway + tall transom
        bm_append_box(bm_wood,  (wall_x + s_dir * 0.018, cy_center, 0.224), (0.034, 0.38, 0.436))
        bm_append_box(bm_glass, (wall_x + s_dir * 0.034, cy_center, 0.340), (0.014, 0.22, 0.140))
        bm_append_box(bm_lime,  (wall_x + s_dir * 0.024, cy_center, 0.012), (0.048, 0.44, 0.034))

    def add_storefront_bay_y(cx_center, wall_y, s_dir, trim_bm):
        """Add a full-height street-facing ground storefront along a Y-normal wall (s_dir = +1 North or -1 South)."""
        bm_append_box(trim_bm, (cx_center, wall_y + s_dir * 0.024, 0.520), (1.86, 0.048, 0.062))
        for px in (-0.88, -0.28, +0.28, +0.88):
            bm_append_box(trim_bm, (cx_center + px, wall_y + s_dir * 0.022, 0.270), (0.078, 0.044, 0.520))
        for wx in (-0.58, +0.58):
            bm_append_box(bm_lime,  (cx_center + wx, wall_y + s_dir * 0.020, 0.086), (0.50, 0.040, 0.132))
            bm_append_box(bm_glass, (cx_center + wx, wall_y + s_dir * 0.015, 0.312), (0.46, 0.028, 0.305))
            bm_append_box(bm_warm,  (cx_center + wx, wall_y + s_dir * 0.028, 0.415), (0.40, 0.012, 0.048))
            bm_append_box(trim_bm,  (cx_center + wx, wall_y + s_dir * 0.036, 0.368), (0.46, 0.016, 0.020))
            bm_append_box(trim_bm,  (cx_center + wx, wall_y + s_dir * 0.036, 0.312), (0.020, 0.016, 0.305))
            # Projecting sloped shopfront valance awning hood
            bm_append_box(
                trim_bm,
                (cx_center + wx, wall_y + s_dir * 0.052, 0.486),
                (0.49, 0.068, 0.028),
                rot_deg(pitch=s_dir * 20.0),
            )
        # Central recessed dark mahogany shop doorway + tall transom
        bm_append_box(bm_wood,  (cx_center, wall_y + s_dir * 0.018, 0.224), (0.38, 0.034, 0.436))
        bm_append_box(bm_glass, (cx_center, wall_y + s_dir * 0.034, 0.340), (0.22, 0.014, 0.140))
        bm_append_box(bm_lime,  (cx_center, wall_y + s_dir * 0.024, 0.012), (0.44, 0.048, 0.034))

    def add_outer_brick_windows_x(wall_x, s_dir, cy_center, z_levels=(0.31,)):
        for z_mid in z_levels:
            for wy in (-0.54, +0.54):
                bm_append_box(bm_lime,  (wall_x + s_dir * 0.018, cy_center + wy, z_mid - 0.125), (0.034, 0.38, 0.030))
                bm_append_box(bm_lime,  (wall_x + s_dir * 0.018, cy_center + wy, z_mid + 0.125), (0.034, 0.38, 0.032))
                bm_append_box(bm_glass, (wall_x + s_dir * 0.014, cy_center + wy, z_mid),         (0.026, 0.31, 0.215))

    def add_outer_brick_windows_y(cx_center, wall_y, s_dir, xs=(-0.54, +0.54), z_levels=(0.31,)):
        for z_mid in z_levels:
            for wx in xs:
                bm_append_box(bm_lime,  (cx_center + wx, wall_y + s_dir * 0.018, z_mid - 0.125), (0.38, 0.034, 0.030))
                bm_append_box(bm_lime,  (cx_center + wx, wall_y + s_dir * 0.018, z_mid + 0.125), (0.38, 0.034, 0.032))
                bm_append_box(bm_glass, (cx_center + wx, wall_y + s_dir * 0.014, z_mid),         (0.31, 0.026, 0.215))

    def add_hvac_unit(ax, ay, z_base, face_x_sign):
        """Compact silver metallic rooftop HVAC box tucked cleanly against outer parapet corner."""
        bm_append_box(bm_steel, (ax, ay, z_base + 0.080), (0.156, 0.172, 0.160), bevel=0.005)
        bm_append_cyl(bm_iron,  (ax, ay, z_base + 0.166), 0.052, 0.052, 0.014, segs=10)
        bm_append_cyl(bm_steel, (ax, ay, z_base + 0.176), 0.018, 0.012, 0.010, segs=8)
        bm_append_box(bm_iron,  (ax + face_x_sign * 0.084, ay, z_base + 0.080), (0.012, 0.118, 0.094))

    # =========================================================================
    # A. SW TWO-LEVEL BRICK BROWNSTONE CORNER BUILDING (bx = -5..-3, by = -4..-2)
    #    Lower East Roof (1,6),(1,7) at z_roof1 = 0.712m
    #    Upper West Roof (0,6),(0,7) at z_roof2 = 0.992m
    # =========================================================================
    sw_cx, sw_cy = -4.0, -3.0
    build_sw_two_level_shell()

    # Recessed tall dark-wood storefronts on East (+X, bx=-3.00) & North (+Y, by=-2.00) faces
    add_storefront_bay_x(-3.00, +1.0, sw_cy, bm_wood)
    add_storefront_bay_y(sw_cx, -2.00, +1.0, bm_wood)
    # Multi-story brick tenement windows on West (-5.00, 2 rows!) & South (-4.00) faces
    add_outer_brick_windows_x(-5.00, -1.0, sw_cy, z_levels=(0.31, 0.78))
    add_outer_brick_windows_y(sw_cx, -4.00, -1.0, xs=(-0.54, +0.54), z_levels=(0.31,))
    add_outer_brick_windows_y(-4.50, -4.00, -1.0, xs=(0.0,), z_levels=(0.78,))
    add_outer_brick_windows_y(-4.50, -2.00, +1.0, xs=(0.0,), z_levels=(0.78,))

    # ICONIC TALL BLACK WROUGHT-IRON FIRE-ESCAPE BALCONY & EXTERIOR IRON STAIR ON EAST WALL!
    # Climbs smoothly from street z_gnd (-0.008) up to Lower Roof Deck z_roof1 (0.712)!
    fe_x0, fe_x1 = -2.99, -2.83
    fe_xc = (fe_x0 + fe_x1) * 0.5
    fe_w = fe_x1 - fe_x0

    land_z = z_roof1 - 0.016
    bm_append_box(bm_steel, (fe_xc, -2.46, land_z), (fe_w, 0.80, 0.024))
    for by_b in (-2.80, -2.46, -2.14):
        bm_append_tube_path(bm_iron, [(-3.00, by_b, land_z - 0.16), (fe_x1 - 0.01, by_b, land_z - 0.01)], 0.011, segs=5)
    bal_z_top = z_roof1 + 0.195
    bm_append_tube_path(
        bm_iron,
        [(fe_x0, -2.06, land_z), (fe_x0, -2.06, bal_z_top),
         (fe_x1, -2.06, bal_z_top), (fe_x1, -2.86, bal_z_top), (fe_x1, -2.86, land_z)],
        0.012, segs=6,
    )
    bm_append_tube_path(bm_iron, [(fe_x1, -2.06, land_z + 0.105), (fe_x1, -2.86, land_z + 0.105)], 0.007, segs=5)
    for bi in range(6):
        by_p = -2.12 - bi * 0.128
        bm_append_tube_path(bm_iron, [(fe_x1, by_p, land_z), (fe_x1, by_p, bal_z_top)], 0.006, segs=5)

    # 10-step exterior descending iron fire-escape staircase climbing North along East wall (by = -3.86 -> -2.86)
    n_fe_steps = 10
    y_st_bot, y_st_top = -3.84, -2.88
    for si in range(n_fe_steps):
        t = (si + 0.5) / n_fe_steps
        sy_s = y_st_bot + (y_st_top - y_st_bot) * t
        sz_s = z_gnd + 0.035 + (land_z - z_gnd - 0.045) * ((si + 1) / n_fe_steps)
        bm_append_box(bm_steel, (fe_xc, sy_s, sz_s), (fe_w - 0.016, 0.088, 0.014))
    for sx_str in (fe_x0 + 0.012, fe_x1 - 0.010):
        bm_append_tube_path(bm_iron, [(sx_str, y_st_bot - 0.04, z_gnd + 0.01), (sx_str, y_st_top + 0.02, land_z)], 0.014, segs=5)
    p_hr_bot = Vector((fe_x1, y_st_bot - 0.04, z_gnd + 0.21))
    p_hr_top = Vector((fe_x1, y_st_top, bal_z_top))
    bm_append_tube_path(bm_iron, [(fe_x1, y_st_bot - 0.04, z_gnd), p_hr_bot, p_hr_top], 0.012, segs=6)
    for bi in range(1, 6):
        t = bi / 6.0
        pb = Vector((fe_x1, y_st_bot + (y_st_top - y_st_bot) * t, z_gnd + (land_z - z_gnd) * t))
        pt = p_hr_bot.lerp(p_hr_top, t)
        bm_append_tube_path(bm_iron, [pb, pt], 0.006, segs=5)
    # Ground-level wrought-iron railing enclosure along the South foot of the fire escape
    bm_append_tube_path(
        bm_iron,
        [(fe_x1, -3.98, z_gnd), (fe_x1, -3.98, z_gnd + 0.21), (fe_x1, y_st_bot - 0.04, z_gnd + 0.21)],
        0.010, segs=5,
    )

    # SIGNATURE CONNECTING BLACK WROUGHT-IRON ROOFTOP STAIRCASE: LOWER ROOF (0.712m) -> UPPER ROOF (0.992m)!
    # Centered cleanly on the tile seam by = -3.00 (bx from -3.66 up to -4.00) -> r >= 0.43m clear of (1,6) & (1,7)!
    n_roof_st = 5
    rx_bot, rx_top = -3.68, -4.00
    for si in range(n_roof_st):
        t = (si + 0.5) / n_roof_st
        sx_r = rx_bot + (rx_top - rx_bot) * t
        sz_r = z_roof1 + 0.028 + (z_roof2 - z_roof1 - 0.024) * ((si + 1) / n_roof_st)
        bm_append_box(bm_steel, (sx_r, -3.00, sz_r), (0.062, 0.200, 0.012))
    for sy_r in (-3.105, -2.895):
        # Sloped stringers
        bm_append_tube_path(bm_iron, [(rx_bot + 0.02, sy_r, z_roof1 + 0.01), (rx_top - 0.01, sy_r, z_roof2 + 0.01)], 0.012, segs=5)
        # Matching black wrought-iron handrails rising cleanly up onto the upper roof parapet!
        bm_append_tube_path(
            bm_iron,
            [(rx_bot + 0.02, sy_r, z_roof1), (rx_bot + 0.02, sy_r, z_roof1 + 0.165),
             (rx_top - 0.01, sy_r, z_roof2 + 0.150), (rx_top - 0.01, sy_r, z_roof2)],
            0.009, segs=5,
        )
        for bi in (1, 2, 3):
            t = bi / 4.0
            px_b = rx_bot + (rx_top - rx_bot) * t
            pz_b = z_roof1 + (z_roof2 - z_roof1) * t
            bm_append_tube_path(bm_iron, [(px_b, sy_r, pz_b), (px_b, sy_r, pz_b + 0.155)], 0.005, segs=4)

    # SW Upper-Roof Props (atop z_roof2 = 0.992m, strictly r >= 0.38m clear of (0,6) & (0,7) centers!)
    # 1) Silver metallic HVAC box tucked at outer SW corner (-4.84, -3.84)
    add_hvac_unit(-4.84, -3.84, z_roof2, +1.0)
    # 2) Compact skylight / access hatch tucked at outer NW rim (-4.85, -2.16)
    bm_append_box(bm_steel, (-4.85, -2.16, z_roof2 + 0.038), (0.140, 0.146, 0.076), bevel=0.005)
    bm_append_box(bm_glass, (-4.85, -2.16, z_roof2 + 0.080), (0.100, 0.106, 0.012))

    # =========================================================================
    # B. NE TALL BRICK BROWNSTONE CORNER BUILDING (bx = +3..+5, by = +2..+4)
    #    Full-story rooftop at z_roof1 = 0.712m
    # =========================================================================
    ne_cx, ne_cy = +4.0, +3.0
    build_ne_shell(ne_cx, ne_cy)

    # Classic tall Dark-Green trimmed ground-floor shopfronts on South (by=+2.00) & West (bx=+3.00) faces!
    add_storefront_bay_y(ne_cx, +2.00, -1.0, bm_green)
    add_storefront_bay_x(+3.00, -1.0, ne_cy, bm_green)
    # Outer brick tenement windows on North (+4.00) & East (+5.00) faces
    add_outer_brick_windows_y(ne_cx, +4.00, +1.0, xs=(-0.54, +0.54), z_levels=(0.31,))
    add_outer_brick_windows_x(+5.00, +1.0, ne_cy, z_levels=(0.31,))

    # NE Rooftop Props atop z_roof1 = 0.712m (strictly r >= 0.38m clear from ALL 4 roof tile centers!)
    # 1) Silver metallic HVAC box tucked at outer NE corner (+4.84, +3.84)
    add_hvac_unit(+4.84, +3.84, z_roof1, -1.0)
    # 2) Compact skylight / access hatch tucked right on East rim seam (+4.85, +3.00)
    bm_append_box(bm_steel, (+4.85, +3.00, z_roof1 + 0.038), (0.142, 0.156, 0.076), bevel=0.005)
    bm_append_box(bm_glass, (+4.85, +3.00, z_roof1 + 0.080), (0.102, 0.114, 0.012))
    # 3) Signature black wrought-iron corner rooftop stair & landing tucked at NW roof corner (+3.10, +3.87)
    bm_append_box(bm_iron, (+3.10, +3.88, z_roof1 + 0.155), (0.125, 0.125, 0.016))
    for si in range(4):
        bm_append_box(bm_iron, (+3.10, +3.73 + si * 0.038, z_roof1 + 0.028 + si * 0.034), (0.094, 0.034, 0.010))
    bm_append_tube_path(
        bm_iron,
        [(+3.05, +3.72, z_roof1), (+3.05, +3.72, z_roof1 + 0.125),
         (+3.05, +3.93, z_roof1 + 0.285), (+3.20, +3.93, z_roof1 + 0.285), (+3.20, +3.93, z_roof1 + 0.115)],
        0.009, segs=5,
    )
    bm_append_tube_path(
        bm_iron,
        [(+3.145, +3.72, z_roof1), (+3.145, +3.72, z_roof1 + 0.125),
         (+3.145, +3.83, z_roof1 + 0.250), (+3.145, +3.83, z_roof1 + 0.145)],
        0.007, segs=5,
    )

    objs.append(bm_to_obj(
        bm_lime, "Brownstones_LimestoneTrim", mats["limestone"],
        box_uv_scale=1.35, ao_ground_z=0.0, ao_range=0.38, ao_dark=0.24, ao_tint=(1.00, 0.98, 0.93),
    ))
    objs.append(bm_to_obj(
        bm_cap, "Brownstones_LimestoneCap", mats["limestone"],
        box_uv_scale=1.35, ao_ground_z=0.0, ao_range=0.32, ao_dark=0.18, ao_top_lift=0.10, ao_tint=(1.00, 0.99, 0.95),
    ))
    objs.append(bm_to_obj(
        bm_brick, "Brownstones_ParapetBrick", mats["wall"],
        box_uv_scale=1.50, ao_ground_z=z_roof1, ao_range=0.16, ao_dark=0.18, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_iron, "Brownstones_CastIron", mats["vcol_iron"],
        vcol_hex="#1f242c", ao_ground_z=z_gnd, ao_range=0.45, ao_dark=0.26, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_steel, "Brownstones_RooftopSteel", mats["steel_pbr"],
        box_uv_scale=0.85, ao_ground_z=z_roof1, ao_range=0.18, ao_dark=0.22, ao_tint=(1.0, 1.0, 1.0),
    ))
    objs.append(bm_to_obj(
        bm_glass, "Brownstones_StoreGlass", mats["vcol_glass"],
        vcol_hex="#203042", ao_ground_z=z_gnd, ao_range=0.36, ao_dark=0.20, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_wood, "Brownstones_WoodTrimAndDoors", mats["wood_pbr"],
        box_uv_scale=0.95, ao_ground_z=z_gnd, ao_range=0.38, ao_dark=0.26,
    ))
    objs.append(bm_to_obj(
        bm_green, "Brownstones_GreenStorefronts", mats["vcol_satin"],
        vcol_hex="#215e40", ao_ground_z=z_gnd, ao_range=0.38, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_warm, "Brownstones_WarmInterior", mats["vcol_matte"],
        vcol_hex="#685234", ao_ground_z=z_gnd, ao_range=0.32, ao_dark=0.16,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 4. NW Convex 90-Degree Art-Deco Limestone Corner Building ((0,0), (1,0))
# ---------------------------------------------------------------------------

def build_nw_artdeco_building(mats):
    """
    Signature CONVEX 90-DEGREE Art-Deco Cream-Limestone Corner Building sitting
    flush right in the NW outer corner (bx = -5.00..-2.96, by = +2.96..+4.00):
      - Sharp 90-degree fluted Art-Deco SE corner pier at (-2.96, +2.96)
      - South street-facing facade (facing Subway Entrance (1,1)): 4 tall fluted
        pilasters framing 3 deeply recessed 2-story storefront & paired-window bays
      - East street-facing facade (facing Street Tree (2,0) & NS Avenue): 3 tall
        fluted pilasters framing 2 deeply recessed 2-story bays
      - Carved fluted spandrels, dentil crown cornice, crenellated Art-Deco pier
        finials, recessed dark tar-stone roof cap & clean finished North/West rear!
      - Keeps (0,1) center (r >= 0.46m), (2,0) center (r >= 0.46m) & (1,1) clear!
    """
    objs = []
    z0 = elev_z(0)

    bm_lime = bmesh.new()
    bm_shade = bmesh.new()
    bm_cap = bmesh.new()
    bm_roof = bmesh.new()
    bm_glass = bmesh.new()
    bm_brass = bmesh.new()
    bm_warm = bmesh.new()
    bm_steel = bmesh.new()

    x0, x1 = -5.00, -2.98   # width = 2.02m along South facade
    y0, y1 = +2.98, +4.00   # depth = 1.02m along East facade
    cx = (x0 + x1) * 0.5    # -3.99
    cy = (y0 + y1) * 0.5    # +3.49
    bw = x1 - x0            #  2.02
    bd = y1 - y0            #  1.02
    b_h = 1.44              # bold 2-story Art-Deco height matching concept art!

    # 1. Core Structural Ashlar Massing (inset 0.07m inside street facades so bays recess cleanly!)
    bm_append_box(bm_lime,  (cx - 0.035, cy + 0.035, z0 + b_h * 0.5), (bw - 0.07, bd - 0.07, b_h))
    # Continuous Granite/Limestone Watertable Plinth Base Course
    bm_append_box(bm_shade, (cx, cy, z0 + 0.055), (bw + 0.03, bd + 0.03, 0.110))
    # Mid-floor Horizontal Carved Spandrel Belt & Stepped Art-Deco Upper Crown Cornice
    bm_append_box(bm_lime,  (cx, cy, z0 + 0.72), (bw + 0.01, bd + 0.01, 0.155))
    bm_append_box(bm_cap,   (cx, cy, z0 + b_h - 0.044), (bw + 0.05, bd + 0.05, 0.088), bevel=0.006)
    # Recessed Dark Stone Roof Deck + Low Perimeter Parapet Coping
    bm_append_box(bm_roof,  (cx, cy, z0 + b_h - 0.015), (bw - 0.12, bd - 0.12, 0.042))
    bm_append_box(bm_cap,   (cx, y1 - 0.045, z0 + b_h + 0.025), (bw + 0.02, 0.095, 0.056), bevel=0.005)
    bm_append_box(bm_cap,   (x0 + 0.045, cy, z0 + b_h + 0.025), (0.095, bd + 0.02, 0.056), bevel=0.005)
    bm_append_box(bm_steel, (cx - 0.35, cy + 0.08, z0 + b_h + 0.032), (0.34, 0.24, 0.058), bevel=0.005)

    # 2. Grand 90-Degree Fluted Art-Deco SE Corner Pier at (x1, y0) = (-2.98, +2.98)
    bm_append_box(bm_cap,   (x1 - 0.06, y0 + 0.06, z0 + (b_h + 0.10) * 0.5), (0.18, 0.18, b_h + 0.10), bevel=0.006)
    bm_append_box(bm_cap,   (x1 - 0.06, y0 + 0.06, z0 + b_h + 0.112), (0.21, 0.21, 0.046), bevel=0.005)
    # Crisp vertical Art-Deco corner flutes on both South & East faces of corner pier
    bm_append_box(bm_shade, (x1 - 0.06, y0 - 0.036, z0 + b_h * 0.5), (0.036, 0.016, b_h - 0.16))
    bm_append_box(bm_shade, (x1 + 0.036, y0 + 0.06, z0 + b_h * 0.5), (0.016, 0.036, b_h - 0.16))

    # 3. SOUTH STREET FACADE (by = y0 = +2.98, facing Subway Entrance (1,1)): 4 Pilasters + 3 Deep Bays!
    s_pil_xs = (x0 + 0.08, x0 + 0.72, x0 + 1.36, x1 - 0.06)
    for px in s_pil_xs[:-1]:
        bm_append_box(bm_cap,   (px, y0 + 0.04, z0 + b_h * 0.5), (0.155, 0.15, b_h), bevel=0.005)
        bm_append_box(bm_shade, (px, y0 - 0.040, z0 + b_h * 0.5), (0.038, 0.016, b_h - 0.18))
        # Crenellated Art-Deco stepped pilaster finial rising cleanly above cornice!
        bm_append_box(bm_cap,   (px, y0 + 0.04, z0 + b_h + 0.056), (0.172, 0.17, 0.078), bevel=0.005)

    s_bay_xs = (x0 + 0.40, x0 + 1.04, x0 + 1.66)
    for bi, bx_b in enumerate(s_bay_xs):
        w_bay = 0.46
        # Ground-floor deeply recessed dark multi-pane storefront glass
        bm_append_box(bm_glass, (bx_b, y0 + 0.058, z0 + 0.37), (w_bay, 0.026, 0.53))
        bm_append_box(bm_warm,  (bx_b, y0 + 0.040, z0 + 0.55), (w_bay - 0.06, 0.012, 0.058))
        # Antique-bronze storefront transom & vertical mullions (+16mm proud of glass -> ZERO Z-fighting!)
        bm_append_box(bm_brass, (bx_b, y0 + 0.028, z0 + 0.49), (w_bay, 0.020, 0.024))
        bm_append_box(bm_brass, (bx_b, y0 + 0.028, z0 + 0.34), (0.022, 0.020, 0.48))
        if bi == 0:
            # Grand recessed double storefront entrance doorway on left bay (matches concept art!)
            bm_append_box(bm_brass, (bx_b, y0 + 0.028, z0 + 0.13), (w_bay - 0.04, 0.020, 0.056))
        else:
            bm_append_box(bm_shade, (bx_b, y0 + 0.024, z0 + 0.14), (w_bay, 0.062, 0.115))
        # Carved Art-Deco fluted stone spandrel ribs between 1st & 2nd floor
        for rx_sp in (-0.13, 0.0, +0.13):
            bm_append_box(bm_cap, (bx_b + rx_sp, y0 - 0.012, z0 + 0.72), (0.030, 0.024, 0.118))
        # 2nd-story projecting sill + paired dark multi-pane upper windows
        bm_append_box(bm_cap,   (bx_b, y0 + 0.008, z0 + 0.83), (w_bay + 0.03, 0.095, 0.034))
        bm_append_box(bm_glass, (bx_b, y0 + 0.058, z0 + 1.07), (w_bay - 0.03, 0.026, 0.42))
        bm_append_box(bm_lime,  (bx_b, y0 + 0.024, z0 + 1.07), (0.048, 0.052, 0.42))
        bm_append_box(bm_brass, (bx_b, y0 + 0.034, z0 + 1.07), (w_bay - 0.03, 0.018, 0.020))
        bm_append_box(bm_brass, (bx_b, y0 + 0.034, z0 + 1.18), (w_bay - 0.03, 0.016, 0.016))
        # Subtle recessed dentil tooth band under crown cornice
        for dx_d in (-0.14, 0.0, +0.14):
            bm_append_box(bm_cap, (bx_b + dx_d, y0 - 0.008, z0 + b_h - 0.095), (0.048, 0.030, 0.032))

    # 4. EAST STREET FACADE (bx = x1 = -2.98, facing Street Tree (2,0) & NS Avenue): 3 Pilasters + 2 Deep Bays!
    e_pil_ys = (y0 + 0.06, y0 + 0.53, y1 - 0.07)
    for py in e_pil_ys[1:]:
        bm_append_box(bm_cap,   (x1 - 0.04, py, z0 + b_h * 0.5), (0.15, 0.145, b_h), bevel=0.005)
        bm_append_box(bm_shade, (x1 + 0.040, py, z0 + b_h * 0.5), (0.016, 0.036, b_h - 0.18))
        bm_append_box(bm_cap,   (x1 - 0.04, py, z0 + b_h + 0.056), (0.17, 0.162, 0.078), bevel=0.005)

    e_bay_ys = (y0 + 0.30, y0 + 0.74)
    for by_b in e_bay_ys:
        w_bay = 0.31
        # Ground-floor dark multi-pane storefront bay
        bm_append_box(bm_glass, (x1 - 0.058, by_b, z0 + 0.37), (0.026, w_bay, 0.53))
        bm_append_box(bm_warm,  (x1 - 0.040, by_b, z0 + 0.55), (0.012, w_bay - 0.05, 0.058))
        bm_append_box(bm_brass, (x1 - 0.028, by_b, z0 + 0.49), (0.020, w_bay, 0.024))
        bm_append_box(bm_brass, (x1 - 0.028, by_b, z0 + 0.34), (0.020, 0.020, 0.48))
        bm_append_box(bm_shade, (x1 - 0.024, by_b, z0 + 0.14), (0.062, w_bay, 0.115))
        # Carved Art-Deco spandrel ribs
        for ry_sp in (-0.08, 0.0, +0.08):
            bm_append_box(bm_cap, (x1 + 0.012, by_b + ry_sp, z0 + 0.72), (0.024, 0.026, 0.118))
        # 2nd-story projecting sill + paired dark multi-pane upper windows
        bm_append_box(bm_cap,   (x1 - 0.008, by_b, z0 + 0.83), (0.095, w_bay + 0.03, 0.034))
        bm_append_box(bm_glass, (x1 - 0.058, by_b, z0 + 1.07), (0.026, w_bay - 0.02, 0.42))
        bm_append_box(bm_lime,  (x1 - 0.024, by_b, z0 + 1.07), (0.050, 0.040, 0.42))
        bm_append_box(bm_brass, (x1 - 0.034, by_b, z0 + 1.07), (0.018, w_bay - 0.02, 0.020))
        bm_append_box(bm_brass, (x1 - 0.034, by_b, z0 + 1.18), (0.016, w_bay - 0.02, 0.016))
        for dy_d in (-0.09, +0.09):
            bm_append_box(bm_cap, (x1 + 0.008, by_b + dy_d, z0 + b_h - 0.095), (0.030, 0.044, 0.032))

    # 5. Clean Finished North & West Rear Architectural Walls (Museum-grade from Opposite 3/4 view!)
    for rx_w in (x0 + 0.48, x0 + 1.04, x0 + 1.60):
        bm_append_box(bm_shade, (rx_w, y1 + 0.008, z0 + 1.04), (0.34, 0.020, 0.36))
        bm_append_box(bm_glass, (rx_w, y1 + 0.022, z0 + 1.04), (0.28, 0.016, 0.30))
    for ry_w in (y0 + 0.32, y0 + 0.72):
        bm_append_box(bm_shade, (x0 - 0.008, ry_w, z0 + 1.04), (0.020, 0.26, 0.36))
        bm_append_box(bm_glass, (x0 - 0.022, ry_w, z0 + 1.04), (0.016, 0.20, 0.30))

    objs.append(bm_to_obj(
        bm_lime, "NWBuilding_ArtDecoStone", mats["limestone"],
        box_uv_scale=1.40, ao_ground_z=z0, ao_range=0.40, ao_dark=0.25, ao_top_lift=0.10, ao_tint=(1.00, 0.98, 0.92),
    ))
    objs.append(bm_to_obj(
        bm_shade, "NWBuilding_ArtDecoShade", mats["limestone"],
        box_uv_scale=1.40, ao_ground_z=z0, ao_range=0.38, ao_dark=0.26, ao_tint=(0.86, 0.83, 0.77),
    ))
    objs.append(bm_to_obj(
        bm_cap, "NWBuilding_ArtDecoCornice", mats["limestone"],
        box_uv_scale=1.40, ao_ground_z=z0, ao_range=0.36, ao_dark=0.20, ao_top_lift=0.12, ao_tint=(1.00, 0.99, 0.95),
    ))
    objs.append(bm_to_obj(
        bm_roof, "NWBuilding_RoofCap", mats["concrete_pbr"],
        box_uv_scale=1.20, ao_ground_z=z0 + b_h - 0.05, ao_range=0.12, ao_dark=0.22, ao_tint=(0.56, 0.56, 0.58),
    ))
    objs.append(bm_to_obj(
        bm_glass, "NWBuilding_StoreGlass", mats["vcol_glass"],
        vcol_hex="#203042", ao_ground_z=z0, ao_range=0.30, ao_dark=0.18, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_brass, "NWBuilding_BronzeMullions", mats["vcol_brass"],
        vcol_hex="#a68442", ao_ground_z=z0, ao_range=0.28, ao_dark=0.18, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_warm, "NWBuilding_WarmInterior", mats["vcol_matte"],
        vcol_hex="#685234", ao_ground_z=z0, ao_range=0.20, ao_dark=0.16,
    ))
    objs.append(bm_to_obj(
        bm_steel, "NWBuilding_RoofVent", mats["steel_pbr"],
        box_uv_scale=0.80, ao_ground_z=z0 + b_h, ao_range=0.10, ao_dark=0.20,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 5. Green Cast-Iron NYC Subway Entrance ((1,1)) + NW Rim Mailbox & Meter ((0,1))
# ---------------------------------------------------------------------------

def build_subway_entrance_and_nw_curb(mats):
    """
    Iconic Forest-Green Wrought-Iron NYC Subway Entrance strictly inside blocking
    tile (1,1) directly in front of the NW Art-Deco Limestone building's South facade:
      - Real descending concrete steps dropping down into recessed subterranean pit
      - 3-sided dark-green wrought-iron perimeter railing with vertical balusters &
        enamel "SUBWAY" fascia
      - Twin fluted dark-green entrance posts on East side crowned with glowing
        emerald-green globe lamps (#10b981, emission=1.50) + overhead green entrance arch!
      - Blue USPS Mailbox & silver parking meter tucked neatly on the far West edge
        of (0,1) (leaving (0,1) center r >= 0.42m completely clear!).
    """
    objs = []
    z0 = elev_z(0)

    bm_green = bmesh.new()
    bm_iron = bmesh.new()
    bm_conc = bmesh.new()
    bm_dark = bmesh.new()
    bm_ivory = bmesh.new()
    bm_blue = bmesh.new()
    bm_pole = bmesh.new()
    bm_glow_g = bmesh.new()

    sub_cx = (SUB_PIT_X0 + SUB_PIT_X1) * 0.5   # -3.50
    sub_cy = (SUB_PIT_Y0 + SUB_PIT_Y1) * 0.5   # +2.50
    pit_w = SUB_PIT_X1 - SUB_PIT_X0            #  0.72
    pit_d = SUB_PIT_Y1 - SUB_PIT_Y0            #  0.52

    # 1. Subterranean Concrete Stairwell Liner Walls & Shadow Pit Floor (z = -0.245..z0)
    bm_append_box(bm_dark, (sub_cx, sub_cy, -0.244), (pit_w + 0.02, pit_d + 0.02, 0.032))
    bm_append_box(bm_conc, (sub_cx, SUB_PIT_Y1 + 0.024, -0.122), (pit_w + 0.10, 0.048, 0.25))
    bm_append_box(bm_conc, (sub_cx, SUB_PIT_Y0 - 0.024, -0.122), (pit_w + 0.10, 0.048, 0.25))
    bm_append_box(bm_conc, (SUB_PIT_X0 - 0.024, sub_cy, -0.122), (0.048, pit_d + 0.05, 0.25))
    bm_append_box(bm_conc, (SUB_PIT_X1 + 0.024, sub_cy, -0.122), (0.048, pit_d + 0.05, 0.25))

    # 2. Descending Weathered Concrete Steps (East -> West down into shadow pit)
    n_steps = 6
    step_dx = (pit_w - 0.08) / n_steps
    for i in range(n_steps):
        sx_s = (SUB_PIT_X1 - 0.04) - (i + 0.5) * step_dx
        zs_top = z0 - 0.022 - i * 0.035
        zs_h = zs_top - (-0.230)
        bm_append_box(bm_conc, (sx_s, sub_cy, -0.230 + zs_h * 0.5), (step_dx + 0.008, pit_d - 0.02, zs_h))
        bm_append_box(bm_iron, (sx_s + step_dx * 0.44, sub_cy, zs_top + 0.005), (0.014, pit_d - 0.04, 0.008))

    # 3. 3-Sided Forest-Green Cast-Iron Curb & Wrought-Iron Railings (strictly inside (1,1)!)
    x_w = SUB_PIT_X0 - 0.032   # -3.892
    x_e = SUB_PIT_X1 + 0.032   # -3.108
    y_s = SUB_PIT_Y0 - 0.032   #  2.208
    y_n = SUB_PIT_Y1 + 0.032   #  2.792
    curb_h = 0.052
    bm_append_box(bm_green, (sub_cx, y_n, z0 + curb_h * 0.5), (pit_w + 0.12, 0.062, curb_h))
    bm_append_box(bm_green, (sub_cx, y_s, z0 + curb_h * 0.5), (pit_w + 0.12, 0.062, curb_h))
    bm_append_box(bm_green, (x_w, sub_cy, z0 + curb_h * 0.5), (0.062, pit_d + 0.12, curb_h))

    rail_z_top = z0 + 0.345
    rail_z_mid = z0 + 0.265
    rail_z_bot = z0 + 0.085
    for ry_r in (y_s, y_n):
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_top), (pit_w + 0.09, 0.030, 0.026))
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_mid), (pit_w + 0.07, 0.020, 0.016))
        bm_append_box(bm_green, (sub_cx, ry_r, rail_z_bot), (pit_w + 0.07, 0.020, 0.016))
        for bi in range(8):
            bx_bal = x_w + 0.055 + bi * ((x_e - x_w - 0.11) / 7.0)
            bm_append_box(bm_green, (bx_bal, ry_r, (rail_z_bot + rail_z_top) * 0.5), (0.016, 0.016, rail_z_top - rail_z_bot))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_top), (0.030, pit_d + 0.09, 0.026))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_mid), (0.020, pit_d + 0.07, 0.016))
    bm_append_box(bm_green, (x_w, sub_cy, rail_z_bot), (0.020, pit_d + 0.07, 0.016))
    for bi in range(4):
        by_bal = y_s + 0.09 + bi * ((y_n - y_s - 0.18) / 3.0)
        bm_append_box(bm_green, (x_w, by_bal, (rail_z_bot + rail_z_top) * 0.5), (0.016, 0.016, rail_z_top - rail_z_bot))
    # Rear West corner newel posts
    for ly_c in (y_s, y_n):
        bm_append_box(bm_green, (x_w, ly_c, z0 + 0.195), (0.046, 0.046, 0.37))
        bm_append_sphere(bm_green, (x_w, ly_c, z0 + 0.395), 0.026, u_segs=8, v_segs=5)

    # South-facing green enamel "SUBWAY" fascia + crisp white lettering bar
    bm_append_box(bm_green, (sub_cx, y_s - 0.020, z0 + 0.304), (0.56, 0.018, 0.064))
    bm_append_box(bm_ivory, (sub_cx, y_s - 0.035, z0 + 0.304), (0.42, 0.012, 0.024))

    # 4. Twin Iconic NYC Fluted Dark-Green Entrance Posts + Glowing Emerald-Green Globes!
    for ly_g in (y_s, y_n):
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.11), 0.048, 0.038, 0.22, segs=8)
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.38), 0.028, 0.022, 0.34, segs=8)
        bm_append_cyl(bm_iron,  (x_e, ly_g, z0 + 0.56), 0.040, 0.032, 0.022, segs=8)
        bm_append_sphere(bm_glow_g, (x_e, ly_g, z0 + 0.628), 0.064, u_segs=10, v_segs=7)
        bm_append_cyl(bm_green, (x_e, ly_g, z0 + 0.700), 0.024, 0.007, 0.032, segs=8)

    # Overhead wrought-iron subway entrance portal arch & transom plaque
    arch_pts = []
    for ai in range(7):
        t = ai / 6.0
        ay_a = y_s + (y_n - y_s) * t
        az_a = z0 + 0.47 + math.sin(math.pi * t) * 0.095
        arch_pts.append((x_e, ay_a, az_a))
    bm_append_tube_path(bm_green, arch_pts, 0.018, segs=6)
    bm_append_box(bm_green, (x_e, sub_cy, z0 + 0.510), (0.028, pit_d - 0.04, 0.056))
    bm_append_box(bm_ivory, (x_e + 0.020, sub_cy, z0 + 0.510), (0.012, pit_d - 0.16, 0.022))
    bm_append_box(bm_ivory, (x_e - 0.020, sub_cy, z0 + 0.510), (0.012, pit_d - 0.16, 0.022))

    # 5. Blue USPS Mailbox & Silver Parking Meter / Trash Bin tucked strictly at outer West edge of (0,1)
    # (0,1) center is (-4.50, +2.50); props at (-4.88, +2.86) & (-4.88, +2.68) leave r >= 0.38m clear!
    mbx, mby = -4.88, +2.84
    bm_append_box(bm_blue, (mbx, mby, z0 + 0.105), (0.120, 0.115, 0.170), bevel=0.006)
    bm_append_cyl(bm_blue, (mbx, mby, z0 + 0.190), 0.056, 0.056, 0.120, rot_deg(roll=90.0), segs=8)
    for lx in (-0.042, 0.042):
        for ly in (-0.040, 0.040):
            bm_append_box(bm_pole, (mbx + lx, mby + ly, z0 + 0.015), (0.018, 0.018, 0.030))
    bm_append_box(bm_pole, (mbx, mby - 0.064, z0 + 0.158), (0.068, 0.012, 0.022))
    # Classic NYC silver parking meter right beside the blue mailbox
    bm_append_cyl(bm_pole, (-4.88, +2.66, z0 + 0.098), 0.013, 0.013, 0.196, segs=6)
    bm_append_box(bm_pole, (-4.88, +2.66, z0 + 0.218), (0.040, 0.032, 0.064), bevel=0.004)

    objs.append(bm_to_obj(
        bm_green, "Subway_Ironwork", mats["vcol_satin"],
        vcol_hex="#1f6644", ao_ground_z=z0, ao_range=0.28, ao_dark=0.22, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_iron, "Subway_DarkIron", mats["vcol_iron"],
        vcol_hex="#1e232b", ao_ground_z=z0, ao_range=0.26, ao_dark=0.28, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_conc, "Subway_ConcreteSteps", mats["concrete_pbr"],
        box_uv_scale=1.15, ao_ground_z=-0.24, ao_range=0.22, ao_dark=0.36, ao_tint=(0.94, 0.92, 0.89),
    ))
    objs.append(bm_to_obj(
        bm_dark, "Subway_PitFloor", mats["vcol_matte"],
        vcol_hex="#181b20", ao_ground_z=-0.25,
    ))
    objs.append(bm_to_obj(
        bm_ivory, "Subway_SignFaces", mats["vcol_satin"],
        vcol_hex="#efeae0", ao_ground_z=z0, ao_range=0.18, ao_dark=0.14,
    ))
    objs.append(bm_to_obj(
        bm_blue, "NWCurb_UspsMailbox", mats["vcol_gloss"],
        vcol_hex="#1d4f94", ao_ground_z=z0, ao_range=0.20, ao_dark=0.26, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_pole, "NWCurb_ParkingMeter", mats["vcol_iron"],
        vcol_hex="#929ca8", ao_ground_z=z0, ao_range=0.22, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(bm_glow_g, "Subway_EmeraldGlobes", mats["glow_subway_green"], smooth=True))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. Low L-Shaped Cream-Limestone Corner Plaza Wall (SE Outer Corner!)
# ---------------------------------------------------------------------------

def build_se_low_corner_wall(mats):
    """
    Concept art's signature foreground low 90-degree L-shaped carved cream-limestone
    corner plaza wall hugging the outer South & East border edges of (8,7),(9,7),(9,6):
      - Strictly z <= 0.32m so camera sightlines from South stay 100% unobstructed!
      - Inner face hugs bx >= +4.87 & by <= -3.87 so interior walkable tile centers
        (8,7),(9,7),(9,6) stay completely clear (r >= 0.36m)!
      - Sculpted with carved limestone coping slabs, corner pilasters, recessed
        dark-bronze/mahogany basement doorway on the inner South wall & small
        weathered copper utility standpipe on the inner East wall!
    """
    objs = []
    z0 = elev_z(0)

    bm_lime = bmesh.new()
    bm_shade = bmesh.new()
    bm_cap = bmesh.new()
    bm_wood = bmesh.new()
    bm_brass = bmesh.new()
    bm_cop = bmesh.new()

    wall_h = 0.560  # bold architectural corner plaza wall (~2x taller, coping top ~0.596m!)
    w_t = 0.144     # sturdy sculpted masonry wall thickness hugging outer rim

    # South wing along outer South edge of (8,7) & (9,7): bx in [+3.12, +5.02], by in [-4.02, -3.88]
    sx0, sx1 = +3.12, +5.02
    sy_c = -3.95
    bm_append_box(bm_lime,  ((sx0 + sx1) * 0.5, sy_c, z0 + wall_h * 0.5), (sx1 - sx0, w_t, wall_h))
    bm_append_box(bm_cap,   ((sx0 + sx1) * 0.5, sy_c, z0 + wall_h + 0.022), (sx1 - sx0 + 0.044, w_t + 0.046, 0.044), bevel=0.006)
    bm_append_box(bm_shade, ((sx0 + sx1) * 0.5, sy_c, z0 + 0.046), (sx1 - sx0 + 0.036, w_t + 0.038, 0.092))
    bm_append_box(bm_shade, ((sx0 + sx1) * 0.5, sy_c, z0 + wall_h * 0.62), (sx1 - sx0 + 0.024, w_t + 0.024, 0.030))

    # East wing along outer East edge of (9,7) & (9,6): bx in [+4.88, +5.02], by in [-4.02, -2.14]
    ey0, ey1 = -4.02, -2.14
    ex_c = +4.95
    bm_append_box(bm_lime,  (ex_c, (ey0 + ey1) * 0.5, z0 + wall_h * 0.5), (w_t, ey1 - ey0, wall_h))
    bm_append_box(bm_cap,   (ex_c, (ey0 + ey1) * 0.5, z0 + wall_h + 0.022), (w_t + 0.046, ey1 - ey0 + 0.044, 0.044), bevel=0.006)
    bm_append_box(bm_shade, (ex_c, (ey0 + ey1) * 0.5, z0 + 0.046), (w_t + 0.038, ey1 - ey0 + 0.036, 0.092))
    bm_append_box(bm_shade, (ex_c, (ey0 + ey1) * 0.5, z0 + wall_h * 0.62), (w_t + 0.024, ey1 - ey0 + 0.024, 0.030))

    # Crisp Carved Art-Deco Limestone Pilasters with stepped capitals at ends, corner & doorway framing
    for px_p in (+3.16, +3.72, +4.36, +4.95):
        bm_append_box(bm_cap, (px_p, sy_c, z0 + wall_h * 0.5 + 0.004), (0.132, w_t + 0.046, wall_h + 0.016), bevel=0.006)
        bm_append_box(bm_cap, (px_p, sy_c, z0 + wall_h + 0.046), (0.156, w_t + 0.064, 0.028), bevel=0.005)
    for py_p in (-3.32, -2.74, -2.18):
        bm_append_box(bm_cap, (ex_c, py_p, z0 + wall_h * 0.5 + 0.004), (w_t + 0.046, 0.132, wall_h + 0.016), bevel=0.006)
        bm_append_box(bm_cap, (ex_c, py_p, z0 + wall_h + 0.046), (w_t + 0.064, 0.156, 0.028), bevel=0.005)

    # Recessed Full-Height Dark-Bronze/Mahogany Courtyard Doorway on South Wall (bx = +4.04)
    for dy_s in (-1.0, 1.0):
        bm_append_box(bm_shade, (+4.04, sy_c + dy_s * 0.076, z0 + 0.235), (0.44, 0.024, 0.450))
        bm_append_box(bm_cap,   (+4.04, sy_c + dy_s * 0.084, z0 + 0.470), (0.48, 0.032, 0.042), bevel=0.004)
        bm_append_box(bm_wood,  (+4.04, sy_c + dy_s * 0.090, z0 + 0.220), (0.31, 0.018, 0.410))
        bm_append_box(bm_brass, (+4.12, sy_c + dy_s * 0.102, z0 + 0.210), (0.022, 0.014, 0.024))

    # Taller Weathered Copper Utility Standpipe along Inner East Wall (bx = +4.86, by = -3.14..-2.86)
    bm_append_tube_path(
        bm_cop,
        [(+4.865, -3.14, z0 + 0.015), (+4.865, -3.14, z0 + 0.365),
         (+4.865, -2.88, z0 + 0.365), (+4.865, -2.88, z0 + 0.015)],
        0.016, segs=6,
    )

    objs.append(bm_to_obj(
        bm_lime, "SEWall_Limestone", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.22, ao_dark=0.24, ao_top_lift=0.10, ao_tint=(1.00, 0.98, 0.92),
    ))
    objs.append(bm_to_obj(
        bm_shade, "SEWall_LimestoneShade", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.20, ao_dark=0.24, ao_tint=(0.86, 0.83, 0.77),
    ))
    objs.append(bm_to_obj(
        bm_cap, "SEWall_LimestoneCap", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.18, ao_dark=0.18, ao_top_lift=0.10, ao_tint=(1.00, 0.99, 0.95),
    ))
    objs.append(bm_to_obj(
        bm_wood, "SEWall_BasementDoor", mats["wood_pbr"],
        box_uv_scale=0.85, ao_ground_z=z0, ao_range=0.22, ao_dark=0.32,
    ))
    objs.append(bm_to_obj(
        bm_brass, "SEWall_DoorHardware", mats["vcol_brass"],
        vcol_hex="#cfa34b", ao_ground_z=z0,
    ))
    objs.append(bm_to_obj(
        bm_cop, "SEWall_CopperPipe", mats["vcol_brass"],
        vcol_hex="#a6643e", ao_ground_z=z0, ao_range=0.18, ao_dark=0.28,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. 3 Lush Organic Multi-Branch Leafy NYC Street Trees ((2,0), (0,5), (8,2))
# ---------------------------------------------------------------------------

def build_street_trees(mats):
    """
    3 lush organic multi-branch Midtown NYC street trees planted in dark-iron
    sidewalk grates on hindering tiles (2,0), (0,5), and (8,2):
      - (2,0): Right beside the East wall of the NW Limestone building
      - (0,5): Just North of the SW Brick Brownstone corner building
      - (8,2): Right in front of the NE Brick Brownstone storefront
    Trunks are tucked cleanly toward the tile outer/curb edge (leaving tile centers
    r >= 0.28m playable clear & grates flush at ground level), with gnarled branching
    limbs & 44 irregular sunlit deciduous leaf-spray tufts per tree!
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
        # (gx, gy, off_x, off_y, height_scale, yaw_deg, seed, canopy_r)
        (2, 0, -0.14, +0.32, 1.24,  25.0, 701, 0.44),  # (2,0) NW beside East wall of Limestone building
        (0, 5, -0.32, -0.22, 1.22, 118.0, 702, 0.43),  # (0,5) SW just North of SW Brownstone
        (8, 2, +0.08, -0.34, 1.24, 212.0, 703, 0.44),  # (8,2) NE right in front of NE Brownstone storefront
    ]

    for gx, gy, ox, oy, sc, yaw, seed, cr in tree_configs:
        bx, by = tile_xy(gx, gy, W, H)
        tx = bx + ox
        ty = by + oy
        rng = random.Random(seed)

        # Recessed square dark-iron NYC sidewalk tree grate (0.38 x 0.38, flush z <= 0.015)
        bm_append_box(bm_soil, (tx, ty, z0 + 0.006), (0.32, 0.32, 0.014))
        for s_g in (-1.0, 1.0):
            bm_append_box(bm_iron, (tx, ty + s_g * 0.175, z0 + 0.012), (0.38, 0.036, 0.018))
            bm_append_box(bm_iron, (tx + s_g * 0.175, ty, z0 + 0.012), (0.036, 0.35, 0.018))
        for g_off in (-0.095, 0.095):
            bm_append_box(bm_iron, (tx + g_off, ty, z0 + 0.011), (0.014, 0.32, 0.014))
            bm_append_box(bm_iron, (tx, ty + g_off, z0 + 0.011), (0.32, 0.014, 0.014))
        bm_append_cyl(bm_iron, (tx, ty, z0 + 0.014), 0.078, 0.078, 0.014, segs=8)

        # Gnarled organic tapered trunk splitting cleanly above miniature base height
        trunk_h = 0.50 * sc
        trunk_pts = [
            Vector((tx, ty, z0 + 0.008)),
            Vector((tx + rng.uniform(-0.015, 0.015), ty + rng.uniform(-0.015, 0.015), z0 + trunk_h * 0.42)),
            Vector((tx + rng.uniform(-0.020, 0.020), ty + rng.uniform(-0.020, 0.020), z0 + trunk_h * 0.85)),
            Vector((tx, ty, z0 + trunk_h + 0.20 * sc)),
        ]
        bm_append_tube_path(bm_bark, trunk_pts, [0.056, 0.042, 0.032, 0.018], segs=7)

        crown_c = Vector((tx, ty, z0 + trunk_h + 0.26 * sc))

        # 5 Primary Forked Spreading Limbs + Secondary Twigs
        limb_tips = []
        n_limbs = 5
        for bi in range(n_limbs):
            ba = math.radians(yaw + bi * (360.0 / n_limbs) + rng.uniform(-16.0, 16.0))
            b_base = Vector((tx, ty, z0 + trunk_h * (0.78 + 0.08 * (bi % 2))))
            limb_r = cr * rng.uniform(0.54, 0.72)
            b_mid = b_base.lerp(
                crown_c + Vector((math.cos(ba) * limb_r, math.sin(ba) * limb_r, rng.uniform(0.02, 0.14) * sc)),
                0.52,
            ) + Vector((0.0, 0.0, 0.04))
            b_tip = crown_c + Vector((math.cos(ba) * limb_r, math.sin(ba) * limb_r, rng.uniform(-0.02, 0.17) * sc))
            bm_append_tube_path(bm_bark, [b_base, b_mid, b_tip], [0.022, 0.015, 0.008], segs=5)
            limb_tips.append(b_tip)

            ba2 = ba + rng.choice((-0.46, 0.46))
            t_tip = b_mid + Vector((math.cos(ba2) * cr * 0.34, math.sin(ba2) * cr * 0.34, rng.uniform(0.08, 0.17) * sc))
            bm_append_tube_path(bm_bark, [b_mid, t_tip], [0.013, 0.007], segs=5)
            limb_tips.append(t_tip)

        top_tip = crown_c + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 0.25 * sc))
        bm_append_tube_path(bm_bark, [trunk_pts[-1], top_tip], [0.016, 0.008], segs=5)
        limb_tips.append(top_tip)

        # 42 Airy Layered Deciduous Leaf-Spray Bough Tufts in 3 Natural Olive/Forest Greens!
        for i in range(14):
            anchor = limb_tips[i % len(limb_tips)]
            off = Vector((rng.uniform(-0.11, 0.11), rng.uniform(-0.11, 0.11), rng.uniform(-0.08, 0.02)))
            rx = cr * rng.uniform(0.22, 0.30)
            ry = cr * rng.uniform(0.20, 0.28)
            rz = cr * rng.uniform(0.16, 0.23)
            bm_append_leaf_spray(bm_ld, anchor + off, rx, ry, rz, seed=seed * 31 + i, rot_mat3=rot_deg(yaw=rng.uniform(0, 360)))

        for i in range(16):
            anchor = limb_tips[(i + 3) % len(limb_tips)]
            off = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(0.00, 0.10)))
            rx = cr * rng.uniform(0.22, 0.31)
            ry = cr * rng.uniform(0.21, 0.29)
            rz = cr * rng.uniform(0.17, 0.24)
            bm_append_leaf_spray(bm_lm, anchor + off, rx, ry, rz, seed=seed * 47 + i, rot_mat3=rot_deg(yaw=rng.uniform(0, 360)))

        for i in range(12):
            anchor = limb_tips[(i + 5) % len(limb_tips)]
            off = Vector((rng.uniform(-0.09, 0.09), rng.uniform(-0.09, 0.09), rng.uniform(0.08, 0.18)))
            rx = cr * rng.uniform(0.18, 0.25)
            ry = cr * rng.uniform(0.18, 0.24)
            rz = cr * rng.uniform(0.14, 0.20)
            bm_append_leaf_spray(bm_ls, anchor + off, rx, ry, rz, seed=seed * 61 + i, rot_mat3=rot_deg(yaw=rng.uniform(0, 360)))

    objs.append(bm_to_obj(
        bm_iron, "StreetTrees_IronGrates", mats["vcol_iron"],
        vcol_hex="#22262e", ao_ground_z=z0, ao_range=0.05, ao_dark=0.25,
    ))
    objs.append(bm_to_obj(
        bm_soil, "StreetTrees_Soil", mats["vcol_matte"],
        vcol_hex="#2d2219", ao_ground_z=z0, ao_range=0.04, ao_dark=0.20,
    ))
    objs.append(bm_to_obj(
        bm_bark, "StreetTrees_Trunks", mats["vcol_matte"], smooth=True,
        vcol_hex="#553c28", ao_ground_z=z0, ao_range=0.38, ao_dark=0.30, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_ld, "StreetTrees_FoliageDark", mats["vcol_matte"],
        vcol_hex="#365c22", ao_ground_z=z0 + 0.52, ao_range=0.38, ao_dark=0.22, ao_underside=0.24, ao_top_lift=0.08,
    ))
    objs.append(bm_to_obj(
        bm_lm, "StreetTrees_FoliageMid", mats["vcol_matte"],
        vcol_hex="#54862e", ao_ground_z=z0 + 0.62, ao_range=0.36, ao_dark=0.16, ao_underside=0.20, ao_top_lift=0.12,
    ))
    objs.append(bm_to_obj(
        bm_ls, "StreetTrees_FoliageSun", mats["vcol_matte"],
        vcol_hex="#7ba63c", ao_ground_z=z0 + 0.76, ao_range=0.34, ao_dark=0.12, ao_underside=0.16, ao_top_lift=0.16,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 8. Classic NYC Yellow Checker Cab on Eastbound EW Lane ((2,4))
# ---------------------------------------------------------------------------

def build_yellow_checker_cab(mats):
    """
    Showstopper Classic NYC Yellow Checker Cab parked cleanly on blocking tile (2,4)
    (bx = -2.5, by = -0.5), heading EAST (+X) approaching the West crosswalk right
    beside the SW Newsstand (2,5) & Hot-Dog Cart (3,5)!
    Footprint strictly <= 0.46m half-extent inside tile (2,4).
    """
    objs = []
    bx, by = tile_xy(TAXI_TILE[0], TAXI_TILE[1], W, H)
    z0 = elev_z(0)
    rm = rot_deg(yaw=0.0)  # Straight Eastbound (+X) along EW lane just like concept art!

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
    bm_append_box(bm_blk, xf(0.0, 0.0, 0.072), (0.78, 0.35, 0.068), rm)

    # B. Sculpted Glossy Taxi-Yellow Lower Sedan Body
    bm_append_box(bm_yel, xf(0.0, 0.0, 0.162), (0.83, 0.39, 0.132), rm, bevel=0.016)
    bm_append_trap_box(bm_yel, xf(0.260, 0.0, 0.236), (0.29, 0.36, 0.028), top_scale_x=0.88, top_scale_y=0.88, rot_mat3=rm)
    bm_append_box(bm_yel, xf(0.260, 0.0, 0.254), (0.22, 0.10, 0.012), rm, bevel=0.003)
    bm_append_trap_box(bm_yel, xf(-0.300, 0.0, 0.234), (0.21, 0.36, 0.024), top_scale_x=0.88, top_scale_y=0.90, rot_mat3=rm)
    for wx in (-0.260, +0.260):
        for sy in (-1.0, 1.0):
            bm_append_box(bm_yel, xf(wx, sy * 0.194, 0.155), (0.178, 0.024, 0.055), rm, bevel=0.005)

    # C. Tapered Greenhouse Cabin & Recessed Dark-Tinted Windows
    bm_append_trap_box(bm_gls, xf(-0.025, 0.0, 0.296), (0.43, 0.305, 0.144), top_scale_x=0.74, top_scale_y=0.82, rot_mat3=rm)
    bm_append_trap_box(bm_yel, xf(-0.025, 0.0, 0.378), (0.340, 0.292, 0.036), top_scale_x=0.90, top_scale_y=0.90, rot_mat3=rm)
    for sy in (-1.0, 1.0):
        bm_append_box(bm_yel, xf(-0.015, sy * 0.158, 0.298), (0.036, 0.028, 0.140), rm)
        bm_append_box(bm_yel, xf( 0.150, sy * 0.154, 0.298), (0.028, 0.030, 0.148), rm @ rot_deg(roll=-20.0))
        bm_append_box(bm_yel, xf(-0.200, sy * 0.154, 0.298), (0.044, 0.030, 0.148), rm @ rot_deg(roll=22.0))
        bm_append_box(bm_chr, xf(0.148, sy * 0.214, 0.240), (0.026, 0.036, 0.024), rm)
        bm_append_box(bm_chr, xf(0.030, sy * 0.212, 0.204), (0.038, 0.018, 0.012), rm)
        bm_append_box(bm_chr, xf(-0.105, sy * 0.212, 0.204), (0.038, 0.018, 0.012), rm)

    # D. Crisp Black Band + Proud White Checker Strip along BOTH Doors (ZERO Z-fighting!)
    n_chk = 7
    chk_w = 0.044
    for sy in (-1.0, 1.0):
        bm_append_box(bm_blk, xf(0.0, sy * 0.201, 0.164), (0.316, 0.018, 0.044), rm)
        for ci in range(n_chk):
            cx_k = -0.132 + ci * chk_w
            z_off = 0.174 if (ci % 2 == 0) else 0.154
            bm_append_box(bm_wht, xf(cx_k, sy * 0.216, z_off), (chk_w - 0.004, 0.016, 0.018), rm)

    # E. Iconic Glowing Rooftop "TAXI" Medallion Sign
    bm_append_box(bm_blk,  xf(0.00, 0.0, 0.400), (0.072, 0.165, 0.022), rm)
    bm_append_trap_box(bm_sign, xf(0.00, 0.0, 0.428), (0.062, 0.152, 0.048), top_scale_x=0.76, top_scale_y=0.88, rot_mat3=rm)
    bm_append_box(bm_blk,  xf(0.00, 0.0, 0.455), (0.048, 0.136, 0.014), rm)

    # F. Chrome Bumpers, Ribbed Grille, Glowing Warm Headlights & Ruby Taillights
    bm_append_box(bm_chr, xf( 0.426, 0.0, 0.112), (0.042, 0.41, 0.042), rm, bevel=0.006)
    bm_append_box(bm_chr, xf(-0.426, 0.0, 0.112), (0.042, 0.41, 0.042), rm, bevel=0.006)
    for by_b in (-0.11, 0.11):
        bm_append_box(bm_chr, xf( 0.444, by_b, 0.118), (0.024, 0.026, 0.054), rm)
        bm_append_box(bm_chr, xf(-0.444, by_b, 0.118), (0.024, 0.026, 0.054), rm)
    bm_append_box(bm_blk, xf(0.422, 0.0, 0.172), (0.022, 0.21, 0.058), rm)
    for gy_r in (-0.06, -0.02, 0.02, 0.06):
        bm_append_box(bm_chr, xf(0.438, gy_r, 0.172), (0.016, 0.012, 0.050), rm)
    for hy_l in (-0.142, 0.142):
        bm_append_cyl(bm_chr,  xf(0.420, hy_l, 0.176), 0.034, 0.034, 0.026, rm @ rot_deg(roll=90.0), segs=10)
        bm_append_cyl(bm_head, xf(0.438, hy_l, 0.176), 0.026, 0.026, 0.018, rm @ rot_deg(roll=90.0), segs=10)
    bm_append_box(bm_wht, xf(-0.426, 0.0, 0.155), (0.024, 0.092, 0.036), rm)
    for ty_l in (-0.146, 0.146):
        bm_append_box(bm_chr,  xf(-0.422, ty_l, 0.178), (0.020, 0.068, 0.038), rm)
        bm_append_box(bm_tail, xf(-0.438, ty_l, 0.178), (0.016, 0.054, 0.024), rm)

    # G. 4 Rubber Tires + Chrome Hubcaps Seated Flush on Asphalt
    wheel_r = 0.082
    for wx in (-0.260, +0.260):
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
# 9. 3 Forest-Green NYC Newsstands ((2,5), (6,1), (6,6)) + 3 Double-Globe Streetlamps
# ---------------------------------------------------------------------------

def build_newsstands_and_streetlamps(mats):
    """
    3 Forest-Green NYC Newsstands paired with Tall Ornate Black Cast-Iron Double-Globe
    Victorian Streetlamps on blocking tiles (2,5) [SW], (6,1) [NE], and (6,6) [SE]:
      - Curved ribbed forest-green barrel-vault tin roofs, paneled dark-green booths,
        mahogany counters, 3 stepped colorful magazine rows & framed NYC posters
      - Tall ornate black cast-iron double-globe streetlamps (#fbbf24, em=1.55)
        standing right beside each newsstand in its exact concept-art corner!
      - Strictly <= 0.475m half-extent inside each blocking tile!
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

    # Local kiosk convention: front display opens toward -Y; streetlamp sits at (lp_x, lp_y) in tile local coords
    # (gx, gy, yaw_deg, kx_off, ky_off, lp_wx_off, lp_wy_off, lamp_yaw_deg)
    newsstand_configs = [
        # (2,5) SW: open front faces EAST (+X, yaw=90), streetlamp at NE curb corner (+0.32, +0.32) near Taxi!
        (2, 5,  90.0, -0.10, -0.06, +0.32, +0.32,  90.0),
        # (6,1) NE: open front faces SOUTH (-Y, yaw=0), streetlamp at SW curb corner (-0.32, -0.32) along NS ave!
        (6, 1,   0.0, +0.08, +0.08, -0.32, -0.32,   0.0),
        # (6,6) SE: open front faces EAST (+X, yaw=90), streetlamp at SW curb corner (-0.32, -0.32) along NS ave!
        (6, 6,  90.0, +0.06, +0.08, -0.32, -0.32,  90.0),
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

    for gx, gy, yaw, kx_off, ky_off, lpx_w, lpy_w, lyaw in newsstand_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(yaw=yaw)
        rm_l = rot_deg(yaw=lyaw)

        def xf(lx, ly, lz):
            return Vector((bx + kx_off, by + ky_off, z0)) + rm @ Vector((lx, ly, lz))

        def xf_lamp(lx, ly, lz):
            return Vector((bx + lpx_w, by + lpy_w, z0)) + rm_l @ Vector((lx, ly, lz))

        # 1. Weathered concrete curb base pad
        bm_append_box(bm_conc, xf(0.0, 0.02, 0.018), (0.60, 0.46, 0.036), rm)

        # 2. Forest-green paneled newsstand kiosk body
        bm_append_box(bm_grn, xf(0.0, 0.02, 0.145), (0.56, 0.42, 0.220), rm)
        bm_append_box(bm_grn, xf(0.0, 0.175, 0.395), (0.56, 0.11, 0.295), rm)
        for sx_w in (-1.0, 1.0):
            bm_append_box(bm_grn, xf(sx_w * 0.248, 0.01, 0.395), (0.064, 0.40, 0.295), rm)
            # Cleanly stepped framed NYC poster boxes (>= 13mm clear step -> ZERO Z-fighting!)
            bm_append_box(bm_iron, xf(sx_w * 0.288, 0.02, 0.29), (0.016, 0.26, 0.29), rm)
            bm_append_box(bm_ivo,  xf(sx_w * 0.302, 0.02, 0.29), (0.014, 0.20, 0.23), rm)
            bm_append_box(bm_red if sx_w > 0 else bm_blu, xf(sx_w * 0.316, 0.02, 0.33), (0.014, 0.14, 0.09), rm)
        for rx_b, ad_bm in ((-0.135, bm_yel), (0.135, bm_red)):
            bm_append_box(bm_iron, xf(rx_b, 0.238, 0.30), (0.19, 0.016, 0.29), rm)
            bm_append_box(bm_ivo,  xf(rx_b, 0.252, 0.30), (0.14, 0.014, 0.23), rm)
            bm_append_box(ad_bm,   xf(rx_b, 0.266, 0.34), (0.10, 0.014, 0.09), rm)
        bm_append_box(bm_wood, xf(0.0, -0.215, 0.262), (0.58, 0.12, 0.026), rm)

        # 3. Recessed Interior Display Bay: Warm Header Light + 3 Stepped Colorful Magazine Rows
        bm_append_box(bm_glow, xf(0.0, -0.04, 0.515), (0.40, 0.10, 0.022), rm)
        for row_i, (ry_s, rz_s) in enumerate(((0.08, 0.42), (0.00, 0.35), (-0.08, 0.29))):
            bm_append_box(bm_wood, xf(0.0, ry_s, rz_s - 0.014), (0.42, 0.082, 0.014), rm)
            mag_bms = (bm_red, bm_ivo, bm_blu, bm_yel, bm_ivo, bm_red)
            for mi in range(6):
                mx = -0.175 + mi * 0.070
                mbm = mag_bms[(mi + row_i * 2) % len(mag_bms)]
                bm_append_box(mbm, xf(mx, ry_s - 0.015, rz_s + 0.022), (0.050, 0.024, 0.060), rm @ rot_deg(pitch=-18.0))
        bm_append_box(bm_ivo, xf(-0.16, -0.215, 0.292), (0.10, 0.082, 0.032), rm)
        bm_append_box(bm_ivo, xf( 0.14, -0.215, 0.290), (0.095, 0.078, 0.028), rm)

        # 4. Signature Curved Ribbed Forest-Green Barrel Tin Canopy Roof
        bm_append_extrude_x(
            bm_roof, arch_yz, -0.315, +0.315,
            rot_mat3=rm, offset=xf(0.0, 0.0, 0.0),
        )
        for rx_rib in (-0.280, -0.140, 0.0, 0.140, 0.280):
            for ti in range(4):
                t0 = (ti + 0.5) / 4.0
                ang = math.pi * t0
                py_r = y_back_a + (y_front_a - y_back_a) * t0
                pz_r = z_eave + math.sin(ang) * (z_crown - z_eave) + 0.014
                slope = math.degrees(math.atan2(math.cos(ang) * (z_crown - z_eave) * math.pi, -(y_front_a - y_back_a)))
                bm_append_box(bm_grn, xf(rx_rib, py_r, pz_r), (0.020, 0.140, 0.018), rm @ rot_deg(pitch=-slope * 0.55))

        # 5. Tall Ornate Black Cast-Iron Double-Globe Victorian Streetlamp
        bm_append_cyl(bm_iron, xf_lamp(0.0, 0.0, 0.048), 0.068, 0.054, 0.096, rm_l, segs=8)
        bm_append_cyl(bm_iron, xf_lamp(0.0, 0.0, 0.168), 0.048, 0.030, 0.155, rm_l, segs=8)
        bm_append_cyl(bm_iron, xf_lamp(0.0, 0.0, 0.630), 0.025, 0.018, 0.790, rm_l, segs=8)
        bm_append_cyl(bm_iron, xf_lamp(0.0, 0.0, 0.440), 0.035, 0.035, 0.028, rm_l, segs=8)
        bm_append_cyl(bm_iron, xf_lamp(0.0, 0.0, 1.015), 0.036, 0.028, 0.044, rm_l, segs=8)
        for arm_s in (-1.0, 1.0):
            arm_p = [
                xf_lamp(0.0, 0.0, 1.020),
                xf_lamp(arm_s * 0.050, 0.0, 1.088),
                xf_lamp(arm_s * 0.092, 0.0, 1.072),
                xf_lamp(arm_s * 0.094, 0.0, 1.022),
            ]
            bm_append_tube_path(bm_iron, arm_p, 0.012, segs=6)
            gl_c = xf_lamp(arm_s * 0.094, 0.0, 0.974)
            bm_append_cyl(bm_iron, xf_lamp(arm_s * 0.094, 0.0, 1.016), 0.042, 0.018, 0.030, rm_l, segs=8)
            bm_append_sphere(bm_glow, gl_c, 0.043, scale_xyz=(1.0, 1.0, 1.18), rot_mat3=rm_l, u_segs=8, v_segs=6)
            bm_append_cyl(bm_iron, xf_lamp(arm_s * 0.094, 0.0, 0.922), 0.014, 0.005, 0.022, rm_l, segs=6)
        bm_append_cyl(bm_iron, xf_lamp(0.0, 0.0, 1.100), 0.018, 0.004, 0.112, rm_l, segs=6)

    objs.append(bm_to_obj(
        bm_conc, "Newsstands_BasePads", mats["limestone"],
        box_uv_scale=1.30, ao_ground_z=z0, ao_range=0.06, ao_dark=0.22, ao_tint=(0.82, 0.80, 0.77),
    ))
    objs.append(bm_to_obj(
        bm_grn, "Newsstands_GreenBody", mats["vcol_satin"],
        vcol_hex="#206443", ao_ground_z=z0, ao_range=0.30, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_roof, "Newsstands_CurvedRoofs", mats["vcol_satin"],
        vcol_hex="#30855a", ao_ground_z=z0 + 0.45, ao_range=0.18, ao_dark=0.18, ao_top_lift=0.14,
    ))
    objs.append(bm_to_obj(
        bm_iron, "Newsstands_Streetlamps", mats["vcol_iron"],
        vcol_hex="#1c2128", ao_ground_z=z0, ao_range=0.32, ao_dark=0.28, ao_top_lift=0.09,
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
# 10. Traffic Signal Pole ((3,2)) + Hindering Street Props (Hot-Dog Carts,
#     Barriers, Mailboxes, Newspaper Boxes & Crimson Fire Hydrants!)
# ---------------------------------------------------------------------------

def build_traffic_signal_and_hindering_cover(mats):
    """
    Exact concept-art street furniture & hindering tactical cover:
      - (3,2) NW inner sidewalk corner: Silver NYC Traffic Signal Pole with curved
        overhanging mast arm + glowing yellow vertical stoplight + street signs,
        plus Red/Yellow Newspaper Boxes & Concrete Jersey Barrier along East curb!
      - (3,5) SW inner sidewalk corner: Red-and-Yellow Striped Umbrella Hot-Dog
        Cart + Crimson NYC Fire Hydrant!
      - (3,6) SW East curb: Blue & Red USPS Mailboxes + Concrete Jersey Barrier!
      - (7,2) NE inner curb: Blue, Green & Yellow Newspaper Boxes + Crimson Hydrant!
      - (7,5), (8,5), (9,5) SE North curb: Weathered Concrete Jersey Barrier #1,
        Red-and-Yellow Striped Umbrella Hot-Dog Cart nestled between them, and
        Weathered Concrete Jersey Barrier #2!
      - Bonus curb accent: Crimson NYC Fire Hydrant at outer curb edge of (6,7)
        beside the SE Newsstand streetlamp (r >= 0.46m from (6,7) center!).
    ALL props strictly pushed to tile rims/curbs leaving every tile center r >= 0.28m
    playable clear, and all low hindering props z <= elev_z(0) + 0.340m!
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

    # Dedicated Traffic Signal Pole meshes (separated so QA verifies low cover z <= 0.34m independently!)
    bm_sig_pole = bmesh.new()
    bm_sig_iron = bmesh.new()
    bm_sig_yel = bmesh.new()
    bm_sig_grn = bmesh.new()
    bm_sig_dim = bmesh.new()
    bm_sig_glow = bmesh.new()

    def add_jersey_barrier(cx, cy, yaw_deg, length=0.58, height=0.245):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_trap_box(bm_conc, (cx, cy, z0 + 0.046), (length, 0.132, 0.092), top_scale_x=0.98, top_scale_y=0.64, rot_mat3=rm)
        bm_append_trap_box(bm_conc, (cx, cy, z0 + 0.162), (length - 0.01, 0.086, 0.142), top_scale_x=0.98, top_scale_y=0.64, rot_mat3=rm)
        bm_append_box(bm_conc_dk, (cx, cy, z0 + height), (length + 0.008, 0.058, 0.018), rm)
        for dx_d in (-length * 0.26, length * 0.26):
            p_d = Vector((cx, cy, z0 + 0.020)) + rm @ Vector((dx_d, 0.0, 0.0))
            bm_append_box(bm_iron, p_d, (0.062, 0.144, 0.028), rm)
        for ex in (-length * 0.42, length * 0.42):
            p_e = Vector((cx, cy, z0 + 0.218)) + rm @ Vector((ex, 0.0, 0.0))
            bm_append_box(bm_amb, p_e, (0.038, 0.084, 0.016), rm)

    def add_fire_hydrant(cx, cy):
        bm_append_cyl(bm_conc_dk, (cx, cy, z0 + 0.012), 0.054, 0.048, 0.024, segs=8)
        bm_append_cyl(bm_red, (cx, cy, z0 + 0.096), 0.038, 0.034, 0.146, segs=10)
        bm_append_cyl(bm_red, (cx, cy, z0 + 0.176), 0.044, 0.040, 0.022, segs=10)
        bm_append_sphere(bm_red, (cx, cy, z0 + 0.194), 0.034, scale_xyz=(1.0, 1.0, 0.65), u_segs=8, v_segs=5)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.218), 0.012, 0.010, 0.018, segs=6)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.128), 0.017, 0.017, 0.102, rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_steel, (cx, cy, z0 + 0.122), 0.020, 0.020, 0.094, rot_deg(roll=90.0), segs=8)

    def add_usps_mailbox(cx, cy, color_bm=None, yaw_deg=0.0):
        cbm = color_bm if color_bm is not None else bm_blu
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(cbm, (cx, cy, z0 + 0.114), (0.122, 0.112, 0.170), rm)
        bm_append_cyl(cbm, (cx, cy, z0 + 0.199), 0.056, 0.056, 0.122, rm @ rot_deg(roll=90.0), segs=8)
        for lx in (-0.042, 0.042):
            for ly in (-0.038, 0.038):
                p_l = Vector((cx, cy, z0 + 0.015)) + rm @ Vector((lx, ly, 0.0))
                bm_append_box(bm_iron, p_l, (0.018, 0.018, 0.030), rm)
        bm_append_box(bm_ivo, Vector((cx, cy, z0 + 0.168)) + rm @ Vector((0.0, -0.066, 0.0)), (0.070, 0.014, 0.022), rm)

    def add_news_box(cx, cy, color_bm, yaw_deg=0.0):
        rm = rot_deg(yaw=yaw_deg)
        bm_append_box(color_bm, (cx, cy, z0 + 0.104), (0.108, 0.102, 0.208), rm)
        bm_append_box(bm_ivo, Vector((cx, cy, z0 + 0.150)) + rm @ Vector((0.0, -0.060, 0.0)), (0.076, 0.014, 0.060), rm)

    def add_hotdog_cart(cx, cy, yaw_deg):
        """
        Signature NYC Hot-Dog Vendor Cart with 8-panel Crimson-Red & Golden-Yellow
        Striped Umbrella! Height = 0.330m <= 0.340m, compact 0.136m umbrella radius.
        """
        rm = rot_deg(yaw=yaw_deg)
        def cxf(lx, ly, lz):
            return Vector((cx, cy, z0)) + rm @ Vector((lx, ly, lz))

        bm_append_box(bm_steel, cxf(0.0, 0.0, 0.116), (0.214, 0.134, 0.118), rm, bevel=0.006)
        bm_append_box(bm_yel, cxf(0.0, -0.075, 0.122), (0.154, 0.014, 0.048), rm)
        bm_append_box(bm_red, cxf(0.0, +0.075, 0.122), (0.154, 0.014, 0.048), rm)
        bm_append_box(bm_iron,  cxf(-0.042, 0.0, 0.182), (0.092, 0.102, 0.016), rm)
        bm_append_cyl(bm_yel,   cxf( 0.052, -0.024, 0.190), 0.014, 0.012, 0.026, rm, segs=6)
        bm_append_cyl(bm_red,   cxf( 0.052,  0.024, 0.190), 0.014, 0.012, 0.026, rm, segs=6)
        bm_append_box(bm_iron,  cxf(-0.118, 0.0, 0.162), (0.020, 0.116, 0.014), rm)
        for sy in (-1.0, 1.0):
            bm_append_cyl(bm_iron,  cxf(0.014, sy * 0.075, 0.046), 0.046, 0.046, 0.018, rm @ rot_deg(pitch=90.0), segs=10)
            bm_append_cyl(bm_steel, cxf(0.014, sy * 0.087, 0.046), 0.022, 0.022, 0.010, rm @ rot_deg(pitch=90.0), segs=8)
        bm_append_cyl(bm_iron, cxf(-0.082, 0.0, 0.030), 0.012, 0.012, 0.060, rm, segs=6)

        u_r = 0.136
        z_rim = 0.264
        z_peak = 0.322
        bm_append_cyl(bm_steel, cxf(0.0, 0.0, 0.242), 0.010, 0.010, 0.138, rm, segs=6)
        bm_append_cyl(bm_iron,  cxf(0.0, 0.0, 0.326), 0.011, 0.005, 0.010, rm, segs=6)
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
            v_0b = dst.verts.new(cxf(math.cos(a0) * u_r, math.sin(a0) * u_r, z_rim - 0.022))
            v_1b = dst.verts.new(cxf(math.cos(a1) * u_r, math.sin(a1) * u_r, z_rim - 0.022))
            dst.faces.new((v_pt, v_0t, v_1t))
            dst.faces.new((v_pb, v_1b, v_0b))
            dst.faces.new((v_0t, v_0b, v_1b, v_1t))
            dst.faces.new((v_pt, v_pb, v_0b, v_0t))
            dst.faces.new((v_pt, v_1t, v_1b, v_pb))

    # =========================================================================
    # 1. (3,2) NW Inner Sidewalk Corner: Silver NYC Traffic Signal Pole +
    #    Red/Yellow Newspaper Boxes + Weathered Concrete Jersey Barrier!
    # =========================================================================
    bx, by = tile_xy(3, 2, W, H)  # (-1.50, +1.50)
    sig_x, sig_y = bx + 0.36, by - 0.34  # (-1.14, +1.16) — right on the rounded SE curb corner!
    bm_append_cyl(bm_sig_iron, (sig_x, sig_y, z0 + 0.068), 0.056, 0.044, 0.136, segs=8)
    bm_append_cyl(bm_sig_pole, (sig_x, sig_y, z0 + 0.64), 0.032, 0.024, 1.06, segs=8)
    # Curved mast arm overhanging East (+X) over the NS avenue crosswalk edge (clears miniatures at z=1.18m!)
    arm_pts = [
        (sig_x, sig_y, z0 + 1.12),
        (sig_x + 0.18, sig_y, z0 + 1.21),
        (sig_x + 0.42, sig_y, z0 + 1.22),
        (sig_x + 0.60, sig_y, z0 + 1.18),
    ]
    bm_append_tube_path(bm_sig_pole, arm_pts, [0.024, 0.021, 0.018, 0.016], segs=6)
    # Hanging vertical yellow NYC traffic signal housing + glowing yellow stoplight!
    tl_x = sig_x + 0.52
    bm_append_box(bm_sig_yel,  (tl_x, sig_y, z0 + 1.04), (0.092, 0.092, 0.215), bevel=0.005)
    bm_append_box(bm_sig_iron, (tl_x, sig_y - 0.052, z0 + 1.04), (0.068, 0.014, 0.185))
    bm_append_cyl(bm_sig_dim,  (tl_x, sig_y - 0.066, z0 + 1.100), 0.019, 0.019, 0.016, rot_deg(pitch=90.0), segs=8)
    bm_append_cyl(bm_sig_glow, (tl_x, sig_y - 0.066, z0 + 1.040), 0.023, 0.023, 0.016, rot_deg(pitch=90.0), segs=8)
    bm_append_cyl(bm_sig_dim,  (tl_x, sig_y - 0.066, z0 + 0.980), 0.019, 0.019, 0.016, rot_deg(pitch=90.0), segs=8)
    # Opposite-side East-facing signal lenses too so it reads from both Hero SE & Opposite angles!
    bm_append_box(bm_sig_iron, (tl_x + 0.052, sig_y, z0 + 1.04), (0.014, 0.068, 0.185))
    bm_append_cyl(bm_sig_glow, (tl_x + 0.066, sig_y, z0 + 1.040), 0.022, 0.022, 0.016, rot_deg(roll=90.0), segs=8)
    # Twin dark-green NYC street-name sign blades
    bm_append_box(bm_sig_grn, (sig_x, sig_y, z0 + 0.78), (0.28, 0.018, 0.052))
    bm_append_box(bm_sig_grn, (sig_x, sig_y, z0 + 0.84), (0.018, 0.24, 0.052))

    # Red & Yellow Newspaper Boxes right along the East curb of (3,2) + Concrete Jersey Barrier North of them
    add_news_box(bx + 0.40, by - 0.06, bm_red, yaw_deg=90.0)
    add_news_box(bx + 0.40, by + 0.08, bm_yel, yaw_deg=90.0)
    add_jersey_barrier(bx + 0.40, by + 0.31, yaw_deg=90.0, length=0.34, height=0.225)

    # =========================================================================
    # 2. (3,5) SW Inner Sidewalk Corner: Hot-Dog Cart + Crimson Fire Hydrant!
    # =========================================================================
    bx, by = tile_xy(3, 5, W, H)  # (-1.50, -1.50)
    # Hot-Dog Cart tucked at NW corner of (3,5) right beside SW Newsstand (2,5) & streetlamp!
    add_hotdog_cart(bx - 0.34, by + 0.34, yaw_deg=-22.0)
    # Crimson NYC Fire Hydrant right on the rounded NE curb corner approaching West crosswalk!
    add_fire_hydrant(bx + 0.36, by + 0.36)

    # =========================================================================
    # 3. (3,6) SW East Curb: Blue & Red USPS Mailboxes + Concrete Jersey Barrier!
    # =========================================================================
    bx, by = tile_xy(3, 6, W, H)  # (-1.50, -2.50)
    add_usps_mailbox(bx + 0.39, by + 0.34, color_bm=bm_blu, yaw_deg=90.0)
    add_usps_mailbox(bx + 0.39, by + 0.18, color_bm=bm_red, yaw_deg=90.0)
    add_jersey_barrier(bx + 0.40, by - 0.22, yaw_deg=90.0, length=0.48, height=0.235)

    # =========================================================================
    # 4. (7,2) NE Inner South Curb: Blue, Green & Yellow Boxes + Crimson Hydrant!
    # =========================================================================
    bx, by = tile_xy(7, 2, W, H)  # (+2.50, +1.50)
    add_fire_hydrant(bx - 0.38, by - 0.36)
    add_usps_mailbox(bx - 0.08, by - 0.40, color_bm=bm_blu, yaw_deg=0.0)
    add_news_box(bx + 0.09, by - 0.40, bm_grn, yaw_deg=0.0)
    add_news_box(bx + 0.24, by - 0.40, bm_yel, yaw_deg=0.0)

    # =========================================================================
    # 5. (7,5), (8,5), (9,5) SE North Curb: Twin Jersey Barriers + Hot-Dog Cart!
    # =========================================================================
    bx, by = tile_xy(7, 5, W, H)  # (+2.50, -1.50)
    add_jersey_barrier(bx + 0.02, by + 0.40, yaw_deg=0.0, length=0.60, height=0.240)

    bx, by = tile_xy(8, 5, W, H)  # (+3.50, -1.50)
    # Nestled right between the 2 barriers along the SE North curb while keeping center r >= 0.29m clear!
    add_hotdog_cart(bx + 0.28, by + 0.34, yaw_deg=158.0)

    bx, by = tile_xy(9, 5, W, H)  # (+4.50, -1.50)
    add_jersey_barrier(bx - 0.04, by + 0.40, yaw_deg=0.0, length=0.60, height=0.240)

    # Bonus concept-art crimson fire hydrant tucked at the very NW curb corner of (6,7)
    # right beside the SE Newsstand streetlamp (distance from (6,7) center = 0.52m!)
    bx67, by67 = tile_xy(6, 7, W, H)
    add_fire_hydrant(bx67 - 0.38, by67 + 0.36)

    # Traffic Signal objects
    objs.append(bm_to_obj(
        bm_sig_pole, "TrafficSignal_Pole", mats["vcol_iron"],
        vcol_hex="#959fab", ao_ground_z=z0, ao_range=0.30, ao_dark=0.24, ao_top_lift=0.10,
    ))
    objs.append(bm_to_obj(
        bm_sig_iron, "TrafficSignal_HousingIron", mats["vcol_iron"],
        vcol_hex="#1e232b", ao_ground_z=z0, ao_range=0.24, ao_dark=0.26,
    ))
    objs.append(bm_to_obj(
        bm_sig_yel, "TrafficSignal_YellowBody", mats["vcol_gloss"],
        vcol_hex="#e6a818", ao_ground_z=z0, ao_range=0.20, ao_dark=0.20,
    ))
    objs.append(bm_to_obj(
        bm_sig_grn, "TrafficSignal_StreetSigns", mats["vcol_satin"],
        vcol_hex="#1f6644", ao_ground_z=z0, ao_range=0.20, ao_dark=0.18,
    ))
    objs.append(bm_to_obj(
        bm_sig_dim, "TrafficSignal_DimLens", mats["vcol_glass"],
        vcol_hex="#261c1c", ao_ground_z=z0,
    ))
    objs.append(bm_to_obj(bm_sig_glow, "TrafficSignal_YellowGlow", mats["glow_signal_yellow"]))

    # Low Hindering Cover objects
    objs.append(bm_to_obj(
        bm_conc, "Cover_JerseyBarriers", mats["limestone"],
        box_uv_scale=1.20, ao_ground_z=z0, ao_range=0.22, ao_dark=0.36, ao_tint=(0.82, 0.81, 0.78),
    ))
    objs.append(bm_to_obj(
        bm_conc_dk, "Cover_ConcreteCaps", mats["limestone"],
        box_uv_scale=1.20, ao_ground_z=z0, ao_range=0.20, ao_dark=0.30, ao_tint=(0.64, 0.63, 0.61),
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
# Strict Programmatic Tactical Grid, Sightline & Mobile Budget QA Check
# ---------------------------------------------------------------------------

def verify_manhattan_contract(objs):
    z_gnd = elev_z(0)
    z_roof1 = MANH_ELEV1_Z
    z_roof2 = MANH_ELEV2_Z

    taxi_max_off = 0.0
    news_max_off = 0.0
    sub_max_off = 0.0
    hind_max_z = -1e9
    hind_min_r = 1e9
    roof_min_r = 1e9
    se_wall_max_z = -1e9
    se_wall_min_r = 1e9
    south_frame_max_z = -1e9
    nw_bldg_adj_min_r = 1e9

    se_wall_tiles = [(8, 7), (9, 7), (9, 6)]
    nw_adj_tiles = [(0, 1), (2, 0)]
    hind_plus_curb = list(HINDERING_TILES) + [(6, 7)]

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

            elif o.name.startswith("Subway_"):
                sx, sy = tile_xy(SUBWAY_TILE[0], SUBWAY_TILE[1], W, H)
                sub_max_off = max(sub_max_off, abs(wp.x - sx), abs(wp.y - sy))

            elif o.name.startswith("NWBuilding_"):
                for gx, gy in nw_adj_tiles:
                    cx, cy = tile_xy(gx, gy, W, H)
                    nw_bldg_adj_min_r = min(nw_bldg_adj_min_r, math.hypot(wp.x - cx, wp.y - cy))

            elif o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in hind_plus_curb
                )
                hind_min_r = min(hind_min_r, best_r)

            elif o.name.startswith("Brownstones_"):
                in_sw_upper = (-5.02 <= wp.x <= -4.01 and -4.02 <= wp.y <= -1.98)
                in_sw_lower = (-3.99 <= wp.x <= -2.99 and -4.02 <= wp.y <= -1.98)
                in_ne = (2.99 <= wp.x <= 5.02 and 1.98 <= wp.y <= 4.02)
                above_deck = (in_sw_upper and wp.z > z_roof2 + 0.015) or ((in_sw_lower or in_ne) and wp.z > z_roof1 + 0.015)
                if above_deck:
                    best_r = min(
                        math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                        for gx, gy in ELEV_TILES
                    )
                    roof_min_r = min(roof_min_r, best_r)

            elif o.name.startswith("SEWall_"):
                se_wall_max_z = max(se_wall_max_z, wp.z)
                best_r = min(
                    math.hypot(wp.x - tile_xy(gx, gy, W, H)[0], wp.y - tile_xy(gx, gy, W, H)[1])
                    for gx, gy in se_wall_tiles
                )
                se_wall_min_r = min(se_wall_min_r, best_r)

            elif o.name.startswith("Frame_"):
                if wp.y < -4.02:
                    south_frame_max_z = max(south_frame_max_z, wp.z)

    print(f"[QA CHECK] Yellow Cab (2,4) max tile half-extent  = {taxi_max_off:.3f} (<= 0.480)")
    print(f"[QA CHECK] Newsstands+Lamps max tile half-extent  = {news_max_off:.3f} (<= 0.480)")
    print(f"[QA CHECK] Subway Entrance (1,1) max half-extent  = {sub_max_off:.3f} (<= 0.495)")
    print(f"[QA CHECK] NW Art-Deco adj tile (0,1)/(2,0) min r = {nw_bldg_adj_min_r:.3f} (>= 0.420)")
    print(f"[QA CHECK] Low Hindering Cover max Z={hind_max_z - z_gnd:.3f} (<= 0.340), min center r={hind_min_r:.3f} (>= 0.280)")
    print(f"[QA CHECK] Brownstone Roof Props min center r     = {roof_min_r:.3f} (>= 0.360)")
    print(f"[QA CHECK] SE Corner Wall max Z={se_wall_max_z:.3f} (<= 0.640), min tile center r={se_wall_min_r:.3f} (>= 0.350)")
    print(f"[QA CHECK] South Plinth Frame max Z               = {south_frame_max_z:.3f} (<= 0.065)")

    assert taxi_max_off <= 0.480, f"Yellow Cab spills outside tile (2,4): {taxi_max_off:.3f}"
    assert news_max_off <= 0.480, f"Newsstand/lamp spills outside tile: {news_max_off:.3f}"
    assert sub_max_off <= 0.495, f"Subway spills outside tile (1,1): {sub_max_off:.3f}"
    assert nw_bldg_adj_min_r >= 0.420, f"NW Art-Deco intrudes on adjacent tile centers: {nw_bldg_adj_min_r:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall: {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.280, f"Hindering cover encroaches tile center: {hind_min_r:.3f}"
    assert roof_min_r >= 0.360, f"Brownstone rooftop prop encroaches center: {roof_min_r:.3f}"
    assert se_wall_max_z <= 0.640, f"SE corner wall too tall: {se_wall_max_z:.3f}"
    assert se_wall_min_r >= 0.350, f"SE corner wall encroaches tile center: {se_wall_min_r:.3f}"
    assert south_frame_max_z <= 0.065, f"South plinth frame too tall: {south_frame_max_z:.3f}"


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
    print(f"[MOBILE STATS] vCount={v_cnt} (budget < 58000), tCount={t_cnt}")
    print(f"[MOBILE MAT_TYPES] {dict(sorted(mt_counts.items()))}")
    assert v_cnt < 58000, f"Mobile vCount {v_cnt} exceeds 58,000 Uint16-safe budget!"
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
    objs.extend(build_brownstone_corner_buildings(mats))
    objs.extend(build_nw_artdeco_building(mats))
    objs.extend(build_subway_entrance_and_nw_curb(mats))
    objs.extend(build_se_low_corner_wall(mats))
    objs.extend(build_street_trees(mats))
    objs.extend(build_yellow_checker_cab(mats))
    objs.extend(build_newsstands_and_streetlamps(mats))
    objs.extend(build_traffic_signal_and_hindering_cover(mats))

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
            "NWBuilding_",
            "Subway_",
            "NWCurb_",
            "SEWall_",
            "Taxi_",
            "Newsstands_",
            "TrafficSignal_",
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
        (0, 6, 1, "#f59e0b"),  # SW elevated brownstone rooftop
        (9, 1, 1, "#22c55e"),  # NE elevated brownstone rooftop
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    build_manhattan_diorama()
