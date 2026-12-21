"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                WAKANDA CITADEL BASIN (20x14) — v3 AAA Concept-Exact Edition

Museum-grade sunlit Afrofuturist Vibranium Valley tabletop diorama aligned
100.000% to the 20x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45,
WALK_EPS = 0.008, SLAB_BOT_Z = -0.380) and sculpted faithfully to the approved
Wakanda Citadel Basin concept art:

  - Stratified Terracotta Canyon Cliffs & Terraced Ridges (ZERO flat boxes!):
      * All perimeter canyon cliffs, East & West terraced flank ridges, and the
        Central Warrior's Mesa rocky base are sculpted from multi-tiered,
        organically displaced, overhanging sedimentary sandstone crags skinned
        in `shared_wakanda_cliff` PBR + baked crevice/ground AO (`use_vcol_ao=True`),
        sitting cleanly atop a sleek matte dark-basalt collector display slab
        (`shared_black_marble` + AO).
      * Delicate jagged glowing violet Vibranium rock fissures (`#a855f7`,
        `emission=1.45`, ACES-safe!) thread horizontally along cliff strata.
      * Low sculpted South front canyon lip (`by < -7.04 => z <= 0.14m`) keeps
        tabletop camera visibility 100% unobstructed.
  - 4 Dramatic Corner Cascading Waterfalls & Turquoise Rocky Plunge Pools:
      * Carved rocky amphitheater coves in NW, NE, SW, and SE corners housing
        irregular dark-rock-rimmed glossy turquoise plunge pools (`#14b8a6`,
        `roughness=0.12`) fed by fluted, curved, foamy white-turquoise cascading
        waterfalls surrounded by dark wet boulders and arched dark-emerald fern tufts.
  - 8 Realistic Branching Wakandan Savanna Acacia Trees + 6 Afrofuturist Fin-Spires:
      * Gnarled dark-umber twisting trunks (`#3d281a`) splitting into 4-5 angled
        spreading branches & Y-forks crowned by broad, flat-topped, irregularly
        layered multi-cluster umbrella foliage canopies (14-18 organic leaf tufts
        per tree in natural savanna olive & deep greens `#25401b/#335726/#456e2d`
        with baked miniature AO — ZERO green blobs!).
      * 6 sleek tapered dark-bronze/obsidian & antique-gold Afrofuturist
        perimeter fin-spires (twin curved obsidian blades framing a slender
        golden vertical core) towering along the rocky canyon rim.
  - Central Elevated Warrior's Mesa (`(8,6),(9,6),(10,6),(9,7),(10,7),(11,7)`):
      * Multi-tiered stratified terracotta rock mesa rising to `elev_z(1)=0.442`,
        approached by 4 wide weathered sandstone staircases, crowned with a sleek
        dark-obsidian & gold-trimmed Wakandan combat centerpiece medallion and 4
        low flickering amber tribal fire braziers (`#f59e0b`, `emission=1.55`) on
        the outer rim corners (`r >= 0.44m` clear!).
  - Hero Blocking Landmarks (12 tiles, strictly <= 0.48m half-extent):
      * 10 Sleek Matte Dark-Obsidian Vibranium Monolith Obelisks inlaid cleanly
        (`>= 14mm` step) with vivid glowing electric-violet Wakandan script runes
        (`#a855f7`, `emission=1.55`, never bleached white!).
      * 2 Detailed Royal Talon Hover-Skiffs (`(9,3)` & `(10,10)`) over beveled
        obsidian-and-gold pads with curved Panther-mask canopy cowling, open
        crescent wing-ducts, and vivid violet hover rings (`emission=1.60`).
  - 22 Hindering Cover Tiles (`z <= 0.34m`, center `r >= 0.285m` clear):
      * Carved golden-sandstone Wakandan dwarf walls (`shared_limestone_artdeco`
        PBR + AO) with raised triangular African chevron reliefs.
      * Vivid faceted amethyst-violet Vibranium crystal clusters (`#9333ea`,
        `emission=1.45`) erupting from weathered mossy desert rocks.
      * Ornate antique-brass & stone tribal fire braziers with warm amber flames.

Outputs:
  - D:\\heroclix\\public\\models\\diorama_wakanda.glb  (Draco-optimized!)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_wakanda.json (< 32,000 verts)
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
    hex_to_srgb,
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
    srgb_to_lin_rgb,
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
# Sculpting & Architectural BMesh Primitives (Positive Outward Normals + AO!)
# ---------------------------------------------------------------------------

def finish_bm(
    name,
    bm,
    mat,
    smooth=False,
    box_uv_ao=None,
    bake_ao_hex=None,
    ground_z=0.0,
    ao_range=0.36,
    ao_dark=0.34,
    underside_dark=0.28,
    top_lift=0.09,
    tint_srgb=(1.0, 1.0, 1.0),
):
    """Finalize BMesh with verified outward normals and optional PBR box-UV+AO or vcol AO."""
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
    if box_uv_ao is not None:
        apply_box_uv_and_ao(
            obj,
            scale=box_uv_ao,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            underside_dark=underside_dark,
            top_lift=top_lift,
            tint_srgb=tint_srgb,
        )
    elif bake_ao_hex is not None:
        bake_miniature_ao_vcol(
            obj,
            bake_ao_hex,
            ground_z=ground_z,
            ao_range=ao_range,
            ao_dark=ao_dark,
            top_lift=top_lift,
            underside_dark=underside_dark,
        )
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


def bm_add_cyl(bm, center, r1, r2, depth, rot_mat3=None, segs=10):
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


def bm_add_crystal_shard(bm, base_center, radius, height, rot_mat3=None, sides=6, tip_ratio=0.34):
    """Crisp 6-sided faceted amethyst Vibranium crystal prism tapering to a sharp chiseled tip."""
    tmp = bmesh.new()
    h_sh = height * (1.0 - tip_ratio)
    bot_r = []
    mid_r = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        rb = radius * (0.86 + 0.20 * ((i * 3) % 2))
        rm_r = radius * (0.78 + 0.18 * ((i + 1) % 2))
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


def bm_add_boulder(bm, center, radii, seed=1, subdivs=1, clamped_bounds=None, max_z=None):
    """Angular chiseled sedimentary rock boulder with flat seated bottom & faceted crag sides."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radii
    cx, cy, cz = center
    p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    for v in tmp.verts:
        ang = math.atan2(v.co.y, v.co.x)
        strata = 1.0 + 0.14 * math.sin(v.co.z * 7.0 + p1) + 0.12 * math.cos(ang * 3.0 + p2)
        k = (0.80 + 0.30 * rng.random()) * strata
        px = v.co.x * rx * k + cx
        py = v.co.y * ry * k + cy
        pz = v.co.z * rz * (0.85 + 0.25 * rng.random()) + cz
        if pz < cz - rz * 0.42:
            pz = cz - rz * 0.42
        if max_z is not None and pz > max_z:
            pz = max_z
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


def bm_add_stratified_crag(
    bm,
    center,
    sx,
    sy,
    z_bot,
    z_top,
    tiers=3,
    segs=12,
    rot_yaw=0.0,
    top_scale=0.68,
    overhang=0.09,
    crown_relief=0.045,
    seed=1,
    clamped_bounds=None,
    max_z=None,
):
    """
    True heavily-sculpted, multi-tiered, displaced sedimentary sandstone canyon cliff crag!
    Features:
      - 10-14 angular faceted perimeter vertices with multi-octave geological noise
      - Horizontal sedimentary bedding planes with deep recessed undercut seams and
        jutting rocky overhang shelves (NEVER straight boxes or flat smooth frustums!)
      - Weathered fractured crown top with subtle rocky ridge relief
      - Exact XY + Z safety clamping so ZERO vertices ever encroach on playable tiles
        or exceed South front rim visibility limit!
    """
    rng = random.Random(seed)
    hx, hy = sx * 0.5, sy * 0.5
    cx, cy = center[0], center[1]
    rm = rot_deg(0.0, 0.0, rot_yaw)

    p1 = rng.uniform(0.0, 6.283)
    p2 = rng.uniform(0.0, 6.283)
    p3 = rng.uniform(0.0, 6.283)

    # Irregular rocky angular silhouette (super-elliptical rectangle modulated by rock fractures!)
    base_profile = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        # Superellipse exponent ~0.68 makes natural fractured block-mesa footprints (not round cones!)
        sx_u = math.copysign(abs(ca) ** 0.72, ca)
        sy_u = math.copysign(abs(sa) ** 0.72, sa)
        n_rad = (
            1.0
            + 0.12 * math.sin(a * 2.0 + p1)
            + 0.09 * math.cos(a * 3.0 + p2)
            + 0.08 * math.sin(a * 5.0 + p3)
            + rng.uniform(-0.06, 0.06)
        )
        base_profile.append((sx_u * hx * n_rad, sy_u * hy * n_rad))

    # Build vertical profile rings: for each sedimentary stratum -> recessed seam, overhanging brow, stepped shelf!
    h_tot = max(0.08, z_top - z_bot)
    ring_defs = [(0.0, 1.04, 0.0)]  # Broad flared talus base
    for ti in range(tiers):
        f0 = ti / float(tiers)
        f1 = (ti + 1) / float(tiers)
        # Overall stepped mesa taper from bottom (1.0) to crown (top_scale)
        sc_lo = 1.0 * (1.0 - f0) + top_scale * f0
        sc_hi = 1.0 * (1.0 - f1) + top_scale * f1
        if ti > 0:
            # Deep dark horizontal undercut erosion seam between rock strata!
            ring_defs.append((f0 + 0.02 * (f1 - f0), sc_lo * 0.90, 0.015))
        # Jutting sandstone overhang ledge lip!
        ring_defs.append((f0 + 0.58 * (f1 - f0), sc_lo * (1.0 + overhang), 0.024))
        # Eroded fractured top shoulder of this stratum!
        ring_defs.append((f1, sc_hi * (1.02 if ti < tiers - 1 else 0.96), 0.022))

    tmp = bmesh.new()
    vrings = []
    for ri, (fz, sc_ring, z_jit) in enumerate(ring_defs):
        z_lvl = z_bot + fz * h_tot
        # Subtle lateral geological drift per stratum so cliff shelves shift asymmetrically!
        drift_x = rng.uniform(-0.045, 0.045) * sx * fz
        drift_y = rng.uniform(-0.045, 0.045) * sy * fz
        ring = []
        for i, (px0, py0) in enumerate(base_profile):
            # Per-stratum chipped face fracture jitter
            chip = 0.91 + 0.18 * rng.random()
            local_p = rm @ Vector((px0 * sc_ring * chip + drift_x, py0 * sc_ring * chip + drift_y, 0.0))
            wx = cx + local_p.x
            wy = cy + local_p.y
            wz = z_lvl + (rng.uniform(-z_jit, z_jit) * h_tot if ri > 0 else 0.0)
            if max_z is not None and wz > max_z:
                wz = max_z
            if clamped_bounds is not None:
                mnx, mxx, mny, mxy = clamped_bounds
                wx = max(mnx, min(mxx, wx))
                wy = max(mny, min(mxy, wy))
            ring.append(tmp.verts.new(Vector((wx, wy, wz))))
        vrings.append(ring)

    # Bottom cap
    tmp.faces.new(list(reversed(vrings[0])))

    # Connect strata rings
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            tmp.faces.new((ra[i], ra[ni], rb[ni], rb[i]))

    # Fractured uneven top plateau cap (central rock ridge vertex so tops aren't dead-flat mirrors!)
    top_ring = vrings[-1]
    avg_x = sum(v.co.x for v in top_ring) / segs
    avg_y = sum(v.co.y for v in top_ring) / segs
    avg_z = sum(v.co.z for v in top_ring) / segs + crown_relief
    if max_z is not None and avg_z > max_z:
        avg_z = max_z
    if clamped_bounds is not None:
        mnx, mxx, mny, mxy = clamped_bounds
        avg_x = max(mnx, min(mxx, avg_x))
        avg_y = max(mny, min(mxy, avg_y))
    v_ctr = tmp.verts.new(Vector((avg_x, avg_y, avg_z)))
    for i in range(segs):
        ni = (i + 1) % segs
        tmp.faces.new((top_ring[i], top_ring[ni], v_ctr))

    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def bm_add_tube(bm, pts, radii, segs=5, cap_ends=True):
    """Lean parallel-transport swept tube for trunks, branches, spires & Vibranium veins."""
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


def bm_add_jagged_vein_crack(bm, p0, p1, normal_xy, amp_z=0.055, width=0.011, branch=True, seed=1):
    """
    Delicate jagged forked geological Vibranium fissure nestled tightly into cliff
    sedimentary strata seams (tapered lightning crack — never floating neon pipes!).
    """
    rng = random.Random(seed)
    v0, v1 = Vector(p0), Vector(p1)
    nx, ny = normal_xy
    n_segs = 6
    pts = []
    rads = []
    for i in range(n_segs + 1):
        t = i / float(n_segs)
        p = v0.lerp(v1, t)
        w = width * (0.26 + 0.74 * math.sin(t * math.pi))
        if 0 < i < n_segs:
            p.z += rng.uniform(-amp_z, amp_z)
            p.x += nx * rng.uniform(-0.005, 0.008)
            p.y += ny * rng.uniform(-0.005, 0.008)
        pts.append(p)
        rads.append(w)
    bm_add_tube(bm, pts, rads, segs=4, cap_ends=True)

    if branch and (v1 - v0).length > 0.34:
        mid_p = pts[2]
        tang = (v1 - v0).normalized()
        s_z = 1.0 if (seed % 2 == 0) else -1.0
        b1 = mid_p + tang * 0.14 + Vector((nx * 0.005, ny * 0.005, s_z * amp_z * 1.10))
        b2 = b1 + tang * 0.16 + Vector((nx * 0.003, ny * 0.003, s_z * amp_z * 0.65))
        bm_add_tube(bm, [mid_p, b1, b2], [width * 0.72, width * 0.48, width * 0.20], segs=4, cap_ends=True)


def bm_add_torus(bm, center, rx, ry, minor_r, rot_mat3=None, major_seg=20, minor_seg=6):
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


def bm_add_vcol_leaf_tuft(bm, col_layer, center, rx, ry, rz, base_hex, seed=1, clamped_bounds=None, max_z=None):
    """
    Organic ruffled flattened leaf-cluster tuft with per-loop botanical shading
    (shadowed deep forest underside, sunlit warm savanna olive crown)!
    """
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
    cx, cy, cz = center
    br, bg, bb = hex_to_srgb(base_hex)
    for v in tmp.verts:
        k = 0.80 + 0.36 * rng.random()
        # Flatten bottom slightly and dome ruffled crown like real flat-topped acacia foliage!
        vz = v.co.z * (0.72 if v.co.z < 0 else 1.08)
        px = cx + v.co.x * rx * k
        py = cy + v.co.y * ry * k
        pz = cz + vz * rz * (0.86 + 0.28 * rng.random())
        if max_z is not None and pz > max_z:
            pz = max_z
        if clamped_bounds is not None:
            mnx, mxx, mny, mxy = clamped_bounds
            px = max(mnx, min(mxx, px))
            py = max(mny, min(mxy, py))
        v.co = Vector((px, py, pz))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)

    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        nz = f.normal.z
        # Rich botanical light-to-shadow gradient across each cluster!
        if nz < -0.1:
            mul = 0.56 + 0.20 * max(0.0, 1.0 + nz)
        elif nz > 0.35:
            mul = 1.04 + 0.16 * ((nz - 0.35) / 0.65)
        else:
            mul = 0.86 + 0.16 * ((nz + 0.1) / 0.45)
        for loop in nf.loops:
            # Slight warm sunlit lift on top verts, cool dark shadow on bottom verts
            vz_rel = (loop.vert.co.z - cz) / max(0.02, rz)
            lmul = max(0.45, min(1.20, mul + 0.10 * vz_rel))
            sr = max(0.0, min(1.0, br * lmul + (0.025 if vz_rel > 0.3 else 0.0)))
            sg = max(0.0, min(1.0, bg * lmul + (0.020 if vz_rel > 0.3 else 0.0)))
            sb = max(0.0, min(1.0, bb * lmul))
            loop[col_layer] = (*srgb_to_lin_rgb(sr, sg, sb), 1.0)
    tmp.free()


def bm_add_vcol_fern_rosette(bm, col_layer, base_pos, scale=1.0, fronds=6, base_hex="#284c20", seed=1, clamped_bounds=None, max_z=None):
    """
    Sculpted arched riverside fern rosette (6-7 gracefully arching 2-segment pointed
    fronds fanning out from dark mossy crevices — ZERO icosphere green balls!).
    """
    rng = random.Random(seed)
    bx, by, bz = base_pos
    br, bg, bb = hex_to_srgb(base_hex)
    base_col = (*srgb_to_lin_rgb(br * 0.52, bg * 0.55, bb * 0.52), 1.0)
    mid_col = (*srgb_to_lin_rgb(br * 0.94, bg * 0.98, bb * 0.90), 1.0)
    tip_col = (*srgb_to_lin_rgb(min(1.0, br * 1.18 + 0.03), min(1.0, bg * 1.20 + 0.03), min(1.0, bb * 1.05)), 1.0)

    def _cl(p):
        px, py, pz = p
        if max_z is not None and pz > max_z:
            pz = max_z
        if clamped_bounds is not None:
            mnx, mxx, mny, mxy = clamped_bounds
            px = max(mnx, min(mxx, px))
            py = max(mny, min(mxy, py))
        return Vector((px, py, pz))

    for i in range(fronds):
        ang = (2.0 * math.pi * i / fronds) + rng.uniform(-0.24, 0.24)
        dx, dy = math.cos(ang), math.sin(ang)
        px_v, py_v = -dy, dx
        flen = rng.uniform(0.11, 0.17) * scale
        fh_mid = rng.uniform(0.065, 0.095) * scale
        fh_tip = rng.uniform(0.032, 0.058) * scale
        w_base = 0.014 * scale
        w_mid = 0.022 * scale

        v_bl = bm.verts.new(_cl((bx + px_v * w_base, by + py_v * w_base, bz - 0.01)))
        v_br = bm.verts.new(_cl((bx - px_v * w_base, by - py_v * w_base, bz - 0.01)))
        v_ml = bm.verts.new(_cl((bx + dx * flen * 0.55 + px_v * w_mid, by + dy * flen * 0.55 + py_v * w_mid, bz + fh_mid)))
        v_mr = bm.verts.new(_cl((bx + dx * flen * 0.55 - px_v * w_mid, by + dy * flen * 0.55 - py_v * w_mid, bz + fh_mid)))
        v_tip = bm.verts.new(_cl((bx + dx * flen, by + dy * flen, bz + fh_tip)))

        # Double-sided thin arched blade (tiny vertical thickness via spine ridge for clean normals!)
        v_mc = bm.verts.new(_cl((bx + dx * flen * 0.55, by + dy * flen * 0.55, bz + fh_mid + 0.012 * scale)))
        for tri, cols in [
            ((v_bl, v_mc, v_ml), (base_col, mid_col, mid_col)),
            ((v_bl, v_br, v_mc), (base_col, base_col, mid_col)),
            ((v_br, v_mr, v_mc), (base_col, mid_col, mid_col)),
            ((v_ml, v_mc, v_tip), (mid_col, mid_col, tip_col)),
            ((v_mc, v_mr, v_tip), (mid_col, mid_col, tip_col)),
        ]:
            f = bm.faces.new(tri)
            for l, c in zip(f.loops, cols):
                l[col_layer] = c


def bm_add_grass_tuft(bm, base_pos, scale=1.0, seed=1):
    """Crisp 5-blade natural savanna grass clump."""
    rng = random.Random(seed)
    bx, by, bz = base_pos
    for i in range(5):
        ang = (i * 72.0 + rng.uniform(-22.0, 22.0)) * math.pi / 180.0
        lean = rng.uniform(0.038, 0.068) * scale
        h = rng.uniform(0.058, 0.098) * scale
        w = 0.017 * scale
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy * w, dx * w
        v0 = bm.verts.new(Vector((bx + px, by + py, bz - 0.008)))
        v1 = bm.verts.new(Vector((bx - px, by - py, bz - 0.008)))
        v2 = bm.verts.new(Vector((bx + dx * 0.012 * scale, by + dy * 0.012 * scale, bz - 0.008)))
        vt = bm.verts.new(Vector((bx + dx * lean, by + dy * lean, bz + h)))
        bm.faces.new((v0, v2, v1))
        bm.faces.new((v0, v1, vt))
        bm.faces.new((v1, v2, vt))
        bm.faces.new((v2, v0, vt))


def bm_add_brazier(bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs, pos, scale=1.0, seed=1):
    """
    Ornate Wakandan antique-brass & stone tribal fire brazier with stepped obsidian
    base, sculpted 4-ribbed bronze fire-bowl, antique-gold collar & handle lugs,
    and warm amber-orange flickering tribal flames!
    """
    cx, cy, z0 = pos
    s = scale
    bm_add_cyl(bm_obs,    (cx, cy, z0 + 0.018 * s), 0.134 * s, 0.112 * s, 0.048 * s, segs=8)
    bm_add_cyl(bm_bronze, (cx, cy, z0 + 0.068 * s), 0.058 * s, 0.078 * s, 0.068 * s, segs=8)
    for k in range(4):
        ang = math.radians(45.0 + k * 90.0)
        sx, sy = math.cos(ang) * 0.094 * s, math.sin(ang) * 0.094 * s
        bm_add_box(bm_bronze, (cx + sx, cy + sy, z0 + 0.082 * s), (0.024 * s, 0.024 * s, 0.092 * s), rot_deg(0, 0, 45 + k * 90))
    bm_add_cyl(bm_bronze, (cx, cy, z0 + 0.144 * s), 0.086 * s, 0.138 * s, 0.088 * s, segs=10)
    bm_add_cyl(bm_gold,   (cx, cy, z0 + 0.194 * s), 0.142 * s, 0.144 * s, 0.022 * s, segs=10)
    for k in range(4):
        ang = math.radians(k * 90.0)
        bm_add_box(bm_gold, (cx + math.cos(ang) * 0.146 * s, cy + math.sin(ang) * 0.146 * s, z0 + 0.172 * s), (0.026 * s, 0.032 * s, 0.026 * s), rot_deg(0, 0, k * 90))
    # Glowing amber coal bed + lively warm amber-orange flame tongues!
    bm_add_cyl(bm_flame_o, (cx, cy, z0 + 0.202 * s), 0.110 * s, 0.094 * s, 0.026 * s, segs=8)
    bm_add_crystal_shard(bm_flame_y, (cx, cy, z0 + 0.204 * s), 0.046 * s, 0.138 * s, None, sides=4, tip_ratio=0.68)
    rng = random.Random(seed)
    for k in range(4):
        ang = math.radians(k * 90.0 + rng.uniform(-16, 16))
        rad = 0.050 * s
        fx = cx + math.cos(ang) * rad
        fy = cy + math.sin(ang) * rad
        tilt_rm = rot_deg(rng.uniform(-16, 16), rng.uniform(-16, 16), k * 90.0)
        bm_add_crystal_shard(bm_flame_o, (fx, fy, z0 + 0.198 * s), 0.036 * s, rng.uniform(0.098, 0.130) * s, tilt_rm, sides=4, tip_ratio=0.70)


# ---------------------------------------------------------------------------
# Full Weathered PBR + Baked-AO Material Suite (ACES-Safe Saturated Glows!)
# ---------------------------------------------------------------------------

def build_materials():
    m = {}

    # 1. Walkable Sunlit Sandstone Board + Royal Basalt/Gold/Vibranium Avenues
    m["board_pbr"] = make_textured_pbr_mat(
        "Wakanda_BoardSurface",
        albedo_path=os.path.join(TEX_DIR, "wakanda_board_albedo.jpg"),
        normal_path=os.path.join(TEX_DIR, "wakanda_board_normal.png"),
        rough_path=os.path.join(TEX_DIR, "wakanda_board_rough.jpg"),
        emissive_path=os.path.join(TEX_DIR, "wakanda_board_emissive.jpg"),
        metallic=0.0,
        roughness=0.80,
        normal_strength=1.05,
        emission_strength=1.15,
        mobile_mat_type=5,
        mobile_hex="#d4ac7a",
    )

    # 2. Heavily Stratified Terracotta Canyon Cliff PBR + Baked AO (`shared_wakanda_cliff`!)
    m["cliff_pbr"] = load_shared_pbr_mat(
        "Wakanda_TerracottaCliff",
        "shared_wakanda_cliff",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.86,
        normal_strength=1.25,
        mobile_mat_type=7,
        mobile_hex="#8f4b2c",
        use_vcol_ao=True,
    )

    # 3. Sleek Matte Dark-Basalt Collector Display Base Plinth (`shared_black_marble` + AO)
    m["tray_pbr"] = load_shared_pbr_mat(
        "Wakanda_BasaltTray",
        "shared_black_marble",
        tex_dir=TEX_DIR,
        metallic=0.05,
        roughness=0.62,
        normal_strength=0.60,
        mobile_mat_type=0,
        mobile_hex="#15171e",
        use_vcol_ao=True,
    )

    # 4. Carved Weathered Golden-Sandstone Stairs & Tribal Chevron Walls (`shared_limestone_artdeco` + AO)
    m["sandstone_pbr"] = load_shared_pbr_mat(
        "Wakanda_CarvedSandstone",
        "shared_limestone_artdeco",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.82,
        normal_strength=0.92,
        mobile_mat_type=0,
        mobile_hex="#cfa26b",
        use_vcol_ao=True,
    )

    # 5. Hand-Painted Miniature AO Vertex-Colored Materials (Zero Flat Untextured Plastic!)
    m["vcol_obsidian"]   = make_vcol_mat("Wakanda_ObsidianAO",    roughness=0.54, metallic=0.08, mobile_mat_type=0)
    m["vcol_mortar"]     = make_vcol_mat("Wakanda_MortarAO",      roughness=0.92, metallic=0.0,  mobile_mat_type=0)
    m["vcol_desert_rk"]  = make_vcol_mat("Wakanda_DesertRockAO",  roughness=0.88, metallic=0.0,  mobile_mat_type=0)
    m["vcol_bark"]       = make_vcol_mat("Wakanda_AcaciaBarkAO",  roughness=0.90, metallic=0.0,  mobile_mat_type=0)
    m["vcol_foliage"]    = make_vcol_mat("Wakanda_SavannaLeafAO", roughness=0.80, metallic=0.0,  mobile_mat_type=0)

    # Metallic Baked-AO Materials (Royal Antique Gold, Ceremonial Bronze, Talon Gunmetal Hull, Fin-Spire Bronze)
    m["vcol_gold"]       = make_vcol_mat("Wakanda_AntiqueGoldAO", roughness=0.28, metallic=0.86, mobile_mat_type=1)
    m["vcol_bronze"]     = make_vcol_mat("Wakanda_BronzeAO",      roughness=0.38, metallic=0.76, mobile_mat_type=1)
    m["vcol_spire_dark"] = make_vcol_mat("Wakanda_SpireBronzeAO", roughness=0.38, metallic=0.56, mobile_mat_type=1)
    m["vcol_talon_hull"] = make_vcol_mat("Wakanda_TalonHullAO",   roughness=0.30, metallic=0.80, mobile_mat_type=1)
    m["vcol_talon_dark"] = make_vcol_mat("Wakanda_TalonDarkAO",   roughness=0.36, metallic=0.68, mobile_mat_type=1)

    m["canopy_glass"]    = make_diorama_mat("Wakanda_TalonCanopy", "#17112e", roughness=0.14, metallic=0.22, alpha=0.86, mobile_mat_type=4)

    # 6. ACES-Filmic Safe Saturated Vibranium Glows (emission strictly 1.35..1.65 — NEVER bleached white!)
    m["vib_vein"]        = make_diorama_mat("Wakanda_VibVein",     "#7e22ce", roughness=0.28, emission_hex="#a855f7", emission_strength=1.45, mobile_mat_type=3)
    m["vib_rune"]        = make_diorama_mat("Wakanda_VibRune",     "#9333ea", roughness=0.22, emission_hex="#a855f7", emission_strength=1.55, mobile_mat_type=3)
    m["vib_rune_hi"]     = make_diorama_mat("Wakanda_VibRuneHi",   "#a855f7", roughness=0.20, emission_hex="#c084fc", emission_strength=1.65, mobile_mat_type=3)
    m["vib_crystal"]     = make_diorama_mat("Wakanda_VibCrystal",  "#7e22ce", roughness=0.18, emission_hex="#9333ea", emission_strength=1.45, mobile_mat_type=3)
    m["vib_crystal_hi"]  = make_diorama_mat("Wakanda_VibCrysHi",   "#a855f7", roughness=0.16, emission_hex="#c084fc", emission_strength=1.55, mobile_mat_type=3)
    m["vib_hover"]       = make_diorama_mat("Wakanda_VibHover",    "#9333ea", roughness=0.20, emission_hex="#a855f7", emission_strength=1.60, alpha=0.68, mobile_mat_type=4)

    # 7. Warm Flickering Amber-Orange Tribal Brazier Flames (ACES-safe 1.55..1.65!)
    m["flame_amber"]     = make_diorama_mat("Wakanda_FlameAmber",  "#ea580c", roughness=0.26, emission_hex="#f59e0b", emission_strength=1.55, mobile_mat_type=3)
    m["flame_core"]      = make_diorama_mat("Wakanda_FlameCore",   "#f59e0b", roughness=0.22, emission_hex="#fbbf24", emission_strength=1.65, mobile_mat_type=3)

    # 8. Deep Rock-Rimmed Glossy Turquoise Plunge Pools & Foamy Cascading Waterfalls
    m["water_bed"]       = make_diorama_mat("Wakanda_WaterBed",    "#093a40", roughness=0.82, metallic=0.0,  mobile_mat_type=0)
    m["water_pool"]      = make_diorama_mat("Wakanda_WaterPool",   "#0d9488", roughness=0.12, metallic=0.08, emission_hex="#14b8a6", emission_strength=0.24, alpha=0.84, mobile_mat_type=4)
    m["water_fall"]      = make_diorama_mat("Wakanda_WaterFall",   "#2dd4bf", roughness=0.16, metallic=0.04, emission_hex="#14b8a6", emission_strength=0.30, alpha=0.82, mobile_mat_type=4)
    m["water_foam"]      = make_diorama_mat("Wakanda_WaterFoam",   "#e6faf8", roughness=0.38, metallic=0.0,  emission_hex="#99f6e4", emission_strength=0.24, alpha=0.92, mobile_mat_type=4)

    return m


# ---------------------------------------------------------------------------
# 1. Exact 20x14 Carved Board Surface (Sunlit Sandstone + Elevated Terraces)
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
                    "top_srgb": hex_vary("#e0b782", d_var * 0.8, w_var),
                    # Bright neutral warm-white side_srgb multiplies cleanly with shared_wakanda_cliff AO!
                    "side_srgb": hex_vary("#efe8e0", d_var * 0.4, 0.0),
                    "bevel_xy": 0.030,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            else:
                on_ave = (gx in (9, 10) and 1 <= gy <= 12) or (gy in (6, 7) and 2 <= gx <= 17)
                base_hex = "#3f4250" if on_ave else "#d6ac78"
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(0),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary(base_hex, d_var, w_var),
                    "side_srgb": hex_vary("#d8cfc6", d_var * 0.4, 0.0),
                    "bevel_xy": 0.024,
                    "bevel_z": 0.015,
                    "shrink": 0.008,
                }

    board = build_carved_board_surface(
        "Floor_WakandaSurface",
        W, H, tile_specs,
        mats["board_pbr"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["cliff_pbr"],
        wall_uv_scale=2.2,
    )

    bm_bed = bmesh.new()
    bm_add_box(
        bm_bed,
        (0.0, 0.0, (elev_z(0) - 0.024 + SLAB_BOT_Z) * 0.5),
        (W - 0.02, H - 0.02, elev_z(0) - 0.024 - SLAB_BOT_Z),
    )
    bed_obj = finish_bm("Floor_MortarBed", bm_bed, mats["vcol_mortar"], bake_ao_hex="#3e2a1b", ground_z=SLAB_BOT_Z)
    return [board, bed_obj]


# ---------------------------------------------------------------------------
# 2. Central Warrior's Mesa & Twin Terraced Flank Ridges
# ---------------------------------------------------------------------------

def build_elevated_mesa_and_ridges(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)

    # 10 Carved Weathered Sandstone Staircases (4 wide Mesa + 3 West Ridge + 3 East Ridge)
    stair_defs = [
        ("Mesa_Stair_N",     0.00, +1.18, "-Y", 1.16),
        ("Mesa_Stair_S",     0.00, -1.18, "+Y", 1.16),
        ("Mesa_Stair_W",    -1.18, -0.50, "+X", 0.78),
        ("Mesa_Stair_E",    +1.18, +0.50, "-X", 0.78),
        ("RidgeW_Stair_E",  -6.82, +0.50, "-X", 0.78),
        ("RidgeW_Stair_N",  -8.50, +3.18, "-Y", 0.72),
        ("RidgeW_Stair_S",  -8.50, -3.18, "+Y", 0.72),
        ("RidgeE_Stair_W",  +6.82, -0.50, "+X", 0.78),
        ("RidgeE_Stair_N",  +8.50, +3.18, "-Y", 0.72),
        ("RidgeE_Stair_S",  +8.50, -3.18, "+Y", 0.72),
    ]
    for sname, sx, sy, sdir, sw in stair_defs:
        s_objs = build_sculpted_staircase(
            sname, sx, sy, z0, z1, sdir,
            width=sw, mat=mats["sandstone_pbr"], steps=6, run=0.38,
            side_curbs=True, curb_mat=mats["sandstone_pbr"],
        )
        for idx_s, so in enumerate(s_objs):
            if idx_s == 0:
                apply_box_uv_and_ao(so, scale=1.4, ground_z=z0, ao_range=0.26, ao_dark=0.30, tint_srgb=(1.12, 0.89, 0.61))
            else:
                apply_box_uv_and_ao(so, scale=1.4, ground_z=z0, ao_range=0.26, ao_dark=0.34, tint_srgb=(0.90, 0.67, 0.43))
        objs.extend(s_objs)

    bm_cliff = bmesh.new()
    bm_vein = bmesh.new()
    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_flame_o = bmesh.new()
    bm_flame_y = bmesh.new()
    bm_obs = bmesh.new()
    bm_grass = bmesh.new()
    grass_col = bm_grass.loops.layers.color.new("Col")

    def _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, seed=1):
        """
        Sculpted multi-tiered sedimentary terracotta rock cliff buttresses wrapping
        Mesa and Ridge risers with subtle glowing violet Vibranium rock fissures.
        Max protrusion <= 0.11m so adjacent ground tiles keep wide hero-base clearance!
        """
        rng = random.Random(seed)
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        if seg_len < 0.25:
            return
        n_crags = max(1, int(round(seg_len / 0.68)))
        yaw = math.degrees(math.atan2(dy, dx))
        for bi in range(n_crags):
            t0 = (bi + 0.03) / n_crags
            t1 = (bi + 0.97) / n_crags
            tm = (t0 + t1) * 0.5
            blen = seg_len * (t1 - t0)
            mx = x0 + dx * tm
            my = y0 + dy * tm
            # Sculpted stratified cliff crag hugging the riser tightly (protrusion <= 0.105m!)
            cx_r = mx + nx * 0.034
            cy_r = my + ny * 0.034
            # Build exact safety box along the riser face so rock never intrudes into elevated deck or far into adjacent tile
            pad_in = 0.02
            pad_out = 0.105
            if abs(nx) > 0.5:
                mnx = min(mx - nx * pad_in, mx + nx * pad_out)
                mxx = max(mx - nx * pad_in, mx + nx * pad_out)
                mny = min(y0, y1) - 0.04
                mxy = max(y0, y1) + 0.04
            else:
                mnx = min(x0, x1) - 0.04
                mxx = max(x0, x1) + 0.04
                mny = min(my - ny * pad_in, my + ny * pad_out)
                mxy = max(my - ny * pad_in, my + ny * pad_out)
            bm_add_stratified_crag(
                bm_cliff,
                (cx_r, cy_r),
                sx=blen * 1.06,
                sy=0.145,
                z_bot=z0 - 0.02,
                z_top=z1 - 0.012,
                tiers=3,
                segs=10,
                rot_yaw=yaw,
                top_scale=0.72,
                overhang=0.07,
                crown_relief=0.008,
                seed=seed + bi * 23,
                clamped_bounds=(mnx, mxx, mny, mxy),
                max_z=z1 - 0.006,
            )
            # Subtle forked glowing violet Vibranium rock fissure tucked into the mid-cliff strata seam!
            if blen >= 0.44:
                ca = (
                    x0 + dx * (t0 + 0.08 * (t1 - t0)) + nx * 0.094,
                    y0 + dy * (t0 + 0.08 * (t1 - t0)) + ny * 0.094,
                    z0 + rng.uniform(0.15, 0.23),
                )
                cb = (
                    x0 + dx * (t1 - 0.08 * (t1 - t0)) + nx * 0.094,
                    y0 + dy * (t1 - 0.08 * (t1 - t0)) + ny * 0.094,
                    z0 + rng.uniform(0.17, 0.27),
                )
                bm_add_jagged_vein_crack(bm_vein, ca, cb, (nx, ny), amp_z=0.048, width=0.010, branch=True, seed=seed + bi * 31)

    # Central Warrior's Mesa exposed stratified cliff faces
    for fargs in [
        (-2.0, +0.02, -2.0, +0.98, -1, 0, 101),
        (-1.98, +1.0, -0.66, +1.0, 0, +1, 102),
        (-1.98,  0.0, -1.04,  0.0, 0, -1, 103),
        (+2.0, -0.98, +2.0, -0.02, +1, 0, 104),
        (+0.66, -1.0, +1.98, -1.0, 0, -1, 105),
        (+1.04,  0.0, +1.98,  0.0, 0, +1, 106),
        (+0.66, +1.0, +0.98, +1.0, 0, +1, 107),
        (-0.98, -1.0, -0.66, -1.0, 0, -1, 108),
    ]:
        _add_stratified_riser_skirt(*fargs)

    # West & East Flank Terraced Cliff Ridges
    for fargs in [
        (-8.0, +1.02, -8.0, +2.98, +1, 0, 201),
        (-7.98, +1.0, -7.02, +1.0, 0, +1, 202),
        (-7.98,  0.0, -7.02,  0.0, 0, -1, 203),
        (-8.0, -2.98, -8.0, -0.02, +1, 0, 204),
        (-9.0, -2.98, -9.0, +2.98, -1, 0, 205),
        (+8.0, +0.02, +8.0, +2.98, -1, 0, 301),
        (+7.02,  0.0, +7.98,  0.0, 0, +1, 302),
        (+7.02, -1.0, +7.98, -1.0, 0, -1, 303),
        (+8.0, -2.98, +8.0, -1.02, -1, 0, 304),
        (+9.0, -2.98, +9.0, +2.98, +1, 0, 305),
    ]:
        _add_stratified_riser_skirt(*fargs)

    # Sleek Dark-Obsidian & Antique-Gold Wakandan Combat Circle Centerpiece on the Mesa Crown!
    # Centered at (0, 0), radius 0.255m -> dist to nearest Mesa tile center (+-0.5, +-0.5) = 0.707 - 0.255 = 0.452m >= 0.43m!
    # Cleanly >= 14mm proud of z1 (ZERO Z-fighting!) and completely clear of hero bases!
    bm_add_cyl(bm_obs,  (0.0, 0.0, z1 + 0.010), 0.255, 0.242, 0.020, segs=16)
    bm_add_torus(bm_gold, (0.0, 0.0, z1 + 0.022), 0.232, 0.232, 0.014, major_seg=16, minor_seg=5)
    bm_add_torus(bm_gold, (0.0, 0.0, z1 + 0.020), 0.125, 0.125, 0.009, major_seg=12, minor_seg=4)
    bm_add_cyl(bm_vein, (0.0, 0.0, z1 + 0.022), 0.048, 0.042, 0.012, segs=8)
    # 4 cardinal antique-gold directional chevron markers on the combat medallion
    for k in range(4):
        ang = math.radians(k * 90.0)
        bm_add_box(bm_gold, (math.cos(ang) * 0.178, math.sin(ang) * 0.178, z1 + 0.022), (0.068, 0.022, 0.012), rot_deg(0, 0, k * 90.0))

    # 4 Low Flickering Amber Tribal Fire Braziers tucked tightly on the outer Mesa rim corners (r >= 0.56m!)
    for bx, by, sd in [(-1.93, +0.93, 11), (+0.93, +0.93, 12), (-0.93, -0.93, 13), (+1.93, -0.93, 14)]:
        bm_add_brazier(
            bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs,
            (bx, by, z1 - 0.004), scale=0.58, seed=sd,
        )

    # Sleek obsidian & antique-gold sentinel corner bollards on West/East flank bastions (r >= 0.48m!)
    for rx, ry in [(-7.07, +0.93), (-7.07, +0.07), (+7.07, -0.07), (+7.07, -0.93)]:
        bm_add_box(bm_obs,  (rx, ry, z1 + 0.036), (0.098, 0.098, 0.078))
        bm_add_box(bm_gold, (rx, ry, z1 + 0.088), (0.114, 0.114, 0.022))

    # Dark-emerald savanna fern tufts nestled naturally along the rocky Mesa & Flank Cliff bases
    for gx_t, gy_t, sd in [
        (-2.12, +0.80, 41), (-2.12, +0.18, 42), (-1.42, +1.12, 43), (-1.48, -0.12, 44),
        (+2.12, -0.80, 45), (+2.12, -0.18, 46), (+1.42, -1.12, 47), (+1.48, +0.12, 48),
        (-7.88, +2.35, 49), (-7.88, -1.75, 50), (+7.88, +1.75, 51), (+7.88, -2.35, 52),
    ]:
        bm_add_vcol_fern_rosette(bm_grass, grass_col, (gx_t, gy_t, z0), scale=0.82, fronds=5, base_hex="#2f5222", seed=sd)

    objs.append(finish_bm("Mesa_CliffSkirts", bm_cliff, mats["cliff_pbr"], box_uv_ao=2.4, ground_z=z0, ao_range=0.34, ao_dark=0.36))
    objs.append(finish_bm("Mesa_VibraniumVeins", bm_vein, mats["vib_vein"]))
    objs.append(finish_bm("Mesa_BrazierBronze", bm_bronze, mats["vcol_bronze"], bake_ao_hex="#7d5628", ground_z=z1))
    objs.append(finish_bm("Mesa_BrazierGold", bm_gold, mats["vcol_gold"], bake_ao_hex="#d4a442", ground_z=z1))
    objs.append(finish_bm("Mesa_CombatObsidian", bm_obs, mats["vcol_obsidian"], bake_ao_hex="#1c1e28", ground_z=z1))
    objs.append(finish_bm("Mesa_FlameAmber", bm_flame_o, mats["flame_amber"]))
    objs.append(finish_bm("Mesa_FlameCore", bm_flame_y, mats["flame_core"]))
    objs.append(finish_bm("Mesa_CliffFerns", bm_grass, mats["vcol_foliage"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. 2 Detailed Royal Talon Hover-Skiffs ((9,3) & (10,10))
# ---------------------------------------------------------------------------

def build_royal_talon_fighters(mats):
    """
    2 Detailed Wakandan Royal Talon Hover-Skiffs resting over beveled dark-obsidian
    & gold landing pads: sculpted curved Panther-mask canopy cowling, smooth swept
    dark-gunmetal & obsidian open crescent wing-ducts, dorsal stealth fins, and
    vivid glowing violet Vibranium hover thruster rings (`emission=1.60`)!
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
        (TALON_TILES[0], +148.0),  # (9,3) North avenue angled dramatically SE
        (TALON_TILES[1], -32.0),   # (10,10) South avenue angled dramatically NW
    ]

    for (gx, gy), yaw_deg in talon_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(0.0, 0.0, yaw_deg)

        def wp(lx, ly, lz):
            return Vector((bx, by, z0)) + rm @ Vector((lx, ly, lz))

        # 1. Beveled dark-obsidian metallic landing pad + clean >=14mm proud gold border frame
        bm_add_box(bm_pad, (bx, by, z0 + 0.012), (0.91, 0.91, 0.036), bevel=0.010)
        for sgn in (-1.0, 1.0):
            bm_add_box(bm_gold, (bx, by + sgn * 0.420, z0 + 0.036), (0.86, 0.024, 0.014))
            bm_add_box(bm_gold, (bx + sgn * 0.420, by, z0 + 0.036), (0.024, 0.80, 0.014))

        # 2. Vivid glowing violet Vibranium hover-thruster ring underneath!
        bm_add_torus(bm_hover, (bx, by, z0 + 0.095), 0.285, 0.340, 0.032, rot_mat3=rm, major_seg=20, minor_seg=6)
        bm_add_torus(bm_core,  (bx, by, z0 + 0.095), 0.285, 0.340, 0.012, rot_mat3=rm, major_seg=18, minor_seg=4)
        bm_add_cyl(bm_dark, wp(0.0, -0.02, 0.172), 0.135, 0.165, 0.064, rot_mat3=rm, segs=12)
        bm_add_cyl(bm_glow, wp(0.0, -0.02, 0.134), 0.105, 0.088, 0.018, rot_mat3=rm, segs=12)

        # 3. Sleek Sculpted Dark-Gunmetal & Obsidian Mask-Shaped Fuselage Loft
        fuse_rings = [
            (-0.41, 0.292, 0.068, 0.048),
            (-0.26, 0.314, 0.138, 0.088),
            (-0.06, 0.332, 0.166, 0.104),
            (+0.16, 0.312, 0.148, 0.086),
            (+0.34, 0.278, 0.092, 0.056),
            (+0.44, 0.250, 0.034, 0.024),
        ]
        tmp_f = bmesh.new()
        vrings = []
        f_segs = 12
        for ly, lz, rx, rz in fuse_rings:
            ring = []
            for k in range(f_segs):
                a = 2.0 * math.pi * k / f_segs
                pz = math.sin(a) * rz * (0.72 if math.sin(a) < 0 else 1.12)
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

        # 4. Wide Rounded Swept Crescent Wing-Blades Framing Open Ring-Ducts!
        for sx in (-1.0, 1.0):
            wing_curve = [
                (sx * 0.108, +0.305, 0.268, 0.052, 0.024),
                (sx * 0.255, +0.222, 0.264, 0.076, 0.028),
                (sx * 0.362, +0.062, 0.262, 0.084, 0.030),
                (sx * 0.368, -0.125, 0.275, 0.078, 0.028),
                (sx * 0.270, -0.285, 0.292, 0.066, 0.026),
                (sx * 0.130, -0.372, 0.298, 0.050, 0.022),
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

            # Dark obsidian wing-duct armor rib + vivid glowing violet wing-duct thruster arc!
            strake_pts = [wp(lx + sx * 0.015, ly, lz + 0.032) for lx, ly, lz, _, _ in wing_curve[1:5]]
            bm_add_tube(bm_dark, strake_pts, 0.017, segs=4, cap_ends=True)

            glow_pts = [wp(lx - sx * 0.056, ly, lz + 0.010) for lx, ly, lz, _, _ in wing_curve[1:5]]
            bm_add_tube(bm_glow, glow_pts, 0.014, segs=4, cap_ends=True)

            # Transverse wing-duct turbine strut + glowing wingtip duct ring
            bm_add_box(bm_dark, wp(sx * 0.21, -0.05, 0.266), (0.16, 0.048, 0.026), rm @ rot_deg(0, 0, sx * -16))
            bm_add_torus(bm_glow, wp(sx * 0.245, -0.03, 0.252), 0.068, 0.112, 0.011, rot_mat3=rm, major_seg=12, minor_seg=4)

            # Swept Twin Dorsal Panther-Ear Stabilizer Fins & Rear Violet Thruster Nozzles
            fin_pts = [
                wp(sx * 0.082, -0.17, 0.375),
                wp(sx * 0.102, -0.29, 0.448),
                wp(sx * 0.114, -0.39, 0.482),
            ]
            bm_add_tube(bm_dark, fin_pts, [0.022, 0.026, 0.013], segs=4, cap_ends=True)
            bm_add_cyl(bm_dark, wp(sx * 0.080, -0.382, 0.295), 0.034, 0.030, 0.058, rot_mat3=rm @ rot_deg(90, 0, 0), segs=8)
            bm_add_cyl(bm_core, wp(sx * 0.080, -0.414, 0.295), 0.024, 0.024, 0.016, rot_mat3=rm @ rot_deg(90, 0, 0), segs=8)

        # 5. Sculpted Curved Mask-Like Canopy Cowling + Twin Visors + Violet Trim + Gold Crest
        for sx in (-1.0, 1.0):
            bm_add_frustum_box(
                bm_glass, wp(sx * 0.056, +0.07, 0.356),
                (0.088, 0.31), (0.048, 0.17), 0.072,
                rot_mat3=rm @ rot_deg(-9, sx * 13, 0),
            )
            c_pts = [
                wp(sx * 0.112, -0.08, 0.382),
                wp(sx * 0.102, +0.10, 0.394),
                wp(sx * 0.060, +0.26, 0.358),
            ]
            bm_add_tube(bm_glow, c_pts, 0.012, segs=4, cap_ends=True)

        # Panther mask armored central brow spine & nose crest
        bm_add_box(bm_dark, wp(0.0, +0.05, 0.422), (0.042, 0.40, 0.040), rm @ rot_deg(-7, 0, 0))
        bm_add_box(bm_gold, wp(0.0, +0.34, 0.330), (0.054, 0.115, 0.016), rm @ rot_deg(-12, 0, 0))

    return [o for o in [
        finish_bm("Talon_Pads", bm_pad, mats["vcol_obsidian"], bake_ao_hex="#1c1e28", ground_z=z0),
        finish_bm("Talon_GoldTrim", bm_gold, mats["vcol_gold"], bake_ao_hex="#c89a3e", ground_z=z0),
        finish_bm("Talon_Hull", bm_hull, mats["vcol_talon_hull"], smooth=True, bake_ao_hex="#475066", ground_z=z0 + 0.14),
        finish_bm("Talon_DarkArmor", bm_dark, mats["vcol_talon_dark"], bake_ao_hex="#1d212e", ground_z=z0 + 0.14),
        finish_bm("Talon_Canopy", bm_glass, mats["canopy_glass"], smooth=True),
        finish_bm("Talon_VibGlow", bm_glow, mats["vib_rune"]),
        finish_bm("Talon_VibCore", bm_core, mats["vib_rune_hi"]),
        finish_bm("Talon_HoverRings", bm_hover, mats["vib_hover"], smooth=True),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 4. 10 Sleek Matte Dark-Obsidian Vibranium Monolith Obelisks
# ---------------------------------------------------------------------------

def build_vibranium_obelisks(mats):
    """
    10 Sleek Tapered Matte Dark-Obsidian Vibranium Monolith Obelisks matching
    the approved concept art:
      - Clean 2-tier stepped dark-obsidian plinth (`#1c1d26`, baked miniature AO!)
      - Tall chamfered matte dark-obsidian monolith shaft (no bulky gold bands!)
      - Crisp pointed pyramidion cap
      - Proud (`>= 15mm` offset, zero Z-fighting!) vivid glowing electric-violet
        Wakandan vertical script rune inlays (`#a855f7`, `emission=1.55`) on ALL 4 faces!
    """
    z0 = elev_z(0)
    bm_obs = bmesh.new()
    bm_obs_plinth = bmesh.new()
    bm_rune = bmesh.new()
    bm_rune_hi = bmesh.new()

    for idx, (gx, gy) in enumerate(OBELISK_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        is_inner = (gx in (6, 13))
        shaft_h = 1.04 if is_inner else 0.96
        cap_h = 0.24 if is_inner else 0.22

        # Clean 2-tier stepped dark-obsidian monolith base plinth
        bm_add_frustum_box(bm_obs_plinth, (bx, by, z0 - 0.008), (0.60, 0.60), (0.54, 0.54), 0.078, bevel=0.012)
        bm_add_frustum_box(bm_obs_plinth, (bx, by, z0 + 0.070), (0.46, 0.46), (0.42, 0.42), 0.066, bevel=0.010)

        # Tall sleek tapered chamfered dark-obsidian monolith shaft
        z_shaft_bot = z0 + 0.136
        z_shaft_top = z_shaft_bot + shaft_h
        w_bot = 0.355
        w_top = 0.225
        bm_add_frustum_box(
            bm_obs, (bx, by, z_shaft_bot),
            (w_bot, w_bot), (w_top, w_top), shaft_h,
            bevel=0.020,
        )

        # Sleek obsidian pyramidion cap
        bm_add_pyramid(bm_obs, (bx, by, z_shaft_top), (w_top + 0.008, w_top + 0.008), cap_h)

        # Vivid glowing electric-violet Wakandan vertical script glyphs on ALL 4 faces!
        slope = ((w_bot - w_top) * 0.5) / shaft_h
        tilt_deg = math.degrees(math.atan(slope))

        def _half_w(t_h):
            return (w_bot * 0.5) * (1.0 - t_h) + (w_top * 0.5) * t_h

        glyph_specs = [
            (0.86, "crown_v"),
            (0.72, "diamond"),
            (0.58, "split_bars"),
            (0.44, "chevron"),
            (0.30, "cross_dot"),
            (0.16, "pillars"),
        ]
        for face_idx in range(4):
            yaw = face_idx * 90.0
            rm_face = rot_deg(0.0, 0.0, yaw)
            rm_rune = rm_face @ rot_deg(-tilt_deg, 0.0, 0.0)

            for t_h, gkind in glyph_specs:
                gz = z_shaft_bot + t_h * shaft_h
                gy_out = _half_w(t_h) + 0.016
                base_p = Vector((bx, by, gz)) + rm_face @ Vector((0.0, gy_out, 0.0))

                if gkind == "crown_v":
                    for sx, ang_y in [(-0.022, -28.0), (+0.022, +28.0)]:
                        p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                        bm_add_box(bm_rune_hi, p, (0.015, 0.010, 0.064), rm_rune @ rot_deg(0, ang_y, 0))
                elif gkind == "diamond":
                    bm_add_box(bm_rune, base_p, (0.056, 0.010, 0.056), rm_rune @ rot_deg(0, 45, 0))
                elif gkind == "split_bars":
                    for sx in (-0.030, +0.030):
                        p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                        bm_add_box(bm_rune, p, (0.016, 0.010, 0.092), rm_rune)
                elif gkind == "chevron":
                    for sx, ang_y in [(-0.020, 32.0), (+0.020, -32.0)]:
                        p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                        bm_add_box(bm_rune, p, (0.015, 0.010, 0.072), rm_rune @ rot_deg(0, ang_y, 0))
                elif gkind == "cross_dot":
                    bm_add_box(bm_rune, base_p, (0.084, 0.010, 0.016), rm_rune)
                    bm_add_box(bm_rune_hi, base_p + rm_rune @ Vector((0.0, 0.006, 0.032)), (0.024, 0.008, 0.024), rm_rune)
                else:
                    bm_add_box(bm_rune, base_p, (0.016, 0.010, 0.104), rm_rune)
                    for sx in (-0.042, +0.042):
                        p = base_p + rm_rune @ Vector((sx, 0.0, -0.016))
                        bm_add_box(bm_rune, p, (0.013, 0.010, 0.050), rm_rune)

    return [o for o in [
        finish_bm("Obelisks_Shafts", bm_obs, mats["vcol_obsidian"], bake_ao_hex="#1c1d26", ground_z=z0, ao_range=0.40, ao_dark=0.34, top_lift=0.14),
        finish_bm("Obelisks_Plinths", bm_obs_plinth, mats["vcol_obsidian"], bake_ao_hex="#262834", ground_z=z0, ao_range=0.22, ao_dark=0.36, top_lift=0.12),
        finish_bm("Obelisks_VibRunes", bm_rune, mats["vib_rune"]),
        finish_bm("Obelisks_VibRuneHi", bm_rune_hi, mats["vib_rune_hi"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 5. 22 Hindering Cover Tiles (<= 0.34m tall, center radius r >= 0.285m clear!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    22 Sculpted Wakandan Hindering Cover Tiles (height <= 0.336m, min center r >= 0.285m):
      - 6 Vivid Glowing Faceted Purple Vibranium Crystal Clusters erupting from
        weathered dark mossy boulders & savanna grass tufts
      - 8 Carved Golden-Sandstone Wakandan Dwarf Walls (`shared_limestone_artdeco` + AO)
        with raised interlocking triangular African chevron reliefs
      - 4 Ornate Antique-Brass & Stone Tribal Fire Braziers framing the Central Mesa
      - 4 Mesa-Approach Carved Dwarf Walls + Crystal/Brazier Corner Accents
    """
    z0 = elev_z(0)
    bm_wall_body = bmesh.new()
    bm_wall_relief = bmesh.new()
    bm_crys = bmesh.new()
    bm_crys_hi = bmesh.new()
    bm_rock = bmesh.new()
    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_obs = bmesh.new()
    bm_flame_o = bmesh.new()
    bm_flame_y = bmesh.new()
    bm_grass = bmesh.new()
    grass_col = bm_grass.loops.layers.color.new("Col")

    def _add_crystal_cluster_at(cx, cy, main_h=0.332, seed=1, tile_center=None):
        """
        Bold multi-spire 6-sided faceted purple Vibranium crystal cluster erupting
        out of weathered dark mossy desert boulders (strictly <= 0.336m tall, r >= 0.288m!).
        """
        rng = random.Random(seed)
        if tile_center is not None:
            out_v = Vector((cx - tile_center[0], cy - tile_center[1], 0.0))
            out_d = out_v.normalized() if out_v.length > 1e-4 else Vector((1, 0, 0))
            perp = Vector((-out_d.y, out_d.x, 0.0))
        else:
            out_d = Vector((1, 0, 0))
            perp = Vector((0, 1, 0))

        # Weathered dark mossy desert boulders cradling the glowing amethyst crystal outcrop
        c_clamp = (tile_center[0] - 0.478, tile_center[0] + 0.478, tile_center[1] - 0.478, tile_center[1] + 0.478) if tile_center is not None else None
        rk1 = Vector((cx, cy, z0 + 0.048)) + perp * 0.056 + out_d * 0.014
        rk2 = Vector((cx, cy, z0 + 0.040)) - perp * 0.052 + out_d * 0.010
        rk3 = Vector((cx, cy, z0 + 0.032)) + out_d * 0.036
        bm_add_boulder(bm_rock, (rk1.x, rk1.y, rk1.z), (0.070, 0.060, 0.060), seed=seed + 10, clamped_bounds=c_clamp, max_z=z0 + 0.330)
        bm_add_boulder(bm_rock, (rk2.x, rk2.y, rk2.z), (0.062, 0.052, 0.050), seed=seed + 20, clamped_bounds=c_clamp, max_z=z0 + 0.330)
        bm_add_boulder(bm_rock, (rk3.x, rk3.y, rk3.z), (0.054, 0.048, 0.042), seed=seed + 30, clamped_bounds=c_clamp, max_z=z0 + 0.330)

        # Tall bold central amethyst prism + luminous inner highlight spire!
        bm_add_crystal_shard(
            bm_crys, (cx, cy, z0 - 0.008), 0.066, main_h,
            rot_deg(rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(0, 60)), sides=6, tip_ratio=0.34,
        )
        bm_add_crystal_shard(
            bm_crys_hi, (cx + out_d.x * 0.016, cy + out_d.y * 0.016, z0 + main_h * 0.28), 0.036, main_h * 0.68,
            rot_deg(6, -6, 24), sides=6, tip_ratio=0.38,
        )
        # 4 radiating satellite crystal spires fanning outward cleanly from the mossy rock base!
        for k in range(4):
            ang = math.radians(k * 90.0 + rng.uniform(-14, 14))
            ox, oy = math.cos(ang) * 0.046, math.sin(ang) * 0.046
            sh = main_h * rng.uniform(0.54, 0.78)
            tilt = rot_deg(math.sin(ang) * -13.5, math.cos(ang) * 13.5, k * 90.0)
            target_bm = bm_crys_hi if (k == 1) else bm_crys
            bm_add_crystal_shard(target_bm, (cx + ox, cy + oy, z0 - 0.008), 0.042, sh, tilt, sides=6, tip_ratio=0.34)

    def _add_tribal_wall(bx, by, edge_dir, length=0.80, seed=1):
        """
        Carved golden-sandstone Wakandan dwarf cover wall with stepped end-piers,
        beveled capstones, and raised interlocking triangular African chevron reliefs
        (`/\\ /\\ /\\ /\\`) stepping >= 15mm proud (zero Z-fighting, height = 0.318m!).
        """
        off = 0.392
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

        # Main carved sandstone wall body + beveled upper coping ledge
        bm_add_box(bm_wall_body, lp(0.0, 0.0, 0.126), (length, 0.114, 0.268), rm, bevel=0.008)
        bm_add_box(bm_wall_body, lp(0.0, 0.0, 0.274), (length + 0.036, 0.142, 0.034), rm, bevel=0.008)
        # Stepped heavy end-piers with carved dark-sandstone cap blocks
        for su in (-1.0, 1.0):
            pu = su * (length * 0.5 - 0.058)
            bm_add_box(bm_wall_body,   lp(pu, 0.0, 0.150), (0.136, 0.144, 0.312), rm, bevel=0.010)
            bm_add_box(bm_wall_relief, lp(pu, 0.0, 0.314), (0.152, 0.154, 0.022), rm, bevel=0.006)

        # Raised interlocking triangular African chevron zig-zag reliefs on BOTH faces (>=15mm proud!)
        inner_span = length - 0.22
        n_zig = 4
        step_u = inner_span / n_zig
        for sv in (-1.0, 1.0):
            y_out = sv * 0.068
            bm_add_box(bm_wall_relief, lp(0.0, y_out, 0.226), (inner_span + 0.04, 0.016, 0.020), rm)
            bm_add_box(bm_wall_relief, lp(0.0, y_out, 0.066), (inner_span + 0.04, 0.016, 0.020), rm)
            for k in range(n_zig):
                u_base = -inner_span * 0.5 + (k + 0.5) * step_u
                # Left rising leg '/' and right falling leg '\' of each African triangle chevron!
                bm_add_box(bm_wall_relief, lp(u_base - step_u * 0.24, y_out + sv * 0.002, 0.146), (0.018, 0.016, 0.138), rm @ rot_deg(0, +27.0, 0))
                bm_add_box(bm_wall_relief, lp(u_base + step_u * 0.24, y_out + sv * 0.002, 0.146), (0.018, 0.016, 0.138), rm @ rot_deg(0, -27.0, 0))

        # Small savanna fern tuft tucked right at the wall pier foot (strictly inside tile bounds & r >= 0.31m)
        t_clamp = (bx - 0.478, bx + 0.478, by - 0.478, by + 0.478)
        bm_add_vcol_fern_rosette(bm_grass, grass_col, lp(-length * 0.42, 0.0, 0.0), scale=0.52, fronds=4, base_hex="#335726", seed=seed + 3, clamped_bounds=t_clamp, max_z=z0 + 0.320)

    # 1. 6 Vivid Purple Vibranium Crystal Clusters + Mossy Desert Rocks
    for idx, (gx, gy) in enumerate(HIND_CRYSTAL_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        t_clamp = (bx - 0.478, bx + 0.478, by - 0.478, by + 0.478)
        sx = -1.0 if bx < 0 else 1.0
        sy = 1.0 if by >= 0 else -1.0
        _add_crystal_cluster_at(bx + sx * 0.342, by + sy * 0.342, main_h=0.332, seed=500 + idx * 17, tile_center=(bx, by))
        _add_crystal_cluster_at(bx - sx * 0.348, by + sy * 0.346, main_h=0.222, seed=600 + idx * 17, tile_center=(bx, by))
        bm_add_vcol_fern_rosette(bm_grass, grass_col, (bx + sx * 0.36, by - sy * 0.36, z0), scale=0.62, fronds=5, base_hex="#2d5022", seed=700 + idx, clamped_bounds=t_clamp, max_z=z0 + 0.320)

    # 2. 8 Carved Golden-Sandstone Dwarf Chevron Walls
    wall_orient = {
        (4, 8): "-Y",  (15, 5): "+Y",
        (8, 2): "+Y",  (11, 11): "-Y",
        (8, 11): "-Y", (11, 2): "+Y",
        (3, 7): "-X",  (16, 6): "+X",
    }
    for idx, (gx, gy) in enumerate(HIND_WALL_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        _add_tribal_wall(bx, by, wall_orient[(gx, gy)], length=0.80, seed=800 + idx * 13)

    # 3. 4 Ornate Antique-Brass Tribal Fire Braziers framing the Central Mesa Diagonals
    for idx, (gx, gy) in enumerate(HIND_BRAZIER_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        t_clamp = (bx - 0.478, bx + 0.478, by - 0.478, by + 0.478)
        sx = 1.0 if bx < 0 else -1.0
        sy = -1.0 if by > 0 else 1.0
        bm_add_brazier(
            bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs,
            (bx + sx * 0.335, by + sy * 0.335, z0), scale=0.92, seed=900 + idx * 11,
        )
        bm_add_boulder(bm_rock, (bx - sx * 0.36, by - sy * 0.36, z0 + 0.052), (0.084, 0.076, 0.064), seed=940 + idx, clamped_bounds=t_clamp, max_z=z0 + 0.320)
        bm_add_vcol_fern_rosette(bm_grass, grass_col, (bx - sx * 0.36, by + sy * 0.36, z0), scale=0.60, fronds=4, base_hex="#335726", seed=950 + idx, clamped_bounds=t_clamp, max_z=z0 + 0.320)

    # 4. 4 Mesa-Approach Carved Dwarf Walls + Crystal/Brazier Accents
    approach_cfg = [
        ((7, 6), "-X", "crystal"),
        ((12, 7), "+X", "crystal"),
        ((9, 4), "-X", "brazier"),
        ((10, 9), "+X", "brazier"),
    ]
    for idx, ((gx, gy), ed, accent) in enumerate(approach_cfg):
        bx, by = tile_xy(gx, gy, W, H)
        _add_tribal_wall(bx, by, ed, length=0.74, seed=1000 + idx * 19)
        ax = bx + (0.348 if ed == "-X" else -0.348)
        ay = by + (0.346 if by >= 0 else -0.346)
        if accent == "crystal":
            _add_crystal_cluster_at(ax, ay, main_h=0.244, seed=1100 + idx * 13, tile_center=(bx, by))
        else:
            bm_add_brazier(bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs, (ax, ay, z0), scale=0.72, seed=1150 + idx)

    return [o for o in [
        finish_bm("Cover_TribalWalls", bm_wall_body, mats["sandstone_pbr"], box_uv_ao=1.4, ground_z=z0, ao_range=0.22, ao_dark=0.32, tint_srgb=(1.14, 0.90, 0.62)),
        finish_bm("Cover_TribalReliefs", bm_wall_relief, mats["sandstone_pbr"], box_uv_ao=1.4, ground_z=z0, ao_range=0.22, ao_dark=0.36, tint_srgb=(0.74, 0.50, 0.28)),
        finish_bm("Cover_VibCrystals", bm_crys, mats["vib_crystal"]),
        finish_bm("Cover_VibCrystalHi", bm_crys_hi, mats["vib_crystal_hi"]),
        finish_bm("Cover_DesertRocks", bm_rock, mats["vcol_desert_rk"], bake_ao_hex="#5c564e", ground_z=z0, ao_range=0.14, ao_dark=0.34),
        finish_bm("Cover_BrazierBronze", bm_bronze, mats["vcol_bronze"], bake_ao_hex="#7c5628", ground_z=z0),
        finish_bm("Cover_BrazierGold", bm_gold, mats["vcol_gold"], bake_ao_hex="#cfa03e", ground_z=z0),
        finish_bm("Cover_BrazierObs", bm_obs, mats["vcol_obsidian"], bake_ao_hex="#1c1d26", ground_z=z0),
        finish_bm("Cover_FlameAmber", bm_flame_o, mats["flame_amber"]),
        finish_bm("Cover_FlameCore", bm_flame_y, mats["flame_core"]),
        finish_bm("Cover_SavannaFerns", bm_grass, mats["vcol_foliage"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 6. Heavily Sculpted Stratified Terracotta Canyon Cliffs, 4 Waterfall Coves,
#    8 Real Branching Savanna Acacia Trees & 6 Afrofuturist Bronze-Gold Spires
# ---------------------------------------------------------------------------

def build_outer_canyon_rim_and_landmarks(mats):
    """
    Sculpts the breathtaking sunlit Wakanda Citadel Basin outer savanna canyon rim
    strictly outside |bx| > 10.06 or |by| > 7.06, keeping South front edge
    strictly low (by < -7.04 => z <= 0.14m):
      - Sleek matte dark-basalt collector display slab (`shared_black_marble` + AO)
      - Heavily sculpted multi-tiered displaced sedimentary sandstone canyon cliffs
        (`shared_wakanda_cliff` PBR + baked AO!) with subtle glowing violet
        Vibranium cliff strata veins (`emission=1.45`)
      - 4 carved rocky corner waterfall amphitheaters (NW, NE, SW, SE) with deep
        irregular glossy turquoise plunge pools, curved ribbed foamy waterfalls,
        wet dark boulders, and arched dark-emerald riverside fern tufts!
      - 8 realistic twisting branching African Savanna Acacia Trees with broad
        flat-topped multi-cluster umbrella foliage canopies (ZERO green blobs!)
      - 6 sleek tapered dark-bronze/obsidian & antique-gold Afrofuturist fin-spires!
    """
    bm_tray = bmesh.new()
    bm_cliff = bmesh.new()
    bm_cliff_cap = bmesh.new()
    bm_wet_rock = bmesh.new()
    bm_vein = bmesh.new()
    bm_wbed = bmesh.new()
    bm_wpool = bmesh.new()
    bm_wfall = bmesh.new()
    bm_wfoam = bmesh.new()
    bm_bark = bmesh.new()
    bm_foliage = bmesh.new()
    fol_col = bm_foliage.loops.layers.color.new("Col")
    bm_spire_dark = bmesh.new()
    bm_spire_gold = bmesh.new()

    hw = W * 0.5  # 10.0
    hh = H * 0.5  # 7.0
    rim_x_out = 12.10
    rim_yn_out = 8.84
    rim_ys_out = 7.86

    # 1. Sleek Matte-Black Collector Base Display Slab (`SLAB_BOT_Z = -0.380 .. -0.200`)
    tray_cy = (rim_yn_out - rim_ys_out) * 0.5
    tray_w = rim_x_out * 2.0 + 0.22
    tray_d = rim_yn_out + rim_ys_out + 0.22
    bm_add_box(bm_tray, (0.0, tray_cy, SLAB_BOT_Z + 0.090), (tray_w, tray_d, 0.180), bevel=0.028)
    # Recessed sub-slab connecting under outer cliffs so zero gap ever shows beneath cliffs or pools
    bm_add_box(bm_tray, (0.0,  (hh + 0.06 + rim_yn_out) * 0.5, -0.215), (tray_w - 0.14, rim_yn_out - hh - 0.06, 0.14))
    bm_add_box(bm_tray, (0.0, -(hh + 0.06 + rim_ys_out) * 0.5, -0.215), (tray_w - 0.14, rim_ys_out - hh - 0.06, 0.14))
    bm_add_box(bm_tray, ( (hw + 0.06 + rim_x_out) * 0.5, 0.0, -0.215), (rim_x_out - hw - 0.06, H + 0.12, 0.14))
    bm_add_box(bm_tray, (-(hw + 0.06 + rim_x_out) * 0.5, 0.0, -0.215), (rim_x_out - hw - 0.06, H + 0.12, 0.14))

    # Exact regional XY clamping bounds so ZERO cliff/rock/tree vertices ever intrude onto playable grid!
    NORTH_CLAMP = (-rim_x_out, +rim_x_out, +7.08, rim_yn_out)
    WEST_CLAMP  = (-rim_x_out, -10.08, -6.96, rim_yn_out)
    EAST_CLAMP  = (+10.08, +rim_x_out, -6.96, rim_yn_out)
    SOUTH_CLAMP = (-rim_x_out, +rim_x_out, -rim_ys_out, -7.08)

    # 2. Heavily Sculpted Multi-Tiered Displaced Stratified Sandstone Canyon Cliffs!
    # -- NORTH CANYON ESCARPMENT (tall craggy NW & NE waterfall peaks sweeping down to low center vista!) --
    north_crags = [
        # (cx, cy, sx, sy, z_top, tiers, yaw, seed, cap_h)
        (-11.35, +8.32, 1.85, 1.30, 1.24, 4, +9.0,  1001, 0.15),  # NW Waterfall High Bastion
        (-9.80,  +8.08, 2.05, 1.50, 0.98, 4, -6.0,  1002, 0.12),
        (-8.20,  +8.04, 2.25, 1.62, 0.90, 4, +5.0,  1003, 0.10),  # NW Afrofuturist Fin-Spire Crest
        (-6.45,  +7.94, 2.10, 1.52, 0.76, 3, -8.0,  1004, 0.09),
        (-4.95,  +7.96, 2.05, 1.50, 0.64, 3, +6.0,  1005, 0.07),  # NW Acacia Terrace
        (-3.40,  +7.78, 1.85, 1.26, 0.42, 3, -7.0,  1006, 0.00),
        # Low open weathered sandstone sill framing North Royal Avenue vista
        (-1.80,  +7.60, 2.10, 0.98, 0.21, 2, +4.0,  1007, 0.00),
        ( 0.00,  +7.58, 2.25, 0.96, 0.16, 2,  0.0,  1008, 0.00),
        (+1.80,  +7.60, 2.10, 0.98, 0.21, 2, -4.0,  1009, 0.00),
        # NE Ridge rising symmetrically to NE Spire & NE Waterfall Bastion
        (+3.40,  +7.78, 1.85, 1.26, 0.44, 3, +7.0,  1010, 0.00),
        (+5.05,  +7.96, 2.05, 1.50, 0.66, 3, -6.0,  1011, 0.07),  # NE Acacia Terrace
        (+6.55,  +7.94, 2.10, 1.52, 0.78, 3, +8.0,  1012, 0.09),
        (+8.20,  +8.04, 2.25, 1.62, 0.90, 4, -5.0,  1013, 0.10),  # NE Afrofuturist Fin-Spire Crest
        (+9.80,  +8.08, 2.05, 1.50, 1.00, 4, +6.0,  1014, 0.12),
        (+11.35, +8.32, 1.85, 1.30, 1.22, 4, -9.0,  1015, 0.15),  # NE Waterfall High Bastion
    ]
    for cx, cy, sx, sy, zt, ntiers, yaw, sd, ch in north_crags:
        bm_add_stratified_crag(
            bm_cliff, (cx, cy), sx, sy, -0.22, zt,
            tiers=ntiers, segs=12, rot_yaw=yaw, top_scale=0.72, overhang=0.09,
            crown_relief=0.045, seed=sd, clamped_bounds=NORTH_CLAMP,
        )
        if ch > 0.0:
            bm_add_stratified_crag(
                bm_cliff_cap, (cx, cy + 0.16), sx * 0.62, sy * 0.58, zt - 0.06, zt + ch,
                tiers=2, segs=10, rot_yaw=-yaw * 0.6, top_scale=0.74, overhang=0.06,
                crown_relief=0.030, seed=sd + 50, clamped_bounds=NORTH_CLAMP,
            )

    # -- WEST & EAST STRATIFIED CANYON WALLS (craggy layered escarpments with recessed waterfall coves!) --
    for side_s, clamp_b, sd_off in [(-1.0, WEST_CLAMP, 2000), (+1.0, EAST_CLAMP, 3000)]:
        flank_crags = [
            # (by, sy, z_top, x_center_abs, sx, tiers, yaw, cap_h)
            (+7.72, 1.50, 1.22, 11.62, 1.05, 4, +8.0,  0.14),  # High headwall behind NW/NE waterfall
            (+5.05, 1.85, 0.78, 11.18, 1.82, 3, -6.0,  0.08),  # Upper Acacia cliff terrace
            (+3.55, 1.95, 0.94, 11.20, 1.85, 4, +6.0,  0.11),
            (+2.15, 1.95, 0.92, 11.18, 1.86, 4, -5.0,  0.10),  # North Fin-Spire cliff bastion
            (+0.40, 2.15, 1.08, 11.24, 1.88, 4, +7.0,  0.13),  # Monumental central canyon peak
            (-1.15, 1.95, 0.92, 11.20, 1.85, 4, -6.0,  0.10),
            (-2.35, 1.85, 0.86, 11.18, 1.84, 4, +5.0,  0.09),  # South Fin-Spire cliff bastion
            (-3.95, 1.90, 0.68, 11.16, 1.78, 3, -7.0,  0.07),  # Lower Acacia cliff terrace
            (-5.82, 1.75, 0.84, 11.66, 0.98, 3, +6.0,  0.10),  # SW/SE Outer Waterfall Headwall Crag!
        ]
        for idx, (by_c, sy_c, zt, xa, sx_c, ntiers, yaw, ch) in enumerate(flank_crags):
            cx_c = side_s * xa
            bm_add_stratified_crag(
                bm_cliff, (cx_c, by_c), sx_c, sy_c, -0.22, zt,
                tiers=ntiers, segs=12, rot_yaw=yaw * side_s, top_scale=0.72, overhang=0.09,
                crown_relief=0.045, seed=sd_off + idx, clamped_bounds=clamp_b,
            )
            if ch > 0.0:
                bm_add_stratified_crag(
                    bm_cliff_cap, (cx_c + side_s * 0.16, by_c), sx_c * 0.58, sy_c * 0.60, zt - 0.06, zt + ch,
                    tiers=2, segs=10, rot_yaw=-yaw * side_s * 0.5, top_scale=0.74, overhang=0.06,
                    crown_relief=0.030, seed=sd_off + 50 + idx, clamped_bounds=clamp_b,
                )

    # Scattered fractured sandstone talus scree boulders along inner cliff toes (natural erosion transition!)
    talus_spots = [
        (-9.1, +7.26, 0.14, NORTH_CLAMP, 2401), (-6.8, +7.24, 0.16, NORTH_CLAMP, 2402),
        (-4.1, +7.22, 0.12, NORTH_CLAMP, 2403), (+4.1, +7.22, 0.12, NORTH_CLAMP, 2404),
        (+6.8, +7.24, 0.16, NORTH_CLAMP, 2405), (+9.1, +7.26, 0.14, NORTH_CLAMP, 2406),
        (-10.28, +3.9, 0.18, WEST_CLAMP, 2407), (-10.28, +0.9, 0.20, WEST_CLAMP, 2408),
        (-10.28, -2.9, 0.16, WEST_CLAMP, 2409), (+10.28, +3.9, 0.18, EAST_CLAMP, 2410),
        (+10.28, +0.9, 0.20, EAST_CLAMP, 2411), (+10.28, -2.9, 0.16, EAST_CLAMP, 2412),
    ]
    for tx_b, ty_b, tr_b, cl_b, sd in talus_spots:
        bm_add_boulder(bm_cliff, (tx_b, ty_b, tr_b * 0.42), (tr_b * 1.45, tr_b * 1.15, tr_b * 0.92), seed=sd, clamped_bounds=cl_b)

    # -- LOW SCULPTED STRATIFIED SOUTH FRONT CANYON LIP (by in [-7.84 .. -7.08], STRICTLY z <= 0.132m!) --
    south_crags = [
        (-11.05, 2.05, 0.124, +6.0, 4001),
        (-9.00,  2.30, 0.130, -5.0, 4002),
        (-6.70,  2.50, 0.122, +4.0, 4003),
        (-4.30,  2.45, 0.106, -4.0, 4004),
        (-1.95,  2.35, 0.088, +3.0, 4005),
        ( 0.00,  2.20, 0.076,  0.0, 4006),
        (+1.95,  2.35, 0.088, -3.0, 4007),
        (+4.30,  2.45, 0.106, +4.0, 4008),
        (+6.70,  2.50, 0.122, -4.0, 4009),
        (+9.00,  2.30, 0.130, +5.0, 4010),
        (+11.05, 2.05, 0.124, -6.0, 4011),
    ]
    for sx_c, sw_c, zt_s, yaw, sd in south_crags:
        bm_add_stratified_crag(
            bm_cliff, (sx_c, -7.47), sw_c, 0.72, -0.22, zt_s,
            tiers=2, segs=10, rot_yaw=yaw, top_scale=0.78, overhang=0.06,
            crown_relief=0.014, seed=sd, clamped_bounds=SOUTH_CLAMP, max_z=0.132,
        )

    # 3. Subtle Forked Jagged Glowing Violet Vibranium Rock Veins (`emission=1.45`!)
    # Threading horizontally along the dark sedimentary strata crevices of the canyon walls!
    north_cracks = [
        ((-9.6, +7.24, 0.44), (-8.0, +7.24, 0.56), (0, -1), 701),
        ((-7.4, +7.26, 0.34), (-5.8, +7.26, 0.44), (0, -1), 702),
        ((-4.6, +7.28, 0.24), (-3.3, +7.28, 0.30), (0, -1), 703),
        ((+3.3, +7.28, 0.30), (+4.6, +7.28, 0.24), (0, -1), 704),
        ((+5.8, +7.26, 0.44), (+7.4, +7.26, 0.34), (0, -1), 705),
        ((+8.0, +7.24, 0.56), (+9.6, +7.24, 0.44), (0, -1), 706),
    ]
    for p0, p1, nxy, sd in north_cracks:
        bm_add_jagged_vein_crack(bm_vein, p0, p1, nxy, amp_z=0.068, width=0.015, branch=True, seed=sd)

    for side_s, sd_b in [(-1.0, 720), (+1.0, 740)]:
        ix = side_s * 10.22
        nx = -side_s
        for (y0, z0_c), (y1, z1_c), k in [
            ((+4.4, 0.38), (+3.0, 0.50), 0),
            ((+1.8, 0.48), (+0.1, 0.60), 1),
            ((-0.9, 0.48), (-2.5, 0.36), 2),
            ((-3.2, 0.32), (-4.4, 0.24), 3),
        ]:
            bm_add_jagged_vein_crack(bm_vein, (ix, y0, z0_c), (ix, y1, z1_c), (nx, 0), amp_z=0.062, width=0.014, branch=True, seed=sd_b + k * 5)

    for (x0, x1, sd) in [(-9.4, -8.3, 761), (-7.0, -6.1, 762), (+6.1, +7.0, 763), (+8.3, +9.4, 764)]:
        bm_add_jagged_vein_crack(bm_vein, (x0, -7.72, 0.048), (x1, -7.72, 0.070), (0, -1), amp_z=0.012, width=0.010, branch=False, seed=sd)

    # 4. 4 Dramatic Corner Cascading Waterfalls & Deep Rock-Rimmed Turquoise Plunge Pools!
    def _build_corner_waterfall(top_pos, pool_pos, pool_rx, pool_ry, drop_dir_xy, clamp_b, seed=1):
        rng = random.Random(seed)
        tx, ty, tz = top_pos
        px, py = pool_pos
        dx, dy = drop_dir_xy
        d_len = max(1e-4, math.hypot(dx, dy))
        ux, uy = dx / d_len, dy / d_len
        vx, vy = -uy, ux

        # Irregular organic rock-rimmed cove plunge pool (NOT a uniform round cylinder!)
        segs_p = 14
        tmp_bed = bmesh.new()
        tmp_surf = bmesh.new()
        bed_bot, bed_top = [], []
        srf_bot, srf_top = [], []
        p_ang0 = rng.uniform(0, 6.28)
        for i in range(segs_p):
            a = 2.0 * math.pi * i / segs_p
            wob = 1.0 + 0.14 * math.sin(a * 2.0 + p_ang0) + 0.08 * math.cos(a * 3.0 - p_ang0)
            wx_o = px + math.cos(a) * pool_rx * wob
            wy_o = py + math.sin(a) * pool_ry * wob
            mnx, mxx, mny, mxy = clamp_b
            wx_o = max(mnx + 0.05, min(mxx - 0.05, wx_o))
            wy_o = max(mny + 0.05, min(mxy - 0.05, wy_o))
            bed_bot.append(tmp_bed.verts.new(Vector((wx_o, wy_o, -0.19))))
            bed_top.append(tmp_bed.verts.new(Vector((wx_o, wy_o, -0.15))))
            # Surface inset slightly inside rock rim & 14cm above bed -> ZERO Z-fighting!
            wx_s = px + (wx_o - px) * 0.94
            wy_s = py + (wy_o - py) * 0.94
            srf_bot.append(tmp_surf.verts.new(Vector((wx_s, wy_s, -0.036))))
            srf_top.append(tmp_surf.verts.new(Vector((wx_s, wy_s, -0.012))))
        for tmp_m, rb, rt, dst in [(tmp_bed, bed_bot, bed_top, bm_wbed), (tmp_surf, srf_bot, srf_top, bm_wpool)]:
            tmp_m.faces.new(list(reversed(rb)))
            tmp_m.faces.new(rt)
            for i in range(segs_p):
                ni = (i + 1) % segs_p
                tmp_m.faces.new((rb[i], rb[ni], rt[ni], rt[i]))
            bmesh.ops.recalc_face_normals(tmp_m, faces=tmp_m.faces)
            vm = [dst.verts.new(v.co) for v in tmp_m.verts]
            for f in tmp_m.faces:
                dst.faces.new([vm[v.index] for v in f.verts])
            tmp_m.free()

        # Upper turquoise feed pool perched inside the rocky waterfall cleft!
        bm_add_cyl(bm_wpool, (tx - ux * 0.14, ty - uy * 0.14, tz - 0.024), 0.34, 0.36, 0.036, segs=10)

        # Dark wet boulders & arched dark-emerald riverside fern tufts ringing the rocky plunge cove!
        for k in range(11):
            a = 2.0 * math.pi * k / 11.0 + rng.uniform(-0.14, 0.14)
            wob = 1.0 + 0.12 * math.sin(a * 2.0 + p_ang0)
            rx_k = px + math.cos(a) * (pool_rx * wob + 0.06)
            ry_k = py + math.sin(a) * (pool_ry * wob + 0.06)
            if abs(rx_k) < 10.18 and abs(ry_k) < 7.16:
                continue
            r_h = 0.092 if ry_k < -6.92 else rng.uniform(0.13, 0.25)
            bm_add_boulder(bm_wet_rock, (rx_k, ry_k, r_h * 0.42), (0.19, 0.16, r_h * 0.78), seed=seed + 30 + k, clamped_bounds=clamp_b)
            if k % 2 == 0 and ry_k > -6.88:
                bm_add_vcol_fern_rosette(
                    bm_foliage, fol_col, (rx_k - math.cos(a) * 0.04, ry_k - math.sin(a) * 0.04, r_h * 0.65),
                    scale=rng.uniform(0.95, 1.32), fronds=6, base_hex="#1f4419", seed=seed + 100 + k, clamped_bounds=clamp_b,
                )

        # Sculpted Curved Horizontally-Ribbed Cascading Turquoise Waterfall Sheet!
        w_half = 0.36
        thick = 0.046
        v_steps = 7
        u_cols = 7
        tmp_wf = bmesh.new()
        front_grid = []
        back_grid = []
        span_xy = math.hypot(px - tx, py - ty) * 0.78
        for i in range(v_steps + 1):
            t = i / float(v_steps)
            horiz = span_xy * (0.06 + 0.94 * t)
            cz = tz * (1.0 - (t ** 1.72)) + (-0.028) * (t ** 1.72)
            wh = w_half * (0.76 + 0.48 * t)
            frow, brow = [], []
            for j in range(u_cols + 1):
                s_u = -1.0 + 2.0 * (j / float(u_cols))
                # Sculpted vertical cascading water flutes/ribs + curved arch bow!
                flute = 0.022 * math.sin(j * 2.15 + seed) * math.sin(t * math.pi)
                bow = 0.032 * (1.0 - s_u * s_u)
                lat = s_u * wh
                cx_i = tx + ux * (horiz + bow + flute) + vx * lat
                cy_i = ty + uy * (horiz + bow + flute) + vy * lat
                frow.append(tmp_wf.verts.new(Vector((cx_i + ux * thick * 0.5, cy_i + uy * thick * 0.5, cz))))
                brow.append(tmp_wf.verts.new(Vector((cx_i - ux * thick * 0.5, cy_i - uy * thick * 0.5, cz))))
            front_grid.append(frow)
            back_grid.append(brow)

        for i in range(v_steps):
            for j in range(u_cols):
                tmp_wf.faces.new((front_grid[i][j], front_grid[i][j + 1], front_grid[i + 1][j + 1], front_grid[i + 1][j]))
                tmp_wf.faces.new((back_grid[i][j + 1], back_grid[i][j], back_grid[i + 1][j], back_grid[i + 1][j + 1]))
        # Stitch left, right, top, bottom edges
        for i in range(v_steps):
            tmp_wf.faces.new((back_grid[i][0], front_grid[i][0], front_grid[i + 1][0], back_grid[i + 1][0]))
            tmp_wf.faces.new((front_grid[i][-1], back_grid[i][-1], back_grid[i + 1][-1], front_grid[i + 1][-1]))
        for j in range(u_cols):
            tmp_wf.faces.new((back_grid[0][j], back_grid[0][j + 1], front_grid[0][j + 1], front_grid[0][j]))
            tmp_wf.faces.new((front_grid[-1][j], front_grid[-1][j + 1], back_grid[-1][j + 1], back_grid[-1][j]))
        bmesh.ops.recalc_face_normals(tmp_wf, faces=tmp_wf.faces)
        vmap = [bm_wfall.verts.new(v.co) for v in tmp_wf.verts]
        for f in tmp_wf.faces:
            bm_wfall.faces.new([vmap[v.index] for v in f.verts])
        tmp_wf.free()

        # 5 Curved Frothy White-Turquoise Foam Cascade Ribbons riding >= 20mm proud of waterfall face!
        for fi, sv_frac in enumerate((-0.74, -0.38, 0.0, +0.38, +0.74)):
            f_pts = []
            f_rads = []
            for i in range(v_steps + 1):
                t = i / float(v_steps)
                horiz = span_xy * (0.06 + 0.94 * t) + thick * 0.5 + 0.028
                bow = 0.032 * (1.0 - sv_frac * sv_frac)
                cz = tz * (1.0 - (t ** 1.72)) + (-0.012) * (t ** 1.72)
                wh = w_half * (0.76 + 0.48 * t)
                lat = sv_frac * wh
                f_pts.append((tx + ux * (horiz + bow) + vx * lat, ty + uy * (horiz + bow) + vy * lat, cz))
                f_rads.append(0.024 * (0.85 + 0.35 * t) * (1.12 if fi == 2 else 0.88))
            bm_add_tube(bm_wfoam, f_pts, f_rads, segs=4, cap_ends=True)

        # Foamy lip crest + bubbling splash-foam halo & mist billows exploding across the plunge pool!
        imp_x = tx + ux * span_xy
        imp_y = ty + uy * span_xy
        bm_add_boulder(bm_wfoam, (tx + ux * 0.05, ty + uy * 0.05, tz + 0.012), (0.32, 0.18, 0.058), seed=seed + 70, clamped_bounds=clamp_b)
        bm_add_torus(bm_wfoam, (imp_x, imp_y, 0.010), 0.32, 0.26, 0.044, major_seg=14, minor_seg=5)
        bm_add_torus(bm_wfoam, (imp_x + ux * 0.08, imp_y + uy * 0.08, 0.004), 0.48, 0.40, 0.020, major_seg=14, minor_seg=4)
        for k in range(6):
            a = k * (2.0 * math.pi / 6.0) + 0.25
            bm_add_boulder(
                bm_wfoam,
                (imp_x + math.cos(a) * 0.22, imp_y + math.sin(a) * 0.18, 0.055),
                (0.12, 0.10, 0.068), seed=seed + 80 + k, clamped_bounds=clamp_b,
            )

    # All 4 Corner Waterfalls pour INWARD from carved sandstone clefts into turquoise plunge coves!
    _build_corner_waterfall((-11.42, +7.82, 1.14), (-10.88, +6.62), 0.72, 0.70, (+0.48, -1.0), WEST_CLAMP, seed=510)
    _build_corner_waterfall((+11.42, +7.82, 1.12), (+10.88, +6.62), 0.72, 0.70, (-0.48, -1.0), EAST_CLAMP, seed=520)
    _build_corner_waterfall((-11.48, -5.72, 0.78), (-10.76, -6.16), 0.68, 0.64, (+1.0, -0.50), WEST_CLAMP, seed=530)
    _build_corner_waterfall((+11.48, -5.72, 0.76), (+10.76, -6.16), 0.68, 0.64, (-1.0, -0.50), EAST_CLAMP, seed=540)

    # 5. 8 REALISTIC BRANCHING WAKANDAN SAVANNA ACACIA TREES (ZERO GREEN BLOBS!)
    def _build_acacia_tree(cx, cy, z_base, outward_dir, clamp_b, scale=1.0, seed=1):
        """
        Natural twisting African Savanna Acacia Tree matching the concept art 100%:
          - Gnarled dark-umber root buttresses + twisting tapered trunk (`#3d281a`)
          - Splits cleanly into 4-5 angled spreading primary branches + secondary Y-forks!
          - Crowned by 15-18 broad, flat-topped, irregularly layered multi-cluster
            organic leaf tufts in varied natural savanna olive & deep forest greens
            (`#25401b`, `#335726`, `#456e2d`) with baked botanical AO!
        """
        rng = random.Random(seed)
        s = scale
        ox, oy = outward_dir
        px_o, py_o = -oy, ox
        mnx, mxx, mny, mxy = clamp_b

        def _cl_pt(v):
            return Vector((max(mnx + 0.09, min(mxx - 0.09, v.x)), max(mny + 0.09, min(mxy - 0.09, v.y)), v.z))

        # 3 Gnarled root buttresses gripping the sandstone cliff terrace
        for rk in range(3):
            ra = math.radians(rk * 120.0 + rng.uniform(-22, 22))
            rp0 = _cl_pt(Vector((cx + math.cos(ra) * 0.16 * s, cy + math.sin(ra) * 0.16 * s, z_base - 0.07)))
            rp1 = _cl_pt(Vector((cx + math.cos(ra) * 0.06 * s, cy + math.sin(ra) * 0.06 * s, z_base + 0.08 * s)))
            bm_add_tube(bm_bark, [rp0, rp1], [0.032 * s, 0.044 * s], segs=5, cap_ends=True)

        # Twisting gnarled dark-umber trunk leaning organically outward
        twist = rng.uniform(-0.07, 0.07) * s
        trunk_pts = [
            _cl_pt(Vector((cx, cy, z_base - 0.06))),
            _cl_pt(Vector((cx + ox * 0.04 * s + px_o * twist, cy + oy * 0.04 * s + py_o * twist, z_base + 0.18 * s))),
            _cl_pt(Vector((cx + ox * 0.12 * s - px_o * twist * 0.6, cy + oy * 0.12 * s - py_o * twist * 0.6, z_base + 0.38 * s))),
            _cl_pt(Vector((cx + ox * 0.16 * s, cy + oy * 0.16 * s, z_base + 0.54 * s))),
        ]
        bm_add_tube(bm_bark, trunk_pts, [0.076 * s, 0.058 * s, 0.044 * s, 0.034 * s], segs=6, cap_ends=True)

        fork_p = trunk_pts[-1]
        savanna_greens = ["#25401b", "#2f5022", "#335726", "#3d6329", "#456e2d"]

        # 5 Angled Spreading Primary Branches + Secondary Y-Fork Sub-Twigs!
        canopy_nodes = []
        n_branches = 5
        for k in range(n_branches):
            ang = math.radians(k * (360.0 / n_branches) + rng.uniform(-18, 18))
            dx_b, dy_b = math.cos(ang), math.sin(ang)
            inward_dot = -(dx_b * ox + dy_b * oy)
            reach = (0.30 if inward_dot > 0.30 else 0.50) * s * rng.uniform(0.88, 1.10)
            dh = rng.uniform(0.18, 0.25) * s
            # Gently arched gnarled branch curve
            mid_p = _cl_pt(fork_p + Vector((dx_b * reach * 0.52, dy_b * reach * 0.52, dh * 0.62)))
            tip_p = _cl_pt(fork_p + Vector((dx_b * reach, dy_b * reach, dh)))
            bm_add_tube(bm_bark, [fork_p, mid_p, tip_p], [0.028 * s, 0.020 * s, 0.012 * s], segs=5, cap_ends=True)
            canopy_nodes.append((tip_p, 1.0))

            # Secondary Y-fork twig splitting off mid-branch for authentic sprawling umbrella structure!
            if k % 2 == 0 or reach > 0.40 * s:
                side_ang = ang + (0.48 if (k % 2 == 0) else -0.48)
                sub_reach = reach * 0.56
                sub_tip = _cl_pt(mid_p + Vector((math.cos(side_ang) * sub_reach, math.sin(side_ang) * sub_reach, rng.uniform(0.08, 0.14) * s)))
                bm_add_tube(bm_bark, [mid_p, sub_tip], [0.017 * s, 0.010 * s], segs=4, cap_ends=True)
                canopy_nodes.append((sub_tip, 0.85))

        # Broad Flat-Topped Irregularly Layered Multi-Cluster Umbrella Foliage Canopy (16+ tufts per tree!)
        # Central crown clusters bridging branch tops
        top_z_base = fork_p.z + 0.23 * s
        for ci in range(4):
            ca = math.radians(ci * 90.0 + rng.uniform(-25, 25))
            cr = rng.uniform(0.06, 0.18) * s
            cp = _cl_pt(Vector((fork_p.x + math.cos(ca) * cr, fork_p.y + math.sin(ca) * cr, top_z_base + rng.uniform(-0.015, 0.045) * s)))
            col_h = savanna_greens[2 + (ci % 3)]
            bm_add_vcol_leaf_tuft(
                bm_foliage, fol_col, (cp.x, cp.y, cp.z),
                rx=rng.uniform(0.20, 0.27) * s, ry=rng.uniform(0.18, 0.25) * s, rz=rng.uniform(0.062, 0.088) * s,
                base_hex=col_h, seed=seed * 31 + ci, clamped_bounds=clamp_b,
            )

        # Layered outer & mid leaf-tuft clusters perched over EVERY branch & sub-fork tip!
        for ni, (node_p, w_sc) in enumerate(canopy_nodes):
            # Lower shaded leaf cushion hugging branch fork
            bm_add_vcol_leaf_tuft(
                bm_foliage, fol_col, (node_p.x, node_p.y, node_p.z + 0.015 * s),
                rx=rng.uniform(0.18, 0.25) * s * w_sc, ry=rng.uniform(0.16, 0.23) * s * w_sc, rz=rng.uniform(0.052, 0.072) * s,
                base_hex=savanna_greens[ni % 2], seed=seed * 53 + ni * 7, clamped_bounds=clamp_b,
            )
            # Upper sunlit slightly offset olive crown tuft (flat-topped layered savanna silhouette!)
            off_a = rng.uniform(0, 6.28)
            up_p = _cl_pt(Vector((node_p.x + math.cos(off_a) * 0.07 * s, node_p.y + math.sin(off_a) * 0.07 * s, node_p.z + 0.052 * s)))
            bm_add_vcol_leaf_tuft(
                bm_foliage, fol_col, (up_p.x, up_p.y, up_p.z),
                rx=rng.uniform(0.15, 0.22) * s * w_sc, ry=rng.uniform(0.14, 0.20) * s * w_sc, rz=rng.uniform(0.048, 0.068) * s,
                base_hex=savanna_greens[2 + (ni % 3)], seed=seed * 71 + ni * 11, clamped_bounds=clamp_b,
            )

    # 8 Natural Twisting Savanna Acacia Trees perched organically along the canyon rim terraces!
    acacia_defs = [
        (-11.20, +5.05, 0.78, (-1.0,  0.0), WEST_CLAMP,  1.12, 601),  # 1. NW Upper Cliff Terrace
        (-9.65,  +8.15, 0.98, ( 0.0, +1.0), NORTH_CLAMP, 1.02, 602),  # 2. NW Waterfall Crest Acacia
        (-4.95,  +8.02, 0.64, ( 0.0, +1.0), NORTH_CLAMP, 1.15, 603),  # 3. North-West Ridge Terrace
        (+5.05,  +8.02, 0.66, ( 0.0, +1.0), NORTH_CLAMP, 1.15, 604),  # 4. North-East Ridge Terrace
        (+9.65,  +8.15, 1.00, ( 0.0, +1.0), NORTH_CLAMP, 1.02, 605),  # 5. NE Waterfall Crest Acacia
        (+11.20, +5.05, 0.78, (+1.0,  0.0), EAST_CLAMP,  1.12, 606),  # 6. NE Upper Cliff Terrace
        (-11.18, -3.95, 0.68, (-1.0,  0.0), WEST_CLAMP,  1.10, 607),  # 7. SW Canyon Cliff Terrace
        (+11.18, -3.95, 0.68, (+1.0,  0.0), EAST_CLAMP,  1.10, 608),  # 8. SE Canyon Cliff Terrace
    ]
    for ax, ay, az, odir, cl_b, asc, asd in acacia_defs:
        _build_acacia_tree(ax, ay, az, outward_dir=odir, clamp_b=cl_b, scale=asc, seed=asd)

    # 6. 6 Sleek Tapered Dark-Bronze & Antique-Gold Afrofuturist Wakandan Fin-Spires!
    def _build_afrofuturist_fin_spire(cx, cy, z_base, height=1.48, yaw_deg=0.0):
        """
        Sleek architectural Afrofuturist Wakandan perimeter fin-spire matching the
        concept art 100%: twin curved obsidian/dark-bronze crescent blades framing
        a slender antique-gold vertical central core over a stepped bronze plinth!
        """
        rm = rot_deg(0.0, 0.0, yaw_deg)

        def lp(lx, ly, lz):
            return Vector((cx, cy, z_base)) + rm @ Vector((lx, ly, lz))

        # Stepped dark-bronze pedestal + antique-gold collar ring
        bm_add_cyl(bm_spire_dark, (cx, cy, z_base + 0.025), 0.31, 0.25, 0.14, segs=8)
        bm_add_cyl(bm_spire_gold, (cx, cy, z_base + 0.105), 0.26, 0.24, 0.028, segs=8)

        # Twin curved outer obsidian-bronze crescent fin-blades framing a vertical central slot!
        fin_levels = [
            # (t_h, inner_x, outer_x, half_y)
            (0.06, 0.048, 0.220, 0.135),
            (0.22, 0.056, 0.250, 0.150),
            (0.45, 0.052, 0.222, 0.132),
            (0.68, 0.040, 0.165, 0.100),
            (0.86, 0.022, 0.092, 0.056),
            (1.00, 0.004, 0.020, 0.016),
        ]
        for sx in (-1.0, 1.0):
            tmp_f = bmesh.new()
            vrings = []
            for t_h, x_in, x_out, hy_w in fin_levels:
                lz = t_h * height
                xm = (x_in + x_out) * 0.5
                prof = [
                    (sx * x_in,  -hy_w * 0.65, lz),
                    (sx * xm,    -hy_w,        lz),
                    (sx * x_out,  0.0,         lz),
                    (sx * xm,    +hy_w,        lz),
                    (sx * x_in,  +hy_w * 0.65, lz),
                ]
                if sx < 0:
                    prof = list(reversed(prof))
                vrings.append([tmp_f.verts.new(lp(*p)) for p in prof])
            tmp_f.faces.new(list(reversed(vrings[0])))
            tmp_f.faces.new(vrings[-1])
            for ri in range(len(vrings) - 1):
                ra, rb = vrings[ri], vrings[ri + 1]
                for k in range(5):
                    nk = (k + 1) % 5
                    tmp_f.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            bmesh.ops.recalc_face_normals(tmp_f, faces=tmp_f.faces)
            vm = [bm_spire_dark.verts.new(v.co) for v in tmp_f.verts]
            for f in tmp_f.faces:
                bm_spire_dark.faces.new([vm[v.index] for v in f.verts])
            tmp_f.free()

            # Sleek gleaming antique-gold outer curved trim spine + inner slot edge highlight!
            outer_pts = [lp(sx * (x_out + 0.016), 0.0, t_h * height) for t_h, _, x_out, _ in fin_levels]
            bm_add_tube(bm_spire_gold, outer_pts, [0.024, 0.028, 0.024, 0.018, 0.014, 0.008], segs=4, cap_ends=True)

            inner_pts = [lp(sx * (x_in - 0.006), 0.0, t_h * height) for t_h, x_in, _, _ in fin_levels[:-1]]
            bm_add_tube(bm_spire_gold, inner_pts, [0.012, 0.013, 0.012, 0.010, 0.008], segs=4, cap_ends=True)

        # Slender antique-gold central vertical blade-core standing tall inside the twin obsidian fins!
        core_pts = [
            lp(0.0, 0.0, 0.06 * height),
            lp(0.0, 0.0, 0.35 * height),
            lp(0.0, 0.0, 0.68 * height),
            lp(0.0, 0.0, 0.94 * height),
            lp(0.0, 0.0, 1.03 * height),
        ]
        bm_add_tube(bm_spire_gold, core_pts, [0.038, 0.036, 0.028, 0.016, 0.006], segs=6, cap_ends=True)

    spire_defs = [
        (-8.20,  +8.08, 0.90, 1.48,  18.0),  # 1. North-NW Peak
        (+8.20,  +8.08, 0.90, 1.48, -18.0),  # 2. North-NE Peak
        (-11.24, +2.15, 0.92, 1.44,  90.0),  # 3. West-North Cliff Bastion
        (-11.24, -2.35, 0.86, 1.36,  90.0),  # 4. West-South Cliff Bastion
        (+11.24, +2.15, 0.92, 1.44, -90.0),  # 5. East-North Cliff Bastion
        (+11.24, -2.35, 0.86, 1.36, -90.0),  # 6. East-South Cliff Bastion
    ]
    for sx, sy, sz, sh, syaw in spire_defs:
        _build_afrofuturist_fin_spire(sx, sy, sz, height=sh, yaw_deg=syaw)

    # 7. Arched Dark-Emerald Cliffside Fern Rosettes & Low Natural Savanna Moss Clusters!
    fern_spots = [
        (-10.52, +7.26, 0.22, 1.25, WEST_CLAMP,  1201),
        (-10.46, +5.75, 0.28, 1.30, WEST_CLAMP,  1202),
        (+10.52, +7.26, 0.22, 1.25, EAST_CLAMP,  1203),
        (+10.46, +5.75, 0.28, 1.30, EAST_CLAMP,  1204),
        (-10.48, -5.18, 0.24, 1.22, WEST_CLAMP,  1205),
        (+10.48, -5.18, 0.24, 1.22, EAST_CLAMP,  1206),
        (-6.75,  +7.42, 0.72, 1.20, NORTH_CLAMP, 1207),
        (+6.75,  +7.42, 0.72, 1.20, NORTH_CLAMP, 1208),
        (-3.85,  +7.36, 0.42, 1.15, NORTH_CLAMP, 1209),
        (+3.85,  +7.36, 0.42, 1.15, NORTH_CLAMP, 1210),
        (-10.45, +0.42, 0.96, 1.18, WEST_CLAMP,  1211),
        (+10.45, +0.42, 0.96, 1.18, EAST_CLAMP,  1212),
        (-10.42, +3.35, 0.84, 1.10, WEST_CLAMP,  1213),
        (-10.42, -0.90, 0.84, 1.10, WEST_CLAMP,  1214),
        (+10.42, +3.35, 0.84, 1.10, EAST_CLAMP,  1215),
        (+10.42, -0.90, 0.84, 1.10, EAST_CLAMP,  1216),
    ]
    for bx_s, by_s, bz_s, fsc, cl_b, sd in fern_spots:
        bm_add_vcol_fern_rosette(bm_foliage, fol_col, (bx_s, by_s, bz_s), scale=fsc, fronds=6, base_hex="#26471d", seed=sd, clamped_bounds=cl_b)
        bm_add_vcol_leaf_tuft(bm_foliage, fol_col, (bx_s + 0.08, by_s - 0.05, bz_s + 0.05), 0.14 * fsc, 0.12 * fsc, 0.065 * fsc, "#335726", seed=sd + 9, clamped_bounds=cl_b)

    # Low savanna grass tufts strictly <= 0.132m along the South front rocky lip
    for idx, (gx_p, gy_p, gz_p) in enumerate([
        (-9.6, -7.26, 0.05), (-6.2, -7.26, 0.05), (-3.1, -7.26, 0.04),
        (+3.1, -7.26, 0.04), (+6.2, -7.26, 0.05), (+9.6, -7.26, 0.05),
    ]):
        bm_add_vcol_fern_rosette(bm_foliage, fol_col, (gx_p, gy_p, gz_p), scale=0.60, fronds=5, base_hex="#335726", seed=1300 + idx, clamped_bounds=SOUTH_CLAMP, max_z=0.130)

    return [o for o in [
        finish_bm("Rim_BasaltTray", bm_tray, mats["tray_pbr"], box_uv_ao=2.4, ground_z=SLAB_BOT_Z, ao_range=0.16, ao_dark=0.28, tint_srgb=(0.24, 0.25, 0.30)),
        finish_bm("Rim_TerracottaCliffs", bm_cliff, mats["cliff_pbr"], box_uv_ao=2.4, ground_z=0.0, ao_range=0.45, ao_dark=0.38, underside_dark=0.32, top_lift=0.09),
        finish_bm("Rim_TerracottaCaps", bm_cliff_cap, mats["cliff_pbr"], box_uv_ao=2.2, ground_z=0.40, ao_range=0.30, ao_dark=0.28, underside_dark=0.26, top_lift=0.12, tint_srgb=(1.08, 0.96, 0.86)),
        finish_bm("Rim_WetPoolRocks", bm_wet_rock, mats["cliff_pbr"], box_uv_ao=1.8, ground_z=-0.12, ao_range=0.26, ao_dark=0.40, tint_srgb=(0.64, 0.56, 0.50)),
        finish_bm("Rim_VibraniumVeins", bm_vein, mats["vib_vein"]),
        finish_bm("Rim_WaterBeds", bm_wbed, mats["water_bed"]),
        finish_bm("Rim_WaterPools", bm_wpool, mats["water_pool"], smooth=True),
        finish_bm("Rim_Waterfalls", bm_wfall, mats["water_fall"], smooth=True),
        finish_bm("Rim_WaterFoam", bm_wfoam, mats["water_foam"], smooth=True),
        finish_bm("Rim_AcaciaTrunks", bm_bark, mats["vcol_bark"], smooth=True, bake_ao_hex="#3d281a", ground_z=0.58, ao_range=0.38, ao_dark=0.36),
        finish_bm("Rim_AcaciaFoliage", bm_foliage, mats["vcol_foliage"]),
        finish_bm("Rim_SpiresObsidian", bm_spire_dark, mats["vcol_spire_dark"], bake_ao_hex="#232024", ground_z=0.80, ao_range=0.35, ao_dark=0.34, top_lift=0.14),
        finish_bm("Rim_SpiresGold", bm_spire_gold, mats["vcol_gold"], bake_ao_hex="#cfa040", ground_z=0.80, ao_range=0.30, ao_dark=0.28, top_lift=0.14),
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
            "Mesa_Stair",
            "Mesa_Combat",
            "Mesa_Brazier",
            "Mesa_Flame",
            "Mesa_Vibranium",
            "Ridge",
            "Talon_",
            "Obelisks_",
            "Cover_",
            "Rim_Basalt",
            "Rim_Spires",
            "Rim_Water",
            "Rim_Vibranium",
        ),
        mobile_max_verts=19500,
    )

    mob_json = os.path.join(mobile_dir, "diorama_wakanda.json")
    with open(mob_json, "r", encoding="utf-8") as mf:
        md = json.load(mf)
    print(f"[WAKANDA MOBILE] vCount={md['vCount']} (<62000 Uint16-safe), tCount={md['tCount']}")
    assert md["vCount"] < 62000, f"Mobile vertex count {md['vCount']} exceeds 62,000 Uint16-safe limit!"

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
