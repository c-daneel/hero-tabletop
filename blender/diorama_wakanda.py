"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                WAKANDA CITADEL BASIN (20x14) — v2 Museum Sculpt Edition

Museum-grade sunlit Afrofuturist Vibranium Valley tabletop diorama aligned
100.000% to the 20x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45,
WALK_EPS = 0.008, SLAB_BOT_Z = -0.380) and sculpted faithfully to the approved
Wakanda Citadel Basin concept art:

  - Walkable Basin & Elevated Plateaus (`build_carved_board_surface`):
      * Elev 0 (z = -0.008): Sunlit ochre-sandstone citadel paving crossed by
        dark-basalt & gold-trimmed royal avenues with central glowing violet
        Vibranium conduits (`wakanda_board_albedo/normal/rough/emissive`,
        `mobile_mat_type=5`, `emission_strength=0.75`).
      * Elev 1 (z = +0.442):
          - Grand Central Warrior's Mesa Plateau:
            `(9,6),(10,6),(9,7),(10,7),(8,6),(11,7)` dressed with stepped
            terracotta cliff buttresses, jagged branching violet Vibranium
            fissures, 4 symmetric carved sandstone staircases (N/S/W/E) with
            burnished gold tread nosings, and 4 lit bronze ceremonial corner
            braziers strictly at outer Mesa corners (`r >= 0.45m` clear!).
          - Twin Sweeping Terraced Flank Cliff Ridges:
            West `(1,4..9)+(2,6)` & East `(18,4..9)+(17,7)` dressed with
            stepped terracotta cliff buttresses, forked violet Vibranium rock
            cracks, emerald savanna grass tufts, and 6 carved sandstone
            staircases linking cleanly to adjacent clear ground tiles.
  - Blocking Landmarks (12 tiles, strictly <= 0.48m half-extent per tile):
      * `(9,3)` & `(10,10)`: 2 Parked Sleek Wakandan Royal Talon Fighter
        Hover-Skiffs on beveled dark-basalt & gold landing pads — sculpted
        beetle-oval brushed-titanium & obsidian fuselage, wide curved crescent
        open-slot wing blades, twin-split dark glass canopy with vivid violet
        trim, dorsal stealth tail fins, and glowing translucent violet
        hover-thruster rings underneath!
      * `(5,3),(14,3),(5,10),(14,10),(6,6),(13,7),(6,7),(13,6),(3,2),(16,11)`:
        10 Towering Dark-Basalt Black Panther Vibranium Totem Obelisk Spires —
        2-tier stepped basalt plinths, burnished gold collar bands, tapered
        chamfered obsidian monolith shafts, pointed pyramidion caps, and proud
        glowing violet Wakandan geometric rune glyph inlays on all 4 faces
        (`>= 0.012m` offset, zero Z-fighting!).
  - Hindering Cover (22 tiles, z <= 0.34m above floor, rim-clustered r >= 0.285m):
      * 6 Bold vivid amethyst-violet faceted Vibranium crystal clusters
        erupting from mossy desert boulders & lush savanna grass tufts
      * 8 Carved ochre-sandstone low tribal chevron cover walls with stepped
        piers & deep carved umber geometric zig-zag friezes
      * 4 Lit bronze ceremonial fire braziers framing the Central Mesa diagonals
      * 4 Mesa-approach low carved tribal walls with crystal/brazier accents
  - Outer Canyon Rim & Signature Framing (strictly outside |bx|>10.04 or |by|>7.04):
      * Matte dark-basalt collector tray (`z = -0.38 .. -0.20`) topped by
        multi-tiered organic sunlit terracotta red-rock canyon cliffs
        (`wakanda_wall_*`, `mobile_mat_type=7`) laced with forked jagged
        glowing violet Vibranium cliff fissures & lush emerald cliff shrubs!
      * Low sculpted South front canyon lip (`by < -7.04 => z <= 0.14m`)
        keeping the default tabletop camera view 100% unobstructed!
      * 4 Dramatic Inward-Facing Cascading Turquoise Corner Waterfalls & Wide
        Shimmering Splash Pools (NW, NE, SW, SE) with parabolic turquoise
        curtains, white foam streaks, splash rings & misty spray puffs!
      * 6 Wide, Graceful Flat-Topped Emerald Savanna Acacia Trees (gnarled
        curved forked trunks + lush 3-tone spreading umbrella foliage crowns).
      * 6 Monumental Black-and-Gold Afrofuturist Wakandan Spire Obelisks with
        gleaming arched gold blade-fins perched dramatically on the outer cliffs!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_wakanda.glb  (Draco-optimized!)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_wakanda.json (<= 28,000 verts)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\wakanda_audit.png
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
# Exact 20x14 Tactical Grid Contract (from src/game/map.ts -> MAPS.wakanda_basin)
# ---------------------------------------------------------------------------
W = 20
H = 14
TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

MESA_TILES = {(9, 6), (10, 6), (9, 7), (10, 7), (8, 6), (11, 7)}
WEST_RIDGE_TILES = {(1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9), (2, 6)}
EAST_RIDGE_TILES = {(18, 4), (18, 5), (18, 6), (18, 7), (18, 8), (18, 9), (17, 7)}
ELEV_TILES = MESA_TILES | WEST_RIDGE_TILES | EAST_RIDGE_TILES

TALON_TILES = [(9, 3), (10, 10)]
OBELISK_TILES = [
    (5, 3), (14, 3), (5, 10), (14, 10),
    (6, 6), (13, 7), (6, 7), (13, 6),
    (3, 2), (16, 11),
]
BLOCKING_TILES = set(TALON_TILES) | set(OBELISK_TILES)

HIND_CRYSTAL_TILES = [(4, 5), (15, 8), (3, 10), (16, 3), (2, 3), (17, 10)]
HIND_WALL_TILES = [(4, 8), (15, 5), (8, 2), (11, 11), (8, 11), (11, 2), (3, 7), (16, 6)]
HIND_BRAZIER_TILES = [(7, 4), (12, 9), (7, 9), (12, 4)]
HIND_APPROACH_TILES = [(7, 6), (12, 7), (9, 4), (10, 9)]
HINDERING_TILES = (
    HIND_CRYSTAL_TILES + HIND_WALL_TILES + HIND_BRAZIER_TILES + HIND_APPROACH_TILES
)

assert len(ELEV_TILES) == 20
assert len(BLOCKING_TILES) == 12
assert len(set(HINDERING_TILES)) == 22
assert not (ELEV_TILES & BLOCKING_TILES)
assert not (ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))
for _gx, _gy in ELEV_TILES | BLOCKING_TILES | set(HINDERING_TILES):
    assert 0 <= _gx < W and 0 <= _gy < H


# ---------------------------------------------------------------------------
# Lean Sculpting & Architectural BMesh Primitives (Positive Outward Normals!)
# ---------------------------------------------------------------------------

def finish_bm(name, bm, mat, smooth=False, box_uv_scale=None):
    """Finalize a BMesh into a linked Blender mesh object with verified outward normals."""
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


def bm_add_box(bm, center, size, rot_mat3=None, bevel=0.0):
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


def bm_add_frustum_box(bm, base_center, bot_xy, top_xy, height, rot_mat3=None, bevel=0.0):
    bx0, by0 = bot_xy[0] * 0.5, bot_xy[1] * 0.5
    tx0, ty0 = top_xy[0] * 0.5, top_xy[1] * 0.5
    pts = [
        Vector((-bx0, -by0, 0.0)), Vector((+bx0, -by0, 0.0)),
        Vector((+bx0, +by0, 0.0)), Vector((-bx0, +by0, 0.0)),
        Vector((-tx0, -ty0, height)), Vector((+tx0, -ty0, height)),
        Vector((+tx0, +ty0, height)), Vector((-tx0, +ty0, height)),
    ]
    tmp = bmesh.new()
    vs = [tmp.verts.new(p) for p in pts]
    tmp.faces.new((vs[0], vs[3], vs[2], vs[1]))
    tmp.faces.new((vs[4], vs[5], vs[6], vs[7]))
    tmp.faces.new((vs[0], vs[1], vs[5], vs[4]))
    tmp.faces.new((vs[1], vs[2], vs[6], vs[5]))
    tmp.faces.new((vs[2], vs[3], vs[7], vs[6]))
    tmp.faces.new((vs[3], vs[0], vs[4], vs[7]))
    if bevel > 0.0:
        bmesh.ops.bevel(
            tmp, geom=list(tmp.edges), offset=bevel, segments=1,
            affect='EDGES', clamp_overlap=True,
        )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(base_center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_pyramid(bm, base_center, base_xy, height, rot_mat3=None):
    hx, hy = base_xy[0] * 0.5, base_xy[1] * 0.5
    tmp = bmesh.new()
    v0 = tmp.verts.new(Vector((-hx, -hy, 0.0)))
    v1 = tmp.verts.new(Vector((+hx, -hy, 0.0)))
    v2 = tmp.verts.new(Vector((+hx, +hy, 0.0)))
    v3 = tmp.verts.new(Vector((-hx, +hy, 0.0)))
    vt = tmp.verts.new(Vector((0.0, 0.0, height)))
    tmp.faces.new((v0, v3, v2, v1))
    tmp.faces.new((v0, v1, vt))
    tmp.faces.new((v1, v2, vt))
    tmp.faces.new((v2, v3, vt))
    tmp.faces.new((v3, v0, vt))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(base_center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=8):
    tmp = bmesh.new()
    bmesh.ops.create_cone(
        tmp, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth,
    )
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_crystal_shard(bm, base_center, radius, height, rot_mat3=None, sides=5, tip_ratio=0.30):
    """Crisp faceted gemstone Vibranium crystal prism tapering to a sharp chiseled tip."""
    tmp = bmesh.new()
    h_sh = height * (1.0 - tip_ratio)
    bot_r = []
    mid_r = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        rb = radius * (0.88 + 0.18 * ((i * 3) % 2))
        rm_r = radius * (0.76 + 0.16 * ((i + 1) % 2))
        bot_r.append(tmp.verts.new(Vector((math.cos(a) * rb, math.sin(a) * rb, 0.0))))
        mid_r.append(tmp.verts.new(Vector((math.cos(a) * rm_r, math.sin(a) * rm_r, h_sh))))
    tip = tmp.verts.new(Vector((0.0, 0.0, height)))
    tmp.faces.new(list(reversed(bot_r)))
    for i in range(sides):
        ni = (i + 1) % sides
        tmp.faces.new((bot_r[i], bot_r[ni], mid_r[ni], mid_r[i]))
        tmp.faces.new((mid_r[i], mid_r[ni], tip))
    rm = rot_mat3.to_4x4() if rot_mat3 is not None else Matrix.Identity(4)
    bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(base_center)) @ rm, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_rock_strata_slab(bm, center, sx, sy, z_bot, z_top, top_scale=0.80, rot_yaw=0.0, seed=1, clamped_bounds=None):
    """
    Organic faceted geological terracotta red-rock canyon strata block with
    irregular chipped polygon sides and optional exact XY safety clamping so
    no organic vertex can ever encroach on the playable grid or South lip!
    """
    rng = random.Random(seed)
    hx, hy = sx * 0.5, sy * 0.5
    base_pts = [
        (-hx * 0.96, -hy * 0.58), (-hx * 0.58, -hy * 0.96),
        (+hx * 0.58, -hy * 0.96), (+hx * 0.96, -hy * 0.58),
        (+hx * 0.96, +hy * 0.58), (+hx * 0.58, +hy * 0.96),
        (-hx * 0.58, +hy * 0.96), (-hx * 0.96, +hy * 0.58),
    ]
    rm = rot_deg(0.0, 0.0, rot_yaw)
    cx, cy = center[0], center[1]
    tmp = bmesh.new()
    bot_v = []
    top_v = []
    for px, py in base_pts:
        jb = 0.84 + 0.28 * rng.random()
        jt = top_scale * (0.82 + 0.28 * rng.random())
        pb = rm @ Vector((px * jb, py * jb, 0.0))
        pt = rm @ Vector((px * jt, py * jt, 0.0))
        bx_w, by_w = cx + pb.x, cy + pb.y
        tx_w, ty_w = cx + pt.x, cy + pt.y
        if clamped_bounds is not None:
            mnx, mxx, mny, mxy = clamped_bounds
            bx_w = max(mnx, min(mxx, bx_w))
            by_w = max(mny, min(mxy, by_w))
            tx_w = max(mnx, min(mxx, tx_w))
            ty_w = max(mny, min(mxy, ty_w))
        bot_v.append(tmp.verts.new(Vector((bx_w, by_w, z_bot))))
        top_v.append(tmp.verts.new(Vector((tx_w, ty_w, z_top))))
    tmp.faces.new(list(reversed(bot_v)))
    tmp.faces.new(top_v)
    n = len(bot_v)
    for i in range(n):
        ni = (i + 1) % n
        tmp.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_boulder(bm, center, radii, seed=1, subdivs=1, clamped_bounds=None):
    """Low-poly chiseled angular boulder (subdivs=1 => 12 verts)."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radii
    cx, cy, cz = center
    for v in tmp.verts:
        k = 0.80 + 0.34 * rng.random()
        px = v.co.x * rx * k + cx
        py = v.co.y * ry * k + cy
        pz = v.co.z * rz * k + cz
        if pz < cz - rz * 0.45:
            pz = cz - rz * 0.45
        if clamped_bounds is not None:
            mnx, mxx, mny, mxy = clamped_bounds
            px = max(mnx, min(mxx, px))
            py = max(mny, min(mxy, py))
        v.co = Vector((px, py, pz))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_tube(bm, pts, radii, segs=5, cap_ends=True):
    """Lean parallel-transport swept tube for trunks, branches & forked Vibranium veins."""
    vpts = [Vector(p) for p in pts]
    if len(vpts) < 2:
        return
    tans = []
    for i in range(len(vpts)):
        if i == 0:
            t = (vpts[1] - vpts[0]).normalized()
        elif i == len(vpts) - 1:
            t = (vpts[-1] - vpts[-2]).normalized()
        else:
            t = (vpts[i + 1] - vpts[i - 1]).normalized()
        tans.append(t if t.length > 1e-5 else Vector((0, 0, 1)))
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()

    tmp = bmesh.new()
    rings = []
    for i, p in enumerate(vpts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(tmp.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            tmp.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_ends:
        tmp.faces.new(list(reversed(rings[0])))
        tmp.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_jagged_vein_crack(bm, p0, p1, normal_xy, amp_z=0.065, width=0.013, branch=True, seed=1):
    """
    Organic forked geological Vibranium crack embedded along a terracotta rock cliff
    (tapered lightning-bolt fissure instead of a uniform neon pipe!).
    """
    rng = random.Random(seed)
    v0, v1 = Vector(p0), Vector(p1)
    nx, ny = normal_xy
    n_segs = 5
    pts = []
    rads = []
    for i in range(n_segs + 1):
        t = i / float(n_segs)
        p = v0.lerp(v1, t)
        # Tapering crack width (thickest in center, razor-fine at fissure ends!)
        w = width * (0.28 + 0.72 * math.sin(t * math.pi))
        if 0 < i < n_segs:
            p.z += rng.uniform(-amp_z, amp_z)
            p.x += nx * rng.uniform(-0.004, 0.006)
            p.y += ny * rng.uniform(-0.004, 0.006)
        pts.append(p)
        rads.append(w)
    bm_add_tube(bm, pts, rads, segs=4, cap_ends=True)

    # Forked secondary lightning crack shooting diagonally from mid-crack!
    if branch and (v1 - v0).length > 0.35:
        mid_p = pts[2]
        tang = (v1 - v0).normalized()
        s_z = 1.0 if (seed % 2 == 0) else -1.0
        b1 = mid_p + tang * 0.16 + Vector((nx * 0.004, ny * 0.004, s_z * amp_z * 1.15))
        b2 = b1 + tang * 0.18 + Vector((nx * 0.002, ny * 0.002, s_z * amp_z * 0.75))
        bm_add_tube(bm, [mid_p, b1, b2], [width * 0.78, width * 0.52, width * 0.22], segs=4, cap_ends=True)


def bm_add_torus(bm, center, rx, ry, minor_r, rot_mat3=None, major_seg=18, minor_seg=6):
    tmp = bmesh.new()
    rings = []
    rm = rot_mat3 if rot_mat3 is not None else Matrix.Identity(3)
    ctr = Vector(center)
    for i in range(major_seg):
        a = 2.0 * math.pi * i / major_seg
        ca, sa = math.cos(a), math.sin(a)
        p_c = Vector((ca * rx, sa * ry, 0.0))
        rad_dir = Vector((ca, sa, 0.0)).normalized()
        ring = []
        for j in range(minor_seg):
            b = 2.0 * math.pi * j / minor_seg
            pt = p_c + rad_dir * (minor_r * math.cos(b)) + Vector((0.0, 0.0, minor_r * math.sin(b)))
            ring.append(tmp.verts.new(ctr + rm @ pt))
        rings.append(ring)
    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            tmp.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_grass_tuft(bm, base_pos, scale=1.0, seed=1):
    """Crisp 4-blade miniature savanna grass clump (16 verts per tuft)."""
    rng = random.Random(seed)
    bx, by, bz = base_pos
    for i in range(4):
        ang = (i * 90.0 + rng.uniform(-22.0, 22.0)) * math.pi / 180.0
        lean = rng.uniform(0.036, 0.064) * scale
        h = rng.uniform(0.062, 0.105) * scale
        w = 0.019 * scale
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy * w, dx * w
        v0 = bm.verts.new(Vector((bx + px, by + py, bz - 0.008)))
        v1 = bm.verts.new(Vector((bx - px, by - py, bz - 0.008)))
        v2 = bm.verts.new(Vector((bx + dx * 0.014 * scale, by + dy * 0.014 * scale, bz - 0.008)))
        vt = bm.verts.new(Vector((bx + dx * lean, by + dy * lean, bz + h)))
        bm.faces.new((v0, v2, v1))
        bm.faces.new((v0, v1, vt))
        bm.faces.new((v1, v2, vt))
        bm.faces.new((v2, v0, vt))


def bm_add_brazier(bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs, pos, scale=1.0, seed=1):
    """
    Sculpted Wakandan bronze ceremonial fire brazier with stepped basalt foot,
    ornate flaring bronze fire-bowl, antique-gold rim & handle lugs,
    and lively multi-tongue blazing orange-gold ceremonial flames!
    """
    cx, cy, z0 = pos
    s = scale
    bm_add_cyl(bm_obs,    (cx, cy, z0 + 0.018 * s), 0.130 * s, 0.110 * s, 0.048 * s, segs=8)
    bm_add_cyl(bm_bronze, (cx, cy, z0 + 0.068 * s), 0.058 * s, 0.076 * s, 0.066 * s, segs=8)
    for k in range(4):
        ang = math.radians(45.0 + k * 90.0)
        sx, sy = math.cos(ang) * 0.092 * s, math.sin(ang) * 0.092 * s
        bm_add_box(bm_bronze, (cx + sx, cy + sy, z0 + 0.080 * s), (0.024 * s, 0.024 * s, 0.088 * s), rot_deg(0, 0, 45 + k * 90))
    bm_add_cyl(bm_bronze, (cx, cy, z0 + 0.142 * s), 0.086 * s, 0.134 * s, 0.086 * s, segs=10)
    bm_add_cyl(bm_gold,   (cx, cy, z0 + 0.190 * s), 0.138 * s, 0.140 * s, 0.022 * s, segs=10)
    for k in range(4):
        ang = math.radians(k * 90.0)
        bm_add_box(bm_gold, (cx + math.cos(ang) * 0.142 * s, cy + math.sin(ang) * 0.142 * s, z0 + 0.170 * s), (0.026 * s, 0.032 * s, 0.026 * s), rot_deg(0, 0, k * 90))
    # Glowing ember bed + 5 lively flickering flame tongues!
    bm_add_cyl(bm_flame_o, (cx, cy, z0 + 0.200 * s), 0.108 * s, 0.092 * s, 0.028 * s, segs=8)
    bm_add_crystal_shard(bm_flame_y, (cx, cy, z0 + 0.202 * s), 0.048 * s, 0.140 * s, None, sides=4, tip_ratio=0.65)
    rng = random.Random(seed)
    for k in range(4):
        ang = math.radians(k * 90.0 + rng.uniform(-16, 16))
        rad = 0.050 * s
        fx = cx + math.cos(ang) * rad
        fy = cy + math.sin(ang) * rad
        tilt_rm = rot_deg(rng.uniform(-16, 16), rng.uniform(-16, 16), k * 90.0)
        bm_add_crystal_shard(bm_flame_o, (fx, fy, z0 + 0.198 * s), 0.036 * s, rng.uniform(0.100, 0.132) * s, tilt_rm, sides=4, tip_ratio=0.68)


# ---------------------------------------------------------------------------
# Full PBR Material Suite (Desktop GLB + Mobile WebGL2 Tags)
# ---------------------------------------------------------------------------

def build_materials():
    m = {}
    m["board_pbr"] = make_textured_pbr_mat(
        "Mat_WakandaBoard",
        albedo_path=os.path.join(TEX_DIR, "wakanda_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "wakanda_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "wakanda_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "wakanda_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.78,
        normal_strength=0.95,
        emission_strength=0.75,
        mobile_mat_type=5,
        mobile_hex="#d4ac7a",
    )
    m["wall_pbr"] = make_textured_pbr_mat(
        "Mat_WakandaWall",
        albedo_path=os.path.join(TEX_DIR, "wakanda_wall_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "wakanda_wall_normal.png"),
        rough_path=os.path.join(TEX_DIR, "wakanda_wall_rough.jpg"),
        metallic=0.0,
        roughness=0.84,
        normal_strength=1.08,
        emission_strength=0.0,
        mobile_mat_type=7,
        mobile_hex="#b25f3c",
    )

    # Collector plinth tray & dark Wakandan basalt/obsidian stone
    m["tray_basalt"]   = make_diorama_mat("Mat_WakandaTray",        "#16181f", roughness=0.72, metallic=0.04, mobile_mat_type=0)
    m["obsidian"]      = make_diorama_mat("Mat_WakandaObsidian",    "#222632", roughness=0.58, metallic=0.05, mobile_mat_type=0)
    m["obsidian_hi"]   = make_diorama_mat("Mat_WakandaObsidianHi",  "#363c4e", roughness=0.60, metallic=0.05, mobile_mat_type=0)
    m["mortar_bed"]    = make_diorama_mat("Mat_WakandaMortar",      "#4a3220", roughness=0.92, metallic=0.0,  mobile_mat_type=0)

    # Sunlit terracotta canyon ledges, high-contrast ochre tribal sandstone & mossy rocks
    m["ochre_stone"]   = make_diorama_mat("Mat_WakandaOchreStone",  "#e0b67e", roughness=0.80, metallic=0.0,  mobile_mat_type=0)
    m["ochre_dark"]    = make_diorama_mat("Mat_WakandaOchreDark",   "#6c4524", roughness=0.86, metallic=0.0,  mobile_mat_type=0)
    m["terracotta_lt"] = make_diorama_mat("Mat_TerracottaLight",    "#d1784a", roughness=0.84, metallic=0.0,  mobile_mat_type=0)
    m["terracotta_dk"] = make_diorama_mat("Mat_TerracottaDark",     "#7a3820", roughness=0.88, metallic=0.0,  mobile_mat_type=0)
    m["desert_rock"]   = make_diorama_mat("Mat_DesertRock",         "#69635a", roughness=0.88, metallic=0.0,  mobile_mat_type=0)

    # Gleaming Burnished Royal Gold, Ceremonial Bronze & Sleek Brushed-Titanium Talon Hull
    m["royal_gold"]    = make_diorama_mat("Mat_WakandaGold",        "#e8ba4c", roughness=0.26, metallic=0.88, mobile_mat_type=1)
    m["bronze_dark"]   = make_diorama_mat("Mat_WakandaBronze",      "#845d2d", roughness=0.36, metallic=0.80, mobile_mat_type=1)
    m["talon_hull"]    = make_diorama_mat("Mat_TalonHull",          "#5d677d", roughness=0.30, metallic=0.80, mobile_mat_type=1)
    m["talon_dark"]    = make_diorama_mat("Mat_TalonDark",          "#212636", roughness=0.34, metallic=0.72, mobile_mat_type=1)
    m["canopy_glass"]  = make_diorama_mat("Mat_TalonCanopy",        "#1b1536", roughness=0.18, metallic=0.20, alpha=0.86, mobile_mat_type=4)

    # Rich Saturated Electric-Violet Vibranium Veins, Runes, Crystals & Translucent Hover Rings
    m["vib_vein"]      = make_diorama_mat("Mat_VibraniumVein",      "#8b2be2", roughness=0.26, emission_hex="#8b5cf6", emission_strength=2.0, mobile_mat_type=3)
    m["vib_glow"]      = make_diorama_mat("Mat_VibraniumGlow",      "#a855f7", roughness=0.22, emission_hex="#9333ea", emission_strength=2.8, mobile_mat_type=3)
    m["vib_core"]      = make_diorama_mat("Mat_VibraniumCore",      "#e9d5ff", roughness=0.18, emission_hex="#c084fc", emission_strength=3.4, mobile_mat_type=3)
    m["vib_crystal"]   = make_diorama_mat("Mat_VibraniumCrystal",   "#6b21a8", roughness=0.20, emission_hex="#9333ea", emission_strength=1.55, mobile_mat_type=3)
    m["vib_hover"]     = make_diorama_mat("Mat_VibraniumHover",     "#a855f7", roughness=0.20, emission_hex="#9333ea", emission_strength=2.8, alpha=0.64, mobile_mat_type=4)

    # Warm Ceremonial Brazier Flames
    m["flame_orange"]  = make_diorama_mat("Mat_FlameOrange",        "#f97316", roughness=0.24, emission_hex="#fb923c", emission_strength=3.6, mobile_mat_type=3)
    m["flame_core"]    = make_diorama_mat("Mat_FlameCore",          "#fef08a", roughness=0.18, emission_hex="#fde047", emission_strength=5.0, mobile_mat_type=3)

    # Shimmering Turquoise Waterfalls, Pools & Frothy White Splash Foam
    m["water_bed"]     = make_diorama_mat("Mat_WaterPoolBed",       "#0f5257", roughness=0.80, metallic=0.0,  mobile_mat_type=0)
    m["water_pool"]    = make_diorama_mat("Mat_WaterPool",          "#2cc5bf", roughness=0.18, metallic=0.06, emission_hex="#14b8a6", emission_strength=0.45, alpha=0.82, mobile_mat_type=4)
    m["water_fall"]    = make_diorama_mat("Mat_WaterFall",          "#8cf0ec", roughness=0.22, metallic=0.0,  emission_hex="#5eead4", emission_strength=0.65, alpha=0.84, mobile_mat_type=4)
    m["water_foam"]    = make_diorama_mat("Mat_WaterFoam",          "#f0fdfc", roughness=0.40, metallic=0.0,  emission_hex="#ccfbf1", emission_strength=0.55, alpha=0.90, mobile_mat_type=4)

    # Flat-Topped Savanna Acacia Trees & Lush Emerald Cliffside Foliage
    m["acacia_bark"]   = make_diorama_mat("Mat_AcaciaBark",         "#5a3a22", roughness=0.88, metallic=0.0,  mobile_mat_type=0)
    m["leaf_dark"]     = make_diorama_mat("Mat_SavannaLeafDark",    "#255620", roughness=0.82, metallic=0.0,  mobile_mat_type=0)
    m["leaf_mid"]      = make_diorama_mat("Mat_SavannaLeafMid",     "#3f7f2b", roughness=0.78, metallic=0.0,  mobile_mat_type=0)
    m["leaf_bright"]   = make_diorama_mat("Mat_SavannaLeafBright",  "#6da539", roughness=0.76, metallic=0.0,  mobile_mat_type=0)
    return m


# ---------------------------------------------------------------------------
# 1. Exact 20x14 Carved Board Surface (Sunlit Ochre Basin + Elevated Mesas)
# ---------------------------------------------------------------------------

def build_board_surface(mats):
    rng = random.Random(202614)
    tile_specs = {}
    for gy in range(H):
        for gx in range(W):
            d_var = rng.uniform(-0.022, 0.022)
            w_var = rng.uniform(-0.012, 0.012)
            if (gx, gy) in ELEV_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#dfb783", d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#b55e3b", d_var * 0.5, 0.0),
                    "bevel_xy": 0.030,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            else:
                on_ave = (gx in (9, 10) and 1 <= gy <= 12) or (gy in (6, 7) and 2 <= gx <= 17)
                base_hex = "#444654" if on_ave else "#d7ae7b"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(base_hex, d_var, w_var),
                    "side_srgb": hex_vary("#8e5435", d_var * 0.5, 0.0),
                    "bevel_xy": 0.024,
                    "bevel_z": 0.015,
                    "shrink": 0.008,
                }

    board = build_carved_board_surface(
        "Floor_WakandaSurface",
        W, H, tile_specs,
        mats["board_pbr"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["wall_pbr"],
        wall_uv_scale=1.65,
    )

    bm_bed = bmesh.new()
    bm_add_box(
        bm_bed,
        (0.0, 0.0, (elev_z(0) - 0.024 + SLAB_BOT_Z) * 0.5),
        (W - 0.02, H - 0.02, elev_z(0) - 0.024 - SLAB_BOT_Z),
    )
    bed_obj = finish_bm("Floor_MortarBed", bm_bed, mats["mortar_bed"])
    return [board, bed_obj]


# ---------------------------------------------------------------------------
# 2. Central Warrior's Mesa & Twin Terraced Flank Ridges (Stairs, Cliff Cracks, Braziers)
# ---------------------------------------------------------------------------

def build_elevated_mesa_and_ridges(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    stair_defs = [
        # Grand Central Warrior's Mesa (4 symmetric staircases!)
        ("Mesa_Stair_N",     0.00, +1.18, "-Y", 1.12),
        ("Mesa_Stair_S",     0.00, -1.18, "+Y", 1.12),
        ("Mesa_Stair_W",    -1.18, -0.50, "+X", 0.74),
        ("Mesa_Stair_E",    +1.18, +0.50, "-X", 0.74),
        # West Flank Cliff Ridge (3 staircases!)
        ("RidgeW_Stair_E",  -6.82, +0.50, "-X", 0.76),
        ("RidgeW_Stair_N",  -8.50, +3.18, "-Y", 0.70),
        ("RidgeW_Stair_S",  -8.50, -3.18, "+Y", 0.70),
        # East Flank Cliff Ridge (3 staircases!)
        ("RidgeE_Stair_W",  +6.82, -0.50, "+X", 0.76),
        ("RidgeE_Stair_N",  +8.50, +3.18, "-Y", 0.70),
        ("RidgeE_Stair_S",  +8.50, -3.18, "+Y", 0.70),
    ]
    for sname, sx, sy, sdir, sw in stair_defs:
        s_objs = build_sculpted_staircase(
            sname, sx, sy, z0, z1, sdir,
            width=sw, mat=mats["ochre_stone"], steps=5, run=0.36,
            side_curbs=True, curb_mat=mats["ochre_dark"],
        )
        objs.extend(s_objs)

    bm_cliff = bmesh.new()
    bm_vein = bmesh.new()
    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_flame_o = bmesh.new()
    bm_flame_y = bmesh.new()
    bm_obs = bmesh.new()
    bm_grass = bmesh.new()

    def _add_riser_buttress_and_cracks(x0, y0, x1, y1, nx, ny, seed=1):
        """
        Multi-faceted terracotta rock cliff buttress along a Mesa or Ridge riser
        with organic forked glowing violet Vibranium rock cracks (NO rigid neon pipes!).
        Protrusion <= 0.068m so adjacent walkable ground tiles keep generous clearance!
        """
        rng = random.Random(seed)
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        if seg_len < 0.25:
            return
        n_blocks = max(1, int(round(seg_len / 0.85)))
        yaw = math.degrees(math.atan2(dy, dx))
        rm = rot_deg(0.0, 0.0, yaw)
        for bi in range(n_blocks):
            t0 = (bi + 0.04) / n_blocks
            t1 = (bi + 0.96) / n_blocks
            tm = (t0 + t1) * 0.5
            blen = seg_len * (t1 - t0)
            mx = x0 + dx * tm
            my = y0 + dy * tm
            # Lower rocky shelf & jagged stepped upper lip
            bm_add_box(bm_cliff, (mx + nx * 0.028, my + ny * 0.028, z0 + 0.115), (blen, 0.058, 0.24), rm)
            bm_add_box(bm_cliff, (mx + nx * 0.015, my + ny * 0.015, z0 + 0.315), (blen * 0.92, 0.032, 0.19), rm)
            # Short organic forked violet Vibranium crack nestled along this buttress rock face!
            if blen >= 0.45:
                ca = (x0 + dx * (t0 + 0.08 * (t1 - t0)) + nx * 0.062, y0 + dy * (t0 + 0.08 * (t1 - t0)) + ny * 0.062, z0 + rng.uniform(0.16, 0.24))
                cb = (x0 + dx * (t1 - 0.08 * (t1 - t0)) + nx * 0.062, y0 + dy * (t1 - 0.08 * (t1 - t0)) + ny * 0.062, z0 + rng.uniform(0.18, 0.28))
                bm_add_jagged_vein_crack(bm_vein, ca, cb, (nx, ny), amp_z=0.055, width=0.011, branch=True, seed=seed + bi * 17)

    # Central Mesa exposed rocky faces
    for fargs in [
        (-2.0, +0.04, -2.0, +0.96, -1, 0, 101),
        (-1.96, +1.0, -0.68, +1.0, 0, +1, 102),
        (-1.96,  0.0, -1.04,  0.0, 0, -1, 103),
        (+2.0, -0.96, +2.0, -0.04, +1, 0, 104),
        (+0.68, -1.0, +1.96, -1.0, 0, -1, 105),
        (+1.04,  0.0, +1.96,  0.0, 0, +1, 106),
        (+0.68, +1.0, +0.96, +1.0, 0, +1, 107),
        (-0.96, -1.0, -0.68, -1.0, 0, -1, 108),
    ]:
        _add_riser_buttress_and_cracks(*fargs)

    # West & East Flank Cliff Ridge exposed rocky faces
    for fargs in [
        (-8.0, +1.04, -8.0, +2.96, +1, 0, 201),
        (-7.96, +1.0, -7.04, +1.0, 0, +1, 202),
        (-7.96,  0.0, -7.04,  0.0, 0, -1, 203),
        (-8.0, -2.96, -8.0, -0.04, +1, 0, 204),
        (-9.0, -2.96, -9.0, +2.96, -1, 0, 205),
        (+8.0, +0.04, +8.0, +2.96, -1, 0, 301),
        (+7.04,  0.0, +7.96,  0.0, 0, +1, 302),
        (+7.04, -1.0, +7.96, -1.0, 0, -1, 303),
        (+8.0, -2.96, +8.0, -1.04, -1, 0, 304),
        (+9.0, -2.96, +9.0, +2.96, +1, 0, 305),
    ]:
        _add_riser_buttress_and_cracks(*fargs)

    # 4 Lit Bronze Ceremonial Braziers strictly at the 4 extreme outer corners
    # of the Central Warrior's Mesa (min center dist >= 0.50m > 0.44m!)
    for bx, by, sd in [(-1.93, +0.93, 11), (+0.93, +0.93, 12), (-0.93, -0.93, 13), (+1.93, -0.93, 14)]:
        bm_add_brazier(
            bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs,
            (bx, by, z1 - 0.004), scale=0.58, seed=sd,
        )

    # Burnished gold-capped corner sentinel capstones at West/East flank bastions (r >= 0.48m)
    for rx, ry in [(-7.07, +0.93), (-7.07, +0.07), (+7.07, -0.07), (+7.07, -0.93)]:
        bm_add_box(bm_obs,  (rx, ry, z1 + 0.036), (0.098, 0.098, 0.078))
        bm_add_box(bm_gold, (rx, ry, z1 + 0.086), (0.114, 0.114, 0.022))

    # Lush savanna grass tufts nestled at the bases of the Mesa & Flank Cliff rocks
    for gx_t, gy_t, sd in [
        (-2.08, +0.82, 41), (-2.08, +0.16, 42), (-1.45, +1.08, 43), (-1.50, -0.08, 44),
        (+2.08, -0.82, 45), (+2.08, -0.16, 46), (+1.45, -1.08, 47), (+1.50, +0.08, 48),
        (-7.92, +2.40, 49), (-7.92, -1.80, 50), (+7.92, +1.80, 51), (+7.92, -2.40, 52),
    ]:
        bm_add_grass_tuft(bm_grass, (gx_t, gy_t, z0), scale=1.05, seed=sd)

    objs.append(finish_bm("Mesa_CliffSkirts", bm_cliff, mats["wall_pbr"], box_uv_scale=1.65))
    objs.append(finish_bm("Mesa_VibraniumVeins", bm_vein, mats["vib_vein"]))
    objs.append(finish_bm("Mesa_BrazierBronze", bm_bronze, mats["bronze_dark"]))
    objs.append(finish_bm("Mesa_BrazierGold", bm_gold, mats["royal_gold"]))
    objs.append(finish_bm("Mesa_BrazierObs", bm_obs, mats["obsidian"]))
    objs.append(finish_bm("Mesa_FlameOrange", bm_flame_o, mats["flame_orange"]))
    objs.append(finish_bm("Mesa_FlameCore", bm_flame_y, mats["flame_core"]))
    objs.append(finish_bm("Mesa_CliffGrass", bm_grass, mats["leaf_mid"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. 2 Parked Sleek Wakandan Royal Talon Fighter Hover-Skiffs ((9,3) & (10,10))
# ---------------------------------------------------------------------------

def build_royal_talon_fighters(mats):
    """
    2 Heroic Black Panther Royal Talon Fighter Hover-Skiffs with gleaming
    brushed-titanium & obsidian beetle hulls, wide curved crescent open-slot
    wing blades, twin-split glowing-trimmed cockpit canopies, and vivid
    translucent violet hover-thruster rings underneath!
    Strict half-extent <= 0.475m inside each blocking tile!
    """
    z0 = elev_z(0)
    bm_pad = bmesh.new()
    bm_gold = bmesh.new()
    bm_hull = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_glow = bmesh.new()
    bm_core = bmesh.new()
    bm_hover = bmesh.new()

    talon_configs = [
        (TALON_TILES[0], +152.0),  # (9,3) North avenue pointing SE
        (TALON_TILES[1], -28.0),   # (10,10) South avenue pointing NW
    ]

    for (gx, gy), yaw_deg in talon_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(0.0, 0.0, yaw_deg)

        def wp(lx, ly, lz):
            return Vector((bx, by, z0)) + rm @ Vector((lx, ly, lz))

        # 1. Beveled dark-basalt landing pad & raised gold border frame
        bm_add_box(bm_pad, (bx, by, z0 + 0.009), (0.90, 0.90, 0.034))
        for sgn in (-1.0, 1.0):
            bm_add_box(bm_gold, (bx, by + sgn * 0.415, z0 + 0.033), (0.86, 0.026, 0.015))
            bm_add_box(bm_gold, (bx + sgn * 0.415, by, z0 + 0.033), (0.026, 0.80, 0.015))

        # 2. Vivid translucent glowing violet hover-thruster torus ring underneath!
        bm_add_torus(bm_hover, (bx, by, z0 + 0.088), 0.275, 0.325, 0.030, rot_mat3=rm, major_seg=18, minor_seg=6)
        bm_add_torus(bm_core,  (bx, by, z0 + 0.088), 0.275, 0.325, 0.011, rot_mat3=rm, major_seg=16, minor_seg=4)
        bm_add_cyl(bm_dark, wp(0.0, -0.02, 0.165), 0.125, 0.155, 0.060, rot_mat3=rm, segs=10)
        bm_add_cyl(bm_glow, wp(0.0, -0.02, 0.130), 0.095, 0.078, 0.018, rot_mat3=rm, segs=10)

        # 3. Sculpted Organic Beetle-Oval Brushed-Titanium Fuselage Loft
        fuse_rings = [
            (-0.39, 0.285, 0.062, 0.044),
            (-0.25, 0.305, 0.128, 0.082),
            (-0.06, 0.322, 0.156, 0.098),
            (+0.15, 0.304, 0.140, 0.082),
            (+0.32, 0.274, 0.086, 0.052),
            (+0.42, 0.246, 0.030, 0.022),
        ]
        tmp_f = bmesh.new()
        vrings = []
        f_segs = 10
        for ly, lz, rx, rz in fuse_rings:
            ring = []
            for k in range(f_segs):
                a = 2.0 * math.pi * k / f_segs
                pz = math.sin(a) * rz * (0.72 if math.sin(a) < 0 else 1.10)
                px = math.cos(a) * rx
                ring.append(tmp_f.verts.new(wp(px, ly, lz + pz)))
            vrings.append(ring)
        tmp_f.faces.new(list(reversed(vrings[0])))
        tmp_f.faces.new(vrings[-1])
        for ri in range(len(vrings) - 1):
            ra, rb = vrings[ri], vrings[ri + 1]
            for k in range(f_segs):
                nk = (k + 1) % f_segs
                tmp_f.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bmesh.ops.recalc_face_normals(tmp_f, faces=tmp_f.faces)
        vmap = [bm_hull.verts.new(v.co) for v in tmp_f.verts]
        for f in tmp_f.faces:
            bm_hull.faces.new([vmap[v.index] for v in f.verts])
        tmp_f.free()

        # 4. Wide Curved Swept Crescent Beetle Wing-Blades with Open Wing-Slots!
        for sx in (-1.0, 1.0):
            wing_curve = [
                (sx * 0.105, +0.295, 0.262, 0.048, 0.022),
                (sx * 0.245, +0.215, 0.258, 0.072, 0.026),
                (sx * 0.345, +0.060, 0.255, 0.080, 0.028),
                (sx * 0.352, -0.120, 0.268, 0.074, 0.026),
                (sx * 0.260, -0.275, 0.285, 0.062, 0.024),
                (sx * 0.125, -0.360, 0.292, 0.046, 0.020),
            ]
            tmp_w = bmesh.new()
            wrings = []
            for lx, ly, lz, w_rad, h_th in wing_curve:
                prof = [
                    (-sx * w_rad * 0.65, 0.0, 0.0),
                    (-sx * w_rad * 0.15, 0.0, +h_th),
                    (+sx * w_rad * 0.58, 0.0, +h_th * 0.58),
                    (+sx * w_rad * 0.88, 0.0, 0.0),
                    (+sx * w_rad * 0.58, 0.0, -h_th * 0.58),
                    (-sx * w_rad * 0.15, 0.0, -h_th),
                ]
                wrings.append([tmp_w.verts.new(wp(lx + px, ly + py, lz + pz)) for px, py, pz in prof])
            tmp_w.faces.new(list(reversed(wrings[0])))
            tmp_w.faces.new(wrings[-1])
            for ri in range(len(wrings) - 1):
                ra, rb = wrings[ri], wrings[ri + 1]
                for k in range(6):
                    nk = (k + 1) % 6
                    tmp_w.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            bmesh.ops.recalc_face_normals(tmp_w, faces=tmp_w.faces)
            vmap = [bm_hull.verts.new(v.co) for v in tmp_w.verts]
            for f in tmp_w.faces:
                bm_hull.faces.new([vmap[v.index] for v in f.verts])
            tmp_w.free()

            # Dark obsidian aero-strake + bright glowing violet inner wing-slot conduit!
            strake_pts = [wp(lx + sx * 0.015, ly, lz + 0.030) for lx, ly, lz, _, _ in wing_curve[1:5]]
            bm_add_tube(bm_dark, strake_pts, 0.016, segs=4, cap_ends=True)

            glow_pts = [wp(lx - sx * 0.052, ly, lz + 0.010) for lx, ly, lz, _, _ in wing_curve[1:5]]
            bm_add_tube(bm_glow, glow_pts, 0.013, segs=4, cap_ends=True)

            bm_add_box(bm_dark, wp(sx * 0.20, -0.06, 0.260), (0.15, 0.048, 0.026), rm @ rot_deg(0, 0, sx * -18))

            # Swept Twin Dorsal Tail Stabilizer Fins & Twin Violet Plasma Thrusters
            fin_pts = [
                wp(sx * 0.078, -0.17, 0.365),
                wp(sx * 0.098, -0.28, 0.435),
                wp(sx * 0.110, -0.38, 0.468),
            ]
            bm_add_tube(bm_dark, fin_pts, [0.020, 0.024, 0.013], segs=4, cap_ends=True)
            bm_add_cyl(bm_dark, wp(sx * 0.078, -0.370, 0.288), 0.032, 0.028, 0.056, rot_mat3=rm @ rot_deg(90, 0, 0), segs=8)
            bm_add_cyl(bm_core, wp(sx * 0.078, -0.400, 0.288), 0.022, 0.022, 0.016, rot_mat3=rm @ rot_deg(90, 0, 0), segs=8)

        # 5. Twin-Split Sleek Tinted Cockpit Canopy + Glowing Violet Trim + Gold Nose Crest!
        for sx in (-1.0, 1.0):
            bm_add_frustum_box(
                bm_glass, wp(sx * 0.052, +0.06, 0.348),
                (0.084, 0.30), (0.048, 0.17), 0.068,
                rot_mat3=rm @ rot_deg(-8, sx * 12, 0),
            )
            c_pts = [
                wp(sx * 0.105, -0.07, 0.375),
                wp(sx * 0.096, +0.10, 0.385),
                wp(sx * 0.058, +0.25, 0.352),
            ]
            bm_add_tube(bm_glow, c_pts, 0.011, segs=4, cap_ends=True)

        bm_add_box(bm_dark, wp(0.0, +0.04, 0.412), (0.036, 0.38, 0.038), rm @ rot_deg(-6, 0, 0))
        bm_add_box(bm_gold, wp(0.0, +0.32, 0.325), (0.056, 0.115, 0.016), rm @ rot_deg(-12, 0, 0))

    return [o for o in [
        finish_bm("Talon_Pads", bm_pad, mats["obsidian"]),
        finish_bm("Talon_GoldTrim", bm_gold, mats["royal_gold"]),
        finish_bm("Talon_Hull", bm_hull, mats["talon_hull"], smooth=True),
        finish_bm("Talon_DarkArmor", bm_dark, mats["talon_dark"]),
        finish_bm("Talon_Canopy", bm_glass, mats["canopy_glass"], smooth=True),
        finish_bm("Talon_VibGlow", bm_glow, mats["vib_glow"]),
        finish_bm("Talon_VibCore", bm_core, mats["vib_core"]),
        finish_bm("Talon_HoverRings", bm_hover, mats["vib_hover"], smooth=True),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 4. 10 Towering Dark-Basalt Black Panther Vibranium Totem Obelisks
# ---------------------------------------------------------------------------

def build_vibranium_obelisks(mats):
    """
    10 Sculpted Dark-Basalt Black Panther Vibranium Totem Obelisk Spires:
      - Lean 2-tier stepped basalt plinth (zero wasted bevel verts!)
      - Burnished royal-gold base & shoulder collar bands
      - Tall tapered chamfered dark-obsidian monolith shaft
      - Steep obsidian pyramidion apex cap with glowing violet keystone
      - Proud glowing violet Wakandan geometric rune inlays on ALL 4 faces!
    """
    z0 = elev_z(0)
    bm_obs = bmesh.new()
    bm_obs_hi = bmesh.new()
    bm_gold = bmesh.new()
    bm_rune = bmesh.new()
    bm_core = bmesh.new()

    for idx, (gx, gy) in enumerate(OBELISK_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        is_inner = (gx in (6, 13))
        shaft_h = 1.00 if is_inner else 0.92
        cap_h = 0.23 if is_inner else 0.21

        # Crisp 2-tier stepped basalt plinth + burnished gold lower collar
        bm_add_frustum_box(bm_obs_hi, (bx, by, z0 - 0.008), (0.62, 0.62), (0.56, 0.56), 0.082)
        bm_add_frustum_box(bm_obs,    (bx, by, z0 + 0.074), (0.48, 0.48), (0.44, 0.44), 0.074)
        bm_add_box(bm_gold,           (bx, by, z0 + 0.160), (0.41, 0.41, 0.026))

        # Tapered chamfered dark-obsidian monolith shaft
        z_shaft_bot = z0 + 0.173
        z_shaft_top = z_shaft_bot + shaft_h
        w_bot = 0.36
        w_top = 0.23
        bm_add_frustum_box(
            bm_obs, (bx, by, z_shaft_bot),
            (w_bot, w_bot), (w_top, w_top), shaft_h,
            bevel=0.018,
        )

        # Gold upper collar + steep pointed pyramidion cap + violet apex jewel
        bm_add_box(bm_gold, (bx, by, z_shaft_top + 0.014), (w_top + 0.040, w_top + 0.040, 0.028))
        bm_add_pyramid(bm_obs_hi, (bx, by, z_shaft_top + 0.028), (w_top + 0.012, w_top + 0.012), cap_h)
        bm_add_pyramid(bm_core, (bx, by, z_shaft_top + 0.028 + cap_h - 0.038), (0.052, 0.052), 0.058)

        # Proud glowing violet Wakandan geometric rune glyphs on ALL 4 faces!
        slope = ((w_bot - w_top) * 0.5) / shaft_h
        tilt_deg = math.degrees(math.atan(slope))

        def _half_w(t_h):
            return (w_bot * 0.5) * (1.0 - t_h) + (w_top * 0.5) * t_h

        glyph_specs = [
            (0.84, "diamond"),
            (0.68, "split_bars"),
            (0.52, "chevron"),
            (0.36, "cross_dot"),
            (0.20, "pillars"),
        ]
        for face_idx in range(4):
            yaw = face_idx * 90.0
            rm_face = rot_deg(0.0, 0.0, yaw)
            rm_rune = rm_face @ rot_deg(-tilt_deg, 0.0, 0.0)

            for t_h, gkind in glyph_specs:
                gz = z_shaft_bot + t_h * shaft_h
                gy_out = _half_w(t_h) + 0.016
                base_p = Vector((bx, by, gz)) + rm_face @ Vector((0.0, gy_out, 0.0))

                if gkind == "diamond":
                    bm_add_box(bm_rune, base_p, (0.060, 0.010, 0.060), rm_rune @ rot_deg(0, 45, 0))
                elif gkind == "split_bars":
                    for sx in (-0.032, +0.032):
                        p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                        bm_add_box(bm_rune, p, (0.018, 0.010, 0.098), rm_rune)
                elif gkind == "chevron":
                    for sx, ang_y in [(-0.022, 32.0), (+0.022, -32.0)]:
                        p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                        bm_add_box(bm_rune, p, (0.016, 0.010, 0.076), rm_rune @ rot_deg(0, ang_y, 0))
                elif gkind == "cross_dot":
                    bm_add_box(bm_rune, base_p, (0.090, 0.010, 0.018), rm_rune)
                    bm_add_box(bm_core, base_p + rm_rune @ Vector((0.0, 0.008, 0.035)), (0.026, 0.008, 0.026), rm_rune)
                else:
                    bm_add_box(bm_rune, base_p, (0.018, 0.010, 0.118), rm_rune)
                    for sx in (-0.044, +0.044):
                        p = base_p + rm_rune @ Vector((sx, 0.0, -0.018))
                        bm_add_box(bm_rune, p, (0.014, 0.010, 0.054), rm_rune)

    return [o for o in [
        finish_bm("Obelisks_Shafts", bm_obs, mats["obsidian"]),
        finish_bm("Obelisks_CapsPlinths", bm_obs_hi, mats["obsidian_hi"]),
        finish_bm("Obelisks_GoldCollars", bm_gold, mats["royal_gold"]),
        finish_bm("Obelisks_VibRunes", bm_rune, mats["vib_glow"]),
        finish_bm("Obelisks_VibCores", bm_core, mats["vib_core"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 5. 22 Hindering Cover Tiles (<= 0.34m tall, center radius r >= 0.285m clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    22 Sculpted Wakandan Hindering Cover Tiles (height <= 0.335m, min center r >= 0.285m):
      - 6 Bold Vivid Amethyst-Violet Vibranium Crystal Clusters + Mossy Rocks + Grass
      - 8 High-Contrast Carved Ochre-Sandstone Low Tribal Chevron Cover Walls
      - 4 Lit Bronze Ceremonial Fire Braziers framing the Central Mesa
      - 4 Mesa-Approach Carved Tribal Walls + Crystal/Brazier Accents
    """
    z0 = elev_z(0)
    bm_ochre = bmesh.new()
    bm_ochre_dk = bmesh.new()
    bm_crys = bmesh.new()
    bm_crys_core = bmesh.new()
    bm_rock = bmesh.new()
    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_obs = bmesh.new()
    bm_flame_o = bmesh.new()
    bm_flame_y = bmesh.new()
    bm_grass = bmesh.new()

    def _add_crystal_cluster_at(cx, cy, main_h=0.330, seed=1, tile_center=None):
        """
        Bold faceted amethyst-violet Vibranium crystal cluster + mossy desert boulders!
        All shards stay <= 0.335m above z0 and strictly outside r >= 0.29m from tile_center!
        """
        rng = random.Random(seed)
        # Mossy gray-ochre desert rocks cradling the glowing crystal outcrop!
        # Push rocks slightly away from tile center so center stays wide open!
        if tile_center is not None:
            out_v = Vector((cx - tile_center[0], cy - tile_center[1], 0.0))
            out_d = out_v.normalized() if out_v.length > 1e-4 else Vector((1, 0, 0))
            perp = Vector((-out_d.y, out_d.x, 0.0))
        else:
            out_d = Vector((1, 0, 0))
            perp = Vector((0, 1, 0))

        rk1 = Vector((cx, cy, z0 + 0.050)) + perp * 0.055 + out_d * 0.015
        rk2 = Vector((cx, cy, z0 + 0.042)) - perp * 0.052 + out_d * 0.012
        bm_add_boulder(bm_rock, (rk1.x, rk1.y, rk1.z), (0.072, 0.062, 0.066), seed=seed + 10)
        bm_add_boulder(bm_rock, (rk2.x, rk2.y, rk2.z), (0.064, 0.055, 0.054), seed=seed + 20)

        # Bold central glowing amethyst crystal spire + glowing violet core facet!
        bm_add_crystal_shard(
            bm_crys, (cx, cy, z0 - 0.008), 0.062, main_h,
            rot_deg(rng.uniform(-5, 5), rng.uniform(-5, 5), rng.uniform(0, 60)), sides=5, tip_ratio=0.32,
        )
        bm_add_crystal_shard(
            bm_crys_core, (cx + out_d.x * 0.015, cy + out_d.y * 0.015, z0 + main_h * 0.36), 0.032, main_h * 0.60,
            rot_deg(6, -6, 20), sides=5, tip_ratio=0.40,
        )
        # 3 radiating satellite crystal shards angling slightly outward!
        for k in range(3):
            ang = math.radians(k * 120.0 + rng.uniform(-16, 16))
            ox, oy = math.cos(ang) * 0.052, math.sin(ang) * 0.052
            sh = main_h * rng.uniform(0.60, 0.82)
            tilt = rot_deg(math.sin(ang) * -16.0, math.cos(ang) * 16.0, k * 120.0)
            bm_add_crystal_shard(bm_crys, (cx + ox, cy + oy, z0 - 0.008), 0.042, sh, tilt, sides=5, tip_ratio=0.32)

    def _add_tribal_wall(bx, by, edge_dir, length=0.78, seed=1):
        """
        Bold carved ochre-sandstone Wakandan low tribal chevron wall along one tile edge
        (inner face >= 0.330m from center, height = 0.312m <= 0.340m!).
        """
        off = 0.390
        if edge_dir == "+Y":
            wx, wy, yaw = bx, by + off, 0.0
        elif edge_dir == "-Y":
            wx, wy, yaw = bx, by - off, 0.0
        elif edge_dir == "+X":
            wx, wy, yaw = bx + off, by, 90.0
        else:
            wx, wy, yaw = bx - off, by, 90.0
        rm = rot_deg(0.0, 0.0, yaw)

        def lp(u, v, z):
            return Vector((wx, wy, z0)) + rm @ Vector((u, v, z))

        bm_add_box(bm_ochre, lp(0.0, 0.0, 0.125), (length, 0.112, 0.266), rm)
        bm_add_box(bm_ochre, lp(0.0, 0.0, 0.272), (length + 0.032, 0.136, 0.032), rm)
        for su in (-1.0, 1.0):
            pu = su * (length * 0.5 - 0.056)
            bm_add_box(bm_ochre,    lp(pu, 0.0, 0.148), (0.132, 0.138, 0.310), rm)
            bm_add_box(bm_ochre_dk, lp(pu, 0.0, 0.312), (0.148, 0.150, 0.022), rm)

        # High-contrast dark-umber carved Wakandan chevron frieze on BOTH wall faces!
        for sv in (-1.0, 1.0):
            bm_add_box(bm_ochre_dk, lp(0.0, sv * 0.068, 0.222), (length - 0.18, 0.014, 0.022), rm)
            bm_add_box(bm_ochre_dk, lp(0.0, sv * 0.068, 0.072), (length - 0.18, 0.014, 0.022), rm)
            for k in range(4):
                u_ch = -0.21 + k * 0.14
                bm_add_box(bm_ochre_dk, lp(u_ch, sv * 0.069, 0.148), (0.056, 0.014, 0.056), rm @ rot_deg(0, 45, 0))

        bm_add_grass_tuft(bm_grass, lp(-length * 0.44, 0.0, 0.0), scale=0.88, seed=seed + 3)

    # 1. 6 Vivid Amethyst-Violet Vibranium Crystal Clusters + Mossy Desert Rocks
    for idx, (gx, gy) in enumerate(HIND_CRYSTAL_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        sx = -1.0 if bx < 0 else 1.0
        sy = 1.0 if by >= 0 else -1.0
        _add_crystal_cluster_at(bx + sx * 0.345, by + sy * 0.345, main_h=0.332, seed=500 + idx * 17, tile_center=(bx, by))
        _add_crystal_cluster_at(bx - sx * 0.355, by + sy * 0.350, main_h=0.225, seed=600 + idx * 17, tile_center=(bx, by))
        bm_add_grass_tuft(bm_grass, (bx + sx * 0.36, by - sy * 0.36, z0), scale=1.05, seed=700 + idx)

    # 2. 8 Carved Ochre-Sandstone Low Tribal Cover Walls
    wall_orient = {
        (4, 8): "-Y",  (15, 5): "+Y",
        (8, 2): "+Y",  (11, 11): "-Y",
        (8, 11): "-Y", (11, 2): "+Y",
        (3, 7): "-X",  (16, 6): "+X",
    }
    for idx, (gx, gy) in enumerate(HIND_WALL_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        _add_tribal_wall(bx, by, wall_orient[(gx, gy)], length=0.78, seed=800 + idx * 13)

    # 3. 4 Lit Bronze Ceremonial Fire Braziers framing the Central Mesa Diagonals
    for idx, (gx, gy) in enumerate(HIND_BRAZIER_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        sx = 1.0 if bx < 0 else -1.0
        sy = -1.0 if by > 0 else 1.0
        bm_add_brazier(
            bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs,
            (bx + sx * 0.330, by + sy * 0.330, z0), scale=0.96, seed=900 + idx * 11,
        )
        bm_add_box(bm_ochre, (bx - sx * 0.36, by - sy * 0.36, z0 + 0.072), (0.16, 0.16, 0.154))
        bm_add_grass_tuft(bm_grass, (bx - sx * 0.36, by + sy * 0.36, z0), scale=0.92, seed=950 + idx)

    # 4. 4 Mesa-Approach Carved Tribal Barriers + Crystal/Brazier Corner Accents
    approach_cfg = [
        ((7, 6), "-X", "crystal"),
        ((12, 7), "+X", "crystal"),
        ((9, 4), "-X", "brazier"),
        ((10, 9), "+X", "brazier"),
    ]
    for idx, ((gx, gy), ed, accent) in enumerate(approach_cfg):
        bx, by = tile_xy(gx, gy, W, H)
        _add_tribal_wall(bx, by, ed, length=0.72, seed=1000 + idx * 19)
        ax = bx + (0.355 if ed == "-X" else -0.355)
        ay = by + (0.350 if by >= 0 else -0.350)
        if accent == "crystal":
            _add_crystal_cluster_at(ax, ay, main_h=0.245, seed=1100 + idx * 13, tile_center=(bx, by))
        else:
            bm_add_brazier(bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs, (ax, ay, z0), scale=0.72, seed=1150 + idx)

    return [o for o in [
        finish_bm("Cover_TribalWalls", bm_ochre, mats["ochre_stone"]),
        finish_bm("Cover_TribalFrieze", bm_ochre_dk, mats["ochre_dark"]),
        finish_bm("Cover_VibCrystals", bm_crys, mats["vib_crystal"]),
        finish_bm("Cover_VibCrystalCores", bm_crys_core, mats["vib_core"]),
        finish_bm("Cover_DesertRocks", bm_rock, mats["desert_rock"]),
        finish_bm("Cover_BrazierBronze", bm_bronze, mats["bronze_dark"]),
        finish_bm("Cover_BrazierGold", bm_gold, mats["royal_gold"]),
        finish_bm("Cover_BrazierObs", bm_obs, mats["obsidian"]),
        finish_bm("Cover_FlameOrange", bm_flame_o, mats["flame_orange"]),
        finish_bm("Cover_FlameCore", bm_flame_y, mats["flame_core"]),
        finish_bm("Cover_GrassTufts", bm_grass, mats["leaf_mid"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 6. Outer Canyon Rim, Collector Tray, 4 Inward Waterfalls, 6 Wide Acacias & 6 Gold-Ribbed Spires
# ---------------------------------------------------------------------------

def build_outer_canyon_rim_and_landmarks(mats):
    """
    Sculpts the dramatic sunlit Wakanda Citadel Basin outer canyon rim strictly
    outside |bx| > 10.05 or |by| > 7.05, keeping South front edge (by < -7.04)
    strictly low (z <= 0.14m):
      - Matte dark-basalt museum collector plinth tray
      - Multi-tiered organic sunlit terracotta red-rock canyon cliffs laced
        with forked jagged glowing violet Vibranium cliff cracks & cliff bushes!
      - 4 Inward-Facing Cascading Turquoise Corner Waterfalls & Wide Shimmering
        Splash Pools (NW, NE, SW, SE) clearly visible from EVERY 3/4 view!
      - 6 Wide, Graceful Flat-Topped Emerald Savanna Acacia Trees
      - 6 Monumental Gleaming Black-and-Gold Afrofuturist Wakandan Spires!
    """
    bm_tray = bmesh.new()
    bm_cliff = bmesh.new()
    bm_terra_lt = bmesh.new()
    bm_terra_dk = bmesh.new()
    bm_vein = bmesh.new()
    bm_wbed = bmesh.new()
    bm_wpool = bmesh.new()
    bm_wfall = bmesh.new()
    bm_wfoam = bmesh.new()
    bm_bark = bmesh.new()
    bm_leaf_dk = bmesh.new()
    bm_leaf_md = bmesh.new()
    bm_leaf_lt = bmesh.new()
    bm_spire_obs = bmesh.new()
    bm_spire_gold = bmesh.new()
    bm_spire_glow = bmesh.new()

    hw = W * 0.5  # 10.0
    hh = H * 0.5  # 7.0
    rim_x_out = 11.95
    rim_yn_out = 8.75
    rim_ys_out = 7.82

    # 1. Matte Dark-Basalt Collector Tray (SLAB_BOT_Z = -0.380 .. -0.195)
    tray_cy = (rim_yn_out - rim_ys_out) * 0.5
    tray_w = rim_x_out * 2.0 + 0.24
    tray_d = rim_yn_out + rim_ys_out + 0.24
    bm_add_box(bm_tray, (0.0, tray_cy, SLAB_BOT_Z + 0.095), (tray_w, tray_d, 0.19), bevel=0.032)

    bm_add_box(bm_tray, (0.0,  (hh + 0.06 + rim_yn_out) * 0.5, -0.20), (tray_w - 0.14, rim_yn_out - hh - 0.06, 0.16))
    bm_add_box(bm_tray, (0.0, -(hh + 0.06 + rim_ys_out) * 0.5, -0.20), (tray_w - 0.14, rim_ys_out - hh - 0.06, 0.16))
    bm_add_box(bm_tray, ( (hw + 0.06 + rim_x_out) * 0.5, 0.0, -0.20), (rim_x_out - hw - 0.06, H + 0.12, 0.16))
    bm_add_box(bm_tray, (-(hw + 0.06 + rim_x_out) * 0.5, 0.0, -0.20), (rim_x_out - hw - 0.06, H + 0.12, 0.16))

    # 2. Multi-Tiered Organic Sunlit Terracotta Red-Rock Canyon Cliffs
    # Exact safety bounds per region so ZERO vertices ever encroach into playable grid or raise South rim!
    NORTH_CLAMP = (-rim_x_out, +rim_x_out, +7.09, rim_yn_out)
    WEST_CLAMP  = (-rim_x_out, -10.09, -6.98, rim_yn_out)
    EAST_CLAMP  = (+10.09, +rim_x_out, -6.98, rim_yn_out)
    SOUTH_CLAMP = (-rim_x_out, +rim_x_out, -rim_ys_out, -7.08)

    # -- NORTH CANYON RIM (dramatic asymmetric multi-tier red-rock strata!) --
    north_tiers = [
        # (cx, cy, sx, sy, z_top, yaw, seed, cap_h)
        (-11.05, +8.18, 2.05, 1.35, 1.18, +8.0,  1001, 0.14),  # NW Waterfall High Peak
        (-9.60,  +7.95, 2.05, 1.48, 0.96, -5.0,  1002, 0.12),
        (-8.15,  +7.98, 2.15, 1.55, 0.88, +6.0,  1003, 0.10),  # NW Afrofuturist Spire Peak!
        (-6.40,  +7.90, 2.00, 1.44, 0.72, -7.0,  1004, 0.09),
        (-5.05,  +7.96, 1.95, 1.45, 0.64, +5.0,  1005, 0.08),  # Acacia #2 Terrace!
        (-3.55,  +7.82, 1.75, 1.24, 0.42, -6.0,  1006, 0.00),
        # Open North-Center Stepped Citadel Sill (lets North avenue breathe!)
        (-1.85,  +7.64, 2.05, 1.02, 0.22, +3.0,  1007, 0.00),
        ( 0.00,  +7.64, 2.20, 1.00, 0.18,  0.0,  1008, 0.00),
        (+1.85,  +7.64, 2.05, 1.02, 0.22, -3.0,  1009, 0.00),
        # NE Ridge rising to NE Waterfall High Peak!
        (+3.55,  +7.82, 1.75, 1.24, 0.42, +6.0,  1010, 0.00),
        (+5.15,  +7.96, 1.98, 1.45, 0.64, -5.0,  1011, 0.08),  # Acacia #3 Terrace!
        (+6.60,  +7.90, 2.00, 1.44, 0.74, +7.0,  1012, 0.09),
        (+8.15,  +7.98, 2.15, 1.55, 0.88, -6.0,  1013, 0.10),  # NE Afrofuturist Spire Peak!
        (+9.60,  +7.95, 2.05, 1.48, 0.98, +5.0,  1014, 0.12),
        (+11.05, +8.18, 2.05, 1.35, 1.16, -8.0,  1015, 0.14),  # NE Waterfall High Peak
    ]
    for cx, cy, sx, sy, zt, yaw, sd, ch in north_tiers:
        # Lower broad strata shelf
        bm_add_rock_strata_slab(bm_cliff, (cx, cy, 0.0), sx, sy, -0.22, zt * 0.56, top_scale=0.88, rot_yaw=yaw, seed=sd, clamped_bounds=NORTH_CLAMP)
        # Upper stepped crag
        bm_add_rock_strata_slab(bm_cliff, (cx, cy + 0.10, 0.0), sx * 0.82, sy * 0.80, zt * 0.50, zt, top_scale=0.82, rot_yaw=-yaw * 0.7, seed=sd + 30, clamped_bounds=NORTH_CLAMP)
        if ch > 0.0:
            bm_add_rock_strata_slab(bm_terra_lt, (cx, cy + 0.18, 0.0), sx * 0.58, sy * 0.58, zt - 0.04, zt + ch, top_scale=0.78, rot_yaw=yaw * 0.5, seed=sd + 60, clamped_bounds=NORTH_CLAMP)

    # -- WEST & EAST CANYON WALLS (multi-tiered natural red-rock cliff ridges!) --
    for side_s, clamp_b, sd_off in [(-1.0, WEST_CLAMP, 2000), (+1.0, EAST_CLAMP, 3000)]:
        flank_tiers = [
            # (by, sy, z_top, x_center_abs, sx, yaw, cap_h)
            (+7.55, 1.55, 1.14, 11.42, 1.15, +7.0,  0.12),  # Corner cliff cheek behind N waterfall
            (+5.05, 1.75, 0.74, 11.05, 1.68, -6.0,  0.08),  # Acacia #1 / #4 Cliff Terrace!
            (+3.65, 1.85, 0.90, 11.08, 1.72, +5.0,  0.10),
            (+2.20, 1.90, 0.88, 11.06, 1.75, -5.0,  0.10),  # Spire #3 / #5 Cliff Bastion!
            (+0.45, 2.05, 1.02, 11.12, 1.72, +6.0,  0.12),  # Tall central cliff crest
            (-1.10, 1.85, 0.88, 11.08, 1.72, -6.0,  0.10),
            (-2.30, 1.75, 0.82, 11.06, 1.72, +5.0,  0.09),  # Spire #4 / #6 Cliff Bastion!
            (-3.95, 1.85, 0.64, 11.04, 1.65, -7.0,  0.06),  # Acacia #5 / #6 Cliff Terrace!
            (-5.85, 1.95, 0.78, 11.48, 1.02, +6.0,  0.08),  # SW/SE Outer Waterfall Drop Crag!
        ]
        for idx, (by_c, sy_c, zt, xa, sx_c, yaw, ch) in enumerate(flank_tiers):
            cx_c = side_s * xa
            bm_add_rock_strata_slab(bm_cliff, (cx_c, by_c, 0.0), sx_c, sy_c, -0.22, zt * 0.58, top_scale=0.88, rot_yaw=yaw * side_s, seed=sd_off + idx, clamped_bounds=clamp_b)
            bm_add_rock_strata_slab(bm_cliff, (cx_c + side_s * 0.10, by_c, 0.0), sx_c * 0.80, sy_c * 0.82, zt * 0.52, zt, top_scale=0.82, rot_yaw=-yaw * side_s * 0.6, seed=sd_off + 30 + idx, clamped_bounds=clamp_b)
            if ch > 0.0:
                bm_add_rock_strata_slab(bm_terra_lt, (cx_c + side_s * 0.16, by_c, 0.0), sx_c * 0.56, sy_c * 0.60, zt - 0.04, zt + ch, top_scale=0.76, rot_yaw=yaw * side_s * 0.4, seed=sd_off + 60 + idx, clamped_bounds=clamp_b)

    # -- LOW SCULPTED SOUTH FRONT CANYON LIP (by in [-7.80 .. -7.08], STRICTLY z <= 0.132m!) --
    south_x_segs = [
        (-10.85, 2.05, 0.118, +6.0, 4001),
        (-8.85,  2.25, 0.128, -5.0, 4002),
        (-6.60,  2.45, 0.120, +4.0, 4003),
        (-4.25,  2.40, 0.106, -4.0, 4004),
        (-1.90,  2.30, 0.088, +3.0, 4005),
        ( 0.00,  2.15, 0.078,  0.0, 4006),
        (+1.90,  2.30, 0.088, -3.0, 4007),
        (+4.25,  2.40, 0.106, +4.0, 4008),
        (+6.60,  2.45, 0.120, -4.0, 4009),
        (+8.85,  2.25, 0.128, +5.0, 4010),
        (+10.85, 2.05, 0.118, -6.0, 4011),
    ]
    for sx_c, sw_c, zt_s, yaw, sd in south_x_segs:
        bm_add_rock_strata_slab(bm_cliff, (sx_c, -7.45, 0.0), sw_c, 0.66, -0.22, zt_s, top_scale=0.80, rot_yaw=yaw, seed=sd, clamped_bounds=SOUTH_CLAMP)

    # 3. Organic Forked Jagged Glowing Violet Vibranium Cliff Cracks (NO rigid horizontal pipes!)
    # Scattered natural lightning-fissure clusters embedded into the terraced canyon rock faces!
    north_cracks = [
        ((-9.5, +7.26, 0.42), (-8.1, +7.26, 0.56), (0, -1), 701),
        ((-7.4, +7.28, 0.34), (-5.9, +7.28, 0.44), (0, -1), 702),
        ((-4.6, +7.30, 0.24), (-3.3, +7.30, 0.30), (0, -1), 703),
        ((+3.3, +7.30, 0.30), (+4.6, +7.30, 0.24), (0, -1), 704),
        ((+5.9, +7.28, 0.44), (+7.4, +7.28, 0.34), (0, -1), 705),
        ((+8.1, +7.26, 0.56), (+9.5, +7.26, 0.42), (0, -1), 706),
    ]
    for p0, p1, nxy, sd in north_cracks:
        bm_add_jagged_vein_crack(bm_vein, p0, p1, nxy, amp_z=0.075, width=0.017, branch=True, seed=sd)

    for side_s, sd_b in [(-1.0, 720), (+1.0, 740)]:
        ix = side_s * 10.22
        nx = -side_s
        for (y0, z0_c), (y1, z1_c), k in [
            ((+4.5, 0.38), (+3.1, 0.50), 0),
            ((+1.8, 0.48), (+0.1, 0.58), 1),
            ((-0.9, 0.46), (-2.5, 0.36), 2),
            ((-3.2, 0.32), (-4.4, 0.24), 3),
        ]:
            bm_add_jagged_vein_crack(bm_vein, (ix, y0, z0_c), (ix, y1, z1_c), (nx, 0), amp_z=0.068, width=0.016, branch=True, seed=sd_b + k * 5)

    # Subtle forked violet Vibranium cracks tucked snugly onto the South front rock slab faces (z <= 0.10m!)
    for (x0, x1, sd) in [(-9.25, -8.35, 761), (-6.95, -6.15, 762), (+6.15, +6.95, 763), (+8.35, +9.25, 764)]:
        bm_add_jagged_vein_crack(bm_vein, (x0, -7.66, 0.045), (x1, -7.66, 0.068), (0, -1), amp_z=0.014, width=0.012, branch=False, seed=sd)

    # 4. 4 Dramatic INWARD-FACING Cascading Turquoise Corner Waterfalls & Wide Shimmering Splash Pools!
    # Every waterfall pours INWARD toward the valley so ALL 4 shine brilliantly in every 3/4 view!
    def _build_corner_waterfall(top_pos, pool_pos, pool_rx, pool_ry, drop_dir_xy, clamp_b, seed=1):
        rng = random.Random(seed)
        tx, ty, tz = top_pos
        px, py = pool_pos
        dx, dy = drop_dir_xy
        d_len = max(1e-4, math.hypot(dx, dy))
        ux, uy = dx / d_len, dy / d_len
        vx, vy = -uy, ux

        # Wide recessed dark-teal pool bed & luminous shimmering turquoise pool surface (13cm apart -> ZERO Z-fighting!)
        bm_add_cyl(bm_wbed,  (px, py, -0.16), pool_rx, pool_rx * 0.96, 0.04, segs=12)
        bm_add_cyl(bm_wpool, (px, py, -0.02), pool_rx * 0.94, pool_rx * 0.94, 0.028, segs=12)

        # Dark wet terracotta rocks & emerald moss boulders framing the waterfall cove!
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0 + rng.uniform(-0.16, 0.16)
            rx_k = px + math.cos(a) * (pool_rx + 0.08)
            ry_k = py + math.sin(a) * (pool_ry + 0.08)
            if abs(rx_k) < 10.20 and abs(ry_k) < 7.18:
                continue
            r_h = 0.095 if ry_k < -6.92 else rng.uniform(0.12, 0.22)
            bm_add_boulder(bm_terra_dk, (rx_k, ry_k, r_h * 0.42), (0.18, 0.16, r_h * 0.72), seed=seed + 30 + k, clamped_bounds=clamp_b)

        # Wide curved parabolic pale-turquoise waterfall curtain plunging smoothly into pool!
        w_half = 0.34
        thick = 0.050
        steps = 6
        tmp_wf = bmesh.new()
        rings = []
        span_xy = math.hypot(px - tx, py - ty) * 0.80
        for i in range(steps + 1):
            t = i / float(steps)
            horiz = span_xy * (0.08 + 0.92 * t)
            cz = tz * (1.0 - (t ** 1.70)) + (-0.025) * (t ** 1.70)
            wh = w_half * (0.82 + 0.42 * t)
            cx_i = tx + ux * horiz
            cy_i = ty + uy * horiz
            p_fl = Vector((cx_i + vx * wh + ux * thick * 0.5, cy_i + vy * wh + uy * thick * 0.5, cz))
            p_fr = Vector((cx_i - vx * wh + ux * thick * 0.5, cy_i - vy * wh + uy * thick * 0.5, cz))
            p_br = Vector((cx_i - vx * wh - ux * thick * 0.5, cy_i - vy * wh - uy * thick * 0.5, cz))
            p_bl = Vector((cx_i + vx * wh - ux * thick * 0.5, cy_i + vy * wh - uy * thick * 0.5, cz))
            rings.append([tmp_wf.verts.new(p) for p in (p_fl, p_fr, p_br, p_bl)])
        tmp_wf.faces.new(list(reversed(rings[0])))
        tmp_wf.faces.new(rings[-1])
        for i in range(steps):
            ra, rb = rings[i], rings[i + 1]
            for k in range(4):
                nk = (k + 1) % 4
                tmp_wf.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bmesh.ops.recalc_face_normals(tmp_wf, faces=tmp_wf.faces)
        vmap = [bm_wfall.verts.new(v.co) for v in tmp_wf.verts]
        for f in tmp_wf.faces:
            bm_wfall.faces.new([vmap[v.index] for v in f.verts])
        tmp_wf.free()

        # 3 Bright frothy white vertical water-foam streaks riding 0.020m proud of waterfall front!
        for sv in (-0.16, 0.0, +0.16):
            f_pts = []
            for i in range(steps + 1):
                t = i / float(steps)
                horiz = span_xy * (0.08 + 0.92 * t) + thick * 0.5 + 0.020
                cz = tz * (1.0 - (t ** 1.70)) + (-0.015) * (t ** 1.70)
                f_pts.append((tx + ux * horiz + vx * sv, ty + uy * horiz + vy * sv, cz))
            bm_add_tube(bm_wfoam, f_pts, 0.028, segs=4, cap_ends=True)

        # Frothy white waterfall lip crest + billowing splash foam halo & mist puffs at pool base!
        imp_x = tx + ux * span_xy
        imp_y = ty + uy * span_xy
        bm_add_boulder(bm_wfoam, (tx + ux * 0.06, ty + uy * 0.06, tz + 0.01), (0.30, 0.20, 0.065), seed=seed + 70)
        bm_add_torus(bm_wfoam, (imp_x, imp_y, 0.014), 0.30, 0.25, 0.048, major_seg=12, minor_seg=5)
        for k in range(5):
            a = k * (2.0 * math.pi / 5.0) + 0.3
            bm_add_boulder(
                bm_wfoam,
                (imp_x + math.cos(a) * 0.20, imp_y + math.sin(a) * 0.18, 0.068),
                (0.13, 0.11, 0.075), seed=seed + 80 + k,
            )

    # All 4 corner waterfalls pour INWARD & diagonally into lush corner pools (strictly outside |bx| > 10.08!)
    # NW Corner: pours SE from high NW corner crag (-11.30, +7.68) into wide NW pool (-10.82, +6.62)
    _build_corner_waterfall((-11.30, +7.68, 1.08), (-10.82, +6.62), 0.68, 0.66, (+0.45, -1.0), WEST_CLAMP, seed=510)
    # NE Corner: pours SW from high NE corner crag (+11.30, +7.68) into wide NE pool (+10.82, +6.62)
    _build_corner_waterfall((+11.30, +7.68, 1.06), (+10.82, +6.62), 0.68, 0.66, (-0.45, -1.0), EAST_CLAMP, seed=520)
    # SW Corner: pours INWARD East-Southeast from outer SW cliff (-11.36, -5.76) into wide SW pool (-10.72, -6.18)!
    _build_corner_waterfall((-11.36, -5.76, 0.72), (-10.72, -6.18), 0.65, 0.62, (+1.0, -0.52), WEST_CLAMP, seed=530)
    # SE Corner: pours INWARD West-Southwest from outer SE cliff (+11.36, -5.76) into wide SE pool (+10.72, -6.18)!
    _build_corner_waterfall((+11.36, -5.76, 0.70), (+10.72, -6.18), 0.65, 0.62, (-1.0, -0.52), EAST_CLAMP, seed=540)
    # Tight dark terracotta rock headwalls framing the outer backs of SW/SE/NW/NE waterfall chutes
    for sx_b, cl_b, sd_b in [(-1.0, WEST_CLAMP, 551), (+1.0, EAST_CLAMP, 552)]:
        bm_add_rock_strata_slab(bm_cliff, (sx_b * 11.62, -5.78, 0.0), 0.62, 1.25, -0.22, 0.84, top_scale=0.80, rot_yaw=0.0, seed=sd_b, clamped_bounds=cl_b)
        bm_add_rock_strata_slab(bm_cliff, (sx_b * 11.48, +7.92, 0.0), 0.85, 1.05, -0.22, 1.24, top_scale=0.78, rot_yaw=0.0, seed=sd_b + 4, clamped_bounds=cl_b)

    # 5. 6 Wide, Graceful Flat-Topped Emerald Savanna Acacia Trees!
    def _build_acacia_tree(cx, cy, z_base, outward_dir, scale=1.0, seed=1):
        """
        Iconic wide flat-topped African savanna acacia tree (matching concept art's
        sweeping umbrella silhouette!) biased slightly outward so wide lush canopies
        NEVER encroach on the playable 20x14 grid!
        """
        rng = random.Random(seed)
        s = scale
        ox, oy = outward_dir
        # Graceful curving savanna trunk leaning gently outward
        trunk_pts = [
            (cx, cy, z_base - 0.08),
            (cx + ox * 0.05 * s, cy + oy * 0.05 * s, z_base + 0.22 * s),
            (cx + ox * 0.14 * s, cy + oy * 0.14 * s, z_base + 0.44 * s),
            (cx + ox * 0.18 * s, cy + oy * 0.18 * s, z_base + 0.62 * s),
        ]
        bm_add_tube(bm_bark, trunk_pts, [0.080 * s, 0.062 * s, 0.048 * s, 0.036 * s], segs=6, cap_ends=True)

        # 5 wide spreading gnarled Y-branches fanning into a broad flat-top umbrella!
        fork_p = Vector(trunk_pts[-1])
        canopy_pads = [(fork_p.x, fork_p.y, fork_p.z + 0.20 * s, 0.44 * s, 0.125 * s)]
        for k in range(5):
            ang = math.radians(k * 72.0 + rng.uniform(-16, 16))
            dx_b, dy_b = math.cos(ang), math.sin(ang)
            # Slightly longer branches pointing outward, slightly tighter pointing inward!
            inward_dot = -(dx_b * ox + dy_b * oy)
            reach = (0.32 if inward_dot > 0.35 else 0.46) * s * rng.uniform(0.90, 1.08)
            dh = rng.uniform(0.15, 0.22) * s
            mid_p = fork_p + Vector((dx_b * reach * 0.55, dy_b * reach * 0.55, dh * 0.58))
            tip_p = fork_p + Vector((dx_b * reach,        dy_b * reach,        dh))
            bm_add_tube(bm_bark, [fork_p, mid_p, tip_p], [0.030 * s, 0.022 * s, 0.014 * s], segs=5, cap_ends=True)
            pad_r = (0.26 if inward_dot > 0.35 else 0.34) * s * rng.uniform(0.92, 1.08)
            canopy_pads.append((tip_p.x, tip_p.y, tip_p.z + 0.035 * s, pad_r, rng.uniform(0.088, 0.115) * s))

        # Sculpt wide layered flat-topped 3-tone emerald savanna umbrella crowns!
        for ci, (fx, fy, fz, rad, ht) in enumerate(canopy_pads):
            bm_add_cyl(bm_leaf_dk, (fx, fy, fz - ht * 0.30), rad * 0.80, rad * 1.02, ht * 0.55, segs=7)
            bm_add_cyl(bm_leaf_md, (fx, fy, fz + ht * 0.18), rad * 1.05, rad * 0.92, ht * 0.58, segs=7)
            if ci == 0 or ci % 2 == 1:
                bm_add_cyl(bm_leaf_lt, (fx, fy, fz + ht * 0.56), rad * 0.86, rad * 0.54, ht * 0.34, segs=7)

    # All 6 Acacia Trees rooted cleanly on high outer cliff terraces (strictly outside |bx|>10.08 or by>7.08!)
    acacia_defs = [
        (-11.08, +5.05, 0.74, (-1.0,  0.0), 1.15, 601),  # 1. NW Canyon Cliff
        (-5.10,  +8.02, 0.64, ( 0.0, +1.0), 1.18, 602),  # 2. North-West Ridge
        (+5.20,  +8.02, 0.64, ( 0.0, +1.0), 1.18, 603),  # 3. North-East Ridge
        (+11.08, +5.05, 0.74, (+1.0,  0.0), 1.15, 604),  # 4. NE Canyon Cliff
        (-11.08, -4.05, 0.64, (-1.0,  0.0), 1.12, 605),  # 5. SW Canyon Cliff
        (+11.08, -4.05, 0.64, (+1.0,  0.0), 1.12, 606),  # 6. SE Canyon Cliff
    ]
    for ax, ay, az, odir, asc, asd in acacia_defs:
        _build_acacia_tree(ax, ay, az, outward_dir=odir, scale=asc, seed=asd)

    # 6. 6 Monumental Gleaming Black-and-Gold Afrofuturist Wakandan Outer Cliff Spires!
    def _build_afrofuturist_spire(cx, cy, z_base, height=1.42, yaw_deg=0.0):
        """
        Bold, unmistakable Afrofuturist Wakandan outer cliff spire matching the
        concept art: wide sculpted pointed-almond obsidian silhouette framed by
        gleaming thick burnished-gold arched outer blade-fins, golden center
        pylon spine, stepped collar base & glowing violet upper energy slit!
        """
        rm = rot_deg(0.0, 0.0, yaw_deg)

        def lp(lx, ly, lz):
            return Vector((cx, cy, z_base)) + rm @ Vector((lx, ly, lz))

        # Stepped obsidian & gleaming gold cliff pedestal collar
        bm_add_cyl(bm_spire_obs,  (cx, cy, z_base + 0.03), 0.34, 0.29, 0.14, segs=8)
        bm_add_cyl(bm_spire_gold, (cx, cy, z_base + 0.115), 0.30, 0.28, 0.036, segs=8)

        # Bold wide almond-blade Afrofuturist obsidian body loft
        spire_rings = [
            (0.08, 0.245, 0.155),
            (0.24, 0.275, 0.172),
            (0.46, 0.240, 0.148),
            (0.68, 0.175, 0.110),
            (0.86, 0.095, 0.062),
            (1.00, 0.022, 0.018),
        ]
        tmp_s = bmesh.new()
        vrings = []
        s_segs = 8
        for t_h, rx, ry in spire_rings:
            lz = t_h * height
            ring = []
            for k in range(s_segs):
                a = 2.0 * math.pi * k / s_segs
                ring.append(tmp_s.verts.new(lp(math.cos(a) * rx, math.sin(a) * ry, lz)))
            vrings.append(ring)
        tmp_s.faces.new(list(reversed(vrings[0])))
        tmp_s.faces.new(vrings[-1])
        for ri in range(len(vrings) - 1):
            ra, rb = vrings[ri], vrings[ri + 1]
            for k in range(s_segs):
                nk = (k + 1) % s_segs
                tmp_s.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bmesh.ops.recalc_face_normals(tmp_s, faces=tmp_s.faces)
        vmap = [bm_spire_obs.verts.new(v.co) for v in tmp_s.verts]
        for f in tmp_s.faces:
            bm_spire_obs.faces.new([vmap[v.index] for v in f.verts])
        tmp_s.free()

        # Thick gleaming burnished-gold outer arched blade-fins (iconic silhouette!)
        for sx in (-1.0, 1.0):
            fin_pts = [lp(sx * (rx + 0.026), 0.0, t_h * height) for t_h, rx, _ in spire_rings]
            bm_add_tube(bm_spire_gold, fin_pts, [0.036, 0.040, 0.034, 0.026, 0.018, 0.012], segs=4, cap_ends=True)
        # Gleaming gold twin central pylon spines + glowing violet upper accent on front & back!
        for sy in (-1.0, 1.0):
            rib_pts = [lp(0.0, sy * (ry + 0.022), t_h * height) for t_h, _, ry in spire_rings]
            bm_add_tube(bm_spire_gold, rib_pts, [0.030, 0.032, 0.028, 0.022, 0.016, 0.010], segs=4, cap_ends=True)
            for sx in (-0.075, +0.075):
                sub_pts = [lp(sx, sy * (ry + 0.014), t_h * height) for t_h, _, ry in spire_rings[1:5]]
                bm_add_tube(bm_spire_gold, sub_pts, [0.016, 0.015, 0.013, 0.010], segs=4, cap_ends=True)
            glow_pts = [
                lp(0.0, sy * (spire_rings[2][2] + 0.044), spire_rings[2][0] * height),
                lp(0.0, sy * (spire_rings[3][2] + 0.040), spire_rings[3][0] * height),
                lp(0.0, sy * (spire_rings[4][2] + 0.036), spire_rings[4][0] * height),
            ]
            bm_add_tube(bm_spire_glow, glow_pts, 0.012, segs=4, cap_ends=True)

    spire_defs = [
        (-8.15,  +8.02, 0.90, 1.44,  18.0),  # 1. North-NW Peak
        (+8.15,  +8.02, 0.90, 1.44, -18.0),  # 2. North-NE Peak
        (-11.12, +2.20, 0.90, 1.40,  90.0),  # 3. West-North Cliff Bastion
        (-11.12, -2.30, 0.84, 1.32,  90.0),  # 4. West-South Cliff Bastion
        (+11.12, +2.20, 0.90, 1.40, -90.0),  # 5. East-North Cliff Bastion
        (+11.12, -2.30, 0.84, 1.32, -90.0),  # 6. East-South Cliff Bastion
    ]
    for sx, sy, sz, sh, syaw in spire_defs:
        _build_afrofuturist_spire(sx, sy, sz, height=sh, yaw_deg=syaw)

    # 7. Lush Emerald Cliffside Shrubs & Savanna Grass Clusters Flanking Waterfalls & Cliffs!
    # (Strictly outside playable bounds; South front tufts stay <= 0.13m!)
    bush_spots = [
        (-10.50, +7.30, 0.22, 0.22, WEST_CLAMP, 1201),
        (-10.45, +5.80, 0.28, 0.24, WEST_CLAMP, 1202),
        (+10.50, +7.30, 0.22, 0.22, EAST_CLAMP, 1203),
        (+10.45, +5.80, 0.28, 0.24, EAST_CLAMP, 1204),
        (-10.48, -5.20, 0.24, 0.22, WEST_CLAMP, 1205),
        (+10.48, -5.20, 0.24, 0.22, EAST_CLAMP, 1206),
        (-6.75,  +7.45, 0.72, 0.22, NORTH_CLAMP, 1207),
        (+6.75,  +7.45, 0.72, 0.22, NORTH_CLAMP, 1208),
        (-3.90,  +7.40, 0.42, 0.20, NORTH_CLAMP, 1209),
        (+3.90,  +7.40, 0.42, 0.20, NORTH_CLAMP, 1210),
        (-10.55, +0.45, 0.98, 0.20, WEST_CLAMP, 1211),
        (+10.55, +0.45, 0.98, 0.20, EAST_CLAMP, 1212),
    ]
    for bx_s, by_s, bz_s, brad, cl_b, sd in bush_spots:
        bm_add_boulder(bm_leaf_dk, (bx_s, by_s, bz_s + brad * 0.30), (brad, brad * 0.88, brad * 0.62), seed=sd, clamped_bounds=cl_b)
        bm_add_boulder(bm_leaf_md, (bx_s + 0.06, by_s - 0.04, bz_s + brad * 0.46), (brad * 0.78, brad * 0.72, brad * 0.54), seed=sd + 7, clamped_bounds=cl_b)

    rim_grass_pts = [
        (-9.8, +7.26, 0.92), (-4.2, +7.28, 0.42), (+4.2, +7.28, 0.42), (+9.8, +7.26, 0.92),
        (-10.35, +3.40, 0.82), (-10.35, -0.80, 0.82), (+10.35, +3.40, 0.82), (+10.35, -0.80, 0.82),
        (-9.5, -7.28, 0.05), (-5.2, -7.28, 0.05), (+5.2, -7.28, 0.05), (+9.5, -7.28, 0.05),
    ]
    for idx, (gx_p, gy_p, gz_p) in enumerate(rim_grass_pts):
        sc = 0.62 if gy_p < -7.0 else 1.15
        bm_add_grass_tuft(bm_leaf_md, (gx_p, gy_p, gz_p), scale=sc, seed=1300 + idx)

    return [o for o in [
        finish_bm("Rim_BasaltTray", bm_tray, mats["tray_basalt"]),
        finish_bm("Rim_TerracottaCliffs", bm_cliff, mats["wall_pbr"], box_uv_scale=1.85),
        finish_bm("Rim_TerracottaCaps", bm_terra_lt, mats["terracotta_lt"]),
        finish_bm("Rim_WetPoolRocks", bm_terra_dk, mats["terracotta_dk"]),
        finish_bm("Rim_VibraniumVeins", bm_vein, mats["vib_vein"]),
        finish_bm("Rim_WaterBeds", bm_wbed, mats["water_bed"]),
        finish_bm("Rim_WaterPools", bm_wpool, mats["water_pool"], smooth=True),
        finish_bm("Rim_Waterfalls", bm_wfall, mats["water_fall"], smooth=True),
        finish_bm("Rim_WaterFoam", bm_wfoam, mats["water_foam"], smooth=True),
        finish_bm("Rim_AcaciaTrunks", bm_bark, mats["acacia_bark"], smooth=True),
        finish_bm("Rim_AcaciaLeavesDk", bm_leaf_dk, mats["leaf_dark"]),
        finish_bm("Rim_AcaciaLeavesMd", bm_leaf_md, mats["leaf_mid"]),
        finish_bm("Rim_AcaciaLeavesLt", bm_leaf_lt, mats["leaf_bright"]),
        finish_bm("Rim_SpiresObsidian", bm_spire_obs, mats["obsidian"], smooth=True),
        finish_bm("Rim_SpiresGold", bm_spire_gold, mats["royal_gold"]),
        finish_bm("Rim_SpiresGlow", bm_spire_glow, mats["vib_glow"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# Comprehensive Automated Mathematical QA Contract Verification
# ---------------------------------------------------------------------------

def verify_tactical_grid(objs):
    bpy.context.view_layer.update()
    z0 = elev_z(0)
    z1 = elev_z(1)

    rim_intrusion = 0.0
    south_max_z = -99.0
    talon_max_off = 0.0
    obelisk_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0
    hind_max_off = 0.0
    elev_trim_min_r = 99.0

    talon_centers = [tile_xy(gx, gy, W, H) for gx, gy in TALON_TILES]
    obelisk_centers = [tile_xy(gx, gy, W, H) for gx, gy in OBELISK_TILES]
    hind_centers = [tile_xy(gx, gy, W, H) for gx, gy in HINDERING_TILES]
    elev_centers = [tile_xy(gx, gy, W, H) for gx, gy in ELEV_TILES]

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith("Rim_"):
                if wp.z > SLAB_BOT_Z + 0.195 and abs(wp.x) < W * 0.5 + 0.03 and abs(wp.y) < H * 0.5 + 0.03:
                    intr = min(W * 0.5 + 0.03 - abs(wp.x), H * 0.5 + 0.03 - abs(wp.y))
                    rim_intrusion = max(rim_intrusion, intr)
                if wp.y < -(H * 0.5 + 0.04):
                    south_max_z = max(south_max_z, wp.z)
            elif o.name.startswith("Talon_"):
                best_off = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in talon_centers)
                talon_max_off = max(talon_max_off, best_off)
            elif o.name.startswith("Obelisks_"):
                best_off = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in obelisk_centers)
                obelisk_max_off = max(obelisk_max_off, best_off)
            elif o.name.startswith("Cover_"):
                hind_max_z = max(hind_max_z, wp.z)
                best_off = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in hind_centers)
                hind_max_off = max(hind_max_off, best_off)
                if wp.z > z0 + 0.012:
                    best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in hind_centers)
                    hind_min_r = min(hind_min_r, best_r)
            elif o.name.startswith("Mesa_") and "Stair" not in o.name and wp.z > z1 + 0.005:
                best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in elev_centers)
                elev_trim_min_r = min(elev_trim_min_r, best_r)

    print(f"[QA CHECK] Outer Rim playable intrusion   = {rim_intrusion:.4f} (contract == 0.0000)")
    print(f"[QA CHECK] South Front Edge max Z         = {south_max_z:.4f} (contract <= 0.1400)")
    print(f"[QA CHECK] Royal Talon max half-extent    = {talon_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Obelisks max half-extent       = {obelisk_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Hindering height               = {hind_max_z - z0:.4f} (<= 0.3400), min r = {hind_min_r:.4f} (>= 0.2800), max off = {hind_max_off:.4f} (<= 0.4900)")
    print(f"[QA CHECK] Elevated Mesa trim min r       = {elev_trim_min_r:.4f} (contract >= 0.4300)")

    assert rim_intrusion == 0.0, f"Rim intrudes into playable grid by {rim_intrusion:.4f}m!"
    assert south_max_z <= 0.140, f"South rim too tall! max Z = {south_max_z:.4f}m"
    assert talon_max_off <= 0.480, f"Talon Fighter spills outside blocking tile! {talon_max_off:.4f}m"
    assert obelisk_max_off <= 0.480, f"Obelisk spills outside blocking tile! {obelisk_max_off:.4f}m"
    assert (hind_max_z - z0) <= 0.340, f"Hindering cover too tall! {hind_max_z - z0:.4f}m"
    assert hind_min_r >= 0.280, f"Hindering cover clips tile center! r = {hind_min_r:.4f}m"
    assert hind_max_off <= 0.490, f"Hindering cover spills outside tile! {hind_max_off:.4f}m"
    assert elev_trim_min_r >= 0.430, f"Elevated Mesa trim clips tile center! r = {elev_trim_min_r:.4f}m"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Sheet
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    mats = build_materials()

    sections = {
        "board":   build_board_surface(mats),
        "elev":    build_elevated_mesa_and_ridges(mats),
        "talons":  build_royal_talon_fighters(mats),
        "obelisk": build_vibranium_obelisks(mats),
        "cover":   build_hindering_cover(mats),
        "rim":     build_outer_canyon_rim_and_landmarks(mats),
    }

    objs = []
    for sname, slist in sections.items():
        clean = [o for o in slist if o is not None]
        nv = sum(len(o.data.vertices) for o in clean if o.type == 'MESH')
        nt = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in clean if o.type == 'MESH')
        print(f"  [BUDGET] {sname:10s}: {nv:6d} verts, {nt:6d} tris ({len(clean):2d} meshes)")
        objs.extend(clean)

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
    audit_png = r"D:\heroclix\qa-artifacts\diorama_audit\wakanda_audit.png"
    glb_path = os.path.join(models_dir, "diorama_wakanda.glb")

    export_diorama_dual(
        "diorama_wakanda",
        objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=(
            "Floor_",
            "Mesa_",
            "Ridge",
            "Talon_",
            "Obelisks_",
            "Cover_",
            "Rim_",
        ),
        mobile_max_verts=28000,
    )

    mob_json = os.path.join(mobile_dir, "diorama_wakanda.json")
    with open(mob_json, "r", encoding="utf-8") as mf:
        md = json.load(mf)
    print(f"[WAKANDA MOBILE] vCount={md['vCount']} (<=28000), tCount={md['tCount']}")
    assert md["vCount"] <= 28000, f"Mobile vertex count {md['vCount']} exceeds 28,000 budget!"

    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPTIMIZE] diorama_wakanda.glb | prims: {p0} -> {p1} | "
        f"size: {b0/1024:.1f}KB -> {b1/1024:.1f}KB ({b0/max(1,b1):.1f}x smaller!)"
    )

    sample_markers = [
        (9, 13, 0, "#3b82f6"),  # Hero South Royal Avenue spawn
        (9, 6,  1, "#a855f7"),  # Central Warrior's Mesa Plateau
        (1, 6,  1, "#f59e0b"),  # West Flank Cliff Ridge
        (18, 7, 1, "#10b981"),  # East Flank Cliff Ridge
        (4, 5,  0, "#ec4899"),  # Hindering Vibranium Crystal Cover check
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    main()
