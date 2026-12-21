"""
HERO-TABLETOP — Studio Heroes Group 3 (CAD Hard-Surface & Matte-Satin Production Rebuild, Blender 5.2.1):
  1. villain_doom    (Doctor Doom — Forged iron mask, deep matte emerald hood/cloak/skirt, satin steel armor)
  2. hero_ironman    (Iron Man Mark VII — CAD-sharp faceted hard-surface helmet & faceplate, satin metallic armor)
  3. villain_magneto (Magneto — Snug metallic helmet, unpinched stern neck, matte bodysuit/cape, bent I-beam spiral)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    StudioHero,
    add_sphere_part,
    build_flowing_cape,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Hard-Surface & Diorama Geometry Builders
# ---------------------------------------------------------------------------

def _add_diorama_disc(name, radius, height, mat, segs=24, z_base=0.0, bevel=0.008):
    return add_faceted_cylinder(
        name, Vector((0.0, 0.0, z_base + height * 0.5)),
        radius * 1.03, radius, height, None, mat, segs=segs, bevel=bevel, smooth=False,
    )


def _make_mesh_obj(name, bm, mat, smooth=True):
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


def _solidify_and_apply(obj, thickness, offset=1.0, subsurf=0, bevel_w=0.0, edge_split_deg=None, smooth=True):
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


def _build_armor_knee_cap(name, center, scale_xyz, mat):
    """Faceted hexagonal/pointed superhero knee poleyn / armor cap."""
    bm = bmesh.new()
    sx, sy, sz = scale_xyz
    n = 6
    ring_b = []
    ring_f = []
    for k in range(n):
        ang = math.radians(k * 60.0 + 30.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ring_b.append(bm.verts.new(center + Vector((ca * sx, sy * 0.45 + abs(ca) * sy * 0.35, sa * sz))))
        ring_f.append(bm.verts.new(center + Vector((ca * sx * 0.68, -sy * 0.42 + abs(ca) * sy * 0.14, sa * sz * 0.72))))
    tip = bm.verts.new(center + Vector((0.0, -sy * 0.68, 0.004 * sz)))
    for k in range(n):
        nk = (k + 1) % n
        bm.faces.new((ring_b[k], ring_b[nk], ring_f[nk], ring_f[k]))
        bm.faces.new((ring_f[k], ring_f[nk], tip))
    bm.faces.new(list(reversed(ring_b)))
    return _make_mesh_obj(name, bm, mat, smooth=False)


def _build_torus_ribbon(name, center, radius, band_w, band_t, rot_mat, mat, segs=36, arc_frac=1.0, wave_amp=0.0):
    """Sleek translucent magnetic or thruster energy ring / partial arc ribbon."""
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
        taper = 1.0
        if not closed:
            u = i / float(n)
            taper = math.sin(u * math.pi) ** 0.45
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
    return _make_mesh_obj(name, bm, mat, smooth=True)


def _add_bent_ibeam(name, curve_pts, width, height, flange_t, web_t, mat, twist_total_deg=0.0):
    """Extrude a TRUE 12-vertex structural steel I-Beam bent & twisted dynamically along a 3D curve!"""
    pts = [Vector(p) for p in curve_pts]
    if len(pts) < 2:
        return None
    hw = width * 0.5
    hh = height * 0.5
    wt = web_t * 0.5
    prof = [
        (-hw, -hh), ( hw, -hh), ( hw, -hh + flange_t), ( wt, -hh + flange_t),
        ( wt,  hh - flange_t), ( hw,  hh - flange_t), ( hw,  hh), (-hw,  hh),
        (-hw,  hh - flange_t), (-wt,  hh - flange_t), (-wt, -hh + flange_t), (-hw, -hh + flange_t),
    ]
    bm = bmesh.new()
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
        frac = i / max(1, len(pts) - 1)
        tw = math.radians(twist_total_deg * frac)
        ct, st = math.cos(tw), math.sin(tw)
        nx = n_vec * ct + b_vec * st
        by = -n_vec * st + b_vec * ct
        ring = [bm.verts.new(p + nx * px + by * py) for (px, py) in prof]
        rings.append(ring)

    m = len(prof)
    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for k in range(m):
            nk = (k + 1) % m
            bm.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return _make_mesh_obj(name, bm, mat, smooth=False)


def _build_draped_cloth_panel(name, top_pts, drop_len, bot_width_mult, out_dir, mat, mat_trim=None, folds=4, fold_amp=0.016, sway_vec=Vector((0, 0, 0)), thickness=0.010):
    """Build a lush, pleated hanging draped battle-skirt / tabard cloth panel with optional gold trim hem!"""
    u_segs = len(top_pts) - 1
    v_segs = 10
    top_mid = sum(top_pts, Vector()) / len(top_pts)
    bm = bmesh.new()
    grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        row = []
        w_scale = 1.0 + (bot_width_mult - 1.0) * (tv ** 0.85)
        for iu in range(u_segs + 1):
            tu = (iu / float(u_segs)) * 2.0 - 1.0
            base_top = top_pts[iu]
            pt = top_mid + (base_top - top_mid) * w_scale
            pt.z = base_top.z - drop_len * tv
            billow = out_dir * (0.032 * (tv ** 0.82) + 0.014 * math.sin(tv * math.pi))
            fold = out_dir * (math.sin(tu * math.pi * folds * 0.5) * fold_amp * (tv ** 0.90))
            hem_dip = Vector((0.0, 0.0, -0.014 * (1.0 - tu * tu) * (tv ** 1.5)))
            pt = pt + billow + fold + sway_vec * (tv ** 1.3) + hem_dip
            row.append(bm.verts.new(pt))
        grid.append(row)
    for iv in range(v_segs):
        for iu in range(u_segs):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
    obj = _make_mesh_obj(name, bm, mat, smooth=True)
    _solidify_and_apply(obj, thickness, offset=0.0)

    trim_obj = None
    if mat_trim is not None:
        bm_t = bmesh.new()
        t_grid = []
        for iv in (v_segs - 1, v_segs):
            tv = iv / float(v_segs)
            w_scale = 1.0 + (bot_width_mult - 1.0) * (tv ** 0.85)
            row = []
            for iu in range(u_segs + 1):
                tu = (iu / float(u_segs)) * 2.0 - 1.0
                base_top = top_pts[iu]
                pt = top_mid + (base_top - top_mid) * w_scale
                pt.z = base_top.z - drop_len * tv
                billow = out_dir * (0.032 * (tv ** 0.82) + 0.014 * math.sin(tv * math.pi) + 0.002)
                fold = out_dir * (math.sin(tu * math.pi * folds * 0.5) * fold_amp * (tv ** 0.90))
                hem_dip = Vector((0.0, 0.0, -0.014 * (1.0 - tu * tu) * (tv ** 1.5)))
                row.append(bm_t.verts.new(pt + billow + fold + sway_vec * (tv ** 1.3) + hem_dip))
            t_grid.append(row)
        for iu in range(u_segs):
            bm_t.faces.new((t_grid[0][iu], t_grid[0][iu + 1], t_grid[1][iu + 1], t_grid[1][iu]))
        trim_obj = _make_mesh_obj(f"{name}_GoldTrim", bm_t, mat_trim, smooth=True)
        _solidify_and_apply(trim_obj, thickness * 1.25, offset=0.0)
    return obj, trim_obj


# ===========================================================================
# 1. DOCTOR DOOM — FORGED IRON MASK, DEEP MATTE EMERALD HOOD & SHOULDER CAPE
# ===========================================================================

def _build_doom_iron_mask(hero, hb, mat_iron, mat_dark, mat_eye_glow, mat_rivet):
    """Build a crisp forged-steel hard-surface Doctor Doom iron faceplate
    (angular V-scowl brow ridge, chiseled steel nose & cheekbones, recessed dark eye sockets +
    blazing cyan slit eyes, projecting beveled trapezoidal lower muzzle with 3D dark-backed
    7-bar vertical mouth grille & perimeter rivets!)."""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    chin_z = hb["min_z"]
    crown_z = hb["max_z"]

    inner_c = Vector((0.0, hc.y + 0.012 * sc, hc.z - 0.006 * sc))
    inner = add_sphere_part(
        "DoomMaskInnerDark", inner_c, 1.0, mat_dark, segs=18, rings=12,
        scale_vec=(hw * 0.96, hd * 0.88, hh * 0.48),
    )
    hero.attach_rigid_to_bone(inner, "head")

    u_segs = 32
    v_segs = 26
    z_top = crown_z + 0.004 * sc
    z_bot = chin_z - 0.008 * sc
    eye_cx = 0.030 * sc
    eye_hw = 0.017 * sc
    eye_hh = 0.0072 * sc

    mouth_z_lo = chin_z + 0.022 * sc
    mouth_z_hi = chin_z + 0.062 * sc
    mouth_hw = 0.041 * sc

    def _mask_y(x, z, tu, tv):
        au = abs(tu)
        ang = tu * 1.56
        base_y = (front_y + 0.062 * sc) - math.cos(ang) * (0.068 * sc)
        if tv < 0.28:
            t_cr = (0.28 - tv) / 0.28
            base_y += (t_cr ** 1.65) * 0.048 * sc
        if au < 0.68 and 0.25 < tv < 0.92:
            base_y -= (1.0 - (au / 0.68) ** 2) * 0.005 * sc

        # Bold menacing V-scowl metallic brow ridge overhanging eyes!
        brow_z_curve = eye_z + (0.013 + 0.015 * min(1.0, au * 1.65)) * sc
        brow_w = math.exp(-((z - brow_z_curve) / (0.011 * sc)) ** 2) * max(0.0, 1.0 - au * 0.80)
        base_y -= brow_w * 0.019 * sc
        if z > eye_z + 0.016 * sc and au > 0.35:
            base_y += ((au - 0.35) / 0.65) ** 1.4 * 0.008 * sc

        # Sharp chiseled angular metallic nose bridge wedge (ZERO fleshy nostrils!)
        nose_z_mid = eye_z - 0.022 * sc
        if (eye_z - 0.045 * sc) < z < (eye_z + 0.014 * sc) and abs(x) < 0.021 * sc:
            nz_t = max(0.0, 1.0 - abs(z - nose_z_mid) / (0.030 * sc))
            nx_t = max(0.0, 1.0 - abs(x) / (0.019 * sc))
            base_y -= (nz_t ** 0.65) * (nx_t ** 1.25) * 0.018 * sc

        # High sculpted steel cheekbones & hollow angular cheek planes
        cheek_z = eye_z - 0.024 * sc
        if 0.24 < au < 0.84:
            cz_w = math.exp(-((z - cheek_z) / (0.018 * sc)) ** 2)
            cx_w = math.exp(-((au - 0.54) / 0.20) ** 2)
            base_y -= cz_w * cx_w * 0.011 * sc
        hollow_z = eye_z - 0.048 * sc
        if 0.34 < au < 0.80:
            hz_w = math.exp(-((z - hollow_z) / (0.016 * sc)) ** 2)
            hx_w = math.exp(-((au - 0.56) / 0.18) ** 2)
            base_y += hz_w * hx_w * 0.006 * sc

        # Projecting trapezoidal beveled lower jawplate!
        if z < eye_z - 0.042 * sc:
            t_muz = min(1.0, (eye_z - 0.042 * sc - z) / (0.028 * sc))
            t_chin = max(0.0, 1.0 - max(0.0, (chin_z + 0.006 * sc - z) / (0.018 * sc)))
            muz_x = max(0.0, 1.0 - (max(0.0, abs(x) - 0.030 * sc) / (0.040 * sc)) ** 1.8)
            base_y -= t_muz * t_chin * muz_x * 0.016 * sc

        for sgn_e in (-1.0, 1.0):
            slant_z = eye_z + (abs(x) - eye_cx) * 0.15
            ex_local = (x - sgn_e * eye_cx) / (eye_hw * 1.15)
            ez_local = (z - slant_z) / (eye_hh * 1.25)
            r_e = math.sqrt(ex_local * ex_local + ez_local * ez_local)
            if r_e < 1.35:
                rec = max(0.0, min(1.0, (1.35 - r_e) / 0.65))
                base_y += (rec * rec) * 0.014 * sc

        mx_n = abs(x) / mouth_hw
        mz_mid = (mouth_z_lo + mouth_z_hi) * 0.5
        mz_hh = (mouth_z_hi - mouth_z_lo) * 0.5
        mz_n = abs(z - mz_mid) / mz_hh
        m_box = max(mx_n, mz_n)
        if m_box < 1.18:
            rec_m = max(0.0, min(1.0, (1.18 - m_box) / 0.24))
            base_y += rec_m * 0.016 * sc

        if tv > 0.91:
            base_y += ((tv - 0.91) / 0.09) * 0.014 * sc
        return base_y

    bm = bmesh.new()
    grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        z = z_top + (z_bot - z_top) * tv
        if tv < 0.25:
            w_mult = 0.72 + 0.30 * math.sin((tv / 0.25) * math.pi * 0.5)
        elif tv < 0.56:
            w_mult = 1.02 + 0.04 * math.sin(((tv - 0.25) / 0.31) * math.pi)
        else:
            t_j = (tv - 0.56) / 0.44
            w_mult = 1.02 - 0.34 * (t_j ** 1.30)
        row = []
        for iu in range(u_segs + 1):
            tu = (iu / float(u_segs)) * 2.0 - 1.0
            x = tu * hw * 1.05 * w_mult
            y = _mask_y(x, z, tu, tv)
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    mask_obj = _make_mesh_obj("DoomIronMask", bm, mat_iron, smooth=True)
    _solidify_and_apply(mask_obj, 0.006 * sc, offset=1.0, edge_split_deg=34.0)
    hero.attach_rigid_to_bone(mask_obj, "head")

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        ex = sgn * eye_cx
        tu_e = ex / (hw * 1.05)
        tv_e = (eye_z - z_top) / (z_bot - z_top)
        ey_surf = _mask_y(ex, eye_z, tu_e, tv_e)
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"DoomEyeSocket_{side}",
                Vector((ex, ey_surf - 0.003 * sc, eye_z)),
                (eye_hw * 1.95, 0.012 * sc, eye_hh * 1.85),
                rot_deg(0, sgn * 9.0, -sgn * 16.0),
                mat_dark, bevel=0.002 * sc,
            ),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"DoomEyeSlit_{side}",
                Vector((ex, ey_surf - 0.0085 * sc, eye_z)),
                (eye_hw * 1.38, 0.006 * sc, eye_hh * 0.86),
                rot_deg(0, sgn * 9.0, -sgn * 16.0),
                mat_eye_glow, bevel=0.0012 * sc,
            ),
            "head",
        )

    mouth_z_c = (mouth_z_lo + mouth_z_hi) * 0.5
    mouth_h = (mouth_z_hi - mouth_z_lo)
    tv_m = (mouth_z_c - z_top) / (z_bot - z_top)
    my_center = _mask_y(0.0, mouth_z_c, 0.0, tv_m)

    hero.attach_rigid_to_bone(
        add_faceted_box(
            "DoomMouthDarkPlate",
            Vector((0.0, my_center - 0.004 * sc, mouth_z_c)),
            (mouth_hw * 2.02, 0.012 * sc, mouth_h * 1.00),
            None, mat_dark, bevel=0.0015 * sc,
        ),
        "head",
    )
    for z_rail, lbl in ((mouth_z_hi, "Top"), (mouth_z_lo, "Bot")):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"DoomMouthRail_{lbl}",
                Vector((0.0, my_center - 0.012 * sc, z_rail)),
                (mouth_hw * 2.04, 0.012 * sc, 0.0062 * sc),
                None, mat_iron, bevel=0.0015 * sc,
            ),
            "head",
        )
    n_bars = 7
    for bi in range(n_bars):
        u_bar = (bi / float(n_bars - 1)) * 2.0 - 1.0
        bx = u_bar * (mouth_hw * 0.86)
        by = (my_center - 0.0145 * sc) + (u_bar * u_bar) * 0.0075 * sc
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"DoomGrilleBar_{bi}",
                Vector((bx, by, mouth_z_c)),
                (0.0054 * sc, 0.011 * sc, mouth_h * 1.02),
                rot_deg(0, 0, -u_bar * 15.0),
                mat_iron, bevel=0.0012 * sc,
            ),
            "head",
        )

    rivet_specs = [
        (-0.044, eye_z + 0.036 * sc), (-0.022, eye_z + 0.040 * sc), (0.000, eye_z + 0.042 * sc),
        ( 0.022, eye_z + 0.040 * sc), ( 0.044, eye_z + 0.036 * sc),
        (-0.056, eye_z - 0.024 * sc), ( 0.056, eye_z - 0.024 * sc),
        (-0.044, chin_z + 0.020 * sc), ( 0.044, chin_z + 0.020 * sc),
    ]
    bm_r = bmesh.new()
    for rx_u, rz in rivet_specs:
        rx = rx_u * sc
        tu_r = max(-0.95, min(0.95, rx / (hw * 1.02)))
        tv_r = max(0.05, min(0.95, (rz - z_top) / (z_bot - z_top)))
        ry = _mask_y(rx, rz, tu_r, tv_r) - 0.006 * sc
        ret = bmesh.ops.create_uvsphere(bm_r, u_segments=8, v_segments=6, radius=0.0030 * sc)
        bmesh.ops.transform(bm_r, matrix=Matrix.Translation(Vector((rx, ry, rz))), verts=ret["verts"])
    hero.attach_rigid_to_bone(_make_mesh_obj("DoomMaskRivets", bm_r, mat_rivet, smooth=True), "head")


def _build_doom_medieval_hood(hero, hb, mat_green):
    """Deep draped medieval woven emerald cowl hood (100% closed at rear + continuous shoulder cowl mantle!)."""
    sc = hero.total_scale
    hw = hb["width"] * 0.5
    hh = hb["height"]
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    back_y = hb["max_y"]

    u_segs = 32
    v_segs = 15
    bm = bmesh.new()
    grid = []

    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        row = []
        for iu in range(u_segs + 1):
            tu = (iu / float(u_segs)) * 2.0 - 1.0
            au = abs(tu)
            arch_ang = tu * (math.pi * 0.88)
            sx = math.sin(arch_ang)
            cz = math.cos(arch_ang)

            brow_peak_z = 0.016 * sc * ((1.0 - min(1.0, au * 2.2)) ** 2) * (1.0 - tv * 0.65)
            brow_peak_fwd = -0.036 * sc * ((1.0 - min(1.0, au * 1.8)) ** 1.6) * ((1.0 - tv) ** 1.4)

            if tv < 0.14:
                lip_t = tv / 0.14
                rad_x = hw * (1.24 + 0.12 * math.sin(lip_t * math.pi * 0.5))
                rad_z = hh * (0.49 + 0.06 * math.sin(lip_t * math.pi * 0.5))
            else:
                back_t = (tv - 0.14) / 0.86
                gather = 1.0 - 0.88 * (back_t ** 2.6)
                rad_x = hw * 1.36 * gather
                rad_z = hh * (0.56 + 0.04 * math.sin(back_t * math.pi)) * (0.28 + 0.72 * gather)

            x = sx * rad_x
            if au > 0.72:
                chin_t = (au - 0.72) / 0.28
                x *= (1.0 - 0.22 * chin_t * (1.0 - tv * 0.5))

            z_center = eye_z + 0.002 * sc - 0.036 * sc * (tv ** 1.25)
            z = z_center + cz * rad_z + brow_peak_z
            if cz < 0.0:
                z -= abs(cz) * (0.044 * sc * (1.0 - 0.55 * (tv ** 2.0)))

            y_front = front_y - 0.026 * sc + 0.034 * sc * (au ** 1.6) + brow_peak_fwd
            y_back = back_y + 0.062 * sc
            lip_curl = 0.011 * sc * ((1.0 - min(1.0, tv / 0.10)) ** 2)
            y = y_front + (y_back - y_front) * (tv ** 0.88) + lip_curl

            fold_wave = (
                math.sin(tu * math.pi * 5.0 + tv * 2.0) * 0.0075 * sc
                + math.cos(tv * math.pi * 3.5) * 0.0048 * sc
            ) * (0.30 + 0.70 * math.sin(tv * math.pi)) * (0.25 + 0.75 * au)
            x += (1.0 if tu >= 0 else -1.0) * fold_wave * 0.72
            y += fold_wave * 0.42

            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    rear_c = sum((v.co for v in grid[-1]), Vector()) / len(grid[-1])
    rear_apex = bm.verts.new(rear_c + Vector((0.0, 0.014 * sc, -0.004 * sc)))
    for iu in range(u_segs):
        bm.faces.new((grid[-1][iu], grid[-1][iu + 1], rear_apex))

    hood_obj = _make_mesh_obj("DoomCowlHood", bm, mat_green, smooth=True)
    _solidify_and_apply(hood_obj, 0.014 * sc, offset=1.0)
    hero.attach_rigid_to_bone(hood_obj, "head")

    hero.extract_shell(
        "DoomHoodMantle",
        lambda rx, ry, rz, fs: (1.345 <= rz <= 1.480) and (abs(rx) < 0.192) and (fs in (1, 17, 22, 20, 21)) and not (ry < -0.065 and rz > 1.440),
        mat_green, offset=0.016, thickness=0.014, smooth_iters=4,
    )
    return hood_obj


def build_villain_doom(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.04,
        hand_styles={"L": "fist", "R": "claw"},
        expression={"style": "neutral", "brow": 0.0},
    )

    hb = hero.get_head_bounds()
    hs = hero.total_scale
    hero.shrink_head_for_helmet(amount=0.014, include_face=True, hide_eyes=True)

    c_steel   = hex_rgb01("#94a3b6")
    c_steel_d = hex_rgb01("#334155")
    c_steel_m = hex_rgb01("#64748b")
    c_green   = hex_rgb01("#14522f")
    c_dark    = hex_rgb01("#111720")

    def paint_doom(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_steel
        is_limb = np.isin(FS, [20, 21, 11, 12, 23, 24, 15, 16])
        joint_elbow = np.isin(FS, [20, 21, 11, 12]) & (np.abs(Z - 1.095) < 0.026)
        joint_knee = np.isin(FS, [23, 24, 15, 16]) & (np.abs(Z - 0.455) < 0.030)
        fine_seam = is_limb & (np.abs(np.sin(Z * 26.0)) > 0.985)
        rgb[joint_elbow | joint_knee] = c_steel_d
        rgb[fine_seam] = c_steel_m
        tunic = (Z > 0.80) & (Z < 1.38) & (np.abs(X) < 0.188) & (~np.isin(FS, [20, 21, 11, 12]))
        rgb[tunic] = c_green
        is_head = np.isin(FS, list(FS_HEAD_ALL)) | ((Z > 1.39) & (np.abs(X) < 0.10))
        rgb[is_head] = c_dark
        return rgb

    hero.paint_body_uv_texture("villain_doom", paint_doom, res=1024, roughness=0.30, metallic=0.80, coat=0.18, mobile_mat_type=1)

    # Calibrated Brushed Satin Steel vs Rich MATTE WOVEN Emerald Cloth (ZERO greasy plastic!)
    mat_steel      = make_pbr_mat("DoomSteel",     "#a4b2c4", metallic=0.90, roughness=0.28, coat=0.22, mobile_mat_type=1)
    mat_dark_steel = make_pbr_mat("DoomDarkSteel", "#283242", metallic=0.84, roughness=0.38, coat=0.14, mobile_mat_type=1)
    mat_mask_dark  = make_pbr_mat("DoomMaskVoid",  "#070a0f", metallic=0.04, roughness=0.90, coat=0.0,  mobile_mat_type=0)
    mat_green      = make_pbr_mat("DoomEmerald",   "#155933", metallic=0.00, roughness=0.84, coat=0.0,  sheen=0.06, mobile_mat_type=0)
    mat_gold       = make_pbr_mat("DoomGold",      "#dcb03d", metallic=0.90, roughness=0.26, coat=0.26, mobile_mat_type=1)
    mat_belt       = make_pbr_mat("DoomLeather",   "#5a3419", metallic=0.00, roughness=0.70, coat=0.0,  mobile_mat_type=0)
    mat_eye        = make_pbr_mat("DoomEyeGlow",   "#7ef9ff", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#5eeeff", emission_strength=4.5, mobile_mat_type=3)
    mat_blast_core = make_pbr_mat("DoomArcCore",   "#a7f3d0", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#4ade80", emission_strength=4.5, mobile_mat_type=3)
    mat_blast_bolt = make_pbr_mat("DoomArcBolt",   "#34d399", metallic=0.0,  roughness=0.14, coat=0.0,  emission_hex="#10b981", emission_strength=3.6, mobile_mat_type=3)
    mat_blast_aura = make_pbr_mat("DoomArcAura",   "#22c55e", metallic=0.0,  roughness=0.20, coat=0.0,  emission_hex="#10b981", emission_strength=2.0, alpha=0.40, mobile_mat_type=4)

    _build_doom_iron_mask(hero, hb, mat_steel, mat_mask_dark, mat_eye, mat_dark_steel)
    _build_doom_medieval_hood(hero, hb, mat_green)

    hero.build_fitted_boots(
        "DoomBoots", mat_steel, top_z=0.40, cuff_flare=0.012,
        sole_mat=mat_dark_steel, trim_mat=mat_dark_steel, trim_band=0.016, armor_style=True,
    )
    hero.extract_shell(
        "DoomPauldrons",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (rz > 1.245),
        mat_steel, offset=0.011, thickness=0.012, cuff_z_band=(1.245, 1.285), cuff_flare=0.008, smooth_iters=3,
    )
    hero.extract_shell(
        "DoomPauldronLame",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (1.205 <= rz <= 1.262),
        mat_steel, offset=0.008, thickness=0.009, cuff_z_band=(1.205, 1.235), cuff_flare=0.006, smooth_iters=2,
    )
    hero.extract_shell(
        "DoomElbows",
        lambda rx, ry, rz, fs: (fs in (11, 12, 20, 21)) and (1.062 <= rz <= 1.132),
        mat_steel, offset=0.009, thickness=0.010, smooth_iters=2,
    )
    hero.extract_shell(
        "DoomGauntlets",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 1.032),
        mat_steel, offset=0.006, thickness=0.009, cuff_z_band=(0.982, 1.032), cuff_flare=0.014, smooth_iters=2,
    )
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, sh_t, _ = hero.get_bone_rest_info(f"shin.{side}")
        knee_c = sh_h + Vector((sgn * 0.004 * hs, -0.048 * hs, 0.006 * hs))
        hero.attach_rigid_to_bone(
            _build_armor_knee_cap(f"DoomKnee_{side}", knee_c, (0.045 * hs, 0.034 * hs, 0.058 * hs), mat_steel),
            f"shin.{side}",
        )

    hero.extract_shell(
        "DoomTunic",
        lambda rx, ry, rz, fs: (0.915 <= rz <= 1.385) and (abs(rx) < 0.188) and (fs in (1, 18, 19)),
        mat_green, offset=0.008, thickness=0.010, smooth_iters=2,
    )
    hero.extract_shell(
        "DoomBelt",
        lambda rx, ry, rz, fs: (0.925 <= rz <= 0.992) and (abs(rx) < 0.205),
        mat_belt, offset=0.016, thickness=0.014, smooth_iters=2,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    bz = 0.958 * hs
    near_belt = [p.y for p in body_vs if abs(p.z - bz) < 0.03 * hs and abs(p.x) < 0.04 * hs and p.y < 0]
    by_front = (min(near_belt) if near_belt else -0.13 * hs) - 0.026 * hs

    hero.attach_rigid_to_bone(
        add_faceted_box("DoomBuckle", Vector((0.0, by_front, bz)), (0.072 * hs, 0.026 * hs, 0.062 * hs), None, mat_gold, bevel=0.005 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("DoomBuckleInset", Vector((0.0, by_front - 0.010 * hs, bz)), (0.044 * hs, 0.012 * hs, 0.036 * hs), None, mat_dark_steel, bevel=0.003 * hs),
        "pelvis",
    )
    for px_s in (0.115, -0.115):
        hero.attach_rigid_to_bone(
            add_faceted_box(f"DoomPouch_{px_s:.2f}", Vector((px_s * hs, by_front + 0.048 * hs, bz - 0.012 * hs)), (0.052 * hs, 0.036 * hs, 0.064 * hs), rot_deg(0, 0, -28 if px_s > 0 else 28), mat_belt, bevel=0.006 * hs),
            "pelvis",
        )
    hol_c = Vector((-0.188 * hs, -0.028 * hs, bz - 0.068 * hs))
    hero.attach_rigid_to_bone(
        add_faceted_box("DoomHolster", hol_c, (0.042 * hs, 0.058 * hs, 0.115 * hs), rot_deg(12, 8, -10), mat_belt, bevel=0.007 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("DoomPistolGrip", hol_c + Vector((-0.005 * hs, -0.018 * hs, 0.074 * hs)), (0.024 * hs, 0.052 * hs, 0.036 * hs), rot_deg(-28, 6, -8), mat_dark_steel, bevel=0.004 * hs),
        "pelvis",
    )

    clasp_pts = {}
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        xw = sgn * 0.118 * hs
        zw = 1.325 * hs
        near = [p.y for p in body_vs if abs(p.z - zw) < 0.03 * hs and abs(p.x - xw) < 0.035 * hs and p.y < 0]
        ys = (min(near) if near else -0.12 * hs) - 0.028 * hs
        cp = Vector((xw, ys, zw))
        clasp_pts[side] = cp
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"DoomClasp_{side}", cp, 0.036 * hs, 0.032 * hs, 0.015 * hs, rot_deg(90, 0, -sgn * 14), mat_gold, segs=18, bevel=0.003 * hs),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"DoomClaspBoss_{side}", cp + Vector((0, -0.009 * hs, 0)), 0.020 * hs, 0.018 * hs, 0.009 * hs, rot_deg(90, 0, -sgn * 14), mat_gold, segs=14, bevel=0.002 * hs),
            "chest",
        )
    chain_pts = []
    for ci in range(11):
        t = ci / 10.0
        p = clasp_pts["R"].lerp(clasp_pts["L"], t)
        sag = math.sin(t * math.pi)
        p.z -= 0.042 * hs * sag
        p.y -= 0.016 * hs * sag
        chain_pts.append(p)
    hero.attach_rigid_to_bone(add_tapered_curve_mesh("DoomCloakChain", chain_pts, 0.0068 * hs, mat_gold, segs=8), "chest")

    # IMPERIOUS LATVERIAN MONARCH POSE (with anatomical 1-DOF elbow & knee IK!)
    pose_angles = {
        "pelvis": (-4, 14, 0),
        "spine":  (-2, 10, 0),
        "chest":  ( 0, 10, 0),
        "neck":   ( 2, -10, 0),
        "head":   ( 2, -20, 0),
    }
    ik_targets = {
        "leg.L": {"target": ( 0.21 * hs, -0.17 * hs, 0.09 * hs), "pole": ( 0.30 * hs, -0.82 * hs, 0.50 * hs)},
        "leg.R": {"target": (-0.21 * hs,  0.14 * hs, 0.09 * hs), "pole": (-0.30 * hs, -0.58 * hs, 0.50 * hs)},
        "arm.R": {"target": (-0.56 * hs, -0.44 * hs, 1.24 * hs), "pole": (-0.74 * hs,  0.16 * hs, 1.06 * hs), "hand_euler": (-24, 0, -14)},
        "arm.L": {"target": ( 0.30 * hs, -0.14 * hs, 0.90 * hs), "pole": ( 0.64 * hs,  0.24 * hs, 1.06 * hs)},
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.09 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
    )

    # DRAPED MATTE EMERALD BATTLE-SKIRT / FRONT, SIDE & BACK TABARDS
    pel_rot = bones["pelvis"]["matrix"].to_3x3()
    pel_right = (pel_rot @ Vector((1, 0, 0))).normalized()
    fwd_h = Vector((pel_right.y, -pel_right.x, 0.0))
    if fwd_h.y > 0:
        fwd_h = -fwd_h
    fwd_h.normalize()
    right_h = Vector((-fwd_h.y, fwd_h.x, 0.0)).normalized()
    belt_b = hero.get_posed_mesh_bounds(lambda n: n == "DoomBelt")
    waist_z = belt_b["min"].z + 0.014
    waist_c = Vector((belt_b["center"].x, belt_b["center"].y, waist_z))
    leg_blockers = [o for o in hero.all_objs if o is hero.body or "DoomKnee" in o.name or "DoomBoots" in o.name]

    front_top = [waist_c + right_h * (math.sin(((i / 8.0) * 2.0 - 1.0) * 0.72) * 0.165) + fwd_h * (math.cos(((i / 8.0) * 2.0 - 1.0) * 0.72) * 0.145) for i in range(9)]
    front_tab, front_trim = _build_draped_cloth_panel(
        "DoomFrontTabard", front_top, drop_len=0.355, bot_width_mult=1.22,
        out_dir=fwd_h, mat=mat_green, mat_trim=mat_gold, folds=4, fold_amp=0.015,
        sway_vec=right_h * 0.020 + fwd_h * 0.055, thickness=0.011,
    )
    enforce_body_clearance(front_tab, leg_blockers, min_gap=0.022, push_bias=fwd_h, smooth_iters=3, pin_top_z=waist_z - 0.03)
    if front_trim:
        enforce_body_clearance(front_trim, leg_blockers, min_gap=0.024, push_bias=fwd_h, smooth_iters=2)
    hero.add_post_prop(front_tab)
    if front_trim:
        hero.add_post_prop(front_trim)

    back_top = [waist_c + right_h * (math.sin(((i / 8.0) * 2.0 - 1.0) * 0.88) * 0.175) - fwd_h * (math.cos(((i / 8.0) * 2.0 - 1.0) * 0.88) * 0.145) for i in range(9)]
    back_tab, back_trim = _build_draped_cloth_panel(
        "DoomBackSkirt", back_top, drop_len=0.39, bot_width_mult=1.28,
        out_dir=-fwd_h, mat=mat_green, mat_trim=mat_gold, folds=5, fold_amp=0.017,
        sway_vec=right_h * 0.032 - fwd_h * 0.055, thickness=0.011,
    )
    enforce_body_clearance(back_tab, leg_blockers, min_gap=0.020, push_bias=-fwd_h, smooth_iters=3, pin_top_z=waist_z - 0.03)
    if back_trim:
        enforce_body_clearance(back_trim, leg_blockers, min_gap=0.022, push_bias=-fwd_h, smooth_iters=2)
    hero.add_post_prop(back_tab)
    if back_trim:
        hero.add_post_prop(back_trim)

    for side_lbl, s_dir in (("L", right_h), ("R", -right_h)):
        side_top = [waist_c + s_dir * (math.cos(((i / 6.0) * 2.0 - 1.0) * 0.65) * 0.165) + fwd_h * (math.sin(((i / 6.0) * 2.0 - 1.0) * 0.65) * 0.125) for i in range(7)]
        s_panel, s_trim = _build_draped_cloth_panel(
            f"DoomSideSkirt_{side_lbl}", side_top, drop_len=0.33, bot_width_mult=1.18,
            out_dir=s_dir, mat=mat_green, mat_trim=mat_gold, folds=3, fold_amp=0.012,
            sway_vec=s_dir * 0.050, thickness=0.010,
        )
        enforce_body_clearance(s_panel, leg_blockers, min_gap=0.020, push_bias=s_dir, smooth_iters=3, pin_top_z=waist_z - 0.03)
        if s_trim:
            enforce_body_clearance(s_trim, leg_blockers, min_gap=0.022, push_bias=s_dir, smooth_iters=2)
        hero.add_post_prop(s_panel)
        if s_trim:
            hero.add_post_prop(s_trim)

    # NEW SHOULDER-DRAPED MATTE EMERALD CLOAK (seated 100% flush UNDER cowl mantle & clasps — ZERO vertical corner!)
    nk_d = bones["neck"]["head"] - Vector((0.0, 0.0, 0.036))
    sh_ld = bones["uarm.L"]["head"] - Vector((0.0, 0.0, 0.032))
    sh_rd = bones["uarm.R"]["head"] - Vector((0.0, 0.0, 0.032))
    cape = build_flowing_cape(
        "DoomCloak", sh_ld, sh_rd, nk_d,
        mat_green, length=1.22, top_w_mult=0.84, bot_w=0.98, back_sweep=0.40, side_sway=0.14,
        folds=6, fold_amp=0.050, thickness=0.013, floor_clear=0.052, shoulder_drape=True,
    )
    enforce_body_clearance(cape, [hero.body], min_gap=0.016, push_bias=Vector((0.0, 1.0, 0.0)), smooth_iters=2, pin_top_z=nk_d.z - 0.02)
    hero.add_post_prop(cape)

    # CRACKLING GREEN ARCANE LIGHTNING TENDRILS + COMPACT CORE CLEAR OF MASK & CHEST
    hr = bones["hand.R"]
    hand_dir = (hr["tail"] - hr["head"]).normalized()
    orb_c = hr["tail"] + hand_dir * 0.045 + Vector((-0.025, -0.025, 0.025))
    hero.add_post_prop(add_sphere_part("DoomArcCore", orb_c, 0.032, mat_blast_core, segs=14, rings=10))
    hero.add_post_prop(add_sphere_part("DoomArcAura", orb_c, 0.054, mat_blast_aura, segs=14, rings=10))
    hero.add_post_prop(_build_torus_ribbon("DoomArcRing", orb_c, 0.068, 0.008, 0.005, rot_deg(65, 22, -25), mat_blast_bolt, segs=24, wave_amp=0.004))

    tendril_dirs = [
        Vector((-0.85, -0.55,  0.42)), Vector((-0.55, -0.88,  0.18)),
        Vector((-0.92, -0.25, -0.22)), Vector((-0.38, -0.78,  0.65)),
        Vector((-0.72, -0.52, -0.45)), Vector((-0.22, -0.92, -0.28)),
    ]
    for ti, td in enumerate(tendril_dirs):
        t_dir = td.normalized()
        s_ax = t_dir.cross(Vector((0, 0, 1)))
        if s_ax.length < 1e-4:
            s_ax = Vector((1, 0, 0))
        s_ax.normalize()
        u_ax = t_dir.cross(s_ax).normalized()
        pts, rads = [], []
        seg_len = 0.16 + 0.035 * (ti % 3)
        for k in range(7):
            frac = k / 6.0
            jag1 = math.sin(k * 2.7 + ti * 1.9) * 0.022 * math.sin(frac * math.pi)
            jag2 = math.cos(k * 3.3 + ti * 2.3) * 0.018 * math.sin(frac * math.pi)
            pts.append(orb_c + t_dir * (0.022 + seg_len * frac) + s_ax * jag1 + u_ax * jag2)
            rads.append(0.0085 * (1.0 - 0.78 * frac))
        hero.add_post_prop(add_tapered_curve_mesh(f"DoomArcBolt_{ti}", pts, rads, mat_blast_bolt, segs=6))

    mat_stone = make_pbr_mat("DoomStone", "#2f3846", metallic=0.0, roughness=0.84, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(_add_diorama_disc("DoomBase", 0.33, 0.056, mat_stone, segs=8))
    hero.add_post_prop(_build_torus_ribbon("DoomBaseGoldTrim", Vector((0, 0, 0.048)), 0.326, 0.012, 0.010, Matrix.Identity(3), mat_gold, segs=8))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("villain_doom", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_doom",
            os.path.join(models_dir, "villain_doom.glb"),
            os.path.join(audit_dir, "villain_doom_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. IRON MAN — CAD-SHARP PRECISION HARD-SURFACE MARK VII HELMET & FACEPLATE
# ===========================================================================

def _build_ironman_mark7_helmet(hero, hb, mat_red, mat_gold, mat_gun, mat_cyan):
    """Build a 100% CAD-SHARP PRECISION HARD-SURFACE MARK VII IRON MAN HELMET!
    - Explicit flat-planed symmetric faceted GOLD faceplate (`smooth=False` + crisp 1.2mm micro-bevels!):
        * Flat central forehead panel with razor-straight rectangular/trapezoidal central top cutout notch!
        * Crisp sharp angled brow ridge overhanging TWO razor-straight glowing `#7ef9ff` cyan-white eye slits
          recessed inside sharp black rectangular-trapezoidal frames!
        * Flat-faceted central nose bridge flanked by crisp symmetric flat angled cheekbone bevel planes!
        * Razor-straight recessed horizontal mechanical mouth/jaw seam separating upper mask from flat-faceted
          trapezoidal beveled chin plate!
    - Sleek aerodynamic crimson cranial dome + crimson forehead widow's-peak wedge + crimson jaw cradle +
      crisp mechanical red/gold circular ear pods + armored neck gorget!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    chin_z = hb["min_z"]
    crown_z = hb["max_z"]

    # Reference front plane of CAD gold faceplate (tightly seated inside aerodynamic crimson shell!)
    y0 = front_y - 0.014 * sc

    # -----------------------------------------------------------------------
    # 1. EXPLICIT CAD-SHARP FACETED GOLD MARK VII FACEPLATE (`IMHelmFaceplate`)
    #    100% mathematically symmetric left/right; EVERY plane is crisp flat CAD metal!
    # -----------------------------------------------------------------------
    # Half-faceplate explicit CAD landmarks (x >= 0; mirrored to -x cleanly!):
    # Coordinates carefully proportioned to `hb` so silhouette is 100% unmistakable Mark VII!
    L = {
        # Forehead top rim & razor-straight rectangular-trapezoidal central notch
        "A0": (0.000,      y0 + 0.015 * sc, eye_z + 0.041 * sc),  # notch bottom center
        "A1": (0.020 * sc, y0 + 0.016 * sc, eye_z + 0.041 * sc),  # notch bottom corner
        "A2": (0.024 * sc, y0 + 0.022 * sc, eye_z + 0.066 * sc),  # notch top inner corner (razor straight!)
        "A3": (0.056 * sc, y0 + 0.035 * sc, eye_z + 0.062 * sc),  # forehead outer top corner
        "A4": (0.072 * sc, y0 + 0.055 * sc, eye_z + 0.040 * sc),  # upper temple outer edge

        # Crisp sharp angular overhanging brow ridge (slight heroic scowl!)
        "B0": (0.000,      y0 + 0.001 * sc, eye_z + 0.013 * sc),  # glabella center
        "B1": (0.014 * sc, y0 + 0.002 * sc, eye_z + 0.015 * sc),  # brow above inner eye
        "B2": (0.049 * sc, y0 + 0.016 * sc, eye_z + 0.021 * sc),  # brow above outer eye
        "B3": (0.075 * sc, y0 + 0.046 * sc, eye_z + 0.015 * sc),  # temple brow edge

        # Recessed sharp trapezoidal eye-socket floor & lower eye bevel rim
        "C0": (0.000,      y0 - 0.001 * sc, eye_z + 0.002 * sc),  # upper flat nose bridge center
        "C1": (0.014 * sc, y0 + 0.012 * sc, eye_z + 0.009 * sc),  # recessed eye-top inner
        "C2": (0.046 * sc, y0 + 0.024 * sc, eye_z + 0.013 * sc),  # recessed eye-top outer
        "C3": (0.014 * sc, y0 + 0.011 * sc, eye_z - 0.003 * sc),  # recessed eye-bot inner
        "C4": (0.046 * sc, y0 + 0.023 * sc, eye_z + 0.000 * sc),  # recessed eye-bot outer

        # Lower eye rim / cheekbone upper ridge
        "D0": (0.000,      y0 - 0.003 * sc, eye_z - 0.010 * sc),  # mid flat nose bridge center
        "D1": (0.013 * sc, y0 + 0.001 * sc, eye_z - 0.010 * sc),  # flat nose bridge side crease!
        "D2": (0.050 * sc, y0 + 0.016 * sc, eye_z - 0.007 * sc),  # sharp outer cheekbone corner!
        "D3": (0.074 * sc, y0 + 0.046 * sc, eye_z - 0.010 * sc),  # outer zygomatic armor edge

        # Iconic Mark VII flat angular cheekbone planes & flat upper-muzzle shield!
        "E0": (0.000,      y0 - 0.004 * sc, eye_z - 0.036 * sc),  # flat center muzzle plane (ZERO fleshy nose!)
        "E1": (0.015 * sc, y0 + 0.000 * sc, eye_z - 0.036 * sc),  # crisp muzzle side crease!
        "E2": (0.046 * sc, y0 + 0.014 * sc, eye_z - 0.032 * sc),  # sharp angular cheek facet ridge!
        "E3": (0.066 * sc, y0 + 0.043 * sc, eye_z - 0.035 * sc),  # outer lower cheek armor border!

        # Razor-straight horizontal upper mouth/jaw seam!
        "F0": (0.000,      y0 + 0.000 * sc, chin_z + 0.040 * sc), # mouth seam top center
        "F1": (0.024 * sc, y0 + 0.004 * sc, chin_z + 0.040 * sc), # straight mouth corner!
        "F2": (0.042 * sc, y0 + 0.018 * sc, chin_z + 0.031 * sc), # angled jaw-cheek seam!
        "F3": (0.057 * sc, y0 + 0.044 * sc, chin_z + 0.022 * sc), # outer lower cheek rim

        # Deep crisp recessed horizontal mechanical mouth seam trough!
        "M0": (0.000,      y0 + 0.008 * sc, chin_z + 0.036 * sc),
        "M1": (0.024 * sc, y0 + 0.011 * sc, chin_z + 0.036 * sc),
        "M2": (0.041 * sc, y0 + 0.024 * sc, chin_z + 0.027 * sc),

        # Proud flat-faceted trapezoidal Mark VII chin plate!
        "G0": (0.000,      y0 - 0.001 * sc, chin_z + 0.031 * sc), # chin plate top center
        "G1": (0.023 * sc, y0 + 0.003 * sc, chin_z + 0.031 * sc), # chin plate top corner
        "G2": (0.039 * sc, y0 + 0.017 * sc, chin_z + 0.023 * sc), # chin side bevel
        "G3": (0.049 * sc, y0 + 0.040 * sc, chin_z + 0.015 * sc), # chin outer wing

        # Sharp flat chin bottom & under-jaw bevel!
        "H0": (0.000,      y0 + 0.006 * sc, chin_z - 0.003 * sc), # flat chin bottom center
        "H1": (0.019 * sc, y0 + 0.010 * sc, chin_z - 0.002 * sc), # chin bottom corner
        "H2": (0.033 * sc, y0 + 0.024 * sc, chin_z + 0.003 * sc), # angled lower jaw bevel
    }

    bm_f = bmesh.new()
    verts_map = {}

    def _v(key, sgn=1.0):
        x, y, z = L[key]
        if abs(x) < 1e-6:
            k_id = (key, 0)
            if k_id not in verts_map:
                verts_map[k_id] = bm_f.verts.new(Vector((0.0, y, z)))
            return verts_map[k_id]
        k_id = (key, 1 if sgn > 0 else -1)
        if k_id not in verts_map:
            verts_map[k_id] = bm_f.verts.new(Vector((sgn * x, y, z)))
        return verts_map[k_id]

    def _add_sym_face(keys):
        """Add planar CAD quad/tri symmetrically on both +X (L) and -X (R) sides with outward normals!"""
        bm_f.faces.new([_v(k, 1.0) for k in keys])
        # Mirror winding on -X side so normals remain consistently outward (-Y)
        bm_f.faces.new([_v(k, -1.0) for k in reversed(keys)])

    # Forehead flat central & angled brow facets (framing the razor-straight rectangular top notch!)
    _add_sym_face(("A0", "B0", "B1", "A1"))          # flat center forehead below notch
    _add_sym_face(("A1", "B1", "B2", "A2"))          # inner brow crest facet
    _add_sym_face(("A2", "B2", "A3"))                # upper forehead crest facet
    _add_sym_face(("A3", "B2", "B3", "A4"))          # outer angled temple facet

    # Brow overhang into recessed sharp trapezoidal eye sockets!
    _add_sym_face(("B0", "C0", "C1", "B1"))          # inner eye wall (left/right of glabella)
    _add_sym_face(("B1", "C1", "C2", "B2"))          # sharp overhanging upper eye bevel!
    _add_sym_face(("B2", "C2", "C4", "D2"))          # outer eye socket wall!
    _add_sym_face(("B2", "D2", "D3", "B3"))          # crisp outer temple-cheek armor plane!
    _add_sym_face(("C1", "C3", "C4", "C2"))          # recessed eye-socket back wall
    _add_sym_face(("C3", "D1", "D2", "C4"))          # lower eye socket beveled rim!
    _add_sym_face(("C0", "D0", "D1", "C3"))          # nose-side eye inner bevel!
    _add_sym_face(("C0", "C3", "C1"))                # small inner corner bridge tri

    # Crisp flat central nose bridge + flat upper muzzle + sharp angled Mark VII cheekbone planes!
    _add_sym_face(("D0", "E0", "E1", "D1"))          # flat central nose bridge / muzzle shield!
    _add_sym_face(("D1", "E1", "E2", "D2"))          # iconic flat inner-cheek plane!
    _add_sym_face(("D2", "E2", "E3", "D3"))          # iconic sharp angled outer-cheek bevel plane!

    # Lower cheek into razor-straight horizontal mouth/jaw seam!
    _add_sym_face(("E0", "F0", "F1", "E1"))          # flat upper-lip armor shield!
    _add_sym_face(("E1", "F1", "F2", "E2"))          # sharp angled muzzle-cheek bevel!
    _add_sym_face(("E2", "F2", "F3", "E3"))          # outer lower cheek side plane!

    # Recessed mechanical mouth/jaw seam groove!
    _add_sym_face(("F0", "M0", "M1", "F1"))          # upper wall of horizontal mouth groove
    _add_sym_face(("F1", "M1", "M2", "F2"))          # upper wall of angled jaw-corner groove
    _add_sym_face(("M0", "G0", "G1", "M1"))          # lower wall of horizontal mouth groove
    _add_sym_face(("M1", "G1", "G2", "M2"))          # lower wall of angled jaw-corner groove
    _add_sym_face(("F2", "M2", "G2", "G3"))          # jaw outer transition
    _add_sym_face(("F2", "G3", "F3"))                # outer cheek-to-jaw tri

    # Sharp flat-faceted trapezoidal Mark VII chin plate!
    _add_sym_face(("G0", "H0", "H1", "G1"))          # crisp flat center chin shield!
    _add_sym_face(("G1", "H1", "H2", "G2"))          # crisp angled chin side bevel!
    _add_sym_face(("G2", "H2", "G3"))                # outer under-jaw facet!

    # Create FLAT-SHADED CAD faceplate + subtle precision micro-bevel + solid backing!
    face_obj = _make_mesh_obj("IMHelmFaceplate", bm_f, mat_gold, smooth=False)
    _solidify_and_apply(face_obj, 0.0050 * sc, offset=1.0, bevel_w=0.0011 * sc, edge_split_deg=26.0, smooth=True)
    hero.attach_rigid_to_bone(face_obj, "head")

    # -----------------------------------------------------------------------
    # 2. SHARP BLACK TRAPEZOIDAL EYE FRAMES + RAZOR-STRAIGHT GLOWING CYAN-WHITE EYE SLITS!
    # -----------------------------------------------------------------------
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        # Compute exact geometric center & orientation of the recessed eye socket (C1, C2, C3, C4)!
        p_tl = Vector((sgn * L["C1"][0], L["C1"][1], L["C1"][2]))
        p_tr = Vector((sgn * L["C2"][0], L["C2"][1], L["C2"][2]))
        p_bl = Vector((sgn * L["C3"][0], L["C3"][1], L["C3"][2]))
        p_br = Vector((sgn * L["C4"][0], L["C4"][1], L["C4"][2]))
        ec = (p_tl + p_tr + p_bl + p_br) * 0.25
        # Local socket axes: u_ax along eye length (inner -> outer), v_ax upward, n_ax outward (-Y)!
        u_ax = ((p_tr - p_tl) + (p_br - p_bl)).normalized()
        v_raw = ((p_tl - p_bl) + (p_tr - p_br)).normalized()
        n_ax = u_ax.cross(v_raw).normalized()
        if n_ax.y > 0:
            n_ax = -n_ax
        v_ax = n_ax.cross(u_ax).normalized()
        if v_ax.z < 0:
            v_ax = -v_ax
        # Ensure right-handed orthonormal rotation matrix (cols: u_ax, n_ax, v_ax -> wait: box dims (len, depth, height)!)
        u_r = v_ax.cross(n_ax).normalized()
        rot_eye = Matrix((u_r, n_ax, v_ax)).transposed()

        eye_len = (p_tr - p_tl).length
        eye_h = (p_tl - p_bl).length

        # Razor-sharp black rectangular-trapezoidal eye bezel frame nested dead-flush in socket!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"IMHelmEyeFrame_{side}", ec + n_ax * (0.0025 * sc),
                (eye_len * 0.98, 0.007 * sc, eye_h * 0.94),
                rot_eye, mat_gun, bevel=0.0008 * sc,
            ),
            "head",
        )
        # Razor-straight glowing cyan-white (`#7ef9ff`) Mark VII eye slit nested neatly inside dark frame!
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"IMEyeSlit_{side}", ec + n_ax * (0.0052 * sc),
                (eye_len * 0.80, 0.004 * sc, eye_h * 0.52),
                rot_eye, mat_cyan, bevel=0.0006 * sc,
            ),
            "head",
        )

    # Razor-straight dark mechanical mouth/jaw seam strip seated deep inside the mouth groove!
    m_pts = [
        Vector((-L["M2"][0], L["M2"][1] - 0.003 * sc, L["M2"][2])),
        Vector((-L["M1"][0], L["M1"][1] - 0.003 * sc, L["M1"][2])),
        Vector(( 0.0,        L["M0"][1] - 0.003 * sc, L["M0"][2])),
        Vector(( L["M1"][0], L["M1"][1] - 0.003 * sc, L["M1"][2])),
        Vector(( L["M2"][0], L["M2"][1] - 0.003 * sc, L["M2"][2])),
    ]
    hero.attach_rigid_to_bone(
        add_tapered_curve_mesh("IMHelmMouthGroove", m_pts, 0.0026 * sc, mat_gun, segs=6),
        "head",
    )

    # -----------------------------------------------------------------------
    # 3. SLEEK AERODYNAMIC CRIMSON CRANIAL SHELL + FOREHEAD NOTCH WEDGE + JAW CRADLE + EAR PODS!
    # -----------------------------------------------------------------------
    u_segs = 40
    v_segs = 22
    bm_d = bmesh.new()
    shell_c = Vector((0.0, hc.y + 0.007 * sc, eye_z + 0.008 * sc))
    rx_max = hw * 1.16
    ry_max = hd * 1.15
    rz_up = (crown_z - shell_c.z) + 0.015 * sc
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
            z = shell_c.z + cp * rz
            jaw_taper = 1.0 if cp >= -0.15 else max(0.72, 1.0 - ((-cp - 0.15) / 0.85) * 0.28)
            x = st * sp * rx_max * jaw_taper
            y_rad = ry_max * (0.98 if ct > 0 else 1.10)
            y = shell_c.y - ct * sp * y_rad * (0.90 + 0.10 * jaw_taper)

            # Strictly recess front interior behind CAD gold faceplate so ZERO crimson ever pokes through eye sockets or cheeks!
            if ct > 0.45 and abs(x) < 0.068 * sc and (chin_z + 0.008 * sc) < z < (eye_z + 0.044 * sc):
                y += 0.022 * sc * ((ct - 0.45) / 0.55)
            # Crisp aerodynamic center crown spine
            if cp > 0.40:
                crest_w = math.exp(-((x / (0.022 * sc)) ** 2))
                z += crest_w * 0.0038 * sc * ((cp - 0.40) / 0.60)
            if ct < -0.35 and cp < -0.35:
                y += 0.008 * sc * abs(ct) * abs(cp)
            row.append(bm_d.verts.new(Vector((x, y, z))))
        dome_grid.append(row)

    apex_v = bm_d.verts.new(Vector((0.0, shell_c.y + 0.004 * sc, shell_c.z + rz_up + 0.003 * sc)))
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

    dome_obj = _make_mesh_obj("IMHelmDome", bm_d, mat_red, smooth=True)
    _solidify_and_apply(dome_obj, 0.006 * sc, offset=1.0)
    hero.attach_rigid_to_bone(dome_obj, "head")

    # Crisp CAD Crimson Central Forehead Widow's-Peak Wedge flush-blended into crimson dome curvature!
    bm_nw = bmesh.new()
    nw_f = [
        bm_nw.verts.new(Vector((-L["A1"][0], L["A1"][1] - 0.0015 * sc, L["A1"][2]))),
        bm_nw.verts.new(Vector(( L["A1"][0], L["A1"][1] - 0.0015 * sc, L["A1"][2]))),
        bm_nw.verts.new(Vector(( L["A2"][0], L["A2"][1] + 0.0035 * sc, L["A2"][2] + 0.004 * sc))),
        bm_nw.verts.new(Vector((-L["A2"][0], L["A2"][1] + 0.0035 * sc, L["A2"][2] + 0.004 * sc))),
    ]
    nw_b = [bm_nw.verts.new(v.co + Vector((0.0, 0.022 * sc, 0.002 * sc))) for v in nw_f]
    bm_nw.faces.new(nw_f)
    bm_nw.faces.new(list(reversed(nw_b)))
    for k in range(4):
        nk = (k + 1) % 4
        bm_nw.faces.new((nw_f[k], nw_f[nk], nw_b[nk], nw_b[k]))
    nw_obj = _make_mesh_obj("IMHelmForeheadWedge", bm_nw, mat_red, smooth=False)
    _solidify_and_apply(nw_obj, 0.0, bevel_w=0.0012 * sc, edge_split_deg=30.0, smooth=True)
    hero.attach_rigid_to_bone(nw_obj, "head")

    # Crisp Crimson Temple Cheek-Plates + Jaw Guard Cradle seamlessly joining gold faceplate to crimson dome!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        # Side jaw guard plate flanking lower cheek & chin
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"IMHelmJawPlate_{side}",
                Vector((sgn * 0.054 * sc, y0 + 0.048 * sc, chin_z + 0.022 * sc)),
                (0.024 * sc, 0.062 * sc, 0.044 * sc),
                rot_deg(12, 0, -sgn * 22), mat_red, bevel=0.0035 * sc,
            ),
            "head",
        )
        # Mechanical circular red & gold ear pods!
        ex = sgn * (rx_max * 0.96)
        ey = shell_c.y + 0.008 * sc
        ez = eye_z - 0.010 * sc
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"IMHelmEarCap_{side}", Vector((ex, ey, ez)), 0.034 * sc, 0.028 * sc, 0.016 * sc, rot_deg(0, 90, 0), mat_red, segs=18, bevel=0.003 * sc),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"IMHelmEarRing_{side}", Vector((ex + sgn * 0.006 * sc, ey, ez)), 0.020 * sc, 0.018 * sc, 0.008 * sc, rot_deg(0, 90, 0), mat_gold, segs=16, bevel=0.002 * sc),
            "head",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"IMHelmEarCore_{side}", Vector((ex + sgn * 0.009 * sc, ey, ez)), 0.010 * sc, 0.010 * sc, 0.006 * sc, rot_deg(0, 90, 0), mat_gun, segs=12, bevel=0.001 * sc),
            "head",
        )

    # Under-chin crimson cradle tucked neatly beneath gold chin plate (clean in both Front & Side!)
    hero.attach_rigid_to_bone(
        add_faceted_box(
            "IMHelmChinCradle", Vector((0.0, y0 + 0.042 * sc, chin_z - 0.004 * sc)),
            (hw * 1.04, 0.052 * sc, 0.018 * sc), rot_deg(8, 0, 0), mat_red, bevel=0.003 * sc,
        ),
        "head",
    )

    # Armored mechanical neck gorget + gold collar
    nh, nt, _ = hero.get_bone_rest_info("neck")
    neck_c = nh.lerp(nt, 0.44)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("IMNeckGorget", neck_c, 0.072 * sc, 0.066 * sc, 0.095 * sc, None, mat_gun, segs=18, bevel=0.004 * sc),
        "neck",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("IMNeckGoldCollar", neck_c + Vector((0, 0, -0.016 * sc)), 0.080 * sc, 0.074 * sc, 0.036 * sc, None, mat_gold, segs=18, bevel=0.004 * sc),
        "neck",
    )


def build_hero_ironman(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.03,
        hand_styles={"L": "open", "R": "open"},
        expression={"style": "neutral", "brow": 0.0},
    )

    hb = hero.get_head_bounds()
    hs = hero.total_scale
    hero.shrink_head_for_helmet(amount=0.015, include_face=True, hide_eyes=True)

    c_red  = hex_rgb01("#b51b1b")
    c_gold = hex_rgb01("#dfa936")
    c_gun  = hex_rgb01("#2b3648")

    def paint_ironman(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_red
        ax = np.abs(X)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_gun
        gold_uarm  = np.isin(FS, [20, 21]) & (Z > 1.115) & (Z < 1.280)
        gold_thigh = np.isin(FS, [23, 24]) & (Z > 0.485) & (Z < 0.770)
        gold_ribs  = (Z > 0.995) & (Z < 1.185) & (ax > 0.092) & (ax < 0.172) & (~np.isin(FS, [20, 21, 11, 12]))
        gold_collar = (Z > 1.355) & (Z < 1.430) & (ax < 0.135)
        rgb[gold_uarm | gold_thigh | gold_ribs | gold_collar] = c_gold
        seams = (
            (np.abs(Z - 1.190) < 0.005)
            | (np.abs(Z - 0.960) < 0.006)
            | (np.abs(Z - 0.772) < 0.006)
            | (np.abs(Z - 0.468) < 0.008)
            | (np.isin(FS, [20, 21, 11, 12]) & (np.abs(Z - 1.095) < 0.009))
            | ((Z > 1.02) & (Z < 1.16) & (np.abs(ax - 0.092) < 0.004))
        )
        rgb[seams & (~is_head)] = c_gun
        return rgb

    # Crisp satin-metallic hot-rod red & gold (roughness=0.26, coat=0.30 — NOT blown-out chrome!)
    hero.paint_body_uv_texture("hero_ironman", paint_ironman, res=1024, roughness=0.26, metallic=0.88, coat=0.30, mobile_mat_type=1)

    mat_red      = make_pbr_mat("IMRedArmor",   "#b51b1b", metallic=0.90, roughness=0.26, coat=0.32, mobile_mat_type=1)
    mat_gold     = make_pbr_mat("IMGoldArmor",  "#dfa936", metallic=0.92, roughness=0.25, coat=0.30, mobile_mat_type=1)
    mat_silver   = make_pbr_mat("IMSilver",     "#cbd5e1", metallic=0.90, roughness=0.26, coat=0.25, mobile_mat_type=1)
    mat_gunmetal = make_pbr_mat("IMGunmetal",   "#222b38", metallic=0.82, roughness=0.38, coat=0.14, mobile_mat_type=1)
    mat_cyan     = make_pbr_mat("IMArcCyan",    "#7ef9ff", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#5eeeff", emission_strength=4.5, mobile_mat_type=3)
    mat_jet_core = make_pbr_mat("IMJetCore",    "#e0faff", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#7dd3fc", emission_strength=4.6, mobile_mat_type=3)
    mat_jet_out  = make_pbr_mat("IMJetStream",  "#38bdf8", metallic=0.0,  roughness=0.16, coat=0.0,  emission_hex="#0284c7", emission_strength=2.2, alpha=0.30, mobile_mat_type=4)

    # 1. CAD-SHARP HARD-SURFACE MARK VII HELMET & FACETED GOLD FACEPLATE!
    _build_ironman_mark7_helmet(hero, hb, mat_red, mat_gold, mat_gunmetal, mat_cyan)

    # 2. CLEAN BEVELED MARK VII ARMOR PLATES & SLEEK ARMORED BOOTS!
    hero.extract_shell(
        "IMChestCuirass",
        lambda rx, ry, rz, fs: (1.175 <= rz <= 1.385) and (abs(rx) < 0.182) and (fs == 1),
        mat_red, offset=0.008, thickness=0.011, smooth_iters=3,
    )
    hero.extract_shell(
        "IMPauldrons",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (rz > 1.255),
        mat_red, offset=0.011, thickness=0.012, cuff_z_band=(1.255, 1.292), cuff_flare=0.009, smooth_iters=3,
    )
    hero.extract_shell(
        "IMPauldronGoldTrim",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (1.255 <= rz <= 1.276),
        mat_gold, offset=0.017, thickness=0.007, smooth_iters=2,
    )
    hero.extract_shell(
        "IMAbArmor",
        lambda rx, ry, rz, fs: (0.965 <= rz <= 1.175) and (abs(rx) < 0.095) and (ry < 0.02) and (fs in (1, 19)),
        mat_red, offset=0.007, thickness=0.009, smooth_iters=3,
    )
    hero.extract_shell(
        "IMHipBriefs",
        lambda rx, ry, rz, fs: (0.765 <= rz <= 0.962) and (abs(rx) < 0.205) and (fs in (18, 19, 23, 24)),
        mat_red, offset=0.007, thickness=0.009, smooth_iters=3,
    )
    hero.extract_shell(
        "IMGauntlets",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (rz < 1.045),
        mat_red, offset=0.006, thickness=0.009, cuff_z_band=(1.00, 1.045), cuff_flare=0.010, smooth_iters=2,
    )
    hero.extract_shell(
        "IMWristGoldTrim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.905 <= rz <= 0.945),
        mat_gold, offset=0.012, thickness=0.007, smooth_iters=2,
    )
    hero.build_fitted_boots(
        "IMBoots", mat_red, top_z=0.44, cuff_flare=0.010,
        sole_mat=mat_gunmetal, trim_mat=mat_gold, trim_band=0.020, armor_style=True,
    )
    for side in ("L", "R"):
        sole_o = bpy.data.objects.get(f"IMBoots_Sole_{side}")
        if sole_o:
            s_pts = [v.co for v in sole_o.data.vertices]
            sx_c = sum(p.x for p in s_pts) / len(s_pts)
            sy_c = sum(p.y for p in s_pts) / len(s_pts)
            sz_m = min(p.z for p in s_pts)
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(f"IMBootNozzleRing_{side}", Vector((sx_c, sy_c, sz_m + 0.002 * hs)), 0.032 * hs, 0.030 * hs, 0.008 * hs, None, mat_silver, segs=16, bevel=0.001 * hs),
                f"foot.{side}",
            )
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(f"IMBootNozzleGlow_{side}", Vector((sx_c, sy_c, sz_m)), 0.024 * hs, 0.022 * hs, 0.006 * hs, None, mat_cyan, segs=16, bevel=0.001 * hs),
                f"foot.{side}",
            )

    body_vs = [v.co for v in hero.body.data.vertices]
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_h, sh_t, _ = hero.get_bone_rest_info(f"shin.{side}")
        hero.attach_rigid_to_bone(
            _build_armor_knee_cap(f"IMKnee_{side}", sh_h + Vector((sgn * 0.004 * hs, -0.045 * hs, 0.006 * hs)), (0.043 * hs, 0.032 * hs, 0.056 * hs), mat_red),
            f"shin.{side}",
        )
        bx, bz_f = sgn * 0.068 * hs, 1.245 * hs
        near_back = [p.y for p in body_vs if abs(p.z - bz_f) < 0.03 * hs and abs(p.x - bx) < 0.03 * hs and p.y > 0]
        by_b = (max(near_back) if near_back else 0.095 * hs) + 0.014 * hs
        hero.attach_rigid_to_bone(
            add_faceted_box(f"IMBackFlap_{side}", Vector((bx, by_b, bz_f)), (0.064 * hs, 0.022 * hs, 0.130 * hs), rot_deg(-8, -sgn * 10, sgn * 10), mat_red, bevel=0.006 * hs),
            "chest",
        )
        hero.attach_rigid_to_bone(
            add_faceted_box(f"IMBackVent_{side}", Vector((bx, by_b + 0.012 * hs, bz_f - 0.004 * hs)), (0.038 * hs, 0.009 * hs, 0.082 * hs), rot_deg(-8, -sgn * 10, sgn * 10), mat_gold, bevel=0.002 * hs),
            "chest",
        )
        hf = hero.get_hand_frame(side)
        p_pos = hf["inner_palm"] + hf["palm_normal"] * (0.006 * hs)
        q_rot = Vector((0, 0, 1)).rotation_difference(hf["palm_normal"]).to_matrix()
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"IMPalmBezel_{side}", p_pos, 0.022 * hs, 0.020 * hs, 0.008 * hs, q_rot, mat_silver, segs=14, bevel=0.0015 * hs),
            f"hand.{side}",
        )
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(f"IMPalmCore_{side}", p_pos + hf["palm_normal"] * (0.003 * hs), 0.015 * hs, 0.014 * hs, 0.006 * hs, q_rot, mat_cyan, segs=14, bevel=0.001 * hs),
            f"hand.{side}",
        )

    az = 1.265 * hs
    near = [p.y for p in body_vs if abs(p.z - az) < 0.025 * hs and abs(p.x) < 0.03 * hs and p.y < 0]
    ay = (min(near) if near else -0.14 * hs) - 0.021 * hs
    hero.attach_rigid_to_bone(add_faceted_cylinder("IMArcHousing", Vector((0.0, ay + 0.003 * hs, az)), 0.052 * hs, 0.046 * hs, 0.014 * hs, rot_deg(90, 0, 0), mat_gunmetal, segs=24, bevel=0.003 * hs), "chest")
    hero.attach_rigid_to_bone(add_faceted_cylinder("IMArcBezel",   Vector((0.0, ay - 0.002 * hs, az)), 0.045 * hs, 0.042 * hs, 0.012 * hs, rot_deg(90, 0, 0), mat_silver, segs=24, bevel=0.002 * hs), "chest")
    hero.attach_rigid_to_bone(add_faceted_cylinder("IMArcCore",    Vector((0.0, ay - 0.007 * hs, az)), 0.033 * hs, 0.031 * hs, 0.010 * hs, rot_deg(90, 0, 0), mat_cyan, segs=24, bevel=0.001 * hs), "chest")
    hero.attach_rigid_to_bone(_build_torus_ribbon("IMArcInnerRing", Vector((0.0, ay - 0.012 * hs, az)), 0.021 * hs, 0.0045 * hs, 0.004 * hs, rot_deg(90, 0, 0), mat_silver, segs=18), "chest")

    # ICONIC HOVERING REPULSOR-AIM FLIGHT POSE (1-DOF anatomical elbow & knee IK!)
    pose_angles = {
        "pelvis": (-8, -12, 4),
        "spine":  (-5, -10, 0),
        "chest":  (-5, -10, 0),
        "neck":   ( 6,  10, 0),
        "head":   (10,  20, 0),
        "foot.L": (-28, 0, 0),
        "foot.R": (-24, 0, 0),
    }
    ik_targets = {
        "leg.L": {"target": ( 0.24 * hs,  0.04 * hs, 0.44 * hs), "pole": ( 0.34 * hs, -0.78 * hs, 0.72 * hs)},
        "leg.R": {"target": (-0.18 * hs,  0.24 * hs, 0.08 * hs), "pole": (-0.22 * hs, -0.35 * hs, 0.44 * hs)},
        "arm.R": {"target": (-0.40 * hs, -0.66 * hs, 1.24 * hs), "pole": (-0.68 * hs,  0.08 * hs, 1.04 * hs), "hand_euler": (-54, 0, 0)},
        "arm.L": {"target": ( 0.48 * hs,  0.16 * hs, 0.94 * hs), "pole": ( 0.72 * hs,  0.38 * hs, 1.12 * hs), "hand_euler": (-24, 0, 12)},
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.28,
        ik_targets=ik_targets,
        hand_twists={"R": -22.0},
    )

    palm_r_b = hero.get_posed_mesh_bounds(lambda n: n == "IMPalmCore_R")
    hr = bones["hand.R"]
    if (palm_r_b["max"] - palm_r_b["min"]).length > 1e-4:
        rep_p = palm_r_b["center"] + Vector((-0.015, -0.036, 0.0))
    else:
        rep_p = hr["head"].lerp(hr["tail"], 0.62) + Vector((-0.015, -0.045, 0.0))
    hero.add_post_prop(add_sphere_part("IMRepulsorCore", rep_p, 0.030, mat_jet_core, segs=16, rings=10))
    hero.add_post_prop(add_sphere_part("IMRepulsorFlare", rep_p, 0.052, mat_jet_out, segs=16, rings=10))
    hero.add_post_prop(_build_torus_ribbon("IMRepulsorShock", rep_p + Vector((0.0, -0.018, 0.0)), 0.062, 0.008, 0.005, rot_deg(85, 0, -14), mat_cyan, segs=24))

    base_rim_z = 0.038
    pad_top_z = 0.052
    for side in ("L", "R"):
        sole_b = hero.get_posed_mesh_bounds(lambda n, s=side: n == f"IMBoots_Sole_{s}")
        if (sole_b["max"] - sole_b["min"]).length > 1e-4:
            src = Vector((sole_b["center"].x, sole_b["center"].y, sole_b["min"].z + 0.018))
        else:
            ft = bones[f"foot.{side}"]
            src = ft["head"].lerp(ft["tail"], 0.45)
        r_xy = math.hypot(src.x, src.y)
        clamp_s = min(1.0, 0.19 / max(1e-4, r_xy))
        dst = Vector((src.x * clamp_s, src.y * clamp_s, pad_top_z))
        j_vec = dst - src
        j_len = max(0.14, j_vec.length)
        j_mid = (src + dst) * 0.5
        q_jet = Vector((0, 0, -1)).rotation_difference(j_vec.normalized()).to_matrix()

        hero.add_post_prop(add_faceted_cylinder(f"IMJetCore_{side}", j_mid, 0.030, 0.016, j_len, q_jet, mat_jet_core, segs=16, bevel=0.0))
        hero.add_post_prop(add_faceted_cylinder(f"IMJetOuter_{side}", j_mid, 0.058, 0.026, j_len, q_jet, mat_jet_out, segs=16, bevel=0.0))
        for k, frac in enumerate((0.22, 0.50, 0.78)):
            rp = src.lerp(dst, frac)
            r_ring = 0.028 + 0.022 * frac
            hero.add_post_prop(_build_torus_ribbon(f"IMJetShock_{side}_{k}", rp, r_ring, 0.007, 0.004, q_jet, mat_cyan, segs=20))
        hero.add_post_prop(add_faceted_cylinder(f"IMJetWash_{side}", Vector((dst.x, dst.y, pad_top_z + 0.006)), 0.078, 0.064, 0.016, None, mat_jet_out, segs=18, bevel=0.0))

    mat_pad = make_pbr_mat("IMStarkPad", "#2c3748", metallic=0.68, roughness=0.34, coat=0.22, mobile_mat_type=1)
    hero.add_post_prop(_add_diorama_disc("IMBase", 0.315, base_rim_z, mat_pad, segs=24, bevel=0.005))
    hero.add_post_prop(_add_diorama_disc("IMBaseDeck", 0.255, (pad_top_z - base_rim_z) + 0.002, mat_gunmetal, segs=24, z_base=base_rim_z - 0.002, bevel=0.004))
    hero.add_post_prop(_build_torus_ribbon("IMBaseGlowRing", Vector((0, 0, base_rim_z + 0.006)), 0.276, 0.012, 0.012, Matrix.Identity(3), mat_cyan, segs=32))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_ironman", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_ironman",
            os.path.join(models_dir, "hero_ironman.glb"),
            os.path.join(audit_dir, "hero_ironman_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. MAGNETO — SNUG HELMET, UNPINCHED NECK, MATTE SUIT/CAPE, BENT STEEL SPIRAL
# ===========================================================================

def _build_magneto_helmet(hero, hb, mat_crim, mat_purp):
    """Smooth compound-curved satin-metallic crimson Magneto helmet snugly hugging skull & cheekbones
    with sweeping cheek-guards and proud royal-purple central brow crest & curved cheek trim!"""
    sc = hero.total_scale
    hc = hb["center"]
    hw = hb["width"] * 0.5
    eye_z = hb["eye_z"]
    front_y = hb["min_y"]
    back_y = hb["max_y"]
    crown_z = hb["max_z"]
    chin_z = hb["min_z"]

    shell_c = Vector((0.0, hc.y + 0.001 * sc, eye_z + 0.008 * sc))
    rx_dome = hw * 1.035
    ry_front = (shell_c.y - front_y) + 0.001 * sc
    ry_back = (back_y - shell_c.y) + 0.015 * sc
    rz_up = (crown_z - shell_c.z) + 0.011 * sc
    rz_dn = (shell_c.z - chin_z) + 0.010 * sc

    def _phi_max(theta):
        at = abs(theta)
        if at < 0.34:
            t = at / 0.34
            return 1.44 - 0.17 * (t ** 1.15)
        elif at < 0.78:
            t = (at - 0.34) / 0.44
            s = t * t * (3.0 - 2.0 * t)
            return 1.27 + (2.34 - 1.27) * s
        elif at < 1.36:
            t = (at - 0.78) / 0.58
            return 2.34 + 0.14 * math.sin(t * math.pi * 0.65)
        else:
            t = (at - 1.36) / (math.pi - 1.36)
            return 2.46 - 0.16 * math.sin(t * math.pi * 0.75)

    def _helmet_pt(theta, tv):
        pm = _phi_max(theta)
        phi = tv * pm
        sp, cp = math.sin(phi), math.cos(phi)
        st, ct = math.sin(theta), math.cos(theta)
        rz = rz_up if cp >= 0.0 else rz_dn
        z = shell_c.z + cp * rz

        at = abs(theta)
        cheek_snug = 1.0
        if cp < 0.0 and at < 1.48:
            cheek_snug = 1.0 - 0.21 * abs(cp) * (1.0 - at / 1.48)

        x = st * sp * rx_dome * cheek_snug
        ry_use = ry_front if ct >= 0.0 else ry_back
        cheek_fwd = 0.0
        if 0.62 < at < 1.32 and cp < -0.15:
            cheek_fwd = 0.010 * sc * math.sin(((at - 0.62) / 0.70) * math.pi) * abs(cp)
        y = shell_c.y - ct * sp * ry_use * (0.94 + 0.06 * cheek_snug) - cheek_fwd

        if at < 0.30 and 0.15 < tv < 0.90:
            ridge = ((1.0 - at / 0.30) ** 2) * math.sin(tv * math.pi)
            z += ridge * 0.0035 * sc
            y -= ridge * 0.0025 * sc
        return Vector((x, y, z))

    u_segs = 48
    v_segs = 16
    bm = bmesh.new()
    grid = []
    for iv in range(1, v_segs + 1):
        tv = iv / float(v_segs)
        row = [bm.verts.new(_helmet_pt(((iu / float(u_segs)) * 2.0 - 1.0) * math.pi, tv)) for iu in range(u_segs)]
        grid.append(row)

    apex = bm.verts.new(Vector((0.0, shell_c.y + 0.004 * sc, shell_c.z + rz_up + 0.002 * sc)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm.faces.new((apex, grid[0][iu], grid[0][niu]))
    for iv in range(len(grid) - 1):
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            bm.faces.new((grid[iv][iu], grid[iv + 1][iu], grid[iv + 1][niu], grid[iv][niu]))

    helm_obj = _make_mesh_obj("MagHelmetShell", bm, mat_crim, smooth=True)
    _solidify_and_apply(helm_obj, 0.0075 * sc, offset=1.0, subsurf=1)
    hero.attach_rigid_to_bone(helm_obj, "head")

    bm_t = bmesh.new()
    tu_segs = 36
    t_rows = []
    for tv_band, lift in ((0.83, 0.0070 * sc), (0.92, 0.0095 * sc), (1.01, 0.0080 * sc)):
        row = []
        for iu in range(tu_segs + 1):
            u = (iu / float(tu_segs)) * 2.0 - 1.0
            th = u * 1.24
            peak_extra = 0.16 * ((1.0 - min(1.0, abs(u) * 3.0)) ** 2) if tv_band < 0.88 else 0.0
            pt = _helmet_pt(th, max(0.45, tv_band - peak_extra))
            out_n = Vector((pt.x, pt.y - shell_c.y, (pt.z - shell_c.z) * 0.45))
            if out_n.length > 1e-4:
                out_n.normalize()
            row.append(bm_t.verts.new(pt + out_n * lift))
        t_rows.append(row)
    for r_i in range(len(t_rows) - 1):
        for iu in range(tu_segs):
            bm_t.faces.new((t_rows[r_i][iu], t_rows[r_i + 1][iu], t_rows[r_i + 1][iu + 1], t_rows[r_i][iu + 1]))

    trim_obj = _make_mesh_obj("MagHelmetPurpleTrim", bm_t, mat_purp, smooth=True)
    _solidify_and_apply(trim_obj, 0.0055 * sc, offset=1.0)
    hero.attach_rigid_to_bone(trim_obj, "head")

    crest_pts = [_helmet_pt(0.0, tv) + Vector((0.0, -0.008 * sc, 0.003 * sc)) for tv in (0.42, 0.62, 0.80, 0.96)]
    hero.attach_rigid_to_bone(
        add_tapered_curve_mesh("MagHelmetCrestFin", crest_pts, [0.003 * sc, 0.0068 * sc, 0.0085 * sc, 0.005 * sc], mat_purp, segs=6),
        "head",
    )


def build_villain_magneto(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.05,
        hand_styles={"L": "claw", "R": "claw"},
        expression={"style": "stern", "brow": 0.80},
    )

    hb = hero.get_head_bounds()
    hs = hero.total_scale
    hero.shrink_head_for_helmet(amount=0.012, include_face=False, hide_eyes=False)

    c_crimson = hex_rgb01("#991b2b")
    c_crim_d  = hex_rgb01("#6c101e")
    c_purple  = hex_rgb01("#5b21b6")
    c_skin    = hex_rgb01("#dfba9e")
    c_skin_sh = hex_rgb01("#c69d80")
    c_silver  = hex_rgb01("#e2e8f0")
    c_lip     = hex_rgb01("#ad756c")

    def paint_magneto(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_crimson
        ax = np.abs(X)
        trunks = (Z >= 0.760) & (Z <= 0.960) & (ax < 0.200)
        rgb[trunks] = c_purple

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_skin
        # Clean neck skin strictly below jaw down into purple collar seam
        under_helm = is_head & ((Y > -0.038) | (Z > 1.635))
        rgb[under_helm] = c_crimson

        front_h = is_head & (Y < -0.065)
        cheek_sh = front_h & (ax > 0.032) & (ax < 0.062) & (Z > 1.495) & (Z < 1.545)
        rgb[cheek_sh] = c_skin * 0.75 + c_skin_sh * 0.25
        brow_z = 1.594 + 0.006 * np.clip((ax - 0.012) / 0.042, 0.0, 1.0)
        brow = front_h & (ax > 0.009) & (ax < 0.054) & (np.abs(Z - brow_z) < 0.0052) & (Y < -0.102)
        rgb[brow] = c_silver
        rgb[(FS == 8) & (Y < -0.105)] = c_lip
        return rgb

    # Matte-satin comic bodysuit & matte natural skin (ZERO shiny vinyl red plastic!)
    hero.paint_body_uv_texture("villain_magneto", paint_magneto, res=1024, roughness=0.72, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f4f6f9", iris_hex="#60a5fa", pupil_hex="#0c1322")

    # Crisp satin-metallic helmet vs matte-satin purple gear & matte flowing royal-purple cape!
    mat_helm_crim = make_pbr_mat("MagHelmCrimson", "#a11b2c", metallic=0.76, roughness=0.28, coat=0.26, mobile_mat_type=1)
    mat_helm_purp = make_pbr_mat("MagHelmPurple",  "#5b21b6", metallic=0.70, roughness=0.30, coat=0.24, mobile_mat_type=1)
    mat_purp      = make_pbr_mat("MagPurpleGear",  "#5b21b6", metallic=0.04, roughness=0.66, coat=0.0,  mobile_mat_type=0)
    mat_cape      = make_pbr_mat("MagCape",        "#4c1d95", metallic=0.00, roughness=0.82, coat=0.0,  sheen=0.04, mobile_mat_type=0)
    mat_dark_sole = make_pbr_mat("MagBootSole",    "#161322", metallic=0.04, roughness=0.76, coat=0.0,  mobile_mat_type=0)
    mat_steel     = make_pbr_mat("MagTornSteel",   "#8c99ac", metallic=0.90, roughness=0.30, coat=0.18, mobile_mat_type=1)
    mat_rebar     = make_pbr_mat("MagRebar",       "#576273", metallic=0.84, roughness=0.40, coat=0.10, mobile_mat_type=1)
    mat_mag_ring  = make_pbr_mat("MagFieldRing",   "#e879f9", metallic=0.0,  roughness=0.14, coat=0.0,  emission_hex="#d946ef", emission_strength=3.0, alpha=0.56, mobile_mat_type=4)
    mat_mag_core  = make_pbr_mat("MagFieldCore",   "#f5d0fe", metallic=0.0,  roughness=0.10, coat=0.0,  emission_hex="#e879f9", emission_strength=4.2, mobile_mat_type=3)

    _build_magneto_helmet(hero, hb, mat_helm_crim, mat_helm_purp)

    hero.build_fitted_boots(
        "MagBoots", mat_purp, top_z=0.385, cuff_flare=0.015, sole_mat=mat_dark_sole,
    )
    hero.extract_shell(
        "MagGauntlets",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 1.015),
        mat_purp, offset=0.005, thickness=0.008, cuff_z_band=(0.965, 1.015), cuff_flare=0.015, smooth_iters=2,
    )
    hero.extract_shell(
        "MagBelt",
        lambda rx, ry, rz, fs: (0.935 <= rz <= 0.992) and (abs(rx) < 0.195),
        mat_purp, offset=0.009, thickness=0.011, smooth_iters=2,
    )
    # Clean tailored purple shoulder yoke strictly on upper chest & traps (stays BELOW neck skin so ZERO pinch!)
    hero.extract_shell(
        "MagShoulderYoke",
        lambda rx, ry, rz, fs: (1.318 <= rz <= 1.404) and (abs(rx) < 0.225) and (fs in (1, 20, 21)),
        mat_purp, offset=0.009, thickness=0.011, smooth_iters=4,
    )
    # Clean sculpted collar rim strictly around the back & sides of lower neck (leaves front throat 100% smooth & unpinched!)
    hero.extract_shell(
        "MagCollarTrim",
        lambda rx, ry, rz, fs: (1.388 <= rz <= 1.418) and (abs(rx) < 0.145) and (ry > -0.055) and (fs in (1, 20, 21)),
        mat_purp, offset=0.014, thickness=0.009, smooth_iters=4,
    )
    body_vs = [v.co for v in hero.body.data.vertices]
    bz = 0.962 * hs
    near_b = [p.y for p in body_vs if abs(p.z - bz) < 0.03 * hs and abs(p.x) < 0.03 * hs and p.y < 0]
    by_b = (min(near_b) if near_b else -0.13 * hs) - 0.021 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("MagBuckle", Vector((0.0, by_b, bz)), (0.068 * hs, 0.022 * hs, 0.052 * hs), None, mat_purp, bevel=0.005 * hs),
        "pelvis",
    )

    # COMMANDING ASYMMETRIC LEVITATION POSE (gentle anatomical neck/head twist -> ZERO neck skin fold! + 1-DOF elbow IK!)
    pose_angles = {
        "pelvis": ( 6, -12, 3),
        "spine":  ( 4,  -9, 0),
        "chest":  ( 3,  -7, 0),
        "neck":   (-2,   9, 0),
        "head":   (-4,  14, 0),
        "foot.L": (-26, 0, 0),
        "foot.R": (-24, 0, 0),
    }
    ik_targets = {
        "leg.L": {"target": ( 0.22 * hs, -0.06 * hs, 0.36 * hs), "pole": ( 0.30 * hs, -0.72 * hs, 0.64 * hs)},
        "leg.R": {"target": (-0.18 * hs,  0.16 * hs, 0.08 * hs), "pole": (-0.22 * hs, -0.35 * hs, 0.44 * hs)},
        "arm.R": {"target": (-0.42 * hs, -0.54 * hs, 1.30 * hs), "pole": (-0.68 * hs,  0.14 * hs, 1.06 * hs), "hand_euler": (-18, 0, -10)},
        "arm.L": {"target": ( 0.44 * hs, -0.26 * hs, 0.98 * hs), "pole": ( 0.72 * hs,  0.24 * hs, 1.06 * hs), "hand_euler": (-16, 0,  14)},
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.86,
        floor_z=0.26,
        ik_targets=ik_targets,
    )

    # NEW SHOULDER-DRAPED MATTE ROYAL-PURPLE CAPE (seated 100% flush INSIDE purple shoulder yoke — ZERO floating collar wings!)
    nk_m = bones["neck"]["head"] - Vector((0.0, 0.0, 0.064))
    sh_lm = bones["uarm.L"]["head"] - Vector((0.0, 0.0, 0.052))
    sh_rm = bones["uarm.R"]["head"] - Vector((0.0, 0.0, 0.052))
    cape = build_flowing_cape(
        "MagCapeMesh", sh_lm, sh_rm, nk_m,
        mat_cape, length=1.30, top_w_mult=0.84, bot_w=1.04, back_sweep=0.44, side_sway=0.18,
        folds=6, fold_amp=0.052, thickness=0.012, floor_clear=0.05, shoulder_drape=True,
    )
    enforce_body_clearance(cape, [hero.body], min_gap=0.016, push_bias=Vector((0.0, 1.0, 0.0)), smooth_iters=2, pin_top_z=nk_m.z - 0.02)
    hero.add_post_prop(cape)

    # DRAMATIC BENT STEEL I-BEAMS, SHATTERED REBAR & CONCENTRIC MAGNETIC ENERGY RINGS
    base_h = 0.054
    mat_base = make_pbr_mat("MagIndustrialBase", "#2a3240", metallic=0.15, roughness=0.72, coat=0.0, mobile_mat_type=0)
    mat_conc = make_pbr_mat("MagCrackedRock",    "#3d4552", metallic=0.00, roughness=0.88, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(_add_diorama_disc("MagBase", 0.315, base_h, mat_base, segs=16))

    for k, (rx, ry, sx, sy, sz, yaw) in enumerate([
        (-0.12, -0.10, 0.14, 0.12, 0.045,  22),
        ( 0.14,  0.08, 0.16, 0.11, 0.052, -35),
        (-0.04,  0.14, 0.13, 0.10, 0.038,  58),
    ]):
        hero.add_post_prop(add_faceted_box(
            f"MagRubble_{k}", Vector((rx, ry, base_h + sz * 0.42)),
            (sx, sy, sz), rot_deg(8 * (k - 1), -6 * k, yaw), mat_conc, bevel=0.008,
        ))

    beam1_pts = [
        Vector((-0.20, -0.16, base_h + 0.01)),
        Vector((-0.27, -0.08, 0.17)),
        Vector((-0.32,  0.00, 0.34)),
        Vector((-0.31, -0.14, 0.52)),
        Vector((-0.37, -0.30, 0.72)),
    ]
    hero.add_post_prop(_add_bent_ibeam("MagIBeam_MainSpiral", beam1_pts, 0.072, 0.062, 0.012, 0.011, mat_steel, twist_total_deg=54.0))

    beam2_pts = [
        Vector(( 0.22, -0.14, base_h + 0.01)),
        Vector(( 0.28,  0.02, 0.16)),
        Vector(( 0.26,  0.17, 0.32)),
        Vector(( 0.16,  0.24, 0.48)),
    ]
    hero.add_post_prop(_add_bent_ibeam("MagIBeam_LeftArc", beam2_pts, 0.064, 0.056, 0.011, 0.010, mat_steel, twist_total_deg=-42.0))

    beam3_pts = [
        Vector((-0.14,  0.20, base_h + 0.01)),
        Vector((-0.25,  0.22, 0.16)),
        Vector((-0.31,  0.13, 0.30)),
    ]
    hero.add_post_prop(_add_bent_ibeam("MagIBeam_RearStub", beam3_pts, 0.058, 0.050, 0.010, 0.009, mat_steel, twist_total_deg=28.0))

    rebar_specs = [
        (0.0,   0.23, 0.06, 0.50,  1.2), (1.15,  0.25, 0.08, 0.58,  1.4),
        (2.35,  0.22, 0.07, 0.44,  1.1), (3.50,  0.26, 0.06, 0.65,  1.5),
        (4.65,  0.24, 0.09, 0.52,  1.3), (5.55,  0.21, 0.06, 0.38,  1.0),
    ]
    for ri, (a0, rad0, z0, z1, sweep) in enumerate(rebar_specs):
        r_pts = []
        for k in range(7):
            t = k / 6.0
            ang = a0 + sweep * t
            r = rad0 + 0.055 * math.sin(t * math.pi)
            zz = z0 + (z1 - z0) * t
            r_pts.append(Vector((math.cos(ang) * r, math.sin(ang) * r, zz)))
        hero.add_post_prop(add_tapered_curve_mesh(f"MagRebar_{ri}", r_pts, 0.0085, mat_rebar, segs=6))

    ring_specs = [
        (Vector(( 0.00,  0.00, 0.115)), 0.265, 0.022, 0.007, rot_deg(  8, -10,  15), 1.00, 0.008, mat_mag_ring),
        (Vector(( 0.00,  0.00, 0.120)), 0.265, 0.006, 0.004, rot_deg(  8, -10,  15), 1.00, 0.008, mat_mag_core),
        (Vector(( 0.01, -0.01, 0.215)), 0.295, 0.020, 0.006, rot_deg(-12,  14,  60), 0.85, 0.010, mat_mag_ring),
        (Vector(( 0.01, -0.01, 0.220)), 0.295, 0.005, 0.003, rot_deg(-12,  14,  60), 0.85, 0.010, mat_mag_core),
        (Vector((-0.02,  0.02, 0.345)), 0.315, 0.016, 0.005, rot_deg( 14,  18, 130), 0.78, 0.012, mat_mag_ring),
    ]
    for idx, (rc, rad, bw, bt, rm, af, wa, mat_r) in enumerate(ring_specs):
        hero.add_post_prop(_build_torus_ribbon(f"MagFieldRing_{idx}", rc, rad, bw, bt, rm, mat_r, segs=36, arc_frac=af, wave_amp=wa))

    for side, r_scale in (("R", 1.0), ("L", 0.85)):
        hb_p = bones[f"hand.{side}"]
        h_dir = (hb_p["tail"] - hb_p["head"]).normalized()
        h_c = hb_p["tail"] + h_dir * 0.025 + Vector((0.0, -0.015, 0.010))
        q_h = Vector((0, 0, 1)).rotation_difference(h_dir).to_matrix()
        hero.add_post_prop(_build_torus_ribbon(f"MagHandField_{side}", h_c, 0.072 * r_scale, 0.012, 0.005, q_h @ rot_deg(18, -12, 0), mat_mag_ring, segs=24, wave_amp=0.005))
        hero.add_post_prop(_build_torus_ribbon(f"MagHandCore_{side}",  h_c, 0.056 * r_scale, 0.005, 0.003, q_h @ rot_deg(-16, 22, 40), mat_mag_core, segs=24, arc_frac=0.82, wave_amp=0.004))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("villain_magneto", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_magneto",
            os.path.join(models_dir, "villain_magneto.glb"),
            os.path.join(audit_dir, "villain_magneto_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


def main():
    models_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "public", "models"))
    mobile_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "mobile_meshes"))
    audit_dir  = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "qa-artifacts", "studio_heroes"))

    only = None
    for a in sys.argv:
        if a.startswith("--only="):
            only = set(x.strip() for x in a.split("=", 1)[1].split(",") if x.strip())

    tasks = [
        ("villain_doom",    build_villain_doom),
        ("hero_ironman",    build_hero_ironman),
        ("villain_magneto", build_villain_magneto),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 3] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 3] DONE!")


if __name__ == "__main__":
    main()
