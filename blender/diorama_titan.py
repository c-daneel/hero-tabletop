"""
HERO-TABLETOP — Full-3D Sculpted Tabletop Diorama Board:
TITAN WASTELAND (24x16 Colossal) — AAA Concept-Exact PBR+AO Edition (v3 Overhaul)

Museum-grade sculpted alien wasteland diorama built strictly to the diorama_core.py
24x16 tactical square grid contract (TILE_SIZE=1.0, ELEV_H=0.45, WALK_EPS=0.008,
SLAB_BOT_Z=-0.380) and faithfully matching the approved Titan Wasteland concept art:

  1. Rich Weathered Textured PBR + Baked Ground/Crevice AO on EVERY architectural &
     terrain surface (ZERO flat plastic blocks!):
       - `Titan_RuinStone` (`shared_titan_ruin`, roughness=0.86, normal=1.25, AO):
         Central Shattered Citadel, 4 Quadrant Ruined Bunkers, all carved stone
         staircases, 4 chunky broken fluted temple columns, 7 monumental 3-arch
         perimeter aqueduct colonnades, crumbled rubble & toppled column drums.
       - `Titan_MarsRock` (`shared_titan_rock`, roughness=0.88, normal=1.25, AO):
         East & West sculpted Martian canyon cliff terraces, fractured canyon rim
         strata, dramatic tilted sandstone boulders, impact craters & rock cover.
       - `Titan_AlienArmor` (`shared_gunmetal_armor`, metallic=0.68, roughness=0.46,
         normal=1.15, AO): 4 massive broken Q-ship circular hull ring arches,
         4 crashed angled alien starship engines/thrusters & twisted hull debris.
       - `Titan_ObsidianVCol` (`make_vcol_mat` + `bake_miniature_ao_vcol`): 10 tall
         carved volcanic-obsidian alien obelisks with thin glowing magma-orange
         cracks (`#f97316`, emission=1.50) + 4 iconic floating gravity-defying
         obsidian monoliths hovering on clear translucent acrylic stands!
  2. Board Floor (`titan_board_*`, emission_strength=0.92): Deep burnt-terracotta
     desert tiles, dark charcoal fractured stone promenade with North & South
     circular alien medallions & glowing fiery magma-orange volcanic fissures.
  3. Matte-Black Museum Collector Base Plinth (`SLAB_BOT_Z=-0.38` to `-0.026`)
     cleanly framing the overhanging jagged burnt-terracotta canyon rim crust,
     keeping South center (`|bx| <= 7.35`) strictly low (`z <= 0.135m`).
  4. 18 Blocking Landmarks (all strictly `<= 0.488m` tile half-extent):
       - 4 MASSIVE Broken Ring-Shaped Alien Q-Ship Arches (`(11,3),(12,12),(20,5),(3,10)`)
       - 4 Crashed Angled Dark-Steel Alien Ship Engines (`(3,5),(20,10),(2,2),(21,13)`)
       - 10 Tall Carved Obsidian Alien Obelisks w/ Magma-Orange Cracks (`(8,3),(15,3),
         (8,12),(15,12),(9,6),(14,9),(9,9),(14,6),(7,7),(16,8)`)
  5. 28 Rim-Clustered Hindering Cover Tiles (`z <= 0.34m`, center `r >= 0.285m` clear):
     fallen fluted stone column drums, shattered alien hull plates & Martian boulders!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_titan.glb  (Draco-optimized)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_titan.json  (< 32,000 verts, Uint16-safe!)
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

# 4 Massive Broken Ring-Shaped Alien Q-Ship Arches (exact concept-art placement & symmetry!)
QSHIP_RING_TILES = [(11, 3), (12, 12), (20, 5), (3, 10)]

# 4 Crashed Angled Dark-Steel Alien Ship Engines / Thruster Wreckage
NACELLE_TILES = [(3, 5), (20, 10), (2, 2), (21, 13)]

# 10 Tall Carved Obsidian Alien Obelisks with Glowing Magma-Orange Cracks
MONOLITH_TILES = [
    (8, 3), (15, 3), (8, 12), (15, 12),
    (9, 6), (14, 9), (9, 9), (14, 6),
    (7, 7), (16, 8),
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
# Sculpted BMesh Primitives (Lean, Crisp, Outward-Normal Verified)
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


def bm_append_trap_box(bm, center, size, top_scale_x=0.78, top_scale_y=0.78,
                       rot_mat3=None, top_shift=(0.0, 0.0)):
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


def bm_append_fluted_column(bm, center, r_base, r_top, depth, rot_mat3=None,
                            flutes=8, flute_depth=0.16, jagged_top=0.0, seed=1):
    """Append a chunky deeply-fluted ancient temple stone column shaft or broken drum."""
    rng = random.Random(seed)
    n_pts = flutes * 2
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    hz = depth * 0.5
    tmp = bmesh.new()
    bot = []
    top = []
    # Optional diagonal shattered stone fracture angle across top face
    fract_ang = rng.uniform(0.0, 2.0 * math.pi)
    for k in range(n_pts):
        a = 2.0 * math.pi * k / n_pts
        f_mul = 1.0 if (k % 2 == 0) else (1.0 - flute_depth)
        ca, sa = math.cos(a), math.sin(a)
        dz_top = 0.0
        if jagged_top > 0.0:
            dz_top = jagged_top * (0.65 * math.cos(a - fract_ang) + 0.35 * rng.uniform(-1.0, 1.0))
        bot.append(tmp.verts.new(c + (rm @ Vector((ca * r_base * f_mul, sa * r_base * f_mul, -hz)))))
        top.append(tmp.verts.new(c + (rm @ Vector((ca * r_top * f_mul, sa * r_top * f_mul, +hz + dz_top)))))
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


def bm_append_faceted_rock(bm, center, radii, seed=1, rot_mat3=None,
                           z_floor=None, z_cap=None, sub=1,
                           clamp_tile=None, min_tile_r=None):
    """
    Append an angular chiseled low-poly Martian boulder (12 verts at sub=1).
    Optional `clamp_tile=(tx, ty, max_half)` & `min_tile_r` strictly guarantee
    zero tile overflow and exact center clearance on hindering/blocking tiles!
    """
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
    rx, ry, rz = radii
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    for v in tmp.verts:
        k = 0.76 + 0.44 * rng.random()
        p = Vector((v.co.x * rx * k, v.co.y * ry * k, v.co.z * rz * k))
        p = rm @ p + c
        if z_floor is not None and p.z < z_floor:
            p.z = z_floor
        if z_cap is not None and p.z > z_cap:
            p.z = z_cap
        if clamp_tile is not None:
            tx, ty, mh = clamp_tile
            p.x = max(tx - mh, min(tx + mh, p.x))
            p.y = max(ty - mh, min(ty + mh, p.y))
            if min_tile_r is not None:
                dx, dy = p.x - tx, p.y - ty
                r = math.hypot(dx, dy)
                if 1e-4 < r < min_tile_r:
                    sc = min_tile_r / r
                    p.x = max(tx - mh, min(tx + mh, tx + dx * sc))
                    p.y = max(ty - mh, min(ty + mh, ty + dy * sc))
        v.co = p
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_append_faceted_shard(bm, base_center, radii_xy, height, rot_mat3=None, sides=6,
                            tip_ratio=0.30, seed=1, skew=(0.0, 0.0), bottom_taper=0.0):
    """
    Append a dramatic angular chiseled volcanic black-obsidian diamond monolith shard.
    When `bottom_taper > 0`, tapers bottom into a sharp chiseled crystal point!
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
    z_mid = z_lo + (z_sh - z_lo) * 0.46

    angles = [2.0 * math.pi * i / sides + rng.uniform(-0.12, 0.12) for i in range(sides)]
    rad_j = [0.84 + 0.30 * rng.random() for _ in range(sides)]

    r_lo = [tmp.verts.new(_xform(Vector((
        math.cos(angles[i]) * rx * rad_j[i] * (0.76 if bottom_taper > 0 else 1.0),
        math.sin(angles[i]) * ry * rad_j[i] * (0.76 if bottom_taper > 0 else 1.0),
        z_lo,
    )))) for i in range(sides)]

    r_mid = [tmp.verts.new(_xform(Vector((
        math.cos(angles[i]) * rx * rad_j[i] * (1.16 if bottom_taper > 0 else 0.88) + sx * 0.42,
        math.sin(angles[i]) * ry * rad_j[i] * (1.16 if bottom_taper > 0 else 0.88) + sy * 0.42,
        z_mid + rng.uniform(-0.04, 0.04) * height,
    )))) for i in range(sides)]

    r_sh = [tmp.verts.new(_xform(Vector((
        math.cos(angles[i]) * rx * rad_j[i] * 0.72 + sx * 0.82,
        math.sin(angles[i]) * ry * rad_j[i] * 0.72 + sy * 0.82,
        z_sh + rng.uniform(-0.04, 0.04) * height,
    )))) for i in range(sides)]

    tip_v = tmp.verts.new(_xform(Vector((sx, sy, height))))

    if bottom_taper > 0.0:
        bot_tip = tmp.verts.new(_xform(Vector((-sx * 0.25, -sy * 0.25, 0.0))))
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
                             segs=9, rot_mat3=None, bevel_outer=0.022, z_stretch=1.0):
    """
    Sweep a crisp chamfered armored alien Q-Ship circular hull arc in local XZ plane
    (extruded along local Y in [-half_depth..+half_depth]).
    """
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    c = Vector(center)
    hd = half_depth
    bo = min(bevel_outer, half_depth * 0.42, (r_out - r_in) * 0.34)
    prof = [
        (r_in, -hd * 0.82),
        (r_in, +hd * 0.82),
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


def bm_to_pbr_obj(name, bm, mat, uv_scale=2.2, ground_z=0.0,
                  tint_srgb=(1.0, 1.0, 1.0), ao_range=0.38, ao_dark=0.34,
                  underside_dark=0.28, top_lift=0.08, smooth=False):
    """Finalize BMesh into an object with triplanar box UVs + baked ground/crevice AO!"""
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
    apply_box_uv_and_ao(
        obj,
        scale=uv_scale,
        ground_z=ground_z,
        ao_range=ao_range,
        ao_dark=ao_dark,
        underside_dark=underside_dark,
        top_lift=top_lift,
        tint_srgb=tint_srgb,
    )
    return obj


def bm_to_vcol_obj(name, bm, mat, base_hex, ground_z=0.0,
                   ao_range=0.36, ao_dark=0.34, top_lift=0.18,
                   underside_dark=0.30, smooth=False):
    """Finalize BMesh into a miniature hand-painted AO vertex-colored object!"""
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


def bm_to_obj(name, bm, mat, smooth=False):
    """Finalize a BMesh into a linked Blender Mesh Object (for emissives & clear acrylic)."""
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
# Full High-Resolution Shared PBR + Baked AO Material Suite
# ---------------------------------------------------------------------------

def build_materials():
    p = lambda fn: os.path.join(TEX_DIR, fn)

    # Board Surface PBR (deep burnt-terracotta + charcoal fractured stone + fiery magma fissures!)
    mat_board = make_textured_pbr_mat(
        "TitanBoardPBR",
        albedo_path=p("titan_board_albedo.jpg"),
        normal_path=p("titan_board_normal.png"),
        rough_path=p("titan_board_rough.jpg"),
        emissive_path=p("titan_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.86,
        normal_strength=1.10,
        emission_strength=0.92,
        mobile_mat_type=5,
        mobile_hex="#8f4526",
    )

    # Vertical board riser wall PBR (un-multiplied because build_carved_board_surface sets tile Col!)
    mat_board_wall = load_shared_pbr_mat(
        "TitanBoardRiserRock",
        "shared_titan_rock",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.88,
        normal_strength=1.20,
        mobile_mat_type=7,
        mobile_hex="#7b3a22",
        use_vcol_ao=False,
    )

    # 1. Weathered Ancient Alien Ruin Stone (Citadel, Bunkers, Stairs, Columns, Aqueducts, Cover)
    mat_ruin_stone = load_shared_pbr_mat(
        "Titan_RuinStone",
        "shared_titan_ruin",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.86,
        normal_strength=1.25,
        mobile_mat_type=7,
        mobile_hex="#4a3e38",
        use_vcol_ao=True,
    )

    # 2. Sculpted Martian Canyon Rock & Volcanic Boulders (Rim, Flank Cliffs, Craters, Boulders)
    mat_mars_rock = load_shared_pbr_mat(
        "Titan_MarsRock",
        "shared_titan_rock",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.88,
        normal_strength=1.25,
        mobile_mat_type=7,
        mobile_hex="#7b3a22",
        use_vcol_ao=True,
    )

    # 3. Weathered Dark Gunmetal Alien Hull Armor (Q-Ship Ring Arches, Crashed Ship Engines, Debris)
    mat_alien_armor = load_shared_pbr_mat(
        "Titan_AlienArmor",
        "shared_gunmetal_armor",
        tex_dir=TEX_DIR,
        metallic=0.68,
        roughness=0.46,
        normal_strength=1.15,
        mobile_mat_type=1,
        mobile_hex="#333944",
        use_vcol_ao=True,
    )

    # 4. Hand-Painted Miniature AO Vertex-Colored Materials (Collector Plinth & Chiseled Obsidian)
    mat_plinth_black = make_vcol_mat(
        "Titan_PlinthBlackVCol", roughness=0.72, metallic=0.08, mobile_mat_type=0,
    )
    mat_obsidian = make_vcol_mat(
        "Titan_ObsidianVCol", roughness=0.28, metallic=0.22, mobile_mat_type=0,
    )

    # 5. ACES-Safe Saturated Magma-Orange Energy Glow (rich deep molten ember, ZERO white blowout!)
    mat_magma_crack = make_diorama_mat(
        "Titan_MagmaOrange", "#ea580c", roughness=0.28, metallic=0.0,
        emission_hex="#ea580c", emission_strength=1.34, mobile_mat_type=3,
    )

    # 6. Crystal-Clear Translucent Acrylic Flight Stands for 4 Corner Floating Obsidian Monoliths
    mat_acrylic = make_diorama_mat(
        "Titan_AcrylicStand", "#dce8f5", roughness=0.06, metallic=0.05,
        alpha=0.28, mobile_mat_type=4,
    )

    return {
        "board": mat_board,
        "board_wall": mat_board_wall,
        "ruin_stone": mat_ruin_stone,
        "mars_rock": mat_mars_rock,
        "alien_armor": mat_alien_armor,
        "plinth_black": mat_plinth_black,
        "obsidian": mat_obsidian,
        "magma": mat_magma_crack,
        "acrylic": mat_acrylic,
    }


# ---------------------------------------------------------------------------
# 1. Carved 24x16 Titan Wasteland Board Surface
# ---------------------------------------------------------------------------

def build_titan_board(mats):
    objs = []
    rng = random.Random(202607)
    tile_specs = {}
    crater_tiles = set(NACELLE_TILES) | set(QSHIP_RING_TILES)

    for gy in range(H):
        for gx in range(W):
            d_var = rng.uniform(-0.020, 0.020)
            w_var = rng.uniform(-0.010, 0.010)
            is_promenade = (10 <= gx <= 13)

            if (gx, gy) in CITADEL_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#524740", d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#453a34", d_var * 0.5, 0.0),
                    "bevel_xy": 0.026,
                    "bevel_z": 0.016,
                    "shrink": 0.008,
                }
            elif (gx, gy) in BUNKER_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#50453e", d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#433832", d_var * 0.5, 0.0),
                    "bevel_xy": 0.026,
                    "bevel_z": 0.016,
                    "shrink": 0.008,
                }
            elif (gx, gy) in FLANK_CLIFF_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#5c4a3e", d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#7b3a22", d_var * 0.5, 0.01),
                    "bevel_xy": 0.026,
                    "bevel_z": 0.016,
                    "shrink": 0.008,
                }
            elif (gx, gy) in crater_tiles:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#6b321c", d_var * 0.7, w_var),
                    "side_srgb": hex_vary("#4f2313", d_var * 0.4, 0.0),
                    "bevel_xy": 0.016,
                    "bevel_z": 0.010,
                    "shrink": 0.004,
                }
            elif is_promenade:
                base_hex = "#584840" if gx in (11, 12) else "#74442e"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(base_hex, d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#4d2c1e", d_var * 0.5, 0.0),
                    "bevel_xy": 0.022,
                    "bevel_z": 0.014,
                    "shrink": 0.006,
                }
            else:
                checker = 0.008 if (gx + gy) % 2 == 0 else -0.008
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#944926", d_var * 0.8 + checker, w_var),
                    "side_srgb": hex_vary("#6e331a", d_var * 0.5, 0.0),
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
        wall_mat=mats["board_wall"],
        wall_uv_scale=2.0,
    )
    objs.append(board_obj)

    # Dark volcanic sub-groove shadow backing strictly below tile bevels (zero Z-fighting!)
    bm_back = bmesh.new()
    bm_append_box(bm_back, (0.0, 0.0, -0.064), (W + 0.02, H + 0.02, 0.056))
    objs.append(bm_to_vcol_obj(
        "Floor_GrooveBacking", bm_back, mats["plinth_black"], "#2b160e",
        ground_z=-0.09, ao_dark=0.10, top_lift=0.0,
    ))

    return objs


# ---------------------------------------------------------------------------
# 2. Matte-Black Collector Base Plinth & Sculpted Martian Canyon Rim
# ---------------------------------------------------------------------------

def build_plinth_and_canyon_rim(mats):
    objs = []
    bm_plinth = bmesh.new()
    bm_rock_mid = bmesh.new()
    bm_rock_dark = bmesh.new()
    bm_rock_sun = bmesh.new()
    bm_ruin_spill = bmesh.new()
    bm_basalt = bmesh.new()

    hw, hh = W * 0.5, H * 0.5  # 12.0, 8.0
    rim_x = 1.50   # Outer edge bx = +-13.50
    rim_y = 1.34   # Outer edge by = +-9.34
    ow = W + rim_x * 2.0  # 27.00
    oh = H + rim_y * 2.0  # 18.68

    # A. Sleek Matte-Black Museum Collector Base Plinth (SLAB_BOT_Z=-0.380 .. z=-0.026)
    skirt_bot = SLAB_BOT_Z
    skirt_top = -0.026
    skirt_h = skirt_top - skirt_bot
    skirt_zc = 0.5 * (skirt_bot + skirt_top)

    # Solid under-tray + thick recessed collector base bevel foot + 4 clean perimeter skirt walls
    bm_append_box(bm_plinth, (0.0, 0.0, skirt_bot + 0.036), (ow + 0.06, oh + 0.06, 0.072))
    bm_append_box(bm_plinth, (0.0, +(hh + rim_y * 0.5 + 0.02), skirt_zc), (ow, rim_y - 0.04, skirt_h))
    bm_append_box(bm_plinth, (0.0, -(hh + rim_y * 0.5 + 0.02), skirt_zc), (ow, rim_y - 0.04, skirt_h))
    bm_append_box(bm_plinth, (-(hw + rim_x * 0.5 + 0.02), 0.0, skirt_zc), (rim_x - 0.04, H + 0.08, skirt_h))
    bm_append_box(bm_plinth, (+(hw + rim_x * 0.5 + 0.02), 0.0, skirt_zc), (rim_x - 0.04, H + 0.08, skirt_h))

    # B. Overhanging Cracked Terracotta Desert Rim Crust atop the Black Plinth
    #    Bottom at z=-0.026, top at z=+0.024, proud by 20mm outside plinth (ZERO Z-fighting!)
    #    Strictly outside |bx| >= 12.04 or |by| >= 8.04!
    apron_z_bot = -0.026
    apron_z_top = +0.024
    apron_h = apron_z_top - apron_z_bot
    apron_zc = 0.5 * (apron_z_bot + apron_z_top)

    bm_append_box(bm_rock_mid, (0.0, +(hh + 0.04 + (rim_y - 0.02) * 0.5), apron_zc), (ow + 0.04, rim_y - 0.02, apron_h))
    bm_append_box(bm_rock_mid, (0.0, -(hh + 0.04 + (rim_y - 0.02) * 0.5), apron_zc), (ow + 0.04, rim_y - 0.02, apron_h))
    bm_append_box(bm_rock_mid, (-(hw + 0.04 + (rim_x - 0.02) * 0.5), 0.0, apron_zc), (rim_x - 0.02, H + 0.12, apron_h))
    bm_append_box(bm_rock_mid, (+(hw + 0.04 + (rim_x - 0.02) * 0.5), 0.0, apron_zc), (rim_x - 0.02, H + 0.12, apron_h))

    rng = random.Random(7702)

    # C. Sculpted Multi-Tier Jagged Martian Canyon Rim Terraces & Sandstone Outcrops
    # 1. North Rim Terraces (by in [+8.16..+9.30])
    for ix in range(22):
        tx = -11.6 + ix * (23.2 / 21.0)
        in_nw_aq = (-8.0 <= tx <= -4.1)
        in_ne_aq = (+4.1 <= tx <= +8.0)
        if in_nw_aq or in_ne_aq:
            bm_append_trap_box(
                bm_rock_sun, (tx, +8.74, apron_z_top + 0.052),
                (1.24, 1.08, 0.104), 0.88, 0.84,
            )
            bm_append_trap_box(
                bm_rock_dark, (tx, +9.16, apron_z_top + 0.15),
                (1.16, 0.36, 0.30), 0.68, 0.60, rot_deg(0, 0, rng.uniform(-8, 8)),
            )
            continue
        if abs(tx) < 1.75:
            # Fractured dark stone promenade spill + low volcanic rubble at North center
            bm_append_trap_box(
                bm_rock_mid, (tx, +8.68, apron_z_top + 0.040),
                (1.18, 0.98, 0.080), 0.86, 0.82, rot_deg(0, 0, rng.uniform(-7, 7)),
            )
            bm_append_box(
                bm_ruin_spill,
                (tx * 0.92, +8.44 + rng.uniform(-0.08, 0.08), apron_z_top + 0.096),
                (rng.uniform(0.56, 0.82), rng.uniform(0.44, 0.60), 0.048),
                rot_deg(rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-14, 14)),
            )
            bm_append_faceted_rock(
                bm_rock_dark, (tx + rng.uniform(-0.2, 0.2), +9.06, apron_z_top + 0.12),
                (0.44, 0.26, 0.16), seed=780 + ix, z_floor=apron_z_top - 0.01, sub=1,
            )
            continue
        # Bold jagged stratified Martian sandstone canyon crags along North rim!
        h_crag = rng.uniform(0.28, 0.50)
        bm_append_trap_box(
            bm_rock_dark if ix % 2 == 0 else bm_rock_mid,
            (tx, +8.78 + rng.uniform(-0.12, 0.14), apron_z_top + h_crag * 0.5 - 0.01),
            (rng.uniform(1.12, 1.50), rng.uniform(0.86, 1.06), h_crag),
            0.66, 0.62, rot_deg(0, 0, rng.uniform(-14, 14)),
        )
        bm_append_trap_box(
            bm_rock_sun if ix % 3 == 0 else bm_rock_mid,
            (tx + rng.uniform(-0.15, 0.15), +8.98, apron_z_top + h_crag + 0.07),
            (rng.uniform(0.70, 0.98), rng.uniform(0.48, 0.66), rng.uniform(0.14, 0.24)),
            0.60, 0.58, rot_deg(0, 0, rng.uniform(-18, 18)),
        )

    # Signature Dramatic Tilted Martian Sandstone Boulder Outcrops flanking North Promenade!
    north_boulders = [
        (-2.55, +8.70, (0.88, 0.52, 0.72), rot_deg(14, -22, 24), 101, bm_rock_sun),
        (-3.52, +8.58, (0.54, 0.36, 0.42), rot_deg(-8, 14, -16), 102, bm_rock_dark),
        (-2.00, +8.92, (0.44, 0.30, 0.36), rot_deg(10, -10, 12), 107, bm_rock_mid),
        (+2.80, +8.72, (0.94, 0.54, 0.78), rot_deg(12, 24, -26), 103, bm_rock_sun),
        (+3.76, +8.58, (0.54, 0.38, 0.44), rot_deg(6, -16, 20), 104, bm_rock_dark),
        (+2.12, +8.94, (0.44, 0.30, 0.38), rot_deg(-8, 12, -15), 108, bm_rock_mid),
        (-10.15, +8.74, (0.78, 0.48, 0.56), rot_deg(10, -16, 18), 105, bm_rock_sun),
        (+10.15, +8.74, (0.78, 0.48, 0.56), rot_deg(-8, 18, -20), 106, bm_rock_sun),
    ]
    for bx_r, by_r, rads, rm_r, sd, target_bm in north_boulders:
        bm_append_faceted_rock(
            target_bm, (bx_r, by_r, apron_z_top + rads[2] * 0.48),
            rads, seed=sd, rot_mat3=rm_r, z_floor=apron_z_top - 0.02, sub=1,
        )

    # 2. West & East Dramatic Layered Martian Canyon Cliff Walls (|bx| in [12.16..13.48])
    for side_sign in (-1.0, 1.0):
        for iy in range(16):
            ty = -7.2 + iy * (14.4 / 15.0)
            near_cliff = abs(ty) <= 3.2
            h_crag = rng.uniform(0.36, 0.54) if near_cliff else rng.uniform(0.18, 0.34)
            cx_r = side_sign * (hw + 0.78 + rng.uniform(-0.10, 0.14))
            bm_append_trap_box(
                bm_rock_dark if iy % 2 == 0 else bm_rock_mid,
                (cx_r, ty, apron_z_top + h_crag * 0.5 - 0.01),
                (rng.uniform(1.02, 1.28), rng.uniform(0.98, 1.26), h_crag),
                0.70, 0.72, rot_deg(0, 0, rng.uniform(-10, 10)),
            )
            bm_append_trap_box(
                bm_rock_sun if iy % 3 == 0 else bm_rock_mid,
                (side_sign * (hw + 1.14), ty + rng.uniform(-0.14, 0.14), apron_z_top + h_crag + 0.065),
                (rng.uniform(0.48, 0.64), rng.uniform(0.72, 0.98), rng.uniform(0.14, 0.24)),
                0.64, 0.68, rot_deg(0, 0, rng.uniform(-12, 12)),
            )
            # Bold jagged volcanic sandstone & dark obsidian crag outcrops along flanks (concept art!)
            if iy in (1, 4, 7, 10, 13):
                bm_append_faceted_rock(
                    bm_rock_sun if iy % 2 == 0 else bm_rock_dark,
                    (side_sign * 13.08, ty + rng.uniform(-0.2, 0.2), apron_z_top + h_crag + 0.14),
                    (0.40, 0.50, 0.36), seed=210 + iy + (50 if side_sign > 0 else 0),
                    rot_mat3=rot_deg(rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 90)),
                    z_floor=apron_z_top, sub=1,
                )

        # Signature Dark Volcanic Basalt Spires perched on West/East outer canyon ledges (concept art!)
        for by_s, sh_s, sd_s in [(-5.4, 0.68, 281), (+5.6, 0.72, 282)]:
            bm_append_faceted_shard(
                bm_basalt, (side_sign * 12.82, by_s, apron_z_top + 0.16),
                (0.20, 0.24), sh_s,
                rot_mat3=rot_deg(rng.uniform(-12, 12), side_sign * 10.0, rng.uniform(0, 60)),
                sides=5, tip_ratio=0.45, seed=sd_s + (10 if side_sign > 0 else 0),
            )

    # 3. South Front Rim (by in [-9.32..-8.12]):
    #    STRICT CONTRACT: Central South front (|bx| <= 7.35) stays <= 0.135m tall
    #    so Hero 3/4 & Low Tabletop cameras NEVER get blocked!
    for ix in range(18):
        tx = -11.2 + ix * (22.4 / 17.0)
        if abs(tx) <= 7.30:
            h_low = rng.uniform(0.036, 0.080)
            bm_append_trap_box(
                bm_rock_sun if ix % 3 == 0 else (bm_rock_dark if ix % 4 == 1 else bm_rock_mid),
                (tx, -8.68 + rng.uniform(-0.12, 0.10), apron_z_top + h_low * 0.5 - 0.01),
                (rng.uniform(1.16, 1.48), rng.uniform(0.84, 1.06), h_low),
                0.78, 0.74, rot_deg(0, 0, rng.uniform(-8, 8)),
            )
        else:
            bm_append_trap_box(
                bm_rock_sun, (tx, -8.74, apron_z_top + 0.044),
                (1.44, 1.08, 0.088), 0.88, 0.85,
            )

    # Low chiseled terracotta sandstone boulders along South front (strictly capped <= 0.128m!)
    south_rocks = [
        (-6.2, -8.68, (0.58, 0.36, 0.095), 301, bm_rock_sun),
        (-5.3, -8.84, (0.44, 0.30, 0.088), 302, bm_rock_dark),
        (-3.5, -8.72, (0.52, 0.32, 0.084), 303, bm_rock_mid),
        (+3.7, -8.74, (0.56, 0.34, 0.088), 304, bm_rock_dark),
        (+5.4, -8.68, (0.60, 0.36, 0.096), 305, bm_rock_sun),
        (+6.3, -8.86, (0.42, 0.28, 0.088), 306, bm_rock_mid),
    ]
    for sx_b, sy_b, rads, sd, t_bm in south_rocks:
        bm_append_faceted_rock(
            t_bm, (sx_b, sy_b, apron_z_top + 0.042),
            rads, seed=sd, rot_mat3=rot_deg(0, 0, rng.uniform(-30, 30)),
            z_floor=apron_z_top - 0.01, z_cap=0.128, sub=1,
        )

    # 4. 4 Flat Outer-Corner Shelf Pads for the Crystal-Clear Flight Stands (NW/NE/SW/SE)
    #    Top surface at z = 0.088 -> clear acrylic disc bottom sits at z = 0.100 (+12mm, ZERO Z-fighting!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx_c = sx * 12.60
            cy_c = sy * 8.58
            bm_append_trap_box(
                bm_rock_sun, (cx_c, cy_c, apron_z_top + 0.032),
                (1.22, 1.14, 0.064), 0.90, 0.90,
            )

    objs.append(bm_to_vcol_obj(
        "Frame_PlinthBlack", bm_plinth, mats["plinth_black"], "#0f1014",
        ground_z=SLAB_BOT_Z, ao_range=0.16, ao_dark=0.20, top_lift=0.03, underside_dark=0.12,
    ))
    objs.append(bm_to_pbr_obj(
        "Rim_MarsRockMid", bm_rock_mid, mats["mars_rock"], uv_scale=2.4, ground_z=0.0,
        tint_srgb=(0.94, 0.90, 0.88), ao_range=0.32, ao_dark=0.28, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_obj(
        "Rim_MarsRockDark", bm_rock_dark, mats["mars_rock"], uv_scale=2.3, ground_z=0.0,
        tint_srgb=(0.76, 0.70, 0.66), ao_range=0.38, ao_dark=0.34, top_lift=0.05,
    ))
    objs.append(bm_to_pbr_obj(
        "Rim_MarsRockSun", bm_rock_sun, mats["mars_rock"], uv_scale=2.4, ground_z=0.0,
        tint_srgb=(1.0, 0.98, 0.95), ao_range=0.28, ao_dark=0.24, top_lift=0.10,
    ))
    objs.append(bm_to_pbr_obj(
        "Rim_PromenadeSlabs", bm_ruin_spill, mats["ruin_stone"], uv_scale=2.0, ground_z=0.04,
        tint_srgb=(0.92, 0.88, 0.86), ao_range=0.18, ao_dark=0.26,
    ))
    objs.append(bm_to_vcol_obj(
        "Rim_BasaltSpires", bm_basalt, mats["obsidian"], "#262530",
        ground_z=0.14, ao_range=0.35, ao_dark=0.34, top_lift=0.22,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. 7 Monumental Weathered 3-Arch Ancient Stone Colonnade Aqueducts
# ---------------------------------------------------------------------------

def _append_aqueduct_segment(bm_stone, bm_light, bm_dark, center_xy, z_base, yaw_deg,
                             n_arches=3, arch_span=1.08, pier_w=0.32, depth=0.46,
                             pier_h=0.54, arch_r=0.36, broken_end=1, low_stub=False, seed=1):
    """
    Append a bold monumental weathered multi-arch stone aqueduct colonnade with heavy
    stepped piers, overhanging carved capitals, true hollow 5-voussoir arches, bold
    protruding keystones, heavy entablature cornice & jagged ruined aqueduct parapets!
    """
    rng = random.Random(seed)
    rm = rot_deg(0, 0, yaw_deg)
    orig = Vector((center_xy[0], center_xy[1], z_base))

    def lp(u, v, z):
        return orig + (rm @ Vector((u, v, z)))

    n_piers = n_arches + 1
    total_len = n_arches * arch_span
    u_start = -total_len * 0.5

    # Piers (wide stepped base footing + heavy masonry column pier + overhanging capital)
    for pi in range(n_piers):
        u_p = u_start + pi * arch_span
        is_end_broken = (broken_end > 0 and pi == n_piers - 1) or (broken_end < 0 and pi == 0)
        ph = pier_h * (0.84 if is_end_broken and low_stub else 1.0)
        bm_append_box(bm_dark, lp(u_p, 0.0, 0.068), (pier_w + 0.12, depth + 0.12, 0.136), rm)
        bm_append_box(bm_stone, lp(u_p, 0.0, 0.12 + ph * 0.5), (pier_w, depth, ph), rm)
        bm_append_box(bm_light, lp(u_p, 0.0, 0.12 + ph + 0.042), (pier_w + 0.10, depth + 0.09, 0.084), rm)

    spring_z = 0.12 + pier_h + 0.024
    crown_z = spring_z + arch_r
    lintel_z = crown_z + (0.120 if not low_stub else 0.100)

    for ai in range(n_arches):
        u_mid = u_start + (ai + 0.5) * arch_span
        is_crumbled_arch = low_stub and ((broken_end > 0 and ai == n_arches - 1) or (broken_end < 0 and ai == 0))

        # 5 thick stone voussoirs forming a true hollow semicircular Roman/Titan arch!
        n_v = 5
        for vi in range(n_v):
            if is_crumbled_arch and vi in (3, 4):
                continue
            a0 = math.pi * (vi / float(n_v))
            a1 = math.pi * ((vi + 1) / float(n_v))
            am = 0.5 * (a0 + a1)
            r_mid = arch_r + 0.072
            vu = u_mid - math.cos(am) * r_mid
            vz = spring_z + math.sin(am) * r_mid
            ang_deg = math.degrees(am) - 90.0
            is_key = (vi == 2)
            v_thick = 0.155 if is_key else 0.124
            v_len = (math.pi * r_mid / n_v) + 0.036
            v_dep = depth + (0.056 if is_key else 0.016)
            target = bm_light if is_key else bm_stone
            bm_append_box(target, lp(vu, 0.0, vz), (v_len, v_dep, v_thick), rm @ rot_deg(0, -ang_deg, 0))

        if is_crumbled_arch:
            continue

        # Recessed spandrel masonry haunches above arch shoulders (inset 20mm -> zero Z-fighting!)
        for su in (-1.0, 1.0):
            bm_append_box(
                bm_dark,
                lp(u_mid + su * (arch_span * 0.34), 0.0, spring_z + arch_r * 0.64),
                (arch_span * 0.30, depth - 0.040, arch_r * 0.72),
                rm,
            )

        # Heavy overhanging stone entablature cornice slab
        seg_w = arch_span + (0.05 if ai < n_arches - 1 else -0.02)
        bm_append_box(
            bm_light,
            lp(u_mid, 0.0, lintel_z),
            (seg_w, depth + 0.09, 0.092),
            rm,
        )

        # Jagged ruined open top aqueduct channel parapet curbs
        for sv in (-1.0, 1.0):
            if ai == n_arches - 1 and sv > 0:
                continue
            curb_h = rng.uniform(0.08, 0.12) if low_stub else rng.uniform(0.11, 0.18)
            curb_len = seg_w * (0.64 if ai == n_arches - 1 else 0.94)
            curb_u = u_mid - (seg_w * 0.14 if ai == n_arches - 1 else 0.0)
            bm_append_box(
                bm_stone,
                lp(curb_u, sv * (depth * 0.44), lintel_z + 0.044 + curb_h * 0.5),
                (curb_len, 0.096, curb_h),
                rm,
            )

    # Tumbled weathered stone rubble blocks around pier feet
    for bi in range(3):
        fu = rng.uniform(-total_len * 0.44, total_len * 0.44)
        fv = rng.choice([-1.0, 1.0]) * (depth * 0.5 + 0.12)
        bm_append_box(
            bm_dark if bi % 2 == 0 else bm_stone,
            lp(fu, fv, 0.062),
            (rng.uniform(0.16, 0.26), rng.uniform(0.14, 0.22), rng.uniform(0.10, 0.16)),
            rm @ rot_deg(0, 0, rng.uniform(-35, 35)),
        )


def build_ruined_aqueducts(mats):
    objs = []
    bm_stone = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()

    z_rim = 0.072  # Seated solidly into rim foundation terrace

    # 1. North-West Grand 3-Arch Aqueduct (top-left of concept art, height ~1.28m!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-6.05, +8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=1.08, pier_w=0.32, depth=0.46,
        pier_h=0.56, arch_r=0.36, broken_end=1, low_stub=False, seed=401,
    )
    # 2. North-East Grand 3-Arch Aqueduct (top-right of concept art, height ~1.26m!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(+6.10, +8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=1.08, pier_w=0.32, depth=0.46,
        pier_h=0.54, arch_r=0.36, broken_end=-1, low_stub=False, seed=402,
    )
    # 3. West-South Grand 3-Arch Colonnade (mid-left of concept art!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-12.74, -1.70), z_base=z_rim + 0.08, yaw_deg=90.0,
        n_arches=3, arch_span=1.06, pier_w=0.31, depth=0.44,
        pier_h=0.52, arch_r=0.35, broken_end=1, low_stub=False, seed=403,
    )
    # 4. West-North Ruined 2-Arch Colonnade (upper-left of concept art!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-12.74, +4.90), z_base=z_rim + 0.06, yaw_deg=90.0,
        n_arches=2, arch_span=1.04, pier_w=0.30, depth=0.44,
        pier_h=0.46, arch_r=0.34, broken_end=-1, low_stub=False, seed=404,
    )
    # 5. East Grand 3-Arch Colonnade (right rim balancing the colossal 24x16 board!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(+12.74, +1.15), z_base=z_rim + 0.08, yaw_deg=90.0,
        n_arches=3, arch_span=1.06, pier_w=0.31, depth=0.44,
        pier_h=0.52, arch_r=0.35, broken_end=-1, low_stub=False, seed=405,
    )
    # 6. South-West Bold 3-Arch Colonnade (foreground-left of concept art!
    #    Inner edge |bx| = 9.55 - 1.50 - 0.22 = 7.83 > 7.35 -> South center stays 100% open & low!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(-9.55, -8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=1.00, pier_w=0.28, depth=0.42,
        pier_h=0.42, arch_r=0.32, broken_end=1, low_stub=False, seed=406,
    )
    # 7. South-East Bold 3-Arch Colonnade (foreground-right of concept art!
    #    Inner edge |bx| = 7.83 > 7.35 -> South center stays 100% open & low!)
    _append_aqueduct_segment(
        bm_stone, bm_light, bm_dark,
        center_xy=(+9.55, -8.74), z_base=z_rim, yaw_deg=0.0,
        n_arches=3, arch_span=1.00, pier_w=0.28, depth=0.42,
        pier_h=0.42, arch_r=0.32, broken_end=-1, low_stub=False, seed=407,
    )

    objs.append(bm_to_pbr_obj(
        "Aqueduct_StoneMain", bm_stone, mats["ruin_stone"], uv_scale=2.2, ground_z=z_rim,
        tint_srgb=(0.94, 0.91, 0.89), ao_range=0.44, ao_dark=0.34, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_obj(
        "Aqueduct_StoneTrim", bm_light, mats["ruin_stone"], uv_scale=2.0, ground_z=z_rim,
        tint_srgb=(1.0, 0.99, 0.97), ao_range=0.36, ao_dark=0.24, top_lift=0.10,
    ))
    objs.append(bm_to_pbr_obj(
        "Aqueduct_StoneBase", bm_dark, mats["ruin_stone"], uv_scale=2.2, ground_z=z_rim,
        tint_srgb=(0.74, 0.70, 0.68), ao_range=0.46, ao_dark=0.38, top_lift=0.04,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 4. 4 Iconic Floating Gravity-Defying Obsidian Monoliths on Clear Acrylic Pegs
# ---------------------------------------------------------------------------

def build_corner_floating_shards(mats):
    objs = []
    bm_acrylic = bmesh.new()
    bm_obs = bmesh.new()

    # Perched boldly at all 4 outer corners strictly outside [-12.04..+12.04] x [-8.04..+8.04]
    # Disc r=0.44 at (±12.60, ±8.58) -> inner disc edge at 12.16 / 8.14 (ZERO intrusion!)
    corner_specs = [
        # (cx, cy, peg_h, shard_h, shard_r, tilt_eul_deg, seed)
        (-12.60, +8.58, 0.70, 1.52, (0.39, 0.33), (-10, +13, +24), 501),  # NW
        (+12.60, +8.58, 0.72, 1.54, (0.40, 0.34), (-10, -14, -30), 502),  # NE
        (-12.60, -8.58, 0.60, 1.36, (0.36, 0.30), (+11, +12, -22), 503),  # SW
        (+12.60, -8.58, 0.60, 1.38, (0.37, 0.31), (+10, -13, +28), 504),  # SE
    ]
    z_pad_top = 0.088

    for cx, cy, peg_h, sh_h, sh_r, tilt, sd in corner_specs:
        # Crystal-Clear Circular Acrylic Tabletop Flight-Stand Disc (+12mm above pad -> ZERO Z-fighting!)
        disc_z0 = z_pad_top + 0.012
        disc_thick = 0.020
        bm_append_cyl(
            bm_acrylic, (cx, cy, disc_z0 + disc_thick * 0.5),
            0.44, 0.425, disc_thick, None, segs=16,
        )
        # Stepped acrylic center socket collar
        collar_z0 = disc_z0 + disc_thick
        bm_append_cyl(
            bm_acrylic, (cx, cy, collar_z0 + 0.022),
            0.084, 0.054, 0.044, None, segs=10,
        )
        # Slim vertical clear acrylic flight stand rod
        peg_z0 = collar_z0 + 0.040
        bm_append_cyl(
            bm_acrylic, (cx, cy, peg_z0 + peg_h * 0.5),
            0.027, 0.024, peg_h, None, segs=8,
        )

        # Hovering Tall Faceted Volcanic Black-Obsidian Diamond Monolith (~0.56m above sand!)
        rm_sh = rot_deg(*tilt)
        shard_base = Vector((cx, cy, peg_z0 + peg_h - 0.14))
        bm_append_faceted_shard(
            bm_obs, shard_base, sh_r, sh_h,
            rot_mat3=rm_sh, sides=6, tip_ratio=0.32, seed=sd,
            skew=(0.06, -0.04), bottom_taper=0.28,
        )
        # Secondary cleaved diamond facet shoulder catching sharp specular edge highlights!
        bm_append_faceted_shard(
            bm_obs, shard_base + (rm_sh @ Vector((sh_r[0] * 0.42, 0.03, sh_h * 0.22))),
            (sh_r[0] * 0.52, sh_r[1] * 0.46), sh_h * 0.62,
            rot_mat3=rm_sh @ rot_deg(6, 10, 42), sides=5, tip_ratio=0.34, seed=sd + 10,
            bottom_taper=0.28,
        )
        bm_append_faceted_shard(
            bm_obs, shard_base + (rm_sh @ Vector((-sh_r[0] * 0.34, -0.04, sh_h * 0.16))),
            (sh_r[0] * 0.44, sh_r[1] * 0.40), sh_h * 0.52,
            rot_mat3=rm_sh @ rot_deg(-8, -12, -36), sides=5, tip_ratio=0.36, seed=sd + 20,
            bottom_taper=0.25,
        )

    objs.append(bm_to_obj("Stand_AcrylicFlight", bm_acrylic, mats["acrylic"], smooth=True))
    objs.append(bm_to_vcol_obj(
        "Stand_ObsidianMonoliths", bm_obs, mats["obsidian"], "#2c2b38",
        ground_z=0.52, ao_range=0.45, ao_dark=0.34, top_lift=0.32, underside_dark=0.36,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 5. Central Shattered Citadel, 4 Ruined Corner Platforms & Sculpted Canyon Cliffs
# ---------------------------------------------------------------------------

def build_elevated_ruin_architecture(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    # A. 19 Broad Carved Stone Staircases (EVERY landing tile verified 100% CLEAR!)
    stair_defs = [
        # Grand Central Shattered Citadel (broad grand stone stairs on all 4 sides!)
        ("Citadel_N", 11, 6, "-Y", 0.86, 0.46),   # lands on clear (11,5)
        ("Citadel_S", 12, 9, "+Y", 0.90, 0.48),   # lands on clear (12,10) — grand front stair!
        ("Citadel_SC", 11, 8, "+Y", 0.80, 0.42),  # lands on clear (11,9)
        ("Citadel_W", 10, 7, "+X", 0.86, 0.46),   # lands on clear (9,7)
        ("Citadel_E", 13, 8, "-X", 0.86, 0.46),   # lands on clear (14,8)

        # 4 Symmetric Quadrant Ruined Stone Platforms (2 broad carved stairs each!)
        ("NW_S", 5, 5, "+Y", 0.78, 0.42),         # lands on clear (5,6)
        ("NW_E", 6, 4, "-X", 0.78, 0.42),         # lands on clear (7,4)
        ("NE_S", 18, 5, "+Y", 0.78, 0.42),        # lands on clear (18,6)
        ("NE_W", 17, 4, "+X", 0.78, 0.42),        # lands on clear (16,4)
        ("SW_N", 5, 10, "-Y", 0.78, 0.42),        # lands on clear (5,9)
        ("SW_E", 6, 11, "-X", 0.78, 0.42),        # lands on clear (7,11)
        ("SE_N", 18, 10, "-Y", 0.78, 0.42),       # lands on clear (18,9)
        ("SE_W", 17, 11, "+X", 0.78, 0.42),       # lands on clear (16,11)

        # East & West Rocky Canyon Cliff Ridges (3 sculpted stone/rock stairs each!)
        ("WCliff_N", 1, 6, "-Y", 0.72, 0.38),     # lands on clear (1,5)
        ("WCliff_S", 1, 9, "+Y", 0.72, 0.38),     # lands on clear (1,10)
        ("WCliff_E", 1, 7, "-X", 0.72, 0.38),     # lands on clear (2,7)
        ("ECliff_N", 22, 6, "-Y", 0.72, 0.38),    # lands on clear (22,5)
        ("ECliff_S", 22, 9, "+Y", 0.72, 0.38),    # lands on clear (22,10)
        ("ECliff_W", 22, 8, "+X", 0.72, 0.38),    # lands on clear (21,8)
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

        is_cliff_st = tag.startswith(("WCliff_", "ECliff_"))
        st_mat = mats["mars_rock"] if is_cliff_st else mats["ruin_stone"]
        st_objs = build_sculpted_staircase(
            f"Stairs_{tag}", cx, cy, z0, z1, d, w_st,
            st_mat, steps=5, run=run,
            side_curbs=True, curb_mat=st_mat,
        )
        # Apply crisp world-space triplanar UVs + ground-contact AO to EVERY stair & curb!
        for idx_s, so in enumerate(st_objs):
            tint = (0.98, 0.96, 0.94) if idx_s == 0 else (0.76, 0.72, 0.70)
            apply_box_uv_and_ao(
                so, scale=1.9, ground_z=z0, ao_range=0.34, ao_dark=0.32,
                top_lift=0.08, tint_srgb=tint,
            )
        objs.extend(st_objs)

    # B. Weathered Ancient Stone Bastion Facades, Chipped Cornices, Pilasters & Crumbled Corner Rubble
    bm_stone = bmesh.new()
    bm_light = bmesh.new()
    bm_dark = bmesh.new()
    bm_cols = bmesh.new()
    bm_cols_trim = bmesh.new()
    bm_cliff = bmesh.new()
    bm_cliff_dk = bmesh.new()
    bm_cliff_sun = bmesh.new()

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
            # Main masonry wall panel proud of tile riser (+28mm -> ZERO Z-fighting!)
            wx = tx + nx * 0.526
            wy = ty + ny * 0.526
            sz_panel = (0.052, 0.96, 0.39) if is_x else (0.96, 0.052, 0.39)
            bm_append_box(bm_stone, (wx, wy, z0 + 0.215), sz_panel)
            # Heavy stepped temple base footing (+24mm proud of wall)
            wx_f = tx + nx * 0.552
            wy_f = ty + ny * 0.552
            sz_foot = (0.058, 0.98, 0.105) if is_x else (0.98, 0.058, 0.105)
            bm_append_box(bm_dark, (wx_f, wy_f, z0 + 0.052), sz_foot)
            # Chipped weathered overhanging cornice slab (2 segmented stones with subtle ruin gap!)
            for c_seg in (-0.25, +0.25):
                if rng.random() < 0.12:
                    continue
                seg_l = rng.uniform(0.42, 0.47)
                wx_c = tx + nx * 0.550 + (0.0 if is_x else c_seg)
                wy_c = ty + ny * 0.550 + (c_seg if is_x else 0.0)
                sz_corn = (0.058, seg_l, 0.066) if is_x else (seg_l, 0.058, 0.066)
                bm_append_box(
                    bm_light, (wx_c, wy_c, z1 - 0.048), sz_corn,
                    rot_deg(rng.uniform(-2.0, 2.0), rng.uniform(-2.0, 2.0), 0.0),
                )
            # Carved temple wall buttress pilaster at center-edge
            px = tx + nx * 0.562
            py = ty + ny * 0.562
            sz_pil = (0.056, 0.17, 0.36) if is_x else (0.17, 0.056, 0.36)
            bm_append_box(bm_dark, (px, py, z0 + 0.22), sz_pil)

    # Dramatic Crumbled Masonry Corner Rubble Cascades on all 4 Corner Platforms + Citadel!
    rubble_spots = [
        (-7.10, +4.10, 611), (-4.90, +1.90, 612),
        (+7.10, +4.10, 613), (+4.90, +1.90, 614),
        (-7.10, -4.10, 615), (-4.90, -1.90, 616),
        (+7.10, -4.10, 617), (+4.90, -1.90, 618),
        (-1.58, -0.06, 619), (+1.58, +0.06, 620),
    ]
    for rx, ry, sd in rubble_spots:
        r_loc = random.Random(sd)
        for k in range(4):
            ox = r_loc.uniform(-0.14, 0.14)
            oy = r_loc.uniform(-0.14, 0.14)
            bh = r_loc.uniform(0.09, 0.24) if k < 2 else r_loc.uniform(0.06, 0.14)
            bm_append_box(
                bm_dark if k % 3 == 0 else (bm_light if k % 3 == 2 else bm_stone),
                (rx + ox, ry + oy, z0 + bh * 0.48),
                (r_loc.uniform(0.12, 0.21), r_loc.uniform(0.11, 0.19), bh),
                rot_deg(r_loc.uniform(-16, 16), r_loc.uniform(-16, 16), r_loc.uniform(0, 85)),
            )

    # C. 4 HEROIC CHUNKY BROKEN FLUTED ANCIENT STONE COLUMNS on Central Citadel Perimeter Corners!
    #    Column r=0.138m, plinth 0.31m sq -> min vertex radius = 0.474m >= 0.440m!
    citadel_cols = [
        # (cx, cy, total_h, seed)
        (-0.99, +1.99, 0.86, 631),  # NW summit corner (tall dramatic broken pillar!)
        (+0.99, +0.99, 0.94, 632),  # NE summit corner (tallest hero temple pillar!)
        (-0.99, -0.99, 0.78, 633),  # SW summit corner
        (+0.99, -1.99, 0.68, 634),  # SE summit corner
    ]
    for cx_c, cy_c, ch, sd in citadel_cols:
        bm_append_box(bm_dark, (cx_c, cy_c, 0.5 * (z0 + z1 - 0.014)), (0.28, 0.28, (z1 - 0.014) - z0))
        bm_append_box(bm_cols_trim, (cx_c, cy_c, z1 + 0.044), (0.31, 0.31, 0.088))
        bm_append_box(bm_cols_trim, (cx_c, cy_c, z1 + 0.106), (0.26, 0.26, 0.040))
        bm_append_cyl(bm_cols_trim, (cx_c, cy_c, z1 + 0.142), 0.148, 0.140, 0.036, None, segs=10)
        shaft_h = ch - 0.16
        bm_append_fluted_column(
            bm_cols, (cx_c, cy_c, z1 + 0.158 + shaft_h * 0.5),
            0.138, 0.122, shaft_h, None, flutes=8, flute_depth=0.20, jagged_top=0.078, seed=sd,
        )

    # D. Organic Sculpted Stratified Martian Canyon Cliff Faces along East & West Ridges (1,6..9) & (22,6..9)
    #    Irregular craggy faceted Martian rock cliffs hugging walls (<= 0.145m into adjacent clear tiles!)
    for gx, gy in sorted(FLANK_CLIFF_TILES):
        tx, ty = tile_xy(gx, gy, W, H)
        for etag, nb, nx, ny in [
            ("+X", (gx + 1, gy), +1.0, 0.0),
            ("-X", (gx - 1, gy), -1.0, 0.0),
            ("+Y", (gx, gy - 1), 0.0, +1.0),
            ("-Y", (gx, gy + 1), 0.0, -1.0),
        ]:
            if nb in ELEV_TILES or (gx, gy, etag) in stair_edges:
                continue
            is_x = abs(nx) > 0.5
            # Stepped irregular terraced sandstone canyon cliff ribs (organic eroded rock profile!)
            for k in range(3):
                off_t = (-0.33 + k * 0.33) + rng.uniform(-0.05, 0.05)
                h_st = rng.uniform(0.24, 0.425)
                w_st = rng.uniform(0.28, 0.42)
                depth_st = rng.uniform(0.105, 0.148)
                px = tx + nx * (0.50 + depth_st * 0.5) + (0.0 if is_x else off_t)
                py = ty + ny * (0.50 + depth_st * 0.5) + (off_t if is_x else 0.0)
                t_bm = bm_cliff_dk if k == 0 else (bm_cliff if (gy + k) % 2 == 0 else bm_cliff_sun)
                bm_append_trap_box(
                    t_bm, (px, py, z0 + h_st * 0.5),
                    (depth_st, w_st, h_st) if is_x else (w_st, depth_st, h_st),
                    0.50, 0.64, rot_deg(0, 0, rng.uniform(-11, 11)),
                )
            # Craggy faceted canyon foot boulder hugging base seam (strictly <= 0.145m proud!)
            bm_append_faceted_rock(
                bm_cliff_dk,
                (tx + nx * 0.568 + (0.0 if is_x else rng.uniform(-0.22, 0.22)),
                 ty + ny * 0.568 + (rng.uniform(-0.22, 0.22) if is_x else 0.0),
                 z0 + 0.115),
                (0.072, 0.17, 0.15) if is_x else (0.17, 0.072, 0.15),
                seed=650 + gx * 13 + gy * 7, z_floor=z0 - 0.01, z_cap=z1 - 0.025, sub=1,
            )

    objs.append(bm_to_pbr_obj(
        "Ruins_StoneWall", bm_stone, mats["ruin_stone"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.94, 0.91, 0.89), ao_range=0.38, ao_dark=0.34, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_StoneCornice", bm_light, mats["ruin_stone"], uv_scale=2.0, ground_z=z0,
        tint_srgb=(1.0, 0.99, 0.97), ao_range=0.30, ao_dark=0.22, top_lift=0.10,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_StoneBase", bm_dark, mats["ruin_stone"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.74, 0.70, 0.68), ao_range=0.40, ao_dark=0.38, top_lift=0.04,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_CitadelColumns", bm_cols, mats["ruin_stone"], uv_scale=1.7, ground_z=z1,
        tint_srgb=(1.0, 0.99, 0.97), ao_range=0.32, ao_dark=0.26, top_lift=0.14,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_CitadelColBases", bm_cols_trim, mats["ruin_stone"], uv_scale=1.8, ground_z=z1,
        tint_srgb=(0.92, 0.89, 0.86), ao_range=0.20, ao_dark=0.26, top_lift=0.10,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_CliffMarsMid", bm_cliff, mats["mars_rock"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.95, 0.91, 0.88), ao_range=0.34, ao_dark=0.30, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_CliffMarsDark", bm_cliff_dk, mats["mars_rock"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.74, 0.68, 0.64), ao_range=0.38, ao_dark=0.36, top_lift=0.04,
    ))
    objs.append(bm_to_pbr_obj(
        "Ruins_CliffMarsSun", bm_cliff_sun, mats["mars_rock"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(1.0, 0.98, 0.95), ao_range=0.30, ao_dark=0.24, top_lift=0.10,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 6. 18 Hero Blocking Landmarks:
#    - 4 MASSIVE Broken Ring-Shaped Alien Q-Ship Arches (~1.10m tall!)
#    - 4 Crashed Angled Dark-Steel Alien Ship Engines / Thrusters (~0.98m!)
#    - 10 Tall Carved Obsidian Alien Obelisks w/ Magma-Orange Cracks (~1.46m!)
# ---------------------------------------------------------------------------

def _append_qship_ring(bm_armor, bm_ribs, bm_burnt, bm_magma, bm_crater,
                       cx, cy, z0, yaw_deg, lean_deg, seed):
    """
    Build a MASSIVE, sleek monumental half-buried broken circular alien Q-Ship ring arch!
    Uses diagonal orientation so outer span reaches ~1.04m wide & ~1.12m tall with crisp
    flush segmented alien armor bands & dramatic shattered crown gap (strictly <= 0.485m)!
    """
    rm = rot_deg(0, 0, yaw_deg) @ rot_deg(lean_deg, 0, 0)
    z_stretch = 1.28
    r_out = 0.482
    r_in = 0.312
    hd = 0.102
    ring_c = Vector((cx, cy, z0 + 0.49))  # Apex rises to z0 + 0.49 + 0.482*1.28 = +1.11m!

    # 1. Twin massive curved armored Q-Ship hull arcs with iconic shattered crown gap (76..104 deg)!
    bm_append_ring_arc_shell(
        bm_armor, ring_c, r_in, r_out, hd, -26.0, +76.0,
        segs=9, rot_mat3=rm, bevel_outer=0.024, z_stretch=z_stretch,
    )
    bm_append_ring_arc_shell(
        bm_armor, ring_c, r_in, r_out, hd, +104.0, +206.0,
        segs=9, rot_mat3=rm, bevel_outer=0.024, z_stretch=z_stretch,
    )

    # 2. Inner recessed scorched alien structural channel track (inset 44mm in Y -> ZERO Z-fighting!)
    bm_append_ring_arc_shell(
        bm_burnt, ring_c, r_in - 0.028, r_in + 0.012, hd * 0.50, -22.0, +74.0,
        segs=7, rot_mat3=rm, bevel_outer=0.008, z_stretch=z_stretch,
    )
    bm_append_ring_arc_shell(
        bm_burnt, ring_c, r_in - 0.028, r_in + 0.012, hd * 0.50, +106.0, +202.0,
        segs=7, rot_mat3=rm, bevel_outer=0.008, z_stretch=z_stretch,
    )

    # 3. 8 Sleek Flush Alien Armor Rib Bands (crisp low-profile structural seams, NOT gear teeth!)
    rib_angles = [-4.0, 20.0, 44.0, 68.0, 112.0, 136.0, 160.0, 184.0]
    r_mid = 0.5 * (r_in + r_out)
    for ang_d in rib_angles:
        ang = math.radians(ang_d)
        lp = Vector((math.cos(ang) * r_mid, 0.0, math.sin(ang) * r_mid * z_stretch))
        tx_e = -math.sin(ang)
        tz_e = math.cos(ang) * z_stretch
        tang_deg = math.degrees(math.atan2(tz_e, tx_e))
        rib_rm = rm @ rot_deg(0, -tang_deg, 0)
        bm_append_box(
            bm_ribs,
            ring_c + (rm @ lp),
            (0.036, hd * 2.18, (r_out - r_in) + 0.024),
            rib_rm,
        )

    # 4. Jagged sheared internal girders & subtle glowing orange scorch fracture at broken crown!
    for ang_tip, dir_s in [(76.0, +1.0), (104.0, -1.0)]:
        ang = math.radians(ang_tip)
        pt_t = Vector((math.cos(ang) * r_mid, 0.0, math.sin(ang) * r_mid * z_stretch))
        tang = Vector((-math.sin(ang) * dir_s, 0.0, math.cos(ang) * z_stretch * dir_s)).normalized()
        g_rm = rm @ rot_deg(0, -(ang_tip - 90.0), 0)
        bm_append_box(bm_ribs, ring_c + (rm @ (pt_t + tang * 0.056)), (0.105, 0.064, 0.056), g_rm)
        bm_append_box(bm_burnt, ring_c + (rm @ (pt_t + tang * 0.036 + Vector((0, 0.048, -0.022)))), (0.080, 0.032, 0.040), g_rm)
        bm_append_box(bm_magma, ring_c + (rm @ (pt_t + tang * 0.014)), (0.024, 0.050, 0.048), g_rm)

    # 5. Sculpted Martian impact crater dirt mounds banking both buried ring legs (strictly <= 0.476m!)
    for sx in (-1.0, 1.0):
        foot_p = Vector((cx, cy, z0)) + (rot_deg(0, 0, yaw_deg) @ Vector((sx * 0.36, 0.0, 0.052)))
        bm_append_faceted_rock(
            bm_crater, foot_p, (0.145, 0.185, 0.095),
            seed=seed + (1 if sx > 0 else 2), z_floor=z0 - 0.01, sub=1,
            clamp_tile=(cx, cy, 0.476),
        )


def _append_crashed_engine(bm_armor, bm_ribs, bm_burnt, bm_magma, bm_crater,
                           cx, cy, z0, yaw_deg, pitch_deg, seed):
    """
    Build iconic crashed alien starship wreckage matching BOTH concept-art archetypes:
      - `pitch_deg >= 35`: Steeply jutting twin-pronged dark-steel alien starship wing/engine
        fuselage soaring ~1.04m high at a dramatic 42-deg crash angle!
      - `pitch_deg < 30`: Grounded heavy ribbed cylindrical alien starship thruster pod lying
        in a plowed blast crater (NW & SE corners of concept art)!
    """
    rm_yaw = rot_deg(0, 0, yaw_deg)
    rm = rm_yaw @ rot_deg(pitch_deg, 0.0, 0.0)

    if pitch_deg >= 35.0:
        # ARCHETYPE 1: Dramatic Steeply-Angled Twin-Pronged Alien Starship Wing/Engine Wreckage!
        hull_c = Vector((cx, cy, z0 + 0.42))

        def wp(lx, ly, lz):
            return hull_c + (rm @ Vector((lx, ly, lz)))

        # Central heavy tapered alien fuselage keel & armored spinal core (soars ~1.02m!)
        bm_append_trap_box(bm_armor, wp(0.0, 0.0, 0.0), (0.24, 0.96, 0.22), 0.72, 0.84, rm)
        bm_append_box(bm_ribs, wp(0.0, 0.08, +0.115), (0.13, 0.82, 0.060), rm)

        # Iconic Twin Long Swept Armored Engine Prongs / Wing Blades jutting skyward!
        for sx in (-1.0, 1.0):
            bm_append_trap_box(
                bm_armor, wp(sx * 0.165, +0.16, +0.04),
                (0.095, 0.84, 0.18), 0.56, 0.78, rm @ rot_deg(0, sx * 8.0, 0),
            )
            bm_append_box(
                bm_ribs, wp(sx * 0.180, +0.18, +0.145),
                (0.046, 0.74, 0.046), rm @ rot_deg(0, sx * 8.0, 0),
            )
            # Swept dorsal fin spar
            bm_append_box(
                bm_burnt, wp(sx * 0.150, -0.02, -0.10),
                (0.075, 0.58, 0.10), rm,
            )

        # 3 Transverse heavy armored fuselage rib collars
        for ly_r in (-0.26, 0.0, +0.24):
            bm_append_box(bm_ribs, wp(0.0, ly_r, 0.01), (0.38, 0.048, 0.24), rm)

        # Dark recessed engine exhaust vents + subtle internal smoldering magma-orange crack (NO big dot!)
        bm_append_box(bm_burnt, wp(0.0, +0.47, 0.0), (0.20, 0.06, 0.16), rm)
        bm_append_box(bm_magma, wp(0.0, +0.485, 0.0), (0.085, 0.024, 0.028), rm)
    else:
        # ARCHETYPE 2: Heavy Grounded Ribbed Cylindrical Alien Thruster Pod (NW/SE concept art!)
        hull_len = 0.80
        hull_c = Vector((cx, cy, z0 + 0.22))

        def wp(lx, ly, lz):
            return hull_c + (rm @ Vector((lx, ly, lz)))

        # Main segmented heavy cylindrical engine housing (lean 8-sided armored casing)
        bm_append_cyl(bm_armor, hull_c, 0.165, 0.205, hull_len, rm @ rot_deg(90, 0, 0), segs=8)
        bm_append_box(bm_ribs, wp(0.0, 0.02, +0.195), (0.140, hull_len * 0.82, 0.056), rm)
        bm_append_box(bm_burnt, wp(0.0, -0.04, -0.165), (0.168, hull_len * 0.74, 0.050), rm)

        # 4 Heavy Raised Armored Hull Rib Bands
        for ly_f, rad_r in [(-0.32, 0.184), (-0.10, 0.196), (+0.12, 0.208), (+0.34, 0.218)]:
            bm_append_cyl(bm_ribs, wp(0.0, ly_f * hull_len, 0.0), rad_r, rad_r, 0.044, rm @ rot_deg(90, 0, 0), segs=8)

        # Lateral armored intake manifolds & louver shrouds
        for sx in (-1.0, 1.0):
            bm_append_box(bm_burnt, wp(sx * 0.200, 0.04, 0.0), (0.086, hull_len * 0.64, 0.164), rm)
            bm_append_box(
                bm_ribs, wp(sx * 0.216, +0.06, +0.110),
                (0.050, 0.44, 0.102), rm @ rot_deg(0, sx * 16.0, 0),
            )

        # Deep Dark Hollow-Look Thruster Exhaust Shroud (dark metallic turbine interior — NO goofy bright circle!)
        end_y = hull_len * 0.49
        bm_append_cyl(bm_burnt, wp(0.0, end_y, 0.0), 0.182, 0.152, 0.090, rm @ rot_deg(90, 0, 0), segs=8)
        bm_append_cyl(bm_armor, wp(0.0, end_y + 0.026, 0.0), 0.118, 0.110, 0.040, rm @ rot_deg(90, 0, 0), segs=8)
        # Subtle recessed internal turbine ember slit
        bm_append_box(bm_magma, wp(0.0, end_y + 0.042, 0.0), (0.082, 0.020, 0.024), rm)

    # Sculpted Martian Crescent Impact Crater Dirt Berm around buried nose (strictly <= 0.476m!)
    for ang_d, dist, rads, k in [
        (-145, 0.26, (0.165, 0.145, 0.115), 1),
        (-90,  0.30, (0.185, 0.155, 0.140), 2),
        (-35,  0.26, (0.165, 0.145, 0.115), 3),
    ]:
        a = math.radians(ang_d)
        bp = Vector((cx, cy, z0)) + (rm_yaw @ Vector((math.cos(a) * dist, math.sin(a) * dist, 0.055)))
        bm_append_faceted_rock(
            bm_crater, bp, rads, seed=seed + k, z_floor=z0 - 0.01, sub=1,
            clamp_tile=(cx, cy, 0.476),
        )


def _append_obsidian_obelisk(bm_obs, bm_magma, bm_plinth_rock, cx, cy, z0,
                             height, yaw_deg, lean_x, lean_y, seed):
    """
    Build a tall, monumental carved volcanic-obsidian alien obelisk monolith with
    substantial tapered obelisk geometry and a subtle RAZOR-THIN recessed glowing
    magma-orange fracture line (`#ea580c`, emission=1.34) — faithful to the concept art!
    """
    rm = rot_deg(0, 0, yaw_deg) @ rot_deg(lean_x, lean_y, 0.0)
    orig = Vector((cx, cy, z0))

    def wp(lx, ly, lz):
        return orig + (rm @ Vector((lx, ly, lz)))

    # 1. Stepped sculpted Martian volcanic crater & carved obsidian foundation plinth
    bm_append_trap_box(
        bm_plinth_rock, (cx, cy, z0 + 0.054), (0.64, 0.60, 0.108),
        0.78, 0.76, rot_deg(0, 0, yaw_deg + 14.0),
    )
    bm_append_trap_box(
        bm_obs, (cx, cy, z0 + 0.145), (0.50, 0.46, 0.162),
        0.80, 0.78, rot_deg(0, 0, yaw_deg),
    )

    # 2. Razor-Thin Recessed Glowing Magma-Orange Energy Fracture Hairline (16mm crack!)
    core_h = height * 0.50
    bm_append_trap_box(
        bm_magma, wp(0.0, 0.0, 0.22 + core_h * 0.5),
        (0.016, 0.236, core_h), 0.56, 0.56, rm,
    )

    # 3. Bold Monumental Twin Carved Obsidian Obelisk Armor Flanks closing tightly over the magma seam!
    shaft_h = height * 0.76
    for sx in (-1.0, 1.0):
        bm_append_trap_box(
            bm_obs,
            wp(sx * 0.102, 0.0, 0.12 + shaft_h * 0.5),
            (0.190, 0.320, shaft_h),
            0.64, 0.62, rm, top_shift=(-sx * 0.036, 0.0),
        )
        # Chiseled stepped outer obsidian bevel buttress catching crisp specular!
        bm_append_trap_box(
            bm_obs,
            wp(sx * 0.186, 0.0, 0.14 + (height * 0.54) * 0.5),
            (0.066, 0.195, height * 0.54),
            0.50, 0.52, rm, top_shift=(-sx * 0.042, 0.0),
        )

    # 4. Carved Dark-Obsidian Horizontal Collar Band breaking the fissure cleanly
    bm_append_trap_box(
        bm_obs, wp(0.0, 0.0, 0.30), (0.40, 0.35, 0.088), 0.92, 0.92, rm,
    )

    # 5. Chiseled Faceted Obsidian Pyramidal Obelisk Apex
    bm_append_faceted_shard(
        bm_obs, wp(0.0, 0.0, 0.12 + height * 0.68),
        (0.190, 0.175), height * 0.34,
        rot_mat3=rm, sides=4, tip_ratio=0.72, seed=seed, skew=(0.015, -0.010),
    )

    # 6. Companion cleaved angular obsidian splinter shard wedged cleanly at base
    bm_append_faceted_shard(
        bm_obs, orig + (rot_deg(0, 0, yaw_deg) @ Vector((0.25, 0.13, 0.02))),
        (0.095, 0.082), height * 0.32,
        rot_mat3=rot_deg(0, 0, yaw_deg) @ rot_deg(12, 18, 25),
        sides=4, tip_ratio=0.45, seed=seed + 30,
    )


def build_blocking_landmarks(mats):
    objs = []
    z0 = elev_z(0)

    bm_armor = bmesh.new()
    bm_ribs = bmesh.new()
    bm_burnt = bmesh.new()
    bm_magma = bmesh.new()
    bm_crater = bmesh.new()
    bm_obs = bmesh.new()
    bm_ob_plinth = bmesh.new()

    # A. 4 MASSIVE Broken Ring-Shaped Alien Q-Ship Arches (oriented broadside to Hero camera!)
    qship_specs = [
        # ((gx, gy), yaw_deg, lean_deg, seed)
        ((11, 3), -36.0, +7.0, 701),   # North promenade left arch (concept art!)
        ((12, 12), +36.0, -7.0, 702),  # South promenade right arch (opens wide to Hero view!)
        ((20, 5), -44.0, +8.0, 703),   # NE flank arch (concept art top-right!)
        ((3, 10), +40.0, -8.0, 704),   # SW flank arch (symmetric counterpart!)
    ]
    for (gx, gy), yaw, lean, sd in qship_specs:
        tx, ty = tile_xy(gx, gy, W, H)
        _append_qship_ring(bm_armor, bm_ribs, bm_burnt, bm_magma, bm_crater, tx, ty, z0, yaw, lean, sd)

    # B. 4 Crashed Angled Dark-Steel Alien Ship Engines / Twin-Prong Fuselage Wreckage
    nacelle_specs = [
        # ((gx, gy), yaw_deg, pitch_deg, seed)
        ((3, 5),   +42.0, 42.0, 711),   # Mid-West dramatic 42-deg twin-pronged alien wreckage!
        ((20, 10), -138.0, 42.0, 712),  # Mid-East dramatic 42-deg twin-pronged alien wreckage!
        ((2, 2),   -42.0, 16.0, 713),   # Far NW grounded ribbed cylindrical thruster pod!
        ((21, 13), +138.0, 16.0, 714),  # Far SE grounded ribbed cylindrical thruster pod!
    ]
    for (gx, gy), yaw, pitch, sd in nacelle_specs:
        tx, ty = tile_xy(gx, gy, W, H)
        _append_crashed_engine(bm_armor, bm_ribs, bm_burnt, bm_magma, bm_crater, tx, ty, z0, yaw, pitch, sd)

    # C. 10 Tall Carved Obsidian Alien Obelisks with Razor-Thin Magma-Orange Cracks
    rng = random.Random(720)
    inner_guard = {(9, 6), (14, 9), (9, 9), (14, 6)}

    for idx, (gx, gy) in enumerate(MONOLITH_TILES):
        tx, ty = tile_xy(gx, gy, W, H)
        mh = rng.uniform(1.36, 1.48) if (gx, gy) in inner_guard else rng.uniform(1.24, 1.38)
        yaw = math.degrees(math.atan2(-ty, -tx)) + rng.uniform(-16.0, 16.0)
        lean_x = rng.uniform(-4.5, 4.5)
        lean_y = rng.uniform(-4.5, 4.5)
        _append_obsidian_obelisk(
            bm_obs, bm_magma, bm_ob_plinth,
            tx, ty, z0, mh, yaw, lean_x, lean_y, seed=730 + idx,
        )

    objs.append(bm_to_pbr_obj(
        "Landmarks_AlienArmor", bm_armor, mats["alien_armor"], uv_scale=1.15, ground_z=z0,
        tint_srgb=(0.88, 0.88, 0.90), ao_range=0.36, ao_dark=0.34, top_lift=0.14,
    ))
    objs.append(bm_to_pbr_obj(
        "Landmarks_AlienRibs", bm_ribs, mats["alien_armor"], uv_scale=1.05, ground_z=z0,
        tint_srgb=(1.0, 1.0, 1.0), ao_range=0.30, ao_dark=0.24, top_lift=0.16,
    ))
    objs.append(bm_to_pbr_obj(
        "Landmarks_AlienBurnt", bm_burnt, mats["alien_armor"], uv_scale=1.15, ground_z=z0,
        tint_srgb=(0.64, 0.58, 0.54), ao_range=0.38, ao_dark=0.36, top_lift=0.06,
    ))
    objs.append(bm_to_obj("Landmarks_MagmaGlow", bm_magma, mats["magma"]))
    objs.append(bm_to_pbr_obj(
        "Landmarks_CraterBerms", bm_crater, mats["mars_rock"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.98, 0.94, 0.90), ao_range=0.24, ao_dark=0.30, top_lift=0.08,
    ))
    objs.append(bm_to_vcol_obj(
        "Landmarks_ObeliskObsidian", bm_obs, mats["obsidian"], "#262532",
        ground_z=z0, ao_range=0.45, ao_dark=0.34, top_lift=0.28, underside_dark=0.32,
    ))
    objs.append(bm_to_pbr_obj(
        "Landmarks_ObeliskPlinth", bm_ob_plinth, mats["mars_rock"], uv_scale=2.0, ground_z=z0,
        tint_srgb=(0.74, 0.68, 0.64), ao_range=0.22, ao_dark=0.32, top_lift=0.06,
    ))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 7. 28 Rim-Clustered Hindering Cover Tiles (z <= 0.34m, Center r >= 0.285m Clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    objs = []
    z0 = elev_z(0)
    z_max_cap = z0 + 0.328  # Strict headroom under 0.340m!

    bm_rock = bmesh.new()
    bm_rock_dk = bmesh.new()
    bm_stone = bmesh.new()
    bm_stone_lt = bmesh.new()
    bm_armor = bmesh.new()
    bm_ribs = bmesh.new()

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
            # Archetype A: Chunky Fallen Fluted Ancient Stone Column Drum along tile edge!
            # Center off=0.384, r=0.090, collar=0.096 -> inner=0.288m >= 0.285m, outer=0.480m <= 0.485m!
            horiz = (idx % 2 == 0)
            drum_r = 0.090
            drum_len = 0.58
            if horiz:
                cx_d, cy_d = tx + side_x * 0.04, ty + side_y * 0.384
                rm_d = rot_deg(0, 90, 0)
            else:
                cx_d, cy_d = tx + side_x * 0.384, ty + side_y * 0.04
                rm_d = rot_deg(90, 0, 0)
            bm_append_fluted_column(
                bm_stone, (cx_d, cy_d, z0 + drum_r),
                drum_r, drum_r * 0.96, drum_len, rm_d, flutes=6, flute_depth=0.18,
            )
            bm_append_cyl(
                bm_stone_lt, (cx_d, cy_d, z0 + drum_r),
                drum_r + 0.006, drum_r + 0.006, 0.064, rm_d, segs=8,
            )

            # Companion broken square stone temple capital block & Martian rock in opposite corners
            bx_c, by_c = tx - side_x * 0.365, ty - side_y * 0.365
            bm_append_box(
                bm_stone_lt, (bx_c, by_c, z0 + 0.125),
                (0.17, 0.16, 0.25), rot_deg(0, 0, rng.uniform(-10, 10)),
            )
            bm_append_faceted_rock(
                bm_rock, (tx + side_x * 0.365, ty - side_y * 0.365, z0 + 0.115),
                (0.098, 0.092, 0.185), seed=910 + idx, z_floor=z0, z_cap=z_max_cap, sub=1,
                clamp_tile=(tx, ty, 0.478), min_tile_r=0.292,
            )

        elif (gx, gy) in hull_debris_tiles:
            # Archetype B: Shattered Alien Hull Armor Debris Plate + Scorched Crater Rim Rocks!
            px_h, py_h = tx + side_x * 0.354, ty + side_y * 0.354
            yaw_h = math.degrees(math.atan2(-side_y, -side_x)) + 45.0
            rm_h = rot_deg(0, 0, yaw_h) @ rot_deg(16.0, -6.0, 0.0)
            bm_append_box(bm_armor, (px_h, py_h, z0 + 0.145), (0.20, 0.052, 0.28), rm_h)
            bm_append_box(bm_ribs, (px_h, py_h, z0 + 0.155), (0.056, 0.072, 0.27), rm_h)

            # Chunky jagged Martian boulders in adjacent rim corners
            bm_append_faceted_rock(
                bm_rock, (tx - side_x * 0.362, ty + side_y * 0.362, z0 + 0.155),
                (0.110, 0.105, 0.245), seed=950 + idx, z_floor=z0, z_cap=z_max_cap, sub=1,
                clamp_tile=(tx, ty, 0.478), min_tile_r=0.292,
            )
            bm_append_faceted_rock(
                bm_rock_dk, (tx + side_x * 0.366, ty - side_y * 0.366, z0 + 0.105),
                (0.096, 0.090, 0.165), seed=980 + idx, z_floor=z0, z_cap=z_max_cap, sub=1,
                clamp_tile=(tx, ty, 0.478), min_tile_r=0.292,
            )

        else:
            # Archetype C: Jagged Burnt-Terracotta Martian Rock Cluster + Weathered Ruin Slab!
            corners = [
                (side_x * 0.362, side_y * 0.362, (0.112, 0.106, 0.275), bm_rock),
                (-side_x * 0.364, side_y * 0.364, (0.104, 0.098, 0.215), bm_rock_dk),
                (side_x * 0.366, -side_y * 0.366, (0.096, 0.092, 0.175), bm_stone),
            ]
            for ci, (ox, oy, rads, t_bm) in enumerate(corners):
                bm_append_faceted_rock(
                    t_bm, (tx + ox, ty + oy, z0 + rads[2] * 0.56),
                    rads, seed=1010 + idx * 5 + ci,
                    rot_mat3=rot_deg(rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(0, 90)),
                    z_floor=z0, z_cap=z_max_cap, sub=1,
                    clamp_tile=(tx, ty, 0.478), min_tile_r=0.292,
                )

    objs.append(bm_to_pbr_obj(
        "Cover_MarsBoulder", bm_rock, mats["mars_rock"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.98, 0.94, 0.90), ao_range=0.26, ao_dark=0.32, top_lift=0.08,
    ))
    objs.append(bm_to_pbr_obj(
        "Cover_MarsDark", bm_rock_dk, mats["mars_rock"], uv_scale=2.2, ground_z=z0,
        tint_srgb=(0.76, 0.70, 0.66), ao_range=0.26, ao_dark=0.34, top_lift=0.05,
    ))
    objs.append(bm_to_pbr_obj(
        "Cover_RuinStone", bm_stone, mats["ruin_stone"], uv_scale=1.8, ground_z=z0,
        tint_srgb=(0.98, 0.96, 0.94), ao_range=0.22, ao_dark=0.26, top_lift=0.12,
    ))
    objs.append(bm_to_pbr_obj(
        "Cover_RuinLight", bm_stone_lt, mats["ruin_stone"], uv_scale=1.9, ground_z=z0,
        tint_srgb=(1.0, 0.99, 0.97), ao_range=0.24, ao_dark=0.24, top_lift=0.10,
    ))
    objs.append(bm_to_pbr_obj(
        "Cover_HullArmor", bm_armor, mats["alien_armor"], uv_scale=1.1, ground_z=z0,
        tint_srgb=(0.82, 0.82, 0.84), ao_range=0.26, ao_dark=0.32, top_lift=0.12,
    ))
    objs.append(bm_to_pbr_obj(
        "Cover_HullRibs", bm_ribs, mats["alien_armor"], uv_scale=1.0, ground_z=z0,
        tint_srgb=(1.0, 1.0, 1.0), ao_range=0.24, ao_dark=0.26, top_lift=0.14,
    ))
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
    print(f"[QA CHECK] Hindering cover min center radius = {hind_min_r:.3f} (contract >= 0.285), max tile half-extent = {hind_max_off:.3f}")
    print(f"[QA CHECK] Citadel corner columns min center radius = {citadel_col_min_r:.3f} (contract >= 0.440)")

    assert south_center_max_z <= 0.140, f"South center rim too tall: {south_center_max_z:.3f}"
    assert not rim_intrusion, "Outer rim/aqueduct/stand intrudes into playable 24x16 board!"
    assert block_max_off <= 0.490, f"Blocking landmark spills outside tile: {block_max_off:.3f}"
    assert (hind_max_z - z_gnd) <= 0.340, f"Hindering cover too tall: {hind_max_z - z_gnd:.3f}"
    assert hind_min_r >= 0.285, f"Hindering cover encroaches on tile center: {hind_min_r:.3f}"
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
            "Aqueduct_",
            "Stand_",
            "Stairs_",
        ),
        mobile_max_verts=15200,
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
