"""
HERO-TABLETOP — Studio Heroes Group 2 (Production Rebuild on Upgraded 1-DOF Engine, Blender 5.2.1):
  1. hero_thor      (Heroic God of Thunder — 1-DOF natural overhead hoist, Mjolnir locked in fist, cohesive Viking beard & hair, shoulder-draped cape)
  2. hero_wolverine (Stocky Feral Berserker — Coiled predatory lunge, classic swept-back Jim Lee cowl wings, clenched-teeth snarl, knuckle-locked claws)
  3. villain_loki   (Agile Regal Trickster — Warm fair skin, matte-satin robes, tailored gold yoke, S-curved horns, scepter locked in fist)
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
    apply_modifiers,
    export_hero_dual,
    ground_scene_objects,
    link_obj,
    make_pbr_mat,
    rot_deg,
    set_smooth,
)
from studio_hero_engine import (
    FS_EARS,
    FS_EYELIDS,
    FS_HAND_L_ALL,
    FS_HAND_R_ALL,
    FS_HEAD_ALL,
    FS_LIPS,
    FS_NOSE,
    StudioHero,
    add_sphere_part,
    build_flowing_cape,
    build_sculpted_beard,
    build_sculpted_hair_shell,
    hex_rgb01,
    render_hero_verification_sheet,
)


# ---------------------------------------------------------------------------
# Shared Clean Sculpt Helpers
# ---------------------------------------------------------------------------

def _bezier3(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (p0 * (u * u * u)
            + p1 * (3.0 * u * u * t)
            + p2 * (3.0 * u * t * t)
            + p3 * (t * t * t))


def _loft_tube(bm, pts, rads, segs=12, aspect_x=1.0, aspect_y=1.0, cap_start=True, cap_end=True, up_hint=None):
    """Loft a smooth closed tubular mesh along a 3D polyline with parallel-transport framing (zero twist kinks!)."""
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
        bm.faces.new(rings[-1])


def _make_bmesh_obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    md = bpy.data.meshes.new(name)
    bm.to_mesh(md)
    bm.free()
    obj = bpy.data.objects.new(name, md)
    link_obj(obj)
    obj.data.materials.append(mat)
    if smooth:
        set_smooth(obj)
    return obj


def _add_layered_rock_plinth(name, radius, height, mat_main, center_xy=(0.0, 0.0), segs=12, z_base=0.0):
    """Build a sculptural tiered stone diorama plinth solidly supporting wide heroic stances."""
    bm = bmesh.new()
    ox, oy = center_xy
    bot_r, top_r = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        jag = 1.0 + 0.055 * math.sin(ang * 3.0 + 0.7) + 0.035 * math.cos(ang * 5.0 - 0.4)
        r_b = radius * 1.05 * jag
        r_t = radius * 0.97 * jag
        bot_r.append(bm.verts.new(Vector((ox + math.cos(ang) * r_b, oy + math.sin(ang) * r_b, z_base))))
        top_r.append(bm.verts.new(Vector((ox + math.cos(ang) * r_t, oy + math.sin(ang) * r_t, z_base + height))))
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((bot_r[k], bot_r[nk], top_r[nk], top_r[k]))
    bm.faces.new(list(reversed(bot_r)))
    bm.faces.new(top_r)

    for idx in range(5):
        ang = idx * (2.0 * math.pi / 5.0) + 0.45
        sr = radius * 0.90
        cx, cy = ox + math.cos(ang) * sr, oy + math.sin(ang) * sr
        ret = bmesh.ops.create_cube(bm, size=1.0)
        sx = 0.072 + 0.018 * (idx % 2)
        sy = 0.052 + 0.014 * ((idx + 1) % 2)
        sz = height * (0.62 + 0.20 * (idx % 2))
        mat4 = (
            Matrix.Translation(Vector((cx, cy, z_base + sz * 0.44)))
            @ Matrix.Rotation(ang + 0.3, 4, 'Z')
            @ Matrix.Rotation(0.16, 4, 'X')
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
        bmesh.ops.transform(bm, matrix=mat4, verts=ret["verts"])

    return _make_bmesh_obj(name, bm, mat_main, smooth=False)


def _paint_natural_face_details(rgb, X, Y, Z, NY, FS, skin_col, lip_col, brow_col, front_mask, brow_arch=0.008):
    """Paint crisp comic-realistic eyebrows, subtle cheek warmth, and natural lips on Studio face landmarks."""
    ax = np.abs(X)
    brow_curve = (
        1.596
        + brow_arch * np.sin(np.clip((ax - 0.011) / 0.045, 0.0, 1.0) * math.pi)
        - 0.005 * np.clip(1.0 - ax / 0.026, 0.0, 1.0)
    )
    brow = front_mask & (ax > 0.010) & (ax < 0.056) & (np.abs(Z - brow_curve) < 0.0044) & (Y < -0.104)
    rgb[brow] = rgb[brow] * 0.18 + brow_col * 0.82

    lips = (FS == 8) & (Y < -0.105)
    rgb[lips] = rgb[lips] * 0.30 + lip_col * 0.70

    cheek = front_mask & (ax > 0.022) & (ax < 0.064) & (Z > 1.522) & (Z < 1.568) & (Y < -0.090)
    cheek_warm = np.clip(skin_col * np.array([1.00, 0.84, 0.76], dtype=np.float32), 0.0, 1.0)
    rgb[cheek] = rgb[cheek] * 0.78 + cheek_warm * 0.22

    lash = np.isin(FS, list(FS_EYELIDS)) & (Y < -0.105) & (Z > 1.565) & (Z < 1.588)
    rgb[lash] = rgb[lash] * 0.72 + brow_col * 0.28


# ===========================================================================
# 1. HERO THOR — God of Thunder (Heroic, height_mult=1.06)
# ===========================================================================
def build_hero_thor(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="heroic",
        height_mult=1.06,
        hand_styles={"L": "fist", "R": "grip"},
        expression={"style": "stern", "brow": 0.65},
    )
    hs = hero.total_scale

    c_navy   = hex_rgb01("#131a2c")
    c_steel  = hex_rgb01("#1d273b")
    c_mail   = hex_rgb01("#29364f")
    c_trim   = hex_rgb01("#2e3b55")
    c_skin   = hex_rgb01("#dfa985")
    c_skin_s = hex_rgb01("#c48a64")
    c_beard  = hex_rgb01("#c08e28")
    c_brow   = hex_rgb01("#a8781e")
    c_lip    = hex_rgb01("#aa685a")

    def paint_thor(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_navy

        # Subtle textured dark Asgardian scale-mail armor on legs
        leg_mask = Z < 0.92
        scale_pat = (np.sin(Z * 88.0 + np.abs(X) * 42.0) * np.cos(X * 70.0)) > 0.35
        rgb[leg_mask] = c_steel
        rgb[leg_mask & scale_pat] = c_mail

        # Unified Smooth-SDF Sleeveless Asgardian Vest (silky rounded U-neck + curved armholes + dark trim, ZERO steps!)
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_lower_arm = np.isin(FS, [11, 12]) | np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        ax = np.abs(X)
        front_w = np.clip((-Y + 0.02) / 0.12, 0.0, 1.0)

        u_neck_z = 1.356 + 0.072 * (np.clip(ax / 0.108, 0.0, 1.35) ** 2) + 0.022 * (1.0 - front_w)
        dz_a = np.clip((Z - 1.282) / 0.138, -1.6, 1.6)
        armhole_x = 0.149 - 0.008 * (dz_a * dz_a) - 0.008 * front_w

        d_neck = u_neck_z - Z
        d_arm = armhole_x - ax
        d_tunic = np.minimum(d_neck, d_arm)

        skin_w = np.clip((0.0025 - d_tunic) / 0.0065, 0.0, 1.0)
        skin_w = np.where((Z > 1.00) & (~is_head) & (~is_lower_arm), skin_w, 0.0)
        skin_w = np.where(is_head | is_lower_arm, 1.0, skin_w)

        trim_w = np.exp(-(((d_tunic - 0.0055) / 0.0038) ** 2)) * np.where((Z > 1.15) & (~is_head) & (~is_lower_arm), 1.0, 0.0)
        rgb = rgb * (1.0 - trim_w[..., None] * 0.72) + c_trim * (trim_w[..., None] * 0.72)

        arm_skin_col = np.where((NY > 0.15)[..., None], c_skin * 0.85 + c_skin_s * 0.15, c_skin)
        skin_col_px = np.where(is_head[..., None], c_skin, arm_skin_col)
        rgb = rgb * (1.0 - skin_w[..., None]) + skin_col_px * skin_w[..., None]

        tunic_center = (Z > 0.96) & (Z < 1.34) & (Y < -0.05) & (ax < 0.0055)
        rgb[tunic_center] = c_steel * 0.62

        # Clean-shaven classic Silver-Age / Jack Kirby heroic Nordic face (strong chiseled jaw, golden brows, ZERO clay beard!)
        front_h = is_head & (Y < -0.048)
        _paint_natural_face_details(rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h, brow_arch=0.006)

        # Subtle manly sculptural jawline & chin cleft contour shading (keeps Studio jaw crisp & heroic under AgX)
        jaw_contour = front_h & (Z > 1.442) & (Z < 1.500 - 0.16 * ax) & (ax > 0.036) & (Y < -0.055)
        rgb[jaw_contour] = rgb[jaw_contour] * 0.88 + c_skin_s * 0.12
        lips = (FS == 8) & (Y < -0.106)
        rgb[lips] = c_skin * 0.30 + c_lip * 0.70

        return rgb

    # Matte-satin calibrated skin & cloth finish (ZERO greasy plastic shine!)
    hero.paint_body_uv_texture("hero_thor", paint_thor, res=1024, roughness=0.76, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#edf6ff", iris_hex="#26a6f8", pupil_hex="#081828")

    # True crisp metals vs rich matte-satin fabrics/leather/hair!
    mat_silver = make_pbr_mat("ThorSilver", "#d8e2ec", metallic=0.90, roughness=0.22, coat=0.28, mobile_mat_type=1)
    mat_gold   = make_pbr_mat("ThorGold",   "#dfb03a", metallic=0.88, roughness=0.24, coat=0.25, mobile_mat_type=1)
    mat_boot   = make_pbr_mat("ThorBoot",   "#161c2a", metallic=0.02, roughness=0.72, coat=0.0,  specular=0.24, mobile_mat_type=0)
    mat_sole   = make_pbr_mat("ThorSole",   "#0e121a", metallic=0.02, roughness=0.82, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_cape   = make_pbr_mat("ThorCape",   "#b81922", metallic=0.0,  roughness=0.82, coat=0.0,  sheen=0.22, specular=0.18, mobile_mat_type=0)
    mat_hair   = make_pbr_mat("ThorBlonde", "#cca036", metallic=0.0,  roughness=0.74, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_uru    = make_pbr_mat("MjolnirUru", "#9aa8ba", metallic=0.94, roughness=0.22, coat=0.30, mobile_mat_type=1)
    mat_uru_d  = make_pbr_mat("MjolnirDark","#64748b", metallic=0.90, roughness=0.28, coat=0.22, mobile_mat_type=1)
    mat_grip   = make_pbr_mat("MjolnirGrip","#5c361c", metallic=0.0,  roughness=0.78, coat=0.0,  specular=0.20, mobile_mat_type=0)
    mat_bolt   = make_pbr_mat("ThorBolt",   "#dff5ff", metallic=0.0,  roughness=0.08, emission_hex="#38bdf8", emission_strength=4.2, mobile_mat_type=3)

    # 1. Fitted Sleek Black-and-Gold Asgardian War Boots (ZERO bare toes!)
    hero.build_fitted_boots(
        "ThorBoots", mat_boot, top_z=0.380, cuff_flare=0.014,
        sole_mat=mat_sole, trim_mat=mat_gold, trim_band=0.026,
    )

    # 2. Sleek Wrist Bracers + Golden Norse War-Belt + Sculpted Belt Buckle
    hero.extract_shell(
        "ThorBracers",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.892 <= rz <= 0.992),
        mat_boot, offset=0.005, thickness=0.007, smooth_iters=2,
    )
    hero.extract_shell(
        "ThorBracerTrim",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.972 <= rz <= 0.996),
        mat_gold, offset=0.011, thickness=0.005, smooth_iters=2,
    )
    hero.extract_shell(
        "ThorBelt",
        lambda rx, ry, rz, fs: (0.938 <= rz <= 1.006) and (abs(rx) < 0.195),
        mat_gold, offset=0.009, thickness=0.012, smooth_iters=2,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    belt_z = 0.972 * hs
    near_belt = [p.y for p in body_vs if abs(p.z - belt_z) < 0.025 * hs and abs(p.x) < 0.04 * hs and p.y < 0]
    y_belt = min(near_belt) if near_belt else -0.132 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("ThorBuckleOuter", Vector((0.0, y_belt - 0.015 * hs, belt_z)),
                        (0.092 * hs, 0.022 * hs, 0.072 * hs), None, mat_gold, bevel=0.008 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("ThorBuckleBoss", Vector((0.0, y_belt - 0.025 * hs, belt_z)),
                             0.024 * hs, 0.019 * hs, 0.012 * hs, rot_deg(90, 0, 0), mat_silver, segs=16, bevel=0.002),
        "pelvis",
    )

    # 3. 6 Proud Metallic Silver Asgardian Chest Discs + Twin Upper-Shoulder Silver Cloak Clasps!
    for row_i, (z_rest, x_off, r_disc) in enumerate([
        (1.312, 0.088, 0.036),
        (1.208, 0.082, 0.034),
        (1.106, 0.070, 0.032),
    ]):
        z_w = z_rest * hs
        for sgn in (-1.0, 1.0):
            x_w = sgn * x_off * hs * 1.12
            near = [p.y for p in body_vs if abs(p.z - z_w) < 0.028 * hs and abs(p.x - x_w) < 0.028 * hs and p.y < 0]
            y_surf = min(near) if near else -0.145 * hs
            d_rot = rot_deg(90, 0, -sgn * 14)
            disc = add_faceted_cylinder(
                f"ThorDisc_{row_i}_{sgn}", Vector((x_w, y_surf - 0.005 * hs, z_w)),
                r_disc * hs, r_disc * 0.86 * hs, 0.015 * hs, d_rot, mat_silver, segs=18, bevel=0.003 * hs,
            )
            hero.attach_rigid_to_bone(disc, "chest")
            boss = add_faceted_cylinder(
                f"ThorDiscBoss_{row_i}_{sgn}", Vector((x_w, y_surf - 0.012 * hs, z_w)),
                r_disc * 0.56 * hs, r_disc * 0.46 * hs, 0.008 * hs, d_rot, mat_uru_d, segs=14, bevel=0.002 * hs,
            )
            hero.attach_rigid_to_bone(boss, "chest")

    # Twin silver cloak clasp discs anchoring the shoulder-draped crimson cape over his collarbones!
    for sgn in (-1.0, 1.0):
        cz = 1.372 * hs
        cx = sgn * 0.114 * hs
        near_c = [p.y for p in body_vs if abs(p.z - cz) < 0.028 * hs and abs(p.x - cx) < 0.028 * hs and p.y < 0]
        cy = min(near_c) if near_c else -0.095 * hs
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"ThorCapeClasp_{sgn:+.0f}", Vector((cx, cy - 0.005 * hs, cz + 0.004 * hs)),
                0.026 * hs, 0.022 * hs, 0.011 * hs, rot_deg(62, 0, -sgn * 18), mat_silver, segs=16, bevel=0.003 * hs,
            ),
            "chest",
        )

    # 4. Lush Swept-Back Golden Hair (strictly BEHIND ears & shoulders — ZERO front stick!) + Clean Winged Asgardian Helmet!
    # Classic Silver-Age / Jack Kirby clean-shaven strong Nordic jaw (ZERO yellow clay chin lump!)
    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5
    hh = hb["height"]
    back_y = hb["max_y"]

    # Sculpted cohesive S-curved golden Asgardian hair sweeping cleanly BEHIND his ears & over upper back!
    bm_th = bmesh.new()
    u_s, v_s = 16, 12
    hgrid = []
    for iv in range(v_s + 1):
        tv = iv / float(v_s)
        row = []
        z_h = (hc.z + hh * 0.08) - (hh * 1.08) * (tv ** 0.96)
        y_push = hd * (0.18 * tv + 0.36 * (tv ** 1.45)) + hd * 0.12 * math.sin(tv * math.pi * 1.4)
        x_sway = -hw * 0.24 * (tv ** 1.35)
        # Keep arc strictly behind ears (max ~0.95 rad) so NO stray yellow strand sticks in front of collarbone!
        arc_span = 0.92 + 0.12 * tv
        rad_x = hw * (0.98 + 0.34 * (tv ** 0.88))
        for iu in range(u_s + 1):
            tu = (iu / float(u_s)) * 2.0 - 1.0
            ang = tu * arc_span
            wave = 0.010 * hw * 7.5 * math.sin(tu * math.pi * 4.0 + tv * 2.0) * (0.25 + 0.75 * tv)
            taper_z = -hh * 0.14 * (1.0 - tu * tu) * (tv ** 1.55)
            px = math.sin(ang) * rad_x + x_sway
            py = hc.y + math.cos(ang) * hd * (0.74 + 0.28 * tv) + y_push + wave
            row.append(bm_th.verts.new(Vector((px, py, z_h + taper_z))))
        hgrid.append(row)
    for iv in range(v_s):
        for iu in range(u_s):
            bm_th.faces.new((hgrid[iv][iu], hgrid[iv][iu + 1], hgrid[iv + 1][iu + 1], hgrid[iv + 1][iu]))
    o_th = _make_bmesh_obj("ThorHairSwept", bm_th, mat_hair, smooth=True)
    sol_th = o_th.modifiers.new("Solidify", 'SOLIDIFY')
    sol_th.thickness = 0.020 * hs
    sol_th.offset = 0.0
    sol_th.use_even_offset = False
    apply_modifiers(o_th)
    set_smooth(o_th)
    hero.attach_rigid_to_bone(o_th, "head")

    hero.extract_shell(
        "ThorHelmet",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and (
            (rz > 1.600 - 0.014 * max(0.0, 1.0 - abs(rx) / 0.030))
            or (ry > -0.018 and rz > 1.540)
        ),
        mat_silver, offset=0.007, thickness=0.010, smooth_iters=3,
    )

    bm_cr = bmesh.new()
    cr_pts = [
        Vector((0.0, hb["min_y"] + 0.018 * hs, hb["eye_z"] + 0.025 * hs)),
        Vector((0.0, hb["min_y"] + 0.025 * hs, hb["max_z"] + 0.006 * hs)),
        Vector((0.0, hc.y + 0.015 * hs,        hb["max_z"] + 0.022 * hs)),
        Vector((0.0, hb["max_y"] - 0.005 * hs, hb["max_z"] - 0.010 * hs)),
    ]
    _loft_tube(bm_cr, cr_pts, [0.007 * hs, 0.012 * hs, 0.013 * hs, 0.008 * hs], segs=8, aspect_x=0.55, aspect_y=1.15)
    hero.attach_rigid_to_bone(_make_bmesh_obj("ThorHelmCrest", bm_cr, mat_silver), "head")

    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        bm_w = bmesh.new()
        w_root = Vector((sgn * (hb["width"] * 0.48), hb["eye_y"] + 0.032 * hs, hb["eye_z"] + 0.016 * hs))
        feathers = [
            (1.16, 0.145, 0.148, 1.00, 0.024,  0.016),
            (1.10, 0.148, 0.114, 0.96, 0.024,  0.007),
            (1.02, 0.142, 0.080, 0.90, 0.023, -0.002),
            (0.92, 0.130, 0.048, 0.84, 0.022, -0.010),
            (0.82, 0.112, 0.018, 0.76, 0.019, -0.017),
        ]
        for fi, (txm, tyo, tzo, ms, fw, rz_off) in enumerate(feathers):
            p0 = w_root + Vector((-sgn * 0.008 * hs, fi * 0.005 * hs, rz_off * hs))
            p1 = w_root + Vector((sgn * hb["width"] * (0.24 * ms), (0.038 + fi * 0.007) * hs, (tzo * 0.38 + rz_off * 0.5) * hs))
            p2 = w_root + Vector((sgn * hb["width"] * (txm - 0.56), (tyo * 0.74) * hs, (tzo * 0.78) * hs))
            p3 = w_root + Vector((sgn * hb["width"] * (txm - 0.44), tyo * hs, tzo * hs))
            pts = [_bezier3(p0, p1, p2, p3, k / 6.0) for k in range(7)]
            rads = [fw * hs * (0.90 if k == 0 else (1.12 if k <= 3 else max(0.08, 1.0 - (k - 3) * 0.30))) for k in range(7)]
            _loft_tube(bm_w, pts, rads, segs=8, aspect_x=0.30, aspect_y=1.45, up_hint=Vector((0, 0, 1)))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"ThorWing_{sname}", bm_w, mat_silver, smooth=True), "head")
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"ThorWingMed_{sname}", w_root + Vector((sgn * 0.006 * hs, 0.0, 0.0)),
                0.020 * hs, 0.017 * hs, 0.011 * hs, rot_deg(0, 90, 0), mat_silver, segs=12, bevel=0.002 * hs,
            ),
            "head",
        )

    # 5. MJOLNIR — BUILT IN REST SPACE STRICTLY INSIDE RIGHT GRIP HAND & SKINNED TO 'hand.R'!
    # Aligned naturally along grip_axis (slight 10 deg oblique power-grip tilt) so in the Thunder-Ready
    # pose Mjolnir stands proudly upright/forward-diagonal beside his winged helmet with ZERO wrist strain!
    hf = hero.get_hand_frame("R")
    grip_c = hf["grip_center"]
    g_raw = hf["grip_axis"].normalized()
    f_raw = hf["finger_dir"].normalized()
    g_dir = (g_raw * math.cos(math.radians(10.0)) + f_raw * math.sin(math.radians(10.0))).normalized()
    y_ax = (f_raw - g_dir * f_raw.dot(g_dir)).normalized()
    x_ax = y_ax.cross(g_dir).normalized()
    h_rot = Matrix((x_ax, y_ax, g_dir)).transposed()

    handle_len = 0.365 * hs
    handle_c = grip_c + g_dir * (0.042 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("MjolnirHandle", handle_c, 0.0145 * hs, 0.0155 * hs, handle_len, h_rot, mat_grip, segs=14, bevel=0.002 * hs),
        "hand.R",
    )
    for band_off in (-0.095, -0.055, 0.055, 0.095, 0.135):
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"MjolnirWrap_{band_off:.3f}", grip_c + g_dir * (band_off * hs),
                0.0172 * hs, 0.0172 * hs, 0.010 * hs, h_rot, mat_uru_d if abs(band_off) > 0.11 else mat_grip,
                segs=14, bevel=0.0015 * hs,
            ),
            "hand.R",
        )
    pommel_c = grip_c - g_dir * (0.152 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("MjolnirPommel", pommel_c, 0.024 * hs, 0.018 * hs, 0.032 * hs, h_rot, mat_uru, segs=14, bevel=0.004 * hs),
        "hand.R",
    )
    bm_st = bmesh.new()
    strap_pts = []
    for k in range(13):
        a = math.pi * 2.0 * k / 12.0
        loop_p = (
            pommel_c
            - g_dir * (0.012 * hs + (1.0 - math.cos(a)) * 0.055 * hs)
            + y_ax * (math.sin(a) * 0.030 * hs)
            + x_ax * (math.sin(a * 0.5) * 0.010 * hs)
        )
        strap_pts.append(loop_p)
    _loft_tube(bm_st, strap_pts, [0.0052 * hs] * len(strap_pts), segs=7, cap_start=False, cap_end=False)
    hero.attach_rigid_to_bone(_make_bmesh_obj("MjolnirStrap", bm_st, mat_grip), "hand.R")

    head_c = grip_c + g_dir * (0.258 * hs)
    hero.attach_rigid_to_bone(
        add_faceted_box("MjolnirHead", head_c, (0.148 * hs, 0.242 * hs, 0.142 * hs), h_rot, mat_uru, bevel=0.022 * hs),
        "hand.R",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("MjolnirCapTrim", head_c + g_dir * (0.074 * hs),
                             0.028 * hs, 0.020 * hs, 0.016 * hs, h_rot, mat_silver, segs=14, bevel=0.003 * hs),
        "hand.R",
    )
    for end_s in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"MjolnirFaceCap_{end_s:+.0f}", head_c + y_ax * (end_s * 0.118 * hs),
                (0.114 * hs, 0.014 * hs, 0.108 * hs), h_rot, mat_uru_d, bevel=0.006 * hs,
            ),
            "hand.R",
        )
    for trim_s in (-1.0, 1.0):
        hero.attach_rigid_to_bone(
            add_faceted_box(
                f"MjolnirRuneBand_{trim_s:+.0f}", head_c + y_ax * (trim_s * 0.068 * hs),
                (0.154 * hs, 0.014 * hs, 0.148 * hs), h_rot, mat_silver, bevel=0.004 * hs,
            ),
            "hand.R",
        )

    # 6. NATURAL CONTINUOUS 1-DOF HEROIC OVERHEAD-OUTWARD HOIST (ZERO broken S-kink, ZERO extreme twist!)
    pose_angles = {
        "pelvis": (-10,  14, 0),
        "spine":  ( -6,  12, 0),
        "chest":  ( -4,  12, 0),
        "neck":   (  6, -12, 0),
        "head":   (  8, -22, 0),
    }
    ik_targets = {
        "leg.L": {
            "target": (0.22 * hs, -0.24 * hs, 0.09 * hs),
            "pole":   (0.32 * hs, -0.76 * hs, 0.50 * hs),
        },
        "leg.R": {
            "target": (-0.22 * hs,  0.21 * hs, 0.09 * hs),
            "pole":   (-0.32 * hs, -0.34 * hs, 0.48 * hs),
        },
        # Athletic Heroic Thunder-Ready Strike pose right in the rig's clean anatomical sweet spot (ZERO armpit balloon!):
        # Elbow bent cleanly ~80 deg at shoulder/rib height, fist holding Mjolnir proudly upright at helmet height!
        "arm.R": {
            "target": (-0.44 * hs, -0.36 * hs, 1.38 * hs),
            "pole":   (-0.64 * hs,  0.06 * hs, 1.06 * hs),
            "twist":   0.0,
            "hand_euler": (10.0, 0.0, 0.0),
        },
        # Clean relaxed heroic clenched left fist!
        "arm.L": {
            "target": (0.38 * hs, -0.24 * hs, 0.94 * hs),
            "pole":   (0.64 * hs,  0.20 * hs, 1.06 * hs),
            "twist":   0.0,
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.17 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 0.0, "L": 0.0},
    )
    mh_b = hero.get_posed_mesh_bounds(lambda n: n == "MjolnirHead")["center"]
    mp_b = hero.get_posed_mesh_bounds(lambda n: n == "MjolnirPommel")["center"]
    print(f"[THOR CHECK] Mjolnir shaft dir (Pommel->Head): {(mh_b - mp_b).normalized()}")

    # 7. Upgraded Crimson Asgardian Cape offset cleanly along posed torso back-normal (ZERO upper-back poke-through & ZERO ear lip!)
    sh_v = bones["uarm.L"]["head"] - bones["uarm.R"]["head"]
    cape_back = Vector((-sh_v.y, sh_v.x, 0.0))
    if cape_back.y < 0:
        cape_back = -cape_back
    cape_back = cape_back.normalized() if cape_back.length > 1e-4 else Vector((0.0, 1.0, 0.0))
    cape_off = cape_back * 0.100 + Vector((0.0, 0.0, -0.024))
    hero.add_post_prop(build_flowing_cape(
        "ThorCapeMesh",
        bones["uarm.L"]["head"] + cape_off,
        bones["uarm.R"]["head"] + cape_off,
        bones["neck"]["head"] + cape_back * 0.100 + Vector((0.0, 0.0, -0.030)),
        mat_cape, length=1.20, top_w_mult=0.88, bot_w=0.96,
        back_sweep=0.44, side_sway=-0.16, folds=6, fold_amp=0.048,
        floor_clear=0.072, shoulder_drape=False,
    ))

    # 8. Delicate Crackling Blue-White Lightning Arcs wrapping AROUND posed Mjolnir & trailing SKYWARD!
    mb = hero.get_posed_mesh_bounds(lambda n: n == "MjolnirHead")
    mc = mb["center"]
    bm_l = bmesh.new()
    lightning_arcs = [
        [
            mc + Vector((-0.070, -0.020,  0.030)),
            mc + Vector((-0.145, -0.050,  0.105)),
            mc + Vector((-0.125, -0.010,  0.185)),
            mc + Vector((-0.200, -0.040,  0.275)),
            mc + Vector((-0.175,  0.015,  0.355)),
        ],
        [
            mc + Vector((-0.088,  0.040, -0.025)),
            mc + Vector((-0.050,  0.085,  0.050)),
            mc + Vector(( 0.018,  0.065,  0.102)),
            mc + Vector((-0.022,  0.015,  0.165)),
            mc + Vector((-0.085, -0.025,  0.230)),
        ],
        [
            mc + Vector((-0.080, -0.050, -0.025)),
            mc + Vector((-0.150, -0.080, -0.095)),
            mc + Vector((-0.120, -0.040, -0.168)),
            mc + Vector((-0.185, -0.070, -0.235)),
        ],
        [
            mc + Vector((-0.125, -0.010,  0.185)),
            mc + Vector((-0.068, -0.060,  0.235)),
            mc + Vector((-0.092, -0.075,  0.295)),
        ],
    ]
    for arc in lightning_arcs:
        n_p = len(arc)
        rads = [0.0050 * (1.0 - 0.72 * (k / max(1, n_p - 1))) for k in range(n_p)]
        _loft_tube(bm_l, arc, rads, segs=6, cap_start=True, cap_end=True)
    hero.add_post_prop(_make_bmesh_obj("ThorLightning", bm_l, mat_bolt, smooth=False))

    # 9. Shattered Asgardian Stone Plinth centered cleanly beneath BOTH boots!
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    plinth_xy = (fb["center"].x, fb["center"].y)
    mat_rock = make_pbr_mat("ThorRock", "#46556b", metallic=0.05, roughness=0.84, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(_add_layered_rock_plinth("ThorBase", 0.42, 0.058, mat_rock, center_xy=plinth_xy, segs=12))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_thor", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_thor",
            os.path.join(models_dir, "hero_thor.glb"),
            os.path.join(audit_dir, "hero_thor_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 2. HERO WOLVERINE — Feral Berserker (Stocky, height_mult=0.96)
# ===========================================================================
def build_hero_wolverine(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="stocky",
        height_mult=0.96,
        hand_styles={"L": "fist", "R": "fist"},
        expression={
            "style": "roar",
            "brow": 1.0,
            "jaw_open": 8.5,
            "fang_scale": 1.35,
            "teeth_hex": "#fafaf5",
            "maw_hex": "#240a10",
        },
    )
    hs = hero.total_scale

    c_yellow   = hex_rgb01("#e8b00a")
    c_yel_sh   = hex_rgb01("#c98f08")
    c_blue     = hex_rgb01("#154aa3")
    c_black    = hex_rgb01("#090b10")
    c_skin     = hex_rgb01("#d69a72")
    c_skin_sh  = hex_rgb01("#b57854")
    c_armhair  = hex_rgb01("#261810")
    c_stubble  = hex_rgb01("#2b1e17")
    c_lip      = hex_rgb01("#905048")

    def paint_wolvie(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_yellow

        ax = np.abs(X)
        # Clean chiseled comic torso framing (subtle sternum & oblique lines — ZERO droopy under-pec blotch!)
        front_torso = (Y < -0.06) & (Z > 0.99) & (Z < 1.32)
        sternum_line = front_torso & (Z > 1.18) & (Z < 1.31) & (ax < 0.0065)
        abs_line = front_torso & (Z > 0.99) & (Z < 1.18) & ((ax < 0.008) | (np.abs(ax - 0.056) < 0.006))
        rgb[sternum_line | abs_line] = c_yellow * 0.80 + c_yel_sh * 0.20

        # Iconic Royal-Blue Trunks (pelvis zone)
        trunks = (Z >= 0.768) & (Z <= 0.946) & (ax < 0.205)
        rgb[trunks] = c_blue

        # Muscular tanned bare arms + clean blue upper-deltoid base right beneath flared blue shoulder pads
        is_arms = np.isin(FS, [20, 21, 11, 12])
        rgb[is_arms] = c_skin
        sh_under = np.isin(FS, [20, 21]) & (Z > 1.255)
        rgb[sh_under] = c_blue
        forearm_outer = np.isin(FS, [11, 12]) & (Z > 0.96) & (Z < 1.14) & (NY > -0.15)
        hair_tex = (np.sin(Z * 260.0 + X * 190.0) * np.cos(Y * 210.0 - Z * 140.0)) > 0.15
        rgb[forearm_outer & hair_tex] = c_skin * 0.76 + c_armhair * 0.24
        rgb[is_arms & (~sh_under) & (NY > 0.25)] = rgb[is_arms & (~sh_under) & (NY > 0.25)] * 0.88 + c_skin_sh * 0.12

        # Bold Razor-Sharp Jet-Black Curved Tiger Stripes along BOTH torso flanks!
        torso_flanks = (Z > 0.96) & (Z < 1.33) & (ax > 0.048) & (ax < 0.195) & (~is_arms)
        for z_stripe in (1.020, 1.112, 1.204):
            sz = z_stripe + (ax - 0.065) * 0.36
            half_t = 0.0195 * np.clip((ax - 0.048) / 0.062, 0.0, 1.0)
            rgb[torso_flanks & (np.abs(Z - sz) < half_t)] = c_black

        # Classic Jim Lee Yellow Cowl + Deep Seamless Jet-Black Eye Mask + Heavy 5-O'Clock Stubble Snarling Jaw!
        is_head = np.isin(FS, list(FS_HEAD_ALL))
        rgb[is_head] = c_yellow

        front_h = is_head & (Y < -0.040)
        lower_face = front_h & (Z < 1.542 - 0.24 * ax) & (Z > 1.440) & (ax < 0.070)
        rgb[lower_face] = c_skin

        # Heavy gritty dark 5-o'clock beard stubble across Logan's jaw, upper lip & chin!
        stubble_zone = lower_face & (Z < 1.522 - 0.14 * ax) & (Y < -0.064)
        grain = 0.5 + 0.5 * np.sin(X * 820.0 + Z * 610.0) * np.cos(Y * 740.0 - X * 530.0)
        stubble_w = np.clip((1.520 - 0.14 * ax - Z) / 0.022, 0.0, 1.0) * (0.34 + 0.18 * grain)
        rgb[stubble_zone] = (
            rgb[stubble_zone] * (1.0 - stubble_w[stubble_zone, None])
            + c_stubble * stubble_w[stubble_zone, None]
        )

        # Seamless jet-black winged eye-mask wrapping from nose bridge smoothly out across temples & ears!
        eye_mask_front = (
            is_head & (Y < 0.035)
            & (ax > 0.008)
            & (Z > 1.546 - 0.18 * ax)
            & (Z < 1.610 + 0.44 * ax)
        )
        is_ears = np.isin(FS, list(FS_EARS))
        is_eyelids = np.isin(FS, list(FS_EYELIDS))
        rgb[eye_mask_front | is_ears | is_eyelids] = c_black
        rgb[(FS == 8) & (Y < -0.102)] = c_lip

        return rgb

    # Matte-satin calibrated skin & yellow/blue suit (ZERO plastic shine!)
    hero.paint_body_uv_texture("hero_wolverine", paint_wolvie, res=1024, roughness=0.76, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(glow_hex="#ffffff", glow_strength=1.25)

    mat_blue  = make_pbr_mat("WolvBlue",  "#164cb0", metallic=0.02, roughness=0.72, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_sole  = make_pbr_mat("WolvSole",  "#0e1118", metallic=0.02, roughness=0.84, coat=0.0, specular=0.18, mobile_mat_type=0)
    mat_black = make_pbr_mat("WolvBlack", "#0a0c12", metallic=0.02, roughness=0.76, coat=0.0, specular=0.16, mobile_mat_type=0)
    mat_red   = make_pbr_mat("WolvRed",   "#c41c28", metallic=0.02, roughness=0.74, coat=0.0, specular=0.22, mobile_mat_type=0)
    mat_white = make_pbr_mat("WolvEyeWhite", "#ffffff", metallic=0.0, roughness=0.12, emission_hex="#ffffff", emission_strength=1.45, mobile_mat_type=3)
    mat_teeth = make_pbr_mat("WolvGrittedTeeth", "#fafaf5", metallic=0.0, roughness=0.28, coat=0.20, mobile_mat_type=0)
    mat_claw  = make_pbr_mat("Adamantium","#e5ecf4", metallic=0.96, roughness=0.14, coat=0.55, mobile_mat_type=1)
    mat_port  = make_pbr_mat("ClawPort",  "#7f8ea3", metallic=0.90, roughness=0.24, coat=0.30, mobile_mat_type=1)

    # 1. Fitted Classic Flared Blue-and-Black Wolverine Boots (ZERO bare toes!)
    hero.build_fitted_boots(
        "WolvBoots", mat_blue, top_z=0.375, cuff_flare=0.018,
        sole_mat=mat_sole, trim_mat=mat_black, trim_band=0.022,
    )

    # 2. Flared Blue Gauntlets, Snug Broad Blue Shoulder Pads, Red X-Men Belt!
    hero.extract_shell(
        "WolvGloves",
        lambda rx, ry, rz, fs: (fs in FS_HAND_L_ALL) or (fs in FS_HAND_R_ALL) or ((fs in (11, 12)) and rz < 0.992),
        mat_blue, offset=0.005, thickness=0.007,
        cuff_z_band=(0.942, 0.992), cuff_flare=0.017, smooth_iters=2,
    )
    hero.extract_shell(
        "WolvShoulders",
        lambda rx, ry, rz, fs: (fs in (20, 21)) and (1.240 <= rz <= 1.420),
        mat_blue, offset=0.012, thickness=0.012,
        cuff_z_band=(1.275, 1.405), cuff_flare=0.022, smooth_iters=4,
    )
    hero.extract_shell(
        "WolvBelt",
        lambda rx, ry, rz, fs: (0.936 <= rz <= 0.998) and (abs(rx) < 0.20),
        mat_red, offset=0.008, thickness=0.011, smooth_iters=2,
    )

    # Crisp Centered Red-and-Black X-Men Belt Buckle measured strictly at exact waist belt height!
    body_vs = [v.co for v in hero.body.data.vertices]
    bz = 0.967 * hs
    near_b = [p.y for p in body_vs if abs(p.z - bz) < 0.025 * hs and abs(p.x) < 0.04 * hs and p.y < 0]
    y_b = min(near_b) if near_b else -0.145 * hs
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WolvBuckle", Vector((0.0, y_b - 0.016 * hs, bz)),
                             0.044 * hs, 0.044 * hs, 0.018 * hs, rot_deg(90, 0, 0), mat_red, segs=20, bevel=0.003 * hs),
        "pelvis",
    )
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("WolvBuckleRim", Vector((0.0, y_b - 0.018 * hs, bz)),
                             0.047 * hs, 0.047 * hs, 0.010 * hs, rot_deg(90, 0, 0), mat_black, segs=20, bevel=0.002 * hs),
        "pelvis",
    )
    for ang in (45, -45):
        hero.attach_rigid_to_bone(
            add_faceted_box(f"WolvBuckleX_{ang}", Vector((0.0, y_b - 0.025 * hs, bz)),
                            (0.064 * hs, 0.010 * hs, 0.013 * hs), rot_deg(0, ang, 0), mat_black, bevel=0.0015 * hs),
            "pelvis",
        )

    # 3. CLASSIC SWEPT-BACK JIM LEE BLACK COWL WINGS (35-40 deg back-sweep, max_z + 0.055*hs — NOT vertical devil horns!)
    hb = hero.get_head_bounds()
    for sgn, sname in ((1.0, "L"), (-1.0, "R")):
        bm_f = bmesh.new()
        n_st = 11
        # Classic swept-back Jim Lee cowl wings hugging temples seamlessly and sweeping BACK & OUT at ~38 deg!
        le_p0 = Vector((sgn * hb["width"] * 0.36, hb["eye_y"] - 0.010 * hs, hb["eye_z"] - 0.024 * hs))
        le_p1 = Vector((sgn * hb["width"] * 0.62, hb["eye_y"] + 0.022 * hs, hb["eye_z"] + 0.024 * hs))
        le_p2 = Vector((sgn * hb["width"] * 0.86, hb["eye_y"] + 0.096 * hs, hb["max_z"] + 0.020 * hs))
        le_p3 = Vector((sgn * hb["width"] * 1.02, hb["eye_y"] + 0.178 * hs, hb["max_z"] + 0.055 * hs))

        te_p0 = Vector((sgn * hb["width"] * 0.44, hb["eye_y"] + 0.058 * hs, hb["eye_z"] - 0.032 * hs))
        te_p1 = Vector((sgn * hb["width"] * 0.68, hb["eye_y"] + 0.100 * hs, hb["eye_z"] - 0.008 * hs))
        te_p2 = Vector((sgn * hb["width"] * 0.88, hb["eye_y"] + 0.150 * hs, hb["max_z"] + 0.002 * hs))
        te_p3 = le_p3

        rings = []
        for i in range(n_st):
            t = i / float(n_st - 1)
            le = _bezier3(le_p0, le_p1, le_p2, le_p3, t)
            te = _bezier3(te_p0, te_p1, te_p2, te_p3, t)
            mid = le.lerp(te, 0.44)
            thick = (0.0175 * (1.0 - 0.85 * (t ** 1.30)) + 0.0022) * hs
            out_n = Vector((sgn * 0.86, -0.32, 0.28)).normalized()
            if i == n_st - 1:
                rings.append([bm_f.verts.new(le_p3)])
            else:
                v_le = bm_f.verts.new(le)
                v_out_f = bm_f.verts.new(le.lerp(mid, 0.55) + out_n * (thick * 0.96))
                v_out_b = bm_f.verts.new(mid.lerp(te, 0.45) + out_n * (thick * 0.84))
                v_te = bm_f.verts.new(te)
                v_in_b = bm_f.verts.new(mid.lerp(te, 0.45) - out_n * (thick * 0.66))
                v_in_f = bm_f.verts.new(le.lerp(mid, 0.55) - out_n * (thick * 0.74))
                ring = [v_le, v_out_f, v_out_b, v_te, v_in_b, v_in_f]
                if sgn < 0:
                    ring = list(reversed(ring))
                rings.append(ring)

        for ri in range(len(rings) - 2):
            ra, rb = rings[ri], rings[ri + 1]
            m = len(ra)
            for k in range(m):
                nk = (k + 1) % m
                bm_f.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
        bm_f.faces.new(list(reversed(rings[0])))
        last_r = rings[-2]
        tip_v = rings[-1][0]
        m = len(last_r)
        for k in range(m):
            nk = (k + 1) % m
            bm_f.faces.new((last_r[k], last_r[nk], tip_v))

        hero.attach_rigid_to_bone(_make_bmesh_obj(f"WolvMaskFin_{sname}", bm_f, mat_black, smooth=True), "head")

        # Smooth, Unbroken Triangular Slanted Glowing White Comic Eye Lenses (ZERO jagged notch!)
        eye_c = hb["eye_l"] if sname == "L" else hb["eye_r"]
        bm_e = bmesh.new()
        # Clean smooth curved triangular wedge sitting strictly forward of black eyelid folds!
        p_in   = eye_c + Vector((-sgn * 0.0155 * hs, -0.028 * hs, -0.0055 * hs))
        p_t1   = eye_c + Vector((-sgn * 0.0020 * hs, -0.029 * hs,  0.0015 * hs))
        p_t2   = eye_c + Vector(( sgn * 0.0125 * hs, -0.024 * hs,  0.0075 * hs))
        p_out  = eye_c + Vector(( sgn * 0.0245 * hs, -0.017 * hs,  0.0110 * hs))
        p_b2   = eye_c + Vector(( sgn * 0.0110 * hs, -0.026 * hs, -0.0015 * hs))
        p_b1   = eye_c + Vector((-sgn * 0.0010 * hs, -0.030 * hs, -0.0052 * hs))
        front_ring = [bm_e.verts.new(p) for p in (p_in, p_b1, p_b2, p_out, p_t2, p_t1)]
        back_ring  = [bm_e.verts.new(p + Vector((0.0, 0.006 * hs, 0.0))) for p in (p_in, p_b1, p_b2, p_out, p_t2, p_t1)]
        if sgn < 0:
            front_ring = list(reversed(front_ring))
            back_ring  = list(reversed(back_ring))
        bm_e.faces.new(front_ring)
        bm_e.faces.new(list(reversed(back_ring)))
        m_e = len(front_ring)
        for k in range(m_e):
            nk = (k + 1) % m_e
            bm_e.faces.new((front_ring[k], back_ring[k], back_ring[nk], front_ring[nk]))
        hero.attach_rigid_to_bone(_make_bmesh_obj(f"WolvEyeLens_{sname}", bm_e, mat_white, smooth=True), "head")

    # Dense Prominent Clenched Gritted-Teeth Row right inside Logan's snarling mouth (fierce gritted snarl!)
    bm_gt = bmesh.new()
    # Measure actual mouth opening height & front Y from morphed lip vertices (FS == 8)
    lip_pts = [v.co for vi, v in enumerate(hero.body.data.vertices) if (8 in hero.vert_fs[vi]) and v.co.y < -0.09 * hs]
    if lip_pts:
        mouth_z = sum(p.z for p in lip_pts) / len(lip_pts) + 0.004 * hs
        mouth_y = min(p.y for p in lip_pts) + 0.009 * hs
    else:
        mouth_z = hb["min_z"] + hb["height"] * 0.255
        mouth_y = hb["min_y"] + 0.012 * hs
    # 8 tightly packed curved gritted teeth (upper + lower biting row!) spanning the snarling lip opening
    for ti in range(8):
        u = (ti / 7.0) * 2.0 - 1.0  # -1..+1
        tx = u * 0.020 * hs
        ty = mouth_y + (u * u) * 0.008 * hs
        is_fang = (ti in (1, 6))
        t_h = (0.0130 if is_fang else 0.0112) * hs
        ret = bmesh.ops.create_cube(bm_gt, size=1.0)
        bmesh.ops.transform(
            bm_gt,
            matrix=Matrix.Translation(Vector((tx, ty, mouth_z))) @ Matrix.Diagonal((0.0052 * hs, 0.0075 * hs, t_h, 1.0)),
            verts=ret["verts"],
        )
    hero.attach_rigid_to_bone(_make_bmesh_obj("WolvClenchedTeeth", bm_gt, mat_teeth, smooth=True), "head")

    # 4. 6 KNUCKLE-LOCKED ADAMANTIUM CLAWS + METALLIC KNUCKLE PORTS IN REST SPACE!
    for side in ("L", "R"):
        hf = hero.get_hand_frame(side)
        kn = hf["knuckles"]
        f_dir = hf["finger_dir"].normalized()
        d_nrm = hf["dorsal_normal"].normalized()

        blade_dir = (f_dir + d_nrm * 0.14).normalized()
        blade_up = (d_nrm - blade_dir * d_nrm.dot(blade_dir)).normalized()
        blade_lat = blade_up.cross(blade_dir).normalized()
        port_rot = Matrix((blade_lat, blade_up, blade_dir)).transposed()

        k_slots = [
            kn["index"].lerp(kn["middle"], 0.50),
            kn["middle"].lerp(kn["ring"],  0.50),
            kn["ring"].lerp(kn["pinky"],   0.50),
        ]

        for ci, k_pos in enumerate(k_slots):
            port_c = k_pos + blade_up * (0.0045 * hs) - blade_dir * (0.006 * hs)
            hero.attach_rigid_to_bone(
                add_faceted_cylinder(
                    f"WolvPort_{side}_{ci}", port_c,
                    0.0078 * hs, 0.0070 * hs, 0.022 * hs, port_rot, mat_port, segs=10, bevel=0.002 * hs,
                ),
                f"hand.{side}",
            )

            c_len = (0.310 if ci == 1 else 0.292) * hs
            bm_c = bmesh.new()
            c_rings = []
            n_cs = 7
            for si in range(n_cs):
                t = si / float(n_cs - 1)
                curve_drop = -0.024 * hs * (t * t)
                pos = port_c + blade_dir * (0.004 * hs + c_len * t) + blade_up * curve_drop
                h_up = (0.0074 * (1.0 - 0.15 * t) if t < 0.78 else 0.0074 * (1.0 - t) / 0.22 * 0.88) * hs
                h_lt = (0.0029 * (1.0 - 0.30 * t) if t < 0.78 else 0.0029 * (1.0 - t) / 0.22 * 0.70) * hs
                if si == n_cs - 1:
                    c_rings.append([bm_c.verts.new(pos)])
                else:
                    r_verts = [
                        bm_c.verts.new(pos + blade_up * h_up),
                        bm_c.verts.new(pos + blade_lat * h_lt),
                        bm_c.verts.new(pos - blade_up * h_up),
                        bm_c.verts.new(pos - blade_lat * h_lt),
                    ]
                    c_rings.append(r_verts)
            for ri in range(len(c_rings) - 2):
                ra, rb = c_rings[ri], c_rings[ri + 1]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm_c.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
            bm_c.faces.new(list(reversed(c_rings[0])))
            last_r = c_rings[-2]
            tip_v = c_rings[-1][0]
            for k in range(4):
                nk = (k + 1) % 4
                bm_c.faces.new((last_r[k], last_r[nk], tip_v))

            hero.attach_rigid_to_bone(_make_bmesh_obj(f"WolvClaw_{side}_{ci}", bm_c, mat_claw, smooth=False), f"hand.{side}")

    # 5. COILED PREDATORY FERAL SLASHING LUNGE (Elbows tucked LOW & CLOSE to flanks -> broad unpinched deltoids & blue pads!)
    pose_angles = {
        "pelvis":     (-12,  10, 0),
        "spine":      ( -9,   8, 0),
        "chest":      ( -6,   8, 0),
        "neck":       ( 12,  -8, 0),
        "head":       ( 15, -18, 0),
        "clavicle.L": (  0,   0, -4),
        "clavicle.R": (  0,   0,  4),
    }
    ik_targets = {
        "leg.L": {
            "target": (0.24 * hs, -0.26 * hs, 0.09 * hs),
            "pole":   (0.34 * hs, -0.78 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.23 * hs,  0.22 * hs, 0.09 * hs),
            "pole":   (-0.33 * hs, -0.36 * hs, 0.48 * hs),
        },
        # Upper arms angle cleanly DOWNWARD-OUTWARD (~28 deg) with elbows tucked tightly back near flanks — ZERO pinch, ZERO handlebars!
        "arm.R": {
            "target": (-0.28 * hs, -0.44 * hs, 0.86 * hs),
            "pole":   (-0.46 * hs,  0.16 * hs, 0.60 * hs),
            "twist":   0.0,
        },
        "arm.L": {
            "target": (0.34 * hs, -0.36 * hs, 0.78 * hs),
            "pole":   (0.48 * hs,  0.18 * hs, 0.60 * hs),
            "twist":   0.0,
        },
    }
    hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.22 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"R": 16.0, "L": -16.0},
    )

    # 6. Rugged Cracked Battle-Stone Plinth centered solidly beneath BOTH wide-planted crouched boots!
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    plinth_xy = (fb["center"].x, fb["center"].y)
    mat_rock = make_pbr_mat("WolvRock", "#475262", metallic=0.04, roughness=0.86, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(_add_layered_rock_plinth("WolvBase", 0.42, 0.058, mat_rock, center_xy=plinth_xy, segs=12))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("hero_wolverine", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "hero_wolverine",
            os.path.join(models_dir, "hero_wolverine.glb"),
            os.path.join(audit_dir, "hero_wolverine_audit.png"),
            os.path.join(models_dir, "clix_base.glb"),
        )


# ===========================================================================
# 3. VILLAIN LOKI — God of Mischief (Agile, height_mult=1.05)
# ===========================================================================
def build_villain_loki(models_dir, mobile_dir, audit_dir=None):
    hero = StudioHero(
        archetype="agile",
        height_mult=1.05,
        hand_styles={"L": "grip", "R": "claw"},
        expression={"style": "stern", "brow": 0.55},
    )
    hs = hero.total_scale

    c_emerald = hex_rgb01("#0e6238")
    c_dark_g  = hex_rgb01("#083720")
    c_leather = hex_rgb01("#0d4428")
    c_gold    = hex_rgb01("#deb03c")
    c_skin    = hex_rgb01("#dba582")
    c_skin_sh = hex_rgb01("#c08564")
    c_lip     = hex_rgb01("#a85e54")
    c_brow    = hex_rgb01("#14161e")
    c_hair_c  = hex_rgb01("#11131a")

    def paint_loki(X, Y, Z, NY, FS):
        rgb = np.empty(X.shape + (3,), dtype=np.float32)
        rgb[:] = c_emerald

        dark_zones = (Z < 0.94) | (np.isin(FS, [20, 21, 11, 12]) & (Z < 1.24))
        rgb[dark_zones] = c_dark_g

        ax = np.abs(X)
        side_panel = (Z > 0.96) & (Z < 1.34) & (ax > 0.088) & (~np.isin(FS, [20, 21, 11, 12]))
        rgb[side_panel] = c_leather

        front_t = (Y < -0.025) & (Z > 0.96) & (Z < 1.38) & (ax < 0.165)
        v_line1 = np.abs((Z - 1.13) - ax * 1.48) < 0.0115
        v_line2 = np.abs((Z - 1.205) - ax * 1.38) < 0.0085
        center_trim = (ax < 0.0095) & (Z > 0.95) & (Z < 1.14)
        flank_trim = (np.abs(ax - 0.088) < 0.0065) & (Z > 0.96) & (Z < 1.24)
        rgb[front_t & (v_line1 | v_line2 | center_trim | flank_trim)] = c_gold

        is_head = np.isin(FS, list(FS_HEAD_ALL))
        is_hands = np.isin(FS, list(FS_HAND_L_ALL | FS_HAND_R_ALL))
        neck_cut = (Z > 1.385 - 0.030 * np.exp(-((ax / 0.052) ** 2)) * np.clip(-Y / 0.08, 0.0, 1.0)) & (ax < 0.095)
        rgb[is_head | is_hands | neck_cut] = c_skin

        jaw_sh = is_head & (Z < 1.505) & (Y > -0.105)
        rgb[jaw_sh] = c_skin * 0.82 + c_skin_sh * 0.18

        scalp_hair = is_head & ((Z > 1.608) | ((Y > -0.045) & (Z > 1.500)))
        rgb[scalp_hair] = c_hair_c

        front_h = is_head & (Y < -0.075)
        _paint_natural_face_details(rgb, X, Y, Z, NY, FS, c_skin, c_lip, c_brow, front_h, brow_arch=0.010)

        return rgb

    # Matte-satin calibrated skin & emerald tunic (ZERO greasy plastic shine!)
    hero.paint_body_uv_texture("villain_loki", paint_loki, res=1024, roughness=0.76, metallic=0.0, coat=0.0, mobile_mat_type=0)
    hero.paint_eyeballs(sclera_hex="#f0f5f0", iris_hex="#10b981", pupil_hex="#04120a")

    mat_gold    = make_pbr_mat("LokiGold",    "#e2b43e", metallic=0.90, roughness=0.22, coat=0.28, mobile_mat_type=1)
    mat_gold_d  = make_pbr_mat("LokiGoldDk",  "#b58a24", metallic=0.86, roughness=0.28, coat=0.22, mobile_mat_type=1)
    mat_emerald = make_pbr_mat("LokiEmerald", "#0f683a", metallic=0.02, roughness=0.74, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_sole    = make_pbr_mat("LokiSole",    "#0a1510", metallic=0.02, roughness=0.84, coat=0.0,  specular=0.18, mobile_mat_type=0)
    mat_cape    = make_pbr_mat("LokiCape",    "#147a43", metallic=0.0,  roughness=0.82, coat=0.0,  sheen=0.22, specular=0.18, mobile_mat_type=0)
    mat_hair    = make_pbr_mat("LokiHair",    "#12141b", metallic=0.0,  roughness=0.72, coat=0.0,  specular=0.22, mobile_mat_type=0)
    mat_gem     = make_pbr_mat("LokiMindGem", "#8afaff", metallic=0.05, roughness=0.08, coat=0.75, emission_hex="#22d3ee", emission_strength=3.6, mobile_mat_type=3)
    mat_flame   = make_pbr_mat("LokiFlame",   "#34d399", metallic=0.0,  roughness=0.12, emission_hex="#10b981", emission_strength=4.2, mobile_mat_type=3)
    mat_rune    = make_pbr_mat("LokiRune",    "#6ee7b7", metallic=0.20, roughness=0.15, emission_hex="#34d399", emission_strength=3.4, mobile_mat_type=3)

    # 1. Sleek Fitted Emerald-and-Gold Asgardian Boots (ZERO bare toes!)
    hero.build_fitted_boots(
        "LokiBoots", mat_emerald, top_z=0.385, cuff_flare=0.014,
        sole_mat=mat_sole, trim_mat=mat_gold, trim_band=0.025,
    )

    # 2. Gold Wrist Bracers & Tailored Royal Gold Belt + Diamond Clasp
    hero.extract_shell(
        "LokiBracers",
        lambda rx, ry, rz, fs: (fs in (11, 12)) and (0.892 <= rz <= 0.992),
        mat_gold, offset=0.005, thickness=0.007, smooth_iters=2,
    )
    hero.extract_shell(
        "LokiBelt",
        lambda rx, ry, rz, fs: (0.938 <= rz <= 0.996) and (abs(rx) < 0.185),
        mat_gold, offset=0.008, thickness=0.010, smooth_iters=2,
    )

    body_vs = [v.co for v in hero.body.data.vertices]
    bz = 0.968 * hs
    near_b = [p.y for p in body_vs if abs(p.z - bz) < 0.022 * hs and abs(p.x) < 0.035 * hs and p.y < 0]
    y_b = min(near_b) if near_b else -0.118 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("LokiBeltClasp", Vector((0.0, y_b - 0.014 * hs, bz)),
                        (0.056 * hs, 0.018 * hs, 0.056 * hs), rot_deg(0, 45, 0), mat_gold, bevel=0.006 * hs),
        "pelvis",
    )

    # 3. SLEEK SKIN-TIGHT TAILORED GOLDEN SHOULDER YOKE / MANTLE
    def _mantle_pred(rx, ry, rz, fs):
        if fs not in (1, 20, 21):
            return False
        ax = abs(rx)
        if ax > 0.192:
            return False
        if ry < -0.01:
            z_lo = 1.328 - 0.058 * max(0.0, 1.0 - ax / 0.115)
            z_hi = 1.404 - 0.022 * max(0.0, 1.0 - ax / 0.065)
        else:
            z_lo = 1.326
            z_hi = 1.420
        return z_lo <= rz <= z_hi

    hero.extract_shell(
        "LokiMantle",
        _mantle_pred,
        mat_gold, offset=0.005, thickness=0.007, smooth_iters=4,
    )
    vz = 1.310 * hs
    near_v = [p.y for p in body_vs if abs(p.z - vz) < 0.022 * hs and abs(p.x) < 0.030 * hs and p.y < 0]
    yv = min(near_v) if near_v else -0.122 * hs
    hero.attach_rigid_to_bone(
        add_faceted_box("LokiYokeBrooch", Vector((0.0, yv - 0.010 * hs, vz)),
                        (0.036 * hs, 0.014 * hs, 0.044 * hs), rot_deg(0, 45, 0), mat_gold, bevel=0.004 * hs),
        "chest",
    )

    # 4. Draped Split Front & Back Emerald Coat Tails
    bm_sk = bmesh.new()
    panels = [
        (
            [Vector((x * hs, -0.118 * hs - (1.0 - abs(x) / 0.065) * 0.016 * hs, 0.945 * hs)) for x in (-0.056, 0.0, 0.056)],
            [Vector((x * hs, -0.158 * hs - (1.0 - abs(x) / 0.065) * 0.012 * hs, 0.720 * hs)) for x in (-0.060, 0.0, 0.060)],
            [Vector((x * hs, -0.195 * hs, 0.500 * hs - (0.042 if x == 0 else 0.0) * hs))     for x in (-0.046, 0.0, 0.046)],
        ),
        (
            [Vector((x * hs,  0.112 * hs, 0.942 * hs)) for x in (-0.115, 0.0, 0.115)],
            [Vector((x * hs,  0.162 * hs, 0.700 * hs)) for x in (-0.135, 0.0, 0.135)],
            [Vector((x * hs,  0.220 * hs, 0.440 * hs - (0.032 if x == 0 else 0.0) * hs)) for x in (-0.148, 0.0, 0.148)],
        ),
    ]
    for r0, r1, r2 in panels:
        v0 = [bm_sk.verts.new(p) for p in r0]
        v1 = [bm_sk.verts.new(p) for p in r1]
        v2 = [bm_sk.verts.new(p) for p in r2]
        for ra, rb in ((v0, v1), (v1, v2)):
            for k in range(2):
                bm_sk.faces.new((ra[k], ra[k + 1], rb[k + 1], rb[k]))
    osk = _make_bmesh_obj("LokiCoatSkirt", bm_sk, mat_emerald, smooth=True)
    sol_s = osk.modifiers.new("Solidify", 'SOLIDIFY')
    sol_s.thickness = 0.008 * hs
    sol_s.offset = 0.0
    sol_s.use_rim = True
    sol_s.use_even_offset = False
    apply_modifiers(osk)
    set_smooth(osk)
    hero.attach_rigid_to_bone(osk, "pelvis")

    # 5. SLEEK RAVEN-BLACK HAIR + SNUG SCULPTED GOLDEN ASGARDIAN DIADEM CROWN + SMOOTH S-CURVED HORNS!
    build_sculpted_hair_shell(hero, "loki_swept", mat_hair)
    hero.extract_shell(
        "LokiHairCap",
        lambda rx, ry, rz, fs: (fs in FS_HEAD_ALL) and ((rz > 1.608) or (ry > -0.036 and rz > 1.518)),
        mat_hair, offset=0.005, thickness=0.009, smooth_iters=3,
    )

    hb = hero.get_head_bounds()
    hc = hb["center"]
    hw = hb["width"] * 0.5
    hd = hb["depth"] * 0.5

    bm_cr = bmesh.new()
    cr_segs = 30
    cr_bot, cr_mid, cr_top = [], [], []
    for k in range(cr_segs + 1):
        ang = -math.pi * 0.5 + ((k / float(cr_segs)) - 0.5) * (math.pi * 1.42)
        ca, sa = math.cos(ang), math.sin(ang)
        front_w = max(0.0, -sa)
        center_v = max(0.0, 1.0 - abs(ca) / 0.36) ** 1.5

        rx = hw * 1.04
        ry = hd * 1.04
        cx = ca * rx
        cy = hc.y + sa * ry

        z_lo = hb["eye_z"] + (0.015 - 0.018 * center_v - 0.006 * (1.0 - front_w)) * hs
        z_hi = hb["eye_z"] + (0.056 + 0.022 * center_v - 0.012 * (1.0 - front_w)) * hs
        z_md = (z_lo + z_hi) * 0.5

        cr_bot.append(bm_cr.verts.new(Vector((cx, cy - 0.002 * front_w * hs, z_lo))))
        cr_mid.append(bm_cr.verts.new(Vector((cx * 1.025, cy - 0.007 * front_w * hs, z_md))))
        cr_top.append(bm_cr.verts.new(Vector((cx * 0.965, cy + 0.004 * front_w * hs, z_hi))))

    for ra, rb in ((cr_bot, cr_mid), (cr_mid, cr_top)):
        for k in range(cr_segs):
            bm_cr.faces.new((ra[k], ra[k + 1], rb[k + 1], rb[k]))

    ocr = _make_bmesh_obj("LokiCrown", bm_cr, mat_gold, smooth=True)
    sol_c = ocr.modifiers.new("Solidify", 'SOLIDIFY')
    sol_c.thickness = 0.0065 * hs
    sol_c.offset = 1.0
    sol_c.use_rim = True
    sol_c.use_even_offset = False
    apply_modifiers(ocr)
    set_smooth(ocr)
    hero.attach_rigid_to_bone(ocr, "head")

    bm_h = bmesh.new()
    for sgn in (-1.0, 1.0):
        p0 = Vector((sgn * 0.042 * hs, hb["eye_y"] - 0.004 * hs, hb["eye_z"] + 0.032 * hs))
        p1 = Vector((sgn * 0.095 * hs, hb["eye_y"] - 0.046 * hs, hb["max_z"] + 0.040 * hs))
        p2 = Vector((sgn * 0.148 * hs, hb["eye_y"] + 0.018 * hs, hb["max_z"] + 0.198 * hs))
        p3 = Vector((sgn * 0.118 * hs, hb["eye_y"] + 0.090 * hs, hb["max_z"] + 0.340 * hs))

        n_pts = 14
        h_pts = [_bezier3(p0, p1, p2, p3, i / float(n_pts - 1)) for i in range(n_pts)]
        h_rads = [
            0.0215 * hs * ((1.0 - (i / float(n_pts - 1))) ** 0.78) + 0.0020 * hs
            for i in range(n_pts)
        ]
        _loft_tube(bm_h, h_pts, h_rads, segs=12, aspect_x=0.88, aspect_y=1.08, cap_start=True, cap_end=True, up_hint=Vector((0, 1, 0)))

        root_dir = (h_pts[1] - h_pts[0]).normalized()
        root_rot = root_dir.to_track_quat('Z', 'Y').to_matrix()
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"LokiHornCollar_{sgn:+.0f}", p0 + root_dir * (0.010 * hs),
                0.025 * hs, 0.022 * hs, 0.016 * hs, root_rot, mat_gold_d, segs=14, bevel=0.003 * hs,
            ),
            "head",
        )
    hero.attach_rigid_to_bone(_make_bmesh_obj("LokiHorns", bm_h, mat_gold, smooth=True), "head")

    # 6. ORNATE ASGARDIAN MIND-GEM SCEPTER — BUILT IN REST SPACE STRICTLY INSIDE LEFT GRIP HAND!
    hf_l = hero.get_hand_frame("L")
    grip_l = hf_l["grip_center"]
    s_dir = hf_l["grip_axis"].normalized()
    y_ax_raw = (hf_l["finger_dir"] - s_dir * hf_l["finger_dir"].dot(s_dir)).normalized()
    x_ax_raw = y_ax_raw.cross(s_dir).normalized()
    ca_b, sa_b = math.cos(math.radians(40.0)), math.sin(math.radians(40.0))
    x_ax = (x_ax_raw * ca_b + y_ax_raw * sa_b).normalized()
    y_ax = (y_ax_raw * ca_b - x_ax_raw * sa_b).normalized()
    s_rot = Matrix((x_ax, y_ax, s_dir)).transposed()

    shaft_bot_len = 0.58 * hs
    shaft_top_len = 0.66 * hs
    shaft_c = grip_l + s_dir * ((shaft_top_len - shaft_bot_len) * 0.5)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "LokiScepterShaft", shaft_c,
            0.0125 * hs, 0.0155 * hs, shaft_bot_len + shaft_top_len, s_rot, mat_gold, segs=14, bevel=0.002 * hs,
        ),
        "hand.L",
    )
    for off_c, r_c, l_c in ((-0.082, 0.020, 0.018), (0.082, 0.020, 0.018), (0.58, 0.024, 0.024)):
        hero.attach_rigid_to_bone(
            add_faceted_cylinder(
                f"LokiScepterRing_{off_c:+.3f}", grip_l + s_dir * (off_c * hs),
                r_c * hs, r_c * 0.90 * hs, l_c * hs, s_rot, mat_gold_d, segs=14, bevel=0.003 * hs,
            ),
            "hand.L",
        )
    butt_c = grip_l - s_dir * ((shaft_bot_len + 0.045) * hs)
    hero.attach_rigid_to_bone(
        add_faceted_cylinder(
            "LokiScepterButt", butt_c, 0.002 * hs, 0.016 * hs, 0.095 * hs, s_rot, mat_gold_d, segs=12, bevel=0.0,
        ),
        "hand.L",
    )

    s_top = grip_l + s_dir * (shaft_top_len * hs)
    gem_c = s_top + s_dir * (0.095 * hs)
    hero.attach_rigid_to_bone(
        add_sphere_part("LokiScepterGem", gem_c, 0.044 * hs, mat_gem, segs=8, rings=6, scale_vec=(0.76, 0.68, 1.32), rot_mat=s_rot),
        "hand.L",
    )
    bm_bl = bmesh.new()
    for b_sgn in (-1.0, 1.0):
        bp0 = s_top - s_dir * (0.025 * hs) + y_ax * (b_sgn * 0.018 * hs)
        bp1 = s_top + s_dir * (0.055 * hs) + y_ax * (b_sgn * 0.086 * hs)
        bp2 = s_top + s_dir * (0.165 * hs) + y_ax * (b_sgn * 0.074 * hs)
        bp3 = s_top + s_dir * (0.260 * hs) + y_ax * (b_sgn * 0.024 * hs)
        b_pts = [_bezier3(bp0, bp1, bp2, bp3, k / 9.0) for k in range(10)]
        b_rads = [0.016 * hs * (1.0 - 0.84 * ((k / 9.0) ** 1.15)) for k in range(10)]
        _loft_tube(bm_bl, b_pts, b_rads, segs=8, aspect_x=0.48, aspect_y=1.25, up_hint=x_ax)
    hero.attach_rigid_to_bone(_make_bmesh_obj("LokiScepterBlades", bm_bl, mat_gold, smooth=True), "hand.L")
    hero.attach_rigid_to_bone(
        add_faceted_cylinder("LokiScepterCup", s_top + s_dir * (0.022 * hs),
                             0.026 * hs, 0.036 * hs, 0.042 * hs, s_rot, mat_gold, segs=14, bevel=0.004 * hs),
        "hand.L",
    )

    # 7. SLY REGAL TRICKSTER POSE (Clean 1-DOF elbows & anatomical forearm twists!)
    pose_angles = {
        "pelvis": (-4, -14,  4),
        "spine":  (-4, -10, -2),
        "chest":  (-2,  -8, -2),
        "neck":   ( 4,  10,  0),
        "head":   ( 4,  18, -4),
    }
    ik_targets = {
        "leg.L": {
            "target": (0.22 * hs, -0.18 * hs, 0.09 * hs),
            "pole":   (0.30 * hs, -0.68 * hs, 0.48 * hs),
        },
        "leg.R": {
            "target": (-0.22 * hs,  0.16 * hs, 0.09 * hs),
            "pole":   (-0.30 * hs, -0.35 * hs, 0.48 * hs),
        },
        "arm.L": {
            "target": (0.44 * hs, -0.26 * hs, 1.06 * hs),
            "pole":   (0.68 * hs,  0.18 * hs, 1.06 * hs),
            "twist":   0.0,
            "hand_euler": (-20.0, 0.0, 18.0),
        },
        "arm.R": {
            "target": (-0.46 * hs, -0.26 * hs, 1.18 * hs),
            "pole":   (-0.64 * hs,  0.20 * hs, 1.04 * hs),
            "twist":   0.0,
            "hand_euler": (-18.0, 0.0, 0.0),
        },
    }
    bones = hero.pose_and_finalize(
        pose_angles=pose_angles,
        target_scale=0.88,
        floor_z=0.056,
        pelvis_offset=(0.0, 0.0, -0.10 * hs),
        ik_targets=ik_targets,
        level_feet=("L", "R"),
        hand_twists={"L": -28.0, "R": 28.0},
    )

    # 8. Upgraded Shoulder-Seated Sweeping Emerald Cape tucked seamlessly UNDER golden yoke (ZERO green corner on yoke!)
    sh_vl = bones["uarm.L"]["head"] - bones["uarm.R"]["head"]
    loki_back = Vector((-sh_vl.y, sh_vl.x, 0.0))
    if loki_back.y < 0:
        loki_back = -loki_back
    loki_back = loki_back.normalized() if loki_back.length > 1e-4 else Vector((0.0, 1.0, 0.0))
    loki_cape_off = loki_back * 0.042 + Vector((0.0, 0.0, -0.032))
    hero.add_post_prop(build_flowing_cape(
        "LokiCape",
        bones["uarm.L"]["head"] + loki_cape_off,
        bones["uarm.R"]["head"] + loki_cape_off,
        bones["neck"]["head"] + loki_back * 0.042 + Vector((0.0, 0.0, -0.036)),
        mat_cape, length=1.18, top_w_mult=0.82, bot_w=0.94,
        back_sweep=0.38, side_sway=0.15, folds=6, fold_amp=0.048,
        floor_clear=0.072, shoulder_drape=False,
    ))

    # 9. SLEEK CONJURED SWIRLING EMERALD MYSTIC FLAME + FLOATING RUNE RING (CLEAR OF CHEST & FACE!)
    hr = bones["hand.R"]
    magic_c = hr["tail"] + Vector((-0.035, -0.025, 0.088))
    hero.add_post_prop(add_sphere_part("LokiMagicCore", magic_c + Vector((0, 0, 0.026)), 0.028, mat_flame, segs=12, rings=8, scale_vec=(0.85, 0.85, 1.40)))

    bm_fl = bmesh.new()
    for fi in range(5):
        a0 = fi * (2.0 * math.pi / 5.0)
        fl_pts = []
        fl_rads = []
        for s in range(9):
            t = s / 8.0
            ang = a0 + t * 2.55
            rad_orbit = 0.046 * (1.0 - 0.72 * t) + 0.012 * math.sin(t * math.pi)
            z_off = -0.016 + t * (0.175 + 0.030 * (fi % 2))
            fl_pts.append(magic_c + Vector((math.cos(ang) * rad_orbit, math.sin(ang) * rad_orbit, z_off)))
            fl_rads.append(0.0092 * (1.0 - 0.85 * (t ** 1.15)))
        _loft_tube(bm_fl, fl_pts, fl_rads, segs=6, aspect_x=0.65, aspect_y=1.25)
    hero.add_post_prop(_make_bmesh_obj("LokiMysticFlame", bm_fl, mat_flame, smooth=True))

    bm_rr = bmesh.new()
    ring_tilt = rot_deg(24, -18, 0)
    n_rr = 30
    rr_pts = []
    for k in range(n_rr + 1):
        a = 2.0 * math.pi * k / n_rr
        loc_p = Vector((math.cos(a) * 0.086, math.sin(a) * 0.086, 0.0))
        rr_pts.append(magic_c + Vector((0, 0, 0.042)) + (ring_tilt @ loc_p))
    _loft_tube(bm_rr, rr_pts, [0.0042] * len(rr_pts), segs=6, cap_start=False, cap_end=False)
    for k in range(4):
        a = k * math.pi * 0.5 + 0.35
        rp = magic_c + Vector((0, 0, 0.042)) + (ring_tilt @ Vector((math.cos(a) * 0.086, math.sin(a) * 0.086, 0.0)))
        ret = bmesh.ops.create_icosphere(bm_rr, subdivisions=1, radius=0.010)
        bmesh.ops.transform(bm_rr, matrix=Matrix.Translation(rp) @ Matrix.Diagonal((0.7, 0.7, 1.4, 1.0)), verts=ret["verts"])
    hero.add_post_prop(_make_bmesh_obj("LokiRuneRing", bm_rr, mat_rune, smooth=False))

    # 10. Ornate Dark Obsidian-Slate Octagonal Asgardian Plinth with Perimeter Gold Step
    fb = hero.get_posed_mesh_bounds(lambda n: "bootfoot" in n.lower())
    px, py = fb["center"].x, fb["center"].y
    mat_asg = make_pbr_mat("LokiPlinth", "#1e2938", metallic=0.14, roughness=0.72, coat=0.0, mobile_mat_type=0)
    hero.add_post_prop(add_faceted_cylinder("LokiBase", Vector((px, py, 0.028)), 0.39, 0.37, 0.056, None, mat_asg, segs=8, bevel=0.008, smooth=False))
    hero.add_post_prop(add_faceted_cylinder("LokiBaseTrim", Vector((px, py, 0.022)), 0.402, 0.398, 0.012, None, mat_gold_d, segs=8, bevel=0.002, smooth=False))

    ground_scene_objects(hero.all_objs, 0.0)
    export_hero_dual("villain_loki", hero.all_objs, models_dir, mobile_dir, mobile_target_tris=7400)
    if audit_dir:
        render_hero_verification_sheet(
            "villain_loki",
            os.path.join(models_dir, "villain_loki.glb"),
            os.path.join(audit_dir, "villain_loki_audit.png"),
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
        ("hero_thor",      build_hero_thor),
        ("hero_wolverine", build_hero_wolverine),
        ("villain_loki",   build_villain_loki),
    ]
    for hid, fn in tasks:
        if only is None or hid in only:
            print(f"[GROUP 2] Building {hid}...")
            fn(models_dir, mobile_dir, audit_dir)
    print("[GROUP 2] DONE!")


if __name__ == "__main__":
    main()
