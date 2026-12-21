"""
HERO-TABLETOP — Full-3D Sculpted Diorama Board:
  `diorama_savage_land` — "The Savage Land — Prehistoric Caldera" (14 x 10)

Exact Tactical Grid Contract (TILE_SIZE = 1.0, ELEV_H = 0.45):
  - W = 14, H = 10
  - Recessed Molten Lava River (19 tiles, cut down to z = -0.26 with basalt cliffs & glowing magma):
      (0,4),(1,4),(2,4),(0,5),(1,5),
      (5,4),(6,4),(7,4),(8,4),(5,5),(6,5),(7,5),(8,5),
      (11,4),(12,4),(13,4),(11,5),(12,5),(13,5)
  - Twin Arched Ancient Stone Bridges (walkable clear z = -0.008, arch ribs underneath,
      low parapet curbs strictly on outer E/W edges ±0.465):
      West Bridge: (3,4),(4,4),(3,5),(4,5)
      East Bridge: (9,4),(10,4),(9,5),(10,5)
  - Elevated Mossy Stepped Mayan Temple Ruins (elev = 1, flat walkable top z = 0.442):
      NE Temple (2x2): (10,1),(11,1),(10,2),(11,2) + South & West staircases
      SW Temple (2x2): (2,7),(3,7),(2,8),(3,8) + North & East staircases
  - Sculpted Blocking Landmarks (7 tiles):
      T-Rex Fossil Skull & Curved Ribcage: (2,1),(3,1),(4,1)
      Steaming Turquoise Thermal Geyser Springs: (1,2),(12,7)
      Ancient Overgrown Prehistoric Temple Megaliths: (6,2),(7,7)
  - Hindering Jungle Cover (12 tiles, low z <= 0.34, rim-clustered):
      (2,3),(5,3),(8,3),(11,3),(2,6),(5,6),(8,6),(11,6),(6,7),(7,2),(0,7),(13,2)
  - Stratified Rocky-Earth Plinth Slab + Warm Glowing Amber LED Inlay Channel + Perimeter Palms.
"""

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
    srgb_to_lin_rgb,
    tile_xy,
)

# ---------------------------------------------------------------------------
# Exact 14x10 Tactical Grid Layout
# ---------------------------------------------------------------------------
W = 14
H = 10

LAVA_TILES = {
    (0, 4), (1, 4), (2, 4), (0, 5), (1, 5),
    (5, 4), (6, 4), (7, 4), (8, 4), (5, 5), (6, 5), (7, 5), (8, 5),
    (11, 4), (12, 4), (13, 4), (11, 5), (12, 5), (13, 5),
}
WEST_BRIDGE = {(3, 4), (4, 4), (3, 5), (4, 5)}
EAST_BRIDGE = {(9, 4), (10, 4), (9, 5), (10, 5)}
BRIDGE_TILES = WEST_BRIDGE | EAST_BRIDGE

NE_TEMPLE = {(10, 1), (11, 1), (10, 2), (11, 2)}
SW_TEMPLE = {(2, 7), (3, 7), (2, 8), (3, 8)}
TEMPLE_TILES = NE_TEMPLE | SW_TEMPLE

TREX_TILES = {(2, 1), (3, 1), (4, 1)}
SPRING_TILES = {(1, 2), (12, 7)}
MEGALITH_TILES = {(6, 2), (7, 7)}
BLOCKING_TILES = TREX_TILES | SPRING_TILES | MEGALITH_TILES

HINDERING_TILES = {
    (2, 3), (5, 3), (8, 3), (11, 3),
    (2, 6), (5, 6), (8, 6), (11, 6),
    (6, 7), (7, 2), (0, 7), (13, 2),
}

# Strict Tactical Contract Verification
assert len(LAVA_TILES) == 19
assert len(BLOCKING_TILES) == 7
assert len(HINDERING_TILES) == 12
assert not (LAVA_TILES & BRIDGE_TILES)
assert not (LAVA_TILES & TEMPLE_TILES)
assert not (LAVA_TILES & BLOCKING_TILES)
assert not (LAVA_TILES & HINDERING_TILES)
assert not (BRIDGE_TILES & HINDERING_TILES)
assert not (TEMPLE_TILES & BLOCKING_TILES)
assert not (TEMPLE_TILES & HINDERING_TILES)
assert not (BLOCKING_TILES & HINDERING_TILES)


# ---------------------------------------------------------------------------
# Lean Reusable BMesh Sculpting Primitives
# ---------------------------------------------------------------------------

def _new_obj_from_bm(name, bm, mat, smooth=False, recalc=True):
    if recalc:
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


def _bm_add_box(bm, center, size, rot_mat3=None, top_scale=1.0):
    """Add a crisp 8-vert box (optional trapezoidal top taper) directly into bm."""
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


def _bm_add_rock(bm, center, radii, seed=1, subdivs=1, z_floor=None, flat_top=None, rot_mat3=None):
    """Add a chiseled faceted rock/boulder directly into bm."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radii
    c = Vector(center)
    vmap = {}
    for v in tmp.verts:
        n = 0.78 + 0.42 * rng.random()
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


def _bm_add_fern_frond(bm, base_pt, yaw_rad, length, width, arch_h, droop_z=0.04, twist=0.0):
    """Gracefully arching double-sided 3D prehistoric fern/palm frond with distinct midrib keel."""
    dir_xy = Vector((math.cos(yaw_rad), math.sin(yaw_rad), 0.0))
    side_xy = Vector((-math.sin(yaw_rad), math.cos(yaw_rad), 0.0))
    bp = Vector(base_pt)
    t_vals = (0.0, 0.24, 0.54, 0.80, 1.0)
    w_mult = (0.18, 0.84, 1.00, 0.64, 0.0)
    rows = []
    for idx, (t, wm) in enumerate(zip(t_vals, w_mult)):
        z_off = arch_h * math.sin(t * math.pi * 0.88) - droop_z * (t * t)
        center = bp + dir_xy * (length * t) + Vector((0.0, 0.0, z_off))
        if idx == len(t_vals) - 1:
            rows.append([bm.verts.new(center)])
        else:
            hw = width * 0.5 * wm
            v_crest = Vector((0.0, 0.0, 0.015 * wm + 0.004))
            v_keel = Vector((0.0, 0.0, -0.007 * wm - 0.003))
            tilt = Vector((0.0, 0.0, twist * hw))
            vl = bm.verts.new(center - side_xy * hw - tilt)
            vm_top = bm.verts.new(center + v_crest)
            vm_bot = bm.verts.new(center + v_keel)
            vr = bm.verts.new(center + side_xy * hw + tilt)
            rows.append([vl, vm_top, vr, vm_bot])
    for i in range(len(rows) - 2):
        r0, r1 = rows[i], rows[i + 1]
        bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        bm.faces.new((r0[1], r0[2], r1[2], r1[1]))
        bm.faces.new((r1[0], r1[3], r0[3], r0[0]))
        bm.faces.new((r1[3], r1[2], r0[2], r0[3]))
    r_last = rows[-2]
    tip = rows[-1][0]
    bm.faces.new((r_last[0], r_last[1], tip))
    bm.faces.new((r_last[1], r_last[2], tip))
    bm.faces.new((tip, r_last[3], r_last[0]))
    bm.faces.new((tip, r_last[2], r_last[3]))


def _bm_add_fern_rosette(bm_dark, bm_bright, center, scale=1.0, n_fronds=7, seed=1, max_h=0.28):
    """Multi-tiered lush emerald & sunlit lime prehistoric fern rosette."""
    rng = random.Random(seed)
    c = Vector(center)
    for i in range(n_fronds):
        ang = (2.0 * math.pi * i / n_fronds) + rng.uniform(-0.20, 0.20)
        outer = (i % 2 == 0)
        ln = (0.37 if outer else 0.27) * scale * rng.uniform(0.90, 1.12)
        wd = (0.13 if outer else 0.105) * scale
        ah = min(max_h, (0.16 if outer else 0.24) * scale * rng.uniform(0.92, 1.12))
        dr = (0.06 if outer else 0.03) * scale
        target_bm = bm_dark if outer else bm_bright
        _bm_add_fern_frond(target_bm, c + Vector((0, 0, 0.01)), ang, ln, wd, ah, droop_z=dr, twist=rng.uniform(-0.14, 0.14))


def _bm_add_ribbon_strip(bm, center_pts, half_widths, z_base, clamp_x=None, clamp_y=None):
    """Build an undulating molten magma flow ribbon mesh strictly clamped inside gorge walls & slab cutouts."""
    pts = [Vector(p) for p in center_pts]
    n = len(pts)
    rows = []
    for i in range(n):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        side = Vector((-tan.y, tan.x, 0.0)).normalized()
        hw = half_widths[i]
        p = pts[i]
        def _mk(sx, sy, sz):
            if clamp_x is not None:
                sx = max(clamp_x[0], min(clamp_x[1], sx))
            if clamp_y is not None:
                sy = max(clamp_y[0], min(clamp_y[1], sy))
            return bm.verts.new(Vector((sx, sy, sz)))
        vl = _mk(p.x - side.x * hw, p.y - side.y * hw, z_base - 0.004)
        vm = _mk(p.x, p.y, z_base + 0.004)
        vr = _mk(p.x + side.x * hw, p.y + side.y * hw, z_base - 0.004)
        rows.append((vl, vm, vr))
    for i in range(n - 1):
        r0, r1 = rows[i], rows[i + 1]
        bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        bm.faces.new((r0[1], r0[2], r1[2], r1[1]))


def _bm_add_magma_pool(bm, cx, cy, rx, ry, z_top, seed=1, segs=12, clamp_x=None, clamp_y=None):
    """Add an organic wavy glowing magma flare/eddy patch strictly clamped inside gorge walls."""
    rng = random.Random(seed)
    vc = bm.verts.new(Vector((cx, cy, z_top + 0.004)))
    ring = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        wob = 0.78 + 0.42 * rng.random()
        px = cx + math.cos(a) * rx * wob
        py = cy + math.sin(a) * ry * wob
        if clamp_x is not None:
            px = max(clamp_x[0], min(clamp_x[1], px))
        if clamp_y is not None:
            py = max(clamp_y[0], min(clamp_y[1], py))
        ring.append(bm.verts.new(Vector((px, py, z_top - 0.003))))
    for i in range(segs):
        bm.faces.new((vc, ring[i], ring[(i + 1) % segs]))


# ---------------------------------------------------------------------------
# 1. Carved Sunlit Mossy Stone & Jungle Earth Tile Surface
# ---------------------------------------------------------------------------

def build_terrain_surface(mats):
    rng = random.Random(4207)
    tile_specs = {}

    # Weathered ancient sun-baked limestone flagstone causeways connecting bridges & Mayan temples
    causeway = set()
    for gx in (3, 4, 9, 10):
        for gy in range(H):
            causeway.add((gx, gy))
    for gx in range(3, 11):
        causeway.add((gx, 3))
        causeway.add((gx, 6))
    for gx in range(4, 10):
        causeway.add((gx, 2))
        causeway.add((gx, 7))

    def near_lava(gx, gy):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (gx + dx, gy + dy) in LAVA_TILES:
                return True
        return False

    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in LAVA_TILES:
                tile_specs[(gx, gy)] = {'z_top': None}
                continue

            # Smooth organic spatial noise (zero artificial checkerboard!)
            patch = math.sin(gx * 0.72 + gy * 0.55) * math.cos(gx * 0.38 - gy * 0.85)
            jitter = rng.uniform(-0.036, 0.036) + patch * 0.028
            warm = rng.uniform(-0.022, 0.026) + patch * 0.022

            if (gx, gy) in TEMPLE_TILES:
                # Warm sun-baked tan Mayan temple limestone deck
                top = hex_vary("#bab08d", jitter * 0.55, warm + 0.015)
                side = hex_vary("#858263", jitter * 0.40)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(1),
                    'z_bot': -0.04,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.036,
                    'bevel_z': 0.024,
                    'shrink': 0.008,
                }
            elif (gx, gy) in BRIDGE_TILES:
                # Warm weathered ancient mossy limestone bridge paving (pops cleanly over magma!)
                top = hex_vary("#b8ae8b", jitter * 0.55, warm + 0.018)
                side = hex_vary("#78725a", jitter * 0.40)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': -0.062,  # High arch opening so fiery lava glows clearly beneath the bridge!
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.036,
                    'bevel_z': 0.022,
                    'shrink': 0.011,
                }
            elif (gx, gy) in TREX_TILES:
                # Warm sunlit ochre-sand excavation bed so bleached ivory T-Rex pops dramatically!
                top = hex_vary("#a6906a", jitter * 0.65, warm + 0.030)
                side = hex_vary("#6b5940", jitter * 0.45)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.030,
                    'bevel_z': 0.018,
                    'shrink': 0.008,
                }
            elif (gx, gy) in SPRING_TILES:
                top = hex_vary("#6d8f56", jitter * 0.55, warm)
                side = hex_vary("#4b5c42", jitter * 0.45)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.028,
                    'bevel_z': 0.018,
                    'shrink': 0.008,
                }
            elif near_lava(gx, gy):
                # Warm sun-baked mossy flagstone & volcanic basalt ledge bordering the canyon
                is_cw = (gx, gy) in causeway
                base_hex = "#a49a7c" if is_cw else ("#83885c" if patch > 0.0 else "#777e53")
                top = hex_vary(base_hex, jitter * 0.85, warm + 0.012)
                side = hex_vary("#2c231e", jitter * 0.35)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.034,
                    'bevel_z': 0.022,
                    'shrink': 0.008,
                }
            elif (gx, gy) in causeway:
                # Warm sun-baked tan limestone flagstones with gentle mossy stone variation
                base_hex = "#b2a888" if patch > -0.15 else "#9fa074"
                top = hex_vary(base_hex, jitter * 0.85, warm + 0.018)
                side = hex_vary("#706b52", jitter * 0.40)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.036,
                    'bevel_z': 0.024,
                    'shrink': 0.010,
                }
            else:
                # Sunlit Savage Land golden-olive jungle moss with warm earthy patches (no checkerboard!)
                if (gx, gy) in HINDERING_TILES:
                    base_hex = "#698942"
                elif patch > 0.25:
                    base_hex = "#879c52"  # Sunlit warm golden-olive moss clearing
                elif patch < -0.25:
                    base_hex = "#688641"  # Rich shaded jungle moss
                else:
                    base_hex = "#7a944a"  # Warm mid-olive jungle turf
                top = hex_vary(base_hex, jitter * 0.80, warm + 0.014)
                side = hex_vary("#526038", jitter * 0.40)
                tile_specs[(gx, gy)] = {
                    'z_top': elev_z(0),
                    'z_bot': SLAB_BOT_Z,
                    'top_srgb': top,
                    'side_srgb': side,
                    'bevel_xy': 0.032,
                    'bevel_z': 0.020,
                    'shrink': 0.008,
                }

    board_obj = build_carved_board_surface(
        "Board_Surface",
        W,
        H,
        tile_specs,
        mats["board_pbr"],
        slab_bot_z=SLAB_BOT_Z,
        wall_mat=mats["stone_wall_pbr"],
        wall_uv_scale=1.5,
    )

    # Dark soil/moss mortar sub-floor backing under solid banks (retracted cleanly inside canyon & outer walls!)
    bm_m = bmesh.new()
    _bm_add_box(bm_m, (0.0, 3.0, -0.050), (W - 0.08, 3.92, 0.040))
    _bm_add_box(bm_m, (0.0, -3.0, -0.050), (W - 0.08, 3.92, 0.040))
    bx25, by25 = tile_xy(2, 5, W, H)
    _bm_add_box(bm_m, (bx25, by25 - 0.055, -0.050), (0.92, 0.95, 0.040))
    mortar_obj = _new_obj_from_bm("Board_MortarBack", bm_m, mats["mortar"])

    # Subtle ultra-flat (z <= 0.012) scattered corner moss tufts on jungle tiles strictly outside r > 0.45!
    bm_tuft = bmesh.new()
    rng_sc = random.Random(7731)
    for gy in range(H):
        for gx in range(W):
            if (gx, gy) in (LAVA_TILES | BRIDGE_TILES | TEMPLE_TILES | BLOCKING_TILES | HINDERING_TILES | causeway):
                continue
            if rng_sc.random() > 0.36:
                continue
            bx, by = tile_xy(gx, gy, W, H)
            sx = rng_sc.choice((-1.0, 1.0))
            sy = rng_sc.choice((-1.0, 1.0))
            cx = bx + sx * rng_sc.uniform(0.41, 0.46)
            cy = by + sy * rng_sc.uniform(0.41, 0.46)
            _bm_add_rock(
                bm_tuft,
                (cx, cy, -0.004),
                (rng_sc.uniform(0.065, 0.10), rng_sc.uniform(0.055, 0.095), 0.014),
                seed=rng_sc.randint(1, 9999),
                subdivs=1,
                z_floor=-0.012,
                flat_top=0.012,
            )

    tuft_obj = _new_obj_from_bm("Board_CornerMoss", bm_tuft, mats["moss"])
    return [board_obj, mortar_obj, tuft_obj]


# ---------------------------------------------------------------------------
# 2. PBR Textured Molten Lava Riverbed + Glowing Cutaways & Craggy Basalt Gorge
# ---------------------------------------------------------------------------

def build_lava_gorge(mats):
    """
    Clean undulating recessed molten lava riverbed (z = -0.255..-0.235) mapped with
    high-resolution swirling volcanic magma plasma & cooling obsidian crust PBR textures
    (apply_board_planar_uv on riverbed + apply_box_uv on vertical West/East glowing cutaway faces),
    framed by jagged overhanging craggy canyon basalt ledges textured with mat_cliff!
    """
    objs = []
    hw = W * 0.5
    rim_w = 0.52
    x0, x1 = -(hw + rim_w - 0.01), (hw + rim_w - 0.01)
    y0, y1 = -1.03, 1.03

    # 2A. Clean Undulating Molten Lava Riverbed Mesh (z = -0.255 .. -0.235)
    bm_lava = bmesh.new()
    nx, ny = 48, 8
    grid = []
    for iy in range(ny + 1):
        py = y0 + (y1 - y0) * (iy / ny)
        row = []
        for ix in range(nx + 1):
            px = x0 + (x1 - x0) * (ix / nx)
            # Gentle fluid molten swell strictly inside [-0.252, -0.238] (well clear of UnderTray at -0.360)
            swell = 0.006 * math.sin(px * 1.35 + py * 2.1) * math.cos(px * 0.75 - py * 1.4)
            pz = -0.245 + swell
            # Tuck cleanly beneath solid promontory tile (2,5) (bx in [-5,-4], by in [-1,0]) so zero overlap
            if -5.02 < px < -3.98 and py < 0.02:
                pz = -0.320
            row.append(bm_lava.verts.new(Vector((px, py, pz))))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm_lava.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    bm_lava.normal_update()
    for f in bm_lava.faces:
        if f.normal.z < 0.0:
            f.normal_flip()

    lava_obj = _new_obj_from_bm("Board_LavaSurface", bm_lava, mats["lava_pbr"], smooth=True, recalc=False)
    apply_board_planar_uv(lava_obj, W, H)
    objs.append(lava_obj)

    # 2B. Separate Glowing Molten Lava Cutaway Cliff Faces on West (x0) and East (x1) Slab Edges!
    bm_cut = bmesh.new()
    z_bot_cut = SLAB_BOT_Z + 0.024
    for end_x, flip in ((x0, True), (x1, False)):
        top_vs = []
        bot_vs = []
        for iy in range(ny + 1):
            py = y0 + (y1 - y0) * (iy / ny)
            swell = 0.006 * math.sin(end_x * 1.35 + py * 2.1) * math.cos(end_x * 0.75 - py * 1.4)
            top_vs.append(bm_cut.verts.new(Vector((end_x, py, -0.245 + swell))))
            bot_vs.append(bm_cut.verts.new(Vector((end_x, py, z_bot_cut))))
        for iy in range(ny):
            if flip:
                bm_cut.faces.new((top_vs[iy], top_vs[iy + 1], bot_vs[iy + 1], bot_vs[iy]))
            else:
                bm_cut.faces.new((bot_vs[iy], bot_vs[iy + 1], top_vs[iy + 1], top_vs[iy]))
    bm_cut.normal_update()
    for f in bm_cut.faces:
        if f.normal.x * f.calc_center_median().x < 0.0:
            f.normal_flip()

    cut_obj = _new_obj_from_bm("Board_LavaCutaway", bm_cut, mats["lava_pbr"], smooth=False, recalc=False)
    apply_box_uv(cut_obj, scale=2.2)
    objs.append(cut_obj)

    # 2C. Dramatic Irregular Overhanging Canyon Basalt Crags & Stepped Ledges (textured with mat_cliff!)
    # Strictly inside the lava chasm cavity (by in [-1.0, +1.0], z <= -0.015) so walkable tiles stay 100% flat!
    bm_canyon = bmesh.new()
    rng = random.Random(9011)

    def add_organic_canyon_wall(x_start, x_end, y_edge, dir_in_y, count, phase=0.0):
        for i in range(count):
            t = (i + 0.5) / count
            px = x_start + (x_end - x_start) * t + rng.uniform(-0.07, 0.07)
            spur = max(0.0, math.sin(px * 1.15 + phase)) * 0.22
            protrude = 0.08 + spur + rng.uniform(0.0, 0.10)
            py = y_edge + dir_in_y * protrude * 0.72
            rx = rng.uniform(0.24, 0.42)
            ry = rng.uniform(0.14, 0.24) + spur * 0.42
            rz = rng.uniform(0.20, 0.26)
            sd = rng.randint(1, 99999)
            _bm_add_rock(
                bm_canyon,
                (px, py, -0.175),
                (rx, ry, rz),
                seed=sd,
                subdivs=1,
                z_floor=SLAB_BOT_Z + 0.02,
                flat_top=-0.016,
            )
            # Lower stepped basalt boulder shelf jutting further into the glowing magma at bank base
            if spur > 0.09 or (i % 3 == 0):
                _bm_add_rock(
                    bm_canyon,
                    (px + rng.uniform(-0.08, 0.08), y_edge + dir_in_y * (protrude + 0.13), -0.210),
                    (rx * 0.82, ry * 0.74, 0.110),
                    seed=sd + 7,
                    subdivs=1,
                    z_floor=SLAB_BOT_Z + 0.02,
                    flat_top=-0.105,
                )

    # North banks along all 3 lava pools (kept cleanly inside x0..x1 lava cutaways)
    add_organic_canyon_wall(-7.26, -4.06,  0.995, -1.0, 14, phase=0.3)
    add_organic_canyon_wall(-1.94,  1.94,  0.995, -1.0, 15, phase=1.4)
    add_organic_canyon_wall( 4.06,  7.26,  0.995, -1.0, 14, phase=2.5)
    # South banks along all 3 lava pools
    add_organic_canyon_wall(-7.26, -5.06, -0.995,  1.0, 10, phase=2.1)
    add_organic_canyon_wall(-1.94,  1.94, -0.995,  1.0, 15, phase=4.2)
    add_organic_canyon_wall( 4.06,  7.26, -0.995,  1.0, 14, phase=0.9)
    # Jagged volcanic headland wrapping jutting promontory (2,5)
    add_organic_canyon_wall(-4.96, -4.06,  0.005,  1.0, 6, phase=0.8)
    for k in range(4):
        py_k = -0.86 + k * 0.28
        _bm_add_rock(bm_canyon, (-5.10, py_k, -0.175), (0.20, 0.22, 0.22), seed=310 + k, subdivs=1, z_floor=SLAB_BOT_Z + 0.02, flat_top=-0.016)

    # Handful of dramatic jagged dark volcanic rock spires rising strictly along river shoulders
    # (leaves central magma river wide open so savage_lava_albedo.jpg swirling plasma shines cleanly!)
    for bi, (bx_r, by_r, rx, ry, rz) in enumerate([
        (-6.25,  0.62, 0.24, 0.16, 0.11), (-5.55, -0.58, 0.26, 0.17, 0.12),
        (-1.25,  0.58, 0.26, 0.17, 0.12), ( 0.85, -0.56, 0.28, 0.18, 0.12),
        ( 4.85,  0.60, 0.25, 0.17, 0.11), ( 6.35, -0.58, 0.26, 0.17, 0.12),
    ]):
        _bm_add_rock(bm_canyon, (bx_r, by_r, -0.225), (rx, ry, rz), seed=740 + bi * 11, subdivs=1, z_floor=SLAB_BOT_Z + 0.02, flat_top=-0.125)

    canyon_obj = _new_obj_from_bm("Board_LavaCanyonRock", bm_canyon, mats["cliff_pbr"])
    apply_box_uv(canyon_obj, scale=1.8)
    objs.append(canyon_obj)
    return objs


# ---------------------------------------------------------------------------
# 3. Twin Arched Ancient Stone Bridges (West & East)
# ---------------------------------------------------------------------------

def build_arched_bridge(name, cx, mats):
    """
    Warm weathered mossy ancient stone arched bridges spanning the lava gorge:
      - High-opening parabolic stone arch barrel vault + double carved voussoir arch ribs & proud keystone!
      - 7 individually carved weathered stone masonry parapet blocks arching gracefully to z=+0.26m
        strictly along outer East & West edges (inner face at ±0.924m -> 0.424m from tile center,
        keeping central r < 0.42 100% flat & unobstructed for miniature bases!)
      - 4 stepped carved stone corner bollards + creeping emerald moss cushions!
    """
    objs = []
    bm_stone = bmesh.new()
    bm_trim = bmesh.new()
    bm_light = bmesh.new()
    bm_moss = bmesh.new()

    # 3A. High-opening parabolic stone arch barrel vault + double carved voussoir arch ribs!
    segs = 12
    span_y = 1.94
    half_x = 0.96
    arch_pts_y = []
    arch_pts_z = []
    for i in range(segs + 1):
        u = (i / segs) * 2.0 - 1.0
        arch_pts_y.append(u * (span_y * 0.5))
        arch_pts_z.append(-0.064 - 0.262 * (u * u))

    for i in range(segs):
        y0, y1 = arch_pts_y[i], arch_pts_y[i + 1]
        z0, z1 = arch_pts_z[i], arch_pts_z[i + 1]
        z_top = -0.052
        v_w0 = bm_stone.verts.new(Vector((cx - half_x, y0, z0)))
        v_e0 = bm_stone.verts.new(Vector((cx + half_x, y0, z0)))
        v_e1 = bm_stone.verts.new(Vector((cx + half_x, y1, z1)))
        v_w1 = bm_stone.verts.new(Vector((cx - half_x, y1, z1)))
        bm_stone.faces.new((v_w0, v_w1, v_e1, v_e0))

        for sx in (-1.0, 1.0):
            px = cx + sx * half_x
            b0 = bm_stone.verts.new(Vector((px, y0, z0)))
            b1 = bm_stone.verts.new(Vector((px, y1, z1)))
            t1 = bm_stone.verts.new(Vector((px, y1, z_top)))
            t0 = bm_stone.verts.new(Vector((px, y0, z_top)))
            bm_stone.faces.new((b0, b1, t1, t0) if sx > 0 else (b1, b0, t0, t1))

        # Proud high-contrast carved limestone voussoir arch blocks + grand central keystone!
        ym = 0.5 * (y0 + y1)
        zm = 0.5 * (z0 + z1) + 0.036
        ang = math.atan2(z1 - z0, y1 - y0)
        is_key = (i == segs // 2 - 1 or i == segs // 2)
        seg_len = math.hypot(y1 - y0, z1 - z0) * 0.88
        bh = 0.145 if is_key else 0.098
        bw = 0.132 if is_key else 0.100
        rm = Euler((ang, 0.0, 0.0), 'XYZ').to_matrix()
        target_v = bm_light if (is_key or i % 2 == 0) else bm_trim
        for sx in (-1.0, 1.0):
            _bm_add_box(target_v, (cx + sx * (half_x + 0.042), ym, zm), (bw, seg_len, bh), rm, top_scale=0.92)
        # Inner structural arch rib visible looking under the bridge from low angles!
        _bm_add_box(bm_trim, (cx, ym, zm - 0.025), (1.84, seg_len * 0.65, 0.055), rm)

    # Massive stepped stone abutments anchoring arch ends into North & South volcanic banks
    for sy in (-1.0, 1.0):
        _bm_add_box(bm_stone, (cx, sy * 0.98, -0.22), (2.16, 0.26, 0.30))

    # 3B. Warm Weathered Carved Stone Parapet Blocks strictly on outer East & West rims!
    # Centered at ±0.970m, width 0.090m -> inner face at ±0.925m (0.425m from tile center > 0.41m mini base!)
    rng_b = random.Random(int(abs(cx) * 100) + 77)
    for sx in (-1.0, 1.0):
        curb_x = cx + sx * 0.970
        # Carved projecting stone cornice molding along the bridge flank at deck level
        # Proud of voussoir outer/inner faces ([0.952, 1.052] / [0.936, 1.068]) by >=13mm
        _bm_add_box(bm_light, (cx + sx * 1.024, 0.0, -0.036), (0.120, 2.00, 0.072))
        # 7 individually dressed weathered stone parapet blocks arching highest at mid-span!
        n_par = 7
        for k in range(n_par):
            u = (k - 3.0) / 3.0  # -1 .. +1
            by_blk = u * 0.77
            h_blk = 0.245 - 0.095 * (u * u) + rng_b.uniform(-0.012, 0.012)
            tgt = bm_light if k % 2 == 0 else bm_stone
            # Subtle ancient masonry gap between blocks so individual carved stones read crisply!
            _bm_add_box(tgt, (curb_x, by_blk, h_blk * 0.5 - 0.012), (0.088, 0.225, h_blk + 0.012), top_scale=0.90)
            # Weathered overhanging stone coping cap on each block
            _bm_add_box(bm_trim, (curb_x, by_blk, h_blk + 0.014), (0.104, 0.235, 0.034), top_scale=0.84)

        # 2 Heroic Stepped Corner Stone Bollards / Newel Posts at North & South entrances!
        for sy in (-1.0, 1.0):
            bx_p = cx + sx * 0.970
            by_p = sy * 0.960
            _bm_add_box(bm_stone, (bx_p, by_p, 0.065), (0.155, 0.155, 0.15), top_scale=0.92)
            _bm_add_box(bm_trim, (bx_p, by_p, 0.175), (0.135, 0.135, 0.12), top_scale=0.90)
            _bm_add_box(bm_light, (bx_p, by_p, 0.260), (0.168, 0.168, 0.056), top_scale=0.80)
            _bm_add_rock(bm_moss, (bx_p, by_p, 0.288), (0.082, 0.082, 0.036), seed=int((cx + 10) * 19 + sy * 5 + sx * 3), subdivs=1)

        # Lush overgrown moss cushions spilling over weathered bridge joints & outer cornice
        for ky in (-0.64, -0.22, 0.24, 0.64):
            _bm_add_rock(bm_moss, (cx + sx * 1.012, ky, 0.185 - 0.04 * abs(ky)), (0.056, 0.125, 0.040), seed=int((cx + 10) * 31 + ky * 20 + sx * 7), subdivs=1)

    o_arch = _new_obj_from_bm(f"Bridge_{name}_Arch", bm_stone, mats["stone_wall_pbr"])
    o_curbs = _new_obj_from_bm(f"Bridge_{name}_Curbs", bm_trim, mats["stone_wall_pbr"])
    o_keys = _new_obj_from_bm(f"Bridge_{name}_Keystones", bm_light, mats["stone_wall_pbr"])
    for o in (o_arch, o_curbs, o_keys):
        apply_box_uv(o, scale=1.45)
        objs.append(o)
    objs.append(_new_obj_from_bm(f"Bridge_{name}_Moss", bm_moss, mats["moss"]))
    return objs


# ---------------------------------------------------------------------------
# 4. Elevated Mossy Stepped Mayan Temple Ruins (NE & SW) + Sculpted Staircases
# ---------------------------------------------------------------------------

def build_mayan_temple(name, cx, cy, stair_defs, mats):
    """
    Museum-grade 2x2 stepped Mayan pyramid ruin platform (top walkable deck at z=0.442):
      - 3 bold stepped sandstone terrace tiers with carved Mayan relief fretwork panels
      - Dramatic crumbling stepped Mayan stone ruin battlements strictly along the extreme
        outer closed perimeter edges (±0.968m, rising highest at outer midpoints & corners
        while keeping central r < 0.42 of EVERY tile 100% flat & unobstructed!)
      - 4 carved Mayan stone corner fire-braziers with glowing warm amber ember bowls
      - Trailing dark-emerald jungle moss & vines cascading down the terraces
      - Two wide grand Mayan sculpted staircases with stepped balustrades & tread accents!
    """
    objs = []
    bm_stone = bmesh.new()
    bm_trim = bmesh.new()
    bm_light = bmesh.new()
    bm_moss = bmesh.new()
    bm_ember = bmesh.new()

    top_z = elev_z(1)  # 0.442
    open_faces = {sd[0] for sd in stair_defs}

    # 4A. 3 Stepped Mayan Stone Terrace Bands wrapping cleanly within +0.068m of 2x2 footprint
    # Split cleanly around staircase openings (|u| >= 0.58) so stairs never z-fight terrace walls or cornice lips!
    tiers = [
        (-0.02, 0.148, 0.068),
        (0.148, 0.298, 0.040),
        (0.298, top_z - 0.010, 0.014),
    ]
    for ti, (z0, z1, pad) in enumerate(tiers):
        hz = z1 - z0
        zc = 0.5 * (z0 + z1)
        span = 2.0 + pad * 2.0
        hspan = span * 0.5
        thick = 0.068
        target = bm_stone if ti != 1 else bm_trim
        lip_z = z1 - 0.024  # Top at z1 - 0.012 (12mm stepped shadow reveal below tier top!)
        lip_h = 0.024
        lip_hspan = hspan + 0.008
        stair_gap = 0.585  # Tuck cleanly inside stair curbs (inner=0.56, outer=0.625)

        def _add_side_band(face_id, is_y_wall, sign_d):
            # E/W bands butt cleanly inside N/S bands so zero coplanar overlap at the 4 temple corners!
            eff_hspan = hspan if is_y_wall else (hspan - thick - 0.002)
            eff_lip_hspan = lip_hspan if is_y_wall else (hspan - 0.014)
            if face_id in open_faces:
                # Left & right wing segments flanking the staircase opening
                w_len = eff_hspan - stair_gap
                w_mid = stair_gap + w_len * 0.5
                l_len = eff_lip_hspan - stair_gap
                l_mid = stair_gap + l_len * 0.5
                for ws in (-1.0, 1.0):
                    if is_y_wall:
                        _bm_add_box(target, (cx + ws * w_mid, cy + sign_d * (1.0 + pad - thick * 0.5), zc), (w_len, thick, hz), top_scale=0.95)
                        _bm_add_box(bm_light, (cx + ws * l_mid, cy + sign_d * (1.0 + pad + 0.004), lip_z), (l_len, 0.032, lip_h))
                    else:
                        _bm_add_box(target, (cx + sign_d * (1.0 + pad - thick * 0.5), cy + ws * w_mid, zc), (thick, w_len, hz), top_scale=0.95)
                        _bm_add_box(bm_light, (cx + sign_d * (1.0 + pad + 0.004), cy + ws * l_mid, lip_z), (0.032, l_len, lip_h))
            else:
                if is_y_wall:
                    _bm_add_box(target, (cx, cy + sign_d * (1.0 + pad - thick * 0.5), zc), (eff_hspan * 2.0, thick, hz), top_scale=0.95)
                    _bm_add_box(bm_light, (cx, cy + sign_d * (1.0 + pad + 0.004), lip_z), (eff_lip_hspan * 2.0, 0.032, lip_h))
                else:
                    _bm_add_box(target, (cx + sign_d * (1.0 + pad - thick * 0.5), cy, zc), (thick, eff_hspan * 2.0, hz), top_scale=0.95)
                    _bm_add_box(bm_light, (cx + sign_d * (1.0 + pad + 0.004), cy, lip_z), (0.032, eff_lip_hspan * 2.0, lip_h))

        _add_side_band('N', True,  1.0)
        _add_side_band('S', True, -1.0)
        _add_side_band('E', False,  1.0)
        _add_side_band('W', False, -1.0)

        # Carved protruding Mayan glyph/fretwork blocks along closed sides on tier 0 & tier 1
        if ti in (0, 1):
            for k in (-0.68, -0.23, 0.23, 0.68):
                if 'N' not in open_faces:
                    _bm_add_box(bm_light, (cx + k, cy + 1.0 + pad + 0.010, zc), (0.26, 0.034, hz * 0.64))
                if 'S' not in open_faces:
                    _bm_add_box(bm_light, (cx + k, cy - 1.0 - pad - 0.010, zc), (0.26, 0.034, hz * 0.64))
                if 'E' not in open_faces:
                    _bm_add_box(bm_light, (cx + 1.0 + pad + 0.010, cy + k, zc), (0.034, 0.26, hz * 0.64))
                if 'W' not in open_faces:
                    _bm_add_box(bm_light, (cx - 1.0 - pad - 0.010, cy + k, zc), (0.034, 0.26, hz * 0.64))

    # 4B. Dramatic Crumbling Stepped Mayan Ruin Battlements ONLY on the 2 closed back edges!
    # Centered at ±0.968m, thickness 0.064m -> inner face at ±0.936m (0.436m from tile center > 0.41m!)
    # Tallest stepped merlons sit right at outer midpoint (0.0) where distance to BOTH tile centers is 0.66m!
    ruin_courses = [
        # (offset_along_edge, length, height, mat_choice)
        (-0.58, 0.40, 0.145, "stone"),
        (-0.18, 0.34, 0.245, "light"),
        (0.02,  0.26, 0.340, "stone"),  # Iconic tall stepped ruin crown right at edge midpoint!
        (0.24,  0.30, 0.210, "trim"),
        (0.60,  0.38, 0.125, "light"),
    ]
    for face in ('N', 'S', 'E', 'W'):
        if face in open_faces:
            continue
        for off, ln, bh, mc in ruin_courses:
            tgt = bm_light if mc == "light" else (bm_trim if mc == "trim" else bm_stone)
            zc = top_z + bh * 0.5 - 0.010
            if face == 'N':
                _bm_add_box(tgt, (cx + off, cy + 0.968, zc), (ln, 0.064, bh), top_scale=0.90)
            elif face == 'S':
                _bm_add_box(tgt, (cx + off, cy - 0.968, zc), (ln, 0.064, bh), top_scale=0.90)
            elif face == 'E':
                _bm_add_box(tgt, (cx + 0.968, cy + off, zc), (0.064, ln, bh), top_scale=0.90)
            else:
                _bm_add_box(tgt, (cx - 0.968, cy + off, zc), (0.064, ln, bh), top_scale=0.90)

    # 4C. 4 Carved Mayan Stone Corner Fire-Braziers at extreme outer corners (±0.935, ±0.935)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            bx_b = cx + sx * 0.935
            by_b = cy + sy * 0.935
            _bm_add_box(bm_trim, (bx_b, by_b, top_z + 0.065), (0.145, 0.145, 0.14), top_scale=0.86)
            _bm_add_box(bm_light, (bx_b, by_b, top_z + 0.155), (0.175, 0.175, 0.060), top_scale=1.14)
            _bm_add_rock(bm_ember, (bx_b, by_b, top_z + 0.195), (0.058, 0.058, 0.036), seed=int(abs(cx) * 19 + sx * 7 + sy * 11), subdivs=1)

    # 4D. Overgrown Lush Moss Cushions & Creeping Jungle Vines cascading down the stepped terraces!
    rng = random.Random(int(abs(cx * 37 + cy * 53)) + 321)
    for _ in range(18):
        side = rng.choice(['N', 'S', 'E', 'W'])
        if side in open_faces and rng.random() < 0.72:
            continue
        pos_u = rng.uniform(-0.84, 0.84)
        z_t = rng.choice([0.150, 0.300, top_z - 0.004])
        pad_t = 0.068 if z_t < 0.2 else (0.040 if z_t < 0.35 else 0.015)
        if side == 'N':
            pt = (cx + pos_u, cy + 1.0 + pad_t, z_t)
            rad = (rng.uniform(0.11, 0.22), 0.052, rng.uniform(0.04, 0.075))
        elif side == 'S':
            pt = (cx + pos_u, cy - 1.0 - pad_t, z_t)
            rad = (rng.uniform(0.11, 0.22), 0.052, rng.uniform(0.04, 0.075))
        elif side == 'E':
            pt = (cx + 1.0 + pad_t, cy + pos_u, z_t)
            rad = (0.052, rng.uniform(0.11, 0.22), rng.uniform(0.04, 0.075))
        else:
            pt = (cx - 1.0 - pad_t, cy + pos_u, z_t)
            rad = (0.052, rng.uniform(0.11, 0.22), rng.uniform(0.04, 0.075))
        _bm_add_rock(bm_moss, pt, rad, seed=rng.randint(1, 9999), subdivs=1, flat_top=top_z + 0.018)

    o_tiers = _new_obj_from_bm(f"Temple_{name}_Tiers", bm_stone, mats["stone_wall_pbr"])
    o_trim = _new_obj_from_bm(f"Temple_{name}_Trim", bm_trim, mats["stone_wall_pbr"])
    o_light = _new_obj_from_bm(f"Temple_{name}_Light", bm_light, mats["stone_wall_pbr"])
    for o in (o_tiers, o_trim, o_light):
        apply_box_uv(o, scale=1.45)
        objs.append(o)
    objs.append(_new_obj_from_bm(f"Temple_{name}_Moss", bm_moss, mats["moss"]))
    objs.append(_new_obj_from_bm(f"Temple_{name}_Embers", bm_ember, mats["ember_glow"]))

    # 4E. Two Grand Sculpted Mayan Staircases textured with carved mossy stone PBR!
    for face_tag, sbx, sby, climb_dir in stair_defs:
        stair_objs = build_sculpted_staircase(
            f"Temple_{name}_Stair_{face_tag}",
            sbx,
            sby,
            elev_z(0),
            top_z,
            climb_dir,
            width=1.12,
            mat=mats["stone_wall_pbr"],
            steps=5,
            run=0.44,
            side_curbs=True,
            curb_mat=mats["stone_wall_pbr"],
        )
        for so in stair_objs:
            apply_box_uv(so, scale=1.45)
        objs.extend(stair_objs)
        # Subtle recessed weathered shadow nosing along step risers so every step reads sharply!
        bm_tread = bmesh.new()
        steps = 5
        run = 0.44
        step_d = run / steps
        step_h = (top_z - elev_z(0)) / steps
        for si in range(steps):
            u_front = -run * 0.5 + si * step_d
            z_top_s = elev_z(0) + (si + 1) * step_h
            z_mid = z_top_s - step_h * 0.5
            if climb_dir == '+Y':
                _bm_add_box(bm_tread, (sbx, sby + u_front - 0.005, z_mid), (1.11, 0.014, step_h * 0.78))
            elif climb_dir == '-Y':
                _bm_add_box(bm_tread, (sbx, sby - u_front + 0.005, z_mid), (1.11, 0.014, step_h * 0.78))
            elif climb_dir == '+X':
                _bm_add_box(bm_tread, (sbx + u_front - 0.005, sby, z_mid), (0.014, 1.11, step_h * 0.78))
            else:
                _bm_add_box(bm_tread, (sbx - u_front + 0.005, sby, z_mid), (0.014, 1.11, step_h * 0.78))
        o_riser = _new_obj_from_bm(f"Temple_{name}_StairRisers_{face_tag}", bm_tread, mats["temple_trim"])
        objs.append(o_riser)

    return objs


# ---------------------------------------------------------------------------
# 5. Colossal Bleached T-Rex Fossil Skull & Curved Ribcage [(2,1),(3,1),(4,1)]
# ---------------------------------------------------------------------------

def build_trex_fossil(mats):
    """
    Showstopping monumental T-Rex fossil skeleton spanning 3 blocking tiles:
      (2,1), (3,1), (4,1) -> world bx in [-5.0, -2.0], by in [+3.0, +4.0], center (-3.5, +3.5).
    Pass 2 Upgrade: +30% heroic skull scale rising to z = 0.84m, turned boldly SE (-28°) so
    the gaping toothed jaws, sculpted brow horns, hollow eye socket, & cheek fenestra read
    unmistakably from Front 3/4, Low Angle, Back 3/4, AND Top-Down!
    """
    objs = []
    ox, oy = -3.50, 3.50

    bm_bone = bmesh.new()
    bm_ivory = bmesh.new()
    bm_cavity = bmesh.new()
    bm_dirt = bmesh.new()
    bm_fern_d = bmesh.new()
    bm_fern_b = bmesh.new()

    # 5A. Half-buried dusty prehistoric excavation earth mound
    for k, (lx, ly, rx, ry, rz) in enumerate([
        (-0.88, -0.02, 0.56, 0.42, 0.12),
        (-0.14, 0.04, 0.62, 0.44, 0.14),
        (0.54, 0.00, 0.52, 0.42, 0.11),
        (0.98, -0.04, 0.44, 0.39, 0.09),
    ]):
        _bm_add_rock(bm_dirt, (ox + lx, oy + ly, 0.02), (rx, ry, rz), seed=500 + k * 7, subdivs=1, z_floor=-0.02)

    # 5B. Sweeping Articulated Vertebral Column + Tall Dorsal Neural Spines across (2,1)..(3,1)
    spine_pts = []
    n_verts = 15
    for i in range(n_verts):
        t = i / (n_verts - 1)
        lx = -1.38 + t * 1.84
        ly = -0.14 * math.cos(t * math.pi * 1.12) + 0.10 * math.sin(t * math.pi)
        lz = 0.16 + 0.48 * math.sin(t * math.pi * 0.85) + 0.08 * t
        spine_pts.append(Vector((ox + lx, oy + ly, lz)))

    spine_rads = [0.048 + 0.042 * math.sin((i / (n_verts - 1)) * math.pi) for i in range(n_verts)]
    _bm_add_tube(bm_bone, spine_pts, spine_rads, segs=6, cap_ends=True)

    for i in range(n_verts):
        p = spine_pts[i]
        t = i / (n_verts - 1)
        tan = (spine_pts[min(n_verts - 1, i + 1)] - spine_pts[max(0, i - 1)]).normalized()
        yaw = math.atan2(tan.y, tan.x)
        pitch = -math.asin(max(-0.9, min(0.9, tan.z)))
        rm = Euler((0.0, pitch, yaw), 'XYZ').to_matrix()
        s_w = 0.085 + 0.062 * math.sin(t * math.pi)
        s_h = 0.095 + 0.072 * math.sin(t * math.pi)
        _bm_add_box(bm_bone, p, (0.084, s_w, s_h), rm, top_scale=0.88)
        sp_h = 0.085 + 0.085 * math.sin(t * math.pi * 0.92)
        sp_pos = p + rm @ Vector((-0.015, 0.0, s_h * 0.5 + sp_h * 0.42))
        _bm_add_box(bm_ivory, sp_pos, (0.046, 0.036, sp_h), rm, top_scale=0.65)

    # 5C. 7 Pairs of Thick, Monumental Sweeping Arched Fossil Ribs!
    rib_indices = [2, 3, 5, 6, 8, 9, 11]
    for r_idx, si in enumerate(rib_indices):
        sp = spine_pts[si]
        t_rib = r_idx / (len(rib_indices) - 1)
        envelope = 0.65 + 0.35 * math.sin(t_rib * math.pi)
        rib_spread = 0.42 * envelope
        rib_arch_z = 0.12 * envelope
        for side_s in (-1.0, 1.0):
            max_out = min(rib_spread, 0.44 - side_s * (sp.y - oy))
            r_pts = []
            r_rads = []
            steps = 7
            for k in range(steps):
                u = k / (steps - 1)
                ang = u * math.pi * 0.74
                dx = -0.078 * math.sin(u * math.pi * 0.8) - 0.04 * u
                dy = side_s * max_out * math.sin(ang * 1.12)
                dz = rib_arch_z * math.sin(u * math.pi * 0.85) - (sp.z + 0.02) * (u ** 1.45)
                pt = Vector((sp.x + dx, sp.y + dy, max(-0.02, sp.z + dz)))
                r_pts.append(pt)
                r_rads.append((0.042 - 0.020 * u) * (0.86 + 0.14 * envelope))
            _bm_add_tube(bm_bone, r_pts, r_rads, segs=6, cap_ends=True)

    # 5D. Heroic Oversized Sculpted T-Rex Skull at (4,1), facing boldly SE (-28° yaw)!
    skull_scale = 1.24
    skull_origin = Vector((ox + 0.82, oy + 0.02, 0.36))
    skull_rot = Euler((0.0, 0.0, math.radians(-28.0)), 'XYZ').to_matrix()

    def sk_pt(lx, ly, lz):
        return skull_origin + skull_rot @ (Vector((lx, ly, lz)) * skull_scale)

    upper_rot = rot_deg(pitch=0.0, roll=-9.0, yaw=0.0)

    def up_box(bm, loc, size, extra_rot=None, top_scale=1.0):
        rm = skull_rot @ upper_rot
        if extra_rot is not None:
            rm = rm @ extra_rot
        p = skull_origin + (skull_rot @ upper_rot) @ (Vector(loc) * skull_scale)
        s = (size[0] * skull_scale, size[1] * skull_scale, size[2] * skull_scale)
        _bm_add_box(bm, p, s, rm, top_scale=top_scale)

    # Deep dark hollow skull cavities inside orbits & antorbital fenestra
    up_box(bm_cavity, (0.04, 0.0, 0.115), (0.44, 0.24, 0.22), top_scale=0.88)

    # Massive Rear Braincase & Sun-Bleached Parietal Crest
    up_box(bm_bone, (-0.19, 0.0, 0.145), (0.21, 0.34, 0.29), top_scale=0.84)
    up_box(bm_ivory, (-0.12, 0.0, 0.28), (0.29, 0.28, 0.085), top_scale=0.84)

    # Heavy Sculpted Nasal Bridge & Blunt Tyrannosaurid Snout
    up_box(bm_ivory, (0.14, 0.0, 0.23), (0.35, 0.22, 0.105), rot_deg(0, 10, 0), top_scale=0.82)
    up_box(bm_bone, (0.38, 0.0, 0.155), (0.25, 0.19, 0.135), rot_deg(0, 18, 0), top_scale=0.80)
    up_box(bm_ivory, (0.49, 0.0, 0.078), (0.125, 0.18, 0.135), rot_deg(0, 8, 0), top_scale=0.78)
    for sy in (-1.0, 1.0):
        up_box(bm_cavity, (0.43, sy * 0.092, 0.128), (0.078, 0.034, 0.052))

    # Fierce Sculpted Lacrimal Brow Horns & Open Fenestra Bone Arches!
    for sy in (-1.0, 1.0):
        up_box(bm_bone, (0.20, sy * 0.116, 0.026), (0.57, 0.072, 0.086), rot_deg(0, 3, 0), top_scale=0.92)
        up_box(bm_bone, (-0.11, sy * 0.148, 0.125), (0.082, 0.060, 0.25), rot_deg(0, -8, 0))
        up_box(bm_bone, (0.04, sy * 0.136, 0.145), (0.066, 0.058, 0.21), rot_deg(0, 12, 0))
        up_box(bm_ivory, (0.01, sy * 0.142, 0.275), (0.17, 0.074, 0.072), rot_deg(sy * 14, -6, 0), top_scale=0.70)
        up_box(bm_bone, (0.24, sy * 0.118, 0.125), (0.105, 0.058, 0.145), rot_deg(0, 16, 0))
        up_box(bm_bone, (-0.06, sy * 0.146, 0.020), (0.25, 0.062, 0.068), rot_deg(0, -10, 0))

    # Wide Open Hinged Lower Mandible (angled open 26° roaring down onto earth!)
    jaw_hinge = sk_pt(-0.14, 0.0, 0.01)
    jaw_rot = skull_rot @ rot_deg(0.0, 25.0, 0.0)

    def jaw_box(bm, loc, size, top_scale=0.90):
        p = jaw_hinge + jaw_rot @ (Vector(loc) * skull_scale)
        s = (size[0] * skull_scale, size[1] * skull_scale, size[2] * skull_scale)
        _bm_add_box(bm, p, s, jaw_rot, top_scale=top_scale)

    for sy in (-1.0, 1.0):
        jaw_box(bm_bone, (0.14, sy * 0.128, -0.02), (0.35, 0.066, 0.10), top_scale=0.90)
        jaw_box(bm_bone, (0.42, sy * 0.095, -0.015), (0.29, 0.058, 0.080), top_scale=0.88)
    jaw_box(bm_ivory, (0.55, 0.0, -0.015), (0.115, 0.172, 0.082), top_scale=0.85)
    jaw_box(bm_cavity, (0.16, 0.0, -0.045), (0.32, 0.175, 0.042))

    # 26 Gleaming Conical Prehistoric Fossil Fangs (14 upper + 12 lower)!
    def add_fang(bm, base_world, dir_world, length, radius):
        tip_world = base_world + dir_world.normalized() * length
        mid_world = base_world.lerp(tip_world, 0.55) - (skull_rot @ Vector((0.014, 0.0, 0.0)))
        _bm_add_tube(bm, [base_world, mid_world, tip_world], [radius, radius * 0.62, 0.002], segs=5, cap_ends=True)

    up_dir_down = (skull_rot @ upper_rot) @ Vector((0.0, 0.0, -1.0))
    for sy in (-1.0, 1.0):
        for ti in range(7):
            u = ti / 6.0
            lx = 0.08 + u * 0.40
            ly = sy * (0.110 - 0.030 * u)
            flen = (0.084 + 0.038 * math.sin(u * math.pi)) * skull_scale
            frad = (0.017 if ti in (2, 3, 4) else 0.014) * skull_scale
            bp = skull_origin + (skull_rot @ upper_rot) @ (Vector((lx, ly, -0.010)) * skull_scale)
            add_fang(bm_ivory, bp, up_dir_down, flen, frad)

    jaw_dir_up = jaw_rot @ Vector((0.0, 0.0, 1.0))
    for sy in (-1.0, 1.0):
        for ti in range(6):
            u = ti / 5.0
            lx = 0.22 + u * 0.31
            ly = sy * (0.098 - 0.026 * u)
            flen = (0.064 + 0.028 * math.sin(u * math.pi)) * skull_scale
            bp = jaw_hinge + jaw_rot @ (Vector((lx, ly, 0.020)) * skull_scale)
            add_fang(bm_ivory, bp, jaw_dir_up, flen, 0.014 * skull_scale)

    # 5E. Fallen Giant Fossil Femur + Pelvis Ilium Crest
    femur_pts = [
        Vector((ox - 0.62, oy - 0.35, 0.062)),
        Vector((ox - 0.22, oy - 0.39, 0.070)),
        Vector((ox + 0.16, oy - 0.36, 0.062)),
    ]
    _bm_add_tube(bm_ivory, femur_pts, [0.064, 0.040, 0.062], segs=6, cap_ends=True)
    _bm_add_box(bm_bone, (ox - 1.14, oy + 0.04, 0.19), (0.36, 0.26, 0.15), rot_deg(8, -14, 15), top_scale=0.78)

    # 5F. Lush emerald prehistoric ferns sprouting around the bleached skeleton!
    _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (ox - 1.26, oy + 0.30, 0.0), scale=0.80, n_fronds=6, seed=401, max_h=0.28)
    _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (ox + 0.36, oy + 0.34, 0.0), scale=0.72, n_fronds=5, seed=402, max_h=0.26)
    _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (ox - 0.96, oy - 0.32, 0.0), scale=0.70, n_fronds=5, seed=403, max_h=0.24)

    objs.append(_new_obj_from_bm("TRex_Skeleton", bm_bone, mats["fossil_bone"], smooth=False))
    objs.append(_new_obj_from_bm("TRex_Fangs", bm_ivory, mats["fossil_ivory"], smooth=True))
    objs.append(_new_obj_from_bm("TRex_Cavities", bm_cavity, mats["skull_shadow"], smooth=False))
    objs.append(_new_obj_from_bm("TRex_EarthBed", bm_dirt, mats["earth_mound"], smooth=False))
    objs.append(_new_obj_from_bm("TRex_FernsDark", bm_fern_d, mats["fern_dark"], smooth=False))
    objs.append(_new_obj_from_bm("TRex_FernsBright", bm_fern_b, mats["fern_bright"], smooth=False))
    return objs


# ---------------------------------------------------------------------------
# 6. Steaming Turquoise Thermal Geyser Springs [(1,2),(12,7)]
# ---------------------------------------------------------------------------

def build_thermal_spring(name, gx, gy, spire_dir_xy, mats, seed=1):
    """
    Wide, luminous glowing turquoise geothermal spring pool (matching the concept art's
    vivid cool-aqua contrast to the molten lava river!) framed by pale travertine mineral rims,
    a tall craggy mossy volcanic rock spire on the outer flank (z = 0..0.92), translucent
    shimmering turquoise water, and ethereal translucent rising steam ribbons!
    """
    objs = []
    bx, by = tile_xy(gx, gy, W, H)
    rng = random.Random(seed)

    bm_rock = bmesh.new()
    bm_trav = bmesh.new()
    bm_moss = bmesh.new()
    bm_pool_deep = bmesh.new()
    bm_pool_core = bmesh.new()
    bm_water = bmesh.new()
    bm_steam = bmesh.new()
    bm_fern_d = bmesh.new()
    bm_fern_b = bmesh.new()

    # Pool center pushed slightly toward the arena so the radiant turquoise water opens cleanly to all views!
    pool_cx = bx - spire_dir_xy[0] * 0.07
    pool_cy = by - spire_dir_xy[1] * 0.07

    # 6A. Low Pale Travertine Mineral Rim encircling the wide glowing pool (r ~ 0.39)
    n_rim = 12
    for i in range(n_rim):
        ang = 2.0 * math.pi * i / n_rim
        rad = 0.39 + rng.uniform(-0.02, 0.025)
        rx_p = bx + math.cos(ang) * rad
        ry_p = by + math.sin(ang) * rad
        align = math.cos(ang) * spire_dir_xy[0] + math.sin(ang) * spire_dir_xy[1]
        if align > 0.25:
            # Taller craggy volcanic boulders behind the pool
            h_r = 0.22 + align * 0.20 + rng.uniform(0.0, 0.06)
            _bm_add_rock(bm_rock, (rx_p, ry_p, h_r * 0.44), (0.145, 0.14, h_r * 0.65), seed=seed * 41 + i, subdivs=1, z_floor=-0.02)
            if i % 2 == 0:
                _bm_add_rock(bm_moss, (rx_p, ry_p, h_r * 0.86), (0.095, 0.09, 0.044), seed=seed * 73 + i, subdivs=1)
        else:
            # Low pale sandy-travertine mineral lip so the glowing aqua water shines clearly!
            h_r = 0.105 + rng.uniform(0.0, 0.035)
            _bm_add_rock(bm_trav, (rx_p, ry_p, h_r * 0.42), (0.135, 0.125, h_r * 0.65), seed=seed * 59 + i, subdivs=1, z_floor=-0.02, flat_top=0.145)

    # 6B. Dramatic Mossy Volcanic Rock Spire strictly on the outer back corner (z = 0..0.90)
    sx = bx + spire_dir_xy[0] * 0.28
    sy = by + spire_dir_xy[1] * 0.28
    _bm_add_rock(bm_rock, (sx, sy, 0.40), (0.21, 0.20, 0.50), seed=seed * 101, subdivs=2, z_floor=-0.02)
    _bm_add_rock(bm_rock, (sx - spire_dir_xy[1] * 0.16, sy + spire_dir_xy[0] * 0.16, 0.25), (0.15, 0.14, 0.28), seed=seed * 107, subdivs=1, z_floor=-0.02)
    _bm_add_rock(bm_moss, (sx - spire_dir_xy[0] * 0.05, sy - spire_dir_xy[1] * 0.05, 0.44), (0.14, 0.13, 0.08), seed=seed * 113, subdivs=1)

    # 6C. Two-Tone Radiant Geothermal Turquoise Pool (flat horizontal layers >= 36mm apart -> zero Z-fighting!)
    segs = 16
    c_deep = bm_pool_deep.verts.new(Vector((pool_cx, pool_cy, 0.048)))
    ring_d = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        r = 0.37 + 0.022 * math.sin(a * 3.0 + seed)
        ring_d.append(bm_pool_deep.verts.new(Vector((pool_cx + math.cos(a) * r, pool_cy + math.sin(a) * r, 0.048))))
    for i in range(segs):
        bm_pool_deep.faces.new((c_deep, ring_d[i], ring_d[(i + 1) % segs]))

    # Luminous bubbling bright aqua inner geyser vent core (36mm above deep basin)
    c_core = bm_pool_core.verts.new(Vector((pool_cx, pool_cy, 0.084)))
    ring_c = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        r = 0.21 + 0.024 * math.cos(a * 2.0 + seed)
        ring_c.append(bm_pool_core.verts.new(Vector((pool_cx + math.cos(a) * r, pool_cy + math.sin(a) * r, 0.084))))
    for i in range(segs):
        bm_pool_core.faces.new((c_core, ring_c[i], ring_c[(i + 1) % segs]))

    # Translucent shimmering flat turquoise water surface at z = 0.124 (40mm above core!)
    c_wat = bm_water.verts.new(Vector((pool_cx, pool_cy, 0.124)))
    ring_w = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        r = 0.39 + 0.018 * math.cos(a * 2.0 + seed)
        ring_w.append(bm_water.verts.new(Vector((pool_cx + math.cos(a) * r, pool_cy + math.sin(a) * r, 0.124))))
    for i in range(segs):
        bm_water.faces.new((c_wat, ring_w[i], ring_w[(i + 1) % segs]))

    # 6D. Airy Translucent Rising Geothermal Steam Plume Ribbons curling gently upward!
    for si in range(3):
        ang = seed * 1.1 + si * 2.1
        r_off = 0.06 * si
        pts = [
            Vector((pool_cx + math.cos(ang) * r_off, pool_cy + math.sin(ang) * r_off, 0.16)),
            Vector((pool_cx + math.cos(ang + 0.6) * (r_off + 0.05), pool_cy + math.sin(ang + 0.6) * (r_off + 0.05), 0.40 + si * 0.06)),
            Vector((pool_cx + math.cos(ang + 1.3) * (r_off + 0.09), pool_cy + math.sin(ang + 1.3) * (r_off + 0.09), 0.66 + si * 0.08)),
            Vector((pool_cx + math.cos(ang + 2.0) * (r_off + 0.06), pool_cy + math.sin(ang + 2.0) * (r_off + 0.06), 0.88 + si * 0.04)),
        ]
        _bm_add_tube(bm_steam, pts, [0.025, 0.068, 0.085, 0.022], segs=6, cap_ends=True)

    # 6E. Lush tropical ferns tucked beside the wet mineral rim
    f1_x = bx - spire_dir_xy[1] * 0.34
    f1_y = by + spire_dir_xy[0] * 0.34
    _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (f1_x, f1_y, 0.02), scale=0.76, n_fronds=6, seed=seed * 211, max_h=0.27)

    objs.append(_new_obj_from_bm(f"Spring_{name}_Rocks", bm_rock, mats["volcanic_rock"]))
    objs.append(_new_obj_from_bm(f"Spring_{name}_Travertine", bm_trav, mats["travertine"]))
    objs.append(_new_obj_from_bm(f"Spring_{name}_Moss", bm_moss, mats["moss"]))
    objs.append(_new_obj_from_bm(f"Spring_{name}_DeepGlow", bm_pool_deep, mats["spring_deep"], smooth=True))
    objs.append(_new_obj_from_bm(f"Spring_{name}_CoreGlow", bm_pool_core, mats["spring_core"], smooth=True))
    objs.append(_new_obj_from_bm(f"Spring_{name}_Water", bm_water, mats["spring_water"], smooth=True))
    objs.append(_new_obj_from_bm(f"Spring_{name}_Steam", bm_steam, mats["steam_mist"], smooth=True))
    objs.append(_new_obj_from_bm(f"Spring_{name}_FernD", bm_fern_d, mats["fern_dark"]))
    objs.append(_new_obj_from_bm(f"Spring_{name}_FernB", bm_fern_b, mats["fern_bright"]))
    return objs


# ---------------------------------------------------------------------------
# 7. Ancient Overgrown Prehistoric Temple Megaliths [(6,2),(7,7)]
# ---------------------------------------------------------------------------

def build_temple_megalith(name, gx, gy, variant, mats):
    """
    Tall weathered carved prehistoric Mayan stone archway (6,2) & stele monolith (7,7)
    strictly inside a single blocking tile (z = 0.0..1.18, |dx|,|dy| <= 0.45).
    """
    objs = []
    bx, by = tile_xy(gx, gy, W, H)

    bm_stone = bmesh.new()
    bm_trim = bmesh.new()
    bm_light = bmesh.new()
    bm_moss = bmesh.new()
    bm_rune = bmesh.new()
    bm_fern_d = bmesh.new()
    bm_fern_b = bmesh.new()

    yaw = math.radians(15.0 if variant == 0 else -18.0)
    rm = rot_deg(0, 0, math.degrees(yaw))

    def place_box(bm, loc, size, extra_rot=None, top_scale=1.0):
        r = rm @ extra_rot if extra_rot is not None else rm
        p = Vector((bx, by, 0.0)) + rm @ Vector(loc)
        _bm_add_box(bm, p, size, r, top_scale=top_scale)

    # Stepped carved stone foundation plinth
    place_box(bm_stone, (0.0, 0.0, 0.068), (0.84, 0.66, 0.145), top_scale=0.92)
    place_box(bm_light, (0.0, 0.0, 0.168), (0.72, 0.54, 0.08), top_scale=0.90)

    if variant == 0:
        # Variant 0 (6,2): Ancient Prehistoric Ruined Stone Gateway Arch + Carved Lintel!
        place_box(bm_stone, (-0.23, 0.0, 0.56), (0.25, 0.29, 0.74), top_scale=0.92)
        place_box(bm_stone, (0.23, 0.0, 0.52), (0.25, 0.29, 0.66), top_scale=0.92)
        place_box(bm_light, (-0.23, 0.0, 0.94), (0.31, 0.34, 0.085), top_scale=1.06)
        place_box(bm_light, (0.23, 0.0, 0.87), (0.31, 0.34, 0.085), top_scale=1.06)
        place_box(bm_light, (-0.02, 0.0, 1.04), (0.86, 0.38, 0.175), rot_deg(0, -4.5, 0), top_scale=0.94)
        place_box(bm_trim, (-0.18, 0.0, 1.15), (0.36, 0.28, 0.085), rot_deg(0, -4.5, 0), top_scale=0.82)
        # Subtle warm amber-jade prehistoric carved glyph band proudly proud (>= 22mm) of both piers
        place_box(bm_rune, (-0.23, 0.0, 0.58), (0.296, 0.09, 0.24))
        place_box(bm_rune, (0.23, 0.0, 0.54), (0.296, 0.09, 0.20))
        _bm_add_rock(bm_moss, Vector((bx, by, 0.0)) + rm @ Vector((0.20, 0.04, 1.12)), (0.20, 0.16, 0.068), seed=801, subdivs=1)
        _bm_add_rock(bm_moss, Vector((bx, by, 0.0)) + rm @ Vector((-0.26, -0.06, 0.96)), (0.14, 0.14, 0.06), seed=802, subdivs=1)
    else:
        # Variant 1 (7,7): Tall Carved Mayan Stele Monolith + Leaning Broken Companion Pillar!
        place_box(bm_stone, (-0.06, 0.0, 0.63), (0.36, 0.32, 0.90), rot_deg(0, 3.0, 0), top_scale=0.76)
        place_box(bm_light, (-0.04, 0.0, 1.11), (0.27, 0.25, 0.17), rot_deg(0, 3.0, 0), top_scale=0.52)
        # Decorative carved stone collar band
        place_box(bm_light, (-0.06, 0.0, 0.34), (0.39, 0.35, 0.075), rot_deg(0, 3.0, 0))
        place_box(bm_trim, (0.25, -0.05, 0.38), (0.21, 0.23, 0.44), rot_deg(5, -7, 0), top_scale=0.86)
        place_box(bm_light, (0.18, 0.21, 0.12), (0.23, 0.19, 0.15), rot_deg(12, 16, 25))
        place_box(bm_rune, (-0.06, 0.0, 0.70), (0.12, 0.352, 0.38), rot_deg(0, 3.0, 0))
        _bm_add_rock(bm_moss, Vector((bx, by, 0.0)) + rm @ Vector((-0.08, 0.08, 1.04)), (0.16, 0.13, 0.068), seed=811, subdivs=1)
        _bm_add_rock(bm_moss, Vector((bx, by, 0.0)) + rm @ Vector((0.25, -0.05, 0.61)), (0.13, 0.13, 0.055), seed=812, subdivs=1)

    _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (bx - 0.28, by - 0.26, 0.0), scale=0.72, n_fronds=6, seed=820 + variant, max_h=0.26)
    _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (bx + 0.26, by + 0.25, 0.0), scale=0.66, n_fronds=5, seed=830 + variant, max_h=0.24)

    o_st = _new_obj_from_bm(f"Megalith_{name}_Stone", bm_stone, mats["stone_wall_pbr"])
    o_tr = _new_obj_from_bm(f"Megalith_{name}_Trim", bm_trim, mats["stone_wall_pbr"])
    o_lt = _new_obj_from_bm(f"Megalith_{name}_Light", bm_light, mats["stone_wall_pbr"])
    for o in (o_st, o_tr, o_lt):
        apply_box_uv(o, scale=1.45)
        objs.append(o)
    objs.append(_new_obj_from_bm(f"Megalith_{name}_Moss", bm_moss, mats["moss"]))
    objs.append(_new_obj_from_bm(f"Megalith_{name}_Rune", bm_rune, mats["jade_rune"]))
    objs.append(_new_obj_from_bm(f"Megalith_{name}_FernD", bm_fern_d, mats["fern_dark"]))
    objs.append(_new_obj_from_bm(f"Megalith_{name}_FernB", bm_fern_b, mats["fern_bright"]))
    return objs


# ---------------------------------------------------------------------------
# 8. Lush Hindering Jungle Cover (12 tiles, strictly z <= 0.34, rim-clustered!)
# ---------------------------------------------------------------------------

def build_hindering_cover(mats):
    """
    Vibrant emerald prehistoric ferns, sun-warmed mossy fallen hollow logs with
    broken branch stubs, and weathered volcanic river rocks strictly <= 0.33m tall
    and rim-clustered so miniatures stand cleanly inside every hindering tile!
    """
    bm_fern_d = bmesh.new()
    bm_fern_b = bmesh.new()
    bm_log = bmesh.new()
    bm_rock = bmesh.new()
    bm_moss = bmesh.new()

    tile_configs = {
        (2, 3):  ("rocks_ferns",  (-0.31,  0.28), ( 0.30, -0.28)),
        (5, 3):  ("log_ferns",    (-0.26,  0.32), ( 0.31,  0.26)),
        (8, 3):  ("rocks_ferns",  ( 0.30,  0.30), (-0.30, -0.26)),
        (11, 3): ("rubble_ferns", ( 0.31, -0.30), (-0.31, -0.30)),  # South rim clear of NE Temple South stairs!
        (2, 6):  ("rubble_ferns", (-0.31,  0.30), ( 0.31,  0.30)),  # North rim clear of SW Temple North stairs!
        (5, 6):  ("rocks_ferns",  (-0.30, -0.30), ( 0.30,  0.28)),
        (8, 6):  ("log_ferns",    ( 0.26, -0.32), (-0.31, -0.26)),
        (11, 6): ("rocks_ferns",  ( 0.31, -0.28), (-0.30,  0.28)),
        (6, 7):  ("rubble_ferns", (-0.30, -0.30), ( 0.30,  0.30)),
        (7, 2):  ("rubble_ferns", ( 0.30,  0.30), (-0.30, -0.30)),
        (0, 7):  ("log_ferns",    (-0.26, -0.30), ( 0.28,  0.28)),
        (13, 2): ("log_ferns",    ( 0.26,  0.30), (-0.28, -0.28)),
    }

    for idx, (gx, gy) in enumerate(sorted(HINDERING_TILES)):
        bx, by = tile_xy(gx, gy, W, H)
        style, c1, c2 = tile_configs[(gx, gy)]
        seed = 1200 + idx * 37

        # Lush vivid fern rosettes hugging outer rim corners (strictly z <= 0.32!)
        _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (bx + c1[0], by + c1[1], 0.0), scale=0.96, n_fronds=8, seed=seed, max_h=0.32)
        _bm_add_fern_rosette(bm_fern_d, bm_fern_b, (bx + c2[0], by + c2[1], 0.0), scale=0.76, n_fronds=6, seed=seed + 11, max_h=0.26)

        if style == "log_ferns":
            # Sun-warmed mossy fallen jungle log with gnarled stub along outer rim edge!
            ang = math.atan2(c2[1] - c1[1], c2[0] - c1[0]) * 0.35 + (0.22 if idx % 2 == 0 else -0.22)
            mx = bx + c1[0] * 0.96
            my = by + c1[1] * 0.96
            log_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            p0 = Vector((mx, my, 0.105)) - log_dir * 0.34
            p1 = Vector((mx, my, 0.128))
            p2 = Vector((mx, my, 0.088)) + log_dir * 0.34
            for p in (p0, p1, p2):
                p.x = max(bx - 0.45, min(bx + 0.45, p.x))
                p.y = max(by - 0.45, min(by + 0.45, p.y))
            _bm_add_tube(bm_log, [p0, p1, p2], [0.115, 0.122, 0.088], segs=7, cap_ends=True)
            # Broken branch stub sticking obliquely from the log (strictly z <= 0.26!)
            stub_end = p1 + Vector((-log_dir.y * 0.12, log_dir.x * 0.12, 0.11))
            stub_end.x = max(bx - 0.45, min(bx + 0.45, stub_end.x))
            stub_end.y = max(by - 0.45, min(by + 0.45, stub_end.y))
            _bm_add_tube(bm_log, [p1, stub_end], [0.048, 0.024], segs=5, cap_ends=True)
            _bm_add_rock(bm_moss, (p1.x, p1.y, 0.185), (0.14, 0.095, 0.044), seed=seed + 3, subdivs=1, flat_top=0.25)
        elif style == "rocks_ferns":
            # Low mossy volcanic river boulders along outer rim corners (z <= 0.27)
            _bm_add_rock(bm_rock, (bx + c1[0] * 1.06, by + c1[1] * 1.06, 0.10), (0.17, 0.15, 0.17), seed=seed + 5, subdivs=1, z_floor=-0.02, flat_top=0.27)
            _bm_add_rock(bm_rock, (bx + c2[0] * 1.08, by + c2[1] * 1.08, 0.08), (0.14, 0.12, 0.13), seed=seed + 7, subdivs=1, z_floor=-0.02, flat_top=0.22)
            _bm_add_rock(bm_moss, (bx + c1[0] * 1.06, by + c1[1] * 1.06, 0.22), (0.11, 0.095, 0.042), seed=seed + 9, subdivs=1, flat_top=0.28)
        else:
            # Fallen mossy carved Mayan sandstone ruin blocks along the rim (z <= 0.25)
            rm_r = rot_deg(8, -6, idx * 37)
            _bm_add_box(bm_rock, (bx + c1[0] * 1.05, by + c1[1] * 1.05, 0.095), (0.25, 0.18, 0.18), rm_r, top_scale=0.90)
            _bm_add_rock(bm_moss, (bx + c1[0] * 1.05, by + c1[1] * 1.05, 0.185), (0.12, 0.095, 0.040), seed=seed + 13, subdivs=1, flat_top=0.24)

    return [
        _new_obj_from_bm("Hindering_FernsDark", bm_fern_d, mats["fern_dark"]),
        _new_obj_from_bm("Hindering_FernsBright", bm_fern_b, mats["fern_bright"]),
        _new_obj_from_bm("Hindering_Logs", bm_log, mats["fallen_log"], smooth=True),
        _new_obj_from_bm("Hindering_Rocks", bm_rock, mats["volcanic_rock"]),
        _new_obj_from_bm("Hindering_Moss", bm_moss, mats["moss"]),
    ]


# ---------------------------------------------------------------------------
# 9. Stratified Rocky-Earth Diorama Plinth Slab + Warm Amber LED Inlay Channel
# ---------------------------------------------------------------------------

def build_savage_diorama_plinth(mats):
    """
    Chunky museum-grade stratified prehistoric sedimentary rock diorama slab (z = -0.38..0.00, rim = 0.52m):
      - Solid under-tray sealing underneath the entire board & lava gorge
      - High warm glowing amber perimeter LED inlay channel at z = -0.068 leaving 0.29m of bold
        craggy 3-tier overhanging sedimentary sandstone/ochre/umber cliff strata underneath!
      - Craggy sculpted geological rock buttresses along outer corners & lava canyon cheeks!
    """
    objs = []
    hw, hh = W * 0.5, H * 0.5
    rim = 0.52
    ow = W + rim * 2.0
    oh = H + rim * 2.0

    # 9A. Solid dark basalt bottom under-tray (recessed cleanly at z = -0.380..-0.360, inside cutaways!)
    bm_tray = bmesh.new()
    _bm_add_box(bm_tray, (0.0, 0.0, SLAB_BOT_Z + 0.010), (ow - 0.06, oh - 0.06, 0.020))
    objs.append(_new_obj_from_bm("Plinth_UnderTray", bm_tray, mats["basalt"]))

    # 9B. Upper sunlit mossy-earth rim deck surrounding 14x10 grid (open at West & East lava exits!)
    # Subdivided into non-overlapping turf patches with dappled Col vertex colors (Mobile) + seamless PBR UV (Desktop)!
    bm_top = bmesh.new()
    col_top = bm_top.loops.layers.color.new("Col")
    rng_rim = random.Random(9091)
    rim_palette = ("#3b5724", "#4d6e2c", "#5e7f34", "#476529", "#52462f", "#6a8a3a")

    def _add_rim_strip(x0, x1, y0, y1, nx, ny):
        dx = (x1 - x0) / nx
        dy = (y1 - y0) / ny
        z_lo, z_hi = -0.052, -0.004

        def _turf_lin_at(px, py):
            # Smooth continuous organic jungle-moss/turf variation (matches inner board turf smoothly on Mobile!)
            n1 = 0.5 + 0.5 * math.sin(px * 0.92 + py * 0.74) * math.cos(px * 0.43 - py * 0.88)
            n2 = 0.5 + 0.5 * math.sin(px * 2.35 - py * 1.95 + 0.7) * math.cos(px * 1.65 + py * 2.15)
            t = max(0.0, min(1.0, n1 * 0.65 + n2 * 0.35))
            # Blend deep moss (#3a5823) -> mid moss (#4f722d) -> sunlit moss (#6b8c3a) with subtle loam warmth
            if t < 0.5:
                u = t * 2.0
                r = 0.23 + (0.31 - 0.23) * u
                g = 0.35 + (0.45 - 0.35) * u
                b = 0.14 + (0.18 - 0.14) * u
            else:
                u = (t - 0.5) * 2.0
                r = 0.31 + (0.42 - 0.31) * u
                g = 0.45 + (0.55 - 0.45) * u
                b = 0.18 + (0.23 - 0.18) * u
            loam = max(0.0, (0.28 - n1) * 1.2)
            r = r * (1.0 - loam * 0.35) + 0.32 * (loam * 0.35)
            g = g * (1.0 - loam * 0.35) + 0.28 * (loam * 0.35)
            b = b * (1.0 - loam * 0.35) + 0.17 * (loam * 0.35)
            return (*srgb_to_lin_rgb(r, g, b), 1.0)

        # Top subdivided grid with smooth per-vertex organic moss colors & explicit upward +Z normals!
        grid = [[bm_top.verts.new(Vector((x0 + ix * dx, y0 + iy * dy, z_hi))) for iy in range(ny + 1)] for ix in range(nx + 1)]
        vcol_grid = [[_turf_lin_at(x0 + ix * dx, y0 + iy * dy) for iy in range(ny + 1)] for ix in range(nx + 1)]
        for ix in range(nx):
            for iy in range(ny):
                verts_q = (grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1])
                cols_q = (vcol_grid[ix][iy], vcol_grid[ix + 1][iy], vcol_grid[ix + 1][iy + 1], vcol_grid[ix][iy + 1])
                f = bm_top.faces.new(verts_q)
                for l, c_v in zip(f.loops, cols_q):
                    l[col_top] = c_v
        # Separate hard-edged vertical perimeter skirt (outward normals, zero T-junctions or normal bleeding!)
        c_side = (*srgb_to_lin_rgb(*hex_vary("#3c4d24", 0.0, 0.0)), 1.0)
        skirt_defs = [
            ((x0, y0, z_lo), (x1, y0, z_lo), (x1, y0, z_hi), (x0, y0, z_hi)),  # -Y (South)
            ((x1, y0, z_lo), (x1, y1, z_lo), (x1, y1, z_hi), (x1, y0, z_hi)),  # +X (East)
            ((x1, y1, z_lo), (x0, y1, z_lo), (x0, y1, z_hi), (x1, y1, z_hi)),  # +Y (North)
            ((x0, y1, z_lo), (x0, y0, z_lo), (x0, y0, z_hi), (x0, y1, z_hi)),  # -X (West)
            ((x0, y1, z_lo), (x1, y1, z_lo), (x1, y0, z_lo), (x0, y0, z_lo)),  # -Z (Bottom)
        ]
        for pts_q in skirt_defs:
            vs_q = [bm_top.verts.new(Vector(p)) for p in pts_q]
            fs = bm_top.faces.new(vs_q)
            for l in fs.loops:
                l[col_top] = c_side

    _add_rim_strip(-hw - rim, hw + rim, hh, hh + rim, 28, 2)
    _add_rim_strip(-hw - rim, hw + rim, -hh - rim, -hh, 28, 2)
    for sx in (-1.0, 1.0):
        rx0 = hw if sx > 0 else -hw - rim
        rx1 = hw + rim if sx > 0 else -hw
        _add_rim_strip(rx0, rx1, 1.02, hh, 2, 8)
        _add_rim_strip(rx0, rx1, -hh, -1.02, 2, 8)
    rim_obj = _new_obj_from_bm("Plinth_RimTop", bm_top, mats["rim_turf"], recalc=False)
    apply_box_uv(rim_obj, scale=4.5)
    objs.append(rim_obj)

    # 9C. Bold Chunky 3-Tier Craggy Sedimentary Rock Cliff Cross-Section (z = -0.38 .. -0.092)!
    bm_strata_lo = bmesh.new()
    bm_strata_mid = bmesh.new()
    bm_strata_hi = bmesh.new()
    rng = random.Random(2026)

    ox_e = hw + rim
    oy_e = hh + rim

    def add_rock_ledge_run(p0, p1, out_norm, n_chunks):
        v0, v1 = Vector(p0), Vector(p1)
        on = Vector(out_norm)
        run_dir = (v1 - v0).normalized()
        total_len = (v1 - v0).length
        chunk_len = total_len / n_chunks
        yaw = math.atan2(run_dir.y, run_dir.x)
        rm_w = Euler((0.0, 0.0, yaw), 'XYZ').to_matrix()

        for i in range(n_chunks):
            t = (i + 0.5) / n_chunks
            base = v0.lerp(v1, t)
            # Crisp horizontally bedded sedimentary strata with strictly separated front/back/top planes (zero overlap!)
            alt = 1.0 if (i % 2 == 0) else -1.0
            # Tier 0: Deep Dark Umber Bedrock Base (front in [0.095, 0.145], back in [-0.345, -0.295])
            out0 = 0.070 + alt * (0.014 + rng.uniform(0.0, 0.011))
            _bm_add_box(bm_strata_lo, base + on * (out0 - 0.170) + Vector((0, 0, -0.326 + alt * 0.0025)), (chunk_len * 1.07, 0.44, 0.108 + alt * 0.005), rm_w, top_scale=0.90)
            # Tier 1: Prominent Overhanging Bright Sandstone Ochre Slab (front in [0.160, 0.220], back in [-0.180, -0.120])
            out1 = 0.125 - alt * (0.016 + rng.uniform(0.0, 0.014))
            _bm_add_box(bm_strata_mid, base + on * (out1 - 0.105) + Vector((0, 0, -0.230 + alt * 0.0025)), (chunk_len * 1.06, 0.34, 0.096 + alt * 0.005), rm_w, top_scale=0.92)
            # Tier 2: Upper Warm Sedimentary Sandstone Shelf directly below LED bevel (front in [0.055, 0.105], back in [-0.085, -0.035])
            out2 = 0.035 + alt * (0.014 + rng.uniform(0.0, 0.011))
            _bm_add_box(bm_strata_hi, base + on * (out2 - 0.025) + Vector((0, 0, -0.144 + alt * 0.0025)), (chunk_len * 1.05, 0.14, 0.080 + alt * 0.005), rm_w, top_scale=0.94)
            # Sculpted craggy rock spur jutting organically along the mid cliff seam every 3rd segment!
            if i % 3 == 1:
                _bm_add_rock(
                    bm_strata_mid if i % 2 == 0 else bm_strata_lo,
                    base + on * (out1 + 0.05) + Vector((0, 0, -0.255 + rng.uniform(-0.03, 0.03))),
                    (chunk_len * 0.42, 0.11, 0.095),
                    seed=rng.randint(1, 9999),
                    subdivs=1,
                    z_floor=SLAB_BOT_Z,
                    flat_top=-0.205,
                    rot_mat3=rm_w,
                )

    # South & North full craggy cliff edges
    add_rock_ledge_run((-ox_e, -oy_e, 0), (ox_e, -oy_e, 0), (0, -1, 0), 22)
    add_rock_ledge_run((ox_e, oy_e, 0), (-ox_e, oy_e, 0), (0, 1, 0), 22)
    # East & West cliff edges cleanly flanking the molten lava river canyon (stopped 0.12m before corners -> zero N/S corner overlap!)
    add_rock_ledge_run((ox_e, -(oy_e - 0.12), 0), (ox_e, -1.03, 0), (1, 0, 0), 8)
    add_rock_ledge_run((ox_e, 1.03, 0), (ox_e, oy_e - 0.12, 0), (1, 0, 0), 8)
    add_rock_ledge_run((-ox_e, oy_e - 0.12, 0), (-ox_e, 1.03, 0), (-1, 0, 0), 8)
    add_rock_ledge_run((-ox_e, -1.03, 0), (-ox_e, -(oy_e - 0.12), 0), (-1, 0, 0), 8)

    # Chunky sculpted rock buttresses anchoring all 4 diorama slab corners!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _bm_add_rock(bm_strata_mid, (sx * (ox_e + 0.04), sy * (oy_e + 0.04), -0.22), (0.20, 0.20, 0.12), seed=int((sx + 3) * 19 + (sy + 5) * 31), subdivs=1, z_floor=SLAB_BOT_Z, flat_top=-0.132)
            _bm_add_rock(bm_strata_lo, (sx * (ox_e + 0.02), sy * (oy_e + 0.02), -0.32), (0.22, 0.22, 0.09), seed=int((sx + 7) * 23 + (sy + 9) * 37), subdivs=1, z_floor=SLAB_BOT_Z, flat_top=-0.242)

    # Inner dark basalt canyon cheeks lining the West & East lava slab exits (cleanly recessed from bezel & cutaway!)
    bm_cheek = bmesh.new()
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _bm_add_box(bm_cheek, (sx * (hw + 0.235), sy * 1.028, -0.212), (0.51, 0.086, 0.304))

    o_slo = _new_obj_from_bm("Plinth_StrataLow", bm_strata_lo, mats["cliff_pbr"])
    o_smid = _new_obj_from_bm("Plinth_StrataMid", bm_strata_mid, mats["cliff_pbr"])
    o_shi = _new_obj_from_bm("Plinth_StrataHigh", bm_strata_hi, mats["cliff_pbr"])
    o_chk = _new_obj_from_bm("Plinth_LavaCheeks", bm_cheek, mats["cliff_pbr"])
    for o in (o_slo, o_smid, o_shi, o_chk):
        apply_box_uv(o, scale=1.8)
        objs.append(o)

    # 9D. Dark Bronze Shadow Channel + Continuous Warm Glowing Amber Perimeter LED Inlay!
    # Raised cleanly to z = -0.068 directly beneath the sunlit grass edge so the thick rocky cliff shines below!
    bm_bezel = bmesh.new()
    bm_led = bmesh.new()
    led_z = -0.068
    led_h = 0.030
    bez_h = 0.056

    for sy in (-1.0, 1.0):
        _bm_add_box(bm_bezel, (0.0, sy * (oy_e + 0.014), led_z), (ow + 0.072, 0.044, bez_h))
        _bm_add_box(bm_led, (0.0, sy * (oy_e + 0.038), led_z), (ow + 0.098, 0.022, led_h))

    # E/W bezel & LED bars butt cleanly against N/S bars (zero corner overlap!)
    bez_y0, bez_y1 = 1.04, oy_e - 0.010
    bez_span = bez_y1 - bez_y0
    bez_mid = 0.5 * (bez_y0 + bez_y1)
    led_y0, led_y1 = 1.04, oy_e + 0.025
    led_span = led_y1 - led_y0
    led_mid = 0.5 * (led_y0 + led_y1)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _bm_add_box(bm_bezel, (sx * (ox_e + 0.014), sy * bez_mid, led_z), (0.044, bez_span, bez_h))
            _bm_add_box(bm_led, (sx * (ox_e + 0.038), sy * led_mid, led_z), (0.022, led_span, led_h))

    objs.append(_new_obj_from_bm("Plinth_LedBezel", bm_bezel, mats["basalt"]))
    objs.append(_new_obj_from_bm("Plinth_AmberLED", bm_led, mats["amber_led"]))

    return objs


# ---------------------------------------------------------------------------
# 10. Perimeter Sculpted Tropical Palm Trees & Lush Corner Ferns (OUTSIDE 14x10!)
# ---------------------------------------------------------------------------

def build_perimeter_jungle(mats):
    """
    Lush sculpted prehistoric palm tree groves, thick fern clusters, and mossy corner boulders
    perched strictly along the outer rocky diorama rim OUTSIDE the playable 14x10 grid!
    """
    bm_trunk = bmesh.new()
    bm_frond_d = bmesh.new()
    bm_frond_b = bmesh.new()
    bm_rock = bmesh.new()

    def add_palm_tree(base_xy, lean_xy, height, frond_scale, seed):
        rng = random.Random(seed)
        bx, by = base_xy
        lx, ly = lean_xy
        pts = []
        rads = []
        steps = 7
        for i in range(steps):
            t = i / (steps - 1)
            curve = math.sin(t * math.pi * 0.72)
            px = bx + lx * (t ** 1.15) + lx * 0.14 * curve
            py = by + ly * (t ** 1.15) + ly * 0.14 * curve
            pz = -0.02 + height * t
            pts.append(Vector((px, py, pz)))
            rads.append(0.095 * (1.0 - 0.46 * t) * (1.07 if i % 2 == 0 else 0.93))
        _bm_add_tube(bm_trunk, pts, rads, segs=6, cap_ends=True)

        for ri in range(4):
            ra = (2.0 * math.pi * ri / 4.0) + rng.uniform(-0.2, 0.2)
            r0 = Vector((bx, by, 0.11))
            r1 = Vector((bx + math.cos(ra) * 0.18, by + math.sin(ra) * 0.18, -0.02))
            _bm_add_tube(bm_trunk, [r0, r1], [0.036, 0.016], segs=5, cap_ends=True)

        # Fuller 11-frond lush two-tier tropical palm canopy!
        crown = pts[-1]
        n_fronds = 11
        for fi in range(n_fronds):
            ang = (2.0 * math.pi * fi / n_fronds) + rng.uniform(-0.16, 0.16)
            upper = (fi % 2 == 1)
            f_len = (0.76 if not upper else 0.58) * frond_scale * rng.uniform(0.92, 1.12)
            f_w = (0.22 if not upper else 0.18) * frond_scale
            f_arch = (0.21 if not upper else 0.32) * frond_scale
            f_droop = (0.38 if not upper else 0.24) * frond_scale
            target = bm_frond_b if upper else bm_frond_d
            _bm_add_fern_frond(target, crown + Vector((0, 0, -0.02 if not upper else 0.03)), ang, f_len, f_w, f_arch, droop_z=f_droop, twist=rng.uniform(-0.12, 0.12))

    # Every palm base sits strictly outside the 14x10 playable grid on the widened 0.52m rim!
    palm_specs = [
        # NW Jungle Grove (behind NW Thermal Spring & T-Rex!)
        ((-7.26,  5.24), (-0.30,  0.26), 1.82, 1.10, 101),
        ((-6.60,  5.26), (-0.18,  0.28), 1.38, 0.94, 102),
        ((-7.26,  4.42), (-0.32,  0.08), 1.46, 0.96, 103),
        ((-5.42,  5.26), (-0.10,  0.28), 1.62, 1.02, 104),
        # NE Jungle Corner (flanking behind NE Mayan Temple!)
        (( 7.26,  5.24), ( 0.30,  0.26), 1.84, 1.10, 105),
        (( 6.48,  5.26), ( 0.14,  0.28), 1.36, 0.92, 106),
        (( 7.26,  4.38), ( 0.28,  0.10), 1.42, 0.94, 112),
        # SW Jungle Corner (behind SW Mayan Temple!)
        ((-7.26, -5.24), (-0.28, -0.26), 1.74, 1.06, 107),
        ((-6.45, -5.26), (-0.12, -0.26), 1.32, 0.90, 108),
        # SE Jungle Grove (framing SE Thermal Spring!)
        (( 7.26, -5.24), ( 0.30, -0.26), 1.82, 1.10, 109),
        (( 7.26, -4.35), ( 0.32, -0.10), 1.44, 0.95, 110),
        (( 5.52, -5.26), ( 0.12, -0.28), 1.58, 1.00, 111),
    ]
    for bxy, lxy, ph, fs, sd in palm_specs:
        add_palm_tree(bxy, lxy, ph, fs, sd)

    # Lush perimeter tropical fern thickets & accent tufts strictly on the outer diorama rim!
    corner_ferns = [
        (-7.20,  4.84, 1.05), (-6.92,  5.20, 0.96), (-5.88,  5.22, 0.88), (-4.95,  5.22, 0.78),
        ( 6.88,  5.20, 0.98), ( 7.20,  4.78, 0.90), ( 6.02,  5.22, 0.80),
        (-7.20, -4.80, 0.98), (-6.82, -5.20, 0.92), (-5.92, -5.22, 0.80),
        ( 7.20, -4.78, 1.02), ( 6.82, -5.20, 0.96), ( 5.96, -5.22, 0.88), ( 4.98, -5.22, 0.76),
        (-7.22,  1.45, 0.72), (-7.22, -1.45, 0.72),
        ( 7.22,  1.45, 0.72), ( 7.22, -1.45, 0.72),
    ]
    for fi, (fx, fy, sc) in enumerate(corner_ferns):
        _bm_add_fern_rosette(bm_frond_d, bm_frond_b, (fx, fy, -0.01), scale=sc, n_fronds=6, seed=300 + fi * 13, max_h=0.36)

    for ri, (rx, ry, sz) in enumerate([
        (-7.20,  5.16, 0.20), ( 7.20,  5.16, 0.20), (-7.20, -5.16, 0.20), ( 7.20, -5.16, 0.20),
        (-7.22,  1.18, 0.17), (-7.22, -1.18, 0.17), ( 7.22,  1.18, 0.17), ( 7.22, -1.18, 0.17),
    ]):
        _bm_add_rock(bm_rock, (rx, ry, 0.04), (sz, sz * 0.92, sz * 0.68), seed=450 + ri, subdivs=1, z_floor=-0.04)

    return [
        _new_obj_from_bm("Perimeter_PalmTrunks", bm_trunk, mats["palm_trunk"], smooth=True),
        _new_obj_from_bm("Perimeter_FrondsDark", bm_frond_d, mats["fern_dark"]),
        _new_obj_from_bm("Perimeter_FrondsBright", bm_frond_b, mats["fern_bright"]),
        _new_obj_from_bm("Perimeter_Rocks", bm_rock, mats["volcanic_rock"]),
    ]


# ---------------------------------------------------------------------------
# Main Build + Dual Export + 4-Panel Visual Audit
# ---------------------------------------------------------------------------

def build_savage_land_diorama():
    clear_scene()

    tex_dir = os.path.join(SCRIPT_DIR, "diorama_tex")

    def tx(fname):
        return os.path.join(tex_dir, fname)

    # Full High-Resolution Studio PBR Textured Materials + Accents!
    mats = {
        "board_pbr": make_textured_pbr_mat(
            "Mat_SavageBoardPBR",
            tx("savage_board_albedo.jpg"),
            normal_path=tx("savage_board_normal.png"),
            rough_path=tx("savage_board_rough.jpg"),
            emissive_path=tx("savage_board_emissive.jpg"),
            metallic=0.0,
            roughness=0.82,
            normal_strength=1.0,
            emission_strength=0.65,
            mobile_mat_type=5,
            mobile_hex="#687a42",
        ),
        "stone_wall_pbr": make_textured_pbr_mat(
            "Mat_SavageStoneWallPBR",
            tx("savage_stone_albedo.jpg"),
            normal_path=tx("savage_stone_normal.png"),
            rough_path=tx("savage_stone_rough.jpg"),
            metallic=0.0,
            roughness=0.84,
            normal_strength=1.05,
            mobile_mat_type=7,
            mobile_hex="#a59a7a",
        ),
        "cliff_pbr": make_textured_pbr_mat(
            "Mat_SavageCliffPBR",
            tx("savage_cliff_albedo.jpg"),
            normal_path=tx("savage_cliff_normal.png"),
            rough_path=tx("savage_cliff_rough.jpg"),
            metallic=0.0,
            roughness=0.88,
            normal_strength=1.15,
            mobile_mat_type=7,
            mobile_hex="#6e573e",
        ),
        "lava_pbr": make_textured_pbr_mat(
            "Mat_SavageLavaPBR",
            tx("savage_lava_albedo.jpg"),
            normal_path=tx("savage_lava_normal.png"),
            emissive_path=tx("savage_lava_emissive.jpg"),
            metallic=0.0,
            roughness=0.35,
            normal_strength=0.90,
            emission_strength=2.4,
            mobile_mat_type=6,
            mobile_hex="#f24508",
        ),
        "mortar":         make_diorama_mat("Mat_Mortar", "#2b281c", roughness=0.92),
        "basalt":         make_diorama_mat("Mat_Basalt", "#241e1a", roughness=0.88),
        "volcanic_rock":  make_diorama_mat("Mat_VolcanicRock", "#5c574d", roughness=0.86),
        "travertine":     make_diorama_mat("Mat_Travertine", "#b0a88b", roughness=0.84),
        "temple_trim":    make_diorama_mat("Mat_TempleTrim", "#64614a", roughness=0.84),
        "moss":           make_diorama_mat("Mat_JungleMoss", "#547c32", roughness=0.88),
        "rim_turf": make_textured_pbr_mat(
            "Mat_SavageTurfPBR",
            tx("savage_turf_albedo.jpg"),
            normal_path=tx("savage_turf_normal.png"),
            rough_path=tx("savage_turf_rough.jpg"),
            metallic=0.0,
            roughness=0.86,
            normal_strength=1.0,
            mobile_mat_type=0,
            mobile_hex="#4d6e2c",
        ),
        "earth_mound":    make_diorama_mat("Mat_EarthMound", "#7c6748", roughness=0.90),
        "fossil_bone":    make_diorama_mat("Mat_FossilBone", "#e4dac0", roughness=0.78),
        "fossil_ivory":   make_diorama_mat("Mat_FossilIvory", "#f5eed9", roughness=0.70),
        "skull_shadow":   make_diorama_mat("Mat_SkullShadow", "#261f18", roughness=0.92),
        "fern_dark":      make_diorama_mat("Mat_FernDark", "#3a782f", roughness=0.78),
        "fern_bright":    make_diorama_mat("Mat_FernBright", "#6eb446", roughness=0.74),
        "palm_trunk":     make_diorama_mat("Mat_PalmTrunk", "#7b5b3d", roughness=0.88),
        "fallen_log":     make_diorama_mat("Mat_FallenLog", "#8d6741", roughness=0.86),
        # Warm Glowing Amber LED Channel & Temple Braziers
        "amber_led":      make_diorama_mat("Mat_AmberLED", "#fb923c", roughness=0.32, emission_hex="#f97316", emission_strength=2.6, mobile_mat_type=3),
        "ember_glow":     make_diorama_mat("Mat_TempleEmber", "#fb923c", roughness=0.40, emission_hex="#f97316", emission_strength=2.2, mobile_mat_type=3),
        "jade_rune":      make_diorama_mat("Mat_JadeRune", "#2dd4bf", roughness=0.38, emission_hex="#14b8a6", emission_strength=1.25, mobile_mat_type=3),
        # Luminous Turquoise Thermal Geyser Springs + Soft Sunlit Rising Steam
        "spring_deep":    make_diorama_mat("Mat_SpringDeep", "#0d9488", roughness=0.32, emission_hex="#14b8a6", emission_strength=1.20, mobile_mat_type=3),
        "spring_core":    make_diorama_mat("Mat_SpringCore", "#67e8f9", roughness=0.25, emission_hex="#22d3ee", emission_strength=1.85, mobile_mat_type=3),
        "spring_water":   make_diorama_mat("Mat_SpringWater", "#2dd4bf", roughness=0.20, alpha=0.52, mobile_mat_type=4),
        "steam_mist":     make_diorama_mat("Mat_SteamMist", "#ecfeff", roughness=0.88, emission_hex="#cffafe", emission_strength=0.42, alpha=0.24, mobile_mat_type=4),
    }

    all_objs = []
    # 1. Carved 14x10 sunlit terrain tiles + mortar backing
    all_objs.extend(build_terrain_surface(mats))
    # 2. Multi-layer fiery molten lava river + jagged basalt gorge walls + floating obsidian crusts
    all_objs.extend(build_lava_gorge(mats))
    # 3. Twin Arched Ancient Stone Bridges (West at cx=-3.0, East at cx=+3.0)
    all_objs.extend(build_arched_bridge("West", -3.0, mats))
    all_objs.extend(build_arched_bridge("East", +3.0, mats))
    # 4. Elevated Mossy Stepped Mayan Temples + Sculpted Staircases
    all_objs.extend(build_mayan_temple(
        "NE", 4.0, 3.0,
        [('S', 4.0, 1.78, '+Y'), ('W', 2.78, 3.0, '+X')],
        mats,
    ))
    all_objs.extend(build_mayan_temple(
        "SW", -4.0, -3.0,
        [('N', -4.0, -1.78, '-Y'), ('E', -2.78, -3.0, '-X')],
        mats,
    ))
    # 5. Colossal T-Rex Fossil Skull & Curved Ribcage [(2,1),(3,1),(4,1)]
    all_objs.extend(build_trex_fossil(mats))
    # 6. Steaming Turquoise Thermal Geyser Springs [(1,2),(12,7)]
    all_objs.extend(build_thermal_spring("NW", 1, 2, (-0.70, 0.72), mats, seed=17))
    all_objs.extend(build_thermal_spring("SE", 12, 7, (0.72, -0.70), mats, seed=29))
    # 7. Ancient Overgrown Prehistoric Temple Megaliths [(6,2),(7,7)]
    all_objs.extend(build_temple_megalith("North", 6, 2, 0, mats))
    all_objs.extend(build_temple_megalith("South", 7, 7, 1, mats))
    # 8. Hindering Jungle Cover (12 tiles)
    all_objs.extend(build_hindering_cover(mats))
    # 9. Stratified Rocky-Earth Plinth + Warm Glowing Amber LED Inlay Channel
    all_objs.extend(build_savage_diorama_plinth(mats))
    # 10. Perimeter Prehistoric Jungle Palms & Ferns (strictly outside 14x10!)
    all_objs.extend(build_perimeter_jungle(mats))

    models_dir = os.path.join(SCRIPT_DIR, "..", "public", "models")
    mobile_dir = os.path.join(SCRIPT_DIR, "mobile_meshes")

    export_diorama_dual(
        "diorama_savage_land",
        all_objs,
        models_dir,
        mobile_dir,
        mobile_keep_exact_prefixes=("Board_", "Bridge_", "Temple_", "Plinth_", "TRex_", "Megalith_", "Spring_"),
        mobile_max_verts=32000,
    )

    glb_path = os.path.join(models_dir, "diorama_savage_land.glb")
    audit_png = os.path.join(SCRIPT_DIR, "..", "qa-artifacts", "diorama_audit", "savage_land_audit.png")
    sample_markers = [
        (6, 9, 0, '#3b82f6'),   # South clear ground
        (3, 4, 0, '#22c55e'),   # West Bridge walkable deck
        (10, 1, 1, '#f59e0b'),  # NE Mayan Temple elevated top
        (2, 7, 1, '#ef4444'),   # SW Mayan Temple elevated top
    ]
    render_diorama_audit_sheet(glb_path, audit_png, W, H, sample_markers=sample_markers, models_dir=models_dir)


if __name__ == "__main__":
    build_savage_land_diorama()
