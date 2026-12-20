"""
HERO-TABLETOP — Studio Heroes Group 4 (Blender 5.2.1):
  1. villain_thanos  (Colossal Mad Titan w/ Physically Mounted 6-Stone Infinity Gauntlet & Clean Gold Armor)
  2. villain_venom   (Predatory Symbiote Crouch w/ Rooted Back Tendrils, Alien Skull, Gaping Fanged Maw & Tongue)
  3. villain_goblin  (Manic Glider Surfing Crouch w/ Carved Jack-o'-Lantern Pumpkin Bomb & Bat-Wing Glider)
"""

import math
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
    FS_NOSE,
    FS_TOES_ALL,
    StudioHero,
    add_sphere_part,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpting Helpers for Group 4
# ---------------------------------------------------------------------------

def _catmull_rom(pts, samples_per_seg=4):
    """Smooth Catmull-Rom spline interpolation through control points."""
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
    segs=10,
    samples_per_seg=4,
    aspect=(1.0, 1.0),
    twist_turns=0.0,
    crease_depth=0.0,
    cap_start=True,
    cap_end=True,
    wave_amp=0.0,
    wave_freq=3.0,
):
    """Build a silky-smooth multi-station organic tapered tube along a Catmull-Rom curve."""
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
            if crease_depth > 1e-5 and sa > 0.4:
                r_mod -= crease_depth * ((sa - 0.4) / 0.6) ** 2 * (1.0 - abs(ca))
            v = pt + (ax_r * (ca * aspect[0]) + ay_r * (sa * aspect[1])) * (rad * r_mod)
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
        tip_v = bm.verts.new(pts[-1] + tip_dir * (rads[-1] * 0.9))
        for k in range(segs):
            nk = (k + 1) % segs
            bm.faces.new((rings[-1][k], rings[-1][nk], tip_v))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def _basis_from_normal(n_vec, up_hint=Vector((0, 0, 1))):
    """Orthonormal 3x3 matrix whose local +Z aligns with `n_vec`."""
    z = Vector(n_vec).normalized()
    h = Vector(up_hint)
    if abs(z.dot(h.normalized())) > 0.96:
        h = Vector((1, 0, 0))
    x = h.cross(z).normalized()
    y = z.cross(x).normalized()
    return Matrix((
        (x.x, y.x, z.x),
        (x.y, y.y, z.y),
        (x.z, y.z, z.z),
    ))


def _build_infinity_stone_with_bezel(name, center, dorsal_n, along_axis, rad, aspect_xy, stone_mat, bezel_mat, hs):
    """Build a faceted glowing Infinity Stone seated inside a raised golden bezel ring."""
    rot3 = _basis_from_normal(dorsal_n, along_axis)
    rot4 = rot3.to_4x4()

    # 1. Raised golden bezel socket collar (extends slightly inward into gauntlet so ZERO floating gap!)
    bm_bz = bmesh.new()
    segs = 12
    r_in = rad * 0.92
    r_out = rad * 1.24
    z_bot = -0.008 * hs
    z_mid = 0.0018 * hs
    z_top = 0.0044 * hs
    ax, ay = aspect_xy

    ring_bot, ring_mid, ring_top, ring_in = [], [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        ring_bot.append(bm_bz.verts.new(Vector((ca * r_out * 1.06 * ax, sa * r_out * 1.06 * ay, z_bot))))
        ring_mid.append(bm_bz.verts.new(Vector((ca * r_out * ax,        sa * r_out * ay,        z_mid))))
        ring_top.append(bm_bz.verts.new(Vector((ca * r_in * 1.08 * ax, sa * r_in * 1.08 * ay,  z_top))))
        ring_in.append(bm_bz.verts.new(Vector((ca * r_in * 0.85 * ax,  sa * r_in * 0.85 * ay,  z_bot * 0.3))))

    for k in range(segs):
        nk = (k + 1) % segs
        bm_bz.faces.new((ring_bot[k], ring_bot[nk], ring_mid[nk], ring_mid[k]))
        bm_bz.faces.new((ring_mid[k], ring_mid[nk], ring_top[nk], ring_top[k]))
        bm_bz.faces.new((ring_top[k], ring_top[nk], ring_in[nk], ring_in[k]))
    bm_bz.faces.new(list(reversed(ring_bot)))
    bmesh.ops.transform(bm_bz, matrix=Matrix.Translation(center) @ rot4, verts=bm_bz.verts)
    bmesh.ops.recalc_face_normals(bm_bz, faces=bm_bz.faces)
    md_bz = bpy.data.meshes.new(f"{name}_Bezel")
    bm_bz.to_mesh(md_bz)
    bm_bz.free()
    o_bz = bpy.data.objects.new(f"{name}_Bezel", md_bz)
    link_obj(o_bz)
    o_bz.data.materials.append(bezel_mat)
    set_smooth(o_bz)

    # 2. Cut faceted glowing Infinity Stone dome sitting proudly inside bezel!
    bm_st = bmesh.new()
    s_segs = 10
    r_base = rad * 0.96
    r_crown = rad * 0.68
    z_s0 = -0.002 * hs
    z_s1 = rad * 0.44
    z_s2 = rad * 0.86
    rb, rm, rt = [], [], []
    for k in range(s_segs):
        a = 2.0 * math.pi * k / s_segs
        ca, sa = math.cos(a), math.sin(a)
        rb.append(bm_st.verts.new(Vector((ca * r_base * ax,  sa * r_base * ay,  z_s0))))
        rm.append(bm_st.verts.new(Vector((ca * r_base * ax,  sa * r_base * ay,  z_s1))))
        rt.append(bm_st.verts.new(Vector((ca * r_crown * ax, sa * r_crown * ay, z_s2))))
    apex = bm_st.verts.new(Vector((0.0, 0.0, rad * 1.00)))
    for k in range(s_segs):
        nk = (k + 1) % s_segs
        bm_st.faces.new((rb[k], rb[nk], rm[nk], rm[k]))
        bm_st.faces.new((rm[k], rm[nk], rt[nk], rt[k]))
        bm_st.faces.new((rt[k], rt[nk], apex))
    bm_st.faces.new(list(reversed(rb)))
    bmesh.ops.transform(bm_st, matrix=Matrix.Translation(center) @ rot4, verts=bm_st.verts)
    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    md_st = bpy.data.meshes.new(f"{name}_Gem")
    bm_st.to_mesh(md_st)
    bm_st.free()
    o_st = bpy.data.objects.new(f"{name}_Gem", md_st)
    link_obj(o_st)
    o_st.data.materials.append(stone_mat)
    for p in o_st.data.polygons:
        p.use_smooth = False
    return o_bz, o_st


def _add_diorama_disc(name, radius, height, mat, segs=16, z_base=0.0, bevel=0.010, center_xy=(0.0, 0.0)):
    return add_faceted_cylinder(
        name, Vector((center_xy[0], center_xy[1], z_base + height * 0.5)),
        radius * 1.03, radius, height, None, mat, segs=segs, bevel=bevel, smooth=False,
    )


# ===========================================================================
# 1. THANOS (Colossal Mad Titan — Physically Mounted 6-Stone Infinity Gauntlet!)
# ===========================================================================
def build_villain_thanos(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=0.98,
        hand_styles={"L": "fist", "R": "fist"},
        expression={"style": "stern", "brow": 0.90, "chin_ridges": True},
    )

    c_purple  = hex_rgb01("#7e4fa6")
    c_purp_sh = hex_rgb01("#4c286c")
    c_cobalt  = hex_rgb01("#16327a")
    c_cobalt2 = hex_rgb01("#10245c")
    c_gold    = hex_rgb01("#e2b134")
    c_lip     = hex_rgb01("#5c3178")

    def paint_thanos(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        side_panel = (np.abs(X) > 0.12) & (Z > 0.72) & (Z < 1.24)
        rgb[:] = c_cobalt
        rgb[side_panel] = c_cobalt2

        # Exposed cosmic-purple Titan head, neck, bare biceps AND upper elbows/forearms cleanly meeting gold gauntlets!
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_uarm = np.isin(FS, [20, 21]) & (Z < 1.33)
        is_upper_farm = ((FS == 12) & (Z >= 1.028)) | ((FS == 11) & (Z >= 1.025))
        rgb[is_head | is_uarm | is_upper_farm] = c_purple

        # Signature dark-purple vertical Titan chin ridges & fierce stern brow!
        front_h = is_head & (Y < -0.095)
        ax = np.abs(X)
        chin_zone = front_h & (Z > 1.448) & (Z < 1.495) & (ax < 0.048)
        groove = np.cos(X * 460.0) < -0.32
        rgb[chin_zone & groove] = c_purp_sh
        brow = front_h & (ax > 0.008) & (ax < 0.056) & (np.abs(Z - 1.596) < 0.006)
        rgb[brow] = c_purp_sh
        rgb[(FS == 8) & (Y < -0.105)] = c_lip

        # Golden gauntlets base on BOTH hands & lower forearms (matches clean below-elbow cuff!)
        is_gaunt_l = np.isin(FS, list(FS_HAND_L_ALL)) | ((FS == 12) & (Z < 1.038))
        is_gaunt_r = np.isin(FS, list(FS_HAND_R_ALL)) | ((FS == 11) & (Z < 1.038))
        rgb[is_gaunt_l | is_gaunt_r] = c_gold

        # Subtle gold armor seam piping down outer cobalt thighs
        thigh_stripe = np.isin(FS, [23, 24]) & (np.abs(Y) < 0.020) & (ax > 0.165)
        rgb[thigh_stripe] = c_gold

        return rgb

    hero.paint_body_uv_texture("villain_thanos", paint_thanos, res=1024, roughness=0.72, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#a5f3fc", glow_strength=2.5)

    mat_gold      = make_pbr_mat("ThanosGold",     "#e5b336", metallic=0.92, roughness=0.20, coat=0.45, mobile_mat_type=1)
    mat_gold_dark = make_pbr_mat("ThanosGoldTrim", "#b8861e", metallic=0.90, roughness=0.26, coat=0.35, mobile_mat_type=1)
    mat_cobalt    = make_pbr_mat("ThanosCobalt",   "#173585", metallic=0.42, roughness=0.28, coat=0.32, mobile_mat_type=0)
    mat_dark_sole = make_pbr_mat("ThanosSole",     "#131722", metallic=0.20, roughness=0.62, mobile_mat_type=0)

    hs = hero.total_scale

    # Tuck skull top/back/ears slightly inward under the sculpted Mad Titan helmet (keeps face 100% crisp!)
    hero.shrink_head_for_helmet(amount=0.009, include_face=False, hide_eyes=False)
    hb = hero.get_head_bounds()

    # 1. CLEAN SMOOTH-BOUNDARY GOLDEN MAD TITAN CUIRASS + FLUSH CONFORMED SHOULDER PAULDRONS (ZERO floating pads!)
    hero.extract_shell(
        "ThanosChestCuirass",
        lambda rx, ry, rz, fs: (
            (1.155 <= rz <= 1.402)
            and (abs(rx) < 0.225)
            and (fs in (1, 20, 21))
            and not (ry < -0.05 and rz > 1.355 and abs(rx) < 0.068)
        ),
        mat_gold, offset=0.008, thickness=0.012, smooth_iters=3,
    )
    # Raised layered golden armored shoulder pauldrons conformed 100% flush onto his deltoids via Bone-Heat weights!
    hero.extract_shell(
        "ThanosPauldrons",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (rz >= 1.258) and (abs(rx) > 0.140),
        mat_gold, offset=0.015, thickness=0.015, cuff_z_band=(1.258, 1.335), cuff_flare=0.010, smooth_iters=3,
    )
    # Subtle antique-gold raised pauldron trim bands along the outer shoulder cap edge
    hero.extract_shell(
        "ThanosPauldronTrim",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (1.258 <= rz <= 1.292) and (abs(rx) > 0.155),
        mat_gold_dark, offset=0.022, thickness=0.009, smooth_iters=2,
    )
    # Armored waist belt
    hero.extract_shell(
        "ThanosBelt",
        lambda rx, ry, rz, fs: (0.925 <= rz <= 1.015) and (abs(rx) < 0.23) and (fs in (1, 18, 19)),
        mat_gold, offset=0.011, thickness=0.014, smooth_iters=3,
    )

    # 2. CLEAN BEVELED ROYAL-BLUE SHIELD/DIAMOND CHEST EMBLEM PLATE + GOLD FRAME (mounted flush on sternum!)
    chest_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (1 in hero.vert_fs[vi])
        and (1.175 * hs < v.co.z < 1.345 * hs)
        and (abs(v.co.x) < 0.095 * hs)
        and (v.co.y < -0.05 * hs)
    ]
    stern_y = (min(p.y for p in chest_pts) - 0.018 * hs) if chest_pts else (-0.175 * hs)
    stern_z = 1.260 * hs

    def _build_shield_plate(pname, scale_xy, y_off, thick, mat_p):
        outline = [
            ( 0.000,  0.088),
            ( 0.072,  0.070),
            ( 0.084,  0.016),
            ( 0.058, -0.058),
            ( 0.000, -0.092),
            (-0.058, -0.058),
            (-0.084,  0.016),
            (-0.072,  0.070),
        ]
        bm_s = bmesh.new()
        vf, vb = [], []
        for ox, oz in outline:
            sx = ox * scale_xy * hs
            sz = oz * scale_xy * hs
            cy = (ox * ox * 1.85 + max(0.0, -oz) * 0.14) * hs
            vf.append(bm_s.verts.new(Vector((sx, stern_y + y_off + cy, stern_z + sz))))
            vb.append(bm_s.verts.new(Vector((sx * 0.96, stern_y + y_off + cy + thick * hs, stern_z + sz * 0.96))))
        cf = bm_s.verts.new(Vector((0.0, stern_y + y_off - 0.006 * hs, stern_z)))
        cb = bm_s.verts.new(Vector((0.0, stern_y + y_off + thick * hs, stern_z)))
        n = len(outline)
        for k in range(n):
            nk = (k + 1) % n
            bm_s.faces.new((cf, vf[nk], vf[k]))
            bm_s.faces.new((cb, vb[k], vb[nk]))
            bm_s.faces.new((vf[k], vf[nk], vb[nk], vb[k]))
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        md_s = bpy.data.meshes.new(pname)
        bm_s.to_mesh(md_s)
        bm_s.free()
        os_ = bpy.data.objects.new(pname, md_s)
        link_obj(os_)
        os_.data.materials.append(mat_p)
        set_smooth(os_)
        hero.attach_rigid_to_bone(os_, "chest")
        return os_

    _build_shield_plate("ThanosChestFrameGold", 1.12, 0.002 * hs, 0.024, mat_gold_dark)
    _build_shield_plate("ThanosChestEmblemBlue", 0.95, -0.006 * hs, 0.018, mat_cobalt)

    # 3. CLEAN SCULPTED HARD-SURFACE MAD TITAN GOLDEN HELMET (ZERO jagged face cutout!)
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    eye_z = hb["eye_z"]

    bm_h = bmesh.new()
    u_segs = 28
    v_segs = 14
    h_grid = []
    for iv in range(v_segs + 1):
        tv = iv / float(v_segs)
        row = []
        for iu in range(u_segs):
            ang = 2.0 * math.pi * iu / u_segs
            ca, sa = math.cos(ang), math.sin(ang)
            front_w = max(0.0, ca)
            brow_rim_z = eye_z + (0.020 + 0.014 * (1.0 - front_w ** 4) - 0.008 * (front_w ** 6)) * hs
            side_rim_z = hb["min_z"] + hh * 0.24
            back_rim_z = hb["min_z"] + hh * 0.16
            if ca > 0.42:
                t_fc = min(1.0, (ca - 0.42) / 0.26)
                t_fc = t_fc * t_fc * (3.0 - 2.0 * t_fc)
                rim_z = side_rim_z * (1.0 - t_fc) + brow_rim_z * t_fc
            elif ca > -0.25:
                rim_z = side_rim_z
            else:
                t_sb = min(1.0, (-ca - 0.25) / 0.55)
                rim_z = side_rim_z * (1.0 - t_sb) + back_rim_z * t_sb

            z_top = hb["max_z"] + 0.013 * hs
            phi = tv * (math.pi * 0.52)
            pz = z_top - (z_top - rim_z) * (1.0 - math.cos(phi))
            rad_env = math.sin(phi) ** 0.72
            rx_h = (hw + 0.015 * hs) * rad_env
            ry_h = (hd + 0.016 * hs) * rad_env
            visor_fwd = 0.010 * hs * (tv ** 2) * (front_w ** 2)
            px = sa * rx_h
            py = hc.y - ca * ry_h - visor_fwd
            row.append(bm_h.verts.new(Vector((px, py, pz))))
        h_grid.append(row)

    for iv in range(v_segs):
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            bm_h.faces.new((h_grid[iv][iu], h_grid[iv][niu], h_grid[iv + 1][niu], h_grid[iv + 1][iu]))
    apex_v = bm_h.verts.new(Vector((0.0, hc.y, hb["max_z"] + 0.015 * hs)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_h.faces.new((apex_v, h_grid[0][niu], h_grid[0][iu]))

    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    md_h = bpy.data.meshes.new("ThanosHelmetDome")
    bm_h.to_mesh(md_h)
    bm_h.free()
    o_helm = bpy.data.objects.new("ThanosHelmetDome", md_h)
    link_obj(o_helm)
    o_helm.data.materials.append(mat_gold)
    sol = o_helm.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.011 * hs
    sol.offset = 1.0
    sol.use_even_offset = False
    apply_modifiers(o_helm)
    set_smooth(o_helm)
    hero.attach_rigid_to_bone(o_helm, "head")

    # Central Golden Helmet Fin Crest + Sculpted Ear Guard Medallions
    bm_cr = bmesh.new()
    crest_prof = [
        (hb["min_y"] + 0.008 * hs, hb["max_z"] - 0.025 * hs, 0.013 * hs, 0.020 * hs),
        (hc.y - hd * 0.52,         hb["max_z"] + 0.004 * hs, 0.015 * hs, 0.036 * hs),
        (hc.y,                     hb["max_z"] + 0.010 * hs, 0.016 * hs, 0.044 * hs),
        (hc.y + hd * 0.56,         hb["max_z"] + 0.002 * hs, 0.014 * hs, 0.038 * hs),
        (hb["max_y"] + 0.012 * hs, hb["max_z"] - 0.045 * hs, 0.010 * hs, 0.022 * hs),
    ]
    c_rings = []
    for cy, cz, hw_c, h_c in crest_prof:
        c_rings.append([
            bm_cr.verts.new(Vector((-hw_c,        cy, cz - 0.010 * hs))),
            bm_cr.verts.new(Vector(( hw_c,        cy, cz - 0.010 * hs))),
            bm_cr.verts.new(Vector(( hw_c * 0.65, cy, cz + h_c))),
            bm_cr.verts.new(Vector((-hw_c * 0.65, cy, cz + h_c))),
        ])
    for i in range(len(c_rings) - 1):
        ra, rb = c_rings[i], c_rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm_cr.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_cr.faces.new(list(reversed(c_rings[0])))
    bm_cr.faces.new(c_rings[-1])
    bmesh.ops.recalc_face_normals(bm_cr, faces=bm_cr.faces)
    md_cr = bpy.data.meshes.new("ThanosHelmCrest")
    bm_cr.to_mesh(md_cr)
    bm_cr.free()
    o_cr = bpy.data.objects.new("ThanosHelmCrest", md_cr)
    link_obj(o_cr)
    o_cr.data.materials.append(mat_gold)
    set_smooth(o_cr)
    hero.attach_rigid_to_bone(o_cr, "head")

    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        eg = add_faceted_cylinder(
            f"ThanosHelmEar_{sname}",
            Vector((sgn * (hw + 0.014 * hs), hc.y + 0.005 * hs, eye_z - 0.012 * hs)),
            0.026 * hs, 0.022 * hs, 0.016 * hs,
            rot_deg(0, sgn * 90, 0), mat_gold_dark, segs=10, bevel=0.003,
        )
        hero.attach_rigid_to_bone(eg, "head")

    # 4. LAYERED COBALT-AND-GOLD ARMORED BATTLE-SKIRT TASSETS + BELT BUCKLE (CLEAN CLEARANCE OVER FLEXED THIGHS!)
    pel_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (18 in hero.vert_fs[vi]) and (0.90 * hs < v.co.z < 1.00 * hs)
    ]
    pel_min_y = min((p.y for p in pel_pts), default=-0.145 * hs)
    pel_max_x = max((abs(p.x) for p in pel_pts), default=0.195 * hs)

    buckle = add_faceted_box(
        "ThanosBeltBuckle",
        Vector((0.0, pel_min_y - 0.022 * hs, 0.968 * hs)),
        (0.088 * hs, 0.028 * hs, 0.072 * hs), None, mat_gold_dark, bevel=0.006,
    )
    hero.attach_rigid_to_bone(buckle, "pelvis")

    def _build_curved_tasset(tname, ang_start, ang_end, z_top, z_bot, r_top, r_bot, thick, mat_t, bone_name="pelvis"):
        bm_t = bmesh.new()
        u_s, v_s = 8, 5
        grid = []
        for iv in range(v_s + 1):
            tv = iv / float(v_s)
            z = z_top + (z_bot - z_top) * tv
            rad = r_top + (r_bot - r_top) * (tv ** 0.80)
            w_taper = 1.0 - 0.14 * (tv ** 2)
            a_mid = 0.5 * (ang_start + ang_end)
            a_hw = 0.5 * (ang_end - ang_start) * w_taper
            row = []
            for iu in range(u_s + 1):
                tu = (iu / float(u_s)) * 2.0 - 1.0
                ang = a_mid + tu * a_hw
                px = math.sin(ang) * rad * 1.14
                py = -0.015 * hs - math.cos(ang) * rad * 0.94
                z_pt = z - 0.028 * hs * (tv ** 1.4) * (1.0 - abs(tu))
                row.append(bm_t.verts.new(Vector((px, py, z_pt))))
            grid.append(row)
        for iv in range(v_s):
            for iu in range(u_s):
                bm_t.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
        bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
        md_t = bpy.data.meshes.new(tname)
        bm_t.to_mesh(md_t)
        bm_t.free()
        ot = bpy.data.objects.new(tname, md_t)
        link_obj(ot)
        ot.data.materials.append(mat_t)
        sol = ot.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = thick * hs
        sol.offset = 1.0
        sol.use_even_offset = False
        apply_modifiers(ot)
        set_smooth(ot)
        hero.attach_rigid_to_bone(ot, bone_name)
        return ot

    r_hip = max(abs(pel_min_y) + 0.026 * hs, pel_max_x * 0.94)
    # Front cobalt center battle-skirt tabard + gold border (skinned to pelvis, flared clear of thighs!)
    _build_curved_tasset("ThanosTassetFrontGold", -0.37, 0.37, 0.955 * hs, 0.585 * hs, r_hip + 0.004 * hs, r_hip + 0.056 * hs, 0.010, mat_gold, "pelvis")
    _build_curved_tasset("ThanosTassetFrontBlue", -0.30, 0.30, 0.945 * hs, 0.610 * hs, r_hip + 0.012 * hs, r_hip + 0.064 * hs, 0.008, mat_cobalt, "pelvis")
    # Left & Right armored hip tassets contoured sleekly to V-taper while clearing flexed thighs!
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        a0, a1 = (0.72, 1.50) if sgn > 0 else (-1.50, -0.72)
        _build_curved_tasset(f"ThanosHipTassetGold_{sname}", a0, a1, 0.952 * hs, 0.725 * hs, r_hip + 0.014 * hs, r_hip + 0.064 * hs, 0.010, mat_gold, "pelvis")
        a0i, a1i = (0.82, 1.40) if sgn > 0 else (-1.40, -0.82)
        _build_curved_tasset(f"ThanosHipTassetBlue_{sname}", a0i, a1i, 0.940 * hs, 0.746 * hs, r_hip + 0.022 * hs, r_hip + 0.070 * hs, 0.008, mat_cobalt, "pelvis")

    # 5. FITTED ARMORED TITAN BOOTS (ZERO BARE GOLDEN TOES!) + CONFORMED ARMORED KNEE GUARDS (ZERO clipping!)
    hero.build_fitted_boots(
        "ThanosBoots", mat_gold, top_z=0.39, cuff_flare=0.014,
        sole_mat=mat_dark_sole, trim_mat=mat_cobalt, trim_band=0.026, armor_style=True,
    )
    hero.extract_shell(
        "ThanosKneeGuards",
        lambda rx, ry, rz, fs: (fs in (15, 16, 23, 24)) and (0.415 <= rz <= 0.495) and (ry < -0.015),
        mat_gold, offset=0.012, thickness=0.011, smooth_iters=2,
    )

    # 6. GOLDEN GAUNTLETS + ALL 6 INFINITY STONES PHYSICALLY MOUNTED ON LEFT GAUNTLET KNUCKLES (REST SPACE -> hand.L!)
    hero.extract_shell(
        "ThanosRightGaunt",
        lambda rx, ry, rz, fs: (fs in FS_HAND_R_ALL) or ((fs == 11) and rz < 1.032),
        mat_gold, offset=0.005, thickness=0.009, cuff_z_band=(0.985, 1.032), cuff_flare=0.012, smooth_iters=2,
    )
    hero.extract_shell(
        "InfinityGauntlet",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or ((fs == 12) and rz < 1.032),
        mat_gold, offset=0.005, thickness=0.009, cuff_z_band=(0.985, 1.032), cuff_flare=0.011, smooth_iters=2,
    )

    hf = hero.get_hand_frame("L")
    kn = hf["knuckles"]
    dn = hf["dorsal_normal"]
    fd = hf["finger_dir"]

    # Physically mount ALL 6 faceted blazing Infinity Stones + gold bezel rings directly on Left Gauntlet knuckles!
    stone_specs = [
        ("Power",   "#a855f7", kn["pinky"]     + dn * (0.016 * hs), 0.0150 * hs, (1.02, 1.14)),
        ("Space",   "#38bdf8", kn["ring"]      + dn * (0.017 * hs), 0.0155 * hs, (1.02, 1.14)),
        ("Reality", "#ef4444", kn["middle"]    + dn * (0.017 * hs), 0.0160 * hs, (1.02, 1.14)),
        ("Soul",    "#f97316", kn["index"]     + dn * (0.016 * hs), 0.0150 * hs, (1.02, 1.14)),
        ("Mind",    "#facc15", kn["hand_back"] + dn * (0.019 * hs), 0.0245 * hs, (1.08, 1.26)),
        ("Time",    "#22c55e", kn["thumb"]     + dn * (0.016 * hs), 0.0160 * hs, (1.05, 1.16)),
    ]
    for sname, hex_c, pos, rad, asp in stone_specs:
        ms = make_pbr_mat(
            f"InfStone_{sname}", hex_c, metallic=0.05, roughness=0.08, coat=0.95,
            emission_hex=hex_c, emission_strength=4.5, mobile_mat_type=3,
        )
        o_bz, o_st = _build_infinity_stone_with_bezel(
            f"InfStone_{sname}", pos, dn, fd, rad, asp, ms, mat_gold_dark, hs,
        )
        hero.attach_rigid_to_bone(o_bz, "hand.L")
        hero.attach_rigid_to_bone(o_st, "hand.L")

    # 7. ICONIC MAD TITAN CONQUERING POSE (2-Bone IK — Gauntlet held boldly in front of left chest, clear of face!)
    pose_angles = {
        "pelvis": (-6, -14, 0),
        "spine":  (-4, -10, 0),
        "chest":  (-2, -10, 0),
        "neck":   (4,   10, 0),
        "head":   (4,   20, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.28 * hs, -0.22 * hs, 0.09 * hs),
            "pole":   ( 0.42 * hs, -0.78 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.28 * hs,  0.18 * hs, 0.09 * hs),
            "pole":   (-0.38 * hs, -0.42 * hs, 0.48 * hs),
        },
        "arm.L": {
            "target": ( 0.36 * hs, -0.47 * hs, 1.24 * hs),
            "pole":   ( 0.68 * hs,  0.14 * hs, 0.96 * hs),
            "hand_euler": (18, 6, -12),
        },
        "arm.R": {
            "target": (-0.46 * hs, -0.16 * hs, 0.84 * hs),
            "pole":   (-0.74 * hs,  0.24 * hs, 1.04 * hs),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.87,
        floor_z=0.062,
        pelvis_offset=(0.0, 0.0, -0.14 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -28.0, "R": 16.0},
    )

    # Measure posed Mind Stone + Gauntlet center so subtle cosmic energy halo frames AROUND it (never blocking stones!)
    mind_b = hero.get_posed_mesh_bounds(lambda n: "InfStone_Mind_Gem" in n)
    hl_c = mind_b["center"] if mind_b["center"].length > 1e-4 else bones["hand.L"]["head"].lerp(bones["hand.L"]["tail"], 0.5)
    # Place halo slightly behind the vertical clenched gauntlet framing all 6 blazing stones cleanly!
    halo_c = hl_c + Vector((-0.012, 0.036, -0.008))
    mat_ring = make_pbr_mat(
        "ThanosCosmicHalo", "#e879f9", roughness=0.10,
        emission_hex="#c084fc", emission_strength=2.8, alpha=0.56, mobile_mat_type=4,
    )
    bm_r = bmesh.new()
    r_segs = 32
    r_maj, r_min = 0.146, 0.0050
    halo_rot = rot_deg(82, 6, -22).to_3x3()
    rings = []
    for i in range(r_segs):
        a = 2.0 * math.pi * i / r_segs
        ca, sa = math.cos(a), math.sin(a)
        rr = []
        for j in range(6):
            b = 2.0 * math.pi * j / 6
            lp = Vector(((r_maj + r_min * math.cos(b)) * ca, (r_maj + r_min * math.cos(b)) * sa, r_min * math.sin(b)))
            rr.append(bm_r.verts.new(halo_c + halo_rot @ lp))
        rings.append(rr)
    for i in range(r_segs):
        ni = (i + 1) % r_segs
        for j in range(6):
            nj = (j + 1) % 6
            bm_r.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    md_r = bpy.data.meshes.new("ThanosCosmicHalo")
    bm_r.to_mesh(md_r)
    bm_r.free()
    or_ = bpy.data.objects.new("ThanosCosmicHalo", md_r)
    link_obj(or_)
    or_.data.materials.append(mat_ring)
    set_smooth(or_)
    hero.add_post_prop(or_)

    # Carved Dark Obsidian Titan Throne Plinth centered squarely beneath his planted boots!
    sole_l_b = hero.get_posed_mesh_bounds(lambda n: "sole_l" in n.lower())
    sole_r_b = hero.get_posed_mesh_bounds(lambda n: "sole_r" in n.lower())
    base_xy = ((sole_l_b["center"].x + sole_r_b["center"].x) * 0.5, (sole_l_b["center"].y + sole_r_b["center"].y) * 0.5)
    mat_obs = make_pbr_mat("ThanosObsidian", "#261f38", metallic=0.32, roughness=0.44, coat=0.25, mobile_mat_type=0)
    hero.add_post_prop(_add_diorama_disc("ThanosBaseLower", 0.385, 0.036, mat_obs, segs=8, z_base=0.0, bevel=0.006, center_xy=base_xy))
    hero.add_post_prop(_add_diorama_disc("ThanosBaseTrim",  0.360, 0.010, mat_gold_dark, segs=8, z_base=0.032, bevel=0.002, center_xy=base_xy))
    hero.add_post_prop(_add_diorama_disc("ThanosBaseUpper", 0.345, 0.026, mat_obs, segs=8, z_base=0.038, bevel=0.006, center_xy=base_xy))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("villain_thanos", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_thanos",
            os.path.join(models_dir, "villain_thanos.glb"),
            os.path.join(audit_dir, "villain_thanos_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. VENOM (Terrifying Predatory Symbiote Crouch — Rooted Back Tendrils & Alien Maw!)
# ===========================================================================
def build_villain_venom(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="brute",
        height_mult=1.00,
        hand_styles={"L": "claw", "R": "claw"},
        expression={
            "style": "roar",
            "brow": 1.0,
            "jaw_open": 32.0,
            "fang_scale": 2.6,
            "teeth_hex": "#f8fafc",
            "maw_hex": "#3b0714",
        },
    )

    # Smooth human ears & nose into a sleek predatory alien symbiote skull while keeping WIDE-OPEN fanged maw!
    hero.smooth_mask_face(smooth_mouth=False, smooth_nose=0.80, smooth_ears=True)
    # Sleek wet alien symbiote feet (smooth bare human toes & forefoot creases completely into sleek alien symbiote paws!)
    hero.smooth_sock_feet()
    bm_ft = bmesh.new()
    bm_ft.from_mesh(hero.body.data)
    bm_ft.verts.ensure_lookup_table()
    toe_vs = [
        bm_ft.verts[vi] for vi in range(len(bm_ft.verts))
        if (hero.vert_fs[vi] & FS_TOES_ALL)
        or ((hero.vert_fs[vi] & {13, 14}) and hero.rest_coords[vi].y < -0.015 and hero.rest_coords[vi].z < 0.055)
    ]
    if toe_vs:
        for _ in range(48):
            bmesh.ops.smooth_vert(bm_ft, verts=toe_vs, factor=0.84, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm_ft.normal_update()
        for v in toe_vs:
            v.co += v.normal * (0.008 * hero.total_scale)
            if v.co.z < 0.0:
                v.co.z = 0.0
    bm_ft.normal_update()
    bm_ft.to_mesh(hero.body.data)
    bm_ft.free()
    hero.body.data.update()

    hs = hero.total_scale
    hb = hero.get_head_bounds()

    # Widen Venom's roaring symbiote jaw slightly more ear-to-ear & pull upper snarl slightly higher so jagged fangs BLAZE!
    for vi, v in enumerate(hero.body.data.vertices):
        rc = hero.rest_coords[vi]
        vfs = hero.vert_fs[vi]
        if not (vfs & FS_HEAD_ALL):
            continue
        # Lift upper lip / snarl ridge around mouth opening so upper fangs show ferociously
        if (7 in vfs) and (8 not in vfs) and rc.z < 1.530 and rc.y < -0.095:
            w = max(0.0, min(1.0, (1.530 - rc.z) / 0.022)) * math.exp(-(rc.x / 0.044) ** 2)
            v.co.z += 0.011 * hs * w
            v.co.y -= 0.004 * hs * w
        # Pull mouth corners slightly wider & back into classic terrifying Venom grin!
        if (vfs & FS_LIPS) or ((22 in vfs or 17 in vfs) and 1.455 < rc.z < 1.525 and rc.y < -0.080 and abs(rc.x) < 0.062):
            w_c = math.exp(-((rc.z - 1.500) / 0.022) ** 2) * math.exp(-((abs(rc.x) - 0.032) / 0.024) ** 2)
            if w_c > 0.02:
                sgn = 1.0 if v.co.x >= 0 else -1.0
                v.co.x += sgn * 0.010 * hs * w_c
                v.co.y += 0.005 * hs * w_c
        # Drop lower lip/chin slightly further down for a truly cavernous roaring symbiote maw!
        if (8 in vfs) and (7 not in vfs):
            w_d = max(0.0, min(1.0, (0.045 - abs(rc.x)) / 0.020))
            v.co.z -= 0.009 * hs * w_d
    hero.body.data.update()

    c_obs    = hex_rgb01("#090c14")
    c_indigo = hex_rgb01("#162344")
    c_white  = hex_rgb01("#f8fafc")

    def paint_venom(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        hi = np.clip((Z - 0.55) / 1.15, 0.0, 1.0)
        rgb[:] = c_obs * (1.0 - 0.36 * hi[..., None]) + c_indigo * (0.36 * hi[..., None])

        # RAZOR-SHARP ICONIC WHITE VENOM SPIDER EMBLEM wrapping across BOTH chest AND back!
        ax = np.abs(X)
        for is_front in (True, False):
            side_m = ((Y < -0.02) & (NY < -0.06)) if is_front else ((Y > 0.02) & (NY > 0.06))
            sz = Z - 1.18
            body_hi = ((ax / 0.044) ** 2 + ((sz - 0.088) / 0.054) ** 2) < 1.0
            body_lo = ((ax / 0.058) ** 2 + ((sz + 0.036) / 0.115) ** 2) < 1.0
            legs = np.zeros_like(body_hi)
            for z0, slope1, slope2, x_bend, x_end, w_leg in [
                ( 0.128,  0.96,  0.14, 0.118, 0.222, 0.016),
                ( 0.066,  0.40, -0.34, 0.132, 0.226, 0.017),
                ( 0.004, -0.15, -0.76, 0.122, 0.200, 0.016),
                (-0.058, -0.66, -1.26, 0.106, 0.178, 0.015),
            ]:
                lz = np.where(
                    ax < x_bend,
                    z0 + slope1 * np.maximum(0.0, ax - 0.030),
                    z0 + slope1 * (x_bend - 0.030) + slope2 * (ax - x_bend),
                )
                legs |= (ax > 0.026) & (ax < x_end) & (np.abs(sz - lz) < w_leg)
            rgb[side_m & (body_hi | body_lo | legs)] = c_white

        # Iconic White Web-Shooter Patches on backs of BOTH clawed hands!
        is_hand = np.isin(FS, [9, 10])
        hand_back = is_hand & (np.abs(X) > 0.376) & (Z > 0.812) & (Z < 0.868)
        rgb[hand_back] = c_white

        return rgb

    hero.paint_body_uv_texture(
        "villain_venom", paint_venom, res=1024,
        roughness=0.18, metallic=0.06, coat=0.92, mobile_mat_type=2,
    )
    mat_obs   = make_pbr_mat("VenomObsidian", "#090c14", metallic=0.05, roughness=0.16, coat=0.94, mobile_mat_type=2)
    mat_fangs = make_pbr_mat("VenomFangs",    "#f8fafc", metallic=0.02, roughness=0.14, coat=0.72, mobile_mat_type=0)
    mat_gums  = make_pbr_mat("VenomGums",     "#5c0a1e", metallic=0.0,  roughness=0.22, coat=0.85, mobile_mat_type=2)

    for eo in (hero.eye_l, hero.eye_r):
        eo.data.materials.clear()
        eo.data.materials.append(mat_obs)
        for v in eo.data.vertices:
            v.co = v.co.lerp(hb["center"], 0.40)
        eo.data.update()

    # 1. BOLD HUGE SWEEPING JAGGED WHITE VENOM EYES (BVH-conformed onto alien skull — ZERO floating cheek flaps!)
    mat_veye = make_pbr_mat(
        "VenomWhiteEye", "#ffffff", metallic=0.0, roughness=0.10, coat=0.90,
        emission_hex="#f8fafc", emission_strength=0.55, mobile_mat_type=0,
    )
    bm_skull = bmesh.new()
    bm_skull.from_mesh(hero.body.data)
    skull_bvh = BVHTree.FromBMesh(bm_skull)
    bm_skull.free()

    hc = hb["center"]
    eye_z = hb["eye_z"]
    eye_y = hb["eye_y"]

    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        # Large, unmistakable, dramatic sweeping jagged comic Venom eye patches!
        outline_2d = [
            (0.008, -0.018),  # sharp menacing inner corner near nose bridge
            (0.024,  0.004),
            (0.046,  0.030),
            (0.070,  0.056),
            (0.098,  0.076),  # tall sweeping outer upper symbiote horn wrapping high up temple!
            (0.086,  0.036),
            (0.096,  0.018),  # secondary jagged outer barb
            (0.076, -0.008),
            (0.052, -0.024),
            (0.028, -0.028),
        ]

        def _project_eye_pt(lat_u, dz_u, extra_out=0.0048):
            ang = sgn * (lat_u / 0.096) * 1.24
            r_far = 0.36 * hs
            p_far = Vector((
                math.sin(ang) * r_far,
                hc.y - math.cos(ang) * r_far,
                eye_z + dz_u * hs,
            ))
            p_in = Vector((0.0, hc.y + 0.015 * hs, eye_z + dz_u * hs * 0.58))
            rdir = (p_in - p_far).normalized()
            hit, norm, _, _ = skull_bvh.ray_cast(p_far, rdir, 0.52 * hs)
            if hit is not None:
                return hit + norm.normalized() * (extra_out * hs)
            loc, norm, _, _ = skull_bvh.find_nearest(Vector((sgn * lat_u * hs, eye_y, eye_z + dz_u * hs)))
            return loc + norm.normalized() * (extra_out * hs)

        bm_e = bmesh.new()
        outer_vs = [_project_eye_pt(u, z, 0.0035) for (u, z) in outline_2d]
        spine_2d = [(0.028, -0.010), (0.052, 0.008), (0.076, 0.034)]
        spine_vs = [bm_e.verts.new(_project_eye_pt(u, z, 0.0065)) for (u, z) in spine_2d]
        b_vs = [bm_e.verts.new(p) for p in outer_vs]

        tri_defs = [
            (0, 1, spine_vs[0]), (1, 2, spine_vs[0]), (2, spine_vs[1], spine_vs[0]),
            (2, 3, spine_vs[1]), (3, 4, spine_vs[2]), (3, spine_vs[2], spine_vs[1]),
            (4, 5, spine_vs[2]), (5, 6, spine_vs[2]), (6, 7, spine_vs[2]),
            (7, spine_vs[1], spine_vs[2]), (7, 8, spine_vs[1]),
            (8, spine_vs[0], spine_vs[1]), (8, 9, spine_vs[0]), (9, 0, spine_vs[0]),
        ]
        for a, b, c in tri_defs:
            va = b_vs[a] if isinstance(a, int) else a
            vb = b_vs[b] if isinstance(b, int) else b
            vc = b_vs[c] if isinstance(c, int) else c
            bm_e.faces.new((va, vb, vc) if sgn > 0 else (va, vc, vb))

        bmesh.ops.recalc_face_normals(bm_e, faces=bm_e.faces)
        md_e = bpy.data.meshes.new(f"VenomEye_{sname}")
        bm_e.to_mesh(md_e)
        bm_e.free()
        oe = bpy.data.objects.new(f"VenomEye_{sname}", md_e)
        link_obj(oe)
        oe.data.materials.append(mat_veye)
        sol = oe.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = 0.0052 * hs
        sol.offset = 1.0
        sol.use_even_offset = False
        apply_modifiers(oe)
        set_smooth(oe)
        hero.attach_rigid_to_bone(oe, "head")

    # 2. FEROCIOUS RAZOR-SHARP SYMBIOTE FANG ROWS + WET CURLING CRIMSON TONGUE EMERGING FROM INSIDE OPEN MAW!
    maw_obj = next((o for o in hero.teeth_objs if "maw" in o.name.lower()), None)
    if maw_obj and len(maw_obj.data.vertices) > 0:
        maw_pts = [v.co for v in maw_obj.data.vertices]
        maw_c = sum(maw_pts, Vector()) / len(maw_pts)
        m_y = maw_c.y
        m_z = maw_c.z
    else:
        m_y = hb["min_y"] + 0.035 * hs
        m_z = hb["min_z"] + hb["height"] * 0.24

    # Build bold visible jagged outer Venom fang arcs curving forward right at the snarling open mouth rim!
    bm_vf = bmesh.new()
    n_f = 10
    for is_upper in (True, False):
        for i in range(n_f):
            u = (i / float(n_f - 1)) * 2.0 - 1.0  # -1..+1
            ang = u * 1.12
            fx = math.sin(ang) * 0.044 * hs
            fy = m_y - 0.016 * hs - math.cos(ang) * 0.022 * hs
            # Alternating wicked symbiote needle fangs (longest canines & outer fangs!)
            is_big = i in (1, 2, 7, 8)
            fh = (0.022 if is_big else 0.0155) * hs
            fw = (0.0044 if is_big else 0.0034) * hs
            ret_f = bmesh.ops.create_cone(
                bm_vf, cap_ends=True, cap_tris=False, segments=7,
                radius1=fw, radius2=fw * 0.10, depth=fh,
            )
            if is_upper:
                fz = m_z + 0.017 * hs - fh * 0.35 + (u * u) * 0.006 * hs
                rot_f = Matrix.Rotation(math.pi - 0.18, 4, 'X') @ Matrix.Rotation(-u * 0.22, 4, 'Y')
            else:
                fz = m_z - 0.023 * hs + fh * 0.32 + (u * u) * 0.014 * hs
                rot_f = Matrix.Rotation(0.24, 4, 'X') @ Matrix.Rotation(u * 0.22, 4, 'Y')
            bmesh.ops.transform(bm_vf, matrix=Matrix.Translation(Vector((fx, fy, fz))) @ rot_f, verts=ret_f["verts"])
    bmesh.ops.recalc_face_normals(bm_vf, faces=bm_vf.faces)
    md_vf = bpy.data.meshes.new("VenomJaggedFangs")
    bm_vf.to_mesh(md_vf)
    bm_vf.free()
    o_vf = bpy.data.objects.new("VenomJaggedFangs", md_vf)
    link_obj(o_vf)
    o_vf.data.materials.append(mat_fangs)
    set_smooth(o_vf)
    hero.attach_rigid_to_bone(o_vf, "head")

    # Dark wet crimson inner gum ridge framing the fangs cleanly inside the gaping maw!
    o_gum = add_sphere_part(
        "VenomInnerMaw", Vector((0.0, m_y - 0.004 * hs, m_z - 0.002 * hs)),
        0.036 * hs, mat_gums, segs=12, rings=8, scale_vec=(1.15, 0.72, 0.68),
    )
    hero.attach_rigid_to_bone(o_gum, "head")

    # Thick Wet Curling Crimson Venom Tongue emerging cleanly from DEEP INSIDE the open fanged maw!
    mat_tongue = make_pbr_mat("VenomTongue", "#dc2244", metallic=0.0, roughness=0.11, coat=0.98, mobile_mat_type=2)
    t_pts = [
        Vector(( 0.000,         m_y + 0.016 * hs, m_z - 0.002 * hs)),
        Vector(( 0.004 * hs,    m_y - 0.022 * hs, m_z - 0.006 * hs)),
        Vector(( 0.022 * hs,    m_y - 0.068 * hs, m_z - 0.020 * hs)),
        Vector(( 0.038 * hs,    m_y - 0.106 * hs, m_z - 0.048 * hs)),
        Vector(( 0.014 * hs,    m_y - 0.132 * hs, m_z - 0.078 * hs)),
        Vector((-0.018 * hs,    m_y - 0.120 * hs, m_z - 0.068 * hs)),
    ]
    t_rads = [0.016 * hs, 0.015 * hs, 0.0135 * hs, 0.011 * hs, 0.0075 * hs, 0.0028 * hs]
    o_tongue = _build_spline_tube(
        "VenomTongue", t_pts, t_rads, mat_tongue,
        segs=10, samples_per_seg=4, aspect=(1.22, 0.70), twist_turns=0.18, crease_depth=0.22,
    )
    hero.attach_rigid_to_bone(o_tongue, "head")

    # 3. 4 ORGANIC WRITHING SYMBIOTE TENDRILS ROOTED SOLIDLY INSIDE HIS UPPER BACK (REST SPACE -> "chest"!)
    anchors = hero.get_back_shoulder_anchors()
    aL = anchors["L"]
    aR = anchors["R"]

    tendril_specs = [
        (
            "VenomTendril_UpperL",
            [
                aL + Vector((-0.015 * hs, -0.022 * hs, -0.015 * hs)),
                aL + Vector(( 0.025 * hs,  0.032 * hs,  0.062 * hs)),
                aL + Vector(( 0.125 * hs,  0.058 * hs,  0.195 * hs)),
                aL + Vector(( 0.235 * hs,  0.005 * hs,  0.320 * hs)),
                aL + Vector(( 0.265 * hs, -0.115 * hs,  0.385 * hs)),
                aL + Vector(( 0.210 * hs, -0.205 * hs,  0.355 * hs)),
            ],
            [0.038 * hs, 0.026 * hs, 0.019 * hs, 0.0125 * hs, 0.007 * hs, 0.0025 * hs],
        ),
        (
            "VenomTendril_UpperR",
            [
                aR + Vector(( 0.015 * hs, -0.022 * hs, -0.015 * hs)),
                aR + Vector((-0.035 * hs,  0.036 * hs,  0.072 * hs)),
                aR + Vector((-0.140 * hs,  0.064 * hs,  0.228 * hs)),
                aR + Vector((-0.245 * hs, -0.005 * hs,  0.365 * hs)),
                aR + Vector((-0.215 * hs, -0.145 * hs,  0.425 * hs)),
                aR + Vector((-0.145 * hs, -0.220 * hs,  0.400 * hs)),
            ],
            [0.040 * hs, 0.028 * hs, 0.020 * hs, 0.0135 * hs, 0.0075 * hs, 0.0025 * hs],
        ),
        (
            "VenomTendril_LowerL",
            [
                aL + Vector(( 0.005 * hs, -0.026 * hs, -0.135 * hs)),
                aL + Vector(( 0.062 * hs,  0.028 * hs, -0.115 * hs)),
                aL + Vector(( 0.178 * hs,  0.052 * hs, -0.045 * hs)),
                aL + Vector(( 0.280 * hs, -0.010 * hs,  0.055 * hs)),
                aL + Vector(( 0.305 * hs, -0.120 * hs,  0.115 * hs)),
            ],
            [0.034 * hs, 0.023 * hs, 0.016 * hs, 0.0095 * hs, 0.0025 * hs],
        ),
        (
            "VenomTendril_LowerR",
            [
                aR + Vector((-0.005 * hs, -0.026 * hs, -0.125 * hs)),
                aR + Vector((-0.066 * hs,  0.032 * hs, -0.100 * hs)),
                aR + Vector((-0.185 * hs,  0.060 * hs, -0.010 * hs)),
                aR + Vector((-0.285 * hs,  0.000 * hs,  0.095 * hs)),
                aR + Vector((-0.310 * hs, -0.105 * hs,  0.165 * hs)),
            ],
            [0.034 * hs, 0.023 * hs, 0.016 * hs, 0.0095 * hs, 0.0025 * hs],
        ),
    ]
    for tname, tpts, trads in tendril_specs:
        otd = _build_spline_tube(
            tname, tpts, trads, mat_obs,
            segs=9, samples_per_seg=4, aspect=(1.08, 0.92), twist_turns=0.35, wave_amp=0.10, wave_freq=2.5,
        )
        hero.attach_rigid_to_bone(otd, "chest")

    # 4. TERRIFYING PREDATORY SYMBIOTE CROUCH-POUNCE POSE (2-Bone IK — BOTH massive clawed hands WIDE CLEAR of face!)
    pose_angles = {
        "pelvis": (-26,  12, 0),
        "spine":  (-22,  10, 0),
        "chest":  (-16,  10, 0),
        "neck":   ( 22, -10, 0),
        "head":   ( 32, -18, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.24 * hs, -0.25 * hs, 0.08 * hs),
            "pole":   ( 0.30 * hs, -0.78 * hs, 0.44 * hs),
        },
        "leg.R": {
            "target": (-0.24 * hs,  0.20 * hs, 0.08 * hs),
            "pole":   (-0.38 * hs, -0.46 * hs, 0.42 * hs),
        },
        "arm.L": {
            "target": ( 0.45 * hs, -0.46 * hs, 0.72 * hs),
            "pole":   ( 0.70 * hs,  0.06 * hs, 1.00 * hs),
        },
        "arm.R": {
            "target": (-0.34 * hs, -0.50 * hs, 0.76 * hs),
            "pole":   (-0.56 * hs,  0.06 * hs, 1.02 * hs),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.87,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.34 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": 18.0, "R": -24.0},
    )

    # 5. DARK WET ALLEY STONE PLINTH CENTERED DIRECTLY UNDER HIS PLANTED FEET + CRAWLING SYMBIOTE OOZE!
    fl = bones["foot.L"]["head"].lerp(bones["foot.L"]["tail"], 0.48)
    fr = bones["foot.R"]["head"].lerp(bones["foot.R"]["tail"], 0.48)
    base_xy = ((fl.x + fr.x) * 0.5, (fl.y + fr.y) * 0.5 - 0.02)

    mat_stone = make_pbr_mat("VenomAlleyStone", "#242b3a", metallic=0.04, roughness=0.72, coat=0.0, mobile_mat_type=0)
    mat_curb  = make_pbr_mat("VenomAlleyCurb",  "#323b4d", metallic=0.03, roughness=0.78, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(_add_diorama_disc("VenomBase", 0.430, 0.056, mat_stone, segs=14, z_base=0.0, bevel=0.009, center_xy=base_xy))
    hero.add_post_prop(add_faceted_box("VenomRubble1", Vector((base_xy[0] + 0.27, base_xy[1] + 0.24, 0.066)), (0.14, 0.11, 0.036), rot_deg(4, -6, 28), mat_curb, bevel=0.008))
    hero.add_post_prop(add_faceted_box("VenomRubble2", Vector((base_xy[0] - 0.28, base_xy[1] - 0.20, 0.064)), (0.13, 0.10, 0.032), rot_deg(-5, 5, -34), mat_curb, bevel=0.008))

    # Crawling glossy black symbiote ooze tendrils creeping organically from stone cracks CLEAR of his toe silhouettes!
    ooze_specs = [
        (
            "VenomOoze1",
            [
                Vector((base_xy[0] + 0.02, base_xy[1] - 0.04, 0.058)),
                Vector((base_xy[0] - 0.06, base_xy[1] - 0.22, 0.062)),
                Vector((base_xy[0] - 0.12, base_xy[1] - 0.37, 0.054)),
                Vector((base_xy[0] - 0.14, base_xy[1] - 0.41, 0.020)),
            ],
            [0.026, 0.019, 0.013, 0.005],
        ),
        (
            "VenomOoze2",
            [
                Vector((base_xy[0] + 0.08, base_xy[1] + 0.08, 0.058)),
                Vector((base_xy[0] + 0.22, base_xy[1] + 0.02, 0.061)),
                Vector((base_xy[0] + 0.36, base_xy[1] - 0.04, 0.054)),
                Vector((base_xy[0] + 0.40, base_xy[1] - 0.06, 0.022)),
            ],
            [0.024, 0.018, 0.012, 0.005],
        ),
        (
            "VenomOoze3",
            [
                Vector((base_xy[0] - 0.05, base_xy[1] + 0.10, 0.058)),
                Vector((base_xy[0] - 0.18, base_xy[1] + 0.22, 0.062)),
                Vector((base_xy[0] - 0.28, base_xy[1] + 0.32, 0.054)),
                Vector((base_xy[0] - 0.31, base_xy[1] + 0.35, 0.022)),
            ],
            [0.026, 0.018, 0.012, 0.005],
        ),
    ]
    for oname, opts, orads in ooze_specs:
        hero.add_post_prop(_build_spline_tube(oname, opts, orads, mat_obs, segs=8, samples_per_seg=3, aspect=(1.55, 0.55)))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("villain_venom", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_venom",
            os.path.join(models_dir, "villain_venom.glb"),
            os.path.join(audit_dir, "villain_venom_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. GREEN GOBLIN (Manic Glider Surfing Crouch + Carved Pumpkin Bomb + Bat-Wing Glider!)
# ===========================================================================

def _build_pumpkin_bomb(name, center, rot_mat, radius, mat_orange, mat_glow, mat_recess, mat_stem, mat_collar):
    """Build a detailed ribbed 12-lobe sculpted fiery-orange Pumpkin Bomb with dark-green twisted stem
    and high-contrast carved glowing yellow-white triangular Jack-o'-Lantern eyes + jagged evil grin!"""
    objs = []
    xf = Matrix.Translation(center) @ rot_mat.to_4x4()

    # 1. Ribbed 12-lobe sculpted pumpkin body
    bm_p = bmesh.new()
    u_segs = 36
    v_segs = 14
    rings = []
    for iv in range(1, v_segs):
        phi = math.pi * iv / float(v_segs)
        sp, cp = math.sin(phi), math.cos(phi)
        z_dimple = 0.86 * cp - 0.12 * (cp ** 5)
        ring = []
        for iu in range(u_segs):
            ang = 2.0 * math.pi * iu / u_segs
            lobe = 1.0 + 0.095 * abs(math.cos(ang * 6.0)) * (sp ** 0.7)
            r = radius * 1.08 * sp * lobe
            ring.append(bm_p.verts.new(Vector((math.cos(ang) * r, math.sin(ang) * r, radius * z_dimple))))
        rings.append(ring)

    top_v = bm_p.verts.new(Vector((0.0, 0.0, radius * 0.72)))
    bot_v = bm_p.verts.new(Vector((0.0, 0.0, -radius * 0.76)))
    for iu in range(u_segs):
        niu = (iu + 1) % u_segs
        bm_p.faces.new((top_v, rings[0][niu], rings[0][iu]))
        bm_p.faces.new((bot_v, rings[-1][iu], rings[-1][niu]))
    for iv in range(len(rings) - 1):
        ra, rb = rings[iv], rings[iv + 1]
        for iu in range(u_segs):
            niu = (iu + 1) % u_segs
            bm_p.faces.new((ra[iu], ra[niu], rb[niu], rb[iu]))
    bmesh.ops.transform(bm_p, matrix=xf, verts=bm_p.verts)
    bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
    md_p = bpy.data.meshes.new(f"{name}_Body")
    bm_p.to_mesh(md_p)
    bm_p.free()
    o_p = bpy.data.objects.new(f"{name}_Body", md_p)
    link_obj(o_p)
    o_p.data.materials.append(mat_orange)
    set_smooth(o_p)
    objs.append(o_p)

    # 2. Metallic bomb collar ring + curved twisted dark-green pumpkin stem on top (+Z local)
    bm_c = bmesh.new()
    ret_c = bmesh.ops.create_cone(
        bm_c, cap_ends=True, cap_tris=False, segments=12,
        radius1=radius * 0.36, radius2=radius * 0.28, depth=radius * 0.20,
    )
    bmesh.ops.transform(bm_c, matrix=xf @ Matrix.Translation(Vector((0, 0, radius * 0.78))), verts=ret_c["verts"])
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    md_c = bpy.data.meshes.new(f"{name}_Collar")
    bm_c.to_mesh(md_c)
    bm_c.free()
    o_c = bpy.data.objects.new(f"{name}_Collar", md_c)
    link_obj(o_c)
    o_c.data.materials.append(mat_collar)
    set_smooth(o_c)
    objs.append(o_c)

    stem_local = [
        Vector((0.0,            0.0,            radius * 0.80)),
        Vector((radius * 0.05,  radius * 0.04,  radius * 1.08)),
        Vector((radius * 0.18,  radius * 0.10,  radius * 1.28)),
        Vector((radius * 0.34,  radius * 0.06,  radius * 1.25)),
    ]
    o_stem = _build_spline_tube(
        f"{name}_Stem", [xf @ p for p in stem_local],
        [radius * 0.16, radius * 0.12, radius * 0.085, radius * 0.04],
        mat_stem, segs=7, samples_per_seg=3,
    )
    objs.append(o_stem)

    # 3. High-contrast Carved Dark Bezel Outline + Blazing Glowing Yellow-White Jack-o'-Lantern Eyes & Evil Grin on FRONT (-Y local)!
    def _build_face_layer(lname, r_surf, scale_poly, mat_l):
        bm_f = bmesh.new()

        def _add_poly(pts_az_el):
            cx = sum(a for a, _ in pts_az_el) / len(pts_az_el)
            cz = sum(e for _, e in pts_az_el) / len(pts_az_el)
            r_in = radius * 0.94
            vf, vb = [], []
            for az, el in pts_az_el:
                az_s = cx + (az - cx) * scale_poly
                el_s = cz + (el - cz) * scale_poly
                ca, sa = math.cos(az_s), math.sin(az_s)
                ce, se = math.cos(el_s), math.sin(el_s)
                d = Vector((sa * ce, -ca * ce, se * 0.86))
                vf.append(bm_f.verts.new(d * r_surf))
                vb.append(bm_f.verts.new(d * r_in))
            n = len(vf)
            bm_f.faces.new(vf)
            bm_f.faces.new(list(reversed(vb)))
            for k in range(n):
                nk = (k + 1) % n
                bm_f.faces.new((vf[k], vf[nk], vb[nk], vb[k]))

        # Large bold fierce triangular Jack-o'-Lantern eyes!
        _add_poly([(-0.12, 0.14), (-0.64, 0.48), (-0.54, 0.02)])
        _add_poly([( 0.12, 0.14), ( 0.54, 0.02), ( 0.64, 0.48)])
        # Sharp triangular Jack-o'-Lantern nose
        _add_poly([(0.0, 0.09), (-0.14, -0.09), (0.14, -0.09)])
        # Wide jagged evil Jack-o'-Lantern grin (4 notched teeth bays curving fiercely up at cheeks!)
        for gpoly in [
            [(-0.72, -0.04), (-0.34, -0.22), (-0.42, -0.48), (-0.66, -0.26)],
            [(-0.32, -0.24), (-0.02, -0.27), (-0.02, -0.52), (-0.32, -0.48)],
            [( 0.02, -0.27), ( 0.32, -0.24), ( 0.32, -0.48), ( 0.02, -0.52)],
            [( 0.34, -0.22), ( 0.72, -0.04), ( 0.66, -0.26), ( 0.42, -0.48)],
        ]:
            _add_poly(gpoly)

        bmesh.ops.transform(bm_f, matrix=xf, verts=bm_f.verts)
        bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
        md_f = bpy.data.meshes.new(lname)
        bm_f.to_mesh(md_f)
        bm_f.free()
        o_f = bpy.data.objects.new(lname, md_f)
        link_obj(o_f)
        o_f.data.materials.append(mat_l)
        for p in o_f.data.polygons:
            p.use_smooth = False
        return o_f

    # Dark charred-carve border ring + blazing yellow-white Jack-o'-Lantern glow core!
    objs.append(_build_face_layer(f"{name}_FaceRim",  radius * 1.155, 1.18, mat_recess))
    objs.append(_build_face_layer(f"{name}_FaceGlow", radius * 1.175, 0.96, mat_glow))
    return objs


def build_villain_goblin(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="agile",
        height_mult=0.98,
        hand_styles={"L": "claw", "R": "claw"},
        expression={
            "style": "roar",
            "brow": 1.0,
            "jaw_open": 22.0,
            "fang_scale": 1.7,
            "teeth_hex": "#fef9c3",
            "maw_hex": "#3b0a18",
        },
    )

    # Smooth realistic human ears flat so ONLY his razor-sharp pointed green Goblin ears protrude cleanly!
    hero.smooth_mask_face(smooth_mouth=False, smooth_nose=0.0, smooth_ears=True)
    hs = hero.total_scale

    # Sculpt maniacal ear-to-ear cackling Green Goblin grin + classic sharp comic Goblin nose tip & pointed chin!
    for vi, v in enumerate(hero.body.data.vertices):
        rc = hero.rest_coords[vi]
        vfs = hero.vert_fs[vi]
        if not (vfs & FS_HEAD_ALL):
            continue
        # Sharp mischievous pointed comic Goblin nose tip
        if (7 in vfs) and (1.528 < rc.z < 1.568) and (rc.y < -0.115):
            wn = math.exp(-((rc.z - 1.545) / 0.015) ** 2) * math.exp(-(rc.x / 0.018) ** 2)
            v.co.y -= 0.014 * hs * wn
            v.co.z -= 0.004 * hs * wn
        # Pull mouth corners WIDE & UP into a wicked maniacally cackling Green Goblin grin!
        if (vfs & FS_LIPS) or ((22 in vfs or 17 in vfs) and (1.465 < rc.z < 1.530) and (rc.y < -0.080) and (abs(rc.x) < 0.058)):
            wc = math.exp(-((rc.z - 1.502) / 0.018) ** 2) * math.exp(-((abs(rc.x) - 0.030) / 0.020) ** 2)
            if wc > 0.02:
                sgn = 1.0 if v.co.x >= 0 else -1.0
                v.co.x += sgn * 0.012 * hs * wc
                v.co.z += 0.011 * hs * wc
                v.co.y += 0.004 * hs * wc
        # Classic pointed Goblin chin!
        if (22 in vfs) and (rc.z < 1.472) and (rc.y < -0.095) and (abs(rc.x) < 0.030):
            wch = math.exp(-(rc.x / 0.022) ** 2) * max(0.0, min(1.0, (1.472 - rc.z) / 0.024))
            v.co.y -= 0.010 * hs * wch
            v.co.z -= 0.006 * hs * wch
    hero.body.data.update()

    c_goblin  = hex_rgb01("#3b922c")
    c_scale   = hex_rgb01("#25641b")
    c_scale_h = hex_rgb01("#4eb13a")
    c_purple  = hex_rgb01("#6d28d9")
    c_lip     = hex_rgb01("#1e4e16")

    def paint_goblin(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_goblin

        # Crisp emerald chainmail scale texture on arms & legs!
        is_limbs = np.isin(FS, [20, 21, 11, 12, 23, 24, 15, 16])
        sc_pat = 0.5 + 0.5 * np.sin(X * 270.0) * np.sin(Z * 270.0)
        rgb[is_limbs] = c_scale * (1.0 - sc_pat[is_limbs, None]) + c_scale_h * sc_pat[is_limbs, None]

        # Purple comic tunic torso base (clean tailored armholes matching GoblinTunicUpper!)
        tunic = (Z >= 0.78) & (Z <= 1.375) & (np.abs(X) < 0.168) & (~np.isin(FS, [20, 21, 11, 12]))
        rgb[tunic] = c_purple

        # Fierce maniacally cackling green Goblin face: sharp V-furrowed brow, laugh lines & dark-green lips!
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        front_h = is_head & (Y < -0.09)
        ax = np.abs(X)
        brow_z = 1.592 + 0.016 * np.clip((ax - 0.010) / 0.044, 0.0, 1.0)
        rgb[front_h & (ax > 0.008) & (ax < 0.056) & (np.abs(Z - brow_z) < 0.006)] = c_scale
        crease = front_h & (ax > 0.022) & (ax < 0.052) & (Z > 1.488) & (Z < 1.548) & (np.abs(ax - (0.024 + (1.548 - Z) * 0.36)) < 0.0045)
        rgb[crease] = c_scale
        rgb[(FS == 8) & (Y < -0.105)] = c_lip

        return rgb

    hero.paint_body_uv_texture("villain_goblin", paint_goblin, res=1024, roughness=0.74, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#fde047", glow_strength=3.0)

    mat_purp      = make_pbr_mat("GoblinPurple",    "#6d28d9", metallic=0.0,  roughness=0.78, coat=0.0, mobile_mat_type=0)
    mat_purp_dark = make_pbr_mat("GoblinPurpTrim",  "#4c1d95", metallic=0.0,  roughness=0.74, coat=0.0, mobile_mat_type=0)
    mat_purp_met  = make_pbr_mat("GoblinGlidPurp",  "#7c3aed", metallic=0.76, roughness=0.24, coat=0.32, mobile_mat_type=1)
    mat_green     = make_pbr_mat("GoblinGreen",     "#3b922c", metallic=0.0,  roughness=0.74, coat=0.0, mobile_mat_type=0)
    mat_leather   = make_pbr_mat("GoblinLeather",   "#6b3d1e", metallic=0.0,  roughness=0.72, coat=0.0, mobile_mat_type=0)
    mat_brass     = make_pbr_mat("GoblinBrass",     "#d9a441", metallic=0.88, roughness=0.26, mobile_mat_type=1)
    mat_dark_sole = make_pbr_mat("GoblinSole",      "#161a24", metallic=0.12, roughness=0.66, mobile_mat_type=0)
    mat_glider    = make_pbr_mat("GoblinGlider",    "#434d61", metallic=0.90, roughness=0.20, coat=0.42, mobile_mat_type=1)
    mat_glider_dk = make_pbr_mat("GoblinGliderDk",  "#212734", metallic=0.86, roughness=0.28, coat=0.25, mobile_mat_type=1)
    mat_nose_red  = make_pbr_mat("GoblinNoseGlow",  "#ef4444", metallic=0.05, roughness=0.12, emission_hex="#f87171", emission_strength=3.8, mobile_mat_type=3)
    mat_pump_org  = make_pbr_mat("PumpkinOrange",   "#ea580c", metallic=0.16, roughness=0.28, coat=0.36, mobile_mat_type=0)
    mat_pump_glow = make_pbr_mat("PumpkinGlow",     "#fef9c3", metallic=0.0,  roughness=0.08, emission_hex="#fde047", emission_strength=5.4, mobile_mat_type=3)
    mat_pump_dark = make_pbr_mat("PumpkinCarveDk",  "#431407", metallic=0.05, roughness=0.65, mobile_mat_type=0)
    mat_pump_stem = make_pbr_mat("PumpkinStem",     "#1e4620", metallic=0.05, roughness=0.55, mobile_mat_type=0)
    mat_jet_core  = make_pbr_mat("GliderJetCore",   "#fb923c", metallic=0.0,  roughness=0.12, emission_hex="#f97316", emission_strength=4.2, alpha=0.88, mobile_mat_type=4)
    mat_smoke_hot = make_pbr_mat("GliderSmokeHot",  "#6b5b52", metallic=0.0,  roughness=0.74, emission_hex="#c2410c", emission_strength=0.24, alpha=0.44, mobile_mat_type=4)
    mat_smoke_gry = make_pbr_mat("GliderSmokeGray", "#4e5869", metallic=0.0,  roughness=0.82, emission_hex="#475569", emission_strength=0.08, alpha=0.44, mobile_mat_type=4)

    # Extra wicked wide Goblin grin teeth framing his maniacal cackle!
    mat_gt = make_pbr_mat("GoblinTeeth", "#fef9c3", metallic=0.0, roughness=0.20, coat=0.55, mobile_mat_type=0)
    maw_obj = next((o for o in hero.teeth_objs if "maw" in o.name.lower()), None)
    if maw_obj and len(maw_obj.data.vertices) > 0:
        mc = sum((v.co for v in maw_obj.data.vertices), Vector()) / len(maw_obj.data.vertices)
        bm_gt = bmesh.new()
        for is_up in (True, False):
            for i in range(8):
                u = (i / 7.0) * 2.0 - 1.0
                ang = u * 0.95
                tx = math.sin(ang) * 0.032 * hs
                ty = mc.y - 0.012 * hs - math.cos(ang) * 0.016 * hs
                is_f = i in (1, 6)
                th = (0.012 if is_f else 0.0085) * hs
                tw = 0.0028 * hs
                ret = bmesh.ops.create_cone(bm_gt, cap_ends=True, cap_tris=False, segments=6, radius1=tw, radius2=tw * 0.16, depth=th)
                if is_up:
                    tz = mc.z + 0.011 * hs - th * 0.35 + (u * u) * 0.005 * hs
                    rt = Matrix.Rotation(math.pi, 4, 'X')
                else:
                    tz = mc.z - 0.013 * hs + th * 0.35 + (u * u) * 0.008 * hs
                    rt = Matrix.Identity(4)
                bmesh.ops.transform(bm_gt, matrix=Matrix.Translation(Vector((tx, ty, tz))) @ rt, verts=ret["verts"])
        bmesh.ops.recalc_face_normals(bm_gt, faces=bm_gt.faces)
        md_gt = bpy.data.meshes.new("GoblinCackleTeeth")
        bm_gt.to_mesh(md_gt)
        bm_gt.free()
        o_gt = bpy.data.objects.new("GoblinCackleTeeth", md_gt)
        link_obj(o_gt)
        o_gt.data.materials.append(mat_gt)
        set_smooth(o_gt)
        hero.attach_rigid_to_bone(o_gt, "head")

    # 1. SILKY-SMOOTH TAILORED UPPER PURPLE TUNIC + FLARED SCULPTED POINTED ZIG-ZAG TUNIC SKIRT!
    hero.extract_shell(
        "GoblinTunicUpper",
        lambda rx, ry, rz, fs: (0.94 <= rz <= 1.375) and (abs(rx) < (0.156 if rz > 1.24 else 0.168)) and (fs in (1, 18, 19)),
        mat_purp, offset=0.005, thickness=0.007, smooth_iters=3,
    )
    # Sculpted flared 8-point medieval zig-zag purple comic Goblin tunic skirt below belt (clear of bent surfing thighs!)
    pel_pts = [
        v.co for vi, v in enumerate(hero.body.data.vertices)
        if (18 in hero.vert_fs[vi]) and (0.91 * hs < v.co.z < 0.98 * hs)
    ]
    rx_pel = max((abs(p.x) for p in pel_pts), default=0.160 * hs)
    ry_pel = max((abs(p.y + 0.012 * hs) for p in pel_pts), default=0.125 * hs)
    bm_sk = bmesh.new()
    u_sk, v_sk = 32, 5
    sk_grid = []
    for iv in range(v_sk + 1):
        tv = iv / float(v_sk)
        flare = 1.0 + 0.44 * (tv ** 1.15)
        row = []
        for iu in range(u_sk):
            ang = 2.0 * math.pi * iu / u_sk  # 0=-Y front
            ca, sa = math.cos(ang), math.sin(ang)
            # Crisp 8-point comic medieval zig-zag tunic hem!
            zig = abs(((ang / (2.0 * math.pi) * 8.0) % 1.0) * 2.0 - 1.0)
            z_bot = (0.785 - 0.068 * zig) * hs
            z = (0.972 * hs) * (1.0 - tv) + z_bot * tv
            # Extra slight pleat ripple
            pleat = 1.0 + 0.04 * (tv ** 1.3) * math.cos(ang * 8.0)
            px = sa * (rx_pel + 0.005 * hs) * flare * pleat
            py = -0.014 * hs - ca * (ry_pel + 0.006 * hs) * flare * pleat
            row.append(bm_sk.verts.new(Vector((px, py, z))))
        sk_grid.append(row)
    for iv in range(v_sk):
        for iu in range(u_sk):
            niu = (iu + 1) % u_sk
            bm_sk.faces.new((sk_grid[iv][iu], sk_grid[iv][niu], sk_grid[iv + 1][niu], sk_grid[iv + 1][iu]))
    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    md_sk = bpy.data.meshes.new("GoblinTunicZigZagSkirt")
    bm_sk.to_mesh(md_sk)
    bm_sk.free()
    o_sk = bpy.data.objects.new("GoblinTunicZigZagSkirt", md_sk)
    link_obj(o_sk)
    o_sk.data.materials.append(mat_purp)
    sol = o_sk.modifiers.new("Solidify", 'SOLIDIFY')
    sol.thickness = 0.008 * hs
    sol.offset = 1.0
    sol.use_even_offset = False
    apply_modifiers(o_sk)
    set_smooth(o_sk)
    hero.attach_rigid_to_bone(o_sk, "pelvis")

    # 2. FITTED PURPLE FLARED GOBLIN BOOTS (ZERO BARE PURPLE TOES!) & FLARED PURPLE GAUNTLETS!
    hero.build_fitted_boots(
        "GoblinBoots", mat_purp, top_z=0.375, cuff_flare=0.018,
        sole_mat=mat_dark_sole, trim_mat=mat_purp_dark, trim_band=0.022,
    )
    hero.extract_shell(
        "GoblinGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 1.005),
        mat_purp, offset=0.005, thickness=0.007, cuff_z_band=(0.945, 1.005), cuff_flare=0.018, smooth_iters=2,
    )

    # 3. BROWN LEATHER WAIST BELT + DIAGONAL CROSS-BODY BANDOLIER STRAP + SNUG LEATHER SATCHEL!
    hero.extract_shell(
        "GoblinBelt",
        lambda rx, ry, rz, fs: (0.935 <= rz <= 0.992) and (abs(rx) < 0.19) and (fs in (1, 18, 19)),
        mat_leather, offset=0.015, thickness=0.010, smooth_iters=2,
    )
    hero.extract_shell(
        "GoblinBandolierStrap",
        lambda rx, ry, rz, fs: (
            (0.96 <= rz <= 1.385)
            and (fs in (1, 18, 19))
            and (abs((rx - (-0.15 + (rz - 0.96) * 0.68))) < 0.026)
        ),
        mat_leather, offset=0.015, thickness=0.007, smooth_iters=2,
    )
    ph, _, _ = hero.get_bone_rest_info("pelvis")
    hero.attach_rigid_to_bone(
        add_faceted_box("GoblinBeltBuckle", Vector((0.0, -0.128 * hs, 0.964 * hs)), (0.056 * hs, 0.022 * hs, 0.050 * hs), None, mat_brass, bevel=0.004),
        "pelvis",
    )
    sat_pos = Vector((-0.185 * hs, 0.012 * hs, ph.z + 0.045 * hs))
    hero.attach_rigid_to_bone(
        add_faceted_box("GoblinSatchelBody", sat_pos, (0.068 * hs, 0.118 * hs, 0.132 * hs), rot_deg(6, -16, 10), mat_leather, bevel=0.018),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("GoblinSatchelFlap", sat_pos + Vector((-0.022 * hs, 0.0, 0.036 * hs)), (0.038 * hs, 0.122 * hs, 0.058 * hs), rot_deg(6, -16, 10), mat_leather, bevel=0.010),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_box("GoblinSatchelClasp", sat_pos + Vector((-0.040 * hs, -0.004 * hs, 0.006 * hs)), (0.014 * hs, 0.024 * hs, 0.026 * hs), rot_deg(6, -16, 10), mat_brass, bevel=0.003),
        "pelvis",
    )

    # 4. SLEEK POINTED PURPLE GOBLIN CAP + FLOWING WIND-SWEPT TAIL + SHARP SWEPT GREEN GOBLIN EARS!
    hero.extract_shell(
        "GoblinCapBase",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and ((rz > 1.594) or (ry > -0.022 and rz > 1.515)),
        mat_purp, offset=0.006, thickness=0.008, smooth_iters=3,
    )
    hb = hero.get_head_bounds()
    cap_pts = [
        Vector(( 0.000,      hb["max_y"] - 0.030 * hs, hb["max_z"] - 0.026 * hs)),
        Vector(( 0.010 * hs, hb["max_y"] + 0.075 * hs, hb["max_z"] - 0.022 * hs)),
        Vector(( 0.034 * hs, hb["max_y"] + 0.185 * hs, hb["max_z"] - 0.068 * hs)),
        Vector(( 0.062 * hs, hb["max_y"] + 0.275 * hs, hb["max_z"] - 0.155 * hs)),
        Vector(( 0.075 * hs, hb["max_y"] + 0.315 * hs, hb["max_z"] - 0.240 * hs)),
    ]
    cap_rads = [0.068 * hs, 0.052 * hs, 0.034 * hs, 0.018 * hs, 0.005 * hs]
    o_cap = _build_spline_tube("GoblinCapTail", cap_pts, cap_rads, mat_purp, segs=12, samples_per_seg=4, aspect=(1.05, 0.92))
    hero.attach_rigid_to_bone(o_cap, "head")

    for sgn, sname in ((-1.0, "R"), (1.0, "L")):
        e_root = Vector((sgn * (hb["width"] * 0.44), hb["center"].y + 0.008 * hs, hb["eye_z"] - 0.014 * hs))
        e_pts = [
            e_root,
            e_root + Vector((sgn * 0.032 * hs, 0.020 * hs, 0.008 * hs)),
            e_root + Vector((sgn * 0.070 * hs, 0.048 * hs, 0.026 * hs)),
            e_root + Vector((sgn * 0.108 * hs, 0.078 * hs, 0.048 * hs)),
        ]
        e_rads = [0.018 * hs, 0.015 * hs, 0.009 * hs, 0.0022 * hs]
        o_ear = _build_spline_tube(f"GoblinEar_{sname}", e_pts, e_rads, mat_green, segs=8, samples_per_seg=3, aspect=(0.58, 1.35))
        hero.attach_rigid_to_bone(o_ear, "head")

    # Save exact REST right hand cradle offset so we can lock the carved Jack-o'-Lantern Pumpkin Bomb
    # DEAD-CENTER inside his posed open-clawed Right Hand AND aim its carved glowing face straight at Front & 3/4!
    hf_r = hero.get_hand_frame("R")
    pb_rest = hf_r["inner_palm"] + hf_r["palm_normal"] * (0.058 * hs) + hf_r["finger_dir"] * (0.018 * hs)
    hr_rest_h, _, hr_rest_r3 = hero.get_bone_rest_info("hand.R")
    pb_local_in_hand = hr_rest_r3.inverted() @ (pb_rest - hr_rest_h)

    # 5. DEEP MANIC GOBLIN GLIDER SURFING CROUCH (2-Bone IK!)
    pose_angles = {
        "pelvis": (-24,  16, 0),
        "spine":  (-18,  12, 0),
        "chest":  (-14,  12, 0),
        "neck":   ( 18, -12, 0),
        "head":   ( 28, -24, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": ( 0.26 * hs, -0.18 * hs, 0.09 * hs),
            "pole":   ( 0.38 * hs, -0.74 * hs, 0.44 * hs),
        },
        "leg.R": {
            "target": (-0.46 * hs, -0.22 * hs, 1.44 * hs),  # replaced below
            "pole":   (-0.38 * hs, -0.62 * hs, 0.44 * hs),
        },
        "arm.R": {
            "target": (-0.39 * hs, -0.34 * hs, 1.20 * hs),
            "pole":   (-0.65 * hs,  0.08 * hs, 0.92 * hs),
            "twist":  105.0,
        },
        "arm.L": {
            "target": ( 0.42 * hs, -0.36 * hs, 0.88 * hs),
            "pole":   ( 0.68 * hs,  0.16 * hs, 1.02 * hs),
        },
    }
    # Fix leg.R target cleanly
    ik_targets["leg.R"] = {
        "target": (-0.26 * hs,  0.16 * hs, 0.09 * hs),
        "pole":   (-0.38 * hs, -0.62 * hs, 0.44 * hs),
    }
    target_scale = 0.84
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=target_scale,
        floor_z=0.36,
        pelvis_offset=(0.0, 0.0, -0.34 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": -28.0, "L": 14.0},
    )

    # 6. CARVED GLOWING JACK-O'-LANTERN PUMPKIN BOMB LOCKED INTO HIS POSED RIGHT CLAW FACING FRONT & 3/4 CAMERA!
    hr_posed_m = bones["hand.R"]["matrix"]
    pb_posed_c = bones["hand.R"]["head"] + (hr_posed_m.to_3x3() @ pb_local_in_hand) * target_scale + Vector((0.004, -0.004, 0.012))
    # Orient carved glowing Jack-o'-Lantern face boldly DEAD-ON toward Front & 3/4 with twisted green stem pointing UP!
    pb_rot = rot_deg(-8, 4, 10).to_3x3()
    pb_objs = _build_pumpkin_bomb(
        "GoblinPumpkinBomb", pb_posed_c, pb_rot, 0.078,
        mat_pump_org, mat_pump_glow, mat_pump_dark, mat_pump_stem, mat_glider_dk,
    )
    for po in pb_objs:
        hero.add_post_prop(po)

    # 7. DETAILED SCULPTED BAT-WING GOBLIN GLIDER POSITIONED DEAD-FLUSH UNDER HIS POSED FLAT BOOT SOLES!
    sole_l_b = hero.get_posed_mesh_bounds(lambda n: "sole_l" in n.lower())
    sole_r_b = hero.get_posed_mesh_bounds(lambda n: "sole_r" in n.lower())
    fl_c = sole_l_b["center"] if sole_l_b["center"].length > 1e-4 else bones["foot.L"]["head"].lerp(bones["foot.L"]["tail"], 0.45)
    fr_c = sole_r_b["center"] if sole_r_b["center"].length > 1e-4 else bones["foot.R"]["head"].lerp(bones["foot.R"]["tail"], 0.45)
    deck_z = min(sole_l_b["min"].z, sole_r_b["min"].z) + 0.003
    glider_c = Vector(((fl_c.x + fr_c.x) * 0.5, (fl_c.y + fr_c.y) * 0.5, deck_z - 0.022))

    glider_yaw = math.radians(-10.0)
    g_rot = Matrix.Rotation(glider_yaw, 4, 'Z')
    g_xf = Matrix.Translation(glider_c) @ g_rot

    # 7a. Thick Sculpted Beveled Metallic Bat-Wing Main Chassis (dramatic sculpted dihedral bat-wings!)
    bm_g = bmesh.new()
    wing_pts = [
        ( 0.000, -0.325),
        ( 0.088, -0.220),
        ( 0.168, -0.175),
        ( 0.275, -0.245),
        ( 0.415, -0.285),  # aggressive forward swept razor bat-wing horns!
        ( 0.495, -0.105),
        ( 0.420,  0.100),
        ( 0.285,  0.160),
        ( 0.168,  0.105),
        ( 0.075,  0.230),
        ( 0.000,  0.265),
        (-0.075,  0.230),
        (-0.168,  0.105),
        (-0.285,  0.160),
        (-0.420,  0.100),
        (-0.495, -0.105),
        (-0.415, -0.285),
        (-0.275, -0.245),
        (-0.168, -0.175),
        (-0.088, -0.220),
    ]
    n_w = len(wing_pts)
    v_top_out, v_bot_out, v_top_in, v_bot_in = [], [], [], []
    for wx, wy in wing_pts:
        taper = max(0.36, 1.0 - (abs(wx) / 0.58) ** 1.35)
        dihedral = 0.044 * ((abs(wx) / 0.49) ** 2.0)  # bold upward bat-wingtip curl visible from Front!
        v_top_out.append(bm_g.verts.new(Vector((wx,        wy,        0.015 * taper + dihedral))))
        v_bot_out.append(bm_g.verts.new(Vector((wx,        wy,       -0.015 * taper + dihedral))))
        v_top_in.append(bm_g.verts.new(Vector((wx * 0.72,  wy * 0.72, 0.025 + dihedral * 0.25))))
        v_bot_in.append(bm_g.verts.new(Vector((wx * 0.72,  wy * 0.72,-0.026 + dihedral * 0.25))))
    c_top = bm_g.verts.new(Vector((0.0, -0.02, 0.036)))
    c_bot = bm_g.verts.new(Vector((0.0, -0.02, -0.044)))
    for k in range(n_w):
        nk = (k + 1) % n_w
        bm_g.faces.new((c_top, v_top_in[nk], v_top_in[k]))
        bm_g.faces.new((v_top_in[k], v_top_in[nk], v_top_out[nk], v_top_out[k]))
        bm_g.faces.new((v_top_out[k], v_top_out[nk], v_bot_out[nk], v_bot_out[k]))
        bm_g.faces.new((v_bot_out[k], v_bot_out[nk], v_bot_in[nk], v_bot_in[k]))
        bm_g.faces.new((c_bot, v_bot_in[k], v_bot_in[nk]))
    bmesh.ops.transform(bm_g, matrix=g_xf, verts=bm_g.verts)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    md_g = bpy.data.meshes.new("GoblinGliderWing")
    bm_g.to_mesh(md_g)
    bm_g.free()
    og = bpy.data.objects.new("GoblinGliderWing", md_g)
    link_obj(og)
    og.data.materials.append(mat_glider)
    for p in og.data.polygons:
        p.use_smooth = False
    hero.add_post_prop(og)

    # 7b. Anodized Metallic Purple Wing Accent Plates + Twin Nose-Fang Blades + Central Armored Spine & Glowing Crimson Core!
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        trim_pos = g_xf @ Vector((sgn * 0.29, -0.04, 0.026))
        hero.add_post_prop(add_faceted_box(
            f"GliderPurpTrim_{sname}", trim_pos, (0.18, 0.145, 0.016),
            rot_deg(0, -sgn * 8, math.degrees(glider_yaw) - sgn * 16), mat_purp_met, bevel=0.004,
        ))
        fang_pos = g_xf @ Vector((sgn * 0.072, -0.265, 0.006))
        hero.add_post_prop(add_faceted_box(
            f"GliderNoseBlade_{sname}", fang_pos, (0.024, 0.145, 0.018),
            rot_deg(0, 0, math.degrees(glider_yaw) + sgn * 12), mat_glider_dk, bevel=0.003,
        ))

    hero.add_post_prop(add_faceted_box(
        "GliderCenterSpine", g_xf @ Vector((0.0, -0.08, 0.022)), (0.125, 0.36, 0.044),
        rot_deg(0, 0, math.degrees(glider_yaw)), mat_glider_dk, bevel=0.008,
    ))
    hero.add_post_prop(add_sphere_part(
        "GliderCrimsonCore", g_xf @ Vector((0.0, -0.262, 0.016)), 0.032,
        mat_nose_red, segs=12, rings=8, scale_vec=(1.18, 0.92, 0.88),
    ))

    # 7c. Raised Metallic Circular Foot-Clamp Stirrups Locking BOTH Posed Flat Boots onto the Glider Deck!
    for side_lbl, fc in (("L", fl_c), ("R", fr_c)):
        clamp_c = Vector((fc.x, fc.y, deck_z + 0.008))
        hero.add_post_prop(add_faceted_cylinder(
            f"GliderFootPad_{side_lbl}", Vector((fc.x, fc.y, deck_z - 0.002)),
            0.094, 0.088, 0.016, None, mat_glider_dk, segs=14, bevel=0.003,
        ))
        bm_cl = bmesh.new()
        c_segs = 16
        r_out_c, r_in_c, h_c = 0.096, 0.077, 0.026
        r0, r1, r2, r3 = [], [], [], []
        for k in range(c_segs):
            a = 2.0 * math.pi * k / c_segs
            ca, sa = math.cos(a), math.sin(a)
            r0.append(bm_cl.verts.new(clamp_c + Vector((ca * r_out_c, sa * r_out_c * 1.22, -0.008))))
            r1.append(bm_cl.verts.new(clamp_c + Vector((ca * r_out_c, sa * r_out_c * 1.22,  h_c))))
            r2.append(bm_cl.verts.new(clamp_c + Vector((ca * r_in_c,  sa * r_in_c  * 1.22,  h_c))))
            r3.append(bm_cl.verts.new(clamp_c + Vector((ca * r_in_c,  sa * r_in_c  * 1.22, -0.008))))
        for k in range(c_segs):
            nk = (k + 1) % c_segs
            bm_cl.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            bm_cl.faces.new((r1[k], r1[nk], r2[nk], r2[k]))
            bm_cl.faces.new((r2[k], r2[nk], r3[nk], r3[k]))
        bmesh.ops.recalc_face_normals(bm_cl, faces=bm_cl.faces)
        md_cl = bpy.data.meshes.new(f"GliderFootClamp_{side_lbl}")
        bm_cl.to_mesh(md_cl)
        bm_cl.free()
        ocl = bpy.data.objects.new(f"GliderFootClamp_{side_lbl}", md_cl)
        link_obj(ocl)
        ocl.data.materials.append(mat_purp_met)
        set_smooth(ocl)
        hero.add_post_prop(ocl)

    # 7d. Twin Angled Rear Turbine Thruster Nozzles + Blazing Jet Cores + Swirling Cool-Charcoal & Ember Smoke Plume!
    nozzle_exits = []
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        noz_pos = g_xf @ Vector((sgn * 0.105, 0.145, -0.034))
        hero.add_post_prop(add_faceted_cylinder(
            f"GliderThruster_{sname}", noz_pos,
            0.044, 0.032, 0.120, rot_deg(64, sgn * 8, math.degrees(glider_yaw)), mat_glider_dk, segs=12, bevel=0.004,
        ))
        exit_pt = g_xf @ Vector((sgn * 0.112, 0.178, -0.072))
        nozzle_exits.append((sgn, sname, exit_pt))
        hero.add_post_prop(add_sphere_part(f"GliderThrusterGlow_{sname}", exit_pt, 0.030, mat_pump_glow, segs=10, rings=8))

    # Rooftop stone plinth
    mat_base = make_pbr_mat("GoblinRoofStone", "#2f3644", roughness=0.76, mobile_mat_type=0)
    mat_ledge = make_pbr_mat("GoblinRoofTrim", "#454f63", roughness=0.68, mobile_mat_type=0)
    hero.add_post_prop(_add_diorama_disc("GoblinBase", 0.35, 0.054, mat_base, segs=12, z_base=0.0, bevel=0.008))
    hero.add_post_prop(add_faceted_box("GoblinRoofParapet", Vector((0.0, 0.18, 0.072)), (0.35, 0.12, 0.048), rot_deg(0, 0, -8), mat_ledge, bevel=0.008))

    # Twin S-Curved Blazing Exhaust Flames -> Swirling Translucent Ember-to-Charcoal Smoke Plume curving cleanly to plinth!
    for sgn, sname, exit_pt in nozzle_exits:
        # Bright fiery orange exhaust jet core shooting out of each turbine!
        jet_pts = [
            exit_pt + Vector((0.0, -0.01, 0.02)),
            exit_pt + Vector((sgn * 0.032, 0.055, -0.055)),
            Vector((sgn * 0.088, 0.135, 0.195)),
            Vector((sgn * 0.050, 0.075, 0.125)),
        ]
        hero.add_post_prop(_build_spline_tube(
            f"GliderJetFlame_{sname}", jet_pts, [0.028, 0.032, 0.020, 0.005],
            mat_jet_core, segs=10, samples_per_seg=4, wave_amp=0.14, wave_freq=3.0,
        ))

        # Upper hot amber-smoke swirl transitioning cleanly from turbine jets
        smoke_hi = [
            exit_pt + Vector((0.0, 0.01, 0.0)),
            exit_pt + Vector((sgn * 0.050, 0.095, -0.070)),
            Vector((sgn * 0.120, 0.170, 0.180)),
            Vector((sgn * 0.075, 0.110, 0.115)),
        ]
        hero.add_post_prop(_build_spline_tube(
            f"GliderSmokeHot_{sname}", smoke_hi, [0.032, 0.052, 0.068, 0.055],
            mat_smoke_hot, segs=12, samples_per_seg=4, aspect=(1.15, 0.92), twist_turns=0.45, wave_amp=0.16, wave_freq=3.2,
        ))

        # Lower swirling cool smoky-charcoal exhaust ribbon curling gracefully down into the stone rooftop plinth!
        smoke_lo = [
            Vector((sgn * 0.110, 0.160, 0.185)),
            Vector((sgn * 0.080, 0.110, 0.120)),
            Vector((sgn * 0.045, 0.035, 0.072)),
            Vector((sgn * 0.020, -0.025, 0.050)),
        ]
        hero.add_post_prop(_build_spline_tube(
            f"GliderSmokePlume_{sname}", smoke_lo, [0.058, 0.076, 0.086, 0.072],
            mat_smoke_gry, segs=12, samples_per_seg=4, aspect=(1.22, 0.86), twist_turns=0.55, wave_amp=0.18, wave_freq=3.5,
        ))

    # Billowing translucent cool-charcoal smoke clouds pooling organically over the rooftop stone base!
    puff_specs = [
        (Vector(( 0.07,  0.14, 0.145)), 0.058, (1.20, 1.05, 0.80), mat_smoke_hot),
        (Vector((-0.09,  0.13, 0.125)), 0.062, (1.25, 1.05, 0.78), mat_smoke_gry),
        (Vector(( 0.10,  0.04, 0.086)), 0.070, (1.30, 1.12, 0.68), mat_smoke_gry),
        (Vector((-0.06, -0.03, 0.076)), 0.076, (1.35, 1.18, 0.62), mat_smoke_gry),
        (Vector(( 0.02,  0.08, 0.068)), 0.084, (1.40, 1.22, 0.56), mat_smoke_gry),
    ]
    for pi, (pp, pr, psc, pmat) in enumerate(puff_specs):
        hero.add_post_prop(add_sphere_part(f"GliderSmokePuff_{pi}", pp, pr, pmat, segs=12, rings=8, scale_vec=psc))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("villain_goblin", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_goblin",
            os.path.join(models_dir, "villain_goblin.glb"),
            os.path.join(audit_dir, "villain_goblin_audit.png"),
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
        ("villain_thanos", build_villain_thanos),
        ("villain_venom",  build_villain_venom),
        ("villain_goblin", build_villain_goblin),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 4] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 4] DONE!")


if __name__ == "__main__":
    main()
