"""
HERO-TABLETOP — Full-3D Sculpted & Full-PBR-Textured Diorama Board:
                WAKANDA CITADEL BASIN (20x14) — v4 Concept-Art Exact Edition

Museum-grade sunlit Afrofuturist Vibranium Valley tabletop diorama aligned
100.000% to the 20x14 tactical square grid (TILE_SIZE = 1.0, ELEV_H = 0.45,
WALK_EPS = 0.008, SLAB_BOT_Z = -0.380) and sculpted piece-for-piece to the
approved Wakanda Citadel Basin concept art:

  1. GRAND TWO-TIERED CENTRAL WARRIOR'S MESA (Tier 1 + Tier 2):
     - Tier 1 Rocky Ring (12 tiles: x=8..11, y=5..8 minus 2x2 core, z=0.442)
       wrapped in organically sculpted stratified terracotta sedimentary cliffs
       (`shared_wakanda_cliff` PBR + baked AO), crackling glowing violet Vibranium
       rock fissures (`#a855f7`, em=1.45), emerald cliff tufts, and 4 wide carved
       sandstone staircases descending N, S, E, W to the basin floor.
     - Tier 2 Upper Summit Dais (4 tiles: (9,6),(10,6),(9,7),(10,7), z=0.892)
       wrapped in its own stratified terracotta cliff ring & violet veins, linked
       to Tier 1 by wide North & South carved sandstone staircases, and crowned
       along its outer summit edge (`r >= 0.44m` clear!) by the obsidian-gold
       combat medallion, 2 glowing bronze fire braziers on South summit corners,
       and 2 tall sentinel obsidian rune-obelisks on North summit corners.
  2. BOUNDARY-FLUSH TWO-TIERED WEST & EAST CANYON CLIFF TERRACES (x=0..2 & x=17..19):
     - Flush against the West (`bx=-10.0`) and East (`bx=+10.0`) boundaries with
       ZERO gap! Tier-2 upper rims (`x=0` & `x=19`, `y=5..8`, z=0.892) step down
       via carved sandstone staircases (`(1,5)` West & `(18,8)` East) to Tier-1
       terraces (`x=0..2` & `x=17..19`, z=0.442), descending to the basin floor
       via wide grand staircases at `(3,6)` West & `(16,7)` East.
     - Outer cliff rims (`|bx| > 10.015`) rise seamlessly into layered terracotta
       canyon escarpments crowned by 6 tapered gilded-bronze & obsidian Afrofuturist
       fin-spires and 8 branching flat-topped African savanna acacia trees.
  3. 4 DRAMATIC CORNER WATERFALL COVES + 2 MID-SIDE CLIFF CASCADES & OPEN N/S PLAZAS:
     - Central North (`x=4..15, y=0`) and South (`x=4..15, y=13`) entrances stay
       OPEN & LOW cleanly atop the sleek matte-black collector display plinth.
     - Dramatic stepped terracotta waterfall coves in ALL 4 CORNERS (NW, NE, SW, SE)
       PLUS 2 mid-side cliff cascades (mid-West near `(0,3)` & mid-East near `(19,10)`),
       with curved fluted translucent aqua waterfalls, frothy white foam ribbons,
       glossy emerald-turquoise plunge pools, wet dark boulders & riverside ferns.
  4. HERO BLOCKING LANDMARKS (12 tiles, strictly <= 0.48m half-extent):
     - 2 Sculpted Royal Talon Hover-Skiffs (`(6,2)` NW & `(13,11)` SE) over dark
       slate & gold pads with glowing purple repulsor rings, sleek ovoid metallic
       gunmetal hulls, twin forward-swept curved mandibles framing open front forks,
       glossy dark canopy visors, and rear dorsal fins.
     - 2 Dramatic Glowing Amethyst Vibranium Crystal Formations (`(4,9)` SW &
       `(15,4)` NE) bursting ~0.85m high out of weathered grey boulders & grass tufts.
     - 8 Substantial Obsidian Wakandan Rune Obelisks (`(6,5),(13,8),(6,8),(13,5),
       (9,2),(10,11),(13,2),(6,11)`) with stepped stone plinths, gold collars, and
       vivid electric-violet rune columns on all 4 faces.
  5. 16 HINDERING COVER TILES (`z <= 0.34m`, center `r >= 0.28m` clear):
     - 4 Glowing Bronze Tribal Fire Braziers flanking the Central Mesa corners:
       `(7,5),(12,5),(7,8),(12,8)`.
     - 12 Carved Warm-Sandstone Wakandan Chevron Dwarf Cover Walls:
       `(4,5),(5,6),(5,9),(4,11),(8,10),(11,3),(14,4),(15,8),(14,8),(15,2),(7,4),(12,9)`.

Outputs:
  - D:\\heroclix\\public\\models\\diorama_wakanda.glb  (Draco-optimized!)
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_wakanda.json (Uint16-safe < 58,000 verts)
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
# Exact 20x14 Tactical Grid Contract (synced with src/game/map.ts -> wakanda_basin)
# ---------------------------------------------------------------------------
W = 20
H = 14
TEX_DIR = os.path.join(SCRIPT_DIR, "diorama_tex")

# TIER 2 (elev=2, walkable top elev_z(2) = 0.892, 12 tiles)
MESA_T2_TILES = {(9, 6), (10, 6), (9, 7), (10, 7)}
WEST_T2_TILES = {(0, 5), (0, 6), (0, 7), (0, 8)}
EAST_T2_TILES = {(19, 5), (19, 6), (19, 7), (19, 8)}
ELEV2_TILES = MESA_T2_TILES | WEST_T2_TILES | EAST_T2_TILES

# TIER 1 (elev=1, walkable top elev_z(1) = 0.442, 32 tiles)
MESA_T1_TILES = {
    (8, 5), (9, 5), (10, 5), (11, 5),
    (8, 6), (11, 6), (8, 7), (11, 7),
    (8, 8), (9, 8), (10, 8), (11, 8),
}
WEST_T1_TILES = {
    (0, 4), (0, 9),
    (1, 4), (1, 5), (1, 6), (1, 7), (1, 8), (1, 9),
    (2, 5), (2, 6),
}
EAST_T1_TILES = {
    (19, 4), (19, 9),
    (18, 4), (18, 5), (18, 6), (18, 7), (18, 8), (18, 9),
    (17, 7), (17, 8),
}
ELEV1_TILES = MESA_T1_TILES | WEST_T1_TILES | EAST_T1_TILES
ALL_ELEV_TILES = ELEV1_TILES | ELEV2_TILES

# BLOCKING TILES (12 tiles)
TALON_TILES = [(6, 2), (13, 11)]
CRYSTAL_BLOCK_TILES = [(4, 9), (15, 4)]
OBELISK_TILES = [
    (6, 5), (13, 8), (6, 8), (13, 5),
    (9, 2), (10, 11), (13, 2), (6, 11),
]
BLOCKING_TILES = set(TALON_TILES) | set(CRYSTAL_BLOCK_TILES) | set(OBELISK_TILES)

# HINDERING COVER TILES (16 tiles)
HIND_BRAZIER_TILES = [(7, 5), (12, 5), (7, 8), (12, 8)]
HIND_WALL_TILES = [
    (4, 5), (5, 6), (5, 9), (4, 11), (8, 10), (11, 3),
    (14, 4), (15, 8), (14, 8), (15, 2), (7, 4), (12, 9),
]
HINDERING_TILES = HIND_BRAZIER_TILES + HIND_WALL_TILES

assert len(ELEV2_TILES) == 12
assert len(ELEV1_TILES) == 32
assert len(BLOCKING_TILES) == 12
assert len(set(HINDERING_TILES)) == 16
assert not (ELEV1_TILES & ELEV2_TILES)
assert not (ALL_ELEV_TILES & BLOCKING_TILES)
assert not (ALL_ELEV_TILES & set(HINDERING_TILES))
assert not (BLOCKING_TILES & set(HINDERING_TILES))
for _gx, _gy in ALL_ELEV_TILES | BLOCKING_TILES | set(HINDERING_TILES):
    assert 0 <= _gx < W and 0 <= _gy < H


# ---------------------------------------------------------------------------
# Sculpting & Architectural BMesh Primitives (Verified Outward Normals + AO!)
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
        rb = radius * (0.86 + 0.22 * ((i * 3) % 2))
        rm_r = radius * (0.76 + 0.18 * ((i + 1) % 2))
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
    segs=10,
    rot_yaw=0.0,
    top_scale=0.70,
    overhang=0.09,
    crown_relief=0.042,
    seed=1,
    clamped_bounds=None,
    max_z=None,
):
    """
    Organically sculpted multi-tiered, displaced sedimentary red-ochre sandstone crag:
      - Angular super-elliptical fractured perimeter with geological noise
      - Horizontal bedding planes with undercut erosion seams & jutting rock overhangs
      - Weathered uneven fractured plateau crown
      - Exact XY + Z safety clamping so ZERO vertices encroach on playable tiles!
    """
    rng = random.Random(seed)
    hx, hy = sx * 0.5, sy * 0.5
    cx, cy = center[0], center[1]
    rm = rot_deg(0.0, 0.0, rot_yaw)

    p1 = rng.uniform(0.0, 6.283)
    p2 = rng.uniform(0.0, 6.283)
    p3 = rng.uniform(0.0, 6.283)

    base_profile = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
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

    h_tot = max(0.08, z_top - z_bot)
    ring_defs = [(0.0, 1.04, 0.0)]
    for ti in range(tiers):
        f0 = ti / float(tiers)
        f1 = (ti + 1) / float(tiers)
        sc_lo = 1.0 * (1.0 - f0) + top_scale * f0
        sc_hi = 1.0 * (1.0 - f1) + top_scale * f1
        if ti > 0:
            ring_defs.append((f0 + 0.03 * (f1 - f0), sc_lo * 0.90, 0.015))
        ring_defs.append((f0 + 0.58 * (f1 - f0), sc_lo * (1.0 + overhang), 0.022))
        ring_defs.append((f1, sc_hi * (1.02 if ti < tiers - 1 else 0.96), 0.020))

    tmp = bmesh.new()
    vrings = []
    for ri, (fz, sc_ring, z_jit) in enumerate(ring_defs):
        z_lvl = z_bot + fz * h_tot
        drift_x = rng.uniform(-0.042, 0.042) * sx * fz
        drift_y = rng.uniform(-0.042, 0.042) * sy * fz
        ring = []
        for px0, py0 in base_profile:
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

    tmp.faces.new(list(reversed(vrings[0])))
    for ri in range(len(vrings) - 1):
        ra, rb = vrings[ri], vrings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            tmp.faces.new((ra[i], ra[ni], rb[ni], rb[i]))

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


def bm_add_jagged_vein_crack(bm, p0, p1, normal_xy, amp_z=0.055, width=0.012, branch=True, seed=1):
    """Crackling horizontal forked geological Vibranium rock fissure nestled into cliff strata."""
    rng = random.Random(seed)
    v0, v1 = Vector(p0), Vector(p1)
    nx, ny = normal_xy
    n_segs = 5
    pts = []
    rads = []
    for i in range(n_segs + 1):
        t = i / float(n_segs)
        p = v0.lerp(v1, t)
        w = width * (0.28 + 0.72 * math.sin(t * math.pi))
        if 0 < i < n_segs:
            p.z += rng.uniform(-amp_z, amp_z)
            p.x += nx * rng.uniform(-0.004, 0.007)
            p.y += ny * rng.uniform(-0.004, 0.007)
        pts.append(p)
        rads.append(w)
    bm_add_tube(bm, pts, rads, segs=4, cap_ends=True)

    if branch and (v1 - v0).length > 0.34:
        mid_p = pts[2]
        tang = (v1 - v0).normalized()
        s_z = 1.0 if (seed % 2 == 0) else -1.0
        b1 = mid_p + tang * 0.13 + Vector((nx * 0.004, ny * 0.004, s_z * amp_z * 1.05))
        b2 = b1 + tang * 0.15 + Vector((nx * 0.003, ny * 0.003, s_z * amp_z * 0.60))
        bm_add_tube(bm, [mid_p, b1, b2], [width * 0.72, width * 0.48, width * 0.22], segs=4, cap_ends=True)


def bm_add_torus(bm, center, rx, ry, minor_r, rot_mat3=None, major_seg=18, minor_seg=5):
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
    """Organic ruffled flat-topped acacia leaf cluster with per-loop botanical shading."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=1.0)
    cx, cy, cz = center
    br, bg, bb = hex_to_srgb(base_hex)
    for v in tmp.verts:
        k = 0.80 + 0.34 * rng.random()
        vz = v.co.z * (0.68 if v.co.z < 0 else 1.06)
        px = cx + v.co.x * rx * k
        py = cy + v.co.y * ry * k
        pz = cz + vz * rz * (0.86 + 0.26 * rng.random())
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
        if nz < -0.1:
            mul = 0.56 + 0.20 * max(0.0, 1.0 + nz)
        elif nz > 0.35:
            mul = 1.04 + 0.16 * ((nz - 0.35) / 0.65)
        else:
            mul = 0.86 + 0.16 * ((nz + 0.1) / 0.45)
        for loop in nf.loops:
            vz_rel = (loop.vert.co.z - cz) / max(0.02, rz)
            lmul = max(0.45, min(1.20, mul + 0.10 * vz_rel))
            sr = max(0.0, min(1.0, br * lmul + (0.025 if vz_rel > 0.3 else 0.0)))
            sg = max(0.0, min(1.0, bg * lmul + (0.020 if vz_rel > 0.3 else 0.0)))
            sb = max(0.0, min(1.0, bb * lmul))
            loop[col_layer] = (*srgb_to_lin_rgb(sr, sg, sb), 1.0)
    tmp.free()


def bm_add_vcol_fern_rosette(bm, col_layer, base_pos, scale=1.0, fronds=5, base_hex="#284c20", seed=1, clamped_bounds=None, max_z=None):
    """Sculpted arched riverside fern / desert grass rosette with graded leaf shading."""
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


def bm_add_brazier(bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs, pos, scale=1.0, seed=1):
    """Ornate Wakandan antique-bronze & stone tribal fire brazier with flickering amber embers."""
    cx, cy, z0 = pos
    s = scale
    bm_add_cyl(bm_obs,    (cx, cy, z0 + 0.018 * s), 0.132 * s, 0.110 * s, 0.048 * s, segs=8)
    bm_add_cyl(bm_bronze, (cx, cy, z0 + 0.068 * s), 0.058 * s, 0.078 * s, 0.068 * s, segs=8)
    for k in range(4):
        ang = math.radians(45.0 + k * 90.0)
        sx, sy = math.cos(ang) * 0.092 * s, math.sin(ang) * 0.092 * s
        bm_add_box(bm_bronze, (cx + sx, cy + sy, z0 + 0.082 * s), (0.024 * s, 0.024 * s, 0.090 * s), rot_deg(0, 0, 45 + k * 90))
    bm_add_cyl(bm_bronze, (cx, cy, z0 + 0.144 * s), 0.086 * s, 0.138 * s, 0.088 * s, segs=10)
    bm_add_cyl(bm_gold,   (cx, cy, z0 + 0.194 * s), 0.142 * s, 0.144 * s, 0.022 * s, segs=10)
    for k in range(4):
        ang = math.radians(k * 90.0)
        bm_add_box(bm_gold, (cx + math.cos(ang) * 0.144 * s, cy + math.sin(ang) * 0.144 * s, z0 + 0.172 * s), (0.026 * s, 0.030 * s, 0.024 * s), rot_deg(0, 0, k * 90))
    bm_add_cyl(bm_flame_o, (cx, cy, z0 + 0.202 * s), 0.108 * s, 0.092 * s, 0.026 * s, segs=8)
    bm_add_crystal_shard(bm_flame_y, (cx, cy, z0 + 0.204 * s), 0.044 * s, 0.134 * s, None, sides=4, tip_ratio=0.68)
    rng = random.Random(seed)
    for k in range(4):
        ang = math.radians(k * 90.0 + rng.uniform(-16, 16))
        rad = 0.048 * s
        fx = cx + math.cos(ang) * rad
        fy = cy + math.sin(ang) * rad
        tilt_rm = rot_deg(rng.uniform(-16, 16), rng.uniform(-16, 16), k * 90.0)
        bm_add_crystal_shard(bm_flame_o, (fx, fy, z0 + 0.198 * s), 0.034 * s, rng.uniform(0.096, 0.126) * s, tilt_rm, sides=4, tip_ratio=0.70)


def bm_add_wakanda_obelisk(
    bm_obs,
    bm_plinth,
    bm_gold,
    bm_rune,
    bm_rune_hi,
    bx,
    by,
    z_base,
    plinth_w=0.52,
    shaft_bot_w=0.28,
    shaft_top_w=0.18,
    shaft_h=0.86,
    cap_h=0.18,
    plinth_h=0.11,
    glyph_scale=1.0,
):
    """
    Substantial tapered matte-obsidian Wakandan rune monolith obelisk with
    2-tier stepped plinth, subtle antique-gold collar, pointed pyramidion, and
    vivid electric-violet Wakandan vertical rune inlays (>= 14mm proud!) on all 4 faces.
    """
    h1 = plinth_h * 0.56
    h2 = plinth_h * 0.44
    bm_add_frustum_box(bm_plinth, (bx, by, z_base - 0.008), (plinth_w, plinth_w), (plinth_w * 0.90, plinth_w * 0.90), h1 + 0.008, bevel=0.010 * glyph_scale)
    bm_add_frustum_box(bm_plinth, (bx, by, z_base + h1), (plinth_w * 0.78, plinth_w * 0.78), (plinth_w * 0.70, plinth_w * 0.70), h2, bevel=0.008 * glyph_scale)

    # Subtle antique-gold Wakandan collar molding at shaft base
    z_collar = z_base + plinth_h
    collar_h = 0.020 * glyph_scale
    bm_add_frustum_box(
        bm_gold, (bx, by, z_collar),
        (shaft_bot_w + 0.032 * glyph_scale, shaft_bot_w + 0.032 * glyph_scale),
        (shaft_bot_w + 0.016 * glyph_scale, shaft_bot_w + 0.016 * glyph_scale),
        collar_h,
    )

    z_shaft_bot = z_collar + collar_h
    z_shaft_top = z_shaft_bot + shaft_h
    bm_add_frustum_box(
        bm_obs, (bx, by, z_shaft_bot),
        (shaft_bot_w, shaft_bot_w), (shaft_top_w, shaft_top_w), shaft_h,
        bevel=0.016 * glyph_scale,
    )
    bm_add_pyramid(bm_obs, (bx, by, z_shaft_top), (shaft_top_w + 0.006, shaft_top_w + 0.006), cap_h)

    slope = ((shaft_bot_w - shaft_top_w) * 0.5) / max(0.1, shaft_h)
    tilt_deg = math.degrees(math.atan(slope))

    def _half_w(t_h):
        return (shaft_bot_w * 0.5) * (1.0 - t_h) + (shaft_top_w * 0.5) * t_h

    glyph_specs = [
        (0.86, "crown_v"),
        (0.72, "diamond"),
        (0.58, "split_bars"),
        (0.44, "chevron"),
        (0.30, "cross_dot"),
        (0.16, "pillars"),
    ]
    gs = glyph_scale
    out_proud = max(0.013, 0.015 * gs)
    for face_idx in range(4):
        yaw = face_idx * 90.0
        rm_face = rot_deg(0.0, 0.0, yaw)
        rm_rune = rm_face @ rot_deg(-tilt_deg, 0.0, 0.0)

        for t_h, gkind in glyph_specs:
            gz = z_shaft_bot + t_h * shaft_h
            gy_out = _half_w(t_h) + out_proud
            base_p = Vector((bx, by, gz)) + rm_face @ Vector((0.0, gy_out, 0.0))

            if gkind == "crown_v":
                for sx, ang_y in [(-0.020 * gs, -28.0), (+0.020 * gs, +28.0)]:
                    p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                    bm_add_box(bm_rune_hi, p, (0.014 * gs, 0.010, 0.056 * gs), rm_rune @ rot_deg(0, ang_y, 0))
            elif gkind == "diamond":
                bm_add_box(bm_rune, base_p, (0.048 * gs, 0.010, 0.048 * gs), rm_rune @ rot_deg(0, 45, 0))
            elif gkind == "split_bars":
                for sx in (-0.026 * gs, +0.026 * gs):
                    p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                    bm_add_box(bm_rune, p, (0.014 * gs, 0.010, 0.080 * gs), rm_rune)
            elif gkind == "chevron":
                for sx, ang_y in [(-0.018 * gs, 32.0), (+0.018 * gs, -32.0)]:
                    p = base_p + rm_rune @ Vector((sx, 0.0, 0.0))
                    bm_add_box(bm_rune, p, (0.014 * gs, 0.010, 0.062 * gs), rm_rune @ rot_deg(0, ang_y, 0))
            elif gkind == "cross_dot":
                bm_add_box(bm_rune, base_p, (0.072 * gs, 0.010, 0.014 * gs), rm_rune)
                bm_add_box(bm_rune_hi, base_p + rm_rune @ Vector((0.0, 0.005, 0.028 * gs)), (0.020 * gs, 0.008, 0.020 * gs), rm_rune)
            else:
                bm_add_box(bm_rune, base_p, (0.014 * gs, 0.010, 0.088 * gs), rm_rune)
                for sx in (-0.036 * gs, +0.036 * gs):
                    p = base_p + rm_rune @ Vector((sx, 0.0, -0.014 * gs))
                    bm_add_box(bm_rune, p, (0.012 * gs, 0.010, 0.044 * gs), rm_rune)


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
        emission_strength=1.18,
        mobile_mat_type=5,
        mobile_hex="#d4ac7a",
    )

    # 2. Heavily Stratified Terracotta Canyon Cliff PBR + Baked AO
    m["cliff_pbr"] = load_shared_pbr_mat(
        "Wakanda_TerracottaCliff",
        "shared_wakanda_cliff",
        tex_dir=TEX_DIR,
        metallic=0.0,
        roughness=0.86,
        normal_strength=1.25,
        mobile_mat_type=7,
        mobile_hex="#9e5332",
        use_vcol_ao=True,
    )

    # 3. Sleek Matte-Black Collector Display Plinth (`shared_black_marble` + AO)
    m["tray_pbr"] = load_shared_pbr_mat(
        "Wakanda_BasaltTray",
        "shared_black_marble",
        tex_dir=TEX_DIR,
        metallic=0.05,
        roughness=0.58,
        normal_strength=0.48,
        mobile_mat_type=0,
        mobile_hex="#13151b",
        use_vcol_ao=True,
    )

    # 4. Carved Warm-Sandstone Stairs & Tribal Chevron Walls (`shared_limestone_artdeco` + AO)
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

    # 5. Hand-Painted Miniature AO Vertex-Colored Materials
    m["vcol_obsidian"]   = make_vcol_mat("Wakanda_ObsidianAO",    roughness=0.52, metallic=0.08, mobile_mat_type=0)
    m["vcol_mortar"]     = make_vcol_mat("Wakanda_MortarAO",      roughness=0.92, metallic=0.0,  mobile_mat_type=0)
    m["vcol_desert_rk"]  = make_vcol_mat("Wakanda_DesertRockAO",  roughness=0.88, metallic=0.0,  mobile_mat_type=0)
    m["vcol_bark"]       = make_vcol_mat("Wakanda_AcaciaBarkAO",  roughness=0.90, metallic=0.0,  mobile_mat_type=0)
    m["vcol_foliage"]    = make_vcol_mat("Wakanda_SavannaLeafAO", roughness=0.78, metallic=0.0,  mobile_mat_type=0)

    # Metallic Baked-AO Materials
    m["vcol_gold"]       = make_vcol_mat("Wakanda_AntiqueGoldAO", roughness=0.28, metallic=0.86, mobile_mat_type=1)
    m["vcol_bronze"]     = make_vcol_mat("Wakanda_BronzeAO",      roughness=0.38, metallic=0.76, mobile_mat_type=1)
    m["vcol_spire_dark"] = make_vcol_mat("Wakanda_SpireBronzeAO", roughness=0.36, metallic=0.60, mobile_mat_type=1)
    m["vcol_talon_hull"] = make_vcol_mat("Wakanda_TalonHullAO",   roughness=0.26, metallic=0.82, mobile_mat_type=1)
    m["vcol_talon_dark"] = make_vcol_mat("Wakanda_TalonDarkAO",   roughness=0.34, metallic=0.70, mobile_mat_type=1)

    m["canopy_glass"]    = make_diorama_mat("Wakanda_TalonCanopy", "#1a1236", roughness=0.12, metallic=0.26, alpha=0.86, mobile_mat_type=4)

    # 6. ACES-Filmic Safe Saturated Vibranium Glows (1.35..1.65 — NEVER bleached white!)
    m["vib_vein"]        = make_diorama_mat("Wakanda_VibVein",     "#7e22ce", roughness=0.28, emission_hex="#a855f7", emission_strength=1.45, mobile_mat_type=3)
    m["vib_rune"]        = make_diorama_mat("Wakanda_VibRune",     "#9333ea", roughness=0.22, emission_hex="#a855f7", emission_strength=1.55, mobile_mat_type=3)
    m["vib_rune_hi"]     = make_diorama_mat("Wakanda_VibRuneHi",   "#a855f7", roughness=0.20, emission_hex="#c084fc", emission_strength=1.65, mobile_mat_type=3)
    m["vib_crystal"]     = make_diorama_mat("Wakanda_VibCrystal",  "#7e22ce", roughness=0.16, emission_hex="#9333ea", emission_strength=1.45, mobile_mat_type=3)
    m["vib_crystal_hi"]  = make_diorama_mat("Wakanda_VibCrysHi",   "#a855f7", roughness=0.14, emission_hex="#c084fc", emission_strength=1.55, mobile_mat_type=3)
    m["vib_hover"]       = make_diorama_mat("Wakanda_VibHover",    "#9333ea", roughness=0.20, emission_hex="#a855f7", emission_strength=1.55, alpha=0.70, mobile_mat_type=4)

    # 7. Warm Flickering Amber-Orange Tribal Brazier Flames (ACES-safe 1.55..1.65)
    m["flame_amber"]     = make_diorama_mat("Wakanda_FlameAmber",  "#ea580c", roughness=0.26, emission_hex="#f59e0b", emission_strength=1.55, mobile_mat_type=3)
    m["flame_core"]      = make_diorama_mat("Wakanda_FlameCore",   "#f59e0b", roughness=0.22, emission_hex="#fbbf24", emission_strength=1.65, mobile_mat_type=3)

    # 8. Glossy Emerald-Turquoise Plunge Pools & Foamy Cascading Waterfalls
    m["water_bed"]       = make_diorama_mat("Wakanda_WaterBed",    "#093a40", roughness=0.82, metallic=0.0,  mobile_mat_type=0)
    m["water_pool"]      = make_diorama_mat("Wakanda_WaterPool",   "#0d9488", roughness=0.10, metallic=0.08, emission_hex="#14b8a6", emission_strength=0.24, alpha=0.84, mobile_mat_type=4)
    m["water_fall"]      = make_diorama_mat("Wakanda_WaterFall",   "#2dd4bf", roughness=0.16, metallic=0.04, emission_hex="#14b8a6", emission_strength=0.28, alpha=0.82, mobile_mat_type=4)
    m["water_foam"]      = make_diorama_mat("Wakanda_WaterFoam",   "#eafbf9", roughness=0.36, metallic=0.0,  emission_hex="#99f6e4", emission_strength=0.24, alpha=0.92, mobile_mat_type=4)

    return m


# ---------------------------------------------------------------------------
# 1. Exact 20x14 Carved 3-Tier Board Surface (Elev 0, Elev 1, Elev 2!)
# ---------------------------------------------------------------------------

def build_board_surface(mats):
    rng = random.Random(202614)
    tile_specs = {}
    for gy in range(H):
        for gx in range(W):
            d_var = rng.uniform(-0.020, 0.020)
            w_var = rng.uniform(-0.010, 0.010)
            if (gx, gy) in ELEV2_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(2),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#e5be8a", d_var * 0.7, w_var),
                    "side_srgb": hex_vary("#f4eae0", d_var * 0.3, 0.0),
                    "bevel_xy": 0.032,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            elif (gx, gy) in ELEV1_TILES:
                tile_specs[(gx, gy)] = {
                    "z_top": elev_z(1),
                    "z_bot": SLAB_BOT_Z,
                    "top_srgb": hex_vary("#ddb47e", d_var * 0.8, w_var),
                    "side_srgb": hex_vary("#efe4d8", d_var * 0.3, 0.0),
                    "bevel_xy": 0.030,
                    "bevel_z": 0.018,
                    "shrink": 0.008,
                }
            else:
                on_ave = (gx in (9, 10) and 1 <= gy <= 12) or (gy in (6, 7) and 3 <= gx <= 16)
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
# 2. Two-Tiered Central Warrior's Mesa + Boundary-Flush West & East Cliffs
# ---------------------------------------------------------------------------

def build_elevated_mesa_and_cliffs(mats):
    objs = []
    z0 = elev_z(0)
    z1 = elev_z(1)
    z2 = elev_z(2)

    # 10 Carved Weathered Sandstone Staircases:
    # - 4 wide Central Mesa Tier 0 -> Tier 1 (N, S, E, W)
    # - 2 wide Central Mesa Tier 1 -> Tier 2 (N, S)
    # - 2 West Boundary-Flush Cliff staircases (Tier 0 -> Tier 1 at (3,6), Tier 1 -> Tier 2 at (1,5))
    # - 2 East Boundary-Flush Cliff staircases (Tier 0 -> Tier 1 at (16,7), Tier 1 -> Tier 2 at (18,8))
    stair_defs = [
        # (name, bx, by, z_low, z_high, dir, width, run)
        ("Mesa_Stair_S_T1",   0.00, -2.18, z0, z1, "+Y", 1.16, 0.38),
        ("Mesa_Stair_N_T1",   0.00, +2.18, z0, z1, "-Y", 1.16, 0.38),
        ("Mesa_Stair_E_T1",  +2.18,  0.00, z0, z1, "-X", 1.12, 0.38),
        ("Mesa_Stair_W_T1",  -2.18,  0.00, z0, z1, "+X", 1.12, 0.38),
        ("Mesa_Stair_S_T2",   0.00, -1.17, z1, z2, "+Y", 0.94, 0.36),
        ("Mesa_Stair_N_T2",   0.00, +1.17, z1, z2, "-Y", 0.94, 0.36),
        ("CliffW_Stair_T1",  -6.82, +0.50, z0, z1, "-X", 0.90, 0.38),
        ("CliffW_Stair_T2",  -8.82, +1.50, z1, z2, "-X", 0.78, 0.36),
        ("CliffE_Stair_T1",  +6.82, -0.50, z0, z1, "+X", 0.90, 0.38),
        ("CliffE_Stair_T2",  +8.82, -1.50, z1, z2, "+X", 0.78, 0.36),
    ]
    for sname, sx, sy, zl, zh, sdir, sw, srun in stair_defs:
        s_objs = build_sculpted_staircase(
            sname, sx, sy, zl, zh, sdir,
            width=sw, mat=mats["sandstone_pbr"], steps=6, run=srun,
            side_curbs=True, curb_mat=mats["sandstone_pbr"],
        )
        for idx_s, so in enumerate(s_objs):
            if idx_s == 0:
                apply_box_uv_and_ao(so, scale=1.4, ground_z=zl, ao_range=0.26, ao_dark=0.30, tint_srgb=(1.14, 0.91, 0.62))
            else:
                apply_box_uv_and_ao(so, scale=1.4, ground_z=zl, ao_range=0.26, ao_dark=0.34, tint_srgb=(0.90, 0.66, 0.42))
        objs.extend(s_objs)

    bm_cliff = bmesh.new()
    bm_vein = bmesh.new()
    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_flame_o = bmesh.new()
    bm_flame_y = bmesh.new()
    bm_obs = bmesh.new()
    bm_obs_plinth = bmesh.new()
    bm_rune = bmesh.new()
    bm_rune_hi = bmesh.new()
    bm_grass = bmesh.new()
    grass_col = bm_grass.loops.layers.color.new("Col")

    def _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z_lo, z_hi, seed=1, pad_out=0.105, segs=8):
        """
        Organically sculpted multi-tiered terracotta sedimentary rock cliff buttresses
        wrapping Tier-1 and Tier-2 risers + horizontal crackling purple Vibranium veins.
        Strictly <= pad_out (0.105m) protrusion so adjacent tiles keep >= 0.395m clear radius!
        """
        rng = random.Random(seed)
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        if seg_len < 0.22:
            return
        n_crags = max(1, int(round(seg_len / 0.72)))
        yaw = math.degrees(math.atan2(dy, dx))
        for bi in range(n_crags):
            t0 = (bi + 0.02) / n_crags
            t1 = (bi + 0.98) / n_crags
            tm = (t0 + t1) * 0.5
            blen = seg_len * (t1 - t0)
            mx = x0 + dx * tm
            my = y0 + dy * tm
            cx_r = mx + nx * 0.032
            cy_r = my + ny * 0.032
            pad_in = 0.025
            if abs(nx) > 0.5:
                mnx = min(mx - nx * pad_in, mx + nx * pad_out)
                mxx = max(mx - nx * pad_in, mx + nx * pad_out)
                mny = min(y0, y1) - 0.05
                mxy = max(y0, y1) + 0.05
            else:
                mnx = min(x0, x1) - 0.05
                mxx = max(x0, x1) + 0.05
                mny = min(my - ny * pad_in, my + ny * pad_out)
                mxy = max(my - ny * pad_in, my + ny * pad_out)
            bm_add_stratified_crag(
                bm_cliff,
                (cx_r, cy_r),
                sx=blen * 1.08,
                sy=0.155,
                z_bot=z_lo - 0.025,
                z_top=z_hi - 0.010,
                tiers=2,
                segs=segs,
                rot_yaw=yaw,
                top_scale=0.74,
                overhang=0.08,
                crown_relief=0.008,
                seed=seed + bi * 23,
                clamped_bounds=(mnx, mxx, mny, mxy),
                max_z=z_hi - 0.006,
            )
            if blen >= 0.42:
                h_span = z_hi - z_lo
                ca = (
                    x0 + dx * (t0 + 0.08 * (t1 - t0)) + nx * 0.094,
                    y0 + dy * (t0 + 0.08 * (t1 - t0)) + ny * 0.094,
                    z_lo + h_span * rng.uniform(0.32, 0.52),
                )
                cb = (
                    x0 + dx * (t1 - 0.08 * (t1 - t0)) + nx * 0.094,
                    y0 + dy * (t1 - 0.08 * (t1 - t0)) + ny * 0.094,
                    z_lo + h_span * rng.uniform(0.38, 0.62),
                )
                bm_add_jagged_vein_crack(bm_vein, ca, cb, (nx, ny), amp_z=0.046, width=0.011, branch=True, seed=seed + bi * 31)

    def _add_corner_buttress(cx, cy, nx, ny, z_lo, z_hi, seed=1):
        """Rounded craggy diagonal rock buttress softening 90-deg mesa corners."""
        bx = cx + nx * 0.032
        by = cy + ny * 0.032
        pad_in = 0.03
        pad_out = 0.105
        mnx = min(cx - nx * pad_in, cx + nx * pad_out)
        mxx = max(cx - nx * pad_in, cx + nx * pad_out)
        mny = min(cy - ny * pad_in, cy + ny * pad_out)
        mxy = max(cy - ny * pad_in, cy + ny * pad_out)
        bm_add_stratified_crag(
            bm_cliff, (bx, by), sx=0.22, sy=0.22,
            z_bot=z_lo - 0.02, z_top=z_hi - 0.010,
            tiers=2, segs=8, rot_yaw=45.0, top_scale=0.70, overhang=0.08,
            crown_relief=0.006, seed=seed, clamped_bounds=(mnx, mxx, mny, mxy), max_z=z_hi - 0.006,
        )

    # A. CENTRAL WARRIOR'S MESA — TIER 1 ROCKY RING (bx in [-2,+2], by in [-2,+2], z0 -> z1)
    for x0, y0, x1, y1, nx, ny, sd in [
        (-2.00, -2.00, -0.68, -2.00,  0, -1, 101),  # South-West segment
        (+0.68, -2.00, +2.00, -2.00,  0, -1, 102),  # South-East segment
        (-2.00, +2.00, -0.68, +2.00,  0, +1, 103),  # North-West segment
        (+0.68, +2.00, +2.00, +2.00,  0, +1, 104),  # North-East segment
        (-2.00, -2.00, -2.00, -0.66, -1,  0, 105),  # West-South segment
        (-2.00, +0.66, -2.00, +2.00, -1,  0, 106),  # West-North segment
        (+2.00, -2.00, +2.00, -0.66, +1,  0, 107),  # East-South segment
        (+2.00, +0.66, +2.00, +2.00, +1,  0, 108),  # East-North segment
    ]:
        _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z0, z1, seed=sd)
    for sx, sy, sd in [(-1, -1, 111), (+1, -1, 112), (-1, +1, 113), (+1, +1, 114)]:
        _add_corner_buttress(sx * 2.0, sy * 2.0, sx, sy, z0, z1, seed=sd)

    # B. CENTRAL WARRIOR'S MESA — TIER 2 UPPER SUMMIT DAIS (bx in [-1,+1], by in [-1,+1], z1 -> z2)
    for x0, y0, x1, y1, nx, ny, sd in [
        (-1.00, -1.00, -0.56, -1.00,  0, -1, 131),  # South-West T2
        (+0.56, -1.00, +1.00, -1.00,  0, -1, 132),  # South-East T2
        (-1.00, +1.00, -0.56, +1.00,  0, +1, 133),  # North-West T2
        (+0.56, +1.00, +1.00, +1.00,  0, +1, 134),  # North-East T2
        (-1.00, -1.00, -1.00, +1.00, -1,  0, 135),  # Full West T2
        (+1.00, -1.00, +1.00, +1.00, +1,  0, 136),  # Full East T2
    ]:
        _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z1, z2, seed=sd)
    for sx, sy, sd in [(-1, -1, 141), (+1, -1, 142), (-1, +1, 143), (+1, +1, 144)]:
        _add_corner_buttress(sx * 1.0, sy * 1.0, sx, sy, z1, z2, seed=sd)

    # C. WEST BOUNDARY-FLUSH CANYON CLIFF TERRACES (Tier 1 & Tier 2)
    # West Tier 1 exposed faces (z0 -> z1)
    for x0, y0, x1, y1, nx, ny, sd in [
        (-10.00, +3.00, -8.00, +3.00,  0, +1, 201),  # North of (0,4),(1,4)
        (-8.00,  +2.00, -8.00, +3.00, +1,  0, 202),  # East of (1,4)
        (-8.00,  +2.00, -7.00, +2.00,  0, +1, 203),  # North of (2,5)
        (-7.00,  +1.04, -7.00, +2.00, +1,  0, 204),  # East of (2,5) north of grand stair
        (-8.00,   0.00, -7.00,  0.00,  0, -1, 205),  # South of (2,6)
        (-8.00,  -3.00, -8.00,  0.00, +1,  0, 206),  # East of (1,7..9)
        (-10.00, -3.00, -8.00, -3.00,  0, -1, 207),  # South of (0,9),(1,9)
    ]:
        _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z0, z1, seed=sd)
    # West Tier 2 exposed faces (z1 -> z2)
    for x0, y0, x1, y1, nx, ny, sd in [
        (-10.00, +2.00, -9.00, +2.00,  0, +1, 221),  # North of (0,5)
        (-9.00,  -2.00, -9.00, +1.02, +1,  0, 222),  # East of (0,6..8) south of upper stair
        (-10.00, -2.00, -9.00, -2.00,  0, -1, 223),  # South of (0,8)
    ]:
        _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z1, z2, seed=sd)

    # D. EAST BOUNDARY-FLUSH CANYON CLIFF TERRACES (Tier 1 & Tier 2, exact 180-deg mirror!)
    # East Tier 1 exposed faces (z0 -> z1)
    for x0, y0, x1, y1, nx, ny, sd in [
        (+8.00,  -3.00, +10.00, -3.00,  0, -1, 301),  # South of (18,9),(19,9)
        (+8.00,  -3.00, +8.00,  -2.00, -1,  0, 302),  # West of (18,9)
        (+7.00,  -2.00, +8.00,  -2.00,  0, -1, 303),  # South of (17,8)
        (+7.00,  -2.00, +7.00,  -1.04, -1,  0, 304),  # West of (17,8) south of grand stair
        (+7.00,   0.00, +8.00,   0.00,  0, +1, 305),  # North of (17,7)
        (+8.00,   0.00, +8.00,  +3.00, -1,  0, 306),  # West of (18,4..6)
        (+8.00,  +3.00, +10.00, +3.00,  0, +1, 307),  # North of (18,4),(19,4)
    ]:
        _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z0, z1, seed=sd)
    # East Tier 2 exposed faces (z1 -> z2)
    for x0, y0, x1, y1, nx, ny, sd in [
        (+9.00,  +2.00, +10.00, +2.00,  0, +1, 321),  # North of (19,5)
        (+9.00,  -1.02, +9.00,  +2.00, -1,  0, 322),  # West of (19,5..7) north of upper stair
        (+9.00,  -2.00, +10.00, -2.00,  0, -1, 323),  # South of (19,8)
    ]:
        _add_stratified_riser_skirt(x0, y0, x1, y1, nx, ny, z1, z2, seed=sd)

    # E. TIER 2 UPPER SUMMIT DAIS HERO DECORATIONS (r >= 0.44m clear of all 4 summit tile centers!)
    # 1. Central Dark-Obsidian & Antique-Gold Combat Medallion at (0, 0, z2)
    #    Radius = 0.255m -> dist to summit tile centers (+-0.5, +-0.5) = 0.707 - 0.255 = 0.452m >= 0.44m!
    bm_add_cyl(bm_obs,   (0.0, 0.0, z2 + 0.010), 0.255, 0.242, 0.020, segs=16)
    bm_add_torus(bm_gold, (0.0, 0.0, z2 + 0.022), 0.232, 0.232, 0.014, major_seg=16, minor_seg=5)
    bm_add_torus(bm_gold, (0.0, 0.0, z2 + 0.020), 0.125, 0.125, 0.009, major_seg=12, minor_seg=4)
    bm_add_cyl(bm_vein,  (0.0, 0.0, z2 + 0.022), 0.048, 0.042, 0.012, segs=8)
    for k in range(4):
        ang = math.radians(k * 90.0)
        bm_add_box(bm_gold, (math.cos(ang) * 0.178, math.sin(ang) * 0.178, z2 + 0.022), (0.068, 0.022, 0.012), rot_deg(0, 0, k * 90.0))

    # 2. 2 Miniature Glowing Bronze Tribal Fire Braziers on the SOUTH Summit Corners!
    #    Centered at (+-0.91, -0.91, z2), scale=0.55 -> r_clear = 0.580 - 0.079 = 0.501m >= 0.44m!
    for bx_b, by_b, sd in [(-0.91, -0.91, 151), (+0.91, -0.91, 152)]:
        bm_add_brazier(
            bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs,
            (bx_b, by_b, z2 - 0.004), scale=0.55, seed=sd,
        )

    # 3. 2 Tall Sentinel Obsidian Wakandan Rune-Obelisks on the NORTH Summit Corners!
    #    Centered at (+-0.93, +0.93, z2), plinth_w=0.20 (half-diag=0.141) ->
    #    dist to (+-0.5, +0.5) = hypot(0.43, 0.43) - 0.141 = 0.608 - 0.141 = 0.467m >= 0.44m!
    for bx_o, by_o in [(-0.93, +0.93), (+0.93, +0.93)]:
        bm_add_wakanda_obelisk(
            bm_obs, bm_obs_plinth, bm_gold, bm_rune, bm_rune_hi,
            bx_o, by_o, z2,
            plinth_w=0.20,
            shaft_bot_w=0.145,
            shaft_top_w=0.095,
            shaft_h=0.58,
            cap_h=0.12,
            plinth_h=0.065,
            glyph_scale=0.58,
        )

    # F. Small Desert Grass & Fern Tufts Nestled Naturally at Mesa & Cliff Seam Bases
    for gx_t, gy_t, gz_t, sd in [
        (-2.12, -1.62, z0, 41), (-2.12, +1.62, z0, 42), (-1.55, -2.12, z0, 43), (-1.55, +2.12, z0, 44),
        (+2.12, -1.62, z0, 45), (+2.12, +1.62, z0, 46), (+1.55, -2.12, z0, 47), (+1.55, +2.12, z0, 48),
        (-1.10, -0.82, z1, 49), (+1.10, -0.82, z1, 50), (-1.10, +0.78, z1, 51), (+1.10, +0.78, z1, 52),
        (-7.88, -2.35, z0, 53), (-7.88, -0.75, z0, 54), (+7.88, +2.35, z0, 55), (+7.88, +0.75, z0, 56),
        (-8.88, -1.35, z1, 57), (+8.88, +1.35, z1, 58),
    ]:
        bm_add_vcol_fern_rosette(bm_grass, grass_col, (gx_t, gy_t, gz_t), scale=0.68, fronds=5, base_hex="#2f5422", seed=sd)

    objs.append(finish_bm("Mesa_CliffSkirts", bm_cliff, mats["cliff_pbr"], box_uv_ao=2.4, ground_z=z0, ao_range=0.38, ao_dark=0.36, tint_srgb=(1.05, 0.90, 0.78)))
    objs.append(finish_bm("Mesa_VibraniumVeins", bm_vein, mats["vib_vein"]))
    objs.append(finish_bm("Mesa_BrazierBronze", bm_bronze, mats["vcol_bronze"], bake_ao_hex="#7d5628", ground_z=z2))
    objs.append(finish_bm("Mesa_BrazierGold", bm_gold, mats["vcol_gold"], bake_ao_hex="#d4a442", ground_z=z2))
    objs.append(finish_bm("Mesa_SummitObsidian", bm_obs, mats["vcol_obsidian"], bake_ao_hex="#1c1e28", ground_z=z2, ao_range=0.32, ao_dark=0.34, top_lift=0.14))
    objs.append(finish_bm("Mesa_SummitPlinths", bm_obs_plinth, mats["vcol_obsidian"], bake_ao_hex="#262834", ground_z=z2))
    objs.append(finish_bm("Mesa_SummitRunes", bm_rune, mats["vib_rune"]))
    objs.append(finish_bm("Mesa_SummitRuneHi", bm_rune_hi, mats["vib_rune_hi"]))
    objs.append(finish_bm("Mesa_FlameAmber", bm_flame_o, mats["flame_amber"]))
    objs.append(finish_bm("Mesa_FlameCore", bm_flame_y, mats["flame_core"]))
    objs.append(finish_bm("Mesa_CliffFerns", bm_grass, mats["vcol_foliage"]))
    return [o for o in objs if o is not None]


# ---------------------------------------------------------------------------
# 3. 2 Sculpted Royal Talon Hover-Skiffs ((6,2) NW & (13,11) SE)
# ---------------------------------------------------------------------------

def build_royal_talon_fighters(mats):
    """
    2 Unmistakable Sleek Wakandan Royal Talon Hover-Skiffs over beveled dark-slate
    & gold landing pads:
      - Curved ovoid metallic dark-gunmetal & iridescent violet-black hull
      - Twin forward-swept curved mandibles framing an open front fork & side ducts
      - Dark glossy curved Panther-mask cockpit canopy visor
      - Rear swept dorsal stealth tail fins & vivid purple thruster slits (em=1.55)
      - Glowing purple repulsor hover rings underneath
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

    # Orientation matching concept art:
    # - NW (6,2): nose pointing South-East (-140 deg) toward central mesa & camera
    # - SE (13,11): nose pointing West-South-West (+118 deg) showing canopy & fork to camera
    talon_configs = [
        (TALON_TILES[0], -140.0),
        (TALON_TILES[1], +118.0),
    ]

    for (gx, gy), yaw_deg in talon_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rm = rot_deg(0.0, 0.0, yaw_deg)

        def wp(lx, ly, lz):
            p = Vector((bx, by, z0)) + rm @ Vector((lx, ly, lz))
            # Hard safety clamp inside tile half-extent <= 0.472m
            p.x = max(bx - 0.472, min(bx + 0.472, p.x))
            p.y = max(by - 0.472, min(by + 0.472, p.y))
            return p

        # 1. Beveled dark-slate & antique-gold landing pad
        bm_add_box(bm_pad, (bx, by, z0 + 0.012), (0.91, 0.91, 0.036), bevel=0.010)
        for sgn in (-1.0, 1.0):
            bm_add_box(bm_gold, (bx, by + sgn * 0.422, z0 + 0.036), (0.86, 0.022, 0.014))
            bm_add_box(bm_gold, (bx + sgn * 0.422, by, z0 + 0.036), (0.022, 0.80, 0.014))

        # 2. Vivid glowing purple Vibranium repulsor hover rings underneath
        bm_add_torus(bm_hover, (bx, by, z0 + 0.088), 0.275, 0.325, 0.030, rot_mat3=rm, major_seg=18, minor_seg=5)
        bm_add_torus(bm_core,  (bx, by, z0 + 0.088), 0.275, 0.325, 0.011, rot_mat3=rm, major_seg=16, minor_seg=4)
        bm_add_cyl(bm_dark, wp(0.0, -0.03, 0.165), 0.135, 0.168, 0.068, rot_mat3=rm, segs=10)
        bm_add_cyl(bm_glow, wp(0.0, -0.03, 0.126), 0.102, 0.086, 0.018, rot_mat3=rm, segs=10)

        # 3. Muscular Curved Ovoid Dark-Gunmetal & Iridescent Violet-Black Central Fuselage
        fuse_rings = [
            (-0.40, 0.285, 0.072, 0.054),
            (-0.26, 0.312, 0.148, 0.095),
            (-0.06, 0.336, 0.178, 0.114),
            (+0.14, 0.314, 0.150, 0.092),
            (+0.30, 0.276, 0.088, 0.056),
            (+0.38, 0.248, 0.038, 0.026),
        ]
        tmp_f = bmesh.new()
        vrings = []
        f_segs = 12
        for ly, lz, rx, rz in fuse_rings:
            ring = []
            for k in range(f_segs):
                a = 2.0 * math.pi * k / f_segs
                pz = math.sin(a) * rz * (0.72 if math.sin(a) < 0 else 1.15)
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

        # 4. Twin Forward-Swept Curved Mandibles Framing an Open Front Fork & Side Intakes!
        for sx in (-1.0, 1.0):
            mandible_curve = [
                # (lx, ly, lz, w_rad, h_th) — sweeping from rear flanks forward into sharp curved front mandibles!
                (sx * 0.115, -0.370, 0.292, 0.052, 0.026),
                (sx * 0.260, -0.265, 0.286, 0.072, 0.032),
                (sx * 0.355, -0.095, 0.274, 0.084, 0.036),
                (sx * 0.350, +0.095, 0.262, 0.080, 0.034),
                (sx * 0.245, +0.275, 0.252, 0.068, 0.028),
                (sx * 0.132, +0.395, 0.242, 0.044, 0.020),
                (sx * 0.092, +0.440, 0.236, 0.018, 0.012),  # Forward curved mandible tip flanking open fork!
            ]
            tmp_w = bmesh.new()
            wrings = []
            for lx, ly, lz, w_rad, h_th in mandible_curve:
                prof = [
                    (-sx * w_rad * 0.62, 0.0, 0.0),
                    (-sx * w_rad * 0.12, 0.0, +h_th),
                    (+sx * w_rad * 0.58, 0.0, +h_th * 0.60),
                    (+sx * w_rad * 0.88, 0.0, 0.0),
                    (+sx * w_rad * 0.58, 0.0, -h_th * 0.60),
                    (-sx * w_rad * 0.12, 0.0, -h_th),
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

            # Sleek dark-obsidian outer armor rib + vivid purple inner wing-duct plasma slit!
            strake_pts = [wp(lx + sx * 0.016, ly, lz + 0.036) for lx, ly, lz, _, _ in mandible_curve[1:6]]
            bm_add_tube(bm_dark, strake_pts, 0.017, segs=4, cap_ends=True)

            glow_pts = [wp(lx - sx * 0.052, ly, lz + 0.008) for lx, ly, lz, _, _ in mandible_curve[1:6]]
            bm_add_tube(bm_glow, glow_pts, 0.014, segs=4, cap_ends=True)

            # Side intake strut & glowing duct emitter
            bm_add_box(bm_dark, wp(sx * 0.215, -0.04, 0.266), (0.16, 0.052, 0.028), rm @ rot_deg(0, 0, sx * -16))
            bm_add_torus(bm_glow, wp(sx * 0.240, -0.01, 0.252), 0.066, 0.115, 0.011, rot_mat3=rm, major_seg=12, minor_seg=4)

            # Rear swept tail stealth fins + glowing purple thruster nozzles
            fin_pts = [
                wp(sx * 0.088, -0.15, 0.376),
                wp(sx * 0.110, -0.28, 0.456),
                wp(sx * 0.122, -0.39, 0.494),
            ]
            bm_add_tube(bm_dark, fin_pts, [0.024, 0.028, 0.014], segs=4, cap_ends=True)
            bm_add_cyl(bm_dark, wp(sx * 0.082, -0.380, 0.292), 0.036, 0.032, 0.062, rot_mat3=rm @ rot_deg(90, 0, 0), segs=8)
            bm_add_cyl(bm_core, wp(sx * 0.082, -0.412, 0.292), 0.026, 0.026, 0.016, rot_mat3=rm @ rot_deg(90, 0, 0), segs=8)

        # Central dorsal tail spine fin
        cfin_pts = [wp(0.0, -0.14, 0.410), wp(0.0, -0.29, 0.482), wp(0.0, -0.39, 0.506)]
        bm_add_tube(bm_dark, cfin_pts, [0.022, 0.020, 0.010], segs=4, cap_ends=True)

        # 5. Dark Glossy Curved Cockpit Canopy Visor + Armored Panther Brow Spine
        for sx in (-1.0, 1.0):
            bm_add_frustum_box(
                bm_glass, wp(sx * 0.056, +0.06, 0.362),
                (0.092, 0.32), (0.050, 0.17), 0.078,
                rot_mat3=rm @ rot_deg(-9, sx * 13, 0),
            )
            c_pts = [
                wp(sx * 0.116, -0.09, 0.388),
                wp(sx * 0.104, +0.09, 0.400),
                wp(sx * 0.062, +0.25, 0.362),
            ]
            bm_add_tube(bm_glow, c_pts, 0.012, segs=4, cap_ends=True)

        bm_add_box(bm_dark, wp(0.0, +0.04, 0.432), (0.044, 0.40, 0.042), rm @ rot_deg(-7, 0, 0))
        bm_add_box(bm_gold, wp(0.0, +0.30, 0.330), (0.052, 0.110, 0.016), rm @ rot_deg(-12, 0, 0))

    return [o for o in [
        finish_bm("Talon_Pads", bm_pad, mats["vcol_obsidian"], bake_ao_hex="#1c1e28", ground_z=z0),
        finish_bm("Talon_GoldTrim", bm_gold, mats["vcol_gold"], bake_ao_hex="#c89a3e", ground_z=z0),
        finish_bm("Talon_Hull", bm_hull, mats["vcol_talon_hull"], smooth=True, bake_ao_hex="#464d68", ground_z=z0 + 0.14),
        finish_bm("Talon_DarkArmor", bm_dark, mats["vcol_talon_dark"], bake_ao_hex="#1c1f2e", ground_z=z0 + 0.14),
        finish_bm("Talon_Canopy", bm_glass, mats["canopy_glass"], smooth=True),
        finish_bm("Talon_VibGlow", bm_glow, mats["vib_rune"]),
        finish_bm("Talon_VibCore", bm_core, mats["vib_rune_hi"]),
        finish_bm("Talon_HoverRings", bm_hover, mats["vib_hover"], smooth=True),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 4. 2 Dramatic Glowing Amethyst Vibranium Crystal Formations ((4,9) SW & (15,4) NE)
# ---------------------------------------------------------------------------

def build_amethyst_crystal_formations(mats):
    """
    2 Hero Blocking Amethyst Vibranium Crystal Formations at (4,9) SW & (15,4) NE:
      - Bold cluster of 9-10 sharp, 6-sided faceted amethyst-violet crystal prisms
        (`#9333ea` / `#a855f7` / `#c084fc`, em=1.45..1.55) bursting ~0.86m upward
      - Cradled by weathered grey desert boulders & vibrant savanna fern/grass tufts
      - Footprint strictly <= 0.470m inside each blocking tile!
    """
    z0 = elev_z(0)
    bm_crys = bmesh.new()
    bm_crys_hi = bmesh.new()
    bm_rock = bmesh.new()
    bm_grass = bmesh.new()
    grass_col = bm_grass.loops.layers.color.new("Col")

    for idx, (gx, gy) in enumerate(CRYSTAL_BLOCK_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        rng = random.Random(4915 + idx * 73)
        t_clamp = (bx - 0.465, bx + 0.465, by - 0.465, by + 0.465)

        # Offset crystal cluster slightly to one side & grey boulders on opposite side (matching concept art!)
        c_off_x = -0.04 if idx == 0 else +0.04
        c_off_y = +0.03 if idx == 0 else -0.03
        cx, cy = bx + c_off_x, by + c_off_y

        # 1. Hero Central Tall Amethyst Spire (~0.86m tall!) + Luminous Inner Twin
        bm_add_crystal_shard(
            bm_crys, (cx, cy, z0 - 0.015), 0.115, 0.86,
            rot_deg(rng.uniform(-4, 4), rng.uniform(-4, 4), 15.0 + idx * 25.0),
            sides=6, tip_ratio=0.34,
        )
        bm_add_crystal_shard(
            bm_crys_hi, (cx + 0.04, cy - 0.03, z0 - 0.010), 0.072, 0.72,
            rot_deg(8.0, -6.0, 42.0),
            sides=6, tip_ratio=0.36,
        )

        # 2. 4 Tall Secondary Radiating Amethyst Spires (0.52 .. 0.68m tall)
        for k in range(4):
            ang = math.radians(k * 90.0 + 28.0 + rng.uniform(-12, 12))
            ox, oy = math.cos(ang) * 0.105, math.sin(ang) * 0.105
            sh = rng.uniform(0.52, 0.68)
            tilt = rot_deg(math.sin(ang) * -14.0, math.cos(ang) * 14.0, k * 90.0 + 18.0)
            target = bm_crys_hi if (k % 2 == 0) else bm_crys
            bm_add_crystal_shard(target, (cx + ox, cy + oy, z0 - 0.012), rng.uniform(0.068, 0.084), sh, tilt, sides=6, tip_ratio=0.34)

        # 3. 4 Basal Outer Amethyst Crystal Prisms (0.28 .. 0.42m tall) fanning dramatically outward!
        for k in range(4):
            ang = math.radians(k * 90.0 + 72.0 + rng.uniform(-14, 14))
            ox, oy = math.cos(ang) * 0.145, math.sin(ang) * 0.145
            sh = rng.uniform(0.28, 0.42)
            tilt = rot_deg(math.sin(ang) * -20.0, math.cos(ang) * 20.0, k * 90.0 + 54.0)
            target = bm_crys if (k % 2 == 0) else bm_crys_hi
            bm_add_crystal_shard(target, (cx + ox, cy + oy, z0 - 0.012), rng.uniform(0.052, 0.066), sh, tilt, sides=6, tip_ratio=0.36)

        # 4. Weathered Grey-Charcoal Desert Boulders flanking the crystal cluster (just like concept art!)
        rk_dir_x = +1.0 if idx == 0 else -1.0
        rk_dir_y = -1.0 if idx == 0 else +1.0
        boulder_spots = [
            (bx + rk_dir_x * 0.25, by + rk_dir_y * 0.18, (0.17, 0.14, 0.12)),
            (bx + rk_dir_x * 0.28, by - rk_dir_y * 0.14, (0.14, 0.12, 0.10)),
            (cx - rk_dir_x * 0.19, cy - rk_dir_y * 0.18, (0.12, 0.11, 0.09)),
            (bx + rk_dir_x * 0.04, by + rk_dir_y * 0.28, (0.13, 0.10, 0.085)),
        ]
        for bi, (rx_p, ry_p, rads) in enumerate(boulder_spots):
            bm_add_boulder(bm_rock, (rx_p, ry_p, z0 + rads[2] * 0.48), rads, seed=4950 + idx * 30 + bi, clamped_bounds=t_clamp)

        # 5. Vibrant Savanna Grass & Fern Tufts tucked around the boulders and crystal base
        for fi, (fx, fy, sc) in enumerate([
            (bx + rk_dir_x * 0.18, by + rk_dir_y * 0.02, 1.05),
            (bx - rk_dir_x * 0.22, by + rk_dir_y * 0.20, 0.92),
            (bx + rk_dir_x * 0.06, by - rk_dir_y * 0.26, 0.95),
            (bx - rk_dir_x * 0.24, by - rk_dir_y * 0.20, 0.85),
        ]):
            bm_add_vcol_fern_rosette(
                bm_grass, grass_col, (fx, fy, z0),
                scale=sc, fronds=6, base_hex="#2d5520", seed=4980 + idx * 20 + fi, clamped_bounds=t_clamp,
            )

    return [o for o in [
        finish_bm("CrystalBlock_Amethyst", bm_crys, mats["vib_crystal"]),
        finish_bm("CrystalBlock_AmethystHi", bm_crys_hi, mats["vib_crystal_hi"]),
        finish_bm("CrystalBlock_Boulders", bm_rock, mats["vcol_desert_rk"], bake_ao_hex="#5c5955", ground_z=z0, ao_range=0.18, ao_dark=0.36),
        finish_bm("CrystalBlock_Ferns", bm_grass, mats["vcol_foliage"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 5. 8 Substantial Obsidian Wakandan Rune Obelisks
# ---------------------------------------------------------------------------

def build_vibranium_obelisks(mats):
    """
    8 Substantial Matte-Obsidian Wakandan Rune Obelisks at:
      (6,5),(13,8),(6,8),(13,5),(9,2),(10,11),(13,2),(6,11)
    Stepped stone plinths, gold collar molding, tapered matte-obsidian monolith
    pillars (~1.14m tall), and bright electric-violet Wakandan rune columns on all 4 faces.
    """
    z0 = elev_z(0)
    bm_obs = bmesh.new()
    bm_plinth = bmesh.new()
    bm_gold = bmesh.new()
    bm_rune = bmesh.new()
    bm_rune_hi = bmesh.new()

    for (gx, gy) in OBELISK_TILES:
        bx, by = tile_xy(gx, gy, W, H)
        is_inner = (gx in (6, 13) and gy in (5, 8))
        bm_add_wakanda_obelisk(
            bm_obs, bm_plinth, bm_gold, bm_rune, bm_rune_hi,
            bx, by, z0,
            plinth_w=0.54,
            shaft_bot_w=0.285 if is_inner else 0.270,
            shaft_top_w=0.185 if is_inner else 0.175,
            shaft_h=0.86 if is_inner else 0.82,
            cap_h=0.18,
            plinth_h=0.115,
            glyph_scale=0.95,
        )

    return [o for o in [
        finish_bm("Obelisks_Shafts", bm_obs, mats["vcol_obsidian"], bake_ao_hex="#1c1d26", ground_z=z0, ao_range=0.40, ao_dark=0.34, top_lift=0.14),
        finish_bm("Obelisks_Plinths", bm_plinth, mats["vcol_obsidian"], bake_ao_hex="#282a36", ground_z=z0, ao_range=0.22, ao_dark=0.36, top_lift=0.12),
        finish_bm("Obelisks_GoldCollar", bm_gold, mats["vcol_gold"], bake_ao_hex="#cfa040", ground_z=z0 + 0.10),
        finish_bm("Obelisks_VibRunes", bm_rune, mats["vib_rune"]),
        finish_bm("Obelisks_VibRuneHi", bm_rune_hi, mats["vib_rune_hi"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 6. 16 Hindering Cover Tiles (4 Tribal Braziers + 12 Sandstone Chevron Walls)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    16 Sculpted Wakandan Hindering Cover Tiles (height <= 0.336m, center r >= 0.285m clear!):
      - 4 Glowing Bronze Tribal Fire Braziers flanking Central Mesa corners:
        (7,5), (12,5), (7,8), (12,8)
      - 12 Carved Warm-Sandstone Wakandan Chevron Dwarf Walls (`shared_limestone_artdeco` + AO):
        (4,5),(5,6),(5,9),(4,11),(8,10),(11,3),(14,4),(15,8),(14,8),(15,2),(7,4),(12,9)
    """
    z0 = elev_z(0)
    bm_wall_body = bmesh.new()
    bm_wall_relief = bmesh.new()
    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_obs = bmesh.new()
    bm_flame_o = bmesh.new()
    bm_flame_y = bmesh.new()
    bm_rock = bmesh.new()
    bm_grass = bmesh.new()
    grass_col = bm_grass.loops.layers.color.new("Col")

    def _add_tribal_wall(bx, by, edge_dir, length=0.82, seed=1):
        """
        Carved warm-sandstone Wakandan dwarf cover wall with stepped end-piers,
        beveled capstones, and raised interlocking triangular African chevron reliefs
        stepping >= 15mm proud (zero Z-fighting, total height = 0.324m <= 0.340m!).
        """
        off = 0.394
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

        # Main carved sandstone wall body + beveled upper coping capstone
        bm_add_box(bm_wall_body, lp(0.0, 0.0, 0.128), (length, 0.114, 0.270), rm, bevel=0.008)
        bm_add_box(bm_wall_body, lp(0.0, 0.0, 0.276), (length + 0.036, 0.140, 0.034), rm, bevel=0.008)
        # Stepped heavy end-piers with dark-ochre carved capstones
        for su in (-1.0, 1.0):
            pu = su * (length * 0.5 - 0.058)
            bm_add_box(bm_wall_body,   lp(pu, 0.0, 0.152), (0.136, 0.144, 0.314), rm, bevel=0.010)
            bm_add_box(bm_wall_relief, lp(pu, 0.0, 0.316), (0.150, 0.152, 0.022), rm, bevel=0.006)

        # Raised interlocking triangular African chevron reliefs on BOTH faces (>= 15mm proud!)
        inner_span = length - 0.22
        n_zig = 4
        step_u = inner_span / n_zig
        for sv in (-1.0, 1.0):
            y_out = sv * 0.068
            bm_add_box(bm_wall_relief, lp(0.0, y_out, 0.228), (inner_span + 0.04, 0.016, 0.020), rm)
            bm_add_box(bm_wall_relief, lp(0.0, y_out, 0.068), (inner_span + 0.04, 0.016, 0.020), rm)
            for k in range(n_zig):
                u_base = -inner_span * 0.5 + (k + 0.5) * step_u
                bm_add_box(bm_wall_relief, lp(u_base - step_u * 0.24, y_out + sv * 0.002, 0.148), (0.018, 0.016, 0.138), rm @ rot_deg(0, +27.0, 0))
                bm_add_box(bm_wall_relief, lp(u_base + step_u * 0.24, y_out + sv * 0.002, 0.148), (0.018, 0.016, 0.138), rm @ rot_deg(0, -27.0, 0))

        # Tiny savanna fern tuft tucked right at pier foot (strictly inside tile & r >= 0.32m)
        t_clamp = (bx - 0.478, bx + 0.478, by - 0.478, by + 0.478)
        bm_add_vcol_fern_rosette(
            bm_grass, grass_col, lp(-length * 0.42, 0.0, 0.0),
            scale=0.50, fronds=4, base_hex="#335726", seed=seed + 3, clamped_bounds=t_clamp, max_z=z0 + 0.320,
        )

    # 1. 4 Glowing Bronze Tribal Fire Braziers flanking the 4 diagonal corners of the Central Mesa
    for idx, (gx, gy) in enumerate(HIND_BRAZIER_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        t_clamp = (bx - 0.478, bx + 0.478, by - 0.478, by + 0.478)
        # Tuck toward the Central Mesa diagonal corner (r_clear >= 0.33m!)
        sx = 1.0 if bx < 0 else -1.0
        sy = -1.0 if by > 0 else 1.0
        bm_add_brazier(
            bm_bronze, bm_gold, bm_flame_o, bm_flame_y, bm_obs,
            (bx + sx * 0.332, by + sy * 0.332, z0), scale=0.94, seed=900 + idx * 13,
        )
        bm_add_boulder(bm_rock, (bx - sx * 0.36, by - sy * 0.36, z0 + 0.044), (0.078, 0.068, 0.056), seed=940 + idx, clamped_bounds=t_clamp, max_z=z0 + 0.320)
        bm_add_vcol_fern_rosette(bm_grass, grass_col, (bx - sx * 0.36, by + sy * 0.36, z0), scale=0.56, fronds=4, base_hex="#335726", seed=950 + idx, clamped_bounds=t_clamp, max_z=z0 + 0.320)

    # 2. 12 Carved Warm-Sandstone Wakandan Chevron Dwarf Walls (exact concept-art orientations!)
    wall_orient = {
        (4, 5):  "+Y",
        (5, 6):  "+Y",
        (5, 9):  "-Y",
        (4, 11): "+Y",
        (8, 10): "+Y",
        (11, 3): "-Y",
        (14, 4): "+Y",
        (15, 8): "-Y",
        (14, 8): "+Y",
        (15, 2): "-Y",
        (7, 4):  "+Y",
        (12, 9): "-Y",
    }
    for idx, (gx, gy) in enumerate(HIND_WALL_TILES):
        bx, by = tile_xy(gx, gy, W, H)
        _add_tribal_wall(bx, by, wall_orient[(gx, gy)], length=0.82, seed=800 + idx * 17)

    return [o for o in [
        finish_bm("Cover_TribalWalls", bm_wall_body, mats["sandstone_pbr"], box_uv_ao=1.4, ground_z=z0, ao_range=0.22, ao_dark=0.32, tint_srgb=(1.15, 0.91, 0.62)),
        finish_bm("Cover_TribalReliefs", bm_wall_relief, mats["sandstone_pbr"], box_uv_ao=1.4, ground_z=z0, ao_range=0.22, ao_dark=0.36, tint_srgb=(0.74, 0.50, 0.28)),
        finish_bm("Cover_DesertRocks", bm_rock, mats["vcol_desert_rk"], bake_ao_hex="#5c564e", ground_z=z0, ao_range=0.14, ao_dark=0.34),
        finish_bm("Cover_BrazierBronze", bm_bronze, mats["vcol_bronze"], bake_ao_hex="#7c5628", ground_z=z0),
        finish_bm("Cover_BrazierGold", bm_gold, mats["vcol_gold"], bake_ao_hex="#cfa03e", ground_z=z0),
        finish_bm("Cover_BrazierObs", bm_obs, mats["vcol_obsidian"], bake_ao_hex="#1c1d26", ground_z=z0),
        finish_bm("Cover_FlameAmber", bm_flame_o, mats["flame_amber"]),
        finish_bm("Cover_FlameCore", bm_flame_y, mats["flame_core"]),
        finish_bm("Cover_SavannaFerns", bm_grass, mats["vcol_foliage"]),
    ] if o is not None]


# ---------------------------------------------------------------------------
# 7. Sleek Matte-Black Display Plinth, Continuous Boundary-Flush Outer Cliffs,
#    4 Corner Waterfalls + 2 Mid-Side Cascades, 6 Fin-Spires & 8 Acacia Trees
# ---------------------------------------------------------------------------

def build_outer_canyon_rim_and_landmarks(mats):
    """
    Sculpts the sunlit Wakanda Citadel Basin outer rim strictly outside [-10,+10] x [-7,+7]:
      - Sleek matte-black beveled collector display plinth (`shared_black_marble` + AO)
      - OPEN & LOW central North (x=4..15) and South (x=4..15) entrance plazas!
      - Boundary-flush West & East stratified terracotta canyon escarpments rising
        seamlessly off the matte-black base directly behind x=0 and x=19 (ZERO gap!)
      - 4 Dramatic Corner Waterfall Coves (NW, NE, SW, SE) + 2 Mid-Side Cliff Cascades
        (mid-West near (0,3) & mid-East near (19,10)) with curved translucent aqua
        waterfalls, frothy white foam ribbons, glossy turquoise pools, wet boulders & ferns
      - 6 Sleek Tapered Gilded-Bronze & Obsidian Oval Wakandan Fin-Spires
      - 8 Branching Flat-Topped African Savanna Acacia Trees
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
    rim_x_out = 11.88
    rim_yn_out = 8.18
    rim_ys_out = 7.62

    # 1. Sleek Matte-Black Collector Display Plinth (`SLAB_BOT_Z = -0.380 .. -0.180`)
    tray_cy = (rim_yn_out - rim_ys_out) * 0.5
    tray_w = rim_x_out * 2.0 + 0.24
    tray_d = rim_yn_out + rim_ys_out + 0.24
    bm_add_box(bm_tray, (0.0, tray_cy, SLAB_BOT_Z + 0.095), (tray_w, tray_d, 0.190), bevel=0.030)

    # Clean dark-basalt stepped display apron framing open North & South edges + under cliff wings
    bm_add_box(bm_tray, (0.0,  (hh + 0.02 + rim_yn_out) * 0.5, -0.145), (tray_w - 0.14, rim_yn_out - hh - 0.02, 0.165), bevel=0.015)
    bm_add_box(bm_tray, (0.0, -(hh + 0.02 + rim_ys_out) * 0.5, -0.145), (tray_w - 0.14, rim_ys_out - hh - 0.02, 0.165), bevel=0.015)
    bm_add_box(bm_tray, ( (hw + 0.02 + rim_x_out) * 0.5, 0.0, -0.145), (rim_x_out - hw - 0.02, H + 0.08, 0.165), bevel=0.015)
    bm_add_box(bm_tray, (-(hw + 0.02 + rim_x_out) * 0.5, 0.0, -0.145), (rim_x_out - hw - 0.02, H + 0.08, 0.165), bevel=0.015)

    # Sleek matte-black upper bezel lip right along the OPEN central North & South plazas (z = -0.048, crisp!)
    bm_add_box(bm_tray, (0.0, +7.34, -0.095), (10.6, 0.62, 0.092), bevel=0.016)
    bm_add_box(bm_tray, (0.0, -7.28, -0.095), (11.6, 0.50, 0.092), bevel=0.016)

    # Exact regional XY clamping bounds (ZERO intrusion into [-10,+10] x [-7,+7], ZERO gap at West/East cliffs!)
    NORTH_NW_CLAMP = (-rim_x_out, -4.60, +7.03, rim_yn_out)
    NORTH_NE_CLAMP = (+4.60, +rim_x_out, +7.03, rim_yn_out)
    WEST_CLAMP     = (-rim_x_out, -10.02, -rim_ys_out, rim_yn_out)
    EAST_CLAMP     = (+10.02, +rim_x_out, -rim_ys_out, rim_yn_out)
    SOUTH_SW_CLAMP = (-rim_x_out, -5.60, -rim_ys_out, -7.03)
    SOUTH_SE_CLAMP = (+5.60, +rim_x_out, -rim_ys_out, -7.03)

    # 2. NW & NE CORNER WATERFALL HEADLANDS (OPEN CENTRAL NORTH PLAZA bx in [-4.6, +4.6]!)
    for side_s, clamp_n, sd_base in [(-1.0, NORTH_NW_CLAMP, 1000), (+1.0, NORTH_NE_CLAMP, 1100)]:
        headland_crags = [
            # (abs_x, cy, sx, sy, z_top, tiers, yaw, cap_h)
            (11.35, +7.75, 1.50, 1.15, 1.24, 3, +8.0,  0.14),  # High corner waterfall bastion
            (9.95,  +7.62, 1.85, 1.12, 1.02, 3, -6.0,  0.11),
            (8.35,  +7.58, 2.05, 1.12, 0.88, 3, +5.0,  0.09),  # Fin-Spire rocky promontory
            (6.65,  +7.55, 1.95, 1.06, 0.62, 3, -7.0,  0.06),  # Acacia terrace
            (5.30,  +7.42, 1.45, 0.82, 0.30, 2, +6.0,  0.00),  # Natural rocky taper into open North plaza
        ]
        for idx, (xa, cy, sx_c, sy_c, zt, nt, yaw, ch) in enumerate(headland_crags):
            cx_c = side_s * xa
            bm_add_stratified_crag(
                bm_cliff, (cx_c, cy), sx_c, sy_c, -0.20, zt,
                tiers=nt, segs=10, rot_yaw=yaw * side_s, top_scale=0.72, overhang=0.09,
                crown_relief=0.036, seed=sd_base + idx, clamped_bounds=clamp_n,
            )
            if ch > 0.0:
                bm_add_stratified_crag(
                    bm_cliff_cap, (cx_c, cy + 0.10), sx_c * 0.60, sy_c * 0.56, zt - 0.05, zt + ch,
                    tiers=2, segs=8, rot_yaw=-yaw * side_s * 0.5, top_scale=0.74, overhang=0.06,
                    crown_relief=0.025, seed=sd_base + 50 + idx, clamped_bounds=clamp_n,
                )

    # 3. BOUNDARY-FLUSH WEST & EAST STRATIFIED CANYON WALLS (flush behind x=0 & x=19!)
    #    Recessed waterfall coves at NW/NE (+6.35), SW/SE (-6.25), AND mid-West (+3.25) / mid-East (-3.25)!
    for side_s, clamp_b, sd_off in [(-1.0, WEST_CLAMP, 2000), (+1.0, EAST_CLAMP, 3000)]:
        # Asymmetric cascade pocket: West has mid-cascade at +3.25, East has mid-cascade at -3.25 (180-deg symmetric!)
        flank_crags = [
            # (by, sy, z_top, x_abs, sx, tiers, yaw, cap_h)
            (+7.45, 1.35, 1.24, 11.42, 1.15, 3, +7.0,  0.14),  # NW/NE Waterfall Headwall
            (+5.05, 1.55, 0.86, 11.02, 1.78, 3, -6.0,  0.09),  # Upper cliff Acacia terrace
            # Mid-North shoulder: on West this is the headwall behind mid-West cascade (+3.55), on East it's full cliff
            (+3.65, 1.35, 1.00, 11.40 if side_s < 0 else 11.00, 1.10 if side_s < 0 else 1.75, 3, +5.0, 0.10),
            # Continuous Boundary-Flush Tier-2 Canyon Rim Backdrop (by in [-2.4 .. +2.4], z = 0.96 .. 1.18!)
            (+2.20, 1.65, 1.06, 10.96, 1.85, 3, -5.0,  0.11),  # North Fin-Spire bastion
            (+0.75, 1.80, 1.16, 10.98, 1.88, 3, +6.0,  0.12),  # High central cliff crest
            (-0.75, 1.80, 1.16, 10.98, 1.88, 3, -6.0,  0.12),
            (-2.20, 1.65, 1.04, 10.96, 1.85, 3, +5.0,  0.11),  # South Fin-Spire bastion
            # Mid-South shoulder: on East this is the headwall behind mid-East cascade (-3.55), on West it's full cliff
            (-3.65, 1.35, 0.98, 11.40 if side_s > 0 else 11.00, 1.10 if side_s > 0 else 1.75, 3, -5.0, 0.09),
            (-4.95, 1.40, 0.82, 11.12, 1.58, 3, +6.0,  0.08),  # SW/SE Waterfall Shoulder + Acacia perch
            (-6.35, 1.40, 0.72, 11.48, 0.92, 3, -6.0,  0.06),  # Outer SW/SE Waterfall Headwall Crag
        ]
        for idx, (by_c, sy_c, zt, xa, sx_c, ntiers, yaw, ch) in enumerate(flank_crags):
            cx_c = side_s * xa
            bm_add_stratified_crag(
                bm_cliff, (cx_c, by_c), sx_c, sy_c, -0.20, zt,
                tiers=ntiers, segs=10, rot_yaw=yaw * side_s, top_scale=0.74, overhang=0.09,
                crown_relief=0.040, seed=sd_off + idx, clamped_bounds=clamp_b,
            )
            if ch > 0.0:
                bm_add_stratified_crag(
                    bm_cliff_cap, (cx_c + side_s * 0.14, by_c), sx_c * 0.58, sy_c * 0.58, zt - 0.05, zt + ch,
                    tiers=2, segs=8, rot_yaw=-yaw * side_s * 0.5, top_scale=0.74, overhang=0.06,
                    crown_relief=0.025, seed=sd_off + 50 + idx, clamped_bounds=clamp_b,
                )

    # 4. LOW SCULPTED SW & SE CORNER WATERFALL SHORES (OPEN CENTRAL SOUTH PLAZA bx in [-5.6, +5.6]!)
    for side_s, clamp_s, sd_s in [(-1.0, SOUTH_SW_CLAMP, 4000), (+1.0, SOUTH_SE_CLAMP, 4100)]:
        south_corner_crags = [
            # (abs_x, sx, z_top, yaw) — strictly low <= 0.28m so tabletop camera sightline stays crisp!
            (11.10, 1.65, 0.28, +6.0),
            (9.45,  1.85, 0.26, -5.0),
            (7.85,  1.85, 0.22, +4.0),
            (6.45,  1.45, 0.14, -4.0),  # Smooth rocky taper into open South entrance plaza!
        ]
        for idx, (xa, sw_c, zt_s, yaw) in enumerate(south_corner_crags):
            bm_add_stratified_crag(
                bm_cliff, (side_s * xa, -7.32), sw_c, 0.58, -0.20, zt_s,
                tiers=2, segs=8, rot_yaw=yaw * side_s, top_scale=0.78, overhang=0.05,
                crown_relief=0.014, seed=sd_s + idx, clamped_bounds=clamp_s, max_z=0.28,
            )

    # 5. Glowing Violet Vibranium Cliff Veins (`em=1.45`) Threading Outer Headlands, Side Cliffs & Corner Rocks!
    for p0, p1, nxy, sd in [
        ((-9.6, +7.08, 0.44), (-7.8, +7.08, 0.56), (0, -1), 701),
        ((-7.3, +7.10, 0.34), (-5.6, +7.10, 0.22), (0, -1), 702),
        ((+5.6, +7.10, 0.22), (+7.3, +7.10, 0.34), (0, -1), 703),
        ((+7.8, +7.08, 0.56), (+9.6, +7.08, 0.44), (0, -1), 704),
        ((-9.8, -7.54, 0.11), (-8.2, -7.54, 0.14), (0, -1), 705),
        ((-7.6, -7.54, 0.10), (-6.3, -7.54, 0.06), (0, -1), 706),
        ((+6.3, -7.54, 0.06), (+7.6, -7.54, 0.10), (0, -1), 707),
        ((+8.2, -7.54, 0.14), (+9.8, -7.54, 0.11), (0, -1), 708),
        # Side cliff flanks near upper & lower acacia terraces (strictly |x| >= 10.08 > 10.005!)
        ((-10.14, +5.45, 0.42), (-10.14, +4.25, 0.54), (+1, 0), 709),
        ((-10.14, -3.55, 0.46), (-10.14, -4.85, 0.34), (+1, 0), 710),
        ((+10.14, +4.85, 0.42), (+10.14, +3.55, 0.54), (-1, 0), 711),
        ((+10.14, -4.25, 0.46), (+10.14, -5.45, 0.34), (-1, 0), 712),
    ]:
        bm_add_jagged_vein_crack(bm_vein, p0, p1, nxy, amp_z=0.045, width=0.013, branch=True, seed=sd)

    # 6. 4 DRAMATIC CORNER WATERFALLS + 2 MID-SIDE CLIFF CASCADES & TURQUOISE POOLS!
    def _build_waterfall_cove(top_pos, pool_pos, pool_rx, pool_ry, drop_dir_xy, clamp_b, w_half=0.34, seed=1):
        rng = random.Random(seed)
        tx, ty, tz = top_pos
        px, py = pool_pos
        dx, dy = drop_dir_xy
        d_len = max(1e-4, math.hypot(dx, dy))
        ux, uy = dx / d_len, dy / d_len
        vx, vy = -uy, ux

        # Organic dark-rock-rimmed emerald-turquoise plunge pool
        segs_p = 12
        tmp_bed = bmesh.new()
        tmp_surf = bmesh.new()
        bed_bot, bed_top = [], []
        srf_bot, srf_top = [], []
        p_ang0 = rng.uniform(0, 6.28)
        mnx, mxx, mny, mxy = clamp_b
        for i in range(segs_p):
            a = 2.0 * math.pi * i / segs_p
            wob = 1.0 + 0.14 * math.sin(a * 2.0 + p_ang0) + 0.08 * math.cos(a * 3.0 - p_ang0)
            wx_o = max(mnx + 0.04, min(mxx - 0.04, px + math.cos(a) * pool_rx * wob))
            wy_o = max(mny + 0.04, min(mxy - 0.04, py + math.sin(a) * pool_ry * wob))
            bed_bot.append(tmp_bed.verts.new(Vector((wx_o, wy_o, -0.18))))
            bed_top.append(tmp_bed.verts.new(Vector((wx_o, wy_o, -0.14))))
            wx_s = px + (wx_o - px) * 0.94
            wy_s = py + (wy_o - py) * 0.94
            srf_bot.append(tmp_surf.verts.new(Vector((wx_s, wy_s, -0.032))))
            srf_top.append(tmp_surf.verts.new(Vector((wx_s, wy_s, -0.010))))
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

        # Upper turquoise feed pool perched in cliff cleft
        bm_add_cyl(bm_wpool, (tx - ux * 0.12, ty - uy * 0.12, tz - 0.022), w_half * 0.88, w_half * 0.92, 0.034, segs=8)

        # Wet dark rocks & arched dark-emerald riverside fern tufts ringing the plunge cove
        n_rk = 9
        for k in range(n_rk):
            a = 2.0 * math.pi * k / n_rk + rng.uniform(-0.14, 0.14)
            wob = 1.0 + 0.12 * math.sin(a * 2.0 + p_ang0)
            rx_k = px + math.cos(a) * (pool_rx * wob + 0.06)
            ry_k = py + math.sin(a) * (pool_ry * wob + 0.06)
            if abs(rx_k) < 10.10 and abs(ry_k) < 7.10:
                continue
            r_h = 0.11 if ry_k < -6.85 else rng.uniform(0.14, 0.24)
            bm_add_boulder(bm_wet_rock, (rx_k, ry_k, r_h * 0.42), (0.18, 0.15, r_h * 0.78), seed=seed + 30 + k, clamped_bounds=clamp_b)
            if k % 2 == 0 and ry_k > -6.80:
                bm_add_vcol_fern_rosette(
                    bm_foliage, fol_col, (rx_k - math.cos(a) * 0.03, ry_k - math.sin(a) * 0.03, r_h * 0.65),
                    scale=rng.uniform(0.85, 1.18), fronds=5, base_hex="#1f4419", seed=seed + 100 + k, clamped_bounds=clamp_b,
                )

        # Sculpted Curved Fluted Translucent Aqua Waterfall Sheet
        thick = 0.042
        v_steps = 6
        u_cols = 6
        tmp_wf = bmesh.new()
        front_grid, back_grid = [], []
        span_xy = math.hypot(px - tx, py - ty) * 0.78
        for i in range(v_steps + 1):
            t = i / float(v_steps)
            horiz = span_xy * (0.06 + 0.94 * t)
            cz = tz * (1.0 - (t ** 1.72)) + (-0.026) * (t ** 1.72)
            wh = w_half * (0.76 + 0.46 * t)
            frow, brow = [], []
            for j in range(u_cols + 1):
                s_u = -1.0 + 2.0 * (j / float(u_cols))
                flute = 0.020 * math.sin(j * 2.15 + seed) * math.sin(t * math.pi)
                bow = 0.028 * (1.0 - s_u * s_u)
                lat = s_u * wh
                cx_i = max(mnx + 0.02, min(mxx - 0.02, tx + ux * (horiz + bow + flute) + vx * lat))
                cy_i = max(mny + 0.02, min(mxy - 0.02, ty + uy * (horiz + bow + flute) + vy * lat))
                frow.append(tmp_wf.verts.new(Vector((cx_i + ux * thick * 0.5, cy_i + uy * thick * 0.5, cz))))
                brow.append(tmp_wf.verts.new(Vector((cx_i - ux * thick * 0.5, cy_i - uy * thick * 0.5, cz))))
            front_grid.append(frow)
            back_grid.append(brow)

        for i in range(v_steps):
            for j in range(u_cols):
                tmp_wf.faces.new((front_grid[i][j], front_grid[i][j + 1], front_grid[i + 1][j + 1], front_grid[i + 1][j]))
                tmp_wf.faces.new((back_grid[i][j + 1], back_grid[i][j], back_grid[i + 1][j], back_grid[i + 1][j + 1]))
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

        # 5 Curved Frothy White-Foam Cascade Ribbons riding proud of waterfall face
        for fi, sv_frac in enumerate((-0.72, -0.36, 0.0, +0.36, +0.72)):
            f_pts, f_rads = [], []
            for i in range(v_steps + 1):
                t = i / float(v_steps)
                horiz = span_xy * (0.06 + 0.94 * t) + thick * 0.5 + 0.024
                bow = 0.028 * (1.0 - sv_frac * sv_frac)
                cz = tz * (1.0 - (t ** 1.72)) + (-0.010) * (t ** 1.72)
                wh = w_half * (0.76 + 0.46 * t)
                lat = sv_frac * wh
                fx_p = max(mnx + 0.02, min(mxx - 0.02, tx + ux * (horiz + bow) + vx * lat))
                fy_p = max(mny + 0.02, min(mxy - 0.02, ty + uy * (horiz + bow) + vy * lat))
                f_pts.append((fx_p, fy_p, cz))
                f_rads.append(0.022 * (0.85 + 0.35 * t) * (1.12 if fi == 2 else 0.86))
            bm_add_tube(bm_wfoam, f_pts, f_rads, segs=4, cap_ends=True)

        # Foamy crest lip + bubbling splash-foam halo & mist billows
        imp_x = max(mnx + 0.14, min(mxx - 0.14, tx + ux * span_xy))
        imp_y = max(mny + 0.14, min(mxy - 0.14, ty + uy * span_xy))
        bm_add_boulder(bm_wfoam, (tx + ux * 0.04, ty + uy * 0.04, tz + 0.010), (w_half * 0.85, 0.15, 0.052), seed=seed + 70, clamped_bounds=clamp_b)
        bm_add_torus(bm_wfoam, (imp_x, imp_y, 0.012), w_half * 0.82, w_half * 0.68, 0.038, major_seg=12, minor_seg=4)
        for k in range(5):
            a = k * (2.0 * math.pi / 5.0) + 0.25
            bm_add_boulder(
                bm_wfoam,
                (imp_x + math.cos(a) * w_half * 0.56, imp_y + math.sin(a) * w_half * 0.48, 0.050),
                (0.10, 0.09, 0.060), seed=seed + 80 + k, clamped_bounds=clamp_b,
            )

    # 4 Dramatic Corner Waterfall Coves (NW, NE, SW, SE)
    _build_waterfall_cove((-11.30, +7.22, 1.16), (-10.82, +6.28), 0.68, 0.72, (+0.48, -1.00), WEST_CLAMP, w_half=0.35, seed=510)
    _build_waterfall_cove((+11.30, +7.22, 1.16), (+10.82, +6.28), 0.68, 0.72, (-0.48, -1.00), EAST_CLAMP, w_half=0.35, seed=520)
    _build_waterfall_cove((-11.30, -5.45, 0.74), (-10.78, -6.32), 0.66, 0.68, (+0.52, -0.88), WEST_CLAMP, w_half=0.32, seed=530)
    _build_waterfall_cove((+11.30, -5.45, 0.74), (+10.78, -6.32), 0.66, 0.68, (-0.52, -0.88), EAST_CLAMP, w_half=0.32, seed=540)

    # 2 Mid-Side Cliff Cascades (mid-West near (0,3) [by=+3.5] & mid-East near (19,10) [by=-3.5]!)
    _build_waterfall_cove((-11.24, +3.65, 0.96), (-10.58, +3.28), 0.46, 0.50, (+0.92, -0.45), WEST_CLAMP, w_half=0.24, seed=550)
    _build_waterfall_cove((+11.24, -3.65, 0.96), (+10.58, -3.28), 0.46, 0.50, (-0.92, +0.45), EAST_CLAMP, w_half=0.24, seed=560)

    # 7. 8 BRANCHING FLAT-TOPPED AFRICAN SAVANNA ACACIA TREES (MATCHING CONCEPT ART 8-FOR-8!)
    def _build_acacia_tree(cx, cy, z_base, outward_dir, clamp_b, scale=1.0, seed=1):
        """Natural gnarled African Savanna Acacia Tree with multi-branch Y-forks & flat umbrella foliage."""
        rng = random.Random(seed)
        s = scale
        ox, oy = outward_dir
        px_o, py_o = -oy, ox
        mnx, mxx, mny, mxy = clamp_b

        def _cl_pt(v):
            return Vector((max(mnx + 0.08, min(mxx - 0.08, v.x)), max(mny + 0.08, min(mxy - 0.08, v.y)), v.z))

        for rk in range(3):
            ra = math.radians(rk * 120.0 + rng.uniform(-20, 20))
            rp0 = _cl_pt(Vector((cx + math.cos(ra) * 0.15 * s, cy + math.sin(ra) * 0.15 * s, z_base - 0.06)))
            rp1 = _cl_pt(Vector((cx + math.cos(ra) * 0.05 * s, cy + math.sin(ra) * 0.05 * s, z_base + 0.08 * s)))
            bm_add_tube(bm_bark, [rp0, rp1], [0.030 * s, 0.042 * s], segs=5, cap_ends=True)

        twist = rng.uniform(-0.07, 0.07) * s
        trunk_pts = [
            _cl_pt(Vector((cx, cy, z_base - 0.06))),
            _cl_pt(Vector((cx + ox * 0.04 * s + px_o * twist, cy + oy * 0.04 * s + py_o * twist, z_base + 0.18 * s))),
            _cl_pt(Vector((cx + ox * 0.11 * s - px_o * twist * 0.6, cy + oy * 0.11 * s - py_o * twist * 0.6, z_base + 0.36 * s))),
            _cl_pt(Vector((cx + ox * 0.15 * s, cy + oy * 0.15 * s, z_base + 0.50 * s))),
        ]
        bm_add_tube(bm_bark, trunk_pts, [0.074 * s, 0.056 * s, 0.042 * s, 0.032 * s], segs=6, cap_ends=True)

        fork_p = trunk_pts[-1]
        savanna_greens = ["#25401b", "#2f5022", "#355c25", "#3f6a29", "#4b762f"]
        canopy_nodes = []
        n_branches = 5
        for k in range(n_branches):
            ang = math.radians(k * (360.0 / n_branches) + rng.uniform(-18, 18))
            dx_b, dy_b = math.cos(ang), math.sin(ang)
            inward_dot = -(dx_b * ox + dy_b * oy)
            reach = (0.28 if inward_dot > 0.30 else 0.48) * s * rng.uniform(0.88, 1.08)
            dh = rng.uniform(0.16, 0.23) * s
            mid_p = _cl_pt(fork_p + Vector((dx_b * reach * 0.52, dy_b * reach * 0.52, dh * 0.62)))
            tip_p = _cl_pt(fork_p + Vector((dx_b * reach, dy_b * reach, dh)))
            bm_add_tube(bm_bark, [fork_p, mid_p, tip_p], [0.026 * s, 0.018 * s, 0.011 * s], segs=4, cap_ends=True)
            canopy_nodes.append((tip_p, 1.0))

            if k % 2 == 0:
                side_ang = ang + (0.48 if (k % 2 == 0) else -0.48)
                sub_reach = reach * 0.54
                sub_tip = _cl_pt(mid_p + Vector((math.cos(side_ang) * sub_reach, math.sin(side_ang) * sub_reach, rng.uniform(0.08, 0.13) * s)))
                bm_add_tube(bm_bark, [mid_p, sub_tip], [0.016 * s, 0.009 * s], segs=4, cap_ends=True)
                canopy_nodes.append((sub_tip, 0.84))

        # Flat-topped layered savanna umbrella leaf clusters (12-14 rich tufts per tree!)
        top_z_base = fork_p.z + 0.21 * s
        for ci in range(3):
            ca = math.radians(ci * 120.0 + rng.uniform(-25, 25))
            cr = rng.uniform(0.06, 0.16) * s
            cp = _cl_pt(Vector((fork_p.x + math.cos(ca) * cr, fork_p.y + math.sin(ca) * cr, top_z_base + rng.uniform(-0.01, 0.04) * s)))
            bm_add_vcol_leaf_tuft(
                bm_foliage, fol_col, (cp.x, cp.y, cp.z),
                rx=rng.uniform(0.20, 0.27) * s, ry=rng.uniform(0.18, 0.24) * s, rz=rng.uniform(0.056, 0.078) * s,
                base_hex=savanna_greens[2 + (ci % 3)], seed=seed * 31 + ci, clamped_bounds=clamp_b,
            )

        for ni, (node_p, w_sc) in enumerate(canopy_nodes):
            bm_add_vcol_leaf_tuft(
                bm_foliage, fol_col, (node_p.x, node_p.y, node_p.z + 0.016 * s),
                rx=rng.uniform(0.18, 0.25) * s * w_sc, ry=rng.uniform(0.16, 0.23) * s * w_sc, rz=rng.uniform(0.048, 0.068) * s,
                base_hex=savanna_greens[ni % 2], seed=seed * 53 + ni * 7, clamped_bounds=clamp_b,
            )
            if ni < 5:
                off_a = rng.uniform(0, 6.28)
                up_p = _cl_pt(Vector((node_p.x + math.cos(off_a) * 0.06 * s, node_p.y + math.sin(off_a) * 0.06 * s, node_p.z + 0.048 * s)))
                bm_add_vcol_leaf_tuft(
                    bm_foliage, fol_col, (up_p.x, up_p.y, up_p.z),
                    rx=rng.uniform(0.15, 0.21) * s * w_sc, ry=rng.uniform(0.14, 0.19) * s * w_sc, rz=rng.uniform(0.044, 0.060) * s,
                    base_hex=savanna_greens[2 + (ni % 3)], seed=seed * 71 + ni * 11, clamped_bounds=clamp_b,
                )

    acacia_defs = [
        # 1. NW North ridge (east of NW spire)
        (-6.50,  +7.58, 0.62, ( 0.0, +1.0), NORTH_NW_CLAMP, 1.06, 601),
        # 2. NW West cliff (between NW waterfall & mid-West cascade)
        (-11.00, +5.05, 0.86, (-1.0,  0.0), WEST_CLAMP,     1.10, 602),
        # 3. SW West cliff (above SW waterfall cove)
        (-11.08, -4.75, 0.80, (-1.0,  0.0), WEST_CLAMP,     1.06, 603),
        # 4. SW South corner rocky shore (compact framing acacia far left!)
        (-8.60,  -7.32, 0.24, (-0.3, -1.0), SOUTH_SW_CLAMP, 0.78, 604),
        # 5. NE North ridge (west of NE spire)
        (+6.50,  +7.58, 0.62, ( 0.0, +1.0), NORTH_NE_CLAMP, 1.06, 605),
        # 6. NE East cliff (below NE waterfall cove)
        (+11.00, +4.95, 0.86, (+1.0,  0.0), EAST_CLAMP,     1.10, 606),
        # 7. SE East cliff (above SE waterfall cove)
        (+11.08, -4.95, 0.80, (+1.0,  0.0), EAST_CLAMP,     1.06, 607),
        # 8. SE South corner rocky shore (compact framing acacia far right!)
        (+8.60,  -7.32, 0.24, (+0.3, -1.0), SOUTH_SE_CLAMP, 0.78, 608),
    ]
    for ax, ay, az, odir, cl_b, asc, asd in acacia_defs:
        _build_acacia_tree(ax, ay, az, outward_dir=odir, clamp_b=cl_b, scale=asc, seed=asd)

    # 8. 6 SLEEK TAPERED GILDED-BRONZE & OBSIDIAN OVAL WAKANDAN FIN-SPIRES!
    def _build_afrofuturist_fin_spire(cx, cy, z_base, height=1.45, yaw_deg=0.0):
        rm = rot_deg(0.0, 0.0, yaw_deg)

        def lp(lx, ly, lz):
            return Vector((cx, cy, z_base)) + rm @ Vector((lx, ly, lz))

        bm_add_cyl(bm_spire_dark, (cx, cy, z_base + 0.025), 0.30, 0.24, 0.14, segs=8)
        bm_add_cyl(bm_spire_gold, (cx, cy, z_base + 0.105), 0.25, 0.23, 0.028, segs=8)

        fin_levels = [
            (0.06, 0.046, 0.215, 0.130),
            (0.22, 0.054, 0.245, 0.145),
            (0.45, 0.050, 0.218, 0.128),
            (0.68, 0.038, 0.162, 0.096),
            (0.86, 0.020, 0.090, 0.054),
            (1.00, 0.004, 0.018, 0.014),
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

            outer_pts = [lp(sx * (x_out + 0.015), 0.0, t_h * height) for t_h, _, x_out, _ in fin_levels]
            bm_add_tube(bm_spire_gold, outer_pts, [0.024, 0.028, 0.024, 0.018, 0.014, 0.008], segs=4, cap_ends=True)
            inner_pts = [lp(sx * (x_in - 0.006), 0.0, t_h * height) for t_h, x_in, _, _ in fin_levels[:-1]]
            bm_add_tube(bm_spire_gold, inner_pts, [0.012, 0.013, 0.012, 0.010, 0.008], segs=4, cap_ends=True)

        core_pts = [
            lp(0.0, 0.0, 0.06 * height),
            lp(0.0, 0.0, 0.35 * height),
            lp(0.0, 0.0, 0.68 * height),
            lp(0.0, 0.0, 0.94 * height),
            lp(0.0, 0.0, 1.03 * height),
        ]
        bm_add_tube(bm_spire_gold, core_pts, [0.036, 0.034, 0.026, 0.015, 0.006], segs=6, cap_ends=True)

    spire_defs = [
        (-8.40,  +7.60, 0.88, 1.46,  16.0),  # 1. NW North Promontory
        (+8.40,  +7.60, 0.88, 1.46, -16.0),  # 2. NE North Promontory
        (-11.05, +2.35, 1.06, 1.42,  90.0),  # 3. West-North Cliff Rim (right beside mid-West cascade!)
        (-11.05, -2.05, 1.04, 1.38,  90.0),  # 4. West-South Cliff Rim
        (+11.05, +2.05, 1.06, 1.42, -90.0),  # 5. East-North Cliff Rim
        (+11.05, -2.35, 1.04, 1.38, -90.0),  # 6. East-South Cliff Rim (right beside mid-East cascade!)
    ]
    for sx, sy, sz, sh, syaw in spire_defs:
        _build_afrofuturist_fin_spire(sx, sy, sz, height=sh, yaw_deg=syaw)

    # 9. Arched Dark-Emerald Cliffside Ferns & Corner Grass Tufts
    fern_spots = [
        (-10.42, +7.05, 0.24, 1.15, WEST_CLAMP,     1201),
        (-10.42, +5.55, 0.28, 1.18, WEST_CLAMP,     1202),
        (+10.42, +7.05, 0.24, 1.15, EAST_CLAMP,     1203),
        (+10.42, +5.55, 0.28, 1.18, EAST_CLAMP,     1204),
        (-10.42, -5.20, 0.24, 1.12, WEST_CLAMP,     1205),
        (+10.42, -5.20, 0.24, 1.12, EAST_CLAMP,     1206),
        (-7.30,  +7.18, 0.72, 1.10, NORTH_NW_CLAMP, 1207),
        (+7.30,  +7.18, 0.72, 1.10, NORTH_NE_CLAMP, 1208),
        (-10.38, +0.40, 1.08, 1.10, WEST_CLAMP,     1209),
        (+10.38, -0.40, 1.08, 1.10, EAST_CLAMP,     1210),
        (-7.35,  -7.24, 0.20, 0.80, SOUTH_SW_CLAMP, 1211),
        (+7.35,  -7.24, 0.20, 0.80, SOUTH_SE_CLAMP, 1212),
    ]
    for bx_s, by_s, bz_s, fsc, cl_b, sd in fern_spots:
        bm_add_vcol_fern_rosette(bm_foliage, fol_col, (bx_s, by_s, bz_s), scale=fsc, fronds=5, base_hex="#26471d", seed=sd, clamped_bounds=cl_b)

    return [o for o in [
        finish_bm("Rim_BasaltTray", bm_tray, mats["tray_pbr"], box_uv_ao=2.4, ground_z=SLAB_BOT_Z, ao_range=0.16, ao_dark=0.28, tint_srgb=(0.15, 0.16, 0.20)),
        finish_bm("Rim_TerracottaCliffs", bm_cliff, mats["cliff_pbr"], box_uv_ao=2.4, ground_z=0.0, ao_range=0.45, ao_dark=0.38, underside_dark=0.32, top_lift=0.09, tint_srgb=(1.05, 0.90, 0.78)),
        finish_bm("Rim_TerracottaCaps", bm_cliff_cap, mats["cliff_pbr"], box_uv_ao=2.2, ground_z=0.40, ao_range=0.30, ao_dark=0.28, underside_dark=0.26, top_lift=0.12, tint_srgb=(1.12, 0.98, 0.86)),
        finish_bm("Rim_WetPoolRocks", bm_wet_rock, mats["cliff_pbr"], box_uv_ao=1.8, ground_z=-0.12, ao_range=0.26, ao_dark=0.40, tint_srgb=(0.62, 0.54, 0.48)),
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
    z2 = elev_z(2)

    rim_intrusion = 0.0
    south_center_max_z = -99.0
    talon_max_off = 0.0
    crystal_max_off = 0.0
    obelisk_max_off = 0.0
    hind_max_z = -99.0
    hind_min_r = 99.0
    hind_max_off = 0.0
    summit_trim_min_r = 99.0

    talon_centers = [tile_xy(gx, gy, W, H) for gx, gy in TALON_TILES]
    crystal_centers = [tile_xy(gx, gy, W, H) for gx, gy in CRYSTAL_BLOCK_TILES]
    obelisk_centers = [tile_xy(gx, gy, W, H) for gx, gy in OBELISK_TILES]
    hind_centers = [tile_xy(gx, gy, W, H) for gx, gy in HINDERING_TILES]
    summit_centers = [tile_xy(gx, gy, W, H) for gx, gy in MESA_T2_TILES]

    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wp = mw @ v.co
            if o.name.startswith("Rim_"):
                if wp.z > SLAB_BOT_Z + 0.195 and abs(wp.x) < W * 0.5 + 0.005 and abs(wp.y) < H * 0.5 + 0.005:
                    intr = min(W * 0.5 + 0.005 - abs(wp.x), H * 0.5 + 0.005 - abs(wp.y))
                    rim_intrusion = max(rim_intrusion, intr)
                if wp.y < -(H * 0.5 + 0.02) and abs(wp.x) <= 5.5:
                    south_center_max_z = max(south_center_max_z, wp.z)
            elif o.name.startswith("Talon_"):
                best_off = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in talon_centers)
                talon_max_off = max(talon_max_off, best_off)
            elif o.name.startswith("CrystalBlock_"):
                best_off = min(max(abs(wp.x - cx), abs(wp.y - cy)) for cx, cy in crystal_centers)
                crystal_max_off = max(crystal_max_off, best_off)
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
            elif o.name.startswith("Mesa_") and "Stair" not in o.name and wp.z > z2 + 0.005:
                best_r = min(math.hypot(wp.x - cx, wp.y - cy) for cx, cy in summit_centers)
                summit_trim_min_r = min(summit_trim_min_r, best_r)

    print(f"[QA CHECK] Outer Rim playable intrusion   = {rim_intrusion:.4f} (contract == 0.0000)")
    print(f"[QA CHECK] South Open Center Rim max Z    = {south_center_max_z:.4f} (contract <= 0.0500)")
    print(f"[QA CHECK] Royal Talon max half-extent    = {talon_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Amethyst Crystal max extent    = {crystal_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Obelisks max half-extent       = {obelisk_max_off:.4f} (contract <= 0.4800)")
    print(f"[QA CHECK] Hindering height               = {hind_max_z - z0:.4f} (<= 0.3400), min r = {hind_min_r:.4f} (>= 0.2800), max off = {hind_max_off:.4f} (<= 0.4900)")
    print(f"[QA CHECK] Tier-2 Summit trim min r       = {summit_trim_min_r:.4f} (contract >= 0.4400)")

    assert rim_intrusion == 0.0, f"Rim intrudes into playable grid by {rim_intrusion:.4f}m!"
    assert south_center_max_z <= 0.050, f"Open South center rim too tall! max Z = {south_center_max_z:.4f}m"
    assert talon_max_off <= 0.480, f"Talon Fighter spills outside blocking tile! {talon_max_off:.4f}m"
    assert crystal_max_off <= 0.480, f"Amethyst Crystal spills outside blocking tile! {crystal_max_off:.4f}m"
    assert obelisk_max_off <= 0.480, f"Obelisk spills outside blocking tile! {obelisk_max_off:.4f}m"
    assert (hind_max_z - z0) <= 0.340, f"Hindering cover too tall! {hind_max_z - z0:.4f}m"
    assert hind_min_r >= 0.280, f"Hindering cover clips tile center! r = {hind_min_r:.4f}m"
    assert hind_max_off <= 0.490, f"Hindering cover spills outside tile! {hind_max_off:.4f}m"
    assert summit_trim_min_r >= 0.440, f"Tier-2 Summit trim clips tile center! r = {summit_trim_min_r:.4f}m"


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Draco Optimization + 4-Panel Studio Audit Sheet
# ---------------------------------------------------------------------------

def main():
    clear_scene()
    mats = build_materials()

    sections = {
        "board":    build_board_surface(mats),
        "elev":     build_elevated_mesa_and_cliffs(mats),
        "talons":   build_royal_talon_fighters(mats),
        "crystals": build_amethyst_crystal_formations(mats),
        "obelisk":  build_vibranium_obelisks(mats),
        "cover":    build_hindering_cover(mats),
        "rim":      build_outer_canyon_rim_and_landmarks(mats),
    }

    objs = []
    tot_verts = 0
    tot_tris = 0
    for sname, slist in sections.items():
        clean = [o for o in slist if o is not None]
        nv = sum(len(o.data.vertices) for o in clean if o.type == 'MESH')
        nt = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in clean if o.type == 'MESH')
        tot_verts += nv
        tot_tris += nt
        print(f"  [BUDGET] {sname:10s}: {nv:6d} verts, {nt:6d} tris ({len(clean):2d} meshes)")
        objs.extend(clean)
    print(f"  [TOTAL ] {'ALL':10s}: {tot_verts:6d} verts, {tot_tris:6d} tris ({len(objs):2d} meshes)")
    assert tot_verts < 58000, f"Desktop vertex count {tot_verts} exceeds 58,000 budget!"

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
            "Mesa_Summit",
            "Mesa_Brazier",
            "Mesa_Flame",
            "Mesa_Vibranium",
            "CliffW_Stair",
            "CliffE_Stair",
            "Talon_",
            "CrystalBlock_",
            "Obelisks_",
            "Cover_",
            "Rim_Basalt",
            "Rim_Spires",
            "Rim_Water",
            "Rim_Vibranium",
        ),
        mobile_max_verts=21500,
    )

    mob_json = os.path.join(mobile_dir, "diorama_wakanda.json")
    with open(mob_json, "r", encoding="utf-8") as mf:
        md = json.load(mf)
    print(f"[WAKANDA MOBILE] vCount={md['vCount']} (<58000 Uint16-safe), tCount={md['tCount']}")
    assert md["vCount"] < 58000, f"Mobile vertex count {md['vCount']} exceeds 58,000 Uint16-safe limit!"

    p0, p1, b0, b1 = optimize_one(glb_path)
    print(
        f"[OPTIMIZE] diorama_wakanda.glb | prims: {p0} -> {p1} | "
        f"size: {b0/1024:.1f}KB -> {b1/1024:.1f}KB ({b0/max(1,b1):.1f}x smaller!)"
    )

    sample_markers = [
        (9, 13, 0, "#3b82f6"),  # Hero South Royal Avenue spawn (elev 0)
        (9, 6,  2, "#a855f7"),  # Central Warrior's Mesa Tier-2 Summit (elev 2!)
        (8, 6,  1, "#f59e0b"),  # Central Mesa Tier-1 Ring (elev 1)
        (0, 6,  2, "#ec4899"),  # West Boundary-Flush Tier-2 Cliff Rim (elev 2!)
        (18, 7, 1, "#10b981"),  # East Boundary-Flush Tier-1 Cliff Terrace (elev 1)
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers)


if __name__ == "__main__":
    main()
