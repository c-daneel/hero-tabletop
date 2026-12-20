"""
HERO-TABLETOP — Mutant & Symbiote Supervillain Miniature Sculptors (Blender 5.2.1)

Museum-grade WizKids Hero-Tabletop collectible sculptors built on `sculpt_core.py`:
  1. `build_villain_magneto(models_dir, mobile_dir)` -> exports `villain_magneto`
  2. `build_villain_venom(models_dir, mobile_dir)`   -> exports `villain_venom`

All coordinates follow `sculpt_core.py` conventions: Blender Z-up, character faces -Y
(exported via Y-up glTF so Three.js & WebGL2 mobile render characters facing +Z).
"""

import math
import bpy
import bmesh
from mathutils import Matrix, Vector

from sculpt_core import (
    HeroSkeleton,
    add_draped_cape,
    add_faceted_box,
    add_faceted_cylinder,
    add_sculpted_rock_mound,
    add_tapered_curve_mesh,
    apply_modifiers,
    build_anatomical_statue,
    clear_scene,
    export_hero_dual,
    ground_scene_objects,
    hex_to_srgb,
    lerp_rgb,
    link_obj,
    make_pbr_mat,
    paint_statue_vertex_colors,
    rot_deg,
    set_smooth,
)


# ---------------------------------------------------------------------------
# Precision Procedural Sculpting Helpers (Bmesh & 2D Comic-Emblem Math)
# ---------------------------------------------------------------------------

def _dist_seg_2d(px, py, ax, ay, bx, by):
    """Exact 2D distance from (px, py) to segment (ax, ay)->(bx, by), plus t in [0, 1]."""
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    denom = vx * vx + vy * vy
    if denom < 1e-10:
        return math.hypot(wx, wy), 0.0
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / denom))
    dx = px - (ax + vx * t)
    dy = py - (ay + vy * t)
    return math.hypot(dx, dy), t


def _finalize_bmesh(name, bm, mat, smooth=True, solidify=0.0, subsurf=0, bevel=0.0):
    """Convert bmesh to a linked Blender mesh object with optional modifiers."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    obj.data.materials.append(mat)
    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = 0.0
    if bevel > 0.0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(35)
    if subsurf > 0:
        sub = obj.modifiers.new("Subsurf", 'SUBSURF')
        sub.levels = subsurf
        sub.render_levels = subsurf
    if obj.modifiers:
        apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    return obj


def _bm_add_swept_tube(bm, points, radii, segs=6, cap_ends=True, closed=False):
    """Append a parallel-transport swept tube directly into an existing BMesh."""
    pts = [Vector(p) for p in points]
    n_pts = len(pts)
    if n_pts < 2:
        return

    tans = []
    for i in range(n_pts):
        if closed:
            t = pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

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
        r = max(0.0008, r)
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r))
        rings.append(ring)

    ring_pairs = n_pts if closed else (n_pts - 1)
    for i in range(ring_pairs):
        ra = rings[i]
        rb = rings[(i + 1) % n_pts]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    if cap_ends and not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def _bm_add_quad_grid(bm, grid, closed_u=False):
    """Build quad faces from a 2D list of BMesh vertices grid[row][col]."""
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows - 1):
        c_end = cols if closed_u else (cols - 1)
        for c in range(c_end):
            nc = (c + 1) % cols
            bm.faces.new((grid[r][c], grid[r][nc], grid[r + 1][nc], grid[r + 1][c]))


def _bm_add_bent_ibeam(bm, points, twists_deg, flange_w=0.044, beam_h=0.056, thick=0.011):
    """
    Sweep an authentic 12-vertex rolled-steel I-beam cross-section along a curved,
    magnetically twisted 3D spine! Produces crisp hard-surface girder gleams.
    """
    pts = [Vector(p) for p in points]
    n_pts = len(pts)
    if n_pts < 2:
        return

    hw = flange_w * 0.5
    hh = beam_h * 0.5
    tw = thick * 0.5
    ft = thick

    # 12-vertex CCW I-beam cross-section in local (u, v)
    profile = [
        (-hw, -hh), (hw, -hh), (hw, -hh + ft), (tw, -hh + ft),
        (tw, hh - ft), (hw, hh - ft), (hw, hh), (-hw, hh),
        (-hw, hh - ft), (-tw, hh - ft), (-tw, -hh + ft), (-hw, -hh + ft),
    ]

    tans = []
    for i in range(n_pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tans.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
    n_vec = tans[0].cross(ref).normalized()
    b_vec = tans[0].cross(n_vec).normalized()

    rings = []
    for i, p in enumerate(pts):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            n_vec = (q @ n_vec).normalized()
            b_vec = tans[i].cross(n_vec).normalized()
        ang = math.radians(twists_deg[i] if isinstance(twists_deg, (list, tuple)) else twists_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        u_ax = n_vec * ca + b_vec * sa
        v_ax = -n_vec * sa + b_vec * ca
        ring = [bm.verts.new(p + u_ax * pu + v_ax * pv) for (pu, pv) in profile]
        rings.append(ring)

    n_prof = len(profile)
    for i in range(n_pts - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(n_prof):
            nk = (k + 1) % n_prof
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    # Clean end caps (split I-beam into 3 convex rectangles: bottom flange, web, top flange)
    for end_ring, flip in ((rings[0], True), (rings[-1], False)):
        quads = [
            (end_ring[0], end_ring[1], end_ring[2], end_ring[11]),
            (end_ring[10], end_ring[3], end_ring[4], end_ring[9]),
            (end_ring[8], end_ring[5], end_ring[6], end_ring[7]),
        ]
        for qv in quads:
            bm.faces.new(tuple(reversed(qv)) if flip else qv)


def _add_bone_collar_cuff(bm, bone, t_bot, t_top, r_bot_x, r_bot_y, r_top_x, r_top_y, segs=14, v_front_lift=0.0):
    """Append a contoured flared cuff (boot top, gauntlet flare, waist belt) around a BoneFrame."""
    rings = []
    for row_i, (t, rx, ry, lift_scale) in enumerate([
        (t_bot, r_bot_x, r_bot_y, 0.0),
        ((t_bot + t_top) * 0.5, (r_bot_x + r_top_x) * 0.52, (r_bot_y + r_top_y) * 0.52, 0.45),
        (t_top, r_top_x, r_top_y, 1.0),
    ]):
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            # Optional classic comic-book V-peak on front (+fy -> sa > 0)
            front_v = max(0.0, sa) ** 2.2 * v_front_lift * lift_scale
            p = bone.point(t + front_v, ca * rx, sa * ry)
            ring.append(bm.verts.new(p))
        rings.append(ring)
    _bm_add_quad_grid(bm, rings, closed_u=True)


# ---------------------------------------------------------------------------
# 1. VILLAIN MAGNETO — MASTER OF MAGNETISM
# ---------------------------------------------------------------------------

def _build_magneto_helmet_and_eyes(head, s, m_crimson_metal, m_purple_metal, m_eye_glow):
    """
    Sculpt Magneto's iconic glossy metallic crimson helmet with:
      - Contoured skull-hugging dome & flared nape guard
      - Sharp angular central downward brow peak right between his eyes
      - Sculpted forward-curving cheek/jaw armor wings cleanly framing his face
      - Royal purple metallic trim rim & central crest fin
      - Fierce white-glowing mutant eyes beneath his brow
    """
    objs = []

    def _helmet_rim_t(abs_phi):
        """Lower helmet boundary along head t (0=chin, 1=crown) vs angle |phi| from front (0=front, pi=back)."""
        if abs_phi < 0.36:
            # Iconic angular V-peak plunging down at phi=0 (t=0.47) to brow arch peak at 0.36 rad (t=0.66)
            u = abs_phi / 0.36
            return 0.47 + 0.19 * (u ** 0.85)
        elif abs_phi < 0.78:
            # Sweeping down over outer temple into cheek armor hinge
            u = (abs_phi - 0.36) / 0.42
            return 0.66 - 0.24 * (u * u * (3.0 - 2.0 * u))
        elif abs_phi < 1.35:
            # Temple to ear/jaw guard sweep
            u = (abs_phi - 0.78) / 0.57
            return 0.42 - 0.20 * (u * u * (3.0 - 2.0 * u))
        else:
            # Protective flared nape guard at back of skull
            u = (abs_phi - 1.35) / (math.pi - 1.35)
            return 0.22 - 0.07 * math.sin(u * math.pi * 0.5)

    def _helmet_surface_pt(phi, v):
        """Parametric point on Magneto's cranium dome (phi in [-pi, pi], v in [0=rim, 1=crown])."""
        abs_phi = abs(phi)
        t_rim = _helmet_rim_t(abs_phi)
        t_top = 1.075
        t = t_rim + (t_top - t_rim) * v

        # Smooth ovoid cranium radius tapering cleanly at crown
        crown_rad = math.sin(min(1.0, max(0.0, (1.0 - v) * 0.94 + 0.06)) * math.pi * 0.52)
        base_rx = 0.073 * s
        base_fy = 0.087 * s

        # Subtle outward flare at brow peak & lower nape edge for heroic comic silhouette
        brow_push = 0.011 * s * math.exp(-((abs_phi / 0.32) ** 2)) * ((1.0 - v) ** 1.5)
        nape_flare = 0.010 * s * max(0.0, (abs_phi - 1.8) / 1.34) * ((1.0 - v) ** 1.6)
        side_bulge = 1.0 + 0.06 * math.sin(v * math.pi)

        rx = math.sin(phi) * (base_rx * side_bulge + nape_flare * 0.5) * crown_rad
        fy = math.cos(phi) * (base_fy * side_bulge + nape_flare) * crown_rad + brow_push - 0.004 * s
        return head.point(t, rx, fy)

    # A) Main Glossy Metallic Crimson Dome + Forward-Curving Cheek/Jaw Armor Wings
    bm_dome = bmesh.new()
    n_phi = 24
    n_v = 7
    grid = []
    for iv in range(n_v):
        v = iv / (n_v - 1)
        if iv == n_v - 1:
            v = 0.96  # Avoid degenerate zero-radius pole; cap cleanly below
        row = []
        for ip in range(n_phi):
            phi = -math.pi + (2.0 * math.pi * ip) / n_phi
            row.append(bm_dome.verts.new(_helmet_surface_pt(phi, v)))
        grid.append(row)
    _bm_add_quad_grid(bm_dome, grid, closed_u=True)
    # Cap crown cleanly with a central vertex
    crown_v = bm_dome.verts.new(head.point(1.082, 0.0, -0.004 * s))
    top_row = grid[-1]
    for ip in range(n_phi):
        nip = (ip + 1) % n_phi
        bm_dome.faces.new((top_row[ip], top_row[nip], crown_v))

    # Forward-curving cheek/jaw armor wings (L & R) framing his chiseled face cleanly!
    # Broad contoured cheek-guards sweeping from temple/ear forward along his jawline,
    # leaving |rx| < 0.041*s cleanly open across his eyes, nose, mouth & chin!
    for sign in (-1.0, 1.0):
        # 5 horizontal stations from ear/temple hinge (top) down to sharp lower-jaw wing tip (bottom)
        wing_stations = [
            # (t_back, t_front, rx_back, rx_front, fy_back, fy_front)
            (0.52, 0.44, 0.074, 0.068, -0.008, 0.048),
            (0.42, 0.34, 0.074, 0.062, -0.002, 0.064),
            (0.30, 0.23, 0.070, 0.052,  0.008, 0.074),
            (0.20, 0.14, 0.062, 0.045,  0.024, 0.078),
            (0.14, 0.09, 0.052, 0.041,  0.044, 0.076),
        ]
        wing_plate = []
        for t_bk, t_fr, rx_bk, rx_fr, fy_bk, fy_fr in wing_stations:
            row_p = []
            for ic in range(4):
                u = ic / 3.0  # 0 = back/temple dome join -> 1 = front/inner cheek edge
                t_val = t_bk + (t_fr - t_bk) * u
                bulge = 0.006 * s * math.sin(u * math.pi)
                rx_val = (rx_bk + (rx_fr - rx_bk) * (u ** 1.15)) * s + bulge
                fy_val = (fy_bk + (fy_fr - fy_bk) * (u ** 0.90)) * s
                row_p.append(bm_dome.verts.new(head.point(t_val, sign * rx_val, fy_val)))
            wing_plate.append(row_p)
        _bm_add_quad_grid(bm_dome, wing_plate, closed_u=False)

    objs.append(_finalize_bmesh("MagnetoHelmetDome", bm_dome, m_crimson_metal, smooth=True, solidify=0.010 * s))

    # B) Royal Purple Metallic Helmet Rim Trim, Brow V-Band, Cheek-Wing Border & Crown Crest!
    bm_trim = bmesh.new()
    # Continuous brow-peak & lower-rim royal purple border
    rim_pts = []
    rim_rads = []
    for ip in range(n_phi):
        phi = -math.pi + (2.0 * math.pi * ip) / n_phi
        p_rim = _helmet_surface_pt(phi, 0.0)
        # Push rim fractionally outward so purple metallic trim pops cleanly over crimson dome
        out_dir = head.basis @ Vector((math.sin(phi), -math.cos(phi), 0.0))
        rim_pts.append(p_rim + out_dir * (0.004 * s))
        rad = 0.0095 * s if abs(phi) < 0.75 else 0.0075 * s
        rim_rads.append(rad)
    _bm_add_swept_tube(bm_trim, rim_pts, rim_rads, segs=6, closed=True)

    # Royal purple border tracing each forward-curving cheek wing front & lower edge
    for sign in (-1.0, 1.0):
        cheek_edge_pts = [
            head.point(0.56, sign * 0.068 * s, 0.042 * s),
            head.point(0.42, sign * 0.062 * s, 0.058 * s),
            head.point(0.28, sign * 0.052 * s, 0.070 * s),
            head.point(0.14, sign * 0.043 * s, 0.076 * s),
            head.point(0.08, sign * 0.048 * s, 0.062 * s),
            head.point(0.13, sign * 0.064 * s, 0.036 * s),
            head.point(0.22, sign * 0.074 * s, 0.006 * s),
        ]
        cheek_rads = [0.0075 * s, 0.0082 * s, 0.0085 * s, 0.0072 * s, 0.0068 * s, 0.0072 * s, 0.0075 * s]
        _bm_add_swept_tube(bm_trim, cheek_edge_pts, cheek_rads, segs=6, cap_ends=True)

    # Iconic royal-purple central crest ridge running from brow V-peak back over crown!
    crest_pts = [
        head.point(0.46, 0.0, 0.094 * s),
        head.point(0.64, 0.0, 0.096 * s),
        head.point(0.84, 0.0, 0.076 * s),
        head.point(1.02, 0.0, 0.036 * s),
        head.point(1.09, 0.0, -0.015 * s),
        head.point(0.98, 0.0, -0.064 * s),
        head.point(0.76, 0.0, -0.092 * s),
    ]
    crest_rads = [0.005 * s, 0.0085 * s, 0.0095 * s, 0.0090 * s, 0.0082 * s, 0.0075 * s, 0.006 * s]
    _bm_add_swept_tube(bm_trim, crest_pts, crest_rads, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("MagnetoHelmetTrim", bm_trim, m_purple_metal, smooth=True))

    # C) Fierce White-Glowing Mutant Eyes cleanly framed beneath furrowed brow!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        # Sharp squinting almond lens angled fiercely downward toward nose bridge
        eye_center = head.point(0.47, sign * 0.025 * s, 0.068 * s)
        ret = bmesh.ops.create_uvsphere(bm_eyes, u_segments=8, v_segments=6, radius=1.0)
        e_rot = head.basis @ rot_deg(6, sign * -16, sign * 22)
        xf = Matrix.Translation(eye_center) @ e_rot.to_4x4() @ Matrix.Diagonal((0.014 * s, 0.0065 * s, 0.0055 * s, 1.0))
        bmesh.ops.transform(bm_eyes, matrix=xf, verts=ret["verts"])
    objs.append(_finalize_bmesh("MagnetoMutantEyes", bm_eyes, m_eye_glow, smooth=True))

    return objs


def _build_magneto_high_collar(chest, neck, s, m_purple, m_crimson):
    """Iconic tall sweeping royal-purple high standing collar framing Magneto's helmet."""
    bm_col = bmesh.new()
    n_u = 13
    n_v = 5
    grid = []
    # Wrap behind neck from -112 deg (left front clasp) around back (180 deg) to +112 deg (right front clasp)
    for iv in range(n_v):
        v = iv / (n_v - 1)  # 0 = shoulder base, 1 = high flaring collar peak
        row = []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0  # -1..+1
            ang = u * math.radians(114)  # 0 = dead back (-fy), +/-114 = front clavicles
            # Taller at the back & upper sides, swooping cleanly down to the clavicle clasps in front
            height_prof = 0.04 + 0.96 * (math.cos(u * math.pi * 0.48) ** 0.72)
            # Sweeping outward flare like classic Jim Lee / Kirby Magneto
            rad_x = (0.095 + 0.088 * (v ** 1.15) * height_prof) * s
            rad_y = (0.082 + 0.072 * (v ** 1.20) * height_prof) * s
            rx = math.sin(ang) * rad_x
            fy = -math.cos(ang) * rad_y - 0.010 * s
            z_lift = (0.01 + 0.175 * v * height_prof) * s
            p = chest.point(0.90, rx, fy) + neck.basis @ Vector((0.0, 0.0, z_lift))
            row.append(bm_col.verts.new(p))
        grid.append(row)
    _bm_add_quad_grid(bm_col, grid, closed_u=False)
    collar_obj = _finalize_bmesh("MagnetoHighCollar", bm_col, m_purple, smooth=True, solidify=0.014 * s)

    # Crimson upper trim piping along collar crest
    bm_pip = bmesh.new()
    pip_pts = []
    for iu in range(n_u):
        u = (iu / (n_u - 1)) * 2.0 - 1.0
        ang = u * math.radians(114)
        height_prof = 0.04 + 0.96 * (math.cos(u * math.pi * 0.48) ** 0.72)
        rx = math.sin(ang) * (0.095 + 0.088 * height_prof) * s
        fy = -math.cos(ang) * (0.082 + 0.072 * height_prof) * s - 0.010 * s
        z_lift = (0.01 + 0.175 * height_prof) * s
        pip_pts.append(chest.point(0.90, rx, fy) + neck.basis @ Vector((0.0, 0.0, z_lift)))
    _bm_add_swept_tube(bm_pip, pip_pts, 0.0075 * s, segs=6, cap_ends=True)
    pip_obj = _finalize_bmesh("MagnetoCollarRim", bm_pip, m_crimson, smooth=True)
    return [collar_obj, pip_obj]


def _build_magneto_armor_accents(skel, s, m_purple_armor, m_crimson_metal):
    """Sculpted 3D Hero-Tabletop relief overlays: chest V-harness ridges, clasps, belt, gauntlet & boot cuffs."""
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    b = skel.bulk
    objs = []

    bm_purple = bmesh.new()

    # 1) Sculpted 3D Chest/Shoulder V-Harness trim straps framing his pecs!
    for sign in (-1.0, 1.0):
        # Front V-harness border swooping from sternum peak up over deltoid ridge
        v_pts = [
            chest.point(0.30, 0.0, 0.118 * s),
            chest.point(0.46, sign * 0.068 * b * s, 0.122 * s),
            chest.point(0.68, sign * 0.145 * b * s, 0.100 * s),
            chest.point(0.86, sign * 0.195 * b * s, 0.036 * s),
            chest.point(0.84, sign * 0.180 * b * s, -0.056 * s),
            chest.point(0.56, sign * 0.110 * b * s, -0.104 * s),
            chest.point(0.38, 0.0, -0.108 * s),
        ]
        _bm_add_swept_tube(bm_purple, v_pts, 0.011 * s, segs=6, cap_ends=True)

    # 2) Sculpted Waist Belt wrapping abdomen base
    _add_bone_collar_cuff(
        bm_purple, abd, 0.00, 0.24,
        0.132 * b * s, 0.104 * s,
        0.128 * b * s, 0.100 * s,
        segs=16, v_front_lift=-0.06,
    )

    # 3) Flared Royal-Purple Gauntlet Cuffs on both mid-forearms
    for side in ("L", "R"):
        fa = skel.b(f"farm_{side}")
        _add_bone_collar_cuff(
            bm_purple, fa, 0.36, 0.56,
            0.056 * b * s, 0.054 * s,
            0.044 * b * s, 0.042 * s,
            segs=12, v_front_lift=0.0,
        )

    # 4) High Flared V-Pointed Royal-Purple Boot Cuffs on both calves
    for side in ("L", "R"):
        sh = skel.b(f"shin_{side}")
        _add_bone_collar_cuff(
            bm_purple, sh, 0.20, 0.38,
            0.064 * b * s, 0.068 * s,
            0.054 * b * s, 0.058 * s,
            segs=14, v_front_lift=-0.10,
        )

    objs.append(_finalize_bmesh("MagnetoPurpleArmorTrim", bm_purple, m_purple_armor, smooth=True, solidify=0.008 * s))

    # 5) Metallic Crimson-Silver Cape Shoulder Clasps + Geometric Belt Buckle!
    for sign in (-1.0, 1.0):
        clasp_pos = chest.point(0.84, sign * 0.115 * b * s, 0.088 * s)
        clasp_rot = chest.basis @ rot_deg(76, 0, sign * -18)
        objs.append(add_faceted_cylinder(
            f"MagnetoCapeClasp_{'L' if sign < 0 else 'R'}",
            clasp_pos, 0.028 * s, 0.022 * s, 0.016 * s,
            clasp_rot, m_crimson_metal, segs=12, bevel=0.003,
        ))
    buckle_pos = abd.point(0.11, 0.0, 0.106 * s)
    objs.append(add_faceted_box(
        "MagnetoBeltBuckle",
        buckle_pos, (0.062 * s, 0.022 * s, 0.048 * s),
        abd.basis, m_crimson_metal, bevel=0.005, smooth=False,
    ))
    return objs


def _build_magneto_magnetic_vortex_and_rings(skel, s, m_vortex_cone, m_vortex_ribbon, m_hand_ring, m_steel):
    """
    Signature WizKids Hero-Tabletop Magnetic Debris Vortex Stand anchored at z=0.0 rising up to boots:
      - Fluted swirling translucent glowing magenta-violet energy cone (z=0.0 -> 0.58)
      - 4 sweeping helical glowing energy ribbons via `add_tapered_curve_mesh` (alpha=0.58, mobile_mat_type=4)
      - 3 twisted/bent dark brushed-steel mini I-beams ripping up out of the base around his floating legs
      - 5 levitating jagged beveled steel girder shards (`add_faceted_box`, metallic=0.90)
      - Glowing magenta magnetic force rings orbiting both outstretched clawed hands!
    """
    objs = []
    foot_R = skel.b("foot_R")
    shin_R = skel.b("shin_R")
    shin_L = skel.b("shin_L")
    r_boot_mid = shin_R.point(0.72, 0.0, 0.0)
    l_boot_mid = shin_L.point(0.85, 0.0, 0.0)

    # A) Translucent Swirling Fluted Magenta-Violet Magnetic Energy Cone (anchored cleanly at z=0.0!)
    bm_cone = bmesh.new()
    n_rows = 10
    n_cols = 18
    grid = []
    # Anchor center drifts gently from (0.02, 0.02, 0.0) up toward Magneto's extended right boot/calf!
    top_cx, top_cy = r_boot_mid.x * 0.72, r_boot_mid.y * 0.72
    top_z = max(0.56, r_boot_mid.z + 0.12)
    for ir in range(n_rows):
        v = ir / (n_rows - 1)
        z = v * top_z
        cx = 0.02 * (1.0 - v) + top_cx * v + math.sin(v * math.pi * 1.4) * 0.035
        cy = 0.02 * (1.0 - v) + top_cy * v + math.cos(v * math.pi * 1.4) * 0.025
        # Dramatic hourglass/cyclone taper: wide anchored base (0.27) -> swirling waist (0.12) -> flaring upper crown (0.22)!
        base_r = 0.275 * ((1.0 - v) ** 1.35) + 0.105 * math.sin(v * math.pi) + 0.195 * (v ** 2.2)
        if ir == 0:
            base_r = 0.285
        twist = v * math.pi * 2.2
        row = []
        for ic in range(n_cols):
            ang = 2.0 * math.pi * ic / n_cols
            flute = 1.0 + 0.14 * math.sin(ang * 4.0 - twist) * (0.25 + 0.75 * v)
            r = base_r * flute
            row.append(bm_cone.verts.new(Vector((cx + math.cos(ang) * r, cy + math.sin(ang) * r, z))))
        grid.append(row)
    _bm_add_quad_grid(bm_cone, grid, closed_u=True)
    # Cap flat underside flush at z=0.0 and smoothly close upper vortex energy crown around right calf!
    bm_cone.faces.new(list(reversed(grid[0])))
    top_crown_v = bm_cone.verts.new(Vector((top_cx, top_cy, top_z + 0.05)))
    top_ring = grid[-1]
    for ic in range(n_cols):
        nic = (ic + 1) % n_cols
        bm_cone.faces.new((top_ring[ic], top_ring[nic], top_crown_v))
    objs.append(_finalize_bmesh("MagnetoVortexCone", bm_cone, m_vortex_cone, smooth=True))

    # B) 4 Sweeping Helical Translucent Magenta-Violet Magnetic Energy Ribbons (`add_tapered_curve_mesh`)!
    ribbon_defs = [
        # (start_angle_deg, turns, r_start, r_mid, r_end, z_end, rad_base)
        (15.0,  1.25, 0.285, 0.24, 0.34, 0.88, 0.024),
        (105.0, 1.35, 0.275, 0.21, 0.29, 0.76, 0.020),
        (195.0, 1.15, 0.290, 0.26, 0.38, 0.96, 0.022),
        (285.0, 1.30, 0.265, 0.19, 0.25, 0.66, 0.018),
    ]
    for idx, (a0_deg, turns, r0, rm, r1, z_end, rb) in enumerate(ribbon_defs):
        pts = []
        rads = []
        n_steps = 14
        a0 = math.radians(a0_deg)
        for k in range(n_steps):
            t = k / (n_steps - 1)
            ang = a0 + t * turns * 2.0 * math.pi
            # Smooth spline radius curving tightly past legs then flaring heroically outward
            rad = (1.0 - t) ** 2 * r0 + 2.0 * (1.0 - t) * t * rm + (t ** 2) * r1
            z = 0.028 + (z_end - 0.028) * (t ** 0.92)
            # Pull slight vortex bias toward Magneto's floating pose center
            cx = (l_boot_mid.x * 0.20 + r_boot_mid.x * 0.45) * t
            cy = (l_boot_mid.y * 0.20 + r_boot_mid.y * 0.45) * t
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, z))
            # Taper cleanly from sturdy base anchor to razor-sharp glowing tip
            rads.append(rb * (1.0 - 0.86 * (t ** 1.3)) + 0.0025)
        objs.append(add_tapered_curve_mesh(
            f"MagnetoVortexRibbon_{idx}", pts, rads, m_vortex_ribbon, segs=6, cap_ends=True,
        ))

    # C) 3 Twisted/Bent Dark Brushed-Steel Mini I-Beams Ripping Up Out of the Base!
    bm_beams = bmesh.new()
    ibeam_specs = [
        # I-Beam 0: Huge sweeping girder ripping up from front-right base (z=0.035), bending around right shin!
        (
            [
                (0.24, -0.15, 0.035),
                (0.29, -0.02, 0.17),
                (0.27,  0.14, 0.34),
                (0.18,  0.24, 0.52),
                (0.04,  0.28, 0.67),
            ],
            [0.0, 28.0, 62.0, 96.0, 128.0],
            0.044, 0.056, 0.011,
        ),
        # I-Beam 1: Dramatic curved girder launching from left-rear base (z=0.035), curling past raised left leg!
        (
            [
                (-0.22,  0.18, 0.035),
                (-0.32,  0.06, 0.20),
                (-0.36, -0.10, 0.39),
                (-0.31, -0.25, 0.58),
                (-0.18, -0.32, 0.74),
            ],
            [15.0, -24.0, -68.0, -108.0, -142.0],
            0.042, 0.052, 0.010,
        ),
        # I-Beam 2: Twisted mid-vortex girder tearing upward from front-left (z=0.032) across lower front!
        (
            [
                (-0.16, -0.22, 0.032),
                (-0.04, -0.28, 0.15),
                ( 0.12, -0.26, 0.29),
                ( 0.24, -0.16, 0.44),
            ],
            [-20.0, 14.0, 52.0, 88.0],
            0.036, 0.046, 0.009,
        ),
    ]
    for pts, twists, fw, bh, th in ibeam_specs:
        _bm_add_bent_ibeam(bm_beams, pts, twists, flange_w=fw, beam_h=bh, thick=th)
    objs.append(_finalize_bmesh("MagnetoBentIBeams", bm_beams, m_steel, smooth=False))

    # D) 5 Levitating Jagged Dark Brushed-Steel Shards (`add_faceted_box`, metallic=0.90) swirling in vortex!
    shard_specs = [
        ("MagnetoSteelShard_0", (-0.34, -0.22, 0.84), (0.095, 0.022, 0.048), (28, -36, 42)),
        ("MagnetoSteelShard_1", ( 0.34, -0.18, 0.72), (0.088, 0.020, 0.042), (-32, 28, -54)),
        ("MagnetoSteelShard_2", (-0.14,  0.30, 0.48), (0.105, 0.024, 0.038), (44, 18, 26)),
        ("MagnetoSteelShard_3", ( 0.28,  0.22, 0.92), (0.076, 0.018, 0.036), (-22, -48, 35)),
        ("MagnetoSteelShard_4", (-0.42,  0.04, 0.56), (0.082, 0.020, 0.044), (36, 42, -28)),
    ]
    for s_name, loc, sz, rot_d in shard_specs:
        objs.append(add_faceted_box(
            s_name, loc, sz, rot_deg(*rot_d), m_steel, bevel=0.004, smooth=False,
        ))

    # E) Glowing Magenta Magnetic Force Rings Orbiting BOTH Outstretched Clawed Hands!
    bm_rings = bmesh.new()
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        ha = skel.b(f"hand_{side}")
        # Ring center floats right in front of his splayed magnetized palm!
        center = ha.point(0.75, 0.0, 0.042 * s)
        u0 = ha.basis @ Vector((1, 0, 0))
        v0 = ha.basis @ Vector((0, 0, 1))
        w0 = ha.basis @ Vector((0, -1, 0))

        # Two interlocking dynamic tilted glowing magenta orbital rings per hand!
        for ring_i, (r_u, r_v, tilt_rad, tube_r) in enumerate([
            (0.118 * s, 0.105 * s, math.radians(24 * sign), 0.0085 * s),
            (0.082 * s, 0.095 * s, math.radians(-38 * sign), 0.0068 * s),
        ]):
            pts_r = []
            ct, st = math.cos(tilt_rad), math.sin(tilt_rad)
            ax_a = (u0 * ct + w0 * st).normalized()
            ax_b = (v0 * math.cos(ring_i * 0.7) + w0 * math.sin(ring_i * 0.7)).normalized()
            ax_b = (ax_b - ax_a * ax_b.dot(ax_a)).normalized()
            n_seg_loop = 18
            for k in range(n_seg_loop):
                a = 2.0 * math.pi * k / n_seg_loop
                wob = 1.0 + 0.06 * math.sin(a * 3.0 + ring_i * 1.4)
                pts_r.append(center + (ax_a * (math.cos(a) * r_u) + ax_b * (math.sin(a) * r_v)) * wob)
            _bm_add_swept_tube(bm_rings, pts_r, tube_r, segs=5, closed=True)

    objs.append(_finalize_bmesh("MagnetoHandForceRings", bm_rings, m_hand_ring, smooth=True))
    return objs


def build_villain_magneto(models_dir, mobile_dir):
    """
    Build & dual-export MAGNETO (Master of Magnetism) — WizKids Hero-Tabletop collectible sculpt:
      - Imperious diagonal levitating hover (+0.26 Z), arched proud chest, glaring downward
      - Iconic arms-flung-wide clawed magnetic command pose with orbiting magenta force rings
      - Seamless voxel-remeshed lean muscular anatomy with crimson/royal-purple tampo paint
      - Unmistakable sweeping metallic crimson Magneto helmet with brow V-peak & purple trim
      - High-collared dramatic wind-whipped crimson cape with tall sculpted royal-purple collar
      - Swirling translucent magenta-violet energy vortex + 4 helical ribbons + 3 bent steel I-beams
    """
    clear_scene()
    all_objs = []

    # 8.4-head lean aristocratic commanding mutant skeleton
    pose = {
        "pelvis_offset": (0.0, 0.0, 0.26),
        "pelvis_rot": (-8, 8, -14),
        "spine_rot": (-8, -4, 8),
        "chest_rot": (-10, -4, 10),
        "neck_rot": (18, 0, 0),          # Upright regal neck so head glares imperiously DOWN!
        "head_rot": (14, -4, -6),
        # Arms flung dramatically wide outward & forward in asymmetric diagonal command!
        "shoulder_L": (-56, 38, -38),
        "elbow_L": 34,
        "elbow_twist_L": -28,
        "shoulder_R": (-78, -32, 34),
        "elbow_R": 28,
        "elbow_twist_R": 24,
        # Graceful floating Hero-Tabletop legs (left bent mid-air, right smoothly extended toes pointed)
        "hip_L": (-32, 10, 8),
        "knee_L": 56,
        "ankle_L": (36, 0, 0),
        "hip_R": (14, -8, -6),
        "knee_R": 16,
        "ankle_R": (42, 0, 0),
    }
    s = 1.06
    skel = HeroSkeleton(scale=s, bulk=1.00, pose=pose)

    # PBR Materials (Desktop Principled BSDF + Mobile WebGL2 material type hints)
    m_body = make_pbr_mat(
        "MagnetoSuitBody", "#b91c1c", metallic=0.14, roughness=0.34, coat=0.32,
        use_vertex_color=True, mobile_mat_type=0,
    )
    m_crimson_metal = make_pbr_mat(
        "MagnetoHelmetCrimson", "#b91c1c", metallic=0.72, roughness=0.20, coat=0.62,
        mobile_mat_type=1,
    )
    m_purple_metal = make_pbr_mat(
        "MagnetoHelmetPurple", "#6b21a8", metallic=0.64, roughness=0.24, coat=0.55,
        mobile_mat_type=1,
    )
    m_purple_armor = make_pbr_mat(
        "MagnetoPurpleArmor", "#6b21a8", metallic=0.28, roughness=0.30, coat=0.40,
        mobile_mat_type=0,
    )
    m_cape_crimson = make_pbr_mat(
        "MagnetoCapeCrimson", "#991b1b", metallic=0.06, roughness=0.50, coat=0.10, sheen=0.48,
        mobile_mat_type=0,
    )
    m_collar_purple = make_pbr_mat(
        "MagnetoCollarPurple", "#6b21a8", metallic=0.18, roughness=0.36, coat=0.25, sheen=0.32,
        mobile_mat_type=0,
    )
    m_eye_glow = make_pbr_mat(
        "MagnetoMutantEyeGlow", "#f8fafc", metallic=0.0, roughness=0.12, coat=0.80,
        emission_hex="#e9d5ff", emission_strength=2.8, mobile_mat_type=3,
    )
    m_vortex_cone = make_pbr_mat(
        "MagnetoVortexConeMat", "#c026d3", metallic=0.05, roughness=0.14, coat=0.65,
        emission_hex="#a21caf", emission_strength=1.6, alpha=0.56, mobile_mat_type=4,
    )
    m_vortex_ribbon = make_pbr_mat(
        "MagnetoVortexRibbonMat", "#e879f9", metallic=0.04, roughness=0.12, coat=0.70,
        emission_hex="#d946ef", emission_strength=2.4, alpha=0.58, mobile_mat_type=4,
    )
    m_hand_ring = make_pbr_mat(
        "MagnetoHandRingMat", "#f0abfc", metallic=0.05, roughness=0.10, coat=0.75,
        emission_hex="#e879f9", emission_strength=3.2, alpha=0.74, mobile_mat_type=3,
    )
    m_steel = make_pbr_mat(
        "MagnetoBrushedSteel", "#475569", metallic=0.90, roughness=0.28, coat=0.22,
        mobile_mat_type=1,
    )

    # 1) Seamless Voxel-Remeshed Lean Heroic Mutant Body
    body_obj = build_anatomical_statue(
        "MagnetoBody",
        skel,
        cfg={
            "musculature": 1.08,
            "lean": 0.92,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0068,
            "smooth_iters": 6,
            "decimate_ratio": 0.32,
            "hands": {"L": "claw", "R": "claw"},
        },
        mat=m_body,
    )
    all_objs.append(body_obj)

    # 2) Comic-Book Tampo Vertex Painting (Crimson Suit, Royal Purple Harness/Trunks/Boots/Gloves, Chiseled Face!)
    col_crimson = hex_to_srgb("#b91c1c")
    col_crimson_deep = hex_to_srgb("#881313")
    col_purple = hex_to_srgb("#6b21a8")
    col_purple_dark = hex_to_srgb("#4c1d95")
    col_skin = hex_to_srgb("#dfb594")
    col_skin_shadow = hex_to_srgb("#b88868")
    col_brow_silver = hex_to_srgb("#64748b")
    col_lips = hex_to_srgb("#a16b5c")

    chest_b = skel.b("chest")
    abd_b = skel.b("abdomen")
    pelv_b = skel.b("pelvis")
    head_b = skel.b("head")
    neck_b = skel.b("neck")

    def paint_magneto(wpos, wnorm):
        bname, t_closest, _ = skel.closest_bone(wpos)

        # Chiseled mature human face framed inside the helmet opening!
        if bname == "head":
            th, rx, fy = head_b.world_to_local(wpos)
            # Exposed face window: front of head beneath brow arch and between cheek guards
            if fy > 0.014 * s and th < 0.62 and abs(rx) < 0.056 * s:
                # Stern furrowed silver-grey eyebrows beneath helmet V-peak
                if 0.50 < th < 0.56 and 0.010 * s < abs(rx) < 0.040 * s and fy > 0.052 * s:
                    return col_brow_silver
                # Stern scowling lip line
                if 0.19 < th < 0.25 and abs(rx) < 0.022 * s and fy > 0.055 * s:
                    return col_lips
                # Subtle mature orbital & cheekbone contour shading
                if 0.42 < th < 0.51 and 0.012 * s < abs(rx) < 0.036 * s and fy > 0.050 * s:
                    return lerp_rgb(col_skin, col_skin_shadow, 0.42)
                return col_skin
            # Skull covered by helmet painted deep crimson so zero flesh ever peeks through seams
            return col_crimson_deep

        if bname == "neck":
            tn, rx, fy = neck_b.world_to_local(wpos)
            if tn > 0.68 and fy > 0.015 * s and abs(rx) < 0.042 * s:
                return col_skin_shadow
            return col_crimson

        # Royal purple chest/shoulder V-harness (front V plunging to sternum + matching upper-back V)
        if bname == "chest":
            tc, rx, fy = chest_b.world_to_local(wpos)
            arx = abs(rx) / s
            v_thresh = 0.32 + arx * 2.15 if fy >= 0.0 else 0.40 + arx * 1.95
            if tc > v_thresh or tc > 0.84:
                # Subtle dark-purple trim edge
                if abs(tc - v_thresh) < 0.045:
                    return col_purple_dark
                return col_purple
            return col_crimson

        # Classic comic-book royal-purple belt & trunks
        if bname == "abdomen":
            ta, rx, fy = abd_b.world_to_local(wpos)
            if ta < 0.22:
                return col_purple_dark if ta > 0.14 else col_purple
            return col_crimson

        if bname == "pelvis":
            return col_purple

        # Royal purple shoulder-cap continuation of V-harness
        if bname in ("uarm_L", "uarm_R"):
            tu, _, _ = skel.b(bname).world_to_local(wpos)
            return col_purple if tu < 0.22 else col_crimson

        # Flared royal purple gauntlets & clawed gloves
        if bname in ("farm_L", "farm_R"):
            tf, _, _ = skel.b(bname).world_to_local(wpos)
            return col_purple if tf > 0.42 else col_crimson

        if bname in ("hand_L", "hand_R"):
            return col_purple

        # High-cut classic comic trunks onto upper thigh
        if bname in ("thigh_L", "thigh_R"):
            tt, rx, fy = skel.b(bname).world_to_local(wpos)
            cut = 0.22 - abs(rx) * 0.42
            return col_purple if tt < cut else col_crimson

        # High cuffed royal purple boots
        if bname in ("shin_L", "shin_R"):
            ts, _, _ = skel.b(bname).world_to_local(wpos)
            return col_purple if ts > 0.28 else col_crimson

        if bname in ("foot_L", "foot_R"):
            _, _, fy = skel.b(bname).world_to_local(wpos)
            return col_purple_dark if wnorm.z < -0.55 else col_purple

        return col_crimson

    paint_statue_vertex_colors(body_obj, paint_magneto, cavity_strength=0.46)

    # 3) Iconic Sweeping Classic Magneto Helmet + Fierce Glowing Mutant Eyes
    all_objs.extend(_build_magneto_helmet_and_eyes(
        head_b, s, m_crimson_metal, m_purple_metal, m_eye_glow,
    ))

    # 4) Sculpted 3D Armor Accents (V-Harness Rim, Clasps, Belt & Buckle, Gauntlet & Boot Cuffs)
    all_objs.extend(_build_magneto_armor_accents(skel, s, m_purple_armor, m_crimson_metal))

    # 5) Dramatic High-Collared Upward-Flaring Asymmetric Crimson Cape + Royal-Purple High Collar
    sh_L_cape = chest_b.point(0.84, -0.175 * s, -0.020 * s)
    sh_R_cape = chest_b.point(0.84,  0.175 * s, -0.020 * s)
    cape_obj = add_draped_cape(
        "MagnetoCape",
        sh_L_cape,
        sh_R_cape,
        m_cape_crimson,
        length=0.96,
        bottom_width_mult=2.5,
        wind_x=0.32,
        flare_back=0.40,
        folds=4.5,
        fold_depth=0.048,
        thickness=0.016,
        collar_lift=0.14,
    )
    all_objs.append(cape_obj)
    all_objs.extend(_build_magneto_high_collar(chest_b, neck_b, s, m_collar_purple, m_crimson_metal))

    # 6) Signature Hero-Tabletop Magnetic Debris Vortex Stand (z=0.0 -> boots!) + Hand Force Rings!
    all_objs.extend(_build_magneto_magnetic_vortex_and_rings(
        skel, s, m_vortex_cone, m_vortex_ribbon, m_hand_ring, m_steel,
    ))

    # Ground vortex base cleanly at z=0.0 (preserving Magneto's majestic hover above the base!)
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_magneto", all_objs, models_dir, mobile_dir, mobile_target_tris=2100)


# ---------------------------------------------------------------------------
# 2. VILLAIN VENOM — LETHAL SYMBIOTE
# ---------------------------------------------------------------------------

def _venom_spider_mask(chest, abd, wpos, s, b):
    """
    Evaluate whether `wpos` lies on Venom's iconic razor-sharp jagged PURE-WHITE Spider Emblem
    wrapping continuously across his massive pecs, traps/shoulders, ribs, and ripped back!
    Uses true isotropic torso coordinates (ux, uz in multiples of `s`) so every leg has
    uniform bold comic-book thickness horizontally, diagonally, and vertically!
    """
    tc, rx, fy = chest.world_to_local(wpos)
    ta, rx_a, fy_a = abd.world_to_local(wpos)

    # Isotropic torso coords (in multiples of `s`):
    #   uz = -0.145 (pelvis) .. 0.0 (waist) .. +0.255 (clavicle) .. +0.30 (top of massive traps!)
    #   ux = |rx| / s  (chest half-width ~ 0.23..0.28 for bulk=1.34)
    if tc >= -0.04:
        uz = tc * 0.255
        ux = abs(rx) / s
        front_or_back = fy
    else:
        uz = (ta - 1.0) * 0.145
        ux = abs(rx_a) / s
        front_or_back = fy_a

    # Keep cleanly on torso, traps & upper shoulder deltoid caps (never bleeding onto lower forearms)
    if ux > 0.285 or uz < -0.130 or uz > 0.305:
        return False

    # A) Spider Central Body (BOTH massive front pecs/abs AND ripped back!)
    if abs(front_or_back) > 0.024 * s:
        # Predatory cephalothorax diamond (uz in [0.138, 0.212])
        if 0.138 <= uz <= 0.212:
            u = (uz - 0.138) / 0.074
            hw = (0.014 + 0.036 * math.sin(u * math.pi)) * (1.0 if u < 0.76 else max(0.0, 1.0 - (u - 0.76) / 0.24))
            if ux <= hw:
                return True
            # Sharp anterior spider fang mandibles flaring up toward collarbones
            if 0.195 <= uz <= 0.228 and 0.010 <= ux <= 0.026:
                return True
        # Pinched spider waist
        if 0.120 <= uz < 0.138 and ux <= 0.019:
            return True
        # Bold jagged pointed teardrop abdomen sweeping down across lower sternum & ripped abs!
        if -0.075 <= uz < 0.120:
            u = (uz + 0.075) / 0.195
            hw = 0.062 * (math.sin(u * math.pi) ** 0.70) * (0.28 + 0.72 * (u ** 0.42))
            if ux <= hw:
                return True

    # B) 4 Pairs of Sweeping Jagged Symbiote Spider Legs (true isotropic uniform thickness!)
    # Because `ux` wraps continuously over his traps/shoulders and around his ribs/flanks,
    # the front & back spider emblems unite organically just like real WizKids Venom statues!
    leg_polylines = [
        # Pair 1: Upper Trap-Wrapping Legs — surge UP & OVER colossal traps to unite front & back!
        ([(0.026, 0.178), (0.092, 0.242), (0.142, 0.282), (0.172, 0.245)], 0.019),
        # Pair 2: Pectoral / Deltoid-Wrapping Legs — slash wide across upper pecs & over shoulders!
        ([(0.034, 0.160), (0.135, 0.198), (0.222, 0.188), (0.268, 0.125)], 0.019),
        # Pair 3: Rib / Flank-Wrapping Legs — flare outward across ribs then slash down his sides!
        ([(0.030, 0.134), (0.138, 0.140), (0.206, 0.072), (0.184, -0.035)], 0.018),
        # Pair 4: Lower Oblique-Slashing Legs — angle steeply down flanking lower ribs & abs!
        ([(0.044, 0.092), (0.118, 0.062), (0.142, -0.032), (0.104, -0.115)], 0.017),
    ]
    for pts, base_w in leg_polylines:
        n_segs = len(pts) - 1
        for si in range(n_segs):
            ax, ay = pts[si]
            bx, by = pts[si + 1]
            d, seg_t = _dist_seg_2d(ux, uz, ax, ay, bx, by)
            prog = (si + seg_t) / n_segs
            w_here = base_w * (1.0 - 0.52 * (prog ** 1.5))
            if d <= w_here:
                return True

    return False


def _build_venom_head_sculpt(head, s, m_symbiote, m_eye_white, m_maw_crimson, m_fang_white, m_tongue_crimson):
    """
    Sculpt Venom's terrifying monstrous head details directly in `head` bone local frame:
      - Snarling protruding glossy-black symbiote upper snout & lip ridge
      - Two huge curved jagged pure-white sweeping symbiote eyes (mobile_mat_type=3)
      - Wide open snarling lower mandible jaw revealing glistening dark-crimson maw (#6b0f1a)
      - 14 razor-sharp curved pure-white fangs lining upper (8) & lower (6) jaws
      - Long sinuous curling glossy crimson symbiote tongue (`add_tapered_curve_mesh`, #dc2626)
    """
    objs = []

    # 1) Snarling Upper Snout Ridge + Wide-Open Hinged Lower Mandible Jaw (joined glossy obsidian)
    bm_jaw = bmesh.new()

    # A. Prognathous snarling upper jaw / lip arch framing upper fangs
    n_u = 11
    n_v = 4
    snout_grid = []
    for iv in range(n_v):
        v = iv / (n_v - 1)  # 0 = lower jagged lip edge, 1 = merges into cheekbones/brow
        row = []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0  # -1..+1
            ang = u * math.radians(82)
            # Slight wicked sneer curl upward at outer lip corners
            sneer = 0.022 * (1.0 - abs(u)) * (1.0 - v)
            t_val = 0.30 + 0.18 * v + sneer
            rad_x = (0.064 + 0.008 * v) * s
            rad_y = (0.104 - 0.018 * v) * s
            rx = math.sin(ang) * rad_x
            fy = math.cos(ang) * rad_y + 0.012 * s
            row.append(bm_jaw.verts.new(head.point(t_val, rx, fy)))
        snout_grid.append(row)
    _bm_add_quad_grid(bm_jaw, snout_grid, closed_u=False)

    # B. Wide-Open Hinged Lower Mandible Jaw (massive roaring U-jaw pitched fiercely downward!)
    jaw_grid = []
    for iv in range(5):
        v = iv / 4.0  # 0 = upper jagged tooth-rim of lower jaw -> 1 = thick bulging monster chin underside
        row = []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0
            ang = u * math.radians(86)
            front_w = math.cos(ang)  # 1 at chin tip, 0 at jaw hinges
            # Jaw pivots from hinges at (t=0.28, fy=0.015) down & forward to roaring chin (t=-0.12, fy=0.116)!
            t_rim = 0.28 - 0.30 * (front_w ** 0.85)
            t_bot = 0.14 - 0.26 * (front_w ** 0.85)
            t_val = t_rim + (t_bot - t_rim) * v
            rad_x = (0.056 + 0.010 * math.sin(v * math.pi) - 0.014 * (v ** 2)) * s
            rad_y = (0.114 - 0.016 * (v ** 1.4)) * s
            rx = math.sin(ang) * rad_x
            fy = math.cos(ang) * rad_y + 0.008 * s
            row.append(bm_jaw.verts.new(head.point(t_val, rx, fy)))
        jaw_grid.append(row)
    _bm_add_quad_grid(bm_jaw, jaw_grid, closed_u=False)

    # Close chin bottom cleanly
    chin_center = bm_jaw.verts.new(head.point(-0.08, 0.0, 0.058 * s))
    bot_row = jaw_grid[-1]
    for iu in range(n_u - 1):
        bm_jaw.faces.new((bot_row[iu], bot_row[iu + 1], chin_center))

    objs.append(_finalize_bmesh("VenomJawAndSnout", bm_jaw, m_symbiote, smooth=True, solidify=0.013 * s))

    # 2) Glistening Dark-Crimson Maw Interior (#6b0f1a) + Upper & Lower Wet Crimson Gum Arches!
    bm_maw = bmesh.new()
    # Deep recessed throat & palate dome inside gaping mouth (leaves crisp cavernous gap behind all 14 fangs!)
    ret_maw = bmesh.ops.create_uvsphere(bm_maw, u_segments=10, v_segments=7, radius=1.0)
    maw_pos = head.point(0.18, 0.0, 0.046 * s)
    maw_xf = Matrix.Translation(maw_pos) @ head.basis.to_4x4() @ Matrix.Diagonal((0.042 * s, 0.036 * s, 0.054 * s, 1.0))
    bmesh.ops.transform(bm_maw, matrix=maw_xf, verts=ret_maw["verts"])

    # Upper & lower sculpted crimson gum arches
    upper_gum_pts = []
    lower_gum_pts = []
    for k in range(9):
        u = (k / 8.0) * 2.0 - 1.0
        ang = u * math.radians(74)
        fw = math.cos(ang)
        upper_gum_pts.append(head.point(0.295 + 0.018 * (1.0 - abs(u)), math.sin(ang) * 0.056 * s, math.cos(ang) * 0.098 * s + 0.010 * s))
        lower_gum_pts.append(head.point(0.24 - 0.25 * (fw ** 0.85), math.sin(ang) * 0.050 * s, math.cos(ang) * 0.106 * s + 0.008 * s))
    _bm_add_swept_tube(bm_maw, upper_gum_pts, 0.0095 * s, segs=6, cap_ends=True)
    _bm_add_swept_tube(bm_maw, lower_gum_pts, 0.0090 * s, segs=6, cap_ends=True)
    objs.append(_finalize_bmesh("VenomMawInterior", bm_maw, m_maw_crimson, smooth=True))

    # 3) TWO HUGE CURVED JAGGED PURE-WHITE SWEEPING SYMBIOTE EYES (`mobile_mat_type=3`)!
    bm_eyes = bmesh.new()
    for sign in (-1.0, 1.0):
        # Sweeping iconic Todd McFarlane flame-crescent eye wrapping across brow & temple!
        # 8 stations from inner bridge corner -> wide blazing arch -> jagged sweeping outer temple horn!
        eye_stations = [
            # (phi_deg, t_bot, t_top, rad_boost)
            (10.0, 0.45, 0.50, 0.006),
            (22.0, 0.44, 0.59, 0.009),
            (36.0, 0.47, 0.67, 0.010),
            (50.0, 0.52, 0.74, 0.010),
            (64.0, 0.57, 0.72, 0.008),  # jagged notch!
            (76.0, 0.63, 0.80, 0.009),  # upper jagged symbiote spike!
            (88.0, 0.70, 0.84, 0.007),
            (98.0, 0.77, 0.80, 0.004),  # razor outer tip
        ]
        eye_grid = []
        for phi_d, tb, tt, rb in eye_stations:
            phi = sign * math.radians(phi_d)
            row = []
            for iv_e, frac in enumerate([0.0, 0.5, 1.0]):
                t_e = tb + (tt - tb) * frac
                # Conform snugly over brow/cranium contour + proud outward relief so NEVER occluded!
                brow_dome = math.sin(max(0.12, min(0.95, t_e)) * math.pi)
                rx_rad = (0.068 * (0.78 + 0.26 * brow_dome) + rb) * s
                fy_rad = (0.088 * (0.80 + 0.24 * brow_dome) + rb) * s
                bulge = 0.004 * s * math.sin(frac * math.pi)
                rx_e = math.sin(phi) * (rx_rad + bulge)
                fy_e = math.cos(phi) * (fy_rad + bulge) + 0.005 * s
                row.append(bm_eyes.verts.new(head.point(t_e, rx_e, fy_e)))
            eye_grid.append(row)
        _bm_add_quad_grid(bm_eyes, eye_grid, closed_u=False)
    objs.append(_finalize_bmesh("VenomSymbioteEyes", bm_eyes, m_eye_white, smooth=True, solidify=0.008 * s))

    # 4) 14 RAZOR-SHARP CURVED PURE-WHITE FANGS (8 Upper + 6 Lower = 14 Total!)
    bm_fangs = bmesh.new()

    # 8 Upper Fangs: jagged alternating lengths with wicked long saber-canines!
    upper_fang_defs = [
        # (angle_deg, length_s, base_r_s, inward_hook)
        (-62.0, 0.036, 0.0062, 0.010),
        (-42.0, 0.056, 0.0080, 0.016),  # Left saber canine!
        (-24.0, 0.042, 0.0068, 0.012),
        ( -8.0, 0.046, 0.0070, 0.013),
        (  8.0, 0.044, 0.0070, 0.013),
        ( 24.0, 0.040, 0.0068, 0.012),
        ( 42.0, 0.058, 0.0082, 0.016),  # Right saber canine!
        ( 62.0, 0.036, 0.0062, 0.010),
    ]
    for ang_d, flen, br, hook in upper_fang_defs:
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t0 = 0.305 + 0.015 * ca
        rx0 = sa * 0.055 * s
        fy0 = ca * 0.099 * s + 0.010 * s
        p0 = head.point(t0, rx0, fy0)
        p1 = head.point(t0 - flen * 0.48 / 0.16, rx0 * 0.96, fy0 + 0.005 * s * ca)
        p2 = head.point(t0 - flen / 0.16, rx0 * 0.86, fy0 - hook * s * ca)
        _bm_add_swept_tube(bm_fangs, [p0, p1, p2], [br * s, br * 0.58 * s, 0.0012 * s], segs=5, cap_ends=True)

    # 6 Lower Fangs: erupting viciously upward & curving inward from the roaring mandible!
    lower_fang_defs = [
        (-52.0, 0.038, 0.0064, 0.010),
        (-32.0, 0.052, 0.0078, 0.014),  # Left lower canine!
        (-12.0, 0.038, 0.0065, 0.011),
        ( 12.0, 0.040, 0.0065, 0.011),
        ( 32.0, 0.054, 0.0078, 0.014),  # Right lower canine!
        ( 52.0, 0.036, 0.0062, 0.010),
    ]
    for ang_d, flen, br, hook in lower_fang_defs:
        ang = math.radians(ang_d)
        ca, sa = math.cos(ang), math.sin(ang)
        t0 = 0.24 - 0.25 * (ca ** 0.85)
        rx0 = sa * 0.049 * s
        fy0 = ca * 0.106 * s + 0.008 * s
        p0 = head.point(t0, rx0, fy0)
        p1 = head.point(t0 + flen * 0.50 / 0.16, rx0 * 0.96, fy0 + 0.006 * s * ca)
        p2 = head.point(t0 + flen / 0.16, rx0 * 0.85, fy0 - hook * s * ca)
        _bm_add_swept_tube(bm_fangs, [p0, p1, p2], [br * s, br * 0.56 * s, 0.0012 * s], segs=5, cap_ends=True)

    objs.append(_finalize_bmesh("VenomFangs", bm_fangs, m_fang_white, smooth=True))

    # 5) LONG SINUOUS CURLING GLOSSY CRIMSON SYMBIOTE TONGUE (`add_tapered_curve_mesh`, #dc2626)!
    # Bursts from deep inside throat, arches out past fangs, whips dramatically sideways-right & curls up!
    tongue_local = [
        # (t_head, rx_s, fy_s, radius_s)
        (0.18,  0.000, 0.042, 0.024),
        (0.15,  0.004, 0.082, 0.022),
        (0.10,  0.016, 0.124, 0.020),
        (0.02,  0.036, 0.165, 0.018),
        (-0.08, 0.062, 0.200, 0.016),
        (-0.18, 0.088, 0.226, 0.014),
        (-0.24, 0.112, 0.240, 0.012),
        (-0.22, 0.128, 0.246, 0.010),
        (-0.12, 0.130, 0.248, 0.008),
        (0.02,  0.116, 0.252, 0.006),
        (0.14,  0.094, 0.260, 0.004),
        (0.22,  0.078, 0.272, 0.0022),
    ]
    tongue_pts = [head.point(t_h, rx_s * s, fy_s * s) for (t_h, rx_s, fy_s, _) in tongue_local]
    tongue_rads = [r_s * s for (_, _, _, r_s) in tongue_local]
    objs.append(add_tapered_curve_mesh(
        "VenomCrimsonTongue", tongue_pts, tongue_rads, m_tongue_crimson, segs=8, cap_ends=True,
    ))

    return objs


def _build_venom_tendrils_and_asphalt_base(skel, s, m_symbiote, m_asphalt, m_concrete):
    """
    Build Venom's iconic Hero-Tabletop diorama stand & writhing symbiote energy:
      - Shattered cracked asphalt & upturned concrete rubble directly beneath his stomping boots
      - Glossy wet black symbiote ooze puddle seeping out through the fractured pavement
      - 6 sinuous writhing glossy-black symbiote tendrils (`add_tapered_curve_mesh`):
          * 2 colossal whips erupting upward off his hunched traps/shoulders
          * 2 wide dynamic whips curling off his back/flanks
          * 2 writhing base tendrils swirling up out of the cracked asphalt around his feet!
    """
    objs = []
    chest = skel.b("chest")
    abd = skel.b("abdomen")
    foot_L = skel.b("foot_L")
    foot_R = skel.b("foot_R")
    shin_L = skel.b("shin_L")
    shin_R = skel.b("shin_R")

    # Compute exact foot elevation BEFORE grounding so cracked asphalt grips BOTH planted soles!
    fL_mid = foot_L.point(0.55, 0.0, 0.0)
    fR_mid = foot_R.point(0.55, 0.0, 0.0)
    min_foot_z = min(foot_L.end.z, foot_R.end.z, foot_L.start.z - 0.04, foot_R.start.z - 0.04)
    base_z = min_foot_z - 0.052  # Flat underside of cracked asphalt diorama pad

    # A) Shattered Cracked Asphalt + Upturned Concrete Curb Diorama Base (centered under feet, r <= 0.37)
    # Main fractured asphalt roadbed slabs directly under left lunging foot & right pouncing foot
    objs.append(add_sculpted_rock_mound(
        "VenomAsphaltMain_L",
        (fL_mid.x + 0.04, fL_mid.y + 0.04, base_z),
        (0.24, 0.22, 0.088),
        m_asphalt,
        seed=11,
    ))
    objs.append(add_sculpted_rock_mound(
        "VenomAsphaltMain_R",
        (fR_mid.x - 0.06, fR_mid.y - 0.03, base_z),
        (0.23, 0.21, 0.092),
        m_asphalt,
        seed=23,
    ))
    # Central fractured concrete street core bridging both feet
    objs.append(add_sculpted_rock_mound(
        "VenomConcreteCenter",
        (0.02, -0.04, base_z),
        (0.25, 0.22, 0.072),
        m_concrete,
        seed=37,
    ))

    # Jagged upturned cracked asphalt plates exploding outward from Venom's stomp impact!
    crack_plates = [
        ("VenomAsphaltShard_0", (-0.28, -0.26, base_z + 0.070), (0.14, 0.11, 0.032), (24, -18, 32), m_asphalt),
        ("VenomAsphaltShard_1", ( 0.24, -0.24, base_z + 0.066), (0.15, 0.10, 0.030), (20,  22, -26), m_asphalt),
        ("VenomAsphaltShard_2", ( 0.04,  0.26, base_z + 0.078), (0.18, 0.12, 0.036), (-26, -12, 14), m_concrete),
        ("VenomAsphaltShard_3", (-0.30,  0.14, base_z + 0.068), (0.13, 0.11, 0.030), (-18,  26, 48), m_asphalt),
    ]
    for cname, cloc, csz, crot, cmat in crack_plates:
        objs.append(add_faceted_box(cname, cloc, csz, rot_deg(*crot), cmat, bevel=0.006, smooth=False))

    # Glossy wet obsidian symbiote ooze pool seeping across the cracked asphalt cracks!
    objs.append(add_sculpted_rock_mound(
        "VenomSymbiotePool",
        (0.01, -0.05, base_z + 0.032),
        (0.29, 0.26, 0.048),
        m_symbiote,
        seed=53,
    ))

    # B) 6 SINUOUS WRITHING GLOSSY-BLACK SYMBIOTE TENDRILS (`add_tapered_curve_mesh`)!
    # Tendrils 0 & 1: Massive whips erupting upward off his hunched shoulders/traps!
    sh_top_L = chest.point(0.86, -0.15 * s, -0.07 * s)
    sh_top_R = chest.point(0.86,  0.15 * s, -0.07 * s)
    back_L = chest.point(0.48, -0.17 * s, -0.11 * s)
    back_R = chest.point(0.48,  0.17 * s, -0.11 * s)

    tendril_specs = [
        # 0: Left upper trap towering S-whip arching high over hunched left shoulder!
        (
            "VenomTendril_ShoulderL",
            [
                sh_top_L,
                sh_top_L + Vector((-0.11,  0.07, 0.14)),
                sh_top_L + Vector((-0.24,  0.11, 0.30)),
                sh_top_L + Vector((-0.34,  0.03, 0.44)),
                sh_top_L + Vector((-0.28, -0.10, 0.52)),
                sh_top_L + Vector((-0.16, -0.18, 0.47)),
                sh_top_L + Vector((-0.09, -0.22, 0.51)),
            ],
            [0.026, 0.023, 0.019, 0.015, 0.011, 0.0065, 0.0025],
        ),
        # 1: Right upper trap savage leaping whip arcing upward & forward!
        (
            "VenomTendril_ShoulderR",
            [
                sh_top_R,
                sh_top_R + Vector((0.12,  0.08, 0.16)),
                sh_top_R + Vector((0.26,  0.09, 0.32)),
                sh_top_R + Vector((0.36, -0.02, 0.45)),
                sh_top_R + Vector((0.32, -0.14, 0.54)),
                sh_top_R + Vector((0.20, -0.22, 0.50)),
                sh_top_R + Vector((0.14, -0.28, 0.54)),
            ],
            [0.026, 0.022, 0.018, 0.014, 0.010, 0.006, 0.0025],
        ),
        # 2: Left mid-back / lat coiling whip lashing wide outward-back!
        (
            "VenomTendril_BackL",
            [
                back_L,
                back_L + Vector((-0.14,  0.12, 0.05)),
                back_L + Vector((-0.28,  0.22, 0.16)),
                back_L + Vector((-0.38,  0.16, 0.28)),
                back_L + Vector((-0.44,  0.02, 0.24)),
                back_L + Vector((-0.40, -0.10, 0.30)),
            ],
            [0.023, 0.020, 0.016, 0.012, 0.0075, 0.0025],
        ),
        # 3: Right mid-back / flank whip curling dynamically behind coiled right hip/shoulder!
        (
            "VenomTendril_BackR",
            [
                back_R,
                back_R + Vector((0.14,  0.14, 0.04)),
                back_R + Vector((0.28,  0.24, 0.14)),
                back_R + Vector((0.40,  0.18, 0.24)),
                back_R + Vector((0.44,  0.04, 0.21)),
                back_R + Vector((0.39, -0.08, 0.27)),
            ],
            [0.023, 0.019, 0.015, 0.011, 0.007, 0.0025],
        ),
        # 4: Base tendril swirling up out of cracked asphalt around lunging LEFT foot & calf!
        (
            "VenomTendril_BaseL",
            [
                Vector((fL_mid.x + 0.08, fL_mid.y + 0.06, base_z + 0.03)),
                Vector((fL_mid.x - 0.12, fL_mid.y - 0.02, base_z + 0.08)),
                Vector((shin_L.point(0.75).x - 0.14, shin_L.point(0.75).y - 0.10, base_z + 0.18)),
                Vector((shin_L.point(0.45).x - 0.16, shin_L.point(0.45).y + 0.04, base_z + 0.30)),
                Vector((shin_L.point(0.30).x - 0.22, shin_L.point(0.30).y + 0.14, base_z + 0.42)),
                Vector((shin_L.point(0.25).x - 0.18, shin_L.point(0.25).y + 0.04, base_z + 0.50)),
            ],
            [0.024, 0.020, 0.016, 0.012, 0.0075, 0.0025],
        ),
        # 5: Base tendril oozing out of shattered pavement curling around coiled RIGHT foot & leg!
        (
            "VenomTendril_BaseR",
            [
                Vector((fR_mid.x - 0.08, fR_mid.y - 0.06, base_z + 0.03)),
                Vector((fR_mid.x + 0.10, fR_mid.y + 0.04, base_z + 0.09)),
                Vector((shin_R.point(0.70).x + 0.15, shin_R.point(0.70).y + 0.10, base_z + 0.19)),
                Vector((shin_R.point(0.40).x + 0.16, shin_R.point(0.40).y - 0.04, base_z + 0.32)),
                Vector((shin_R.point(0.25).x + 0.22, shin_R.point(0.25).y - 0.14, base_z + 0.44)),
                Vector((shin_R.point(0.20).x + 0.18, shin_R.point(0.20).y - 0.22, base_z + 0.51)),
            ],
            [0.024, 0.020, 0.016, 0.012, 0.0075, 0.0025],
        ),
    ]

    for tname, tpts, trads in tendril_specs:
        objs.append(add_tapered_curve_mesh(tname, tpts, trads, m_symbiote, segs=7, cap_ends=True))

    return objs


def build_villain_venom(models_dir, mobile_dir):
    """
    Build & dual-export VENOM (Lethal Symbiote) — WizKids Hero-Tabletop collectible sculpt:
      - Hulking hyper-muscular 8.0-head monster (scale=1.12, bulk=1.34, musculature=1.38, lean=1.10)
      - Savage asymmetric lunging predatory crouch over shattered cracked asphalt + symbiote base
      - Seamless voxel-remeshed wet-glossy obsidian musculature with deep blue-black cavity wash
      - Razor-sharp jagged PURE-WHITE Venom Spider painted directly across chest, traps & ripped back,
        plus crisp pure-white square dorsal patches on the backs of both massive clawed hands
      - Terrifying sculpted head: huge curved jagged pure-white sweeping eyes, wide-open snarling
        mandible jaw, glistening dark-crimson maw, 14 curved white fangs & long curling crimson tongue
      - 6 sinuous writhing glossy-black symbiote tendrils whipping off shoulders & base pavement!
    """
    clear_scene()
    all_objs = []

    # Hulking hyper-muscular predatory symbiote pose (grounded solidly inside Hero-Tabletop base!)
    pose = {
        "pelvis_offset": (-0.02, -0.03, -0.17),
        "pelvis_rot": (18, -6, 18),
        "spine_rot": (20, 6, -12),
        "chest_rot": (18, 4, -14),
        "neck_rot": (-20, 0, 0),          # Cranes thick bull-neck up so snarling jaw faces straight ahead!
        "head_rot": (-32, -8, 12),
        # Savage slashing right claw lunging forward; left claw coiled low & wide!
        "shoulder_R": (-86, -24, 14),
        "elbow_R": 34,
        "elbow_twist_R": -16,
        "shoulder_L": (-26, 36, -24),
        "elbow_L": 58,
        "elbow_twist_L": 18,
        # Wide lunging predator legs (left lunged forward, right coiled back at matching ground height!)
        "hip_L": (-62, 18, -12),
        "knee_L": 74,
        "ankle_L": (-22, 0, 0),
        "hip_R": (-24, -18, 12),
        "knee_R": 46,
        "ankle_R": (-18, 0, 0),
    }
    s = 1.12
    b = 1.34
    skel = HeroSkeleton(scale=s, bulk=b, pose=pose)

    # PBR Materials (Wet Glossy Symbiote + Razor-Sharp White Eyes/Fangs + Wet Crimson Maw/Tongue!)
    m_venom_body = make_pbr_mat(
        "VenomSymbioteBody", "#0c0f18", metallic=0.14, roughness=0.14, coat=0.88, coat_roughness=0.08,
        use_vertex_color=True, mobile_mat_type=2,
    )
    m_symbiote_gloss = make_pbr_mat(
        "VenomSymbioteGloss", "#0c0f18", metallic=0.14, roughness=0.14, coat=0.88, coat_roughness=0.08,
        mobile_mat_type=2,
    )
    m_eye_white = make_pbr_mat(
        "VenomEyeWhite", "#f8fafc", metallic=0.0, roughness=0.16, coat=0.75,
        emission_hex="#f1f5f9", emission_strength=0.55, mobile_mat_type=3,
    )
    m_maw_crimson = make_pbr_mat(
        "VenomMawCrimson", "#6b0f1a", metallic=0.04, roughness=0.12, coat=0.94, coat_roughness=0.06,
        mobile_mat_type=2,
    )
    m_fang_white = make_pbr_mat(
        "VenomFangWhite", "#f8fafc", metallic=0.04, roughness=0.16, coat=0.82,
        mobile_mat_type=2,
    )
    m_tongue_crimson = make_pbr_mat(
        "VenomTongueCrimson", "#dc2626", metallic=0.05, roughness=0.10, coat=0.96, coat_roughness=0.05,
        mobile_mat_type=2,
    )
    m_asphalt = make_pbr_mat(
        "VenomCrackedAsphalt", "#252a34", metallic=0.04, roughness=0.84, coat=0.04,
        mobile_mat_type=0,
    )
    m_concrete = make_pbr_mat(
        "VenomBrokenConcrete", "#47505e", metallic=0.02, roughness=0.88, coat=0.02,
        mobile_mat_type=0,
    )

    # 1) Seamless Voxel-Remeshed Hyper-Muscular Wet-Glossy Symbiote Body
    body_obj = build_anatomical_statue(
        "VenomBody",
        skel,
        cfg={
            "musculature": 1.38,
            "lean": 1.10,
            "include_head": True,
            "include_boots": True,
            "voxel_size": 0.0070,
            "smooth_iters": 5,
            "decimate_ratio": 0.34,
            "hands": {"L": "claw", "R": "claw"},
        },
        mat=m_venom_body,
    )
    all_objs.append(body_obj)

    # 2) Paint Razor-Sharp PURE-WHITE Venom Spider Emblem + Dorsal Hand Patches + Deep Blue-Black Wash!
    col_obsidian = hex_to_srgb("#0c0f18")
    col_blue_sheen = hex_to_srgb("#1b2742")
    col_maw_dark = hex_to_srgb("#4a0812")
    # Slightly over-bright pure white (#f8fafc boosted) so spider & hand patches remain razor-white
    # even across shaded downward-facing hunched pectorals while keeping subtle anatomical depth!
    col_spider_white = (1.18, 1.20, 1.24)

    chest_b = skel.b("chest")
    abd_b = skel.b("abdomen")
    head_b = skel.b("head")
    hand_L = skel.b("hand_L")
    hand_R = skel.b("hand_R")

    def paint_venom(wpos, wnorm):
        bname, _, _ = skel.closest_bone(wpos)

        # Crisp PURE-WHITE square dorsal patches on the backs of BOTH huge clawed hands!
        # (In HeroSkeleton hand frame, palm/finger-curl is +fy and dorsal back of hand is -fy!)
        if bname in ("hand_L", "hand_R"):
            hb = hand_L if bname == "hand_L" else hand_R
            th, rx, fy = hb.world_to_local(wpos)
            if 0.14 <= th <= 0.58 and abs(rx) <= 0.029 * b * s and fy < -0.004 * s:
                return col_spider_white

        # Dark crimson recessed mouth cavity behind sculpted fangs & jaw
        if bname == "head":
            th, rx, fy = head_b.world_to_local(wpos)
            if th < 0.36 and fy > 0.032 * s and abs(rx) < 0.048 * s:
                return col_maw_dark

        # Razor-sharp jagged PURE-WHITE Venom Spider wrapping chest, traps/shoulders & ripped back!
        if bname in ("chest", "abdomen", "neck", "uarm_L", "uarm_R"):
            if _venom_spider_mask(chest_b, abd_b, wpos, s, b):
                return col_spider_white

        # Wet obsidian-black symbiote skin with rich midnight blue-black specular ridge highlight!
        ridge = max(0.0, wnorm.z * 0.65 - wnorm.y * 0.35)
        return lerp_rgb(col_obsidian, col_blue_sheen, 0.55 * ridge)

    paint_statue_vertex_colors(body_obj, paint_venom, cavity_strength=0.58)

    # 3) Terrifying Sculpted Venom Head: Sweeping Jagged Eyes, Gaping Maw, 14 Fangs & Curling Tongue!
    all_objs.extend(_build_venom_head_sculpt(
        head_b, s, m_symbiote_gloss, m_eye_white, m_maw_crimson, m_fang_white, m_tongue_crimson,
    ))

    # 4) Shattered Cracked Asphalt Base + Symbiote Puddle + 6 Sinuous Writhing Symbiote Tendrils!
    all_objs.extend(_build_venom_tendrils_and_asphalt_base(
        skel, s, m_symbiote_gloss, m_asphalt, m_concrete,
    ))

    # Ground shattered asphalt base cleanly at z=0.0 and dual-export desktop .glb + mobile WebGL2 JSON!
    ground_scene_objects(all_objs, target_min_z=0.0)
    export_hero_dual("villain_venom", all_objs, models_dir, mobile_dir, mobile_target_tris=2100)
