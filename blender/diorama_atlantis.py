"""
HERO-TABLETOP — Full-3D Sculpted Diorama Board:
  `diorama_atlantis` — "Atlantis Royal Reef" (14 x 10)

Exact Tactical Grid Contract (TILE_SIZE = 1.0, ELEV_H = 0.45):
  - W = 14, H = 10
  - Recessed Abyssal Ocean Trench (12 tiles, omitted from tile_specs, trench floor at z = -0.26):
      (6,0),(7,0),(6,1),(7,1), (6,4),(7,4),(6,5),(7,5), (6,8),(7,8),(6,9),(7,9)
  - Twin Ancient Stone & Bronze Aqueduct Bridges (8 tiles, elev = 0, walkable deck z = -0.008):
      North Bridge: (6,2),(7,2),(6,3),(7,3)
      South Bridge: (6,6),(7,6),(6,7),(7,7)
  - Elevated Stepped Pearl-Marble Royal Terraces (12 tiles, elev = 1, flat walkable top z = 0.442):
      West Royal Terrace: (0,3),(1,3),(0,4),(1,4),(0,5),(1,5) + stairs East into (2,4) & South into (1,6)
      East Royal Terrace: (12,4),(13,4),(12,5),(13,5),(12,6),(13,6) + stairs West into (11,5) & North into (12,3)
  - Heroic Blocking Landmarks (8 tiles, fit cleanly inside their tile footprint):
      2 Golden-Bronze & Cyan Crystal Trident Monuments: (1,2) & (12,7)  (z <= 1.85)
      2 Luminous Atlantean Glass Biodome Pods:          (3,3) & (10,6)
      2 Vibrant Sculpted Pink & Turquoise Coral Arches: (2,7) & (11,2)
      2 Sunken Ruined Marble Temple Columns & Lintel:   (4,1) & (9,8)
  - Hindering Stealth Cover (12 tiles, z <= 0.34, rim-clustered so tile centers stay clear):
      (5,1),(5,3),(5,5),(5,7),(8,2),(8,4),(8,6),(8,8),(3,6),(10,3),(2,1),(11,8)
  - Ornate Antique-Gold & Verdigris-Bronze Atlantean Scroll-Wave Perimeter Frame + Outer Reef Kelp.
"""

import json
import math
import os
import random
import sys
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from sculpt_core import (
    clear_scene,
    link_obj,
    set_smooth,
)
from diorama_core import (
    CHASM_Z,
    ELEV_H,
    SLAB_BOT_Z,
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

TRENCH_TILES = {
    (6, 0), (7, 0), (6, 1), (7, 1),
    (6, 4), (7, 4), (6, 5), (7, 5),
    (6, 8), (7, 8), (6, 9), (7, 9),
}
NORTH_BRIDGE = {(6, 2), (7, 2), (6, 3), (7, 3)}
SOUTH_BRIDGE = {(6, 6), (7, 6), (6, 7), (7, 7)}
BRIDGE_TILES = NORTH_BRIDGE | SOUTH_BRIDGE

WEST_TERRACE = {(0, 3), (1, 3), (0, 4), (1, 4), (0, 5), (1, 5)}
EAST_TERRACE = {(12, 4), (13, 4), (12, 5), (13, 5), (12, 6), (13, 6)}
TERRACE_TILES = WEST_TERRACE | EAST_TERRACE

TRIDENT_TILES = {(1, 2), (12, 7)}
BIODOME_TILES = {(3, 3), (10, 6)}
CORAL_ARCH_TILES = {(2, 7), (11, 2)}
RUIN_TILES = {(4, 1), (9, 8)}
BLOCKING_TILES = TRIDENT_TILES | BIODOME_TILES | CORAL_ARCH_TILES | RUIN_TILES

HINDERING_TILES = {
    (5, 1), (5, 3), (5, 5), (5, 7),
    (8, 2), (8, 4), (8, 6), (8, 8),
    (3, 6), (10, 3), (2, 1), (11, 8),
}

STAIR_LANDING_TILES = {(2, 4), (1, 6), (11, 5), (12, 3)}

# Strict Contract Assertions
assert len(TRENCH_TILES) == 12
assert len(BRIDGE_TILES) == 8
assert len(TERRACE_TILES) == 12
assert len(BLOCKING_TILES) == 8
assert len(HINDERING_TILES) == 12
assert not (TRENCH_TILES & BRIDGE_TILES)
assert not (TRENCH_TILES & TERRACE_TILES)
assert not (TRENCH_TILES & BLOCKING_TILES)
assert not (TRENCH_TILES & HINDERING_TILES)
assert not (BRIDGE_TILES & TERRACE_TILES)
assert not (BRIDGE_TILES & BLOCKING_TILES)
assert not (BRIDGE_TILES & HINDERING_TILES)
assert not (TERRACE_TILES & BLOCKING_TILES)
assert not (TERRACE_TILES & HINDERING_TILES)
assert not (BLOCKING_TILES & HINDERING_TILES)
assert not (STAIR_LANDING_TILES & (TRENCH_TILES | BRIDGE_TILES | TERRACE_TILES | BLOCKING_TILES | HINDERING_TILES))


# ---------------------------------------------------------------------------
# Lean Reusable BMesh Sculpting Primitives
# ---------------------------------------------------------------------------

def _new_obj_from_bm(name, bm, mat, smooth=False, recalc=True):
    if recalc and len(bm.faces) > 0:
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


def _rot_z(yaw_rad):
    return Matrix.Rotation(yaw_rad, 3, 'Z')


def _bm_add_box(bm, center, size, rot_mat3=None, top_scale=1.0):
    """Crisp 8-vert box with optional trapezoidal top taper."""
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    ts = top_scale
    local = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)), Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx * ts, -hy * ts, hz)), Vector((hx * ts, -hy * ts, hz)),
        Vector((hx * ts, hy * ts, hz)), Vector((-hx * ts, hy * ts, hz)),
    ]
    c = Vector(center)
    vs = [bm.verts.new((rot_mat3 @ p if rot_mat3 is not None else p) + c) for p in local]
    bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
    bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[1], vs[2], vs[6], vs[5]))
    bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
    bm.faces.new((vs[3], vs[0], vs[4], vs[7]))


def _bm_add_cyl(bm, center, r_bot, r_top, height, segs=10, rot_mat3=None, cap_bot=True, cap_top=True):
    """Add a clean tapered cylinder centered at `center` along local Z."""
    hz = height * 0.5
    c = Vector(center)
    bot_v = []
    top_v = []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        pb = Vector((ca * r_bot, sa * r_bot, -hz))
        pt = Vector((ca * r_top, sa * r_top, +hz))
        if rot_mat3 is not None:
            pb = rot_mat3 @ pb
            pt = rot_mat3 @ pt
        bot_v.append(bm.verts.new(pb + c))
        top_v.append(bm.verts.new(pt + c))
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((bot_v[k], bot_v[nk], top_v[nk], top_v[k]))
    if cap_bot:
        bm.faces.new(list(reversed(bot_v)))
    if cap_top:
        bm.faces.new(top_v)


def _bm_add_fluted_column(bm, base_pt, radius, height, flutes=10, taper=0.90, slant_dir=None, slant_amp=0.0, rot_mat3=None):
    """Sculpt a true classical fluted Atlantean marble column (alternating concave flutes & fillets)."""
    n_pts = flutes * 2
    bp = Vector(base_pt)
    rings = []
    steps = 3 if slant_amp > 0.001 else 2
    for si in range(steps):
        t = si / (steps - 1)
        ring = []
        for k in range(n_pts):
            a = 2.0 * math.pi * k / n_pts
            flute_mult = 1.0 if (k % 2 == 0) else 0.87
            r = radius * (1.0 - (1.0 - taper) * t) * flute_mult
            z_local = height * t
            if si == steps - 1 and slant_amp > 0.001 and slant_dir is not None:
                sx, sy = slant_dir
                proj = math.cos(a) * sx + math.sin(a) * sy
                jagged = 0.015 * math.sin(a * 3.0 + 0.7)
                z_local += proj * slant_amp + jagged
            p = Vector((math.cos(a) * r, math.sin(a) * r, z_local))
            if rot_mat3 is not None:
                p = rot_mat3 @ p
            ring.append(bm.verts.new(bp + p))
        rings.append(ring)
    for si in range(len(rings) - 1):
        ra, rb = rings[si], rings[si + 1]
        for k in range(n_pts):
            nk = (k + 1) % n_pts
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def _bm_add_rock(bm, center, radii, seed=1, subdivs=1, z_floor=None, flat_top=None, rot_mat3=None):
    """Chiseled faceted reef boulder / coral mound directly into bm."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radii
    c = Vector(center)
    vmap = {}
    for v in tmp.verts:
        n = 0.80 + 0.38 * rng.random()
        p = Vector((v.co.x * rx * n, v.co.y * ry * n, v.co.z * rz * n))
        if rot_mat3 is not None:
            p = rot_mat3 @ p
        p += c
        if z_floor is not None and p.z < z_floor:
            p.z = z_floor
        if flat_top is not None and p.z > flat_top:
            p.z = flat_top
        vmap[v.index] = bm.verts.new(p)
    for f in tmp.faces:
        bm.faces.new([vmap[v.index] for v in f.verts])
    tmp.free()


def _bm_add_tube(bm, points, radii, segs=6, cap_ends=True):
    """Parallel-transport swept tube directly into an existing bmesh."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return
    tans = []
    for i in range(len(pts)):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tans.append(t if t.length > 1e-5 else Vector((0, 0, 1)))
    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()
    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _bm_add_crystal_shard(bm, base_pt, height, radius, tilt_vec=Vector((0, 0, 1)), sides=5, z_max=None):
    """Sharp faceted Atlantean crystal prism tapering to a crisp pyramid point."""
    axis = Vector(tilt_vec).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.z) > 0.85 else Vector((0, 0, 1))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    bp = Vector(base_pt)
    shaft_h = height * 0.68
    tip_pt = bp + axis * height
    if z_max is not None and tip_pt.z > z_max:
        scale = max(0.25, (z_max - bp.z) / max(0.01, tip_pt.z - bp.z))
        height *= scale
        shaft_h = height * 0.68
        tip_pt = bp + axis * height

    r_bot = []
    r_mid = []
    for k in range(sides):
        a = 2.0 * math.pi * k / sides
        radial = u * math.cos(a) + v * math.sin(a)
        r_bot.append(bm.verts.new(bp + radial * (radius * 0.82)))
        r_mid.append(bm.verts.new(bp + axis * shaft_h + radial * radius))
    v_tip = bm.verts.new(tip_pt)
    for k in range(sides):
        nk = (k + 1) % sides
        bm.faces.new((r_bot[k], r_bot[nk], r_mid[nk], r_mid[k]))
        bm.faces.new((r_mid[k], r_mid[nk], v_tip))
    bm.faces.new(list(reversed(r_bot)))


def _bm_add_kelp_blade(bm, base_pt, yaw_rad, height, width, lean_r=0.08, wave_amp=0.032, phase=0.0, segs=4, z_max=None):
    """
    Graceful swaying double-sided underwater kelp ribbon blade with raised central rib
    and organic S-wave curvature! Lean vertex count (4*(segs-1)+1 verts per blade).
    """
    bp = Vector(base_pt)
    if z_max is not None:
        height = min(height, max(0.06, z_max - bp.z))
    fdir = Vector((math.cos(yaw_rad), math.sin(yaw_rad), 0.0))
    sdir = Vector((-math.sin(yaw_rad), math.cos(yaw_rad), 0.0))

    rows = []
    for i in range(segs + 1):
        t = i / segs
        pz = bp.z + height * t
        if z_max is not None and pz > z_max:
            pz = z_max
        sway_f = lean_r * (t ** 1.32) + wave_amp * math.sin(t * math.pi * 1.9 + phase)
        sway_s = wave_amp * 0.78 * math.cos(t * math.pi * 1.65 + phase * 1.3)
        center = Vector((bp.x, bp.y, pz)) + fdir * sway_f + sdir * sway_s
        if i == segs:
            rows.append([bm.verts.new(center)])
        else:
            wm = math.sin(max(0.16, t) * math.pi * 0.85)
            hw = width * 0.5 * (0.42 + 0.72 * wm)
            thick = 0.011 * (1.0 - 0.50 * t)
            curl = 0.018 * math.sin(t * math.pi * 2.4 + phase)
            vl = bm.verts.new(center - sdir * hw + fdir * curl)
            vr = bm.verts.new(center + sdir * hw - fdir * curl)
            vf = bm.verts.new(center + fdir * thick)
            vb = bm.verts.new(center - fdir * thick)
            rows.append([vl, vf, vr, vb])

    for i in range(len(rows) - 2):
        r0, r1 = rows[i], rows[i + 1]
        bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        bm.faces.new((r0[1], r0[2], r1[2], r1[1]))
        bm.faces.new((r1[0], r1[3], r0[3], r0[0]))
        bm.faces.new((r1[3], r1[2], r0[2], r0[3]))
    rl = rows[-2]
    tip = rows[-1][0]
    bm.faces.new((rl[0], rl[1], tip))
    bm.faces.new((rl[1], rl[2], tip))
    bm.faces.new((tip, rl[3], rl[0]))
    bm.faces.new((tip, rl[2], rl[3]))


def _bm_add_kelp_cluster(bm_deep, bm_bright, center, count=6, min_h=0.16, max_h=0.31, spread=0.08, width_scale=1.0, lean_mult=1.0, seed=1, z_max=None, out_bias=None, segs=4):
    """Layered lush bioluminescent kelp tuft alternating deep emerald & sunlit aqua blades."""
    rng = random.Random(seed)
    c = Vector(center)
    for i in range(count):
        ang = (2.0 * math.pi * i / count) + rng.uniform(-0.26, 0.26)
        r_off = rng.uniform(0.015, spread)
        ox = math.cos(ang) * r_off
        oy = math.sin(ang) * r_off
        # Layered low-mid-tall cascade so fronds fan organically instead of looking like vertical spikes!
        tier = (i % 3) / 2.0
        h = min_h + (max_h - min_h) * (0.25 + 0.75 * tier) * rng.uniform(0.88, 1.10)
        h = min(max_h, max(min_h * 0.72, h))
        w = rng.uniform(0.090, 0.142) * width_scale * (0.86 + 0.30 * (h / max(0.1, max_h)))
        lean_yaw = ang if out_bias is None else (math.atan2(out_bias[1], out_bias[0]) + rng.uniform(-1.05, 1.05))
        lean_r = rng.uniform(0.085, 0.185) * lean_mult * (0.55 + 0.55 * (h / max(0.15, max_h)))
        tgt = bm_bright if (i % 3 != 0) else bm_deep
        _bm_add_kelp_blade(
            tgt,
            (c.x + ox, c.y + oy, c.z),
            lean_yaw,
            h,
            w,
            lean_r=lean_r,
            wave_amp=rng.uniform(0.032, 0.056),
            phase=rng.uniform(0.0, 6.28),
            segs=segs,
            z_max=z_max,
        )


def _bm_add_coral_fan(bm, base_pt, yaw_rad, scale=1.0, seed=1, z_max=None):
    """Branching sculpted organic sea-fan / staghorn coral cluster (3-5 forked coral twigs)."""
    rng = random.Random(seed)
    bp = Vector(base_pt)
    fdir = Vector((math.cos(yaw_rad), math.sin(yaw_rad), 0.0))
    sdir = Vector((-math.sin(yaw_rad), math.cos(yaw_rad), 0.0))
    branches = [
        (-0.55, 0.16, 0.024, 0.011),
        (-0.22, 0.23, 0.027, 0.012),
        ( 0.14, 0.25, 0.028, 0.012),
        ( 0.50, 0.17, 0.024, 0.011),
    ]
    for s_ang, bh, r0, r1 in branches:
        h = bh * scale * rng.uniform(0.88, 1.14)
        spread_s = s_ang * 0.18 * scale
        fwd_lean = rng.uniform(-0.04, 0.05) * scale
        p0 = bp + Vector((0, 0, -0.01))
        p1 = bp + sdir * (spread_s * 0.45) + fdir * (fwd_lean * 0.4) + Vector((0, 0, h * 0.52))
        p2 = bp + sdir * spread_s + fdir * fwd_lean + Vector((0, 0, h))
        if z_max is not None:
            p1.z = min(p1.z, z_max - 0.02)
            p2.z = min(p2.z, z_max)
        _bm_add_tube(bm, [p0, p1, p2], [r0 * scale, (r0 + r1) * 0.52 * scale, r1 * scale], segs=5, cap_ends=True)
        # Small lateral fork on taller central twigs
        if bh > 0.20:
            side_sign = 1.0 if s_ang >= 0 else -1.0
            p3 = p1 + sdir * (side_sign * 0.075 * scale) + Vector((0, 0, h * 0.36))
            if z_max is not None:
                p3.z = min(p3.z, z_max)
            _bm_add_tube(bm, [p1, p3], [r1 * 1.15 * scale, r1 * 0.72 * scale], segs=5, cap_ends=True)


def _bm_add_anemone(bm_base, bm_tips, center, scale=1.0, seed=1, z_max=None):
    """Fleshy sculpted coral-reef sea anemone cushion crowned by radial polyp tentacles."""
    rng = random.Random(seed)
    c = Vector(center)
    _bm_add_rock(
        bm_base,
        (c.x, c.y, c.z + 0.028 * scale),
        (0.088 * scale, 0.088 * scale, 0.045 * scale),
        seed=seed,
        subdivs=1,
        z_floor=c.z - 0.012,
    )
    n_tent = 7
    for i in range(n_tent):
        a = (2.0 * math.pi * i / n_tent) + rng.uniform(-0.18, 0.18)
        r_in = 0.028 * scale
        r_out = 0.095 * scale * rng.uniform(0.85, 1.15)
        h_tip = 0.115 * scale * rng.uniform(0.85, 1.18)
        p0 = Vector((c.x + math.cos(a) * r_in, c.y + math.sin(a) * r_in, c.z + 0.045 * scale))
        p1 = Vector((c.x + math.cos(a) * r_out, c.y + math.sin(a) * r_out, c.z + h_tip))
        if z_max is not None:
            p1.z = min(p1.z, z_max)
        _bm_add_tube(bm_tips, [p0, p1], [0.020 * scale, 0.010 * scale], segs=5, cap_ends=True)


def _bm_add_giant_clam(bm_outer, bm_inner, bm_pearl, center, yaw_rad, scale=1.0):
    """
    Iconic fluted Giant Atlantean Pearl-Clam Shell resting slightly open with a glowing pearl orb!
    """
    c = Vector(center)
    rz = _rot_z(yaw_rad)

    def add_valve(bm_ext, bm_int, tilt_x_rad, z_off):
        rot = rz @ Matrix.Rotation(tilt_x_rad, 3, 'X')
        # Fan of 5 sculpted radiating shell flutes
        ribs = 6
        fan_span = math.radians(122)
        hinge = Vector((0.0, -0.055 * scale, 0.0))
        outer_top = []
        outer_bot = []
        mid_top = []
        for k in range(ribs + 1):
            a = -fan_span * 0.5 + fan_span * (k / ribs)
            rad = (0.145 + (0.016 if k % 2 == 0 else -0.008)) * scale
            rib_z = (0.018 if k % 2 == 0 else -0.006) * scale
            pm = Vector((math.sin(a) * rad * 0.52, -0.055 * scale + math.cos(a) * rad * 0.52, rib_z * 0.6))
            po = Vector((math.sin(a) * rad, -0.055 * scale + math.cos(a) * rad, rib_z))
            pb = Vector((math.sin(a) * rad * 0.96, -0.055 * scale + math.cos(a) * rad * 0.96, rib_z - 0.022 * scale))
            mid_top.append(pm)
            outer_top.append(po)
            outer_bot.append(pb)

        def _xform(pt):
            return c + Vector((0, 0, z_off)) + (rot @ pt)

        # Exterior fluted shell
        vh_b = bm_ext.verts.new(_xform(hinge + Vector((0, 0, -0.022 * scale))))
        vb_m = [bm_ext.verts.new(_xform(p + Vector((0, 0, -0.020 * scale)))) for p in mid_top]
        vb_o = [bm_ext.verts.new(_xform(p)) for p in outer_bot]
        vt_o = [bm_ext.verts.new(_xform(p)) for p in outer_top]
        for k in range(ribs):
            bm_ext.faces.new((vh_b, vb_m[k + 1], vb_m[k]))
            bm_ext.faces.new((vb_m[k], vb_m[k + 1], vb_o[k + 1], vb_o[k]))
            bm_ext.faces.new((vb_o[k], vb_o[k + 1], vt_o[k + 1], vt_o[k]))

        # Warm pearl-blush concave interior
        vh_i = bm_int.verts.new(_xform(hinge + Vector((0, 0, 0.004 * scale))))
        vi_m = [bm_int.verts.new(_xform(p + Vector((0, 0, 0.002 * scale)))) for p in mid_top]
        vi_o = [bm_int.verts.new(_xform(p)) for p in outer_top]
        for k in range(ribs):
            bm_int.faces.new((vh_i, vi_m[k], vi_m[k + 1]))
            bm_int.faces.new((vi_m[k], vi_o[k], vi_o[k + 1], vi_m[k + 1]))

    # Lower resting valve (tilted subtly upward toward front) + Upper open valve hinged open ~58 deg
    add_valve(bm_outer, bm_inner, math.radians(-8), 0.028 * scale)
    add_valve(bm_outer, bm_inner, math.radians(56), 0.036 * scale)

    # Luminous lustrous pearl nestled inside the open clam!
    pearl_pos = c + (rz @ Vector((0.0, 0.015 * scale, 0.056 * scale)))
    _bm_add_rock(bm_pearl, pearl_pos, (0.044 * scale, 0.044 * scale, 0.044 * scale), seed=19, subdivs=1)


# ---------------------------------------------------------------------------
# 1. Carved 14x10 Sunlit Caustic Flagstone & Pearl-Marble Board Surface
# ---------------------------------------------------------------------------

def build_terrain_surface(mats):
    rng = random.Random(1410)
    tile_specs = {}

    def near_trench(gx, gy):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (gx + dx, gy + dy) in TRENCH_TILES:
                return True
        return False

    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in TRENCH_TILES:
                tile_specs[(gx, gy)] = {'z_top': None}
                continue

            wave = math.sin(gx * 0.65 + gy * 0.52) * math.cos(gx * 0.42 - gy * 0.78)
            jitter = rng.uniform(-0.028, 0.028) + wave * 0.024
            warm = rng.uniform(-0.016, 0.018) + wave * 0.014

            if (gx, gy) in TERRACE_TILES:
                # Elevated sunlit pearl-cream royal Atlantean marble deck!
                top = hex_vary("#dce8e2", jitter * 0.45, warm + 0.010)
                side = hex_vary("#9cbab6", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(1),
                    'z_bot': -0.04,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.034,
                    'bevel_z': 0.022,
                    'shrink': 0.008,
                }
            elif (gx, gy) in BRIDGE_TILES:
                # Arched pearl-marble aqueduct bridge deck (thin soffit so sapphire trench glows underneath!)
                top = hex_vary("#cbe0da", jitter * 0.48, warm + 0.008)
                side = hex_vary("#82a5a4", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': -0.068,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.034,
                    'bevel_z': 0.020,
                    'shrink': 0.010,
                }
            elif near_trench(gx, gy):
                # Deep turquoise reef bank bordering the Abyssal Trench
                top = hex_vary("#297b91", jitter * 0.75, warm)
                side = hex_vary("#164352", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.032,
                    'bevel_z': 0.020,
                    'shrink': 0.008,
                }
            elif (gx, gy) in BIODOME_TILES:
                top = hex_vary("#48b4c4", jitter * 0.55, warm + 0.018)
                side = hex_vary("#215f70", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.030,
                    'bevel_z': 0.018,
                    'shrink': 0.008,
                }
            else:
                base_hex = "#3f9fb5" if wave > 0.15 else ("#2f8399" if wave < -0.2 else "#3896ab")
                top = hex_vary(base_hex, jitter * 0.72, warm)
                side = hex_vary("#1d5466", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.030,
                    'bevel_z': 0.018,
                    'shrink': 0.008,
                }

    board_obj = build_carved_board_surface(
        "Board_Surface",
        W,
        H,
        tile_specs,
        mats["board_pbr"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["marble_pbr"],
        wall_uv_scale=1.5,
    )

    # Solid underwater dark-teal mortar backing under West & East solid halves (never under trench bx in [-1,+1]!)
    bm_m = bmesh.new()
    _bm_add_box(bm_m, (-4.0, 0.0, -0.055), (5.98, H - 0.02, 0.05))
    _bm_add_box(bm_m, (+4.0, 0.0, -0.055), (5.98, H - 0.02, 0.05))
    mortar_obj = _new_obj_from_bm("Board_MortarBack", bm_m, mats["mortar"])

    # Ultra-flat tiny seafloor shells & pebbles strictly outside r > 0.44 on scattered clear ground tiles!
    bm_peb = bmesh.new()
    rng_sc = random.Random(8842)
    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in (TRENCH_TILES | BRIDGE_TILES | TERRACE_TILES | BLOCKING_TILES | HINDERING_TILES | STAIR_LANDING_TILES):
                continue
            if rng_sc.random() > 0.28:
                continue
            bx, by = tile_xy(gx, gy, W, H)
            sx = rng_sc.choice((-1.0, 1.0))
            sy = rng_sc.choice((-1.0, 1.0))
            cx = bx + sx * rng_sc.uniform(0.42, 0.46)
            cy = by + sy * rng_sc.uniform(0.42, 0.46)
            _bm_add_rock(
                bm_peb,
                (cx, cy, -0.004),
                (rng_sc.uniform(0.048, 0.078), rng_sc.uniform(0.044, 0.072), 0.013),
                seed=rng_sc.randint(1, 9999),
                subdivs=1,
                z_floor=-0.014,
                flat_top=0.010,
            )
    peb_obj = _new_obj_from_bm("Board_SeaPebbles", bm_peb, mats["reef_rock"])
    return [board_obj, mortar_obj, peb_obj]


# ---------------------------------------------------------------------------
# 2. Recessed Glowing Sapphire Abyssal Ocean Trench & Stepped Underwater Reefs
# ---------------------------------------------------------------------------

def build_abyssal_trench(mats):
    """
    Continuous recessed glowing sapphire Abyssal Ocean Trench running North-South (bx in [-1, +1], z = -0.26)
    with EXPLICITLY upward-facing normals (never calls recalc_face_normals on open sheet!),
    flanked by stepped underwater rocky reef ledges, coral clusters & glowing cyan crystal buds inside the cavity.
    """
    objs = []
    x0, x1 = -1.04, 1.04
    y0, y1 = -5.03, 5.03

    # 2A. Open Undulating Sapphire Trench Sheet (z = -0.260 +/- 0.006)
    bm_tr = bmesh.new()
    nx, ny = 8, 30
    grid = []
    for iy in range(ny + 1):
        py = y0 + (y1 - y0) * (iy / ny)
        row = []
        for ix in range(nx + 1):
            px = x0 + (x1 - x0) * (ix / nx)
            swell = 0.004 * math.sin(py * 1.45 + px * 2.3) * math.cos(py * 0.72 - px * 1.6)
            row.append(bm_tr.verts.new(Vector((px, py, CHASM_Z + swell))))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            # Counter-clockwise viewed from +Z so normal points straight UP!
            bm_tr.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))

    bm_tr.normal_update()
    for f in bm_tr.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
        assert f.normal.z > 0.0, f"Trench face normal not pointing UP: {f.normal}"

    trench_obj = _new_obj_from_bm("Board_TrenchSurface", bm_tr, mats["trench_pbr"], smooth=True, recalc=False)
    apply_board_planar_uv(trench_obj, W, H)
    objs.append(trench_obj)

    # 2B. Stepped Underwater Rocky Reef Ledges & Coral Clusters Clinging to Trench Cliffs
    # Strictly inside bx in [-0.99, +0.99], z in [-0.26..-0.018] so walkable bank tiles stay 100% crisp!
    bm_rock = bmesh.new()
    bm_pink = bmesh.new()
    bm_teal = bmesh.new()
    bm_crys = bmesh.new()
    rng = random.Random(5204)

    pool_spans = [
        (3.08, 4.92, 0.4),   # North Abyssal Pool
        (-0.92, 0.92, 1.9),  # Center Abyssal Pool
        (-4.92, -3.08, 3.5), # South Abyssal Pool
    ]

    for y_start, y_end, phase in pool_spans:
        for bank_sign in (-1.0, 1.0):  # -1 = West cliff (bx=-1.0), +1 = East cliff (bx=+1.0)
            x_wall = bank_sign * 0.995
            inward = -bank_sign
            n_crags = 6
            for i in range(n_crags):
                t = (i + 0.5) / n_crags
                py = y_start + (y_end - y_start) * t + rng.uniform(-0.06, 0.06)
                spur = max(0.0, math.sin(py * 1.4 + phase + bank_sign * 0.9)) * 0.16
                protrude = 0.09 + spur + rng.uniform(0.0, 0.07)
                px = x_wall + inward * (protrude * 0.72)
                rx = rng.uniform(0.12, 0.18) + spur * 0.45
                ry = rng.uniform(0.20, 0.30)
                rz = rng.uniform(0.18, 0.24)
                sd = rng.randint(1, 99999)
                # Upper underwater cliff ledge
                _bm_add_rock(
                    bm_rock,
                    (px, py, -0.175),
                    (rx, ry, rz),
                    seed=sd,
                    subdivs=1,
                    z_floor=SLAB_BOT_Z + 0.03,
                    flat_top=-0.018,
                )
                # Stepped lower underwater coral shelf jutting deeper toward trench floor
                if i % 2 == 0 or spur > 0.07:
                    shelf_x = x_wall + inward * (protrude + 0.12)
                    _bm_add_rock(
                        bm_rock,
                        (shelf_x, py + rng.uniform(-0.05, 0.05), -0.215),
                        (rx * 0.78, ry * 0.76, 0.095),
                        seed=sd + 13,
                        subdivs=1,
                        z_floor=SLAB_BOT_Z + 0.03,
                        flat_top=-0.125,
                    )
                    # Clinging colorful reef coral polyps & glowing underwater cyan crystals!
                    if i % 2 == 0:
                        coral_bm = bm_pink if ((i + (1 if bank_sign > 0 else 0)) % 3 == 0) else bm_teal
                        _bm_add_rock(
                            coral_bm,
                            (shelf_x + inward * 0.04, py, -0.128),
                            (0.092, 0.108, 0.068),
                            seed=sd + 29,
                            subdivs=1,
                            flat_top=-0.045,
                        )
                    if i in (1, 3, 4):
                        c_dir = Vector((inward * 0.38, rng.uniform(-0.2, 0.2), 0.90))
                        _bm_add_crystal_shard(
                            bm_crys,
                            (shelf_x + inward * 0.03, py, -0.22),
                            rng.uniform(0.15, 0.22),
                            rng.uniform(0.036, 0.048),
                            tilt_vec=c_dir,
                            sides=5,
                            z_max=-0.035,
                        )

    # Underwater sunken reef rock outcrop along trench edges (keeps bright caustic water center open!)
    for idx, (rx_p, ry_p, r_sz) in enumerate([
        (-0.56, 4.15, 0.16), (0.58, 3.65, 0.15),
        (-0.55, 0.25, 0.17), (0.54, -0.35, 0.16),
        (-0.58, -3.72, 0.16), (0.56, -4.25, 0.15),
    ]):
        _bm_add_rock(bm_rock, (rx_p, ry_p, -0.245), (r_sz, r_sz * 1.15, 0.100), seed=910 + idx, subdivs=1, z_floor=SLAB_BOT_Z + 0.03, flat_top=-0.150)
        _bm_add_crystal_shard(bm_crys, (rx_p, ry_p, -0.21), 0.145, 0.034, Vector((0.15 * (-1 if rx_p > 0 else 1), 0.1, 0.96)), sides=5, z_max=-0.05)

    # Iconic sunken Atlantean bronze treasure chest resting on the South Abyssal Trench seabed ledge!
    bm_chest = bmesh.new()
    bm_chest_g = bmesh.new()
    cr_rot = _rot_z(math.radians(28))
    _bm_add_box(bm_chest, (-0.42, -4.42, -0.205), (0.26, 0.16, 0.11), rot_mat3=cr_rot)
    _bm_add_cyl(bm_chest, (-0.42, -4.42, -0.150), 0.078, 0.078, 0.25, segs=8, rot_mat3=cr_rot @ Matrix.Rotation(math.radians(90), 3, 'Y'))
    _bm_add_box(bm_chest_g, (-0.42, -4.42, -0.175), (0.275, 0.175, 0.022), rot_mat3=cr_rot)
    _bm_add_box(bm_chest_g, (-0.42, -4.42, -0.205), (0.045, 0.178, 0.125), rot_mat3=cr_rot)

    objs.append(_new_obj_from_bm("Board_TrenchReefRock", bm_rock, mats["reef_rock"]))
    objs.append(_new_obj_from_bm("Board_TrenchCoralPink", bm_pink, mats["coral_pink"]))
    objs.append(_new_obj_from_bm("Board_TrenchCoralTeal", bm_teal, mats["coral_teal"]))
    objs.append(_new_obj_from_bm("Board_TrenchCrystals", bm_crys, mats["cyan_crystal"]))
    objs.append(_new_obj_from_bm("Board_TrenchChest", bm_chest, mats["antique_bronze"]))
    objs.append(_new_obj_from_bm("Board_TrenchChestGold", bm_chest_g, mats["sea_gold"]))
    return objs


# ---------------------------------------------------------------------------
# 3. Twin Ancient Pearl-Marble & Riveted Bronze Aqueduct Bridges (North & South)
# ---------------------------------------------------------------------------

def build_aqueduct_bridge(name, cy, mats):
    """
    Ancient Atlantean arched pearl-marble & bronze aqueduct bridge spanning East-West across bx in [-1, +1]:
      - Barrel arch vault + proud carved voussoir arch ribs (`mat_marble`, `apply_box_uv(1.5)`) + sea-gold keystone!
      - Low carved marble parapet curbs + antique-gold coping strictly at |by - cy| in [0.945, 1.00]
        (>= 0.445m from tile centers cy +/- 0.5 -> r < 0.42 100% unobstructed!)
      - Iconic riveted antique-bronze Atlantean underwater conduit pipes curving cleanly alongside
        both outer edges (by = cy +/- 1.032, radius 0.066 -> inner clearance 0.466m >= 0.43m!)
        with flanged bronze collars, verdigris patina bands, mounting brackets & glowing aqua pressure rings!
    """
    objs = []
    bm_marble = bmesh.new()
    bm_gold = bmesh.new()
    bm_bronze = bmesh.new()
    bm_verd = bmesh.new()
    bm_glow = bmesh.new()

    # 3A. Continuous Parabolic Pearl-Marble Arch Barrel Vault underneath the deck (z = -0.263 .. -0.068)
    # Single stitched solid arch spandrel & barrel — ZERO overlapping segments, lower poly, crisp silhouette!
    arch_segs = 10
    z_deck_bot = -0.068
    half_y = 0.965

    prof_x = []
    prof_za = []
    for k in range(arch_segs + 1):
        t = -1.0 + 2.0 * (k / arch_segs)
        prof_x.append(t * 1.02)
        prof_za.append(-0.088 - 0.175 * (t * t))

    top_n, top_s = [], []
    bot_n, bot_s = [], []
    for k in range(arch_segs + 1):
        xk, zk = prof_x[k], prof_za[k]
        top_s.append(bm_marble.verts.new(Vector((xk, cy - half_y, z_deck_bot))))
        top_n.append(bm_marble.verts.new(Vector((xk, cy + half_y, z_deck_bot))))
        bot_s.append(bm_marble.verts.new(Vector((xk, cy - half_y, zk))))
        bot_n.append(bm_marble.verts.new(Vector((xk, cy + half_y, zk))))

    for i in range(arch_segs):
        # Top soffit deck, bottom curved barrel vault, and North/South spandrel faces
        bm_marble.faces.new((top_s[i], top_s[i + 1], top_n[i + 1], top_n[i]))
        bm_marble.faces.new((bot_n[i], bot_n[i + 1], bot_s[i + 1], bot_s[i]))
        bm_marble.faces.new((bot_s[i], bot_s[i + 1], top_s[i + 1], top_s[i]))
        bm_marble.faces.new((top_n[i], top_n[i + 1], bot_n[i + 1], bot_n[i]))
    # End caps at x = +/- 1.02
    bm_marble.faces.new((bot_n[0], bot_s[0], top_s[0], top_n[0]))
    bm_marble.faces.new((bot_s[-1], bot_n[-1], top_n[-1], top_s[-1]))

    # Proud carved voussoir arch rib stones protruding cleanly outside cy +/- half_y (non-overlapping!)
    for i in range(arch_segs):
        x0, x1 = prof_x[i], prof_x[i + 1]
        za0, za1 = prof_za[i], prof_za[i + 1]
        xm = 0.5 * (x0 + x1)
        dx = abs(x1 - x0)
        zm_a = 0.5 * (za0 + za1)
        ang = math.atan2(za1 - za0, x1 - x0)
        rot_y = Matrix.Rotation(-ang, 3, 'Y')
        for sy in (-1.0, 1.0):
            _bm_add_box(bm_marble, (xm, cy + sy * (half_y + 0.022), zm_a + 0.012), (dx * 0.84, 0.044, 0.064), rot_mat3=rot_y)

    # Sturdy stepped marble abutment piers anchoring both bridge ends into the trench walls (12mm below arch top!)
    for sx in (-1.0, 1.0):
        _bm_add_box(bm_marble, (sx * 0.96, cy, -0.192), (0.18, 2.04, 0.224))
        _bm_add_box(bm_gold, (sx * 0.96, cy, -0.067), (0.20, 2.07, 0.026))

    # Proud burnished sea-gold Atlantean keystones at arch crowns (top +0.012, 20mm proud of bridge surface -0.008!)
    for sy in (-1.0, 1.0):
        _bm_add_box(bm_gold, (0.0, cy + sy * (half_y + 0.036), -0.052), (0.20, 0.075, 0.128), top_scale=1.18)
        _bm_add_box(bm_glow, (0.0, cy + sy * (half_y + 0.080), -0.052), (0.075, 0.024, 0.052))

    # 3B. Low Carved Marble Parapet Curbs + Sea-Gold Coping strictly along outer N & S edges
    # Inner face at |by - cy| = 0.945 -> 0.445m from tile center cy +/- 0.5!
    for sy in (-1.0, 1.0):
        y_curb = cy + sy * 0.974
        _bm_add_box(bm_marble, (0.0, y_curb, 0.032), (1.92, 0.056, 0.088))
        _bm_add_box(bm_gold, (0.0, y_curb, 0.082), (1.94, 0.068, 0.024))
        # Stepped corner bollards at bx = +/- 0.955, by = cy +/- 0.965 (dist to center > 0.64m!)
        for sx in (-1.0, 1.0):
            bx_b = sx * 0.955
            by_b = cy + sy * 0.962
            _bm_add_box(bm_marble, (bx_b, by_b, 0.062), (0.11, 0.11, 0.14), top_scale=0.88)
            _bm_add_box(bm_gold, (bx_b, by_b, 0.145), (0.13, 0.13, 0.032), top_scale=0.80)
            _bm_add_cyl(bm_glow, (bx_b, by_b, 0.174), 0.032, 0.012, 0.042, segs=6)

    # 3C. Iconic Riveted Antique-Bronze Underwater Aqueduct Conduit Pipes!
    # Curving cleanly alongside BOTH outer edges (by = cy +/- 1.055, r = 0.075 -> inner clearance 0.480m >= 0.43m!)
    pipe_segs = 10
    for sy in (-1.0, 1.0):
        py_pipe = cy + sy * 1.055
        pts = []
        rads = []
        for k in range(pipe_segs + 1):
            u = -1.0 + 2.0 * (k / pipe_segs)
            px = u * 1.09
            # Graceful aqueduct pipe arch dipping down into the trench walls at both ends!
            pz = 0.048 - 0.230 * (u * u * u * u) - 0.052 * (u * u)
            pts.append(Vector((px, py_pipe, pz)))
            rads.append(0.075)
        _bm_add_tube(bm_bronze, pts, rads, segs=8, cap_ends=True)

        # Bold riveted flange collars + verdigris patina sleeves + central glowing aqua pressure ring!
        for k in (1, 3, 5, 7, 9):
            p = pts[k]
            tan = (pts[min(pipe_segs, k + 1)] - pts[max(0, k - 1)]).normalized()
            q = Vector((0, 0, 1)).rotation_difference(tan)
            rmat = q.to_matrix()
            is_mid = (k == 5)
            _bm_add_cyl(bm_gold if is_mid else bm_bronze, p, 0.118 if is_mid else 0.112, 0.118 if is_mid else 0.112, 0.054 if is_mid else 0.042, segs=8, rot_mat3=rmat)
            if k in (3, 5, 7):
                _bm_add_cyl(bm_verd, p, 0.094, 0.094, 0.082, segs=8, rot_mat3=rmat)
            if is_mid:
                _bm_add_cyl(bm_glow, p, 0.132, 0.132, 0.022, segs=8, rot_mat3=rmat)
            if k in (3, 7):
                _bm_add_box(bm_bronze, (p.x, cy + sy * 0.995, p.z - 0.015), (0.075, 0.125, 0.062))

        # Flanged pipe entry wall-plates embedded cleanly into West & East trench cliffs (gold 23mm proud of verdigris!)
        for sx in (-1.0, 1.0):
            p_end = pts[0] if sx < 0 else pts[-1]
            _bm_add_box(bm_verd, (sx * 1.02, py_pipe, p_end.z), (0.09, 0.22, 0.22))
            _bm_add_box(bm_gold, (sx * 0.968, py_pipe, p_end.z), (0.032, 0.17, 0.17))

    o_m = _new_obj_from_bm(f"Bridge_{name}_Marble", bm_marble, mats["marble_pbr"])
    apply_box_uv(o_m, scale=1.5)
    objs.append(o_m)
    objs.append(_new_obj_from_bm(f"Bridge_{name}_Gold", bm_gold, mats["sea_gold"]))
    objs.append(_new_obj_from_bm(f"Bridge_{name}_BronzePipes", bm_bronze, mats["antique_bronze"], smooth=True))
    objs.append(_new_obj_from_bm(f"Bridge_{name}_Verdigris", bm_verd, mats["verdigris_bronze"]))
    objs.append(_new_obj_from_bm(f"Bridge_{name}_Glow", bm_glow, mats["aqua_glow"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Elevated Stepped Pearl-Marble Royal Terraces (West & East) + Grand Stairs
# ---------------------------------------------------------------------------

def build_royal_terrace(name, x_min, x_max, y_min, y_max, outer_edge_x, stair_defs, clam_specs, mats):
    """
    Museum-grade 2x3 stepped pearl-marble Royal Terrace (flat walkable deck at z = 0.442):
      - Carved pearl-marble stepped podium + recessed Atlantean pilaster bays (`mat_marble`, box UV 1.5)
      - Burnished antique sea-gold coping trim & lower cornice moldings framing outer terrace rims
      - Two grand marble staircases (`build_sculpted_staircase`) with golden rail caps & riser shadows
      - Iconic Giant Open Pearl-Clam Shells + vibrant pink & turquoise coral clusters hugging extreme
        outer corners & terrace base ledges (keeping r < 0.42 of EVERY playable tile 100% clear!).
    """
    objs = []
    bm_marble = bmesh.new()
    bm_gold = bmesh.new()
    bm_verd = bmesh.new()
    bm_slate = bmesh.new()
    bm_coral_p = bmesh.new()
    bm_coral_t = bmesh.new()
    bm_clam_o = bmesh.new()
    bm_clam_i = bmesh.new()
    bm_pearl = bmesh.new()
    bm_crys = bmesh.new()

    top_z = elev_z(1)  # 0.442
    cx = 0.5 * (x_min + x_max)
    cy = 0.5 * (y_min + y_max)
    sx_len = x_max - x_min  # 2.0
    sy_len = y_max - y_min  # 3.0

    # 4A. Stepped Pearl-Marble Retaining Wall Bands + Carved Classical Pilasters
    # Keep outward protrusion <= 0.048m on interior sides; trim inner X wall between N/S bands so ZERO corner overlap!
    # Top cornice stops at top_z - 0.022 = 0.420 (14mm below top stair step 0.434 & 22mm below deck 0.442!)
    in_sign = -1.0 if outer_edge_x > 0 else 1.0
    out_sign = 1.0 if outer_edge_x > 0 else -1.0
    x_in = x_min if outer_edge_x > 0 else x_max

    tiers = [
        (-0.02, 0.115, 0.048),        # Lower stepped plinth skirt
        (0.115, 0.368, 0.024),        # Main recessed wall drum
        (0.368, top_z - 0.022, 0.038),  # Overhanging carved marble cornice (top = 0.420)
    ]
    for ti, (z0, z1, pad) in enumerate(tiers):
        hz = z1 - z0
        zc = 0.5 * (z0 + z1)
        th = 0.056
        # North & South faces (stop cleanly at outer_edge_x so zero overlap with outer cornice/slate back!)
        ns_len = sx_len + pad
        ns_cx = cx + in_sign * (pad * 0.5)
        for sy_face, y_edge in ((1.0, y_max), (-1.0, y_min)):
            _bm_add_box(bm_marble, (ns_cx, y_edge + sy_face * (pad - th * 0.5), zc), (ns_len, th, hz))
        # Inner Arena-facing vertical side trimmed cleanly between N & S boxes (zero corner overlap!)
        in_len = sy_len + 2.0 * (pad - th)
        _bm_add_box(bm_marble, (x_in + in_sign * (pad - th * 0.5), cy, zc), (th, in_len, hz))

    # Outer board-edge dark ocean-slate backing wall (sits cleanly atop frame shelf z=0.044..0.394, marble cornice 0.394..0.420!)
    _bm_add_box(bm_slate, (outer_edge_x + out_sign * 0.075, cy, 0.219), (0.150, sy_len + 0.06, 0.350))
    _bm_add_box(bm_marble, (outer_edge_x + out_sign * 0.081, cy, 0.407), (0.162, sy_len + 0.06, 0.026))

    # Ornate Sea-Gold Coping Trim (split cleanly around staircase doorways!) & Lower Base Band (zero corner overlap!)
    cop_z = 0.422
    base_g_z = 0.116
    x_cop_in = x_in + in_sign * 0.062
    x_cop_out = outer_edge_x + out_sign * 0.180
    base_ns_cx = 0.5 * ((x_in + in_sign * 0.063) + outer_edge_x)
    base_ns_len = abs((x_in + in_sign * 0.063) - outer_edge_x)

    def _split_intervals(a, b, gaps):
        segs = [(min(a, b), max(a, b))]
        for g0, g1 in gaps:
            nxt = []
            for s0, s1 in segs:
                if g1 <= s0 or g0 >= s1:
                    nxt.append((s0, s1))
                else:
                    if s0 < g0 - 0.01:
                        nxt.append((s0, g0))
                    if g1 + 0.01 < s1:
                        nxt.append((g1, s1))
            segs = nxt
        return segs

    stair_half_open = 0.78 * 0.5 + 0.065  # 0.455m clears stair treads + side curbs
    for sy_face, y_edge in ((1.0, y_max), (-1.0, y_min)):
        y_cop = y_edge + sy_face * 0.046
        gaps_x = [(sbx - stair_half_open, sbx + stair_half_open) for _, sbx, sby, _ in stair_defs if abs(sby - y_edge) < 0.45]
        for xa, xb in _split_intervals(x_cop_in, x_cop_out, gaps_x):
            _bm_add_box(bm_gold, (0.5 * (xa + xb), y_cop, cop_z), (xb - xa, 0.032, 0.032))
        _bm_add_box(bm_gold, (base_ns_cx, y_edge + sy_face * 0.050, base_g_z), (base_ns_len, 0.026, 0.022))

    gaps_y_in = [(sby - stair_half_open, sby + stair_half_open) for _, sbx, sby, _ in stair_defs if abs(sbx - x_in) < 0.45]
    for ya, yb in _split_intervals(y_min - 0.030, y_max + 0.030, gaps_y_in):
        _bm_add_box(bm_gold, (x_in + in_sign * 0.046, 0.5 * (ya + yb), cop_z), (0.032, yb - ya, 0.032))
    _bm_add_box(bm_gold, (x_in + in_sign * 0.050, cy, base_g_z), (0.026, sy_len + 0.074, 0.022))
    _bm_add_box(bm_gold, (outer_edge_x + out_sign * 0.164, cy, cop_z), (0.032, sy_len + 0.060, 0.032))

    # Recessed Verdigris-Bronze Relief Panels (15mm proud of wall) & Gold Accent Bars (12mm proud of verdigris!) & Pilasters
    for k in (-1.0, 0.0, 1.0):
        # Inner long wall (3 tiles long, center tile k=0 has the E/W staircase!)
        if k != 0.0:
            _bm_add_box(bm_verd, (x_in + in_sign * 0.030, cy + k, 0.242), (0.018, 0.66, 0.18))
            _bm_add_box(bm_gold, (x_in + in_sign * 0.045, cy + k, 0.242), (0.012, 0.56, 0.024))
    # Single-pass carved pilasters at tile seams (strictly z in [0.128, 0.368], 15mm recessed from lower/upper gold bands!)
    for py_p in (y_min + 0.04, y_min + 1.0, y_min + 2.0, y_max - 0.04):
        _bm_add_box(bm_marble, (x_in + in_sign * 0.036, py_p, 0.248), (0.024, 0.11, 0.240))

    # Short North & South wall relief insets (skip tile with staircase)
    stair_tiles_xy = [(s[1], s[2]) for s in stair_defs]
    for sy_face, y_edge in ((1.0, y_max), (-1.0, y_min)):
        for px_t in (x_min + 0.5, x_max - 0.5):
            if any(abs(px_t - sx_s) < 0.45 and abs(y_edge - sy_s) < 0.45 for sx_s, sy_s in stair_tiles_xy):
                continue
            _bm_add_box(bm_verd, (px_t, y_edge + sy_face * 0.030, 0.242), (0.64, 0.018, 0.18))
            _bm_add_box(bm_gold, (px_t, y_edge + sy_face * 0.045, 0.242), (0.52, 0.012, 0.024))

    # 4B. Two Grand Sculpted Pearl-Marble Staircases (`build_sculpted_staircase`)
    for face_tag, sbx, sby, climb_dir in stair_defs:
        stair_objs = build_sculpted_staircase(
            f"Terrace_{name}_Stair_{face_tag}",
            sbx,
            sby,
            elev_z(0),
            top_z,
            climb_dir,
            width=0.78,
            mat=mats["marble_pbr"],
            steps=5,
            run=0.42,
            side_curbs=True,
            curb_mat=mats["marble_pbr"],
        )
        for so in stair_objs:
            apply_box_uv(so, scale=1.5)
        objs.extend(stair_objs)

        # Flush-seated sea-gold balustrade coping + proud verdigris side accent strips (14.5mm proud of curb face!)
        hw_c = 0.78 * 0.5 + 0.065 * 0.5
        for side_s in (-1.0, 1.0):
            if climb_dir in ('+X', '-X'):
                sgn = 1.0 if climb_dir == '+X' else -1.0
                p_lo = Vector((sbx - sgn * 0.21, sby + side_s * hw_c, elev_z(0) + 0.080))
                p_hi = Vector((sbx + sgn * 0.20, sby + side_s * hw_c, top_z + 0.040))
                _bm_add_box(bm_verd, (sbx, sby + side_s * (hw_c + 0.039), elev_z(0) + 0.145), (0.34, 0.016, 0.11))
            else:
                sgn = 1.0 if climb_dir == '+Y' else -1.0
                p_lo = Vector((sbx - side_s * hw_c, sby - sgn * 0.21, elev_z(0) + 0.080))
                p_hi = Vector((sbx - side_s * hw_c, sby + sgn * 0.20, top_z + 0.040))
                _bm_add_box(bm_verd, (sbx - side_s * (hw_c + 0.039), sby, elev_z(0) + 0.145), (0.016, 0.34, 0.11))
            _bm_add_tube(bm_gold, [p_lo, p_hi], [0.036, 0.036], segs=6, cap_ends=True)
            _bm_add_box(bm_gold, p_lo + Vector((0, 0, 0.004)), (0.092, 0.092, 0.034))
            _bm_add_box(bm_gold, p_hi + Vector((0, 0, 0.004)), (0.092, 0.092, 0.034))

        # Subtle dark-teal riser contrast strips so all 5 carved marble steps pop cleanly from overhead!
        steps = 5
        run = 0.42
        step_d = run / steps
        step_h = (top_z - elev_z(0)) / steps
        for si in range(steps):
            u_front = -run * 0.5 + si * step_d
            z_mid = elev_z(0) + (si + 0.5) * step_h
            if climb_dir == '+X':
                _bm_add_box(bm_verd, (sbx + u_front - 0.006, sby, z_mid), (0.012, 0.77, step_h * 0.72))
            elif climb_dir == '-X':
                _bm_add_box(bm_verd, (sbx - u_front + 0.006, sby, z_mid), (0.012, 0.77, step_h * 0.72))
            elif climb_dir == '+Y':
                _bm_add_box(bm_verd, (sbx, sby + u_front - 0.006, z_mid), (0.77, 0.012, step_h * 0.72))
            else:
                _bm_add_box(bm_verd, (sbx, sby - u_front + 0.006, z_mid), (0.77, 0.012, step_h * 0.72))

    # 4C. Giant Pearl-Clam Shells & Lush Pink/Teal Coral Clusters Hugging Extreme Outer Terrace Rims!
    # Perched on sculpted outer terrace corner corbels & wall ledges so r < 0.42 of EVERY tile stays 100% clear!
    for clam_pos, clam_yaw, clam_sc in clam_specs:
        _bm_add_giant_clam(bm_clam_o, bm_clam_i, bm_pearl, clam_pos, clam_yaw, scale=clam_sc)

    rng = random.Random(331 if outer_edge_x < 0 else 779)
    # Lush pink & turquoise coral clusters + sparkling cyan crystal bouquets hugging terrace wall corners & stairs!
    rim_spots = [
        # Outer back corners on outer slate balcony lip (strictly outside playable tiles!)
        (outer_edge_x + out_sign * 0.06, y_max - 0.14, top_z - 0.01, 1.02, "pink"),
        (outer_edge_x + out_sign * 0.06, y_min + 0.14, top_z - 0.01, 1.02, "teal"),
        # Inner corner ledges flanking terrace walls & staircase cheeks (hugged tight within 0.09m of wall!)
        (x_in + in_sign * 0.08, y_max - 0.12, elev_z(0), 1.08, "pink"),
        (x_in + in_sign * 0.08, y_min + 0.12, elev_z(0), 1.08, "teal"),
        (x_in + in_sign * 0.08, cy + 0.72,    elev_z(0), 0.95, "teal"),
        (x_in + in_sign * 0.08, cy - 0.72,    elev_z(0), 0.95, "pink"),
        (cx - 0.85 if outer_edge_x < 0 else cx + 0.85, y_min - 0.09 if outer_edge_x < 0 else y_max + 0.09, elev_z(0), 1.02, "pink"),
    ]
    for idx, (rx, ry, rz, sc, col_t) in enumerate(rim_spots):
        tgt = bm_coral_p if col_t == "pink" else bm_coral_t
        _bm_add_coral_fan(tgt, (rx, ry, rz), rng.uniform(0, 6.28), scale=sc, seed=500 + idx * 17)
        _bm_add_rock(bm_coral_t if col_t == "pink" else bm_coral_p, (rx + rng.uniform(-0.04, 0.04), ry + rng.uniform(-0.04, 0.04), rz + 0.036), (0.068 * sc, 0.068 * sc, 0.048 * sc), seed=610 + idx, subdivs=1, z_floor=rz - 0.01)
        if idx in (2, 3, 6):
            _bm_add_crystal_shard(bm_crys, (rx + in_sign * 0.04, ry, rz), 0.22, 0.042, Vector((in_sign * 0.22, 0.10, 0.96)), sides=5)
            _bm_add_crystal_shard(bm_crys, (rx + in_sign * 0.02, ry + 0.06, rz), 0.14, 0.030, Vector((in_sign * 0.30, 0.24, 0.92)), sides=5)

    o_m = _new_obj_from_bm(f"Terrace_{name}_Marble", bm_marble, mats["marble_pbr"])
    apply_box_uv(o_m, scale=1.5)
    objs.append(o_m)
    objs.append(_new_obj_from_bm(f"Terrace_{name}_Gold", bm_gold, mats["sea_gold"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_Verdigris", bm_verd, mats["verdigris_bronze"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_SlateBack", bm_slate, mats["ocean_slate"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_CoralPink", bm_coral_p, mats["coral_pink"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_CoralTeal", bm_coral_t, mats["coral_teal"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_ClamOuter", bm_clam_o, mats["clam_outer"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_ClamInner", bm_clam_i, mats["clam_inner"]))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_Pearls", bm_pearl, mats["pearl_glow"], smooth=True))
    objs.append(_new_obj_from_bm(f"Terrace_{name}_Crystals", bm_crys, mats["cyan_crystal"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Monumental Golden-Bronze & Cyan Crystal Trident Monuments: (1,2) & (12,7)
# ---------------------------------------------------------------------------

def build_trident_monument(name, gx, gy, yaw_deg, mats):
    """
    Iconic soaring Atlantean Trident Monument squarely inside its 1x1 tile footprint (z <= 1.84):
      - Stepped pearl-marble & sea-gold carved temple plinth (z = 0..0.46) matching terrace height!
      - Glowing faceted cyan crystal cluster emerging from a golden-bronze lotus chalice (z = 0.45..0.98)
      - Fluted antique-gold Atlantean trident shaft & dramatic sculpted 3-pronged baroque trident crown
        inlaid with a central glowing cyan crystal spear-jewel (z = 0.88..1.83)!
    """
    bx, by = tile_xy(gx, gy, W, H)
    z0 = elev_z(0)
    rz_plinth = _rot_z(0.0)
    rz_head = _rot_z(math.radians(yaw_deg))

    bm_marble = bmesh.new()
    bm_gold = bmesh.new()
    bm_bronze = bmesh.new()
    bm_verd = bmesh.new()
    bm_crys = bmesh.new()
    bm_coral = bmesh.new()

    # 5A. Stepped Pearl-Marble & Antique-Gold Plinth (strictly <= 0.88m wide inside 1x1 tile!)
    _bm_add_box(bm_marble, (bx, by, z0 + 0.065), (0.86, 0.86, 0.14), top_scale=0.95)
    _bm_add_box(bm_gold,   (bx, by, z0 + 0.142), (0.80, 0.80, 0.026))
    _bm_add_box(bm_marble, (bx, by, z0 + 0.265), (0.70, 0.70, 0.23), top_scale=0.96)
    # Recessed Atlantean dark verdigris-bronze relief frieze panels on all 4 plinth sides!
    for sx in (-1.0, 1.0):
        _bm_add_box(bm_verd, (bx + sx * 0.348, by, z0 + 0.265), (0.024, 0.50, 0.14))
        _bm_add_box(bm_gold, (bx + sx * 0.358, by, z0 + 0.265), (0.016, 0.44, 0.024))
    for sy in (-1.0, 1.0):
        _bm_add_box(bm_verd, (bx, by + sy * 0.348, z0 + 0.265), (0.50, 0.024, 0.14))
        _bm_add_box(bm_gold, (bx, by + sy * 0.358, z0 + 0.265), (0.44, 0.016, 0.024))
    # Crown altar cornice
    _bm_add_box(bm_marble, (bx, by, z0 + 0.410), (0.78, 0.78, 0.072), top_scale=1.04)
    _bm_add_box(bm_gold,   (bx, by, z0 + 0.456), (0.72, 0.72, 0.028), top_scale=0.92)

    # 5B. Ornate Bronze Lotus Cradle + Sleek Luminous Faceted Cyan Crystal Core (z = 0.46..0.98)
    z_altar = z0 + 0.465
    _bm_add_cyl(bm_bronze, (bx, by, z_altar + 0.045), 0.27, 0.20, 0.09, segs=8)
    _bm_add_cyl(bm_gold,   (bx, by, z_altar + 0.095), 0.22, 0.17, 0.038, segs=8)

    # Sleek towering hexagonal cyan crystal spire + 5 crisp faceted flanking crystal shards!
    _bm_add_crystal_shard(bm_crys, (bx, by, z_altar + 0.05), 0.50, 0.112, Vector((0, 0, 1)), sides=6)
    for k in range(5):
        a = (2.0 * math.pi * k / 5.0) + 0.35
        off = Vector((math.cos(a) * 0.105, math.sin(a) * 0.105, 0.0))
        tilt = Vector((math.cos(a) * 0.24, math.sin(a) * 0.24, 0.96))
        _bm_add_crystal_shard(bm_crys, Vector((bx, by, z_altar + 0.04)) + off, 0.30 + 0.045 * (k % 2), 0.056, tilt, sides=5)

    # 4 Sweeping golden-bronze cradle prongs clasping the glowing crystal core!
    for k in range(4):
        a = math.radians(45 + 90 * k) + math.radians(yaw_deg)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        pts = [
            Vector((bx, by, z_altar + 0.04)) + d * 0.25,
            Vector((bx, by, z_altar + 0.23)) + d * 0.22,
            Vector((bx, by, z_altar + 0.44)) + d * 0.11,
            Vector((bx, by, z_altar + 0.52)) + d * 0.06,
        ]
        _bm_add_tube(bm_gold, pts, [0.036, 0.030, 0.022, 0.015], segs=5, cap_ends=True)

    # 5C. Soaring Sculpted 3-Pronged Golden Atlantean Trident (BOLD iconic silhouette, z = 0.88..1.84 <= 1.85!)
    def _tr_pt(lx, ly, lz):
        return Vector((bx, by, 0.0)) + (rz_head @ Vector((lx, ly, lz)))

    # Fluted golden-bronze shaft + ornate ringed collar nodes
    _bm_add_cyl(bm_gold,   (bx, by, 1.09), 0.058, 0.048, 0.44, segs=8, rot_mat3=rz_head)
    _bm_add_cyl(bm_bronze, (bx, by, 0.94), 0.088, 0.072, 0.072, segs=8, rot_mat3=rz_head)
    _bm_add_cyl(bm_gold,   (bx, by, 1.12), 0.078, 0.078, 0.048, segs=8, rot_mat3=rz_head)
    _bm_add_cyl(bm_bronze, (bx, by, 1.25), 0.105, 0.074, 0.095, segs=8, rot_mat3=rz_head)

    # Bold sweeping baroque Atlantean trident crossguard & outer barbed tines (width ~0.58m!)
    for s in (-1.0, 1.0):
        guard_pts = [
            _tr_pt(0.0, 0.0, 1.25),
            _tr_pt(s * 0.15, 0.0, 1.27),
            _tr_pt(s * 0.27, 0.0, 1.35),
            _tr_pt(s * 0.29, 0.0, 1.49),
            _tr_pt(s * 0.25, 0.0, 1.64),
            _tr_pt(s * 0.19, 0.0, 1.74),
        ]
        _bm_add_tube(bm_gold, guard_pts, [0.052, 0.048, 0.044, 0.038, 0.028, 0.008], segs=6, cap_ends=True)
        # Dramatic outward reverse barb flick on each outer tine!
        barb_pts = [
            _tr_pt(s * 0.26, 0.0, 1.56),
            _tr_pt(s * 0.35, 0.0, 1.51),
            _tr_pt(s * 0.31, 0.0, 1.45),
        ]
        _bm_add_tube(bm_gold, barb_pts, [0.028, 0.020, 0.007], segs=5, cap_ends=True)
        # Scroll volute flourish beneath crossguard
        vol_pts = [
            _tr_pt(s * 0.12, 0.0, 1.24),
            _tr_pt(s * 0.19, 0.0, 1.17),
            _tr_pt(s * 0.13, 0.0, 1.12),
        ]
        _bm_add_tube(bm_bronze, vol_pts, [0.028, 0.022, 0.012], segs=5, cap_ends=True)

    # Tall bold central diamond-section spearhead blade (z = 1.26..1.84)
    blade_pts = [
        _tr_pt(0.0, 0.0, 1.26),
        _tr_pt(0.0, 0.0, 1.44),
        _tr_pt(0.0, 0.0, 1.63),
        _tr_pt(0.0, 0.0, 1.84),
    ]
    _bm_add_tube(bm_gold, blade_pts, [0.068, 0.060, 0.042, 0.007], segs=4, cap_ends=True)
    # Glowing cyan crystal spear-gem inlaid right into the trident crown!
    _bm_add_crystal_shard(bm_crys, _tr_pt(0.0, 0.0, 1.40), 0.36, 0.056, Vector((0, 0, 1)), sides=4, z_max=1.80)

    # Small vibrant reef coral tufts tucked neatly at the 4 plinth corners inside tile footprint!
    for sx, sy in ((-0.36, -0.36), (0.36, 0.36)):
        _bm_add_coral_fan(bm_coral, (bx + sx, by + sy, z0), math.atan2(sy, sx), scale=0.65, seed=int(abs(bx * 17 + sx * 41)))

    o_m = _new_obj_from_bm(f"Trident_{name}_Plinth", bm_marble, mats["marble_pbr"])
    apply_box_uv(o_m, scale=1.5)
    return [
        o_m,
        _new_obj_from_bm(f"Trident_{name}_Gold", bm_gold, mats["sea_gold"], smooth=True),
        _new_obj_from_bm(f"Trident_{name}_Bronze", bm_bronze, mats["antique_bronze"]),
        _new_obj_from_bm(f"Trident_{name}_Verdigris", bm_verd, mats["verdigris_bronze"]),
        _new_obj_from_bm(f"Trident_{name}_Crystal", bm_crys, mats["cyan_crystal"]),
        _new_obj_from_bm(f"Trident_{name}_Coral", bm_coral, mats["coral_pink"]),
    ]


# ---------------------------------------------------------------------------
# 6. Luminous Atlantean Glass Biodome Pods: (3,3) & (10,6)
# ---------------------------------------------------------------------------

def build_biodome_pod(name, gx, gy, door_yaw_deg, mats):
    """
    Signature luminous Atlantean Glass Biodome Pod squarely inside its 1x1 tile footprint:
      - Stepped octagonal antique-bronze & stone foundation ring + buttress fins (r <= 0.45)
      - Faceted translucent turquoise geodesic glass hemisphere (alpha = 0.52, mobile_mat_type = 4)
      - Sculpted antique-bronze geodesic meridian arch ribs, horizontal rings & golden oculus finial
      - Arched glowing cyan Atlantean portal doorway facing center arena
      - Warm radiant golden interior lantern core glowing visibly through the turquoise glass!
    """
    bx, by = tile_xy(gx, gy, W, H)
    z0 = elev_z(0)
    rz = _rot_z(math.radians(door_yaw_deg))

    bm_bronze = bmesh.new()
    bm_gold = bmesh.new()
    bm_glass = bmesh.new()
    bm_aqua = bmesh.new()
    bm_lantern = bmesh.new()
    bm_coral = bmesh.new()

    # 6A. Broad Stepped Bronze & Gold Foundation Plinth Ring (r = 0.475, z = -0.01..0.115)
    _bm_add_cyl(bm_bronze, (bx, by, z0 + 0.050), 0.475, 0.448, 0.110, segs=12, rot_mat3=rz)
    _bm_add_cyl(bm_gold,   (bx, by, z0 + 0.114), 0.455, 0.436, 0.028, segs=12, rot_mat3=rz)

    # 6B. Warm Golden Interior Lantern Core (disc top z0+0.144, 16mm proud of gold plinth top z0+0.128!)
    _bm_add_cyl(bm_bronze,  (bx, by, z0 + 0.144), 0.17, 0.13, 0.075, segs=8)
    _bm_add_rock(bm_lantern, (bx, by, z0 + 0.240), (0.175, 0.175, 0.125), seed=42, subdivs=1)
    _bm_add_cyl(bm_lantern, (bx, by, z0 + 0.134), 0.34, 0.30, 0.020, segs=10)

    # 6C. Faceted Translucent Luminous Turquoise Geodesic Glass Hemisphere (r = 0.432, z = 0.11..0.58)
    z_dome_base = z0 + 0.110
    dome_r = 0.432
    dome_h = 0.475
    n_rad = 12
    n_el = 4
    rings = []
    for ei in range(n_el):
        phi = (math.pi * 0.48) * (ei / n_el)
        r_e = dome_r * math.cos(phi)
        z_e = z_dome_base + dome_h * math.sin(phi)
        ring = []
        for k in range(n_rad):
            a = 2.0 * math.pi * k / n_rad + math.radians(door_yaw_deg)
            ring.append(bm_glass.verts.new(Vector((bx + math.cos(a) * r_e, by + math.sin(a) * r_e, z_e))))
        rings.append(ring)
    v_apex = bm_glass.verts.new(Vector((bx, by, z_dome_base + dome_h)))
    for ei in range(n_el - 1):
        ra, rb = rings[ei], rings[ei + 1]
        for k in range(n_rad):
            nk = (k + 1) % n_rad
            bm_glass.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    for k in range(n_rad):
        nk = (k + 1) % n_rad
        bm_glass.faces.new((rings[-1][k], rings[-1][nk], v_apex))

    # 6D. Bold Antique-Bronze Geodesic Meridian Arch Ribs + Horizontal Latitude Hoops + Finial Oculus!
    n_ribs = 8
    for ri in range(n_ribs):
        ang = (2.0 * math.pi * ri / n_ribs) + math.radians(door_yaw_deg) + math.pi / n_ribs
        ca, sa = math.cos(ang), math.sin(ang)
        pts = []
        rads = []
        for s in range(6):
            phi = (math.pi * 0.49) * (s / 5.0)
            rr = (dome_r + 0.015) * math.cos(phi)
            zz = z_dome_base + (dome_h + 0.015) * math.sin(phi)
            pts.append(Vector((bx + ca * rr, by + sa * rr, zz)))
            rads.append(0.026 if s == 0 else 0.022)
        _bm_add_tube(bm_bronze, pts, rads, segs=5, cap_ends=True)
        if ri % 2 == 0:
            bf_p = Vector((bx + ca * 0.455, by + sa * 0.455, z0 + 0.082))
            _bm_add_box(bm_bronze, bf_p, (0.10, 0.050, 0.16), rot_mat3=_rot_z(ang), top_scale=0.62)

    for phi_frac in (0.36, 0.70):
        phi = math.pi * 0.48 * phi_frac
        rr = (dome_r + 0.014) * math.cos(phi)
        zz = z_dome_base + (dome_h + 0.014) * math.sin(phi)
        hoop_pts = [Vector((bx + math.cos(2 * math.pi * k / 12) * rr, by + math.sin(2 * math.pi * k / 12) * rr, zz)) for k in range(13)]
        _bm_add_tube(bm_bronze, hoop_pts, 0.020, segs=5, cap_ends=False)

    # Ornate golden oculus ring & glowing cyan beacon spire at dome crown (z = 0.58..0.68)
    _bm_add_cyl(bm_gold, (bx, by, z_dome_base + dome_h + 0.014), 0.125, 0.082, 0.044, segs=8)
    _bm_add_cyl(bm_aqua, (bx, by, z_dome_base + dome_h + 0.052), 0.054, 0.018, 0.054, segs=6)

    # 6E. Twin Luminous Arched Atlantean Portal Doorways (primary facing arena + secondary viewport!)
    for p_ang_off, p_scale in ((0.0, 1.0), (90.0, 0.86)):
        pr_z = _rot_z(math.radians(door_yaw_deg + p_ang_off))

        def _dpt(lx, ly, lz):
            return Vector((bx, by, z0)) + (pr_z @ Vector((lx, ly, lz)))

        arch_pts = []
        for k in range(7):
            t = k / 6.0
            a = math.pi * t
            arch_pts.append(_dpt(0.435, math.cos(a) * 0.155 * p_scale, 0.085 + math.sin(a) * 0.255 * p_scale))
        _bm_add_tube(bm_gold, arch_pts, 0.030 * p_scale, segs=5, cap_ends=True)
        _bm_add_box(bm_aqua, _dpt(0.418, 0.0, 0.205 * p_scale), (0.046, 0.24 * p_scale, 0.245 * p_scale), rot_mat3=pr_z, top_scale=0.72)
        if p_ang_off == 0.0:
            _bm_add_box(bm_bronze, _dpt(0.468, 0.0, 0.036), (0.095, 0.30, 0.072), rot_mat3=pr_z)

    # Subtle pink coral accent tucked on back-side flange (r <= 0.46)
    back_pos = Vector((bx, by, z0)) + (rz @ Vector((-0.42, 0.16, 0.02)))
    _bm_add_rock(bm_coral, back_pos, (0.070, 0.065, 0.050), seed=int(abs(bx * 23)), subdivs=1, z_floor=z0)

    return [
        _new_obj_from_bm(f"Biodome_{name}_Bronze", bm_bronze, mats["antique_bronze"]),
        _new_obj_from_bm(f"Biodome_{name}_Gold", bm_gold, mats["sea_gold"]),
        _new_obj_from_bm(f"Biodome_{name}_Glass", bm_glass, mats["dome_glass"], smooth=False),
        _new_obj_from_bm(f"Biodome_{name}_Portal", bm_aqua, mats["aqua_glow"]),
        _new_obj_from_bm(f"Biodome_{name}_Lantern", bm_lantern, mats["lantern_gold"], smooth=True),
        _new_obj_from_bm(f"Biodome_{name}_Coral", bm_coral, mats["coral_pink"]),
    ]


# ---------------------------------------------------------------------------
# 7. Vibrant Sculpted Pink & Turquoise Coral Reef Arches: (2,7) & (11,2)
# ---------------------------------------------------------------------------

def build_coral_arch(name, gx, gy, yaw_deg, primary_is_pink, mats):
    """
    Organic sculpted multi-tone Pink & Turquoise Coral Reef Archway squarely inside its 1x1 tile:
      - Twin gnarled organic reef-stone & branching coral arch spines spanning ~0.82m wide, rising to z = 0.80
      - Radiant sea-fans, staghorn coral antlers & textured coral polyp clusters in pink, peach & turquoise
      - Glowing faceted cyan reef crystals nestled along both arch footings!
    """
    bx, by = tile_xy(gx, gy, W, H)
    z0 = elev_z(0)
    rz = _rot_z(math.radians(yaw_deg))
    rng = random.Random(int(abs(gx * 47 + gy * 83)) + 19)

    bm_rock = bmesh.new()
    bm_pink = bmesh.new()
    bm_peach = bmesh.new()
    bm_teal = bmesh.new()
    bm_crys = bmesh.new()

    def _pt(lx, ly, lz):
        return Vector((bx, by, z0)) + (rz @ Vector((lx, ly, lz)))

    # 7A. Twin Chunky Anchored Reef Stone & Brain-Coral Footings (strictly inside +/- 0.46m!)
    for sx in (-1.0, 1.0):
        _bm_add_rock(bm_rock, _pt(sx * 0.34, 0.0, 0.075), (0.165, 0.195, 0.125), seed=rng.randint(1, 999), subdivs=1, z_floor=z0 - 0.015)

    # 7B. Main Gnarled Sculpted Coral Arch Spine (thick organic reef-coral silhouette!)
    main_bm = bm_pink if primary_is_pink else bm_teal
    sec_bm = bm_teal if primary_is_pink else bm_pink

    n_seg = 11
    spine_pts = []
    spine_rads = []
    for k in range(n_seg + 1):
        t = k / n_seg
        a = math.pi * t
        lx = math.cos(a) * 0.375
        ly = 0.048 * math.sin(a * 2.2)
        lz = 0.045 + math.sin(a) * 0.720
        spine_pts.append(_pt(lx, ly, lz))
        r_base = 0.115 + 0.045 * (1.0 - math.sin(a)) + 0.022 * math.sin(t * math.pi * 6.0)
        spine_rads.append(r_base)
    _bm_add_tube(main_bm, spine_pts, spine_rads, segs=7, cap_ends=True)

    # Intertwining contrasting secondary coral vine rib wrapping over the arch!
    vine_pts = []
    vine_rads = []
    for k in range(9):
        t = 0.05 + 0.90 * (k / 8.0)
        a = math.pi * t
        lx = math.cos(a) * 0.365
        ly = -0.075 * math.cos(a * 1.8)
        lz = 0.065 + math.sin(a) * 0.745 + 0.035 * math.sin(a * 3.0)
        vine_pts.append(_pt(lx, ly, lz))
        vine_rads.append(0.072 + 0.024 * math.sin(t * math.pi * 5.0))
    _bm_add_tube(sec_bm, vine_pts, vine_rads, segs=6, cap_ends=True)

    # 7C. Rich Encrusted Sculpted Polyp Nodules & Radiating Staghorn Coral Sea-Fans on Arch Shoulders!
    for k in (1, 2, 4, 5, 6, 8, 10):
        p = spine_pts[k]
        polyp_bm = bm_peach if (k % 3 == 0) else (sec_bm if k % 2 == 1 else main_bm)
        _bm_add_rock(polyp_bm, p + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.035)), (0.105, 0.095, 0.082), seed=rng.randint(1, 9999), subdivs=1)

    fan_spots = [
        (-0.32,  0.05, 0.44, 1.05, bm_pink),
        (-0.18, -0.04, 0.68, 1.10, bm_peach),
        ( 0.02,  0.04, 0.76, 1.12, bm_pink if primary_is_pink else bm_teal),
        ( 0.20, -0.04, 0.66, 1.06, bm_teal if primary_is_pink else bm_pink),
        ( 0.33,  0.05, 0.42, 1.00, bm_peach),
    ]
    for fx, fy, fz, fsc, fbm in fan_spots:
        _bm_add_coral_fan(fbm, _pt(fx, fy, fz), math.radians(yaw_deg) + rng.uniform(-0.7, 0.7), scale=fsc, seed=rng.randint(1, 9999), z_max=1.06)

    # 7D. Glowing Cyan Reef Crystal Clusters bursting from both arch footings!
    for sx in (-1.0, 1.0):
        _bm_add_crystal_shard(bm_crys, _pt(sx * 0.26, sx * 0.11, 0.02), 0.26, 0.050, rz @ Vector((sx * -0.18, sx * 0.24, 0.95)), sides=5)
        _bm_add_crystal_shard(bm_crys, _pt(sx * 0.37, -sx * 0.10, 0.02), 0.18, 0.038, rz @ Vector((sx * 0.26, -sx * 0.22, 0.93)), sides=5)

    return [
        _new_obj_from_bm(f"CoralArch_{name}_Rock", bm_rock, mats["reef_rock"]),
        _new_obj_from_bm(f"CoralArch_{name}_Pink", bm_pink, mats["coral_pink"]),
        _new_obj_from_bm(f"CoralArch_{name}_Peach", bm_peach, mats["coral_peach"]),
        _new_obj_from_bm(f"CoralArch_{name}_Teal", bm_teal, mats["coral_teal"]),
        _new_obj_from_bm(f"CoralArch_{name}_Crystals", bm_crys, mats["cyan_crystal"]),
    ]


# ---------------------------------------------------------------------------
# 8. Sunken Ruined Marble Temple Columns & Entablature: (4,1) & (9,8)
# ---------------------------------------------------------------------------

def build_sunken_temple_ruin(name, gx, gy, yaw_deg, mats):
    """
    Classical sunken Atlantean ruined marble temple colonnade squarely inside its 1x1 tile:
      - Weathered stepped pearl-marble stylobate base (`mat_marble`, `apply_box_uv(1.5)`)
      - Twin fluted standing marble columns crowned with carved capitals & fractured architrave lintel
      - Snapped shorter fluted column stump + fallen fluted column drum resting across the steps
      - Antique-gold frieze band accent + clinging coral polyp tufts & glowing aqua crystal bud!
    """
    bx, by = tile_xy(gx, gy, W, H)
    z0 = elev_z(0)
    rz = _rot_z(math.radians(yaw_deg))

    bm_marble = bmesh.new()
    bm_pearl = bmesh.new()
    bm_gold = bmesh.new()
    bm_coral = bmesh.new()
    bm_crys = bmesh.new()

    def _pt(lx, ly, lz):
        return Vector((bx, by, z0)) + (rz @ Vector((lx, ly, lz)))

    # 8A. Stepped Weathered Marble Stylobate Base (0.84 x 0.56m inside 1x1 tile!)
    _bm_add_box(bm_marble, _pt(0.0, 0.0, 0.038), (0.84, 0.56, 0.088), rot_mat3=rz, top_scale=0.96)
    _bm_add_box(bm_marble, _pt(-0.04, 0.02, 0.095), (0.72, 0.44, 0.052), rot_mat3=rz, top_scale=0.97)

    # 8B. Two Standing Fluted Columns supporting a Weathered Fractured Marble Entablature Lintel!
    col_xs = (-0.24, 0.08)
    for cx_l in col_xs:
        # Molded square plinth + Attic torus base
        _bm_add_box(bm_pearl, _pt(cx_l, 0.03, 0.140), (0.21, 0.21, 0.042), rot_mat3=rz)
        _bm_add_cyl(bm_pearl, _pt(cx_l, 0.03, 0.175), 0.098, 0.086, 0.036, segs=10, rot_mat3=rz)
        # Classical fluted marble column shaft!
        _bm_add_fluted_column(bm_marble, _pt(cx_l, 0.03, 0.190), 0.082, 0.50, flutes=8, taper=0.88, rot_mat3=rz)
        # Carved Doric-Atlantean capital + gold necking ring
        _bm_add_cyl(bm_gold,  _pt(cx_l, 0.03, 0.695), 0.076, 0.082, 0.022, segs=10, rot_mat3=rz)
        _bm_add_cyl(bm_pearl, _pt(cx_l, 0.03, 0.725), 0.075, 0.105, 0.046, segs=10, rot_mat3=rz)
        _bm_add_box(bm_pearl, _pt(cx_l, 0.03, 0.762), (0.21, 0.21, 0.034), rot_mat3=rz)

    # Weathered Carved Marble Entablature Architrave Lintel bridging the two columns (fractured on +X end!)
    _bm_add_box(bm_marble, _pt(-0.08, 0.03, 0.822), (0.58, 0.21, 0.095), rot_mat3=rz)
    _bm_add_box(bm_gold,   _pt(-0.08, 0.03, 0.872), (0.59, 0.225, 0.018), rot_mat3=rz)
    _bm_add_box(bm_pearl,  _pt(-0.11, 0.03, 0.902), (0.52, 0.25, 0.046), rot_mat3=rz, top_scale=1.06)

    # 8C. Third Shorter Broken Fluted Column Stump on +X side!
    _bm_add_box(bm_pearl, _pt(0.32, 0.04, 0.132), (0.19, 0.19, 0.040), rot_mat3=rz)
    _bm_add_fluted_column(
        bm_marble,
        _pt(0.32, 0.04, 0.150),
        0.080,
        0.34,
        flutes=8,
        taper=0.92,
        slant_dir=(0.75, 0.65),
        slant_amp=0.068,
        rot_mat3=rz,
    )

    # 8D. Cracked Classical Marble Ashlar Wall Stub (butted cleanly at lx=+0.09, zero overlap!) + Fallen Column Drum
    _bm_add_box(bm_marble, _pt(-0.08, 0.14, 0.275), (0.34, 0.095, 0.31), rot_mat3=rz)
    _bm_add_box(bm_marble, _pt( 0.15, 0.14, 0.205), (0.12, 0.095, 0.17), rot_mat3=rz)
    drum_rot = rz @ Matrix.Rotation(math.radians(82), 3, 'Y') @ Matrix.Rotation(math.radians(24), 3, 'X')
    _bm_add_fluted_column(bm_marble, _pt(0.06, -0.19, 0.125), 0.075, 0.27, flutes=8, taper=0.98, rot_mat3=drum_rot)
    _bm_add_box(bm_marble, _pt(-0.22, -0.18, 0.115), (0.15, 0.12, 0.095), rot_mat3=rz @ _rot_z(0.32))

    # 8E. Lush Clinging Pink Coral Fan, Reef Cushion & Glowing Cyan Crystal growing out of sunken stones!
    _bm_add_coral_fan(bm_coral, _pt(-0.34, -0.14, 0.06), math.radians(yaw_deg + 40), scale=0.88, seed=int(abs(gx * 31 + gy * 17)))
    _bm_add_rock(bm_coral, _pt(-0.30, 0.16, 0.09), (0.085, 0.075, 0.055), seed=int(abs(gx * 53 + gy * 19)), subdivs=1, z_floor=z0)
    _bm_add_crystal_shard(bm_crys, _pt(0.28, -0.16, 0.05), 0.21, 0.042, rz @ Vector((0.18, -0.22, 0.95)), sides=5)
    _bm_add_crystal_shard(bm_crys, _pt(0.35, -0.09, 0.05), 0.14, 0.032, rz @ Vector((0.32, -0.14, 0.92)), sides=5)

    o_m = _new_obj_from_bm(f"Ruins_{name}_Marble", bm_marble, mats["marble_pbr"])
    apply_box_uv(o_m, scale=1.5)
    return [
        o_m,
        _new_obj_from_bm(f"Ruins_{name}_Trim", bm_pearl, mats["pearl_stone"]),
        _new_obj_from_bm(f"Ruins_{name}_Gold", bm_gold, mats["sea_gold"]),
        _new_obj_from_bm(f"Ruins_{name}_Coral", bm_coral, mats["coral_pink"]),
        _new_obj_from_bm(f"Ruins_{name}_Crystal", bm_crys, mats["cyan_crystal"]),
    ]


# ---------------------------------------------------------------------------
# 9. Hindering Stealth Cover (12 Tiles, z <= 0.33, Rim-Clustered!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Lush bioluminescent swaying teal kelp fronds, pink/lavender sea anemones & glowing aqua crystal buds
    framing both banks of the Abyssal Trench + outer reef flanks!
    STRICT CONTRACT:
      - Every piece strictly z <= 0.33m above ground (elev_z(0) = -0.008 -> world z <= 0.322!)
      - Clustered cleanly along outer rims/corners (r >= 0.34..0.46 from tile center) so every tile center
        stays flat and clear for a miniature base!
    """
    bm_kelp_d = bmesh.new()
    bm_kelp_b = bmesh.new()
    bm_anem_b = bmesh.new()
    bm_anem_p = bmesh.new()
    bm_anem_l = bmesh.new()
    bm_crys = bmesh.new()
    bm_rock = bmesh.new()

    z0 = elev_z(0)
    z_cap = z0 + 0.328  # Strictly <= 0.33 above ground!

    for idx, (gx, gy) in enumerate(sorted(HINDERING_TILES)):
        bx, by = tile_xy(gx, gy, W, H)
        rng = random.Random(6200 + gx * 97 + gy * 53)

        # Determine rim-cluster layout so trench-bank tiles frame the Abyssal Trench dramatically!
        if gx == 5:
            # West bank of trench (+X side faces trench!): 3 lush rim tufts forming a continuous kelp wall!
            kelp_spots = [
                (+0.41, +0.35, (0.40,  0.22)),
                (+0.43,  0.00, (0.48,  0.00)),
                (+0.41, -0.35, (0.40, -0.22)),
            ]
            anem_spot = (-0.38, +0.37 if gy % 2 == 1 else -0.37)
            crys_spot = (-0.37, -0.37 if gy % 2 == 1 else +0.37)
        elif gx == 8:
            # East bank of trench (-X side faces trench!): 3 lush rim tufts forming a continuous kelp wall!
            kelp_spots = [
                (-0.41, +0.35, (-0.40,  0.22)),
                (-0.43,  0.00, (-0.48,  0.00)),
                (-0.41, -0.35, (-0.40, -0.22)),
            ]
            anem_spot = (+0.38, -0.37 if gy % 2 == 0 else +0.37)
            crys_spot = (+0.37, +0.37 if gy % 2 == 0 else -0.37)
        else:
            # Outer flank reef tiles (3,6),(10,3),(2,1),(11,8): lush crescent rim cluster around 3 corners!
            s1 = 1.0 if gx < 7 else -1.0
            s2 = 1.0 if gy < 5 else -1.0
            kelp_spots = [
                ( s1 * 0.39,  s2 * 0.38, ( s1 * 0.35, s2 * 0.35)),
                ( 0.00,       s2 * 0.43, ( 0.00,      s2 * 0.45)),
                (-s1 * 0.39,  s2 * 0.38, (-s1 * 0.35, s2 * 0.35)),
            ]
            anem_spot = (s1 * 0.38, -s2 * 0.37)
            crys_spot = (-s1 * 0.38, -s2 * 0.37)

        # 3 Lush swaying bioluminescent kelp bouquets per hindering tile (strictly z <= 0.328, center clear!)
        for ki, (ox, oy, bias) in enumerate(kelp_spots):
            _bm_add_kelp_cluster(
                bm_kelp_d,
                bm_kelp_b,
                (bx + ox, by + oy, z0),
                count=6,
                min_h=0.17,
                max_h=0.324,
                spread=0.068,
                width_scale=1.22,
                lean_mult=0.92,
                seed=7000 + idx * 31 + ki * 13,
                z_max=z_cap,
                out_bias=bias,
                segs=4,
            )
            _bm_add_rock(bm_rock, (bx + ox, by + oy, z0 + 0.018), (0.082, 0.080, 0.034), seed=7400 + idx * 17 + ki, subdivs=1, z_floor=z0 - 0.01)

        # Vibrant plump Pink or Lavender Sea Anemone cluster + coral polyp cushion on outer rim corner!
        ax, ay = anem_spot
        tips_bm = bm_anem_p if (idx % 2 == 0) else bm_anem_l
        _bm_add_anemone(bm_anem_b, tips_bm, (bx + ax, by + ay, z0), scale=1.34, seed=7800 + idx * 19, z_max=z0 + 0.19)
        _bm_add_rock(bm_anem_b, (bx + ax * 0.88, by + ay * 0.92, z0 + 0.025), (0.065, 0.058, 0.038), seed=7950 + idx, subdivs=1, z_floor=z0 - 0.01)

        # Glowing Aqua Crystal Buds cluster (2 bold shards) on outer rim corner!
        cx_l, cy_l = crys_spot
        _bm_add_crystal_shard(bm_crys, (bx + cx_l, by + cy_l, z0), 0.24, 0.044, Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0.96)), sides=5, z_max=z0 + 0.26)
        _bm_add_crystal_shard(bm_crys, (bx + cx_l + rng.uniform(-0.04, 0.04), by + cy_l + rng.uniform(-0.04, 0.04), z0), 0.16, 0.034, Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.92)), sides=5, z_max=z0 + 0.20)

    return [
        _new_obj_from_bm("Cover_KelpDeep", bm_kelp_d, mats["kelp_deep"]),
        _new_obj_from_bm("Cover_KelpBright", bm_kelp_b, mats["kelp_bright"]),
        _new_obj_from_bm("Cover_AnemoneBase", bm_anem_b, mats["coral_peach"]),
        _new_obj_from_bm("Cover_AnemonePink", bm_anem_p, mats["coral_pink"]),
        _new_obj_from_bm("Cover_AnemoneLavender", bm_anem_l, mats["coral_lavender"]),
        _new_obj_from_bm("Cover_AquaCrystals", bm_crys, mats["cyan_crystal"]),
        _new_obj_from_bm("Cover_ReefPebbles", bm_rock, mats["reef_rock"]),
    ]


# ---------------------------------------------------------------------------
# 10. Ornate Antique-Gold & Verdigris-Bronze Scroll-Wave Perimeter Frame
# ---------------------------------------------------------------------------

def build_atlantis_frame(mats):
    """
    Sculpted dark ocean-slate plinth framed by an ornate antique-gold & verdigris-bronze
    Atlantean scroll-wave border (z = -0.38..+0.04) with recessed glowing turquoise wave medallions
    & armored golden corner bolsters — continuous all around the 14x10 board!
    """
    bm_slate = bmesh.new()
    bm_gold = bmesh.new()
    bm_verd = bmesh.new()
    bm_glow = bmesh.new()

    hw = W * 0.5  # 7.0
    hh = H * 0.5  # 5.0
    rim_w = 0.46
    ow = W + rim_w * 2.0  # 14.92
    oh = H + rim_w * 2.0  # 10.92

    # 10A. Solid Dark Ocean-Slate Under-Tray (z = -0.380..-0.335, 75mm below Abyssal Trench!)
    _bm_add_box(bm_slate, (0.0, 0.0, SLAB_BOT_Z + 0.0225), (ow + 0.14, oh + 0.14, 0.045), top_scale=1.0)

    # 10B. Vertically Stacked Frame Layers (ZERO Z-overlap & ZERO corner overlap!)
    #   Layer 2: Lower Gold Plinth Bead  z in [-0.335, -0.297]
    #   Layer 3: Core Slate + Verdigris  z in [-0.297, -0.024]
    #   Layer 4: Upper Gold Frame Rail   z in [-0.024, +0.024]
    #   Layer 5: Top Dark-Slate Shelf    z in [+0.024, +0.044] (20mm proud of Gold Rail top +0.024!)
    ox = hw + rim_w  # 7.46
    oy = hh + rim_w  # 5.46
    z_frieze_bot = -0.295
    z_frieze_top = -0.026
    frieze_h = z_frieze_top - z_frieze_bot
    frieze_zc = 0.5 * (z_frieze_bot + z_frieze_top)

    # Layer 3A: Core structural ocean-slate rim backing (z = -0.297..-0.024, outer at +/-7.44, +/-5.44)
    _bm_add_box(bm_slate, (0.0, +(hh + 0.22), -0.1605), (ow - 0.04, 0.44, 0.273))
    _bm_add_box(bm_slate, (0.0, -(hh + 0.22), -0.1605), (ow - 0.04, 0.44, 0.273))
    _bm_add_box(bm_slate, (+(hw + 0.22), 0.0, -0.1605), (0.44, H, 0.273))
    _bm_add_box(bm_slate, (-(hw + 0.22), 0.0, -0.1605), (0.44, H, 0.273))

    # Layer 3B: Recessed outer Verdigris-Bronze decorative frieze fascia (outer face at 5.462 / 7.462, 22mm proud of core!)
    _bm_add_box(bm_verd, (0.0, +(oy - 0.010), frieze_zc), (ow - 0.44, 0.024, frieze_h))
    _bm_add_box(bm_verd, (0.0, -(oy - 0.010), frieze_zc), (ow - 0.44, 0.024, frieze_h))
    _bm_add_box(bm_verd, (+(ox - 0.010), 0.0, frieze_zc), (0.024, oh - 0.44, frieze_h))
    _bm_add_box(bm_verd, (-(ox - 0.010), 0.0, frieze_zc), (0.024, oh - 0.44, frieze_h))

    # Layer 2 & 4: Upper Gold Frame Rail (z=-0.024..+0.024) + Lower Gold Plinth Bead (z=-0.335..-0.297)
    # E/W rails butt cleanly against N/S rails at y = +/-hh = +/-5.000 (ZERO corner self-overlap!)
    for zc_m, h_m, w_out in [
        (0.000, 0.048, 0.515),    # Proud golden top molding rail (outer at 5.515 / 7.515, top +0.024)
        (-0.316, 0.038, 0.520),   # Crisp lower golden base molding (outer at 5.520 / 7.520)
    ]:
        _bm_add_box(bm_gold, (0.0, +(hh + w_out * 0.5), zc_m), (W + w_out * 2.0, w_out, h_m))
        _bm_add_box(bm_gold, (0.0, -(hh + w_out * 0.5), zc_m), (W + w_out * 2.0, w_out, h_m))
        _bm_add_box(bm_gold, (+(hw + w_out * 0.5), 0.0, zc_m), (w_out, H, h_m))
        _bm_add_box(bm_gold, (-(hw + w_out * 0.5), 0.0, zc_m), (w_out, H, h_m))

    # Layer 5: Inner dark-slate border shelf top (z = +0.024..+0.044, 20mm proud of Gold Rail top +0.024, zero corner overlap!)
    _bm_add_box(bm_slate, (0.0, +(hh + 0.215), 0.034), (W + 0.72, 0.29, 0.020))
    _bm_add_box(bm_slate, (0.0, -(hh + 0.215), 0.034), (W + 0.72, 0.29, 0.020))
    _bm_add_box(bm_slate, (+(hw + 0.215), 0.0, 0.034), (0.29, H + 0.14, 0.020))
    _bm_add_box(bm_slate, (-(hw + 0.215), 0.0, 0.034), (0.29, H + 0.14, 0.020))

    # 10C. 3D Sculpted Antique-Gold Atlantean Scroll-Wave Motifs + Glowing Turquoise Gems (>=13mm stepped clearance!)
    # Frieze outer = 5.462 / 7.462 -> Glow seam outer = 5.476 -> Gold bezel outer = 5.492 -> Cabochon outer = 5.505!
    def add_scroll_wave_side(is_x_axis, sign, span_half, count):
        if is_x_axis:
            _bm_add_box(bm_glow, (0.0, sign * (oy + 0.008), frieze_zc), (span_half * 2.0 - 0.62, 0.016, 0.014))
        else:
            _bm_add_box(bm_glow, (sign * (ox + 0.008), 0.0, frieze_zc), (0.016, span_half * 2.0 - 0.62, 0.014))

        step = (span_half * 2.0 - 1.10) / count
        start_u = -(span_half - 0.55) + step * 0.5
        for i in range(count):
            u_c = start_u + i * step
            if is_x_axis:
                gp = Vector((u_c, sign * (oy + 0.020), frieze_zc))
                _bm_add_box(bm_gold, gp, (0.29, 0.024, 0.165))
                _bm_add_box(bm_glow, Vector((u_c, sign * (oy + 0.036), frieze_zc)), (0.17, 0.018, 0.095))
            else:
                gp = Vector((sign * (ox + 0.020), u_c, frieze_zc))
                _bm_add_box(bm_gold, gp, (0.024, 0.29, 0.165))
                _bm_add_box(bm_glow, Vector((sign * (ox + 0.036), u_c, frieze_zc)), (0.018, 0.17, 0.095))

            # Pair of bold sweeping 3D sculpted antique-gold S-curve Atlantean wave scrolls flanking each gem!
            # Use crisp 4-sided diamond section (segs=4 -> all facets angled +/-45 deg, zero parallel wall coplanarity!)
            for s_dir in (-1.0, 1.0):
                wave_pts = []
                for k in range(5):
                    t = k / 4.0
                    du = s_dir * (0.16 + t * (step * 0.37))
                    dz = math.sin(t * math.pi * 1.45) * 0.078 * s_dir
                    if is_x_axis:
                        wave_pts.append(Vector((u_c + du, sign * (oy + 0.028), frieze_zc + dz)))
                    else:
                        wave_pts.append(Vector((sign * (ox + 0.028), u_c + du, frieze_zc + dz)))
                _bm_add_tube(bm_gold, wave_pts, [0.024, 0.026, 0.023, 0.018, 0.013], segs=4, cap_ends=True)

    add_scroll_wave_side(True,  +1.0, ox, 9)  # North edge
    add_scroll_wave_side(True,  -1.0, ox, 9)  # South edge
    add_scroll_wave_side(False, +1.0, oy, 7)  # East edge
    add_scroll_wave_side(False, -1.0, oy, 7)  # West edge

    # 10D. 4 Ornate Armored Antique-Gold Corner Bolsters (>=18mm clear of rails, shelf & verdigris!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx_c = sx * 7.280
            cy_c = sy * 5.280
            _bm_add_box(bm_gold, (cx_c, cy_c, -0.158), (0.52, 0.52, 0.440))
            _bm_add_box(bm_verd, (cx_c + sx * 0.04, cy_c + sy * 0.04, -0.160), (0.48, 0.48, 0.25))
            _bm_add_box(bm_glow, (cx_c + sx * 0.23, cy_c + sy * 0.23, -0.160), (0.14, 0.14, 0.12))

    return [
        _new_obj_from_bm("Frame_OceanSlatePlinth", bm_slate, mats["ocean_slate"]),
        _new_obj_from_bm("Frame_AntiqueGoldTrim", bm_gold, mats["sea_gold"]),
        _new_obj_from_bm("Frame_VerdigrisFrieze", bm_verd, mats["verdigris_bronze"]),
        _new_obj_from_bm("Frame_TurquoiseWaveGlow", bm_glow, mats["aqua_glow"]),
    ]


# ---------------------------------------------------------------------------
# 11. Perimeter Bioluminescent Kelp Groves & Coral Accents (OUTSIDE 14x10!)
# ---------------------------------------------------------------------------

def build_perimeter_reef(mats):
    """
    Tall graceful bioluminescent teal kelp groves, pink coral sea-fans & glowing aqua crystal buds
    perched strictly on the outer diorama rim OUTSIDE the playable 14x10 grid!
    South center (by < -5.0, bx in [-4.8, +4.8]) stays 100% clear for Hero Front & Low Tabletop cameras!
    """
    bm_kelp_d = bmesh.new()
    bm_kelp_b = bmesh.new()
    bm_pink = bmesh.new()
    bm_teal = bmesh.new()
    bm_crys = bmesh.new()

    z_rim = 0.040

    # Perimeter kelp groves (strictly |bx| >= 7.20 or by >= 5.20; South center completely clear!)
    kelp_groves = [
        # North Rim (framing North Trench mouth & NW/NE corners!)
        (-7.18,  5.18, 0.92, (-0.35,  0.40)),
        (-6.20,  5.22, 0.72, (-0.15,  0.45)),
        (-3.60,  5.22, 0.68, ( 0.00,  0.45)),
        (-1.55,  5.22, 0.88, (-0.18,  0.42)),
        ( 1.55,  5.22, 0.86, ( 0.18,  0.42)),
        ( 3.70,  5.22, 0.70, ( 0.05,  0.45)),
        ( 6.15,  5.22, 0.76, ( 0.18,  0.45)),
        ( 7.18,  5.18, 0.94, ( 0.35,  0.40)),
        # West Outer Rim (North & South of West Royal Terrace!)
        (-7.22,  3.65, 0.78, (-0.45,  0.10)),
        (-7.22,  2.35, 0.68, (-0.45,  0.08)),
        (-7.22, -1.65, 0.74, (-0.45, -0.10)),
        (-7.22, -3.55, 0.66, (-0.45, -0.15)),
        # East Outer Rim (North & South of East Royal Terrace!)
        ( 7.22,  3.55, 0.72, ( 0.45,  0.15)),
        ( 7.22,  1.65, 0.76, ( 0.45,  0.10)),
        ( 7.22, -2.35, 0.68, ( 0.45, -0.08)),
        ( 7.22, -3.65, 0.74, ( 0.45, -0.12)),
        # Extreme SW & SE outer corners only (low graceful framing, South center 100% open!)
        (-7.18, -5.18, 0.62, (-0.40, -0.35)),
        ( 7.18, -5.18, 0.62, ( 0.40, -0.35)),
    ]
    for idx, (kx, ky, kh, bias) in enumerate(kelp_groves):
        _bm_add_kelp_cluster(
            bm_kelp_d,
            bm_kelp_b,
            (kx, ky, z_rim),
            count=8,
            min_h=kh * 0.34,
            max_h=kh * 0.92,
            spread=0.145,
            width_scale=1.42,
            lean_mult=1.55,
            seed=9200 + idx * 29,
            out_bias=bias,
            segs=4,
        )
        # Anchor every perimeter kelp bouquet in a sculpted reef-coral cushion so fronds never look stuck on bare gold!
        base_bm = bm_teal if (idx % 2 == 0) else bm_pink
        _bm_add_rock(base_bm, (kx, ky, z_rim + 0.038), (0.125, 0.115, 0.068), seed=9450 + idx, subdivs=1, z_floor=z_rim - 0.01)

    # Vibrant Pink/Teal Coral Sea-Fans & Glowing Aqua Crystal Clusters along North/West/East rim!
    coral_spots = [
        (-5.10,  5.22, 1.15, "pink"),
        (-2.35,  5.22, 1.08, "teal"),
        ( 2.40,  5.22, 1.12, "pink"),
        ( 5.05,  5.22, 1.14, "teal"),
        (-7.22,  4.45, 1.10, "pink"),
        ( 7.22, -4.45, 1.10, "pink"),
        (-7.22, -2.65, 1.05, "teal"),
        ( 7.22,  2.65, 1.05, "teal"),
        (-7.22,  0.50, 0.96, "pink"),
        ( 7.22, -0.50, 0.96, "teal"),
    ]
    for idx, (cx_p, cy_p, sc, kind) in enumerate(coral_spots):
        tgt = bm_pink if kind == "pink" else bm_teal
        _bm_add_coral_fan(tgt, (cx_p, cy_p, z_rim), idx * 1.15, scale=sc, seed=9600 + idx * 23)
        _bm_add_rock(bm_teal if kind == "pink" else bm_pink, (cx_p, cy_p, z_rim + 0.045), (0.095, 0.090, 0.062), seed=9750 + idx, subdivs=1, z_floor=z_rim - 0.01)
        if idx % 2 == 0:
            _bm_add_crystal_shard(bm_crys, (cx_p + (0.15 if cx_p < 0 else -0.15), cy_p, z_rim), 0.34, 0.056, Vector((0.0, 0.22, 0.96)), sides=5)
            _bm_add_crystal_shard(bm_crys, (cx_p + (0.22 if cx_p < 0 else -0.22), cy_p, z_rim), 0.22, 0.040, Vector((0.18, 0.26, 0.92)), sides=5)

    return [
        _new_obj_from_bm("Perimeter_KelpDeep", bm_kelp_d, mats["kelp_deep"]),
        _new_obj_from_bm("Perimeter_KelpBright", bm_kelp_b, mats["kelp_bright"]),
        _new_obj_from_bm("Perimeter_CoralPink", bm_pink, mats["coral_pink"]),
        _new_obj_from_bm("Perimeter_CoralTeal", bm_teal, mats["coral_teal"]),
        _new_obj_from_bm("Perimeter_Crystals", bm_crys, mats["cyan_crystal"]),
    ]


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Verification + 4-Panel Studio Audit
# ---------------------------------------------------------------------------

def build_atlantis_diorama():
    clear_scene()
    tex_dir = os.path.join(SCRIPT_DIR, "diorama_tex")

    def tx(fname):
        return os.path.join(tex_dir, fname)

    # Full High-Resolution Studio PBR Textured Materials + Sculpted Reef & Metallic Accents
    mats = {
        "board_pbr": make_textured_pbr_mat(
            "Mat_AtlantisBoardPBR",
            tx("atlantis_board_albedo.jpg"),
            normal_path=tx("atlantis_board_normal.png"),
            rough_path=tx("atlantis_board_rough.jpg"),
            emissive_path=tx("atlantis_board_emissive.jpg"),
            metallic=0.0,
            roughness=0.72,
            normal_strength=0.95,
            emission_strength=0.65,
            mobile_mat_type=5,
            mobile_hex="#3896ab",
        ),
        "trench_pbr": make_textured_pbr_mat(
            "Mat_AtlantisTrenchPBR",
            tx("atlantis_trench_albedo.jpg"),
            emissive_path=tx("atlantis_trench_emissive.jpg"),
            metallic=0.0,
            roughness=0.22,
            emission_strength=1.2,
            mobile_mat_type=6,
            mobile_hex="#0c4a6e",
        ),
        "marble_pbr": make_textured_pbr_mat(
            "Mat_AtlantisMarblePBR",
            tx("atlantis_marble_albedo.jpg"),
            normal_path=tx("atlantis_marble_normal.png"),
            rough_path=tx("atlantis_marble_rough.jpg"),
            metallic=0.0,
            roughness=0.76,
            normal_strength=1.0,
            mobile_mat_type=7,
            mobile_hex="#c6d8d4",
        ),
        # Realistic Matte Stone, Reef, Shells & Bioluminescent Kelp (mobile_mat_type = 0)
        "mortar":         make_diorama_mat("Mat_AtlantisMortar", "#0c2a36", roughness=0.92),
        "ocean_slate":    make_diorama_mat("Mat_OceanSlate", "#14242d", roughness=0.84),
        "reef_rock":      make_diorama_mat("Mat_ReefRock", "#204857", roughness=0.84),
        "pearl_stone":    make_diorama_mat("Mat_PearlStone", "#dce8e2", roughness=0.76),
        "clam_outer":     make_diorama_mat("Mat_ClamOuter", "#efe1d8", roughness=0.74),
        "clam_inner":     make_diorama_mat("Mat_ClamInner", "#f7cbc6", roughness=0.68),
        "kelp_deep":      make_diorama_mat("Mat_KelpDeep", "#148c7a", roughness=0.76),
        "kelp_bright":    make_diorama_mat("Mat_KelpBright", "#42eccf", roughness=0.68),
        "coral_pink":     make_diorama_mat("Mat_CoralPink", "#e85d8a", roughness=0.78),
        "coral_peach":    make_diorama_mat("Mat_CoralPeach", "#f08a72", roughness=0.80),
        "coral_teal":     make_diorama_mat("Mat_CoralTeal", "#2ac5d0", roughness=0.76),
        "coral_lavender": make_diorama_mat("Mat_CoralLavender", "#a876db", roughness=0.78),
        # Crisp Atlantean Metals (mobile_mat_type = 1)
        "sea_gold":         make_diorama_mat("Mat_SeaGold", "#d4a94c", roughness=0.29, metallic=0.82, mobile_mat_type=1),
        "antique_bronze":   make_diorama_mat("Mat_AntiqueBronze", "#8a7142", roughness=0.34, metallic=0.74, mobile_mat_type=1),
        "verdigris_bronze": make_diorama_mat("Mat_VerdigrisBronze", "#3d7269", roughness=0.40, metallic=0.66, mobile_mat_type=1),
        # Vivid Emissives (mobile_mat_type = 3)
        "cyan_crystal": make_diorama_mat("Mat_CyanCrystal", "#67e8f9", roughness=0.24, emission_hex="#22d3ee", emission_strength=2.2, mobile_mat_type=3),
        "aqua_glow":    make_diorama_mat("Mat_AquaGlow", "#2dd4bf", roughness=0.26, emission_hex="#06b6d4", emission_strength=1.9, mobile_mat_type=3),
        "lantern_gold": make_diorama_mat("Mat_LanternGold", "#fbbf24", roughness=0.26, emission_hex="#f59e0b", emission_strength=1.95, mobile_mat_type=3),
        "pearl_glow":   make_diorama_mat("Mat_PearlGlow", "#fff7e6", roughness=0.22, emission_hex="#fef3c7", emission_strength=0.85, mobile_mat_type=3),
        # Translucent Glowing Biodome Glass (mobile_mat_type = 4)
        "dome_glass": make_diorama_mat("Mat_BiodomeGlass", "#22d3ee", roughness=0.16, emission_hex="#06b6d4", emission_strength=0.72, alpha=0.58, mobile_mat_type=4),
    }

    all_objs = []
    # 1. Carved 14x10 sunlit turquoise flagstone & pearl-marble terrain surface
    all_objs.extend(build_terrain_surface(mats))
    # 2. Recessed glowing sapphire Abyssal Ocean Trench + stepped underwater reef ledges
    all_objs.extend(build_abyssal_trench(mats))
    # 3. Twin Ancient Stone & Riveted Bronze Aqueduct Bridges (North cy=+2.0, South cy=-2.0)
    all_objs.extend(build_aqueduct_bridge("North", +2.0, mats))
    all_objs.extend(build_aqueduct_bridge("South", -2.0, mats))
    # 4. Elevated Stepped Pearl-Marble Royal Terraces + 4 Grand Sculpted Staircases
    # West Terrace: bx in [-7,-5], by in [-1,+2], stairs East into (2,4) & South into (1,6)
    west_clams = [
        ((-6.92, -0.90, elev_z(1)), math.radians(-38), 1.32),   # Iconic giant clam on SW outer terrace rim!
        ((-5.10,  1.88, elev_z(1)), math.radians(-135), 1.08),  # Pearl clam on NE outer terrace rim!
        ((-6.08, -1.08, elev_z(0)), math.radians(-20), 1.25),   # Giant clam nestled against West Terrace South wall!
    ]
    all_objs.extend(build_royal_terrace(
        "West", -7.0, -5.0, -1.0, +2.0, -7.0,
        [('E', -4.79, +0.5, '-X'), ('S', -5.5, -1.21, '+Y')],
        west_clams,
        mats,
    ))
    # East Terrace: bx in [+5,+7], by in [-2,+1], stairs West into (11,5) & North into (12,3)
    east_clams = [
        ((+6.92, +0.90, elev_z(1)), math.radians(142), 1.32),   # Iconic giant clam on NE outer terrace rim!
        ((+5.10, -1.88, elev_z(1)), math.radians(45), 1.08),    # Pearl clam on SW outer terrace rim!
        ((+6.08, +1.08, elev_z(0)), math.radians(160), 1.25),   # Giant clam nestled against East Terrace North wall!
    ]
    all_objs.extend(build_royal_terrace(
        "East", +5.0, +7.0, -2.0, +1.0, +7.0,
        [('W', +4.79, -0.5, '+X'), ('N', +5.5, +1.21, '-Y')],
        east_clams,
        mats,
    ))
    # 5. 2 Monumental Golden-Bronze & Cyan Crystal Trident Monuments: (1,2) & (12,7)
    all_objs.extend(build_trident_monument("NW", 1, 2, -32.0, mats))
    all_objs.extend(build_trident_monument("SE", 12, 7, 148.0, mats))
    # 6. 2 Luminous Atlantean Glass Biodome Pods: (3,3) & (10,6)
    all_objs.extend(build_biodome_pod("NW", 3, 3, -42.0, mats))
    all_objs.extend(build_biodome_pod("SE", 10, 6, 138.0, mats))
    # 7. 2 Vibrant Sculpted Pink & Turquoise Coral Reef Arches: (2,7) & (11,2)
    all_objs.extend(build_coral_arch("SW", 2, 7, 35.0, True, mats))
    all_objs.extend(build_coral_arch("NE", 11, 2, -145.0, False, mats))
    # 8. 2 Sunken Ruined Marble Temple Columns & Entablature: (4,1) & (9,8)
    all_objs.extend(build_sunken_temple_ruin("NW", 4, 1, -18.0, mats))
    all_objs.extend(build_sunken_temple_ruin("SE", 9, 8, 162.0, mats))
    # 9. Hindering Stealth Cover (12 tiles, z <= 0.33, rim-clustered!)
    all_objs.extend(build_hindering_cover(mats))
    # 10. Ornate Antique-Gold & Verdigris-Bronze Scroll-Wave Perimeter Frame
    all_objs.extend(build_atlantis_frame(mats))
    # 11. Perimeter Bioluminescent Kelp Groves & Coral Accents (strictly outside 14x10!)
    all_objs.extend(build_perimeter_reef(mats))

    models_dir = os.path.join(SCRIPT_DIR, "..", "public", "models")
    mobile_dir = os.path.join(SCRIPT_DIR, "mobile_meshes")

    export_diorama_dual(
        "diorama_atlantis",
        all_objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=("Board_", "Bridge_", "Terrace_", "Trident_", "Biodome_", "Ruins_", "Frame_"),
        mobile_max_verts=29500,
    )

    # Verify Mobile JSON strictly <= 30,000 verts and inspect mat_type breakdown!
    mob_json = os.path.join(mobile_dir, "diorama_atlantis.json")
    with open(mob_json, "r", encoding="utf-8") as f:
        mdata = json.load(f)
    vc = mdata["vCount"]
    tc = mdata["tCount"]
    mt_counts = Counter(mdata["col"][3::4])
    print(f"[ATLANTIS VERIFY] Mobile JSON vCount={vc} (limit<=30000), tCount={tc}, mat_types={dict(sorted(mt_counts.items()))}")
    if vc > 30000:
        raise RuntimeError(f"Atlantis Mobile vCount={vc} exceeded 30,000 budget!")

    glb_path = os.path.join(models_dir, "diorama_atlantis.glb")
    audit_png = os.path.join(SCRIPT_DIR, "..", "qa-artifacts", "diorama_audit", "atlantis_audit.png")
    sample_markers = [
        (3, 9, 0, '#3b82f6'),
        (6, 2, 0, '#22c55e'),
        (0, 4, 1, '#f59e0b'),
        (12, 5, 1, '#ef4444'),
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers, models_dir=models_dir)


if __name__ == "__main__":
    build_atlantis_diorama()
