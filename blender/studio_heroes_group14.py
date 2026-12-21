"""
HERO-TABLETOP — Studio Heroes Group 14 (300pt Colossal Cosmic Entities, Blender 5.2.1):
  1. villain_celestial (Arishem the Judge — Towering Crimson & Gold Kirby Cosmic Armor,
                        Tall 6-Eyed Enclosed Celestial Helmet, Massive Trapezoidal Pauldrons,
                        Raised Judgment Palm w/ Golden Cosmic Ring, Back Celestial Halo,
                        Fractured Obsidian Monolith Plinth w/ Golden Fissures)
  2. villain_galactus  (Galactus, Devourer of Worlds — Towering Royal-Magenta & Cosmic-Cobalt
                        Kirby Armor, Iconic Giant Sweeping Tuning-Fork Helmet Horns, Stern
                        Immortal Pale-Lavender Face w/ Glowing Violet-White Eyes, Circular
                        Chest Core & Twin Hip Energy Conduits, Crackling Power Cosmic Orb,
                        Shattered Basalt Planetary Crust Plinth w/ Violet Rifts)
  3. villain_ego       (Ego the Living Planet — Custom Bespoke Sculpted Living Rocky Planetoid
                        with Bold Expressive Bearded God-Face, Blazing Golden-Amber Eyes,
                        Craggy Stone Mustache & Layered Basalt Beard, Tectonic Magma-Violet
                        Fissures & Craters, Tilted 16-Asteroid & Translucent Nebula Ring,
                        Spiraling Violet-Gold Energy Vortex Pedestal on Space-Rock Plinth)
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
    clear_scene,
    export_hero_dual,
    ground_scene_objects,
    hex_to_srgb,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
    srgb_to_lin,
)
from studio_hero_engine import (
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
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting, Spline, Plinth & Audit Helpers
# ---------------------------------------------------------------------------

def _make_bmesh_obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Guarantee every closed connected component has strictly positive outward signed volume!
    bm.faces.ensure_lookup_table()
    seen = set()
    to_flip = []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack = [f0]
        comp = []
        seen.add(f0.index)
        is_closed = True
        while stack:
            f = stack.pop()
            comp.append(f)
            for fe in f.edges:
                if len(fe.link_faces) != 2:
                    is_closed = False
                for nf in fe.link_faces:
                    if nf.index not in seen:
                        seen.add(nf.index)
                        stack.append(nf)
        if is_closed and len(comp) >= 4:
            vol = sum(
                f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6.0
                for f in comp
                for i in range(1, len(f.verts) - 1)
            )
            if vol < 0.0:
                to_flip.extend(comp)
    if to_flip:
        bmesh.ops.reverse_faces(bm, faces=to_flip)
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


def _loft_tube(
    bm,
    pts,
    rads,
    segs=12,
    aspect_x=1.0,
    aspect_y=1.0,
    cap_start=True,
    cap_end=True,
    taper_tip=False,
    up_hint=None,
    twist_turns=0.0,
    flute_amp=0.0,
    flute_freq=5,
):
    """Parallel-transport smooth tubular loft along a 3D polyline (zero twist kinks)."""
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
            ax = q @ ax
            ax = (ax - td * ax.dot(td)).normalized()
            ay = td.cross(ax).normalized()
        u = i / float(max(1, n - 1))
        tw = twist_turns * 2.0 * math.pi * u
        ct, st = math.cos(tw), math.sin(tw)
        ax_r = ax * ct + ay * st
        ay_r = -ax * st + ay * ct

        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            rm = 1.0 + (flute_amp * math.sin(a * flute_freq + u * 5.0) if flute_amp > 1e-5 else 0.0)
            v_pos = pt + ax_r * (math.cos(a) * rad * aspect_x * rm) + ay_r * (math.sin(a) * rad * aspect_y * rm)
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
            tip = bm.verts.new(pts[-1] + tangents[-1] * max(0.002, rads[-1] * 0.9))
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
    segs=12,
    samples_per_seg=4,
    aspect=(1.0, 1.0),
    twist_turns=0.0,
    taper_tip=False,
    flute_amp=0.0,
    flute_freq=5,
    up_hint=None,
):
    pts = _catmull_rom(ctrl_pts, samples_per_seg=samples_per_seg)
    rads = _interp_list(ctrl_rads, len(pts))
    bm = bmesh.new()
    _loft_tube(
        bm, pts, rads, segs=segs,
        aspect_x=aspect[0], aspect_y=aspect[1],
        taper_tip=taper_tip, up_hint=up_hint,
        twist_turns=twist_turns, flute_amp=flute_amp, flute_freq=flute_freq,
    )
    return _make_bmesh_obj(name, bm, mat, smooth=True)


def _build_torus_ribbon(
    name,
    center,
    radius,
    band_w,
    band_t,
    rot_mat,
    mat,
    segs=36,
    arc_frac=1.0,
    start_ang=0.0,
    wave_amp=0.0,
    wave_freq=3.0,
    taper_ends=True,
):
    bm = bmesh.new()
    n = max(8, int(round(segs * arc_frac)))
    closed = arc_frac >= 0.995
    rings = []
    for i in range(n + (0 if closed else 1)):
        t = i / float(segs)
        ang = start_ang + 2.0 * math.pi * t
        ca, sa = math.cos(ang), math.sin(ang)
        z_w = math.sin(ang * wave_freq) * wave_amp
        rad_dir = Vector((ca, sa, 0.0))
        c_pt = Vector((ca * radius, sa * radius, z_w))
        taper = 1.0 if (closed or not taper_ends) else max(0.18, math.sin((i / float(n)) * math.pi) ** 0.45)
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


def _paint_mesh_vcol(obj, color_fn):
    """Paint smooth sRGB colors into 'Col' CORNER color attribute on a mesh object."""
    me = obj.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(
        name="Col", type='BYTE_COLOR', domain='CORNER'
    )
    verts = me.vertices
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            v = verts[vi]
            r, g, b = color_fn(v.co, v.normal)
            col_attr.data[li].color = (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


def _center_hero_xy_on_feet(hero, bones):
    """Recenter posed hero cleanly so boots/low silhouette center dead-on (0, 0) for rLow <= 0.340!"""
    fb = hero.get_posed_mesh_bounds(lambda n: ("bootfoot" in n.lower()) or ("sole" in n.lower()))
    if (fb["max"] - fb["min"]).length < 1e-4:
        fb = hero.get_posed_mesh_bounds()
    dx = -fb["center"].x
    dy = -fb["center"].y
    shift = Vector((dx, dy, 0.0))
    for o in hero.all_objs:
        if o.type == 'MESH':
            for v in o.data.vertices:
                v.co += shift
            o.data.update()
    for binfo in bones.values():
        binfo["head"] = binfo["head"] + shift
        binfo["tail"] = binfo["tail"] + shift
        m4 = binfo["matrix"].copy()
        m4.translation = binfo["head"].copy()
        binfo["matrix"] = m4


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


def _build_fractured_cosmic_plinth(
    prefix,
    radius,
    height,
    mat_base,
    mat_slab,
    mat_fissure,
    segs=16,
    seed=1.0,
):
    """Sculpt a compact fractured obsidian/basalt monolith plinth strictly within radius <= 0.326
    (even-harmonic symmetry guarantees center=(0,0) and rLow <= 0.330 < 0.344 -> fitScale === 1.000!).
    Every stacked surface maintains >= 11–14mm vertical separation (ZERO coplanar Z-fighting!)."""
    objs = []
    base_h = height - 0.012  # Lower stepped monolith base (12.0mm below top crust plates!)

    # 1. Core stepped dark monolith base (top at z = height - 0.012; symmetric even harmonics!)
    bm = bmesh.new()
    bot_r, mid_r, top_r = [], [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        jag = 1.0 + 0.024 * math.sin(ang * 4.0 + seed) + 0.016 * math.cos(ang * 6.0 - seed * 0.7)
        r_b = min(0.324, radius * 1.00 * jag)
        r_m = min(0.320, radius * 0.97 * jag)
        r_t = min(0.312, radius * 0.93 * jag)
        ca, sa = math.cos(ang), math.sin(ang)
        bot_r.append(bm.verts.new(Vector((ca * r_b, sa * r_b, 0.0))))
        mid_r.append(bm.verts.new(Vector((ca * r_m, sa * r_m, base_h * 0.74))))
        top_r.append(bm.verts.new(Vector((ca * r_t, sa * r_t, base_h))))
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((bot_r[k], bot_r[nk], mid_r[nk], mid_r[k]))
        bm.faces.new((mid_r[k], mid_r[nk], top_r[nk], top_r[k]))
    bm.faces.new(list(reversed(bot_r)))
    bm.faces.new(top_r)
    objs.append(_make_bmesh_obj(f"{prefix}_Core", bm, mat_base, smooth=False))

    # 2. Upper Fractured Monolith Crust Plates (z = base_h - 0.004 .. height -> 12.0mm above Core!)
    #    Sliced cleanly by 2 crossing cosmic fault canyons so glowing fissures sit strictly inside the gaps!
    r_plate = min(0.294, radius * 0.91)
    plate_poly = [(math.cos(2.0 * math.pi * k / segs) * r_plate, math.sin(2.0 * math.pi * k / segs) * r_plate) for k in range(segs)]
    fa1 = math.radians(24.0) + 0.08 * math.sin(seed)
    fa2 = math.radians(-68.0) + 0.08 * math.cos(seed)
    fn1x, fn1y = -math.sin(fa1), math.cos(fa1)
    fn2x, fn2y = -math.sin(fa2), math.cos(fa2)
    fg = 0.0075  # 15mm crisp glowing cosmic canyon gap
    fcx, fcy = 0.0, -0.015

    bm_top = bmesh.new()
    for s1 in (-1.0, 1.0):
        p1 = _clip_poly_halfplane(plate_poly, fcx + s1 * fn1x * fg, fcy + s1 * fn1y * fg, s1 * fn1x, s1 * fn1y)
        for s2 in (-1.0, 1.0):
            p2 = _clip_poly_halfplane(p1, fcx + s2 * fn2x * fg, fcy + s2 * fn2y * fg, s2 * fn2x, s2 * fn2y)
            _extrude_chamfered_poly(bm_top, p2, base_h - 0.004, height, chamfer=0.0018)
    objs.append(_make_bmesh_obj(f"{prefix}_TopPlates", bm_top, mat_base, smooth=False))

    # 3. Disjoint Glowing Cosmic Fissure Inlays sitting strictly INSIDE the fault canyons (z = base_h - 0.002 .. height - 0.001 -> 11.0mm above Core, ZERO overlap w/ TopPlates!)
    bm_fis = bmesh.new()
    fhw = fg - 0.0014
    r_f_lim = r_plate - 0.010
    fis_segs = [
        (fa1, -r_f_lim, r_f_lim),
        (fa2, -r_f_lim, -fg - 0.0015),
        (fa2,  fg + 0.0015, r_f_lim),
    ]
    for ang_f, t0, t1 in fis_segs:
        dx, dy = math.cos(ang_f), math.sin(ang_f)
        nx, ny = -dy, dx
        bar = [
            (fcx + dx * t0 - nx * fhw, fcy + dy * t0 - ny * fhw),
            (fcx + dx * t1 - nx * fhw, fcy + dy * t1 - ny * fhw),
            (fcx + dx * t1 + nx * fhw, fcy + dy * t1 + ny * fhw),
            (fcx + dx * t0 + nx * fhw, fcy + dy * t0 + ny * fhw),
        ]
        # Clip cleanly inside inner plate radius so glowing fissure stays nested inside canyon!
        clipped = bar
        for k in range(segs):
            ak = 2.0 * math.pi * (k + 0.5) / segs
            clipped = _clip_poly_halfplane(clipped, math.cos(ak) * r_f_lim, math.sin(ak) * r_f_lim, -math.cos(ak), -math.sin(ak))
        _extrude_chamfered_poly(bm_fis, clipped, base_h - 0.002, height - 0.001, chamfer=0.0)
    objs.append(_make_bmesh_obj(f"{prefix}_Fissure_0", bm_fis, mat_fissure, smooth=False))

    # 4. Fractured angular perimeter crust boulders tucked strictly inside radius <= 0.324
    #    Raised cleanly >= 13.0mm above TopPlates (z_top ~ height + 0.014..0.020) -> ZERO coplanar Z-fighting!
    bm_sl = bmesh.new()
    for idx in range(8):
        ang = idx * (2.0 * math.pi / 8.0) + 0.25 * seed
        sr = radius * 0.80
        cx, cy = math.cos(ang) * sr, math.sin(ang) * sr
        ret = bmesh.ops.create_cube(bm_sl, size=1.0)
        sx = 0.080 + 0.012 * (idx % 2)
        sy = 0.052 + 0.010 * ((idx + 1) % 2)
        sz = 0.028 + 0.006 * (idx % 2)
        cz = height + 0.0015 + 0.0025 * (idx % 2)
        mat4 = (
            Matrix.Translation(Vector((cx, cy, cz)))
            @ Matrix.Rotation(ang + 0.32, 4, 'Z')
            @ Matrix.Rotation(0.06 if idx % 2 == 0 else -0.05, 4, 'X')
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        bmesh.ops.transform(bm_sl, matrix=mat4, verts=ret["verts"])
    for v in bm_sl.verts:
        rr = math.hypot(v.co.x, v.co.y)
        if rr > 0.324:
            sc_r = 0.324 / rr
            v.co.x *= sc_r
            v.co.y *= sc_r
        if v.co.z < 0.002:
            v.co.z = 0.002
    objs.append(_make_bmesh_obj(f"{prefix}_Slabs", bm_sl, mat_slab, smooth=False))

    return objs


def _log_cosmic_stats(hero_id, objs):
    """Verify exact desktop vert/tri counts, height, AND rLow (z < 0.14) matching MiniatureRig.ts!"""
    mesh_objs = [o for o in objs if o.type == 'MESH']
    v_tot = sum(len(o.data.vertices) for o in mesh_objs)
    t_tot = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in mesh_objs)
    pts = [o.matrix_world @ v.co for o in mesh_objs for v in o.data.vertices]
    if not pts:
        return
    min_z = min(p.z for p in pts)
    max_z = max(p.z for p in pts)
    max_r = max(math.hypot(p.x, p.y) for p in pts)
    low_pts = [p for p in pts if p.z < 0.14]
    if low_pts:
        cx = (min(p.x for p in low_pts) + max(p.x for p in low_pts)) * 0.5
        cy = (min(p.y for p in low_pts) + max(p.y for p in low_pts)) * 0.5
        r_low = max(math.hypot(p.x - cx, p.y - cy) for p in low_pts)
    else:
        cx, cy, r_low = 0.0, 0.0, 0.0
    fit = (0.344 / r_low) if r_low > 0.344 else 1.0
    final_h = max_z * fit
    print(
        f"[COSMIC STATS] {hero_id}: GLB={v_tot} verts, {t_tot} tris | "
        f"Z={min_z:.3f}..{max_z:.3f} (H={max_z - min_z:.3f}m) | "
        f"rLow={r_low:.3f} (center=({cx:.3f},{cy:.3f})) | fitScale={fit:.3f} -> finalH={final_h:.3f}m | maxR={max_r:.3f}"
    )


# ===========================================================================
# 1. VILLAIN CELESTIAL — Arishem the Judge (Colossal Cosmic Entity)
# ===========================================================================

def _build_celestial_helmet(hero, hb, mat_crimson, mat_terra, mat_gold, mat_gold_ant, mat_bronze, mat_optic):
    """Build Arishem the Judge's iconic tall, majestic, fully-enclosed vertical-ribbed Kirby
    Celestial helmet with elongated front faceplate housing 6 glowing white-gold circular
    optic lights in TWO clean vertical columns of 3, framed by golden Kirby fin-crests & ear pylons!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]
    chin_z = hb["min_z"]
    top_z = hb["max_z"]

    # Tall regal cylindrical-domed Kirby helm silhouette (noticeably taller & more monolithic than human skull!)
    rx0 = hw + 0.032 * sc
    ry0 = hd + 0.030 * sc
    z_bot = chin_z - 0.018 * sc
    z_top = top_z + 0.115 * sc

    # 1. Main Enclosed Sculpted Vertical-Faceted Domed Celestial Helm Shell
    bm = bmesh.new()
    u_segs = 32
    v_stations = [
        (0.00, 0.86, 0.86),  # collar seat
        (0.10, 0.98, 0.98),  # jaw base flare
        (0.32, 1.03, 1.02),  # mid face
        (0.58, 1.04, 1.03),  # upper brow
        (0.76, 0.97, 0.97),  # crown shoulder
        (0.89, 0.78, 0.78),  # dome curve
        (0.97, 0.44, 0.44),  # upper dome cap
    ]
    rings = []
    for tv, mx, my in v_stations:
        pz = z_bot + (z_top - z_bot) * tv
        row = []
        for iu in range(u_segs):
            ang = 2.0 * math.pi * iu / u_segs
            ca, sa = math.cos(ang), math.sin(ang)
            # Subtle flat-front monumental Kirby faceplate curvature + 8 crisp architectural flutes around sides/back!
            flute = 1.0 + (0.025 * math.cos(ang * 8.0) if (ca < 0.65 and 0.12 < tv < 0.88) else 0.0)
            front_flat = 1.0 - (0.075 * (max(0.0, ca) ** 3) if 0.10 < tv < 0.78 else 0.0)
            px = sa * rx0 * mx * flute
            py = hc.y - ca * ry0 * my * flute * front_flat
            row.append(bm.verts.new(Vector((px, py, pz))))
        rings.append(row)

    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            bm.faces.new((ra[iu], ra[niu], rb[niu], rb[iu]))
    bm.faces.new(list(reversed(rings[0])))
    apex = bm.verts.new(Vector((0.0, hc.y, z_top + 0.010 * sc)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm.faces.new((rings[-1][iu], rings[-1][niu], apex))

    helm_core = _make_bmesh_obj("CelestialHelmCore", bm, mat_crimson, smooth=True)
    hero.attach_rigid_to_bone(helm_core, "head")

    # 2. Recessed Dark-Bronze Neck Collar Gorget (seals helm cleanly to armored chest!)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "CelestialNeckCollar",
            Vector((0.0, hc.y + 0.004 * sc, z_bot - 0.016 * sc)),
            rx0 * 0.94, rx0 * 0.84, 0.056 * sc, None, mat_bronze, segs=22, bevel=0.004 * sc,
        ),
        "head",
    )
    hero.attach_rigid_to_bone(
        _build_torus_ribbon(
            "CelestialCollarGoldRing",
            Vector((0.0, hc.y + 0.002 * sc, z_bot + 0.008 * sc)),
            rx0 * 0.92, 0.022 * sc, 0.018 * sc, Matrix.Identity(3), mat_gold, segs=24,
        ),
        "head",
    )

    # 3. Elongated Flat/Curved Central Faceplate Housing (Crimson/Gold Beveled Slab + Recessed Bronze Core)
    face_y = hc.y - ry0 * 0.955
    fp_z_mid = eye_z + 0.022 * sc
    fp_h = (z_top - z_bot) * 0.78
    fp_w = rx0 * 1.12

    # Outer golden faceplate architectural frame
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "CelestialFaceFrameGold",
            Vector((0.0, face_y + 0.004 * sc, fp_z_mid)),
            (fp_w + 0.018 * sc, 0.036 * sc, fp_h + 0.016 * sc),
            None, mat_gold, bevel=0.006 * sc,
        ),
        "head",
    )
    # Main recessed dark-bronze vertical faceplate bed (creates HUGE contrast behind the 6 glowing golden optics!)
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "CelestialFaceBedBronze",
            Vector((0.0, face_y - 0.009 * sc, fp_z_mid)),
            (fp_w - 0.012 * sc, 0.022 * sc, fp_h - 0.014 * sc),
            None, mat_bronze, bevel=0.004 * sc,
        ),
        "head",
    )
    # Central vertical crimson/gold nose-pillar dividing the two columns of 3 optics cleanly!
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "CelestialFaceCenterSpine",
            Vector((0.0, face_y - 0.016 * sc, fp_z_mid)),
            (0.018 * sc, 0.024 * sc, fp_h + 0.024 * sc),
            None, mat_gold, bevel=0.003 * sc,
        ),
        "head",
    )
    # Horizontal golden Kirby brow-bar & chin-bar framing the faceplate!
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "CelestialFaceBrowBar",
            Vector((0.0, face_y - 0.018 * sc, fp_z_mid + fp_h * 0.44)),
            (fp_w + 0.034 * sc, 0.026 * sc, 0.022 * sc),
            None, mat_gold, bevel=0.004 * sc,
        ),
        "head",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "CelestialFaceChinBar",
            Vector((0.0, face_y - 0.015 * sc, fp_z_mid - fp_h * 0.44)),
            (fp_w * 0.88, 0.024 * sc, 0.022 * sc),
            None, mat_gold_ant, bevel=0.004 * sc,
        ),
        "head",
    )

    # 4. ICONIC 6 GLOWING WHITE-GOLD CIRCULAR OPTIC LIGHTS (2 Clean Vertical Columns of 3!)
    #    Named with "Eye" so render_hero_verification_sheet CLOSEUP locks straight onto his 6-eyed visage!
    optic_x = fp_w * 0.255
    optic_zs = [
        fp_z_mid + fp_h * 0.24,  # Upper pair
        fp_z_mid,                # Middle pair
        fp_z_mid - fp_h * 0.24,  # Lower pair
    ]
    for col_idx, sgn in enumerate((-1.0, 1.0)):
        for row_idx, oz in enumerate(optic_zs):
            op_pos = Vector((sgn * optic_x, face_y - 0.021 * sc, oz))
            # Raised golden bezel socket
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(
                    f"CelestialOpticBezel_{col_idx}_{row_idx}",
                    op_pos + Vector((0.0, 0.004 * sc, 0.0)),
                    0.0215 * sc, 0.0195 * sc, 0.012 * sc,
                    rot_deg(90, 0, 0), mat_gold, segs=18, bevel=0.002 * sc,
                ),
                "head",
            )
            # Blazing white-gold circular optic light
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(
                    f"CelestialEyeOptic_{col_idx}_{row_idx}",
                    op_pos - Vector((0.0, 0.003 * sc, 0.0)),
                    0.0155 * sc, 0.0150 * sc, 0.010 * sc,
                    rot_deg(90, 0, 0), mat_optic, segs=18, bevel=0.0015 * sc,
                ),
                "head",
            )

    # 5. Tall Sweeping Golden Kirby Central Crown Crest + Twin Vertical Terracotta Dome Ribs
    crown_pts = [
        Vector((0.0, face_y - 0.004 * sc, fp_z_mid + fp_h * 0.48)),
        Vector((0.0, hc.y - ry0 * 0.52,   z_top + 0.022 * sc)),
        Vector((0.0, hc.y + ry0 * 0.08,   z_top + 0.044 * sc)),
        Vector((0.0, hc.y + ry0 * 0.68,   z_top + 0.014 * sc)),
        Vector((0.0, hc.y + ry0 * 1.02,   eye_z + 0.020 * sc)),
    ]
    crest = _build_spline_tube(
        "CelestialCrownFin", crown_pts,
        [0.012 * sc, 0.024 * sc, 0.028 * sc, 0.022 * sc, 0.014 * sc],
        mat_gold, segs=8, samples_per_seg=3, aspect=(0.45, 1.55),
    )
    hero.attach_rigid_to_bone(crest, "head")

    for sgn in (-1.0, 1.0):
        # Swept vertical terracotta armor dome ribs flanking crown
        rib_pts = [
            Vector((sgn * rx0 * 0.64, hc.y - ry0 * 0.68, fp_z_mid + fp_h * 0.42)),
            Vector((sgn * rx0 * 0.56, hc.y - ry0 * 0.10, z_top + 0.004 * sc)),
            Vector((sgn * rx0 * 0.58, hc.y + ry0 * 0.72, z_top - 0.042 * sc)),
            Vector((sgn * rx0 * 0.66, hc.y + ry0 * 0.90, eye_z - 0.020 * sc)),
        ]
        hero.attach_rigid_to_bone(
            _build_spline_tube(
                f"CelestialDomeRib_{sgn:+.0f}", rib_pts,
                [0.012 * sc, 0.015 * sc, 0.015 * sc, 0.011 * sc],
                mat_terra, segs=8, samples_per_seg=3, aspect=(0.75, 1.15),
            ),
            "head",
        )

        # Iconic Twin Golden Kirby Side Ear-Pylons + Flared Vertical Temple Fin-Crests!
        ear_c = Vector((sgn * (rx0 + 0.016 * sc), hc.y + 0.005 * sc, eye_z + 0.024 * sc))
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"CelestialEarPod_{sgn:+.0f}", ear_c,
                0.044 * sc, 0.036 * sc, 0.034 * sc,
                rot_deg(0, 90, 0), mat_gold_ant, segs=16, bevel=0.004 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"CelestialEarCore_{sgn:+.0f}", ear_c + Vector((sgn * 0.016 * sc, 0.0, 0.0)),
                0.024 * sc, 0.022 * sc, 0.012 * sc,
                rot_deg(0, 90, 0), mat_bronze, segs=14, bevel=0.002 * sc,
            ),
            "head",
        )
        # Tall vertical winged golden temple fin rising from each ear-pylon!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelestialSideFin_{sgn:+.0f}",
                Vector((sgn * (rx0 + 0.030 * sc), hc.y + 0.014 * sc, eye_z + 0.088 * sc)),
                (0.018 * sc, 0.068 * sc, 0.195 * sc),
                rot_deg(-8, -sgn * 10, 0), mat_gold, bevel=0.004 * sc,
            ),
            "head",
        )
        # Terracotta inset architectural louver on each side fin
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelestialSideFinInset_{sgn:+.0f}",
                Vector((sgn * (rx0 + 0.036 * sc), hc.y + 0.014 * sc, eye_z + 0.084 * sc)),
                (0.012 * sc, 0.040 * sc, 0.135 * sc),
                rot_deg(-8, -sgn * 10, 0), mat_terra, bevel=0.002 * sc,
            ),
            "head",
        )


def build_villain_celestial(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=1.00,
        hand_styles={"L": "fist", "R": "open"},
        expression={"style": "neutral", "brow": 0.0},
    )
    hs = hero.total_scale
    hb = hero.get_head_bounds()
    # Hide underlying human skull/face completely inside Arishem's enclosed Kirby helm
    hero.shrink_head_for_helmet(amount=0.018, include_face=True, hide_eyes=True)

    c_crim  = hex_rgb01("#8f1d1d")
    c_crimd = hex_rgb01("#641414")
    c_terra = hex_rgb01("#c2410c")
    c_gold  = hex_rgb01("#eab308")
    c_vent  = hex_rgb01("#262020")

    def paint_celestial(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_crim
        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_vent

        # Dark bronze-gunmetal recessed ribbed joint vents at neck, ribs/waist, elbows, hips, knees!
        vent_neck  = (Z > 1.385) & (~is_head)
        vent_waist = (Z > 0.960) & (Z < 1.135) & (ax > 0.085) & (~np.isin(FS, [20, 21, 11, 12]))
        vent_hip   = (Z > 0.770) & (Z < 0.865) & np.isin(FS, [18, 23, 24])
        vent_elbow = np.isin(FS, [20, 21, 11, 12]) & (Z > 1.045) & (Z < 1.145)
        vent_knee  = np.isin(FS, [15, 16, 23, 24]) & (Z > 0.425) & (Z < 0.505)
        rgb[vent_neck | vent_waist | vent_hip | vent_elbow | vent_knee] = c_vent

        # Burnt terracotta-orange Kirby geometric insets on biceps, thighs, abs & forearms
        terra_abs   = (Z > 0.985) & (Z < 1.175) & (ax < 0.085) & (Y < 0.02)
        terra_uarm  = np.isin(FS, [20, 21]) & (Z > 1.155) & (Z < 1.275)
        terra_thigh = np.isin(FS, [23, 24]) & (Z > 0.530) & (Z < 0.745) & (ax > 0.085) & (ax < 0.195)
        rgb[terra_abs | terra_uarm | terra_thigh] = c_terra

        # Horizontal Kirby tech vent ribbing lines inside bronze vents & thighs
        rib_lines = (np.sin(Z * 175.0) > 0.55) & (vent_waist | vent_elbow | vent_knee)
        rgb[rib_lines] = c_crimd

        # Crisp celestial gold geometric trim stripes & wrist/thigh conduits!
        gold_stripes = (
            ((Z > 0.505) & (Z < 0.530) & np.isin(FS, [23, 24]))
            | ((Z > 0.745) & (Z < 0.770) & np.isin(FS, [23, 24]))
            | ((Z > 1.140) & (Z < 1.162) & np.isin(FS, [20, 21]))
            | ((Z > 0.985) & (Z < 1.175) & (np.abs(ax - 0.085) < 0.008))
            | (np.isin(FS, [11, 12]) & (Z > 0.895) & (Z < 0.935))
        )
        rgb[gold_stripes & (~is_head)] = c_gold
        # Golden-rimmed crimson armored palms/hands
        is_hand = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        rgb[is_hand] = c_crimd
        return rgb

    hero.paint_body_uv_texture(
        "villain_celestial", paint_celestial, res=1024,
        roughness=0.34, metallic=0.68, coat=0.18, mobile_mat_type=1,
    )

    # Metallic Celestial PBR Material Palette
    mat_crimson    = make_pbr_mat("CelCrimson",     "#8f1d1d", metallic=0.68, roughness=0.34, coat=0.20, mobile_mat_type=1)
    mat_crimson_dk = make_pbr_mat("CelCrimsonDk",   "#5a1212", metallic=0.66, roughness=0.38, coat=0.14, mobile_mat_type=1)
    mat_terra      = make_pbr_mat("CelTerracotta",  "#c2410c", metallic=0.58, roughness=0.36, coat=0.16, mobile_mat_type=1)
    mat_gold       = make_pbr_mat("CelGold",        "#eab308", metallic=0.88, roughness=0.28, coat=0.28, mobile_mat_type=1)
    mat_gold_ant   = make_pbr_mat("CelGoldAnt",     "#b4820a", metallic=0.84, roughness=0.34, coat=0.20, mobile_mat_type=1)
    mat_bronze     = make_pbr_mat("CelBronzeVent",  "#262020", metallic=0.72, roughness=0.44, coat=0.08, mobile_mat_type=1)
    mat_optic      = make_pbr_mat("CelOpticGlow",   "#fef08a", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#fef08a", emission_strength=4.6, mobile_mat_type=3)
    mat_ring_em    = make_pbr_mat("CelRingEmissive","#fde047", metallic=0.0,  roughness=0.14, coat=0.0,  emission_hex="#facc15", emission_strength=3.4, mobile_mat_type=3)
    mat_ring_tr    = make_pbr_mat("CelRingTrans",   "#f59e0b", metallic=0.0,  roughness=0.18, coat=0.0,  emission_hex="#f59e0b", emission_strength=1.9, alpha=0.40, mobile_mat_type=4)

    # 1. ICONIC 6-EYED KIRBY CELESTIAL HELMET
    _build_celestial_helmet(hero, hb, mat_crimson, mat_terra, mat_gold, mat_gold_ant, mat_bronze, mat_optic)

    # 2. MONUMENTAL SEGMENTED KIRBY CHEST CUIRASS & ARCHITECTURAL GEOMETRIC PLATES
    hero.extract_shell(
        "CelChestCuirass",
        lambda rx, ry, rz, fs: (1.135 <= rz <= 1.405) and (abs(rx) < 0.245) and (fs in (1, 19)),
        mat_crimson, offset=0.011, thickness=0.015, smooth_iters=3,
    )
    hero.extract_shell(
        "CelWaistGirdle",
        lambda rx, ry, rz, fs: (0.915 <= rz <= 1.015) and (abs(rx) < 0.245) and (fs in (1, 18, 19)),
        mat_gold_ant, offset=0.013, thickness=0.015, smooth_iters=3,
    )
    hero.extract_shell(
        "CelPelvisArmor",
        lambda rx, ry, rz, fs: (0.775 <= rz <= 0.935) and (abs(rx) < 0.240) and (fs in (18, 19, 23, 24)),
        mat_crimson_dk, offset=0.009, thickness=0.011, smooth_iters=3,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    chest_front_pts = [p for p in body_vs if 1.18 * hs < p.z < 1.36 * hs and abs(p.x) < 0.12 * hs and p.y < -0.04 * hs]
    stern_y = (min(p.y for p in chest_front_pts) if chest_front_pts else -0.18 * hs) - 0.022 * hs
    chest_back_pts = [p for p in body_vs if 1.18 * hs < p.z < 1.36 * hs and abs(p.x) < 0.14 * hs and p.y > 0.04 * hs]
    back_y = (max(p.y for p in chest_back_pts) if chest_back_pts else 0.14 * hs) + 0.022 * hs

    # Central stepped architectural Kirby chest monolith + glowing golden energy nodes
    hero.attach_rigid_to_bone(
        add_faceted_box("CelChestMonolith", Vector((0.0, stern_y + 0.004 * hs, 1.265 * hs)), (0.145 * hs, 0.036 * hs, 0.225 * hs), None, mat_gold, bevel=0.006 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("CelChestCorePlate", Vector((0.0, stern_y - 0.009 * hs, 1.268 * hs)), (0.106 * hs, 0.024 * hs, 0.175 * hs), None, mat_terra, bevel=0.005 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("CelChestMedallion", Vector((0.0, stern_y - 0.018 * hs, 1.285 * hs)), 0.042 * hs, 0.036 * hs, 0.016 * hs, rot_deg(90, 0, 0), mat_gold, segs=18, bevel=0.003 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("CelChestMedallionGlow", Vector((0.0, stern_y - 0.024 * hs, 1.285 * hs)), 0.022 * hs, 0.020 * hs, 0.010 * hs, rot_deg(90, 0, 0), mat_optic, segs=16, bevel=0.002 * hs),
        "chest",
    )
    # Symmetrical winged golden chest ribs & dark-bronze tech louvers
    for sgn in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelPecWing_{sgn:+.0f}",
                Vector((sgn * 0.140 * hs, stern_y + 0.026 * hs, 1.298 * hs)),
                (0.118 * hs, 0.034 * hs, 0.115 * hs),
                rot_deg(0, sgn * 8, -sgn * 18), mat_crimson, bevel=0.006 * hs,
            ),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelPecGoldBar_{sgn:+.0f}",
                Vector((sgn * 0.145 * hs, stern_y + 0.012 * hs, 1.335 * hs)),
                (0.112 * hs, 0.020 * hs, 0.024 * hs),
                rot_deg(0, sgn * 10, -sgn * 18), mat_gold, bevel=0.004 * hs,
            ),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelPecVent_{sgn:+.0f}",
                Vector((sgn * 0.132 * hs, stern_y + 0.016 * hs, 1.268 * hs)),
                (0.072 * hs, 0.018 * hs, 0.034 * hs),
                rot_deg(0, sgn * 8, -sgn * 18), mat_bronze, bevel=0.003 * hs,
            ),
            "chest",
        )
        # Back golden Kirby monolith power-pylons (anchor mounts for the sweeping celestial halo!)
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelBackPylon_{sgn:+.0f}",
                Vector((sgn * 0.105 * hs, back_y + 0.012 * hs, 1.285 * hs)),
                (0.068 * hs, 0.052 * hs, 0.215 * hs),
                rot_deg(-6, -sgn * 10, sgn * 8), mat_crimson_dk, bevel=0.006 * hs,
            ),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelBackPylonGold_{sgn:+.0f}",
                Vector((sgn * 0.105 * hs, back_y + 0.034 * hs, 1.300 * hs)),
                (0.044 * hs, 0.018 * hs, 0.165 * hs),
                rot_deg(-6, -sgn * 10, sgn * 8), mat_gold, bevel=0.003 * hs,
            ),
            "chest",
        )

    # High architectural armored shoulder collar yoke framing neck
    hero.attach_rigid_to_bone(
        add_faceted_box("CelCollarYokeBack", Vector((0.0, back_y - 0.015 * hs, 1.405 * hs)), (0.28 * hs, 0.055 * hs, 0.072 * hs), rot_deg(-12, 0, 0), mat_gold, bevel=0.007 * hs),
        "chest",
    )

    # 3. MASSIVE SCULPTED TRAPEZOIDAL KIRBY PAULDRONS (Attached cleanly to uarm_deltoid so raised arm moves smoothly!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, sh_t, _ = hero.get_bone_rest_info(f"uarm.{side}")
        # Build custom beveled trapezoidal monument pauldron hood over outer deltoid
        bm_p = bmesh.new()
        # 2 stacked trapezoidal cross-sections: wider bottom skirt flaring outward -> crisp flat angled top plate
        p_c = sh_h + Vector((sgn * 0.072 * hs, -0.004 * hs, 0.042 * hs))
        # Inner edge, outer edge, front/back depths
        x_in_t, x_out_t = sgn * -0.055 * hs, sgn * 0.132 * hs
        x_in_b, x_out_b = sgn * -0.045 * hs, sgn * 0.158 * hs
        y_f_t, y_b_t = -0.095 * hs, 0.100 * hs
        y_f_b, y_b_b = -0.118 * hs, 0.122 * hs
        z_t_in, z_t_out = 0.088 * hs, 0.064 * hs
        z_b_in, z_b_out = -0.078 * hs, -0.104 * hs

        def _pvert(dx, dy, dz):
            return bm_p.verts.new(p_c + Vector((dx, dy, dz)))

        # Top 4 verts (inner-front, outer-front, outer-back, inner-back)
        t0 = _pvert(x_in_t,  y_f_t, z_t_in)
        t1 = _pvert(x_out_t, y_f_t * 0.90, z_t_out)
        t2 = _pvert(x_out_t, y_b_t * 0.90, z_t_out)
        t3 = _pvert(x_in_t,  y_b_t, z_t_in)
        # Mid shoulder rim 4 verts (bold faceted bevel!)
        b0 = _pvert(x_in_b,  y_f_b, z_b_in)
        b1 = _pvert(x_out_b, y_f_b * 0.94, z_b_out)
        b2 = _pvert(x_out_b, y_b_b * 0.94, z_b_out)
        b3 = _pvert(x_in_b,  y_b_b, z_b_in)

        if sgn > 0:
            bm_p.faces.new((t0, t1, t2, t3))
            bm_p.faces.new((b3, b2, b1, b0))
            bm_p.faces.new((t0, b0, b1, t1))
            bm_p.faces.new((t1, b1, b2, t2))
            bm_p.faces.new((t2, b2, b3, t3))
            bm_p.faces.new((t3, b3, b0, t0))
        else:
            bm_p.faces.new((t3, t2, t1, t0))
            bm_p.faces.new((b0, b1, b2, b3))
            bm_p.faces.new((t1, b1, b0, t0))
            bm_p.faces.new((t2, b2, b1, t1))
            bm_p.faces.new((t3, b3, b2, t2))
            bm_p.faces.new((t0, b0, b3, t3))

        pauldron = _make_bmesh_obj(f"CelPauldron_{side}", bm_p, mat_crimson, smooth=False)
        bv = pauldron.modifiers.new("Bevel", 'BEVEL')
        bv.width = 0.011 * hs
        bv.segments = 2
        apply_modifiers(pauldron)
        set_smooth(pauldron)
        hero.attach_rigid_to_bone(pauldron, f"uarm_deltoid.{side}")

        # Golden top architectural ridge & terracotta side emblem slab on each pauldron!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelPauldronGoldTop_{side}",
                p_c + Vector((sgn * 0.042 * hs, 0.0, 0.080 * hs)),
                (0.165 * hs, 0.145 * hs, 0.022 * hs),
                rot_deg(0, sgn * 8, 0), mat_gold, bevel=0.005 * hs,
            ),
            f"uarm_deltoid.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelPauldronTerraSlab_{side}",
                p_c + Vector((sgn * 0.146 * hs, 0.0, -0.018 * hs)),
                (0.028 * hs, 0.142 * hs, 0.115 * hs),
                rot_deg(0, sgn * 10, 0), mat_terra, bevel=0.005 * hs,
            ),
            f"uarm_deltoid.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelPauldronGoldRim_{side}",
                p_c + Vector((sgn * 0.155 * hs, 0.0, -0.088 * hs)),
                (0.032 * hs, 0.195 * hs, 0.024 * hs),
                rot_deg(0, sgn * 10, 0), mat_gold, bevel=0.004 * hs,
            ),
            f"uarm_deltoid.{side}",
        )

    # 4. HEAVY COLUMNAR GAUNTLETS, ARMORED WAIST-SKIRT PLATES & MONOLITH GREAVES
    hero.extract_shell(
        "CelGauntlets",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (rz < 1.055),
        mat_crimson, offset=0.011, thickness=0.015,
        cuff_z_band=(0.99, 1.055), cuff_flare=0.016, smooth_iters=2,
    )
    hero.extract_shell(
        "CelGauntletGoldCuffs",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and ((1.015 <= rz <= 1.055) or (0.885 <= rz <= 0.925)),
        mat_gold, offset=0.020, thickness=0.010, smooth_iters=2,
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        f_h, f_t, f_m = hero.get_bone_rest_info(f"farm.{side}")
        f_mid = f_h.lerp(f_t, 0.48)
        dorsal = hero.get_hand_frame(side)["dorsal_normal"]
        f_ax = (f_t - f_h).normalized()
        out_n = (dorsal - f_ax * dorsal.dot(f_ax)).normalized()
        s_ax = f_ax.cross(out_n).normalized()
        rot_g = Matrix((s_ax, out_n, f_ax)).transposed()
        hero.attach_rigid_to_bone(
            add_faceted_box(f"CelGauntletFin_{side}", f_mid + out_n * (0.068 * hs), (0.036 * hs, 0.028 * hs, 0.175 * hs), rot_g, mat_gold, bevel=0.004 * hs),
            f"farm.{side}",
        )

    # Segmented Armored Waist-Skirt Plates (Kirby Tassets) hanging cleanly from pelvis girdle
    waist_y_f = min((p.y for p in body_vs if abs(p.z - 0.96 * hs) < 0.03 * hs and abs(p.x) < 0.05 * hs and p.y < 0), default=-0.155 * hs)
    waist_y_b = max((p.y for p in body_vs if abs(p.z - 0.96 * hs) < 0.03 * hs and abs(p.x) < 0.05 * hs and p.y > 0), default=0.140 * hs)

    # Central front & back armored loin tabards
    hero.attach_rigid_to_bone(
        add_faceted_box("CelLoinFront", Vector((0.0, waist_y_f - 0.026 * hs, 0.855 * hs)), (0.125 * hs, 0.028 * hs, 0.255 * hs), rot_deg(-8, 0, 0), mat_crimson, bevel=0.006 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("CelLoinFrontGold", Vector((0.0, waist_y_f - 0.038 * hs, 0.855 * hs)), (0.072 * hs, 0.016 * hs, 0.205 * hs), rot_deg(-8, 0, 0), mat_gold, bevel=0.004 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("CelBeltBuckle", Vector((0.0, waist_y_f - 0.032 * hs, 0.970 * hs)), (0.105 * hs, 0.034 * hs, 0.078 * hs), None, mat_gold, bevel=0.006 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("CelLoinBack", Vector((0.0, waist_y_b + 0.028 * hs, 0.855 * hs)), (0.165 * hs, 0.028 * hs, 0.245 * hs), rot_deg(10, 0, 0), mat_crimson_dk, bevel=0.006 * hs),
        "pelvis",
    )
    # Twin overlapping side hip tasset plates flaring cleanly over outer thighs!
    for sgn in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelHipTasset_{sgn:+.0f}",
                Vector((sgn * 0.215 * hs, -0.012 * hs, 0.835 * hs)),
                (0.036 * hs, 0.215 * hs, 0.245 * hs),
                rot_deg(0, sgn * 14, 0), mat_crimson, bevel=0.006 * hs,
            ),
            "pelvis",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelHipTassetGold_{sgn:+.0f}",
                Vector((sgn * 0.232 * hs, -0.012 * hs, 0.835 * hs)),
                (0.018 * hs, 0.145 * hs, 0.185 * hs),
                rot_deg(0, sgn * 14, 0), mat_gold, bevel=0.004 * hs,
            ),
            "pelvis",
        )

    # Heavy Columnar Greaves & Squared Monolith Boots
    hero.build_fitted_boots(
        "CelBoots", mat_crimson, top_z=0.455, cuff_flare=0.020,
        sole_mat=mat_bronze, trim_mat=mat_gold, trim_band=0.028, armor_style=True,
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, sh_t, _ = hero.get_bone_rest_info(f"shin.{side}")
        # Sculpted golden Kirby knee monoliths & front columnar shin-plates!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelKneePlate_{side}",
                sh_h + Vector((sgn * 0.004 * hs, -0.068 * hs, 0.012 * hs)),
                (0.088 * hs, 0.044 * hs, 0.115 * hs),
                rot_deg(-6, 0, sgn * 6), mat_gold, bevel=0.007 * hs,
            ),
            f"shin.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"CelShinRidge_{side}",
                sh_h.lerp(sh_t, 0.48) + Vector((sgn * 0.006 * hs, -0.062 * hs, 0.0)),
                (0.064 * hs, 0.036 * hs, 0.235 * hs),
                rot_deg(-4, 0, sgn * 6), mat_terra, bevel=0.006 * hs,
            ),
            f"shin.{side}",
        )

    # 5. IMPERIOUS COSMIC JUDGMENT STANCE (Tall Commanding Monument, Feet Compact Inside Plinth!)
    pose_angles = {
        "pelvis": ( 0,   6,  0),
        "spine":  ( 2,   4,  0),
        "chest":  ( 2,   4,  0),
        "neck":   (-2,  -6,  0),
        "head":   (-2,  -8,  0),
    }
    ik_targets = {
        # Compact grounded titan stance -> boots stay cleanly inside r <= 0.25m after target_scale=0.675!
        "leg.L": {
            "target": ( 0.17 * hs, -0.05 * hs, 0.070 * hs),
            "pole":   ( 0.26 * hs, -0.68 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.17 * hs,  0.04 * hs, 0.070 * hs),
            "pole":   (-0.24 * hs, -0.60 * hs, 0.46 * hs),
        },
        # Right giant armored arm raised palm-forward & slightly outward-right in Cosmic Judgment
        # (strong bent bicep, NO chest occlusion in Front view, NO noodle stretch!)
        "arm.R": {
            "target": (-0.46 * hs, -0.40 * hs, 1.28 * hs),
            "pole":   (-0.68 * hs,  0.14 * hs, 1.04 * hs),
            "hand_euler": (-48.0, 0.0, 14.0),
        },
        # Left giant armored arm braced powerfully at side with clenched fist!
        "arm.L": {
            "target": ( 0.39 * hs, -0.04 * hs, 0.88 * hs),
            "pole":   ( 0.64 * hs,  0.34 * hs, 1.10 * hs),
            "hand_euler": (6.0, 0.0, -8.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.665,
        floor_z=0.052,
        pelvis_offset=(0.0, 0.0, -0.04 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -28.0, "L": 10.0},
    )
    _center_hero_xy_on_feet(hero, bones)

    # 6. POST-POSE RADIANT GOLDEN COSMIC JUDGMENT RING IN FRONT OF RIGHT OPEN PALM!
    hr = bones["hand.R"]
    r_hand_pts = [
        v.co.copy() for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HAND_R_ALL)
    ]
    if r_hand_pts:
        palm_c = sum(r_hand_pts, Vector()) / len(r_hand_pts)
        palm_front_y = min(p.y for p in r_hand_pts)
        ring_c = Vector((palm_c.x - 0.025, palm_front_y - 0.056, palm_c.z + 0.008))
    else:
        ring_c = hr["head"].lerp(hr["tail"], 0.6) + Vector((-0.02, -0.08, 0.01))

    ring_rot = rot_deg(84, 0, -18)
    # Translucent glowing golden-amber cosmic energy disc
    hero.add_post_prop(add_faceted_cylinder(
        "CelJudgmentDisc", ring_c, 0.128, 0.128, 0.008, ring_rot, mat_ring_tr, segs=32, bevel=0.0,
    ))
    # Bright emissive outer & inner geometric Kirby judgment rings
    hero.add_post_prop(_build_torus_ribbon(
        "CelJudgmentOuterRing", ring_c, 0.135, 0.015, 0.011, ring_rot, mat_ring_em, segs=36,
    ))
    hero.add_post_prop(_build_torus_ribbon(
        "CelJudgmentInnerRing", ring_c + Vector((0.0, -0.004, 0.0)), 0.082, 0.010, 0.008, ring_rot, mat_optic, segs=28,
    ))
    # 6 crisp geometric Kirby golden compass ticks around the cosmic judgment ring
    for ti in range(6):
        ang = ti * (math.pi / 3.0)
        off = ring_rot @ Vector((math.cos(ang) * 0.108, math.sin(ang) * 0.108, 0.0))
        hero.add_post_prop(add_faceted_box(
            f"CelJudgmentTick_{ti}", ring_c + off, (0.040, 0.009, 0.009),
            ring_rot @ rot_deg(0, 0, math.degrees(ang)), mat_gold, bevel=0.002,
        ))
    # Radiant energy tether beam connecting open palm center into the judgment ring (ZERO floating look!)
    palm_anchor = Vector((palm_c.x, palm_front_y + 0.012, palm_c.z)) if r_hand_pts else hr["tail"]
    hero.add_post_prop(_build_spline_tube(
        "CelJudgmentPalmBeam", [palm_anchor, palm_anchor.lerp(ring_c, 0.5), ring_c],
        [0.020, 0.014, 0.028], mat_ring_tr, segs=10, samples_per_seg=2,
    ))

    # 7. SLEEK SCULPTED GOLDEN-AMBER CELESTIAL BACK ARC / HALO (Anchored solidly to Back Pylons!)
    pyl_l_b = hero.get_posed_mesh_bounds(lambda n: n == "CelBackPylon_+1")
    pyl_r_b = hero.get_posed_mesh_bounds(lambda n: n == "CelBackPylon_-1")
    pyl_l = pyl_l_b["center"]
    pyl_r = pyl_r_b["center"]
    head_b = hero.get_posed_mesh_bounds(lambda n: n == "CelestialHelmCore")
    halo_cx = (pyl_l.x + pyl_r.x) * 0.5
    halo_cy = max(pyl_l_b["max"].y, pyl_r_b["max"].y) + 0.022
    halo_cz = head_b["center"].z - 0.072
    halo_r = 0.234
    halo_rot = rot_deg(85, 0, 0)  # Clean upright celestial back-crown framing shoulders & helm!

    # Outer sculpted burnished gold celestial halo arc (sweeps cleanly from -10 deg to +190 deg directly out of the back struts!)
    hero.add_post_prop(_build_torus_ribbon(
        "CelBackHaloGold",
        Vector((halo_cx, halo_cy, halo_cz)),
        halo_r, 0.024, 0.016, halo_rot, mat_gold,
        segs=40, arc_frac=0.556, start_ang=math.radians(-10.0), taper_ends=False,
    ))
    # Inner glowing amber-gold cosmic energy arc recessed inside the halo
    hero.add_post_prop(_build_torus_ribbon(
        "CelBackHaloGlow",
        Vector((halo_cx, halo_cy - 0.004, halo_cz)),
        halo_r - 0.018, 0.011, 0.009, halo_rot, mat_ring_em,
        segs=36, arc_frac=0.520, start_ang=math.radians(-4.0), taper_ends=True,
    ))
    # Translucent amber inner aura crescent behind helmet
    hero.add_post_prop(_build_torus_ribbon(
        "CelBackHaloAura",
        Vector((halo_cx, halo_cy + 0.004, halo_cz)),
        halo_r - 0.034, 0.026, 0.006, halo_rot, mat_ring_tr,
        segs=32, arc_frac=0.490, start_ang=math.radians(2.0), taper_ends=True,
    ))
    # 5 radiating golden Kirby crown-spikes along the upper halo rim
    for si in range(5):
        ang = math.radians(38.0 + si * 26.0)
        p_in = Vector((halo_cx, halo_cy, halo_cz)) + halo_rot @ Vector((math.cos(ang) * (halo_r + 0.006), math.sin(ang) * (halo_r + 0.006), 0.0))
        p_out = Vector((halo_cx, halo_cy, halo_cz)) + halo_rot @ Vector((math.cos(ang) * (halo_r + 0.034), math.sin(ang) * (halo_r + 0.034), 0.0))
        hero.add_post_prop(_build_spline_tube(
            f"CelHaloSpike_{si}", [p_in, p_in.lerp(p_out, 0.5), p_out],
            [0.011, 0.007, 0.002], mat_gold, segs=6, samples_per_seg=2, taper_tip=True,
        ))
    # Seamless sculpted gold mounting struts joining the EXACT lower endpoints of the halo arch into BOTH back pylons!
    for sgn, pyl_p in ((1.0, pyl_l), (-1.0, pyl_r)):
        ang_a = math.radians(-9.0 if sgn > 0 else 189.0)
        halo_join = Vector((halo_cx, halo_cy, halo_cz)) + halo_rot @ Vector((math.cos(ang_a) * halo_r, math.sin(ang_a) * halo_r, 0.0))
        pyl_anchor = Vector((pyl_p.x, pyl_p.y + 0.004, pyl_p.z + 0.018))
        hero.add_post_prop(_build_spline_tube(
            f"CelHaloStrut_{sgn:+.0f}",
            [pyl_anchor, pyl_anchor.lerp(halo_join, 0.50) + Vector((0.0, 0.014, -0.012)), halo_join],
            [0.017, 0.015, 0.014], mat_gold, segs=8, samples_per_seg=2,
        ))

    # 8. FRACTURED DARK OBSIDIAN MONOLITH PLINTH w/ GLOWING GOLDEN COSMIC FISSURES (rLow <= 0.330!)
    mat_obsid   = make_pbr_mat("CelObsidianBase", "#17141d", metallic=0.14, roughness=0.72, coat=0.0, mobile_mat_type=0)
    mat_obsid_s = make_pbr_mat("CelObsidianSlab", "#262030", metallic=0.18, roughness=0.68, coat=0.0, mobile_mat_type=0)
    for o in _build_fractured_cosmic_plinth("CelPlinth", 0.318, 0.052, mat_obsid, mat_obsid_s, mat_ring_em, segs=16, seed=1.2):
        hero.add_post_prop(o)

    ground_scene_objects(hero.all_objs, 0.0)
    _log_cosmic_stats("villain_celestial", hero.all_objs)
    export_hero_dual("villain_celestial", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=2100)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_celestial",
            os.path.join(models_dir, "villain_celestial.glb"),
            os.path.join(audit_dir, "villain_celestial_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. VILLAIN GALACTUS — Devourer of Worlds (Colossal Cosmic Entity)
# ===========================================================================

def _build_galactus_helmet(hero, hb, mat_magenta, mat_magenta_dk, mat_lavender, mat_silver):
    """Build Galactus's unmistakable iconic squared royal-magenta Kirby helmet with a tall
    squared central face opening, sculpted chin-strap frame, and MASSIVE symmetrical twin
    sweeping curved tuning-fork horns rising wide & high with gleaming silver-lavender inner ridges!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    chin_z = hb["min_z"]
    top_z = hb["max_z"]

    # Helmet architectural dimensions framing the exposed pale-lavender face cleanly!
    helm_w = hw + 0.032 * sc
    helm_d_back = hb["max_y"] + 0.030 * sc
    helm_y_front = front_y - 0.012 * sc
    brow_z = eye_z + 0.028 * sc
    crown_z = top_z + 0.052 * sc
    jaw_z = chin_z - 0.012 * sc
    face_open_hw = hw * 0.66  # Clean tall squared central face window!

    # 1. Squared Crown & Back/Side Helmet Shell (open in front for the face window!)
    # Top royal-magenta crown box (clean flat-topped Kirby architectural crown!)
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "GalHelmCrown",
            Vector((0.0, (helm_y_front + helm_d_back) * 0.5 + 0.004 * sc, (brow_z + crown_z) * 0.5 + 0.004 * sc)),
            (helm_w * 2.06, (helm_d_back - helm_y_front) * 1.02, (crown_z - brow_z) * 1.06),
            None, mat_magenta, bevel=0.012 * sc,
        ),
        "head",
    )
    # Raised squared Kirby top crest plate + silver-lavender forehead vertical chevron bars
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "GalHelmCrownTop",
            Vector((0.0, hc.y + 0.008 * sc, crown_z + 0.012 * sc)),
            (helm_w * 1.56, hd * 1.85, 0.024 * sc),
            None, mat_magenta_dk, bevel=0.006 * sc,
        ),
        "head",
    )
    for ox in (-0.030 * sc, 0.0, 0.030 * sc):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalHelmBrowRib_{ox:+.3f}",
                Vector((ox, helm_y_front - 0.005 * sc, brow_z + (crown_z - brow_z) * 0.52)),
                (0.011 * sc, 0.014 * sc, (crown_z - brow_z) * 0.88),
                None, mat_lavender, bevel=0.002 * sc,
            ),
            "head",
        )
    # Rear helmet armor casing wrapping back of skull cleanly down to nape
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "GalHelmBack",
            Vector((0.0, helm_d_back - 0.042 * sc, (jaw_z + crown_z) * 0.5)),
            (helm_w * 2.02, 0.095 * sc, (crown_z - jaw_z) * 0.98),
            None, mat_magenta, bevel=0.012 * sc,
        ),
        "head",
    )

    # 2. Squared Side Cheek-Guard Pillars framing the tall squared face opening!
    for sgn in (-1.0, 1.0):
        cheek_w = (helm_w - face_open_hw) + 0.014 * sc
        cheek_x = sgn * (face_open_hw + cheek_w * 0.44)
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalHelmSideWall_{sgn:+.0f}",
                Vector((cheek_x, (helm_y_front + helm_d_back) * 0.5, (jaw_z + brow_z) * 0.5 + 0.006 * sc)),
                (cheek_w, (helm_d_back - helm_y_front) * 0.96, (brow_z - jaw_z) * 1.08),
                None, mat_magenta, bevel=0.008 * sc,
            ),
            "head",
        )
        # Crisp silver-lavender inner vertical face-window trim rail!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalHelmWindowTrim_{sgn:+.0f}",
                Vector((sgn * (face_open_hw + 0.004 * sc), helm_y_front + 0.006 * sc, (jaw_z + brow_z) * 0.5 + 0.005 * sc)),
                (0.011 * sc, 0.016 * sc, (brow_z - jaw_z) * 0.96),
                None, mat_lavender, bevel=0.002 * sc,
            ),
            "head",
        )

    # 3. Sculpted Royal-Magenta Chin-Strap Frame sealing cleanly underneath Galactus's stern jaw!
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "GalHelmChinStrap",
            Vector((0.0, front_y + 0.016 * sc, jaw_z + 0.008 * sc)),
            (face_open_hw * 2.18, 0.056 * sc, 0.028 * sc),
            rot_deg(-10, 0, 0), mat_magenta, bevel=0.006 * sc,
        ),
        "head",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "GalHelmChinTrim",
            Vector((0.0, front_y - 0.006 * sc, jaw_z + 0.010 * sc)),
            (face_open_hw * 1.65, 0.018 * sc, 0.014 * sc),
            rot_deg(-10, 0, 0), mat_lavender, bevel=0.002 * sc,
        ),
        "head",
    )

    # 4. MASSIVE SYMMETRICAL TWIN SWEEPING CURVED TUNING-FORK HORNS (Iconic Kirby Silhouette!)
    for sgn in (-1.0, 1.0):
        # Thick stepped cylindrical ear-mount turbines anchoring the horns into the helmet sides!
        mount_c = Vector((sgn * (helm_w + 0.018 * sc), hc.y + 0.006 * sc, eye_z + 0.014 * sc))
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"GalHornMount_{sgn:+.0f}", mount_c,
                0.054 * sc, 0.048 * sc, 0.052 * sc,
                rot_deg(0, 90, 0), mat_magenta_dk, segs=18, bevel=0.005 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"GalHornMountRing_{sgn:+.0f}", mount_c + Vector((sgn * 0.022 * sc, 0.0, 0.0)),
                0.038 * sc, 0.036 * sc, 0.016 * sc,
                rot_deg(0, 90, 0), mat_silver, segs=16, bevel=0.003 * sc,
            ),
            "head",
        )

        # Loft thick sculpted faceted-beveled rectangular-hexagonal tuning-fork horn blade!
        # Sweeps dramatically OUTWARD from ear-mount -> broad Kirby U-curve -> tall architectural blades!
        horn_ctrl = [
            Vector((sgn * (helm_w + 0.016 * sc), hc.y + 0.006 * sc, eye_z + 0.014 * sc)),
            Vector((sgn * (helm_w + 0.165 * sc), hc.y + 0.002 * sc, eye_z + 0.022 * sc)),
            Vector((sgn * (helm_w + 0.270 * sc), hc.y - 0.008 * sc, eye_z + 0.095 * sc)),
            Vector((sgn * (helm_w + 0.292 * sc), hc.y - 0.012 * sc, eye_z + 0.205 * sc)),
            Vector((sgn * (helm_w + 0.274 * sc), hc.y - 0.010 * sc, eye_z + 0.295 * sc)),
        ]
        h_pts = _catmull_rom(horn_ctrl, samples_per_seg=4)
        n_h = len(h_pts)

        # Build crisp beveled hexagonal-slab Kirby horn cross-section + gleaming inner silver-lavender channel!
        # Continuous 2D XZ-plane normal (fy x td * sgn) NEVER flips sign -> ZERO bowtie twist at horn root!
        bm_h = bmesh.new()
        bm_r = bmesh.new()
        h_rings = []
        r_rings = []
        for idx, pt in enumerate(h_pts):
            u = idx / float(max(1, n_h - 1))
            if idx == 0:
                td = (h_pts[1] - h_pts[0]).normalized()
            elif idx == n_h - 1:
                td = (h_pts[-1] - h_pts[-2]).normalized()
            else:
                td = (h_pts[idx + 1] - h_pts[idx - 1]).normalized()
            fy = (Vector((0.0, 1.0, 0.0)) - td * td.y).normalized()
            # Strictly continuous outward normal in the XZ horn plane:
            # At root (td ~ +sgn*X): rx points -Z (bottom/outer curve); at vertical blade (td ~ +Z): rx points +sgn*X (outer side)!
            # Therefore -rx ALWAYS tracks the continuous INNER concave channel of the tuning fork with ZERO flips!
            rx = (td.cross(fy) * sgn).normalized()

            # Sleek monumental tuning-fork blade profile (crisp architectural width, sleek front-back depth!)
            thick_rad = (0.042 - 0.014 * (u ** 1.15)) * sc
            depth_fb  = (0.046 - 0.014 * (u ** 1.25)) * sc

            # 8-point chamfered hexagonal slab profile for razor-sharp Jack Kirby metallic light-catching facets!
            prof = [
                ( 1.00,  0.55),
                ( 0.65,  1.00),
                (-0.65,  1.00),
                (-1.00,  0.55),
                (-1.00, -0.55),
                (-0.65, -1.00),
                ( 0.65, -1.00),
                ( 1.00, -0.55),
            ]
            h_rings.append([bm_h.verts.new(pt + rx * (px * thick_rad) + fy * (py * depth_fb)) for px, py in prof])

            # Silver-lavender inner ridge bar running smoothly along the INNER concave face (-rx) of the tuning fork!
            if idx >= 1:
                r_off = pt - rx * (thick_rad * 0.94)
                rw = thick_rad * 0.24
                rd = depth_fb * 0.52
                r_prof = [(1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)]
                r_rings.append([bm_r.verts.new(r_off + rx * (px * rw) + fy * (py * rd)) for px, py in r_prof])

        for ri in range(len(h_rings) - 1):
            ra, rb = h_rings[ri], h_rings[ri + 1]
            for k in range(len(ra)):
                nk = (k + 1) % len(ra)
                bm_h.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_h.faces.new(list(reversed(h_rings[0])))
        bm_h.faces.new(h_rings[-1])
        horn_obj = _make_bmesh_obj(f"GalTuningHorn_{sgn:+.0f}", bm_h, mat_magenta, smooth=False)
        bv = horn_obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = 0.004 * sc
        bv.segments = 1
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(32.0)
        apply_modifiers(horn_obj)
        hero.attach_rigid_to_bone(horn_obj, "head")

        for ri in range(len(r_rings) - 1):
            ra, rb = r_rings[ri], r_rings[ri + 1]
            for k in range(4):
                nk = (k + 1) % 4
                bm_r.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_r.faces.new(list(reversed(r_rings[0])))
        bm_r.faces.new(r_rings[-1])
        ridge_obj = _make_bmesh_obj(f"GalHornInnerRidge_{sgn:+.0f}", bm_r, mat_lavender, smooth=False)
        hero.attach_rigid_to_bone(ridge_obj, "head")

        # Iconic Kirby squared lower horn prong / cheek-fin spur protruding slightly beneath each ear turbine!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalHornLowerSpur_{sgn:+.0f}",
                Vector((sgn * (helm_w + 0.072 * sc), hc.y + 0.004 * sc, eye_z - 0.056 * sc)),
                (0.088 * sc, 0.058 * sc, 0.032 * sc),
                rot_deg(0, sgn * 24, 0), mat_magenta_dk, bevel=0.005 * sc,
            ),
            "head",
        )


def build_villain_galactus(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=1.00,
        hand_styles={"L": "fist", "R": "open"},
        expression={"style": "stern", "brow": 0.95},
    )
    hs = hero.total_scale
    # Tuck skull top/back/ears slightly inside helmet while keeping stern immortal face 100% crisp!
    hero.shrink_head_for_helmet(amount=0.011, include_face=False, hide_eyes=False)
    hb = hero.get_head_bounds()

    c_cobalt  = hex_rgb01("#1e3a8a")
    c_cobaltd = hex_rgb01("#122359")
    c_mag     = hex_rgb01("#a21caf")
    c_mag_dk  = hex_rgb01("#701a75")
    c_lav     = hex_rgb01("#c4b5fd")
    c_skin    = hex_rgb01("#d8cfe8")
    c_skin_sh = hex_rgb01("#b2a3cc")
    c_brow    = hex_rgb01("#3e205e")
    c_lip     = hex_rgb01("#9c85ba")

    def paint_galactus(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_cobalt
        ax = np.abs(X)

        # Darker cosmic-indigo recessed architectural tech paneling on sides & inner thighs
        side_panel = (ax > 0.135) & (Z > 0.72) & (Z < 1.24)
        ab_ribs = (Z > 0.98) & (Z < 1.18) & (np.sin(Z * 155.0) > 0.50) & (ax < 0.14)
        rgb[side_panel | ab_ribs] = c_cobaltd

        # Iconic vertical Kirby lavender-silver tech seam lines down outer thighs & biceps!
        thigh_seam = np.isin(FS, [23, 24]) & (np.abs(Y) < 0.018) & (ax > 0.165)
        arm_seam = np.isin(FS, [20, 21]) & (Z > 1.10) & (Z < 1.26) & (np.abs(Y) < 0.018)
        rgb[thigh_seam | arm_seam] = c_lav

        # Magenta gauntlets base on hands & lower forearms
        is_gaunt = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL)) | (np.isin(FS, [11, 12]) & (Z < 1.04))
        rgb[is_gaunt] = c_mag
        # Recessed dark-magenta knuckles & wrist joint seams
        wrist_ring = np.isin(FS, [11, 12]) & (Z > 0.895) & (Z < 0.935)
        rgb[wrist_ring] = c_mag_dk

        # Exposed Immortal Pale-Lavender Cosmic Face + Stern Furrowed Brows & Impassive Lips!
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_mag_dk  # Covered skull back/sides match helmet dark interior
        face_win = is_head & (Y < -0.068) & (ax < 0.068) & (Z > 1.448) & (Z < 1.615)
        rgb[face_win] = c_skin

        # Subtle cool-violet godlike cheekbone & jawline sculpting shadows
        cheek_sh = face_win & (ax > 0.036) & (Z > 1.485) & (Z < 1.560)
        rgb[cheek_sh] = rgb[cheek_sh] * 0.72 + c_skin_sh * 0.28

        # Severe furrowed brows & upper lash lines
        brow_z = 1.596 - 0.008 * np.clip(1.0 - ax / 0.034, 0.0, 1.0)
        brow = face_win & (ax > 0.008) & (ax < 0.054) & (np.abs(Z - brow_z) < 0.0052) & (Y < -0.104)
        rgb[brow] = c_brow
        lash = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.102)
        rgb[lash] = rgb[lash] * 0.55 + c_brow * 0.45

        # Stern impassive cosmic mouth
        lips = (FS == 8) & (Y < -0.104)
        rgb[lips] = c_lip
        return rgb

    hero.paint_body_uv_texture(
        "villain_galactus", paint_galactus, res=1024,
        roughness=0.66, metallic=0.0, coat=0.0, mobile_mat_type=0,
    )
    hero.paint_eyeballs(glow_hex="#e9d5ff", glow_strength=3.8)

    # PBR Materials (Kirby Royal Magenta + Deep Cosmic Cobalt + Silver-Lavender + Power Cosmic!)
    mat_magenta     = make_pbr_mat("GalMagenta",     "#a21caf", metallic=0.65, roughness=0.32, coat=0.22, mobile_mat_type=1)
    mat_magenta_dk  = make_pbr_mat("GalMagentaDk",   "#701a75", metallic=0.62, roughness=0.36, coat=0.16, mobile_mat_type=1)
    mat_lavender    = make_pbr_mat("GalLavenderMet", "#c4b5fd", metallic=0.80, roughness=0.28, coat=0.25, mobile_mat_type=1)
    mat_silver      = make_pbr_mat("GalSilver",      "#cbd5e1", metallic=0.88, roughness=0.26, coat=0.24, mobile_mat_type=1)
    mat_cobalt      = make_pbr_mat("GalCobalt",      "#1e3a8a", metallic=0.42, roughness=0.40, coat=0.14, mobile_mat_type=1)
    mat_dark_sole   = make_pbr_mat("GalSole",        "#1a1228", metallic=0.22, roughness=0.58, coat=0.04, mobile_mat_type=0)
    mat_cosmic_core = make_pbr_mat("GalCosmicCore",  "#f5d0fe", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#e879f9", emission_strength=4.6, mobile_mat_type=3)
    mat_cosmic_arc  = make_pbr_mat("GalCosmicArc",   "#e879f9", metallic=0.0,  roughness=0.14, coat=0.0,  emission_hex="#d946ef", emission_strength=3.6, mobile_mat_type=3)
    mat_cosmic_tr   = make_pbr_mat("GalCosmicTrans", "#a855f7", metallic=0.0,  roughness=0.16, coat=0.0,  emission_hex="#9333ea", emission_strength=2.2, alpha=0.42, mobile_mat_type=4)

    # 1. ICONIC GIANT TUNING-FORK HELMET
    _build_galactus_helmet(hero, hb, mat_magenta, mat_magenta_dk, mat_lavender, mat_silver)

    # 2. SEGMENTED ROYAL-MAGENTA KIRBY BREASTPLATE, HIGH COLLAR & CIRCULAR CHEST CORE!
    hero.extract_shell(
        "GalChestCuirass",
        lambda rx, ry, rz, fs: (
            (1.135 <= rz <= 1.402)
            and (abs(rx) < 0.245)
            and (fs in (1, 19))
            and not (ry < -0.04 and rz > 1.365 and abs(rx) < 0.068)
        ),
        mat_magenta, offset=0.011, thickness=0.015, smooth_iters=3,
    )
    # High iconic royal-magenta back neck collar framing Galactus's helmet
    body_vs = [v.co for v in hero.body.data.vertices]
    ch_front = [p for p in body_vs if 1.18 * hs < p.z < 1.35 * hs and abs(p.x) < 0.10 * hs and p.y < -0.04 * hs]
    ch_back  = [p for p in body_vs if 1.18 * hs < p.z < 1.36 * hs and abs(p.x) < 0.14 * hs and p.y > 0.04 * hs]
    stern_y = (min(p.y for p in ch_front) if ch_front else -0.18 * hs) - 0.024 * hs
    back_y  = (max(p.y for p in ch_back) if ch_back else 0.14 * hs) + 0.020 * hs

    bm_col = bmesh.new()
    cu, cv = 18, 5
    c_grid = []
    for iv in range(cv + 1):
        tv = iv / float(cv)
        row = []
        rx_c = (0.145 + 0.032 * tv) * hs
        ry_c = (0.130 + 0.030 * tv) * hs
        for iu in range(cu + 1):
            tu = (iu / float(cu)) * 2.0 - 1.0
            ang = tu * math.radians(118.0)
            col_h = (0.125 - 0.038 * (tu * tu)) * hs
            pz = 1.385 * hs + col_h * tv
            row.append(bm_col.verts.new(Vector((math.sin(ang) * rx_c, -0.006 * hs + math.cos(ang) * ry_c, pz))))
        c_grid.append(row)
    for iv in range(cv):
        for iu in range(cu):
            bm_col.faces.new((c_grid[iv][iu], c_grid[iv][iu + 1], c_grid[iv + 1][iu + 1], c_grid[iv + 1][iu]))
    col_obj = _make_bmesh_obj("GalHighCollar", bm_col, mat_magenta, smooth=True)
    sol_c = col_obj.modifiers.new("Solidify", 'SOLIDIFY')
    sol_c.thickness = 0.015 * hs
    sol_c.offset = 1.0
    sol_c.use_even_offset = False
    apply_modifiers(col_obj)
    set_smooth(col_obj)
    hero.attach_rigid_to_bone(col_obj, "chest")

    # Iconic Circular Chest Core (Cosmic Converter Disc + 4 Radiating Silver Harness Ribs!)
    core_c = Vector((0.0, stern_y, 1.268 * hs))
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("GalChestCoreOuter", core_c + Vector((0, 0.004 * hs, 0)), 0.092 * hs, 0.086 * hs, 0.022 * hs, rot_deg(90, 0, 0), mat_silver, segs=24, bevel=0.004 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("GalChestCoreMid", core_c - Vector((0, 0.004 * hs, 0)), 0.072 * hs, 0.068 * hs, 0.018 * hs, rot_deg(90, 0, 0), mat_magenta_dk, segs=24, bevel=0.003 * hs),
        "chest",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("GalChestCoreGlow", core_c - Vector((0, 0.010 * hs, 0)), 0.044 * hs, 0.042 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_cosmic_core, segs=22, bevel=0.002 * hs),
        "chest",
    )
    # 4 iconic Kirby cosmic harness bands radiating from chest disc to shoulders & ribs
    for sgn in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalChestHarnessUp_{sgn:+.0f}",
                Vector((sgn * 0.115 * hs, stern_y + 0.018 * hs, 1.335 * hs)),
                (0.115 * hs, 0.022 * hs, 0.032 * hs),
                rot_deg(0, -sgn * 28, -sgn * 16), mat_lavender, bevel=0.004 * hs,
            ),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalChestHarnessDn_{sgn:+.0f}",
                Vector((sgn * 0.112 * hs, stern_y + 0.020 * hs, 1.198 * hs)),
                (0.108 * hs, 0.022 * hs, 0.030 * hs),
                rot_deg(0, sgn * 24, -sgn * 16), mat_lavender, bevel=0.004 * hs,
            ),
            "chest",
        )
        # Sculpted back energy converter pack plates
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalBackPlate_{sgn:+.0f}",
                Vector((sgn * 0.095 * hs, back_y + 0.008 * hs, 1.268 * hs)),
                (0.112 * hs, 0.040 * hs, 0.185 * hs),
                rot_deg(-6, -sgn * 8, sgn * 10), mat_magenta_dk, bevel=0.006 * hs,
            ),
            "chest",
        )

    # 3. BULKY CURVED ROYAL-MAGENTA PAULDRONS & SQUARED FOREARM GAUNTLETS
    hero.extract_shell(
        "GalPauldronsBase",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (rz >= 1.248) and (abs(rx) > 0.135),
        mat_magenta, offset=0.016, thickness=0.017, cuff_z_band=(1.248, 1.330), cuff_flare=0.014, smooth_iters=3,
    )
    hero.extract_shell(
        "GalPauldronTrim",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (1.248 <= rz <= 1.284) and (abs(rx) > 0.148),
        mat_lavender, offset=0.024, thickness=0.010, smooth_iters=2,
    )
    # Chunky tiered Kirby shoulder armor arches mounted cleanly on uarm_deltoid!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, _, _ = hero.get_bone_rest_info(f"uarm.{side}")
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalShoulderArch_{side}",
                sh_h + Vector((sgn * 0.088 * hs, -0.002 * hs, 0.072 * hs)),
                (0.155 * hs, 0.195 * hs, 0.068 * hs),
                rot_deg(0, sgn * 18, 0), mat_magenta, bevel=0.012 * hs, smooth=True,
            ),
            f"uarm_deltoid.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalShoulderRib_{side}",
                sh_h + Vector((sgn * 0.095 * hs, -0.002 * hs, 0.105 * hs)),
                (0.132 * hs, 0.048 * hs, 0.024 * hs),
                rot_deg(0, sgn * 18, 0), mat_lavender, bevel=0.004 * hs,
            ),
            f"uarm_deltoid.{side}",
        )

    hero.extract_shell(
        "GalGauntlets",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (rz < 1.055),
        mat_magenta, offset=0.011, thickness=0.015,
        cuff_z_band=(0.995, 1.055), cuff_flare=0.018, smooth_iters=2,
    )
    hero.extract_shell(
        "GalGauntletTrim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (1.020 <= rz <= 1.055),
        mat_lavender, offset=0.022, thickness=0.010, smooth_iters=2,
    )

    # 4. BELTED ARMORED LOIN-PLATES + TWIN METALLIC HIP/WAIST ENERGY CONDUITS!
    hero.extract_shell(
        "GalBelt",
        lambda rx, ry, rz, fs: (0.915 <= rz <= 1.015) and (abs(rx) < 0.245) and (fs in (1, 18, 19)),
        mat_magenta, offset=0.014, thickness=0.016, smooth_iters=3,
    )
    hero.extract_shell(
        "GalPelvisBriefs",
        lambda rx, ry, rz, fs: (0.770 <= rz <= 0.935) and (abs(rx) < 0.240) and (fs in (18, 19, 23, 24)),
        mat_magenta_dk, offset=0.009, thickness=0.011, smooth_iters=3,
    )
    w_yf = min((p.y for p in body_vs if abs(p.z - 0.96 * hs) < 0.03 * hs and abs(p.x) < 0.05 * hs and p.y < 0), default=-0.155 * hs)
    w_yb = max((p.y for p in body_vs if abs(p.z - 0.96 * hs) < 0.03 * hs and abs(p.x) < 0.05 * hs and p.y > 0), default=0.140 * hs)

    # Central Kirby circular waist-buckle + iconic trapezoidal front & rear magenta loin-plates!
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("GalBeltBuckle", Vector((0.0, w_yf - 0.030 * hs, 0.965 * hs)), 0.054 * hs, 0.048 * hs, 0.022 * hs, rot_deg(90, 0, 0), mat_silver, segs=18, bevel=0.004 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("GalBeltBuckleGem", Vector((0.0, w_yf - 0.040 * hs, 0.965 * hs)), 0.028 * hs, 0.026 * hs, 0.010 * hs, rot_deg(90, 0, 0), mat_cosmic_core, segs=16, bevel=0.002 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("GalLoinFront", Vector((0.0, w_yf - 0.024 * hs, 0.840 * hs)), (0.145 * hs, 0.030 * hs, 0.245 * hs), rot_deg(-8, 0, 0), mat_magenta, bevel=0.007 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("GalLoinFrontTrim", Vector((0.0, w_yf - 0.036 * hs, 0.840 * hs)), (0.095 * hs, 0.016 * hs, 0.195 * hs), rot_deg(-8, 0, 0), mat_magenta_dk, bevel=0.004 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("GalLoinBack", Vector((0.0, w_yb + 0.024 * hs, 0.840 * hs)), (0.175 * hs, 0.030 * hs, 0.235 * hs), rot_deg(10, 0, 0), mat_magenta, bevel=0.007 * hs),
        "pelvis",
    )

    # Iconic Twin Metallic Hip/Waist Energy Conduits + Side Armored Hip Pods!
    for sgn in (-1.0, 1.0):
        hip_pod = Vector((sgn * 0.228 * hs, -0.010 * hs, 0.925 * hs))
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"GalHipPod_{sgn:+.0f}", hip_pod, 0.048 * hs, 0.044 * hs, 0.115 * hs, rot_deg(0, sgn * 10, 0), mat_silver, segs=16, bevel=0.005 * hs),
            "pelvis",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"GalHipPodRing_{sgn:+.0f}", hip_pod, 0.056 * hs, 0.056 * hs, 0.028 * hs, rot_deg(0, sgn * 10, 0), mat_magenta, segs=16, bevel=0.004 * hs),
            "pelvis",
        )
        # Ribbed metallic power conduit arcing from lower chest/ribs down into the hip converter pod!
        cond_pts = [
            Vector((sgn * 0.178 * hs, -0.075 * hs, 1.155 * hs)),
            Vector((sgn * 0.238 * hs, -0.055 * hs, 1.080 * hs)),
            Vector((sgn * 0.252 * hs, -0.025 * hs, 0.995 * hs)),
            hip_pod + Vector((sgn * 0.004 * hs, 0.0, 0.045 * hs)),
        ]
        hero.attach_rigid_to_bone(
            _build_spline_tube(
                f"GalWaistConduit_{sgn:+.0f}", cond_pts,
                [0.017 * hs, 0.021 * hs, 0.021 * hs, 0.019 * hs],
                mat_silver, segs=10, samples_per_seg=3, flute_amp=0.14, flute_freq=6,
            ),
            "pelvis",
        )
        # Flared side hip armor skirt plate below hip pod
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalHipPlate_{sgn:+.0f}",
                Vector((sgn * 0.222 * hs, -0.008 * hs, 0.810 * hs)),
                (0.032 * hs, 0.185 * hs, 0.175 * hs),
                rot_deg(0, sgn * 15, 0), mat_magenta, bevel=0.006 * hs,
            ),
            "pelvis",
        )

    # 5. TALL SQUARED ROYAL-MAGENTA KIRBY BOOTS & WINGED KNEE-GUARDS!
    hero.build_fitted_boots(
        "GalBoots", mat_magenta, top_z=0.455, cuff_flare=0.022,
        sole_mat=mat_dark_sole, trim_mat=mat_lavender, trim_band=0.028, armor_style=True,
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, sh_t, _ = hero.get_bone_rest_info(f"shin.{side}")
        # Tall squared Kirby knee-guard crest
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalKneeGuard_{side}",
                sh_h + Vector((sgn * 0.004 * hs, -0.072 * hs, 0.022 * hs)),
                (0.098 * hs, 0.046 * hs, 0.125 * hs),
                rot_deg(-6, 0, sgn * 6), mat_magenta, bevel=0.007 * hs,
            ),
            f"shin.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalKneeTrim_{side}",
                sh_h + Vector((sgn * 0.004 * hs, -0.092 * hs, 0.032 * hs)),
                (0.056 * hs, 0.018 * hs, 0.078 * hs),
                rot_deg(-6, 0, sgn * 6), mat_lavender, bevel=0.003 * hs,
            ),
            f"shin.{side}",
        )
        # Squared architectural shin armor front plate
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"GalShinPlate_{side}",
                sh_h.lerp(sh_t, 0.50) + Vector((sgn * 0.006 * hs, -0.066 * hs, 0.0)),
                (0.074 * hs, 0.036 * hs, 0.235 * hs),
                rot_deg(-4, 0, sgn * 6), mat_magenta_dk, bevel=0.006 * hs,
            ),
            f"shin.{side}",
        )

    # 6. MONUMENTAL DEVOURER STANCE (Broad Dominant Pose, Right Open Hand Channeling Power Cosmic!)
    pose_angles = {
        "pelvis": ( 0,  -8,  0),
        "spine":  ( 2,  -5,  0),
        "chest":  ( 2,  -5,  0),
        "neck":   (-2,   6,  0),
        "head":   (-2,  10,  0),
    }
    ik_targets = {
        # Broad powerful yet plinth-centered stance -> boots cleanly inside r <= 0.26m!
        "leg.L": {
            "target": ( 0.18 * hs,  0.04 * hs, 0.070 * hs),
            "pole":   ( 0.26 * hs, -0.60 * hs, 0.46 * hs),
        },
        "leg.R": {
            "target": (-0.17 * hs, -0.05 * hs, 0.070 * hs),
            "pole":   (-0.26 * hs, -0.68 * hs, 0.46 * hs),
        },
        # Right open hand extended forward & slightly raised channeling Power Cosmic orb!
        "arm.R": {
            "target": (-0.36 * hs, -0.50 * hs, 1.24 * hs),
            "pole":   (-0.66 * hs,  0.06 * hs, 1.00 * hs),
            "hand_euler": (-42.0, 0.0, 14.0),
        },
        # Left fist clenched powerfully at his side!
        "arm.L": {
            "target": ( 0.40 * hs, -0.04 * hs, 0.88 * hs),
            "pole":   ( 0.66 * hs,  0.34 * hs, 1.12 * hs),
            "hand_euler": (8.0, 0.0, -10.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.665,
        floor_z=0.052,
        pelvis_offset=(0.0, 0.0, -0.04 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -24.0, "L": 12.0},
    )
    _center_hero_xy_on_feet(hero, bones)

    # 7. CRACKLING TRANSLUCENT VIOLET-MAGENTA POWER COSMIC ENERGY ORB + SWIRLING ENERGY ARCS!
    r_hand_pts = [
        v.co.copy() for vi, v in enumerate(hero.body.data.vertices)
        if (hero.vert_fs[vi] & FS_HAND_R_ALL)
    ]
    if r_hand_pts:
        palm_c = sum(r_hand_pts, Vector()) / len(r_hand_pts)
        palm_fy = min(p.y for p in r_hand_pts)
        orb_c = Vector((palm_c.x - 0.020, palm_fy - 0.088, palm_c.z + 0.022))
    else:
        orb_c = bones["hand.R"]["tail"] + Vector((-0.02, -0.10, 0.02))

    # Bright blazing inner Power Cosmic star-core
    hero.add_post_prop(add_sphere_part("GalCosmicOrbCore", orb_c, 0.052, mat_cosmic_core, segs=18, rings=12))
    # Translucent billowing violet-magenta plasma shell
    hero.add_post_prop(add_sphere_part("GalCosmicOrbAura", orb_c, 0.098, mat_cosmic_tr, segs=22, rings=14))
    # 2 tilted swirling cosmic energy halo rings around the orb
    hero.add_post_prop(_build_torus_ribbon("GalCosmicRingA", orb_c, 0.122, 0.015, 0.008, rot_deg(36, 22, 14), mat_cosmic_arc, segs=32, wave_amp=0.008))
    hero.add_post_prop(_build_torus_ribbon("GalCosmicRingB", orb_c, 0.138, 0.022, 0.006, rot_deg(-48, -32, 24), mat_cosmic_tr, segs=32, wave_amp=0.010))
    # 3 crackling helical Power Cosmic arcs leaping directly from Galactus's open palm/fingers into the orb!
    palm_src = Vector((palm_c.x, palm_fy + 0.015, palm_c.z)) if r_hand_pts else bones["hand.R"]["head"]
    for ai in range(3):
        a0 = ai * (2.0 * math.pi / 3.0) + 0.35
        a1 = a0 + 1.55
        p0 = palm_src + Vector((math.cos(a0) * 0.022, 0.0, math.sin(a0) * 0.022))
        p1 = palm_src.lerp(orb_c, 0.45) + Vector((math.cos(a0 + 0.7) * 0.072, 0.0, math.sin(a0 + 0.7) * 0.072))
        p2 = orb_c + Vector((math.cos(a1) * 0.118, -0.032, math.sin(a1) * 0.118))
        p3 = orb_c + Vector((math.cos(a1 + 0.9) * 0.088, -0.078, math.sin(a1 + 0.9) * 0.088))
        hero.add_post_prop(_build_spline_tube(
            f"GalCosmicArc_{ai}", [p0, p1, p2, p3],
            [0.011, 0.009, 0.008, 0.003], mat_cosmic_arc,
            segs=8, samples_per_seg=3, taper_tip=True,
        ))

    # 8. SHATTERED DARK-BASALT PLANETARY CRUST PLINTH w/ GLOWING VIOLET COSMIC RIFTS (rLow <= 0.330!)
    mat_basalt   = make_pbr_mat("GalBasaltBase", "#1b1626", metallic=0.08, roughness=0.80, coat=0.0, mobile_mat_type=0)
    mat_basalt_s = make_pbr_mat("GalBasaltSlab", "#2d243d", metallic=0.10, roughness=0.76, coat=0.0, mobile_mat_type=0)
    for o in _build_fractured_cosmic_plinth("GalPlinth", 0.318, 0.052, mat_basalt, mat_basalt_s, mat_cosmic_arc, segs=16, seed=2.4):
        hero.add_post_prop(o)

    ground_scene_objects(hero.all_objs, 0.0)
    _log_cosmic_stats("villain_galactus", hero.all_objs)
    export_hero_dual("villain_galactus", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=2100)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_galactus",
            os.path.join(models_dir, "villain_galactus.glb"),
            os.path.join(audit_dir, "villain_galactus_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. VILLAIN EGO — Ego the Living Planet (Custom Bespoke Sculpted Planetoid!)
# ===========================================================================

def _sculpt_ego_planet_sphere(center, radius, mat_planet_vc):
    """Sculpt Ego the Living Planet's high-resolution living rocky planet sphere (icosphere
    subdivisions=5 -> uniform isotropic triangle density across the entire front face!) with:
      - Weathered craggy carved-stone facial geology (chiseled granite brow cliffs, angular cheekbones,
        prominent granite nose & flared nostrils, deep orbital cliff-caves, open cosmic roar chasm)
      - Continuous warped great-circle volcanic tectonic rift canyons (ZERO dotty blobs!)
      - Multi-octave mountain ranges & deep crisp-rimmed basalt impact craters!"""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)

    craters = [
        (Vector(( 0.85,  0.16,  0.50)).normalized(), 0.23, 0.032),
        (Vector((-0.83,  0.20,  0.52)).normalized(), 0.21, 0.030),
        (Vector(( 0.24,  0.86,  0.45)).normalized(), 0.27, 0.036),
        (Vector((-0.44,  0.80, -0.40)).normalized(), 0.25, 0.034),
        (Vector(( 0.56,  0.72, -0.41)).normalized(), 0.22, 0.028),
        (Vector(( 0.00,  0.96, -0.28)).normalized(), 0.20, 0.028),
        (Vector(( 0.92, -0.10, -0.38)).normalized(), 0.20, 0.028),
        (Vector((-0.90, -0.06, -0.43)).normalized(), 0.21, 0.028),
        (Vector((-0.18,  0.55,  0.82)).normalized(), 0.22, 0.030),
        (Vector(( 0.42,  0.44,  0.79)).normalized(), 0.19, 0.026),
    ]

    # 3 continuous warped great-circle tectonic fault planes carving jagged magma-violet canyons!
    fault_planes = [
        (Vector(( 0.62, -0.28,  0.73)).normalized(), 0.14, 5.2, 0.4),
        (Vector((-0.58, -0.34,  0.74)).normalized(), 0.13, 4.8, 1.9),
        (Vector(( 0.18,  0.42,  0.89)).normalized(), 0.16, 5.6, 3.1),
    ]

    v_meta = []
    for v in bm.verts:
        u = v.co.normalized()
        x, y, z = u.x, u.y, u.z

        lon = math.atan2(x, -y)
        lat = math.asin(max(-1.0, min(1.0, z)))
        alon = abs(lon)
        is_front = y < -0.08

        face_w = 0.0
        if is_front and alon < 1.02 and -0.86 < lat < 0.68:
            wx = max(0.0, min(1.0, (1.02 - alon) / 0.34))
            wz = max(0.0, min(1.0, (0.68 - lat) / 0.22)) * max(0.0, min(1.0, (lat + 0.86) / 0.22))
            face_w = (wx * wx * (3.0 - 2.0 * wx)) * (wz * wz * (3.0 - 2.0 * wz))

        # 1. Craggy Planetary Mountain Ranges + Weathered Living-Stone Chiseled Micro-Facets!
        n1 = math.sin(x * 5.8 + 0.4) * math.cos(y * 5.4 - 0.7) * math.sin(z * 6.2 + 0.2)
        n2 = math.sin((x + z) * 12.2 - 0.5) * math.cos((y - x) * 11.4 + 0.9)
        n3 = math.cos(x * 23.0 - y * 21.0 + z * 25.0)
        ridge = (1.0 - abs(math.sin(x * 4.4 + z * 3.9 + 0.65 * n1))) ** 2.4
        # Keep crisp rock-strata cragginess EVEN across Ego's carved stone face (Mount-Rushmore feel!)
        terrain_amp = 1.0 - 0.62 * face_w
        face_crag = (0.0055 * n2 + 0.0032 * n3 + 0.0045 * math.sin(lat * 32.0 + lon * 8.0)) * face_w
        dr = (0.020 * n1 + 0.010 * n2 + 0.004 * n3 + 0.018 * ridge) * terrain_amp + face_crag

        # 2. Continuous Jagged Volcanic Tectonic Rift Canyons (ZERO measles polka-dots!)
        fissure_w = 0.0
        for f_n, f_warp, f_freq, f_ph in fault_planes:
            warp = f_warp * math.sin(u.x * f_freq + u.z * (f_freq * 0.85) + f_ph) * math.cos(u.y * (f_freq * 0.9) - f_ph)
            dist_p = abs(u.dot(f_n) + warp)
            # Only open canyon along flanks/back/crown (never cutting straight across Ego's nose/eyes!)
            if dist_p < 0.052:
                fw = (1.0 - dist_p / 0.052) ** 1.35
                fissure_w = max(fissure_w, fw)
        fissure_w *= (1.0 - 0.94 * face_w)
        if fissure_w > 0.0:
            dr -= 0.026 * (fissure_w ** 1.3)

        # 3. Crisp Volcanic Impact Craters (sharp raised rock rim + deep basalt floor)
        crater_bowl_w = 0.0
        for c_dir, c_rad, c_depth in craters:
            ang_d = math.acos(max(-1.0, min(1.0, u.dot(c_dir))))
            if ang_d < c_rad * 1.45:
                t = ang_d / c_rad
                if t < 0.82:
                    bowl = math.cos((t / 0.82) * math.pi * 0.5) ** 1.5
                    dr -= c_depth * bowl
                    crater_bowl_w = max(crater_bowl_w, bowl)
                rim = math.exp(-((t - 0.98) / 0.20) ** 2)
                dr += c_depth * 0.64 * rim

        # 4. COLOSSAL MOUNT-RUSHMORE CARVED GOD-FACE ON THE FRONT HEMISPHERE (-Y)!
        socket_w = 0.0
        mouth_w = 0.0
        brow_w = 0.0
        nose_w = 0.0
        if is_front and alon < 1.04:
            # A. Towering Craggy Overhanging Brow Cliff (fierce angled V-frown!)
            brow_lat = 0.268 + 0.088 * math.sin(min(1.0, alon / 0.46) * math.pi * 0.88) - 0.048 * math.exp(-(alon / 0.13) ** 2)
            bw = math.exp(-((lat - brow_lat) / 0.074) ** 2) * math.exp(-(alon / 0.58) ** 2)
            frown_cleft = math.exp(-(alon / 0.048) ** 2) * math.exp(-((lat - 0.25) / 0.10) ** 2)
            brow_w = bw
            dr += 0.068 * bw - 0.028 * frown_cleft

            # Forehead chiseled rocky strata ridges
            fh_w = math.exp(-((lat - 0.44) / 0.13) ** 2) * math.exp(-(alon / 0.54) ** 2)
            dr += 0.022 * fh_w * (1.0 + 0.28 * math.cos(lat * 44.0) + 0.18 * math.cos(lon * 11.0))

            # B. Deep Cave-Like Shadowed Angular Eye Sockets (lon = +-0.258, lat = +0.145)
            for sgn in (-1.0, 1.0):
                dl = (lon - sgn * 0.258) / 0.148
                dt = ((lat - 0.145) - (alon - 0.258) * 0.24) / 0.082
                d2 = dl * dl + dt * dt
                if d2 < 2.2:
                    sw = math.exp(-d2 * 1.85)
                    socket_w = max(socket_w, sw)
                    dr -= 0.082 * sw

            # C. Bold Chiseled Granite Nose (sharp flat-faceted bridge + craggy flared nostrils!)
            if -0.14 < lat < 0.26 and alon < 0.24:
                n_bridge = math.exp(-(alon / 0.078) ** 2) * math.exp(-((lat - 0.06) / 0.14) ** 2)
                n_tip = math.exp(-(alon / 0.098) ** 2) * math.exp(-((lat + 0.055) / 0.062) ** 2)
                n_nostril = (
                    math.exp(-((alon - 0.082) / 0.042) ** 2)
                    * math.exp(-((lat + 0.075) / 0.038) ** 2)
                )
                nose_w = max(n_bridge, n_tip)
                dr += 0.052 * n_bridge + 0.064 * n_tip + 0.028 * n_nostril

            # D. Sharp Faceted Angular Cheekbone Cliffs + Deep Hollowed Cheek Valleys
            ck_w = math.exp(-((alon - 0.45) / 0.15) ** 2) * math.exp(-((lat - 0.01) / 0.10) ** 2)
            dr += 0.054 * ck_w
            ck_hol = math.exp(-((alon - 0.41) / 0.13) ** 2) * math.exp(-((lat + 0.15) / 0.09) ** 2)
            dr -= 0.024 * ck_hol

            # E. Heavy Mustache Ridge Shelf + Deep Roaring Planetary Chasm Mouth!
            m_shelf = math.exp(-(alon / 0.34) ** 2) * math.exp(-((lat + 0.160) / 0.052) ** 2)
            dr += 0.036 * m_shelf

            ml = lon / 0.245
            mt = (lat + 0.290 + 0.024 * (alon / 0.25) ** 2) / 0.088
            md2 = ml * ml + mt * mt
            if md2 < 2.2:
                mw = math.exp(-md2 * 2.1)
                mouth_w = mw
                dr -= 0.088 * mw

            # F. Strong Craggy Chin Pedestal beneath the roar chasm
            chin_w = math.exp(-(alon / 0.30) ** 2) * math.exp(-((lat + 0.44) / 0.11) ** 2)
            dr += 0.038 * chin_w

        r_final = radius + dr
        v.co = center + u * r_final
        v_meta.append((u, lon, lat, face_w, socket_w, mouth_w, brow_w, nose_w, fissure_w, crater_bowl_w, dr))

    # Flat-faceted rocky micro-detail look on non-face terrain? Keep smooth with crisp rocky vertex contrast!
    obj = _make_bmesh_obj("EgoPlanetSphere", bm, mat_planet_vc, smooth=False)

    # Rich weathered planetary crimson-terracotta & volcanic purple-slate geological coloring!
    c_skin_hi   = hex_to_srgb("#d47958")  # sunlit ochre-sandstone cliff peaks & cheekbones
    c_skin_base = hex_to_srgb("#a8493a")  # iconic weathered crimson-terracotta Ego stone
    c_skin_sh   = hex_to_srgb("#5c212b")  # deep carved volcanic shadow recesses
    c_rock_mid  = hex_to_srgb("#7e3d42")  # rugged terracotta-plum planetary crust
    c_rock_dk   = hex_to_srgb("#3a1e2e")  # deep basalt crater floors & cliff valleys
    c_beard_bed = hex_to_srgb("#221530")  # deep slate-violet beard shadow bed
    c_magma_v   = hex_to_srgb("#a855f7")  # glowing magma-violet tectonic canyon walls
    c_magma_g   = hex_to_srgb("#fde047")  # molten golden core fissure line
    c_maw_dk    = hex_to_srgb("#1c0726")  # abyssal roaring chasm cavity

    me = obj.data
    col_attr = me.color_attributes.get("Col") or me.color_attributes.new(
        name="Col", type='BYTE_COLOR', domain='CORNER'
    )
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            u, lon, lat, face_w, socket_w, mouth_w, brow_w, nose_w, fissure_w, crater_bowl_w, dr = v_meta[vi]
            alon = abs(lon)

            r = c_rock_mid[0] * (1.0 - face_w) + c_skin_base[0] * face_w
            g = c_rock_mid[1] * (1.0 - face_w) + c_skin_base[1] * face_w
            b = c_rock_mid[2] * (1.0 - face_w) + c_skin_base[2] * face_w

            # Sharp stone strata & ridge peak highlights
            peak_w = max(0.0, min(1.0, (dr - 0.008) / 0.048))
            r = r * (1.0 - 0.48 * peak_w) + c_skin_hi[0] * (0.48 * peak_w)
            g = g * (1.0 - 0.48 * peak_w) + c_skin_hi[1] * (0.48 * peak_w)
            b = b * (1.0 - 0.48 * peak_w) + c_skin_hi[2] * (0.48 * peak_w)

            # Deep volcanic shadow in valleys & crater bowls
            val_w = max(crater_bowl_w * 0.85, max(0.0, min(1.0, (-dr - 0.005) / 0.030)) * (1.0 - 0.55 * face_w))
            r = r * (1.0 - val_w) + c_rock_dk[0] * val_w
            g = g * (1.0 - val_w) + c_rock_dk[1] * val_w
            b = b * (1.0 - val_w) + c_rock_dk[2] * val_w

            # Abyssal shadowed orbital eye-caves so blazing golden eyes leap off the face!
            if socket_w > 0.04:
                sw = min(1.0, socket_w * 1.40)
                r = r * (1.0 - sw) + c_maw_dk[0] * sw
                g = g * (1.0 - sw) + c_maw_dk[1] * sw
                b = b * (1.0 - sw) + c_maw_dk[2] * sw

            # Dark basalt shadow bed beneath the sculpted beard & crown hairline
            if u.y < -0.05 and lat < -0.14 and alon < 0.82:
                bw_bed = max(0.0, min(1.0, (-lat - 0.14) / 0.16)) * max(0.0, min(1.0, (0.82 - alon) / 0.22))
                bw_bed *= (1.0 - min(1.0, mouth_w * 1.6))
                r = r * (1.0 - 0.78 * bw_bed) + c_beard_bed[0] * (0.78 * bw_bed)
                g = g * (1.0 - 0.78 * bw_bed) + c_beard_bed[1] * (0.78 * bw_bed)
                b = b * (1.0 - 0.78 * bw_bed) + c_beard_bed[2] * (0.78 * bw_bed)

            if mouth_w > 0.08:
                mw = min(1.0, mouth_w * 1.45)
                r = r * (1.0 - mw) + c_maw_dk[0] * mw
                g = g * (1.0 - mw) + c_maw_dk[1] * mw
                b = b * (1.0 - mw) + c_maw_dk[2] * mw

            # Sharp continuous glowing magma-violet tectonic canyon rifts!
            if fissure_w > 0.18:
                fw = min(1.0, (fissure_w - 0.18) / 0.42)
                if fissure_w > 0.74:
                    r = r * (1.0 - fw) + c_magma_g[0] * fw
                    g = g * (1.0 - fw) + c_magma_g[1] * fw
                    b = b * (1.0 - fw) + c_magma_g[2] * fw
                else:
                    r = r * (1.0 - fw) + c_magma_v[0] * fw
                    g = g * (1.0 - fw) + c_magma_v[1] * fw
                    b = b * (1.0 - fw) + c_magma_v[2] * fw

            col_attr.data[li].color = (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)

    return obj


def _ego_surf_pt(center, radius, lon, lat, r_off=0.0):
    """Exact point on Ego's spherical surface at front-centered (lon, lat) + radial offset!"""
    cl = math.cos(lat)
    u = Vector((math.sin(lon) * cl, -math.cos(lon) * cl, math.sin(lat)))
    return center + u * (radius + r_off), u


def _add_angular_rock_ridge(bm, pts, widths, heights, up_ref=None):
    """Loft a sharp angular 6-sided chiseled mountain-cliff ridge along 3D points (NOT a round tube!)."""
    n = len(pts)
    if n < 2:
        return
    rings = []
    # Sharp chiseled basalt cliff cross-section: flat wide base, stepped rock flanks, sharp ridge crest!
    prof = [
        (-1.00, -0.45),
        (-0.78,  0.32),
        ( 0.00,  1.00),
        ( 0.78,  0.32),
        ( 1.00, -0.45),
        ( 0.00, -0.78),
    ]
    for i, (pt, w, h) in enumerate(zip(pts, widths, heights)):
        if i == 0:
            td = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            td = (pts[-1] - pts[-2]).normalized()
        else:
            td = (pts[i + 1] - pts[i - 1]).normalized()
        out_v = up_ref(pt) if callable(up_ref) else Vector((0.0, -1.0, 0.0))
        out_n = (out_v - td * out_v.dot(td))
        if out_n.length < 1e-4:
            out_n = Vector((0.0, -1.0, 0.0))
        out_n.normalize()
        side_n = td.cross(out_n).normalized()
        rings.append([bm.verts.new(pt + side_n * (px * w) + out_n * (py * h)) for px, py in prof])
    for ri in range(n - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(len(prof)):
            nk = (k + 1) % len(prof)
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def _build_ego_face_features(center, radius, mat_beard_vc, mat_rock_brow, mat_eye_glow, mat_eye_rim, mat_mouth_glow, mat_tect_glow):
    """Build Ego's monumental Mount-Rushmore / Jack-Kirby carved stone facial features:
      - Fierce blazing slanted angular-almond golden-amber eyes deep inside dark cliff sockets
      - ONE cohesive Voxel-Remeshed + Faceted volcanic basalt mountain-range beard, sweeping stone
        mustache, furrowed cliff-brows & swept rocky crown-mane (ZERO parallel sausage tubes!)
      - Glowing molten cosmic-roar chasm mouth & continuous glowing tectonic magma veins!"""
    objs = []
    rad_out = lambda p: (p - center).normalized()

    # 1. FIERCE BLAZING ANGULAR-ALMOND GOLDEN-AMBER EYES (No puffy clay-worm lids!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        eye_p, eye_u = _ego_surf_pt(center, radius, sgn * 0.258, 0.142, r_off=-0.018)
        q_eye = Vector((0.0, -1.0, 0.0)).rotation_difference(eye_u).to_matrix()
        # Fierce slanted cosmic scowl angle!
        eye_rot = q_eye @ rot_deg(0, -sgn * 18, 0)

        # Build sharp faceted almond/diamond glowing cosmic eye core (`Eye` in name for Close-Up framing!)
        bm_e = bmesh.new()
        bmesh.ops.create_icosphere(bm_e, subdivisions=2, radius=1.0)
        for v in bm_e.verts:
            vx, vy, vz = v.co.x, v.co.y, v.co.z
            # Pinch outer/inner corners horizontally into fierce glowing comic-god almond eye!
            taper_z = max(0.18, 1.0 - 0.72 * (vx * vx))
            v.co = eye_p + eye_u * 0.014 + (eye_rot @ Vector((vx * 0.068, vy * 0.024, vz * 0.032 * taper_z)))
        objs.append(_make_bmesh_obj(f"EgoEye_{side}", bm_e, mat_eye_glow, smooth=True))

        # Fiery amber outer flare rim tucked cleanly inside orbital cave
        bm_er = bmesh.new()
        bmesh.ops.create_icosphere(bm_er, subdivisions=2, radius=1.0)
        for v in bm_er.verts:
            vx, vy, vz = v.co.x, v.co.y, v.co.z
            taper_z = max(0.22, 1.0 - 0.65 * (vx * vx))
            v.co = eye_p + eye_u * 0.002 + (eye_rot @ Vector((vx * 0.082, vy * 0.022, vz * 0.042 * taper_z)))
        objs.append(_make_bmesh_obj(f"EgoEyeRim_{side}", bm_er, mat_eye_rim, smooth=True))

        # Subtle recessed sculpted upper rocky eyelid lip (curved flush inside orbital cave, NO blocky bar!)
        bm_cl = bmesh.new()
        lid_pts = _catmull_rom([
            _ego_surf_pt(center, radius, sgn * 0.145, 0.172, 0.018)[0],
            _ego_surf_pt(center, radius, sgn * 0.258, 0.194, 0.028)[0],
            _ego_surf_pt(center, radius, sgn * 0.382, 0.196, 0.020)[0],
        ], 3)
        _add_angular_rock_ridge(bm_cl, lid_pts, _interp_list([0.012, 0.018, 0.010], len(lid_pts)), _interp_list([0.010, 0.016, 0.008], len(lid_pts)), rad_out)
        objs.append(_make_bmesh_obj(f"EgoBrowCliff_{side}", bm_cl, mat_rock_brow, smooth=False))

    # 2. FIERCE ROARING COSMIC MOUTH CHASM (Deep Violet Maw + Blazing Recessed Molten-Amber Core!)
    mouth_c, mouth_u = _ego_surf_pt(center, radius, 0.0, -0.295, r_off=-0.044)
    q_m = Vector((0.0, -1.0, 0.0)).rotation_difference(mouth_u).to_matrix()
    objs.append(add_sphere_part(
        "EgoMouthOuterMaw", mouth_c, 0.072, mat_mouth_glow,
        segs=16, rings=10, scale_vec=(1.38, 0.36, 0.72), rot_mat=q_m,
    ))
    objs.append(add_sphere_part(
        "EgoMouthCoreGlow", mouth_c + mouth_u * 0.008, 0.038, mat_eye_rim,
        segs=14, rings=8, scale_vec=(1.26, 0.32, 0.48), rot_mat=q_m,
    ))
    for ti in range(5):
        t_lon = (ti - 2.0) * 0.062
        tp, _ = _ego_surf_pt(center, radius, t_lon, -0.240, r_off=0.010)
        objs.append(add_faceted_box(
            f"EgoMouthFang_{ti}", tp, (0.017, 0.018, 0.025 if abs(ti - 2) == 1 else 0.018),
            q_m, mat_rock_brow, bevel=0.003,
        ))

    # 3. ONE COHESIVE VOXEL-REMESHED & FACETED VOLCANIC BASALT BEARD, MUSTACHE, BROWS & CROWN MANE!
    #    (ZERO parallel sausage-tubes — fuses into a chiseled Mount-Rushmore mountain-range beard!)
    bm_stone = bmesh.new()

    # A. Heavy Furrowed Volcanic-Basalt Brow Ridges
    for sgn in (-1.0, 1.0):
        bpts = _catmull_rom([
            _ego_surf_pt(center, radius, sgn * 0.055, 0.228, 0.055)[0],
            _ego_surf_pt(center, radius, sgn * 0.220, 0.286, 0.074)[0],
            _ego_surf_pt(center, radius, sgn * 0.425, 0.324, 0.070)[0],
            _ego_surf_pt(center, radius, sgn * 0.620, 0.285, 0.046)[0],
        ], 3)
        _add_angular_rock_ridge(
            bm_stone, bpts,
            _interp_list([0.032, 0.046, 0.042, 0.022], len(bpts)),
            _interp_list([0.028, 0.044, 0.038, 0.018], len(bpts)),
            rad_out,
        )

    # B. Thick Sweeping Sculpted Stone Mustache Arches Framing the Cosmic Roar!
    for sgn in (-1.0, 1.0):
        m_hi = _catmull_rom([
            _ego_surf_pt(center, radius, sgn * 0.000, -0.132, 0.056)[0],
            _ego_surf_pt(center, radius, sgn * 0.145, -0.150, 0.068)[0],
            _ego_surf_pt(center, radius, sgn * 0.315, -0.214, 0.068)[0],
            _ego_surf_pt(center, radius, sgn * 0.465, -0.345, 0.062)[0],
            _ego_surf_pt(center, radius, sgn * 0.545, -0.495, 0.046)[0],
        ], 3)
        _add_angular_rock_ridge(
            bm_stone, m_hi,
            _interp_list([0.044, 0.058, 0.060, 0.052, 0.030], len(m_hi)),
            _interp_list([0.038, 0.050, 0.050, 0.044, 0.026], len(m_hi)),
            rad_out,
        )
        m_lo = _catmull_rom([
            _ego_surf_pt(center, radius, sgn * 0.110, -0.188, 0.048)[0],
            _ego_surf_pt(center, radius, sgn * 0.275, -0.248, 0.058)[0],
            _ego_surf_pt(center, radius, sgn * 0.405, -0.375, 0.058)[0],
            _ego_surf_pt(center, radius, sgn * 0.445, -0.530, 0.044)[0],
        ], 3)
        _add_angular_rock_ridge(
            bm_stone, m_lo,
            _interp_list([0.036, 0.048, 0.052, 0.034], len(m_lo)),
            _interp_list([0.030, 0.042, 0.044, 0.028], len(m_lo)),
            rad_out,
        )

    # C. Cohesive Overlapping Volcanic Cliff-Mass Beard Cascading Down the Lower Front Face!
    #    Dense overlapping wide angular strata so Voxel Remesh welds them into ONE unified carved mountain beard!
    beard_waves = [
        # (slon, slat, elon, elat, w_top, w_mid, w_tip, lift_off, z_drop)
        ( 0.00, -0.375,  0.00, -1.04, 0.088, 0.105, 0.036, 0.068, -0.055),
        ( 0.14, -0.375,  0.14, -0.98, 0.082, 0.095, 0.034, 0.062, -0.046),
        (-0.14, -0.375, -0.14, -0.98, 0.082, 0.095, 0.034, 0.062, -0.046),
        ( 0.28, -0.340,  0.29, -0.90, 0.078, 0.088, 0.032, 0.058, -0.038),
        (-0.28, -0.340, -0.29, -0.90, 0.078, 0.088, 0.032, 0.058, -0.038),
        ( 0.42, -0.260,  0.44, -0.80, 0.074, 0.082, 0.030, 0.054, -0.030),
        (-0.42, -0.260, -0.44, -0.80, 0.074, 0.082, 0.030, 0.054, -0.030),
        ( 0.55, -0.140,  0.60, -0.68, 0.070, 0.076, 0.028, 0.046, -0.022),
        (-0.55, -0.140, -0.60, -0.68, 0.070, 0.076, 0.028, 0.046, -0.022),
        ( 0.67,  0.040,  0.72, -0.52, 0.064, 0.068, 0.026, 0.040, -0.014),
        (-0.67,  0.040, -0.72, -0.52, 0.064, 0.068, 0.026, 0.040, -0.014),
        ( 0.74,  0.230,  0.80, -0.30, 0.058, 0.062, 0.024, 0.034, -0.008),
        (-0.74,  0.230, -0.80, -0.30, 0.058, 0.062, 0.024, 0.034, -0.008),
    ]
    for slon, slat, elon, elat, wt, wm, wtip, roff, zdrop in beard_waves:
        p0 = _ego_surf_pt(center, radius, slon, slat, roff * 0.55)[0]
        p1 = _ego_surf_pt(center, radius, slon * 0.65 + elon * 0.35, slat * 0.65 + elat * 0.35, roff * 1.08)[0]
        p2 = _ego_surf_pt(center, radius, slon * 0.25 + elon * 0.75, slat * 0.25 + elat * 0.75, roff * 1.18)[0] + Vector((0, -0.016, zdrop * 0.45))
        p3 = _ego_surf_pt(center, radius, elon, elat, roff * 0.85)[0] + Vector((0, -0.028 * (1.0 - 0.6 * abs(slon)), zdrop))
        pts = _catmull_rom([p0, p1, p2, p3], samples_per_seg=3)
        ws = _interp_list([wt, wm, wm * 0.82, wtip], len(pts))
        hs = _interp_list([wt * 0.65, wm * 0.72, wm * 0.65, wtip * 0.70], len(pts))
        _add_angular_rock_ridge(bm_stone, pts, ws, hs, rad_out)

    # D. Sweeping Cohesive Volcanic Mountain-Crest Crown Hair (NO parallel forehead hot-dogs!)
    #    Forms a dramatic widow's-peak mountain ridge sweeping backward over his rocky temples & crown!
    crown_waves = [
        ( 0.00, 0.54,  0.00, 1.12, 0.095, 0.110, 0.040, 0.054),
        ( 0.20, 0.56,  0.28, 1.06, 0.090, 0.102, 0.038, 0.050),
        (-0.20, 0.56, -0.28, 1.06, 0.090, 0.102, 0.038, 0.050),
        ( 0.42, 0.48,  0.56, 0.94, 0.086, 0.094, 0.036, 0.046),
        (-0.42, 0.48, -0.56, 0.94, 0.086, 0.094, 0.036, 0.046),
        ( 0.62, 0.36,  0.80, 0.74, 0.078, 0.084, 0.032, 0.042),
        (-0.62, 0.36, -0.80, 0.74, 0.078, 0.084, 0.032, 0.042),
    ]
    for slon, slat, elon, elat, wt, wm, wtip, roff in crown_waves:
        p0 = _ego_surf_pt(center, radius, slon, slat, roff * 0.45)[0]
        p1 = _ego_surf_pt(center, radius, slon * 0.55 + elon * 0.45, slat * 0.55 + elat * 0.45, roff * 1.12)[0]
        p2 = _ego_surf_pt(center, radius, elon, elat, roff * 0.65)[0]
        pts = _catmull_rom([p0, p1, p2], samples_per_seg=3)
        ws = _interp_list([wt, wm, wtip], len(pts))
        hs = _interp_list([wt * 0.55, wm * 0.68, wtip * 0.55], len(pts))
        _add_angular_rock_ridge(bm_stone, pts, ws, hs, rad_out)

    beard_obj = _make_bmesh_obj("EgoBasaltBeardMane", bm_stone, mat_beard_vc, smooth=False)
    # Fuse cleanly via Voxel Remesh -> Gentle Smooth -> Chiseled Rock Cliff Displacement -> Crisp Faceted Decimate!
    rm = beard_obj.modifiers.new("BeardRemesh", 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = 0.0125
    rm.use_smooth_shade = False
    sm = beard_obj.modifiers.new("BeardSmooth", 'SMOOTH')
    sm.factor = 0.48
    sm.iterations = 3
    dc = beard_obj.modifiers.new("BeardDecimate", 'DECIMATE')
    dc.ratio = 0.36
    apply_modifiers(beard_obj)

    # Carve crisp angular volcanic basalt flow-grooves & cliff ridges into the unified remeshed beard/mane!
    for v in beard_obj.data.vertices:
        rel = v.co - center
        u = rel.normalized()
        lon = math.atan2(u.x, -u.y)
        lat = math.asin(max(-1.0, min(1.0, u.z)))
        # Flowing vertical/radial carved stone beard strata grooves!
        groove = math.sin(lon * 26.0 + math.sin(lat * 9.0) * 1.4)
        strata = math.cos(lat * 34.0 + lon * 7.0)
        crag = 0.0085 * groove + 0.0045 * strata
        v.co += u * crag
    beard_obj.data.update()
    for p in beard_obj.data.polygons:
        p.use_smooth = False

    # Paint deep volcanic purple-slate basalt vertex colors (dark crevices -> bright violet-slate ridge crests!)
    c_b_dk  = hex_to_srgb("#191026")
    c_b_mid = hex_to_srgb("#2f2042")
    c_b_hi  = hex_to_srgb("#553d75")

    def _paint_basalt_beard(co, norm):
        rel = co - center
        u = rel.normalized()
        lon = math.atan2(u.x, -u.y)
        lat = math.asin(max(-1.0, min(1.0, u.z)))
        # Highlight raised radial rock crests and sunlit upper planes; darken recessed beard grooves!
        crest = 0.5 + 0.5 * math.sin(lon * 26.0 + math.sin(lat * 9.0) * 1.4)
        up_l = max(0.0, min(1.0, 0.5 + 0.5 * norm.z))
        # Subtle brighter slate sheen on mustache & outer ridges so mustache reads cleanly over beard!
        must_hi = 0.32 if (-0.28 < lat < -0.10 and abs(lon) < 0.48) else 0.0
        w_hi = max(0.0, min(1.0, crest * 0.65 + up_l * 0.25 + must_hi))
        if w_hi < 0.45:
            t = w_hi / 0.45
            return (
                c_b_dk[0] * (1.0 - t) + c_b_mid[0] * t,
                c_b_dk[1] * (1.0 - t) + c_b_mid[1] * t,
                c_b_dk[2] * (1.0 - t) + c_b_mid[2] * t,
            )
        t = (w_hi - 0.45) / 0.55
        return (
            c_b_mid[0] * (1.0 - t) + c_b_hi[0] * t,
            c_b_mid[1] * (1.0 - t) + c_b_hi[1] * t,
            c_b_mid[2] * (1.0 - t) + c_b_hi[2] * t,
        )

    _paint_mesh_vcol(beard_obj, _paint_basalt_beard)
    objs.append(beard_obj)

    return objs


def _build_ego_orbital_ring(center, mat_ast_a, mat_ast_b, mat_ast_c, mat_nebula_tr, mat_gold_tr):
    """Build Ego's dramatic UNOBSTRUCTED Saturn-style tilted orbiting ring (sweeping LOW under
    his beard in front so his entire bearded face is 100% clear, and rising HIGH behind his crown!)
    with 16 sculpted craggy mini-asteroids + swirling translucent violet-magenta cosmic nebula ribbon!"""
    objs = []
    # Pitch +28 deg around +X lowers front (-Y) cleanly BELOW mouth/chin & raises back (+Y) ABOVE crown!
    ring_c = center + Vector((0.0, 0.0, -0.055))
    ring_rot = rot_deg(28.0, -14.0, 0.0)

    # 1. Translucent Swirling Violet-Magenta Cosmic Nebula Ribbon + Golden Stardust Accent Arc!
    objs.append(_build_torus_ribbon(
        "EgoNebulaRibbonOuter", ring_c, 0.625, 0.088, 0.011, ring_rot, mat_nebula_tr,
        segs=48, arc_frac=1.0, wave_amp=0.016, wave_freq=4.0,
    ))
    objs.append(_build_torus_ribbon(
        "EgoNebulaRibbonInner", ring_c, 0.578, 0.038, 0.008, ring_rot @ rot_deg(2.5, -2.0, 0.0), mat_gold_tr,
        segs=44, arc_frac=0.84, start_ang=0.55, wave_amp=0.011, wave_freq=3.0, taper_ends=True,
    ))

    # 2. 16 Sculpted Irregular Faceted Rocky Mini-Asteroids Orbiting Cleanly Around Ego!
    bm_a, bm_b, bm_c = bmesh.new(), bmesh.new(), bmesh.new()
    bms = (bm_a, bm_b, bm_c)

    n_ast = 16
    for idx in range(n_ast):
        ang = idx * (2.0 * math.pi / n_ast) + 0.14 * math.sin(idx * 2.3)
        rr = 0.585 + 0.062 * (0.5 + 0.5 * math.sin(idx * 3.1 + 0.6))
        z_jit = 0.024 * math.cos(idx * 2.7 - 0.4)
        loc_p = Vector((math.cos(ang) * rr, math.sin(ang) * rr, z_jit))
        world_p = ring_c + (ring_rot @ loc_p)

        is_front_band = (math.sin(ang) < -0.62)
        base_r = (0.026 if is_front_band else 0.042) + 0.022 * ((idx * 5) % 4) / 3.0
        target_bm = bms[idx % 3]
        ret = bmesh.ops.create_icosphere(target_bm, subdivisions=2, radius=1.0)
        sx = base_r * (0.85 + 0.45 * ((idx * 3) % 3) / 2.0)
        sy = base_r * (0.78 + 0.40 * ((idx * 7) % 3) / 2.0)
        sz = base_r * (0.70 + 0.36 * ((idx * 11) % 3) / 2.0)
        rot_a = rot_deg(idx * 37.0, idx * 53.0, idx * 29.0).to_4x4()
        for v in ret["verts"]:
            vx, vy, vz = v.co.x, v.co.y, v.co.z
            crag = 1.0 + 0.30 * math.sin(vx * 5.2 + idx * 1.7) * math.cos(vy * 4.9 - idx) * math.sin(vz * 5.5 + idx * 0.8)
            p_loc = Vector((vx * sx * crag, vy * sy * crag, vz * sz * crag))
            v.co = world_p + (rot_a @ p_loc)

    objs.append(_make_bmesh_obj("EgoAsteroidsOchre",  bm_a, mat_ast_a, smooth=False))
    objs.append(_make_bmesh_obj("EgoAsteroidsBasalt", bm_b, mat_ast_b, smooth=False))
    objs.append(_make_bmesh_obj("EgoAsteroidsSlate",  bm_c, mat_ast_c, smooth=False))
    return objs


def _build_ego_vortex_pedestal(planet_c, planet_r, plinth_h, mat_vortex_tr, mat_tendril_v, mat_tendril_g, mat_shard):
    """Build a sleek, dramatic, pinched hourglass gravity-vortex spire rising from the fractured
    space-rock plinth into Ego's lower pole (ZERO fat soup-can cylinder! Strictly r <= 0.24
    below z = 0.14 -> rLow <= 0.330, ZERO floating gaps!)."""
    objs = []
    z0 = plinth_h - 0.010
    z1 = planet_c.z - planet_r + 0.075  # Embeds ~7.5cm cleanly inside Ego's bottom pole!

    # 1. Pinched Sculpted Translucent Cosmic Gravity-Vortex Spire (r=0.072 narrow kinetic waist!)
    bm_v = bmesh.new()
    n_st = 18
    segs = 22
    rings = []
    for i in range(n_st):
        t = i / float(n_st - 1)
        pz = z0 + (z1 - z0) * t
        # Sleek pinched cosmic tornado silhouette: 0.19 base -> 0.072 tight waist -> 0.23 flared cradle!
        waist = 0.072
        rad = waist + 0.125 * ((1.0 - t) ** 2.6) + 0.165 * (t ** 2.4)
        if pz < 0.14:
            rad = min(rad, 0.215)
        tw = t * math.pi * 3.0
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            flute = 1.0 + 0.18 * math.sin(a * 5.0 - tw)
            ring.append(bm_v.verts.new(Vector((math.cos(a) * rad * flute, math.sin(a) * rad * flute, pz))))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        ra, rb = rings[ri], rings[ri + 1]
        for k in range(segs):
            nk = (k + 1) % segs
            bm_v.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_v.faces.new(list(reversed(rings[0])))
    bm_v.faces.new(rings[-1])
    objs.append(_make_bmesh_obj("EgoVortexColumn", bm_v, mat_vortex_tr, smooth=True))

    # 2. Inner Blazing Emissive Energy Core Filament (gives luminous cosmic depth inside the funnel!)
    core_pts = [Vector((0.014 * math.sin(i * 1.1), 0.014 * math.cos(i * 1.1), z0 + (z1 - z0) * i / 7.0)) for i in range(8)]
    objs.append(_build_spline_tube(
        "EgoVortexCoreBeam", core_pts,
        [0.048, 0.032, 0.024, 0.022, 0.026, 0.036, 0.052, 0.068],
        mat_tendril_v, segs=10, samples_per_seg=2,
    ))

    # 3. 3 Sharp Sweeping Tapered Cosmic Energy Ribbons Spiraling Upward Into Ego's Crust!
    bm_shards = bmesh.new()
    for ti in range(3):
        ang0 = ti * (2.0 * math.pi / 3.0) + 0.45
        t_pts = []
        t_rads = []
        for s in range(10):
            u = s / 9.0
            pz = z0 + (z1 - z0 + 0.045) * u
            ang = ang0 + u * math.pi * 1.75
            base_r = 0.086 + 0.095 * ((1.0 - u) ** 2.1) + 0.172 * (u ** 2.2)
            if pz < 0.14:
                base_r = min(base_r, 0.185)
            pt = Vector((math.cos(ang) * base_r, math.sin(ang) * base_r, pz))
            t_pts.append(pt)
            # Sleek sharp ribbon thickness (NOT fat garden hose!)
            t_rads.append(0.0135 * (0.55 + 0.65 * math.sin(u * math.pi)) + 0.004 * (1.0 - u))

            # Anchor craggy shattered basalt debris chunks directly onto the ascending energy ribbons!
            if s in (3, 6):
                ret = bmesh.ops.create_icosphere(bm_shards, subdivisions=1, radius=1.0)
                sr = 0.026 if s == 3 else 0.032
                rm_s = rot_deg(ti * 45 + s * 31, ti * 67, s * 42).to_4x4()
                for v in ret["verts"]:
                    v.co = pt + (rm_s @ Vector((v.co.x * sr * 1.2, v.co.y * sr * 0.85, v.co.z * sr * 0.95)))

        t_mat = mat_tendril_g if (ti == 0) else mat_tendril_v
        objs.append(_build_spline_tube(
            f"EgoVortexTendril_{ti}", t_pts, t_rads, t_mat,
            segs=7, samples_per_seg=2, aspect=(1.65, 0.52), taper_tip=False,
        ))

    objs.append(_make_bmesh_obj("EgoVortexShards", bm_shards, mat_shard, smooth=False))

    # 4. Crisp Translucent Energy Ripple Ring Near the Pinched Waist (z = 0.235)
    objs.append(_build_torus_ribbon(
        "EgoVortexShockRing", Vector((0.0, 0.0, 0.235)), 0.132, 0.018, 0.007,
        rot_deg(12, -10, 0), mat_tendril_g, segs=30, wave_amp=0.007,
    ))
    return objs


def build_villain_ego(models_dir, mobile_dir, audit_dir=None):
    clear_scene()
    objs = []

    planet_c = Vector((0.0, 0.0, 0.905))
    planet_r = 0.432
    plinth_h = 0.054

    # Rich Collectible Matte-Satin Living-Stone + Glowing Cosmic Energy PBR Materials
    mat_planet_vc  = make_pbr_mat("EgoPlanetVCol",  "#a8493a", metallic=0.02, roughness=0.84, coat=0.0, specular=0.16, use_vertex_color=True, mobile_mat_type=0)
    mat_beard_vc   = make_pbr_mat("EgoBeardVCol",   "#2f2042", metallic=0.04, roughness=0.84, coat=0.0, specular=0.18, use_vertex_color=True, mobile_mat_type=0)
    mat_rock_brow  = make_pbr_mat("EgoBrowRock",    "#7c3130", metallic=0.02, roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_eye_glow   = make_pbr_mat("EgoEyeGold",     "#fde047", metallic=0.0,  roughness=0.10, coat=0.0, emission_hex="#fde047", emission_strength=4.8, mobile_mat_type=3)
    mat_eye_rim    = make_pbr_mat("EgoEyeAmber",    "#f59e0b", metallic=0.0,  roughness=0.14, coat=0.0, emission_hex="#f97316", emission_strength=3.0, mobile_mat_type=3)
    mat_mouth_glow = make_pbr_mat("EgoMouthGlow",   "#7e22ce", metallic=0.0,  roughness=0.18, coat=0.0, emission_hex="#9333ea", emission_strength=2.4, mobile_mat_type=3)
    mat_tect_glow  = make_pbr_mat("EgoTectGlow",    "#c084fc", metallic=0.0,  roughness=0.16, coat=0.0, emission_hex="#a855f7", emission_strength=3.0, mobile_mat_type=3)
    mat_vortex_tr  = make_pbr_mat("EgoVortexTrans", "#9333ea", metallic=0.0,  roughness=0.18, coat=0.0, emission_hex="#7e22ce", emission_strength=2.0, alpha=0.42, mobile_mat_type=4)
    mat_nebula_tr  = make_pbr_mat("EgoNebulaTrans", "#c026d3", metallic=0.0,  roughness=0.20, coat=0.0, emission_hex="#a855f7", emission_strength=1.9, alpha=0.36, mobile_mat_type=4)
    mat_gold_tr    = make_pbr_mat("EgoGoldDustTr",  "#facc15", metallic=0.0,  roughness=0.20, coat=0.0, emission_hex="#eab308", emission_strength=2.2, alpha=0.42, mobile_mat_type=4)
    mat_tendril_g  = make_pbr_mat("EgoTendrilGold", "#fbbf24", metallic=0.0,  roughness=0.16, coat=0.0, emission_hex="#f59e0b", emission_strength=3.0, mobile_mat_type=3)
    mat_ast_a      = make_pbr_mat("EgoAstOchre",    "#9a4d3c", metallic=0.02, roughness=0.86, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_ast_b      = make_pbr_mat("EgoAstBasalt",   "#342742", metallic=0.04, roughness=0.86, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_ast_c      = make_pbr_mat("EgoAstSlate",    "#5a485e", metallic=0.03, roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_space_base = make_pbr_mat("EgoPlinthBase",  "#181424", metallic=0.06, roughness=0.84, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_space_slab = make_pbr_mat("EgoPlinthSlab",  "#2c243d", metallic=0.08, roughness=0.80, coat=0.0, specular=0.18, mobile_mat_type=0)

    # 1. Sculpted Living Rocky Planet Sphere + Carved Colossal Bearded Face!
    objs.append(_sculpt_ego_planet_sphere(planet_c, planet_r, mat_planet_vc))

    # 2. Monumental Unified Volcanic-Basalt Beard/Mustache/Mane + Blazing Almond Eyes + Roar Chasm!
    objs.extend(_build_ego_face_features(
        planet_c, planet_r,
        mat_beard_vc, mat_rock_brow,
        mat_eye_glow, mat_eye_rim, mat_mouth_glow, mat_tect_glow,
    ))

    # 3. Dramatic Unobstructed Saturn-Style 16-Asteroid & Translucent Cosmic Nebula Ring!
    objs.extend(_build_ego_orbital_ring(
        planet_c, mat_ast_a, mat_ast_b, mat_ast_c, mat_nebula_tr, mat_gold_tr,
    ))

    # 4. Kinetic Pinched Hourglass Violet-Gold Gravity-Vortex Pedestal + Rising Rock Shards!
    objs.extend(_build_ego_vortex_pedestal(
        planet_c, planet_r, plinth_h, mat_vortex_tr, mat_tect_glow, mat_tendril_g, mat_ast_b,
    ))

    # 5. Fractured Dark-Space Asteroid Plinth (strictly rLow <= 0.330 < 0.344 -> fitScale === 1.000!)
    objs.extend(_build_fractured_cosmic_plinth(
        "EgoPlinth", 0.318, plinth_h, mat_space_base, mat_space_slab, mat_tect_glow, segs=16, seed=3.7,
    ))

    ground_scene_objects(objs, 0.0)
    _log_cosmic_stats("villain_ego", objs)
    export_hero_dual("villain_ego", objs, models_dir, mobile_dir, mobile_target_tris=2800)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_ego",
            os.path.join(models_dir, "villain_ego.glb"),
            os.path.join(audit_dir, "villain_ego_sheet.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main():
    models_dir = os.path.join(_ROOT, "public", "models")
    mobile_dir = os.path.join(_ROOT, "blender", "mobile_meshes")
    audit_dir  = os.path.join(_ROOT, "qa-artifacts", "studio_audit")

    only = None
    for arg in sys.argv:
        if arg.startswith("--only="):
            only = {x.strip() for x in arg.split("=", 1)[1].split(",") if x.strip()}

    tasks = [
        ("villain_celestial", build_villain_celestial),
        ("villain_galactus",  build_villain_galactus),
        ("villain_ego",       build_villain_ego),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 14] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 14] DONE!")


if __name__ == "__main__":
    main()
