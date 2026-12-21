"""
HERO-TABLETOP — Studio Heroes Group 10 (Iconic Powerhouses, Blender 5.2.1):
  1. hero_silver_surfer  (Heroic — Sleek Chrome Herald of Galactus, Dynamic Surfer Crouch, Chrome Surfboard & Translucent Cosmic Wave)
  2. hero_captain_marvel (Female Heroic — Carol Danvers Kree Flight Suit, 8-Point Hala Starburst, Flowing Waist Sash, Solar Photon Flight Plume)
  3. hero_black_panther  (Heroic — Matte-Obsidian Vibranium Weave Suit, Cat Ears, 7-Claw Silver Necklace, Fingertip Claws, Wakandan Vibranium Rock)
  4. hero_deadpool       (Athletic — Smooth Crimson/Black Merc Mask, Asymmetrical Comic Eyes, Cross-Harness, Pouches, Back Scabbards & Twin Katanas)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

_BLENDER_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_BLENDER_DIR)
if _BLENDER_DIR not in sys.path:
    sys.path.insert(0, _BLENDER_DIR)

from sculpt_core import (
    add_faceted_box,
    add_faceted_cylinder,
    apply_modifiers,
    export_hero_dual,
    ground_scene_objects,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)
from studio_hero_engine import (
    FINGER_SETS,
    FS_EARS,
    FS_EYELIDS,
    FS_FOOT_L_BASE,
    FS_FOOT_R_BASE,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
    FS_TOES_L,
    FS_TOES_R,
    StudioHero,
    add_sphere_part,
    build_sculpted_hair_shell,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting & Geometric Helpers
# ---------------------------------------------------------------------------

def _make_bmesh_obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def _set_bsdf_roughness(mat, roughness, coat=None):
    """Fine-tune metallic chrome Principled BSDF roughness/coat when mirror-chrome finish is desired."""
    if not mat or not mat.node_tree:
        return
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = float(roughness)
        if coat is not None and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = float(coat)


def _clamp_obj_min_z(obj, min_z):
    """Ensure decorative wave/plume geometry never protrudes below the plinth base."""
    for v in obj.data.vertices:
        if v.co.z < min_z:
            v.co.z = min_z
    obj.data.update()
    return obj


def _catmull_rom(pts, samples_per_seg=5):
    pts = [Vector(p) for p in pts]
    if len(pts) < 2:
        return pts
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n = samples_per_seg if i < len(ext) - 3 else samples_per_seg + 1
        for s in range(n):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(p)
    return out


def _interp_list(vals, n_out):
    if len(vals) == 1 or n_out <= 1:
        return [vals[0]] * n_out
    out = []
    for i in range(n_out):
        u = i / float(n_out - 1) * (len(vals) - 1)
        i0 = min(len(vals) - 2, int(math.floor(u)))
        f = u - i0
        out.append(vals[i0] * (1.0 - f) + vals[i0 + 1] * f)
    return out


def _build_spline_tube(
    name,
    ctrl_pts,
    ctrl_rads,
    mat,
    segs=12,
    samples_per_seg=4,
    aspect=(1.0, 1.0),
    twist_turns=0.0,
    cap_start=True,
    cap_end=True,
    wave_amp=0.0,
    wave_freq=3.0,
    min_z_clamp=None,
):
    """Smooth multi-station organic ribbon/plume tube along a Catmull-Rom curve."""
    pts = _catmull_rom(ctrl_pts, samples_per_seg=samples_per_seg)
    rads = _interp_list(ctrl_rads, len(pts))
    bm = bmesh.new()
    rings = []
    prev_ax = None
    for idx, (pt, rad) in enumerate(zip(pts, rads)):
        if idx == 0:
            tdir = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            tdir = (pts[-1] - pts[-2]).normalized()
        else:
            tdir = (pts[idx + 1] - pts[idx - 1]).normalized()
        if tdir.length < 1e-6:
            tdir = Vector((0, 0, 1))

        if prev_ax is None:
            ref = Vector((0, 1, 0)) if abs(tdir.y) < 0.85 else Vector((1, 0, 0))
            ax = ref.cross(tdir).normalized()
        else:
            ax = prev_ax - tdir * prev_ax.dot(tdir)
            if ax.length < 1e-4:
                ref = Vector((0, 1, 0)) if abs(tdir.y) < 0.85 else Vector((1, 0, 0))
                ax = ref.cross(tdir)
            ax.normalize()
        prev_ax = ax
        ay = tdir.cross(ax).normalized()

        u = idx / float(max(1, len(pts) - 1))
        tw = twist_turns * 2.0 * math.pi * u
        ct, st = math.cos(tw), math.sin(tw)
        ax_r = ax * ct + ay * st
        ay_r = -ax * st + ay * ct

        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            r_mod = 1.0
            if wave_amp > 1e-5:
                r_mod += wave_amp * math.sin(u * math.pi * wave_freq * 2.0 + a * 2.0)
            v = pt + (ax_r * (ca * aspect[0]) + ay_r * (sa * aspect[1])) * (rad * r_mod)
            if min_z_clamp is not None and v.z < min_z_clamp:
                v.z = min_z_clamp
            ring.append(bm.verts.new(v))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))

    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        tip_dir = (pts[-1] - pts[-2]).normalized()
        tip_p = pts[-1] + tip_dir * (rads[-1] * 0.85)
        if min_z_clamp is not None and tip_p.z < min_z_clamp:
            tip_p.z = min_z_clamp
        tip_v = bm.verts.new(tip_p)
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((rings[-1][k], rings[-1][nk], tip_v))

    return _make_bmesh_obj(name, bm, mat, smooth=True)


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=32, arc_frac=1.0, wave_amp=0.0):
    bm = bmesh.new()
    n = max(8, int(round(segs * arc_frac)))
    closed = arc_frac >= 0.995
    rings = []
    for i in range(n + (0 if closed else 1)):
        t = i / float(segs)
        ang = 2.0 * math.pi * t
        ca, sa = math.cos(ang), math.sin(ang)
        z_w = math.sin(ang * 3.0) * wave_amp
        rad_dir = Vector((ca, sa, 0.0))
        c_pt = Vector((ca * radius, sa * radius, z_w))
        taper = 1.0 if closed else (math.sin((i / float(n)) * math.pi) ** 0.45)
        hw = band_w * 0.5 * taper
        ht = band_t * 0.5 * taper
        p0 = c_pt - rad_dir * hw + Vector((0, 0, -ht))
        p1 = c_pt + rad_dir * hw + Vector((0, 0, -ht))
        p2 = c_pt + rad_dir * hw + Vector((0, 0,  ht))
        p3 = c_pt - rad_dir * hw + Vector((0, 0,  ht))
        rings.append([bm.verts.new(Vector(center) + (rot_mat @ p)) for p in (p0, p1, p2, p3)])
    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        ra = rings[i]
        rb = rings[(i + 1) % len(rings)]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return _make_bmesh_obj(name, bm, mat, smooth=True)


def _flatten_mask_lips(hero):
    """Gently flatten protruding outer lip ridge into a taut cloth/Vibranium mask (keeps mouth seam closed!)."""
    hs = hero.total_scale
    dz = hero.z_shift_head
    bm = bmesh.new()
    bm.from_mesh(hero.body.data)
    bm.verts.ensure_lookup_table()
    lip_pts = [bm.verts[vi].co for vi in range(len(bm.verts)) if (hero.vert_fs[vi] & FS_LIPS)]
    if lip_pts:
        lip_min_y = min(p.y for p in lip_pts)
        for vi in range(len(bm.verts)):
            v = bm.verts[vi]
            rc = hero.rest_coords[vi]
            if (hero.vert_fs[vi] & FS_HEAD_ALL) and (v.co.y < lip_min_y + 0.013 * hs):
                wx = math.exp(-(rc.x / 0.028) ** 2)
                wz = math.exp(-(((rc.z - dz) - 1.508) / 0.015) ** 2)
                w = wx * wz
                if w > 0.05:
                    v.co.y += 0.0054 * hs * w
        outer_mouth_vs = [
            bm.verts[vi] for vi in range(len(bm.verts))
            if (hero.vert_fs[vi] & FS_HEAD_ALL)
            and abs(hero.rest_coords[vi].x) < 0.038
            and 1.480 < (hero.rest_coords[vi].z - dz) < 1.532
            and bm.verts[vi].co.y < lip_min_y + 0.011 * hs
        ]
        if outer_mouth_vs:
            for _ in range(7):
                bmesh.ops.smooth_vert(bm, verts=outer_mouth_vs, factor=0.48, use_axis_x=False, use_axis_y=True, use_axis_z=False)
    bm.normal_update()
    bm.to_mesh(hero.body.data)
    bm.free()
    hero.body.data.update()


def _add_diorama_disc(name, radius, height, mat, center_xy=(0.0, 0.0), segs=24, z_base=0.0, bevel=0.008):
    return add_faceted_cylinder(
        name,
        Vector((center_xy[0], center_xy[1], z_base + height * 0.5)),
        radius * 1.03,
        radius,
        height,
        None,
        mat,
        segs=segs,
        bevel=bevel,
        smooth=False,
    )


def _add_layered_rock_plinth(name, radius, height, mat_main, center_xy=(0.0, 0.0), segs=12, z_base=0.0):
    bm = bmesh.new()
    ox, oy = center_xy
    bot_r, top_r = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        jag = 1.0 + 0.055 * math.sin(ang * 3.0 + 0.6) + 0.032 * math.cos(ang * 5.0 - 0.5)
        r_b = radius * 1.04 * jag
        r_t = radius * 0.96 * jag
        bot_r.append(bm.verts.new(Vector((ox + math.cos(ang) * r_b, oy + math.sin(ang) * r_b, z_base))))
        top_r.append(bm.verts.new(Vector((ox + math.cos(ang) * r_t, oy + math.sin(ang) * r_t, z_base + height))))
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((bot_r[k], bot_r[nk], top_r[nk], top_r[k]))
    bm.faces.new(list(reversed(bot_r)))
    bm.faces.new(top_r)

    for idx in range(7):
        ang = idx * (2.0 * math.pi / 7.0) + 0.30
        sr = radius * 0.87
        cx, cy = ox + math.cos(ang) * sr, oy + math.sin(ang) * sr
        ret = bmesh.ops.create_cube(bm, size=1.0)
        sx = 0.078 + 0.022 * (idx % 2)
        sy = 0.056 + 0.016 * ((idx + 1) % 2)
        sz = height * (0.72 + 0.24 * (idx % 2))
        mat4 = (
            Matrix.Translation(Vector((cx, cy, z_base + sz * 0.48)))
            @ Matrix.Rotation(ang + 0.35, 4, 'Z')
            @ Matrix.Rotation(0.14, 4, 'X')
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        bmesh.ops.transform(bm, matrix=mat4, verts=ret["verts"])

    return _make_bmesh_obj(name, bm, mat_main, smooth=False)


def _measure_body_fs_bounds(hero, fs_set):
    pts = [
        v.co.copy()
        for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & fs_set)
    ]
    if not pts:
        return {"min": Vector(), "max": Vector(), "center": Vector(), "pts": []}
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = sum(pts, Vector()) / len(pts)
    return {"min": mn, "max": mx, "center": ctr, "pts": pts}


def _star8_mask(px, py, r_card, r_diag, r_inner):
    """Exact razor-sharp 8-pointed Hala starburst (Captain Marvel):
    4 longer cardinal points (N/S/E/W) + 4 slightly sleeker diagonal points!"""
    ang = np.arctan2(py, px)
    r = np.hypot(px, py)
    sec_w = math.pi / 8.0
    ang_pos = np.mod(ang + 2.0 * math.pi, 2.0 * math.pi)
    sec_idx = np.floor(ang_pos / sec_w).astype(np.int32)
    rad_lut = np.array([
        r_card if (k % 4 == 0) else (r_diag if (k % 4 == 2) else r_inner)
        for k in range(17)
    ], dtype=np.float32)
    r0 = rad_lut[sec_idx]
    r1 = rad_lut[sec_idx + 1]
    a0 = sec_idx * sec_w
    a1 = (sec_idx + 1) * sec_w
    x0, y0 = r0 * np.cos(a0), r0 * np.sin(a0)
    x1, y1 = r1 * np.cos(a1), r1 * np.sin(a1)
    cross = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)
    return (cross >= 0.0) & (r <= max(r_card, r_diag) * 1.02)


def _print_export_stats(hero_id, objs):
    v_tot = sum(len(o.data.vertices) for o in objs if o.type == 'MESH')
    t_tot = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in objs if o.type == 'MESH')
    print(f"[DESKTOP STATS] {hero_id}: {v_tot} verts, {t_tot} tris across {len([o for o in objs if o.type == 'MESH'])} meshes")


# ===========================================================================
# 1. SILVER SURFER — Herald of Galactus (Heroic, height_mult=1.02)
# ===========================================================================

def _build_chrome_surfboard(name, sole_l_pts, sole_r_pts, mat_chrome):
    """Sculpt a sleek aerodynamic tapered metallic chrome surfboard whose upper deck passes
    100% FLUSH beneath BOTH posed chrome soles (tilted ~11-12 deg nose-up, ZERO floating/clipping!)."""
    l_sorted = sorted(sole_l_pts, key=lambda p: p.z)[:max(8, len(sole_l_pts) // 5)]
    r_sorted = sorted(sole_r_pts, key=lambda p: p.z)[:max(8, len(sole_r_pts) // 5)]
    cL = sum(l_sorted, Vector()) / len(l_sorted)
    cR = sum(r_sorted, Vector()) / len(r_sorted)
    # Use 10th-percentile lowest vertex under each foot for exact flush sole contact
    zL = sorted(p.z for p in sole_l_pts)[max(0, len(sole_l_pts) // 18)]
    zR = sorted(p.z for p in sole_r_pts)[max(0, len(sole_r_pts) // 18)]
    pL = Vector((cL.x, cL.y, zL))
    pR = Vector((cR.x, cR.y, zR))

    # Board coordinate frame: +fwd points from rear foot toward lead foot (tilted upward ~11 deg toward nose!)
    span_vec = pL - pR
    fwd_dir = span_vec.normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    lat_dir = fwd_dir.cross(world_up).normalized()
    up_dir = lat_dir.cross(fwd_dir).normalized()

    board_mid = pR.lerp(pL, 0.50)
    half_len_fwd = 0.62
    half_len_back = 0.50
    max_half_w = 0.178
    deck_thick = 0.032

    # Seat top surface flush against BOTH lowest sole patches (+0.002 tiny contact lock -> ZERO air gap!)
    all_sole = l_sorted + r_sorted
    min_h_above_mid = min((p - board_mid).dot(up_dir) for p in all_sole)
    deck_origin = board_mid + up_dir * (min_h_above_mid + 0.002)

    bm = bmesh.new()
    u_vals = [0.00, 0.04, 0.10, 0.18, 0.27, 0.36, 0.45, 0.54, 0.63, 0.72, 0.80, 0.87, 0.93, 0.97, 1.00]
    segs = 20
    rings = []

    for ui, u in enumerate(u_vals):
        s_along = -half_len_back + (half_len_back + half_len_fwd) * u
        w_env = math.sin(u * math.pi) ** 0.58 * (0.94 + 0.12 * math.sin(u * math.pi * 1.15))
        hw = max(0.003, max_half_w * w_env)
        th = max(0.005, deck_thick * (0.38 + 0.62 * (math.sin(u * math.pi) ** 0.48)))

        # Subtle upward nose rocker strictly FORWARD of front foot (s_along > 0.25)
        rocker = 0.0
        if s_along > 0.25:
            rt = (s_along - 0.25) / max(0.05, half_len_fwd - 0.25)
            rocker = 0.042 * (rt ** 2.0)
        elif s_along < -0.25:
            rt = (-0.25 - s_along) / max(0.05, half_len_back - 0.25)
            rocker = 0.014 * (rt ** 2.0)

        c_pt = deck_origin + fwd_dir * s_along + up_dir * rocker

        if ui == 0 or ui == len(u_vals) - 1:
            tip_off = -0.014 if ui == 0 else 0.018
            rings.append([bm.verts.new(c_pt + fwd_dir * tip_off - up_dir * (th * 0.35))])
            continue

        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            if sa >= 0.0:
                z_loc = 0.003 * (sa ** 0.75) - 0.003 * (1.0 - sa)
            else:
                z_loc = -th * ((-sa) ** 0.72) - 0.003
            pt = c_pt + lat_dir * (ca * hw) + up_dir * z_loc
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    tail_v = rings[0][0]
    first_r = rings[1]
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((tail_v, first_r[nk], first_r[k]))
    for ri in range(1, len(rings) - 2):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    nose_v = rings[-1][0]
    last_r = rings[-2]
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((last_r[k], last_r[nk], nose_v))

    board_obj = _make_bmesh_obj(name, bm, mat_chrome, smooth=True)
    return board_obj, {
        "origin": deck_origin,
        "fwd": fwd_dir,
        "lat": lat_dir,
        "up": up_dir,
        "pL": pL,
        "pR": pR,
        "deck_thick": deck_thick,
    }


def _build_cosmic_wave_sheet(name, b_info, plinth_c, plinth_h, mat_wave):
    """Build ONE sweeping, continuous C-curved translucent ocean-crest cosmic wave rising cleanly
    from the starry plinth to cradle the chrome surfboard belly (ZERO zig-zag folds, ZERO deck poke-through!)."""
    b_orig = b_info["origin"]
    b_fwd = b_info["fwd"]
    b_lat = b_info["lat"]
    b_up = b_info["up"]
    belly_off = -b_up * (b_info["deck_thick"] + 0.008)

    bm = bmesh.new()
    u_segs = 20
    v_segs = 14

    # Single smooth continuous sweeping wave arc anchored cleanly INSIDE the starry plinth rim!
    p_foot  = Vector((plinth_c.x - 0.02, plinth_c.y + 0.14, plinth_h * 0.62))
    p_rise  = Vector((plinth_c.x - 0.01, plinth_c.y + 0.12, plinth_h + 0.110))
    p_crest = b_orig - b_fwd * 0.20 + belly_off - Vector((0, 0, 0.024))
    p_mid   = b_orig - b_fwd * 0.00 + belly_off - Vector((0, 0, 0.006))
    p_nose  = b_orig + b_fwd * 0.24 + belly_off - Vector((0, 0, 0.020))

    c_pts = _catmull_rom([p_foot, p_rise, p_crest, p_mid, p_nose], samples_per_seg=5)
    n_c = len(c_pts)
    grid = []
    for iu in range(u_segs + 1):
        tu = iu / float(u_segs)
        fi = tu * (n_c - 1)
        i0 = min(n_c - 2, int(math.floor(fi)))
        fr = fi - i0
        cp = c_pts[i0].lerp(c_pts[i0 + 1], fr)
        hw = 0.21 * (1.0 - 0.54 * (tu ** 1.15)) + 0.022 * math.sin(tu * math.pi)
        row = []
        for iv in range(v_segs + 1):
            tv = (iv / float(v_segs)) * 2.0 - 1.0  # -1..+1
            curl_z = -0.038 * (tv * tv) * (0.35 + 0.65 * tu) + 0.008 * math.sin(tv * math.pi * 2.0 + tu * 3.5)
            curl_back = -0.036 * (tv * tv) * (1.0 - 0.40 * tu)
            pt = cp + b_lat * (tv * hw) + b_fwd * curl_back + Vector((0, 0, curl_z))
            if pt.z < plinth_h * 0.55:
                pt.z = plinth_h * 0.55
            # Keep lower wave footprint strictly inside starry plinth radius (<= 0.34) so ZERO overhang!
            if pt.z < plinth_h + 0.10:
                dx = pt.x - plinth_c.x
                dy = pt.y - plinth_c.y
                r_xy = math.hypot(dx, dy)
                if r_xy > 0.33:
                    sc_r = 0.33 / r_xy
                    pt.x = plinth_c.x + dx * sc_r
                    pt.y = plinth_c.y + dy * sc_r
            rel = pt - (b_orig + belly_off * 0.88)
            h_above = rel.dot(b_up)
            if h_above > 0.0:
                pt -= b_up * h_above
            row.append(bm.verts.new(pt))
        grid.append(row)

    for iu in range(u_segs):
        for iv in range(v_segs):
            bm.faces.new((grid[iu][iv], grid[iu][iv + 1], grid[iu + 1][iv + 1], grid[iu + 1][iv]))

    obj = _make_bmesh_obj(name, bm, mat_wave, smooth=True)
    sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.030
    sol.offset = -1.0
    sol.use_even_offset = False
    apply_modifiers(obj)
    set_smooth(obj)
    return _clamp_obj_min_z(obj, plinth_h * 0.45)


def build_hero_silver_surfer(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.02,
        hand_styles={"L": "open", "R": "open"},
        expression={"brow": 0.4},
    )
    hs = hero.total_scale

    # 1. Sleek alien-silver cosmic smoothness (keep noble comic nose & lips, smooth ears & toes!)
    hero.smooth_mask_face(smooth_mouth=False, smooth_nose=0.15, smooth_ears=True)
    hero.smooth_sock_feet()

    # 2. Seamless Liquid-Chrome with Smooth Gaussian Cool-Blue Cosmic Muscle Rim-Shading (ZERO hard edges!)
    c_silver_hi = hex_rgb01("#f2f8ff")
    c_silver    = hex_rgb01("#d9e6f5")
    c_cool_rim  = hex_rgb01("#79a6d8")
    c_deep_sh   = hex_rgb01("#5a82b6")

    def paint_surfer(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        ax = np.abs(X)

        rim_w = np.clip(0.50 + 0.50 * NY, 0.0, 1.0)
        z_grad = np.clip((Z - 0.15) / 1.50, 0.0, 1.0)
        rgb[:] = (
            c_silver * (0.80 + 0.14 * z_grad[..., None])
            + c_cool_rim * (0.20 * rim_w[..., None])
        )

        # Ultra-smooth continuous Gaussian liquid-chrome highlights on pecs, shoulders & crown (ZERO boxy steps!)
        front_w = np.clip((-Y - 0.03) / 0.10, 0.0, 1.0)
        pec_g = front_w * np.exp(-(((ax - 0.075) / 0.052) ** 2)) * np.exp(-(((Z - 1.255) / 0.068) ** 2))
        crown_g = np.where(np.isin(FS, list(FS_HEAD_ALL)), 1.0, 0.0) * np.exp(-(((Z - 1.645) / 0.065) ** 2))
        hi_w = np.clip(0.36 * pec_g + 0.42 * crown_g, 0.0, 0.55)
        rgb = rgb * (1.0 - hi_w[..., None]) + c_silver_hi * hi_w[..., None]

        # Subtle soft Gaussian cool-blue shading strictly in sternum crease & under-pec shadow
        stern_g = front_w * np.exp(-((ax / 0.014) ** 2)) * np.exp(-(((Z - 1.225) / 0.075) ** 2))
        ab_g = front_w * np.exp(-((ax / 0.012) ** 2)) * np.exp(-(((Z - 1.065) / 0.095) ** 2))
        sh_w = np.clip(0.18 * stern_g + 0.14 * ab_g, 0.0, 0.25)
        rgb = rgb * (1.0 - sh_w[..., None]) + c_deep_sh * sh_w[..., None]

        lips = (FS == 8) & (Y < -0.090)
        rgb[lips] = c_silver * 0.78 + c_cool_rim * 0.22
        eye_sock = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.090)
        rgb[eye_sock] = c_silver * 0.68 + c_deep_sh * 0.32

        return rgb

    mat_body = hero.paint_body_uv_texture(
        "hero_silver_surfer", paint_surfer, res=1024,
        roughness=0.22, metallic=0.88, coat=0.25, mobile_mat_type=1,
    )
    _set_bsdf_roughness(mat_body, 0.22, coat=0.25)
    hero.paint_eyeballs(glow_hex="#e0f2fe", glow_strength=3.8)

    mat_board = make_pbr_mat("SurferBoardChrome", "#e2e8f0", metallic=0.92, roughness=0.16, coat=0.32, mobile_mat_type=1)
    _set_bsdf_roughness(mat_board, 0.16, coat=0.35)
    mat_orb_core = make_pbr_mat("CosmicOrbCore", "#f0f9ff", metallic=0.0, roughness=0.08, emission_hex="#e0f2fe", emission_strength=5.0, mobile_mat_type=3)
    mat_orb_halo = make_pbr_mat("CosmicOrbHalo", "#38bdf8", metallic=0.0, roughness=0.14, emission_hex="#7dd3fc", emission_strength=2.5, alpha=0.46, mobile_mat_type=4)
    mat_wave_outer = make_pbr_mat("CosmicWaveOuter", "#38bdf8", metallic=0.08, roughness=0.18, emission_hex="#67e8f9", emission_strength=1.7, alpha=0.54, mobile_mat_type=4)
    mat_wave_inner = make_pbr_mat("CosmicWaveInner", "#dbeafe", metallic=0.15, roughness=0.14, emission_hex="#bae6fd", emission_strength=2.8, alpha=0.68, mobile_mat_type=4)
    mat_wave_ribbon = make_pbr_mat("CosmicWaveRibbon", "#e0f2fe", metallic=0.0, roughness=0.10, emission_hex="#a5f3fc", emission_strength=3.6, mobile_mat_type=3)
    mat_plinth = make_pbr_mat("CosmicStarPlinth", "#0f172a", metallic=0.06, roughness=0.78, coat=0.0, mobile_mat_type=0)
    mat_plinth_rim = make_pbr_mat("CosmicStarRim", "#1e293b", metallic=0.12, roughness=0.70, coat=0.0, mobile_mat_type=0)
    mat_star = make_pbr_mat("CosmicStarSpeck", "#e0f2fe", metallic=0.0, roughness=0.10, emission_hex="#bae6fd", emission_strength=4.2, mobile_mat_type=3)

    # Save exact REST Left-hand palm cradle offset for Power Cosmic energy sphere!
    hf_l = hero.get_hand_frame("L")
    orb_rest = hf_l["inner_palm"] + hf_l["palm_normal"] * (0.064 * hs) + hf_l["finger_dir"] * (0.022 * hs)
    hl_rest_h, _, hl_rest_r3 = hero.get_bone_rest_info("hand.L")
    orb_local_in_hand = hl_rest_r3.inverted() @ (orb_rest - hl_rest_h)

    # 3. DYNAMIC ATHLETIC SURFER CROUCH (Clean anatomical shoulders, BOTH feet planted 100% flat on tilted board!)
    pose_angles = {
        "pelvis": (-16, -20,  2),
        "spine":  ( -8, -10,  2),
        "chest":  ( -6, -10,  2),
        "neck":   ( 10,  16,  0),
        "head":   ( 14,  24,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.15 * hs, -0.22 * hs, 0.165 * hs),
            "pole":   ( 0.28 * hs, -0.78 * hs, 0.54 * hs),
        },
        "leg.R": {
            "target": (-0.12 * hs,  0.13 * hs, 0.072 * hs),
            "pole":   (-0.22 * hs, -0.44 * hs, 0.42 * hs),
        },
        "arm.L": {
            "target": ( 0.34 * hs, -0.62 * hs, 1.06 * hs),
            "pole":   ( 0.58 * hs, -0.08 * hs, 0.94 * hs),
            "hand_euler": (-24.0, 0.0, 0.0),
        },
        "arm.R": {
            "target": (-0.54 * hs,  0.10 * hs, 0.94 * hs),
            "pole":   (-0.66 * hs,  0.26 * hs, 0.98 * hs),
            "hand_euler": (-10.0, 0.0, 0.0),
        },
    }
    target_scale = 0.85
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=target_scale,
        floor_z=0.31,
        pelvis_offset=(0.0, 0.0, -0.24 * hs),
        ik_targets=ik_targets,
        level_feet={"L": 10.5, "R": 12.5},
        hand_twists={"L": 24.0, "R": -10.0},
    )

    # 4. GLOWING POWER COSMIC ENERGY SPHERE IN HIS EXTENDED LEFT PALM!
    hl_m = bones["hand.L"]["matrix"]
    orb_c = bones["hand.L"]["head"] + (hl_m.to_3x3() @ orb_local_in_hand) * target_scale
    hero.add_post_prop(add_sphere_part("PowerCosmicCore", orb_c, 0.052, mat_orb_core, segs=18, rings=12))
    hero.add_post_prop(add_sphere_part("PowerCosmicHalo", orb_c, 0.082, mat_orb_halo, segs=18, rings=12))
    hero.add_post_prop(_build_torus_ribbon("PowerCosmicRing1", orb_c, 0.098, 0.008, 0.004, rot_deg(58, 22, 18), mat_wave_ribbon, segs=28, arc_frac=0.82))
    hero.add_post_prop(_build_torus_ribbon("PowerCosmicRing2", orb_c, 0.088, 0.007, 0.004, rot_deg(-46, 38, -28), mat_orb_halo, segs=28, arc_frac=0.78))

    # 5. GLEAMING CHROME SURFBOARD LOCKED 100% FLUSH UNDER BOTH POSED SOLES!
    l_foot_b = _measure_body_fs_bounds(hero, {FS_FOOT_L_BASE} | FS_TOES_L)
    r_foot_b = _measure_body_fs_bounds(hero, {FS_FOOT_R_BASE} | FS_TOES_R)
    board_obj, b_info = _build_chrome_surfboard("SurferChromeBoard", l_foot_b["pts"], r_foot_b["pts"], mat_board)
    hero.add_post_prop(board_obj)

    # 6. SLEEK CONTINUOUS C-CURVED TRANSLUCENT COSMIC STARLIGHT WAVE + DARK STARRY PLINTH (100% grounded at z=0!)
    b_orig = b_info["origin"]
    b_fwd = b_info["fwd"]
    b_lat = b_info["lat"]
    b_up = b_info["up"]
    plinth_h = 0.052
    plinth_cx = b_orig.x * 0.35
    plinth_cy = b_orig.y * 0.35
    plinth_c = Vector((plinth_cx, plinth_cy, plinth_h))

    hero.add_post_prop(_add_diorama_disc("SurferStarPlinth", 0.41, plinth_h, mat_plinth, center_xy=(plinth_cx, plinth_cy), segs=28, z_base=0.0, bevel=0.009))
    hero.add_post_prop(_add_diorama_disc("SurferStarInner", 0.35, 0.010, mat_plinth_rim, center_xy=(plinth_cx, plinth_cy), segs=28, z_base=plinth_h - 0.003, bevel=0.003))

    star_coords = [
        (-0.26, -0.18), (-0.14, -0.28), ( 0.16, -0.27), ( 0.27, -0.14),
        ( 0.29,  0.12), ( 0.14,  0.27), (-0.18,  0.25), (-0.28,  0.08),
        (-0.08, -0.16), ( 0.20,  0.02), (-0.21, -0.04), ( 0.04,  0.21),
    ]
    for si, (sx, sy) in enumerate(star_coords):
        hero.add_post_prop(add_sphere_part(
            f"SurferStar_{si}", Vector((plinth_cx + sx, plinth_cy + sy, plinth_h + 0.007)),
            0.0085 if si % 3 == 0 else 0.0055, mat_star, segs=8, rings=6, scale_vec=(1.0, 1.0, 0.55),
        ))

    # Sweeping C-curved ocean-crest cosmic wave sheet strictly UNDERNEATH board & ABOVE plinth floor!
    hero.add_post_prop(_build_cosmic_wave_sheet("CosmicWaveCrest", b_info, plinth_c, plinth_h, mat_wave_outer))

    # Smooth continuous silver-cyan luminous cosmic core arc supporting board belly cleanly from inside plinth!
    belly_under_mid  = b_orig - b_fwd * 0.02 - b_up * (b_info["deck_thick"] + 0.028)
    belly_under_tail = b_orig - b_fwd * 0.20 - b_up * (b_info["deck_thick"] + 0.024)
    core_pts = [
        Vector((plinth_cx - 0.01, plinth_cy + 0.12, plinth_h * 0.72)),
        Vector((plinth_cx - 0.01, plinth_cy + 0.11, plinth_h + 0.105)),
        belly_under_tail + Vector((0.0, 0.0, -0.016)),
        belly_under_mid + Vector((0.0, 0.0, -0.008)),
        b_orig + b_fwd * 0.20 - b_up * (b_info["deck_thick"] + 0.024),
    ]
    hero.add_post_prop(_build_spline_tube(
        "CosmicWaveCore", core_pts, [0.095, 0.070, 0.052, 0.040, 0.014],
        mat_wave_inner, segs=14, samples_per_seg=5, aspect=(1.30, 0.62), twist_turns=0.15, min_z_clamp=plinth_h * 0.45,
    ))

    # Twin smooth curling starlight spray wisps sweeping forward along board rails from inside the starry plinth!
    for sgn, lbl in ((1.0, "L"), (-1.0, "R")):
        ribbon_pts = [
            Vector((plinth_cx + sgn * 0.19, plinth_cy + 0.09, plinth_h + 0.012)),
            Vector((plinth_cx + sgn * 0.20, plinth_cy + 0.04, plinth_h + 0.105)),
            b_orig - b_fwd * 0.14 + b_lat * (sgn * 0.15) - b_up * (b_info["deck_thick"] + 0.034),
            b_orig + b_fwd * 0.06 + b_lat * (sgn * 0.14) - b_up * (b_info["deck_thick"] + 0.020),
            b_orig + b_fwd * 0.26 + b_lat * (sgn * 0.09) - b_up * (b_info["deck_thick"] + 0.015),
        ]
        hero.add_post_prop(_build_spline_tube(
            f"CosmicStarStreak_{lbl}", ribbon_pts, [0.015, 0.020, 0.016, 0.012, 0.004],
            mat_wave_ribbon, segs=10, samples_per_seg=4, aspect=(1.25, 0.55), min_z_clamp=plinth_h * 0.50,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _print_export_stats("hero_silver_surfer", hero.all_objs)
    export_hero_dual("hero_silver_surfer", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_silver_surfer",
            os.path.join(models_dir, "hero_silver_surfer.glb"),
            os.path.join(audit_dir, "hero_silver_surfer_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. CAPTAIN MARVEL — Carol Danvers (Female Heroic, height_mult=1.01)
# ===========================================================================

def _refine_female_swept_hair(hair_obj, hero):
    """Smooth & sculpt the Studio female_swept_back hair shell into a sleek, natural, aerodynamic
    comic superheroine hairstyle (eliminating square top-corner ears & front V-horns completely!)."""
    if hair_obj is None:
        return
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    front_y = hb["min_y"]
    dome_c = Vector((0.0, hc.y + hd * 0.12, hc.z + hh * 0.04))

    # 1. Enforce a sleek, rounded cranial dome envelope on ALL upper hair vertices (z > eye_z)
    #    so the back curtain's top corners and front framing locks melt into a silky curved crown!
    for v in hair_obj.data.vertices:
        p = v.co
        if p.z > hb["eye_z"]:
            tz = max(0.0, min(1.0, (p.z - hb["eye_z"]) / max(1e-4, crown_z - hb["eye_z"])))
            # Smoothly narrow upper crown ellipse toward top of skull (eliminates square top-left/right ears!)
            max_rx = hw * (1.26 - 0.58 * (tz ** 1.35))
            if abs(p.x) > max_rx:
                sgn = 1.0 if p.x >= 0 else -1.0
                p.x = sgn * (max_rx + (abs(p.x) - max_rx) * 0.15)
            # Softly curve top crown vertices down & back onto cranial silhouette
            if p.z > crown_z - hh * 0.02:
                over_z = p.z - (crown_z - hh * 0.02)
                p.z -= over_z * 0.65
                p.y += over_z * 0.40
            # Sweep forehead framing locks smoothly back off brows
            if p.y < front_y + hd * 0.24:
                p.y += (front_y + hd * 0.24 - p.y) * (0.45 + 0.35 * tz)
    hair_obj.data.update()

    # 2. Gentle bmesh Laplacian smooth strictly on upper hair vertices (z > hc.z) for silk-smooth coiffure!
    bm = bmesh.new()
    bm.from_mesh(hair_obj.data)
    top_vs = [v for v in bm.verts if v.co.z > hc.z - hh * 0.02]
    if top_vs:
        for _ in range(6):
            bmesh.ops.smooth_vert(bm, verts=top_vs, factor=0.52, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    bm.to_mesh(hair_obj.data)
    bm.free()
    hair_obj.data.update()

    # 3. Catmull-Clark Subsurf BEFORE Armature so all swept golden locks shade silky smooth!
    arm_mod = next((m for m in hair_obj.modifiers if m.type == 'ARMATURE'), None)
    ss = hair_obj.modifiers.new("HairSmoothSub", 'SUBSURF')
    ss.levels = 1
    ss.render_levels = 1
    if arm_mod is not None:
        bpy.context.view_layer.objects.active = hair_obj
        hair_obj.select_set(True)
        bpy.ops.object.modifier_move_to_index(modifier=ss.name, index=0)
        hair_obj.select_set(False)
    set_smooth(hair_obj)


def build_hero_captain_marvel(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_heroic",
        height_mult=1.01,
        hand_styles={"L": "fist", "R": "open"},
        expression={"brow": 0.45},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female Studio base!

    # 1. Iconic Modern Comic Kree Flight Suit + 8-Pointed Golden Hala Starburst + Warm Heroic Female Face!
    c_navy   = hex_rgb01("#142759")
    c_navy_d = hex_rgb01("#0d1a3d")
    c_red    = hex_rgb01("#c81e2b")
    c_red_d  = hex_rgb01("#90121c")
    c_gold   = hex_rgb01("#e6b635")
    c_gold_h = hex_rgb01("#f8d768")
    c_skin   = hex_rgb01("#dba07e")
    c_skin_s = hex_rgb01("#bc7d5c")
    c_lip    = hex_rgb01("#b64652")
    c_brow   = hex_rgb01("#82551c")
    c_lash   = hex_rgb01("#20140e")

    def paint_cm(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_navy
        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arm = np.isin(FS, [11, 12, 20, 21])
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_torso = (~is_head) & (~is_arm) & (~is_hand)

        # Smooth curved neckline scoop (ZERO boxy jagged collar edge!)
        neck_cut_z = 1.338 + 0.042 * np.clip(ax / 0.095, 0.0, 1.2) ** 1.8
        # Classic Crimson Upper Chest V-Yoke & Shoulder Panels (front & back!)
        v_low_f = 1.072 + 1.24 * np.minimum(ax, 0.145)
        v_low_b = 1.115 + 1.02 * np.minimum(ax, 0.145)
        front_chest_red = is_torso & (Y < 0.01) & (Z >= v_low_f) & (Z < neck_cut_z)
        back_chest_red  = is_torso & (Y >= 0.01) & (Z >= v_low_b) & (Z < neck_cut_z + 0.020)
        sh_red = np.isin(FS, [20, 21]) & (Z > 1.215)
        thigh_red = np.isin(FS, [23, 24]) & (ax > 0.132) & (Z > 0.43) & (Z < 0.86)
        gaunt_red = is_hand | (np.isin(FS, [11, 12]) & (Z < 0.990))
        boot_red = (Z < 0.425)

        rgb[front_chest_red | back_chest_red | sh_red | thigh_red | gaunt_red | boot_red] = c_red

        # Crisp Golden Metallic Piping framing the Crimson Chest V, smooth neckline collar & sleeve/thigh stripes!
        gold_v_f = is_torso & (Y < 0.01) & (np.abs(Z - v_low_f) < 0.011) & (ax < 0.150) & (Z < neck_cut_z)
        gold_v_b = is_torso & (Y >= 0.01) & (np.abs(Z - v_low_b) < 0.011) & (ax < 0.150) & (Z < neck_cut_z + 0.015)
        gold_collar = is_torso & (np.abs(Z - (neck_cut_z - 0.008)) < 0.009) & (ax < 0.112) & (Y < 0.03)
        gold_arm_band = np.isin(FS, [20, 21]) & (np.abs(Z - 1.215) < 0.009)
        gold_forearm = np.isin(FS, [11, 12]) & (np.abs(Z - 0.985) < 0.010)
        gold_hip_trim = is_torso & (np.abs(Z - 0.920) < 0.008) & (ax < 0.185)
        gold_thigh_pipe = np.isin(FS, [23, 24]) & (np.abs(ax - 0.132) < 0.0065) & (Z > 0.43) & (Z < 0.86)
        rgb[gold_v_f | gold_v_b | gold_collar | gold_arm_band | gold_forearm | gold_hip_trim | gold_thigh_pipe] = c_gold

        navy_seam = is_torso & (Z > 0.78) & (Z < 1.06) & (np.abs(ax - 0.055) < 0.0045)
        rgb[navy_seam] = c_navy_d

        # RAZOR-SHARP 8-POINTED GOLDEN HALA STARBURST DEAD-CENTER ON HER CRIMSON CHEST!
        front_star_zone = is_torso & (Y < -0.04) & (NY < -0.10) & (Z > 1.11) & (Z < 1.34)
        star_rim  = front_star_zone & _star8_mask(X, Z - 1.224, 0.082, 0.058, 0.0235)
        star_gold = front_star_zone & _star8_mask(X, Z - 1.224, 0.075, 0.053, 0.0200)
        star_core = front_star_zone & _star8_mask(X, Z - 1.224, 0.040, 0.028, 0.0120)
        rgb[star_rim]  = c_red_d
        rgb[star_gold] = c_gold
        rgb[star_core] = c_gold_h

        # Warm Heroic Female Neck & Face Skin (shifted by dz = -0.0435 for female base!)
        Zf = Z - dz
        neck_skin = is_torso & (Z >= neck_cut_z) & (ax < 0.105)
        skin_mask = is_head | neck_skin
        rgb[skin_mask] = c_skin
        # Subtle warm shadow under chin on neck
        neck_sh = neck_skin & (Z < 1.405) & (Y < -0.01)
        rgb[neck_sh] = c_skin * 0.86 + c_skin_s * 0.14

        # Confident Heroic Comic Female Face (calibrated to exact GEO-body_female_realistic landmarks!)
        front_face = is_head & (Y < -0.040)
        brow_curve = (
            1.592
            + 0.0080 * np.sin(np.clip((ax - 0.010) / 0.040, 0.0, 1.0) * math.pi)
            - 0.0035 * np.clip(1.0 - ax / 0.022, 0.0, 1.0)
        )
        brow_m = front_face & (ax > 0.009) & (ax < 0.052) & (np.abs(Zf - brow_curve) < 0.0042) & (Y < -0.068)
        rgb[brow_m] = rgb[brow_m] * 0.10 + c_brow * 0.90

        # Crisp winged dark-brown upper-eyelash eyeliner right along visible female upper lid rim (Z ~ 1.536..1.543)!
        lash_arc_z = 1.539 + 0.0030 * np.sin(np.clip((ax - 0.017) / 0.032, 0.0, 1.0) * math.pi)
        lash_outer = front_face & (ax > 0.017) & (ax < 0.050) & (np.abs(Z - lash_arc_z) < 0.0028) & (Y < -0.114)
        lash_inner = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.100) & (Z > 1.531) & (Z < 1.545)
        rgb[lash_outer | lash_inner] = rgb[lash_outer | lash_inner] * 0.22 + c_lash * 0.78

        # Warm comic peach blush on cheekbones + soft sculpted jawline contour
        cheek = front_face & (ax > 0.018) & (ax < 0.058) & (Zf > 1.520) & (Zf < 1.564) & (Y < -0.060)
        cheek_col = np.clip(c_skin * np.array([1.02, 0.78, 0.72], dtype=np.float32), 0.0, 1.0)
        rgb[cheek] = rgb[cheek] * 0.72 + cheek_col * 0.28

        jaw_sh = front_face & (Zf < 1.486) & (ax > 0.024) & (Y < -0.045)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.85 + c_skin_s * 0.15

        # Lush Natural Rose-Crimson Comic Lips painted directly over exact female outer lip geometry (Z ~ 1.454..1.474)!
        # Cupid's bow upper lip arch (FS 7 / 17) + full lower lip curve (FS 22 / 8)
        x_lip_n = np.clip(ax / 0.0245, 0.0, 1.2)
        up_lip_top = 1.464 + 0.0085 * np.cos(x_lip_n * math.pi * 0.5) * (0.86 + 0.18 * np.sin(np.clip(ax / 0.011, 0.0, 1.0) * math.pi))
        lo_lip_bot = 1.464 - 0.0102 * np.cos(x_lip_n * math.pi * 0.5)
        lip_zone = front_face & (ax < 0.0245) & (Y < -0.128) & (Z >= lo_lip_bot) & (Z <= up_lip_top)
        lip_seam = lip_zone & (np.abs(Z - 1.464) < 0.0014)
        rgb[lip_zone] = c_skin * 0.12 + c_lip * 0.88
        rgb[lip_seam] = c_lip * 0.62

        return rgb

    hero.paint_body_uv_texture("hero_captain_marvel", paint_cm, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f6f8fc", iris_hex="#2575e8", pupil_hex="#080d18")

    # 2. PBR Materials
    mat_red      = make_pbr_mat("CMCrimson",     "#c81e2b", metallic=0.02, roughness=0.68, coat=0.0, specular=0.24, mobile_mat_type=0)
    mat_sash     = make_pbr_mat("CMSashCloth",   "#b81826", metallic=0.0,  roughness=0.78, coat=0.0, sheen=0.18, specular=0.20, mobile_mat_type=0)
    mat_sole     = make_pbr_mat("CMBootSole",    "#101a36", metallic=0.04, roughness=0.82, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_gold     = make_pbr_mat("CMGoldMetal",   "#e5b532", metallic=0.90, roughness=0.24, coat=0.26, mobile_mat_type=1)
    mat_hair     = make_pbr_mat("CMBlondeHair",  "#ddb03c", metallic=0.0,  roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_phot_c   = make_pbr_mat("CMPhotonCore",  "#fef08a", metallic=0.0,  roughness=0.08, emission_hex="#facc15", emission_strength=4.5, mobile_mat_type=3)
    mat_phot_f   = make_pbr_mat("CMPhotonFlame", "#ea580c", metallic=0.0,  roughness=0.16, emission_hex="#f59e0b", emission_strength=3.0, alpha=0.48, mobile_mat_type=4)
    mat_plume    = make_pbr_mat("CMFlightPlume", "#ea580c", metallic=0.0,  roughness=0.18, emission_hex="#f59e0b", emission_strength=2.6, alpha=0.52, mobile_mat_type=4)
    mat_plume_in = make_pbr_mat("CMPlumeInner",  "#fde047", metallic=0.0,  roughness=0.12, emission_hex="#facc15", emission_strength=3.8, alpha=0.70, mobile_mat_type=4)
    mat_deck     = make_pbr_mat("CMStarDeck",    "#283246", metallic=0.62, roughness=0.38, coat=0.15, mobile_mat_type=1)
    mat_deck_d   = make_pbr_mat("CMStarDeckDk",  "#182030", metallic=0.45, roughness=0.52, coat=0.08, mobile_mat_type=1)

    # 3. Sleek Swept-Back Golden-Blonde Comic Hair (refined smoothly to remove top-front polygonal horns!)
    hair_obj = build_sculpted_hair_shell(hero, "female_swept_back", mat_hair)
    _refine_female_swept_hair(hair_obj, hero)

    # 4. Crimson Fitted Boots (top_z=0.42, gold trim), Gauntlet Cuffs, Sleek Gold Epaulets & Waist Sash!
    hero.build_fitted_boots(
        "CMBoots", mat_red, top_z=0.42, cuff_flare=0.015,
        sole_mat=mat_sole, trim_mat=mat_gold, trim_band=0.022,
    )
    hero.extract_shell(
        "CMGauntlets",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 0.990),
        mat_red, offset=0.004, thickness=0.0065,
        cuff_z_band=(0.945, 0.990), cuff_flare=0.013, smooth_iters=2,
    )
    hero.extract_shell(
        "CMGauntletGoldTrim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.968 <= rz <= 0.994),
        mat_gold, offset=0.011, thickness=0.005, smooth_iters=2,
    )
    # Sleek fitted metallic-gold shoulder epaulets hugging deltoid tops cleanly!
    hero.extract_shell(
        "CMGoldEpaulets",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (rz >= 1.258) and (rz <= 1.330),
        mat_gold, offset=0.005, thickness=0.006,
        cuff_z_band=(1.262, 1.325), cuff_flare=0.004, smooth_iters=3,
    )
    # Sculpted Crimson Waist Sash wrapped cleanly around her waist!
    hero.extract_shell(
        "CMWaistSash",
        lambda rx, ry, rz, fs: (
            (not (fs in (11, 12, 20, 21)))
            and (0.918 - 0.14 * rx <= rz <= 0.986 - 0.14 * rx)
            and (abs(rx) < 0.19)
        ),
        mat_sash, offset=0.008, thickness=0.010, smooth_iters=3,
    )

    # Save exact REST Right-hand palm burst offset for photon energy blast
    hf_r = hero.get_hand_frame("R")
    blast_rest = hf_r["inner_palm"] + hf_r["palm_normal"] * (0.044 * hs) + hf_r["finger_dir"] * (0.016 * hs)
    hr_rest_h, _, hr_rest_r3 = hero.get_bone_rest_info("hand.R")
    blast_local_r = hr_rest_r3.inverted() @ (blast_rest - hr_rest_h)

    # 5. HEROIC PHOTON FLIGHT POSE (Hovering ~0.24 above plinth, left fist cocked, right hand thrust forward!)
    pose_angles = {
        "pelvis": (-10, -14,  4),
        "spine":  ( -6, -10,  0),
        "chest":  ( -4, -10,  0),
        "neck":   (  8,  12,  0),
        "head":   ( 10,  22,  0),
        "foot.L": (-28,   0,  0),
        "foot.R": (-24,   0,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.21 * hs,  0.04 * hs, 0.42 * hs),
            "pole":   ( 0.30 * hs, -0.76 * hs, 0.72 * hs),
        },
        "leg.R": {
            "target": (-0.16 * hs,  0.22 * hs, 0.09 * hs),
            "pole":   (-0.22 * hs, -0.36 * hs, 0.45 * hs),
        },
        "arm.R": {
            "target": (-0.32 * hs, -0.66 * hs, 1.19 * hs),
            "pole":   (-0.58 * hs,  0.04 * hs, 0.99 * hs),
            "hand_euler": (-48.0, 0.0, 0.0),
        },
        "arm.L": {
            "target": ( 0.40 * hs, -0.14 * hs, 1.02 * hs),
            "pole":   ( 0.62 * hs,  0.32 * hs, 1.06 * hs),
            "hand_euler": (12.0, 0.0, 0.0),
        },
    }
    target_scale = 0.87
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=target_scale,
        floor_z=0.29,
        ik_targets=ik_targets,
        hand_twists={"R": -24.0, "L": 12.0},
    )

    # 6. SCULPTED FLUTTERING CRIMSON SASH TAIL ANCHORED DIRECTLY TO HER POSED LEFT-HIP SASH!
    sash_obj = bpy.data.objects.get("CMWaistSash")
    if sash_obj and len(sash_obj.data.vertices) > 0:
        s_pts = sorted([v.co.copy() for v in sash_obj.data.vertices], key=lambda p: p.x, reverse=True)
        knot_pts = s_pts[:max(6, len(s_pts) // 14)]
        knot_c = sum(knot_pts, Vector()) / len(knot_pts)
    else:
        knot_c = bones["pelvis"]["head"] + Vector((0.15, -0.02, 0.04))

    hero.add_post_prop(add_sphere_part(
        "CMSashKnot", knot_c + Vector((0.008, -0.005, -0.004)), 0.024,
        mat_sash, segs=12, rings=8, scale_vec=(0.85, 1.15, 1.25),
    ))
    for idx_t, (lat_o, back_o, drop_l, w_base) in enumerate([(0.005, 0.005, 0.43, 0.035), (0.016, 0.032, 0.34, 0.027)]):
        bm_t = bmesh.new()
        n_v = 14
        u_s = 4
        t_grid = []
        for iv in range(n_v + 1):
            tv = iv / float(n_v)
            cx = knot_c.x + lat_o + 0.14 * (tv ** 0.85) + 0.032 * math.sin(tv * math.pi * 1.8 + idx_t)
            cy = knot_c.y + back_o + 0.24 * (tv ** 1.15) + 0.022 * math.cos(tv * math.pi * 2.0)
            cz = knot_c.z - drop_l * (tv ** 0.92) + 0.032 * (tv ** 2.0)
            # Graceful swallowtail taper at banner tip
            tip_taper = 1.0 - 0.55 * (max(0.0, (tv - 0.72) / 0.28) ** 1.6)
            hw = w_base * (0.72 + 0.58 * (tv ** 0.80)) * tip_taper
            row = []
            for iu in range(u_s + 1):
                tu = (iu / float(u_s)) * 2.0 - 1.0
                curl = 0.012 * (tu * tu) * tv
                pt = Vector((cx + curl, cy + tu * hw * 0.85, cz + tu * hw * 0.35))
                row.append(bm_t.verts.new(pt))
            t_grid.append(row)
        for iv in range(n_v):
            for iu in range(u_s):
                bm_t.faces.new((t_grid[iv][iu], t_grid[iv][iu + 1], t_grid[iv + 1][iu + 1], t_grid[iv + 1][iu]))
        sash_tail = _make_bmesh_obj(f"CMSashTail_{idx_t}", bm_t, mat_sash, smooth=True)
        sol = sash_tail.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.008
        sol.offset = 0.0
        sol.use_even_offset = False
        apply_modifiers(sash_tail)
        set_smooth(sash_tail)
        hero.add_post_prop(sash_tail)

    # 7. SLEEK HUGGING SOLAR-GOLD PHOTON AURA FLAMES WRAPPING BOTH FISTS & FOREARMS!
    for side in ("L", "R"):
        f_h = bones[f"farm.{side}"]["head"]
        f_t = bones[f"farm.{side}"]["tail"]
        h_t = bones[f"hand.{side}"]["tail"]
        f_dir = (f_t - f_h).normalized()
        ref = Vector((0, 0, 1)) if abs(f_dir.z) < 0.85 else Vector((1, 0, 0))
        ax = f_dir.cross(ref).normalized()
        ay = f_dir.cross(ax).normalized()
        # Tight sleek solar flame tongues hugging forearm -> knuckles!
        for fi in range(3):
            a0 = fi * (2.0 * math.pi / 3.0) + (0.4 if side == "L" else -0.4)
            pts_f = []
            for k in range(6):
                tk = k / 5.0
                ang = a0 + tk * 2.4
                rad = 0.026 + 0.010 * math.sin(tk * math.pi)
                base_p = f_h.lerp(h_t, 0.30 + 0.78 * tk)
                pts_f.append(base_p + (ax * math.cos(ang) + ay * math.sin(ang)) * rad + Vector((0, 0, 0.015 * tk)))
            hero.add_post_prop(_build_spline_tube(
                f"CMPhotonAura_{side}_{fi}", pts_f, [0.005, 0.011, 0.013, 0.012, 0.008, 0.002],
                mat_phot_f, segs=8, samples_per_seg=3, aspect=(1.15, 0.65), wave_amp=0.10,
            ))

    hr_m = bones["hand.R"]["matrix"]
    blast_c = bones["hand.R"]["head"] + (hr_m.to_3x3() @ blast_local_r) * target_scale
    hero.add_post_prop(add_sphere_part("CMPhotonBlastCore", blast_c, 0.038, mat_phot_c, segs=16, rings=10))
    hero.add_post_prop(add_sphere_part("CMPhotonBlastHalo", blast_c, 0.064, mat_phot_f, segs=16, rings=10))
    hero.add_post_prop(_build_torus_ribbon("CMPhotonRing", blast_c + Vector((0.0, -0.022, 0.0)), 0.076, 0.007, 0.004, rot_deg(82, 0, -14), mat_phot_c, segs=24))
    fl_c = bones["hand.L"]["head"].lerp(bones["hand.L"]["tail"], 0.55)
    hero.add_post_prop(add_sphere_part("CMLeftFistGlow", fl_c, 0.044, mat_phot_f, segs=14, rings=10))

    # 8. STARSHIP DECK PLINTH (radius=0.40 <= 0.42) + SLEEK SWIRLING GOLDEN-AMBER FLIGHT ENERGY PLUME!
    pad_h = 0.048
    inner_top = pad_h + 0.013  # 0.061 (13mm proud of CMDeckBase)
    hero.add_post_prop(_add_diorama_disc("CMDeckBase", 0.40, pad_h, mat_deck, segs=16, z_base=0.0, bevel=0.008))
    hero.add_post_prop(_add_diorama_disc("CMDeckInner", 0.31, 0.015, mat_deck_d, segs=16, z_base=pad_h - 0.002, bevel=0.003))
    # Proud gold perimeter trim embedded 2mm into CMDeckBase (top=0.060 -> 12mm proud, clear of CMDeckInner)
    hero.add_post_prop(_build_torus_ribbon("CMDeckRing", Vector((0, 0, pad_h + 0.005)), 0.34, 0.012, 0.014, Matrix.Identity(3), mat_gold, segs=32))

    r_boot_b = hero.get_posed_mesh_bounds(lambda n: "cmboots_bootfoot_r" in n.lower() or "cmboots_sole_r" in n.lower())
    l_boot_b = hero.get_posed_mesh_bounds(lambda n: "cmboots_bootfoot_l" in n.lower() or "cmboots_sole_l" in n.lower())
    r_foot_p = r_boot_b["center"] if (r_boot_b["max"] - r_boot_b["min"]).length > 1e-4 else bones["foot.R"]["head"]
    l_foot_p = l_boot_b["center"] if (l_boot_b["max"] - l_boot_b["min"]).length > 1e-4 else bones["foot.L"]["head"]

    core_plume_pts = [
        Vector(( 0.00,  0.02, pad_h * 0.70)),
        Vector((-0.05,  0.07, 0.14)),
        Vector((r_foot_p.x * 0.85, r_foot_p.y * 0.85, r_foot_p.z - 0.01)),
        Vector((r_foot_p.x * 0.90, r_foot_p.y * 0.90, r_foot_p.z + 0.10)),
    ]
    hero.add_post_prop(_build_spline_tube(
        "CMPlumeCore", core_plume_pts, [0.115, 0.076, 0.054, 0.018],
        mat_plume_in, segs=14, samples_per_seg=4, twist_turns=0.45, wave_amp=0.10, min_z_clamp=pad_h * 0.45,
    ))

    # 3 Sleek Swirling Golden-Amber Energy Plume Ribbons cradling her legs cleanly to deck!
    for si in range(3):
        a0 = si * (2.0 * math.pi / 3.0) + 0.25
        sp_pts = []
        for k in range(7):
            tk = k / 6.0
            ang = a0 + tk * 3.8
            r_xy = 0.22 * (1.0 - 0.54 * tk) + 0.024 * math.sin(tk * math.pi)
            z_p = pad_h * 0.72 + (l_foot_p.z + 0.04 - pad_h * 0.72) * tk
            cx_s = r_foot_p.x * 0.45 * tk
            cy_s = r_foot_p.y * 0.45 * tk
            sp_pts.append(Vector((cx_s + math.cos(ang) * r_xy, cy_s + math.sin(ang) * r_xy, z_p)))
        hero.add_post_prop(_build_spline_tube(
            f"CMPlumeSwirl_{si}", sp_pts, [0.044, 0.038, 0.032, 0.026, 0.020, 0.013, 0.004],
            mat_plume, segs=10, samples_per_seg=4, aspect=(1.30, 0.55), twist_turns=0.55, wave_amp=0.12, min_z_clamp=pad_h * 0.45,
        ))

    # Steep-rimmed glowing energy pool seated cleanly onto CMDeckInner (top=0.075 -> 14mm proud, zero grazing Z-fight)
    hero.add_post_prop(add_faceted_cylinder(
        "CMPlumeDeckWash", Vector((0.0, 0.02, inner_top + 0.006)), 0.22, 0.205, 0.016, None, mat_plume, segs=20, bevel=0.003,
    ))

    ground_scene_objects(hero.all_objs, 0.0)
    _print_export_stats("hero_captain_marvel", hero.all_objs)
    export_hero_dual("hero_captain_marvel", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_captain_marvel",
            os.path.join(models_dir, "hero_captain_marvel.glb"),
            os.path.join(audit_dir, "hero_captain_marvel_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. BLACK PANTHER — King of Wakanda (Heroic, height_mult=1.01)
# ===========================================================================

def build_hero_black_panther(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.01,
        hand_styles={"L": "claw", "R": "claw"},
        expression={"brow": 0.6},
    )
    hs = hero.total_scale

    # 1. Smooth taut feline Vibranium cowl — CRITICAL: measure head bounds BEFORE hiding eyes!
    hero.smooth_mask_face(smooth_mouth=True, smooth_nose=0.25, smooth_ears=True)
    _flatten_mask_lips(hero)
    hb = hero.get_head_bounds()
    # Measure exact front surface Y right over left & right eyelids so cat-eye lenses sit 100% flush outside!
    eyelid_pts_l = [v.co for vi, v in enumerate(hero.body.data.vertices) if (hero.vert_fs[vi] & FS_EYELIDS) and v.co.x > 0]
    eyelid_pts_r = [v.co for vi, v in enumerate(hero.body.data.vertices) if (hero.vert_fs[vi] & FS_EYELIDS) and v.co.x < 0]
    eye_surf_y_l = min((p.y for p in eyelid_pts_l), default=hb["eye_l"].y - 0.018 * hs)
    eye_surf_y_r = min((p.y for p in eyelid_pts_r), default=hb["eye_r"].y - 0.018 * hs)
    # NOW hide raw Studio eyeballs cleanly inside skull!
    hero.shrink_head_for_helmet(amount=0.0, include_face=False, hide_eyes=True)

    # 2. Rich Matte Charcoal-Obsidian Vibranium Weave + Sleek Brushed Silver & Kinetic Violet Tribal Linework (1024x1024 UV!)
    c_obs     = hex_rgb01("#161922")
    c_obs_hi  = hex_rgb01("#242a3a")
    c_obs_dk  = hex_rgb01("#0d1017")
    c_gun     = hex_rgb01("#5a667c")
    c_silver  = hex_rgb01("#8e9cb2")
    c_violet  = hex_rgb01("#9333ea")

    def paint_panther(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        ax = np.abs(X)

        # Micro-hex / diagonal Wakandan Vibranium mesh texture
        weave = 0.5 + 0.5 * np.sin(X * 360.0 + Z * 260.0) * np.cos(X * 360.0 - Z * 260.0)
        rgb[:] = c_obs * (0.85 + 0.16 * weave[..., None]) + c_obs_hi * (0.11 * weave[..., None])

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arm = np.isin(FS, [11, 12, 20, 21])
        is_leg = np.isin(FS, [15, 16, 23, 24])
        is_torso = (~is_head) & (~is_arm) & (~is_leg) & (~np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL)))

        ab_dark = is_torso & (Z > 0.94) & (Z < 1.18) & (ax > 0.045) & (ax < 0.145)
        rgb[ab_dark] = c_obs_dk

        # Sleek, refined gunmetal-silver Wakandan geometric tribal seams (NO gaudy white face warpaint or sternum bar!)
        front_t = is_torso & (Y < -0.04)
        back_t = is_torso & (Y > 0.04)

        chev1 = front_t & (ax > 0.012) & (ax < 0.145) & (np.abs(Z - (1.195 + 0.62 * ax)) < 0.0036)
        chev2 = front_t & (ax > 0.015) & (ax < 0.130) & (np.abs(Z - (1.138 + 0.52 * ax)) < 0.0032)
        rib_lines = is_torso & (ax > 0.068) & (ax < 0.165) & (
            (np.abs(Z - (1.078 - 0.35 * ax)) < 0.0030)
            | (np.abs(Z - (1.018 - 0.35 * ax)) < 0.0030)
        )
        back_chev = back_t & (ax > 0.012) & (ax < 0.145) & (
            (np.abs(Z - (1.235 + 0.52 * ax)) < 0.0034)
            | (np.abs(Z - (1.162 + 0.44 * ax)) < 0.0030)
        )
        sh_lines = np.isin(FS, [20, 21]) & (
            (np.abs(Z - 1.312) < 0.0036)
            | (np.abs(Z - 1.248) < 0.0032)
        )
        thigh_lines = np.isin(FS, [23, 24]) & (Z > 0.46) & (Z < 0.84) & (
            (np.abs(ax - (0.148 + (0.84 - Z) * 0.04)) < 0.0032)
            | (np.abs(Z - (0.68 - 0.50 * (ax - 0.10))) < 0.0030)
        )
        waist_line = is_torso & (np.abs(Z - (0.945 - 0.18 * (0.16 - np.minimum(ax, 0.16)))) < 0.0038)

        silver_mask = chev1 | chev2 | rib_lines | back_chev | sh_lines | thigh_lines | waist_line
        rgb[silver_mask] = c_silver * 0.72 + c_obs_hi * 0.28

        # Subtle refined dark-gunmetal panther cowl contour seams (regal, menacing, ZERO white warpaint!)
        front_h = is_head & (Y < -0.055)
        mask_contour = front_h & (
            ((ax > 0.016) & (ax < 0.066) & (np.abs(Z - (1.594 + 0.22 * ax)) < 0.0020))
            | ((ax > 0.036) & (ax < 0.072) & (np.abs(Z - (1.546 - 0.14 * ax)) < 0.0018))
        )
        rgb[mask_contour] = c_gun * 0.55 + c_obs * 0.45

        # Rich Kinetic Violet (#9333ea / #a855f7) Vibranium energy conduits nestled along chest, ribs, shoulders & thighs!
        v_chest = front_t & (ax > 0.014) & (ax < 0.135) & (np.abs(Z - (1.167 + 0.58 * ax)) < 0.0030)
        v_ribs  = is_torso & (ax > 0.070) & (ax < 0.155) & (np.abs(Z - (1.048 - 0.35 * ax)) < 0.0028)
        v_sh    = np.isin(FS, [20, 21]) & (np.abs(Z - 1.280) < 0.0030)
        v_thigh = np.isin(FS, [23, 24]) & (Z > 0.48) & (Z < 0.80) & (np.abs(ax - (0.142 + (0.80 - Z) * 0.04)) < 0.0028)
        v_back  = back_t & (ax > 0.014) & (ax < 0.135) & (np.abs(Z - (1.198 + 0.48 * ax)) < 0.0028)
        v_mask = v_chest | v_ribs | v_sh | v_thigh | v_back
        rgb[v_mask] = c_obs * 0.22 + c_violet * 0.78

        return rgb

    hero.paint_body_uv_texture("hero_black_panther", paint_panther, res=1024, roughness=0.66, metallic=0.02, coat=0.0, mobile_mat_type=0)

    # Materials
    mat_obs     = make_pbr_mat("BPObsidian",   "#161922", metallic=0.04, roughness=0.66, coat=0.0, specular=0.26, mobile_mat_type=0)
    mat_obs_sl  = make_pbr_mat("BPObsSole",    "#0c0e14", metallic=0.04, roughness=0.82, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_silver  = make_pbr_mat("BPWakSilver",  "#dce4f0", metallic=0.92, roughness=0.20, coat=0.28, mobile_mat_type=1)
    mat_claw    = make_pbr_mat("BPVibClaw",    "#e6eef8", metallic=0.94, roughness=0.18, coat=0.30, mobile_mat_type=1)
    mat_eye_w   = make_pbr_mat("BPEyeWhite",   "#f8fafc", metallic=0.0,  roughness=0.08, emission_hex="#ffffff", emission_strength=3.6, mobile_mat_type=3)
    mat_vib_cryst = make_pbr_mat("BPVibCryst", "#7e22ce", metallic=0.10, roughness=0.22, emission_hex="#a855f7", emission_strength=2.2, mobile_mat_type=3)
    mat_vib_vein  = make_pbr_mat("BPVibVein",  "#6b21a8", metallic=0.05, roughness=0.26, emission_hex="#9333ea", emission_strength=2.0, mobile_mat_type=3)
    mat_rock    = make_pbr_mat("BPObsRock",    "#191d28", metallic=0.04, roughness=0.84, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_rock_dk = make_pbr_mat("BPObsRockDk",  "#11141c", metallic=0.04, roughness=0.88, coat=0.0, specular=0.18, mobile_mat_type=0)

    # 3. Fitted Sleek Matte-Black Wakandan Boots (top_z=0.36, silver trim) & Forearm Bracers
    hero.build_fitted_boots(
        "BPBoots", mat_obs, top_z=0.36, cuff_flare=0.011,
        sole_mat=mat_obs_sl, trim_mat=mat_silver, trim_band=0.015,
    )
    hero.extract_shell(
        "BPBracers",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.905 <= rz <= 1.015),
        mat_obs, offset=0.0045, thickness=0.006, smooth_iters=2,
    )
    hero.extract_shell(
        "BPBracerTrim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.998 <= rz <= 1.016),
        mat_silver, offset=0.0085, thickness=0.0045, smooth_iters=2,
    )

    # 4. TWIN SHARP SCULPTED MATTE-BLACK CAT EARS + RAZOR-SHARP GLOWING WHITE ALMOND CAT-EYE LENSES (`head`!)
    hc = hb["center"]
    hw = hb["width"] * 0.5
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        # Sharp sleek panther cat ears perched seamlessly on cowl crown!
        bm_ear = bmesh.new()
        eb_base = Vector((sgn * hw * 0.62, hc.y + 0.004 * hs, hb["max_z"] - 0.036 * hs))
        p_in    = eb_base + Vector((-sgn * 0.015 * hs, -0.018 * hs,  0.014 * hs))
        p_out   = eb_base + Vector(( sgn * 0.024 * hs, -0.006 * hs, -0.020 * hs))
        p_back  = eb_base + Vector(( sgn * 0.006 * hs,  0.032 * hs, -0.010 * hs))
        p_mid_f = eb_base + Vector(( sgn * 0.011 * hs, -0.008 * hs,  0.036 * hs))
        p_mid_o = eb_base + Vector(( sgn * 0.029 * hs,  0.008 * hs,  0.022 * hs))
        p_mid_b = eb_base + Vector(( sgn * 0.012 * hs,  0.034 * hs,  0.028 * hs))
        p_tip   = eb_base + Vector(( sgn * 0.026 * hs,  0.026 * hs,  0.068 * hs))

        r0 = [bm_ear.verts.new(p) for p in (p_in, p_out, p_back)]
        r1 = [bm_ear.verts.new(p) for p in (p_mid_f, p_mid_o, p_mid_b)]
        if sgn < 0:
            r0 = list(reversed(r0))
            r1 = list(reversed(r1))
        vt = bm_ear.verts.new(p_tip)
        bm_ear.faces.new(list(reversed(r0)))
        for k in range(3):
            nk = (k + 1) % 3
            bm_ear.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            bm_ear.faces.new((r1[k], r1[nk], vt))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BPCatEar_{sname}", bm_ear, mat_obs, smooth=False), "head")

        # Sharp narrow white glowing almond cat-eye lenses positioned FLUSH outside the measured cowl eyelid surface!
        eye_c = hb["eye_l"] if sname == "L" else hb["eye_r"]
        surf_y = (eye_surf_y_l if sname == "L" else eye_surf_y_r) - 0.0035 * hs
        bm_e = bmesh.new()
        p_in_e  = Vector((eye_c.x - sgn * 0.0145 * hs, surf_y - 0.0010 * hs, eye_c.z - 0.0036 * hs))
        p_b1    = Vector((eye_c.x - sgn * 0.0015 * hs, surf_y - 0.0022 * hs, eye_c.z - 0.0046 * hs))
        p_b2    = Vector((eye_c.x + sgn * 0.0115 * hs, surf_y + 0.0022 * hs, eye_c.z - 0.0012 * hs))
        p_out_e = Vector((eye_c.x + sgn * 0.0230 * hs, surf_y + 0.0110 * hs, eye_c.z + 0.0068 * hs))
        p_t2    = Vector((eye_c.x + sgn * 0.0110 * hs, surf_y + 0.0032 * hs, eye_c.z + 0.0056 * hs))
        p_t1    = Vector((eye_c.x - sgn * 0.0015 * hs, surf_y - 0.0016 * hs, eye_c.z + 0.0020 * hs))
        fr = [bm_e.verts.new(p) for p in (p_in_e, p_b1, p_b2, p_out_e, p_t2, p_t1)]
        bk = [bm_e.verts.new(p + Vector((0.0, 0.009 * hs, 0.0))) for p in (p_in_e, p_b1, p_b2, p_out_e, p_t2, p_t1)]
        if sgn < 0:
            fr = list(reversed(fr))
            bk = list(reversed(bk))
        bm_e.faces.new(fr)
        bm_e.faces.new(list(reversed(bk)))
        for k in range(len(fr)):
            nk = (k + 1) % len(fr)
            bm_e.faces.new((fr[k], bk[k], bk[nk], fr[nk]))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BPEyeLens_{sname}", bm_e, mat_eye_w, smooth=True), "head")

    # 5. SCULPTED CEREMONIAL 7-CLAW SILVER WAKANDAN NECKLACE CURVING CLEANLY AROUND COLLARBONE (`chest`!)
    body_vs = [v.co for v in hero.body.data.vertices]
    collar_pts = []
    n_arc = 15
    for i in range(n_arc):
        u = (i / float(n_arc - 1)) * 2.0 - 1.0
        cx = u * 0.118 * hs
        cz = (1.334 + 0.048 * (u * u)) * hs
        near = [p.y for p in body_vs if abs(p.x - cx) < 0.018 * hs and abs(p.z - cz) < 0.022 * hs and p.y < 0.03 * hs]
        cy = (min(near) if near else (-0.115 + 0.075 * u * u) * hs) - 0.004 * hs
        collar_pts.append(Vector((cx, cy, cz)))

    hero.attach_rigid_to_bone(
        _build_spline_tube("BPNecklaceCord", collar_pts, [0.0068 * hs] * len(collar_pts), mat_obs, segs=8, samples_per_seg=2),
        "chest",
    )

    tooth_u = [-0.72, -0.48, -0.24, 0.00, 0.24, 0.48, 0.72]
    for ti, tu in enumerate(tooth_u):
        tx = tu * 0.115 * hs
        tz = (1.334 + 0.048 * (tu * tu)) * hs
        near = [p.y for p in body_vs if abs(p.x - tx) < 0.016 * hs and abs(p.z - tz) < 0.020 * hs and p.y < 0.02 * hs]
        ty = (min(near) if near else (-0.115 + 0.075 * tu * tu) * hs) - 0.006 * hs
        root_p = Vector((tx, ty, tz))
        scale_f = 1.0 - 0.32 * abs(tu)
        t_len = 0.058 * scale_f * hs
        down_dir = Vector((tu * 0.24, -0.26, -0.94)).normalized()
        tip_p = root_p + down_dir * t_len
        mid_p = root_p.lerp(tip_p, 0.48) + Vector((0.0, -0.007 * hs, 0.0))

        hero.attach_rigid_to_bone(add_sphere_part(f"BPToothCap_{ti}", root_p, 0.0085 * hs, mat_silver, segs=8, rings=6), "chest")
        hero.attach_rigid_to_bone(
            _build_spline_tube(
                f"BPNeckTooth_{ti}", [root_p, mid_p, tip_p],
                [0.0078 * scale_f * hs, 0.0058 * scale_f * hs, 0.0012 * hs],
                mat_silver, segs=8, samples_per_seg=3, aspect=(0.82, 1.15),
            ),
            "chest",
        )

    # 6. GLEAMING RAZOR-SHARP SILVER VIBRANIUM FINGERTIP CLAWS ON BOTH CLAWED HANDS (`hand.L` & `hand.R`)!
    me = hero.body.data
    fs_verts = {}
    for pi, poly in enumerate(me.polygons):
        s = fs_verts.setdefault(hero.poly_fs[pi], set())
        for vi in poly.vertices:
            s.add(vi)

    for side in ("L", "R"):
        bm_cl = bmesh.new()
        for fname in ("thumb", "index", "middle", "ring", "pinky"):
            f_ids = FINGER_SETS[side][fname]
            mid_vs = fs_verts.get(f_ids[2], set())
            tip_vs = fs_verts.get(f_ids[3], set())
            if not mid_vs or not tip_vs:
                continue
            c_mid = sum((me.vertices[vi].co for vi in mid_vs), Vector()) / len(mid_vs)
            c_tip = sum((me.vertices[vi].co for vi in tip_vs), Vector()) / len(tip_vs)
            f_dir = (c_tip - c_mid).normalized()
            root_pt = max((me.vertices[vi].co for vi in tip_vs), key=lambda p: (p - c_mid).dot(f_dir)) - f_dir * (0.004 * hs)
            c_len = (0.036 if fname == "thumb" else (0.046 if fname == "middle" else 0.042)) * hs
            palm_n = hero.get_hand_frame(side)["palm_normal"]
            p0 = root_pt
            p1 = root_pt + f_dir * (c_len * 0.45) + palm_n * (0.004 * hs)
            p2 = root_pt + f_dir * c_len + palm_n * (0.014 * hs)

            ref = palm_n if abs(f_dir.dot(palm_n)) < 0.85 else Vector((0, 0, 1))
            lat = f_dir.cross(ref).normalized()
            up_c = lat.cross(f_dir).normalized()
            r0_w, r0_h = 0.0036 * hs, 0.0048 * hs
            r1_w, r1_h = 0.0024 * hs, 0.0034 * hs
            ring0 = [
                bm_cl.verts.new(p0 + up_c * r0_h),
                bm_cl.verts.new(p0 + lat * r0_w),
                bm_cl.verts.new(p0 - up_c * r0_h),
                bm_cl.verts.new(p0 - lat * r0_w),
            ]
            ring1 = [
                bm_cl.verts.new(p1 + up_c * r1_h),
                bm_cl.verts.new(p1 + lat * r1_w),
                bm_cl.verts.new(p1 - up_c * r1_h),
                bm_cl.verts.new(p1 - lat * r1_w),
            ]
            vtip = bm_cl.verts.new(p2)
            bm_cl.faces.new(list(reversed(ring0)))
            for k in range(4):
                nk = (k + 1) % 4
                bm_cl.faces.new((ring0[k], ring0[nk], ring1[nk], ring1[k]))
                bm_cl.faces.new((ring1[k], ring1[nk], vtip))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"BPVibClaws_{side}", bm_cl, mat_claw, smooth=False), f"hand.{side}")

    # 7. DEEP COILED FELINE PREDATORY PROWL POSE
    pose_angles = {
        "pelvis": (-22,  16, 0),
        "spine":  (-14,  12, 0),
        "chest":  (-10,  10, 0),
        "neck":   ( 18, -12, 0),
        "head":   ( 24, -22, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.24 * hs, -0.23 * hs, 0.09 * hs),
            "pole":   ( 0.40 * hs, -0.76 * hs, 0.45 * hs),
        },
        "leg.R": {
            "target": (-0.24 * hs,  0.20 * hs, 0.09 * hs),
            "pole":   (-0.38 * hs, -0.34 * hs, 0.45 * hs),
        },
        "arm.R": {
            "target": (-0.24 * hs, -0.58 * hs, 0.88 * hs),
            "pole":   (-0.56 * hs, -0.02 * hs, 0.78 * hs),
            "hand_euler": (-18.0, 0.0, 0.0),
        },
        "arm.L": {
            "target": ( 0.42 * hs, -0.26 * hs, 1.24 * hs),
            "pole":   ( 0.66 * hs,  0.16 * hs, 0.94 * hs),
            "hand_euler": (16.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.87,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.30 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -20.0, "L": 24.0},
    )

    # 8. WAKANDAN DARK OBSIDIAN ROCK PLINTH WITH RECESSED DEEP-VIOLET VIBRANIUM VEINS & CRYSTAL CLUSTERS!
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    plinth_xy = (fb["center"].x, fb["center"].y)
    ox, oy = plinth_xy
    hero.add_post_prop(_add_layered_rock_plinth("BPObsidianPlinth", 0.425, 0.058, mat_rock, center_xy=plinth_xy, segs=12))

    # Stepped craggy obsidian rock slabs seated flush on top deck so veins nestle naturally into cracks!
    fL = bones["foot.L"]["head"]
    fR = bones["foot.R"]["head"]
    crag_specs = [
        (-0.22, -0.18, 0.056, (0.14, 0.11, 0.022), (4, -6, 32)),
        ( 0.24,  0.16, 0.056, (0.14, 0.12, 0.024), (-5, 5, -24)),
        ( 0.00,  0.22, 0.055, (0.16, 0.10, 0.020), (3, 4, 15)),
        (-0.04, -0.24, 0.055, (0.15, 0.09, 0.018), (-3, -4, -18)),
    ]
    for ci, (cx, cy, cz, dims, rot3) in enumerate(crag_specs):
        px, py = ox + cx, oy + cy
        if math.hypot(px - fL.x, py - fL.y) < 0.12 or math.hypot(px - fR.x, py - fR.y) < 0.12:
            continue
        hero.add_post_prop(add_faceted_box(f"BPObsCrag_{ci}", Vector((px, py, cz)), dims, rot_deg(*rot3), mat_rock_dk, bevel=0.006))

    # Fine jagged deep-royal-violet Vibranium energy fissures recessed cleanly along the dark rock surface!
    vein_paths = [
        [Vector((ox - 0.30, oy - 0.14, 0.057)), Vector((ox - 0.16, oy - 0.11, 0.058)), Vector((ox - 0.04, oy - 0.03, 0.059)), Vector((ox + 0.08, oy + 0.06, 0.059)), Vector((ox + 0.25, oy + 0.18, 0.057))],
        [Vector((ox - 0.04, oy - 0.03, 0.059)), Vector((ox - 0.09, oy + 0.14, 0.058)), Vector((ox - 0.15, oy + 0.29, 0.056))],
        [Vector((ox - 0.16, oy - 0.11, 0.058)), Vector((ox - 0.03, oy - 0.25, 0.057))],
    ]
    for vi, vp in enumerate(vein_paths):
        hero.add_post_prop(_build_spline_tube(
            f"BPVibVein_{vi}", vp, [0.0040] * len(vp),
            mat_vib_vein, segs=6, samples_per_seg=2, aspect=(1.4, 0.38),
        ))

    # Multi-shard deep royal-violet Vibranium crystal clusters erupting from outer rock flanks!
    cryst_clusters = [
        (ox - 0.29, oy - 0.18, 0.054, ( 18, -22,  35), 0.105, 0.024),
        (ox - 0.24, oy - 0.24, 0.052, ( 28, -10,  65), 0.072, 0.017),
        (ox - 0.33, oy - 0.11, 0.050, (  8, -32,  15), 0.062, 0.015),
        (ox + 0.28, oy + 0.19, 0.054, (-20,  24, -40), 0.112, 0.025),
        (ox + 0.23, oy + 0.26, 0.052, (-12,  32, -15), 0.078, 0.018),
        (ox + 0.32, oy + 0.11, 0.050, (-28,  18, -62), 0.064, 0.015),
        (ox + 0.31, oy - 0.10, 0.052, ( 14,  28,  20), 0.082, 0.019),
        (ox - 0.15, oy + 0.30, 0.052, (-26, -18,  50), 0.086, 0.020),
    ]
    for ci, (cx, cy, cz, rxyz, ch, cr) in enumerate(cryst_clusters):
        bm_cr = bmesh.new()
        ret = bmesh.ops.create_cone(bm_cr, cap_ends=True, cap_tris=False, segments=6, radius1=cr, radius2=cr * 0.52, depth=ch * 0.72)
        bmesh.ops.transform(bm_cr, matrix=Matrix.Translation(Vector((0, 0, ch * 0.36))), verts=ret["verts"])
        ret2 = bmesh.ops.create_cone(bm_cr, cap_ends=True, cap_tris=False, segments=6, radius1=cr * 0.52, radius2=0.001, depth=ch * 0.36)
        bmesh.ops.transform(bm_cr, matrix=Matrix.Translation(Vector((0, 0, ch * 0.88))), verts=ret2["verts"])
        bmesh.ops.transform(bm_cr, matrix=Matrix.Translation(Vector((cx, cy, cz))) @ rot_deg(*rxyz).to_4x4(), verts=bm_cr.verts)
        hero.add_post_prop(_make_bmesh_obj(f"BPVibCrystal_{ci}", bm_cr, mat_vib_cryst, smooth=False))

    ground_scene_objects(hero.all_objs, 0.0)
    _print_export_stats("hero_black_panther", hero.all_objs)
    export_hero_dual("hero_black_panther", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_black_panther",
            os.path.join(models_dir, "hero_black_panther.glb"),
            os.path.join(audit_dir, "hero_black_panther_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 4. DEADPOOL — Merc with a Mouth (Athletic, height_mult=1.00)
# ===========================================================================

def _build_katana_in_hand(hero, side, mat_blade, mat_hilt, mat_wrap_red, mat_tsuba, reverse_grip=False):
    """Build a detailed curved steel katana anchored 100% locked inside `hand.{side}` via get_hand_frame!"""
    hs = hero.total_scale
    hf = hero.get_hand_frame(side)
    grip_c = hf["grip_center"]
    g_axis = hf["grip_axis"].normalized() * (-1.0 if reverse_grip else 1.0)
    f_dir  = hf["finger_dir"].normalized()

    edge_dir = (f_dir - g_axis * f_dir.dot(g_axis)).normalized()
    flat_nrm = g_axis.cross(edge_dir).normalized()
    sword_rot = Matrix((edge_dir, flat_nrm, g_axis)).transposed()

    # 1. Wrapped Tsuka Hilt + Crimson Under-Wrap + Bronze Pommel
    hilt_len = 0.245 * hs
    hilt_mid = grip_c - g_axis * (0.025 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(f"DPKatanaHilt_{side}", hilt_mid, 0.0145 * hs, 0.0155 * hs, hilt_len, sword_rot, mat_hilt, segs=12, bevel=0.002 * hs),
        f"hand.{side}",
    )
    for bi in range(-4, 5):
        bp = hilt_mid + g_axis * (bi * 0.023 * hs)
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"DPKatanaWrap_{side}_{bi}", bp, 0.0160 * hs, 0.0160 * hs, 0.009 * hs, sword_rot, mat_wrap_red if (bi % 2 == 0) else mat_hilt, segs=12, bevel=0.001 * hs),
            f"hand.{side}",
        )
    pommel_p = hilt_mid - g_axis * (hilt_len * 0.5 + 0.008 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(f"DPKatanaPommel_{side}", pommel_p, 0.0175 * hs, 0.0155 * hs, 0.018 * hs, sword_rot, mat_tsuba, segs=12, bevel=0.003 * hs),
        f"hand.{side}",
    )

    # 2. Oval Beveled Bronze Tsuba Handguard + Habaki Blade Collar
    tsuba_p = hilt_mid + g_axis * (hilt_len * 0.5 + 0.005 * hs)
    bm_ts = bmesh.new()
    ret_ts = bmesh.ops.create_cone(bm_ts, cap_ends=True, cap_tris=False, segments=18, radius1=0.036 * hs, radius2=0.036 * hs, depth=0.009 * hs)
    bmesh.ops.transform(bm_ts, matrix=Matrix.Translation(tsuba_p) @ sword_rot.to_4x4() @ Matrix.Diagonal((1.16, 0.84, 1.0, 1.0)), verts=ret_ts["verts"])
    hero.attach_rigid_to_bone(_make_bmesh_obj(f"DPKatanaTsuba_{side}", bm_ts, mat_tsuba, smooth=True), f"hand.{side}")

    habaki_p = tsuba_p + g_axis * (0.015 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_box(f"DPKatanaHabaki_{side}", habaki_p, (0.030 * hs, 0.013 * hs, 0.024 * hs), sword_rot, mat_tsuba, bevel=0.002 * hs),
        f"hand.{side}",
    )

    # 3. Gleaming Slightly-Curved Steel Katana Blade (beveled pentagonal cross-section + razor tip!)
    blade_len = 0.78 * hs
    blade_start = tsuba_p + g_axis * (0.024 * hs)
    bm_bl = bmesh.new()
    n_st = 14
    rings = []
    for i in range(n_st):
        t = i / float(n_st - 1)
        sori = -0.042 * hs * (t ** 1.85)
        w_b = (0.028 * (1.0 - 0.24 * t)) * hs
        th_b = (0.0068 * (1.0 - 0.35 * t)) * hs
        pt = blade_start + g_axis * (blade_len * t) + edge_dir * sori
        if i == n_st - 1:
            tip_p = blade_start + g_axis * (blade_len * 1.055) + edge_dir * (sori + 0.008 * hs)
            rings.append([bm_bl.verts.new(tip_p)])
        else:
            r_vs = [
                bm_bl.verts.new(pt + edge_dir * (w_b * 0.56)),
                bm_bl.verts.new(pt + edge_dir * (w_b * 0.05) + flat_nrm * (th_b * 0.55)),
                bm_bl.verts.new(pt - edge_dir * (w_b * 0.46) + flat_nrm * (th_b * 0.42)),
                bm_bl.verts.new(pt - edge_dir * (w_b * 0.46) - flat_nrm * (th_b * 0.42)),
                bm_bl.verts.new(pt + edge_dir * (w_b * 0.05) - flat_nrm * (th_b * 0.55)),
            ]
            rings.append(r_vs)
    for ri in range(len(rings) - 2):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(5):
            nk = (k + 1) % 5
            bm_bl.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_bl.faces.new(list(reversed(rings[0])))
    last_r = rings[-2]
    tip_v = rings[-1][0]
    for k in range(5):
        nk = (k + 1) % 5
        bm_bl.faces.new((last_r[k], last_r[nk], tip_v))
    hero.attach_rigid_to_bone(_make_bmesh_obj(f"DPKatanaBlade_{side}", bm_bl, mat_blade, smooth=False), f"hand.{side}")


def build_hero_deadpool(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="athletic",
        height_mult=1.00,
        hand_styles={"L": "grip", "R": "grip"},
        expression={"brow": 0.5},
    )
    hs = hero.total_scale

    # 1. Smooth taut cloth mask + measure head bounds BEFORE hiding raw Studio eyeballs!
    hero.smooth_mask_face(smooth_mouth=True, smooth_nose=0.38, smooth_ears=True)
    _flatten_mask_lips(hero)
    hb = hero.get_head_bounds()
    hero.shrink_head_for_helmet(amount=0.0, include_face=False, hide_eyes=True)

    # 2. Bold Matte Crimson-Red & Charcoal-Black Merc Bodysuit + Asymmetrical Expressive Comic Eyes (1024x1024 UV!)
    c_red   = hex_rgb01("#c41b25")
    c_red_d = hex_rgb01("#96131c")
    c_black = hex_rgb01("#181b22")
    c_blk_h = hex_rgb01("#252a36")
    c_white = hex_rgb01("#f8fafc")

    def paint_deadpool(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_red
        ax = np.abs(X)

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_uarm = np.isin(FS, [20, 21])
        is_farm = np.isin(FS, [11, 12])
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_thigh = np.isin(FS, [23, 24])
        is_shin = np.isin(FS, [15, 16])
        is_torso = (~is_head) & (~is_uarm) & (~is_farm) & (~is_hand) & (~is_thigh) & (~is_shin)

        chest_blk_flanks = is_torso & (Z > 0.94) & (Z < 1.38) & (ax > 0.072 + 0.020 * np.clip((Z - 1.10) / 0.25, 0.0, 1.0))
        trunks_blk = is_torso & (Z >= 0.76) & (Z <= 0.96)
        collar_blk = is_torso & (Z >= 1.375) & (Z < 1.445)
        arm_blk = is_uarm & ((Z < 1.185) | (NY > 0.15))
        farm_blk = is_farm & (Z > 0.975)
        # Clean crisp front crimson thigh panel (ZERO stray black specks along outer edge!)
        thigh_blk = is_thigh & ((Y > 0.005) | (ax < 0.088) | (Z < 0.505))
        shin_blk = is_shin | (Z < 0.38)

        blk_mask = chest_blk_flanks | trunks_blk | collar_blk | arm_blk | farm_blk | thigh_blk | shin_blk
        rgb[blk_mask] = c_black

        red_seam = is_torso & (~blk_mask) & (
            (np.abs(ax - 0.005) < 0.003)
            | (np.abs(Z - 1.185) < 0.0045)
            | (np.abs(Z - 1.055) < 0.0040)
        )
        rgb[red_seam] = c_red_d
        blk_hi = blk_mask & (np.abs(Z - 0.955) < 0.006)
        rgb[blk_hi] = c_blk_h

        # Iconic Deadpool Head Mask: Bold Crimson Cloth + Large Asymmetrical Black Teardrop Eye Patches + Squinting White Eyes!
        rgb[is_head] = c_red
        mask_seam = is_head & (np.abs(X) < 0.0024) & (Z > 1.635)
        rgb[mask_seam] = c_red_d

        front_h = is_head & (Y < -0.055)

        dx_l = X - 0.035
        dz_l = Z - 1.578
        c1, s1 = math.cos(math.radians(-18)), math.sin(math.radians(-18))
        u_l = dx_l * c1 - dz_l * s1
        v_l = dx_l * s1 + dz_l * c1
        patch_l = front_h & (X > 0.007) & (((u_l / 0.031) ** 2 + ((v_l - 0.004) / (0.045 + 0.35 * u_l)) ** 2) < 1.0)

        dx_r = -(X + 0.035)
        dz_r = Z - 1.576
        u_r = dx_r * c1 - dz_r * s1
        v_r = dx_r * s1 + dz_r * c1
        patch_r = front_h & (X < -0.007) & (((u_r / 0.030) ** 2 + ((v_r - 0.002) / (0.042 + 0.35 * u_r)) ** 2) < 1.0)

        rgb[patch_l | patch_r] = c_black

        # Crisp asymmetrical white comic eyes (slightly bolder & sharper!)
        we_l = front_h & patch_l & (
            (((u_l - 0.002) / 0.0190) ** 2 + ((v_l + 0.002) / 0.0108) ** 2) < 1.0
        ) & (v_l < 0.0074 + 0.14 * u_l)
        we_r = front_h & patch_r & (
            (((u_r - 0.002) / 0.0182) ** 2 + ((v_r + 0.002) / 0.0070) ** 2) < 1.0
        ) & (v_r < 0.0046 + 0.18 * u_r)

        rgb[we_l | we_r] = c_white

        return rgb

    hero.paint_body_uv_texture("hero_deadpool", paint_deadpool, res=1024, roughness=0.74, metallic=0.0, coat=0.0, mobile_mat_type=0)

    # PBR Materials
    mat_dp_red     = make_pbr_mat("DPMatteRed",    "#c41b25", metallic=0.0,  roughness=0.74, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_dp_black   = make_pbr_mat("DPMatteBlack",  "#181b22", metallic=0.02, roughness=0.74, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_dp_sole    = make_pbr_mat("DPBootSole",    "#0d1016", metallic=0.02, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_leather    = make_pbr_mat("DPLeatherBrn",  "#68391b", metallic=0.02, roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_leather_dk = make_pbr_mat("DPLeatherDk",   "#452410", metallic=0.02, roughness=0.76, coat=0.0, specular=0.20, mobile_mat_type=0)
    mat_steel      = make_pbr_mat("DPKatanaSteel", "#e2e8f0", metallic=0.94, roughness=0.18, coat=0.30, mobile_mat_type=1)
    _set_bsdf_roughness(mat_steel, 0.18, coat=0.30)
    mat_tsuba      = make_pbr_mat("DPBronzeTsuba", "#b88a44", metallic=0.86, roughness=0.28, coat=0.20, mobile_mat_type=1)
    mat_gunmetal   = make_pbr_mat("DPGunmetal",    "#333b48", metallic=0.82, roughness=0.32, coat=0.16, mobile_mat_type=1)
    mat_white_em   = make_pbr_mat("DPBuckleWhite", "#f8fafc", metallic=0.0,  roughness=0.40, coat=0.0, mobile_mat_type=0)

    # 3. Subtle Classic Pointed Cloth Mask Seam Nub at Back of Crown (`head` bone — compact & tight!)
    tip_base = Vector((0.0, hb["max_y"] - 0.032 * hs, hb["max_z"] - 0.034 * hs))
    tip_mid  = Vector((0.0, hb["max_y"] + 0.002 * hs, hb["max_z"] - 0.028 * hs))
    tip_end  = Vector((0.0, hb["max_y"] + 0.018 * hs, hb["max_z"] - 0.044 * hs))
    hero.attach_rigid_to_bone(
        _build_spline_tube("DPMaskTail", [tip_base, tip_mid, tip_end], [0.022 * hs, 0.013 * hs, 0.004 * hs], mat_dp_red, segs=10, samples_per_seg=3),
        "head",
    )

    # 4. Matte Black Combat Boots, Red-and-Black Tactical Gloves, Thigh Straps & Utility Belt!
    hero.build_fitted_boots(
        "DPBoots", mat_dp_black, top_z=0.37, cuff_flare=0.012,
        sole_mat=mat_dp_sole, trim_mat=mat_leather, trim_band=0.020,
    )
    hero.extract_shell(
        "DPGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 0.975),
        mat_dp_red, offset=0.004, thickness=0.0065, smooth_iters=2,
    )
    hero.extract_shell(
        "DPGloveCuffs",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.945 <= rz <= 0.988),
        mat_dp_black, offset=0.0095, thickness=0.007, cuff_z_band=(0.955, 0.988), cuff_flare=0.012, smooth_iters=2,
    )
    hero.extract_shell(
        "DPThighStraps",
        lambda rx, ry, rz, fs: (fs in (23, 24)) and (0.615 <= rz <= 0.670),
        mat_leather, offset=0.007, thickness=0.008, smooth_iters=2,
    )
    body_vs = [v.co for v in hero.body.data.vertices]
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        t_pts = [p for p in body_vs if (0.60 * hs < p.z < 0.68 * hs) and (sgn * p.x > 0.08 * hs)]
        if t_pts:
            tx = max(p.x for p in t_pts) if sgn > 0 else min(p.x for p in t_pts)
            ty = sum(p.y for p in t_pts) / len(t_pts)
            tz = 0.642 * hs
        else:
            tx, ty, tz = sgn * 0.195 * hs, -0.01 * hs, 0.642 * hs
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPThighPouch1_{side}", Vector((tx + sgn * 0.014 * hs, ty - 0.022 * hs, tz)), (0.028 * hs, 0.044 * hs, 0.072 * hs), rot_deg(0, 0, sgn * 8), mat_leather, bevel=0.005 * hs),
            f"thigh.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPThighPouch2_{side}", Vector((tx + sgn * 0.013 * hs, ty + 0.028 * hs, tz + 0.005 * hs)), (0.026 * hs, 0.038 * hs, 0.062 * hs), rot_deg(0, 0, -sgn * 6), mat_leather_dk, bevel=0.004 * hs),
            f"thigh.{side}",
        )

    # 5. CHUNKY MULTI-POUCH UTILITY BELT + CRISP ROUND RED-AND-BLACK DEADPOOL EMBLEM BUCKLE (`pelvis`!)
    hero.extract_shell(
        "DPBeltBase",
        lambda rx, ry, rz, fs: (0.935 <= rz <= 0.996) and (abs(rx) < 0.205) and (not (fs in (11, 12, 20, 21))),
        mat_leather_dk, offset=0.008, thickness=0.011, smooth_iters=2,
    )
    bz = 0.966 * hs
    belt_vs = [p for p in body_vs if abs(p.z - bz) < 0.025 * hs and abs(p.x) < 0.22 * hs]
    y_front = min((p.y for p in belt_vs if abs(p.x) < 0.04 * hs), default=-0.135 * hs)

    b_c = Vector((0.0, y_front - 0.019 * hs, bz))
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("DPBuckleRim", b_c + Vector((0, 0.002 * hs, 0)), 0.046 * hs, 0.046 * hs, 0.015 * hs, rot_deg(90, 0, 0), mat_gunmetal, segs=22, bevel=0.003 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("DPBuckleRed", b_c - Vector((0, 0.002 * hs, 0)), 0.039 * hs, 0.039 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_dp_red, segs=22, bevel=0.002 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("DPBuckleStripe", b_c - Vector((0, 0.008 * hs, 0)), (0.012 * hs, 0.008 * hs, 0.074 * hs), None, mat_dp_black, bevel=0.0015 * hs),
        "pelvis",
    )
    for esgn in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPBuckleEye_{esgn:+.0f}", b_c + Vector((esgn * 0.017 * hs, -0.009 * hs, 0.002 * hs)), (0.013 * hs, 0.006 * hs, 0.007 * hs), rot_deg(0, esgn * 16, 0), mat_white_em, bevel=0.001 * hs),
            "pelvis",
        )

    pouch_angles_deg = [-145, -108, -72, -38, 38, 72, 108, 145]
    for pi, ang_d in enumerate(pouch_angles_deg):
        ang = math.radians(ang_d)
        dx, dy = math.sin(ang), -math.cos(ang)
        cand = [p for p in belt_vs if (p.x * dx + (p.y + 0.01 * hs) * dy) > 0.05 * hs and abs(p.x * dy - (p.y + 0.01 * hs) * dx) < 0.045 * hs]
        r_surf = max(((p.x * dx + (p.y + 0.01 * hs) * dy) for p in cand), default=0.145 * hs)
        p_pos = Vector((dx * (r_surf + 0.018 * hs), -0.01 * hs + dy * (r_surf + 0.018 * hs), bz))
        p_rot = rot_deg(0, 0, ang_d)
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPBeltPouch_{pi}", p_pos, (0.044 * hs, 0.030 * hs, 0.062 * hs), p_rot, mat_leather if (pi % 2 == 0) else mat_leather_dk, bevel=0.005 * hs),
            "pelvis",
        )
        hero.attach_rigid_to_bone(
            add_sphere_part(f"DPBeltSnap_{pi}", p_pos + Vector((dx * 0.016 * hs, dy * 0.016 * hs, 0.006 * hs)), 0.0055 * hs, mat_gunmetal, segs=8, rings=6),
            "pelvis",
        )

    # 6. SCULPTED BROWN LEATHER CROSS-CHEST HARNESS (`chest` bone)
    def _surface_curve_pts(is_front, diag_sgn):
        pts_c = []
        n_s = 9
        for i in range(n_s):
            u = (i / float(n_s - 1)) * 2.0 - 1.0
            cx = diag_sgn * u * 0.125 * hs
            cz = (1.185 + u * 0.175) * hs
            if is_front:
                cand = [p.y for p in body_vs if abs(p.x - cx) < 0.022 * hs and abs(p.z - cz) < 0.026 * hs and p.y < 0.01 * hs]
                cy = (min(cand) if cand else -0.132 * hs) - 0.006 * hs
            else:
                cand = [p.y for p in body_vs if abs(p.x - cx) < 0.022 * hs and abs(p.z - cz) < 0.026 * hs and p.y > -0.01 * hs]
                cy = (max(cand) if cand else 0.105 * hs) + 0.006 * hs
            pts_c.append(Vector((cx, cy, cz)))
        return pts_c

    for dsgn, dname in ((1.0, "A"), (-1.0, "B")):
        f_pts = _surface_curve_pts(True, dsgn)
        b_pts = _surface_curve_pts(False, dsgn)
        sh_top_x = dsgn * 0.120 * hs
        sh_cands = [p.z for p in body_vs if abs(p.x - sh_top_x) < 0.025 * hs and abs(p.y) < 0.05 * hs and p.z > 1.32 * hs]
        sh_top_z = (max(sh_cands) if sh_cands else 1.395 * hs) + 0.008 * hs
        full_strap = f_pts + [Vector((sh_top_x, -0.01 * hs, sh_top_z))] + list(reversed(b_pts))
        hero.attach_rigid_to_bone(
            _build_spline_tube(f"DPChestStrap_{dname}", full_strap, [0.0145 * hs] * len(full_strap), mat_leather, segs=8, samples_per_seg=2, aspect=(1.55, 0.40)),
            "chest",
        )

    ch_mid_y = min((p.y for p in body_vs if abs(p.x) < 0.03 * hs and abs(p.z - 1.19 * hs) < 0.03 * hs and p.y < 0), default=-0.135 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("DPHarnessRing", Vector((0.0, ch_mid_y - 0.014 * hs, 1.19 * hs)), 0.024 * hs, 0.024 * hs, 0.010 * hs, rot_deg(90, 0, 0), mat_gunmetal, segs=16, bevel=0.002 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("DPChestPouch", Vector((0.072 * hs, ch_mid_y - 0.008 * hs, 1.275 * hs)), (0.036 * hs, 0.024 * hs, 0.054 * hs), rot_deg(0, -34, 8), mat_leather_dk, bevel=0.004 * hs),
        "chest",
    )

    # 7. DUAL CROSSED BACK SCABBARDS (`X` ACROSS UPPER BACK, `chest` BONE!)
    back_y_pts = [p.y for p in body_vs if abs(p.x) < 0.12 * hs and (1.12 * hs < p.z < 1.36 * hs) and p.y > 0]
    back_surf_y = max(back_y_pts) if back_y_pts else 0.115 * hs
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        scab_z_off = 0.016 * hs if sgn > 0 else 0.0
        scab_c = Vector((0.0, back_surf_y + 0.028 * hs + scab_z_off, 1.225 * hs))
        scab_rot = rot_deg(6, sgn * 36, 0)
        scab_dir = (scab_rot @ Vector((0, 0, 1))).normalized()
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPScabbard_{sname}", scab_c, (0.038 * hs, 0.022 * hs, 0.72 * hs), scab_rot, mat_dp_black, bevel=0.004 * hs),
            "chest",
        )
        mouth_p = scab_c + scab_dir * (0.335 * hs)
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPScabCollar_{sname}", mouth_p, (0.044 * hs, 0.028 * hs, 0.075 * hs), scab_rot, mat_dp_red, bevel=0.004 * hs),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPScabMouthRim_{sname}", scab_c + scab_dir * (0.372 * hs), (0.046 * hs, 0.030 * hs, 0.014 * hs), scab_rot, mat_tsuba, bevel=0.002 * hs),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DPScabTip_{sname}", scab_c - scab_dir * (0.358 * hs), (0.041 * hs, 0.024 * hs, 0.030 * hs), scab_rot, mat_tsuba, bevel=0.003 * hs),
            "chest",
        )

    # 8. TWIN GLEAMING CURVED STEEL KATANAS LOCKED 100% INSIDE BOTH HANDS!
    # Left katana held in badass cocky outward-upward reverse-slash or outward diagonal sweep — ZERO crossing face/neck!
    _build_katana_in_hand(hero, "L", mat_steel, mat_dp_black, mat_dp_red, mat_tsuba, reverse_grip=False)
    _build_katana_in_hand(hero, "R", mat_steel, mat_dp_black, mat_dp_red, mat_tsuba, reverse_grip=False)

    # 9. BADASS COCKY TWIN-SLASH LUNGING POSE (Both katanas sweeping dramatically OUTWARD & CLEAR of face/chest!)
    pose_angles = {
        "pelvis": (-14,  14,  0),
        "spine":  ( -8,  10,  0),
        "chest":  ( -6,  12,  0),
        "neck":   ( 10, -12,  0),
        "head":   ( 12, -24, -6),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.24 * hs, -0.26 * hs, 0.09 * hs),
            "pole":   ( 0.36 * hs, -0.78 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.23 * hs,  0.22 * hs, 0.09 * hs),
            "pole":   (-0.34 * hs, -0.34 * hs, 0.46 * hs),
        },
        # Right katana slashed aggressively forward-outward-up (gleaming curved blade angled cleanly away from torso!)
        "arm.R": {
            "target": (-0.42 * hs, -0.44 * hs, 0.92 * hs),
            "pole":   (-0.66 * hs,  0.08 * hs, 0.86 * hs),
            "hand_euler": (18.0, 0.0, 42.0),
        },
        # Left katana raised in badass asymmetric slash-guard sweeping UPWARD & OUTWARD-LEFT (+X, +Z)!
        "arm.L": {
            "target": ( 0.46 * hs, -0.34 * hs, 1.06 * hs),
            "pole":   ( 0.68 * hs,  0.10 * hs, 0.90 * hs),
            "hand_euler": (14.0, 0.0, -44.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.87,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.20 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 36.0, "L": -36.0},
    )

    # Diagnostic check: confirm both katana blades sweep cleanly AWAY from head/chest
    for s in ("L", "R"):
        bl_b = hero.get_posed_mesh_bounds(lambda n, sd=s: n == f"DPKatanaBlade_{sd}")
        hl_b = hero.get_posed_mesh_bounds(lambda n, sd=s: n == f"DPKatanaHilt_{sd}")
        print(f"[DEADPOOL BLADE {s}] Hilt->{hl_b['center']} BladeDir={(bl_b['center'] - hl_b['center']).normalized()}")

    # 10. CRACKED URBAN STREET / RUBBLE PLINTH CENTERED CLEANLY UNDER BOTH BOOTS (radius=0.41 <= 0.42!)
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    plinth_xy = (fb["center"].x, fb["center"].y)
    ox, oy = plinth_xy
    mat_asphalt = make_pbr_mat("DPAsphalt",    "#262b35", metallic=0.02, roughness=0.86, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_curb    = make_pbr_mat("DPConcrete",   "#464f5e", metallic=0.02, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_crack   = make_pbr_mat("DPCrackDark",  "#14171e", metallic=0.02, roughness=0.90, coat=0.0, specular=0.14, mobile_mat_type=0)
    mat_brick   = make_pbr_mat("DPBrick",      "#9c4132", metallic=0.02, roughness=0.82, coat=0.0, specular=0.18, mobile_mat_type=0)

    hero.add_post_prop(_add_diorama_disc("DPStreetBase", 0.41, 0.056, mat_asphalt, center_xy=plinth_xy, segs=22, z_base=0.0, bevel=0.008))

    # Realistic cracked street curb segment along rear-right rim + dark asphalt fracture lines!
    fL = bones["foot.L"]["head"]
    fR = bones["foot.R"]["head"]
    curb_pts = [
        ( 0.24,  0.18, 0.056, (0.18, 0.10, 0.024), -32),
        (-0.22, -0.20, 0.056, (0.16, 0.09, 0.022),  38),
    ]
    for ci, (cx, cy, cz, dims, rz) in enumerate(curb_pts):
        px, py = ox + cx, oy + cy
        if math.hypot(px - fL.x, py - fL.y) < 0.13 or math.hypot(px - fR.x, py - fR.y) < 0.13:
            continue
        hero.add_post_prop(add_faceted_box(f"DPCurb_{ci}", Vector((px, py, cz)), dims, rot_deg(0, 0, rz), mat_curb, bevel=0.005))

    crack_paths = [
        [Vector((ox - 0.30, oy - 0.08, 0.057)), Vector((ox - 0.08, oy - 0.03, 0.057)), Vector((ox + 0.12, oy + 0.06, 0.057)), Vector((ox + 0.30, oy + 0.10, 0.057))],
        [Vector((ox - 0.08, oy - 0.03, 0.057)), Vector((ox - 0.02, oy + 0.22, 0.057))],
    ]
    for ci, cp in enumerate(crack_paths):
        hero.add_post_prop(_build_spline_tube(f"DPStreetCrack_{ci}", cp, [0.0045] * len(cp), mat_crack, segs=6, samples_per_seg=2, aspect=(1.5, 0.35)))

    rubble_specs = [
        (-0.24, -0.18, 0.068, (0.080, 0.048, 0.030), ( 6, -8,  28), mat_curb),
        (-0.18, -0.25, 0.066, (0.064, 0.038, 0.022), (-4,  6, -16), mat_brick),
        ( 0.25,  0.14, 0.070, (0.078, 0.046, 0.028), ( 5,  5, -36), mat_curb),
        ( 0.15,  0.24, 0.066, (0.062, 0.036, 0.022), (-3, -5,  18), mat_brick),
        (-0.04,  0.27, 0.067, (0.070, 0.042, 0.024), ( 4,  3,  42), mat_curb),
        ( 0.27, -0.05, 0.065, (0.056, 0.032, 0.020), (-6,  4, -52), mat_brick),
    ]
    for ri, (rx, ry, rz, dims, rot3, rmat) in enumerate(rubble_specs):
        px, py = ox + rx, oy + ry
        if math.hypot(px - fL.x, py - fL.y) < 0.125 or math.hypot(px - fR.x, py - fR.y) < 0.125:
            continue
        hero.add_post_prop(add_faceted_box(
            f"DPRubble_{ri}", Vector((px, py, rz)), dims, rot_deg(*rot3), rmat, bevel=0.004,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _print_export_stats("hero_deadpool", hero.all_objs)
    export_hero_dual("hero_deadpool", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1850)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_deadpool",
            os.path.join(models_dir, "hero_deadpool.glb"),
            os.path.join(audit_dir, "hero_deadpool_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())

    tasks = [
        ("hero_silver_surfer",  build_hero_silver_surfer),
        ("hero_captain_marvel", build_hero_captain_marvel),
        ("hero_black_panther",  build_hero_black_panther),
        ("hero_deadpool",       build_hero_deadpool),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 10] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 10] DONE!")


if __name__ == "__main__":
    main()
