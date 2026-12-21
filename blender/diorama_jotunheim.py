"""
HERO-TABLETOP — Full-3D Sculpted & PBR-Textured Diorama Board:
  `diorama_jotunheim` — "Jotunheim Frozen Spire" (12 x 10)

Exact Tactical Grid Contract (W = 12, H = 10, TILE_SIZE = 1.0, ELEV_H = 0.45):
  - Recessed Aurora-Lit Glacial Crevasse (16 tiles, omitted from board surface, abyss floor at z = -0.27):
      (0,4),(1,4),(0,5),(1,5),
      (4,4),(5,4),(6,4),(7,4),(4,5),(5,5),(6,5),(7,5),
      (10,4),(11,4),(10,5),(11,5)
    Lined with sheer faceted glacier ice cliffs & jagged translucent crystalline icicle teeth!
  - Twin Translucent Crystalline Ice Bridges (8 tiles, elev = 0, flat walkable deck z = -0.008, clear r < 0.42):
      West Crystal Bridge: (2,4),(3,4),(2,5),(3,5)
      East Crystal Bridge: (8,4),(9,4),(8,5),(9,5)
    Faceted ice-blue crystal bridge slabs with translucent hanging icicle fringes underneath (alpha = 0.68)!
  - Elevated Twin Terraced Glacier Cliffs (8 tiles, elev = 1, flat walkable top z = 0.442):
      West Glacier Cliff: (0,2),(1,2),(0,3),(1,3) + chiseled icy staircase descending East into (2, 2..3)
      East Glacier Cliff: (10,6),(11,6),(10,7),(11,7) + chiseled icy staircase descending West into (9, 6..7)
  - Heroic Blocking Landmarks (7 tiles):
      Half-Buried Frozen Viking Longship Prow with 6 Iron-Rimmed Painted Nordic Shields: (4,2),(5,2)
      4 Towering Translucent Cyan & Violet-Aurora Crystal Frost Spires (z <= 1.55): (2,1),(9,1),(2,8),(9,8)
      1 Jagged Frozen Glacier Slate Outcrop (z <= 0.95): (6,7)
  - Hindering Cover (10 tiles, z <= 0.34, rim/corner-clustered so tile centers stay clear):
      (3,3),(7,3),(4,6),(8,6),(1,7),(10,2),(5,8),(6,1),(3,7),(8,2)
  - Perimeter Frame:
      Heavy beveled dark frosted-iron diorama frame (z = -0.38..0.04) with continuous glowing
      Aurora Borealis emerald-cyan-violet LED inlay channel running all 4 sides!

Outputs:
  - D:\\heroclix\\public\\models\\diorama_jotunheim.glb
  - D:\\heroclix\\blender\\mobile_meshes\\diorama_jotunheim.json  (<= 30,000 verts, Uint16-safe)
  - D:\\heroclix\\qa-artifacts\\diorama_audit\\jotunheim_audit.png
"""

import json
import math
import os
import random
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from sculpt_core import (
    clear_scene,
    link_obj,
    rot_deg,
    set_smooth,
)
from diorama_core import (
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
    srgb_to_lin_rgb,
    tile_xy,
)

# ---------------------------------------------------------------------------
# Exact 12x10 Tactical Grid Contract
# ---------------------------------------------------------------------------
W = 12
H = 10
CREVASSE_Z = -0.270

CREVASSE_TILES = {
    (0, 4), (1, 4), (0, 5), (1, 5),
    (4, 4), (5, 4), (6, 4), (7, 4),
    (4, 5), (5, 5), (6, 5), (7, 5),
    (10, 4), (11, 4), (10, 5), (11, 5),
}
WEST_BRIDGE = {(2, 4), (3, 4), (2, 5), (3, 5)}
EAST_BRIDGE = {(8, 4), (9, 4), (8, 5), (9, 5)}
BRIDGE_TILES = WEST_BRIDGE | EAST_BRIDGE

WEST_CLIFF = {(0, 2), (1, 2), (0, 3), (1, 3)}
EAST_CLIFF = {(10, 6), (11, 6), (10, 7), (11, 7)}
CLIFF_TILES = WEST_CLIFF | EAST_CLIFF

SHIP_TILES = {(4, 2), (5, 2)}
SPIRE_TILES = {(2, 1), (9, 1), (2, 8), (9, 8)}
OUTCROP_TILES = {(6, 7)}
BLOCKING_TILES = SHIP_TILES | SPIRE_TILES | OUTCROP_TILES

HINDERING_TILES = {
    (3, 3), (7, 3), (4, 6), (8, 6), (1, 7),
    (10, 2), (5, 8), (6, 1), (3, 7), (8, 2),
}

# Strict Tactical Contract Verification
assert len(CREVASSE_TILES) == 16
assert len(BRIDGE_TILES) == 8
assert len(CLIFF_TILES) == 8
assert len(BLOCKING_TILES) == 7
assert len(HINDERING_TILES) == 10
assert not (CREVASSE_TILES & BRIDGE_TILES)
assert not (CREVASSE_TILES & CLIFF_TILES)
assert not (CREVASSE_TILES & BLOCKING_TILES)
assert not (CREVASSE_TILES & HINDERING_TILES)
assert not (BRIDGE_TILES & CLIFF_TILES)
assert not (BRIDGE_TILES & BLOCKING_TILES)
assert not (BRIDGE_TILES & HINDERING_TILES)
assert not (CLIFF_TILES & BLOCKING_TILES)
assert not (CLIFF_TILES & HINDERING_TILES)
assert not (BLOCKING_TILES & HINDERING_TILES)


# ---------------------------------------------------------------------------
# Smooth Aurora Borealis Ribbon Color Function & Packed PBR Material
# ---------------------------------------------------------------------------

def _aurora_srgb(u, v=0.5):
    """
    Smooth Northern Lights (Aurora Borealis) emerald -> turquoise -> icy cyan -> cosmic violet
    color ribbon with dark recessed lens bezel falloff near v=0 and v=1!
    """
    # Rich multi-wave aurora curtain oscillation (seamless in u in [0, 1))
    ang = u * 2.0 * math.pi
    w_em = 0.5 + 0.5 * math.sin(ang * 3.0 + 0.4 + 0.45 * math.sin(ang * 2.0))
    w_cy = 0.5 + 0.5 * math.sin(ang * 4.0 + 2.1 + 0.35 * math.cos(ang * 3.0))
    w_vi = 0.5 + 0.5 * math.sin(ang * 2.0 + 4.3 + 0.50 * math.sin(ang * 5.0))
    shimmer = 0.78 + 0.22 * math.sin(ang * 9.0 + v * 4.2)

    # Rich, jewel-toned Northern Lights palette (never blown-out pastel white/pink!)
    # Base deep Arctic sapphire + emerald + turquoise + cosmic aurora violet
    r = 0.03 + 0.04 * w_em + 0.05 * w_cy + 0.44 * (w_vi ** 1.8)
    g = 0.14 + 0.68 * (w_em ** 1.3) + 0.42 * (w_cy ** 1.4) + 0.08 * (w_vi ** 1.6)
    b = 0.24 + 0.36 * w_em + 0.66 * (w_cy ** 1.2) + 0.72 * (w_vi ** 1.4)

    # Soft vertical recessed channel glow envelope (brightest along core band, dark near iron lip!)
    env = math.sin(max(0.0, min(1.0, v)) * math.pi) ** 0.72
    core_boost = 0.58 + 0.52 * math.exp(-((v - 0.52) ** 2) / 0.055)
    fac = env * core_boost * shimmer
    return (
        max(0.0, min(1.0, r * fac)),
        max(0.0, min(1.0, g * fac)),
        max(0.0, min(1.0, b * fac)),
    )


def make_aurora_led_mat(albedo_path, emissive_path, name="Mat_AuroraLEDStrip"):
    """
    Create a buttery-smooth, jewel-toned glowing Aurora Borealis (emerald-teal-cyan-violet)
    perimeter LED channel material backed by the real packed disk PBR Aurora textures
    (100% reliable glTF GLB packing!) while tagging mobile_mat_type=3 for smooth vertex-colored
    Mobile WebGL2 emissive rendering!
    """
    return make_textured_pbr_mat(
        name,
        albedo_path,
        emissive_path=emissive_path,
        metallic=0.05,
        roughness=0.18,
        emission_strength=2.35,
        mobile_mat_type=3,
        mobile_hex="#2dd4bf",
    )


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


def _bm_add_box(bm, center, size, rot_mat3=None, top_scale=1.0, top_scale_x=None, top_scale_y=None):
    """Crisp 8-vert box with optional trapezoidal top taper directly into bm."""
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    tsx = top_scale if top_scale_x is None else top_scale_x
    tsy = top_scale if top_scale_y is None else top_scale_y
    local = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)), Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx * tsx, -hy * tsy, hz)), Vector((hx * tsx, -hy * tsy, hz)),
        Vector((hx * tsx, hy * tsy, hz)), Vector((-hx * tsx, hy * tsy, hz)),
    ]
    c = Vector(center)
    vs = [bm.verts.new((rot_mat3 @ p if rot_mat3 is not None else p) + c) for p in local]
    bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
    bm.faces.new((vs[4], vs[5], vs[6], vs[7]))
    bm.faces.new((vs[0], vs[1], vs[5], vs[4]))
    bm.faces.new((vs[1], vs[2], vs[6], vs[5]))
    bm.faces.new((vs[2], vs[3], vs[7], vs[6]))
    bm.faces.new((vs[3], vs[0], vs[4], vs[7]))


def _bm_add_rock(bm, center, radii, seed=1, subdivs=1, z_floor=None, flat_top=None, rot_mat3=None, jagged=0.38):
    """Add a chiseled faceted glacier rock, slate crag, or snowdrift mound directly into bm."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radii
    c = Vector(center)
    vmap = {}
    for v in tmp.verts:
        n = (1.0 - jagged * 0.5) + jagged * rng.random()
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


def _bm_add_snow_drift(bm, center, radii, seed=1, z_floor=None, flat_top=None, rot_mat3=None, segs=12, rings=5):
    """
    Smooth wind-swept Arctic snowdrift dome (cohesive soft drift instead of faceted icosphere lumps!).
    Flattens cleanly onto z_floor with gentle sinusoidal wind ripples.
    """
    rng = random.Random(seed)
    rx, ry, rz = radii
    c = Vector(center)
    p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    vrings = []
    for ri in range(rings):
        # Elevation angle from 0 (base rim) up to pi/2 (apex)
        t = ri / rings
        phi = t * (math.pi * 0.46)
        rad_m = math.cos(phi)
        z_m = math.sin(phi)
        ring = []
        for si in range(segs):
            a = 2.0 * math.pi * si / segs
            wob = 1.0 + 0.14 * math.sin(a * 2.0 + p1) + 0.08 * math.cos(a * 3.0 + p2)
            p = Vector((math.cos(a) * rx * rad_m * wob, math.sin(a) * ry * rad_m * wob, rz * z_m * (0.92 + 0.12 * wob)))
            if rot_mat3 is not None:
                p = rot_mat3 @ p
            p += c
            if z_floor is not None and p.z < z_floor:
                p.z = z_floor
            if flat_top is not None and p.z > flat_top:
                p.z = flat_top
            ring.append(bm.verts.new(p))
        vrings.append(ring)

    p_top = Vector((0.0, 0.0, rz))
    if rot_mat3 is not None:
        p_top = rot_mat3 @ p_top
    p_top += c
    if flat_top is not None and p_top.z > flat_top:
        p_top.z = flat_top
    v_top = bm.verts.new(p_top)

    # Bottom cap
    bm.faces.new(list(reversed(vrings[0])))
    for ri in range(rings - 1):
        r0, r1 = vrings[ri], vrings[ri + 1]
        for si in range(segs):
            nsi = (si + 1) % segs
            bm.faces.new((r0[si], r0[nsi], r1[nsi], r1[si]))
    top_r = vrings[-1]
    for si in range(segs):
        nsi = (si + 1) % segs
        bm.faces.new((top_r[si], top_r[nsi], v_top))


def _bm_add_crystal_prism(bm, base_pt, radius, height, rot_mat3=None, sides=6, tip_frac=0.30, taper=0.80, skew_xy=(0.0, 0.0), seed=1):
    """
    Razor-sharp flat-shaded crystalline prism (hexagonal/pentagonal shaft + asymmetric faceted tip).
    Base sits at local z=0, shaft shoulders at z=height*(1-tip_frac), apex at z=height.
    """
    rng = random.Random(seed)
    bp = Vector(base_pt)
    sh_z = height * (1.0 - tip_frac)

    bot_v = []
    mid_v = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        rw = 0.88 + 0.24 * rng.random()
        ca, sa = math.cos(a) * rw, math.sin(a) * rw
        p_bot = Vector((ca * radius, sa * radius, 0.0))
        p_mid = Vector((ca * radius * taper + skew_xy[0] * 0.45, sa * radius * taper + skew_xy[1] * 0.45, sh_z + rng.uniform(-0.04, 0.04) * height))
        if rot_mat3 is not None:
            p_bot = rot_mat3 @ p_bot
            p_mid = rot_mat3 @ p_mid
        bot_v.append(bm.verts.new(bp + p_bot))
        mid_v.append(bm.verts.new(bp + p_mid))

    p_tip = Vector((skew_xy[0], skew_xy[1], height))
    if rot_mat3 is not None:
        p_tip = rot_mat3 @ p_tip
    v_tip = bm.verts.new(bp + p_tip)

    bm.faces.new(list(reversed(bot_v)))
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((bot_v[i], bot_v[ni], mid_v[ni], mid_v[i]))
        bm.faces.new((mid_v[i], mid_v[ni], v_tip))


def _bm_add_icicle(bm, top_pt, radius, length, sides=5, tilt_xy=(0.0, 0.0), seed=1):
    """Sharp hanging translucent crystalline icicle tapering cleanly downward (-Z)."""
    rng = random.Random(seed)
    tp = Vector(top_pt)
    mid_z = -length * 0.44
    top_v = []
    mid_v = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides + rng.uniform(-0.18, 0.18)
        rw = 0.84 + 0.30 * rng.random()
        ca, sa = math.cos(a) * rw, math.sin(a) * rw
        top_v.append(bm.verts.new(tp + Vector((ca * radius, sa * radius, 0.0))))
        mid_v.append(bm.verts.new(tp + Vector((ca * radius * 0.50 + tilt_xy[0] * 0.45, sa * radius * 0.50 + tilt_xy[1] * 0.45, mid_z))))
    v_tip = bm.verts.new(tp + Vector((tilt_xy[0], tilt_xy[1], -length)))

    bm.faces.new(top_v)
    for i in range(sides):
        ni = (i + 1) % sides
        bm.faces.new((top_v[ni], top_v[i], mid_v[i], mid_v[ni]))
        bm.faces.new((mid_v[ni], mid_v[i], v_tip))


def _bm_add_disc(bm, center, radius, thickness, rot_mat3=None, segs=14, dome=0.0):
    """Crisp circular shield disc / iron umbo boss with optional front curvature."""
    c = Vector(center)
    hz = thickness * 0.5
    front_ring = []
    back_ring = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a) * radius, math.sin(a) * radius
        pf = Vector((ca, sa, hz))
        pb = Vector((ca, sa, -hz))
        if rot_mat3 is not None:
            pf = rot_mat3 @ pf
            pb = rot_mat3 @ pb
        front_ring.append(bm.verts.new(c + pf))
        back_ring.append(bm.verts.new(c + pb))

    pc_f = Vector((0.0, 0.0, hz + dome))
    pc_b = Vector((0.0, 0.0, -hz))
    if rot_mat3 is not None:
        pc_f = rot_mat3 @ pc_f
        pc_b = rot_mat3 @ pc_b
    vf = bm.verts.new(c + pc_f)
    vb = bm.verts.new(c + pc_b)

    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((vf, front_ring[i], front_ring[ni]))
        bm.faces.new((vb, back_ring[ni], back_ring[i]))
        bm.faces.new((back_ring[i], back_ring[ni], front_ring[ni], front_ring[i]))


def _bm_add_ring_band(bm, center, r_in, r_out, thickness, rot_mat3=None, segs=14):
    """Hollow circular forged-iron shield rim band."""
    c = Vector(center)
    hz = thickness * 0.5
    fi, fo, bi, bo = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        pts = [
            Vector((ca * r_in, sa * r_in, hz)),
            Vector((ca * r_out, sa * r_out, hz)),
            Vector((ca * r_in, sa * r_in, -hz)),
            Vector((ca * r_out, sa * r_out, -hz)),
        ]
        if rot_mat3 is not None:
            pts = [rot_mat3 @ p for p in pts]
        fi.append(bm.verts.new(c + pts[0]))
        fo.append(bm.verts.new(c + pts[1]))
        bi.append(bm.verts.new(c + pts[2]))
        bo.append(bm.verts.new(c + pts[3]))
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
        bm.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
        bm.faces.new((bo[i], bo[ni], fo[ni], fo[i]))
        bm.faces.new((bi[ni], bi[i], fi[i], fi[ni]))


def _bm_add_tube(bm, points, radii, segs=7, cap_ends=True):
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


# ---------------------------------------------------------------------------
# 1. Carved 12x10 Glacier Slate & Snowdrift Board Surface
# ---------------------------------------------------------------------------

def build_terrain_surface(mats):
    rng = random.Random(1307)
    tile_specs = {}

    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in CREVASSE_TILES:
                tile_specs[(gx, gy)] = {'z_top': None}
                continue

            patch = math.sin(gx * 0.70 + gy * 0.58) * math.cos(gx * 0.42 - gy * 0.80)
            jitter = rng.uniform(-0.024, 0.024) + patch * 0.020

            if (gx, gy) in CLIFF_TILES:
                top = hex_vary("#dceef8", jitter * 0.5)
                side = hex_vary("#7cb3d4", jitter * 0.4)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(1),
                    'z_bot': -0.04,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.032,
                    'bevel_z': 0.020,
                    'shrink': 0.008,
                }
            elif (gx, gy) in BRIDGE_TILES:
                # Sleek suspended translucent-look ice bridge slab hovering well above z = -0.27 aurora abyss!
                top = hex_vary("#72d0f7", jitter * 0.45)
                side = hex_vary("#38bdf8", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': -0.068,  # Tall open 0.20m aurora window underneath + dramatic hanging icicles!
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.032,
                    'bevel_z': 0.018,
                    'shrink': 0.010,
                }
            elif (gx, gy) in SHIP_TILES:
                top = hex_vary("#e2f1fa", jitter * 0.4)
                side = hex_vary("#76a8c7", jitter * 0.4)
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
                base_hex = "#c6e1f2" if patch > 0.15 else ("#a2c9e2" if patch < -0.15 else "#b7d8eb")
                top = hex_vary(base_hex, jitter * 0.8)
                side = hex_vary("#5f93b5", jitter * 0.4)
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
        wall_mat=mats["ice_pbr"],
        wall_uv_scale=1.5,
    )

    # Frosted dark-ice mortar sub-backing ONLY under solid North & South banks (never under crevasse/bridges!)
    bm_m = bmesh.new()
    _bm_add_box(bm_m, (0.0, 3.0, -0.056), (W - 0.02, 3.96, 0.05))
    _bm_add_box(bm_m, (0.0, -3.0, -0.056), (W - 0.02, 3.96, 0.05))
    mortar_obj = _new_obj_from_bm("Board_MortarBack", bm_m, mats["mortar"])

    return [board_obj, mortar_obj]


# ---------------------------------------------------------------------------
# 2. Recessed Aurora-Lit Glacial Crevasse Abyss + Jagged Ice Cliffs & Icicles
# ---------------------------------------------------------------------------

def build_glacial_crevasse(mats):
    """
    Recessed Aurora-Lit Glacial Crevasse (z = -0.27):
      - Open subdivided aurora abyss floor with EXPLICIT upward face normals (f.normal.z > 0,
        NEVER recalc_face_normals!) textured with mat_crevasse via apply_board_planar_uv(obj, 12, 10)
      - Dramatic faceted glacier ice cliffs & stepped crystalline ledges lining all 3 crevasse cavities
      - Sharp translucent crystalline icicle teeth & emerging frost fangs lining the sheer chasm walls
      - Crisp matte snow cornice fringes softly hugging the chasm rim edges (strictly z <= -0.006)
    """
    objs = []
    hw = W * 0.5

    # 2A. Recessed Aurora Abyss Floor Sheet (z = -0.27, strictly upward normals!)
    bm_abyss = bmesh.new()
    x0, x1 = -hw - 0.02, hw + 0.02
    y0, y1 = -1.04, 1.04
    nx, ny = 42, 8
    grid = []
    for iy in range(ny + 1):
        py = y0 + (y1 - y0) * (iy / ny)
        row = []
        for ix in range(nx + 1):
            px = x0 + (x1 - x0) * (ix / nx)
            ripple = 0.0028 * math.sin(px * 1.45 + py * 1.9) * math.cos(px * 0.72 - py * 1.3)
            row.append(bm_abyss.verts.new(Vector((px, py, CREVASSE_Z + ripple))))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            bm_abyss.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))

    bm_abyss.normal_update()
    for f in bm_abyss.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    bm_abyss.normal_update()
    assert all(f.normal.z > 0.80 for f in bm_abyss.faces), "Crevasse abyss faces MUST point strictly UP (+Z)!"

    abyss_obj = _new_obj_from_bm("Board_CrevasseAbyss", bm_abyss, mats["crevasse_pbr"], smooth=True, recalc=False)
    apply_board_planar_uv(abyss_obj, W, H)
    objs.append(abyss_obj)

    # 2B. Jagged Faceted Glacier Ice Chasm Walls + Translucent Ice Teeth + Snow Rim Cornices
    bm_wall = bmesh.new()
    bm_teeth = bmesh.new()
    bm_snow_lip = bmesh.new()
    rng = random.Random(6109)

    def add_ice_chasm_bank(xs, xe, y_edge, dir_y, count, phase=0.0):
        for i in range(count):
            t = (i + 0.5) / count
            px = xs + (xe - xs) * t + rng.uniform(-0.05, 0.05)
            spur = max(0.0, math.sin(px * 1.35 + phase)) * 0.18
            protrude = 0.075 + spur + rng.uniform(0.0, 0.085)
            py = y_edge + dir_y * protrude * 0.65
            rx = rng.uniform(0.20, 0.34)
            ry = rng.uniform(0.11, 0.19) + spur * 0.36
            rz = rng.uniform(0.21, 0.28)
            sd = rng.randint(1, 99999)

            # Main vertical sheared glacier ice cliff buttress (mat_ice)
            _bm_add_rock(
                bm_wall,
                (px, py, -0.155),
                (rx, ry, rz),
                seed=sd,
                subdivs=1,
                z_floor=CREVASSE_Z - 0.03,
                flat_top=-0.018,
                jagged=0.44,
            )

            # Lower jagged crystalline ice shelf jutting deeper into the aurora chasm
            if spur > 0.05 or (i % 3 == 0):
                _bm_add_rock(
                    bm_wall,
                    (px + rng.uniform(-0.06, 0.06), y_edge + dir_y * (protrude + 0.12), -0.220),
                    (rx * 0.80, ry * 0.72, 0.100),
                    seed=sd + 13,
                    subdivs=1,
                    z_floor=CREVASSE_Z - 0.03,
                    flat_top=-0.120,
                    jagged=0.46,
                )

            # Bold sharp translucent crystalline icicles hanging along sheer chasm cliff walls (z=-0.265..-0.025)
            ic_x = px + rng.uniform(-0.08, 0.08)
            ic_y = y_edge + dir_y * (protrude * 0.88 + 0.055)
            ic_len = rng.uniform(0.14, 0.235)
            _bm_add_icicle(
                bm_teeth,
                (ic_x, ic_y, -0.024),
                radius=rng.uniform(0.030, 0.050),
                length=ic_len,
                sides=5,
                tilt_xy=(rng.uniform(-0.012, 0.012), dir_y * rng.uniform(0.008, 0.026)),
                seed=sd + 29,
            )
            if i % 2 == 1:
                # Upward-pointing translucent glacial crystal tooth rising along chasm floor shoulder!
                rm_sh = rot_deg(dir_y * rng.uniform(12, 24), rng.uniform(-14, 14), rng.uniform(0, 180))
                _bm_add_crystal_prism(
                    bm_teeth,
                    (px + rng.uniform(-0.06, 0.06), y_edge + dir_y * (protrude + 0.15), CREVASSE_Z - 0.01),
                    radius=rng.uniform(0.044, 0.068),
                    height=rng.uniform(0.15, 0.23),
                    rot_mat3=rm_sh,
                    sides=5,
                    tip_frac=0.42,
                    seed=sd + 41,
                )

            # Soft matte snow rim lip hugging strictly along chasm edge (z <= -0.009)
            if i % 2 == 1:
                _bm_add_snow_drift(
                    bm_snow_lip,
                    (px, y_edge + dir_y * 0.015, -0.032),
                    (rx * 0.78, 0.065, 0.024),
                    seed=sd + 53,
                    z_floor=-0.055,
                    flat_top=-0.009,
                    segs=8,
                    rings=3,
                )

    spans = [(-5.92, -4.08, 8), (-1.92, 1.92, 16), (4.08, 5.92, 8)]
    for si, (xs, xe, cnt) in enumerate(spans):
        add_ice_chasm_bank(xs, xe,  0.992, -1.0, cnt, phase=si * 1.3 + 0.2)
        add_ice_chasm_bank(xs, xe, -0.992,  1.0, cnt, phase=si * 1.7 + 2.1)

    # Sheer frozen end-walls at West (-5.96) and East (+5.96) sealing chasm cleanly inside iron frame
    for sx in (-1.0, 1.0):
        ex = sx * 5.96
        for k in range(7):
            py = -0.82 + k * 0.273
            _bm_add_rock(
                bm_wall,
                (ex - sx * 0.075, py, -0.155),
                (0.14, 0.21, 0.23),
                seed=700 + int(sx * 19) + k * 7,
                subdivs=1,
                z_floor=CREVASSE_Z - 0.03,
                flat_top=-0.018,
                jagged=0.42,
            )
            if k % 2 == 0:
                _bm_add_icicle(
                    bm_teeth,
                    (ex - sx * 0.13, py, -0.026),
                    radius=0.036,
                    length=rng.uniform(0.14, 0.22),
                    sides=5,
                    tilt_xy=(-sx * 0.018, 0.0),
                    seed=770 + k * 11,
                )

    wall_obj = _new_obj_from_bm("Board_CrevasseIceWalls", bm_wall, mats["ice_pbr"])
    apply_box_uv(wall_obj, scale=1.5)
    objs.append(wall_obj)
    objs.append(_new_obj_from_bm("Board_CrevasseIcicles", bm_teeth, mats["ice_bridge_trans"]))
    objs.append(_new_obj_from_bm("Board_CrevasseSnowLip", bm_snow_lip, mats["snow"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 3. Twin Translucent Crystalline Ice Bridges (West cx=-3.0, East cx=+3.0)
# ---------------------------------------------------------------------------

def build_crystal_bridge(name, cx, mats):
    """
    Faceted translucent crystalline ice bridge spanning the glowing aurora crevasse:
      - Flat walkable top deck at z = -0.008 is on Board_Surface (z_bot = -0.068, clear r < 0.42!)
      - Bold translucent crystalline underside slab bevel + 3 faceted ice arch ribs
      - Prominent jagged translucent hanging icicle curtains (alpha = 0.68) dangling down over the abyss
      - Crisp faceted glacial crystal side cheeks (|x - cx| >= 0.945 -> 100% clear of walkable deck!)
    """
    objs = []
    bm_trans = bmesh.new()
    bm_ice = bmesh.new()
    bm_snow = bmesh.new()
    rng = random.Random(int(abs(cx) * 137) + 41)

    # 3A. Translucent Crystalline Underside Bevel & 3 Parabolic Ice Arch Ribs
    _bm_add_box(bm_trans, (cx, 0.0, -0.088), (1.94, 1.94, 0.042), top_scale=1.05)

    segs = 8
    span_y = 1.96
    for rx_off, rw in [(-0.88, 0.16), (0.0, 0.20), (0.88, 0.16)]:
        for i in range(segs):
            u0 = (i / segs) * 2.0 - 1.0
            u1 = ((i + 1) / segs) * 2.0 - 1.0
            y0, y1 = u0 * (span_y * 0.5), u1 * (span_y * 0.5)
            z0 = -0.085 - 0.168 * (u0 * u0)
            z1 = -0.085 - 0.168 * (u1 * u1)
            ym = 0.5 * (y0 + y1)
            zm = 0.5 * (z0 + z1)
            ang = math.atan2(z1 - z0, y1 - y0)
            seg_len = math.hypot(y1 - y0, z1 - z0) * 1.06
            rm = Euler((ang, 0.0, 0.0), 'XYZ').to_matrix()
            _bm_add_box(bm_trans, (cx + rx_off, ym, zm), (rw, seg_len, 0.062), rm, top_scale=0.90)

    # Anchoring faceted glacier-ice bridge abutments into North & South chasm walls
    for sy in (-1.0, 1.0):
        _bm_add_box(bm_ice, (cx, sy * 1.00, -0.175), (2.08, 0.20, 0.24), top_scale=0.92)

    # 3B. Dramatic Translucent Hanging Icicle Curtains & Faceted Ice Side Cheeks!
    for sx in (-1.0, 1.0):
        edge_x = cx + sx * 0.985
        # Chiseled faceted translucent crystalline ice side cheeks hugging outer flanks (proud by 0.05m)
        for k in range(7):
            yk = -0.84 + k * 0.28
            _bm_add_box(
                bm_trans,
                (cx + sx * 1.012, yk, -0.036),
                (0.098, 0.285, 0.102),
                rot_deg(rng.uniform(-3, 3), sx * rng.uniform(-7, 4), rng.uniform(-3, 3)),
                top_scale=0.80,
            )

        # 16 bold razor-sharp hanging translucent icicle stalactites along EACH exposed bridge side!
        # Reaching dramatically down toward the glowing aurora crevasse (length 0.14..0.24m!)
        n_ic = 16
        for k in range(n_ic):
            u = (k / (n_ic - 1)) * 2.0 - 1.0
            yk = u * 0.91 + rng.uniform(-0.020, 0.020)
            arch_env = 1.0 - 0.20 * (u * u)
            rhythm = 1.35 if (k % 3 == 1) else (0.74 if (k % 3 == 0) else 1.04)
            ic_len = min(0.238, (0.155 * arch_env * rhythm) + rng.uniform(0.015, 0.042))
            ic_rad = rng.uniform(0.040, 0.066) * (0.88 + 0.22 * (rhythm > 1.0))
            _bm_add_icicle(
                bm_trans,
                (edge_x + sx * rng.uniform(0.005, 0.040), yk, -0.044),
                radius=ic_rad,
                length=ic_len,
                sides=5,
                tilt_xy=(sx * rng.uniform(-0.005, 0.018), rng.uniform(-0.010, 0.010)),
                seed=int(abs(cx) * 53 + sx * 19 + k * 17),
            )

        # Low crystalline faceted frost curb strictly on outer bridge edge (inner face >= 0.448m from tile center!)
        for k in range(5):
            yk = -0.74 + k * 0.37
            _bm_add_box(
                bm_trans,
                (cx + sx * 0.992, yk, 0.016),
                (0.078, 0.28, 0.056),
                rot_deg(0.0, sx * 8.0, rng.uniform(-4, 4)),
                top_scale=0.68,
            )

        # Smooth wind-blown snow tufts anchoring the 4 bridge shoulders
        for sy in (-1.0, 1.0):
            _bm_add_snow_drift(
                bm_snow,
                (cx + sx * 0.96, sy * 0.97, -0.010),
                (0.13, 0.14, 0.042),
                seed=int(abs(cx) * 29 + sx * 7 + sy * 11),
                z_floor=-0.03,
                flat_top=0.028,
                segs=8,
                rings=3,
            )

    # 8 additional icicles suspended right beneath the central bridge arch for low-angle silhouettes!
    for k in range(8):
        yk = -0.74 + k * 0.21
        _bm_add_icicle(
            bm_trans,
            (cx + rng.uniform(-0.34, 0.34), yk, -0.095),
            radius=rng.uniform(0.026, 0.040),
            length=rng.uniform(0.10, 0.165),
            sides=5,
            seed=900 + int(cx * 11) + k * 13,
        )

    o_ice = _new_obj_from_bm(f"Bridge_{name}_AbutIce", bm_ice, mats["ice_pbr"])
    apply_box_uv(o_ice, scale=1.5)
    objs.append(o_ice)
    objs.append(_new_obj_from_bm(f"Bridge_{name}_Crystal", bm_trans, mats["ice_bridge_trans"]))
    objs.append(_new_obj_from_bm(f"Bridge_{name}_Snow", bm_snow, mats["snow"], smooth=True))
    return objs


# ---------------------------------------------------------------------------
# 4. Twin Terraced Glacier Cliffs (elev = 1) + Chiseled Icy Staircases
# ---------------------------------------------------------------------------

def build_glacier_cliff(name, cx, cy, stair_face, mats):
    """
    Terraced 2x2 Glacier Cliff Platform (flat walkable top z = 0.442, clear r < 0.42 on all 4 tiles):
      - Dramatic fluted vertical blue-ice cliff columns & stepped glacial strata textured with mat_ice
      - Smooth overhanging matte Arctic snowdrifts draped along outer ledges & terraced shelves
      - Chiseled icy sculpted staircase descending East (West Cliff) or West (East Cliff)
        with crisp snow-dusted treads & frosted balustrades!
    """
    objs = []
    bm_ice = bmesh.new()
    bm_snow = bmesh.new()
    bm_trans = bmesh.new()
    bm_rock = bmesh.new()

    top_z = elev_z(1)  # 0.442
    rng = random.Random(int(abs(cx * 71 + cy * 37)) + 19)
    board_edge = 'W' if cx < 0 else 'E'

    # 4A. Fluted Vertical Glacial Ice Cliff Columns & Terraced Ice/Snow Shelves!
    def add_cliff_wall(side, n_cols, skip_mid=False):
        for i in range(n_cols):
            u = -0.88 + (1.76 * i / max(1, n_cols - 1))
            if skip_mid and abs(u) < 0.54:
                continue
            w_c = rng.uniform(0.24, 0.36)
            d_c = rng.uniform(0.11, 0.165)
            h_c = top_z - 0.006 - rng.uniform(0.0, 0.025)
            z_mid = (h_c - 0.03) * 0.5
            tilt = rot_deg(rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-6, 6))

            if side == 'N':
                pos = (cx + u, cy + 1.00 + d_c * 0.28, z_mid)
                sz = (w_c, d_c, h_c + 0.03)
                out_v = Vector((0, 1, 0))
            elif side == 'S':
                pos = (cx + u, cy - 1.00 - d_c * 0.28, z_mid)
                sz = (w_c, d_c, h_c + 0.03)
                out_v = Vector((0, -1, 0))
            elif side == 'E':
                pos = (cx + 1.00 + d_c * 0.28, cy + u, z_mid)
                sz = (d_c, w_c, h_c + 0.03)
                out_v = Vector((1, 0, 0))
            else:
                pos = (cx - 1.00 - d_c * 0.28, cy + u, z_mid)
                sz = (d_c, w_c, h_c + 0.03)
                out_v = Vector((-1, 0, 0))

            # Main vertical sheared glacier ice crag column
            _bm_add_box(bm_ice, pos, sz, tilt, top_scale=0.78)

            # Mid-height stepped glacial shelf buttress + smooth snowdrift shelf cushion!
            if i % 2 == 0:
                shelf_h = rng.uniform(0.18, 0.27)
                shelf_p = Vector(pos) + out_v * 0.065 + Vector((0, 0, (shelf_h * 0.5) - z_mid - 0.015))
                s_sz = (sz[0] * 0.94, sz[1] * 1.18, shelf_h) if side in ('N', 'S') else (sz[0] * 1.18, sz[1] * 0.94, shelf_h)
                _bm_add_box(bm_ice, shelf_p, s_sz, rot_deg(rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-5, 5)), top_scale=0.82)
                _bm_add_snow_drift(
                    bm_snow,
                    shelf_p + Vector((0, 0, shelf_h * 0.44)),
                    (0.135 if side in ('N', 'S') else 0.085, 0.085 if side in ('N', 'S') else 0.135, 0.044),
                    seed=rng.randint(1, 9999),
                    z_floor=shelf_h * 0.35,
                    flat_top=shelf_h + 0.038,
                    segs=8,
                    rings=3,
                )

            # Soft overhanging matte snow cornice draping ONLY extreme outer non-stair cliff rim (r > 0.435!)
            if side != stair_face and i % 2 == 0:
                lip_p = Vector(pos) - out_v * 0.048 + Vector((0, 0, top_z - z_mid - 0.022))
                rad = (w_c * 0.92, 0.062, 0.046) if side in ('N', 'S') else (0.062, w_c * 0.92, 0.046)
                _bm_add_snow_drift(
                    bm_snow, lip_p, rad, seed=rng.randint(1, 9999),
                    z_floor=top_z - 0.055, flat_top=top_z + 0.030, segs=8, rings=3,
                )

            # Translucent icicle hanging off the terraced glacier cliff overhang
            if i % 2 == 1 and side != board_edge:
                ic_p = Vector(pos) + out_v * (d_c * 0.55) + Vector((0, 0, top_z - z_mid - 0.05))
                _bm_add_icicle(bm_trans, ic_p, radius=0.026, length=rng.uniform(0.13, 0.22), sides=5, seed=rng.randint(1, 9999))

    for side in ('N', 'S', 'E', 'W'):
        if side == board_edge:
            bx_edge = cx - 0.968 if side == 'W' else cx + 0.968
            # Smooth elongated snow-draped outer back crest strictly along outer frame rim (inner edge >= 0.435m from tile center!)
            for k in range(3):
                uk = -0.62 + k * 0.62
                _bm_add_snow_drift(
                    bm_snow,
                    (bx_edge, cy + uk, top_z - 0.015),
                    (0.068, 0.44, 0.070),
                    seed=rng.randint(1, 9999),
                    z_floor=top_z - 0.02,
                    flat_top=top_z + 0.062,
                    segs=10,
                    rings=3,
                )
        else:
            add_cliff_wall(side, n_cols=8, skip_mid=(side == stair_face))

    # Connect sheer glacier cliff wall seamlessly down into the adjacent Glacial Crevasse chasm drop!
    crev_side_y = cy - 1.00 if cy > 0 else cy + 1.00
    crev_dir_y = -1.0 if cy > 0 else 1.0
    for k in range(5):
        ux = cx - 0.80 + k * 0.40
        _bm_add_box(
            bm_ice,
            (ux, crev_side_y + crev_dir_y * 0.06, 0.08),
            (0.38, 0.16, 0.68),
            rot_deg(rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-5, 5)),
            top_scale=0.82,
        )

    # 4B. Sculpted Outer Back-Corner Glacier Crag Buttresses (strictly outside r > 0.45 from tile centers!)
    bx_s = -1.0 if cx < 0 else 1.0
    for sy in (-1.0, 1.0):
        px_c = cx + bx_s * 0.915
        py_c = cy + sy * 0.915
        _bm_add_rock(
            bm_ice,
            (px_c, py_c, top_z + 0.088),
            (0.115, 0.125, 0.155),
            seed=rng.randint(1, 9999),
            subdivs=1,
            z_floor=top_z - 0.02,
            flat_top=top_z + 0.20,
            jagged=0.40,
        )
        _bm_add_snow_drift(
            bm_snow,
            (px_c, py_c, top_z + 0.145),
            (0.105, 0.115, 0.068),
            seed=rng.randint(1, 9999),
            z_floor=top_z + 0.09,
            flat_top=top_z + 0.22,
            segs=8,
            rings=3,
        )

    # Frosted dark Arctic talus rocks & snow cushions nestled at cliff shoulders flanking the staircase
    st_dir = 1.0 if stair_face == 'E' else -1.0
    for sy in (-1.0, 1.0):
        rx_b = cx + st_dir * 1.04
        ry_b = cy + sy * 0.88
        _bm_add_rock(bm_rock, (rx_b, ry_b, 0.048), (0.11, 0.11, 0.085), seed=rng.randint(1, 9999), subdivs=1, z_floor=-0.02, flat_top=0.125)
        _bm_add_snow_drift(bm_snow, (rx_b, ry_b, 0.072), (0.10, 0.10, 0.048), seed=rng.randint(1, 9999), z_floor=0.04, flat_top=0.135, segs=8, rings=3)

    o_ice = _new_obj_from_bm(f"Cliff_{name}_IceWalls", bm_ice, mats["ice_pbr"])
    apply_box_uv(o_ice, scale=1.5)
    objs.append(o_ice)
    objs.append(_new_obj_from_bm(f"Cliff_{name}_SnowDrapes", bm_snow, mats["snow"], smooth=True))
    objs.append(_new_obj_from_bm(f"Cliff_{name}_Icicles", bm_trans, mats["ice_bridge_trans"]))
    objs.append(_new_obj_from_bm(f"Cliff_{name}_BaseRocks", bm_rock, mats["slate_dark"]))

    # 4C. Chiseled Icy Sculpted Staircase + Crisp Snow-Tread Accents!
    climb_dir = '-X' if stair_face == 'E' else '+X'
    sbx = (cx + 1.18) if stair_face == 'E' else (cx - 1.18)
    sby = cy
    stair_run = 0.40
    stair_w = 0.86
    stair_steps = 5

    stair_objs = build_sculpted_staircase(
        f"Cliff_{name}_Stair",
        sbx,
        sby,
        elev_z(0),
        top_z,
        climb_dir,
        width=stair_w,
        mat=mats["ice_pbr"],
        steps=stair_steps,
        run=stair_run,
        side_curbs=True,
        curb_mat=mats["ice_pbr"],
    )
    for so in stair_objs:
        apply_box_uv(so, scale=1.5)
    objs.extend(stair_objs)

    bm_riser = bmesh.new()
    bm_st_snow = bmesh.new()
    step_d = stair_run / stair_steps
    step_h = (top_z - elev_z(0)) / stair_steps
    for si in range(stair_steps):
        u_front = -stair_run * 0.5 + si * step_d
        u_mid = u_front + step_d * 0.5
        z_top_s = elev_z(0) + (si + 1) * step_h
        z_mid = z_top_s - step_h * 0.5
        if climb_dir == '-X':
            xf = sbx - u_front + 0.005
            xm = sbx - u_mid
        else:
            xf = sbx + u_front - 0.005
            xm = sbx + u_mid
        _bm_add_box(bm_riser, (xf, sby, z_mid), (0.012, stair_w - 0.01, step_h * 0.78))
        _bm_add_box(bm_st_snow, (xm, sby, z_top_s + 0.003), (step_d * 0.76, stair_w - 0.06, 0.008))

    objs.append(_new_obj_from_bm(f"Cliff_{name}_StairRisers", bm_riser, mats["slate_mid"]))
    objs.append(_new_obj_from_bm(f"Cliff_{name}_StairSnow", bm_st_snow, mats["snow"]))
    return objs


# ---------------------------------------------------------------------------
# 5. Half-Buried Frozen Viking Longship Prow with 6 Painted Shields [(4,2),(5,2)]
# ---------------------------------------------------------------------------

def build_viking_longship(mats):
    """
    Heroic Centerpiece Landmark spanning blocking tiles (4,2) & (5,2):
      World footprint: bx in [-2.0, 0.0], by in [+2.0, +3.0], center (-1.0, +2.5).
    Pass 2 Upgrades:
      - +18% bolder weathered silver-brown Viking oak clinker hull filling the 2x1 footprint cleanly
      - Smooth sculpted wind-swept Arctic snowbank mound + low recessed interior snow drift
        (revealing crisp curved oak ribs & cross-thwart rowing benches from above & behind!)
      - Monumental sweeping carved-oak spiral Viking dragon-head prow soaring to z = 1.48m
        with carved dorsal crest fins, Nordic volute coil, dragon brow/snout detail & iron bindings!
      - 6 larger, razor-crisp circular iron-rimmed painted Nordic shields (3 South + 3 North)
        with alternating crimson/fjord-blue/ochre wood panels, forged-iron rims & bright steel umbo bosses!
      - Prominent translucent hanging icicles dripping off the bow rail, shields & dragon prow!
    """
    objs = []
    ox, oy = -1.00, 2.50
    z_floor = elev_z(0)

    rm_ship = rot_deg(0.0, -12.5, -7.0)
    ship_orig = Vector((ox - 0.05, oy, z_floor + 0.25))

    def sp(lx, ly, lz):
        return ship_orig + rm_ship @ Vector((lx, ly, lz))

    bm_snow_bank = bmesh.new()
    bm_hull_dark = bmesh.new()
    bm_hull_mid = bmesh.new()
    bm_hull_frost = bmesh.new()
    bm_iron = bmesh.new()
    bm_steel = bmesh.new()
    bm_sh_red = bmesh.new()
    bm_sh_blue = bmesh.new()
    bm_sh_gold = bmesh.new()
    bm_icicles = bmesh.new()

    # 5A. Smooth Cohesive Wind-Swept Snowbank Mound cradling the Half-Buried Wreck!
    # Strictly inside bx in [-1.95, -0.05], by in [+2.05, +2.95]
    _bm_add_snow_drift(bm_snow_bank, (-1.08, 2.50, z_floor - 0.015), (0.86, 0.43, 0.145), seed=11, z_floor=z_floor - 0.02, flat_top=z_floor + 0.15, segs=16, rings=5)
    _bm_add_snow_drift(bm_snow_bank, (-1.52, 2.52, z_floor - 0.015), (0.42, 0.36, 0.215), seed=17, z_floor=z_floor - 0.02, flat_top=z_floor + 0.23, segs=12, rings=4)
    _bm_add_snow_drift(bm_snow_bank, (-0.54, 2.48, z_floor - 0.015), (0.44, 0.34, 0.105), seed=23, z_floor=z_floor - 0.02, flat_top=z_floor + 0.11, segs=12, rings=4)

    # 5B. Bolder True Lofted Curved Clinker-Built Viking Longship Hull (Outer + Hollow Inner Shell!)
    stations = [
        (-0.80, 0.24, -0.15, 0.11),
        (-0.60, 0.33, -0.16, 0.14),
        (-0.36, 0.37, -0.16, 0.17),
        (-0.10, 0.38, -0.15, 0.21),
        ( 0.16, 0.34, -0.11, 0.27),
        ( 0.38, 0.25, -0.04, 0.36),
        ( 0.56, 0.12,  0.06, 0.49),
        ( 0.67, 0.036, 0.20, 0.63),
    ]

    def station_ring(u, hb, kz, sz, wall_inset=0.0):
        ihb = max(0.014, hb - wall_inset)
        ikz = kz + wall_inset * 1.15
        h_span = max(0.07, sz - kz)
        prof = [
            (u, -ihb * 1.00, sz),
            (u, -ihb * 0.94, kz + h_span * 0.64),
            (u, -ihb * 0.70, kz + h_span * 0.26),
            (u,  0.00,       ikz),
            (u,  ihb * 0.70, kz + h_span * 0.26),
            (u,  ihb * 0.94, kz + h_span * 0.64),
            (u,  ihb * 1.00, sz),
        ]
        return [bm_hull_mid.verts.new(sp(*p)) for p in prof]

    outer_rings = [station_ring(*st, wall_inset=0.0) for st in stations]
    inner_rings = [station_ring(*st, wall_inset=0.045) for st in stations]

    n_st = len(stations)
    n_pr = 7
    for i in range(n_st - 1):
        r0, r1 = outer_rings[i], outer_rings[i + 1]
        for j in range(n_pr - 1):
            bm_hull_mid.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    for i in range(n_st - 1):
        r0, r1 = inner_rings[i], inner_rings[i + 1]
        for j in range(n_pr - 1):
            bm_hull_mid.faces.new((r0[j + 1], r1[j + 1], r1[j], r0[j]))
    for i in range(n_st - 1):
        bm_hull_mid.faces.new((outer_rings[i][0], inner_rings[i][0], inner_rings[i + 1][0], outer_rings[i + 1][0]))
        bm_hull_mid.faces.new((inner_rings[i][-1], outer_rings[i][-1], outer_rings[i + 1][-1], inner_rings[i + 1][-1]))
    for j in range(n_pr - 1):
        bm_hull_mid.faces.new((outer_rings[0][j + 1], inner_rings[0][j + 1], inner_rings[0][j], outer_rings[0][j]))
        bm_hull_mid.faces.new((inner_rings[-1][j + 1], outer_rings[-1][j + 1], outer_rings[-1][j], inner_rings[-1][j]))

    # Clinker-built exterior lapstrake timber ribs & frosted silver-oak gunwale sheer rails!
    for s_side in (-1.0, 1.0):
        for frac, rad, tgt_bm in [(1.00, 0.030, bm_hull_frost), (0.76, 0.020, bm_hull_dark), (0.50, 0.018, bm_hull_dark), (0.26, 0.017, bm_hull_dark)]:
            pts_str = []
            for u, hb, kz, sz in stations:
                h_span = sz - kz
                y_mult = 1.00 if frac > 0.9 else (0.95 if frac > 0.7 else (0.86 if frac > 0.45 else 0.70))
                pts_str.append(sp(u, s_side * (hb * y_mult + 0.008), kz + h_span * frac))
            _bm_add_tube(tgt_bm, pts_str, rad, segs=5, cap_ends=True)

    # Interior dark-oak floor decking, 5 curved Viking hull ribs & 4 rowing thwart benches!
    for i in range(1, n_st - 2):
        u, hb, kz, sz = stations[i]
        rib_pts = [
            sp(u, -(hb - 0.040), sz - 0.01),
            sp(u, -(hb - 0.052) * 0.75, kz + (sz - kz) * 0.30),
            sp(u, 0.0, kz + 0.050),
            sp(u, (hb - 0.052) * 0.75, kz + (sz - kz) * 0.30),
            sp(u, (hb - 0.040), sz - 0.01),
        ]
        _bm_add_tube(bm_hull_dark, rib_pts, 0.022, segs=5, cap_ends=True)
        if i in (1, 2, 3, 4):
            bench_z = kz + (sz - kz) * 0.64
            _bm_add_box(bm_hull_frost, sp(u, 0.0, bench_z), (0.105, hb * 1.78, 0.028), rm_ship)

    # Subtle low snow drift tucked cleanly INSIDE only the sunken stern floor (below the rowing thwarts!)
    _bm_add_snow_drift(bm_snow_bank, sp(-0.46, 0.0, -0.05), (0.34, 0.24, 0.12), seed=191, flat_top=z_floor + 0.26, segs=10, rings=3)

    # 5C. Monumental Sweeping Carved-Oak Spiral Viking Dragon-Head Prow (soaring cleanly to z = 1.48m!)
    prow_pts_local = [
        (0.40, 0.0, -0.03),
        (0.55, 0.0,  0.12),
        (0.68, 0.0,  0.32),
        (0.77, 0.0,  0.54),
        (0.82, 0.0,  0.76),
        (0.80, 0.0,  0.94),
        (0.73, 0.0,  1.07),
        (0.62, 0.0,  1.13),
        (0.51, 0.0,  1.09),
        (0.47, 0.0,  0.98),
        (0.53, 0.0,  0.90),
        (0.62, 0.0,  0.92),
        (0.64, 0.0,  0.98),
    ]
    prow_rads = [0.080, 0.078, 0.074, 0.068, 0.064, 0.058, 0.054, 0.050, 0.045, 0.038, 0.032, 0.026, 0.020]
    _bm_add_tube(bm_hull_mid, [sp(*p) for p in prow_pts_local], prow_rads, segs=8, cap_ends=True)

    # Carved silver-frost Norse scroll ribs & spiral medallion boss on both flanks of the dragon neck/curl
    for sy in (-1.0, 1.0):
        cheek_pts = [
            sp(0.58, sy * 0.042, 0.24),
            sp(0.71, sy * 0.038, 0.48),
            sp(0.78, sy * 0.034, 0.74),
            sp(0.75, sy * 0.030, 0.96),
            sp(0.63, sy * 0.026, 1.08),
        ]
        _bm_add_tube(bm_hull_frost, cheek_pts, [0.026, 0.024, 0.022, 0.019, 0.016], segs=5, cap_ends=True)
        # Carved spiral scroll medallion inside the coiled dragon head
        _bm_add_disc(bm_hull_frost, sp(0.58, sy * 0.042, 0.99), 0.064, 0.028, rm_ship @ rot_deg(90, 0, 0), segs=10, dome=0.014)
        _bm_add_disc(bm_hull_dark, sp(0.58, sy * 0.058, 0.99), 0.030, 0.014, rm_ship @ rot_deg(90, 0, 0), segs=8, dome=0.008)

    # Carved serrated dragon dorsal spine crest running along the sweeping outer curve!
    spine_defs = [
        (0.81, 0.50, 0.105, 0.058, -28),
        (0.86, 0.65, 0.115, 0.062, -14),
        (0.87, 0.80, 0.112, 0.060,  -2),
        (0.83, 0.95, 0.102, 0.054,  18),
        (0.74, 1.09, 0.092, 0.048,  44),
        (0.62, 1.16, 0.082, 0.042,  76),
    ]
    for ux, uz, flen, fh, pitch_d in spine_defs:
        _bm_add_box(bm_hull_frost, sp(ux, 0.0, uz), (flen, 0.032, fh), rm_ship @ rot_deg(0, pitch_d, 0), top_scale=0.50)

    # Forged-iron collar bands binding the sweeping bow stempost
    for (ux, uz, rot_y) in [(0.64, 0.26, -46), (0.75, 0.48, -26), (0.81, 0.70, -8)]:
        _bm_add_box(bm_iron, sp(ux, 0.0, uz), (0.048, 0.156, 0.062), rm_ship @ rot_deg(0, rot_y, 0))

    # 5D. 6 Larger, Ultra-Crisp Circular Iron-Rimmed Painted Nordic Shields (3 South + 3 North)!
    shield_u_list = [
        (-0.48, 0.355, 0.115, bm_sh_blue),
        (-0.14, 0.388, 0.165, bm_sh_red),
        ( 0.20, 0.340, 0.235, bm_sh_gold),
    ]
    for s_side in (-1.0, 1.0):
        for idx, (su, shb, sz_c, sh_bm) in enumerate(shield_u_list):
            if s_side > 0:
                sh_bm = [bm_sh_gold, bm_sh_blue, bm_sh_red][idx]
            sh_pos = sp(su, s_side * (shb + 0.042), sz_c)
            out_rot = rm_ship @ rot_deg(-s_side * 80.0, 0.0, s_side * (-8.0 if idx == 2 else 0.0))
            r_sh = 0.158
            # Painted wooden shield body
            _bm_add_disc(sh_bm, sh_pos, r_sh - 0.012, 0.030, out_rot, segs=14, dome=0.008)
            face_n = out_rot @ Vector((0, 0, 1))
            # Bold painted Nordic cross/wheel bars on shield face
            _bm_add_box(bm_hull_frost, sh_pos + face_n * 0.017, (r_sh * 1.72, 0.034, 0.012), out_rot)
            _bm_add_box(bm_hull_frost, sh_pos + face_n * 0.017, (0.034, r_sh * 1.72, 0.012), out_rot)
            # Heavy dark forged-iron outer rim band
            _bm_add_ring_band(bm_iron, sh_pos, r_sh - 0.022, r_sh + 0.006, 0.038, out_rot, segs=14)
            # Raised brushed-steel hemispherical center boss (umbo)
            _bm_add_disc(bm_steel, sh_pos + face_n * 0.016, 0.048, 0.020, out_rot, segs=10, dome=0.028)

    # 5E. Delicate Frost Snow Trim along Upper Bow Rail & Prominent Translucent Hanging Icicles!
    for sx_s in (-1.0, 1.0):
        _bm_add_snow_drift(bm_snow_bank, sp(0.36, sx_s * 0.25, 0.34), (0.16, 0.045, 0.036), seed=213 + int(sx_s * 7), segs=8, rings=3)
    _bm_add_snow_drift(bm_snow_bank, sp(0.65, 0.0, 1.13), (0.10, 0.052, 0.042), seed=225, segs=8, rings=3)

    icicle_anchors = [
        sp( 0.50, -0.18, 0.42), sp( 0.38, -0.28, 0.33), sp( 0.04, -0.39, 0.18),
        sp(-0.30, -0.38, 0.13), sp( 0.50,  0.18, 0.42), sp( 0.38,  0.28, 0.33),
        sp( 0.04,  0.39, 0.18), sp(-0.30,  0.38, 0.13), sp( 0.56,  0.00, 0.90),
        sp( 0.72, -0.05, 0.64), sp( 0.72,  0.05, 0.64), sp( 0.49, -0.05, 0.94),
        sp( 0.49,  0.05, 0.94), sp( 0.66,  0.00, 0.40),
    ]
    rng_ic = random.Random(517)
    for ii, apt in enumerate(icicle_anchors):
        _bm_add_icicle(
            bm_icicles,
            apt,
            radius=rng_ic.uniform(0.018, 0.030),
            length=rng_ic.uniform(0.13, 0.26),
            sides=5,
            seed=520 + ii * 7,
        )

    objs.append(_new_obj_from_bm("Ship_Snowbank", bm_snow_bank, mats["snow"], smooth=True))
    objs.append(_new_obj_from_bm("Ship_HullOakDark", bm_hull_dark, mats["oak_dark"]))
    objs.append(_new_obj_from_bm("Ship_HullOakMid", bm_hull_mid, mats["oak_mid"]))
    objs.append(_new_obj_from_bm("Ship_ProwCarving", bm_hull_frost, mats["oak_frost"]))
    objs.append(_new_obj_from_bm("Ship_IronRims", bm_iron, mats["frosted_iron"]))
    objs.append(_new_obj_from_bm("Ship_SteelBosses", bm_steel, mats["iron_trim"]))
    objs.append(_new_obj_from_bm("Ship_ShieldRed", bm_sh_red, mats["shield_red"]))
    objs.append(_new_obj_from_bm("Ship_ShieldBlue", bm_sh_blue, mats["shield_blue"]))
    objs.append(_new_obj_from_bm("Ship_ShieldGold", bm_sh_gold, mats["shield_gold"]))
    objs.append(_new_obj_from_bm("Ship_Icicles", bm_icicles, mats["ice_bridge_trans"]))
    return objs


# ---------------------------------------------------------------------------
# 6. 4 Towering Translucent Cyan & Violet-Aurora Crystal Frost Spires
# ---------------------------------------------------------------------------

def build_frost_spires(mats):
    """
    4 Towering Cathedral-Like Translucent Glacial Crystal Spires at [(2,1), (9,1), (2,8), (9,8)]:
      - Smooth wind-swept snowdrift ring collars anchoring each cluster (r <= 0.44)
      - Tall, bold faceted translucent glacial-cyan outer hexagonal obelisks (mat_type=4, alpha=0.58, z <= 1.54)
      - Tightly clustered flanking glacier-blue crystal shoulders + delicate aurora-violet inner crystal facets
      - Luminous emerald-teal & violet-aurora glowing inner hearts (mat_type=3) shining right through
        the translucent ice shell — faithfully capturing concept_06's crystalline Northern Lights glow!
    """
    bm_snow = bmesh.new()
    bm_slate = bmesh.new()
    bm_outer_cyan = bmesh.new()
    bm_outer_iceblue = bmesh.new()
    bm_outer_violet = bmesh.new()
    bm_core_cyan = bmesh.new()
    bm_core_violet = bmesh.new()

    z0 = elev_z(0)
    spire_configs = [
        ("NW", 2, 1, 1.48,  18.0, 801),
        ("NE", 9, 1, 1.52, 112.0, 809),
        ("SW", 2, 8, 1.46, 224.0, 817),
        ("SE", 9, 8, 1.50, 310.0, 829),
    ]

    for tag, gx, gy, main_h, base_yaw, seed in spire_configs:
        bx, by = tile_xy(gx, gy, W, H)
        rng = random.Random(seed)

        # Cohesive smooth sculpted snowdrift collar cradling the crystal cluster (r <= 0.44!)
        _bm_add_snow_drift(
            bm_snow, (bx, by, z0 - 0.015), (0.42, 0.41, 0.115),
            seed=seed + 1, z_floor=z0 - 0.02, flat_top=z0 + 0.12, segs=14, rings=4,
        )
        for k in range(3):
            a = math.radians(base_yaw + 35.0 + k * 120.0)
            _bm_add_rock(
                bm_slate,
                (bx + math.cos(a) * 0.27, by + math.sin(a) * 0.27, z0 + 0.028),
                (0.088, 0.078, 0.056),
                seed=seed + 50 + k,
                subdivs=1,
                z_floor=z0 - 0.015,
                flat_top=z0 + 0.095,
            )

        # Central Heroic Translucent Cyan Hexagonal Crystal Spire (wider, sharper gem silhouette, z <= 1.54!)
        rm_main = rot_deg(rng.uniform(-3.5, 3.5), rng.uniform(-3.5, 3.5), base_yaw)
        _bm_add_crystal_prism(
            bm_outer_cyan,
            (bx, by, z0 - 0.01),
            radius=0.225,
            height=main_h,
            rot_mat3=rm_main,
            sides=6,
            tip_frac=0.35,
            taper=0.76,
            skew_xy=(rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02)),
            seed=seed + 100,
        )

        # Glowing Luminous Aurora Inner Cores nested cleanly INSIDE the translucent main obelisk!
        # Lower-mid radiant emerald-cyan aurora heart + offset luminous violet-aurora core!
        _bm_add_crystal_prism(
            bm_core_cyan,
            (bx, by, z0 + 0.06),
            radius=0.092,
            height=main_h * 0.72,
            rot_mat3=rm_main @ rot_deg(0.0, 0.0, 17.0),
            sides=5,
            tip_frac=0.38,
            taper=0.62,
            seed=seed + 111,
        )
        _bm_add_crystal_prism(
            bm_core_violet,
            (bx + math.cos(math.radians(base_yaw + 40.0)) * 0.045, by + math.sin(math.radians(base_yaw + 40.0)) * 0.045, z0 + 0.14),
            radius=0.075,
            height=main_h * 0.56,
            rot_mat3=rm_main @ rot_deg(4.0, -4.0, 28.0),
            sides=5,
            tip_frac=0.40,
            taper=0.66,
            seed=seed + 123,
        )

        # 5 Tall Flanking Translucent Glacial-Cyan & Frost-Blue Crystal Shoulders hugging the main spire!
        for k in range(5):
            ang_d = base_yaw + k * 72.0 + rng.uniform(-12.0, 12.0)
            a = math.radians(ang_d)
            r_b = rng.uniform(0.145, 0.195)
            h_s = rng.uniform(0.68, 1.04)
            pitch_out = rng.uniform(13.0, 20.0)  # Graceful cathedral splay cleanly clear of inner core!
            rm_s = rot_deg(0.0, 0.0, ang_d) @ rot_deg(0.0, pitch_out, 0.0)
            tgt_outer = bm_outer_cyan if (k % 2 == 0) else bm_outer_iceblue
            _bm_add_crystal_prism(
                tgt_outer,
                (bx + math.cos(a) * r_b, by + math.sin(a) * r_b, z0 - 0.01),
                radius=rng.uniform(0.095, 0.128),
                height=h_s,
                rot_mat3=rm_s,
                sides=6,
                tip_frac=0.36,
                taper=0.76,
                seed=seed + 200 + k * 9,
            )
            if k in (0, 2):
                _bm_add_crystal_prism(
                    bm_core_cyan,
                    (bx + math.cos(a) * (r_b + 0.015), by + math.sin(a) * (r_b + 0.015), z0 + 0.06),
                    radius=0.036,
                    height=h_s * 0.60,
                    rot_mat3=rm_s @ rot_deg(0.0, 0.0, 36.0),
                    sides=5,
                    tip_frac=0.40,
                    seed=seed + 240 + k * 9,
                )

        # 3 Delicate Translucent Frost-Violet Accent Shards + 3 Low Pale Ice-Blue Base Shards!
        for k in range(3):
            ang_d = base_yaw + 36.0 + k * 120.0 + rng.uniform(-14.0, 14.0)
            a = math.radians(ang_d)
            r_b = rng.uniform(0.145, 0.215)
            h_v = rng.uniform(0.42, 0.72)
            pitch_out = rng.uniform(14.0, 22.0)
            rm_v = rot_deg(0.0, 0.0, ang_d) @ rot_deg(0.0, pitch_out, 0.0)
            _bm_add_crystal_prism(
                bm_outer_violet,
                (bx + math.cos(a) * r_b, by + math.sin(a) * r_b, z0 - 0.01),
                radius=rng.uniform(0.070, 0.095),
                height=h_v,
                rot_mat3=rm_v,
                sides=5,
                tip_frac=0.38,
                taper=0.74,
                seed=seed + 300 + k * 11,
            )
            if k == 0:
                _bm_add_crystal_prism(
                    bm_core_violet,
                    (bx + math.cos(a) * r_b, by + math.sin(a) * r_b, z0 + 0.02),
                    radius=0.034,
                    height=h_v * 0.58,
                    rot_mat3=rm_v,
                    sides=5,
                    tip_frac=0.42,
                    seed=seed + 340 + k * 11,
                )

        for k in range(3):
            ang_d = base_yaw + 96.0 + k * 120.0 + rng.uniform(-12.0, 12.0)
            a = math.radians(ang_d)
            r_b = rng.uniform(0.18, 0.25)
            h_l = rng.uniform(0.28, 0.48)
            rm_l = rot_deg(0.0, 0.0, ang_d) @ rot_deg(0.0, rng.uniform(20.0, 30.0), 0.0)
            _bm_add_crystal_prism(
                bm_outer_iceblue,
                (bx + math.cos(a) * r_b, by + math.sin(a) * r_b, z0 - 0.01),
                radius=rng.uniform(0.062, 0.084),
                height=h_l,
                rot_mat3=rm_l,
                sides=5,
                tip_frac=0.40,
                taper=0.74,
                seed=seed + 400 + k * 13,
            )

    return [
        _new_obj_from_bm("Spire_SnowBases", bm_snow, mats["snow"], smooth=True),
        _new_obj_from_bm("Spire_SlateRocks", bm_slate, mats["slate_dark"]),
        _new_obj_from_bm("Spire_OuterCyan", bm_outer_cyan, mats["spire_cyan_trans"]),
        _new_obj_from_bm("Spire_OuterIceBlue", bm_outer_iceblue, mats["spire_iceblue_trans"]),
        _new_obj_from_bm("Spire_OuterViolet", bm_outer_violet, mats["spire_violet_trans"]),
        _new_obj_from_bm("Spire_CoreCyan", bm_core_cyan, mats["aurora_core_cyan"]),
        _new_obj_from_bm("Spire_CoreViolet", bm_core_violet, mats["aurora_core_violet"]),
    ]


# ---------------------------------------------------------------------------
# 7. Jagged Frozen Glacier Slate Outcrop at (6,7) (z <= 0.95)
# ---------------------------------------------------------------------------

def build_slate_outcrop(mats):
    """
    Dramatic snow-capped dark Arctic basalt & glacier-ice crag on blocking tile (6,7):
      - Center (+0.5, -2.5), bold layered crag filling r <= 0.44, peak height z = 0.91m (<= 0.95m!)
      - Broad angular dark & mid Arctic slate strata slabs leaning diagonally, sheared glacier-ice veins,
        thick snow caps draped over the slanted rock shoulders, and a smooth base snowdrift!
    """
    bx, by = tile_xy(6, 7, W, H)
    z0 = elev_z(0)

    bm_dark = bmesh.new()
    bm_mid = bmesh.new()
    bm_ice = bmesh.new()
    bm_snow = bmesh.new()

    # Smooth wind-swept snowdrift apron anchoring the rock outcrop cleanly to the board!
    _bm_add_snow_drift(bm_snow, (bx, by, z0 - 0.015), (0.44, 0.42, 0.13), seed=950, z_floor=z0 - 0.02, flat_top=z0 + 0.14, segs=14, rings=4)

    # Broad chunky layered dark Arctic basalt & frosted slate crag ridges (concept_06 style!)
    crag_defs = [
        # (dx, dy, rad, height, pitch, roll, yaw, tgt_bm, seed)
        ( 0.04,  0.03, 0.28, 0.91,  12, -16,  32, bm_dark, 961),
        (-0.16, -0.09, 0.23, 0.68,  18, -20,  38, bm_mid,  967),
        ( 0.19,  0.11, 0.19, 0.58,  -8, -16,  18, bm_mid,  973),
        (-0.14,  0.17, 0.18, 0.48, -14, -12,  52, bm_dark, 979),
        ( 0.16, -0.16, 0.18, 0.44,  18,  10, -25, bm_dark, 985),
        (-0.24,  0.02, 0.16, 0.36,  14, -24,  10, bm_mid,  989),
    ]
    for dx, dy, rad, h, pt, rl, yw, tgt, sd in crag_defs:
        _bm_add_crystal_prism(
            tgt,
            (bx + dx, by + dy, z0 - 0.02),
            radius=rad,
            height=h,
            rot_mat3=rot_deg(pt, rl, yw),
            sides=5,
            tip_frac=0.44,
            taper=0.74,
            seed=sd,
        )

    # Sheared blue glacier-ice strata wedges fused inside the dark slate outcrop!
    _bm_add_crystal_prism(bm_ice, (bx - 0.05, by - 0.15, z0 - 0.02), 0.155, 0.58, rot_deg(16, -18, 22), sides=5, tip_frac=0.40, seed=991)
    _bm_add_crystal_prism(bm_ice, (bx + 0.18, by - 0.02, z0 - 0.02), 0.135, 0.48, rot_deg(-10, -14, -15), sides=5, tip_frac=0.42, seed=997)

    # Sweeping angular matte snow wedges clinging organically to the slanted windward slate ledges!
    snow_caps = [
        (-0.08,  0.02, 0.22, 0.14, 0.062, 0.56, 32, 1003),
        ( 0.11,  0.07, 0.18, 0.12, 0.052, 0.44, 18, 1009),
        (-0.14,  0.14, 0.15, 0.10, 0.044, 0.34, 48, 1015),
    ]
    for dx, dy, rx, ry, rz, zc, yw, sd in snow_caps:
        _bm_add_snow_drift(
            bm_snow,
            (bx + dx, by + dy, z0 + zc - 0.03),
            (rx, ry, rz),
            seed=sd,
            z_floor=z0 + zc - 0.055,
            flat_top=z0 + zc + 0.042,
            rot_mat3=rot_deg(8, -14, yw),
            segs=10,
            rings=3,
        )

    o_ice = _new_obj_from_bm("Outcrop_GlacierVeins", bm_ice, mats["ice_pbr"])
    apply_box_uv(o_ice, scale=1.5)
    return [
        _new_obj_from_bm("Outcrop_SlateDark", bm_dark, mats["slate_dark"]),
        _new_obj_from_bm("Outcrop_SlateMid", bm_mid, mats["slate_mid"]),
        o_ice,
        _new_obj_from_bm("Outcrop_SnowCaps", bm_snow, mats["snow"], smooth=True),
    ]


# ---------------------------------------------------------------------------
# 8. Hindering Cover — 10 Bold Rim/Corner-Clustered Tiles (z <= 0.34, Clear Centers!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    10 Bold, Instantly Legible Low-Profile Hindering Cover Tiles (strictly z <= 0.332,
    clustered cleanly along tile corners & outer rim arcs so tile centers remain open!):
      - Bold Shattered Viking Rune Stone Walls (wide notched granite walls with glowing cyan runes & snow):
          (6,1), (5,8), (8,2)
      - Chunky Frost-Rimed Iron-Banded Viking Timber Supply Crates + Snow-Dusted Rocks:
          (3,3), (8,6), (1,7)
      - Rugged Jagged Snow-Dusted Dark Arctic Slate Rock Crescents:
          (7,3), (4,6), (10,2), (3,7)
    """
    bm_slate_d = bmesh.new()
    bm_slate_m = bmesh.new()
    bm_granite = bmesh.new()
    bm_rune = bmesh.new()
    bm_wood_d = bmesh.new()
    bm_wood_m = bmesh.new()
    bm_iron = bmesh.new()
    bm_snow = bmesh.new()

    z0 = elev_z(0)  # -0.008
    z_cap = z0 + 0.330  # Strictly <= 0.34 above floor!

    def add_rune_wall(bx, by, edge_dir, seed):
        """
        Bold shattered Viking rune stone wall hugging strictly along one outer tile edge
        (edge_dir in 'N','S','E','W'; centered at offset 0.415, thickness 0.10 -> inner face at 0.365m,
        span 0.72m wide, notched height 0.25..0.32m — matches concept_06's iconic low rune stone walls!).
        """
        if edge_dir == 'N':
            cx, cy, yaw_d = bx, by + 0.415, 0.0
            in_v = Vector((0, -1, 0))
            tan_v = Vector((1, 0, 0))
        elif edge_dir == 'S':
            cx, cy, yaw_d = bx, by - 0.415, 180.0
            in_v = Vector((0, 1, 0))
            tan_v = Vector((-1, 0, 0))
        elif edge_dir == 'E':
            cx, cy, yaw_d = bx + 0.415, by, -90.0
            in_v = Vector((-1, 0, 0))
            tan_v = Vector((0, -1, 0))
        else:
            cx, cy, yaw_d = bx - 0.415, by, 90.0
            in_v = Vector((1, 0, 0))
            tan_v = Vector((0, 1, 0))

        rm = rot_deg(0.0, 0.0, yaw_d)
        # Base rubble plinth + 2 tall weathered Viking granite monolith sections separated by a dramatic shattered notch!
        p_l = Vector((cx, cy, z0)) - tan_v * 0.175
        p_r = Vector((cx, cy, z0)) + tan_v * 0.170
        _bm_add_box(bm_granite, p_l + Vector((0, 0, 0.145)), (0.31, 0.102, 0.305), rm @ rot_deg(0, -2.5, 0), top_scale=0.88)
        _bm_add_box(bm_granite, p_r + Vector((0, 0, 0.125)), (0.29, 0.098, 0.265), rm @ rot_deg(0, 3.0, 0), top_scale=0.86)
        # Shattered inner slate notch core recessed cleanly >=18mm inside granite wall faces
        _bm_add_box(bm_slate_m, Vector((cx, cy, z0 + 0.055)), (0.18, 0.060, 0.125), rm, top_scale=0.90)

        # Glowing pale-cyan carved Nordic rune glyphs sitting cleanly proud (+15..22mm) of tapered granite faces!
        for side_s in (1.0, -1.0):
            off_v = in_v * (0.053 * side_s)
            off_c = in_v * (0.055 * side_s)
            _bm_add_box(bm_rune, p_l + off_v + Vector((0, 0, 0.160)), (0.020, 0.024, 0.135), rm)
            _bm_add_box(bm_rune, p_l + off_c + Vector((0, 0, 0.175)), (0.068, 0.026, 0.020), rm @ rot_deg(0, 32, 0))
            _bm_add_box(bm_rune, p_r + off_v + Vector((0, 0, 0.130)), (0.020, 0.024, 0.110), rm)
            _bm_add_box(bm_rune, p_r + off_c + Vector((0, 0, 0.145)), (0.058, 0.026, 0.018), rm @ rot_deg(0, -28, 0))

        # Thick matte snowdrift caps along top of wall & snow banking cleanly along base!
        _bm_add_snow_drift(bm_snow, p_l + Vector((0, 0, 0.275)), (0.165, 0.068, 0.048), seed=seed + 1, z_floor=z0 + 0.22, flat_top=z_cap, segs=8, rings=3)
        _bm_add_snow_drift(bm_snow, p_r + Vector((0, 0, 0.235)), (0.155, 0.065, 0.044), seed=seed + 2, z_floor=z0 + 0.18, flat_top=z_cap, segs=8, rings=3)
        _bm_add_snow_drift(bm_snow, Vector((cx, cy, z0 - 0.01)), (0.36 if edge_dir in ('N', 'S') else 0.085, 0.085 if edge_dir in ('N', 'S') else 0.36, 0.055), seed=seed + 3, z_floor=z0 - 0.015, flat_top=z0 + 0.065, segs=10, rings=3)

    def add_viking_crate(bx, by, corner_sx, corner_sy, seed):
        """
        Chunky frost-rimed iron-banded Viking timber supply crate (0.25 x 0.25 x 0.26m)
        tucked cleanly in tile corner (±0.355, ±0.355) paired with a snow-dusted rock cluster
        in the adjacent corner — echoing concept_06's timber crates beside the staircases!
        """
        cx = bx + corner_sx * 0.355
        cy = by + corner_sy * 0.355
        rm = rot_deg(0.0, 0.0, 10.0 * corner_sx)
        s_cr = 0.245
        h_cr = 0.250
        zc = z0 + h_cr * 0.5

        _bm_add_box(bm_wood_d, (cx, cy, zc), (s_cr - 0.032, s_cr - 0.032, h_cr - 0.014), rm)
        post_o = (s_cr - 0.036) * 0.5
        for px in (-post_o, post_o):
            for py in (-post_o, post_o):
                p_off = rm @ Vector((px, py, 0.0))
                _bm_add_box(bm_wood_m, (cx + p_off.x, cy + p_off.y, zc), (0.038, 0.038, h_cr), rm)
        for rz_d in (0.0, 90.0, 180.0, 270.0):
            rmf = rm @ rot_deg(0.0, 0.0, rz_d)
            foff_w = rmf @ Vector((0.0, s_cr * 0.46, 0.0))
            foff_i = rmf @ Vector((0.0, s_cr * 0.505, 0.0))
            band_len = (s_cr + 0.024) if rz_d in (0.0, 180.0) else (s_cr - 0.024)
            _bm_add_box(bm_wood_m, (cx + foff_w.x, cy + foff_w.y, zc), (s_cr * 0.80, 0.016, 0.030), rmf @ rot_deg(0, 42, 0))
            # Iron bands sit 16mm below crate oak top & +12mm proud of corner posts (zero corner/top overlap!)
            _bm_add_box(bm_iron, (cx + foff_i.x, cy + foff_i.y, z0 + h_cr - 0.036), (band_len, 0.024, 0.026), rmf)
            _bm_add_box(bm_iron, (cx + foff_i.x, cy + foff_i.y, z0 + 0.026), (band_len, 0.024, 0.026), rmf)
        # Soft matte snow dusting atop the crate lid
        _bm_add_snow_drift(bm_snow, (cx, cy, z0 + h_cr - 0.008), (0.118, 0.114, 0.044), seed=seed + 1, z_floor=z0 + h_cr - 0.01, flat_top=z0 + h_cr + 0.048, segs=8, rings=3)

        # Rugged chiseled dark Arctic rock cluster in adjacent outer corner with swept snow drift
        rx = bx - corner_sx * 0.345
        ry = by + corner_sy * 0.355
        _bm_add_crystal_prism(bm_slate_d, (rx, ry, z0 - 0.015), 0.135, 0.255, rot_deg(corner_sy * 12, corner_sx * 14, 24), sides=5, tip_frac=0.45, taper=0.72, seed=seed + 11)
        _bm_add_crystal_prism(bm_slate_m, (rx + corner_sx * 0.10, ry + corner_sy * 0.04, z0 - 0.015), 0.095, 0.175, rot_deg(corner_sy * 14, corner_sx * 8, -18), sides=5, tip_frac=0.46, taper=0.74, seed=seed + 13)
        _bm_add_snow_drift(bm_snow, (rx + corner_sx * 0.03, ry, z0 + 0.145), (0.135, 0.085, 0.044), seed=seed + 12, z_floor=z0 + 0.10, flat_top=z0 + 0.21, segs=8, rings=3)

    def add_arctic_rock_crescent(bx, by, c_sx, c_sy, seed):
        """
        Cohesive jagged angular Arctic slate rock ridge (chiseled tilted basalt wedges fused together
        along one outer corner & rim with sweeping wind-blown snow blanket — no round polka dots!),
        strictly z <= 0.32 while leaving the central miniature circle 100% open!
        """
        p0x = bx + c_sx * 0.340
        p0y = by + c_sy * 0.340
        p1x = bx + c_sx * 0.160
        p1y = by + c_sy * 0.395
        p2x = bx + c_sx * 0.395
        p2y = by + c_sy * 0.160

        # Cohesive swept snowdrift collar banking behind the rocky ridge
        yaw_c = -45.0 if (c_sx * c_sy > 0) else 45.0
        _bm_add_snow_drift(
            bm_snow, (bx + c_sx * 0.32, by + c_sy * 0.32, z0 - 0.015),
            (0.26, 0.14, 0.085), seed=seed, z_floor=z0 - 0.02, flat_top=z0 + 0.085,
            rot_mat3=rot_deg(0, 0, yaw_c), segs=10, rings=3,
        )

        # Interlocking sharp tilted angular slate wedges (chiseled crag silhouette!)
        _bm_add_crystal_prism(bm_slate_d, (p0x, p0y, z0 - 0.015), 0.150, 0.315, rot_deg(c_sy * 12, -c_sx * 14, yaw_c), sides=5, tip_frac=0.45, taper=0.72, seed=seed + 1)
        _bm_add_crystal_prism(bm_slate_m, (p1x, p1y, z0 - 0.015), 0.125, 0.245, rot_deg(c_sy * 14, -c_sx * 10, yaw_c + 24), sides=5, tip_frac=0.46, taper=0.74, seed=seed + 3)
        _bm_add_crystal_prism(bm_slate_d, (p2x, p2y, z0 - 0.015), 0.118, 0.220, rot_deg(c_sy * 10, -c_sx * 16, yaw_c - 22), sides=5, tip_frac=0.46, taper=0.74, seed=seed + 5)

        # Single sculpted elongated snow blanket sweeping naturally across the jagged slate shoulder!
        _bm_add_snow_drift(
            bm_snow, (bx + c_sx * 0.34, by + c_sy * 0.34, z0 + 0.165),
            (0.22, 0.095, 0.056), seed=seed + 7, z_floor=z0 + 0.11, flat_top=z0 + 0.245,
            rot_mat3=rot_deg(c_sy * 8, -c_sx * 8, yaw_c), segs=10, rings=3,
        )

    hindering_plan = [
        ((6, 1),  "rune",  'N',      1101),
        ((5, 8),  "rune",  'S',      1111),
        ((8, 2),  "rune",  'N',      1121),
        ((3, 3),  "crate", (-1, +1), 1131),
        ((8, 6),  "crate", (+1, -1), 1141),
        ((1, 7),  "crate", (-1, -1), 1151),
        ((7, 3),  "rock",  (+1, +1), 1161),
        ((4, 6),  "rock",  (-1, -1), 1171),
        ((10, 2), "rock",  (+1, +1), 1181),
        ((3, 7),  "rock",  (-1, -1), 1191),
    ]
    assert {item[0] for item in hindering_plan} == HINDERING_TILES

    for (gx, gy), kind, arg, sd in hindering_plan:
        bx, by = tile_xy(gx, gy, W, H)
        if kind == "rune":
            add_rune_wall(bx, by, arg, sd)
        elif kind == "crate":
            add_viking_crate(bx, by, arg[0], arg[1], sd)
        else:
            add_arctic_rock_crescent(bx, by, arg[0], arg[1], sd)

    return [
        _new_obj_from_bm("Hindering_SlateDark", bm_slate_d, mats["slate_dark"]),
        _new_obj_from_bm("Hindering_SlateMid", bm_slate_m, mats["slate_mid"]),
        _new_obj_from_bm("Hindering_RuneWalls", bm_granite, mats["rune_stone"]),
        _new_obj_from_bm("Hindering_RuneGlow", bm_rune, mats["rune_glow"]),
        _new_obj_from_bm("Hindering_CrateOakDark", bm_wood_d, mats["oak_dark"]),
        _new_obj_from_bm("Hindering_CrateOakMid", bm_wood_m, mats["oak_mid"]),
        _new_obj_from_bm("Hindering_CrateIron", bm_iron, mats["frosted_iron"]),
        _new_obj_from_bm("Hindering_Snow", bm_snow, mats["snow"], smooth=True),
    ]


# ---------------------------------------------------------------------------
# 9. Heavy Beveled Dark Frosted-Iron Frame + Smooth Aurora Borealis LED Channel
# ---------------------------------------------------------------------------

def build_jotunheim_frame(mats):
    """
    Museum-grade heavy beveled dark frosted-iron diorama frame (z = -0.38 .. +0.04, rim = 0.48m):
      - Solid under-tray sealing underneath the entire 12x10 board & glacial crevasse
      - Deep dark gunmetal frosted-iron mitered frame with bold sloped chamfer & recessed LED groove
      - Heavy brushed-steel armored corner bolsters framing the recessed Aurora light channels
      - Continuous buttery-smooth glowing Aurora Borealis emerald-teal-cyan-violet LED channel
        running cleanly along all 4 sides using packed 512x32 procedural Aurora texture (GLB) +
        matching smooth per-vertex CORNER colors (`Col`, Mobile WebGL2 `mat_type=3`)!
    """
    objs = []
    hw, hh = W * 0.5, H * 0.5  # 6.0, 5.0
    rim = 0.48
    z_bot = SLAB_BOT_Z  # -0.38
    z_top = 0.04

    # 9A. Solid under-tray recessed cleanly down to z = -0.38..-0.350 (80mm below crevasse abyss at -0.27!)
    bm_tray = bmesh.new()
    _bm_add_box(bm_tray, (0.0, 0.0, z_bot + 0.015), (W + rim * 1.94, H + rim * 1.94, 0.030))
    objs.append(_new_obj_from_bm("Frame_UnderTray", bm_tray, mats["frosted_iron"]))

    # 9B. Heavy Dark Frosted-Iron Beveled Perimeter Frame with Deep Recessed Aurora Channel
    profile = [
        (0.00, z_bot),   # 0: Inner bottom
        (0.00, z_top),   # 1: Inner vertical lip hugging board
        (0.13, z_top),   # 2: Broad dark iron flat top bezel
        (0.20, -0.050),  # 3: Upper sloped bevel lip above LED recess
        (0.15, -0.095),  # 4: Deep recessed LED channel inner upper wall (plenty of clearance behind LED!)
        (0.29, -0.235),  # 5: Deep recessed LED channel inner lower wall
        (0.37, -0.220),  # 6: Proud lower dark-iron frame lip below LED recess
        (0.48, -0.315),  # 7: Heavy outer iron plinth chamfer
        (0.48, z_bot),   # 8: Outer bottom edge
    ]
    n_p = len(profile)
    corners = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    bm_frame = bmesh.new()
    c_rings = []
    for sx, sy in corners:
        ring = [bm_frame.verts.new(Vector((sx * (hw + d), sy * (hh + d), pz))) for d, pz in profile]
        c_rings.append(ring)

    for ci in range(4):
        r0 = c_rings[ci]
        r1 = c_rings[(ci + 1) % 4]
        for pi in range(n_p):
            npi = (pi + 1) % n_p
            bm_frame.faces.new((r0[pi], r1[pi], r1[npi], r0[npi]))

    objs.append(_new_obj_from_bm("Frame_FrostedIron", bm_frame, mats["frosted_iron"]))

    # 9C. Heavy Frosted-Steel Corner Armor Bolsters & Recessed Channel Framing Rails
    bm_trim = bmesh.new()
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            # Sleek mitered corner armor cap matching the heavy dark bevel profile
            _bm_add_box(bm_trim, (sx * (hw + 0.25), sy * (hh + 0.25), -0.165), (0.50, 0.50, 0.41), top_scale=0.58)
            _bm_add_box(bm_trim, (sx * (hw + 0.085), sy * (hh + 0.085), z_top + 0.010), (0.25, 0.25, 0.020), top_scale=0.84)

    # Crisp dark brushed-steel channel border lips framing the TOP & BOTTOM of the glowing Aurora channel
    for sy in (-1.0, 1.0):
        _bm_add_box(bm_trim, (0.0, sy * (hh + 0.195), -0.044), (W - 0.16, 0.030, 0.022))
        _bm_add_box(bm_trim, (0.0, sy * (hh + 0.378), -0.224), (W + 0.22, 0.036, 0.026))
    for sx in (-1.0, 1.0):
        _bm_add_box(bm_trim, (sx * (hw + 0.195), 0.0, -0.044), (0.030, H - 0.16, 0.022))
        _bm_add_box(bm_trim, (sx * (hw + 0.378), 0.0, -0.224), (0.036, H + 0.22, 0.026))

    objs.append(_new_obj_from_bm("Frame_SteelBolsters", bm_trim, mats["iron_trim"]))

    # 9D. Continuous Smooth Glowing Aurora Borealis LED Inlay Strip (Real Packed Aurora Texture + Smooth Vertex Colors!)
    # Seated proudly inside the 45-deg dark frosted-iron recessed bezel (d = 0.215..0.345, z = -0.068..-0.198),
    # facing BOTH UP (+Z) and OUTWARD so the emerald-cyan-violet Northern Lights wave glows vividly from all angles!
    bm_led = bmesh.new()
    uv_layer = bm_led.loops.layers.uv.new("UVMap")
    col_layer = bm_led.loops.layers.color.new("Col")

    def add_smooth_aurora_ribbon(side_axis, side_sign, span_len, n_u, u_start, u_span, v_center):
        half_s = span_len * 0.5
        # 3 cross-section stations seated cleanly 0.05m in front of the recessed iron channel floor!
        v_prof = [
            (0.212, -0.068, v_center - 0.14, 0.18),
            (0.278, -0.134, v_center,        0.50),
            (0.344, -0.200, v_center + 0.14, 0.82),
        ]
        v_grid = []
        u_vals = []
        for iu in range(n_u + 1):
            frac = iu / n_u
            pos_u = -half_s + span_len * frac
            uv_u = u_start + u_span * frac
            u_vals.append(uv_u)
            col_vs = []
            for d, pz, _vt, _vm in v_prof:
                if side_axis == 'X':
                    pt = Vector((pos_u, side_sign * (hh + d), pz))
                else:
                    pt = Vector((side_sign * (hw + d), pos_u, pz))
                col_vs.append(bm_led.verts.new(pt))
            v_grid.append(col_vs)

        for iu in range(n_u):
            for iv in range(2):
                v00 = v_grid[iu][iv]
                v10 = v_grid[iu + 1][iv]
                v11 = v_grid[iu + 1][iv + 1]
                v01 = v_grid[iu][iv + 1]
                if (side_axis == 'X' and side_sign < 0) or (side_axis == 'Y' and side_sign > 0):
                    verts_q = (v00, v10, v11, v01)
                    uvs_q = (
                        (u_vals[iu],     v_prof[iv][2],     v_prof[iv][3]),
                        (u_vals[iu + 1], v_prof[iv][2],     v_prof[iv][3]),
                        (u_vals[iu + 1], v_prof[iv + 1][2], v_prof[iv + 1][3]),
                        (u_vals[iu],     v_prof[iv + 1][2], v_prof[iv + 1][3]),
                    )
                else:
                    verts_q = (v01, v11, v10, v00)
                    uvs_q = (
                        (u_vals[iu],     v_prof[iv + 1][2], v_prof[iv + 1][3]),
                        (u_vals[iu + 1], v_prof[iv + 1][2], v_prof[iv + 1][3]),
                        (u_vals[iu + 1], v_prof[iv][2],     v_prof[iv][3]),
                        (u_vals[iu],     v_prof[iv][2],     v_prof[iv][3]),
                    )
                f = bm_led.faces.new(verts_q)
                for loop, (lu, lv_tex, lv_mob) in zip(f.loops, uvs_q):
                    loop[uv_layer].uv = (lu, lv_tex)
                    sr, sg, sb = _aurora_srgb(lu % 1.0, lv_mob)
                    lr, lg, lb = srgb_to_lin_rgb(sr, sg, sb)
                    loop[col_layer] = (lr, lg, lb, 1.0)

    # Seamless glowing Aurora Borealis wave wrapping all 4 recessed dark-iron bezel sides!
    add_smooth_aurora_ribbon('X', -1.0, W - 0.14, 32, u_start=0.00, u_span=0.95, v_center=0.45)  # South
    add_smooth_aurora_ribbon('Y',  1.0, H - 0.14, 26, u_start=0.15, u_span=0.80, v_center=0.55)  # East
    add_smooth_aurora_ribbon('X',  1.0, W - 0.14, 32, u_start=0.05, u_span=0.95, v_center=0.38)  # North
    add_smooth_aurora_ribbon('Y', -1.0, H - 0.14, 26, u_start=0.22, u_span=0.80, v_center=0.62)  # West

    bm_led.normal_update()
    for f in bm_led.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    bm_led.normal_update()
    assert all(f.normal.z > 0.55 for f in bm_led.faces), "Aurora LED faces must point strictly UP & OUT!"

    objs.append(_new_obj_from_bm("Frame_AuroraLED", bm_led, mats["aurora_led"], smooth=True, recalc=False))
    return objs


# ---------------------------------------------------------------------------
# Main Build + Dual Export + Verification + 4-Panel Studio Visual Audit
# ---------------------------------------------------------------------------

def build_jotunheim_diorama():
    clear_scene()
    tex_dir = os.path.join(SCRIPT_DIR, "diorama_tex")

    def tx(fname):
        p = os.path.join(tex_dir, fname)
        assert os.path.exists(p), f"Missing required texture: {p}"
        return p

    mats = {
        # 1. Board Surface PBR (mobile_mat_type = 5)
        "board_pbr": make_textured_pbr_mat(
            "Mat_JotunheimBoardPBR",
            tx("jotunheim_board_albedo.jpg"),
            normal_path=tx("jotunheim_board_normal.png"),
            rough_path=tx("jotunheim_board_rough.jpg"),
            emissive_path=tx("jotunheim_board_emissive.jpg"),
            metallic=0.0,
            roughness=0.72,
            normal_strength=0.95,
            emission_strength=0.75,
            mobile_mat_type=5,
            mobile_hex="#b7d8eb",
        ),
        # 2. Recessed Aurora-Lit Glacial Crevasse Abyss PBR (mobile_mat_type = 6)
        "crevasse_pbr": make_textured_pbr_mat(
            "Mat_JotunheimCrevassePBR",
            tx("jotunheim_crevasse_albedo.jpg"),
            emissive_path=tx("jotunheim_crevasse_emissive.jpg"),
            metallic=0.0,
            roughness=0.20,
            emission_strength=1.55,
            mobile_mat_type=6,
            mobile_hex="#0ea5e9",
        ),
        # 3. Faceted Glacier Ice & Cliff Rock PBR (mobile_mat_type = 7)
        "ice_pbr": make_textured_pbr_mat(
            "Mat_JotunheimIcePBR",
            tx("jotunheim_ice_albedo.jpg"),
            normal_path=tx("jotunheim_ice_normal.png"),
            rough_path=tx("jotunheim_ice_rough.jpg"),
            metallic=0.0,
            roughness=0.38,
            normal_strength=1.10,
            mobile_mat_type=7,
            mobile_hex="#7cb3d4",
        ),
        # Matte Arctic Snow, Slate, Granite, Viking Oak & Painted Shield Accents (mobile_mat_type = 0)
        "mortar":       make_diorama_mat("Mat_IceMortar", "#2b4b63", roughness=0.88),
        "snow":         make_diorama_mat("Mat_ArcticSnow", "#ebf5fc", roughness=0.86),
        "slate_dark":   make_diorama_mat("Mat_ArcticSlateDark", "#364352", roughness=0.86),
        "slate_mid":    make_diorama_mat("Mat_ArcticSlateMid", "#55687c", roughness=0.84),
        "rune_stone":   make_diorama_mat("Mat_VikingGranite", "#5d6c7a", roughness=0.86),
        "oak_dark":     make_diorama_mat("Mat_VikingOakDark", "#4f3d2e", roughness=0.86),
        "oak_mid":      make_diorama_mat("Mat_VikingOakMid", "#755f4c", roughness=0.84),
        "oak_frost":    make_diorama_mat("Mat_VikingOakFrost", "#a19588", roughness=0.84),
        "shield_red":   make_diorama_mat("Mat_ShieldCrimson", "#96332c", roughness=0.78),
        "shield_blue":  make_diorama_mat("Mat_ShieldFjordBlue", "#2a5885", roughness=0.78),
        "shield_gold":  make_diorama_mat("Mat_ShieldNordicOchre", "#ab853c", roughness=0.76),
        # Crisp Metallic Heavy Dark Frosted-Iron Frame & Steel Hardware (mobile_mat_type = 1)
        "frosted_iron": make_diorama_mat("Mat_FrostedIron", "#1a222b", roughness=0.40, metallic=0.72, mobile_mat_type=1),
        "iron_trim":    make_diorama_mat("Mat_FrostedSteel", "#4a5c70", roughness=0.34, metallic=0.78, mobile_mat_type=1),
        # Translucent Crystalline Ice Bridges, Icicles & Frost Spires (mobile_mat_type = 4)
        "ice_bridge_trans":    make_diorama_mat("Mat_IceBridgeTrans", "#6ed4fa", roughness=0.16, emission_hex="#38bdf8", emission_strength=0.40, alpha=0.68, mobile_mat_type=4),
        "spire_cyan_trans":    make_diorama_mat("Mat_SpireCyanTrans", "#56cbf5", roughness=0.16, emission_hex="#22d3ee", emission_strength=0.26, alpha=0.58, mobile_mat_type=4),
        "spire_iceblue_trans": make_diorama_mat("Mat_SpireIceBlueTrans", "#8fd4f8", roughness=0.18, emission_hex="#38bdf8", emission_strength=0.22, alpha=0.64, mobile_mat_type=4),
        "spire_violet_trans":  make_diorama_mat("Mat_SpireVioletTrans", "#8b9cf5", roughness=0.18, emission_hex="#7c3aed", emission_strength=0.24, alpha=0.56, mobile_mat_type=4),
        # Emissive Aurora Cores, Carved Viking Runes & Smooth Packed Aurora Perimeter LED (mobile_mat_type = 3)
        "aurora_core_cyan":   make_diorama_mat("Mat_AuroraCoreCyan", "#14b8a6", roughness=0.22, emission_hex="#2dd4bf", emission_strength=1.9, mobile_mat_type=3),
        "aurora_core_violet": make_diorama_mat("Mat_AuroraCoreViolet", "#8b5cf6", roughness=0.22, emission_hex="#a855f7", emission_strength=1.8, mobile_mat_type=3),
        "rune_glow":          make_diorama_mat("Mat_VikingRuneGlow", "#67e8f9", roughness=0.28, emission_hex="#22d3ee", emission_strength=1.6, mobile_mat_type=3),
        "aurora_led":         make_aurora_led_mat(tx("jotunheim_crevasse_albedo.jpg"), tx("jotunheim_crevasse_emissive.jpg"), "Mat_AuroraLEDStrip"),
    }

    all_objs = []
    # 1. Carved 12x10 Glacier Slate & Snowdrift Board Surface
    all_objs.extend(build_terrain_surface(mats))
    # 2. Recessed Aurora-Lit Glacial Crevasse Abyss + Faceted Chasm Ice Walls & Icicles
    all_objs.extend(build_glacial_crevasse(mats))
    # 3. Twin Translucent Crystalline Ice Bridges (West cx=-3.0, East cx=+3.0)
    all_objs.extend(build_crystal_bridge("West", -3.0, mats))
    all_objs.extend(build_crystal_bridge("East", +3.0, mats))
    # 4. Twin Terraced Glacier Cliffs + Chiseled Icy Staircases
    all_objs.extend(build_glacier_cliff("West", -5.0, +2.0, 'E', mats))
    all_objs.extend(build_glacier_cliff("East", +5.0, -2.0, 'W', mats))
    # 5. Half-Buried Frozen Viking Longship Prow with 6 Painted Shields [(4,2),(5,2)]
    all_objs.extend(build_viking_longship(mats))
    # 6. 4 Towering Translucent Cyan & Violet-Aurora Crystal Frost Spires [(2,1),(9,1),(2,8),(9,8)]
    all_objs.extend(build_frost_spires(mats))
    # 7. Jagged Frozen Glacier Slate Outcrop [(6,7)]
    all_objs.extend(build_slate_outcrop(mats))
    # 8. 10 Bold Rim/Corner-Clustered Hindering Cover Tiles
    all_objs.extend(build_hindering_cover(mats))
    # 9. Heavy Beveled Dark Frosted-Iron Frame + Continuous Smooth Aurora Borealis LED Channel
    all_objs.extend(build_jotunheim_frame(mats))

    models_dir = os.path.join(SCRIPT_DIR, "..", "public", "models")
    mobile_dir = os.path.join(SCRIPT_DIR, "mobile_meshes")

    export_diorama_dual(
        "diorama_jotunheim",
        all_objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=("Board_", "Bridge_", "Cliff_", "Frame_", "Ship_", "Spire_", "Outcrop_", "Hindering_"),
        mobile_max_verts=29500,
    )

    # Verify Mobile JSON Vertex Count, Material Type Distribution & Height Contracts!
    for prefix, max_z_lim in [("Hindering_", elev_z(0) + 0.341), ("Spire_", 1.555), ("Outcrop_", 0.955)]:
        max_z = max(
            (o.matrix_world @ v.co).z
            for o in all_objs if o and o.name.startswith(prefix)
            for v in o.data.vertices
        )
        assert max_z <= max_z_lim, f"{prefix} exceeded max_z {max_z_lim}: got {max_z:.4f}"
        print(f"[BOUNDS CHECK] {prefix}* max_z = {max_z:.4f} (limit {max_z_lim:.4f}) OK")

    mob_json_path = os.path.join(mobile_dir, "diorama_jotunheim.json")
    with open(mob_json_path, "r", encoding="utf-8") as f:
        mdata = json.load(f)
    vc = mdata["vCount"]
    tc = mdata["tCount"]
    mt_counts = {}
    cols = mdata["col"]
    for i in range(3, len(cols), 4):
        mt = cols[i]
        mt_counts[mt] = mt_counts.get(mt, 0) + 1
    print(f"[JOTUNHEIM STATS] Mobile vCount={vc} (<=30,000 OK={vc <= 30000}), tCount={tc}, mat_types={dict(sorted(mt_counts.items()))}")
    assert vc <= 30000, f"Mobile vCount {vc} exceeded 30,000 limit!"

    # Render 4-Panel Studio Audit Sheet with Exact 4 Required Test Miniature Markers!
    glb_path = os.path.join(models_dir, "diorama_jotunheim.glb")
    audit_png = os.path.join(SCRIPT_DIR, "..", "qa-artifacts", "diorama_audit", "jotunheim_audit.png")
    sample_markers = [
        (5, 9, 0, '#3b82f6'),
        (2, 4, 0, '#22c55e'),
        (0, 2, 1, '#f59e0b'),
        (10, 6, 1, '#ef4444'),
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers, models_dir=models_dir)


if __name__ == "__main__":
    build_jotunheim_diorama()
