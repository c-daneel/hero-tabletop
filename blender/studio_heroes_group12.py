"""
HERO-TABLETOP — Studio Heroes Group 12 (Speedster, Asgardian Warrior & Heavy Armor, Blender 5.2.1):
  1. hero_quicksilver (Agile — Pietro Maximoff: Swept-Back Wing-Tuft Silver-White Hair, Cobalt/Cyan-Teal &
                       Silver Lightning Speedster Suit, Mid-Sprint Dash, Translucent Cyan-Silver Sonic Trails)
  2. hero_valkyrie    (Female Heroic — Brunnhilde of Asgard: Twin Sculpted Golden Braids & Silver Winged
                       Circlet, Obsidian Bodice w/ Twin Silver Breastplate Discs, Royal-Blue Cape,
                       Dragonfang Broadsword & Ornate Asgardian Buckler Shield, Bifrost Marble Plinth)
  3. hero_war_machine (Heroic — James Rhodes: Heavy Matte Gunmetal & Brushed Titanium-Silver Combat Armor,
                       Angular Crimson-Eye Faceplate & Hex Arc Reactor, Solid Dorsal Backpack Pylon w/
                       6-Barrel Rotary Minigun, 6-Tube Missile Pod & Twin Wrist Cannons, Stark Steel Deck)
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
    add_tapered_curve_mesh,
    apply_modifiers,
    enforce_body_clearance,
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
    build_flowing_cape,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Sculpting, Spline, Hard-Surface & Verification Utilities
# ---------------------------------------------------------------------------

def _bezier3(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        p0 * (u * u * u)
        + p1 * (3.0 * u * u * t)
        + p2 * (3.0 * u * t * t)
        + p3 * (t * t * t)
    )


def _catmull_rom(pts, samples_per_seg=4):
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
    else:
        for p in obj.data.polygons:
            p.use_smooth = False
    return obj


def _solidify_and_apply(obj, thickness=0.0, offset=1.0, subsurf=0, bevel_w=0.0, edge_split_deg=None, smooth=True):
    if thickness > 1e-5:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = thickness
        sol.offset = offset
        sol.use_rim = True
        sol.use_even_offset = False
    if bevel_w > 1e-5:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel_w
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(24.0)
    if subsurf > 0:
        ss = obj.modifiers.new("Subsurf", 'SUBSURF')
        ss.levels = subsurf
        ss.render_levels = subsurf
    if edge_split_deg is not None:
        es = obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
        es.use_edge_angle = True
        es.split_angle = math.radians(edge_split_deg)
    apply_modifiers(obj)
    if smooth:
        set_smooth(obj)
    else:
        for p in obj.data.polygons:
            p.use_smooth = False
    return obj


def _loft_tube(bm, pts, rads, segs=10, aspect_x=1.0, aspect_y=1.0, cap_start=True, cap_end=True, taper_tip=False, up_hint=None):
    """Parallel-transport smooth tubular loft along a 3D polyline (zero twist kinks!)."""
    n = len(pts)
    if n < 2:
        return
    tangents = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized() if t.length > 1e-6 else Vector((0, 0, 1)))

    ref = up_hint.normalized() if (up_hint is not None and up_hint.length > 1e-5) else Vector((0, 1, 0))
    if abs(tangents[0].dot(ref)) > 0.92:
        ref = Vector((1, 0, 0)) if abs(tangents[0].x) < 0.85 else Vector((0, 0, 1))
    ax = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    ay = tangents[0].cross(ax).normalized()

    rings = []
    for i, (pt, rad, td) in enumerate(zip(pts, rads, tangents)):
        if i > 0:
            q = tangents[i - 1].rotation_difference(td)
            ax = (q @ ax)
            ax = (ax - td * ax.dot(td)).normalized()
            ay = td.cross(ax).normalized()
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            v_pos = pt + ax * (math.cos(a) * rad * aspect_x) + ay * (math.sin(a) * rad * aspect_y)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for ri in range(n - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        if taper_tip:
            tip = bm.verts.new(pts[-1] + tangents[-1] * max(0.002, rads[-1] * 0.95))
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((rings[-1][k], rings[-1][nk], tip))
        else:
            bm.faces.new(rings[-1])


def _build_spline_tube(
    name,
    ctrl_pts,
    ctrl_rads,
    mat,
    segs=10,
    samples_per_seg=4,
    aspect=(1.0, 1.0),
    twist_turns=0.0,
    cap_start=True,
    cap_end=True,
    taper_tip=True,
    min_z_clamp=None,
    up_hint=None,
):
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
            ref = Vector(up_hint).normalized() if up_hint is not None else (Vector((0, 0, 1)) if abs(tdir.z) < 0.85 else Vector((1, 0, 0)))
            if abs(tdir.dot(ref)) > 0.92:
                ref = Vector((1, 0, 0)) if abs(tdir.x) < 0.85 else Vector((0, 1, 0))
            ax = ref.cross(tdir).normalized()
        else:
            ax = prev_ax - tdir * prev_ax.dot(tdir)
            if ax.length < 1e-4:
                ref = Vector((0, 0, 1)) if abs(tdir.z) < 0.85 else Vector((1, 0, 0))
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
            v = pt + (ax_r * (math.cos(a) * aspect[0]) + ay_r * (math.sin(a) * aspect[1])) * rad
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
        if taper_tip:
            tip_dir = (pts[-1] - pts[-2]).normalized()
            tip_p = pts[-1] + tip_dir * (rads[-1] * 1.1)
            if min_z_clamp is not None and tip_p.z < min_z_clamp:
                tip_p.z = min_z_clamp
            tip_v = bm.verts.new(tip_p)
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((rings[-1][k], rings[-1][nk], tip_v))
        else:
            bm.faces.new(rings[-1])

    return _make_bmesh_obj(name, bm, mat, smooth=True)


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=32, arc_frac=1.0):
    bm = bmesh.new()
    n = max(8, int(round(segs * arc_frac)))
    closed = arc_frac >= 0.995
    rings = []
    for i in range(n + (0 if closed else 1)):
        t = i / float(segs)
        ang = 2.0 * math.pi * t
        ca, sa = math.cos(ang), math.sin(ang)
        rad_dir = Vector((ca, sa, 0.0))
        c_pt = Vector((ca * radius, sa * radius, 0.0))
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


def _add_diorama_disc(name, radius, height, mat, center_xy=(0.0, 0.0), segs=24, z_base=0.0, bevel=0.008):
    return add_faceted_cylinder(
        name,
        Vector((center_xy[0], center_xy[1], z_base + height * 0.5)),
        radius * 1.025,
        radius,
        height,
        None,
        mat,
        segs=segs,
        bevel=bevel,
        smooth=False,
    )


def _clip_poly_halfplane(poly, ox, oy, nx, ny):
    """Clip a 2D convex polygon to the half-plane (x - ox)*nx + (y - oy)*ny >= 0."""
    if len(poly) < 3:
        return []
    out = []
    s = poly[-1]
    ds = (s[0] - ox) * nx + (s[1] - oy) * ny
    for e in poly:
        de = (e[0] - ox) * nx + (e[1] - oy) * ny
        if de >= -1e-9:
            if ds < -1e-9:
                t = ds / (ds - de)
                out.append((s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1])))
            out.append(e)
        elif ds >= -1e-9:
            t = ds / (ds - de)
            out.append((s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1])))
        s, ds = e, de
    cleaned = []
    for p in out:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 1e-5:
            cleaned.append(p)
    if len(cleaned) >= 2 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= 1e-5:
        cleaned.pop()
    return cleaned if len(cleaned) >= 3 else []


def _extrude_chamfered_poly(bm, poly_2d, z_bot, z_top, chamfer=0.002):
    """Extrude a 2D convex polygon into a watertight 3D slab with optional 45-deg top chamfer."""
    n = len(poly_2d)
    if n < 3:
        return
    area = 0.0
    for i in range(n):
        x1, y1 = poly_2d[i]
        x2, y2 = poly_2d[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    if abs(area) < 1e-7:
        return
    pts = list(poly_2d) if area > 0.0 else list(reversed(poly_2d))

    # Compute inward edge normals and check whether a uniform chamfer fits cleanly inside polygon
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    enorms = []
    min_edge_d = 1e9
    for i in range(n):
        p0, p1 = pts[i], pts[(i + 1) % n]
        ex, ey = p1[0] - p0[0], p1[1] - p0[1]
        el = math.hypot(ex, ey)
        if el < 1e-6:
            return
        nx, ny = -ey / el, ex / el
        enorms.append((nx, ny))
        d = (cx - p0[0]) * nx + (cy - p0[1]) * ny
        if d < min_edge_d:
            min_edge_d = d

    use_ch = (chamfer > 1e-5) and (min_edge_d > chamfer * 2.2) and ((z_top - z_bot) > chamfer * 2.5)
    bot_v = [bm.verts.new(Vector((x, y, z_bot))) for x, y in pts]
    if use_ch:
        mid_v = [bm.verts.new(Vector((x, y, z_top - chamfer))) for x, y in pts]
        top_v = []
        for i in range(n):
            n0x, n0y = enorms[(i - 1) % n]
            n1x, n1y = enorms[i]
            bx, by = n0x + n1x, n0y + n1y
            bl = math.hypot(bx, by)
            if bl > 1e-5:
                denom = max(0.5, (n0x * bx + n0y * by) / bl)
                scale = min(chamfer * 1.8, chamfer / denom)
                ix = pts[i][0] + (bx / bl) * scale
                iy = pts[i][1] + (by / bl) * scale
            else:
                ix, iy = pts[i][0] + n1x * chamfer, pts[i][1] + n1y * chamfer
            top_v.append(bm.verts.new(Vector((ix, iy, z_top))))
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((bot_v[i], bot_v[ni], mid_v[ni], mid_v[i]))
            bm.faces.new((mid_v[i], mid_v[ni], top_v[ni], top_v[i]))
        bm.faces.new(list(reversed(bot_v)))
        bm.faces.new(top_v)
    else:
        top_v = [bm.verts.new(Vector((x, y, z_top))) for x, y in pts]
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((bot_v[i], bot_v[ni], top_v[ni], top_v[i]))
        bm.faces.new(list(reversed(bot_v)))
        bm.faces.new(top_v)


def _recenter_hero_xy(hero, bones, ref_xy):
    """Shift all posed hero objects & bone snapshots horizontally so ref_xy lands cleanly at (0, 0)."""
    dx, dy = -float(ref_xy[0]), -float(ref_xy[1])
    shift = Vector((dx, dy, 0.0))
    for o in hero.all_objs:
        if o.type == 'MESH':
            for v in o.data.vertices:
                v.co.x += dx
                v.co.y += dy
            o.data.update()
    for binfo in bones.values():
        binfo["head"] = binfo["head"] + shift
        binfo["tail"] = binfo["tail"] + shift
        m4 = binfo["matrix"].copy()
        m4.translation = m4.translation + shift
        binfo["matrix"] = m4


def _build_armor_knee_cap(name, center, scale_xyz, mat):
    """Crisp faceted hexagonal/pointed hard-surface armor knee poleyn."""
    bm = bmesh.new()
    sx, sy, sz = scale_xyz
    n = 6
    ring_b, ring_f = [], []
    for k in range(n):
        ang = math.radians(k * 60.0 + 30.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ring_b.append(bm.verts.new(center + Vector((ca * sx, sy * 0.45 + abs(ca) * sy * 0.35, sa * sz))))
        ring_f.append(bm.verts.new(center + Vector((ca * sx * 0.68, -sy * 0.44 + abs(ca) * sy * 0.14, sa * sz * 0.72))))
    tip = bm.verts.new(center + Vector((0.0, -sy * 0.70, 0.004 * sz)))
    for k in range(n):
        nk = (k + 1) % n
        bm.faces.new((ring_b[k], ring_b[nk], ring_f[nk], ring_f[k]))
        bm.faces.new((ring_f[k], ring_f[nk], tip))
    bm.faces.new(list(reversed(ring_b)))
    return _make_bmesh_obj(name, bm, mat, smooth=False)


def _log_export_stats(hero_id, objs):
    mesh_objs = [o for o in objs if o.type == 'MESH']
    v_tot = sum(len(o.data.vertices) for o in mesh_objs)
    t_tot = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in mesh_objs)
    pts = [o.matrix_world @ v.co for o in mesh_objs for v in o.data.vertices]
    if pts:
        mn_z = min(p.z for p in pts)
        mx_z = max(p.z for p in pts)
        mx_r = max(math.hypot(p.x, p.y) for p in pts)
        print(
            f"[DESKTOP STATS] {hero_id}: {v_tot} verts, {t_tot} tris ({len(mesh_objs)} meshes) | "
            f"H={mx_z - mn_z:.3f} (z={mn_z:.3f}..{mx_z:.3f}) | maxR={mx_r:.3f}"
        )


def _segment_dist_2d(px, pz, ax, az, bx, bz):
    """Vectorized 2D point-to-segment distance for crisp UV lightning bolt painting."""
    vx, vz = bx - ax, bz - az
    l2 = vx * vx + vz * vz + 1e-10
    t = np.clip(((px - ax) * vx + (pz - az) * vz) / l2, 0.0, 1.0)
    cx, cz = ax + t * vx, az + t * vz
    return np.hypot(px - cx, pz - cz), t


# ===========================================================================
# 1. QUICKSILVER — Pietro Maximoff (Agile, target_scale=0.87)
# ===========================================================================

def _build_quicksilver_hair(hero, hb, mat_hair):
    """Build Quicksilver's unmistakable sleek swept-back comic-hero silver-white hair:
    - Snug cranial cap strictly EXCLUDING FS_EARS with a clean M-receded swept forehead hairline
      so BOTH sculpted ears remain cleanly visible (ZERO low beanie / ZERO white ear-puffs!)
    - Sculpted layered swept-back comic-hero crown crest & side sweeps with bold hair-strand flow
    - Iconic twin swept-back silver wing-tufts emerging naturally from his temples ABOVE/BEHIND the ears!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    back_y = hb["max_y"]

    head_no_ears = FS_HEAD_ALL - FS_EARS

    # 1. Clean high-forehead M-receded cranial hair cap (strictly excludes FS_EARS -> clean visible ears!)
    def _hair_cap_pred(rx, ry, rz, fs):
        if fs not in head_no_ears:
            return False
        ax = abs(rx)
        # Classic heroic M-recede hairline: crisp central peak dipping slightly, receding cleanly over temples!
        hairline_z = 1.622 + 0.015 * min(1.0, (ax / 0.044) ** 1.2) - 0.011 * max(0.0, 1.0 - ax / 0.020)
        if rz > hairline_z and ry > -0.128:
            return True
        # Above ears on side of skull, sweeping down nape ONLY strictly behind ears (ry > 0.022)!
        if rz > 1.592 and ry > -0.045:
            return True
        if rz > 1.505 and ry > 0.024:
            return True
        return False

    hero.extract_shell(
        "QSHairCap",
        _hair_cap_pred,
        mat_hair,
        offset=0.0045,
        thickness=0.011,
        smooth_iters=3,
    )

    bm = bmesh.new()

    # 2. Sculpted Swept-Back Comic-Hero Crown Waves flowing naturally outward from widow's-peak -> twin wing-tufts!
    #    (Broad, overlapping sculpted hair sweeps — ZERO cornrow ridges, ZERO smooth helmet beanie!)
    crown_locks = [
        # (u_front, u_mid, u_back, z_front_hh, z_arch_hh, back_ext_hd, rad_hw, ax_flat)
        ( 0.00,  0.00,  0.00, 0.28, 0.072, 0.28, 0.34, 2.05),  # Broad central swept-back heroic crest!
        (-0.22, -0.34, -0.38, 0.31, 0.056, 0.22, 0.30, 1.85),  # Sweeping inner-R wave flowing back-outward
        ( 0.22,  0.34,  0.38, 0.31, 0.056, 0.22, 0.30, 1.85),  # Sweeping inner-L wave flowing back-outward
        (-0.46, -0.66, -0.72, 0.34, 0.028, 0.16, 0.26, 1.70),  # Outer-R temple wave blending smoothly into R wing-tuft!
        ( 0.46,  0.66,  0.72, 0.34, 0.028, 0.16, 0.26, 1.70),  # Outer-L temple wave blending smoothly into L wing-tuft!
    ]
    for uf, um, ub, zf, za, bext, rm, axf in crown_locks:
        af = abs(uf)
        p0 = Vector((uf * hw * 0.86, front_y + hd * (0.24 + 0.46 * af * af), eye_z + hh * zf))
        p1 = Vector((um * hw * 0.94, hc.y - hd * 0.08,                       crown_z + hh * za))
        p2 = Vector((ub * hw * 0.96, back_y - hd * 0.06,                     crown_z - hh * (0.05 - za * 0.45)))
        p3 = Vector((ub * hw * 0.88, back_y + hd * (0.20 + bext),            crown_z - hh * (0.24 - za * 0.25)))
        pts = [_bezier3(p0, p1, p2, p3, k / 6.0) for k in range(7)]
        rads = [
            hw * rm * (0.76 + 0.30 * math.sin((k / 6.0) * math.pi)) * (1.0 - 0.72 * ((k / 6.0) ** 1.65))
            for k in range(7)
        ]
        _loft_tube(bm, pts, rads, segs=10, aspect_x=0.46, aspect_y=axf, taper_tip=True, up_hint=Vector((0, 0, 1)))

    # 3. ICONIC TWIN SWEPT-BACK SILVER WING-TUFTS EMERGING NATURALLY FROM TEMPLES ABOVE & BEHIND VISIBLE EARS!
    for sgn in (-1.0, 1.0):
        n_st = 11
        # Root high along upper temple ridge (STRICTLY above ear top -> ears stay 100% crisp & visible!)
        le0 = Vector((sgn * hw * 0.70, front_y + hd * 0.44, eye_z + hh * 0.30))
        le1 = Vector((sgn * hw * 1.08, hc.y + hd * 0.10,    eye_z + hh * 0.32))
        le2 = Vector((sgn * hw * 1.38, back_y + hd * 0.20,  crown_z + hh * 0.04))
        le3 = Vector((sgn * hw * 1.46, back_y + hd * 0.68,  crown_z + hh * 0.08))

        te0 = Vector((sgn * hw * 0.80, hc.y + hd * 0.06,    eye_z + hh * 0.15))
        te1 = Vector((sgn * hw * 1.06, hc.y + hd * 0.36,    eye_z + hh * 0.17))
        te2 = Vector((sgn * hw * 1.30, back_y + hd * 0.36,  eye_z + hh * 0.25))
        te3 = le3

        rings = []
        for i in range(n_st):
            t = i / float(n_st - 1)
            le = _bezier3(le0, le1, le2, le3, t)
            te = _bezier3(te0, te1, te2, te3, t)
            mid = le.lerp(te, 0.48)
            thick = (0.0155 * (1.0 - 0.84 * (t ** 1.35)) + 0.0022) * sc
            out_n = Vector((sgn * 0.82, -0.34, 0.38)).normalized()
            in_n = -out_n
            if i == n_st - 1:
                rings.append([bm.verts.new(le3)])
            else:
                v0 = bm.verts.new(le)
                v1 = bm.verts.new(le.lerp(mid, 0.55) + out_n * (thick * 0.94))
                v2 = bm.verts.new(mid.lerp(te, 0.48) + out_n * (thick * 0.80))
                v3 = bm.verts.new(te)
                v4 = bm.verts.new(mid.lerp(te, 0.50) + in_n * (thick * 0.40))
                v5 = bm.verts.new(le.lerp(mid, 0.50) + in_n * (thick * 0.46))
                r_vs = [v0, v1, v2, v3, v4, v5]
                if sgn < 0:
                    r_vs = list(reversed(r_vs))
                rings.append(r_vs)

        bm.faces.new(list(reversed(rings[0])))
        for ri in range(len(rings) - 2):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(6):
                nk = (k + 1) % 6
                bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        tip_v = rings[-1][0]
        for k in range(6):
            nk = (k + 1) % 6
            bm.faces.new((rings[-2][k], rings[-2][nk], tip_v))

        # Sleek secondary upper-back feather lock tucked cleanly behind the main wing-tuft (strictly above ear!)
        s0 = Vector((sgn * hw * 0.84, hc.y + hd * 0.16,   eye_z + hh * 0.16))
        s1 = Vector((sgn * hw * 1.14, back_y + hd * 0.10, eye_z + hh * 0.18))
        s2 = Vector((sgn * hw * 1.24, back_y + hd * 0.50, eye_z + hh * 0.21))
        _loft_tube(bm, [s0, s1, s2], [hw * 0.17, hw * 0.13, hw * 0.025], segs=8, aspect_x=0.45, aspect_y=1.30, taper_tip=True, up_hint=Vector((0, 0, 1)))

        # Crisp short sideburn taper in front of ear (clean comic-hero framing!)
        sb0 = Vector((sgn * hw * 0.86, hc.y - hd * 0.14, eye_z + hh * 0.14))
        sb1 = Vector((sgn * hw * 0.90, hc.y - hd * 0.16, eye_z + hh * 0.02))
        sb2 = Vector((sgn * hw * 0.87, hc.y - hd * 0.16, eye_z - hh * 0.06))
        _loft_tube(bm, [sb0, sb1, sb2], [hw * 0.10, hw * 0.075, hw * 0.02], segs=6, aspect_x=0.42, aspect_y=1.15, taper_tip=True)

    hair_obj = _make_bmesh_obj("QSSweptHair", bm, mat_hair, smooth=True)
    _solidify_and_apply(hair_obj, 0.0, subsurf=1)
    hero.attach_rigid_to_bone(hair_obj, "head")
    return hair_obj


def build_hero_quicksilver(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="agile",
        height_mult=1.01,
        hand_styles={"L": "fist", "R": "fist"},
        expression={"brow": 0.72},
    )
    hs = hero.total_scale

    # 1. Classic Cobalt-Blue / Cyan-Teal & Gleaming Silver Speedster Suit (1024x1024 UV!)
    c_cobalt  = hex_rgb01("#1d4ed8")
    c_cobaltd = hex_rgb01("#123292")
    c_cyan    = hex_rgb01("#0284c7")
    c_silver  = hex_rgb01("#dce5f2")
    c_silv_hi = hex_rgb01("#f1f6fc")
    c_skin    = hex_rgb01("#e2b797")
    c_skin_sh = hex_rgb01("#c69473")
    c_brow    = hex_rgb01("#637188")
    c_lash    = hex_rgb01("#1e2430")
    c_lip     = hex_rgb01("#b27569")

    # Classic diagonal zig-zag lightning polyline in rest (x, z)
    bolt_pts_f = [
        (-0.155, 1.375), (-0.088, 1.300), (-0.022, 1.232),
        ( 0.032, 1.246), (-0.010, 1.188), ( 0.056, 1.116),
        ( 0.115, 1.038), ( 0.148, 0.975),
    ]
    bolt_pts_b = [
        (-0.150, 1.375), (-0.060, 1.285), (0.015, 1.210),
        (-0.020, 1.180), ( 0.065, 1.095), (0.145, 0.980),
    ]

    def paint_quicksilver(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_cobalt
        ax = np.abs(X)

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arm = np.isin(FS, [11, 12, 20, 21])
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_leg = np.isin(FS, [15, 16, 23, 24])
        is_torso = (~is_head) & (~is_arm) & (~is_hand) & (~is_leg)

        # Sleek cyan-teal aerodynamic speed-panels along obliques, outer shoulders & outer thighs!
        side_torso_cyan = is_torso & (Z > 0.88) & (Z < 1.32) & (ax > 0.088) & (ax < 0.165)
        outer_thigh_cyan = np.isin(FS, [23, 24]) & (Z > 0.44) & (Z < 0.86) & (ax > 0.132)
        outer_arm_cyan = np.isin(FS, [20, 21]) & (Z > 1.13) & (Z < 1.33) & (NY > -0.10)
        rgb[side_torso_cyan | outer_thigh_cyan | outer_arm_cyan] = c_cyan

        # Crisp dark-cobalt athletic paneling seams
        seam = (
            (is_torso & (Z > 0.92) & (Z < 1.34) & (np.abs(ax - 0.088) < 0.0045))
            | (np.isin(FS, [23, 24]) & (Z > 0.44) & (Z < 0.86) & (np.abs(ax - 0.132) < 0.0045))
            | (is_torso & (np.abs(Z - 0.960) < 0.006))
        )
        rgb[seam] = c_cobaltd

        # Crisp Continuous Gleaming Silver Collar Rim & Sleek Angled Hip Trim Band
        neck_cut_z = 1.396 + 0.028 * np.clip(ax / 0.095, 0.0, 1.2) ** 1.6
        collar_silver = is_torso & (Z < neck_cut_z) & (Z >= neck_cut_z - 0.017) & (ax < 0.118)
        hip_silver = is_torso & (np.abs(Z - (0.962 - 0.08 * ax)) < 0.009) & (ax < 0.185)
        rgb[collar_silver | hip_silver] = c_silver

        # RAZOR-SHARP DIAGONAL SILVER-WHITE LIGHTNING BOLT (1024px UV Front & Back — ZERO floating gap!)
        d_front = np.full_like(X, 9.9)
        for i in range(len(bolt_pts_f) - 1):
            ax0, az0 = bolt_pts_f[i]
            bx0, bz0 = bolt_pts_f[i + 1]
            d_seg, _ = _segment_dist_2d(X, Z, ax0, az0, bx0, bz0)
            d_front = np.minimum(d_front, d_seg)
        front_zone = (~is_head) & (~is_hand) & (Y < 0.01) & (Z > 0.95) & (Z < 1.40) & (ax < 0.185)
        rgb[front_zone & (d_front < 0.034)] = c_cobaltd
        rgb[front_zone & (d_front < 0.027)] = c_silver
        rgb[front_zone & (d_front < 0.017)] = c_silv_hi

        d_back = np.full_like(X, 9.9)
        for i in range(len(bolt_pts_b) - 1):
            ax0, az0 = bolt_pts_b[i]
            bx0, bz0 = bolt_pts_b[i + 1]
            d_seg, _ = _segment_dist_2d(X, Z, ax0, az0, bx0, bz0)
            d_back = np.minimum(d_back, d_seg)
        back_zone = (~is_head) & (~is_hand) & (Y >= 0.01) & (Z > 0.95) & (Z < 1.40) & (ax < 0.185)
        rgb[back_zone & (d_back < 0.030)] = c_cobaltd
        rgb[back_zone & (d_back < 0.023)] = c_silver
        rgb[back_zone & (d_back < 0.013)] = c_silv_hi

        # Silver Forearm Cuff Underpaint & Sleek Silver-Gloved Speedster Hands
        wrist_silver = is_hand | (np.isin(FS, [11, 12]) & (Z < 1.000))
        rgb[wrist_silver] = c_silver
        rgb[np.isin(FS, [11, 12]) & (Z < 0.960)] = c_cobalt
        rgb[is_hand] = c_silver

        # Bare Head & Neck Skin (clean high collar at Z >= neck_cut_z)
        neck_skin = is_torso & (Z >= neck_cut_z) & (ax < 0.100)
        rgb[is_head | neck_skin] = c_skin
        neck_sh = neck_skin & (Z < 1.445) & (Y < -0.01)
        rgb[neck_sh] = c_skin * 0.86 + c_skin_sh * 0.14

        # Sharp Determined Comic Face (crisp silver-grey brows, focused eyes, chiseled jaw!)
        front_h = is_head & (Y < -0.045)
        brow_z = 1.595 + 0.007 * np.sin(np.clip((ax - 0.011) / 0.042, 0.0, 1.0) * math.pi) - 0.005 * np.clip(1.0 - ax / 0.024, 0.0, 1.0)
        brow_m = front_h & (ax > 0.010) & (ax < 0.055) & (np.abs(Z - brow_z) < 0.0044) & (Y < -0.102)
        rgb[brow_m] = rgb[brow_m] * 0.14 + c_brow * 0.86

        lash = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.102) & (Z > 1.564) & (Z < 1.588)
        rgb[lash] = rgb[lash] * 0.50 + c_lash * 0.50

        cheek = front_h & (ax > 0.022) & (ax < 0.062) & (Z > 1.520) & (Z < 1.564) & (Y < -0.085)
        rgb[cheek] = rgb[cheek] * 0.84 + c_skin_sh * 0.16
        jaw_sh = front_h & (Z > 1.444) & (Z < 1.498 - 0.14 * ax) & (ax > 0.032) & (Y < -0.055)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.86 + c_skin_sh * 0.14

        lips = (FS == 8) & (Y < -0.105)
        rgb[lips] = c_skin * 0.34 + c_lip * 0.66
        return rgb

    hero.paint_body_uv_texture("hero_quicksilver", paint_quicksilver, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f4f7fb", iris_hex="#2563eb", pupil_hex="#080d18")

    # 2. Calibrated PBR Materials (matte-satin cloth/hair, dark-gray tread sole, gleaming brushed silver, translucent cyan wake!)
    mat_hair      = make_pbr_mat("QSSilverHair",   "#e4ecf7", metallic=0.02, roughness=0.68, coat=0.0,  specular=0.26, mobile_mat_type=0)
    mat_silver    = make_pbr_mat("QSSilverMetal",  "#dce6f4", metallic=0.90, roughness=0.22, coat=0.26, mobile_mat_type=1)
    mat_cobalt    = make_pbr_mat("QSCobaltBoot",   "#1a46c4", metallic=0.04, roughness=0.64, coat=0.0,  specular=0.26, mobile_mat_type=0)
    mat_sole      = make_pbr_mat("QSSoleGray",     "#3b4454", metallic=0.04, roughness=0.84, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_trail_out = make_pbr_mat("QSSonicTrail",   "#0ea5e9", metallic=0.04, roughness=0.16, emission_hex="#38bdf8", emission_strength=2.2, alpha=0.38, mobile_mat_type=4)
    mat_trail_in  = make_pbr_mat("QSSonicCyan",    "#38bdf8", metallic=0.06, roughness=0.14, emission_hex="#7dd3fc", emission_strength=2.8, alpha=0.50, mobile_mat_type=4)
    mat_trail_str = make_pbr_mat("QSSonicCore",    "#bae6fd", metallic=0.0,  roughness=0.10, emission_hex="#7dd3fc", emission_strength=3.4, mobile_mat_type=3)
    mat_asphalt   = make_pbr_mat("QSRoadAsphalt",  "#262b36", metallic=0.02, roughness=0.86, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_concrete  = make_pbr_mat("QSRoadChunk",    "#465060", metallic=0.02, roughness=0.84, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_crack     = make_pbr_mat("QSRoadCrack",    "#12151c", metallic=0.02, roughness=0.90, coat=0.0,  specular=0.14, mobile_mat_type=0)
    mat_stripe    = make_pbr_mat("QSRoadStripe",   "#d4a428", metallic=0.0,  roughness=0.82, coat=0.0,  specular=0.18, mobile_mat_type=0)

    # 3. Sculpted Swept-Back Wing-Tuft Silver-White Hair (clean visible ears, swept M-hairline!)
    hb = hero.get_head_bounds()
    _build_quicksilver_hair(hero, hb, mat_hair)

    # 4. Sleek Silver-Trimmed Speed Boots & Forearm Speed Cuffs (crisp high-res UV silver-white chest lightning bolt!)

    hero.build_fitted_boots(
        "QSBoots", mat_cobalt, top_z=0.355, cuff_flare=0.013,
        sole_mat=mat_sole, trim_mat=mat_silver, trim_band=0.024,
    )
    # Sleek metallic-silver ankle speed-fins flanking each boot heel!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        ank_h, _, _ = hero.get_bone_rest_info(f"foot.{side}")
        bm_fin = bmesh.new()
        for out_s in (-1.0, 1.0):
            base_p = ank_h + Vector((out_s * 0.036 * hs, 0.014 * hs, 0.036 * hs))
            p0 = base_p + Vector((0.0, -0.024 * hs, -0.008 * hs))
            p1 = base_p + Vector((out_s * 0.008 * hs, 0.016 * hs, 0.014 * hs))
            p2 = base_p + Vector((out_s * 0.016 * hs, 0.068 * hs, 0.044 * hs))
            _loft_tube(bm_fin, [p0, p1, p2], [0.008 * hs, 0.009 * hs, 0.002 * hs], segs=6, aspect_x=0.45, aspect_y=1.45, taper_tip=True)
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"QSBootFins_{side}", bm_fin, mat_silver, smooth=True), f"shin.{side}")

    # Sleek Metallic-Silver Forearm Speed Cuffs & Gloves!
    hero.extract_shell(
        "QSSilverCuffs",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.915 <= rz <= 1.015),
        mat_silver, offset=0.0055, thickness=0.007, cuff_z_band=(0.970, 1.015), cuff_flare=0.011, smooth_iters=2,
    )
    hero.extract_shell(
        "QSSilverGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL),
        mat_silver, offset=0.0032, thickness=0.0045, smooth_iters=1,
    )
    # (Clean razor-sharp UV-painted metallic silver neckline collar trim — ZERO floating collar hoop!)

    # 5. EXPLOSIVE LEANING-FORWARD MID-SPRINT DASH POSE!
    #    - Right leg planted solidly pushing off the cracked road plinth (flat grounded boot -> ZERO float!)
    #    - Left knee driving hard UP & FORWARD in explosive sprint stride!
    #    - Opposite-arm runner pump: Right arm pumping hard FORWARD at lower-pec height (100% CLEAR of face & chest bolt!),
    #      Left arm pumping hard BACKWARD with crisp ~90 deg bent elbows (natural muscular arm thickness!).
    pose_angles = {
        "pelvis": (-26, -12,  3),
        "spine":  (-12, -10,  0),
        "chest":  ( -8,  -8,  0),
        "neck":   ( 18,  10,  0),
        "head":   ( 24,  18,  0),
        "foot.L": (-26,   0,  0),
    }
    ik_targets = {
        # Grounded rear drive leg (Right leg) planted solidly on the road pushing forward!
        "leg.R": {
            "target": (-0.11 * hs,  0.14 * hs, 0.08 * hs),
            "pole":   (-0.18 * hs, -0.44 * hs, 0.44 * hs),
        },
        # Explosive driving lead knee (Left leg) lifted dynamically mid-stride!
        "leg.L": {
            "target": ( 0.15 * hs, -0.18 * hs, 0.34 * hs),
            "pole":   ( 0.20 * hs, -0.86 * hs, 0.68 * hs),
        },
        # Right fist pumping hard FORWARD at lower-chest/flank height — 100% CLEAR of his face & silver lightning bolt!
        "arm.R": {
            "target": (-0.36 * hs, -0.44 * hs, 0.96 * hs),
            "pole":   (-0.62 * hs,  0.04 * hs, 0.76 * hs),
            "hand_euler": (-10.0, 0.0, 0.0),
        },
        # Left fist pumping hard BACKWARD in true Olympic sprinter biomechanics!
        "arm.L": {
            "target": ( 0.30 * hs,  0.24 * hs, 0.90 * hs),
            "pole":   ( 0.54 * hs,  0.52 * hs, 1.06 * hs),
            "hand_euler": (12.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.87,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.22 * hs),
        ik_targets=ik_targets,
        level_feet={"R": 0.0},
        hand_twists={"R": -18.0, "L": 16.0},
    )

    # Recenter horizontally so the grounded Right boot & sprinting center-of-mass sit squarely inside plinth!
    r_boot_b = hero.get_posed_mesh_bounds(lambda n: "qsboots_bootfoot_r" in n.lower() or "qsboots_sole_r" in n.lower())
    pel_xy = bones["pelvis"]["head"]
    ref_x = r_boot_b["center"].x * 0.55 + pel_xy.x * 0.45
    ref_y = r_boot_b["center"].y * 0.55 + pel_xy.y * 0.45
    _recenter_hero_xy(hero, bones, (ref_x, ref_y))

    # 6. SLEEK LOW-PROFILE TRANSLUCENT CYAN-BLUE SONIC WAKE RIBBONS (ONLY behind feet/ankles across asphalt plinth — ZERO elbow fins!)
    r_boot_b = hero.get_posed_mesh_bounds(lambda n: "qsboots_bootfoot_r" in n.lower())
    l_boot_b = hero.get_posed_mesh_bounds(lambda n: "qsboots_bootfoot_l" in n.lower())
    r_heel = Vector((r_boot_b["center"].x, r_boot_b["max"].y + 0.010, r_boot_b["min"].z + 0.022))
    l_heel = Vector((l_boot_b["center"].x, l_boot_b["max"].y + 0.010, l_boot_b["min"].z + 0.032))

    # Primary sleek low-profile translucent cyan-blue sonic wake sweeping cleanly back across the asphalt behind his pushing right heel!
    trail_r_heel = [
        r_heel + Vector(( 0.00, 0.00, 0.00)),
        r_heel + Vector((-0.02, 0.12, 0.01)),
        r_heel + Vector((-0.05, 0.25, 0.05)),
        r_heel + Vector((-0.03, 0.37, 0.12)),
    ]
    hero.add_post_prop(_build_spline_tube(
        "QSSonicWake_RHeel", trail_r_heel, [0.020, 0.026, 0.020, 0.003],
        mat_trail_out, segs=10, samples_per_seg=4, aspect=(2.4, 0.22), twist_turns=0.10, min_z_clamp=0.057,
    ))
    hero.add_post_prop(_build_spline_tube(
        "QSSonicWakeCore_R", trail_r_heel, [0.006, 0.008, 0.005, 0.001],
        mat_trail_str, segs=8, samples_per_seg=4, aspect=(1.6, 0.34), min_z_clamp=0.059,
    ))

    # Secondary low-profile translucent cyan wake ribbon sweeping cleanly back from his raised left ankle/heel!
    trail_l_heel = [
        l_heel + Vector(( 0.01, 0.00,  0.00)),
        l_heel + Vector(( 0.04, 0.12, -0.04)),
        l_heel + Vector(( 0.06, 0.25, -0.06)),
        l_heel + Vector(( 0.05, 0.36, -0.02)),
    ]
    hero.add_post_prop(_build_spline_tube(
        "QSSonicWake_LHeel", trail_l_heel, [0.016, 0.022, 0.016, 0.0025],
        mat_trail_in, segs=10, samples_per_seg=4, aspect=(2.4, 0.22), twist_turns=-0.10, min_z_clamp=0.058,
    ))

    # Subtle ground-skimming cyan draft ribbon along the right edge of the asphalt slipstream!
    trail_ground = [
        r_heel + Vector(( 0.04, 0.04, -0.006)),
        r_heel + Vector(( 0.07, 0.16, -0.004)),
        r_heel + Vector(( 0.06, 0.28,  0.020)),
        r_heel + Vector(( 0.03, 0.36,  0.065)),
    ]
    hero.add_post_prop(_build_spline_tube(
        "QSSonicWake_Ground", trail_ground, [0.012, 0.016, 0.012, 0.002],
        mat_trail_out, segs=8, samples_per_seg=4, aspect=(2.5, 0.20), min_z_clamp=0.057,
    ))

    # 7. CRACKED URBAN ROAD PLINTH (r = 0.39 <= 0.40, z_base = 0.0; >=14mm vertical step, ZERO coplanar Z-fighting!)
    plinth_h = 0.056
    sub_h = 0.042
    # Lower dark fractured sub-base & curb (visible around rim AND inside real 3D road launch cracks!)
    hero.add_post_prop(_add_diorama_disc("QSRoadPlinthBase", 0.39, sub_h, mat_crack, center_xy=(0.0, 0.0), segs=24, z_base=0.0, bevel=0.007))

    # Upper fractured asphalt road slabs (z=0.036..0.056 -> 14.0mm above sub-base!) with EXACT non-overlapping
    # cutout slots for the 3 yellow highway dashes AND true 3D radial fracture fissures around push-off boot!
    rx0, ry0 = r_boot_b["center"].x, r_boot_b["center"].y
    r_road = 0.365
    road_circle = [(math.cos(2.0 * math.pi * k / 32.0) * r_road, math.sin(2.0 * math.pi * k / 32.0) * r_road) for k in range(32)]
    dash_x0, dash_x1 = -0.158, -0.122
    dash_ys = [(-0.2625, -0.1575), (-0.0125, 0.0925), (0.1775, 0.2825)]

    bm_road = bmesh.new()
    # A. Left asphalt shoulder (x <= dash_x0), split by a subtle transverse launch crack
    left_poly = _clip_poly_halfplane(road_circle, dash_x0, 0.0, -1.0, 0.0)
    ca_l, sa_l = math.cos(math.radians(16.0)), math.sin(math.radians(16.0))
    for sgn in (-1.0, 1.0):
        piece = _clip_poly_halfplane(left_poly, -0.22 - sgn * sa_l * 0.0045, 0.06 + sgn * ca_l * 0.0045, -sgn * sa_l, sgn * ca_l)
        _extrude_chamfered_poly(bm_road, piece, 0.036, plinth_h, chamfer=0.002)

    # B. Center stripe lane asphalt spacers (between/outside the 3 yellow dash cutouts — ZERO overlap with dashes!)
    lane_poly = _clip_poly_halfplane(_clip_poly_halfplane(road_circle, dash_x0, 0.0, 1.0, 0.0), dash_x1, 0.0, -1.0, 0.0)
    spacer_intervals = [(-1.0, dash_ys[0][0]), (dash_ys[0][1], dash_ys[1][0]), (dash_ys[1][1], dash_ys[2][0]), (dash_ys[2][1], 1.0)]
    for ya, yb in spacer_intervals:
        sp = _clip_poly_halfplane(_clip_poly_halfplane(lane_poly, 0.0, ya, 0.0, 1.0), 0.0, yb, 0.0, -1.0)
        _extrude_chamfered_poly(bm_road, sp, 0.036, plinth_h, chamfer=0.0018)

    # C. Right asphalt lane (x >= dash_x1) fractured into 4 beveled slabs radiating from push-off right boot!
    right_poly = _clip_poly_halfplane(road_circle, dash_x1, 0.0, 1.0, 0.0)
    cx_cr = max(dash_x1 + 0.06, rx0)
    cy_cr = ry0
    crack_lines = [
        (math.radians(32.0),  0.0045),
        (math.radians(-48.0), 0.0045),
    ]
    a1, g1 = crack_lines[0]
    a2, g2 = crack_lines[1]
    n1x, n1y = -math.sin(a1), math.cos(a1)
    n2x, n2y = -math.sin(a2), math.cos(a2)
    for s1 in (-1.0, 1.0):
        p1 = _clip_poly_halfplane(right_poly, cx_cr + s1 * n1x * g1, cy_cr + s1 * n1y * g1, s1 * n1x, s1 * n1y)
        for s2 in (-1.0, 1.0):
            p2 = _clip_poly_halfplane(p1, cx_cr + s2 * n2x * g2, cy_cr + s2 * n2y * g2, s2 * n2x, s2 * n2y)
            _extrude_chamfered_poly(bm_road, p2, 0.036, plinth_h, chamfer=0.002)

    hero.add_post_prop(_make_bmesh_obj("QSRoadPlinth", bm_road, mat_asphalt, smooth=False))

    # D. Flush Inlaid Yellow Highway Dashes filling the EXACT 3 cutout pockets (14.5mm above sub-base, ZERO asphalt beneath!)
    bm_dash = bmesh.new()
    for ya, yb in dash_ys:
        dp = [
            (dash_x0 + 0.0008, ya + 0.0008),
            (dash_x1 - 0.0008, ya + 0.0008),
            (dash_x1 - 0.0008, yb - 0.0008),
            (dash_x0 + 0.0008, yb - 0.0008),
        ]
        _extrude_chamfered_poly(bm_dash, dp, 0.036, plinth_h + 0.0005, chamfer=0.0)
    hero.add_post_prop(_make_bmesh_obj("QSRoadDashes", bm_dash, mat_stripe, smooth=False))

    # Small kicked-up cracked asphalt debris chunks behind push-off boot (strictly clear of boot!)
    debris = [
        ( 0.18,  0.19, 0.068, (0.068, 0.046, 0.024), ( 12, -16,  28)),
        (-0.20,  0.16, 0.070, (0.064, 0.044, 0.026), (-14,  18, -32)),
        ( 0.04,  0.26, 0.066, (0.056, 0.038, 0.020), ( 18,   8,  45)),
        ( 0.22, -0.14, 0.065, (0.054, 0.038, 0.020), ( -8, -12, -20)),
        (-0.22, -0.12, 0.064, (0.050, 0.036, 0.018), (  6,  14,  18)),
    ]
    for di, (dx, dy, dz, dims, r3) in enumerate(debris):
        if math.hypot(dx - rx0, dy - ry0) < 0.125:
            continue
        hero.add_post_prop(add_faceted_box(
            f"QSRoadDebris_{di}", Vector((dx, dy, dz)), dims, rot_deg(*r3), mat_concrete, bevel=0.004,
        ))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_quicksilver", hero.all_objs)
    export_hero_dual("hero_quicksilver", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1900)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_quicksilver",
            os.path.join(models_dir, "hero_quicksilver.glb"),
            os.path.join(audit_dir, "hero_quicksilver_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. VALKYRIE — Brunnhilde of Asgard (Female Heroic, target_scale=0.89)
# ===========================================================================

def _build_valkyrie_head_hair_and_circlet(hero, hb, mat_hair, mat_silver, mat_gold):
    """Build Valkyrie's golden-blonde crown hair + swept back locks + sculpted gleaming silver
    winged Valkyrie headband/circlet (`head` bone). Twin braids are draped cleanly POST-POSE!"""
    sc = hero.total_scale
    dz = hero.z_shift_head
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    crown_z = hb["max_z"]
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    back_y = hb["max_y"]

    # 1. Smooth Golden-Blonde Cranial Hair Cap hugging skull cleanly
    hero.extract_shell(
        "ValkHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            ((rz - dz) > 1.598 and ry > -0.118)
            or ((rz - dz) > 1.535 and ry > -0.044)
            or ((rz - dz) > 1.485 and ry > 0.008)
        ),
        mat_hair,
        offset=0.006,
        thickness=0.015,
        smooth_iters=3,
    )

    # 2. Sculpted Swept-Back Golden Hair Volume framing temples & nape (strictly behind ears & above cape collar!)
    bm_h = bmesh.new()
    u_s, v_s = 14, 10
    hgrid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        z_h = (crown_z - hh * 0.08) - (hh * 0.96) * (tv ** 0.94)
        y_push = hd * (0.14 * tv + 0.30 * (tv ** 1.4))
        arc_span = 1.05 + 0.08 * tv
        rad_x = hw * (1.02 + 0.24 * (tv ** 0.85))
        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0
            ang = tu * arc_span
            wave = 0.008 * hw * 7.0 * math.sin(tu * math.pi * 4.0 + tv * 2.2) * (0.25 + 0.75 * tv)
            taper_z = -hh * 0.12 * (1.0 - tu * tu) * (tv ** 1.5)
            px = math.sin(ang) * rad_x
            py = hc.y + math.cos(ang) * hd * (0.72 + 0.24 * tv) + y_push + wave
            row.append(bm_h.verts.new(Vector((px, py, z_h + taper_z))))
        hgrid.append(row)
    for iv in range(v_s):
        for iu in range(u_s):
            bm_h.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))
    hair_back = _make_bmesh_obj("ValkHairBack", bm_h, mat_hair, smooth=True)
    _solidify_and_apply(hair_back, 0.018 * sc, offset=0.0)
    hero.attach_rigid_to_bone(hair_back, "head")

    # Sleek sculpted golden hair waves sweeping gracefully BACK behind her temples/ears (ZERO boxy jaw blocks!)
    bm_fr = bmesh.new()
    for sgn in (-1.0, 1.0):
        p0 = Vector((sgn * hw * 0.06, front_y + hd * 0.22, crown_z + hh * 0.004))
        p1 = Vector((sgn * hw * 0.56, front_y + hd * 0.24, eye_z + hh * 0.21))
        p2 = Vector((sgn * hw * 0.96, hc.y + hd * 0.08,    eye_z + hh * 0.05))
        p3 = Vector((sgn * hw * 0.98, back_y - hd * 0.04,  hb["min_z"] + hh * 0.14))
        pts = [_bezier3(p0, p1, p2, p3, k / 6.0) for k in range(7)]
        rads = [hw * 0.14, hw * 0.18, hw * 0.18, hw * 0.16, hw * 0.15, hw * 0.13, hw * 0.08]
        _loft_tube(bm_fr, pts, rads, segs=8, aspect_x=1.15, aspect_y=0.45, taper_tip=True, up_hint=Vector((0, 0, 1)))
    hero.attach_rigid_to_bone(_make_bmesh_obj("ValkHairPartWaves", bm_fr, mat_hair, smooth=True), "head")

    # 3. ICONIC GLEAMING SILVER WINGED VALKYRIE CIRCLET / TIARA ON HER BROW (`head` bone)!
    bm_c = bmesh.new()
    n_arc = 28
    circ_pts = []
    for k in range(n_arc + 1):
        u = (k / float(n_arc)) * 2.0 - 1.0  # -1..+1 around forehead -> temples -> back
        ang = u * math.radians(118.0)
        # V-dip slightly at center brow for iconic heroic Valkyrie tiara contour!
        v_dip = -0.010 * sc * max(0.0, 1.0 - abs(u) * 3.8)
        px = math.sin(ang) * (hw * 1.13)
        py = hc.y - math.cos(ang) * (hd * 1.08) + (0.010 * sc if abs(u) > 0.5 else 0.0)
        pz = eye_z + hh * 0.185 + v_dip + 0.008 * sc * (u * u)
        circ_pts.append(Vector((px, py, pz)))
    _loft_tube(bm_c, circ_pts, [0.0095 * sc] * len(circ_pts), segs=8, aspect_x=0.45, aspect_y=1.35, up_hint=Vector((0, 0, 1)))
    hero.attach_rigid_to_bone(_make_bmesh_obj("ValkSilverCirclet", bm_c, mat_silver, smooth=True), "head")

    # Central sculpted gleaming silver-gold brow chevron & gem crest
    brow_c = circ_pts[n_arc // 2] + Vector((0.0, -0.005 * sc, 0.004 * sc))
    hero.attach_rigid_to_bone(
        add_faceted_box("ValkTiaraCrest", brow_c, (0.022 * sc, 0.009 * sc, 0.026 * sc), rot_deg(12, 45, 0), mat_silver, bevel=0.002 * sc),
        "head",
    )
    hero.attach_rigid_to_bone(
        add_sphere_part("ValkTiaraGem", brow_c + Vector((0.0, -0.0045 * sc, 0.001 * sc)), 0.0068 * sc, mat_gold, segs=12, rings=8, scale_vec=(0.85, 0.55, 1.15)),
        "head",
    )

    # Sweeping sculpted twin silver Valkyrie wings fanning back-and-up from both temples of the circlet!
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        bm_w = bmesh.new()
        w_root = Vector((sgn * (hw * 1.10), hc.y - hd * 0.18, eye_z + hh * 0.19))
        feathers = [
            # (tx_mult, ty_back, tz_up, width, rz_off)
            (1.12, 0.118, 0.125, 0.019,  0.012),
            (1.04, 0.120, 0.092, 0.019,  0.004),
            (0.94, 0.114, 0.060, 0.017, -0.003),
            (0.82, 0.100, 0.032, 0.015, -0.010),
        ]
        for fi, (txm, tyo, tzo, fw, rz_off) in enumerate(feathers):
            p0 = w_root + Vector((-sgn * 0.005 * sc, fi * 0.004 * sc, rz_off * sc))
            p1 = w_root + Vector((sgn * hw * 0.42, (0.032 + fi * 0.006) * sc, (tzo * 0.36 + rz_off * 0.5) * sc))
            p2 = w_root + Vector((sgn * hw * (txm * 0.72), (tyo * 0.72) * sc, (tzo * 0.76) * sc))
            p3 = w_root + Vector((sgn * hw * txm, tyo * sc, tzo * sc))
            pts = [_bezier3(p0, p1, p2, p3, k / 6.0) for k in range(7)]
            rads = [fw * sc * (0.88 if k == 0 else (1.08 if k <= 3 else max(0.08, 1.0 - (k - 3) * 0.30))) for k in range(7)]
            _loft_tube(bm_w, pts, rads, segs=8, aspect_x=0.30, aspect_y=1.45, taper_tip=True, up_hint=Vector((0, 0, 1)))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"ValkCircletWing_{sname}", bm_w, mat_silver, smooth=True), "head")
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"ValkWingMed_{sname}", w_root + Vector((sgn * 0.004 * sc, 0.0, 0.0)),
                0.015 * sc, 0.013 * sc, 0.008 * sc, rot_deg(0, 90, 0), mat_gold, segs=12, bevel=0.0015 * sc,
            ),
            "head",
        )


def _build_valkyrie_draped_braids_post_pose(hero, bones, mat_hair, mat_silver):
    """Sculpt Valkyrie's iconic TWIN SMOOTH SCULPTED GOLDEN-BLONDE WARRIOR BRAIDS cascading cleanly
    forward/side over her posed collarbones & flanking her twin silver breastplate discs
    (ONE continuous helical braided-plait mesh per side — ZERO mangled faces, ZERO clipping!)."""
    head_m = bones["head"]["matrix"].to_3x3()
    head_c = bones["head"]["head"].lerp(bones["head"]["tail"], 0.42)
    ch_m = bones["chest"]["matrix"].to_3x3()
    sh_l = bones["uarm.L"]["head"]
    sh_r = bones["uarm.R"]["head"]
    ch_top = bones["chest"]["tail"]

    # TRUE world-oriented posed chest & head axes:
    # Enforce ch_right.x > 0 (+X = Left), ch_fwd.y < 0 (-Y = Front), head_right.x > 0 (+X = Left), head_back.y > 0 (+Y = Back)!
    ch_right = (ch_m @ Vector((1.0, 0.0, 0.0))).normalized()
    if ch_right.x < 0:
        ch_right = -ch_right
    ch_fwd = (ch_m @ Vector((0.0, 0.0, -1.0))).normalized()
    if ch_fwd.y > 0:
        ch_fwd = -ch_fwd
    head_right = (head_m @ Vector((1.0, 0.0, 0.0))).normalized()
    if head_right.x < 0:
        head_right = -head_right
    head_back = (head_m @ Vector((0.0, 0.0, 1.0))).normalized()
    if head_back.y < 0:
        head_back = -head_back

    # Snapshot STRICTLY torso/bodice/disc vertices (NEVER arms or hands!) so braids hug her upper chest cleanly!
    surf_pts = []
    for vi, v in enumerate(hero.body.data.vertices):
        if (hero.vert_fs[vi] & {1, 18, 19}) and (v.co.z > ch_top.z - 0.36):
            surf_pts.append(v.co)
    for o in hero.all_objs:
        if o.type == 'MESH' and ("valkdisc" in o.name.lower() or "valkbodice" in o.name.lower() or "valkcapebrooch" in o.name.lower()):
            for v in o.data.vertices:
                if v.co.z > ch_top.z - 0.36:
                    surf_pts.append(v.co)

    def _clear_point(pt, min_gap=0.018):
        near = [p for p in surf_pts if abs(p.z - pt.z) < 0.032 and abs((p - pt).dot(ch_right)) < 0.032]
        if not near:
            return pt
        max_fwd = max((p - pt).dot(ch_fwd) for p in near)
        if max_fwd > -min_gap:
            return pt + ch_fwd * (max_fwd + min_gap)
        return pt

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_p = sh_l if side == "L" else sh_r
        # Root cleanly behind her posed temple/ear hair on the SAME side (`sgn`: +1=Left, -1=Right!),
        # curve gracefully forward over her collarbone, and cascade cleanly DOWN along her outer chest flank
        # framing her twin silver breastplate discs with ZERO crossing & ZERO clipping!
        p0 = head_c + head_right * (sgn * 0.068) + head_back * 0.016 + Vector((0.0, 0.0, -0.026))
        p1 = _clear_point(ch_top + ch_right * (sgn * 0.088) + ch_fwd * 0.042 + Vector((0.0, 0.0, -0.018)), min_gap=0.016)
        p2 = _clear_point(ch_top + ch_right * (sgn * 0.104) + ch_fwd * 0.072 + Vector((0.0, 0.0, -0.095)), min_gap=0.018)
        p3 = _clear_point(ch_top + ch_right * (sgn * 0.108) + ch_fwd * 0.082 + Vector((0.0, 0.0, -0.185)), min_gap=0.018)
        p4 = _clear_point(ch_top + ch_right * (sgn * 0.102) + ch_fwd * 0.074 + Vector((0.0, 0.0, -0.268)), min_gap=0.016)

        spine = _catmull_rom([p0, p1, p2, p3, p4], samples_per_seg=8)
        n_sp = len(spine)

        # Build ONE silky-smooth sculpted continuous intertwined double-helix warrior braid mesh!
        bm = bmesh.new()
        segs = 14
        rings = []
        prev_ax = None
        turns = 6.5  # crisp sculptural braid plait twists along length!

        for idx, pt in enumerate(spine):
            u = idx / float(max(1, n_sp - 1))
            if idx == 0:
                td = (spine[1] - spine[0]).normalized()
            elif idx == n_sp - 1:
                td = (spine[-1] - spine[-2]).normalized()
            else:
                td = (spine[idx + 1] - spine[idx - 1]).normalized()
            if prev_ax is None:
                ax = (ch_right - td * ch_right.dot(td)).normalized()
            else:
                ax = prev_ax - td * prev_ax.dot(td)
                if ax.length < 1e-4:
                    ax = (ch_right - td * ch_right.dot(td))
                ax.normalize()
            prev_ax = ax
            ay = td.cross(ax).normalized()

            # Smooth taper from thick collarbone braid down to sleek Norse cuff + flared pointed tassel!
            if u < 0.80:
                base_r = 0.0185 * (1.0 - 0.28 * (u / 0.80) ** 1.15)
                weave_amp = 0.26 * math.sin(min(1.0, u / 0.12) * math.pi * 0.5)
            elif u < 0.85:
                # Cinched slightly where silver hair cuff binds the braid!
                base_r = 0.0115
                weave_amp = 0.05
            else:
                # Pointed sculpted golden tassel tuft below the silver cuff!
                tu = (u - 0.85) / 0.15
                base_r = 0.0145 * math.sin((1.0 - tu) * math.pi * 0.5 + 0.18) * (1.0 - 0.82 * (tu ** 1.4))
                weave_amp = 0.08

            # Gentle S-weave offset creating classic herringbone plait silhouette!
            phase = u * 2.0 * math.pi * turns * sgn
            c_shift = ax * (0.0028 * math.sin(phase) * (1.0 if u < 0.80 else 0.15))

            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                # 2-lobe twisting figure-8 helical plait cross-section + scalloped axial pinch!
                lobe = 1.0 + weave_amp * math.cos(2.0 * a - phase) + 0.09 * weave_amp * math.cos(3.0 * a + phase)
                rx = base_r * 1.18 * lobe
                ry = base_r * 0.88 * lobe
                v_pos = pt + c_shift + ax * (math.cos(a) * rx) + ay * (math.sin(a) * ry)
                ring.append(bm.verts.new(v_pos))
            rings.append(ring)

        for ri in range(len(rings) - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm.faces.new(list(reversed(rings[0])))
        tip_v = bm.verts.new(spine[-1] + (spine[-1] - spine[-2]).normalized() * 0.018)
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((rings[-1][k], rings[-1][nk], tip_v))

        braid_obj = _make_bmesh_obj(f"ValkGoldenBraid_{side}", bm, mat_hair, smooth=True)
        hero.add_post_prop(braid_obj)

        # Gleaming sculpted silver Norse hair-cuff ring seated dead-concentric at u=0.825!
        cuff_idx = int(round(0.825 * (n_sp - 1)))
        band_c = spine[cuff_idx]
        b_dir = (spine[min(n_sp - 1, cuff_idx + 2)] - spine[max(0, cuff_idx - 2)]).normalized()
        q_cuff = Vector((0, 0, 1)).rotation_difference(b_dir).to_matrix()
        hero.add_post_prop(add_faceted_cylinder(
            f"ValkBraidCuff_{side}", band_c, 0.0155, 0.0145, 0.020, q_cuff, mat_silver, segs=14, bevel=0.0025,
        ))


def _build_valkyrie_dragonfang(hero, mat_blade, mat_gold, mat_grip, mat_silver):
    """Build Valkyrie's legendary enchanted Asgardian broadsword DRAGONFANG locked 100% inside
    her curled Right grip hand (`hand.R` bone!), sweeping cleanly outward away from her body!"""
    hs = hero.total_scale
    hf = hero.get_hand_frame("R")
    grip_c = hf["grip_center"]
    g_raw = hf["grip_axis"].normalized()
    f_raw = hf["finger_dir"].normalized()
    # Slight 8-deg heroic fencing angle forward along index finger
    g_dir = (g_raw * math.cos(math.radians(8.0)) + f_raw * math.sin(math.radians(8.0))).normalized()
    edge_ax = (f_raw - g_dir * f_raw.dot(g_dir)).normalized()
    flat_ax = g_dir.cross(edge_ax).normalized()
    rot3 = Matrix((edge_ax, flat_ax, g_dir)).transposed()

    # 1. Leather-Wrapped Grip Hilt + Gold Ribbed Rings + Ornate Norse Pommel
    hilt_len = 0.215 * hs
    hilt_c = grip_c - g_dir * (0.012 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("DragonfangHilt", hilt_c, 0.0135 * hs, 0.0145 * hs, hilt_len, rot3, mat_grip, segs=12, bevel=0.002 * hs),
        "hand.R",
    )
    for bi in (-3, -1, 1, 3):
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"DragonfangWrap_{bi}", hilt_c + g_dir * (bi * 0.024 * hs),
                0.0152 * hs, 0.0152 * hs, 0.008 * hs, rot3, mat_gold, segs=12, bevel=0.001 * hs,
            ),
            "hand.R",
        )
    pommel_p = hilt_c - g_dir * (hilt_len * 0.5 + 0.016 * hs)
    hero.attach_rigid_to_bone(
        add_sphere_part("DragonfangPommel", pommel_p, 0.023 * hs, mat_gold, segs=14, rings=10, scale_vec=(1.15, 0.72, 1.25), rot_mat=rot3),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_sphere_part("DragonfangPommelGem", pommel_p, 0.012 * hs, mat_silver, segs=10, rings=8, scale_vec=(0.85, 1.35, 0.95), rot_mat=rot3),
        "hand.R",
    )

    # 2. Ornate Sculpted Gold Winged Crossguard (swept upward quillons + central Asgardian medallion!)
    guard_p = hilt_c + g_dir * (hilt_len * 0.5 + 0.010 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_box("DragonfangGuardCore", guard_p, (0.068 * hs, 0.024 * hs, 0.028 * hs), rot3, mat_gold, bevel=0.004 * hs),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("DragonfangGuardMed", guard_p, 0.018 * hs, 0.016 * hs, 0.030 * hs, Matrix((edge_ax, g_dir, flat_ax)).transposed(), mat_silver, segs=14, bevel=0.002 * hs),
        "hand.R",
    )
    bm_g = bmesh.new()
    for sgn in (-1.0, 1.0):
        q0 = guard_p + edge_ax * (sgn * 0.026 * hs)
        q1 = guard_p + edge_ax * (sgn * 0.068 * hs) + g_dir * (0.012 * hs)
        q2 = guard_p + edge_ax * (sgn * 0.112 * hs) + g_dir * (0.044 * hs)
        q3 = guard_p + edge_ax * (sgn * 0.132 * hs) + g_dir * (0.070 * hs)
        pts_q = [_bezier3(q0, q1, q2, q3, k / 5.0) for k in range(6)]
        rads_q = [0.014 * hs, 0.013 * hs, 0.011 * hs, 0.009 * hs, 0.006 * hs, 0.002 * hs]
        _loft_tube(bm_g, pts_q, rads_q, segs=8, aspect_x=0.62, aspect_y=1.30, taper_tip=True, up_hint=flat_ax)
    hero.attach_rigid_to_bone(_make_bmesh_obj("DragonfangWingGuard", bm_g, mat_gold, smooth=True), "hand.R")

    # 3. Gleaming Etched Silver Broadsword Blade (sharp diamond-ridge cross-section + central fuller + razor tip!)
    blade_start = guard_p + g_dir * (0.014 * hs)
    blade_len = 0.78 * hs
    bm_bl = bmesh.new()
    n_st = 12
    rings = []
    for i in range(n_st):
        t = i / float(n_st - 1)
        if i == n_st - 1:
            tip = blade_start + g_dir * (blade_len * 1.07)
            rings.append([bm_bl.verts.new(tip)])
        else:
            # Classic broadsword taper: broad fuller near ricasso, gently tapering then converging to razor tip
            t_taper = 1.0 - 0.28 * (t ** 1.2) - (0.36 * ((t - 0.75) / 0.25) ** 1.4 if t > 0.75 else 0.0)
            hw = 0.029 * t_taper * hs
            th = 0.0082 * (1.0 - 0.35 * t) * hs
            pt = blade_start + g_dir * (blade_len * t)
            # 4-point crisp diamond sword cross-section (razor edges along +-edge_ax, sharp central spine ridge along +-flat_ax!)
            rings.append([
                bm_bl.verts.new(pt + edge_ax * hw),
                bm_bl.verts.new(pt + flat_ax * th),
                bm_bl.verts.new(pt - edge_ax * hw),
                bm_bl.verts.new(pt - flat_ax * th),
            ])
    bm_bl.faces.new(list(reversed(rings[0])))
    for ri in range(len(rings) - 2):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm_bl.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    tip_v = rings[-1][0]
    for k in range(4):
        nk = (k + 1) % 4
        bm_bl.faces.new((rings[-2][k], rings[-2][nk], tip_v))
    hero.attach_rigid_to_bone(_make_bmesh_obj("DragonfangBlade", bm_bl, mat_blade, smooth=False), "hand.R")

    # Raised gold/silver enchanted spine fuller inlay along lower 55% of Dragonfang blade!
    fuller_c = blade_start + g_dir * (blade_len * 0.28)
    hero.attach_rigid_to_bone(
        add_faceted_box("DragonfangFullerGold", fuller_c, (0.011 * hs, 0.0155 * hs, blade_len * 0.50), rot3, mat_gold, bevel=0.0015 * hs),
        "hand.R",
    )


def _build_valkyrie_buckler_shield(hero, mat_blue, mat_silver, mat_gold, mat_dark, mat_leather):
    """Build Valkyrie's ornate domed silver-and-royal-blue Asgardian round buckler shield
    strapped cleanly to her outer Left forearm (`farm.L` bone!) with ZERO arm/hand clipping!"""
    hs = hero.total_scale
    ff = hero.get_forearm_outer_frame("L")
    out_n = ff["out_normal"].normalized()
    f_axis = ff["axis"].normalized()
    ax_x = ff["side_axis"].normalized()
    ax_y = out_n.cross(ax_x).normalized()
    sh_rot = Matrix((ax_x, ax_y, out_n)).transposed()

    sh_pos = ff["center"] + out_n * (ff["max_out"] + 0.019 * hs) + f_axis * (0.008 * hs)
    r_max = 0.235 * hs
    dome_h = 0.044 * hs
    sh_thick = 0.013 * hs
    segs = 36

    # Concentric bands: Inner Royal-Blue field, Gold Filigree Ring, Outer Gleaming Silver Rim!
    bands = [
        (0.0,           r_max * 0.74, mat_blue,   "ValkShieldField"),
        (r_max * 0.74,  r_max * 0.83, mat_gold,   "ValkShieldGoldRing"),
        (r_max * 0.83,  r_max,        mat_silver, "ValkShieldSilverRim"),
    ]
    for r_in, r_out, bmat, bname in bands:
        bm_b = bmesh.new()
        v_in_f, v_out_f, v_in_b, v_out_b = [], [], [], []
        z_b_in = dome_h * (1.0 - (r_in / r_max) ** 2)
        z_b_out = dome_h * (1.0 - (r_out / r_max) ** 2)
        z_f_in = z_b_in + sh_thick
        z_f_out = z_b_out + sh_thick
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            v_out_f.append(bm_b.verts.new(sh_pos + sh_rot @ Vector((ca * r_out, sa * r_out, z_f_out))))
            v_out_b.append(bm_b.verts.new(sh_pos + sh_rot @ Vector((ca * r_out, sa * r_out, z_b_out))))
            if r_in > 1e-5:
                v_in_f.append(bm_b.verts.new(sh_pos + sh_rot @ Vector((ca * r_in, sa * r_in, z_f_in))))
                v_in_b.append(bm_b.verts.new(sh_pos + sh_rot @ Vector((ca * r_in, sa * r_in, z_b_in))))
        if r_in <= 1e-5:
            cf = bm_b.verts.new(sh_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick + 0.002 * hs)))
            cb = bm_b.verts.new(sh_pos + sh_rot @ Vector((0.0, 0.0, dome_h)))
            for k in range(segs):
                nk = (k + 1) % segs
                bm_b.faces.new((cf, v_out_f[k], v_out_f[nk]))
                bm_b.faces.new((cb, v_out_b[nk], v_out_b[k]))
        else:
            for k in range(segs):
                nk = (k + 1) % segs
                bm_b.faces.new((v_in_f[k], v_out_f[k], v_out_f[nk], v_in_f[nk]))
                bm_b.faces.new((v_in_b[nk], v_out_b[nk], v_out_b[k], v_in_b[k]))
        if r_out >= r_max * 0.99:
            for k in range(segs):
                nk = (k + 1) % segs
                bm_b.faces.new((v_out_f[k], v_out_b[k], v_out_b[nk], v_out_f[nk]))
        hero.attach_rigid_to_bone(_make_bmesh_obj(bname, bm_b, bmat, smooth=True), "farm.L")

    # Raised Central Gleaming Silver Norse Boss (Umbo) + 4 Ornate Silver Valkyrie Cross Arms + 8 Rim Studs!
    boss_c = sh_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick + 0.012 * hs))
    hero.attach_rigid_to_bone(
        add_sphere_part("ValkShieldBoss", boss_c, 0.048 * hs, mat_silver, segs=18, rings=10, scale_vec=(1.0, 1.0, 0.56), rot_mat=sh_rot),
        "farm.L",
    )
    hero.attach_rigid_to_bone(
        _build_torus_ribbon("ValkShieldBossRing", sh_pos + sh_rot @ Vector((0.0, 0.0, dome_h + sh_thick + 0.004 * hs)), 0.050 * hs, 0.009 * hs, 0.007 * hs, sh_rot, mat_gold, segs=24),
        "farm.L",
    )
    # 4 ornate tapered silver Norse cross rays radiating from boss to gold ring
    bm_rays = bmesh.new()
    for k in range(4):
        ang = k * math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        r_dir = Vector((ca, sa, 0.0))
        t_dir = Vector((-sa, ca, 0.0))
        pts_ray = []
        rads_ray = []
        for s_i, frac in enumerate((0.20, 0.42, 0.62, 0.78)):
            rr = r_max * frac
            zz = dome_h * (1.0 - (rr / r_max) ** 2) + sh_thick + 0.003 * hs
            pts_ray.append(sh_pos + sh_rot @ Vector((ca * rr, sa * rr, zz)))
            rads_ray.append((0.013 - 0.002 * abs(s_i - 1.5)) * hs)
        _loft_tube(bm_rays, pts_ray, rads_ray, segs=6, aspect_x=1.45, aspect_y=0.45, up_hint=out_n)
    hero.attach_rigid_to_bone(_make_bmesh_obj("ValkShieldRays", bm_rays, mat_silver, smooth=True), "farm.L")

    bm_studs = bmesh.new()
    for k in range(8):
        ang = k * math.pi * 0.25 + math.pi * 0.125
        rr = r_max * 0.915
        zz = dome_h * (1.0 - (rr / r_max) ** 2) + sh_thick + 0.002 * hs
        sp = sh_pos + sh_rot @ Vector((math.cos(ang) * rr, math.sin(ang) * rr, zz))
        ret = bmesh.ops.create_uvsphere(bm_studs, u_segments=8, v_segments=6, radius=0.0075 * hs)
        bmesh.ops.transform(bm_studs, matrix=Matrix.Translation(sp), verts=ret["verts"])
    hero.attach_rigid_to_bone(_make_bmesh_obj("ValkShieldStuds", bm_studs, mat_gold, smooth=True), "farm.L")

    # Twin Dark-Leather Interior Forearm Straps anchoring shield cleanly to Left forearm!
    arm_r = max(0.036 * hs, ff["max_out"] * 0.88)
    for si, along_off in enumerate((-0.056 * hs, 0.054 * hs)):
        loop_c = ff["center"] + f_axis * along_off
        z_sh = (sh_pos - loop_c).dot(out_n) + dome_h * 0.65
        pts_st = []
        for k in range(11):
            t = k / 10.0
            ang = math.radians(-100.0 + 200.0 * t)
            ca, sa = math.cos(ang), math.sin(ang)
            blend = (abs(t - 0.5) * 2.0) ** 2.0
            off_n = -ca * (arm_r + 0.008 * hs) + blend * (z_sh * 0.68)
            off_x = sa * (arm_r + 0.011 * hs)
            pts_st.append(loop_c + ax_x * off_x + out_n * off_n)
        hero.attach_rigid_to_bone(
            _build_spline_tube(f"ValkShieldStrap_{si}", pts_st, [0.008 * hs] * len(pts_st), mat_leather, segs=6, samples_per_seg=2, aspect=(0.55, 1.75), taper_tip=False),
            "farm.L",
        )


def _build_valkyrie_tunic_skirt(hero, bones, mat_black, mat_silver):
    """Build Valkyrie's pleated matte-obsidian Asgardian warrior thigh-tunic / pteruges skirt panels
    with silver trim hem POST-POSE, using BVH clearance so legs NEVER clip!"""
    pel_rot = bones["pelvis"]["matrix"].to_3x3()
    pel_right = (pel_rot @ Vector((1, 0, 0))).normalized()
    fwd_h = Vector((pel_right.y, -pel_right.x, 0.0))
    if fwd_h.y > 0:
        fwd_h = -fwd_h
    fwd_h.normalize()
    right_h = Vector((-fwd_h.y, fwd_h.x, 0.0)).normalized()

    belt_b = hero.get_posed_mesh_bounds(lambda n: n == "ValkBelt")
    waist_z = belt_b["min"].z + 0.012
    waist_c = Vector((belt_b["center"].x, belt_b["center"].y, waist_z))
    leg_blockers = [o for o in hero.all_objs if o is hero.body or "valkboots" in o.name.lower()]

    def _make_panel(pname, top_pts, drop_len, out_dir, bot_w_mult=1.22, sway=Vector()):
        u_segs = len(top_pts) - 1
        v_segs = 8
        top_mid = sum(top_pts, Vector()) / len(top_pts)
        bm = bmesh.new()
        grid = []
        for iv in range(v_segs + 1):
            tv = iv / float(v_segs)
            ws = 1.0 + (bot_w_mult - 1.0) * (tv ** 0.85)
            row = []
            for iu in range(u_segs + 1):
                tu = (iu / float(u_segs)) * 2.0 - 1.0
                pt = top_mid + (top_pts[iu] - top_mid) * ws
                pt.z = top_pts[iu].z - drop_len * tv
                billow = out_dir * (0.028 * (tv ** 0.80) + 0.010 * math.sin(tv * math.pi))
                fold = out_dir * (math.sin(tu * math.pi * 2.0) * 0.009 * (tv ** 0.90))
                dip = Vector((0.0, 0.0, -0.016 * (1.0 - tu * tu) * (tv ** 1.4)))
                row.append(bm.verts.new(pt + billow + fold + sway * (tv ** 1.2) + dip))
            grid.append(row)
        for iv in range(v_segs):
            for iu in range(u_segs):
                bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
        obj = _make_bmesh_obj(pname, bm, mat_black, smooth=True)
        _solidify_and_apply(obj, 0.009, offset=0.0)
        enforce_body_clearance(obj, leg_blockers, min_gap=0.016, push_bias=out_dir, smooth_iters=3, pin_top_z=waist_z - 0.025)
        hero.add_post_prop(obj)

        # Silver hem trim border
        bm_t = bmesh.new()
        tr = []
        for iv in (v_segs - 1, v_segs):
            tv = iv / float(v_segs)
            ws = 1.0 + (bot_w_mult - 1.0) * (tv ** 0.85)
            row = []
            for iu in range(u_segs + 1):
                tu = (iu / float(u_segs)) * 2.0 - 1.0
                pt = top_mid + (top_pts[iu] - top_mid) * ws
                pt.z = top_pts[iu].z - drop_len * tv
                billow = out_dir * (0.030 * (tv ** 0.80) + 0.010 * math.sin(tv * math.pi))
                fold = out_dir * (math.sin(tu * math.pi * 2.0) * 0.009 * (tv ** 0.90))
                dip = Vector((0.0, 0.0, -0.016 * (1.0 - tu * tu) * (tv ** 1.4)))
                row.append(bm_t.verts.new(pt + billow + fold + sway * (tv ** 1.2) + dip))
            tr.append(row)
        for iu in range(u_segs):
            bm_t.faces.new((tr[0][iu], tr[0][iu + 1], tr[1][iu + 1], tr[1][iu]))
        t_obj = _make_bmesh_obj(f"{pname}_Trim", bm_t, mat_silver, smooth=True)
        _solidify_and_apply(t_obj, 0.011, offset=0.0)
        enforce_body_clearance(t_obj, leg_blockers, min_gap=0.018, push_bias=out_dir, smooth_iters=2)
        hero.add_post_prop(t_obj)

    front_top = [waist_c + right_h * (math.sin(((i / 8.0) * 2.0 - 1.0) * 0.72) * 0.145) + fwd_h * (math.cos(((i / 8.0) * 2.0 - 1.0) * 0.72) * 0.125) for i in range(9)]
    _make_panel("ValkFrontTunic", front_top, drop_len=0.245, out_dir=fwd_h, bot_w_mult=1.20, sway=fwd_h * 0.035)

    back_top = [waist_c + right_h * (math.sin(((i / 8.0) * 2.0 - 1.0) * 0.84) * 0.155) - fwd_h * (math.cos(((i / 8.0) * 2.0 - 1.0) * 0.84) * 0.125) for i in range(9)]
    _make_panel("ValkBackTunic", back_top, drop_len=0.265, out_dir=-fwd_h, bot_w_mult=1.24, sway=-fwd_h * 0.035)

    for s_lbl, s_dir in (("L", right_h), ("R", -right_h)):
        side_top = [waist_c + s_dir * (math.cos(((i / 6.0) * 2.0 - 1.0) * 0.62) * 0.152) + fwd_h * (math.sin(((i / 6.0) * 2.0 - 1.0) * 0.62) * 0.105) for i in range(7)]
        _make_panel(f"ValkSideTunic_{s_lbl}", side_top, drop_len=0.225, out_dir=s_dir, bot_w_mult=1.18, sway=s_dir * 0.042)


def build_hero_valkyrie(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="female_heroic",
        height_mult=1.02,
        hand_styles={"L": "fist", "R": "grip"},
        expression={"brow": 0.45},
    )
    hs = hero.total_scale
    dz = hero.z_shift_head  # -0.0435 for female Studio base!

    # 1. Iconic Matte Obsidian-Black Asgardian Bodice, Bare Warrior Arms & Thighs, Noble Nordic Face (1024px UV!)
    c_obs    = hex_rgb01("#18181b")
    c_obs_hi = hex_rgb01("#2a2d36")
    c_silver = hex_rgb01("#cbd5e1")
    c_skin   = hex_rgb01("#e0b090")
    c_skin_s = hex_rgb01("#c08768")
    c_brow   = hex_rgb01("#8e6424")
    c_lash   = hex_rgb01("#1e1510")
    c_lip    = hex_rgb01("#b24852")

    def paint_valkyrie(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_skin
        ax = np.abs(X)

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_arm = np.isin(FS, [11, 12, 20, 21])
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        is_leg = np.isin(FS, [15, 16, 23, 24])
        is_torso = (~is_head) & (~is_arm) & (~is_hand) & (~is_leg)

        # Sleek sculpted sleeveless obsidian-black Asgardian warrior bodice (covers full ribcage/bust -> ZERO skin poke-through!)
        front_w = np.clip((-Y + 0.02) / 0.12, 0.0, 1.0)
        u_neck_z = 1.298 + 0.072 * (np.clip(ax / 0.105, 0.0, 1.35) ** 1.8) + 0.028 * (1.0 - front_w)
        armhole_x = 0.172 - 0.006 * front_w
        bodice = is_torso & (Z >= 0.720) & (Z < u_neck_z) & (ax < armhole_x)
        # Short dark battle-tunic/shorts under sculpted thigh skirt panels so ZERO skin gap shows!
        tunic_under = (Z >= 0.655) & (Z < 0.945) & (is_torso | np.isin(FS, [23, 24]))
        boot_under = (Z < 0.420)

        suit_mask = bodice | tunic_under | boot_under
        rgb[suit_mask] = c_obs

        # Subtle sculpted silver-iron Asgardian corset seams on obsidian bodice!
        seam_v = bodice & ((np.abs(ax - 0.052) < 0.004) | (np.abs(Z - 1.075) < 0.0045))
        neck_trim = is_torso & (np.abs(Z - (u_neck_z - 0.007)) < 0.007) & (ax < 0.132)
        rgb[seam_v] = c_obs_hi
        rgb[neck_trim] = c_silver * 0.78 + c_obs_hi * 0.22

        # Subtle natural arm/thigh skin shading
        skin_mask = ~suit_mask
        rgb[skin_mask & (~is_head) & (NY > 0.20)] = c_skin * 0.88 + c_skin_s * 0.12
        neck_sh = is_torso & (~suit_mask) & (Z > 1.31) & (Z < 1.39) & (Y < -0.01)
        rgb[neck_sh] = c_skin * 0.88 + c_skin_s * 0.12

        # Noble Heroic Female Asgardian Face (fierce confident warrior gaze, calibrated to GEO-body_female_realistic!)
        Zf = Z - dz
        front_face = is_head & (Y < -0.040)
        brow_curve = (
            1.586
            + 0.0076 * np.sin(np.clip((ax - 0.010) / 0.040, 0.0, 1.0) * math.pi)
            - 0.0052 * np.clip(1.0 - ax / 0.025, 0.0, 1.0)
        )
        brow_m = front_face & (ax > 0.008) & (ax < 0.053) & (np.abs(Zf - brow_curve) < 0.0044) & (Y < -0.068)
        rgb[brow_m] = rgb[brow_m] * 0.08 + c_brow * 0.92

        lash_arc_z = 1.539 + 0.0030 * np.sin(np.clip((ax - 0.016) / 0.034, 0.0, 1.0) * math.pi)
        lash_outer = front_face & (ax > 0.016) & (ax < 0.051) & (np.abs(Z - lash_arc_z) < 0.0032) & (Y < -0.112)
        lash_inner = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.098) & (Z > 1.530) & (Z < 1.546)
        rgb[lash_outer | lash_inner] = rgb[lash_outer | lash_inner] * 0.16 + c_lash * 0.84

        cheek = front_face & (ax > 0.018) & (ax < 0.058) & (Zf > 1.520) & (Zf < 1.564) & (Y < -0.060)
        cheek_col = np.clip(c_skin * np.array([1.02, 0.80, 0.74], dtype=np.float32), 0.0, 1.0)
        rgb[cheek] = rgb[cheek] * 0.74 + cheek_col * 0.26

        jaw_sh = front_face & (Zf < 1.486) & (ax > 0.024) & (Y < -0.045)
        rgb[jaw_sh] = rgb[jaw_sh] * 0.86 + c_skin_s * 0.14

        x_lip_n = np.clip(ax / 0.0245, 0.0, 1.2)
        up_lip_top = 1.464 + 0.0085 * np.cos(x_lip_n * math.pi * 0.5) * (0.86 + 0.18 * np.sin(np.clip(ax / 0.011, 0.0, 1.0) * math.pi))
        lo_lip_bot = 1.464 - 0.0102 * np.cos(x_lip_n * math.pi * 0.5)
        lip_zone = front_face & (ax < 0.0245) & (Y < -0.128) & (Z >= lo_lip_bot) & (Z <= up_lip_top)
        lip_seam = lip_zone & (np.abs(Z - 1.464) < 0.0014)
        rgb[lip_zone] = c_skin * 0.14 + c_lip * 0.86
        rgb[lip_seam] = c_lip * 0.62

        return rgb

    hero.paint_body_uv_texture("hero_valkyrie", paint_valkyrie, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f6f9fc", iris_hex="#2575e8", pupil_hex="#080e1a")

    # 2. Calibrated PBR Materials (matte obsidian armor & royal-blue cape vs gleaming Asgardian silver & gold!)
    mat_obs     = make_pbr_mat("ValkObsidian",   "#18181b", metallic=0.04, roughness=0.72, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_boot    = make_pbr_mat("ValkBootDark",   "#1c1e24", metallic=0.04, roughness=0.70, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_sole    = make_pbr_mat("ValkBootSole",   "#0e1014", metallic=0.04, roughness=0.84, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_cape    = make_pbr_mat("ValkRoyalCape",  "#1d4ed8", metallic=0.0,  roughness=0.76, coat=0.0,  sheen=0.16, specular=0.18, mobile_mat_type=0)
    mat_sh_blue = make_pbr_mat("ValkShieldBlue", "#1e40af", metallic=0.58, roughness=0.28, coat=0.24, mobile_mat_type=1)
    mat_silver  = make_pbr_mat("ValkSilver",     "#dce5f2", metallic=0.92, roughness=0.22, coat=0.28, mobile_mat_type=1)
    mat_blade   = make_pbr_mat("ValkDragonSteel","#eaf1fa", metallic=0.95, roughness=0.18, coat=0.32, mobile_mat_type=1)
    mat_gold    = make_pbr_mat("ValkAsgardGold", "#dfa936", metallic=0.90, roughness=0.24, coat=0.26, mobile_mat_type=1)
    mat_hair    = make_pbr_mat("ValkBlondeHair", "#deb23e", metallic=0.0,  roughness=0.72, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_leather = make_pbr_mat("ValkLeather",    "#4e2d18", metallic=0.02, roughness=0.74, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_marble  = make_pbr_mat("ValkBifMarble",  "#dce3ec", metallic=0.02, roughness=0.68, coat=0.0,  specular=0.24, mobile_mat_type=0)
    mat_marb_d  = make_pbr_mat("ValkBifSlabDk",  "#9aa7b8", metallic=0.04, roughness=0.74, coat=0.0,  specular=0.22, mobile_mat_type=0)

    # 3. Sculpted Golden-Blonde Crown Hair & Gleaming Silver Winged Circlet (`head`)
    hb = hero.get_head_bounds()
    _build_valkyrie_head_hair_and_circlet(hero, hb, mat_hair, mat_silver, mat_gold)

    # 4. Sculpted Obsidian Battle Bodice Shell (full torso/rib coverage — ZERO bust skin poke-through!), Vambraces, Belt & Boots!
    hero.extract_shell(
        "ValkBodice",
        lambda rx, ry, rz, fs: (fs in (1, 18, 19)) and (0.935 <= rz <= 1.298 + 0.072 * min(1.35, abs(rx) / 0.105) ** 1.8) and (abs(rx) < 0.172),
        mat_obs, offset=0.0055, thickness=0.0075, smooth_iters=3,
    )
    hero.extract_shell(
        "ValkVambraces",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.865 <= rz <= 0.998),
        mat_silver, offset=0.005, thickness=0.007, cuff_z_band=(0.955, 0.998), cuff_flare=0.011, smooth_iters=2,
    )
    hero.extract_shell(
        "ValkVambraceGoldTrim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.978 <= rz <= 1.002),
        mat_gold, offset=0.011, thickness=0.005, smooth_iters=2,
    )
    hero.extract_shell(
        "ValkBelt",
        lambda rx, ry, rz, fs: (0.910 <= rz <= 0.968) and (abs(rx) < 0.195) and (not (fs in (11, 12, 20, 21))),
        mat_silver, offset=0.008, thickness=0.010, smooth_iters=2,
    )
    hero.build_fitted_boots(
        "ValkBoots", mat_boot, top_z=0.415, cuff_flare=0.014,
        sole_mat=mat_sole, trim_mat=mat_silver, trim_band=0.025,
    )

    body_vs = [v.co for v in hero.body.data.vertices]

    # Sculpted Silver Knee Accents on Tall Warrior Boots (`shin.L` / `shin.R`)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, _, _ = hero.get_bone_rest_info(f"shin.{side}")
        hero.attach_rigid_to_bone(
            _build_armor_knee_cap(f"ValkKneeGuard_{side}", sh_h + Vector((sgn * 0.003 * hs, -0.044 * hs, 0.008 * hs)), (0.036 * hs, 0.026 * hs, 0.046 * hs), mat_silver),
            f"shin.{side}",
        )

    # 5. ICONIC TWIN SCULPTED GLEAMING SILVER BREASTPLATE DISCS (`chest` bone) + SILVER FILIGREE MEDALLION BELT BUCKLE!
    #    Centered cleanly on her upper bust apex with regal symmetry & flush contact!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        breast_pts = [
            p for p in body_vs
            if (sgn * p.x > 0.026 * hs) and (sgn * p.x < 0.115 * hs)
            and (1.145 * hs < p.z < 1.255 * hs) and (p.y < -0.08 * hs)
        ]
        if breast_pts:
            apex = min(breast_pts, key=lambda p: p.y)
            dc_x = apex.x * 0.90
            dc_y = apex.y - 0.008 * hs
            dc_z = apex.z + 0.020 * hs
        else:
            dc_x, dc_y, dc_z = sgn * 0.064 * hs, -0.142 * hs, 1.210 * hs
        d_pos = Vector((dc_x, dc_y, dc_z))
        d_rot = rot_deg(88, 0, -sgn * 14)
        # Main sculpted beveled gleaming silver breastplate disc
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"ValkDiscOuter_{side}", d_pos, 0.047 * hs, 0.041 * hs, 0.015 * hs, d_rot, mat_silver, segs=22, bevel=0.003 * hs),
            "chest",
        )
        # Raised concentric gold filigree inner ring + domed gleaming silver central boss!
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"ValkDiscRing_{side}", d_pos + Vector((sgn * 0.002 * hs, -0.007 * hs, 0.001 * hs)), 0.030 * hs, 0.026 * hs, 0.008 * hs, d_rot, mat_gold, segs=20, bevel=0.0018 * hs),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_sphere_part(f"ValkDiscBoss_{side}", d_pos + Vector((sgn * 0.003 * hs, -0.011 * hs, 0.001 * hs)), 0.018 * hs, mat_silver, segs=14, rings=8, scale_vec=(1.0, 0.52, 1.0)),
            "chest",
        )

    # Twin Gleaming Silver Shoulder Cloak Brooches anchoring the Royal-Blue Cape cleanly at collarbones!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        cz = 1.325 * hs
        cx = sgn * 0.105 * hs
        near_c = [p.y for p in body_vs if abs(p.z - cz) < 0.024 * hs and abs(p.x - cx) < 0.024 * hs and p.y < 0]
        cy = (min(near_c) if near_c else -0.088 * hs) - 0.005 * hs
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"ValkCapeBrooch_{side}", Vector((cx, cy, cz)), 0.023 * hs, 0.019 * hs, 0.010 * hs, rot_deg(66, 0, -sgn * 20), mat_silver, segs=16, bevel=0.0025 * hs),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_sphere_part(f"ValkCapeBroochGem_{side}", Vector((cx, cy - 0.005 * hs, cz + 0.002 * hs)), 0.009 * hs, mat_gold, segs=10, rings=8, scale_vec=(1.0, 0.6, 1.0)),
            "chest",
        )

    # Sculpted Silver Filigree Waist-Belt Medallion Buckle (`pelvis` bone)
    bz = 0.938 * hs
    near_b = [p.y for p in body_vs if abs(p.z - bz) < 0.024 * hs and abs(p.x) < 0.036 * hs and p.y < 0]
    by = (min(near_b) if near_b else -0.112 * hs) - 0.014 * hs
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("ValkBeltMedallion", Vector((0.0, by, bz)), 0.038 * hs, 0.034 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_silver, segs=20, bevel=0.003 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("ValkBeltMedInner", Vector((0.0, by - 0.006 * hs, bz)), 0.022 * hs, 0.018 * hs, 0.008 * hs, rot_deg(90, 0, 0), mat_gold, segs=16, bevel=0.002 * hs),
        "pelvis",
    )
    for sgn in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(f"ValkBeltPlaque_{sgn:+.0f}", Vector((sgn * 0.072 * hs, by + 0.024 * hs, bz)), (0.044 * hs, 0.014 * hs, 0.042 * hs), rot_deg(0, 0, -sgn * 26), mat_silver, bevel=0.003 * hs),
            "pelvis",
        )

    # 6. DRAGONFANG BROADSWORD (`hand.R`) + ORNATE ROUND ASGARDIAN SHIELD (`farm.L`)!
    _build_valkyrie_dragonfang(hero, mat_blade, mat_gold, mat_leather, mat_silver)
    _build_valkyrie_buckler_shield(hero, mat_sh_blue, mat_silver, mat_gold, mat_obs, mat_leather)

    # 7. NOBLE ASGARDIAN WARRIOR COMBAT STANCE (Sword sweeping cleanly outward-right, Shield angled proudly forward-left!)
    pose_angles = {
        "pelvis": ( -8, -14,  0),
        "spine":  ( -4, -10,  0),
        "chest":  ( -3,  -8,  0),
        "neck":   (  5,  10,  0),
        "head":   (  6,  22,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.19 * hs, -0.22 * hs, 0.08 * hs),
            "pole":   ( 0.30 * hs, -0.74 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.19 * hs,  0.19 * hs, 0.08 * hs),
            "pole":   (-0.30 * hs, -0.34 * hs, 0.46 * hs),
        },
        # Right hand gripping Dragonfang cleanly outward & dynamically forward-upward (tight museum silhouette!)
        "arm.R": {
            "target": (-0.34 * hs, -0.36 * hs, 1.04 * hs),
            "pole":   (-0.54 * hs,  0.08 * hs, 0.88 * hs),
            "hand_euler": (14.0, 0.0, 26.0),
        },
        # Left forearm raised in Asgardian shield-guard angled cleanly outward so BOTH shield face & chest discs shine!
        "arm.L": {
            "target": ( 0.34 * hs, -0.36 * hs, 1.08 * hs),
            "pole":   ( 0.62 * hs,  0.02 * hs, 0.88 * hs),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.89,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.14 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 24.0, "L": -46.0},
    )

    # Recenter horizontally cleanly over both warrior boots!
    fb = hero.get_posed_mesh_bounds(lambda n: "valkboots_bootfoot" in n.lower())
    _recenter_hero_xy(hero, bones, (fb["center"].x, fb["center"].y))

    # Diagnostic check for Dragonfang blade direction
    bl_b = hero.get_posed_mesh_bounds(lambda n: n == "DragonfangBlade")
    hl_b = hero.get_posed_mesh_bounds(lambda n: n == "DragonfangHilt")
    print(f"[VALKYRIE DRAGONFANG] Hilt->{hl_b['center']} BladeDir={(bl_b['center'] - hl_b['center']).normalized()}")

    # 8. POST-POSE SCULPTED PLEATED THIGH TUNIC SKIRT + TWIN GOLDEN WARRIOR BRAIDS + FLOWING ROYAL-BLUE CAPE!
    _build_valkyrie_tunic_skirt(hero, bones, mat_obs, mat_silver)
    _build_valkyrie_draped_braids_post_pose(hero, bones, mat_hair, mat_silver)

    # Flowing Royal-Blue Cloth Cape seated smoothly behind her shoulder clasps with guaranteed BVH clearance!
    sh_v = bones["uarm.L"]["head"] - bones["uarm.R"]["head"]
    cape_back = Vector((-sh_v.y, sh_v.x, 0.0))
    if cape_back.y < 0:
        cape_back = -cape_back
    cape_back = cape_back.normalized() if cape_back.length > 1e-4 else Vector((0.0, 1.0, 0.0))
    cape_off = cape_back * 0.072 + Vector((0.0, 0.0, -0.016))
    cape_obj = build_flowing_cape(
        "ValkRoyalBlueCape",
        bones["uarm.L"]["head"] + cape_off,
        bones["uarm.R"]["head"] + cape_off,
        bones["neck"]["head"] + cape_back * 0.074 + Vector((0.0, 0.0, -0.022)),
        mat_cape,
        length=1.18,
        top_w_mult=0.96,
        bot_w=0.94,
        back_sweep=0.38,
        side_sway=0.14,
        folds=6,
        fold_amp=0.044,
        thickness=0.011,
        floor_clear=0.072,
        shoulder_drape=False,
    )
    cape_blockers = [o for o in hero.all_objs if o is hero.body or "valkbacktunic" in o.name.lower() or "valkboots" in o.name.lower()]
    enforce_body_clearance(cape_obj, cape_blockers, min_gap=0.020, push_bias=cape_back, smooth_iters=3, pin_top_z=bones["neck"]["head"].z - 0.04)
    hero.add_post_prop(cape_obj)

    # 9. GOLDEN-VEINED ASGARDIAN BIFROST MARBLE PLINTH (r = 0.39 <= 0.39, z_base = 0.0; >=11–14mm step, ZERO Z-fighting!)
    plinth_h = 0.056
    base_h = 0.042
    # Lower white Asgardian marble terrace (top at z = 0.042 -> 14.0mm below inner temple dais!)
    hero.add_post_prop(_add_diorama_disc("ValkMarbleBase", 0.39, base_h, mat_marble, center_xy=(0.0, 0.0), segs=24, z_base=0.0, bevel=0.007))

    # Upper 12-sided carved grey-marble temple dais (z = 0.036..0.056, exact match with floor_z = 0.056!)
    # Built as strictly disjoint non-overlapping marble slabs separated by inlaid golden Bifrost ring & vein channels!
    r_in_ring = 0.246
    r_out_ring = 0.258
    r_dais = 0.325
    vein_a1, vein_a2 = math.radians(22.0), math.radians(-52.0)
    vn1x, vn1y = -math.sin(vein_a1), math.cos(vein_a1)
    vn2x, vn2y = -math.sin(vein_a2), math.cos(vein_a2)
    vg = 0.0055

    bm_dais = bmesh.new()
    # Inner marble medallion (r <= 0.246), sliced cleanly into 4 convex paving stones by the 2 vein channels
    inner_circle = [(math.cos(2.0 * math.pi * k / 24.0) * r_in_ring, math.sin(2.0 * math.pi * k / 24.0) * r_in_ring) for k in range(24)]
    for s1 in (-1.0, 1.0):
        p1 = _clip_poly_halfplane(inner_circle, s1 * vn1x * vg, s1 * vn1y * vg, s1 * vn1x, s1 * vn1y)
        for s2 in (-1.0, 1.0):
            p2 = _clip_poly_halfplane(p1, s2 * vn2x * vg, s2 * vn2y * vg, s2 * vn2x, s2 * vn2y)
            _extrude_chamfered_poly(bm_dais, p2, 0.036, plinth_h, chamfer=0.0018)

    # Outer 12-sided marble ring (r = 0.258..0.325), built as 12 convex trapezoids clipped against the 2 vein channels
    for k in range(12):
        a0 = 2.0 * math.pi * k / 12.0
        a1 = 2.0 * math.pi * (k + 1) / 12.0
        trap = [
            (math.cos(a0) * r_out_ring, math.sin(a0) * r_out_ring),
            (math.cos(a0) * r_dais,     math.sin(a0) * r_dais),
            (math.cos(a1) * r_dais,     math.sin(a1) * r_dais),
            (math.cos(a1) * r_out_ring, math.sin(a1) * r_out_ring),
        ]
        for s1 in (-1.0, 1.0):
            p1 = _clip_poly_halfplane(trap, s1 * vn1x * vg, s1 * vn1y * vg, s1 * vn1x, s1 * vn1y)
            for s2 in (-1.0, 1.0):
                p2 = _clip_poly_halfplane(p1, s2 * vn2x * vg, s2 * vn2y * vg, s2 * vn2x, s2 * vn2y)
                _extrude_chamfered_poly(bm_dais, p2, 0.036, plinth_h, chamfer=0.0018)
    hero.add_post_prop(_make_bmesh_obj("ValkMarbleInner", bm_dais, mat_marb_d, smooth=False))

    # Disjoint Inlaid Metallic-Gold Inner Ring & Bifrost Marble Vein Bars (z = 0.038..0.0555 -> 13.5mm above ValkMarbleBase, ZERO overlap w/ marble!)
    bm_gold_in = bmesh.new()
    # Continuous inlaid gold inner ring filling exact groove r = 0.247..0.257
    for k in range(24):
        a0 = 2.0 * math.pi * k / 24.0
        a1 = 2.0 * math.pi * (k + 1) / 24.0
        ring_seg = [
            (math.cos(a0) * (r_in_ring + 0.0008),  math.sin(a0) * (r_in_ring + 0.0008)),
            (math.cos(a0) * (r_out_ring - 0.0008), math.sin(a0) * (r_out_ring - 0.0008)),
            (math.cos(a1) * (r_out_ring - 0.0008), math.sin(a1) * (r_out_ring - 0.0008)),
            (math.cos(a1) * (r_in_ring + 0.0008),  math.sin(a1) * (r_in_ring + 0.0008)),
        ]
        _extrude_chamfered_poly(bm_gold_in, ring_seg, 0.038, plinth_h - 0.0005, chamfer=0.0)

    # Disjoint radial gold vein segments filling the exact vein grooves (split cleanly at center & inner gold ring!)
    vhw = vg - 0.0010
    vein_bars = [
        # (angle, t_start, t_end)
        (vein_a1, -r_in_ring + 0.002,  r_in_ring - 0.002),
        (vein_a1, -r_dais + 0.012,    -r_out_ring - 0.002),
        (vein_a1,  r_out_ring + 0.002, r_dais - 0.012),
        (vein_a2, -r_in_ring + 0.002, -0.0075),
        (vein_a2,  0.0075,             r_in_ring - 0.002),
        (vein_a2, -r_dais + 0.012,    -r_out_ring - 0.002),
        (vein_a2,  r_out_ring + 0.002, r_dais - 0.012),
    ]
    for vang, t0, t1 in vein_bars:
        dx, dy = math.cos(vang), math.sin(vang)
        nx, ny = -dy, dx
        bar = [
            (dx * t0 - nx * vhw, dy * t0 - ny * vhw),
            (dx * t1 - nx * vhw, dy * t1 - ny * vhw),
            (dx * t1 + nx * vhw, dy * t1 + ny * vhw),
            (dx * t0 + nx * vhw, dy * t0 + ny * vhw),
        ]
        _extrude_chamfered_poly(bm_gold_in, bar, 0.038, plinth_h - 0.0005, chamfer=0.0)
    hero.add_post_prop(_make_bmesh_obj("ValkBifrostGoldInlays", bm_gold_in, mat_gold, smooth=False))

    # Carved metallic-gold Bifrost outer temple rim ring on z=0.042 terrace (r = 0.342..0.362, top z = 0.053 -> 11.0mm above base!)
    hero.add_post_prop(_build_torus_ribbon("ValkBifrostGoldRing", Vector((0.0, 0.0, base_h + 0.005)), 0.352, 0.020, 0.012, Matrix.Identity(3), mat_gold, segs=32))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_valkyrie", hero.all_objs)
    export_hero_dual("hero_valkyrie", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1900)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_valkyrie",
            os.path.join(models_dir, "hero_valkyrie.glb"),
            os.path.join(audit_dir, "hero_valkyrie_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. WAR MACHINE — James Rhodes (Heroic Heavy Military Armor, target_scale=0.90)
# ===========================================================================

def _build_warmachine_helmet(hero, hb, mat_gun, mat_silver, mat_dark, mat_red_glow):
    """Build War Machine's heavy CAD-sharp faceted military Stark armor helmet:
    - Brushed titanium-silver angular faceplate with prominent overhanging brow visor & heavy jaw vents
    - Glowing crimson-red slit eyes recessed inside sharp jet-black armored sockets
    - Bulky angular matte gunmetal cranial dome, forehead central armored crest, heavy circular ear pods
      and armored combat neck gorget!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    chin_z = hb["min_z"]
    crown_z = hb["max_z"]

    y0 = front_y - 0.016 * sc

    # 1. CAD-Sharp Faceted Brushed Titanium-Silver War Machine Faceplate
    L = {
        "A0": (0.000,      y0 + 0.015 * sc, eye_z + 0.042 * sc),
        "A1": (0.022 * sc, y0 + 0.016 * sc, eye_z + 0.042 * sc),
        "A2": (0.026 * sc, y0 + 0.022 * sc, eye_z + 0.067 * sc),
        "A3": (0.058 * sc, y0 + 0.036 * sc, eye_z + 0.062 * sc),
        "A4": (0.075 * sc, y0 + 0.056 * sc, eye_z + 0.040 * sc),

        # Heavy menacing angular overhanging brow visor!
        "B0": (0.000,      y0 - 0.002 * sc, eye_z + 0.014 * sc),
        "B1": (0.015 * sc, y0 - 0.001 * sc, eye_z + 0.016 * sc),
        "B2": (0.052 * sc, y0 + 0.015 * sc, eye_z + 0.022 * sc),
        "B3": (0.078 * sc, y0 + 0.048 * sc, eye_z + 0.016 * sc),

        # Recessed sharp angular eye-socket floor
        "C0": (0.000,      y0 - 0.002 * sc, eye_z + 0.002 * sc),
        "C1": (0.015 * sc, y0 + 0.013 * sc, eye_z + 0.009 * sc),
        "C2": (0.048 * sc, y0 + 0.025 * sc, eye_z + 0.013 * sc),
        "C3": (0.015 * sc, y0 + 0.012 * sc, eye_z - 0.004 * sc),
        "C4": (0.048 * sc, y0 + 0.024 * sc, eye_z - 0.001 * sc),

        # Heavy beveled cheekbones
        "D0": (0.000,      y0 - 0.004 * sc, eye_z - 0.011 * sc),
        "D1": (0.014 * sc, y0 + 0.001 * sc, eye_z - 0.011 * sc),
        "D2": (0.053 * sc, y0 + 0.016 * sc, eye_z - 0.008 * sc),
        "D3": (0.077 * sc, y0 + 0.048 * sc, eye_z - 0.011 * sc),

        # Broad heavy armored upper muzzle shield
        "E0": (0.000,      y0 - 0.006 * sc, eye_z - 0.037 * sc),
        "E1": (0.018 * sc, y0 - 0.001 * sc, eye_z - 0.037 * sc),
        "E2": (0.050 * sc, y0 + 0.015 * sc, eye_z - 0.033 * sc),
        "E3": (0.069 * sc, y0 + 0.045 * sc, eye_z - 0.036 * sc),

        # Heavy horizontal mechanical mouth grille groove
        "F0": (0.000,      y0 - 0.001 * sc, chin_z + 0.041 * sc),
        "F1": (0.028 * sc, y0 + 0.004 * sc, chin_z + 0.041 * sc),
        "F2": (0.046 * sc, y0 + 0.019 * sc, chin_z + 0.032 * sc),
        "F3": (0.060 * sc, y0 + 0.046 * sc, chin_z + 0.023 * sc),

        "M0": (0.000,      y0 + 0.009 * sc, chin_z + 0.036 * sc),
        "M1": (0.028 * sc, y0 + 0.012 * sc, chin_z + 0.036 * sc),
        "M2": (0.044 * sc, y0 + 0.026 * sc, chin_z + 0.027 * sc),

        # Heavy broad squared military War Machine chin plate!
        "G0": (0.000,      y0 - 0.003 * sc, chin_z + 0.031 * sc),
        "G1": (0.027 * sc, y0 + 0.002 * sc, chin_z + 0.031 * sc),
        "G2": (0.043 * sc, y0 + 0.018 * sc, chin_z + 0.023 * sc),
        "G3": (0.053 * sc, y0 + 0.042 * sc, chin_z + 0.015 * sc),

        "H0": (0.000,      y0 + 0.005 * sc, chin_z - 0.004 * sc),
        "H1": (0.023 * sc, y0 + 0.009 * sc, chin_z - 0.003 * sc),
        "H2": (0.038 * sc, y0 + 0.024 * sc, chin_z + 0.003 * sc),
    }

    bm_f = bmesh.new()
    vmap = {}

    def _v(key, sgn=1.0):
        x, y, z = L[key]
        if abs(x) < 1e-6:
            kid = (key, 0)
            if kid not in vmap:
                vmap[kid] = bm_f.verts.new(Vector((0.0, y, z)))
            return vmap[kid]
        kid = (key, 1 if sgn > 0 else -1)
        if kid not in vmap:
            vmap[kid] = bm_f.verts.new(Vector((sgn * x, y, z)))
        return vmap[kid]

    def _sym(keys):
        bm_f.faces.new([_v(k, 1.0) for k in keys])
        bm_f.faces.new([_v(k, -1.0) for k in reversed(keys)])

    _sym(("A0", "B0", "B1", "A1"))
    _sym(("A1", "B1", "B2", "A2"))
    _sym(("A2", "B2", "A3"))
    _sym(("A3", "B2", "B3", "A4"))
    _sym(("B0", "C0", "C1", "B1"))
    _sym(("B1", "C1", "C2", "B2"))
    _sym(("B2", "C2", "C4", "D2"))
    _sym(("B2", "D2", "D3", "B3"))
    _sym(("C1", "C3", "C4", "C2"))
    _sym(("C3", "D1", "D2", "C4"))
    _sym(("C0", "D0", "D1", "C3"))
    _sym(("C0", "C3", "C1"))
    _sym(("D0", "E0", "E1", "D1"))
    _sym(("D1", "E1", "E2", "D2"))
    _sym(("D2", "E2", "E3", "D3"))
    _sym(("E0", "F0", "F1", "E1"))
    _sym(("E1", "F1", "F2", "E2"))
    _sym(("E2", "F2", "F3", "E3"))
    _sym(("F0", "M0", "M1", "F1"))
    _sym(("F1", "M1", "M2", "F2"))
    _sym(("M0", "G0", "G1", "M1"))
    _sym(("M1", "G1", "G2", "M2"))
    _sym(("F2", "M2", "G2", "G3"))
    _sym(("F2", "G3", "F3"))
    _sym(("G0", "H0", "H1", "G1"))
    _sym(("G1", "H1", "H2", "G2"))
    _sym(("G2", "H2", "G3"))

    face_obj = _make_bmesh_obj("WMHelmFaceplate", bm_f, mat_silver, smooth=False)
    _solidify_and_apply(face_obj, 0.0055 * sc, offset=1.0, bevel_w=0.0012 * sc, edge_split_deg=26.0, smooth=True)
    hero.attach_rigid_to_bone(face_obj, "head")

    # 2. Razor-Sharp Dark Eye Frames + Glowing CRIMSON-RED Slit Eyes!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        p_tl = Vector((sgn * L["C1"][0], L["C1"][1], L["C1"][2]))
        p_tr = Vector((sgn * L["C2"][0], L["C2"][1], L["C2"][2]))
        p_bl = Vector((sgn * L["C3"][0], L["C3"][1], L["C3"][2]))
        p_br = Vector((sgn * L["C4"][0], L["C4"][1], L["C4"][2]))
        ec = (p_tl + p_tr + p_bl + p_br) * 0.25
        u_ax = ((p_tr - p_tl) + (p_br - p_bl)).normalized()
        v_raw = ((p_tl - p_bl) + (p_tr - p_br)).normalized()
        n_ax = u_ax.cross(v_raw).normalized()
        if n_ax.y > 0:
            n_ax = -n_ax
        v_ax = n_ax.cross(u_ax).normalized()
        if v_ax.z < 0:
            v_ax = -v_ax
        u_r = v_ax.cross(n_ax).normalized()
        rot_eye = Matrix((u_r, n_ax, v_ax)).transposed()
        eye_len = (p_tr - p_tl).length
        eye_h = (p_tl - p_bl).length

        hero.attach_rigid_to_bone(
            add_faceted_box(f"WMHelmEyeFrame_{side}", ec + n_ax * (0.0025 * sc), (eye_len * 0.98, 0.007 * sc, eye_h * 0.94), rot_eye, mat_dark, bevel=0.0008 * sc),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"WMEyeSlit_{side}", ec + n_ax * (0.0055 * sc), (eye_len * 0.82, 0.004 * sc, eye_h * 0.56), rot_eye, mat_red_glow, bevel=0.0006 * sc),
            "head",
        )

    # Dark mechanical mouth slit & chin vent strips
    m_pts = [
        Vector((-L["M2"][0], L["M2"][1] - 0.003 * sc, L["M2"][2])),
        Vector((-L["M1"][0], L["M1"][1] - 0.003 * sc, L["M1"][2])),
        Vector(( 0.0,        L["M0"][1] - 0.003 * sc, L["M0"][2])),
        Vector(( L["M1"][0], L["M1"][1] - 0.003 * sc, L["M1"][2])),
        Vector(( L["M2"][0], L["M2"][1] - 0.003 * sc, L["M2"][2])),
    ]
    hero.attach_rigid_to_bone(add_tapered_curve_mesh("WMMouthGroove", m_pts, 0.0030 * sc, mat_dark, segs=6), "head")

    # 3. Heavy Matte Charcoal-Gunmetal Cranial Armor Shell (sleek, tight military combat silhouette!)
    u_segs, v_segs = 38, 20
    bm_d = bmesh.new()
    shell_c = Vector((0.0, hc.y + 0.007 * sc, eye_z + 0.007 * sc))
    rx_max = hw * 1.15
    ry_max = hd * 1.14
    rz_up = (crown_z - shell_c.z) + 0.009 * sc
    rz_dn = (shell_c.z - chin_z) + 0.012 * sc

    dome_grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        phi = 0.08 + tv * (math.pi * 0.86)
        row = []
        for iu in range(u_segs):
            th = (iu / float(u_segs)) * 2.0 * math.pi
            st, ct = math.sin(th), math.cos(th)
            sp, cp = math.sin(phi), math.cos(phi)
            rz = rz_up if cp >= 0 else rz_dn
            # Slight tactical flattening of upper crown dome so it reads like tight armored Stark helmet (not bulbous!)
            z = shell_c.z + cp * rz - (0.005 * sc * (cp ** 3) if cp > 0.5 else 0.0)
            jaw_taper = 1.0 if cp >= -0.15 else max(0.76, 1.0 - ((-cp - 0.15) / 0.85) * 0.24)
            x = st * sp * rx_max * jaw_taper
            y_rad = ry_max * (0.98 if ct > 0 else 1.10)
            y = shell_c.y - ct * sp * y_rad * (0.90 + 0.10 * jaw_taper)
            if ct > 0.45 and abs(x) < 0.072 * sc and (chin_z + 0.008 * sc) < z < (eye_z + 0.045 * sc):
                y += 0.024 * sc * ((ct - 0.45) / 0.55)
            # Crisp angular armored crown spine
            if cp > 0.40:
                crest_w = math.exp(-((x / (0.020 * sc)) ** 2))
                z += crest_w * 0.0050 * sc * ((cp - 0.40) / 0.60)
            row.append(bm_d.verts.new(Vector((x, y, z))))
        dome_grid.append(row)

    apex_v = bm_d.verts.new(Vector((0.0, shell_c.y + 0.004 * sc, shell_c.z + rz_up + 0.001 * sc)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_d.faces.new((apex_v, dome_grid[0][niu], dome_grid[0][iu]))
    for iv in range(v_segs):
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            v00, v01 = dome_grid[iv][iu], dome_grid[iv][niu]
            v11, v10 = dome_grid[iv + 1][niu], dome_grid[iv + 1][iu]
            fc = (v00.co + v01.co + v11.co + v10.co) * 0.25
            if fc.z < chin_z - 0.002 * sc and fc.y > hc.y - 0.03 * sc:
                continue
            bm_d.faces.new((v00, v01, v11, v10))

    dome_obj = _make_bmesh_obj("WMHelmDome", bm_d, mat_gun, smooth=True)
    _solidify_and_apply(dome_obj, 0.006 * sc, offset=1.0)
    hero.attach_rigid_to_bone(dome_obj, "head")

    # Crisp brushed-silver central tactical crown spine rail running over helmet dome!
    hero.attach_rigid_to_bone(
        add_faceted_box("WMHelmCrownRail", Vector((0.0, shell_c.y + 0.006 * sc, shell_c.z + rz_up + 0.004 * sc)), (0.024 * sc, 0.105 * sc, 0.010 * sc), rot_deg(6, 0, 0), mat_silver, bevel=0.002 * sc),
        "head",
    )

    # Forehead charcoal-gunmetal armor wedge flush in faceplate top notch!
    bm_nw = bmesh.new()
    nw_f = [
        bm_nw.verts.new(Vector((-L["A1"][0], L["A1"][1] - 0.002 * sc, L["A1"][2]))),
        bm_nw.verts.new(Vector(( L["A1"][0], L["A1"][1] - 0.002 * sc, L["A1"][2]))),
        bm_nw.verts.new(Vector(( L["A2"][0], L["A2"][1] + 0.004 * sc, L["A2"][2] + 0.005 * sc))),
        bm_nw.verts.new(Vector((-L["A2"][0], L["A2"][1] + 0.004 * sc, L["A2"][2] + 0.005 * sc))),
    ]
    nw_b = [bm_nw.verts.new(v.co + Vector((0.0, 0.024 * sc, 0.002 * sc))) for v in nw_f]
    bm_nw.faces.new(nw_f)
    bm_nw.faces.new(list(reversed(nw_b)))
    for k in range(4):
        nk = (k + 1) % 4
        bm_nw.faces.new((nw_f[k], nw_f[nk], nw_b[nk], nw_b[k]))
    nw_obj = _make_bmesh_obj("WMHelmForeheadWedge", bm_nw, mat_gun, smooth=False)
    _solidify_and_apply(nw_obj, 0.0, bevel_w=0.0012 * sc, edge_split_deg=30.0, smooth=True)
    hero.attach_rigid_to_bone(nw_obj, "head")

    # Side armored jaw plates & bulky circular military comm/ear sensor pods!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"WMHelmJawGuard_{side}",
                Vector((sgn * 0.058 * sc, y0 + 0.048 * sc, chin_z + 0.022 * sc)),
                (0.026 * sc, 0.066 * sc, 0.046 * sc), rot_deg(12, 0, -sgn * 20), mat_gun, bevel=0.0035 * sc,
            ),
            "head",
        )
        ex = sgn * (rx_max * 0.96)
        ey = shell_c.y + 0.008 * sc
        ez = eye_z - 0.010 * sc
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"WMHelmEarPod_{side}", Vector((ex, ey, ez)), 0.036 * sc, 0.030 * sc, 0.018 * sc, rot_deg(0, 90, 0), mat_gun, segs=18, bevel=0.003 * sc),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"WMHelmEarRing_{side}", Vector((ex + sgn * 0.007 * sc, ey, ez)), 0.022 * sc, 0.019 * sc, 0.008 * sc, rot_deg(0, 90, 0), mat_silver, segs=16, bevel=0.002 * sc),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"WMHelmEarCore_{side}", Vector((ex + sgn * 0.010 * sc, ey, ez)), 0.011 * sc, 0.011 * sc, 0.006 * sc, rot_deg(0, 90, 0), mat_dark, segs=12, bevel=0.001 * sc),
            "head",
        )

    hero.attach_rigid_to_bone(
        add_faceted_box("WMHelmChinCradle", Vector((0.0, y0 + 0.042 * sc, chin_z - 0.004 * sc)), (hw * 1.08, 0.054 * sc, 0.020 * sc), rot_deg(8, 0, 0), mat_gun, bevel=0.003 * sc),
        "head",
    )

    nh, nt, _ = hero.get_bone_rest_info("neck")
    neck_c = nh.lerp(nt, 0.45)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WMNeckGorget", neck_c, 0.076 * sc, 0.070 * sc, 0.098 * sc, None, mat_dark, segs=18, bevel=0.004 * sc),
        "neck",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WMNeckSilverCollar", neck_c + Vector((0, 0, -0.018 * sc)), 0.086 * sc, 0.080 * sc, 0.036 * sc, None, mat_silver, segs=18, bevel=0.004 * sc),
        "neck",
    )


def _build_warmachine_shoulder_arsenal(hero, hb, mat_gun, mat_silver, mat_dark, mat_red_glow, mat_warhead, pre_yaw_deg=-14.0):
    """Build War Machine's SIGNATURE HEAVY SHOULDER ARSENAL attached 100% solidly to a heavy
    dorsal armored backpack pylon (`chest` bone — ZERO floating parts, ZERO helmet/pauldron clipping!):
      - Heavy Dorsal Armored Backpack & Twin Articulated Over-Shoulder Mounting Pylons
      - RIGHT Shoulder (-X): Over-Mounted 6-Barrel Rotary Gatling Minigun + Barrel Clamps +
        Red Targeting Sensor + Curved Segmented Ammo Feed Belt down into backpack hopper!
      - LEFT Shoulder (+X): Armored Rectangular 6-Tube Missile Launcher Pod (3x2 tubes w/ Red Warheads!)
    Pre-yawed slightly around Z (`pre_yaw_deg`) so after chest combat twist both weapons aim straight forward!"""
    hs = hero.total_scale
    body_vs = [v.co for v in hero.body.data.vertices]
    back_pts = [p.y for p in body_vs if abs(p.x) < 0.14 * hs and (1.12 * hs < p.z < 1.38 * hs) and p.y > 0]
    back_y = max(back_pts) if back_pts else 0.115 * hs

    def _att(obj):
        return hero.attach_rigid_to_bone(obj, "chest")

    # -----------------------------------------------------------------------
    # 1. HEAVY ARMORED DORSAL BACKPACK & POWER-CELL RIG (embedded flush onto upper back!)
    # -----------------------------------------------------------------------
    pack_c = Vector((0.0, back_y + 0.046 * hs, 1.255 * hs))
    _att(add_faceted_box("WMBackpackMain", pack_c, (0.245 * hs, 0.118 * hs, 0.255 * hs), rot_deg(4, 0, 0), mat_gun, bevel=0.010 * hs))
    _att(add_faceted_box("WMBackpackSpine", pack_c + Vector((0.0, 0.048 * hs, 0.005 * hs)), (0.072 * hs, 0.040 * hs, 0.225 * hs), rot_deg(4, 0, 0), mat_silver, bevel=0.006 * hs))
    # Twin side ammo/hydraulic drums on backpack flanks
    for sgn, lbl in ((1.0, "L"), (-1.0, "R")):
        _att(add_faceted_box(
            f"WMBackpackPod_{lbl}", pack_c + Vector((sgn * 0.118 * hs, 0.012 * hs, -0.010 * hs)),
            (0.068 * hs, 0.095 * hs, 0.195 * hs), rot_deg(4, 0, sgn * 8), mat_dark, bevel=0.007 * hs,
        ))
        # Twin rear thruster exhaust vents at bottom of backpack
        _att(add_faceted_cylinder(
            f"WMBackpackVent_{lbl}", pack_c + Vector((sgn * 0.075 * hs, 0.036 * hs, -0.125 * hs)),
            0.026 * hs, 0.020 * hs, 0.042 * hs, rot_deg(-20, 0, 0), mat_silver, segs=12, bevel=0.002 * hs,
        ))

    # -----------------------------------------------------------------------
    # 2. RIGHT SHOULDER (-X) PYLON + 6-BARREL ROTARY GATLING MINIGUN + AMMO BELT!
    # -----------------------------------------------------------------------
    # Measure safe shoulder clearance outside helmet (-X) and above right pauldron (+Z)
    gun_x = -0.205 * hs
    gun_z = 1.545 * hs
    gun_pivot = Vector((gun_x, back_y + 0.015 * hs, gun_z))

    # Solid 2-segment articulated armored mounting pylon connecting Backpack Top-Right -> Minigun Turret!
    pylon_r_pts = [
        pack_c + Vector((-0.105 * hs, 0.010 * hs, 0.105 * hs)),
        Vector((-0.178 * hs, back_y + 0.068 * hs, 1.445 * hs)),
        gun_pivot + Vector((0.0, 0.048 * hs, -0.022 * hs)),
        gun_pivot + Vector((0.0, 0.025 * hs, -0.008 * hs)),
    ]
    _att(_build_spline_tube("WMPylonArm_R", pylon_r_pts, [0.024 * hs, 0.021 * hs, 0.019 * hs, 0.018 * hs], mat_silver, segs=8, samples_per_seg=2, aspect=(1.15, 0.85), taper_tip=False))
    # Heavy rotary turret swivel joint cylinder right under minigun receiver
    _att(add_faceted_cylinder("WMTurretSwivel_R", gun_pivot + Vector((0.0, 0.035 * hs, -0.026 * hs)), 0.026 * hs, 0.026 * hs, 0.036 * hs, None, mat_dark, segs=14, bevel=0.003 * hs))

    # Local minigun orientation frame: aimed straight forward (-Y) pre-yawed cleanly!
    g_rot = rot_deg(-3.0, 0.0, pre_yaw_deg)
    g_fwd = (g_rot @ Vector((0.0, -1.0, 0.0))).normalized()
    g_right = (g_rot @ Vector((1.0, 0.0, 0.0))).normalized()
    g_up = (g_rot @ Vector((0.0, 0.0, 1.0))).normalized()
    rot_bar = Matrix((g_right, g_up, g_fwd)).transposed()  # cylinder Z aligned along g_fwd!

    def _gp(rx, fy, uz):
        return gun_pivot + g_right * (rx * hs) + g_fwd * (fy * hs) + g_up * (uz * hs)

    # Heavy Armored Minigun Breech Receiver & Rotary Drive Motor Drum
    _att(add_faceted_box("WMMinigunReceiver", _gp(0.0, -0.010, 0.004), (0.072 * hs, 0.145 * hs, 0.076 * hs), g_rot, mat_gun, bevel=0.006 * hs))
    _att(add_faceted_cylinder("WMMinigunMotor", _gp(0.0, -0.068, 0.018), 0.024 * hs, 0.020 * hs, 0.068 * hs, rot_bar, mat_silver, segs=14, bevel=0.002 * hs))
    _att(add_faceted_cylinder("WMMinigunCollar", _gp(0.0, 0.070, 0.002), 0.034 * hs, 0.032 * hs, 0.024 * hs, rot_bar, mat_dark, segs=16, bevel=0.002 * hs))

    # 6 Machined Titanium-Silver Rotating Gatling Barrels (merged cleanly into 1 bmesh for crisp lean export!)
    bar_len = 0.325 * hs
    bar_start = 0.080
    bar_mid = bar_start + (bar_len / hs) * 0.5
    ring_r = 0.0205 * hs
    bm_bars = bmesh.new()
    for bi in range(6):
        ang = math.radians(bi * 60.0 + 30.0)
        bx = math.cos(ang) * ring_r
        bz = math.sin(ang) * ring_r
        b_pos = _gp(bx / hs, bar_mid, 0.002 + bz / hs)
        ret = bmesh.ops.create_cone(bm_bars, cap_ends=True, cap_tris=False, segments=10, radius1=0.0064 * hs, radius2=0.0062 * hs, depth=bar_len)
        bmesh.ops.transform(bm_bars, matrix=Matrix.Translation(b_pos) @ rot_bar.to_4x4(), verts=ret["verts"])
    _att(_make_bmesh_obj("WMMinigunBarrels6", bm_bars, mat_silver, smooth=True))

    # Central rotor drive axle + 3 Crisp Circular Barrel Clamp Discs (breech, mid, heavy muzzle flash ring!)
    _att(add_faceted_cylinder("WMMinigunAxle", _gp(0.0, bar_mid - 0.012, 0.002), 0.008 * hs, 0.008 * hs, bar_len * 0.92, rot_bar, mat_dark, segs=10, bevel=0.001 * hs))
    bm_cl = bmesh.new()
    for f_off, r_cl, cl_t in [
        (bar_start + 0.060, 0.032, 0.015),
        (bar_start + 0.185, 0.032, 0.016),
        (bar_start + 0.305, 0.034, 0.022),
    ]:
        ret = bmesh.ops.create_cone(bm_cl, cap_ends=True, cap_tris=False, segments=16, radius1=r_cl * hs, radius2=r_cl * hs, depth=cl_t * hs)
        bmesh.ops.transform(bm_cl, matrix=Matrix.Translation(_gp(0.0, f_off, 0.002)) @ rot_bar.to_4x4(), verts=ret["verts"])
    _att(_make_bmesh_obj("WMMinigunClamps", bm_cl, mat_dark, smooth=False))

    # Outer Side Targeting Sensor Pod with Glowing Crimson-Red Optic Lens!
    _att(add_faceted_box("WMMinigunSensor", _gp(-0.044, 0.032, 0.022), (0.024 * hs, 0.068 * hs, 0.028 * hs), g_rot, mat_dark, bevel=0.003 * hs))
    _att(add_faceted_cylinder("WMMinigunSensorEye", _gp(-0.044, 0.067, 0.022), 0.009 * hs, 0.008 * hs, 0.008 * hs, rot_bar, mat_red_glow, segs=12, bevel=0.001 * hs))

    # Curved Segmented Armored Ammo Feed Belt connecting Minigun Receiver -> Backpack Ammo Hopper!
    ammo_pts = [
        _gp(0.020, -0.025, -0.030),
        _gp(0.052, -0.040, -0.095),
        pack_c + Vector((-0.115 * hs, 0.032 * hs, 0.045 * hs)),
        pack_c + Vector((-0.105 * hs, 0.018 * hs, -0.045 * hs)),
    ]
    _att(_build_spline_tube("WMMinigunAmmoBelt", ammo_pts, [0.016 * hs, 0.018 * hs, 0.018 * hs, 0.016 * hs], mat_dark, segs=8, samples_per_seg=3, aspect=(1.55, 0.50), taper_tip=False))
    belt_s = _catmull_rom(ammo_pts, samples_per_seg=3)
    bm_al = bmesh.new()
    for ai in range(1, len(belt_s) - 1, 2):
        ad = (belt_s[ai + 1] - belt_s[ai - 1]).normalized()
        q_a = Vector((0, 0, 1)).rotation_difference(ad).to_matrix()
        ret = bmesh.ops.create_cube(bm_al, size=1.0)
        xf = Matrix.Translation(belt_s[ai]) @ q_a.to_4x4() @ Matrix.Diagonal((0.030 * hs, 0.018 * hs, 0.009 * hs, 1.0))
        bmesh.ops.transform(bm_al, matrix=xf, verts=ret["verts"])
    _att(_make_bmesh_obj("WMAmmoLinks", bm_al, mat_silver, smooth=False))

    # -----------------------------------------------------------------------
    # 3. LEFT SHOULDER (+X) PYLON + ARMORED 6-TUBE MISSILE LAUNCHER POD!
    # -----------------------------------------------------------------------
    pod_pivot = Vector((0.205 * hs, back_y + 0.025 * hs, 1.535 * hs))
    pylon_l_pts = [
        pack_c + Vector((0.105 * hs, 0.010 * hs, 0.105 * hs)),
        Vector((0.178 * hs, back_y + 0.068 * hs, 1.440 * hs)),
        pod_pivot + Vector((0.0, 0.042 * hs, -0.025 * hs)),
        pod_pivot + Vector((0.0, 0.015 * hs, -0.008 * hs)),
    ]
    _att(_build_spline_tube("WMPylonArm_L", pylon_l_pts, [0.024 * hs, 0.021 * hs, 0.019 * hs, 0.018 * hs], mat_silver, segs=8, samples_per_seg=2, aspect=(1.15, 0.85), taper_tip=False))
    _att(add_faceted_cylinder("WMTurretSwivel_L", pod_pivot + Vector((0.0, 0.028 * hs, -0.026 * hs)), 0.026 * hs, 0.026 * hs, 0.034 * hs, None, mat_dark, segs=14, bevel=0.003 * hs))

    p_rot = rot_deg(12.0, 0.0, pre_yaw_deg)
    p_fwd = (p_rot @ Vector((0.0, -1.0, 0.0))).normalized()
    p_right = (p_rot @ Vector((1.0, 0.0, 0.0))).normalized()
    p_up = (p_rot @ Vector((0.0, 0.0, 1.0))).normalized()
    rot_m = Matrix((p_right, p_up, p_fwd)).transposed()

    def _pp(rx, fy, uz):
        return pod_pivot + p_right * (rx * hs) + p_fwd * (fy * hs) + p_up * (uz * hs)

    _att(add_faceted_box("WMMissileBox", _pp(0.0, 0.015, 0.025), (0.124 * hs, 0.145 * hs, 0.094 * hs), p_rot, mat_gun, bevel=0.007 * hs))
    _att(add_faceted_box("WMMissileBezel", _pp(0.0, 0.084, 0.025), (0.130 * hs, 0.018 * hs, 0.100 * hs), p_rot, mat_silver, bevel=0.003 * hs))
    _att(add_faceted_box("WMMissileFaceRecess", _pp(0.0, 0.088, 0.025), (0.110 * hs, 0.014 * hs, 0.080 * hs), p_rot, mat_dark, bevel=0.002 * hs))
    _att(add_faceted_box("WMMissileRearVent", _pp(0.0, -0.062, 0.025), (0.106 * hs, 0.022 * hs, 0.076 * hs), p_rot, mat_dark, bevel=0.003 * hs))

    # 6 Recessed Launch Tubes + 6 Crimson-Red Conical Warheads (merged cleanly per material!)
    bm_mt = bmesh.new()
    bm_mw = bmesh.new()
    for rx_m in (-0.034, 0.0, 0.034):
        for uz_m in (0.006, 0.044):
            ret_t = bmesh.ops.create_cone(bm_mt, cap_ends=True, cap_tris=False, segments=12, radius1=0.0145 * hs, radius2=0.0145 * hs, depth=0.012 * hs)
            bmesh.ops.transform(bm_mt, matrix=Matrix.Translation(_pp(rx_m, 0.092, uz_m)) @ rot_m.to_4x4(), verts=ret_t["verts"])
            ret_w = bmesh.ops.create_cone(bm_mw, cap_ends=True, cap_tris=False, segments=12, radius1=0.0115 * hs, radius2=0.0022 * hs, depth=0.026 * hs)
            bmesh.ops.transform(bm_mw, matrix=Matrix.Translation(_pp(rx_m, 0.104, uz_m)) @ rot_m.to_4x4(), verts=ret_w["verts"])
    _att(_make_bmesh_obj("WMMissileTubes6", bm_mt, mat_silver, smooth=True))
    _att(_make_bmesh_obj("WMMissileWarheads6", bm_mw, mat_warhead, smooth=True))


def _build_warmachine_wrist_cannons(hero, mat_gun, mat_silver, mat_dark, mat_red_glow):
    """Build twin dorsal forearm-mounted heavy gunmetal dual-barrel wrist cannons on BOTH gauntlets!"""
    hs = hero.total_scale
    for side in ("L", "R"):
        ff = hero.get_forearm_outer_frame(side)
        out_n = ff["out_normal"].normalized()
        f_ax = ff["axis"].normalized()
        s_ax = ff["side_axis"].normalized()
        rot_box = Matrix((s_ax, out_n, f_ax)).transposed()
        rot_bar = Matrix((s_ax, out_n, f_ax)).transposed()

        # Mount flush on dorsal forearm surface (avoiding any hand/gauntlet clipping!)
        base_c = ff["center"] + out_n * (ff["max_out"] * 0.96 + 0.012 * hs) + f_ax * (0.012 * hs)
        hero.attach_rigid_to_bone(
            add_faceted_box(f"WMWristGunBody_{side}", base_c, (0.050 * hs, 0.034 * hs, 0.125 * hs), rot_box, mat_gun, bevel=0.004 * hs),
            f"farm.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"WMWristGunCap_{side}", base_c + out_n * (0.014 * hs) - f_ax * (0.010 * hs), (0.036 * hs, 0.014 * hs, 0.088 * hs), rot_box, mat_silver, bevel=0.002 * hs),
            f"farm.{side}",
        )
        for bi, sx_off in enumerate((-0.013, 0.013)):
            bar_p = base_c + s_ax * (sx_off * hs) + f_ax * (0.095 * hs) + out_n * (0.004 * hs)
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(f"WMWristBarrel_{side}_{bi}", bar_p, 0.0085 * hs, 0.0078 * hs, 0.098 * hs, rot_bar, mat_silver, segs=10, bevel=0.0012 * hs),
                f"farm.{side}",
            )
            # Subtle muzzle tip ring
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(f"WMWristMuzzle_{side}_{bi}", bar_p + f_ax * (0.048 * hs), 0.0095 * hs, 0.0088 * hs, 0.014 * hs, rot_bar, mat_dark, segs=10, bevel=0.001 * hs),
                f"farm.{side}",
            )
            if side == "R":
                hero.attach_rigid_to_bone(
                    add_faceted_cylinder(f"WMWristGlow_{bi}", bar_p + f_ax * (0.055 * hs), 0.0055 * hs, 0.0050 * hs, 0.008 * hs, rot_bar, mat_red_glow, segs=10, bevel=0.0005 * hs),
                    f"farm.{side}",
                )


def build_hero_war_machine(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.04,
        hand_styles={"L": "fist", "R": "open"},
        expression={"style": "neutral", "brow": 0.0},
    )
    hb = hero.get_head_bounds()
    hs = hero.total_scale
    hero.shrink_head_for_helmet(amount=0.015, include_face=True, hide_eyes=True)

    # 1. Tactical Matte Gunmetal & Brushed Titanium-Silver Segmented Armor UV (1024x1024!)
    c_gun    = hex_rgb01("#272b33")
    c_gun_d  = hex_rgb01("#14171d")
    c_silver = hex_rgb01("#9ca3af")
    c_silv_h = hex_rgb01("#c6cdd8")
    c_red_ac = hex_rgb01("#b91c1c")

    def paint_warmachine(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_gun
        ax = np.abs(X)

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_gun_d

        # Brushed Titanium-Silver Segmented Tactical Panels (biceps, outer thighs, rib flanks, collarbone, shins!)
        silv_uarm  = np.isin(FS, [20, 21]) & (Z > 1.115) & (Z < 1.270)
        silv_thigh = np.isin(FS, [23, 24]) & (Z > 0.485) & (Z < 0.780)
        silv_ribs  = (Z > 0.990) & (Z < 1.185) & (ax > 0.088) & (ax < 0.175) & (~np.isin(FS, [20, 21, 11, 12]))
        silv_col   = (Z > 1.352) & (Z < 1.430) & (ax < 0.145)
        rgb[silv_uarm | silv_thigh | silv_ribs | silv_col] = c_silver

        # Crisp tactical white-silver chest/shoulder stripe accents + subtle military red warning bands
        tact_stripe = np.isin(FS, [20, 21]) & (np.abs(Z - 1.205) < 0.008)
        red_stripe  = np.isin(FS, [23, 24]) & (np.abs(Z - 0.750) < 0.007)
        rgb[tact_stripe] = c_silv_h
        rgb[red_stripe] = c_red_ac

        # Deep armored mechanical joint flexures & panel seam channels!
        seams = (
            (np.abs(Z - 1.190) < 0.007)
            | (np.abs(Z - 0.960) < 0.008)
            | (np.abs(Z - 0.772) < 0.008)
            | (np.abs(Z - 0.468) < 0.012)
            | (np.isin(FS, [20, 21, 11, 12]) & (np.abs(Z - 1.095) < 0.014))
            | ((Z > 1.00) & (Z < 1.17) & (np.abs(ax - 0.088) < 0.005))
        )
        rgb[seams & (~is_head)] = c_gun_d
        return rgb

    hero.paint_body_uv_texture("hero_war_machine", paint_warmachine, res=1024, roughness=0.38, metallic=0.72, coat=0.10, mobile_mat_type=1)

    # 2. Calibrated Military Metal PBR Materials (heavy matte gunmetal & brushed titanium — ZERO glossy plastic!)
    mat_gun      = make_pbr_mat("WMGunmetal",    "#272b33", metallic=0.74, roughness=0.38, coat=0.10, mobile_mat_type=1)
    mat_silver   = make_pbr_mat("WMTitanSilver", "#9ca3af", metallic=0.86, roughness=0.30, coat=0.16, mobile_mat_type=1)
    mat_dark     = make_pbr_mat("WMDarkIron",    "#14171d", metallic=0.62, roughness=0.46, coat=0.06, mobile_mat_type=1)
    mat_red_glow = make_pbr_mat("WMCrimsonArc",  "#ef4444", metallic=0.0,  roughness=0.10, emission_hex="#ff3b3b", emission_strength=4.6, mobile_mat_type=3)
    mat_red_halo = make_pbr_mat("WMCrimsonHalo", "#ef4444", metallic=0.0,  roughness=0.16, emission_hex="#dc2626", emission_strength=2.4, alpha=0.42, mobile_mat_type=4)
    mat_warhead  = make_pbr_mat("WMWarheadRed",  "#b91c1c", metallic=0.35, roughness=0.36, coat=0.10, mobile_mat_type=1)
    mat_deck     = make_pbr_mat("WMStarkDeck",   "#242a34", metallic=0.68, roughness=0.40, coat=0.10, mobile_mat_type=1)
    mat_deck_dk  = make_pbr_mat("WMStarkDeckDk", "#151920", metallic=0.58, roughness=0.50, coat=0.06, mobile_mat_type=1)

    # 3. CAD-Sharp Angular War Machine Helmet w/ Glowing Crimson-Red Slit Eyes!
    _build_warmachine_helmet(hero, hb, mat_gun, mat_silver, mat_dark, mat_red_glow)

    # 4. HEAVY SEGMENTED ARMOR PLATING (Chest Cuirass, CAD Silver Collar Yoke, Bulky Pauldrons, Elbows, Thighs, Heavy Boots!)
    hero.extract_shell(
        "WMChestCuirass",
        lambda rx, ry, rz, fs: (1.170 <= rz <= 1.390) and (abs(rx) < 0.188) and (fs == 1),
        mat_gun, offset=0.011, thickness=0.014, smooth_iters=2,
    )
    # Bulky double-layered angular military pauldrons!
    hero.extract_shell(
        "WMPauldronsMain",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (rz > 1.240),
        mat_gun, offset=0.015, thickness=0.016, cuff_z_band=(1.240, 1.300), cuff_flare=0.014, smooth_iters=2,
    )
    hero.extract_shell(
        "WMPauldronSilverCap",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (1.245 <= rz <= 1.278),
        mat_silver, offset=0.024, thickness=0.008, smooth_iters=2,
    )
    # Armored elbow joint cups for continuous heavy arm armor!
    hero.extract_shell(
        "WMElbowArmor",
        lambda rx, ry, rz, fs: (fs in (11, 12, 20, 21)) and (1.062 <= rz <= 1.132),
        mat_gun, offset=0.009, thickness=0.010, smooth_iters=2,
    )
    # Segmented armored abs & hip/pelvis combat armor!
    hero.extract_shell(
        "WMAbArmor",
        lambda rx, ry, rz, fs: (0.962 <= rz <= 1.175) and (abs(rx) < 0.098) and (ry < 0.02) and (fs in (1, 19)),
        mat_gun, offset=0.009, thickness=0.011, smooth_iters=2,
    )
    hero.extract_shell(
        "WMPelvisArmor",
        lambda rx, ry, rz, fs: (0.765 <= rz <= 0.962) and (abs(rx) < 0.212) and (fs in (18, 19, 23, 24)),
        mat_gun, offset=0.010, thickness=0.012, smooth_iters=2,
    )
    # Heavy Brushed-Silver Outer Thigh Armor Plates (extended down to knee cap for zero skinny gap!)
    hero.extract_shell(
        "WMThighPlates",
        lambda rx, ry, rz, fs: (fs in (23, 24)) and (0.490 <= rz <= 0.765),
        mat_silver, offset=0.010, thickness=0.011, cuff_z_band=(0.490, 0.555), cuff_flare=0.008, smooth_iters=2,
    )
    # Armored Forearm Gauntlets
    hero.extract_shell(
        "WMGauntlets",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (rz < 1.050),
        mat_gun, offset=0.008, thickness=0.011, cuff_z_band=(0.995, 1.050), cuff_flare=0.012, smooth_iters=2,
    )
    hero.extract_shell(
        "WMGauntletSilverRim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.915 <= rz <= 0.955),
        mat_silver, offset=0.014, thickness=0.007, smooth_iters=2,
    )
    # Heavy Armored Military Combat Boots!
    hero.build_fitted_boots(
        "WMBoots", mat_gun, top_z=0.455, cuff_flare=0.014,
        sole_mat=mat_dark, trim_mat=mat_silver, trim_band=0.026, armor_style=True,
    )

    body_vs = [v.co for v in hero.body.data.vertices]

    # CAD-SHARP BRUSHED TITANIUM-SILVER COLLARBONE ARMOR YOKE PLATES (proudly clear of WMChestCuirass — ZERO clipped corners!)
    # WMChestCuirass has offset=0.011 + thickness=0.014 = +0.025*hs in front of body_vs!
    cz_top = 1.366 * hs
    near_col = [p.y for p in body_vs if abs(p.z - cz_top) < 0.022 * hs and abs(p.x) < 0.040 * hs and p.y < 0]
    cy_col = (min(near_col) if near_col else -0.105 * hs) - 0.028 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("WMCollarArmorCenter", Vector((0.0, cy_col, cz_top)), (0.140 * hs, 0.024 * hs, 0.036 * hs), rot_deg(24, 0, 0), mat_silver, bevel=0.004 * hs),
        "chest",
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"WMCollarArmorWing_{side}", Vector((sgn * 0.108 * hs, cy_col + 0.014 * hs, cz_top + 0.014 * hs)),
                (0.110 * hs, 0.048 * hs, 0.034 * hs), rot_deg(18, -sgn * 14, -sgn * 16), mat_silver, bevel=0.004 * hs,
            ),
            "chest",
        )
        # Crisp beveled brushed-silver angled military chest chevron bar seated cleanly OUTSIDE WMChestCuirass!
        pz_c = 1.300 * hs
        near_p = [p.y for p in body_vs if abs(p.z - pz_c) < 0.022 * hs and abs(p.x - sgn * 0.100 * hs) < 0.024 * hs and p.y < 0]
        py_c = (min(near_p) if near_p else -0.138 * hs) - 0.031 * hs
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"WMPecAccentBar_{side}", Vector((sgn * 0.100 * hs, py_c, pz_c)),
                (0.072 * hs, 0.014 * hs, 0.016 * hs), rot_deg(10, sgn * 10, -sgn * 18), mat_silver, bevel=0.0025 * hs,
            ),
            "chest",
        )

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, _, _ = hero.get_bone_rest_info(f"shin.{side}")
        hero.attach_rigid_to_bone(
            _build_armor_knee_cap(f"WMKneeArmor_{side}", sh_h + Vector((sgn * 0.004 * hs, -0.050 * hs, 0.008 * hs)), (0.050 * hs, 0.038 * hs, 0.066 * hs), mat_silver),
            f"shin.{side}",
        )
        # Bulky beveled angular pauldron crest armor blocks right atop deltoids + silver tactical strip!
        ua_h, _, _ = hero.get_bone_rest_info(f"uarm.{side}")
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"WMPauldronBlock_{side}", ua_h + Vector((sgn * 0.065 * hs, 0.002 * hs, 0.048 * hs)),
                (0.088 * hs, 0.122 * hs, 0.054 * hs), rot_deg(0, -sgn * 22, 0), mat_gun, bevel=0.008 * hs,
            ),
            f"uarm.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"WMPauldronStrip_{side}", ua_h + Vector((sgn * 0.074 * hs, 0.002 * hs, 0.076 * hs)),
                (0.054 * hs, 0.112 * hs, 0.012 * hs), rot_deg(0, -sgn * 22, 0), mat_silver, bevel=0.002 * hs,
            ),
            f"uarm.{side}",
        )

    # 5. GLOWING CRIMSON-RED HEXAGONAL CHEST ARC REACTOR (`chest` bone)!
    az = 1.262 * hs
    near_ch = [p.y for p in body_vs if abs(p.z - az) < 0.026 * hs and abs(p.x) < 0.032 * hs and p.y < 0]
    ay = (min(near_ch) if near_ch else -0.145 * hs) - 0.026 * hs
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WMArcHousing", Vector((0.0, ay + 0.004 * hs, az)), 0.058 * hs, 0.052 * hs, 0.016 * hs, rot_deg(90, 0, 0), mat_dark, segs=6, bevel=0.003 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WMArcBezel", Vector((0.0, ay - 0.002 * hs, az)), 0.050 * hs, 0.046 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_silver, segs=6, bevel=0.002 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WMArcCore", Vector((0.0, ay - 0.008 * hs, az)), 0.036 * hs, 0.034 * hs, 0.012 * hs, rot_deg(90, 0, 0), mat_red_glow, segs=6, bevel=0.0015 * hs),
        "chest",
    )
    # Armored titanium cross-bars over crimson reactor core (unmistakable military War Machine core!)
    hero.attach_rigid_to_bone(
        add_faceted_box("WMArcBarH", Vector((0.0, ay - 0.014 * hs, az)), (0.064 * hs, 0.005 * hs, 0.007 * hs), None, mat_silver, bevel=0.001 * hs),
        "chest",
    )

    # Palm repulsor emitters on right open hand
    hf_r = hero.get_hand_frame("R")
    p_pos = hf_r["inner_palm"] + hf_r["palm_normal"] * (0.006 * hs)
    q_p = Vector((0, 0, 1)).rotation_difference(hf_r["palm_normal"]).to_matrix()
    hero.attach_rigid_to_bone(add_faceted_cylinder("WMPalmBezel_R", p_pos, 0.022 * hs, 0.020 * hs, 0.008 * hs, q_p, mat_silver, segs=14, bevel=0.0015 * hs), "hand.R")
    hero.attach_rigid_to_bone(add_faceted_cylinder("WMPalmCore_R", p_pos + hf_r["palm_normal"] * (0.003 * hs), 0.014 * hs, 0.013 * hs, 0.006 * hs, q_p, mat_red_glow, segs=14, bevel=0.001 * hs), "hand.R")

    # 6. TWIN WRIST-MOUNTED FOREARM CANNONS + HEAVY DORSAL BACKPACK SHOULDER ARSENAL!
    _build_warmachine_wrist_cannons(hero, mat_gun, mat_silver, mat_dark, mat_red_glow)
    _build_warmachine_shoulder_arsenal(hero, hb, mat_gun, mat_silver, mat_dark, mat_red_glow, mat_warhead, pre_yaw_deg=-15.0)

    # 7. HEAVY GROUNDED FIREPOWER STANCE (Right arm aiming wrist-blaster forward, Left arm braced wide!)
    #    Torso yaw total = 7 + 4 + 4 = +15 deg -> matches pre_yaw_deg=-15 deg so Minigun & Missile Pod aim DEAD STRAIGHT FORWARD!
    pose_angles = {
        "pelvis": (-6,   7,  0),
        "spine":  (-3,   4,  0),
        "chest":  (-2,   4,  0),
        "neck":   ( 4,  -6,  0),
        "head":   ( 5,  -9,  0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.22 * hs, -0.18 * hs, 0.09 * hs),
            "pole":   ( 0.32 * hs, -0.78 * hs, 0.50 * hs),
        },
        "leg.R": {
            "target": (-0.22 * hs,  0.16 * hs, 0.09 * hs),
            "pole":   (-0.32 * hs, -0.38 * hs, 0.50 * hs),
        },
        # Right arm aiming wrist-blaster & palm repulsor forward!
        "arm.R": {
            "target": (-0.34 * hs, -0.66 * hs, 1.18 * hs),
            "pole":   (-0.62 * hs,  0.04 * hs, 1.00 * hs),
            "hand_euler": (-48.0, 0.0, 0.0),
        },
        # Left arm braced wide & heavy for imposing combat stance!
        "arm.L": {
            "target": ( 0.45 * hs, -0.18 * hs, 0.94 * hs),
            "pole":   ( 0.68 * hs,  0.22 * hs, 1.08 * hs),
            "hand_euler": (10.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.90,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.13 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -22.0, "L": 10.0},
    )

    # Recenter horizontally cleanly over both heavy combat boots!
    fb = hero.get_posed_mesh_bounds(lambda n: "wmboots_bootfoot" in n.lower())
    _recenter_hero_xy(hero, bones, (fb["center"].x, fb["center"].y))

    # Subtle glowing crimson repulsor charge flare right in front of his aiming right palm!
    palm_b = hero.get_posed_mesh_bounds(lambda n: n == "WMPalmCore_R")
    if (palm_b["max"] - palm_b["min"]).length > 1e-4:
        rep_p = palm_b["center"] + Vector((-0.012, -0.032, 0.0))
        hero.add_post_prop(add_sphere_part("WMRepulsorCore", rep_p, 0.024, mat_red_glow, segs=14, rings=10))
        hero.add_post_prop(add_sphere_part("WMRepulsorHalo", rep_p, 0.044, mat_red_halo, segs=14, rings=10))

    # 8. RIVETED DARK STARK STEEL DECK PLINTH (r = 0.40 <= 0.40, z_base = 0.0; >=11–14mm step, ZERO Z-fighting!)
    plinth_h = 0.056
    base_h = 0.042
    # Lower beveled Stark steel rim deck (top at z = 0.042 -> 14.0mm below inner armored grating deck!)
    hero.add_post_prop(_add_diorama_disc("WMDeckBase", 0.40, base_h, mat_deck, center_xy=(0.0, 0.0), segs=24, z_base=0.0, bevel=0.007))

    # Upper 12-sided dark armored steel deck (z = 0.036..0.056, exact match with floor_z = 0.056!)
    # Partitioned cleanly into 5 disjoint armor deck planks separated by 4 recessed steel grating tread grooves!
    r_inner = 0.316
    deck_dodec = [(math.cos(2.0 * math.pi * k / 12.0) * r_inner, math.sin(2.0 * math.pi * k / 12.0) * r_inner) for k in range(12)]
    groove_ys = (-0.18, -0.06, 0.06, 0.18)
    ghw = 0.009
    plank_bands = [
        (-1.0,              groove_ys[0] - ghw),
        (groove_ys[0] + ghw, groove_ys[1] - ghw),
        (groove_ys[1] + ghw, groove_ys[2] - ghw),
        (groove_ys[2] + ghw, groove_ys[3] - ghw),
        (groove_ys[3] + ghw, 1.0),
    ]
    bm_inner = bmesh.new()
    for ya, yb in plank_bands:
        pl = _clip_poly_halfplane(_clip_poly_halfplane(deck_dodec, 0.0, ya, 0.0, 1.0), 0.0, yb, 0.0, -1.0)
        _extrude_chamfered_poly(bm_inner, pl, 0.036, plinth_h, chamfer=0.0018)
    hero.add_post_prop(_make_bmesh_obj("WMDeckInner", bm_inner, mat_deck_dk, smooth=False))

    # Recessed industrial steel tread grating bars sitting strictly INSIDE the 4 grooves (z = 0.038..0.053 -> 11.0mm above base, ZERO overlap!)
    bm_ribs = bmesh.new()
    r_rib_lim = 0.304
    rib_dodec = [(math.cos(2.0 * math.pi * k / 12.0) * r_rib_lim, math.sin(2.0 * math.pi * k / 12.0) * r_rib_lim) for k in range(12)]
    for gy in groove_ys:
        rb = _clip_poly_halfplane(_clip_poly_halfplane(rib_dodec, 0.0, gy - (ghw - 0.0012), 0.0, 1.0), 0.0, gy + (ghw - 0.0012), 0.0, -1.0)
        _extrude_chamfered_poly(bm_ribs, rb, 0.038, base_h + 0.011, chamfer=0.0)
    hero.add_post_prop(_make_bmesh_obj("WMDeckRibs", bm_ribs, mat_deck, smooth=False))

    # 4 Tactical Crimson-Red Deck Indicator Strips on outer z=0.042 ledge (r = 0.328..0.342, top z = 0.054 -> 12.0mm above base!)
    for hi in range(4):
        ang = math.radians(hi * 90.0 + 45.0)
        hp = Vector((math.cos(ang) * 0.335, math.sin(ang) * 0.335, base_h + 0.005))
        hero.add_post_prop(add_faceted_box(f"WMDeckHazard_{hi}", hp, (0.058, 0.013, 0.014), rot_deg(0, 0, math.degrees(ang) + 90.0), mat_red_glow, bevel=0.0015))

    # Perimeter Brushed-Silver Steel Collar Ring (r = 0.351..0.369, top z = 0.053 -> 11.0mm above base, clear of hazards & rivets!)
    hero.add_post_prop(_build_torus_ribbon("WMDeckSteelRing", Vector((0.0, 0.0, base_h + 0.005)), 0.360, 0.018, 0.012, Matrix.Identity(3), mat_silver, segs=24))

    # 12 Raised Brushed-Silver Deck Rivets around outer steel rim (r = 0.381, top z = 0.053 -> 11.0mm above base!)
    bm_riv = bmesh.new()
    for ri in range(12):
        ang = 2.0 * math.pi * ri / 12.0
        rp = Vector((math.cos(ang) * 0.381, math.sin(ang) * 0.381, base_h + 0.0045))
        ret = bmesh.ops.create_cone(bm_riv, cap_ends=True, cap_tris=False, segments=8, radius1=0.009, radius2=0.006, depth=0.013)
        bmesh.ops.transform(bm_riv, matrix=Matrix.Translation(rp), verts=ret["verts"])
    hero.add_post_prop(_make_bmesh_obj("WMDeckRivets", bm_riv, mat_silver, smooth=False))

    ground_scene_objects(hero.all_objs, 0.0)
    _log_export_stats("hero_war_machine", hero.all_objs)
    export_hero_dual("hero_war_machine", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=1900)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_war_machine",
            os.path.join(models_dir, "hero_war_machine.glb"),
            os.path.join(audit_dir, "hero_war_machine_sheet.png"),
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
        ("hero_quicksilver", build_hero_quicksilver),
        ("hero_valkyrie",    build_hero_valkyrie),
        ("hero_war_machine", build_hero_war_machine),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 12] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 12] DONE!")


if __name__ == "__main__":
    main()
